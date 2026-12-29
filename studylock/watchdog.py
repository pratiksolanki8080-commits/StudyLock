"""Windows hard-session guard: multi-step friction when uninstall/exit protection is on.

Only arms when the session has an exit password (pw_hash / exit_record). Off by default.
Not a kernel lock. Goals while armed:
- Harden session.json ACL so casual delete needs elevation + icacls steps.
- Minute scheduled task that resumes while the journal exists.
- Light process watcher that relaunches --resume if the main process dies.
- 10-minute friction window after a kill/delete attempt so bypass is slower.
Everything is removed on unlock / password exit / emergency restore.
"""

from __future__ import annotations

import os
import subprocess
import sys
import threading
import time
from pathlib import Path

from studylock.process_utils import hidden_subprocess_kwargs
from studylock.session import STATE_DIR, STATE_FILE, _resume_executable

WATCHDOG_TASK = "StudyLockWatchdog"
ACL_MARKER = STATE_DIR / "session.acl.lock"
FRICTION_MARKER = STATE_DIR / "watchdog.friction"
FRICTION_SECONDS = 10 * 60  # 10 minutes after a bypass attempt


def _run(cmd: list[str], timeout: float = 12.0) -> subprocess.CompletedProcess:
    return subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        check=False,
        timeout=timeout,
        **hidden_subprocess_kwargs(),
    )


def _resume_command() -> str:
    exe = _resume_executable()
    if getattr(sys, "frozen", False):
        return f'"{exe}" --resume'
    script = str(Path(__file__).resolve().parent.parent / "studylock.py")
    return f'"{exe}" "{script}" --resume'


def protect_session_file() -> None:
    """Deny write/delete on session.json for the current user (no admin required)."""
    if os.name != "nt" or not STATE_FILE.exists():
        return
    try:
        user = os.environ.get("USERNAME") or os.getlogin()
        _run(["icacls", str(STATE_FILE), "/inheritance:r"], timeout=8)
        _run(
            [
                "icacls",
                str(STATE_FILE),
                "/grant:r",
                f"{user}:(R)",
                "SYSTEM:(F)",
                "Administrators:(F)",
            ],
            timeout=8,
        )
        _run(["icacls", str(STATE_FILE), "/deny", f"{user}:(D,W)"], timeout=8)
        ACL_MARKER.write_text("1", encoding="utf-8")
    except Exception:
        pass


def unprotect_session_file() -> None:
    """Restore normal permissions so unlock can delete the journal."""
    if os.name != "nt":
        return
    try:
        if STATE_FILE.exists():
            _run(["icacls", str(STATE_FILE), "/reset"], timeout=8)
            user = os.environ.get("USERNAME") or os.getlogin()
            _run(["icacls", str(STATE_FILE), "/grant", f"{user}:(F)"], timeout=8)
        ACL_MARKER.unlink(missing_ok=True)
    except Exception:
        pass


def install_watchdog_task() -> None:
    """Minute task that relaunches StudyLock --resume while a session journal exists."""
    if os.name != "nt":
        return
    command = _resume_command()
    try:
        _run(
            [
                "schtasks",
                "/create",
                "/tn",
                WATCHDOG_TASK,
                "/tr",
                command,
                "/sc",
                "MINUTE",
                "/mo",
                "1",
                "/rl",
                "HIGHEST",
                "/f",
            ],
            timeout=12,
        )
    except Exception:
        pass


def remove_watchdog_task() -> None:
    if os.name != "nt":
        return
    try:
        _run(["schtasks", "/delete", "/tn", WATCHDOG_TASK, "/f"], timeout=10)
    except Exception:
        pass


def _mark_friction() -> None:
    try:
        STATE_DIR.mkdir(parents=True, exist_ok=True)
        FRICTION_MARKER.write_text(str(time.time() + FRICTION_SECONDS), encoding="utf-8")
    except Exception:
        pass


def friction_active() -> bool:
    try:
        if not FRICTION_MARKER.exists():
            return False
        until = float(FRICTION_MARKER.read_text(encoding="utf-8").strip() or 0)
        if time.time() < until:
            return True
        FRICTION_MARKER.unlink(missing_ok=True)
        return False
    except Exception:
        return False


def clear_friction() -> None:
    try:
        FRICTION_MARKER.unlink(missing_ok=True)
    except Exception:
        pass


class ProcessWatchdog:
    """Daemon thread: if main process dies while session/friction is live, relaunch --resume."""

    def __init__(self, main_pid: int | None = None, interval: float = 8.0) -> None:
        self.main_pid = main_pid or os.getpid()
        self.interval = max(4.0, float(interval))
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        if os.name != "nt":
            return
        if self._thread and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._loop, daemon=True, name="StudyLockWatchdog")
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread and self._thread.is_alive() and self._thread is not threading.current_thread():
            self._thread.join(timeout=2.0)

    def _loop(self) -> None:
        while not self._stop.wait(self.interval):
            try:
                journal = STATE_FILE.exists()
                friction = friction_active()
                if not journal and not friction:
                    continue
                if self._pid_alive(self.main_pid):
                    continue
                _mark_friction()
                cmd = _resume_command()
                subprocess.Popen(cmd, shell=True, **hidden_subprocess_kwargs())
                time.sleep(20)
            except Exception:
                pass

    @staticmethod
    def _pid_alive(pid: int) -> bool:
        if pid <= 0:
            return False
        try:
            p = subprocess.run(
                ["tasklist", "/FI", f"PID eq {pid}", "/NH"],
                capture_output=True,
                text=True,
                check=False,
                timeout=5,
                **hidden_subprocess_kwargs(),
            )
            out = (p.stdout or "").strip()
            return str(pid) in out and "No tasks" not in out
        except Exception:
            return True


_WATCHDOG: ProcessWatchdog | None = None


def session_wants_hard_guards(session: dict | None) -> bool:
    """Hard guards only when the user set an exit / emergency password for this session."""
    if not session:
        return False
    if session.get("pw_hash"):
        return True
    if session.get("exit_record"):
        return True
    return False


def arm_hard_session_guards(session: dict | None = None) -> None:
    """Arm only when exit-password protection was chosen. No-op otherwise."""
    global _WATCHDOG
    if os.name != "nt":
        return
    if session is not None and not session_wants_hard_guards(session):
        return
    if session is None and not (ACL_MARKER.exists() or friction_active() or STATE_FILE.exists()):
        return
    protect_session_file()
    install_watchdog_task()
    if _WATCHDOG is None:
        _WATCHDOG = ProcessWatchdog()
    _WATCHDOG.start()


def disarm_hard_session_guards() -> None:
    """Always safe: stop watcher, delete task, reset ACL, clear friction."""
    global _WATCHDOG
    if _WATCHDOG is not None:
        _WATCHDOG.stop()
        _WATCHDOG = None
    remove_watchdog_task()
    unprotect_session_file()
    clear_friction()

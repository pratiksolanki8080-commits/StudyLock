"""Windows hard-session guard: multi-step friction so deleting/stopping mid-timer is costly.

Not a kernel lock (needs EV code signing like Cold Turkey). Goals:
- Keep a second process watching the main StudyLock process.
- Re-create a high-privilege scheduled task that resumes the session on logon / every minute while active.
- Harden session.json with an ACL so casual delete requires elevating + removing ACLs first.
- All of this releases cleanly when the timer ends or emergency password unlock runs.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
import time
from pathlib import Path

from studylock.process_utils import hidden_subprocess_kwargs
from studylock.session import STATE_DIR, STATE_FILE, TASK_NAME, _resume_executable

WATCHDOG_TASK = "StudyLockWatchdog"
ACL_MARKER = STATE_DIR / "session.acl.lock"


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
    """Make session.json harder to delete: deny write/delete for the current user until unlock.

    Requires no admin. User can still take ownership / reset ACL with elevated icacls, but that
    is multi-step and takes deliberate work — enough friction that most people wait out the timer.
    """
    if os.name != "nt" or not STATE_FILE.exists():
        return
    try:
        user = os.environ.get("USERNAME") or os.getlogin()
        # Grant current user read; deny delete/write. SYSTEM and Administrators keep full control
        # so recovery tools and password unlock still work after elevation.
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
    """Restore normal permissions so unlock / cleanup can delete the journal."""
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
    """Minute-interval task that relaunches StudyLock --resume while a session journal exists.

    Combined with the existing ONLOGON StudyLockResume task this means closing the UI,
    killing the process, or rebooting still brings the lock back until the timer ends.
    """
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


class ProcessWatchdog:
    """Background thread: if the main StudyLock process disappears while session.json is live, relaunch --resume."""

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
                if not STATE_FILE.exists():
                    continue
                # Still running under this process — nothing to do.
                if self._pid_alive(self.main_pid):
                    continue
                # Main process gone but journal remains → relaunch resume path.
                cmd = _resume_command()
                subprocess.Popen(
                    cmd,
                    shell=True,
                    **hidden_subprocess_kwargs(),
                )
                # Avoid spawn storm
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


def arm_hard_session_guards() -> None:
    """Call once when a study timer becomes active."""
    global _WATCHDOG
    protect_session_file()
    install_watchdog_task()
    if _WATCHDOG is None:
        _WATCHDOG = ProcessWatchdog()
    _WATCHDOG.start()


def disarm_hard_session_guards() -> None:
    """Call on clean unlock / timer end / emergency restore."""
    global _WATCHDOG
    if _WATCHDOG is not None:
        _WATCHDOG.stop()
        _WATCHDOG = None
    remove_watchdog_task()
    unprotect_session_file()

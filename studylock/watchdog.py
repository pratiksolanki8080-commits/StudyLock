"""Windows hard-session guard: optional multi-step friction when exit-password is on.

Only arms when the session has an exit password (pw_hash / exit_record). Off by default.
Zero extra process / RAM when off. When on: scheduled tasks only (no always-on thread).

Design:
- Two minute resume tasks (StudyLockWatchdog + StudyLockSessionGuard) so kill/delete
  needs more than one Task Scheduler click.
- Friction markers under %LOCALAPPDATA%\\StudyLock for ~10 minutes after arm/kill window.
- Optional ACL only on marker files (never on live session.json).
- unlock + Emergency Restore remove both tasks and all markers.
"""

from __future__ import annotations

import logging
import os
import subprocess
import sys
import time
from pathlib import Path

from studylock.process_utils import hidden_subprocess_kwargs
from studylock.session import STATE_DIR, STATE_FILE, _resume_executable

log = logging.getLogger("studylock.watchdog")

# Two task names = two deletes required in Task Scheduler
WATCHDOG_TASKS = ("StudyLockWatchdog", "StudyLockSessionGuard")
FRICTION_MARKER = STATE_DIR / "watchdog.friction"
ARMED_MARKER = STATE_DIR / "watchdog.armed"
FRICTION_SECONDS = 10 * 60  # 10 minutes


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


def _create_task(name: str, command: str) -> bool:
    try:
        p = _run(
            [
                "schtasks",
                "/create",
                "/tn",
                name,
                "/tr",
                command,
                "/sc",
                "MINUTE",
                "/mo",
                "1",
                "/rl",
                "LIMITED",
                "/f",
            ],
            timeout=12,
        )
        if p.returncode != 0:
            log.warning("schtasks create %s failed rc=%s err=%s", name, p.returncode, p.stderr)
            return False
        return True
    except Exception as exc:
        log.warning("schtasks create %s error: %s", name, exc)
        return False


def install_watchdog_task() -> bool:
    """Install both resume tasks. True if at least one is in place."""
    if os.name != "nt":
        return False
    command = _resume_command()
    ok_any = False
    for name in WATCHDOG_TASKS:
        if _create_task(name, command):
            ok_any = True
    return ok_any


def remove_watchdog_task() -> bool:
    if os.name != "nt":
        return True
    all_ok = True
    for name in WATCHDOG_TASKS:
        try:
            p = _run(["schtasks", "/delete", "/tn", name, "/f"], timeout=10)
            if p.returncode not in (0, 1):
                log.warning("schtasks delete %s rc=%s err=%s", name, p.returncode, p.stderr)
                all_ok = False
        except Exception as exc:
            log.warning("schtasks delete %s error: %s", name, exc)
            all_ok = False
    return all_ok


def _protect_marker(path: Path) -> None:
    """Light ACL on marker only (not session.json). Best-effort; never raises."""
    if os.name != "nt":
        return
    try:
        _run(["icacls", str(path), "/inheritance:r"], timeout=8)
        user = os.environ.get("USERNAME") or os.environ.get("USER") or ""
        if user:
            _run(["icacls", str(path), "/grant:r", f"{user}:F"], timeout=8)
        _run(["icacls", str(path), "/deny", "Everyone:(D)"], timeout=8)
    except Exception as exc:
        log.warning("marker acl failed: %s", exc)


def _unprotect_marker(path: Path) -> None:
    if os.name != "nt" or not path.exists():
        return
    try:
        _run(["icacls", str(path), "/reset"], timeout=8)
    except Exception:
        pass


def _mark_friction() -> None:
    try:
        STATE_DIR.mkdir(parents=True, exist_ok=True)
        FRICTION_MARKER.write_text(str(time.time() + FRICTION_SECONDS), encoding="utf-8")
        _protect_marker(FRICTION_MARKER)
    except Exception as exc:
        log.warning("friction mark failed: %s", exc)


def friction_active() -> bool:
    try:
        if not FRICTION_MARKER.exists():
            return False
        until = float(FRICTION_MARKER.read_text(encoding="utf-8").strip() or 0)
        if time.time() < until:
            return True
        _unprotect_marker(FRICTION_MARKER)
        FRICTION_MARKER.unlink(missing_ok=True)
        return False
    except Exception:
        return False


def clear_friction() -> None:
    try:
        _unprotect_marker(FRICTION_MARKER)
        FRICTION_MARKER.unlink(missing_ok=True)
    except Exception:
        pass


def _set_armed_marker(on: bool) -> None:
    try:
        STATE_DIR.mkdir(parents=True, exist_ok=True)
        if on:
            ARMED_MARKER.write_text("1", encoding="utf-8")
            _protect_marker(ARMED_MARKER)
        else:
            _unprotect_marker(ARMED_MARKER)
            ARMED_MARKER.unlink(missing_ok=True)
    except Exception as exc:
        log.warning("armed marker failed: %s", exc)


def was_armed() -> bool:
    return ARMED_MARKER.exists() or friction_active()


def session_wants_hard_guards(session: dict | None) -> bool:
    """Hard guards only when the user set an exit / emergency password for this session."""
    if not session:
        return False
    if session.get("pw_hash"):
        return True
    if session.get("exit_record"):
        return True
    return False


def arm_hard_session_guards(session: dict | None = None) -> bool:
    """Arm only when exit-password protection was chosen. No-op otherwise."""
    if os.name != "nt":
        return False
    if session is not None and not session_wants_hard_guards(session):
        return False
    if session is None and not (was_armed() or STATE_FILE.exists()):
        return False
    if was_armed() and session is not None:
        return True  # already armed this session — skip duplicate schtasks
    ok = install_watchdog_task()
    if ok:
        _set_armed_marker(True)
        _mark_friction()
    return ok


def disarm_hard_session_guards() -> bool:
    """Always safe: delete both tasks and clear markers."""
    task_ok = remove_watchdog_task()
    clear_friction()
    _set_armed_marker(False)
    return task_ok

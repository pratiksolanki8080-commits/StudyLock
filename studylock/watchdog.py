"""Windows hard-session guard: optional friction when exit-password protection is on.

Only arms when the session has an exit password (pw_hash / exit_record). Off by default.

Design (after audit fixes):
- Recovery outlives the process via a scheduled task only (no in-process watcher —
  that thread dies with the process and cannot relaunch after a hard kill).
- Do NOT ACL-lock the live session.json (the app must keep writing it).
- A friction marker file extends resume attempts for 10 minutes after a bypass
  window even if the journal was deleted.
- All setup/cleanup failures are logged; arm returns success/failure.
- Emergency Restore and unlock must call disarm to remove task + markers.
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

WATCHDOG_TASK = "StudyLockWatchdog"
FRICTION_MARKER = STATE_DIR / "watchdog.friction"
ARMED_MARKER = STATE_DIR / "watchdog.armed"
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


def install_watchdog_task() -> bool:
    """Minute task that relaunches StudyLock --resume while a session or friction is live.

    Returns True if schtasks reported success (exit code 0).
    """
    if os.name != "nt":
        return False
    command = _resume_command()
    try:
        p = _run(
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
                "LIMITED",
                "/f",
            ],
            timeout=12,
        )
        if p.returncode != 0:
            log.warning("schtasks create failed rc=%s out=%s err=%s", p.returncode, p.stdout, p.stderr)
            return False
        return True
    except Exception as exc:
        log.warning("schtasks create error: %s", exc)
        return False


def remove_watchdog_task() -> bool:
    if os.name != "nt":
        return True
    try:
        p = _run(["schtasks", "/delete", "/tn", WATCHDOG_TASK, "/f"], timeout=10)
        # 0 = deleted, non-zero often means task was already absent — treat as ok
        if p.returncode not in (0, 1):
            log.warning("schtasks delete rc=%s err=%s", p.returncode, p.stderr)
            return False
        return True
    except Exception as exc:
        log.warning("schtasks delete error: %s", exc)
        return False


def _mark_friction() -> None:
    try:
        STATE_DIR.mkdir(parents=True, exist_ok=True)
        FRICTION_MARKER.write_text(str(time.time() + FRICTION_SECONDS), encoding="utf-8")
    except Exception as exc:
        log.warning("friction mark failed: %s", exc)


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


def _set_armed_marker(on: bool) -> None:
    try:
        STATE_DIR.mkdir(parents=True, exist_ok=True)
        if on:
            ARMED_MARKER.write_text("1", encoding="utf-8")
        else:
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
    """Arm only when exit-password protection was chosen. No-op otherwise.

    Returns True if the scheduled task is in place (or already was). False if arm
    was required but the task could not be created.
    """
    if os.name != "nt":
        return False
    if session is not None and not session_wants_hard_guards(session):
        return False
    # Resume path without session: only re-arm if we previously armed this machine
    if session is None and not (was_armed() or STATE_FILE.exists()):
        return False
    if was_armed() and session is not None:
        # Already armed this session — avoid duplicate schtasks calls
        return True
    ok = install_watchdog_task()
    if ok:
        _set_armed_marker(True)
        # Seed friction window from arm time so a quick kill still gets ~10 min of resumes
        _mark_friction()
    return ok


def disarm_hard_session_guards() -> bool:
    """Always safe: delete task and clear markers. Returns True if fully cleaned."""
    task_ok = remove_watchdog_task()
    clear_friction()
    _set_armed_marker(False)
    return task_ok

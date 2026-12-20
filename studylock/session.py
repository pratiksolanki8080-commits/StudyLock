from __future__ import annotations

import datetime as dt
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

APP_NAME = "StudyLock"
STATE_DIR = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / APP_NAME
STATE_FILE = STATE_DIR / "session.json"
STATS_FILE = STATE_DIR / "stats.json"
PARKING_FILE = STATE_DIR / "parking_lot.json"
RECALLS_DIR = STATE_DIR / "recalls"
HOSTS_BACKUP = STATE_DIR / "hosts.backup"
STARTUP_DIR = Path(os.environ.get("APPDATA", str(Path.home()))) / (
    r"Microsoft\Windows\Start Menu\Programs\Startup"
)
STARTUP_BAT = STARTUP_DIR / "StudyLock_resume.bat"
TASK_NAME = "StudyLockResume"

HOSTS_PATH = Path(r"C:\Windows\System32\drivers\etc\hosts")
HOSTS_MARKER_BEGIN = "# BEGIN STUDYLOCK"
HOSTS_MARKER_END = "# END STUDYLOCK"


def load_session() -> dict | None:
    if not STATE_FILE.exists():
        return None
    try:
        data = json.loads(STATE_FILE.read_text(encoding="utf-8"))
        if not isinstance(data, dict) or ("end_unix" not in data and data.get("mode") != "flowtime"):
            return None
        return data
    except Exception:
        return None


def save_session(payload: dict) -> None:
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    STATE_FILE.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def clear_session() -> None:
    try:
        if STATE_FILE.exists():
            STATE_FILE.unlink()
    except Exception:
        pass


def adjust_phone_pause_for_resume(session: dict, now: float | None = None) -> bool:
    """
    Account for time spent powered off while the phone lock had paused the timer.

    A resumed session must pair the phone again before its timer continues. Returns
    True when a paused-session marker was present and handled.
    """
    if not session.get("phone_timer_paused"):
        return False

    current_time = time.time() if now is None else float(now)
    try:
        saved_at = float(session.get("phone_timer_saved_at") or 0.0)
    except (TypeError, ValueError):
        saved_at = 0.0

    if saved_at > 0:
        offline_pause = max(0.0, current_time - saved_at)
        if session.get("mode") == "flowtime":
            session["start_unix"] = float(session.get("start_unix") or current_time) + offline_pause
        else:
            session["end_unix"] = float(session.get("end_unix") or current_time) + offline_pause

    session["phone_timer_paused"] = False
    session["phone_timer_saved_at"] = None
    session["phone_lock_wait_on_resume"] = True
    return True


def install_startup() -> None:
    """Install elevated Task Scheduler resume task (falls back to Startup .bat if non-admin)."""
    exe = sys.executable
    script = str(Path(__file__).resolve().parent.parent / "studylock.py")
    if getattr(sys, "frozen", False):
        tr = f'"{exe}" --resume'
        fallback_line = f'@echo off\\r\\n"{exe}" --resume\\r\\n'
    else:
        tr = f'"{exe}" "{script}" --resume'
        fallback_line = f'@echo off\\r\\n"{exe}" "{script}" --resume\\r\\n'
    try:
        p = subprocess.run(
            [
                "schtasks",
                "/create",
                "/tn",
                TASK_NAME,
                "/tr",
                tr,
                "/sc",
                "ONLOGON",
                "/rl",
                "HIGHEST",
                "/f",
            ],
            capture_output=True,
            text=True,
            check=False,
            timeout=10,
        )
        if p.returncode == 0:
            # Remove legacy non-elevated .bat if present
            if STARTUP_BAT.exists():
                try:
                    STARTUP_BAT.unlink()
                except Exception:
                    pass
            return
    except Exception:
        pass

    try:
        STARTUP_DIR.mkdir(parents=True, exist_ok=True)
        line = f'@echo off\r\n"{exe}" "{script}" --resume\r\n'
        STARTUP_BAT.write_text(line, encoding="utf-8")
    except Exception:
        pass


def remove_startup() -> None:
    try:
        subprocess.run(
            ["schtasks", "/delete", "/tn", TASK_NAME, "/f"],
            capture_output=True,
            check=False,
            timeout=10,
        )
    except Exception:
        pass
    try:
        if STARTUP_BAT.exists():
            STARTUP_BAT.unlink()
    except Exception:
        pass


def apply_hosts_block(
    blocked_domains: list[str],
    extra_raw_lines: list[str] | None = None,
) -> tuple[bool, str]:
    """Redirect blocked domains to both 127.0.0.1 and ::1 (IPv4 + IPv6). Requires admin."""
    try:
        original = HOSTS_PATH.read_text(encoding="utf-8", errors="ignore")
    except PermissionError:
        return False, "Need administrator rights to block websites (hosts file)."
    except Exception as e:
        return False, f"Could not read hosts: {e}"

    STATE_DIR.mkdir(parents=True, exist_ok=True)
    if not HOSTS_BACKUP.exists():
        HOSTS_BACKUP.write_text(original, encoding="utf-8")

    cleaned = _strip_studylock_block(original)
    lines = [HOSTS_MARKER_BEGIN, "# Managed by StudyLock - do not edit by hand"]
    seen: set[str] = set()
    for d in blocked_domains:
        d = d.strip().lower().removeprefix("http://").removeprefix("https://").split("/")[0]
        if not d or d in seen:
            continue
        seen.add(d)
        lines.append(f"127.0.0.1 {d}")
        lines.append(f"::1 {d}")
        if not d.startswith("www."):
            lines.append(f"127.0.0.1 www.{d}")
            lines.append(f"::1 www.{d}")
    if extra_raw_lines:
        lines.extend(extra_raw_lines)
    lines.append(HOSTS_MARKER_END)
    block = "\n".join(lines) + "\n"
    new_content = cleaned.rstrip() + "\n\n" + block
    try:
        HOSTS_PATH.write_text(new_content, encoding="utf-8")
    except PermissionError:
        return False, "Need administrator rights to write hosts file."
    except Exception as e:
        return False, f"Could not write hosts: {e}"

    try:
        subprocess.run(["ipconfig", "/flushdns"], capture_output=True, check=False)
    except Exception:
        pass
    return True, "Website blocks applied."


def remove_hosts_block() -> None:
    try:
        original = HOSTS_PATH.read_text(encoding="utf-8", errors="ignore")
        cleaned = _strip_studylock_block(original)
        HOSTS_PATH.write_text(cleaned.rstrip() + "\n", encoding="utf-8")
        subprocess.run(["ipconfig", "/flushdns"], capture_output=True, check=False)
    except Exception:
        pass


def _strip_studylock_block(text: str) -> str:
    out: list[str] = []
    skipping = False
    for line in text.splitlines():
        if line.strip() == HOSTS_MARKER_BEGIN:
            skipping = True
            continue
        if line.strip() == HOSTS_MARKER_END:
            skipping = False
            continue
        if not skipping:
            out.append(line)
    return "\n".join(out)


def _current_week_key() -> str:
    iso = dt.date.today().isocalendar()
    return f"{iso.year}-W{iso.week:02d}"


def load_stats() -> dict:
    week = _current_week_key()
    default = {"week": week, "weekly_minutes": 0, "sessions_held": 0, "relapse_log": []}
    if not STATS_FILE.exists():
        return default
    try:
        data = json.loads(STATS_FILE.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            return default
        if data.get("week") != week:
            data["week"] = week
            data["weekly_minutes"] = 0
            data["sessions_held"] = 0
        data.setdefault("relapse_log", [])
        return data
    except Exception:
        return default


def record_session_stats(
    minutes: int,
    held: bool,
    urge_count: int = 0,
    reason_tag: str = "",
) -> dict:
    """Preserve weekly protected minutes even when a block ends early (no shame reset)."""
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    stats = load_stats()
    stats["weekly_minutes"] = int(stats.get("weekly_minutes", 0)) + max(0, int(minutes))
    if held:
        stats["sessions_held"] = int(stats.get("sessions_held", 0)) + 1
    else:
        log = list(stats.get("relapse_log") or [])
        log.append(
            {
                "at": dt.datetime.now().isoformat(timespec="minutes"),
                "minutes": max(0, int(minutes)),
                "urges": int(urge_count),
                "reason": reason_tag or "Unspecified",
            }
        )
        stats["relapse_log"] = log[-30:]
    try:
        STATS_FILE.write_text(json.dumps(stats, indent=2), encoding="utf-8")
    except Exception:
        pass
    return stats


def save_recall_note(block_name: str, text: str) -> Path | None:
    """Save 2-minute active recall brain dump as a dated Markdown file."""
    cleaned = text.strip()
    if not cleaned:
        return None
    try:
        RECALLS_DIR.mkdir(parents=True, exist_ok=True)
        now = dt.datetime.now()
        slug = re.sub(r"[^a-zA-Z0-9_-]+", "_", block_name.strip() or "study")[:40].strip("_") or "study"
        path = RECALLS_DIR / f"{now.strftime('%Y-%m-%d_%H%M')}_{slug}.md"
        md = f"# Active Recall: {block_name or 'Study block'}\n\n- Date: {now.strftime('%Y-%m-%d %H:%M')}\n\n{cleaned}\n"
        path.write_text(md, encoding="utf-8")
        return path
    except Exception:
        return None


def save_parking_lot(items: list[str]) -> None:
    try:
        STATE_DIR.mkdir(parents=True, exist_ok=True)
        PARKING_FILE.write_text(json.dumps(items, indent=2), encoding="utf-8")
    except Exception:
        pass


def load_parking_lot() -> list[str]:
    if not PARKING_FILE.exists():
        return []
    try:
        data = json.loads(PARKING_FILE.read_text(encoding="utf-8"))
        return [str(x) for x in data if str(x).strip()] if isinstance(data, list) else []
    except Exception:
        return []


def clear_parking_lot() -> None:
    try:
        if PARKING_FILE.exists():
            PARKING_FILE.unlink()
    except Exception:
        pass

from __future__ import annotations

import datetime as dt
import json
import os
import re
import secrets
import subprocess
import sys
import time
import uuid
from pathlib import Path

from studylock.process_utils import hidden_subprocess_kwargs
from studylock.recovery_files import write_record

APP_NAME = "StudyLock"
STATE_DIR = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / APP_NAME
STATE_FILE = STATE_DIR / "session.json"
STATS_FILE = STATE_DIR / "stats.json"
PARKING_FILE = STATE_DIR / "parking_lot.json"
RECALLS_DIR = STATE_DIR / "recalls"
REVIEW_QUEUE_FILE = STATE_DIR / "review_queue.json"
REVIEW_INTERVAL_DAYS = (1, 3, 7, 14)
HOSTS_BACKUP = STATE_DIR / "hosts.backup"
STARTUP_DIR = Path(os.environ.get("APPDATA", str(Path.home()))) / (
    r"Microsoft\Windows\Start Menu\Programs\Startup"
)
STARTUP_BAT = STARTUP_DIR / "StudyLock_resume.bat"
STARTUP_VBS = STARTUP_DIR / "StudyLock_resume.vbs"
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
    write_record(STATE_FILE, json.dumps(payload, indent=2).encode("utf-8"), replace=True)


def clear_session() -> None:
    try:
        if STATE_FILE.exists():
            STATE_FILE.unlink()
    except Exception:
        pass


def ensure_phone_pairing_token(session: dict) -> str:
    """One secret per saved focus session, never one per process."""
    token = session.get("phone_pairing_token")
    if not isinstance(token, str) or not re.fullmatch(r"[0-9a-f]{32}", token):
        token = secrets.token_hex(16)
        session["phone_pairing_token"] = token
    return token


def adjust_phone_pause_for_resume(session: dict, now: float | None = None) -> bool:
    """
    Account for time spent powered off while the phone lock had paused the timer.

    A resumed session waits for the original phone to reconnect before continuing. Returns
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


def _resume_executable() -> str:
    """Prefer pythonw for source installs so login resume never flashes a console."""
    if getattr(sys, "frozen", False):
        return sys.executable
    executable = Path(sys.executable)
    if executable.name.casefold() in ("python.exe", "python3.exe"):
        pythonw = executable.with_name("pythonw.exe")
        if pythonw.exists():
            return str(pythonw)
    return sys.executable


def _startup_vbs(command: str) -> str:
    """Return a WSH script that launches a command hidden, without a .bat/CMD window."""
    escaped = command.replace('"', '""')
    return (
        'Set WshShell = CreateObject("WScript.Shell")\r\n'
        f'WshShell.Run "{escaped}", 0, False\r\n'
    )


def install_startup() -> None:
    """Install Task Scheduler resume; use a hidden WSH fallback if scheduler creation fails."""
    exe = _resume_executable()
    script = str(Path(__file__).resolve().parent.parent / "studylock.py")
    command = f'"{exe}" --resume' if getattr(sys, "frozen", False) else f'"{exe}" "{script}" --resume'
    try:
        p = subprocess.run(
            [
                "schtasks",
                "/create",
                "/tn",
                TASK_NAME,
                "/tr",
                command,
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
            **hidden_subprocess_kwargs(),
        )
        if p.returncode == 0:
            for legacy_path in (STARTUP_BAT, STARTUP_VBS):
                try:
                    legacy_path.unlink(missing_ok=True)
                except Exception:
                    pass
            return
    except Exception:
        pass

    try:
        STARTUP_DIR.mkdir(parents=True, exist_ok=True)
        STARTUP_VBS.write_text(_startup_vbs(command), encoding="utf-8")
        # Remove any older batch fallback so it cannot flash CMD at sign-in.
        STARTUP_BAT.unlink(missing_ok=True)
    except Exception:
        pass


def remove_startup() -> None:
    try:
        subprocess.run(
            ["schtasks", "/delete", "/tn", TASK_NAME, "/f"],
            capture_output=True,
            check=False,
            timeout=10,
            **hidden_subprocess_kwargs(),
        )
    except Exception:
        pass
    for startup_file in (STARTUP_BAT, STARTUP_VBS):
        try:
            startup_file.unlink(missing_ok=True)
        except Exception:
            pass


def apply_hosts_block(
    blocked_domains: list[str],
    extra_raw_lines: list[str] | None = None,
) -> tuple[bool, str]:
    """Redirect blocked domains to both 127.0.0.1 and ::1 (IPv4 + IPv6). Requires admin."""
    try:
        original = HOSTS_PATH.read_bytes().decode("utf-8", errors="surrogateescape")
    except PermissionError:
        return False, "Need administrator rights to block websites (hosts file)."
    except Exception as e:
        return False, f"Could not read hosts: {e}"

    try:
        cleaned = _strip_studylock_block(original)
        STATE_DIR.mkdir(parents=True, exist_ok=True)
        if not HOSTS_BACKUP.exists():
            write_record(HOSTS_BACKUP, original.encode("utf-8", errors="surrogateescape"))
    except (OSError, ValueError) as exc:
        return False, f"Hosts unchanged: {exc}"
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
    new_content = cleaned + ("" if not cleaned or cleaned.endswith("\n") else "\n") + block
    try:
        HOSTS_PATH.write_bytes(new_content.encode("utf-8", errors="surrogateescape"))
    except PermissionError:
        return False, "Need administrator rights to write hosts file."
    except Exception as e:
        return False, f"Could not write hosts: {e}"

    try:
        subprocess.run(["ipconfig", "/flushdns"], timeout=8, capture_output=True, check=False, **hidden_subprocess_kwargs())
    except Exception:
        pass
    return True, "Website blocks applied."


def remove_hosts_block() -> bool:
    try:
        original = HOSTS_PATH.read_bytes().decode("utf-8", errors="surrogateescape")
        cleaned = _strip_studylock_block(original)
        if cleaned == original:
            return True
        HOSTS_PATH.write_bytes(cleaned.encode("utf-8", errors="surrogateescape"))
    except (OSError, ValueError):
        return False
    try:
        subprocess.run(["ipconfig", "/flushdns"], timeout=8, capture_output=True, check=False, **hidden_subprocess_kwargs())
    except (OSError, subprocess.TimeoutExpired):
        pass
    return True


def _strip_studylock_block(text: str) -> str:
    lines = text.splitlines(keepends=True)
    starts = [i for i, line in enumerate(lines) if line.strip() == HOSTS_MARKER_BEGIN]
    ends = [i for i, line in enumerate(lines) if line.strip() == HOSTS_MARKER_END]
    if not starts and not ends:
        return text
    if len(starts) != 1 or len(ends) != 1 or starts[0] >= ends[0]:
        raise ValueError("Hosts markers are incomplete or duplicated. Inspect the file before retrying.")
    return "".join(lines[:starts[0]] + lines[ends[0]+1:])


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


def _read_review_queue() -> list[dict]:
    try:
        data = json.loads(REVIEW_QUEUE_FILE.read_text(encoding="utf-8"))
        return [item for item in data if isinstance(item, dict)] if isinstance(data, list) else []
    except (OSError, ValueError, TypeError):
        return []


def _write_review_queue(items: list[dict]) -> None:
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    temp = REVIEW_QUEUE_FILE.with_suffix(".tmp")
    temp.write_text(json.dumps(items, indent=2), encoding="utf-8")
    temp.replace(REVIEW_QUEUE_FILE)


def schedule_recall_reviews(
    block_name: str,
    note_path: str | Path,
    *,
    now: dt.datetime | None = None,
) -> dict | None:
    """Schedule self-tests at 1, 3, 7 and 14-day intervals after an active-recall note."""
    note = Path(note_path)
    if not note.exists():
        return None
    created = now or dt.datetime.now()
    task = {
        "id": uuid.uuid4().hex,
        "topic": (block_name or "Study block").strip() or "Study block",
        "note_path": str(note),
        "created_at": created.isoformat(timespec="minutes"),
        "due_date": (created.date() + dt.timedelta(days=REVIEW_INTERVAL_DAYS[0])).isoformat(),
        "stage": 0,
        "review_count": 0,
        "status": "active",
    }
    try:
        items = _read_review_queue()
        items.append(task)
        _write_review_queue(items[-500:])
        return task
    except OSError:
        return None


def load_review_queue(*, today: dt.date | None = None) -> dict[str, list[dict]]:
    """Return due, upcoming and mastered review tasks for the local Review Planner."""
    current = today or dt.date.today()
    due: list[dict] = []
    upcoming: list[dict] = []
    mastered: list[dict] = []
    for item in _read_review_queue():
        status = item.get("status", "active")
        if status == "mastered":
            mastered.append(item)
            continue
        if status != "active":
            continue
        try:
            due_date = dt.date.fromisoformat(str(item.get("due_date", "")))
        except ValueError:
            due.append(item)
            continue
        (due if due_date <= current else upcoming).append(item)
    due.sort(key=lambda x: (str(x.get("due_date", "")), str(x.get("topic", "")).lower()))
    upcoming.sort(key=lambda x: (str(x.get("due_date", "")), str(x.get("topic", "")).lower()))
    mastered.sort(key=lambda x: str(x.get("topic", "")).lower())
    return {"due": due, "upcoming": upcoming, "mastered": mastered}


def record_review_result(
    review_id: str,
    remembered: bool,
    *,
    now: dt.datetime | None = None,
) -> dict | None:
    """Advance a successful recall interval or bring a difficult topic back tomorrow."""
    if not review_id:
        return None
    current = now or dt.datetime.now()
    items = _read_review_queue()
    for item in items:
        if item.get("id") != review_id or item.get("status", "active") != "active":
            continue
        item["review_count"] = int(item.get("review_count", 0)) + 1
        item["last_reviewed_at"] = current.isoformat(timespec="minutes")
        item["last_result"] = "remembered" if remembered else "needs-practice"
        if remembered:
            next_stage = int(item.get("stage", 0)) + 1
            if next_stage >= len(REVIEW_INTERVAL_DAYS):
                item["stage"] = next_stage
                item["status"] = "mastered"
                item["mastered_at"] = current.isoformat(timespec="minutes")
            else:
                item["stage"] = next_stage
                item["due_date"] = (
                    current.date() + dt.timedelta(days=REVIEW_INTERVAL_DAYS[next_stage])
                ).isoformat()
        else:
            item["stage"] = 0
            item["due_date"] = (
                current.date() + dt.timedelta(days=REVIEW_INTERVAL_DAYS[0])
            ).isoformat()
        try:
            _write_review_queue(items)
        except OSError:
            return None
        return item
    return None


def save_recall_note(block_name: str, text: str) -> Path | None:
    """Save an active-recall brain dump and queue spaced self-tests."""
    cleaned = text.strip()
    if not cleaned:
        return None
    try:
        RECALLS_DIR.mkdir(parents=True, exist_ok=True)
        now = dt.datetime.now()
        slug = re.sub(r"[^a-zA-Z0-9_-]+", "_", block_name.strip() or "study")[:40].strip("_") or "study"
        path = RECALLS_DIR / f"{now.strftime('%Y-%m-%d_%H%M%S')}_{slug}.md"
        md = f"# Active Recall: {block_name or 'Study block'}\n\n- Date: {now.strftime('%Y-%m-%d %H:%M')}\n\n{cleaned}\n"
        path.write_text(md, encoding="utf-8")
        schedule_recall_reviews(block_name, path, now=now)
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

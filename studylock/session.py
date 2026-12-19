from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

APP_NAME = "StudyLock"
STATE_DIR = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / APP_NAME
STATE_FILE = STATE_DIR / "session.json"
HOSTS_BACKUP = STATE_DIR / "hosts.backup"
STARTUP_DIR = Path(os.environ.get("APPDATA", str(Path.home()))) / (
    r"Microsoft\Windows\Start Menu\Programs\Startup"
)
STARTUP_BAT = STARTUP_DIR / "StudyLock_resume.bat"

HOSTS_PATH = Path(r"C:\Windows\System32\drivers\etc\hosts")
HOSTS_MARKER_BEGIN = "# BEGIN STUDYLOCK"
HOSTS_MARKER_END = "# END STUDYLOCK"


def load_session() -> dict | None:
    if not STATE_FILE.exists():
        return None
    try:
        data = json.loads(STATE_FILE.read_text(encoding="utf-8"))
        if not isinstance(data, dict) or "end_unix" not in data:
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


def install_startup() -> None:
    try:
        STARTUP_DIR.mkdir(parents=True, exist_ok=True)
        exe = sys.executable
        script = str(Path(__file__).resolve().parent.parent / "studylock.py")
        line = f'@echo off\r\n\"{exe}\" \"{script}\" --resume\r\n'
        STARTUP_BAT.write_text(line, encoding="utf-8")
    except Exception:
        pass


def remove_startup() -> None:
    try:
        if STARTUP_BAT.exists():
            STARTUP_BAT.unlink()
    except Exception:
        pass


def apply_hosts_block(blocked_domains: list[str]) -> tuple[bool, str]:
    """
    Redirect blocked domains to 127.0.0.1 inside a marked hosts section.
    Requires admin. Returns (ok, message).
    """
    try:
        original = HOSTS_PATH.read_text(encoding="utf-8", errors="ignore")
    except PermissionError:
        return False, "Need administrator rights to block websites (hosts file)."
    except Exception as e:
        return False, f"Could not read hosts: {e}"

    STATE_DIR.mkdir(parents=True, exist_ok=True)
    if not HOSTS_BACKUP.exists():
        HOSTS_BACKUP.write_text(original, encoding="utf-8")

    # Strip previous StudyLock block
    cleaned = _strip_studylock_block(original)

    lines = [HOSTS_MARKER_BEGIN, "# Managed by StudyLock — do not edit by hand"]
    seen: set[str] = set()
    for d in blocked_domains:
        d = d.strip().lower().removeprefix("http://").removeprefix("https://").split("/")[0]
        if not d or d in seen:
            continue
        seen.add(d)
        lines.append(f"127.0.0.1 {d}")
        if not d.startswith("www."):
            lines.append(f"127.0.0.1 www.{d}")
    lines.append(HOSTS_MARKER_END)
    block = "\n".join(lines) + "\n"

    new_content = cleaned.rstrip() + "\n\n" + block
    try:
        HOSTS_PATH.write_text(new_content, encoding="utf-8")
    except PermissionError:
        return False, "Need administrator rights to write hosts file."
    except Exception as e:
        return False, f"Could not write hosts: {e}"

    # Flush DNS cache best-effort
    try:
        import subprocess

        subprocess.run(["ipconfig", "/flushdns"], capture_output=True, check=False)
    except Exception:
        pass

    return True, "Website blocks applied."


def remove_hosts_block() -> None:
    try:
        original = HOSTS_PATH.read_text(encoding="utf-8", errors="ignore")
        cleaned = _strip_studylock_block(original)
        HOSTS_PATH.write_text(cleaned.rstrip() + "\n", encoding="utf-8")
        import subprocess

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

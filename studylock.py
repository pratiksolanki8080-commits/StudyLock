"""
StudyLock — behavioral focus lock with binaural audio, custom domain/keyword blocking,
Flowtime, 5-min warmup, active recall, Consolidation Rest, and 3-layer Phone Lock.
Kept light: heavy modules load only when needed.
"""

from __future__ import annotations

import os
import sys
import tempfile

# Resolve all module-level state paths inside the sandbox before importing StudyLock.
if __name__ == "__main__" and "--demo" in sys.argv and "--resume" not in sys.argv:
    with tempfile.TemporaryDirectory(prefix="studylock-preview-") as workspace:
        os.environ.update(LOCALAPPDATA=workspace, APPDATA=workspace, STUDYLOCK_DEMO_MODE="1")
        from studylock.wrapped import seed_demo
        from studylock.pro_ui import run_desktop
        seed_demo()
        run_desktop()
    raise SystemExit(0)

import time
import math
import tkinter as tk
from tkinter import messagebox

from studylock.adult_blocklist import ADULT_DOMAINS
from studylock.daily_plan import record_daily_session
from studylock.guard import SessionGuard
from studylock import instance
from studylock.network import (
    DEFAULT_VPN_PROCESSES,
    PROXY_PORT,
    PROXY_BACKUP,
    DNS_BACKUP,
    SAFESEARCH_HOST_LINES,
    AllowlistProxy,
    apply_family_dns,
    restore_all_network,
)
from studylock.overlay import StudyOverlay, hash_pw
from studylock.phone_lock import (
    DEFAULT_ANDROID_SOCIAL_PACKAGES,
    PHONE_PORT,
    AdbPhoneBlocker,
    PhoneLockServer,
)
from studylock.session import (
    STATE_FILE,
    adjust_phone_pause_for_resume,
    apply_hosts_block,
    clear_parking_lot,
    clear_session,
    install_startup,
    load_session,
    load_stats,
    remove_hosts_block,
    remove_startup,
    save_session,
)
from studylock.sounds import AUDIO_PRESETS, is_binaural_preset, pause_media, stop_sounds
from studylock.watchdog import arm_hard_session_guards, disarm_hard_session_guards

_PROXY: AllowlistProxy | None = None
_GUARD: SessionGuard | None = None
_PHONE_SERVER: PhoneLockServer | None = None
_ADB_BLOCKER: AdbPhoneBlocker | None = None

DEFAULT_MINUTES = 90
DEFAULT_DISTRACTORS = [
    "youtube.com",
    "youtu.be",
    "twitter.com",
    "x.com",
    "instagram.com",
    "facebook.com",
    "reddit.com",
    "tiktok.com",
    "netflix.com",
    "twitch.tv",
    "discord.com",
]


def unlock_cleanup(held: bool = True, parking_lot: list[str] | None = None) -> None:
    global _PROXY, _GUARD, _PHONE_SERVER, _ADB_BLOCKER
    try:
        stop_sounds()
    except Exception:
        pass  # Audio errors must never prevent network cleanup.
    if _GUARD:
        try:
            _GUARD.stop()
        except Exception:
            pass
        _GUARD = None
    if _ADB_BLOCKER:
        try:
            _ADB_BLOCKER.stop()
        except Exception:
            pass
        _ADB_BLOCKER = None
    if _PHONE_SERVER:
        try:
            _PHONE_SERVER.mark_ended(held=held, parking_lot=parking_lot)
            _PHONE_SERVER.stop()
        except Exception:
            pass
        _PHONE_SERVER = None
    if _PROXY:
        try:
            _PROXY.stop()
        except Exception:
            pass
        _PROXY = None
    try:
        restore_all_network()
    except Exception:
        pass
    hosts_ok = remove_hosts_block()
    try:
        disarm_hard_session_guards()
    except Exception:
        pass
    clear_session()
    clear_parking_lot()
    if hosts_ok is False or DNS_BACKUP.exists() or PROXY_BACKUP.exists():
        messagebox.showwarning("Recovery needs attention",
            "Network restoration could not be confirmed. Keep the StudyLock backups. "
            "Close StudyLock and run StudyLock Emergency Restore from Start or the portable recovery folder.")
    else:
        remove_startup()


def start_lock_session(session: dict, *, network_preapplied: bool = False) -> None:
    try:
        try:
            arm_hard_session_guards()
        except Exception:
            pass
        _run_session(session, network_preapplied=network_preapplied)
    except Exception as exc:
        unlock_cleanup(held=False, parking_lot=session.get("parking_lot") or [])
        messagebox.showerror("Session interrupted", f"Network recovery was attempted.\n{exc}")

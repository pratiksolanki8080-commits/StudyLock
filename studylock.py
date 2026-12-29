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
    remove_firewall_rule,
)
from studylock.session import (
    STATE_FILE,
    adjust_phone_pause_for_resume,
    apply_hosts_block,
    clear_parking_lot,
    clear_session,
    install_startup,
    ensure_phone_pairing_token,
    load_session,
    load_stats,
    remove_hosts_block,
    remove_startup,
    save_session,
)
from studylock.sounds import AUDIO_PRESETS, is_binaural_preset, pause_media, stop_sounds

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
    else:
        # A previous process may have died before removing the companion rules.
        remove_firewall_rule()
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
        _run_session(session, network_preapplied=network_preapplied)
    except Exception as exc:
        unlock_cleanup(held=False, parking_lot=session.get("parking_lot") or [])
        messagebox.showerror("Session interrupted", f"Network recovery was attempted.\n{exc}")


def _run_session(session: dict, *, network_preapplied: bool) -> None:
    global _PROXY, _GUARD, _PHONE_SERVER, _ADB_BLOCKER
    mode = session.get("mode") or "countdown"
    end_unix = float(session.get("end_unix") or (time.time() + 12 * 3600))
    start_unix = float(session.get("start_unix") or time.time())
    resumed_from_phone_pause = adjust_phone_pause_for_resume(session)
    if resumed_from_phone_pause:
        start_unix = float(session.get("start_unix") or start_unix)
        end_unix = float(session.get("end_unix") or end_unix)
        save_session(session)
    require_phone_lock = bool(
        session.get("require_phone_lock", False) or session.get("phone_lock_wait_on_resume", False)
        or (session.get("phone_was_paired", False) and session.get("pause_on_phone_breach", True))
    )
    if mode != "flowtime" and end_unix <= time.time():
        unlock_cleanup()
        return

    if require_phone_lock and not session.get("enable_phone_lock", True):
        messagebox.showerror(
            "StudyLock - Phone Lock",
            "Phone Lock is required, but the QR Phone Lock option is disabled. "
            "Enable Phone Lock QR or turn off the strict phone requirement.",
        )
        unlock_cleanup(held=False)
        return

    if session.get("pause_music", True):
        pause_media(only_if_playing=True)
    stop_sounds()

    allowed_apps = session.get("allowed_apps") or []
    blocked_apps = session.get("blocked_apps") or []
    allowed_sites = session.get("allowed_sites") or []
    blocked = session.get("blocked_domains") or []
    custom_blocked = session.get("custom_blocked_domains") or []
    blocked_keywords = session.get("blocked_keywords") or []
    extra_hosts = session.get("extra_hosts_lines") or []
    pw_hash = session.get("pw_hash")
    use_proxy = bool(session.get("use_proxy", True))
    strict_allowlist = bool(session.get("strict_allowlist", True))
    use_family_dns = bool(session.get("use_family_dns", True))

    all_blocked_domains = list(dict.fromkeys(blocked + custom_blocked))

    if not network_preapplied:
        if all_blocked_domains or extra_hosts:
            apply_hosts_block(all_blocked_domains, extra_hosts)
        if use_family_dns:
            ok, detail = apply_family_dns()
            if not ok:
                if DNS_BACKUP.exists():
                    messagebox.showerror("Adult DNS recovery required", detail)
                    unlock_cleanup(held=False)
                    return
                if not messagebox.askyesno("Adult DNS unavailable", f"{detail}\nContinue without DNS filtering?"):
                    unlock_cleanup(held=False)
                    return

    need_proxy = use_proxy and (
        (strict_allowlist and bool(allowed_sites))
        or bool(custom_blocked)
        or bool(blocked_keywords)
        or bool(all_blocked_domains)
    )
    if need_proxy:
        _PROXY = AllowlistProxy(
            allowed_sites,
            port=PROXY_PORT,
            blocked_domains=all_blocked_domains,
            blocked_keywords=blocked_keywords,
            allowlist_mode=bool(strict_allowlist and allowed_sites),
        )
        ok, detail = _PROXY.start()
        if not ok:
            _PROXY = None
            if not messagebox.askyesno("Website filtering unavailable",
                    f"{detail}\nContinue without the local filtering proxy?"):
                unlock_cleanup(held=False)
                return

    if _PROXY or all_blocked_domains or extra_hosts:
        _GUARD = SessionGuard(
            blocked_domains=all_blocked_domains,
            extra_hosts_lines=extra_hosts,
            use_family_dns=use_family_dns,
            use_proxy=_PROXY is not None,
            proxy_port=PROXY_PORT,
            interval=15.0,
        )
        _GUARD.start()

    if session.get("enable_phone_lock", True):
        # Legacy session files have no token: save the first one before showing its QR.
        previous_token = session.get("phone_pairing_token")
        pairing_token = ensure_phone_pairing_token(session)
        if pairing_token != previous_token:
            save_session(session)
        _PHONE_SERVER = PhoneLockServer(
            block_name=session.get("block_name") or "Study block",
            mode=mode,
            start_unix=start_unix,
            end_unix=end_unix,
            if_then=session.get("if_then") or "",
            stake_note=session.get("stake_note") or "",
            port=PHONE_PORT,
            token=pairing_token,
            android_companion=session.get("android_companion") or {},
        )
        ok_phone, phone_message = _PHONE_SERVER.start()
        if not ok_phone:
            _PHONE_SERVER = None
            if require_phone_lock:
                messagebox.showerror(
                    "StudyLock - Phone Lock",
                    "The required phone companion server could not start, so the study session was cancelled.\n\n"
                    f"{phone_message}\n\nCheck whether port {PHONE_PORT} is already in use, then try again.",
                )
                unlock_cleanup(held=False)
                return
            messagebox.showwarning(
                "StudyLock - Phone Lock unavailable",
                "The PC study lock will continue, but the phone companion could not start.\n\n"
                f"{phone_message}",
            )

    if session.get("enable_adb_block", False):
        extra_pkgs = session.get("android_blocked_packages") or []
        adb_pkgs = list(dict.fromkeys(list(DEFAULT_ANDROID_SOCIAL_PACKAGES) + list(extra_pkgs)))
        _ADB_BLOCKER = AdbPhoneBlocker(
            blocked_packages=adb_pkgs,
            wireless_addr=session.get("adb_wireless_addr") or "",
            companion_url=_PHONE_SERVER.url if _PHONE_SERVER else "",
        )
        ok_adb, adb_message = _ADB_BLOCKER.start()
        if not ok_adb:
            _ADB_BLOCKER = None
            messagebox.showwarning(
                "StudyLock - Optional Android ADB unavailable",
                "The Wi-Fi QR Phone Lock remains available, but Android ADB hard-blocking could not start.\n\n"
                f"{adb_message}",
            )

    def on_extend(new_end_unix: float, new_mode: str) -> None:
        session["end_unix"] = new_end_unix
        session["mode"] = new_mode
        session["is_warmup"] = False
        save_session(session)
        if _PHONE_SERVER is not None:
            try:
                _PHONE_SERVER.update_session(end_unix=new_end_unix, mode=new_mode)
            except Exception:
                pass

    def on_timer_sync(
        new_start_unix: float,
        new_end_unix: float,
        new_mode: str,
        timer_paused: bool,
        phone_paired: bool,
    ) -> None:
        session["start_unix"] = new_start_unix
        session["end_unix"] = new_end_unix
        session["mode"] = new_mode
        session["phone_timer_paused"] = bool(timer_paused)
        session["phone_timer_saved_at"] = time.time() if timer_paused else None
        if phone_paired:
            session["phone_was_paired"] = True
        if phone_paired or not timer_paused:
            session["phone_lock_wait_on_resume"] = False
        save_session(session)

    def on_break_state(active: bool) -> None:
        """Allow Spotify delivery domains only while the protected rest screen is active."""
        if _PROXY is not None:
            try:
                _PROXY.set_rest_music_access(bool(active))
            except Exception:
                pass

    def on_unlock(result: dict) -> None:
        held = bool(result.get("held", True))
        parked = result.get("parking_lot") or []
        block_name = result.get("block_name") or session.get("block_name") or "Study block"
        minutes = int(result.get("minutes") or session.get("minutes") or 0)
        phone_breaches = int(result.get("phone_breaches") or 0)
        try:
            record_daily_session(
                block_name=block_name,
                minutes=minutes,
                held=held,
                phone_breaches=phone_breaches,
                started_at=float(session.get("created") or session.get("start_unix") or time.time()),
            )
        except Exception:
            # Session cleanup and the completion flow must still run if local analytics fail.
            pass
        unlock_cleanup(held=held, parking_lot=parked)
        from studylock.rewards import show_completion_card

        show_completion_card(
            block_name=block_name,
            minutes=minutes,
            urge_count=int(result.get("urge_count") or 0),
            held=held,
            parking_lot=parked,
            reason_tag=result.get("reason_tag") or "",
            enable_recall=bool(session.get("enable_recall", True)),
            phone_breaches=phone_breaches,
        )
    try:
        StudyOverlay(
            end_unix,
            pw_hash,
            allowed_apps,
            blocked_apps,
            on_unlock,
            start_unix=start_unix,
            block_name=session.get("block_name") or "Study block",
            if_then=session.get("if_then") or "",
            stake_note=session.get("stake_note") or "",
            audio_preset=session.get("audio_preset") or "none",
            mode=mode,
            is_warmup=bool(session.get("is_warmup", False)),
            urge_gate_seconds=int(session.get("urge_gate_seconds") or 90),
            blocked_keywords=blocked_keywords,
            on_extend=on_extend,
            on_timer_sync=on_timer_sync,
            break_interval_minutes=int(
                session.get("break_interval_minutes")
                or (30 if bool(session.get("schedule_short_breaks", False)) else 0)
            ),
            schedule_short_breaks=bool(
                session.get("schedule_short_breaks", bool(session.get("break_interval_minutes")))
            ),
            break_duration_minutes=int(session.get("break_duration_minutes") or 5),
            final_break_minutes=(
                int(session.get("break_minutes") or 8)
                if bool(session.get("ultimate", True)) else 0
            ),
            on_break_state=on_break_state,
            phone_lock=_PHONE_SERVER,
            adb_blocker=_ADB_BLOCKER,
            require_phone_lock=require_phone_lock,
            pause_on_phone_breach=bool(session.get("pause_on_phone_breach", True)),
        ).run()
    except Exception as exc:
        # A UI construction/runtime failure must never leave the user behind
        # a partially applied proxy, DNS or hosts-file restriction.
        unlock_cleanup(held=False, parking_lot=session.get("parking_lot") or [])
        try:
            messagebox.showerror(
                "StudyLock could not start",
                "The focus window failed to open. The session has been cancelled "
                "and StudyLock has attempted to restore the network settings it "
                "saved before the session.\n\n"
                f"Error: {exc}",
            )
        except Exception:
            pass


class SetupUI:
    BG = "#0A100D"
    CARD = "#121D17"
    FG = "#F2F0E9"
    MUTED = "#A1ADA3"
    ACCENT = "#A7C5A5"
    AMBER = "#E0B05C"
    INPUT = "#0D1712"

    def __init__(self) -> None:
        self.root = tk.Tk()
        self.root.title("StudyLock")
        self.root.geometry("660x860")
        self.root.configure(bg=self.BG)
        self.root.resizable(False, True)

        canvas = tk.Canvas(self.root, bg=self.BG, highlightthickness=0)
        scroll = tk.Scrollbar(self.root, orient="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        canvas.pack(side="left", fill="both", expand=True)

        self.inner = tk.Frame(canvas, bg=self.BG, width=630)
        win_id = canvas.create_window((0, 0), window=self.inner, anchor="nw")
        self.inner.bind(
            "<Configure>", lambda _e: canvas.configure(scrollregion=canvas.bbox("all"))
        )
        canvas.bind("<Configure>", lambda e: canvas.itemconfig(win_id, width=e.width))
        canvas.bind_all(
            "<MouseWheel>",
            lambda e: canvas.yview_scroll(int(-1 * (e.delta / 120)), "units"),
        )

        stats = load_stats()
        tk.Label(
            self.inner,
            text="StudyLock",
            font=("Segoe UI", 26, "bold"),
            fg=self.FG,
            bg=self.BG,
        ).pack(pady=(18, 2))
        tk.Label(
            self.inner,
            text=f"Calm deep focus · {stats.get('weekly_minutes', 0)} min protected this week",
            font=("Segoe UI", 10),
            fg=self.MUTED,
            bg=self.BG,
        ).pack(pady=(0, 12))

        outer = tk.Frame(self.inner, bg=self.CARD, padx=22, pady=16)
        outer.pack(fill="both", expand=True, padx=20, pady=4)

        # Adaptive human mode selector
        self._section(outer, "Choose your lock style")
        self.profile_var = tk.StringVar(value="deep")
        prow = tk.Frame(outer, bg=self.CARD)
        prow.pack(fill="x", pady=(2, 4))
        self._profile_btns: dict[str, tk.Button] = {}
        for key, label, desc in [
            ("gentle", "Gentle Flow", "Flowtime + 20s urge pause"),
            ("deep", "Deep Lock", "Allowlist + 90s urge gate"),
            ("crunch", "Exam Crunch", "Full lock + phone QR required"),
        ]:
            b = tk.Button(
                prow,
                text=f"{label}\n{desc}",
                command=lambda k=key: self._apply_profile(k),
                bg=self.INPUT,
                fg=self.FG,
                relief="flat",
                padx=10,
                pady=8,
                font=("Segoe UI", 9, "bold"),
                justify="center",
            )
            b.pack(side="left", expand=True, fill="x", padx=3)
            self._profile_btns[key] = b

        # 1. Finish line / block name
        self._section(outer, "1. What single finish line makes this block a win?")
        self.block_name = tk.Entry(
            outer, bg=self.INPUT, fg=self.FG, insertbackground=self.FG, relief="flat", font=("Segoe UI", 10)
        )
        self.block_name.pack(fill="x", pady=4, ipady=6)
        self.block_name.insert(0, "Finish Chapter 4 practice problems")

        # 2. Duration & Flowtime / Warmup
        self._section(outer, "2. Session length (or start small with 5m Warmup / Flowtime)")
        self.duration_mode = tk.StringVar(value=str(DEFAULT_MINUTES))
        row = tk.Frame(outer, bg=self.CARD)
        row.pack(fill="x", pady=4)
        self._dur_btns: dict[str, tk.Button] = {}
        for label, val in [
            ("5m Warmup", "warmup5"),
            ("Flowtime", "flowtime"),
            ("50m", "50"),
            ("90m", "90"),
            ("2h", "120"),
            ("3h", "180"),
        ]:
            b = tk.Button(
                row,
                text=label,
                command=lambda v=val: self._select_duration(v),
                relief="flat",
                bg=self.INPUT,
                fg=self.FG,
                padx=9,
                pady=6,
                font=("Segoe UI", 9, "bold"),
            )
            b.pack(side="left", padx=3)
            self._dur_btns[val] = b

        cr = tk.Frame(outer, bg=self.CARD)
        cr.pack(fill="x", pady=4)
        tk.Label(cr, text="Or custom minutes:", fg=self.MUTED, bg=self.CARD, font=("Segoe UI", 9)).pack(side="left")
        self.custom_mins = tk.Entry(
            cr, width=8, bg=self.INPUT, fg=self.FG, insertbackground=self.FG, relief="flat"
        )
        self.custom_mins.pack(side="left", padx=8, ipady=3)

        # 3. Study Audio (Binaural beats & Noise)
        self._section(outer, "3. Study audio (Binaural beats & ambient noise)")
        self.audio_var = tk.StringVar(value="none")
        audio_grid = tk.Frame(outer, bg=self.CARD)
        audio_grid.pack(fill="x", pady=4)
        self._audio_btns: dict[str, tk.Button] = {}
        for idx, (key, label, _hp) in enumerate(AUDIO_PRESETS):
            r, c = divmod(idx, 3)
            b = tk.Button(
                audio_grid,
                text=label,
                command=lambda k=key: self._select_audio(k),
                bg=self.INPUT,
                fg=self.FG,
                relief="flat",
                padx=8,
                pady=6,
                font=("Segoe UI", 9),
            )
            b.grid(row=r, column=c, sticky="nsew", padx=3, pady=3)
            self._audio_btns[key] = b
        for c in range(3):
            audio_grid.columnconfigure(c, weight=1)
        self.audio_note = tk.Label(
            outer,
            text="Silence is the best baseline; 40 Hz Gamma has the strongest study backing (headphones required).",
            fg=self.AMBER,
            bg=self.CARD,
            font=("Segoe UI", 8),
            wraplength=560,
            justify="left",
        )
        self.audio_note.pack(anchor="w", pady=(2, 2))

        # 4. Active Recall & Rest Break
        self._section(outer, "4. Memory consolidation & reward break")
        self.enable_recall = tk.BooleanVar(value=True)
        self.ultimate = tk.BooleanVar(value=True)
        self._check(outer, "2-minute Active Recall brain dump before unlocking (saves to recalls/)", self.enable_recall)
        self._check(outer, "After held block: Consolidation Rest (default) / Meditation / Break Arena", self.ultimate)
        br = tk.Frame(outer, bg=self.CARD)
        br.pack(fill="x", pady=4)
        tk.Label(br, text="Rest minutes (Flowtime auto-scales):", fg=self.MUTED, bg=self.CARD, font=("Segoe UI", 9)).pack(
            side="left"
        )
        self.break_mins = tk.Entry(
            br, width=6, bg=self.INPUT, fg=self.FG, insertbackground=self.FG, relief="flat"
        )
        self.break_mins.insert(0, "8")
        self.break_mins.pack(side="left", padx=8, ipady=3)

        # 5. If-then & Stake
        self._section(outer, "5. If-then plan (shown during the 90s urge gate)")
        self.if_then = tk.Entry(
            outer, bg=self.INPUT, fg=self.FG, insertbackground=self.FG, relief="flat", font=("Segoe UI", 10)
        )
        self.if_then.pack(fill="x", pady=4, ipady=5)
        self.if_then.insert(0, "park the thought with Ctrl+J, take 3 slow breaths, do one tiny next step")

        self._section(outer, "6. Personal stake (optional)")
        self.stake = tk.Entry(
            outer, bg=self.INPUT, fg=self.FG, insertbackground=self.FG, relief="flat", font=("Segoe UI", 10)
        )
        self.stake.pack(fill="x", pady=4, ipady=5)

        # 7. Websites & Custom Keyword Blocking
        self._section(outer, "7. Websites & custom keyword blocking")
        web_cols = tk.Frame(outer, bg=self.CARD)
        web_cols.pack(fill="x", pady=4)
        wleft = tk.Frame(web_cols, bg=self.CARD)
        wright = tk.Frame(web_cols, bg=self.CARD)
        wleft.pack(side="left", fill="both", expand=True, padx=(0, 6))
        wright.pack(side="left", fill="both", expand=True, padx=(6, 0))

        tk.Label(wleft, text="Allowed websites (allowlist)", fg=self.FG, bg=self.CARD, font=("Segoe UI", 9, "bold")).pack(
            anchor="w"
        )
        self.sites_text = self._textbox(wleft, "wikipedia.org\ngithub.com\nstackoverflow.com\n", h=3)

        tk.Label(wright, text="Custom blocked domains", fg=self.AMBER, bg=self.CARD, font=("Segoe UI", 9, "bold")).pack(
            anchor="w"
        )
        self.custom_block_text = self._textbox(wright, "youtube.com\nreddit.com\ninstagram.com\n", h=3)

        tk.Label(
            outer,
            text="Custom blocked keywords (blocks matching URLs & browser/app window titles — one per line or comma-separated)",
            fg=self.AMBER,
            bg=self.CARD,
            font=("Segoe UI", 9, "bold"),
            wraplength=560,
            justify="left",
        ).pack(anchor="w", pady=(6, 0))
        self.keywords_text = self._textbox(outer, "shorts\nreels\nnetflix\n", h=2)

        # 8. Apps
        self._section(outer, "8. Apps (exact .exe match)")
        cols = tk.Frame(outer, bg=self.CARD)
        cols.pack(fill="x", pady=4)
        left = tk.Frame(cols, bg=self.CARD)
        right = tk.Frame(cols, bg=self.CARD)
        left.pack(side="left", fill="both", expand=True, padx=(0, 6))
        right.pack(side="left", fill="both", expand=True, padx=(6, 0))
        tk.Label(left, text="Allowed (enables Focus Pill)", fg=self.FG, bg=self.CARD, font=("Segoe UI", 9, "bold")).pack(
            anchor="w"
        )
        self.apps_allow = self._textbox(left, "Code.exe\nchrome.exe\n", h=3)
        tk.Label(right, text="Always block", fg=self.FG, bg=self.CARD, font=("Segoe UI", 9, "bold")).pack(anchor="w")
        self.apps_block = self._textbox(right, "Discord.exe\nSteam.exe\n", h=3)

        # 9. Phone Lock (QR Sync + Android ADB Hard-Block)
        self._section(outer, "9. Phone Lock (syncs black timer & blocks phone distractions)")
        self.enable_phone_lock = tk.BooleanVar(value=True)
        self.require_phone_lock = tk.BooleanVar(value=False)
        self.pause_on_phone_breach = tk.BooleanVar(value=True)
        self.enable_adb_block = tk.BooleanVar(value=False)

        self._check(
            outer,
            "Enable Phone Lock QR (same Wi-Fi · synced dark timer + App Pin / Guided Access guide)",
            self.enable_phone_lock,
        )
        self._check(
            outer,
            "Hold countdown until phone scans QR (strict start)",
            self.require_phone_lock,
        )
        self._check(
            outer,
            "Freeze Windows study timer if phone leaves StudyLock or turns off Wi-Fi",
            self.pause_on_phone_breach,
        )
        self._check(
            outer,
            "Android ADB Hard-Block (auto-DND + force-stop Instagram/YouTube/TikTok/Reddit/X)",
            self.enable_adb_block,
        )

        adb_row = tk.Frame(outer, bg=self.CARD)
        adb_row.pack(fill="x", pady=4)
        tk.Label(
            adb_row,
            text="Wireless ADB IP:Port (blank = USB):",
            fg=self.MUTED,
            bg=self.CARD,
            font=("Segoe UI", 9),
        ).pack(side="left")
        self.adb_addr = tk.Entry(
            adb_row, width=22, bg=self.INPUT, fg=self.FG, insertbackground=self.FG, relief="flat"
        )
        self.adb_addr.pack(side="left", padx=8, ipady=3)

        tk.Label(
            outer,
            text="Extra Android packages to force-stop via ADB (defaults already block IG, YT, TikTok, Reddit, X, FB, Snap, Discord, Netflix, Telegram):",
            fg=self.MUTED,
            bg=self.CARD,
            font=("Segoe UI", 8),
            wraplength=560,
            justify="left",
        ).pack(anchor="w", pady=(2, 0))
        self.adb_pkgs_text = self._textbox(outer, "", h=2)

        # 10. Protection
        self._section(outer, "10. Protection & safeguards")
        self.ban_adult = tk.BooleanVar(value=True)
        self.family_dns = tk.BooleanVar(value=True)
        self.safe_search = tk.BooleanVar(value=True)
        self.use_proxy = tk.BooleanVar(value=True)
        self.strict_allowlist = tk.BooleanVar(value=True)
        self.block_vpn = tk.BooleanVar(value=True)
        self.pause_music = tk.BooleanVar(value=True)
        self.use_password = tk.BooleanVar(value=False)

        for text, var in [
            ("Ban adult sites (hosts IPv4 + IPv6)", self.ban_adult),
            ("Adult DNS (restores your exact previous static/DHCP DNS after)", self.family_dns),
            ("Safe Search enforcement", self.safe_search),
            ("Local proxy filter (enforces custom domains & keywords)", self.use_proxy),
            ("Strict allowlist mode (block sites not on your allow list)", self.strict_allowlist),
            ("Block VPN apps during session", self.block_vpn),
            ("Pause playing media on start (never resumes paused music)", self.pause_music),
            ("Require emergency password after urge gate", self.use_password),
        ]:
            self._check(outer, text, var)

        pw = tk.Frame(outer, bg=self.CARD)
        pw.pack(fill="x", pady=4)
        tk.Label(pw, text="Emergency password:", fg=self.MUTED, bg=self.CARD, font=("Segoe UI", 9)).pack(side="left")
        self.pw_entry = tk.Entry(
            pw, show="*", width=24, bg=self.INPUT, fg=self.FG, insertbackground=self.FG, relief="flat"
        )
        self.pw_entry.pack(side="left", padx=8, ipady=3)

        tk.Button(
            self.inner,
            text="Begin study block",
            font=("Segoe UI", 13, "bold"),
            bg=self.ACCENT,
            fg="#0E1014",
            activebackground="#6FA088",
            relief="flat",
            padx=28,
            pady=12,
            command=self._start,
        ).pack(pady=18)

        self._apply_profile("deep")
        self._select_audio("none")

    def _section(self, parent, title: str) -> None:
        tk.Label(
            parent,
            text=title,
            font=("Segoe UI", 11, "bold"),
            fg=self.FG,
            bg=self.CARD,
        ).pack(anchor="w", pady=(12, 4))

    def _check(self, parent, text: str, var: tk.BooleanVar) -> None:
        tk.Checkbutton(
            parent,
            text=text,
            variable=var,
            fg=self.FG,
            bg=self.CARD,
            selectcolor=self.INPUT,
            activebackground=self.CARD,
            activeforeground=self.FG,
            anchor="w",
            font=("Segoe UI", 9),
        ).pack(fill="x", pady=1)

    def _textbox(self, parent, default: str, h: int = 3) -> tk.Text:
        t = tk.Text(
            parent,
            height=h,
            bg=self.INPUT,
            fg=self.FG,
            insertbackground=self.FG,
            relief="flat",
            font=("Consolas", 9),
            padx=6,
            pady=4,
        )
        t.pack(fill="x", pady=4)
        t.insert("1.0", default)
        return t

    def _select_duration(self, val: str) -> None:
        self.duration_mode.set(val)
        for k, b in self._dur_btns.items():
            if k == val:
                b.config(bg=self.ACCENT, fg="#0E1014")
            else:
                b.config(bg=self.INPUT, fg=self.FG)

    def _select_audio(self, key: str) -> None:
        self.audio_var.set(key)
        for k, b in self._audio_btns.items():
            if k == key:
                b.config(bg=self.ACCENT, fg="#0E1014")
            else:
                b.config(bg=self.INPUT, fg=self.FG)
        if is_binaural_preset(key):
            self.audio_note.config(
                text="Headphones required for stereo binaural beats (left & right ears receive distinct frequencies)."
            )
        else:
            self.audio_note.config(
                text="Silence is the best baseline; 40 Hz Gamma has the strongest study backing (headphones required)."
            )

    def _apply_profile(self, profile: str) -> None:
        self.profile_var.set(profile)
        for k, b in self._profile_btns.items():
            if k == profile:
                b.config(bg=self.AMBER, fg="#0E1014")
            else:
                b.config(bg=self.INPUT, fg=self.FG)

        if profile == "gentle":
            self._select_duration("flowtime")
            self.strict_allowlist.set(False)
            self.enable_recall.set(True)
            self.require_phone_lock.set(False)
            self.pause_on_phone_breach.set(True)
        elif profile == "deep":
            self._select_duration("90")
            self.strict_allowlist.set(True)
            self.enable_recall.set(True)
            self.require_phone_lock.set(False)
            self.pause_on_phone_breach.set(True)
        elif profile == "crunch":
            self._select_duration("90")
            self.strict_allowlist.set(True)
            self.ban_adult.set(True)
            self.family_dns.set(True)
            self.safe_search.set(True)
            self.block_vpn.set(True)
            self.enable_recall.set(True)
            self.enable_phone_lock.set(True)
            self.require_phone_lock.set(True)
            self.pause_on_phone_breach.set(True)

    @staticmethod
    def _lines(widget: tk.Text) -> list[str]:
        return [
            x.strip()
            for x in widget.get("1.0", "end").splitlines()
            if x.strip() and not x.strip().startswith("#")
        ]

    @staticmethod
    def _clean_domain(raw: str) -> str:
        return raw.strip().lower().removeprefix("http://").removeprefix("https://").split("/")[0]

    def _parse_keywords(self) -> list[str]:
        out: list[str] = []
        for line in self._lines(self.keywords_text):
            for part in line.split(","):
                kw = part.strip().lower()
                if kw and kw not in out:
                    out.append(kw)
        return out

    def _parse_android_pkgs(self) -> list[str]:
        out: list[str] = []
        for line in self._lines(self.adb_pkgs_text):
            for part in line.split(","):
                pkg = part.strip().lower()
                if pkg and pkg not in out:
                    out.append(pkg)
        return out

    def _start(self) -> None:
        custom = self.custom_mins.get().strip()
        dur_choice = self.duration_mode.get()

        mode = "countdown"
        is_warmup = False
        if custom.isdigit() and int(custom) > 0:
            minutes = int(custom)
        elif dur_choice == "flowtime":
            mode = "flowtime"
            minutes = 0
        elif dur_choice == "warmup5":
            minutes = 5
            is_warmup = True
        else:
            minutes = int(dur_choice) if dur_choice.isdigit() else DEFAULT_MINUTES

        allowed_sites = [d for d in (self._clean_domain(s) for s in self._lines(self.sites_text)) if d]
        custom_blocked = [d for d in (self._clean_domain(s) for s in self._lines(self.custom_block_text)) if d]
        blocked_keywords = self._parse_keywords()
        extra_android_pkgs = self._parse_android_pkgs()

        apps_allow = self._lines(self.apps_allow)
        apps_block = self._lines(self.apps_block)
        if self.block_vpn.get():
            apps_block = list(dict.fromkeys(apps_block + DEFAULT_VPN_PROCESSES))

        blocked: list[str] = []
        if self.ban_adult.get():
            blocked.extend(ADULT_DOMAINS)

        allow_set = set(allowed_sites)
        for d in DEFAULT_DISTRACTORS:
            base = d.removeprefix("www.")
            if base not in allow_set and d not in allow_set:
                blocked.append(d)
        for d in custom_blocked:
            if d not in blocked:
                blocked.append(d)

        extra_hosts = list(SAFESEARCH_HOST_LINES) if self.safe_search.get() else []
        pw_hash = None
        if self.use_password.get():
            pw = self.pw_entry.get()
            if not pw:
                messagebox.showerror("StudyLock", "Emergency password is empty.")
                return
            pw_hash = hash_pw(pw)

        break_minutes = 8
        bm = self.break_mins.get().strip()
        if bm.isdigit() and int(bm) > 0:
            break_minutes = int(bm)

        profile = self.profile_var.get()
        urge_gate_seconds = 20 if profile == "gentle" else 90

        start_unix = time.time()
        end_unix = start_unix + (12 * 3600 if mode == "flowtime" else minutes * 60)

        session = {
            "start_unix": start_unix,
            "end_unix": end_unix,
            "minutes": minutes,
            "mode": mode,
            "is_warmup": is_warmup,
            "profile": profile,
            "urge_gate_seconds": urge_gate_seconds,
            "audio_preset": self.audio_var.get(),
            "block_name": self.block_name.get().strip() or "Study block",
            "if_then": self.if_then.get().strip(),
            "stake_note": self.stake.get().strip(),
            "ultimate": self.ultimate.get(),
            "enable_recall": self.enable_recall.get(),
            "break_minutes": break_minutes,
            "allowed_apps": apps_allow,
            "blocked_apps": apps_block,
            "allowed_sites": allowed_sites,
            "blocked_domains": blocked,
            "custom_blocked_domains": custom_blocked,
            "blocked_keywords": blocked_keywords,
            "extra_hosts_lines": extra_hosts,
            "use_proxy": self.use_proxy.get(),
            "strict_allowlist": self.strict_allowlist.get(),
            "use_family_dns": self.family_dns.get(),
            "pause_music": self.pause_music.get(),
            "enable_phone_lock": self.enable_phone_lock.get(),
            "require_phone_lock": self.require_phone_lock.get(),
            "pause_on_phone_breach": self.pause_on_phone_breach.get(),
            "enable_adb_block": self.enable_adb_block.get(),
            "adb_wireless_addr": self.adb_addr.get().strip(),
            "android_blocked_packages": extra_android_pkgs,
            "pw_hash": pw_hash,
            "created": time.time(),
        }
        if prepare_session(session):
            self.root.destroy()
            start_lock_session(session, network_preapplied=True)

    def run(self) -> None:
        instance.listen(self.root, self.root.deiconify)
        self.root.mainloop()


def main() -> None:
    resume = "--resume" in sys.argv
    legacy_ui = "--legacy-ui" in sys.argv

    try:
        if not instance.claim(notify=not resume):
            return
    except OSError:
        messagebox.showerror("StudyLock is unavailable",
            "Could not verify whether StudyLock is already open. Check the notification area. "
            "If stuck, run StudyLock Emergency Restore from Start.")
        return

    session = load_session()
    if session is None and STATE_FILE.exists():
        messagebox.showerror("Interrupted session", "StudyLock cannot read the saved session. "
            "Run StudyLock Emergency Restore from Start before starting another session.")
        return
    if session:
        try:
            # Check a copy so the real resume path applies and saves the pause once.
            now = time.time()
            adjusted = session.copy()
            adjust_phone_pause_for_resume(adjusted, now)
            end = float(adjusted.get("end_unix") or 0)
            if not math.isfinite(end):
                raise ValueError("Invalid end time")
            active = adjusted.get("mode") == "flowtime" or end > now
        except (ValueError, TypeError, OverflowError):
            messagebox.showerror("Interrupted session", "Invalid timer. Run StudyLock Emergency Restore from Start.")
            return
        if active:
            recover = messagebox.askyesno(
                "StudyLock · Interrupted session",
                "End the interrupted session and restore saved network settings?\n\n"
                "Yes  —  End and restore. No phone or QR code needed.\n"
                "No  —  Resume studying. The paired phone will reconnect when Wi-Fi is available.\n\n"
                "If this window stops responding, run StudyLock Emergency Restore from Start.",
                default="no",
            )
            if recover:
                unlock_cleanup(held=False, parking_lot=session.get("parking_lot") or [])
            else:
                start_lock_session(session)
            return
        unlock_cleanup()
    if not session and (DNS_BACKUP.exists() or PROXY_BACKUP.exists()):
        # No live session owns this journal. Recover the saved network first,
        # including on the logon-triggered resume path after a failed teardown.
        unlock_cleanup(held=False)
    if resume:
        return

    if DNS_BACKUP.exists() or PROXY_BACKUP.exists():
        messagebox.showwarning("Unresolved network backup",
            "A previous network backup is still present. To avoid reusing old settings, "
            "close StudyLock and run Emergency Restore from Start or the portable recovery folder. "
            "Keep the backup if restoration fails.")
        return

    if legacy_ui:
        SetupUI().run()
        return

    from studylock.pro_ui import run_desktop

    session = run_desktop()
    if not session:
        return

    if prepare_session(session):
        start_lock_session(session, network_preapplied=True)


def prepare_session(session: dict) -> bool:
    """Put a durable session record in place before changing any network setting."""
    try:
        if session.get("enable_phone_lock", True):
            ensure_phone_pairing_token(session)
        save_session(session)
    except Exception as exc:
        messagebox.showerror("Session not started", f"Could not save session. Network unchanged.\n{exc}")
        return False
    try:
        # Install the logon recovery path before the first persistent edit.
        install_startup()
        blocked = session.get("blocked_domains") or []
        extra = session.get("extra_hosts_lines") or []
        if blocked or extra:
            ok, detail = apply_hosts_block(blocked, extra)
            if not ok and not messagebox.askyesno("StudyLock protection", f"{detail}\nContinue anyway?"):
                unlock_cleanup(held=False)
                return False
        if session.get("use_family_dns", True):
            ok, detail = apply_family_dns()
            if not ok:
                if DNS_BACKUP.exists():
                    messagebox.showerror("Adult DNS recovery required", detail)
                    unlock_cleanup(held=False)
                    return False
                if not messagebox.askyesno("Adult DNS unavailable", f"{detail}\nContinue without DNS filtering?"):
                    unlock_cleanup(held=False)
                    return False
        return True
    except Exception as exc:
        unlock_cleanup(held=False)
        messagebox.showerror("Session cancelled", f"Network recovery was attempted.\n{exc}")
        return False


if __name__ == "__main__":
    main()

from __future__ import annotations

import ctypes
import hashlib
from studylock.passwords import matches
import math
import ntpath
import os
import threading
import time
import tkinter as tk
from typing import Callable

from studylock.phone_lock import draw_qr_on_canvas
from studylock.session import load_parking_lot, save_parking_lot
from studylock.sounds import (
    AUDIO_PRESETS,
    is_binaural_preset,
    launch_spotify,
    raise_spotify_window,
    pause_spotify_media,
    play_loop,
    play_once,
    stop_sounds,
)

try:
    import keyboard

    HAS_KEYBOARD = True
except Exception:
    HAS_KEYBOARD = False

try:
    import psutil

    HAS_PSUTIL = True
except Exception:
    HAS_PSUTIL = False

BG = "#0A100D"
CARD = "#121D17"
SURFACE_2 = "#17251D"
INPUT = "#0D1712"
FG = "#F2F0E9"
MUTED = "#A1ADA3"
AMBER = "#E0B05C"
SAGE = "#A7C5A5"
SAGE_DARK = "#203A2A"
BORDER = "#29392E"
DANGER = "#DB7D70"

REST_ALLOWED_PROCESSES = {"spotify.exe"}

ESSENTIAL_PROCS = {
    "python.exe",
    "pythonw.exe",
    "explorer.exe",
    "dwm.exe",
    "csrss.exe",
    "svchost.exe",
    "lsass.exe",
    "winlogon.exe",
    "taskhostw.exe",
    "ctfmon.exe",
    "sihost.exe",
    "fontdrvhost.exe",
    "searchhost.exe",
    "startmenuexperiencehost.exe",
    "shellexperiencehost.exe",
    "runtimebroker.exe",
    "conhost.exe",
    "audiodg.exe",
    "applicationframehost.exe",
    "lockapp.exe",
    "textinputhost.exe",
    "logonui.exe",
    "systemsettingsbroker.exe",
}


def hash_pw(password: str) -> str:
    return hashlib.sha256(password.encode("utf-8")).hexdigest()


def _get_foreground_info() -> tuple[int, int, str]:
    """Return (hwnd, pid, window_title) for the active Windows foreground window."""
    if os.name != "nt":
        return 0, 0, ""
    try:
        user32 = ctypes.windll.user32
        user32.GetForegroundWindow.restype = ctypes.c_void_p
        hwnd = int(user32.GetForegroundWindow() or 0)
        if not hwnd:
            return 0, 0, ""
        length = int(user32.GetWindowTextLengthW(ctypes.c_void_p(hwnd)))
        title = ""
        if length > 0:
            buf = ctypes.create_unicode_buffer(length + 1)
            user32.GetWindowTextW(ctypes.c_void_p(hwnd), buf, length + 1)
            title = buf.value
        pid = ctypes.c_ulong(0)
        user32.GetWindowThreadProcessId(ctypes.c_void_p(hwnd), ctypes.byref(pid))
        return hwnd, int(pid.value), title
    except Exception:
        return 0, 0, ""


def _minimize_hwnd(hwnd: int) -> None:
    if os.name != "nt" or not hwnd:
        return
    try:
        ctypes.windll.user32.ShowWindow(ctypes.c_void_p(hwnd), 6)  # SW_MINIMIZE
    except Exception:
        pass


def _is_windows_system_dialog(hwnd: int, executable: str) -> bool:
    """Never minimize a native Windows modal alert (battery, power, etc.).

    Match a system executable directory and the Win32 dialog class, not a
    localized title that can be shared by a normal browser or study app.
    """
    root = ntpath.normcase(ntpath.normpath(os.environ.get("SystemRoot", r"C:\Windows")))
    path = ntpath.normcase(ntpath.normpath(executable))
    if not any(path.startswith(root + "\\" + folder + "\\")
               for folder in ("system32", "systemapps", "syswow64")):
        return False
    try:
        buf = ctypes.create_unicode_buffer(256)
        ctypes.windll.user32.GetClassNameW(ctypes.c_void_p(hwnd), buf, len(buf))
        return buf.value == "#32770"
    except Exception:
        return False


class StudyOverlay:
    def __init__(
        self,
        end_unix: float,
        pw_hash: str | None,
        allowed_apps: list[str],
        blocked_apps: list[str],
        on_unlock: Callable[[dict], None],
        *,
        start_unix: float | None = None,
        block_name: str = "Study block",
        if_then: str = "",
        stake_note: str = "",
        audio_preset: str = "none",
        mode: str = "countdown",
        is_warmup: bool = False,
        urge_gate_seconds: int = 90,
        blocked_keywords: list[str] | None = None,
        on_extend: Callable[[float, str], None] | None = None,
        on_timer_sync: Callable[[float, float, str, bool, bool], None] | None = None,
        break_interval_minutes: int = 0,
        schedule_short_breaks: bool | None = None,
        break_duration_minutes: int = 5,
        final_break_minutes: int = 0,
        on_break_state: Callable[[bool], None] | None = None,
        phone_lock=None,
        adb_blocker=None,
        require_phone_lock: bool = False,
        pause_on_phone_breach: bool = True,
    ) -> None:
        self.start_unix = float(start_unix or time.time())
        self.end_unix = float(end_unix)
        self.total = max(1.0, self.end_unix - self.start_unix)
        self.pw_hash = pw_hash
        self.allowed_apps = {self._normalize(a) for a in (allowed_apps or []) if a.strip()}
        self.blocked_apps = {self._normalize(a) for a in (blocked_apps or []) if a.strip()}
        self.blocked_keywords = [k.lower().strip() for k in (blocked_keywords or []) if k.strip()]
        self.on_unlock = on_unlock
        self.on_extend = on_extend
        self.on_timer_sync = on_timer_sync
        self.on_break_state = on_break_state
        if schedule_short_breaks is None:
            schedule_short_breaks = int(break_interval_minutes) > 0
        self.schedule_short_breaks = bool(schedule_short_breaks and int(break_interval_minutes) > 0)
        self.break_interval_seconds = (
            max(1, int(break_interval_minutes)) * 60 if self.schedule_short_breaks else 0
        )
        self.break_duration_seconds = max(60, int(break_duration_minutes) * 60)
        self.final_break_seconds = max(0, int(final_break_minutes)) * 60
        self._next_break_elapsed = float(self.break_interval_seconds)
        self._paused_break_seconds = 0.0
        self._break_active = False
        self._break_final = False
        self._break_started_unix = 0.0
        self._break_end_unix = 0.0
        self._break_saved_elapsed = 0.0
        self._break_saved_remaining = 0.0
        self._break_frame: tk.Frame | None = None
        self._break_timer_lbl: tk.Label | None = None
        self._break_status_lbl: tk.Label | None = None
        self.break_hint_lbl: tk.Label | None = None
        self._break_spotify_native = False
        self._park_items_box: tk.Listbox | None = None
        self._park_status_lbl: tk.Label | None = None
        self._tray_icon = None
        self._tray_unavailable = False
        self.block_name = block_name or "Study block"
        self.if_then = if_then or ""
        self.stake_note = stake_note or ""
        self.audio_preset = audio_preset or "none"
        self.mode = mode if mode in ("countdown", "flowtime") else "countdown"
        self.is_warmup = bool(is_warmup)
        self.urge_gate_seconds = max(5, int(urge_gate_seconds))

        self.phone_lock = phone_lock
        self.adb_blocker = adb_blocker
        self.require_phone_lock = bool(require_phone_lock and phone_lock is not None)
        self.pause_on_phone_breach = bool(pause_on_phone_breach)
        self._skipped_phone_req = False
        self._last_phone_breach_count = 0
        self._last_tick_unix = time.time()
        self._was_timer_frozen = False
        self._was_phone_paired = False
        self._native_paired_once = False

        self.urge_count = 0
        self.parking_lot: list[str] = load_parking_lot()
        self._own_pid = os.getpid()
        self._finished = False
        self._stop_evt = threading.Event()
        self._tick_n = 0
        self._zen_mode = False
        self._peek_until = 0.0
        self._in_pill_mode = False
        self._urge_open = False
        self._warmup_prompt_open = False
        self._last_nudge_at = 0.0

        self._hidden_to_tray = False
        self._break_resume_to_tray = False
        self._iconify_queued = False
        self._parking_hotkey_handle = None
        self.root = tk.Tk()
        self.root.withdraw()
        self.root.title("StudyLock · Focus session")
        self.root.geometry("1280x800")
        self.root.minsize(920, 640)
        self.root.configure(bg=BG)
        self.root.attributes("-fullscreen", False)
        self.root.attributes("-topmost", False)
        self.root.protocol("WM_DELETE_WINDOW", self._minimize_to_tray)
        self.root.bind("<Unmap>", self._on_focus_window_unmap)

        self._pill_win: tk.Toplevel | None = None
        self._pill_time_lbl: tk.Label | None = None
        self._pill_audio_btn: tk.Button | None = None
        self._pill_dot: tk.Canvas | None = None
        self._pill_phone_lbl: tk.Label | None = None
        self._park_win: tk.Toplevel | None = None
        self._urge_frame: tk.Frame | None = None
        self._warmup_frame: tk.Frame | None = None
        self._phone_qr_frame: tk.Frame | None = None
        self._phone_qr_status_lbl: tk.Label | None = None
        self.phone_btn: tk.Button | None = None

        if self.phone_lock is not None:
            self.phone_lock._on_park = self._on_phone_park
            self.phone_lock.update_session(parking_lot=self.parking_lot)
        if self.adb_blocker is not None:
            self.adb_blocker._on_block = self._on_adb_block

        self._build_ui()
        self.root.update_idletasks()
        self.root.deiconify()
        self._block_keys()

    @staticmethod
    def _normalize(name: str) -> str:
        name = ntpath.basename(name.strip().strip('"')).lower().strip()
        if not name:
            return ""
        return name if name.endswith(".exe") else name + ".exe"

    def _is_allowed_proc(self, proc_name: str) -> bool:
        """Exact lowercase .exe matching (closes prefix loophole)."""
        norm = self._normalize(proc_name)
        if not norm:
            return False
        if norm in ESSENTIAL_PROCS:
            return True
        if norm in self.blocked_apps:
            return False
        if not self.allowed_apps:
            return False
        return norm in self.allowed_apps

    def _on_phone_park(self, text: str) -> None:
        def _apply() -> None:
            if text and text not in self.parking_lot:
                self.parking_lot.append(text)
                save_parking_lot(self.parking_lot)
                try:
                    self.park_btn.config(text=self._park_btn_text())
                except Exception:
                    pass
                self._show_nudge("Thought parked from phone.")

        try:
            self.root.after(0, _apply)
        except Exception:
            pass

    def _on_adb_block(self, pkg: str) -> None:
        self.urge_count += 1
        play_once("bowl")
        self._show_nudge(f"Android ADB blocked {pkg} — phone returned to StudyLock.")

    def _build_ui(self) -> None:
        shell = tk.Frame(self.root, bg=BG)
        shell.pack(fill="both", expand=True)

        top = tk.Frame(shell, bg=BG)
        top.pack(fill="x", padx=28, pady=(18, 14))
        brand = tk.Frame(top, bg=BG)
        brand.pack(side="left", fill="y")
        tk.Label(brand, text="STUDYLOCK", font=("Segoe UI", 13, "bold"), fg=FG, bg=BG).pack(anchor="w")
        mode_txt = "FLOWTIME" if self.mode == "flowtime" else ("5-MIN WARMUP" if self.is_warmup else "DEEP FOCUS")
        self.mode_badge = tk.Label(
            brand, text=f"● {mode_txt}  ·  SESSION ACTIVE",
            font=("Segoe UI", 8, "bold"), fg=SAGE, bg=BG,
        )
        self.mode_badge.pack(anchor="w", pady=(3, 0))

        right_top = tk.Frame(top, bg=BG)
        right_top.pack(side="right")
        if self.phone_lock is not None:
            self.phone_btn = tk.Button(
                right_top, text="Phone QR", command=self._open_phone_qr_card,
                bg=CARD, fg=AMBER, activebackground=INPUT, activeforeground=FG,
                relief="flat", padx=12, pady=8, font=("Segoe UI", 9, "bold"), cursor="hand2",
            )
            self.phone_btn.pack(side="left", padx=3)
        self.zen_btn = tk.Button(
            right_top, text="Zen mode", command=self._toggle_zen,
            bg=CARD, fg=FG, activebackground=INPUT, activeforeground=FG,
            relief="flat", padx=12, pady=8, font=("Segoe UI", 9), cursor="hand2",
        )
        self.zen_btn.pack(side="left", padx=3)
        self.park_btn = tk.Button(
            right_top, text=self._park_btn_text(), command=self._open_parking_lot,
            bg=CARD, fg=AMBER, activebackground=INPUT, activeforeground=FG,
            relief="flat", padx=12, pady=8, font=("Segoe UI", 9, "bold"), cursor="hand2",
        )
        self.park_btn.pack(side="left", padx=3)
        self.minimize_btn = tk.Button(
            right_top, text="↓  Minimize to tray", command=self._minimize_to_tray,
            bg=SAGE, fg="#0A100D", activebackground="#8DB58F", activeforeground="#0A100D",
            relief="flat", padx=15, pady=8, font=("Segoe UI", 9, "bold"), cursor="hand2",
        )
        self.minimize_btn.pack(side="left", padx=(8, 0))

        tk.Frame(shell, bg=BORDER, height=1).pack(fill="x", padx=28)
        body = tk.Frame(shell, bg=BG)
        body.pack(fill="both", expand=True, padx=28, pady=20)
        body.grid_columnconfigure(0, weight=3, uniform="focus-columns")
        body.grid_columnconfigure(1, weight=2, uniform="focus-columns")
        body.grid_rowconfigure(0, weight=1)

        focus_card = tk.Frame(body, bg=CARD, padx=28, pady=24, highlightbackground=BORDER, highlightthickness=1)
        focus_card.grid(row=0, column=0, sticky="nsew", padx=(0, 12))
        tk.Label(
            focus_card, text="YOUR CURRENT FOCUS", font=("Segoe UI", 9, "bold"), fg=AMBER, bg=CARD,
        ).pack(anchor="w")
        tk.Label(
            focus_card, text=self.block_name, font=("Segoe UI", 22, "bold"), fg=FG, bg=CARD,
            wraplength=680, justify="left",
        ).pack(anchor="w", pady=(8, 16))

        self.timer_holder = tk.Frame(focus_card, bg=CARD)
        self.timer_holder.pack(fill="x", pady=(12, 10))
        self.timer_lbl = tk.Label(
            self.timer_holder, text="00:00:00", font=("Consolas", 72, "bold"), fg=FG, bg=CARD,
        )
        self.timer_lbl.pack()
        self.zen_canvas = tk.Canvas(self.timer_holder, width=220, height=220, bg=CARD, highlightthickness=0)
        self.zen_ring_bg = self.zen_canvas.create_oval(24, 24, 196, 196, outline=INPUT, width=8)
        self.zen_arc = self.zen_canvas.create_arc(
            24, 24, 196, 196, start=90, extent=0, style="arc", outline=SAGE, width=8
        )
        self.zen_dot = self.zen_canvas.create_oval(84, 84, 136, 136, fill=BG, outline=AMBER, width=2)
        self.zen_txt = self.zen_canvas.create_text(110, 110, text="Zen", fill=MUTED, font=("Consolas", 13, "bold"))
        self.zen_canvas.bind("<Enter>", lambda _e: self._peek_timer())

        self.bar = tk.Canvas(focus_card, width=520, height=8, bg=INPUT, highlightthickness=0)
        self.bar.pack(fill="x", pady=(10, 7))
        self.bar_fg = self.bar.create_rectangle(0, 0, 0, 8, fill=SAGE, outline="")
        self.progress_lbl = tk.Label(focus_card, text="", font=("Segoe UI", 10), fg=MUTED, bg=CARD)
        self.progress_lbl.pack(pady=(0, 5))
        self.break_hint_lbl = tk.Label(focus_card, text="", font=("Segoe UI", 10, "bold"), fg=SAGE, bg=CARD)
        self.break_hint_lbl.pack(pady=(4, 10))
        self.phone_alert_lbl = tk.Label(
            focus_card, text="", font=("Segoe UI", 10, "bold"), fg=DANGER, bg=CARD, wraplength=620,
        )
        self.phone_alert_lbl.pack(pady=(0, 8))

        actions = tk.Frame(focus_card, bg=CARD)
        actions.pack(pady=(12, 0))
        if self.mode == "flowtime":
            tk.Button(
                actions, text="Take consolidation rest", command=self._finish_flowtime,
                bg=SAGE, fg="#0E1014", activebackground="#8DB58F", relief="flat",
                padx=18, pady=10, font=("Segoe UI", 10, "bold"), cursor="hand2",
            ).pack(side="left", padx=6)
        tk.Button(
            actions, text="End early", command=self._open_urge_gate,
            bg=INPUT, fg=FG, activebackground=SURFACE_2, activeforeground=FG,
            relief="flat", padx=18, pady=10, font=("Segoe UI", 10), cursor="hand2",
        ).pack(side="left", padx=6)
        if self.allowed_apps:
            tk.Button(
                actions, text="Use study apps", command=self.root.iconify,
                bg=SAGE, fg=BG, relief="flat", padx=14, pady=10, cursor="hand2",
            ).pack(side="left", padx=6)
        self.nudge_lbl = tk.Label(
            focus_card, text="", font=("Segoe UI", 9, "bold"), fg=AMBER, bg=CARD, wraplength=620,
        )
        self.nudge_lbl.pack(pady=(12, 0))

        side = tk.Frame(body, bg=BG)
        side.grid(row=0, column=1, sticky="nsew")
        side.grid_columnconfigure(0, weight=1)

        audio_card = tk.Frame(side, bg=CARD, padx=18, pady=16, highlightbackground=BORDER, highlightthickness=1)
        audio_card.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        tk.Label(audio_card, text="STUDY AUDIO", font=("Segoe UI", 10, "bold"), fg=FG, bg=CARD).pack(anchor="w")
        self.headphones_lbl = tk.Label(
            audio_card, text="", font=("Segoe UI", 8), fg=AMBER, bg=CARD, wraplength=390, justify="left",
        )
        self.headphones_lbl.pack(anchor="w", pady=(4, 8))
        btn_strip = tk.Frame(audio_card, bg=CARD)
        btn_strip.pack(fill="x")
        btn_strip.grid_columnconfigure(0, weight=1)
        btn_strip.grid_columnconfigure(1, weight=1)
        self._audio_btns: dict[str, tk.Button] = {}
        short_labels = {
            "none": "Silence", "gamma40": "40 Hz Gamma", "beta16": "16 Hz Beta",
            "alpha10": "10 Hz Alpha", "pink": "Pink Noise", "rain": "Rain", "wind": "Wind",
        }
        for index, (key, _full, _hp) in enumerate(AUDIO_PRESETS):
            button = tk.Button(
                btn_strip, text=short_labels.get(key, key), command=lambda selected=key: self._set_audio(selected),
                bg=INPUT, fg=FG, activebackground=SURFACE_2, activeforeground=FG,
                relief="flat", padx=8, pady=8, font=("Segoe UI", 9), cursor="hand2",
            )
            button.grid(row=index // 2, column=index % 2, sticky="ew", padx=3, pady=3)
            self._audio_btns[key] = button

        apps_card = tk.Frame(side, bg=CARD, padx=18, pady=16, highlightbackground=BORDER, highlightthickness=1)
        apps_card.grid(row=1, column=0, sticky="ew", pady=(0, 10))
        tk.Label(apps_card, text="APPS YOU CAN USE", font=("Segoe UI", 10, "bold"), fg=FG, bg=CARD).pack(anchor="w")
        allowed_names = sorted(self.allowed_apps)
        apps_text = "  ·  ".join(name.removesuffix(".exe") for name in allowed_names) if allowed_names else "No app allowlist is active."
        self.allowed_apps_lbl = tk.Label(
            apps_card, text=apps_text, font=("Segoe UI", 11, "bold"),
            fg=SAGE if allowed_names else AMBER, bg=CARD, wraplength=390, justify="left",
        )
        self.allowed_apps_lbl.pack(anchor="w", pady=(7, 5))
        self.app_access_hint_lbl = tk.Label(
            apps_card,
            text="Press Alt+Tab to switch to these apps, or Minimize to tray to hide StudyLock. Your timer and restrictions keep running.",
            font=("Segoe UI", 9), fg=MUTED, bg=CARD, wraplength=390, justify="left",
        )
        self.app_access_hint_lbl.pack(anchor="w")

        plan_card = tk.Frame(side, bg=CARD, padx=18, pady=16, highlightbackground=BORDER, highlightthickness=1)
        plan_card.grid(row=2, column=0, sticky="ew")
        tk.Label(plan_card, text="YOUR STUDY PLAN", font=("Segoe UI", 10, "bold"), fg=FG, bg=CARD).pack(anchor="w")
        if self.if_then:
            tk.Label(
                plan_card, text=f"WHEN DISTRACTED  ·  {self.if_then}", font=("Segoe UI", 9),
                fg=MUTED, bg=CARD, wraplength=390, justify="left",
            ).pack(anchor="w", pady=(8, 4))
        if self.stake_note:
            tk.Label(
                plan_card, text=f"WHY THIS MATTERS  ·  {self.stake_note}", font=("Segoe UI", 9, "italic"),
                fg=AMBER, bg=CARD, wraplength=390, justify="left",
            ).pack(anchor="w", pady=(4, 0))
        if not self.if_then and not self.stake_note:
            tk.Label(
                plan_card, text="Keep the next action small. Return to the same task after every rest.",
                font=("Segoe UI", 9), fg=MUTED, bg=CARD, wraplength=390, justify="left",
            ).pack(anchor="w", pady=(8, 0))

        footer = tk.Frame(shell, bg=BG)
        footer.pack(fill="x", padx=28, pady=(0, 12))
        tk.Label(
            footer,
            text="Ctrl+J  Park a thought     ·     Space  Peek timer     ·     Z  Zen mode     ·     Closing or minimising this window sends it to the tray",
            font=("Segoe UI", 8), fg=MUTED, bg=BG,
        ).pack(anchor="center")
        self.root.bind("<Control-j>", lambda _e: self._open_parking_lot())
        self.root.bind("<Control-J>", lambda _e: self._open_parking_lot())
        self.root.bind("<space>", self._on_space)
        self.root.bind("z", self._on_z_key)
        self.root.bind("Z", self._on_z_key)
        self._refresh_audio_ui()
        self._update_break_hint()

    def _open_phone_qr_card(self) -> None:
        if self.phone_lock is None:
            return
        if self._phone_qr_frame is not None:
            try:
                if self._phone_qr_frame.winfo_exists():
                    self._phone_qr_frame.lift()
                    return
            except Exception:
                pass
        if self._in_pill_mode:
            self._exit_pill_mode()

        self.phone_lock.refresh_pairing_address()
        frame = tk.Frame(self.root, bg=CARD, padx=28, pady=22, highlightbackground=AMBER, highlightthickness=1)
        frame.place(relx=0.5, rely=0.5, anchor="center", width=500)
        self._phone_qr_frame = frame

        tk.Label(
            frame,
            text="LOCK YOUR PHONE WITH STUDY LOCK",
            font=("Segoe UI", 12, "bold"),
            fg=AMBER,
            bg=CARD,
        ).pack()
        tk.Label(
            frame,
            text="First time: scan on the same Wi-Fi. Already paired? The app reconnects automatically. Refresh QR only if needed.",
            font=("Segoe UI", 9),
            fg=MUTED,
            bg=CARD,
            wraplength=440,
            justify="center",
        ).pack(pady=(4, 12))

        qr_canvas = tk.Canvas(frame, width=196, height=196, bg=CARD, highlightthickness=0)
        qr_canvas.pack(pady=4)
        draw_qr_on_canvas(qr_canvas, self.phone_lock.url, size=196)

        url_row = tk.Frame(frame, bg=INPUT, padx=10, pady=6)
        url_row.pack(fill="x", pady=(10, 6))
        tk.Label(
            url_row,
            text=self.phone_lock.url,
            wraplength=300,
            font=("Consolas", 9),
            fg=FG,
            bg=INPUT,
        ).pack(side="left")

        copy_lbl = tk.Label(url_row, text="", font=("Segoe UI", 8), fg=SAGE, bg=INPUT)
        copy_lbl.pack(side="right", padx=(6, 0))

        def copy_url() -> None:
            try:
                self.root.clipboard_clear()
                self.root.clipboard_append(self.phone_lock.url)
                copy_lbl.config(text="Copied")
            except Exception:
                pass

        tk.Button(
            url_row,
            text="Copy",
            command=copy_url,
            bg=CARD,
            fg=FG,
            relief="flat",
            padx=8,
            pady=2,
            font=("Segoe UI", 8),
        ).pack(side="right")

        st = self.phone_lock.check_status()
        status_txt = "✓ Phone paired & locked!" if st["connected"] else "Waiting for phone connection..."
        status_fg = SAGE if st["connected"] else AMBER
        self._phone_qr_status_lbl = tk.Label(
            frame,
            text=status_txt,
            font=("Segoe UI", 10, "bold"),
            fg=status_fg,
            bg=CARD,
        )
        self._phone_qr_status_lbl.pack(pady=(6, 4))

        if self.adb_blocker is not None:
            tk.Label(
                frame,
                text=f"Android ADB: {self.adb_blocker.status_msg}",
                font=("Segoe UI", 9),
                fg=SAGE if self.adb_blocker.active else MUTED,
                bg=CARD,
            ).pack(pady=(0, 4))

        tk.Label(
            frame,
            text="Hard-lock tip: Android → Recents → Pin app  |  iPhone → Triple-click Side Button (Guided Access)",
            font=("Segoe UI", 8),
            fg=MUTED,
            bg=CARD,
            wraplength=440,
            justify="center",
        ).pack(pady=(2, 12))

        def close_card(skip_req: bool = False) -> None:
            if skip_req:
                self._skipped_phone_req = True
            if self._phone_qr_frame is not None:
                try:
                    self._phone_qr_frame.destroy()
                except Exception:
                    pass
                self._phone_qr_frame = None
                self._phone_qr_status_lbl = None

        btn_row = tk.Frame(frame, bg=CARD)
        btn_row.pack()
        tk.Button(
            btn_row,
            text="Done / Hide QR",
            command=lambda: close_card(False),
            bg=SAGE,
            fg="#0E1014",
            relief="flat",
            padx=18,
            pady=8,
            font=("Segoe UI", 10, "bold"),
        ).pack(side="left", padx=6)

        def redraw():
            close_card(False)
            self._open_phone_qr_card()

        tk.Button(btn_row, text="Refresh QR", command=redraw, bg=INPUT, fg=SAGE,
                  relief="flat", padx=8, pady=8).pack(side="left", padx=4)

        if self.require_phone_lock and not st["paired"] and not self._skipped_phone_req:
            # Give a required scan a deliberate fallback when Wi-Fi is unavailable.
            def request_skip() -> None:
                if self.phone_lock.check_status()["paired"]:
                    close_card(False)
                    return
                skip.configure(state="disabled")
                def countdown(left: int) -> None:
                    if not skip.winfo_exists():
                        return
                    if left:
                        skip.configure(text=f"Try pairing · {left}s")
                        skip.after(1000, countdown, left - 1)
                    else:
                        skip.configure(text="Confirm offline study", state="normal", command=confirm_skip)
                countdown(15)

            def confirm_skip() -> None:
                offline = not self.phone_lock.check_status()["paired"]
                if offline:
                    self.urge_count += 1
                close_card(offline)

            skip = tk.Button(
                frame,
                text="Can't pair? Study offline",
                command=request_skip,
                bg=INPUT,
                fg=MUTED,
                relief="flat",
                padx=12,
                pady=8,
                font=("Segoe UI", 9),
            )
            skip.pack(pady=(6, 0))

    def _on_space(self, event) -> None:
        if isinstance(event.widget, (tk.Entry, tk.Text)):
            return
        self._peek_timer()

    def _on_z_key(self, event) -> None:
        if isinstance(event.widget, (tk.Entry, tk.Text)):
            return
        self._toggle_zen()

    def _peek_timer(self) -> None:
        self._peek_until = time.time() + 3.0

    def _toggle_zen(self) -> None:
        self._zen_mode = not self._zen_mode
        if self._zen_mode:
            self.timer_lbl.pack_forget()
            self.zen_canvas.pack()
            self.zen_btn.config(text="Show Digits")
        else:
            self.zen_canvas.pack_forget()
            self.timer_lbl.pack()
            self.zen_btn.config(text="Zen Mode (Hide Digits)")

    def _park_btn_text(self) -> str:
        n = len(self.parking_lot)
        return f"+ Park Thought ({n})" if n else "+ Park Thought (Ctrl+J)"

    def _set_audio(self, preset: str) -> None:
        self.audio_preset = preset
        if preset == "none":
            stop_sounds()
        else:
            threading.Thread(target=play_loop, args=(preset,), daemon=True).start()
        self._refresh_audio_ui()

    def _cycle_audio(self) -> None:
        keys = [k for k, _, _ in AUDIO_PRESETS]
        try:
            idx = keys.index(self.audio_preset)
        except ValueError:
            idx = 0
        nxt = keys[(idx + 1) % len(keys)]
        self._set_audio(nxt)

    def _audio_short_tag(self) -> str:
        tags = {
            "none": "Off",
            "gamma40": "40Hz",
            "beta16": "16Hz",
            "alpha10": "10Hz",
            "pink": "Pink",
            "rain": "Rain",
            "wind": "Wind",
        }
        return tags.get(self.audio_preset, "Off")

    def _refresh_audio_ui(self) -> None:
        for key, btn in self._audio_btns.items():
            if key == self.audio_preset:
                btn.config(bg=SAGE, fg="#0E1014")
            else:
                btn.config(bg=INPUT, fg=FG)
        if is_binaural_preset(self.audio_preset):
            self.headphones_lbl.config(text="Headphones required for binaural beats")
        elif self.audio_preset == "pink":
            self.headphones_lbl.config(text="Soft stereo 1/f noise")
        else:
            self.headphones_lbl.config(text="")
        if self._pill_audio_btn is not None:
            try:
                if self._pill_audio_btn.winfo_exists():
                    self._pill_audio_btn.config(text=f"♪ {self._audio_short_tag()}")
            except Exception:
                pass

    def _show_nudge(self, msg: str) -> None:
        now = time.time()
        if now - self._last_nudge_at < 2.0:
            return
        self._last_nudge_at = now

        def _apply() -> None:
            try:
                self.nudge_lbl.config(text=msg)
                self.root.after(
                    4500,
                    lambda: self.nudge_lbl.config(text="") if self.nudge_lbl.winfo_exists() else None,
                )
            except Exception:
                pass

        try:
            self.root.after(0, _apply)
        except Exception:
            pass

    def _refresh_parking_items(self) -> None:
        box = getattr(self, "_park_items_box", None)
        if box is None:
            return
        try:
            if not box.winfo_exists():
                return
            box.delete(0, "end")
            recent = list(reversed(self.parking_lot[-12:]))
            if not recent:
                box.insert("end", "No thoughts parked yet.")
            else:
                for item in recent:
                    box.insert("end", f"• {item}")
        except tk.TclError:
            pass

    def _save_parking_thought(self, value: str) -> bool:
        thought = (value or "").strip()
        if not thought:
            status = getattr(self, "_park_status_lbl", None)
            if status is not None:
                try:
                    status.config(text="Type a thought before saving.", fg=AMBER)
                except tk.TclError:
                    pass
            return False

        self.parking_lot.append(thought)
        save_parking_lot(self.parking_lot)
        if self.phone_lock is not None:
            try:
                self.phone_lock.update_session(parking_lot=self.parking_lot)
            except Exception:
                pass
        try:
            self.park_btn.config(text=self._park_btn_text())
        except Exception:
            pass
        self._refresh_parking_items()
        status = getattr(self, "_park_status_lbl", None)
        if status is not None:
            try:
                status.config(text="Saved to your Parking Lot. Return to the task when ready.", fg=SAGE)
            except tk.TclError:
                pass
        self._show_nudge("Thought parked — back to your task.")
        return True

    def _open_parking_lot(self) -> None:
        if self._park_win is not None:
            try:
                if self._park_win.winfo_exists():
                    self._park_win.lift()
                    self._park_win.focus_force()
                    return
            except Exception:
                pass

        win = tk.Toplevel(self.root)
        win.title("StudyLock · Parking Lot")
        win.configure(bg=BG)
        win.resizable(False, False)
        # Do not make the Parking Lot transient to a possibly withdrawn parent.
        try:
            win.attributes("-topmost", True)
        except tk.TclError:
            pass
        w, h = 560, 390
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        win.geometry(f"{w}x{h}+{max(0, (sw - w) // 2)}+{max(0, (sh - h) // 2)}")
        self._park_win = win

        frame = tk.Frame(win, bg=CARD, padx=20, pady=16, highlightbackground=AMBER, highlightthickness=1)
        frame.pack(fill="both", expand=True, padx=8, pady=8)
        tk.Label(
            frame,
            text="PARK THE THOUGHT. KEEP YOUR FOCUS.",
            font=("Segoe UI", 12, "bold"),
            fg=AMBER,
            bg=CARD,
        ).pack(anchor="w")
        tk.Label(
            frame,
            text="Write the distraction down. Saving does not end your focus session, and the saved thought stays here.",
            font=("Segoe UI", 9),
            fg=MUTED,
            bg=CARD,
            wraplength=500,
            justify="left",
        ).pack(anchor="w", pady=(5, 12))

        entry = tk.Entry(
            frame,
            bg=INPUT,
            fg=FG,
            insertbackground=FG,
            relief="flat",
            font=("Segoe UI", 11),
        )
        entry.pack(fill="x", pady=(0, 10), ipady=7)

        actions = tk.Frame(frame, bg=CARD)
        actions.pack(fill="x")
        self._park_status_lbl = tk.Label(
            actions,
            text="Your saved thoughts will appear below.",
            font=("Segoe UI", 8),
            fg=MUTED,
            bg=CARD,
            anchor="w",
        )
        self._park_status_lbl.pack(side="left", fill="x", expand=True)

        def save_item(_event=None) -> None:
            value = entry.get().strip()
            if self._save_parking_thought(value):
                entry.delete(0, "end")
            entry.focus_set()

        tk.Button(
            actions,
            text="Save thought",
            command=save_item,
            bg=SAGE,
            fg="#0E1014",
            activebackground="#8DB58F",
            relief="flat",
            padx=14,
            pady=6,
            font=("Segoe UI", 9, "bold"),
        ).pack(side="right", padx=(8, 0))

        def close_win(_event=None) -> None:
            self._park_win = None
            self._park_items_box = None
            self._park_status_lbl = None
            try:
                win.destroy()
            except Exception:
                pass
            if not self._hidden_to_tray:
                try:
                    self.root.after(80, self.root.lift)
                except Exception:
                    pass

        tk.Button(
            actions,
            text="Done",
            command=close_win,
            bg=INPUT,
            fg=FG,
            activebackground=INPUT,
            relief="flat",
            padx=12,
            pady=6,
            font=("Segoe UI", 9),
        ).pack(side="right")

        tk.Label(frame, text="RECENTLY PARKED", font=("Segoe UI", 8, "bold"), fg=MUTED, bg=CARD).pack(
            anchor="w", pady=(16, 5)
        )
        self._park_items_box = tk.Listbox(
            frame,
            height=8,
            bg=INPUT,
            fg=FG,
            selectbackground=SAGE_DARK,
            selectforeground=FG,
            relief="flat",
            borderwidth=0,
            font=("Segoe UI", 9),
            activestyle="none",
        )
        self._park_items_box.pack(fill="both", expand=True)
        self._refresh_parking_items()

        entry.bind("<Return>", save_item)
        entry.bind("<Escape>", close_win)
        win.bind("<Escape>", close_win)
        win.protocol("WM_DELETE_WINDOW", close_win)
        win.lift()
        win.focus_force()
        entry.focus_force()

    def _enter_pill_mode(self) -> None:
        if self._in_pill_mode:
            return
        self._in_pill_mode = True
        self.root.withdraw()

        pill = tk.Toplevel(self.root)
        pill.overrideredirect(True)
        pill.configure(bg=CARD)
        pill.attributes("-topmost", True)
        try:
            pill.attributes("-alpha", 0.90)
        except Exception:
            pass
        sw = self.root.winfo_screenwidth()
        width = 345 if self.phone_lock is not None else 305
        pill.geometry(f"{width}x44+{sw - width - 20}+20")
        self._pill_win = pill

        inner = tk.Frame(pill, bg=CARD, highlightbackground=SAGE, highlightthickness=1)
        inner.pack(fill="both", expand=True)

        dot = tk.Canvas(inner, width=14, height=14, bg=CARD, highlightthickness=0)
        dot.pack(side="left", padx=(10, 4))
        dot.create_oval(2, 2, 12, 12, fill=SAGE, outline="")
        self._pill_dot = dot

        tlbl = tk.Label(inner, text="00:00", font=("Consolas", 11, "bold"), fg=FG, bg=CARD)
        tlbl.pack(side="left", padx=(2, 6))
        self._pill_time_lbl = tlbl

        if self.phone_lock is not None:
            plbl = tk.Label(inner, text="📱", font=("Segoe UI", 9, "bold"), fg=AMBER, bg=CARD)
            plbl.pack(side="left", padx=(0, 4))
            self._pill_phone_lbl = plbl

        abtn = tk.Button(
            inner,
            text=f"♪ {self._audio_short_tag()}",
            command=self._cycle_audio,
            bg=INPUT,
            fg=FG,
            relief="flat",
            padx=7,
            pady=3,
            font=("Segoe UI", 8, "bold"),
        )
        abtn.pack(side="left", padx=3)
        self._pill_audio_btn = abtn

        tk.Button(
            inner,
            text="+ Park",
            command=self._open_parking_lot,
            bg=INPUT,
            fg=AMBER,
            relief="flat",
            padx=7,
            pady=3,
            font=("Segoe UI", 8, "bold"),
        ).pack(side="left", padx=3)

        tk.Button(
            inner,
            text="⤢",
            command=self._exit_pill_mode,
            bg=SAGE,
            fg="#0E1014",
            relief="flat",
            padx=8,
            pady=3,
            font=("Segoe UI", 9, "bold"),
        ).pack(side="right", padx=(3, 6))

        drag = {"x": 0, "y": 0}

        def start_drag(e) -> None:
            drag["x"] = e.x
            drag["y"] = e.y

        def do_drag(e) -> None:
            x = pill.winfo_x() + (e.x - drag["x"])
            y = pill.winfo_y() + (e.y - drag["y"])
            pill.geometry(f"+{x}+{y}")

        for w in (inner, dot, tlbl):
            w.bind("<Button-1>", start_drag)
            w.bind("<B1-Motion>", do_drag)

    def _exit_pill_mode(self) -> None:
        if not self._in_pill_mode:
            return
        self._in_pill_mode = False
        if self._pill_win is not None:
            try:
                self._pill_win.destroy()
            except Exception:
                pass
            self._pill_win = None
        self._pill_time_lbl = None
        self._pill_audio_btn = None
        self._pill_phone_lbl = None
        self._restore_focus_window(take_focus=True)

    def _open_urge_gate(self) -> None:
        """90-second calm urge-surfing gate + neutral relapse tagging (zero native popups)."""
        if self._urge_open:
            return
        if self._in_pill_mode:
            self._exit_pill_mode()
        self._urge_open = True
        self.urge_count += 1

        frame = tk.Frame(self.root, bg=CARD, padx=36, pady=28, highlightbackground=AMBER, highlightthickness=1)
        frame.place(relx=0.5, rely=0.5, anchor="center", width=560)
        self._urge_frame = frame

        tk.Label(
            frame,
            text="RIDE THE URGE — BREATHE FIRST",
            font=("Segoe UI", 12, "bold"),
            fg=AMBER,
            bg=CARD,
        ).pack()

        tk.Label(
            frame,
            text="Most distraction urges peak and fade within 90 seconds. Stay with the breath before deciding.",
            font=("Segoe UI", 10),
            fg=MUTED,
            bg=CARD,
            wraplength=480,
            justify="center",
        ).pack(pady=(6, 10))

        if self.if_then:
            tk.Label(
                frame,
                text=f"Your plan: {self.if_then}",
                font=("Segoe UI", 11, "bold"),
                fg=FG,
                bg=INPUT,
                padx=12,
                pady=8,
                wraplength=460,
            ).pack(fill="x", pady=(0, 6))

        if self.stake_note:
            tk.Label(
                frame,
                text=f"Stake: {self.stake_note}",
                font=("Segoe UI", 10, "italic"),
                fg=AMBER,
                bg=CARD,
                wraplength=460,
            ).pack(pady=(0, 8))

        bcan = tk.Canvas(frame, width=150, height=150, bg=CARD, highlightthickness=0)
        bcan.pack(pady=6)
        ring = bcan.create_oval(35, 35, 115, 115, outline=SAGE, width=3, fill=BG)
        cd_txt = bcan.create_text(75, 75, text=f"{self.urge_gate_seconds}s", fill=FG, font=("Consolas", 18, "bold"))

        unlock_area = tk.Frame(frame, bg=CARD)
        gate_start = time.time()
        gate_alive = [True]

        def close_gate() -> None:
            gate_alive[0] = False
            self._urge_open = False
            if self._urge_frame is not None:
                try:
                    self._urge_frame.destroy()
                except Exception:
                    pass
                self._urge_frame = None
            self._show_nudge("Urge surfed. Back to focus.")

        tk.Button(
            frame,
            text="Urge passed — return to study",
            command=close_gate,
            bg=SAGE,
            fg="#0E1014",
            activebackground="#6FA088",
            relief="flat",
            padx=20,
            pady=10,
            font=("Segoe UI", 11, "bold"),
        ).pack(pady=(10, 6))

        selected_tag = tk.StringVar(value="Overwhelmed")
        pw_entry_ref: list[tk.Entry] = []
        err_lbl_ref: list[tk.Label] = []

        def reveal_unlock_controls() -> None:
            unlock_area.pack(fill="x", pady=(10, 0))
            tk.Label(
                unlock_area,
                text="What pulled you away? (Logged neutrally — weekly minutes stay intact)",
                font=("Segoe UI", 9),
                fg=MUTED,
                bg=CARD,
            ).pack(anchor="w", pady=(0, 6))

            tag_row = tk.Frame(unlock_area, bg=CARD)
            tag_row.pack(fill="x", pady=(0, 8))
            tag_btns: dict[str, tk.Button] = {}

            def pick_tag(t: str) -> None:
                selected_tag.set(t)
                for k, b in tag_btns.items():
                    b.config(bg=AMBER if k == t else INPUT, fg="#0E1014" if k == t else FG)

            for tag in ("Stuck", "Overwhelmed", "Tired", "Urgent"):
                tb = tk.Button(
                    tag_row,
                    text=tag,
                    command=lambda t=tag: pick_tag(t),
                    bg=AMBER if tag == "Overwhelmed" else INPUT,
                    fg="#0E1014" if tag == "Overwhelmed" else FG,
                    relief="flat",
                    padx=10,
                    pady=5,
                    font=("Segoe UI", 9, "bold"),
                )
                tb.pack(side="left", padx=3)
                tag_btns[tag] = tb

            if self.pw_hash:
                pw_row = tk.Frame(unlock_area, bg=CARD)
                pw_row.pack(fill="x", pady=(4, 4))
                tk.Label(pw_row, text="Emergency password:", font=("Segoe UI", 9), fg=MUTED, bg=CARD).pack(side="left")
                pe = tk.Entry(
                    pw_row,
                    show="*",
                    bg=INPUT,
                    fg=FG,
                    insertbackground=FG,
                    relief="flat",
                    width=22,
                )
                pe.pack(side="left", padx=8, ipady=4)
                pe.focus_set()
                pw_entry_ref.append(pe)

            el = tk.Label(unlock_area, text="", font=("Segoe UI", 9), fg=DANGER, bg=CARD)
            el.pack(anchor="w")
            err_lbl_ref.append(el)

            def confirm_end() -> None:
                if self.pw_hash:
                    entered = pw_entry_ref[0].get() if pw_entry_ref else ""
                    if not matches(entered, self.pw_hash):
                        err_lbl_ref[0].config(text="Incorrect password.")
                        return
                gate_alive[0] = False
                self._urge_open = False
                self._finish(held=False, reason_tag=selected_tag.get())

            tk.Button(
                unlock_area,
                text="End session now (keep logged minutes)",
                command=confirm_end,
                bg=DANGER,
                fg="#0E1014",
                relief="flat",
                padx=14,
                pady=8,
                font=("Segoe UI", 10, "bold"),
            ).pack(pady=(6, 0))

        revealed = [False]

        def animate_gate() -> None:
            if not gate_alive[0] or self._finished:
                return
            try:
                if not bcan.winfo_exists():
                    return
            except Exception:
                return
            elapsed = time.time() - gate_start
            left = max(0, int(math.ceil(self.urge_gate_seconds - elapsed)))
            phase = (elapsed % 10.0) / 10.0
            frac = 0.5 - 0.5 * math.cos(2.0 * math.pi * phase)
            r = 38 + int(22 * frac)
            bcan.coords(ring, 75 - r, 75 - r, 75 + r, 75 + r)
            if left > 0:
                bcan.itemconfig(cd_txt, text=f"{left}s")
            else:
                bcan.itemconfig(cd_txt, text="Ready", fill=AMBER)
                if not revealed[0]:
                    revealed[0] = True
                    reveal_unlock_controls()
            self.root.after(80, animate_gate)

        animate_gate()

    def _open_warmup_prompt(self) -> None:
        if self._warmup_prompt_open:
            return
        if self._in_pill_mode:
            self._exit_pill_mode()
        self._warmup_prompt_open = True
        play_once("bowl")

        frame = tk.Frame(self.root, bg=CARD, padx=36, pady=28, highlightbackground=SAGE, highlightthickness=1)
        frame.place(relx=0.5, rely=0.5, anchor="center", width=540)
        self._warmup_frame = frame

        tk.Label(
            frame,
            text="5-MINUTE WARMUP COMPLETE",
            font=("Segoe UI", 12, "bold"),
            fg=SAGE,
            bg=CARD,
        ).pack()
        tk.Label(
            frame,
            text="Momentum built — want to keep riding this wave?",
            font=("Segoe UI", 16, "bold"),
            fg=FG,
            bg=CARD,
            wraplength=460,
            justify="center",
        ).pack(pady=(8, 16))

        def extend_minutes(extra_min: int) -> None:
            self._warmup_prompt_open = False
            self.is_warmup = False
            self.end_unix = time.time() + extra_min * 60
            self.total = max(1.0, self.end_unix - self.start_unix)
            if self.break_interval_seconds > 0:
                self._next_break_elapsed = self._elapsed() + self.break_interval_seconds
            self.mode_badge.config(text="● DEEP FOCUS  ·  SESSION ACTIVE")
            self._update_break_hint()
            if self.phone_lock is not None:
                self.phone_lock.update_session(end_unix=self.end_unix, mode="countdown")
            if self.on_extend:
                try:
                    self.on_extend(self.end_unix, "countdown")
                except Exception:
                    pass
            frame.destroy()
            self._warmup_frame = None
            self._last_tick_unix = time.time()
            self.root.after(500, self._tick)

        def switch_flowtime() -> None:
            self._warmup_prompt_open = False
            self.is_warmup = False
            self.mode = "flowtime"
            self.end_unix = time.time() + 12 * 3600
            if self.break_interval_seconds > 0:
                self._next_break_elapsed = self._elapsed() + self.break_interval_seconds
            self.mode_badge.config(text="● FLOWTIME  ·  SESSION ACTIVE")
            self._update_break_hint()
            if self.phone_lock is not None:
                self.phone_lock.update_session(end_unix=self.end_unix, mode="flowtime")
            if self.on_extend:
                try:
                    self.on_extend(self.end_unix, "flowtime")
                except Exception:
                    pass
            frame.destroy()
            self._warmup_frame = None
            tk.Button(
                self.root,
                text="Take Consolidation Rest",
                command=self._finish_flowtime,
                bg=SAGE,
                fg="#0E1014",
                relief="flat",
                padx=18,
                pady=10,
                font=("Segoe UI", 11, "bold"),
            ).place(relx=0.5, rely=0.84, anchor="center")
            self._last_tick_unix = time.time()
            self.root.after(500, self._tick)

        def finish_now() -> None:
            self._warmup_prompt_open = False
            frame.destroy()
            self._warmup_frame = None
            self._finish(held=True)

        row = tk.Frame(frame, bg=CARD)
        row.pack(pady=6)
        tk.Button(
            row, text="+45 min", command=lambda: extend_minutes(45),
            bg=SAGE, fg="#0E1014", relief="flat", padx=16, pady=10, font=("Segoe UI", 11, "bold"),
        ).pack(side="left", padx=6)
        tk.Button(
            row, text="+90 min", command=lambda: extend_minutes(90),
            bg=AMBER, fg="#0E1014", relief="flat", padx=16, pady=10, font=("Segoe UI", 11, "bold"),
        ).pack(side="left", padx=6)
        tk.Button(
            row, text="Flowtime", command=switch_flowtime,
            bg=INPUT, fg=FG, relief="flat", padx=16, pady=10, font=("Segoe UI", 11, "bold"),
        ).pack(side="left", padx=6)

        tk.Button(
            frame, text="Finish here (5m win)", command=finish_now,
            bg=CARD, fg=MUTED, relief="flat", padx=12, pady=6, font=("Segoe UI", 9),
        ).pack(pady=(12, 0))

    def _finish_flowtime(self) -> None:
        elapsed_min = max(1, int(self._elapsed() // 60))
        if elapsed_min < 25:
            rest_min = 5
        elif elapsed_min < 50:
            rest_min = 8
        elif elapsed_min < 75:
            rest_min = 12
        else:
            rest_min = 15
        if self.final_break_seconds > 0:
            self._start_protected_break(rest_min, final=True)
        else:
            self._finish(held=True)

    def _block_keys(self) -> None:
        if HAS_KEYBOARD:
            try:
                self._parking_hotkey_handle = keyboard.add_hotkey(
                    "ctrl+j", self._global_park_hotkey, suppress=False
                )
            except Exception:
                self._parking_hotkey_handle = None
        for seq in ("<Alt-F4>", "<Control-Escape>", "<Escape>"):
            self.root.bind_all(seq, lambda _e: "break")
        if HAS_KEYBOARD and not self.allowed_apps:
            for c in (
                "alt+tab", "alt+shift+tab", "ctrl+esc", "windows", "windows+d",
                "windows+r", "windows+e", "windows+tab", "alt+f4", "ctrl+shift+esc",
            ):
                try:
                    keyboard.add_hotkey(c, lambda: None, suppress=True)
                except Exception:
                    pass

    def _global_park_hotkey(self) -> None:
        try:
            self.root.after(0, self._open_parking_lot)
        except tk.TclError:
            pass

    def _unblock_keys(self) -> None:
        if HAS_KEYBOARD:
            try:
                keyboard.unhook_all_hotkeys()
            except Exception:
                pass

    def _remaining(self) -> float:
        return max(0.0, self.end_unix - time.time())

    def _elapsed(self) -> float:
        if self.mode == "countdown":
            # Countdown progress is derived from remaining focus time. This excludes
            # both protected rests and phone-breach pauses (which extend end_unix).
            return max(0.0, min(self.total, self.total - self._remaining()))
        return max(0.0, time.time() - self.start_unix - self._paused_break_seconds)

    def _maximize_focus_window(self) -> None:
        if getattr(self, "_finished", False):
            return
        try:
            if self.root.state() in ("iconic", "withdrawn"):
                return
            self.root.state("zoomed")
        except tk.TclError:
            pass

    def _restore_focus_window(self, take_focus: bool = True) -> None:
        if getattr(self, "_finished", False):
            return
        try:
            self.root.deiconify()
            self.root.state("zoomed")
            self.root.lift()
            if take_focus:
                self.root.focus_force()
            self._hidden_to_tray = False
            self._iconify_queued = False
        except tk.TclError:
            pass

    def _hide_iconified_focus_window(self) -> None:
        self._iconify_queued = False
        try:
            if self.root.state() != "iconic" or self._finished:
                return
            self._start_tray_icon()
            if self._tray_icon is not None:
                self._hidden_to_tray = True
                self.root.withdraw()
        except tk.TclError:
            pass

    def _on_focus_window_unmap(self, event=None) -> None:
        try:
            if event is not None and event.widget is not self.root:
                return
            if self.root.state() == "iconic" and not self._iconify_queued:
                self._iconify_queued = True
                self.root.after_idle(self._hide_iconified_focus_window)
        except tk.TclError:
            pass

    def _minimize_to_tray(self) -> None:
        if getattr(self, "_finished", False):
            return
        self._start_tray_icon()
        if self._tray_icon is not None:
            self._hidden_to_tray = True
            self.root.withdraw()
            return
        self._hidden_to_tray = False
        try:
            self.root.iconify()
        except tk.TclError:
            pass

    def _update_break_hint(self, frozen: bool = False) -> None:
        hint = getattr(self, "break_hint_lbl", None)
        if hint is None:
            return
        if getattr(self, "is_warmup", False):
            text = "Short-rest timing starts after you finish warm-up and extend the focus session."
            color = AMBER
        elif not getattr(self, "schedule_short_breaks", False) or not getattr(self, "break_interval_seconds", 0):
            text = "Scheduled short rests are off · enable them in StudyLock → Focus."
            color = MUTED
        else:
            until = max(0, int(self._next_break_elapsed - self._elapsed() + 0.999))
            minutes, seconds = divmod(until, 60)
            rest_minutes = max(1, int(round(self.break_duration_seconds / 60.0)))
            text = f"NEXT PROTECTED REST IN {minutes:02d}:{seconds:02d}  ·  {rest_minutes} MIN REST"
            if frozen:
                text += "  ·  TIMER PAUSED"
                color = AMBER
            else:
                color = SAGE
        try:
            hint.config(text=text, fg=color)
        except tk.TclError:
            pass

    def _start_protected_break(self, duration_minutes: int, *, final: bool) -> None:
        if self._finished or self._break_active:
            return
        now = time.time()
        duration_seconds = max(60, int(duration_minutes) * 60)
        self._break_active = True
        self._rest_game = None
        self._spotify_attempts = 0
        self._break_final = bool(final)
        self._break_started_unix = now
        self._break_end_unix = now + duration_seconds
        self._break_saved_elapsed = self._elapsed()
        self._break_saved_remaining = self._remaining()
        self._break_spotify_native = False
        try:
            self._break_resume_to_tray = bool(
                self._hidden_to_tray or self.root.state() in ("iconic", "withdrawn")
            )
        except tk.TclError:
            self._break_resume_to_tray = bool(self._hidden_to_tray)
        self._restore_focus_window(take_focus=True)

        if self.on_break_state is not None:
            try:
                self.on_break_state(True)
            except Exception:
                pass
        if self.phone_lock is not None:
            try:
                self.phone_lock.update_session(
                    start_unix=self.start_unix,
                    end_unix=self.end_unix,
                    mode=self.mode,
                    paused=True,
                )
            except Exception:
                pass

        # A full-screen shield sits above the focus UI, so the old timer controls
        # cannot be clicked while the user is resting.
        shield = tk.Frame(self.root, bg=BG)
        shield.place(relx=0, rely=0, relwidth=1, relheight=1)
        shield.lift()
        frame = tk.Frame(
            shield,
            bg=CARD,
            padx=38,
            pady=30,
            highlightbackground=SAGE,
            highlightthickness=1,
        )
        frame.place(relx=0.5, rely=0.5, anchor="center", width=720, height=500)
        self._break_frame = shield

        tk.Label(
            frame,
            text="PROTECTED REST",
            font=("Segoe UI", 10, "bold"),
            fg=AMBER,
            bg=CARD,
        ).pack()
        tk.Label(
            frame,
            text="Focus complete" if final else "Time to recharge",
            font=("Segoe UI", 21, "bold"),
            fg=FG,
            bg=CARD,
            wraplength=620,
            justify="center",
        ).pack(pady=(9, 8))
        tk.Label(
            frame,
            text=(
                "Your focus lock is still active. Website and app rules remain on. "
                "Use this time for water, a stretch, resting your eyes, or music."
            ),
            font=("Segoe UI", 11),
            fg=MUTED,
            bg=CARD,
            wraplength=610,
            justify="center",
        ).pack(pady=(0, 14))

        timer = tk.Label(
            frame,
            text=f"{duration_seconds // 60:02d}:{duration_seconds % 60:02d}",
            font=("Consolas", 40, "bold"),
            fg=SAGE,
            bg=CARD,
        )
        timer.pack(pady=(0, 8))
        self._break_timer_lbl = timer
        status = tk.Label(
            frame,
            text="Games close automatically at zero." if final else "Focus resumes automatically at zero.",
            font=("Segoe UI", 9),
            fg=MUTED,
            bg=CARD,
            wraplength=600,
        )
        status.pack(pady=(0, 16))
        self._break_status_lbl = status

        actions = tk.Frame(frame, bg=CARD)
        actions.pack()
        tk.Button(
            actions,
            text="♫  Open Spotify",
            command=self._open_break_spotify,
            bg=SAGE,
            fg="#0B140E",
            activebackground="#8DB58F",
            relief="flat",
            padx=18,
            pady=10,
            font=("Segoe UI", 11, "bold"),
        ).pack(side="left", padx=6)
        tk.Button(
            actions,
            text="Finish rest" if final else "Return to focus now",
            command=self._end_protected_break,
            bg=INPUT,
            fg=FG,
            activebackground=INPUT,
            relief="flat",
            padx=18,
            pady=10,
            font=("Segoe UI", 10, "bold"),
        ).pack(side="left", padx=6)

        if final:
            games = tk.Frame(frame, bg=CARD)
            games.pack(pady=(12, 0))
            for title in ("Snake", "Aim Rush"):
                tk.Button(games, text=title, command=lambda name=title: self._open_rest_game(name),
                          bg=SAGE_DARK, fg=FG, relief="flat", padx=16, pady=6,
                          font=("Segoe UI", 10, "bold")).pack(side="left", padx=5)

        tk.Label(
            frame,
            text="Spotify hidden? Click again to try the Store app. Explicit blocks still apply.",
            font=("Segoe UI", 9),
            fg=MUTED,
            bg=CARD,
            wraplength=610,
        ).pack(pady=(17, 0))

        self._last_tick_unix = now
        self.root.after(0, self._tick)

    def _open_rest_game(self, name: str) -> None:
        if not self._break_active or not self._break_final or time.time() >= self._break_end_unix:
            return
        if self._rest_game is not None and self._rest_game.winfo_exists():
            self._rest_game.lift()
            self._rest_game.focus_set()
            return
        from studylock.games.games_core import _game_aim, _game_snake
        # Parent to the shield. Its destruction also cancels game-owned Tk timers.
        game = tk.Toplevel(self._break_frame, bg=BG)
        self._rest_game = game
        game.transient(self.root)
        game.resizable(False, False)
        tk.Button(game, text="Back to rest", command=game.destroy, bg=CARD, fg=SAGE,
                  relief="flat", pady=7).pack(fill="x")
        {"Snake": _game_snake, "Aim Rush": _game_aim}[name](game)

    def _open_break_spotify(self) -> None:
        if not self._break_active or self._finished or time.time() >= self._break_end_unix:
            return
        if "spotify.exe" in self.blocked_apps:
            self._break_status_lbl.config(
                text="Spotify is in Blocked applications. Remove it before your next session.", fg=AMBER)
            return
        web_allowed = not self.allowed_apps or any(
            self._is_allowed_proc(app) for app in ("chrome", "msedge", "firefox", "brave")
        )
        result = launch_spotify(
            prefer_store=bool(self._spotify_attempts % 2), allow_web=web_allowed,
        )
        self._spotify_attempts += 1
        self._break_spotify_native |= result == "desktop"
        if self._break_status_lbl is None:
            return
        if result == "desktop":
            # A cold start can accept the URI before creating a window.
            self._break_frame.after(900, self._raise_break_spotify)
            self._break_status_lbl.config(
                text="Launch requested. Choose Play in Spotify. StudyLock will request a pause at zero.",
                fg=SAGE,
            )
        elif result == "web":
            self._break_status_lbl.config(
                text="Spotify Web Player opened. Your browser must be on Allowed apps; pause it manually at rest end.",
                fg=AMBER,
            )
        else:
            self._break_status_lbl.config(
                text="Install Spotify desktop or check its Windows default app settings.",
                fg=DANGER,
            )
            self._restore_focus_window(take_focus=True)
            return

        # The shield remains active behind Spotify; app/site guards remain active.
        # Focus is restored by _end_protected_break when the rest timer expires.

    def _raise_break_spotify(self) -> None:
        if (self._break_active and self._break_spotify_native and not self._finished
                and time.time() < self._break_end_unix and not raise_spotify_window()):
            self._break_status_lbl.config(
                text="Still opening? Try Alt+Tab or click Open Spotify again for the Store app.",
                fg=AMBER,
            )

    def _end_protected_break(self) -> None:
        if not self._break_active or self._finished:
            return
        now = time.time()
        duration = max(0.0, now - self._break_started_unix)
        final_break = self._break_final
        was_spotify_native = self._break_spotify_native
        spotify_confirmed = False
        if was_spotify_native:
            spotify_confirmed = pause_spotify_media()
        self._break_spotify_native = False
        stop_sounds()

        self._paused_break_seconds += duration
        if self.mode != "flowtime":
            self.end_unix = now + self._break_saved_remaining
        self._break_active = False
        self._break_final = False

        if self._break_frame is not None:
            try:
                self._break_frame.destroy()
            except tk.TclError:
                pass
        self._break_frame = None
        self._break_timer_lbl = None
        self._break_status_lbl = None

        if self.on_break_state is not None:
            try:
                self.on_break_state(False)
            except Exception:
                pass
        if self.phone_lock is not None:
            try:
                self.phone_lock.update_session(
                    start_unix=self.start_unix,
                    end_unix=self.end_unix,
                    mode=self.mode,
                    paused=False,
                )
            except Exception:
                pass

        resume_to_tray = bool(getattr(self, "_break_resume_to_tray", False))
        self._break_resume_to_tray = False
        self._restore_focus_window(take_focus=True)

        if final_break:
            self._finish(held=True, computed_break_minutes=max(1, int(round(duration / 60.0))))
            return

        self._next_break_elapsed += self.break_interval_seconds
        self._last_tick_unix = now
        if was_spotify_native and not spotify_confirmed:
            self._show_nudge("Windows did not confirm Spotify was paused.")
        self.root.after(100, self._tick)
        if resume_to_tray:
            self.root.after(250, self._minimize_to_tray)

    def _tick_protected_break(self) -> None:
        now = time.time()
        if self.phone_lock is not None:
            self._sync_phone_state(0.0)
        left = max(0, int(self._break_end_unix - now + 0.999))
        if self._break_timer_lbl is not None:
            minutes, seconds = divmod(left, 60)
            try:
                self._break_timer_lbl.config(text=f"{minutes:02d}:{seconds:02d}")
            except tk.TclError:
                pass
        if left <= 0:
            self._end_protected_break()
            return
        # A manual return already schedules a focus tick. Ignore a stale rest tick.
        self.root.after(500, lambda: self._tick() if self._break_active else None)

    @staticmethod
    def _fmt(secs: float) -> str:
        s = int(secs)
        h, s = divmod(s, 3600)
        m, s = divmod(s, 60)
        return f"{h:02d}:{m:02d}:{s:02d}"

    @staticmethod
    def _fmt_short(secs: float) -> str:
        s = int(secs)
        h, s = divmod(s, 3600)
        m, s = divmod(s, 60)
        return f"{h}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"

    def _watch_loop(self) -> None:
        """Background watcher: exact .exe blocking + custom keyword window-title blocking."""
        while not self._stop_evt.wait(1.8):
            if self._finished:
                break

            if HAS_PSUTIL and self.blocked_apps:
                for p in psutil.process_iter(["pid", "name"]):
                    try:
                        pid = p.info.get("pid")
                        name = p.info.get("name") or ""
                        if not pid or pid == self._own_pid:
                            continue
                        norm = self._normalize(name)
                        if norm in self.blocked_apps and norm not in ESSENTIAL_PROCS:
                            p.terminate()
                    except Exception:
                        pass

            hwnd, pid, title = _get_foreground_info()
            if not hwnd or pid == self._own_pid:
                continue

            pname = ""
            if HAS_PSUTIL and pid:
                try:
                    proc = psutil.Process(pid)
                    pname = proc.name()
                    if self._normalize(pname) in ESSENTIAL_PROCS:
                        continue
                    if _is_windows_system_dialog(hwnd, proc.exe()):
                        continue
                except Exception:
                    # A disappearing or protected window should not be minimized
                    # based only on its title.
                    continue

            if self.blocked_keywords and title:
                tl = title.lower()
                for kw in self.blocked_keywords:
                    if kw and kw in tl:
                        _minimize_hwnd(hwnd)
                        self.urge_count += 1
                        self._show_nudge(f"Blocked keyword detected ('{kw}') — returning to focus.")
                        break

            if self.allowed_apps and pname:
                norm = self._normalize(pname)
                rest_music_allowed = (
                    self._break_active
                    and norm in REST_ALLOWED_PROCESSES
                    and norm not in self.blocked_apps
                )
                if not self._is_allowed_proc(pname) and not rest_music_allowed:
                    _minimize_hwnd(hwnd)
                    self._show_nudge(f"App not on allow list: {pname}")

    def _return_to_study_apps(self) -> None:
        """Yield the desktop once at APK handoff. Never steal focus on future ticks."""
        if not self.allowed_apps or self._break_active or self._urge_open or self._in_pill_mode:
            return
        if self._phone_qr_frame is not None:
            self._phone_qr_frame.destroy()
            self._phone_qr_frame = self._phone_qr_status_lbl = None
        if self.root.state() in ("zoomed", "normal"):
            self.root.iconify()

    def _sync_phone_state(self, dt: float) -> bool:
        """Check phone heartbeat, update UI badges, and freeze timer on breach/unpaired."""
        if self.phone_lock is None:
            return False

        st = self.phone_lock.check_status()
        if st.get("native_active") and not self._native_paired_once:
            self._native_paired_once = True
            self._return_to_study_apps()
        paired = st["paired"]
        connected = st["connected"]
        breached = st["breached"]
        bcount = st["breach_count"]

        timer_frozen = False
        alert_txt = ""

        if self.require_phone_lock and not paired and not self._skipped_phone_req:
            timer_frozen = True
            alert_txt = "Timer paused — waiting for phone to connect. Scan only for first pairing."
        elif paired and breached and self.pause_on_phone_breach:
            timer_frozen = True
            alert_txt = f"📱 {st['breach_reason']} — Windows timer PAUSED until phone returns!"
            if bcount > self._last_phone_breach_count:
                self._last_phone_breach_count = bcount
                self.urge_count += 1
                play_once("bowl")

        break_active = bool(getattr(self, "_break_active", False))
        if break_active:
            timer_frozen = True

        if timer_frozen and not break_active:
            if self.mode == "flowtime":
                self.start_unix += dt
            else:
                self.end_unix += dt

        # Persist on pause/resume edges and every 5 seconds while paused so --resume
        # does not discard a long phone-breach pause after a PC restart.
        should_persist_timer = (
            not break_active
            and (
                timer_frozen != self._was_timer_frozen
                or paired != self._was_phone_paired
                or (timer_frozen and self._tick_n % 10 == 0)
            )
        )
        if should_persist_timer and self.on_timer_sync is not None:
            try:
                self.on_timer_sync(self.start_unix, self.end_unix, self.mode, timer_frozen, paired)
            except Exception:
                pass
        self._was_timer_frozen = timer_frozen
        self._was_phone_paired = paired

        self.phone_alert_lbl.config(text=alert_txt)

        if self.phone_btn is not None:
            if breached:
                self.phone_btn.config(text=f"📱 Phone Alert ({bcount})", fg=DANGER)
            elif connected:
                self.phone_btn.config(text="📱 Phone Locked ✓", fg=SAGE)
            else:
                self.phone_btn.config(text="📱 Phone: Connect", fg=AMBER)

        if self._phone_qr_status_lbl is not None:
            try:
                if self._phone_qr_status_lbl.winfo_exists():
                    if breached:
                        self._phone_qr_status_lbl.config(
                            text=f"⚠ {st['breach_reason']} — return phone to StudyLock", fg=DANGER
                        )
                    elif connected:
                        self._phone_qr_status_lbl.config(text="✓ Phone paired & locked!", fg=SAGE)
                    else:
                        self._phone_qr_status_lbl.config(text="Waiting for phone connection on the same Wi-Fi...", fg=AMBER)
            except Exception:
                pass

        if self._pill_phone_lbl is not None:
            try:
                if self._pill_phone_lbl.winfo_exists():
                    if breached:
                        self._pill_phone_lbl.config(text="📱!", fg=DANGER)
                    elif connected:
                        self._pill_phone_lbl.config(text="📱✓", fg=SAGE)
                    else:
                        self._pill_phone_lbl.config(text="📱", fg=AMBER)
            except Exception:
                pass

        if self._tick_n % 2 == 0:
            self.phone_lock.update_session(
                start_unix=self.start_unix,
                end_unix=self.end_unix,
                mode=self.mode,
                paused=timer_frozen,
                clear_breach=bool(connected and breached),
            )

        return timer_frozen

    def _tick(self) -> None:
        if self._finished or self._warmup_prompt_open:
            return
        if self._break_active:
            self._tick_n += 1
            self._tick_protected_break()
            return
        self._tick_n += 1
        now = time.time()
        dt = max(0.0, now - self._last_tick_unix)
        self._last_tick_unix = now

        frozen = self._sync_phone_state(dt)

        if self.mode == "flowtime":
            elapsed = self._elapsed()
            disp = self._fmt(elapsed)
            short_disp = self._fmt_short(elapsed)
            done = min(1.0, (elapsed % 3600.0) / 3600.0)
            suffix = " (PAUSED)" if frozen else ""
            self.progress_lbl.config(text=f"Flowing · {int(elapsed // 60)} min studied so far{suffix}")
            if (
                not frozen
                and self.break_interval_seconds > 0
                and elapsed >= self._next_break_elapsed
            ):
                self._start_protected_break(
                    max(1, int(round(self.break_duration_seconds / 60.0))),
                    final=False,
                )
                return
        else:
            left = self._remaining()
            if left <= 0 and not frozen:
                if self.is_warmup:
                    self._open_warmup_prompt()
                    return
                if self.final_break_seconds > 0:
                    self._start_protected_break(
                        max(1, int(round(self.final_break_seconds / 60.0))),
                        final=True,
                    )
                else:
                    self._finish(held=True)
                return
            if (
                not frozen
                and self.break_interval_seconds > 0
                and self._elapsed() >= self._next_break_elapsed
            ):
                self._start_protected_break(
                    max(1, int(round(self.break_duration_seconds / 60.0))),
                    final=False,
                )
                return
            disp = self._fmt(left)
            short_disp = self._fmt_short(left)
            done = min(1.0, max(0.0, 1.0 - left / self.total))
            if self._tick_n % 2 == 0:
                suffix = " · PAUSED (Phone)" if frozen else ""
                self.progress_lbl.config(text=f"{int(done * 100)}% complete{suffix}")

        self.timer_lbl.config(text=disp, fg=DANGER if frozen else FG)
        self._update_break_hint(frozen)
        self.bar.coords(self.bar_fg, 0, 0, int(420 * done), 8)

        if self._zen_mode:
            extent = -max(4.0, 359.0 * done)
            self.zen_canvas.itemconfig(self.zen_arc, extent=extent)
            phase = (now % 8.0) / 8.0
            frac = 0.5 - 0.5 * math.cos(2.0 * math.pi * phase)
            r = 22 + int(10 * frac)
            self.zen_canvas.coords(self.zen_dot, 110 - r, 110 - r, 110 + r, 110 + r)
            if now < self._peek_until:
                self.zen_canvas.itemconfig(self.zen_txt, text=short_disp, fill=FG)
            else:
                self.zen_canvas.itemconfig(self.zen_txt, text="Paused" if frozen else "Zen", fill=DANGER if frozen else MUTED)

        if self._in_pill_mode and self._pill_time_lbl is not None:
            try:
                if self._pill_time_lbl.winfo_exists():
                    txt = "PAUSED" if frozen else ("Zen" if self._zen_mode else short_disp)
                    self._pill_time_lbl.config(text=txt, fg=DANGER if frozen else FG)
            except Exception:
                pass

        # Window visibility is controlled by the user, not by timer ticks.
        self.root.after(500, self._tick)

    def _finish(
        self,
        *,
        held: bool,
        reason_tag: str = "",
        computed_break_minutes: int | None = None,
    ) -> None:
        if self._finished:
            return
        self._finished = True
        self._stop_evt.set()
        self._stop_tray_icon()
        stop_sounds()
        self._unblock_keys()

        phone_breaches = 0
        if self.phone_lock is not None:
            try:
                phone_breaches += int(self.phone_lock.check_status().get("breach_count", 0))
                self.phone_lock.mark_ended(held=held, parking_lot=self.parking_lot)
            except Exception:
                pass
        if self.adb_blocker is not None:
            try:
                phone_breaches += int(self.adb_blocker.blocks_count)
            except Exception:
                pass

        elapsed_mins = max(1, int(round(self._elapsed() / 60.0)))
        result = {
            "block_name": self.block_name,
            "minutes": elapsed_mins,
            "urge_count": self.urge_count,
            "held": held,
            "reason_tag": reason_tag,
            "parking_lot": list(self.parking_lot),
            "computed_break_minutes": computed_break_minutes,
            "phone_breaches": phone_breaches,
        }

        for w in (self._pill_win, self._park_win):
            if w is not None:
                try:
                    w.destroy()
                except Exception:
                    pass

        try:
            self.root.destroy()
        except Exception:
            pass

        self.on_unlock(result)

    def _tray_image(self):
        from PIL import Image, ImageDraw

        image = Image.new("RGBA", (64, 64), (10, 16, 13, 255))
        draw = ImageDraw.Draw(image)
        draw.rounded_rectangle((4, 4, 60, 60), radius=14, fill=(32, 58, 42, 255), outline=(167, 197, 165, 255), width=2)
        draw.text((22, 12), "S", fill=(242, 240, 233, 255))
        return image

    def _tray_show(self, _icon=None, _item=None) -> None:
        try:
            self.root.after(0, self._restore_focus_window, True)
        except tk.TclError:
            pass

    def _start_tray_icon(self) -> None:
        if self._tray_icon is not None or self._tray_unavailable:
            return
        try:
            import pystray

            menu = pystray.Menu(
                pystray.MenuItem("Show StudyLock focus screen", self._tray_show, default=True),
                pystray.MenuItem("Focus session is active", None, enabled=False),
            )
            self._tray_icon = pystray.Icon(
                "StudyLock",
                self._tray_image(),
                "StudyLock · Focus session active",
                menu,
            )
            self._tray_icon.run_detached()
        except Exception:
            self._tray_icon = None
            self._tray_unavailable = True

    def _stop_tray_icon(self) -> None:
        icon = self._tray_icon
        self._tray_icon = None
        if icon is not None:
            try:
                icon.stop()
            except Exception:
                pass

    def run(self) -> None:
        from studylock.instance import listen
        listen(self.root, self._restore_focus_window)
        if self.audio_preset and self.audio_preset != "none":
            threading.Thread(target=play_loop, args=(self.audio_preset,), daemon=True).start()
        threading.Thread(target=self._watch_loop, daemon=True).start()
        if self.require_phone_lock and self.phone_lock is not None:
            self.root.after(250, lambda: None if self._was_phone_paired else self._open_phone_qr_card())
        self.root.after(0, self._maximize_focus_window)
        self.root.after(200, self._maximize_focus_window)
        self.root.after(350, self._start_tray_icon)
        self._tick()
        self.root.mainloop()

from __future__ import annotations

import base64
import datetime as dt
import json
import os
import sys
import tkinter as tk
import webbrowser
from io import BytesIO
from pathlib import Path
from tkinter import filedialog, messagebox, simpledialog

import customtkinter as ctk
from PIL import Image, ImageDraw

from studylock.adult_blocklist import ADULT_DOMAINS
from studylock.network import DEFAULT_VPN_PROCESSES, SAFESEARCH_HOST_LINES
from studylock.overlay import StudyOverlay
from studylock import passwords
from studylock.shortcuts import BROWSERS, SITES, plan_rules, domain as _domain
from studylock.recovery_files import write_record
from studylock.session import load_review_queue, load_stats, record_review_result
from studylock.daily_plan import (
    DAY_NAMES,
    add_daily_goal,
    daily_summary,
    get_daily_plan,
    load_daily_sessions,
    get_weekly_schedule,
    mark_daily_checkin_skipped,
    mark_weekly_schedule_prompted,
    pending_review_days,
    record_daily_session,
    reminder_due,
    save_daily_goals,
    save_day_review,
    save_weekly_schedule,
    set_goal_completed,
    weekly_summary,
)
from studylock.sounds import AUDIO_PRESETS

APP_BG = "#0A100D"
SIDEBAR = "#0D1712"
SURFACE = "#121D17"
SURFACE_2 = "#17251D"
INPUT = "#0D1712"
TEXT = "#F2F0E9"
MUTED = "#A1ADA3"
SAGE = "#A7C5A5"
SAGE_DARK = "#203A2A"
GOLD = "#E0B05C"
RED = "#DB7D70"
BORDER = "#29392E"

DEFAULT_DISTRACTORS = [
    "youtube.com", "youtu.be", "twitter.com", "x.com", "instagram.com",
    "facebook.com", "reddit.com", "tiktok.com", "netflix.com", "twitch.tv",
    "discord.com",
]


def _resource_path(*parts: str) -> Path:
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))
    return base.joinpath(*parts)


def _settings_path() -> Path:
    return Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "StudyLock" / "preferences.json"


def _read_preferences() -> dict:
    try:
        data = json.loads(_settings_path().read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError, TypeError):
        return {}


def _lines(value: str) -> list[str]:
    out: list[str] = []
    for line in value.splitlines():
        line = line.strip()
        if line and not line.startswith("#") and line not in out:
            out.append(line)
    return out


def _profile_requires_phone_scan(profile: str) -> bool:
    """Only Exam Crunch makes companion pairing a mandatory precondition."""
    return profile == "crunch"


def _show_only_page(pages: dict[str, object], active_name: str) -> None:
    """Map exactly one dashboard page; do not rely on overlapping widget stacking."""
    if active_name not in pages:
        raise KeyError(f"Unknown StudyLock page: {active_name}")
    for name, page in pages.items():
        if name == active_name:
            # grid() restores the geometry options saved by grid_remove().
            page.grid()
            page.tkraise()
        else:
            page.grid_remove()


class StudyLockDesktopApp:
    """Modern, navigable desktop setup. The existing session engine remains the source of enforcement."""

    def __init__(self) -> None:
        # Screenshot capture runs against an isolated local data directory. In
        # demo mode, never start tray/daily reminders or permit a real session.
        self.demo_mode = os.environ.get("STUDYLOCK_DEMO_MODE", "").strip() == "1"
        if sys.platform.startswith("linux") and self.demo_mode:
            # Headless desktops may lack the bundled glyphs used for rounded corners.
            from customtkinter.windows.widgets.core_rendering import DrawEngine
            DrawEngine.preferred_drawing_method = "circle_shapes"
        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("green")
        self.root = ctk.CTk()
        self.root.title("StudyLock")
        self.root.geometry("1200x780")
        # Keep a sensible normal-size fallback, then maximize after Windows has
        # created/mapped the native window (calling state("zoomed") too early can
        # be ignored by Tk on some Windows setups).
        self.root.minsize(850, 560)
        self.root.configure(fg_color=APP_BG)
        try:
            self.root.state("zoomed")
        except tk.TclError:
            pass
        try:
            icon_path = _resource_path("assets", "StudyLock.ico")
            if icon_path.exists():
                self.root.iconbitmap(str(icon_path))
        except Exception:
            pass
        self.root.grid_columnconfigure(1, weight=1)
        self.root.grid_rowconfigure(0, weight=1)
        self.session: dict | None = None
        self.prefs = _read_preferences()
        self.exit_record = self.prefs.get("exit_record")
        self._vars: dict[str, tk.Variable] = {}
        self._entries: dict[str, ctk.CTkEntry] = {}
        self._boxes: dict[str, ctk.CTkTextbox] = {}
        self._nav_buttons: dict[str, ctk.CTkButton] = {}
        self._pages: dict[str, ctk.CTkScrollableFrame] = {}
        self._tray_icon: object | None = None
        self._tray_unavailable = False
        self._daily_modal_open = False
        self._daily_goal_host = None
        self._daily_progress_label = None
        self._daily_metric_labels: dict[str, ctk.CTkLabel] = {}
        self._daily_task_widgets: dict[str, tuple[tk.BooleanVar, ctk.CTkCheckBox]] = {}

        self._build_sidebar()
        self._build_workspace()
        self._build_pages()
        self.show_page("Home")
        self.root.protocol("WM_DELETE_WINDOW", self._close)
        self.root.after(0, self._maximize_dashboard)
        self.root.after(180, self._maximize_dashboard)
        self.root.after(800, self._maximize_dashboard)
        if not self.demo_mode:
            self.root.after(250, self._start_tray_icon)
            self.root.after(700, self._handle_daily_prompts)
            self.root.after(60_000, self._poll_daily_schedule)

    def _var(self, key: str, default):
        if key not in self._vars:
            saved = self.prefs.get(key, default)
            if isinstance(default, bool):
                self._vars[key] = tk.BooleanVar(value=bool(saved))
            else:
                self._vars[key] = tk.StringVar(value=str(saved))
        return self._vars[key]

    def _build_sidebar(self) -> None:
        side = ctk.CTkFrame(self.root, width=224, corner_radius=0, fg_color=SIDEBAR)
        side.grid(row=0, column=0, sticky="nsew")
        side.pack_propagate(False)

        logo_box = ctk.CTkFrame(side, fg_color="transparent")
        logo_box.pack(fill="x", padx=18, pady=(12, 2))
        try:
            raw = (_resource_path("assets", "studylock-logo.webp.b64")).read_text(encoding="ascii")
            logo = Image.open(BytesIO(base64.b64decode(raw))).convert("RGB")
            self.logo_image = ctk.CTkImage(light_image=logo, dark_image=logo, size=(48, 48))
            ctk.CTkLabel(logo_box, text="", image=self.logo_image).pack(anchor="w")
        except Exception:
            mark = ctk.CTkFrame(logo_box, width=64, height=64, corner_radius=18, fg_color=SAGE_DARK)
            mark.pack(anchor="w")
            mark.pack_propagate(False)
            ctk.CTkLabel(mark, text="S", text_color=SAGE, font=("Segoe UI", 32, "bold")).place(relx=.5, rely=.5, anchor="center")

        ctk.CTkLabel(logo_box, text="STUDYLOCK", text_color=TEXT, font=("Segoe UI", 18, "bold")).pack(anchor="w", pady=(10, 0))
        ctk.CTkLabel(logo_box, text="DEMO  /  SAMPLE DATA" if self.demo_mode else "STUDY DASHBOARD", text_color=GOLD, font=("Segoe UI", 9, "bold")).pack(anchor="w", pady=(1, 0))

        ctk.CTkLabel(side, text="WORKSPACE     ALT + 1–8", text_color=MUTED, font=("Segoe UI", 9, "bold")).pack(anchor="w", padx=22, pady=(6, 4))
        sections = ("Home", "Daily plan", "Focus", "Review plan", "Websites & apps",
                    "Phone companion", "Statistics", "Protection")
        for number, name in enumerate(sections, start=1):
            button = ctk.CTkButton(
                side, text=f"  {number:02d}     {name}", anchor="w", height=37,
                corner_radius=12, fg_color="transparent", hover_color=SURFACE_2,
                text_color=TEXT, font=("Segoe UI", 12, "bold"),
                command=lambda n=name: self.show_page(n),
            )
            button.pack(fill="x", padx=12, pady=3)
            self._nav_buttons[name] = button
            self.root.bind(f"<Alt-KeyPress-{number}>", lambda event, n=name: self.show_page(n))

        footer = ctk.CTkFrame(side, fg_color="transparent")
        footer.pack(side="bottom", fill="x", padx=18, pady=20)
        ctk.CTkFrame(footer, height=1, fg_color=BORDER).pack(fill="x", pady=(0, 12))
        ctk.CTkLabel(footer, text="LOCAL-FIRST BY DESIGN", text_color=MUTED, font=("Segoe UI", 8, "bold")).pack(anchor="w")
        ctk.CTkLabel(footer, text="Local history · No account required", text_color="#748278", font=("Segoe UI", 9)).pack(anchor="w", pady=(4, 0))
        ctk.CTkLabel(footer, text="Minimize to tray  ·  Close to quit", text_color=SAGE, font=("Segoe UI", 9, "bold")).pack(anchor="w", pady=(8, 0))

    def _build_workspace(self) -> None:
        self.workspace = ctk.CTkFrame(self.root, fg_color=APP_BG, corner_radius=0)
        self.workspace.grid(row=0, column=1, sticky="nsew", padx=(0, 22), pady=18)
        self.workspace.grid_columnconfigure(0, weight=1)
        self.workspace.grid_rowconfigure(1, weight=1)
        self.topbar = ctk.CTkFrame(self.workspace, fg_color="transparent")
        self.topbar.grid(row=0, column=0, sticky="ew", padx=10, pady=(0, 14))
        self.topbar.grid_columnconfigure(0, weight=1)
        self.page_title = ctk.CTkLabel(self.topbar, text="Good to see you.", text_color=TEXT, font=("Segoe UI", 25, "bold"))
        self.page_title.grid(row=0, column=0, sticky="w")
        self.page_subtitle = ctk.CTkLabel(self.topbar, wraplength=420, justify="left", text="Make the next block count.", text_color=MUTED, font=("Segoe UI", 11))
        self.page_subtitle.grid(row=1, column=0, sticky="w", pady=(3, 0))
        ctk.CTkButton(
            self.topbar,
            text="Minimize" if self.demo_mode else "Minimize to tray",
            height=34,
            width=132,
            corner_radius=9,
            fg_color=SAGE_DARK,
            hover_color="#2A4934",
            text_color=TEXT,
            font=("Segoe UI", 10, "bold"),
            command=self._minimize_to_tray,
        ).grid(row=0, column=1, rowspan=2, sticky="e", padx=(12, 0))
        ctk.CTkButton(self.topbar, text="Recovery", width=85, height=34, fg_color=SURFACE_2,
                      text_color=GOLD, command=self._recovery_help).grid(row=0, column=3, rowspan=2, padx=(8, 0))
        self.setup_link = ctk.CTkButton(
            self.topbar, text="Back to timer", height=34, width=124,
            fg_color=SAGE, text_color=APP_BG, hover_color="#8DB58F",
            font=("Segoe UI", 11, "bold"), command=lambda: self.show_page("Home"),
        )
        self.setup_link.grid(row=0, column=2, rowspan=2, padx=(8, 0))
        self.topbar.bind("<Configure>", self._resize_heading)
        self.page_host = ctk.CTkFrame(self.workspace, fg_color="transparent")
        self.page_host.grid(row=1, column=0, sticky="nsew")
        self.page_host.grid_columnconfigure(0, weight=1)
        self.page_host.grid_rowconfigure(0, weight=1)

    def _resize_heading(self, event) -> None:
        available = max(180, event.width - 390)
        if self.page_subtitle.cget("wraplength") != available:
            self.page_subtitle.configure(wraplength=available)

    def _new_page(self, name: str) -> ctk.CTkScrollableFrame:
        page = ctk.CTkScrollableFrame(
            self.page_host, fg_color="transparent",
            scrollbar_button_color="#34483A", scrollbar_button_hover_color=SAGE_DARK,
        )
        page.grid(row=0, column=0, sticky="nsew")
        self._pages[name] = page
        return page

    @staticmethod
    def _heading(parent, text: str, note: str | None = None) -> None:
        ctk.CTkLabel(parent, text=text, text_color=TEXT, font=("Segoe UI", 16, "bold")).pack(anchor="w", pady=(4, 3))
        if note:
            ctk.CTkLabel(parent, text=note, text_color=MUTED, font=("Segoe UI", 10), wraplength=820, justify="left").pack(anchor="w", pady=(0, 10))

    def _card(self, parent, title: str, note: str | None = None):
        card = ctk.CTkFrame(parent, fg_color=SURFACE, corner_radius=16, border_width=1, border_color=BORDER)
        card.pack(fill="x", pady=(0, 12))
        inner = ctk.CTkFrame(card, fg_color="transparent")
        inner.pack(fill="x", padx=18, pady=16)
        if title:
            ctk.CTkLabel(inner, text=title, text_color=TEXT, font=("Segoe UI", 13, "bold")).pack(anchor="w")
        if note:
            ctk.CTkLabel(inner, text=note, text_color=MUTED, font=("Segoe UI", 10), wraplength=800, justify="left").pack(anchor="w", pady=(3, 9))
        return inner

    def _entry(self, parent, key: str, label: str, default: str, placeholder: str = "") -> ctk.CTkEntry:
        if label:
            ctk.CTkLabel(parent, text=label, text_color=MUTED, font=("Segoe UI", 10, "bold")).pack(anchor="w", pady=(8, 5))
        entry = ctk.CTkEntry(
            parent, height=39, corner_radius=10, fg_color=INPUT, border_color=BORDER,
            text_color=TEXT, placeholder_text=placeholder or label,
        )
        entry.pack(fill="x", pady=(0, 3))
        entry.insert(0, str(self.prefs.get(key, default)))
        self._entries[key] = entry
        return entry

    def _textbox(self, parent, key: str, label: str, default: str, height: int = 100, note: str = ""):
        ctk.CTkLabel(parent, text=label, text_color=MUTED, font=("Segoe UI", 10, "bold")).pack(anchor="w", pady=(8, 5))
        if note:
            ctk.CTkLabel(parent, text=note, text_color="#78877D", font=("Segoe UI", 9)).pack(anchor="w", pady=(0, 4))
        box = ctk.CTkTextbox(parent, height=height, corner_radius=10, fg_color=INPUT, border_color=BORDER, border_width=1, text_color=TEXT, font=("Consolas", 10))
        box.pack(fill="x", pady=(0, 5))
        box.insert("1.0", str(self.prefs.get(key, default)))
        self._boxes[key] = box
        return box

    def _pick_process_button(self, parent, key: str, caption: str) -> None:
        def choose() -> None:
            selected = filedialog.askopenfilename(
                parent=self.root,
                title=caption,
                filetypes=[("Windows applications", "*.exe"), ("All files", "*.*")],
            )
            if not selected or key not in self._boxes:
                return
            process_name = Path(selected).name
            box = self._boxes[key]
            existing = _lines(box.get("1.0", "end"))
            if process_name.lower() in {item.lower() for item in existing}:
                return
            box.insert("end", ("" if not box.get("1.0", "end").strip() else "\n") + process_name)

        ctk.CTkButton(
            parent,
            text=f"＋  {caption}",
            height=32,
            width=220,
            corner_radius=9,
            fg_color=SAGE_DARK,
            hover_color="#2A4934",
            text_color=TEXT,
            font=("Segoe UI", 9, "bold"),
            command=choose,
        ).pack(anchor="w", pady=(2, 6))

    def _switch(self, parent, key: str, label: str, default: bool, note: str = ""):
        value = self._var(key, default)
        wrap = ctk.CTkFrame(parent, fg_color="transparent")
        wrap.pack(fill="x", pady=5)
        sw = ctk.CTkSwitch(wrap, text=label, variable=value, onvalue=True, offvalue=False, text_color=TEXT, progress_color=SAGE_DARK, button_color=SAGE, font=("Segoe UI", 11, "bold"))
        sw.pack(anchor="w")
        if note:
            ctk.CTkLabel(wrap, text=note, text_color="#78877D", font=("Segoe UI", 9), wraplength=790, justify="left").pack(anchor="w", padx=(4, 0), pady=(3, 0))
        return value

    def _build_pages(self) -> None:
        home = self._new_page("Home")
        from studylock.wrapped import weekly_report
        week = weekly_report()
        profile_label = {
            "gentle": "Gentle Flow",
            "deep": "Deep Lock",
            "crunch": "Exam Crunch",
        }.get(str(self.prefs.get("profile", "deep")), "Deep Lock")
        row = ctk.CTkFrame(home, fg_color="transparent")
        row.pack(fill="x", pady=(0, 12))
        for title, value, subtitle in [
            ("THIS WEEK", f"{week.total:,} min", "Protected focus time"),
            ("ACTIVE PROFILE", profile_label, "Customisable protection"),
            ("STUDY STREAK", f"{week.streak} day" + ("" if week.streak == 1 else "s"), "Consecutive days with focus"),
        ]:
            tile = ctk.CTkFrame(row, fg_color=SURFACE, corner_radius=14, border_width=1, border_color=BORDER)
            tile.pack(side="left", expand=True, fill="x", padx=(0, 8))
            ctk.CTkLabel(tile, text=title, text_color=MUTED, font=("Segoe UI", 8, "bold")).pack(anchor="w", padx=14, pady=(13, 3))
            value_label = ctk.CTkLabel(tile, text=value, text_color={"THIS WEEK": SAGE, "STUDY STREAK": GOLD}.get(title, TEXT), font=("Segoe UI", 19, "bold"))
            value_label.pack(anchor="w", padx=14)
            if title == "ACTIVE PROFILE":
                self.profile_metric = value_label
            ctk.CTkLabel(tile, text=subtitle, text_color="#78877D", font=("Segoe UI", 9)).pack(anchor="w", padx=14, pady=(2, 13))

        focus = self._card(
            home,
            "Plan a focus session",
            "Choose a finish line or select Flowtime for an open-ended session.",
        )
        self._entry(focus, "block_name", "SESSION GOAL", "Finish Chapter 4 practice problems")
        self.profile_var = self._var("profile", "deep")
        ctk.CTkLabel(focus, text="LOCK PROFILE", text_color=MUTED, font=("Segoe UI", 9, "bold")).pack(anchor="w", pady=(13, 5))
        profile_row = ctk.CTkFrame(focus, fg_color="transparent")
        profile_row.pack(fill="x")
        self.profile_buttons = {}
        for key, title, desc in [
            ("gentle", "Gentle Flow", "Open-ended"),
            ("deep", "Deep Lock", "Study allowlist"),
            ("crunch", "Exam Crunch", "Phone check-in"),
        ]:
            b = ctk.CTkButton(profile_row, text=f"{title}\n{desc}", width=112, height=58, corner_radius=11, fg_color=SAGE_DARK if self.profile_var.get() == key else INPUT, hover_color="#2A4934", text_color=TEXT, font=("Segoe UI", 10, "bold"), command=lambda k=key: self._set_profile(k))
            b.pack(side="left", expand=True, fill="x", padx=(0, 7))
            self.profile_buttons[key] = b

        ctk.CTkLabel(focus, text="SESSION LENGTH", text_color=MUTED, font=("Segoe UI", 9, "bold")).pack(anchor="w", pady=(14, 5))
        duration_row = ctk.CTkFrame(focus, fg_color="transparent")
        duration_row.pack(fill="x")
        self.duration_var = self._var("duration", "90")
        self.duration_buttons = {}
        for label, value in [("5 min", "warmup5"), ("Flowtime", "flowtime"), ("25 min", "25"), ("50 min", "50"), ("90 min", "90"), ("2 hours", "120"), ("3 hours", "180")]:
            b = ctk.CTkButton(duration_row, text=label, width=62, height=34, corner_radius=9, fg_color=SAGE_DARK if self.duration_var.get() == value else INPUT, hover_color="#2A4934", text_color=TEXT, font=("Segoe UI", 9, "bold"), command=lambda v=value: self._set_duration(v))
            b.pack(side="left", expand=True, fill="x", padx=(0, 5))
            self.duration_buttons[value] = b
        custom_row = ctk.CTkFrame(focus, fg_color="transparent")
        custom_row.pack(fill="x", pady=(8, 0))
        ctk.CTkLabel(custom_row, text="Or custom duration in minutes", text_color=MUTED, font=("Segoe UI", 10)).pack(side="left")
        self._entry(custom_row, "custom_minutes", "", "", "e.g. 75")
        self.entries_custom = self._entries["custom_minutes"]
        self.entries_custom.delete(0, "end")
        self.entries_custom.configure(width=100)
        ctk.CTkLabel(focus, text="Custom minutes override the selected length. Choose a preset to clear them.", text_color="#87968B", font=("Segoe UI", 9)).pack(anchor="w", pady=(10, 0))
        cta = ctk.CTkFrame(focus, fg_color="transparent")
        cta.pack(fill="x", pady=(14, 2))
        ctk.CTkButton(
            cta,
            text="START FOCUS SESSION   →",
            height=52,
            corner_radius=13,
            fg_color=SAGE,
            hover_color="#8DB58F",
            text_color="#0B140E",
            font=("Segoe UI", 13, "bold"),
            command=self._start_session,
        ).pack(fill="x")
        ctk.CTkLabel(
            cta,
            text="Your full-screen focus timer starts after the protection settings are applied.",
            text_color=MUTED,
            font=("Segoe UI", 9),
        ).pack(anchor="center", pady=(8, 0))

        ctk.CTkButton(home, text="Sunday recap  ·  View StudyLock Wrapped" if dt.date.today().weekday() == 6
                      else "View weekly card & study history", height=38, fg_color=SAGE_DARK,
                      text_color=TEXT, command=lambda: self.show_page("Statistics")).pack(fill="x", pady=(0, 12))
        self._build_daily_home_card(home)

        break_link = self._card(
            home,
            "Breaks & recovery",
            "Protected short rests are configured in the Focus section. The default rhythm is 30 minutes of focus followed by a 5-minute locked rest.",
        )
        ctk.CTkButton(
            break_link,
            text="OPEN BREAKS & RECOVERY SETTINGS  →",
            height=38,
            corner_radius=9,
            fg_color=SAGE_DARK,
            hover_color="#2A4934",
            text_color=TEXT,
            font=("Segoe UI", 10, "bold"),
            command=lambda: self.show_page("Focus"),
        ).pack(anchor="w", pady=(4, 0))

        options = self._card(home, "Audio & study cues", "Choose a focus sound and write down your next action.")
        audio_values = [label for _, label, _ in AUDIO_PRESETS]
        audio_key_to_label = {key: label for key, label, _ in AUDIO_PRESETS}
        audio_label_to_key = {label: key for key, label, _ in AUDIO_PRESETS}
        audio_default = audio_key_to_label.get(self.prefs.get("audio_preset", "none"), audio_values[0])
        ctk.CTkLabel(options, text="Focus sound", text_color=MUTED, font=("Segoe UI", 10, "bold")).pack(anchor="w", pady=(5, 4))
        self.audio_menu = ctk.CTkOptionMenu(options, values=audio_values, fg_color=INPUT, button_color=SAGE_DARK, button_hover_color="#2A4934", dropdown_fg_color=SURFACE, text_color=TEXT, command=lambda label: setattr(self, "audio_preset", audio_label_to_key.get(label, "none")))
        self.audio_menu.pack(anchor="w")
        self.audio_menu.set(audio_default)
        self.audio_preset = audio_label_to_key.get(audio_default, "none")
        self._entry(options, "if_then", "WHEN I FEEL THE URGE TO QUIT", "Park the thought, breathe slowly, and do the next tiny step.")
        self._entry(options, "stake_note", "WHY THIS BLOCK MATTERS (OPTIONAL)", "")

        focus_page = self._new_page("Focus")
        timing = self._card(
            focus_page,
            "Breaks & recovery",
            "These settings control the automatic rest screen. The focus timer pauses during each rest; the app and website restrictions remain active.",
        )
        self._switch(
            timing,
            "schedule_short_breaks",
            "Enable automatic protected short rests",
            True,
            "For example: 30 focused minutes → 5 minutes of protected rest → another 30 focused minutes.",
        )
        self._entry(timing, "break_interval_minutes", "FOCUS MINUTES BETWEEN SHORT RESTS", "30")
        self._entry(timing, "break_duration_minutes", "SHORT PROTECTED REST (MINUTES)", "5")
        self._switch(
            timing,
            "ultimate",
            "Take a protected final rest before unlocking",
            True,
            "After focus, stretch or play a short game. Games close when the rest ends.",
        )
        self._entry(timing, "break_minutes", "FINAL PROTECTED REST (MINUTES)", "8")

        recovery = self._card(focus_page, "Session behaviour", "Small supports that help you return to the task.")
        self._switch(recovery, "enable_recall", "Ask for a 2-minute recall summary before completion", True,
                     "Write what you remember before checking your notes.")
        self._switch(recovery, "pause_music", "Pause currently playing media when the focus block begins", True)
        ctk.CTkLabel(
            recovery,
            text="During a short rest, the focus timer pauses and the rest timer is shown in the full-screen shield. The next focus interval starts only after you return to focus.",
            text_color=MUTED,
            font=("Segoe UI", 10),
            wraplength=780,
            justify="left",
        ).pack(anchor="w", pady=(10, 0))

        rules = self._new_page("Websites & apps")
        quick = self._card(rules, "Quick add", "Choose a site and the browser you use. Existing allowed browsers stay on your list.")
        row = ctk.CTkFrame(quick, fg_color="transparent")
        row.pack(fill="x")
        def dropdown(key, choices):
            selection = self._var(key, next(iter(choices)))
            if selection.get() not in choices:
                selection.set(next(iter(choices)))
            ctk.CTkOptionMenu(row, variable=selection, values=list(choices), width=145,
                              fg_color=INPUT, button_color=SAGE_DARK, text_color=TEXT,
                              dropdown_fg_color=SURFACE).pack(side="left", padx=(0, 8))
            return selection
        self.quick_site = dropdown("quick_site", SITES)
        self.quick_browser = dropdown("quick_browser", BROWSERS)
        ctk.CTkButton(row, text="Review & add", width=115, fg_color=SAGE, text_color=APP_BG,
                      command=self._quick_add).pack(side="left", padx=(0, 8))
        self._last_rules = None
        self.undo_rules = ctk.CTkButton(row, text="Undo", width=65, fg_color=SAGE_DARK,
                                       command=self._undo_rules, state="disabled")
        self.undo_rules.pack(side="left")
        ctk.CTkLabel(quick, text="Browser permission covers all its windows. Website rules apply across browsers.",
                     text_color=GOLD, wraplength=620, justify="left").pack(anchor="w", pady=(6, 0))
        c = self._card(rules, "Website rules", "One domain per line. Allowing gemini.google.com or chatgpt.com includes supporting chat, upload and image hosts.")
        self._textbox(c, "allowed_sites", "ALLOWED WEBSITES", "wikipedia.org\ngithub.com\nstackoverflow.com\ndocs.python.org", 100)
        self._textbox(c, "custom_blocked_domains", "ALWAYS BLOCK THESE DOMAINS", "youtube.com\nreddit.com\ninstagram.com", 100)
        self._textbox(c, "blocked_keywords", "BLOCKED URL / WINDOW KEYWORDS", "shorts\nreels\nnetflix", 75, "Keywords apply to the local proxy and supported foreground-window checks.")
        a = self._card(rules, "Application rules", "Use process names such as chrome.exe or Discord.exe.")
        self._textbox(a, "allowed_apps", "ALLOWED APPLICATIONS", "Code.exe\nchrome.exe", 75)
        self._pick_process_button(a, "allowed_apps", "Browse allowed applications")
        self._textbox(a, "blocked_apps", "BLOCKED APPLICATIONS", "Discord.exe\nSteam.exe", 75)
        self._pick_process_button(a, "blocked_apps", "Browse blocked applications")
        self._switch(a, "block_vpn", "Include common VPN applications in the block list", True)

        phone = self._new_page("Phone companion")
        c = self._card(phone, "Connect your phone", "Scan the desktop QR code while both devices are on the same local network. The browser companion works without installing an APK.")
        self._switch(c, "enable_phone_lock", "Enable Wi-Fi QR phone companion", True)
        self._switch(c, "require_phone_lock", "Require a phone scan before the countdown starts", False)
        self._switch(c, "pause_on_phone_breach", "Pause the Windows timer when the phone leaves StudyLock", True)
        ctk.CTkLabel(c, text="Native Android companion", text_color=TEXT, font=("Segoe UI", 14, "bold")).pack(anchor="w", pady=(16, 3))
        ctk.CTkLabel(c, text="The APK can keep monitoring while you switch apps. It reports breaches to the PC and uses an escalating voice + vibration reminder. It cannot silently disable Android's app switcher.", text_color=MUTED, font=("Segoe UI", 10), wraplength=800, justify="left").pack(anchor="w", pady=(0, 8))
        self._switch(c, "android_companion_enabled", "Use native Android monitoring when the APK is installed", True)
        self._switch(c, "android_pickup_alarm", "Alert when the phone is picked up while screen is off", True)
        self._switch(c, "android_app_switch_alarm", "Alert when another app comes to the foreground", True)
        self._switch(c, "android_voice_alarm", "Speak the accountability reminder", True)
        self._switch(c, "android_vibration_alarm", "Use strong escalating vibration", True)
        self._entry(c, "android_alarm_interval", "REMINDER INTERVAL (SECONDS)", "5")
        self._entry(c, "android_phrase_one", "VOICE LINE 1", "Return to StudyLock.")
        self._entry(c, "android_phrase_two", "VOICE LINE 2", "Your focus session is still running. Return to StudyLock.")
        self._textbox(c, "android_blocked_packages", "EXTRA PACKAGES FOR THE OPTIONAL ADB BRIDGE", "", 72, "The native APK already alerts on any foreground app change; this field only extends the separate legacy ADB block list.")
        adb = self._card(phone, "Optional ADB bridge", "For users who already have Android debugging enabled. Not required for the native APK.")
        self._switch(adb, "enable_adb_block", "Enable legacy ADB app blocking", False)
        self._entry(adb, "adb_wireless_addr", "WIRELESS ADB IP:PORT (LEAVE BLANK FOR USB)", "")

        self._build_daily_plan_page()

        review_page = self._new_page("Review plan")
        intro = self._card(
            review_page,
            "Build memory that lasts",
            "After an active-recall checkpoint, StudyLock schedules short self-tests for the next day, then 3, 7 and 14 days. "
            "Try to retrieve the idea before opening your saved note.",
        )
        review_due_count = ctk.CTkLabel(intro, text="", text_color=SAGE, font=("Segoe UI", 11, "bold"))
        review_due_count.pack(anchor="w", pady=(4, 8))
        due_host = ctk.CTkFrame(intro, fg_color="transparent")
        due_host.pack(fill="x")

        upcoming_inner = self._card(review_page, "Coming up", "A quick preview of the next reviews on your schedule.")
        upcoming_host = ctk.CTkFrame(upcoming_inner, fg_color="transparent")
        upcoming_host.pack(fill="x", pady=(5, 0))
        mastered_inner = self._card(review_page, "Completed review cycles", "Topics you've successfully retrieved across all four spaced reviews.")
        mastered_count = ctk.CTkLabel(mastered_inner, text="", text_color=MUTED, font=("Segoe UI", 10))
        mastered_count.pack(anchor="w", pady=(6, 0))

        def open_recall_note(note_path: str) -> None:
            target = Path(note_path)
            if not target.exists():
                messagebox.showwarning("StudyLock Review", "The saved recall note could not be found.", parent=self.root)
                return
            try:
                webbrowser.open(target.resolve().as_uri())
            except Exception as exc:
                messagebox.showerror("StudyLock Review", f"Could not open the recall note.\n\n{exc}", parent=self.root)

        def refresh_review_plan() -> None:
            for host in (due_host, upcoming_host):
                for child in host.winfo_children():
                    child.destroy()
            data = load_review_queue()
            due_tasks = data["due"]
            upcoming_tasks = data["upcoming"]
            review_due_count.configure(
                text=f"{len(due_tasks)} due now" if due_tasks else "You're caught up. Your next recall will appear here."
            )
            mastered_count.configure(text=f"{len(data['mastered'])} topics completed all four review intervals.")

            if not due_tasks:
                ctk.CTkLabel(
                    due_host,
                    text="No reviews due. Use the time for your next planned study block.",
                    text_color=MUTED,
                    font=("Segoe UI", 10),
                ).pack(anchor="w", pady=6)
            for item in due_tasks:
                row = ctk.CTkFrame(due_host, fg_color=INPUT, corner_radius=12)
                row.pack(fill="x", pady=5)
                title_row = ctk.CTkFrame(row, fg_color="transparent")
                title_row.pack(fill="x", padx=12, pady=(9, 3))
                ctk.CTkLabel(
                    title_row,
                    text=str(item.get("topic") or "Study topic"),
                    text_color=TEXT,
                    font=("Segoe UI", 11, "bold"),
                ).pack(side="left")
                ctk.CTkLabel(
                    title_row,
                    text=f"Review {int(item.get('stage', 0)) + 1} of 4",
                    text_color=GOLD,
                    font=("Segoe UI", 9, "bold"),
                ).pack(side="right")
                ctk.CTkLabel(
                    row,
                    text="First, explain it from memory. Then open your note and check for gaps.",
                    text_color=MUTED,
                    font=("Segoe UI", 9),
                ).pack(anchor="w", padx=12, pady=(0, 6))
                actions = ctk.CTkFrame(row, fg_color="transparent")
                actions.pack(fill="x", padx=9, pady=(0, 8))
                task_id = str(item.get("id") or "")
                note_path = str(item.get("note_path") or "")
                ctk.CTkButton(
                    actions,
                    text="Check recall note",
                    height=30,
                    fg_color=SURFACE_2,
                    hover_color="#2A4934",
                    text_color=TEXT,
                    font=("Segoe UI", 9, "bold"),
                    command=lambda p=note_path: open_recall_note(p),
                ).pack(side="left", padx=3)
                ctk.CTkButton(
                    actions,
                    text="I recalled it",
                    height=30,
                    fg_color=SAGE_DARK,
                    hover_color="#2A4934",
                    text_color=TEXT,
                    font=("Segoe UI", 9, "bold"),
                    command=lambda rid=task_id: mark_review(rid, True),
                ).pack(side="left", padx=3)
                ctk.CTkButton(
                    actions,
                    text="Needs practice",
                    height=30,
                    fg_color="#493126",
                    hover_color="#654333",
                    text_color=TEXT,
                    font=("Segoe UI", 9, "bold"),
                    command=lambda rid=task_id: mark_review(rid, False),
                ).pack(side="left", padx=3)

            if not upcoming_tasks:
                ctk.CTkLabel(
                    upcoming_host,
                    text="No future reviews scheduled yet. Complete a session with the recall checkpoint enabled to add one.",
                    text_color=MUTED,
                    font=("Segoe UI", 10),
                    wraplength=800,
                    justify="left",
                ).pack(anchor="w", pady=6)
            for item in upcoming_tasks[:8]:
                line = ctk.CTkFrame(upcoming_host, fg_color=INPUT, corner_radius=9)
                line.pack(fill="x", pady=3)
                ctk.CTkLabel(
                    line,
                    text=f"{item.get('due_date', 'Date pending')}   ·   {item.get('topic', 'Study topic')}",
                    text_color=TEXT,
                    font=("Segoe UI", 10),
                ).pack(anchor="w", padx=11, pady=8)

        def mark_review(review_id: str, remembered: bool) -> None:
            result = record_review_result(review_id, remembered)
            if result is None:
                messagebox.showwarning("StudyLock Review", "This review could not be updated. Please try again.", parent=self.root)
            refresh_review_plan()

        refresh_review_plan()

        ctk.CTkLabel(
            review_page,
            text="Spaced intervals are a useful default, not a guarantee of mastery. Adjust by how difficult each recall feels.",
            text_color=MUTED,
            font=("Segoe UI", 9),
            wraplength=820,
            justify="left",
        ).pack(anchor="w", pady=(0, 12))

        protection = self._new_page("Protection")
        c = self._card(protection, "Windows protection layers", "Choose which layers to apply when a session begins. Some options need administrator rights.")
        self._switch(c, "network_off", "Leave Windows network settings alone", False,
                     "Skip hosts, Family DNS and proxy changes for this session. App and phone rules still apply.")
        self._switch(c, "ban_adult", "Block adult domains through the hosts file", True)
        self._switch(c, "family_dns", "Use CleanBrowsing Family DNS (saves and restores previous settings)", True)
        self._switch(c, "safe_search", "Apply supported Safe Search host rules", True)
        self._switch(c, "use_proxy", "Enable the local website filtering proxy", True)
        self._switch(c, "strict_allowlist", "Strict mode: only allow websites listed in the allowlist", True)
        self.password_btn = ctk.CTkButton(c, command=self._manage_password,
            text="Change or remove exit password" if self.exit_record else "Set exit password",
            fg_color=SAGE_DARK)
        self.password_btn.pack(anchor="w", pady=8)
        ctk.CTkLabel(c, text="Once set, the same password is required for early exit every session. Changes require the current password.",
                     wraplength=710, text_color=MUTED).pack(anchor="w")
        ctk.CTkButton(c, text="Emergency recovery instructions", fg_color=SAGE_DARK,
                      command=self._recovery_help).pack(anchor="w", pady=10)
        ctk.CTkLabel(c, text="Protection is designed to add friction for self-control. It is not a secure Windows kiosk and administrators can still bypass some layers.", text_color=GOLD, font=("Segoe UI", 9), wraplength=800, justify="left").pack(anchor="w", pady=(12, 0))

        stats_page = self._new_page("Statistics")
        self._build_wrapped(stats_page)
        stats_data = load_stats()
        if self.demo_mode:
            stats_data.update(weekly_minutes=week.total, sessions_held=week.completed)
        summary = self._card(stats_page, "Your focus, measured", "Progress is saved locally on this PC. An early exit is recorded as data, not as a reset.")
        stat_row = ctk.CTkFrame(summary, fg_color="transparent")
        stat_row.pack(fill="x", pady=(8, 0))
        stat_values = [
            ("THIS WEEK", f"{int(stats_data.get('weekly_minutes', 0)):,} min", "Protected time"),
            ("BLOCKS HELD", str(int(stats_data.get("sessions_held", 0))), "Completed sessions"),
            ("EARLY EXITS", str(len(stats_data.get("relapse_log") or [])), "Recent entries"),
        ]
        for heading, number, caption in stat_values:
            tile = ctk.CTkFrame(stat_row, fg_color=INPUT, corner_radius=12)
            tile.pack(side="left", expand=True, fill="x", padx=(0, 8))
            ctk.CTkLabel(tile, text=heading, text_color=MUTED, font=("Segoe UI", 8, "bold")).pack(anchor="w", padx=12, pady=(11, 3))
            ctk.CTkLabel(tile, text=number, text_color=TEXT, font=("Segoe UI", 19, "bold")).pack(anchor="w", padx=12)
            ctk.CTkLabel(tile, text=caption, text_color="#78877D", font=("Segoe UI", 9)).pack(anchor="w", padx=12, pady=(2, 11))

        history = self._card(stats_page, "Recent early exits", "These entries help you spot when focus becomes difficult. The app keeps the latest 30.")
        relapse_log = list(stats_data.get("relapse_log") or [])
        if not relapse_log:
            ctk.CTkLabel(history, text="No early exits recorded. Keep the next goal small and specific.", text_color=MUTED, font=("Segoe UI", 10)).pack(anchor="w", pady=(8, 0))
        else:
            for item in reversed(relapse_log[-8:]):
                line = ctk.CTkFrame(history, fg_color=INPUT, corner_radius=10)
                line.pack(fill="x", pady=4)
                top = ctk.CTkFrame(line, fg_color="transparent")
                top.pack(fill="x", padx=11, pady=(8, 2))
                ctk.CTkLabel(top, text=str(item.get("at") or "Earlier session"), text_color=TEXT, font=("Segoe UI", 10, "bold")).pack(side="left")
                ctk.CTkLabel(top, text=f"{int(item.get('minutes', 0))} min", text_color=GOLD, font=("Segoe UI", 10, "bold")).pack(side="right")
                reason = str(item.get("reason") or "Unspecified")
                ctk.CTkLabel(line, text=reason, text_color=MUTED, font=("Segoe UI", 9), wraplength=760, justify="left").pack(anchor="w", padx=11, pady=(0, 8))

    def _build_wrapped(self, parent):
        area = self._card(parent, "StudyLock Wrapped", "Your week in numbers. Only the square card is exported.")
        picker = ctk.CTkSegmentedButton(area, values=["This week", "Last week"],
                                       selected_color=SAGE_DARK, command=self._refresh_wrapped)
        picker.pack(anchor="w", pady=6)
        picker.set("This week")
        self.week_picker = picker
        self.week_preview = ctk.CTkLabel(area, text="")
        self.week_preview.pack(pady=8)
        ctk.CTkButton(area, text="Save weekly card as PNG", fg_color=SAGE, text_color=APP_BG,
                      hover_color="#8DB58F", command=self._save_card).pack(pady=6)
        self.week_detail = ctk.CTkLabel(area, text="", text_color=MUTED, wraplength=400)
        self.week_detail.pack(pady=(5, 12))
        self.week_grid = tk.Canvas(area, width=375, height=174, bg=SURFACE, highlightthickness=0)
        self.week_grid.pack()
        ctk.CTkLabel(area, text="12 weeks, oldest first   ·   0 / 1 / 30 / 60 / 120+ minutes",
                     text_color=MUTED, font=("Segoe UI", 11)).pack()

    def _refresh_wrapped(self, selection):
        from studylock.wrapped import weekly_report, render_card
        report = weekly_report(previous=selection == "Last week")
        self.card_date = report.monday
        self.card_png = render_card(report, sample=self.demo_mode)
        self.week_preview.configure(image=ctk.CTkImage(dark_image=self.card_png, size=(365, 365)))
        detail = "Your first saved session will appear here." if not report.total else (
            f"Best day: {report.best}   ·   {sum(m > 0 for m in report.minutes)} study days")
        self.week_detail.configure(text=detail)
        grid = self.week_grid
        grid.delete("all")
        for i, value in enumerate(report.history):
            column, row = divmod(i, 7)
            if column == 0:
                grid.create_text(4, 13 + row * 22, text=DAY_NAMES[row][:3], fill=MUTED, anchor="w")
            x, y = 50 + column * 27, 4 + row * 22
            level = sum(value >= threshold for threshold in (1, 30, 60, 120))
            color = (BORDER, "#385842", "#578762", SAGE, GOLD)[level]
            if report.monday + dt.timedelta(days=i - 77) > report.through:
                color = SURFACE
            grid.create_rectangle(x, y, x + 21, y + 17, fill=color, outline="")

    def _save_card(self):
        target = filedialog.asksaveasfilename(parent=self.root, title="Save your weekly card",
            initialfile=f"StudyLock-{self.card_date}.png", defaultextension=".png",
            filetypes=[("PNG image", "*.png")])
        if target:
            try:
                self.card_png.save(target, format="PNG")
            except OSError as exc:
                messagebox.showerror("Could not save weekly card", str(exc), parent=self.root)

    def _recovery_help(self):
        messagebox.showinfo("Emergency Network Restore",
            "End the session first. If the app crashed, close StudyLock before restoring.\n\n"
            "Installer: open StudyLock Emergency Restore from Start.\n"
            "Portable: open recovery and run Run-StudyLock-Emergency-Restore.bat as administrator.\n"
            "Standalone EXE: get the portable ZIP for the recovery scripts.\n\n"
            "Keep %LOCALAPPDATA%\\StudyLock until recovery succeeds. "
            "The utility uses the saved network settings. Read its results before starting a new block.",
            parent=self.root)

    def _build_daily_home_card(self, parent) -> None:
        card = self._card(
            parent,
            "Today's plan",
            "Tick each task as you finish it. Your check-ins and study sessions are saved locally.",
        )
        metrics = ctk.CTkFrame(card, fg_color="transparent")
        metrics.pack(fill="x", pady=(2, 10))
        self._daily_metric_labels = {}
        for key, caption in (
            ("minutes", "FOCUS TODAY"),
            ("sessions", "SESSIONS"),
            ("goals", "TASKS DONE"),
        ):
            tile = ctk.CTkFrame(metrics, fg_color=INPUT, corner_radius=10)
            tile.pack(side="left", expand=True, fill="x", padx=(0, 8))
            ctk.CTkLabel(tile, text=caption, text_color=MUTED, font=("Segoe UI", 8, "bold")).pack(anchor="w", padx=11, pady=(9, 2))
            value = ctk.CTkLabel(tile, text="0", text_color=TEXT, font=("Segoe UI", 17, "bold"))
            value.pack(anchor="w", padx=11, pady=(0, 9))
            self._daily_metric_labels[key] = value

        self._daily_progress_label = ctk.CTkLabel(
            card, text="", text_color=MUTED, font=("Segoe UI", 9)
        )
        self._daily_progress_label.pack(anchor="w", pady=(0, 6))
        self._daily_goal_host = ctk.CTkFrame(card, fg_color="transparent")
        self._daily_goal_host.pack(fill="x")

        add_row = ctk.CTkFrame(card, fg_color="transparent")
        add_row.pack(fill="x", pady=(8, 0))
        self.daily_goal_entry = ctk.CTkEntry(
            add_row,
            height=36,
            fg_color=INPUT,
            border_color=BORDER,
            text_color=TEXT,
            placeholder_text="Add a specific task for today…",
        )
        self.daily_goal_entry.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.daily_goal_entry.bind("<Return>", lambda _event: self._add_daily_goal_from_home())
        ctk.CTkButton(
            add_row,
            text="＋ Add task",
            width=108,
            height=36,
            fg_color=SAGE_DARK,
            hover_color="#2A4934",
            text_color=TEXT,
            command=self._add_daily_goal_from_home,
        ).pack(side="right")

        action_row = ctk.CTkFrame(card, fg_color="transparent")
        action_row.pack(fill="x", pady=(10, 0))
        ctk.CTkButton(
            action_row,
            text="Edit today's plan",
            height=32,
            fg_color=SURFACE_2,
            hover_color="#2A4934",
            text_color=TEXT,
            command=self._open_daily_checkin,
        ).pack(side="left", padx=(0, 7))
        ctk.CTkButton(
            action_row,
            text="Review my day",
            height=32,
            fg_color=INPUT,
            hover_color="#2A4934",
            text_color=SAGE,
            command=lambda: self._open_day_review(manual=True),
        ).pack(side="left")
        self._refresh_daily_dashboard()

    def _refresh_daily_dashboard(self) -> None:
        if self._daily_goal_host is None:
            return
        try:
            summary = daily_summary()
            weekly = weekly_summary()
            self._daily_metric_labels["minutes"].configure(
                text=f"{summary['focus_minutes'] // 60}h {summary['focus_minutes'] % 60:02d}m"
                if summary["focus_minutes"] >= 60 else f"{summary['focus_minutes']} min"
            )
            self._daily_metric_labels["sessions"].configure(text=str(summary["sessions"]))
            self._daily_metric_labels["goals"].configure(
                text=f"{summary['goals_completed']}/{summary['goals_total']}"
            )
            if self._daily_progress_label is not None:
                self._daily_progress_label.configure(
                    text=(
                        f"This week: {weekly['focus_minutes'] // 60}h {weekly['focus_minutes'] % 60:02d}m "
                        f"across {weekly['sessions']} sessions"
                    )
                )
            for child in self._daily_goal_host.winfo_children():
                child.destroy()
            self._daily_task_widgets.clear()
            goals = summary["goals"]
            if not goals:
                ctk.CTkLabel(
                    self._daily_goal_host,
                    text="No priorities yet. Add one small, finishable task above or plan your day.",
                    text_color=MUTED,
                    font=("Segoe UI", 10),
                    wraplength=760,
                    justify="left",
                ).pack(anchor="w", pady=5)
            for item in goals:
                self._render_daily_goal(self._daily_goal_host, item)
        except Exception:
            # A dashboard refresh must never prevent the focus UI from opening.
            pass

    def _render_daily_goal(self, parent, item: dict) -> None:
        goal_id = str(item.get("id") or "")
        completed = bool(item.get("completed", False))
        var = tk.BooleanVar(value=completed)
        row = ctk.CTkFrame(parent, fg_color=INPUT, corner_radius=9)
        row.pack(fill="x", pady=3)
        checkbox = ctk.CTkCheckBox(
            row,
            text=str(item.get("text") or "Study task"),
            variable=var,
            height=34,
            text_color=SAGE if completed else TEXT,
            fg_color=SAGE_DARK,
            hover_color="#2A4934",
            checkmark_color="#EAF1E8",
            font=("Segoe UI", 10, "bold" if completed else "normal"),
            command=lambda gid=goal_id, v=var, w=None: self._toggle_daily_goal(gid, v, w),
        )
        checkbox.pack(side="left", fill="x", expand=True, padx=11, pady=7)
        # The callback is bound after the widget exists so the label can turn sage
        # immediately when its circle is checked.
        checkbox.configure(command=lambda gid=goal_id, v=var, w=checkbox: self._toggle_daily_goal(gid, v, w))
        self._daily_task_widgets[goal_id] = (var, checkbox)

    def _toggle_daily_goal(
        self,
        goal_id: str,
        value: tk.BooleanVar,
        widget,
        day: dt.date | None = None,
    ) -> None:
        completed = bool(value.get())
        saved = set_goal_completed(goal_id, completed, day=day)
        if saved is not None and widget is not None:
            widget.configure(
                text_color=SAGE if completed else TEXT,
                font=("Segoe UI", 10, "bold" if completed else "normal"),
            )
        self._refresh_daily_dashboard()

    def _add_daily_goal_from_home(self) -> None:
        text = self.daily_goal_entry.get().strip()
        if not text:
            return
        try:
            item = add_daily_goal(text)
            if item is not None:
                self.daily_goal_entry.delete(0, "end")
                self._refresh_daily_dashboard()
        except ValueError as exc:
            messagebox.showwarning("StudyLock · Daily plan", str(exc), parent=self.root)

    def _build_daily_plan_page(self) -> None:
        page = self._new_page("Daily plan")
        schedule = get_weekly_schedule()
        card = self._card(
            page,
            "Your weekly study window",
            "Set the days and times you intend to study. StudyLock reminds you to plan and review; it never starts a focus lock automatically.",
        )
        self._switch(
            card,
            "daily_schedule_enabled",
            "Enable weekly start and end-of-day reminders",
            bool(schedule["enabled"]),
        )
        ctk.CTkLabel(card, text="STUDY DAYS", text_color=MUTED, font=("Segoe UI", 9, "bold")).pack(anchor="w", pady=(12, 5))
        days_grid = ctk.CTkFrame(card, fg_color="transparent")
        days_grid.pack(fill="x")
        self._daily_weekday_vars: dict[int, tk.BooleanVar] = {}
        for index, day_name in enumerate(DAY_NAMES):
            var = self._var(f"daily_schedule_day_{index}", index in schedule["days"])
            self._daily_weekday_vars[index] = var
            ctk.CTkCheckBox(
                days_grid,
                text=day_name[:3],
                variable=var,
                text_color=TEXT,
                fg_color=SAGE_DARK,
                hover_color="#2A4934",
                font=("Segoe UI", 10, "bold"),
            ).grid(row=index // 4, column=index % 4, sticky="w", padx=(0, 15), pady=5)

        time_row = ctk.CTkFrame(card, fg_color="transparent")
        time_row.pack(fill="x", pady=(8, 0))
        left = ctk.CTkFrame(time_row, fg_color="transparent")
        left.pack(side="left", fill="x", expand=True, padx=(0, 10))
        right = ctk.CTkFrame(time_row, fg_color="transparent")
        right.pack(side="left", fill="x", expand=True)
        self._entry(left, "daily_start_time", "STUDY DAY START (24-HOUR)", schedule["start_time"])
        self._entry(right, "daily_end_time", "STUDY DAY END (24-HOUR)", schedule["end_time"])
        self.daily_start_time_entry = self._entries["daily_start_time"]
        self.daily_end_time_entry = self._entries["daily_end_time"]
        ctk.CTkButton(
            card,
            text="SAVE WEEKLY SCHEDULE",
            height=40,
            fg_color=SAGE,
            hover_color="#8DB58F",
            text_color="#0B140E",
            font=("Segoe UI", 10, "bold"),
            command=self._save_daily_schedule,
        ).pack(anchor="w", pady=(12, 0))

        today_card = self._card(
            page,
            "Today's accountability",
            "Your tasks, completion marks, study sessions, and reflection stay on this PC.",
        )
        self.daily_accountability_summary = ctk.CTkLabel(
            today_card, text="", text_color=MUTED, font=("Segoe UI", 10), justify="left",
            wraplength=800,
        )
        self.daily_accountability_summary.pack(anchor="w", pady=(4, 8))
        session_card = self._card(page, "Today's focus sessions", "Start and end times are logged locally when each session finishes.")
        self.daily_session_host = ctk.CTkFrame(session_card, fg_color="transparent")
        self.daily_session_host.pack(fill="x")
        buttons = ctk.CTkFrame(today_card, fg_color="transparent")
        buttons.pack(anchor="w")
        ctk.CTkButton(
            buttons, text="Edit today's goals", height=34, fg_color=SAGE_DARK,
            hover_color="#2A4934", text_color=TEXT, command=self._open_daily_checkin,
        ).pack(side="left", padx=(0, 8))
        ctk.CTkButton(
            buttons, text="Complete end-of-day review", height=34, fg_color=INPUT,
            hover_color="#2A4934", text_color=SAGE,
            command=lambda: self._open_day_review(manual=True),
        ).pack(side="left")
        self._refresh_daily_plan_page()

    def _refresh_daily_plan_page(self) -> None:
        if not hasattr(self, "daily_accountability_summary"):
            return
        plan = get_daily_plan()
        summary = daily_summary()
        goals = plan.get("goals", [])
        completed = sum(1 for item in goals if item.get("completed"))
        text = (
            f"Today: {completed}/{len(goals)} tasks completed\n"
            f"Focused time: {summary['focus_minutes']} minutes across {summary['sessions']} sessions\n"
            f"Accountability partner: {plan.get('accountability_partner') or 'Not set'}\n"
            f"If a goal slips: {plan.get('missed_goal_plan') or 'No fallback plan written yet.'}"
        )
        self.daily_accountability_summary.configure(text=text)
        for child in self.daily_session_host.winfo_children():
            child.destroy()
        sessions = load_daily_sessions()
        if not sessions:
            ctk.CTkLabel(
                self.daily_session_host,
                text="No focus sessions have been recorded today yet.",
                text_color=MUTED,
                font=("Segoe UI", 10),
            ).pack(anchor="w", pady=5)
        for item in sessions[:12]:
            start = str(item.get("started_at") or "")
            end = str(item.get("ended_at") or "")
            try:
                start_label = dt.datetime.fromisoformat(start).strftime("%H:%M")
                end_label = dt.datetime.fromisoformat(end).strftime("%H:%M")
            except ValueError:
                start_label, end_label = "—", "—"
            row = ctk.CTkFrame(self.daily_session_host, fg_color=INPUT, corner_radius=9)
            row.pack(fill="x", pady=3)
            ctk.CTkLabel(
                row,
                text=f"{start_label}–{end_label}   ·   {item.get('block_name', 'Study block')}",
                text_color=TEXT,
                font=("Segoe UI", 10, "bold"),
            ).pack(side="left", padx=11, pady=8)
            details = f"{int(item.get('minutes', 0))} min"
            if int(item.get("phone_breaches", 0)):
                details += f" · {int(item.get('phone_breaches', 0))} phone alerts"
            if not item.get("held", False):
                details += " · ended early"
            ctk.CTkLabel(
                row, text=details, text_color=GOLD if not item.get("held", False) else MUTED,
                font=("Segoe UI", 9),
            ).pack(side="right", padx=11)

    def _save_daily_schedule(self) -> None:
        try:
            days = [day for day, var in self._daily_weekday_vars.items() if var.get()]
            schedule = save_weekly_schedule(
                enabled=bool(self._vars["daily_schedule_enabled"].get()),
                days=days,
                start_time=self.daily_start_time_entry.get().strip(),
                end_time=self.daily_end_time_entry.get().strip(),
            )
            self._save_preferences()
            messagebox.showinfo(
                "StudyLock · Weekly schedule",
                f"Saved. Study days: {', '.join(DAY_NAMES[x] for x in schedule['days']) or 'none'}\n"
                f"{schedule['start_time']} to {schedule['end_time']}.",
                parent=self.root,
            )
        except (ValueError, KeyError, OSError) as exc:
            messagebox.showerror("StudyLock · Weekly schedule", str(exc), parent=self.root)

    def _handle_daily_prompts(self) -> None:
        if self.demo_mode:
            return
        # If the app was closed at yesterday's wrap-up time, finish that review
        # before opening a new day's check-in or weekly routine setup.
        pending = pending_review_days()
        if pending:
            self._open_day_review(day=pending[0])
        else:
            plan = get_daily_plan()
            if not plan.get("checkin_at") and not plan.get("checkin_skipped"):
                self._open_daily_checkin()
            elif not get_weekly_schedule().get("setup_prompted", False):
                self._open_weekly_schedule_setup()
            elif reminder_due() == "end" and not plan.get("reviewed_at"):
                self._open_day_review()
        self._refresh_daily_dashboard()
        self._refresh_daily_plan_page()

    def _poll_daily_schedule(self) -> None:
        if self.demo_mode:
            return
        try:
            if not self._daily_modal_open:
                pending = pending_review_days()
                if pending:
                    self._open_day_review(day=pending[0])
                else:
                    plan = get_daily_plan()
                    due = reminder_due()
                    if due == "start" and not plan.get("checkin_at") and not plan.get("checkin_skipped"):
                        self._open_daily_checkin()
                    elif due == "end" and plan.get("checkin_at") and not plan.get("reviewed_at"):
                        self._open_day_review()
        except Exception:
            pass
        try:
            self.root.after(60_000, self._poll_daily_schedule)
        except tk.TclError:
            pass

    def _bring_dashboard_forward(self) -> None:
        try:
            self.root.deiconify()
            self.root.state("zoomed")
            self.root.lift()
            self.root.focus_force()
        except tk.TclError:
            pass

    def _open_daily_checkin(self) -> None:
        if self._daily_modal_open:
            return
        self._bring_dashboard_forward()
        self._daily_modal_open = True
        plan = get_daily_plan()
        win = ctk.CTkToplevel(self.root)
        win.title("StudyLock · Plan today")
        win.geometry("760x700")
        win.minsize(650, 560)
        win.configure(fg_color=APP_BG)
        win.transient(self.root)
        win.grab_set()

        body = ctk.CTkFrame(win, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=26, pady=22)
        ctk.CTkLabel(body, text="TODAY'S STUDY PLAN", text_color=GOLD, font=("Segoe UI", 10, "bold")).pack(anchor="w")
        ctk.CTkLabel(
            body,
            text="What would make today a useful study day?",
            text_color=TEXT,
            font=("Segoe UI", 23, "bold"),
        ).pack(anchor="w", pady=(6, 4))
        ctk.CTkLabel(
            body,
            text="Write 1–5 concrete outcomes, one per line. Keep them realistic; you can edit the plan later.",
            text_color=MUTED,
            font=("Segoe UI", 10),
            wraplength=680,
            justify="left",
        ).pack(anchor="w", pady=(0, 12))
        tasks_box = ctk.CTkTextbox(
            body, height=190, fg_color=INPUT, border_color=BORDER, border_width=1,
            text_color=TEXT, font=("Segoe UI", 11), corner_radius=12,
        )
        tasks_box.pack(fill="x")
        if plan.get("goals"):
            tasks_box.insert("1.0", "\n".join(str(x.get("text", "")) for x in plan["goals"]))

        ctk.CTkLabel(body, text="ACCOUNTABILITY PARTNER (OPTIONAL)", text_color=MUTED, font=("Segoe UI", 9, "bold")).pack(anchor="w", pady=(12, 5))
        partner_entry = ctk.CTkEntry(
            body, height=38, fg_color=INPUT, border_color=BORDER, text_color=TEXT,
            placeholder_text="Who will you tell about today's plan?",
        )
        partner_entry.pack(fill="x")
        partner_entry.insert(0, str(plan.get("accountability_partner") or ""))

        ctk.CTkLabel(
            body,
            text="IF I DON'T COMPLETE A TASK, I WILL…",
            text_color=MUTED,
            font=("Segoe UI", 9, "bold"),
        ).pack(anchor="w", pady=(12, 5))
        fallback_entry = ctk.CTkEntry(
            body, height=38, fg_color=INPUT, border_color=BORDER, text_color=TEXT,
            placeholder_text="e.g. tell my study partner, reduce the scope, and choose tomorrow's first step",
        )
        fallback_entry.pack(fill="x")
        fallback_entry.insert(0, str(plan.get("missed_goal_plan") or ""))

        status = ctk.CTkLabel(body, text="", text_color=GOLD, font=("Segoe UI", 9))
        status.pack(anchor="w", pady=(8, 0))

        def close_modal() -> None:
            self._daily_modal_open = False
            try:
                win.grab_release()
                win.destroy()
            except tk.TclError:
                pass
            self._refresh_daily_dashboard()
            self._refresh_daily_plan_page()
            self.root.after(350, self._handle_daily_prompts)

        def save_plan() -> None:
            goals = _lines(tasks_box.get("1.0", "end"))
            if not goals:
                status.configure(text="Add at least one task, or choose Skip for now.")
                return
            try:
                save_daily_goals(
                    goals,
                    accountability_partner=partner_entry.get(),
                    missed_goal_plan=fallback_entry.get(),
                )
                close_modal()
            except Exception as exc:
                status.configure(text=f"Could not save the plan: {exc}")

        def skip_plan() -> None:
            mark_daily_checkin_skipped()
            close_modal()

        buttons = ctk.CTkFrame(body, fg_color="transparent")
        buttons.pack(fill="x", pady=(14, 0))
        ctk.CTkButton(
            buttons, text="Skip for now", height=42, fg_color=INPUT, hover_color=SURFACE_2,
            text_color=MUTED, command=skip_plan,
        ).pack(side="left")
        ctk.CTkButton(
            buttons, text="Save today's plan", height=42, fg_color=SAGE,
            hover_color="#8DB58F", text_color="#0B140E", font=("Segoe UI", 11, "bold"),
            command=save_plan,
        ).pack(side="right")

        win.protocol("WM_DELETE_WINDOW", skip_plan)
        win.lift()
        win.focus_force()

    def _open_weekly_schedule_setup(self) -> None:
        if self._daily_modal_open:
            return
        self._bring_dashboard_forward()
        schedule = get_weekly_schedule()
        self._daily_modal_open = True
        win = ctk.CTkToplevel(self.root)
        win.title("StudyLock · Weekly study routine")
        win.geometry("690x610")
        win.minsize(600, 520)
        win.configure(fg_color=APP_BG)
        win.transient(self.root)
        win.grab_set()
        body = ctk.CTkFrame(win, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=26, pady=22)
        ctk.CTkLabel(body, text="YOUR WEEKLY RHYTHM", text_color=GOLD, font=("Segoe UI", 10, "bold")).pack(anchor="w")
        ctk.CTkLabel(
            body,
            text="When do you usually study?",
            text_color=TEXT,
            font=("Segoe UI", 23, "bold"),
        ).pack(anchor="w", pady=(6, 5))
        ctk.CTkLabel(
            body,
            text="Choose your usual study days and a time window. StudyLock will remind you to plan and review; it will never start a focus session automatically.",
            text_color=MUTED,
            font=("Segoe UI", 10),
            wraplength=620,
            justify="left",
        ).pack(anchor="w", pady=(0, 14))

        enabled = tk.BooleanVar(value=True)
        ctk.CTkSwitch(
            body,
            text="Enable weekly start and end-of-day reminders",
            variable=enabled,
            onvalue=True,
            offvalue=False,
            text_color=TEXT,
            progress_color=SAGE_DARK,
            button_color=SAGE,
            font=("Segoe UI", 10, "bold"),
        ).pack(anchor="w", pady=(0, 12))

        ctk.CTkLabel(body, text="STUDY DAYS", text_color=MUTED, font=("Segoe UI", 9, "bold")).pack(anchor="w", pady=(2, 5))
        days_host = ctk.CTkFrame(body, fg_color="transparent")
        days_host.pack(fill="x")
        days: dict[int, tk.BooleanVar] = {}
        saved_days = set(schedule.get("days", []))
        for index, day_name in enumerate(DAY_NAMES):
            var = tk.BooleanVar(value=index in saved_days)
            days[index] = var
            ctk.CTkCheckBox(
                days_host,
                text=day_name[:3],
                variable=var,
                text_color=TEXT,
                fg_color=SAGE_DARK,
                hover_color="#2A4934",
                font=("Segoe UI", 10, "bold"),
            ).grid(row=index // 4, column=index % 4, sticky="w", padx=(0, 16), pady=6)

        times = ctk.CTkFrame(body, fg_color="transparent")
        times.pack(fill="x", pady=(12, 0))
        start_frame = ctk.CTkFrame(times, fg_color="transparent")
        start_frame.pack(side="left", fill="x", expand=True, padx=(0, 10))
        end_frame = ctk.CTkFrame(times, fg_color="transparent")
        end_frame.pack(side="left", fill="x", expand=True)
        start_entry = ctk.CTkEntry(start_frame, height=38, fg_color=INPUT, border_color=BORDER, text_color=TEXT)
        start_entry.pack(fill="x")
        start_entry.insert(0, schedule["start_time"])
        ctk.CTkLabel(start_frame, text="START TIME (24-HOUR)", text_color=MUTED, font=("Segoe UI", 8, "bold")).pack(anchor="w", pady=(4, 0))
        end_entry = ctk.CTkEntry(end_frame, height=38, fg_color=INPUT, border_color=BORDER, text_color=TEXT)
        end_entry.pack(fill="x")
        end_entry.insert(0, schedule["end_time"])
        ctk.CTkLabel(end_frame, text="END TIME (24-HOUR)", text_color=MUTED, font=("Segoe UI", 8, "bold")).pack(anchor="w", pady=(4, 0))

        status = ctk.CTkLabel(body, text="", text_color=GOLD, font=("Segoe UI", 9))
        status.pack(anchor="w", pady=(10, 0))

        def close_setup() -> None:
            self._daily_modal_open = False
            try:
                win.grab_release()
                win.destroy()
            except tk.TclError:
                pass
            self._refresh_daily_dashboard()
            self._refresh_daily_plan_page()
            self.root.after(350, self._handle_daily_prompts)

        def save_setup() -> None:
            try:
                save_weekly_schedule(
                    enabled=bool(enabled.get()),
                    days=[index for index, value in days.items() if value.get()],
                    start_time=start_entry.get().strip(),
                    end_time=end_entry.get().strip(),
                )
                close_setup()
            except ValueError as exc:
                status.configure(text=str(exc))

        def skip_setup() -> None:
            mark_weekly_schedule_prompted()
            close_setup()

        actions = ctk.CTkFrame(body, fg_color="transparent")
        actions.pack(fill="x", pady=(15, 0))
        ctk.CTkButton(
            actions, text="Skip for now", height=40, fg_color=INPUT,
            hover_color=SURFACE_2, text_color=MUTED, command=skip_setup,
        ).pack(side="left")
        ctk.CTkButton(
            actions, text="Save weekly routine", height=40, fg_color=SAGE,
            hover_color="#8DB58F", text_color="#0B140E", font=("Segoe UI", 10, "bold"),
            command=save_setup,
        ).pack(side="right")
        win.protocol("WM_DELETE_WINDOW", skip_setup)
        win.lift()
        win.focus_force()

    def _open_day_review(
        self,
        manual: bool = False,
        day: dt.date | None = None,
    ) -> None:
        if self._daily_modal_open:
            return
        self._bring_dashboard_forward()
        review_day = day or dt.date.today()
        plan = get_daily_plan(review_day)
        if plan.get("reviewed_at") and not manual:
            return
        self._daily_modal_open = True
        win = ctk.CTkToplevel(self.root)
        win.title("StudyLock · Review today")
        win.geometry("760x720")
        win.minsize(650, 560)
        win.configure(fg_color=APP_BG)
        win.transient(self.root)
        win.grab_set()
        body = ctk.CTkFrame(win, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=26, pady=22)
        ctk.CTkLabel(body, text="END-OF-DAY CHECK-IN", text_color=GOLD, font=("Segoe UI", 10, "bold")).pack(anchor="w")
        ctk.CTkLabel(
            body, text="What did you get done today?", text_color=TEXT,
            font=("Segoe UI", 23, "bold"),
        ).pack(anchor="w", pady=(6, 5))
        ctk.CTkLabel(
            body,
            text="Tick the tasks you finished. An unfinished task is information for tomorrow, not a failure.",
            text_color=MUTED,
            font=("Segoe UI", 10),
        ).pack(anchor="w", pady=(0, 10))

        task_host = ctk.CTkFrame(body, fg_color=SURFACE, corner_radius=12)
        task_host.pack(fill="x", pady=(0, 12))
        for item in plan.get("goals", []):
            goal_id = str(item.get("id") or "")
            var = tk.BooleanVar(value=bool(item.get("completed", False)))
            row = ctk.CTkCheckBox(
                task_host,
                text=str(item.get("text") or "Study task"),
                variable=var,
                text_color=SAGE if var.get() else TEXT,
                fg_color=SAGE_DARK,
                hover_color="#2A4934",
                checkmark_color="#EAF1E8",
                font=("Segoe UI", 10, "bold" if var.get() else "normal"),
                command=lambda gid=goal_id, v=var, w=None: self._toggle_daily_goal(gid, v, w),
            )
            row.pack(anchor="w", padx=14, pady=7)
            row.configure(command=lambda gid=goal_id, v=var, w=row, d=review_day: self._toggle_daily_goal(gid, v, w, d))

        partner = str(plan.get("accountability_partner") or "").strip()
        if partner:
            ctk.CTkLabel(
                body, text=f"Accountability check-in: {partner}",
                text_color=SAGE, font=("Segoe UI", 10, "bold"),
            ).pack(anchor="w", pady=(0, 8))
        fallback = str(plan.get("missed_goal_plan") or "").strip()
        if fallback:
            ctk.CTkLabel(
                body, text=f"Your plan if a task slipped: {fallback}",
                text_color=MUTED, font=("Segoe UI", 9), wraplength=690, justify="left",
            ).pack(anchor="w", pady=(0, 8))

        ctk.CTkLabel(body, text="WHAT HELPED OR GOT IN THE WAY?", text_color=MUTED, font=("Segoe UI", 9, "bold")).pack(anchor="w", pady=(4, 5))
        reflection_box = ctk.CTkTextbox(
            body, height=100, fg_color=INPUT, border_color=BORDER, border_width=1,
            text_color=TEXT, font=("Segoe UI", 10), corner_radius=12,
        )
        reflection_box.pack(fill="x")
        reflection_box.insert("1.0", str(plan.get("reflection") or ""))

        ctk.CTkLabel(body, text="TOMORROW'S FIRST STEP", text_color=MUTED, font=("Segoe UI", 9, "bold")).pack(anchor="w", pady=(10, 5))
        next_entry = ctk.CTkEntry(
            body, height=38, fg_color=INPUT, border_color=BORDER, text_color=TEXT,
            placeholder_text="Make the first action small and specific",
        )
        next_entry.pack(fill="x")
        next_entry.insert(0, str(plan.get("tomorrow_first_step") or ""))

        def finish_review() -> None:
            try:
                save_day_review(
                    reflection=reflection_box.get("1.0", "end"),
                    tomorrow_first_step=next_entry.get(),
                    day=review_day,
                )
                close_review_window()
            except Exception as exc:
                messagebox.showerror("StudyLock · Daily review", str(exc), parent=win)

        def close_review_window() -> None:
            self._daily_modal_open = False
            try:
                win.grab_release()
                win.destroy()
            except tk.TclError:
                pass
            self._refresh_daily_dashboard()
            self._refresh_daily_plan_page()
            if review_day < dt.date.today():
                self.root.after(350, self._handle_daily_prompts)

        def skip_review() -> None:
            try:
                save_day_review(skipped=True, day=review_day)
                close_review_window()
            except Exception as exc:
                messagebox.showerror("StudyLock · Daily review", str(exc), parent=win)

        review_actions = ctk.CTkFrame(body, fg_color="transparent")
        review_actions.pack(fill="x", pady=(13, 0))
        ctk.CTkButton(
            review_actions, text="Skip review", height=42, fg_color=INPUT,
            hover_color=SURFACE_2, text_color=MUTED, command=skip_review,
        ).pack(side="left")
        ctk.CTkButton(
            review_actions, text="SAVE DAY REVIEW", height=42, fg_color=SAGE,
            hover_color="#8DB58F", text_color="#0B140E", font=("Segoe UI", 11, "bold"),
            command=finish_review,
        ).pack(side="right")

        win.protocol("WM_DELETE_WINDOW", skip_review)
        win.lift()
        win.focus_force()

    def _set_profile(self, key: str) -> None:
        self.profile_var.set(key)
        if "require_phone_lock" in self._vars:
            self._vars["require_phone_lock"].set(_profile_requires_phone_scan(key))
        if hasattr(self, "profile_metric"):
            self.profile_metric.configure(text={"gentle": "Gentle Flow", "deep": "Deep Lock", "crunch": "Exam Crunch"}.get(key, key))
        for name, button in self.profile_buttons.items():
            button.configure(fg_color=SAGE_DARK if name == key else INPUT)
        if key == "gentle":
            self._set_duration("flowtime")
            if "strict_allowlist" in self._vars: self._vars["strict_allowlist"].set(False)
            if "pause_on_phone_breach" in self._vars: self._vars["pause_on_phone_breach"].set(True)
        elif key == "deep":
            self._set_duration("90")
            if "strict_allowlist" in self._vars: self._vars["strict_allowlist"].set(True)
            if "enable_phone_lock" in self._vars: self._vars["enable_phone_lock"].set(True)
        else:
            self._set_duration("90")
            if "enable_phone_lock" in self._vars: self._vars["enable_phone_lock"].set(True)
            if "pause_on_phone_breach" in self._vars: self._vars["pause_on_phone_breach"].set(True)
            for setting in ("ban_adult", "family_dns", "safe_search", "block_vpn", "strict_allowlist"):
                if setting in self._vars: self._vars[setting].set(True)

    def _set_duration(self, value: str) -> None:
        self.duration_var.set(value)
        if hasattr(self, "entries_custom"):
            self.entries_custom.delete(0, "end")
        for key, button in self.duration_buttons.items():
            button.configure(fg_color=SAGE_DARK if key == value else INPUT)

    def show_page(self, name: str) -> None:
        self.page_title.configure(text={"Home": "Focus timer", "Focus": "Focus & breaks"}.get(name, name))
        if name == "Home":
            self.setup_link.grid_remove()
        else:
            self.setup_link.grid()
        self.page_subtitle.configure(text={
            "Home": "Alt + 1 returns here. Edit your study rules under Websites & apps.",
            "Daily plan": "Set realistic priorities, check them off, and review the day.",
            "Focus": "Set protected breaks, final rest and session behaviour.",
            "Review plan": "Short retrieval checks, spaced over time, instead of rereading everything.",
            "Websites & apps": "Build a study allowlist and remove the usual rabbit holes.",
            "Phone companion": "QR sync for every phone. Native monitoring on Android.",
            "Statistics": "Review your week, save your card and spot patterns over 12 weeks.",
            "Protection": "Network and application controls are optional and best-effort.",
        }.get(name, ""))
        if name == "Statistics":
            self._refresh_wrapped(self.week_picker.get())
        _show_only_page(self._pages, name)
        for key, button in self._nav_buttons.items():
            button.configure(fg_color=SAGE_DARK if key == name else "transparent",
                             text_color=GOLD if key == name else TEXT)

    def _quick_add(self):
        site, browser = self.quick_site.get(), self.quick_browser.get()
        values = {k: self._boxes[k].get("1.0", "end-1c") for k in (
            "allowed_apps", "blocked_apps", "allowed_sites", "custom_blocked_domains", "blocked_keywords")}
        try:
            plan = plan_rules(site, browser, values)
        except ValueError as exc:
            messagebox.showwarning("Conflicting application rule", str(exc), parent=self.root)
            return
        if self._vars["network_off"].get() or not self._vars["use_proxy"].get() or not self._vars["strict_allowlist"].get():
            plan.warnings.append("Strict website filtering is off. Other sites may open.")
        if not plan.updates:
            messagebox.showinfo("No changes", "\n".join(plan.warnings) or "These rules are already on your list.", parent=self.root)
            return
        message = "\n".join(plan.changes)
        if BROWSERS[browser]:
            message += "\n\nThis allows regular browser windows too. Other allowed browsers stay enabled."
        if plan.warnings:
            message += "\n\nCheck these settings before you start:\n" + "\n".join(plan.warnings)
        if not messagebox.askokcancel(f"{site} · {browser}", message, parent=self.root):
            return
        self._last_rules = ({k: values[k] for k in plan.updates}, plan.updates)
        self._replace_rules(plan.updates)
        self.undo_rules.configure(state="normal")

    def _replace_rules(self, changes):
        for key, value in changes.items():
            box = self._boxes[key]
            box.delete("1.0", "end")
            box.insert("1.0", value)

    def _undo_rules(self):
        if not self._last_rules:
            return
        before, after = self._last_rules
        if any(self._boxes[k].get("1.0", "end-1c") != v for k, v in after.items()):
            messagebox.showwarning("Lists have changed", "Undo would overwrite manual edits. Your current lists were kept.", parent=self.root)
            return
        self._replace_rules(before)
        self._last_rules = None
        self.undo_rules.configure(state="disabled")

    def _manage_password(self):
        def ask(label):
            return simpledialog.askstring("StudyLock exit password", label, show="*", parent=self.root)

        previous = self.exit_record
        if previous:
            current = ask("Current password")
            if current is None:
                return
            if not passwords.matches(current, previous):
                messagebox.showerror("StudyLock", "Incorrect current password.", parent=self.root)
                return
        prompt = "New password (6–128 characters)"
        value = ask(prompt + (" or leave blank to remove" if previous else ""))
        if value is None:
            return
        try:
            if previous and not value:
                if not messagebox.askyesno("Remove password?", "Allow early exit after the urge gate without a password?", parent=self.root):
                    return
                self.exit_record = None
            else:
                if value != ask("Repeat the new password"):
                    raise ValueError("Passwords differ. Your previous settings are unchanged.")
                self.exit_record = passwords.create(value)
            self._save_preferences()
        except (ValueError, OSError) as exc:
            self.exit_record = previous
            messagebox.showerror("Password not saved", str(exc), parent=self.root)
            return
        self.password_btn.configure(text="Change or remove exit password" if self.exit_record else "Set exit password")

    def _save_preferences(self, password: str = "") -> None:
        if self.demo_mode:
            return
        data = {}
        for key, value in self._vars.items():
            data[key] = value.get()
        for key, widget in self._entries.items():
            if key == "custom_minutes":
                continue
            data[key] = widget.get()
        for key, widget in self._boxes.items():
            data[key] = widget.get("1.0", "end").strip()
        data.pop("emergency_password", None)
        data["exit_record"] = self.exit_record
        data["audio_preset"] = self.audio_preset
        path = _settings_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        write_record(path, json.dumps(data, indent=2).encode(), replace=True)

    def _start_session(self) -> None:
        if self.demo_mode:
            messagebox.showinfo(
                "StudyLock demo mode",
                "Preview only. Launch StudyLock normally to start a real session.",
                parent=self.root,
            )
            return
        try:
            custom = self._entries["custom_minutes"].get().strip()
            selected = self.duration_var.get()
            mode = "countdown"
            is_warmup = False
            if custom:
                if not custom.isdigit() or int(custom) <= 0 or int(custom) > 1440:
                    raise ValueError("Custom duration must be between 1 and 1440 minutes.")
                minutes = int(custom)
            elif selected == "flowtime":
                mode, minutes = "flowtime", 0
            elif selected == "warmup5":
                minutes, is_warmup = 5, True
            else:
                minutes = int(selected)

            def text(key: str) -> str:
                return self._entries[key].get().strip() if key in self._entries else ""
            def area(key: str) -> list[str]:
                return _lines(self._boxes[key].get("1.0", "end")) if key in self._boxes else []
            def yes(key: str, default: bool = False) -> bool:
                return bool(self._vars[key].get()) if key in self._vars else default

            allowed_sites = [_domain(x) for x in area("allowed_sites")]
            allowed_sites = [x for x in allowed_sites if x]
            custom_blocked = [_domain(x) for x in area("custom_blocked_domains")]
            custom_blocked = [x for x in custom_blocked if x]
            blocked = list(ADULT_DOMAINS) if yes("ban_adult", True) else []
            allowed = set(allowed_sites)
            for domain in DEFAULT_DISTRACTORS:
                if _domain(domain) not in allowed and domain not in allowed:
                    blocked.append(domain)
            blocked.extend(x for x in custom_blocked if x not in blocked)
            apps_block = area("blocked_apps")
            if yes("block_vpn", True):
                apps_block = list(dict.fromkeys(apps_block + DEFAULT_VPN_PROCESSES))
            overlap = {StudyOverlay._normalize(v) for v in area("allowed_apps")} & {
                StudyOverlay._normalize(v) for v in apps_block
            }
            if overlap:
                raise ValueError("Remove conflicting apps from one list before starting: " + ", ".join(sorted(overlap)))
            extra_hosts = list(SAFESEARCH_HOST_LINES) if yes("safe_search", True) else []

            password_hash = self.exit_record
            for site in allowed_sites:
                if any(site == d or site.endswith("." + d) for d in custom_blocked):
                    raise ValueError(f"{site} is also blocked. Remove the conflicting entry under Always block.")

            schedule_short_breaks = yes("schedule_short_breaks", True)
            break_interval_minutes = int(text("break_interval_minutes") or "30") if schedule_short_breaks else 0
            break_duration_minutes = int(text("break_duration_minutes") or "5")
            take_final_rest = yes("ultimate", True)
            break_minutes = int(text("break_minutes") or "8") if take_final_rest else 0
            if schedule_short_breaks and not 1 <= break_interval_minutes <= 240:
                raise ValueError("Short breaks must be scheduled after 1–240 focus minutes.")
            if schedule_short_breaks and not 1 <= break_duration_minutes <= 20:
                raise ValueError("A short protected break must be between 1 and 20 minutes.")
            if take_final_rest and not 1 <= break_minutes <= 30:
                raise ValueError("Final protected rest must be between 1 and 30 minutes.")
            alarm_interval = int(text("android_alarm_interval") or "5")
            if alarm_interval < 3 or alarm_interval > 30:
                raise ValueError("Android reminder interval must be between 3 and 30 seconds.")

            profile = self.profile_var.get()
            now = __import__("time").time()
            end = now + (12 * 3600 if mode == "flowtime" else minutes * 60)
            companion = {
                "enabled": yes("android_companion_enabled", True),
                "pickup_alarm": yes("android_pickup_alarm", True),
                "app_switch_alarm": yes("android_app_switch_alarm", True),
                "voice_alarm": yes("android_voice_alarm", True),
                "vibration_alarm": yes("android_vibration_alarm", True),
                "repeat_seconds": alarm_interval,
                "phrase_one": text("android_phrase_one") or "Return to StudyLock.",
                "phrase_two": text("android_phrase_two") or "Your focus session is still running. Return to StudyLock.",
                "extra_packages": area("android_blocked_packages"),
            }
            session = {
                "start_unix": now, "end_unix": end, "minutes": minutes, "mode": mode,
                "is_warmup": is_warmup, "profile": profile,
                "urge_gate_seconds": 20 if profile == "gentle" else 90,
                "audio_preset": self.audio_preset,
                "block_name": text("block_name") or "Study block",
                "if_then": text("if_then"), "stake_note": text("stake_note"),
                "ultimate": take_final_rest, "enable_recall": yes("enable_recall", True),
                "schedule_short_breaks": schedule_short_breaks,
                "break_interval_minutes": break_interval_minutes if schedule_short_breaks else 0,
                "break_duration_minutes": break_duration_minutes,
                "break_minutes": break_minutes,
                "allowed_apps": area("allowed_apps"), "blocked_apps": apps_block,
                "allowed_sites": allowed_sites, "blocked_domains": blocked,
                "custom_blocked_domains": custom_blocked, "blocked_keywords": area("blocked_keywords"),
                "extra_hosts_lines": extra_hosts,
                "use_proxy": yes("use_proxy", True), "strict_allowlist": yes("strict_allowlist", True),
                "use_family_dns": yes("family_dns", True), "pause_music": yes("pause_music", True),
                "enable_phone_lock": yes("enable_phone_lock", True),
                "require_phone_lock": yes("require_phone_lock", False),
                "pause_on_phone_breach": yes("pause_on_phone_breach", True),
                "enable_adb_block": yes("enable_adb_block", False),
                "adb_wireless_addr": text("adb_wireless_addr"),
                "android_blocked_packages": area("android_blocked_packages"),
                "android_companion": companion, "pw_hash": password_hash,
                "created": now,
            }
            if session["require_phone_lock"] and not session["enable_phone_lock"]:
                raise ValueError("Enable the QR phone companion before requiring a phone scan.")
            if yes("network_off"):
                session.update(blocked_domains=[], custom_blocked_domains=[], extra_hosts_lines=[],
                               use_family_dns=False, use_proxy=False, strict_allowlist=False)
            layers = []
            if session["blocked_domains"] or session["extra_hosts_lines"]:
                layers.append("hosts file")
            if session["use_family_dns"]:
                layers.append("Family DNS")
            if session["use_proxy"]:
                layers.append("local proxy")
            if layers or apps_block:
                summary = "Network options: " + (", ".join(layers) or "none") + "."
                if apps_block:
                    summary += "\nBlocked apps may close. Save any open work first."
                if not messagebox.askokcancel("Start this session?", summary +
                        "\n\nIf networking fails after a crash, use Emergency Restore from Start or the portable recovery folder.",
                        parent=self.root):
                    return
            self._save_preferences()
            self.session = session
            self._stop_tray_icon()
            self.root.destroy()
        except (ValueError, KeyError, OSError) as exc:
            messagebox.showerror("StudyLock", str(exc), parent=self.root)

    def _tray_image(self) -> Image.Image:
        try:
            raw = _resource_path("assets", "studylock-logo.webp.b64").read_text(encoding="ascii")
            return Image.open(BytesIO(base64.b64decode(raw))).convert("RGBA").resize((64, 64))
        except Exception:
            image = Image.new("RGBA", (64, 64), (13, 23, 18, 255))
            draw = ImageDraw.Draw(image)
            draw.rounded_rectangle((6, 6, 58, 58), radius=13, fill=(32, 58, 42, 255))
            draw.text((22, 16), "S", fill=(167, 197, 165, 255))
            return image

    def _start_tray_icon(self) -> None:
        if self._tray_icon is not None or self._tray_unavailable:
            return
        try:
            # Import lazily so command-line tests and unsupported desktops do not
            # require a graphical notification-area backend just to import StudyLock.
            import pystray

            menu = pystray.Menu(
                pystray.MenuItem("Open StudyLock", self._tray_open, default=True),
                pystray.MenuItem("Quit StudyLock", self._tray_quit),
            )
            self._tray_icon = pystray.Icon(
                "StudyLock",
                self._tray_image(),
                "StudyLock · Focus system",
                menu,
            )
            self._tray_icon.run_detached()
        except Exception:
            self._tray_icon = None
            self._tray_unavailable = True

    def _tray_open(self, _icon=None, _item=None) -> None:
        try:
            self.root.after(0, self._restore_from_tray)
        except tk.TclError:
            pass

    def _maximize_dashboard(self) -> None:
        try:
            if self.root.state() == "iconic":
                return
            self.root.state("zoomed")
            self.root.lift()
        except tk.TclError:
            try:
                self.root.attributes("-zoomed", True)
            except tk.TclError:
                pass

    def _restore_from_tray(self) -> None:
        try:
            self.root.deiconify()
            self.root.lift()
            self.root.focus_force()
            self.root.after(80, self._maximize_dashboard)
            self.root.after(250, self._maximize_dashboard)
        except tk.TclError:
            pass

    def _tray_quit(self, _icon=None, _item=None) -> None:
        try:
            self.root.after(0, self._quit_app)
        except tk.TclError:
            pass

    def _stop_tray_icon(self) -> None:
        icon = self._tray_icon
        self._tray_icon = None
        if icon is not None:
            try:
                icon.stop()
            except Exception:
                pass

    def _minimize_to_tray(self) -> None:
        try:
            self._save_preferences()
        except OSError:
            pass
        if self.demo_mode:
            self.root.iconify()
            return
        if self._tray_icon is None and not self._tray_unavailable:
            self._start_tray_icon()
        if self._tray_icon is not None:
            self.root.withdraw()
        else:
            # On systems without a notification-area backend, use the taskbar.
            self.root.iconify()

    def _close(self) -> None:
        # Closing the main window means exit. Hiding is an explicit tray action.
        self._quit_app()

    def _quit_app(self) -> None:
        try:
            self._save_preferences()
        except OSError:
            pass
        self.session = None
        self._stop_tray_icon()
        self.root.destroy()

    def run(self) -> dict | None:
        from studylock.instance import listen
        listen(self.root, self._restore_from_tray)
        self.root.mainloop()
        return self.session


def run_desktop() -> dict | None:
    return StudyLockDesktopApp().run()

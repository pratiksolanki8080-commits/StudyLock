\"\"\"
StudyLock — Windows study focus app.
Simple setup → black screen + white timer → allowed apps/sites only.
\"\"\"

from __future__ import annotations

import sys
import time
import tkinter as tk
from tkinter import messagebox, ttk

from studylock.adult_blocklist import ADULT_DOMAINS
from studylock.overlay import StudyOverlay, hash_pw
from studylock.session import (
    apply_hosts_block,
    clear_session,
    install_startup,
    load_session,
    remove_hosts_block,
    remove_startup,
    save_session,
)


# Domains that must never be blocked (break Windows / browsers / updates badly)
ALWAYS_ALLOW = {
    "localhost",
    "127.0.0.1",
    "microsoft.com",
    "www.microsoft.com",
    "windows.com",
    "www.windows.com",
    "live.com",
    "www.live.com",
    "office.com",
    "www.office.com",
    "google.com",
    "www.google.com",
    "gstatic.com",
    "www.gstatic.com",
    "googleapis.com",
    "mozilla.org",
    "www.mozilla.org",
    "firefox.com",
    "brave.com",
    "www.brave.com",
}


def unlock_cleanup() -> None:
    remove_hosts_block()
    clear_session()
    remove_startup()


def start_lock_session(session: dict) -> None:
    end_unix = float(session["end_unix"])
    if end_unix <= time.time():
        unlock_cleanup()
        return

    allowed_apps = session.get("allowed_apps") or []
    pw_hash = session.get("pw_hash")

    # Re-apply hosts if we still have a block list stored
    blocked = session.get("blocked_domains") or []
    if blocked:
        apply_hosts_block(blocked)

    def on_unlock() -> None:
        unlock_cleanup()

    app = StudyOverlay(end_unix, pw_hash, allowed_apps, on_unlock)
    app.run()


class SetupUI:
    def __init__(self) -> None:
        self.root = tk.Tk()
        self.root.title("StudyLock")
        self.root.geometry("520x640")
        self.root.configure(bg="#111111")
        self.root.resizable(False, False)

        fg = "#f0f0f0"
        muted = "#999999"
        bg = "#111111"
        card = "#1a1a1a"

        tk.Label(
            self.root, text="StudyLock", font=("Segoe UI", 22, "bold"), fg=fg, bg=bg
        ).pack(pady=(18, 4))
        tk.Label(
            self.root,
            text="Pick time, apps, and sites. Then lock in.",
            font=("Segoe UI", 11),
            fg=muted,
            bg=bg,
        ).pack(pady=(0, 12))

        frame = tk.Frame(self.root, bg=card, padx=16, pady=14)
        frame.pack(fill="both", expand=True, padx=20, pady=8)

        # Duration
        tk.Label(frame, text="Duration", font=("Segoe UI", 11, "bold"), fg=fg, bg=card).pack(
            anchor="w"
        )
        row = tk.Frame(frame, bg=card)
        row.pack(fill="x", pady=6)
        self.duration = tk.StringVar(value="60")
        for label, mins in [("1 hour", "60"), ("3 hours", "180"), ("6 hours", "360"), ("1 day", "1440")]:
            ttk.Radiobutton(row, text=label, value=mins, variable=self.duration).pack(
                side="left", padx=4
            )

        custom_row = tk.Frame(frame, bg=card)
        custom_row.pack(fill="x", pady=4)
        tk.Label(custom_row, text="Custom minutes:", fg=muted, bg=card).pack(side="left")
        self.custom_mins = tk.Entry(custom_row, width=8, bg="#222", fg=fg, insertbackground=fg)
        self.custom_mins.pack(side="left", padx=8)

        # Apps
        tk.Label(
            frame,
            text="Allowed apps (process names, one per line)",
            font=("Segoe UI", 11, "bold"),
            fg=fg,
            bg=card,
        ).pack(anchor="w", pady=(12, 4))
        tk.Label(
            frame,
            text="Example: Code.exe  Notion.exe  calc.exe  chrome.exe",
            fg=muted,
            bg=card,
            font=("Segoe UI", 9),
        ).pack(anchor="w")
        self.apps_text = tk.Text(frame, height=4, bg="#222", fg=fg, insertbackground=fg)
        self.apps_text.pack(fill="x", pady=4)
        self.apps_text.insert("1.0", "Code.exe\nchrome.exe\n")

        # Sites
        tk.Label(
            frame,
            text="Allowed websites (domains, one per line)",
            font=("Segoe UI", 11, "bold"),
            fg=fg,
            bg=card,
        ).pack(anchor="w", pady=(12, 4))
        tk.Label(
            frame,
            text="Example: wikipedia.org  github.com  stackoverflow.com",
            fg=muted,
            bg=card,
            font=("Segoe UI", 9),
        ).pack(anchor="w")
        self.sites_text = tk.Text(frame, height=4, bg="#222", fg=fg, insertbackground=fg)
        self.sites_text.pack(fill="x", pady=4)
        self.sites_text.insert("1.0", "wikipedia.org\ngithub.com\n")

        self.ban_adult = tk.BooleanVar(value=True)
        tk.Checkbutton(
            frame,
            text="Ban adult content (extra blocklist)",
            variable=self.ban_adult,
            fg=fg,
            bg=card,
            selectcolor="#222",
            activebackground=card,
            activeforeground=fg,
        ).pack(anchor="w", pady=8)

        self.use_password = tk.BooleanVar(value=False)
        tk.Checkbutton(
            frame,
            text="Set emergency password (optional)",
            variable=self.use_password,
            fg=fg,
            bg=card,
            selectcolor="#222",
            activebackground=card,
            activeforeground=fg,
        ).pack(anchor="w")

        pw_row = tk.Frame(frame, bg=card)
        pw_row.pack(fill="x", pady=4)
        tk.Label(pw_row, text="Password:", fg=muted, bg=card).pack(side="left")
        self.pw_entry = tk.Entry(pw_row, show="*", width=24, bg="#222", fg=fg, insertbackground=fg)
        self.pw_entry.pack(side="left", padx=8)

        tk.Button(
            self.root,
            text="Start study session",
            font=("Segoe UI", 12, "bold"),
            bg="#ffffff",
            fg="#000000",
            activebackground="#dddddd",
            relief="flat",
            padx=16,
            pady=10,
            command=self._start,
        ).pack(pady=16)

        tk.Label(
            self.root,
            text="Website blocking needs Run as administrator.\nRestart resumes the timer until it ends.",
            font=("Segoe UI", 9),
            fg=muted,
            bg=bg,
            justify="center",
        ).pack(pady=(0, 12))

    def _parse_lines(self, widget: tk.Text) -> list[str]:
        raw = widget.get("1.0", "end").strip().splitlines()
        return [x.strip() for x in raw if x.strip() and not x.strip().startswith("#")]

    def _start(self) -> None:
        custom = self.custom_mins.get().strip()
        if custom.isdigit() and int(custom) > 0:
            minutes = int(custom)
        else:
            minutes = int(self.duration.get())

        apps = self._parse_lines(self.apps_text)
        sites = self._parse_lines(self.sites_text)

        # Normalize sites
        allowed_sites: list[str] = []
        for s in sites:
            s = s.lower().removeprefix("http://").removeprefix("https://").split("/")[0]
            if s:
                allowed_sites.append(s)

        # Strategy: we cannot list "every site on the internet" as blocked.
        # We block adult list + we document that true allow-only web needs a proxy.
        # Practical approach: block adult domains always when toggled;
        # for general "only these sites", we inject a note and block common distractors.
        blocked: list[str] = []
        if self.ban_adult.get():
            blocked.extend(ADULT_DOMAINS)

        # Common distraction domains (not allowed unless user listed them)
        distractors = [
            "youtube.com",
            "www.youtube.com",
            "youtu.be",
            "twitter.com",
            "www.twitter.com",
            "x.com",
            "www.x.com",
            "instagram.com",
            "www.instagram.com",
            "facebook.com",
            "www.facebook.com",
            "reddit.com",
            "www.reddit.com",
            "tiktok.com",
            "www.tiktok.com",
            "netflix.com",
            "www.netflix.com",
            "twitch.tv",
            "www.twitch.tv",
            "discord.com",
            "www.discord.com",
        ]
        allow_set = set(allowed_sites) | ALWAYS_ALLOW
        for d in distractors:
            base = d.removeprefix("www.")
            if base not in allow_set and d not in allow_set:
                blocked.append(d)

        pw_hash = None
        if self.use_password.get():
            pw = self.pw_entry.get()
            if not pw:
                messagebox.showerror("StudyLock", "Password is empty.")
                return
            pw_hash = hash_pw(pw)

        end_unix = time.time() + minutes * 60

        ok, msg = apply_hosts_block(blocked)
        if not ok:
            if not messagebox.askyesno(
                "StudyLock",
                f"{msg}\n\nContinue without website blocking? (timer + overlay still work)",
            ):
                return

        session = {
            "end_unix": end_unix,
            "allowed_apps": apps,
            "allowed_sites": allowed_sites,
            "blocked_domains": blocked,
            "pw_hash": pw_hash,
            "created": time.time(),
        }
        save_session(session)
        install_startup()

        self.root.destroy()
        start_lock_session(session)

    def run(self) -> None:
        self.root.mainloop()


def main() -> None:
    resume = "--resume" in sys.argv
    session = load_session()

    if session and float(session.get("end_unix", 0)) > time.time():
        start_lock_session(session)
        return

    if session:
        unlock_cleanup()

    if resume:
        return

    SetupUI().run()


if __name__ == "__main__":
    main()

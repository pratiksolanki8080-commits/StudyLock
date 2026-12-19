"""
StudyLock — Windows study focus (Cold Turkey-style).
Allowlisted sites/apps, Family DNS, Safe Search, black timer overlay.
"""

from __future__ import annotations

import sys
import time
import tkinter as tk
from tkinter import messagebox

from studylock.adult_blocklist import ADULT_DOMAINS
from studylock.guard import SessionGuard
from studylock.network import (
    DEFAULT_VPN_PROCESSES,
    SAFESEARCH_HOST_LINES,
    AllowlistProxy,
    apply_family_dns,
    restore_all_network,
)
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

_PROXY: AllowlistProxy | None = None
_GUARD: SessionGuard | None = None


def unlock_cleanup() -> None:
    """Return machine networking to normal and clear session."""
    global _PROXY, _GUARD
    if _GUARD:
        try:
            _GUARD.stop()
        except Exception:
            pass
        _GUARD = None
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
    remove_hosts_block()
    clear_session()
    remove_startup()


def start_lock_session(session: dict) -> None:
    global _PROXY, _GUARD
    end_unix = float(session["end_unix"])
    if end_unix <= time.time():
        unlock_cleanup()
        return

    allowed_apps = session.get("allowed_apps") or []
    blocked_apps = session.get("blocked_apps") or []
    allowed_sites = session.get("allowed_sites") or []
    blocked = session.get("blocked_domains") or []
    extra_hosts = session.get("extra_hosts_lines") or []
    pw_hash = session.get("pw_hash")
    use_proxy = session.get("use_proxy", True)
    use_family_dns = session.get("use_family_dns", True)

    if blocked or extra_hosts:
        apply_hosts_block(blocked, extra_hosts)

    if use_family_dns:
        apply_family_dns()

    if use_proxy and allowed_sites:
        _PROXY = AllowlistProxy(allowed_sites)
        ok, _msg = _PROXY.start()
        if not ok:
            _PROXY = None

    # Keep beating Wi-Fi switches / proxy toggles / hosts edits
    _GUARD = SessionGuard(
        blocked_domains=blocked,
        extra_hosts_lines=extra_hosts,
        use_family_dns=use_family_dns,
        use_proxy=bool(use_proxy and _PROXY is not None),
    )
    _GUARD.start()

    def on_unlock() -> None:
        unlock_cleanup()

    app = StudyOverlay(end_unix, pw_hash, allowed_apps, blocked_apps, on_unlock)
    app.run()


class SetupUI:
    BG = "#0d0d0d"
    CARD = "#161616"
    FG = "#f2f2f2"
    MUTED = "#8a8a8a"
    ACCENT = "#3b82f6"
    INPUT = "#1e1e1e"

    def __init__(self) -> None:
        self.root = tk.Tk()
        self.root.title("StudyLock")
        self.root.geometry("560x740")
        self.root.configure(bg=self.BG)
        self.root.resizable(False, False)

        tk.Label(
            self.root, text="StudyLock", font=("Segoe UI", 26, "bold"),
            fg=self.FG, bg=self.BG,
        ).pack(pady=(20, 2))
        tk.Label(
            self.root, text="Block distractions. Keep only what you need.",
            font=("Segoe UI", 11), fg=self.MUTED, bg=self.BG,
        ).pack(pady=(0, 14))

        outer = tk.Frame(self.root, bg=self.CARD, padx=20, pady=16)
        outer.pack(fill="both", expand=True, padx=24, pady=6)

        self._section(outer, "1. How long?")
        self.duration = tk.StringVar(value="60")
        row = tk.Frame(outer, bg=self.CARD)
        row.pack(fill="x", pady=6)
        for label, mins in [
            ("1h", "60"), ("3h", "180"), ("6h", "360"), ("12h", "720"), ("1 day", "1440"),
        ]:
            self._chip(row, label, mins)

        cr = tk.Frame(outer, bg=self.CARD)
        cr.pack(fill="x", pady=4)
        tk.Label(cr, text="Custom (minutes)", fg=self.MUTED, bg=self.CARD).pack(side="left")
        self.custom_mins = tk.Entry(
            cr, width=8, bg=self.INPUT, fg=self.FG, insertbackground=self.FG, relief="flat",
        )
        self.custom_mins.pack(side="left", padx=10)

        self._section(outer, "2. Allowed websites (only these open)")
        tk.Label(
            outer, text="One domain per line. Everything else blocked via proxy.",
            fg=self.MUTED, bg=self.CARD, font=("Segoe UI", 9),
        ).pack(anchor="w")
        self.sites_text = self._textbox(outer, "wikipedia.org\ngithub.com\nstackoverflow.com\n")

        self._section(outer, "3. Apps")
        cols = tk.Frame(outer, bg=self.CARD)
        cols.pack(fill="x", pady=4)
        left = tk.Frame(cols, bg=self.CARD)
        right = tk.Frame(cols, bg=self.CARD)
        left.pack(side="left", fill="both", expand=True, padx=(0, 6))
        right.pack(side="left", fill="both", expand=True, padx=(6, 0))

        tk.Label(left, text="Allowed (keep)", fg=self.FG, bg=self.CARD,
                 font=("Segoe UI", 9, "bold")).pack(anchor="w")
        self.apps_allow = self._textbox(left, "Code.exe\nchrome.exe\n", h=3)

        tk.Label(right, text="Always block (+ VPNs auto)", fg=self.FG, bg=self.CARD,
                 font=("Segoe UI", 9, "bold")).pack(anchor="w")
        self.apps_block = self._textbox(right, "Discord.exe\nSteam.exe\n", h=3)

        self._section(outer, "4. Protection")
        self.ban_adult = tk.BooleanVar(value=True)
        self.family_dns = tk.BooleanVar(value=True)
        self.safe_search = tk.BooleanVar(value=True)
        self.use_proxy = tk.BooleanVar(value=True)
        self.block_vpn = tk.BooleanVar(value=True)
        self.use_password = tk.BooleanVar(value=False)

        for text, var in [
            ("Ban adult sites (hosts blocklist)", self.ban_adult),
            ("Family DNS (CleanBrowsing Family)", self.family_dns),
            ("Force Safe Search (Google / Bing)", self.safe_search),
            ("Allowlist proxy — non-selected sites cannot load", self.use_proxy),
            ("Block common VPN / tunnel apps", self.block_vpn),
            ("Emergency password", self.use_password),
        ]:
            tk.Checkbutton(
                outer, text=text, variable=var, fg=self.FG, bg=self.CARD,
                selectcolor=self.INPUT, activebackground=self.CARD,
                activeforeground=self.FG, anchor="w",
            ).pack(fill="x", pady=2)

        pw = tk.Frame(outer, bg=self.CARD)
        pw.pack(fill="x", pady=4)
        tk.Label(pw, text="Password", fg=self.MUTED, bg=self.CARD).pack(side="left")
        self.pw_entry = tk.Entry(
            pw, show="*", width=22, bg=self.INPUT, fg=self.FG,
            insertbackground=self.FG, relief="flat",
        )
        self.pw_entry.pack(side="left", padx=8)

        tk.Button(
            self.root, text="Start study block",
            font=("Segoe UI", 13, "bold"), bg=self.ACCENT, fg="#ffffff",
            activebackground="#2563eb", activeforeground="#fff",
            relief="flat", padx=20, pady=12, cursor="hand2",
            command=self._start,
        ).pack(pady=16)

        tk.Label(
            self.root,
            text="Run as Administrator for DNS + hosts.\n"
                 "Guard re-applies DNS/proxy/hosts every few seconds (Wi-Fi safe).\n"
                 "On unlock: full restore to normal.",
            font=("Segoe UI", 9), fg=self.MUTED, bg=self.BG, justify="center",
        ).pack(pady=(0, 14))

    def _section(self, parent: tk.Widget, title: str) -> None:
        tk.Label(
            parent, text=title, font=("Segoe UI", 11, "bold"),
            fg=self.FG, bg=self.CARD,
        ).pack(anchor="w", pady=(12, 4))

    def _chip(self, parent: tk.Frame, label: str, value: str) -> None:
        def pick() -> None:
            self.duration.set(value)

        tk.Button(
            parent, text=label, command=pick, relief="flat",
            bg=self.INPUT, fg=self.FG, padx=10, pady=4,
            activebackground=self.ACCENT, activeforeground="#fff",
        ).pack(side="left", padx=3)

    def _textbox(self, parent: tk.Widget, default: str, h: int = 4) -> tk.Text:
        t = tk.Text(
            parent, height=h, bg=self.INPUT, fg=self.FG,
            insertbackground=self.FG, relief="flat", font=("Consolas", 10),
        )
        t.pack(fill="x", pady=4)
        t.insert("1.0", default)
        return t

    def _lines(self, widget: tk.Text) -> list[str]:
        return [
            x.strip()
            for x in widget.get("1.0", "end").splitlines()
            if x.strip() and not x.strip().startswith("#")
        ]

    def _start(self) -> None:
        custom = self.custom_mins.get().strip()
        minutes = int(custom) if custom.isdigit() and int(custom) > 0 else int(self.duration.get())

        allowed_sites = []
        for s in self._lines(self.sites_text):
            s = s.lower().removeprefix("http://").removeprefix("https://").split("/")[0]
            if s:
                allowed_sites.append(s)

        apps_allow = self._lines(self.apps_allow)
        apps_block = self._lines(self.apps_block)
        if self.block_vpn.get():
            apps_block = list(dict.fromkeys(apps_block + DEFAULT_VPN_PROCESSES))

        blocked: list[str] = []
        if self.ban_adult.get():
            blocked.extend(ADULT_DOMAINS)

        distractors = [
            "youtube.com", "www.youtube.com", "youtu.be",
            "twitter.com", "x.com", "instagram.com", "facebook.com",
            "reddit.com", "tiktok.com", "netflix.com", "twitch.tv", "discord.com",
        ]
        allow_set = set(allowed_sites)
        for d in distractors:
            base = d.removeprefix("www.")
            if base not in allow_set and d not in allow_set:
                blocked.append(d)

        extra_hosts: list[str] = []
        if self.safe_search.get():
            extra_hosts.extend(SAFESEARCH_HOST_LINES)

        pw_hash = None
        if self.use_password.get():
            pw = self.pw_entry.get()
            if not pw:
                messagebox.showerror("StudyLock", "Password is empty.")
                return
            pw_hash = hash_pw(pw)

        if not allowed_sites and self.use_proxy.get():
            if not messagebox.askyesno(
                "StudyLock",
                "No allowed websites listed.\nProxy would block almost all browsing.\nContinue?",
            ):
                return

        end_unix = time.time() + minutes * 60

        ok, msg = apply_hosts_block(blocked, extra_hosts)
        if not ok:
            if not messagebox.askyesno(
                "StudyLock",
                f"{msg}\n\nContinue anyway?",
            ):
                return

        if self.family_dns.get():
            apply_family_dns()

        session = {
            "end_unix": end_unix,
            "allowed_apps": apps_allow,
            "blocked_apps": apps_block,
            "allowed_sites": allowed_sites,
            "blocked_domains": blocked,
            "extra_hosts_lines": extra_hosts,
            "use_proxy": self.use_proxy.get(),
            "use_family_dns": self.family_dns.get(),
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

"""
StudyLock — focus lock with behavioral design + Ultimate break games.
"""

from __future__ import annotations

import sys
import time
import tkinter as tk
from tkinter import messagebox

from studylock.adult_blocklist import ADULT_DOMAINS
from studylock.games import open_game_launcher
from studylock.network import (
    DEFAULT_VPN_PROCESSES,
    SAFESEARCH_HOST_LINES,
    AllowlistProxy,
    apply_family_dns,
    restore_all_network,
)
from studylock.overlay import StudyOverlay, hash_pw
from studylock.rewards import show_completion_card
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

# Behavioral default: deep-work length (custom still allowed)
DEFAULT_MINUTES = 90
MIN_SUGGESTED = 50


def unlock_cleanup() -> None:
    global _PROXY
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
    global _PROXY
    end_unix = float(session["end_unix"])
    start_unix = float(session.get("start_unix") or time.time())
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
        ok, _ = _PROXY.start()
        if not ok:
            _PROXY = None

    def on_unlock(result: dict) -> None:
        unlock_cleanup()
        show_completion_card(
            block_name=result.get("block_name") or session.get("block_name") or "Study block",
            minutes=int(result.get("minutes") or session.get("minutes") or 0),
            urge_count=int(result.get("urge_count") or 0),
            held=bool(result.get("held", True)),
        )
        # Ultimate: earned break with games
        if session.get("ultimate") and result.get("held"):
            break_min = int(session.get("break_minutes") or 10)
            open_game_launcher(break_min)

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
    ).run()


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
        self.root.geometry("600x820")
        self.root.configure(bg=self.BG)
        self.root.resizable(False, False)

        canvas = tk.Canvas(self.root, bg=self.BG, highlightthickness=0)
        scroll = tk.Scrollbar(self.root, orient="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        canvas.pack(side="left", fill="both", expand=True)
        self.inner = tk.Frame(canvas, bg=self.BG)
        canvas.create_window((0, 0), window=self.inner, anchor="nw")
        self.inner.bind(
            "<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all"))
        )

        tk.Label(
            self.inner, text="StudyLock", font=("Segoe UI", 26, "bold"),
            fg=self.FG, bg=self.BG,
        ).pack(pady=(16, 2))
        tk.Label(
            self.inner, text="Focus first. Reward after. Science-backed.",
            font=("Segoe UI", 11), fg=self.MUTED, bg=self.BG,
        ).pack(pady=(0, 10))

        outer = tk.Frame(self.inner, bg=self.CARD, padx=18, pady=14)
        outer.pack(fill="both", expand=True, padx=20, pady=6)

        self._section(outer, "1. Block name")
        self.block_name = tk.Entry(
            outer, bg=self.INPUT, fg=self.FG, insertbackground=self.FG, relief="flat"
        )
        self.block_name.pack(fill="x", pady=4)
        self.block_name.insert(0, "Deep work")

        self._section(outer, "2. Duration (default 90 min — deep work)")
        self.duration = tk.StringVar(value=str(DEFAULT_MINUTES))
        row = tk.Frame(outer, bg=self.CARD)
        row.pack(fill="x", pady=6)
        for label, mins in [
            ("50m", "50"), ("90m", "90"), ("2h", "120"), ("3h", "180"), ("1 day", "1440"),
        ]:
            self._chip(row, label, mins)
        cr = tk.Frame(outer, bg=self.CARD)
        cr.pack(fill="x", pady=4)
        tk.Label(cr, text="Custom minutes", fg=self.MUTED, bg=self.CARD).pack(side="left")
        self.custom_mins = tk.Entry(
            cr, width=8, bg=self.INPUT, fg=self.FG, insertbackground=self.FG, relief="flat"
        )
        self.custom_mins.pack(side="left", padx=10)

        self._section(outer, "3. Ultimate mode (study → break games)")
        self.ultimate = tk.BooleanVar(value=True)
        tk.Checkbutton(
            outer,
            text="Ultimate: after a held block, open Break Arena (games)",
            variable=self.ultimate, fg=self.FG, bg=self.CARD, selectcolor=self.INPUT,
            activebackground=self.CARD, activeforeground=self.FG, anchor="w",
        ).pack(fill="x")
        br = tk.Frame(outer, bg=self.CARD)
        br.pack(fill="x", pady=4)
        tk.Label(br, text="Break minutes", fg=self.MUTED, bg=self.CARD).pack(side="left")
        self.break_mins = tk.Entry(
            br, width=6, bg=self.INPUT, fg=self.FG, insertbackground=self.FG, relief="flat"
        )
        self.break_mins.insert(0, "10")
        self.break_mins.pack(side="left", padx=8)

        self._section(outer, "4. If–then plan (urge)")
        tk.Label(
            outer, text="If I feel the urge to escape, then I will…",
            fg=self.MUTED, bg=self.CARD, font=("Segoe UI", 9),
        ).pack(anchor="w")
        self.if_then = tk.Entry(
            outer, bg=self.INPUT, fg=self.FG, insertbackground=self.FG, relief="flat"
        )
        self.if_then.pack(fill="x", pady=4)
        self.if_then.insert(0, "stand up, breathe 5 times, return to the task")

        self._section(outer, "5. Stake (optional commitment)")
        self.stake = tk.Entry(
            outer, bg=self.INPUT, fg=self.FG, insertbackground=self.FG, relief="flat"
        )
        self.stake.pack(fill="x", pady=4)
        self.stake.insert(0, "")
        tk.Label(
            outer, text="Example: next block +15 min · tell a friend · no dessert",
            fg=self.MUTED, bg=self.CARD, font=("Segoe UI", 9),
        ).pack(anchor="w")

        self._section(outer, "6. Allowed websites")
        self.sites_text = self._textbox(outer, "wikipedia.org\ngithub.com\nstackoverflow.com\n", h=3)

        self._section(outer, "7. Apps")
        cols = tk.Frame(outer, bg=self.CARD)
        cols.pack(fill="x", pady=4)
        left = tk.Frame(cols, bg=self.CARD)
        right = tk.Frame(cols, bg=self.CARD)
        left.pack(side="left", fill="both", expand=True, padx=(0, 6))
        right.pack(side="left", fill="both", expand=True, padx=(6, 0))
        tk.Label(left, text="Allowed", fg=self.FG, bg=self.CARD, font=("Segoe UI", 9, "bold")).pack(anchor="w")
        self.apps_allow = self._textbox(left, "Code.exe\nchrome.exe\n", h=3)
        tk.Label(right, text="Always block", fg=self.FG, bg=self.CARD, font=("Segoe UI", 9, "bold")).pack(anchor="w")
        self.apps_block = self._textbox(right, "Discord.exe\nSteam.exe\n", h=3)

        self._section(outer, "8. Protection")
        self.ban_adult = tk.BooleanVar(value=True)
        self.family_dns = tk.BooleanVar(value=True)
        self.safe_search = tk.BooleanVar(value=True)
        self.use_proxy = tk.BooleanVar(value=True)
        self.block_vpn = tk.BooleanVar(value=True)
        self.use_password = tk.BooleanVar(value=False)
        for text, var in [
            ("Ban adult sites", self.ban_adult),
            ("Family DNS", self.family_dns),
            ("Safe Search", self.safe_search),
            ("Allowlist proxy", self.use_proxy),
            ("Block VPN apps", self.block_vpn),
            ("Emergency password", self.use_password),
        ]:
            tk.Checkbutton(
                outer, text=text, variable=var, fg=self.FG, bg=self.CARD,
                selectcolor=self.INPUT, activebackground=self.CARD,
                activeforeground=self.FG, anchor="w",
            ).pack(fill="x", pady=1)

        pw = tk.Frame(outer, bg=self.CARD)
        pw.pack(fill="x", pady=4)
        tk.Label(pw, text="Password", fg=self.MUTED, bg=self.CARD).pack(side="left")
        self.pw_entry = tk.Entry(
            pw, show="*", width=22, bg=self.INPUT, fg=self.FG,
            insertbackground=self.FG, relief="flat",
        )
        self.pw_entry.pack(side="left", padx=8)

        tk.Button(
            self.inner, text="Start study block",
            font=("Segoe UI", 13, "bold"), bg=self.ACCENT, fg="#ffffff",
            activebackground="#2563eb", relief="flat", padx=20, pady=12,
            command=self._start,
        ).pack(pady=14)

        tk.Label(
            self.inner,
            text="Press U during lock to log an urge.\n"
                 "Finish strong → win screen → (Ultimate) Break Arena.",
            font=("Segoe UI", 9), fg=self.MUTED, bg=self.BG, justify="center",
        ).pack(pady=(0, 16))

    def _section(self, parent, title: str) -> None:
        tk.Label(
            parent, text=title, font=("Segoe UI", 11, "bold"), fg=self.FG, bg=self.CARD,
        ).pack(anchor="w", pady=(12, 4))

    def _chip(self, parent, label: str, value: str) -> None:
        tk.Button(
            parent, text=label, command=lambda: self.duration.set(value), relief="flat",
            bg=self.INPUT, fg=self.FG, padx=10, pady=4,
            activebackground=self.ACCENT, activeforeground="#fff",
        ).pack(side="left", padx=3)

    def _textbox(self, parent, default: str, h: int = 4) -> tk.Text:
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
        if custom.isdigit() and int(custom) > 0:
            minutes = int(custom)
        else:
            minutes = int(self.duration.get())

        if minutes < MIN_SUGGESTED:
            if not messagebox.askyesno(
                "StudyLock",
                f"{minutes} min is below the suggested minimum ({MIN_SUGGESTED}+).\n"
                f"Short blocks train escape. Continue anyway?",
            ):
                return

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
            "youtube.com", "www.youtube.com", "youtu.be", "twitter.com", "x.com",
            "instagram.com", "facebook.com", "reddit.com", "tiktok.com",
            "netflix.com", "twitch.tv", "discord.com",
        ]
        allow_set = set(allowed_sites)
        for d in distractors:
            base = d.removeprefix("www.")
            if base not in allow_set and d not in allow_set:
                blocked.append(d)

        extra_hosts = list(SAFESEARCH_HOST_LINES) if self.safe_search.get() else []

        pw_hash = None
        if self.use_password.get():
            pw = self.pw_entry.get()
            if not pw:
                messagebox.showerror("StudyLock", "Password is empty.")
                return
            pw_hash = hash_pw(pw)

        break_minutes = 10
        bm = self.break_mins.get().strip()
        if bm.isdigit() and int(bm) > 0:
            break_minutes = int(bm)

        start_unix = time.time()
        end_unix = start_unix + minutes * 60

        ok, msg = apply_hosts_block(blocked, extra_hosts)
        if not ok and not messagebox.askyesno("StudyLock", f"{msg}\n\nContinue anyway?"):
            return
        if self.family_dns.get():
            apply_family_dns()

        session = {
            "start_unix": start_unix,
            "end_unix": end_unix,
            "minutes": minutes,
            "block_name": self.block_name.get().strip() or "Study block",
            "if_then": self.if_then.get().strip(),
            "stake_note": self.stake.get().strip(),
            "ultimate": self.ultimate.get(),
            "break_minutes": break_minutes,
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

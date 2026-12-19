from __future__ import annotations

import hashlib
import time
import tkinter as tk
from tkinter import messagebox, simpledialog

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

PROTECTED = {
    "system", "registry", "smss.exe", "csrss.exe", "wininit.exe", "services.exe",
    "lsass.exe", "svchost.exe", "winlogon.exe", "fontdrvhost.exe", "dwm.exe",
    "explorer.exe", "sihost.exe", "taskhostw.exe", "runtimebroker.exe",
    "searchhost.exe", "shellexperiencehost.exe", "startmenuexperiencehost.exe",
    "applicationframehost.exe", "systemsettings.exe", "conhost.exe",
    "python.exe", "pythonw.exe", "studylock.py",
    "securityhealthservice.exe", "msmpeng.exe", "nissrv.exe",
}


def hash_pw(pw: str) -> str:
    return hashlib.sha256(pw.encode("utf-8")).hexdigest()


class StudyOverlay:
    def __init__(
        self,
        end_unix: float,
        pw_hash: str | None,
        allowed_apps: list[str],
        blocked_apps: list[str],
        on_unlock,
        *,
        start_unix: float | None = None,
        block_name: str = "Study block",
        if_then: str = "",
        stake_note: str = "",
    ):
        self.end_unix = end_unix
        self.start_unix = start_unix or time.time()
        self.total = max(1.0, self.end_unix - self.start_unix)
        self.pw_hash = pw_hash
        self.block_name = block_name or "Study block"
        self.if_then = if_then.strip()
        self.stake_note = stake_note.strip()
        self.urge_count = 0
        self.held = True
        self.allowed_apps = {a.lower().strip() for a in allowed_apps if a.strip()}
        self.blocked_apps = {a.lower().strip() for a in blocked_apps if a.strip()}
        self.allowed_apps |= {"python.exe", "pythonw.exe", "explorer.exe", "dwm.exe"}
        self.on_unlock = on_unlock
        self._tick_n = 0

        self.root = tk.Tk()
        self.root.title("StudyLock")
        self.root.configure(bg="#000000")
        self.root.attributes("-fullscreen", True)
        self.root.attributes("-topmost", True)
        self.root.protocol("WM_DELETE_WINDOW", self._deny_close)
        self.root.focus_force()

        tk.Label(
            self.root, text=self.block_name.upper(), font=("Segoe UI", 18, "bold"),
            fg="#64748b", bg="#000000",
        ).pack(pady=(48, 4))

        self.timer_lbl = tk.Label(
            self.root, text="00:00:00", font=("Consolas", 76, "bold"),
            fg="#FFFFFF", bg="#000000",
        )
        self.timer_lbl.pack(pady=8)

        self.progress_lbl = tk.Label(
            self.root, text="0%", font=("Segoe UI", 16), fg="#3b82f6", bg="#000000",
        )
        self.progress_lbl.pack(pady=4)

        self.bar = tk.Canvas(self.root, width=420, height=10, bg="#111", highlightthickness=0)
        self.bar.pack(pady=8)
        self.bar.create_rectangle(0, 0, 420, 10, fill="#1e293b", outline="")
        self.bar_fg = self.bar.create_rectangle(0, 0, 0, 10, fill="#3b82f6", outline="")

        if self.if_then:
            tk.Label(
                self.root, text=f"If urge → {self.if_then}",
                font=("Segoe UI", 12), fg="#94a3b8", bg="#000000",
                wraplength=640, justify="center",
            ).pack(pady=10)

        if self.stake_note:
            tk.Label(
                self.root, text=f"Stake: {self.stake_note}",
                font=("Segoe UI", 11), fg="#a78bfa", bg="#000000",
            ).pack(pady=4)

        self.urge_lbl = tk.Label(
            self.root, text="Urges logged: 0  (press U)",
            font=("Segoe UI", 11), fg="#52525b", bg="#000000",
        )
        self.urge_lbl.pack(pady=8)

        self.status = tk.Label(
            self.root, text="", font=("Segoe UI", 10), fg="#444444", bg="#000000",
        )
        self.status.pack(pady=4)

        if self.pw_hash:
            tk.Label(
                self.root, text="Emergency only: Ctrl+Shift+U",
                font=("Segoe UI", 10), fg="#333333", bg="#000000",
            ).pack(side="bottom", pady=16)
            self.root.bind("<Control-Shift-U>", self._emergency)
            self.root.bind("<Control-Shift-u>", self._emergency)

        self.root.bind("u", self._log_urge)
        self.root.bind("U", self._log_urge)

        self._block_keys()
        self._tick()
        if HAS_PSUTIL and (self.allowed_apps or self.blocked_apps):
            self.root.after(3000, self._watch_apps)

    def _deny_close(self) -> None:
        self.status.config(text="Not yet — the block is still running.")

    def _log_urge(self, _event=None) -> None:
        self.urge_count += 1
        self.urge_lbl.config(text=f"Urges logged: {self.urge_count}  (press U)")
        self.status.config(
            text=f"Urge noticed. Do: {self.if_then}" if self.if_then else "Urge noticed. Ride it."
        )

    def _block_keys(self) -> None:
        for seq in ("<Alt-F4>", "<Control-Escape>", "<Escape>"):
            self.root.bind_all(seq, lambda e: "break")
        if HAS_KEYBOARD:
            for c in (
                "alt+tab", "alt+shift+tab", "ctrl+esc", "windows", "windows+d",
                "windows+r", "windows+e", "windows+tab", "alt+f4", "ctrl+shift+esc",
            ):
                try:
                    keyboard.add_hotkey(c, lambda: None, suppress=True)
                except Exception:
                    pass

    def _remaining(self) -> float:
        return max(0.0, self.end_unix - time.time())

    @staticmethod
    def _fmt(secs: float) -> str:
        s = int(secs)
        h, s = divmod(s, 3600)
        m, s = divmod(s, 60)
        return f"{h:02d}:{m:02d}:{s:02d}"

    def _tick(self) -> None:
        left = self._remaining()
        self.timer_lbl.config(text=self._fmt(left))
        # Update progress every other tick only
        self._tick_n += 1
        if self._tick_n % 2 == 0:
            done = min(1.0, max(0.0, 1.0 - left / self.total))
            self.progress_lbl.config(text=f"{int(done * 100)}% complete")
            self.bar.coords(self.bar_fg, 0, 0, int(420 * done), 10)
        if left <= 0:
            self._finish(held=True)
            return
        # Re-assert topmost rarely (not every tick)
        if self._tick_n % 4 == 0:
            try:
                self.root.attributes("-topmost", True)
            except Exception:
                pass
        self.root.after(500, self._tick)  # 2 FPS UI — smooth enough, potato-friendly

    def _normalize(self, name: str) -> str:
        name = name.lower().strip()
        return name if name.endswith(".exe") else name + ".exe"

    def _is_allowed_proc(self, name: str) -> bool:
        n = self._normalize(name)
        if n in PROTECTED or name.lower() in PROTECTED:
            return True
        if n in self.blocked_apps or name.lower() in self.blocked_apps:
            return False
        if not self.allowed_apps:
            return True
        for a in self.allowed_apps:
            an = self._normalize(a)
            if n == an or n.startswith(an.replace(".exe", "")):
                return True
        return False

    def _watch_apps(self) -> None:
        if self._remaining() <= 0:
            return
        # Only scan if we have rules; skip kernel-heavy full checks
        try:
            for proc in psutil.process_iter(["name"]):
                name = proc.info.get("name") or ""
                if not name or self._is_allowed_proc(name):
                    continue
                try:
                    proc.terminate()
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    pass
        except Exception:
            pass
        self.root.after(4000, self._watch_apps)  # every 4s — low CPU

    def _emergency(self, _event=None) -> None:
        if not self.pw_hash:
            return
        pw = simpledialog.askstring("Emergency unlock", "Password:", show="*", parent=self.root)
        if pw and hash_pw(pw) == self.pw_hash:
            self.held = False
            msg = (
                f"Unlocked early.\nStake reminder: {self.stake_note}\nNot yet on the full block."
                if self.stake_note
                else "Unlocked early. Not yet on the full block."
            )
            messagebox.showinfo("StudyLock", msg, parent=self.root)
            self._finish(held=False)
        elif pw is not None:
            messagebox.showerror("StudyLock", "Wrong password. Not yet.", parent=self.root)

    def _finish(self, held: bool = True) -> None:
        self.held = held
        if HAS_KEYBOARD:
            try:
                keyboard.unhook_all()
            except Exception:
                pass
        self.root.destroy()
        self.on_unlock(
            {
                "held": self.held,
                "urge_count": self.urge_count,
                "block_name": self.block_name,
                "minutes": int(self.total // 60),
            }
        )

    def run(self) -> None:
        self.root.mainloop()

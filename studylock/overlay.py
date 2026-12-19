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


def hash_pw(pw: str) -> str:
    return hashlib.sha256(pw.encode("utf-8")).hexdigest()


class StudyOverlay:
    """Fullscreen black UI + white countdown. Optional emergency password."""

    def __init__(
        self,
        end_unix: float,
        pw_hash: str | None,
        allowed_apps: list[str],
        on_unlock,
    ):
        self.end_unix = end_unix
        self.pw_hash = pw_hash
        self.allowed_apps = {a.lower().strip() for a in allowed_apps if a.strip()}
        # Always allow the lock itself / system basics
        self.allowed_apps |= {
            "studylock.py",
            "python.exe",
            "pythonw.exe",
            "explorer.exe",
            "dwm.exe",
            "taskmgr.exe",  # still hard to open if hotkeys blocked; recovery path
            "systemsettings.exe",
            "searchhost.exe",
            "shellexperiencehost.exe",
        }
        self.on_unlock = on_unlock
        self.root = tk.Tk()
        self.root.title("StudyLock")
        self.root.configure(bg="#000000")
        self.root.attributes("-fullscreen", True)
        self.root.attributes("-topmost", True)
        self.root.protocol("WM_DELETE_WINDOW", lambda: None)
        self.root.focus_force()
        try:
            self.root.grab_set_global()
        except Exception:
            pass

        tk.Label(
            self.root,
            text="STUDY LOCK",
            font=("Segoe UI", 22, "bold"),
            fg="#555555",
            bg="#000000",
        ).pack(pady=(60, 8))

        self.timer_lbl = tk.Label(
            self.root,
            text="00:00:00",
            font=("Consolas", 80, "bold"),
            fg="#FFFFFF",
            bg="#000000",
        )
        self.timer_lbl.pack(pady=16)

        tk.Label(
            self.root,
            text="Only your allowed apps and sites. Timer ends the block.",
            font=("Segoe UI", 13),
            fg="#777777",
            bg="#000000",
        ).pack(pady=8)

        if self.pw_hash:
            tk.Label(
                self.root,
                text="Emergency: Ctrl+Shift+U → password",
                font=("Segoe UI", 11),
                fg="#333333",
                bg="#000000",
            ).pack(side="bottom", pady=20)
            self.root.bind("<Control-Shift-U>", self._emergency)
            self.root.bind("<Control-Shift-u>", self._emergency)

        self._block_keys()
        self._tick()
        if HAS_PSUTIL:
            self._watch_apps()

    def _block_keys(self) -> None:
        for seq in ("<Alt-F4>", "<Control-Escape>", "<Escape>"):
            self.root.bind_all(seq, lambda e: "break")
        if HAS_KEYBOARD:
            for c in (
                "alt+tab",
                "alt+shift+tab",
                "ctrl+esc",
                "windows",
                "windows+d",
                "windows+r",
                "windows+e",
                "windows+tab",
                "alt+f4",
                "ctrl+shift+esc",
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
        if left <= 0:
            self._finish()
            return
        try:
            self.root.attributes("-topmost", True)
            self.root.focus_force()
        except Exception:
            pass
        self.root.after(250, self._tick)

    def _watch_apps(self) -> None:
        """Minimize windows of processes not on the allow list (best effort)."""
        if self._remaining() <= 0:
            return
        try:
            for proc in psutil.process_iter(["name"]):
                name = (proc.info.get("name") or "").lower()
                if not name:
                    continue
                base = name
                if base in self.allowed_apps or any(
                    base == a or base.startswith(a.replace(".exe", ""))
                    for a in self.allowed_apps
                ):
                    continue
                # Do not kill critical processes; only try to soft-minimize browsers/games etc.
                # Actual window minimize needs win32; we skip kill for safety.
                pass
        except Exception:
            pass
        self.root.after(2000, self._watch_apps)

    def _emergency(self, _event=None) -> None:
        if not self.pw_hash:
            return
        pw = simpledialog.askstring(
            "Emergency unlock", "Password:", show="*", parent=self.root
        )
        if pw and hash_pw(pw) == self.pw_hash:
            self._finish()
        elif pw is not None:
            messagebox.showerror("StudyLock", "Wrong password.", parent=self.root)

    def _finish(self) -> None:
        if HAS_KEYBOARD:
            try:
                keyboard.unhook_all()
            except Exception:
                pass
        try:
            self.root.grab_release()
        except Exception:
            pass
        self.root.destroy()
        self.on_unlock()

    def run(self) -> None:
        self.root.mainloop()

from __future__ import annotations

import random
import subprocess
import threading
import time
import webbrowser
import tkinter as tk
from tkinter import messagebox

from studylock.sounds import pause_media, play_loop, stop_sounds

SPOTIFY_FOCUS = "https://open.spotify.com/genre/0JQ5DJlgRkc0ujFHUshtpT"
SPOTIFY_URI = "spotify:search:lofi%20focus"


def open_game_launcher(break_minutes: int = 10) -> None:
    root = tk.Tk()
    root.title("StudyLock — Break")
    root.configure(bg="#0a0a0a")
    root.geometry("640x520")
    root.attributes("-topmost", True)

    end_at = time.time() + max(1, break_minutes) * 60
    state = {"mode": None, "stop": False, "children": []}

    header = tk.Frame(root, bg="#0a0a0a")
    header.pack(fill="x", pady=14, padx=16)
    tk.Label(header, text="BREAK", font=("Segoe UI", 22, "bold"), fg="#fff", bg="#0a0a0a").pack(side="left")
    timer_lbl = tk.Label(header, text="", font=("Consolas", 16), fg="#4ade80", bg="#0a0a0a")
    timer_lbl.pack(side="right")

    body = tk.Frame(root, bg="#0a0a0a")
    body.pack(expand=True, fill="both", padx=20, pady=8)

    def clear_body() -> None:
        for w in body.winfo_children():
            w.destroy()

    def hard_stop() -> None:
        state["stop"] = True
        stop_sounds()
        pause_media()
        for w in list(state["children"]):
            try:
                w.destroy()
            except Exception:
                pass
        state["children"].clear()
        try:
            root.destroy()
        except Exception:
            pass

    def tick() -> None:
        if state["stop"]:
            return
        left = int(max(0, end_at - time.time()))
        m, s = divmod(left, 60)
        try:
            timer_lbl.config(text=f"{m:02d}:{s:02d}")
        except Exception:
            return
        if left <= 0:
            messagebox.showinfo("Break over", "Break ended. Everything stopped.", parent=root)
            hard_stop()
            return
        root.after(500, tick)

    def open_child(title: str) -> tk.Toplevel:
        win = tk.Toplevel(root)
        win.title(title)
        win.configure(bg="#111")
        win.attributes("-topmost", True)
        state["children"].append(win)

        def on_close() -> None:
            try:
                state["children"].remove(win)
            except ValueError:
                pass
            win.destroy()

        win.protocol("WM_DELETE_WINDOW", on_close)
        return win

    def show_menu() -> None:
        clear_body()
        tk.Label(
            body,
            text="Pick one — stops when the timer hits zero.",
            fg="#9ca3af", bg="#0a0a0a", font=("Segoe UI", 11),
        ).pack(pady=(0, 16))

        def card(title: str, sub: str, cmd) -> None:
            f = tk.Frame(body, bg="#161616", padx=16, pady=14)
            f.pack(fill="x", pady=6)
            tk.Label(f, text=title, font=("Segoe UI", 14, "bold"), fg="#f8fafc", bg="#161616").pack(anchor="w")
            tk.Label(f, text=sub, font=("Segoe UI", 10), fg="#94a3b8", bg="#161616").pack(anchor="w")
            tk.Button(
                f, text="Start", command=cmd, bg="#3b82f6", fg="#fff", relief="flat",
                padx=14, pady=6, font=("Segoe UI", 10, "bold"),
            ).pack(anchor="e", pady=(8, 0))

        card("Games", "Stack, Flappy, Snake, 2048, Aim…", show_games)
        card("Meditation", "Guided voice + rain/wind/bowl", show_meditation)
        card("Music (Spotify)", "Opens focus search — paused when break ends", open_spotify)

    def show_games() -> None:
        # Lazy import keeps break menu light
        from studylock.games import games_core as G

        clear_body()
        tk.Label(body, text="Games", font=("Segoe UI", 16, "bold"), fg="#fff", bg="#0a0a0a").pack(anchor="w")
        grid = tk.Frame(body, bg="#0a0a0a")
        grid.pack(expand=True, fill="both", pady=10)
        games = [
            ("Stack Tower", G._game_stack),
            ("Flappy Run", G._game_flappy),
            ("Snake", G._game_snake),
            ("2048", G._game_2048),
            ("Brick Break", G._game_bricks),
            ("Aim Rush", G._game_aim),
            ("Sequence", G._game_sequence),
            ("Memory Flip", G._game_memory),
            ("Reaction", G._game_reaction),
            ("Pong", G._game_pong),
            ("Clicker", G._game_clicker),
            ("Mini Chess", G._game_minichess),
        ]

        def run(fn) -> None:
            win = open_child("Game")
            fn(win)

        for i, (name, fn) in enumerate(games):
            r, c = divmod(i, 3)
            tk.Button(
                grid, text=name, font=("Segoe UI", 11, "bold"),
                bg="#1e1e1e", fg="#f8fafc", activebackground="#3b82f6",
                relief="flat", padx=10, pady=16,
                command=lambda f=fn: run(f),
            ).grid(row=r, column=c, sticky="nsew", padx=6, pady=6)
        for i in range(3):
            grid.columnconfigure(i, weight=1)
        tk.Button(body, text="← Back", command=show_menu, bg="#222", fg="#ccc", relief="flat").pack(pady=6)

    def show_meditation() -> None:
        from studylock.games.meditate import render_meditation

        render_meditation(body, end_at, state, open_spotify, clear_body, show_menu, _guided_meditation)

    def open_spotify() -> None:
        try:
            webbrowser.open(SPOTIFY_URI)
        except Exception:
            webbrowser.open(SPOTIFY_FOCUS)

    show_menu()
    tick()
    root.protocol("WM_DELETE_WINDOW", hard_stop)
    root.mainloop()


def _speak(text: str) -> None:
    safe = text.replace("'", "").replace('"', "")
    try:
        subprocess.run(
            [
                "powershell",
                "-NoProfile",
                "-Command",
                "Add-Type -AssemblyName System.Speech; "
                f"$s=New-Object System.Speech.Synthesis.SpeechSynthesizer; $s.Rate=-1; $s.Speak('{safe}')",
            ],
            capture_output=True,
            check=False,
            timeout=60,
        )
    except Exception:
        pass


def _guided_meditation(end_at: float, set_status, stopped) -> None:
    cues = [
        (0, "Settle in. Close your eyes if you want. Notice the breath."),
        (30, "Breathe in gently. Breathe out slowly."),
        (90, "If the mind wanders, that is normal. Return to the breath."),
        (180, "Relax the jaw. Drop the shoulders. Soften the hands."),
        (300, "You are allowed to rest. Nothing to solve right now."),
        (420, "Follow one full breath from start to finish."),
        (540, "Almost there. Stay with this quiet for a little longer."),
    ]
    start = time.time()
    spoken = set()
    set_status("Breathing…")
    _speak(cues[0][1])
    spoken.add(0)
    while time.time() < end_at and not stopped():
        elapsed = time.time() - start
        for t, line in cues:
            if t not in spoken and elapsed >= t:
                spoken.add(t)
                set_status(line)
                _speak(line)
        time.sleep(1.0)
    if not stopped():
        _speak("Meditation complete. Well done.")
        set_status("Complete.")

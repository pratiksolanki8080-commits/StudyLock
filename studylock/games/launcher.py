from __future__ import annotations

import math
import subprocess
import time
import webbrowser
import tkinter as tk

from studylock.sounds import pause_media, play_loop, play_once, stop_sounds

SPOTIFY_FOCUS = "".join(["https://", "open.", "spotify", ".com/genre/0JQ5DJlgRkc0ujFHUshtpT"])
SPOTIFY_URI = "spotify:search:lofi%20focus"

BG = "#0E1014"
CARD = "#161920"
INPUT = "#1E222B"
FG = "#EAE6DF"
MUTED = "#9AA0A6"
SAGE = "#81B29A"
AMBER = "#D4A373"


def open_game_launcher(break_minutes: int = 8) -> None:
    root = tk.Tk()
    root.title("StudyLock - Rest & Reward")
    root.configure(bg=BG)
    root.geometry("680x580")
    root.attributes("-topmost", True)

    end_at = time.time() + max(1, break_minutes) * 60
    state: dict = {
        "mode": None,
        "stop": False,
        "children": [],
        "meditation_cancel": None,
        "spotify_opened": False,
        "rest_active": False,
    }

    header = tk.Frame(root, bg=BG)
    header.pack(fill="x", pady=14, padx=20)
    tk.Label(header, text="REST & REWARD", font=("Segoe UI", 20, "bold"), fg=FG, bg=BG).pack(side="left")
    timer_lbl = tk.Label(header, text="", font=("Consolas", 16, "bold"), fg=SAGE, bg=BG)
    timer_lbl.pack(side="right")

    body = tk.Frame(root, bg=BG)
    body.pack(expand=True, fill="both", padx=20, pady=6)

    def clear_body() -> None:
        state["rest_active"] = False
        prev = state.get("meditation_cancel")
        if prev is not None:
            try:
                prev.set()
            except Exception:
                pass
            state["meditation_cancel"] = None
        for w in body.winfo_children():
            w.destroy()

    def hard_stop() -> None:
        state["stop"] = True
        state["rest_active"] = False
        prev = state.get("meditation_cancel")
        if prev is not None:
            try:
                prev.set()
            except Exception:
                pass
        stop_sounds()
        if state.get("spotify_opened"):
            pause_media(only_if_playing=True)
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

    def show_break_over() -> None:
        state["rest_active"] = False
        stop_sounds()
        play_once("bowl")
        if state.get("spotify_opened"):
            pause_media(only_if_playing=True)
        for w in list(state["children"]):
            try:
                w.destroy()
            except Exception:
                pass
        state["children"].clear()
        clear_body()
        card = tk.Frame(body, bg=CARD, padx=28, pady=28)
        card.place(relx=0.5, rely=0.45, anchor="center", width=500)
        tk.Label(card, text="Break complete", font=("Segoe UI", 20, "bold"), fg=SAGE, bg=CARD).pack()
        tk.Label(
            card,
            text="Memory consolidated and media stopped. Ready for your next block.",
            font=("Segoe UI", 11),
            fg=MUTED,
            bg=CARD,
            wraplength=440,
            justify="center",
        ).pack(pady=(8, 18))
        tk.Button(
            card,
            text="Close",
            command=hard_stop,
            bg=SAGE,
            fg="#0E1014",
            relief="flat",
            padx=22,
            pady=8,
            font=("Segoe UI", 11, "bold"),
        ).pack()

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
            show_break_over()
            return
        root.after(500, tick)

    def open_child(title: str) -> tk.Toplevel:
        win = tk.Toplevel(root)
        win.title(title)
        win.configure(bg=BG)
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

    def show_consolidation_rest() -> None:
        clear_body()
        state["rest_active"] = True
        tk.Label(
            body,
            text="Consolidation Rest (Recommended)",
            font=("Segoe UI", 16, "bold"),
            fg=SAGE,
            bg=BG,
        ).pack(anchor="w")
        tk.Label(
            body,
            text="5–8 min of quiet, low-stimulus rest lets your hippocampus replay and lock in what you just studied. Close your eyes — no reading or clicking.",
            fg=MUTED,
            bg=BG,
            wraplength=610,
            justify="left",
            font=("Segoe UI", 10),
        ).pack(anchor="w", pady=(4, 10))

        audio_var = tk.StringVar(value="none")
        arow = tk.Frame(body, bg=BG)
        arow.pack(anchor="w", pady=(0, 8))
        tk.Label(arow, text="Background:", fg=MUTED, bg=BG).pack(side="left", padx=(0, 8))

        def on_audio_change() -> None:
            val = audio_var.get()
            if val == "none":
                stop_sounds()
            else:
                play_loop(val)

        for lab, val in [
            ("Silence (Default)", "none"),
            ("10 Hz Alpha (Headphones)", "alpha10"),
            ("Pink Noise", "pink"),
        ]:
            tk.Radiobutton(
                arow,
                text=lab,
                value=val,
                variable=audio_var,
                command=on_audio_change,
                fg=FG,
                bg=BG,
                selectcolor=INPUT,
                activebackground=BG,
                activeforeground=FG,
            ).pack(side="left", padx=4)

        canvas = tk.Canvas(body, width=260, height=220, bg=BG, highlightthickness=0)
        canvas.pack(pady=10)
        ring = canvas.create_oval(70, 50, 190, 170, outline=SAGE, width=3, fill=CARD)
        cue_txt = canvas.create_text(130, 110, text="Breathe in...", fill=FG, font=("Segoe UI", 12, "bold"))

        phase_start = time.time()

        def breathe() -> None:
            if not state["rest_active"] or state["stop"]:
                return
            try:
                if not canvas.winfo_exists():
                    return
            except Exception:
                return
            t = (time.time() - phase_start) % 14.0
            if t < 4.0:
                frac = 0.5 - 0.5 * math.cos(math.pi * (t / 4.0))
                label = "Inhale slowly"
            elif t < 8.0:
                frac = 1.0
                label = "Soft hold"
            else:
                frac = 0.5 + 0.5 * math.cos(math.pi * ((t - 8.0) / 6.0))
                label = "Exhale gently"
            r = 46 + int(34 * frac)
            canvas.coords(ring, 130 - r, 110 - r, 130 + r, 110 + r)
            canvas.itemconfig(cue_txt, text=label)
            root.after(60, breathe)

        breathe()

        tk.Button(
            body,
            text="← Other break options",
            command=lambda: (stop_sounds(), show_menu()),
            bg=INPUT,
            fg=FG,
            relief="flat",
            padx=14,
            pady=8,
        ).pack(pady=6)

    def show_menu() -> None:
        clear_body()
        tk.Label(
            body,
            text="Default: quiet Consolidation Rest locks in memories. Games & music are unlocked as your session reward.",
            fg=MUTED,
            bg=BG,
            font=("Segoe UI", 10),
            wraplength=620,
            justify="left",
        ).pack(anchor="w", pady=(0, 12))

        def card(title: str, sub: str, cmd, btn_bg: str = INPUT, btn_fg: str = FG, btn_txt: str = "Start") -> None:
            f = tk.Frame(body, bg=CARD, padx=16, pady=12)
            f.pack(fill="x", pady=5)
            left_col = tk.Frame(f, bg=CARD)
            left_col.pack(side="left", fill="both", expand=True)
            tk.Label(left_col, text=title, font=("Segoe UI", 13, "bold"), fg=FG, bg=CARD).pack(anchor="w")
            tk.Label(
                left_col,
                text=sub,
                font=("Segoe UI", 10),
                fg=MUTED,
                bg=CARD,
                wraplength=460,
                justify="left",
            ).pack(anchor="w", pady=(2, 0))
            tk.Button(
                f,
                text=btn_txt,
                command=cmd,
                bg=btn_bg,
                fg=btn_fg,
                relief="flat",
                padx=14,
                pady=7,
                font=("Segoe UI", 10, "bold"),
            ).pack(side="right", padx=(10, 0))

        card(
            "Consolidation Rest (Default)",
            "Dim breathing view + optional 10 Hz Alpha or silence — best for memory retention",
            show_consolidation_rest,
            btn_bg=SAGE,
            btn_fg="#0E1014",
            btn_txt="Rest now",
        )
        card(
            "Guided Meditation",
            "Calm voice cues with 10 Hz Alpha, pink noise, or nature loops",
            show_meditation,
        )
        card(
            "End-of-Session Break Arena",
            "Reward mini-games (Stack, 2048, Snake, Flappy, Aim...) — best after final block",
            show_games,
            btn_bg=AMBER,
            btn_fg="#0E1014",
            btn_txt="Play",
        )
        card(
            "Music (Spotify)",
            "Opens focus playlist — safely paused if playing when break ends",
            open_spotify,
        )

    def show_games() -> None:
        from studylock.games import games_core as G

        clear_body()
        tk.Label(body, text="Break Arena (End-of-Session Reward)", font=("Segoe UI", 15, "bold"), fg=FG, bg=BG).pack(
            anchor="w"
        )
        grid = tk.Frame(body, bg=BG)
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
                grid,
                text=name,
                font=("Segoe UI", 11, "bold"),
                bg=CARD,
                fg=FG,
                activebackground=AMBER,
                activeforeground="#0E1014",
                relief="flat",
                padx=10,
                pady=14,
                command=lambda f=fn: run(f),
            ).grid(row=r, column=c, sticky="nsew", padx=6, pady=6)
        for i in range(3):
            grid.columnconfigure(i, weight=1)
        tk.Button(body, text="← Back", command=show_menu, bg=INPUT, fg=FG, relief="flat", padx=14, pady=6).pack(pady=6)

    def show_meditation() -> None:
        from studylock.games.meditate import render_meditation

        render_meditation(body, end_at, state, open_spotify, clear_body, show_menu, _guided_meditation)

    def open_spotify() -> None:
        state["spotify_opened"] = True
        try:
            webbrowser.open(SPOTIFY_URI)
        except Exception:
            webbrowser.open(SPOTIFY_FOCUS)

    show_menu()
    tick()
    root.protocol("WM_DELETE_WINDOW", hard_stop)
    root.mainloop()


def _speak(text: str) -> None:
    safe = text.replace('"', "").replace("'", "")
    try:
        subprocess.run(
            [
                "powershell",
                "-NoProfile",
                "-WindowStyle",
                "Hidden",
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
    set_status("Breathing...")
    if not stopped():
        _speak(cues[0][1])
        spoken.add(0)
    while time.time() < end_at and not stopped():
        elapsed = time.time() - start
        for t, line in cues:
            if stopped():
                break
            if t not in spoken and elapsed >= t:
                spoken.add(t)
                set_status(line)
                _speak(line)
        time.sleep(1.0)
    if not stopped():
        _speak("Meditation complete. Well done.")
        set_status("Complete.")

from __future__ import annotations

import threading
import tkinter as tk

from studylock.sounds import play_loop, stop_sounds

BG = "#0A100D"
CARD = "#121D17"
INPUT = "#0D1712"
FG = "#EAE6DF"
MUTED = "#9AA0A6"
SAGE = "#A7C5A5"
AMBER = "#E0B05C"


def render_meditation(body, end_at, state, open_spotify, clear_body, show_menu, guided_fn) -> None:
    clear_body()
    tk.Label(body, text="Guided meditation", font=("Segoe UI", 16, "bold"), fg=FG, bg=BG).pack(anchor="w")
    tk.Label(
        body,
        text="Gentle voice cues + optional 10 Hz Alpha or nature loop. Stops cleanly when the break ends.",
        fg=MUTED,
        bg=BG,
        wraplength=580,
        justify="left",
    ).pack(anchor="w", pady=(6, 10))

    music = tk.BooleanVar(value=False)
    nature = tk.StringVar(value="alpha10")
    tk.Checkbutton(
        body,
        text="Open Spotify focus music before starting",
        variable=music,
        fg=FG,
        bg=BG,
        selectcolor=INPUT,
        activebackground=BG,
        activeforeground=FG,
    ).pack(anchor="w", pady=4)

    nf = tk.Frame(body, bg=BG)
    nf.pack(anchor="w", pady=6)
    tk.Label(nf, text="Sound:", fg=MUTED, bg=BG).pack(side="left", padx=(0, 6))
    for lab, val in [
        ("10 Hz Alpha", "alpha10"),
        ("Pink", "pink"),
        ("Rain", "rain"),
        ("Wind", "wind"),
        ("Bowl", "bowl"),
        ("Silence", "none"),
    ]:
        tk.Radiobutton(
            nf,
            text=lab,
            value=val,
            variable=nature,
            fg=FG,
            bg=BG,
            selectcolor=INPUT,
            activebackground=BG,
            activeforeground=FG,
        ).pack(side="left", padx=4)

    hint = tk.Label(
        body,
        text="Headphones recommended for 10 Hz Alpha binaural calm.",
        fg=AMBER,
        bg=BG,
        font=("Segoe UI", 9),
    )
    hint.pack(anchor="w", pady=(0, 6))

    status = tk.Label(body, text="", fg=SAGE, bg=BG, font=("Segoe UI", 12), wraplength=560, justify="left")
    status.pack(pady=12)

    def safe_set_status(text: str) -> None:
        def _apply() -> None:
            try:
                if status.winfo_exists():
                    status.config(text=text)
            except Exception:
                pass

        try:
            body.after(0, _apply)
        except Exception:
            pass

    def cancel_active() -> None:
        prev = state.get("meditation_cancel")
        if prev is not None:
            try:
                prev.set()
            except Exception:
                pass
        state["meditation_cancel"] = None

    def begin() -> None:
        cancel_active()
        cancel_evt = threading.Event()
        state["meditation_cancel"] = cancel_evt

        if music.get():
            open_spotify()
        chosen = nature.get()
        if chosen != "none":
            play_loop(chosen)
        else:
            stop_sounds()
        safe_set_status("Meditation running... stay with the breath.")
        threading.Thread(
            target=guided_fn,
            args=(end_at, safe_set_status, lambda: state["stop"] or cancel_evt.is_set()),
            daemon=True,
        ).start()

    def go_back() -> None:
        cancel_active()
        stop_sounds()
        show_menu()

    btn_row = tk.Frame(body, bg=BG)
    btn_row.pack(pady=10)
    tk.Button(
        btn_row,
        text="Begin meditation",
        command=begin,
        bg=SAGE,
        fg="#0E1014",
        relief="flat",
        padx=18,
        pady=10,
        font=("Segoe UI", 11, "bold"),
    ).pack(side="left", padx=6)
    tk.Button(
        btn_row,
        text="← Back",
        command=go_back,
        bg=INPUT,
        fg=FG,
        relief="flat",
        padx=14,
        pady=10,
    ).pack(side="left", padx=6)

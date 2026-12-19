from __future__ import annotations

import threading
import tkinter as tk

from studylock.sounds import play_loop


def render_meditation(body, end_at, state, open_spotify, clear_body, show_menu, guided_fn) -> None:
    clear_body()
    tk.Label(body, text="Guided meditation", font=("Segoe UI", 16, "bold"), fg="#fff", bg="#0a0a0a").pack(anchor="w")
    tk.Label(
        body,
        text="Voice cues + optional nature loop. Stops when the break timer ends.",
        fg="#94a3b8", bg="#0a0a0a", wraplength=560, justify="left",
    ).pack(anchor="w", pady=8)

    music = tk.BooleanVar(value=False)
    nature = tk.StringVar(value="rain")
    tk.Checkbutton(
        body, text="Open Spotify focus music before starting",
        variable=music, fg="#e2e8f0", bg="#0a0a0a", selectcolor="#222",
        activebackground="#0a0a0a",
    ).pack(anchor="w", pady=4)

    nf = tk.Frame(body, bg="#0a0a0a")
    nf.pack(anchor="w", pady=6)
    tk.Label(nf, text="Nature sound:", fg="#94a3b8", bg="#0a0a0a").pack(side="left")
    for lab, val in [("Rain", "rain"), ("Wind", "wind"), ("Bowl", "bowl"), ("None", "none")]:
        tk.Radiobutton(
            nf, text=lab, value=val, variable=nature, fg="#e2e8f0", bg="#0a0a0a",
            selectcolor="#222", activebackground="#0a0a0a",
        ).pack(side="left", padx=4)

    status = tk.Label(body, text="", fg="#86efac", bg="#0a0a0a", font=("Segoe UI", 12))
    status.pack(pady=12)

    def begin() -> None:
        if music.get():
            open_spotify()
        if nature.get() != "none":
            play_loop(nature.get())
        status.config(text="Meditation running… stay with the breath.")
        threading.Thread(
            target=guided_fn,
            args=(end_at, lambda t: status.config(text=t), lambda: state["stop"]),
            daemon=True,
        ).start()

    tk.Button(
        body, text="Begin meditation", command=begin,
        bg="#8b5cf6", fg="#fff", relief="flat", padx=16, pady=10,
        font=("Segoe UI", 11, "bold"),
    ).pack(pady=10)
    tk.Button(body, text="← Back", command=show_menu, bg="#222", fg="#ccc", relief="flat").pack()

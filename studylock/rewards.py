from __future__ import annotations

import random
import tkinter as tk

from studylock.session import record_session_stats, save_recall_note

BG = "#0A100D"
CARD = "#121D17"
INPUT = "#0D1712"
FG = "#EAE6DF"
MUTED = "#9AA0A6"
AMBER = "#E0B05C"
SAGE = "#A7C5A5"


def show_active_recall_prompt(block_name: str, duration_sec: int = 120) -> str | None:
    """Optional 2-minute blank-page active recall brain dump before unlocking."""
    saved_path: list[str | None] = [None]
    root = tk.Tk()
    root.title("StudyLock - Active Recall")
    root.configure(bg=BG)
    root.attributes("-fullscreen", True)
    root.attributes("-topmost", True)

    container = tk.Frame(root, bg=CARD, padx=36, pady=30)
    container.place(relx=0.5, rely=0.5, anchor="center", width=700)

    tk.Label(
        container,
        text="2-MINUTE ACTIVE RECALL",
        font=("Segoe UI", 12, "bold"),
        fg=SAGE,
        bg=CARD,
    ).pack(anchor="w")

    tk.Label(
        container,
        text="Before unlocking, dump everything you remember without looking at notes.",
        font=("Segoe UI", 16, "bold"),
        fg=FG,
        bg=CARD,
        wraplength=620,
        justify="left",
    ).pack(anchor="w", pady=(6, 4))

    tk.Label(
        container,
        text=f"Topic: {block_name or 'Study block'}  ·  Saved to %LOCALAPPDATA%\\StudyLock\\recalls\\",
        font=("Segoe UI", 10),
        fg=MUTED,
        bg=CARD,
    ).pack(anchor="w", pady=(0, 10))

    timer_lbl = tk.Label(container, text="02:00", font=("Consolas", 18, "bold"), fg=AMBER, bg=CARD)
    timer_lbl.pack(anchor="e", pady=(0, 6))

    box = tk.Text(
        container,
        height=11,
        bg=INPUT,
        fg=FG,
        insertbackground=FG,
        relief="flat",
        font=("Segoe UI", 11),
        wrap="word",
        padx=12,
        pady=10,
    )
    box.pack(fill="both", expand=True)
    box.focus_set()

    left = [max(10, int(duration_sec))]
    alive = [True]

    def tick() -> None:
        if not alive[0]:
            return
        m, s = divmod(max(0, left[0]), 60)
        try:
            timer_lbl.config(text=f"{m:02d}:{s:02d}")
        except Exception:
            return
        if left[0] > 0:
            left[0] -= 1
            root.after(1000, tick)
        else:
            timer_lbl.config(text="Time up — save when ready", fg=SAGE)

    def save_and_close() -> None:
        alive[0] = False
        text = box.get("1.0", "end").strip()
        if text:
            p = save_recall_note(block_name, text)
            if p:
                saved_path[0] = str(p)
        root.destroy()

    def skip_close(_event=None) -> None:
        alive[0] = False
        root.destroy()

    btn_row = tk.Frame(container, bg=CARD)
    btn_row.pack(fill="x", pady=(14, 0))
    tk.Button(
        btn_row,
        text="Skip for now",
        command=skip_close,
        bg=INPUT,
        fg=MUTED,
        activebackground="#262B36",
        activeforeground=FG,
        relief="flat",
        padx=16,
        pady=9,
        font=("Segoe UI", 10),
    ).pack(side="left")
    tk.Button(
        btn_row,
        text="Save recall & continue",
        command=save_and_close,
        bg=SAGE,
        fg="#0E1014",
        activebackground="#6FA088",
        relief="flat",
        padx=18,
        pady=9,
        font=("Segoe UI", 11, "bold"),
    ).pack(side="right")

    root.bind("<Escape>", skip_close)
    tick()
    root.mainloop()
    return saved_path[0]


def show_completion_card(
    *,
    block_name: str,
    minutes: int,
    urge_count: int,
    held: bool,
    parking_lot: list[str] | None = None,
    reason_tag: str = "",
    enable_recall: bool = False,
    phone_breaches: int = 0,
) -> None:
    recall_file = None
    if held and enable_recall:
        recall_file = show_active_recall_prompt(block_name)

    stats = record_session_stats(
        minutes=minutes,
        held=held,
        urge_count=urge_count,
        reason_tag=reason_tag,
    )
    parked = [p.strip() for p in (parking_lot or []) if p and p.strip()]

    root = tk.Tk()
    root.title("StudyLock - Session Complete")
    root.configure(bg=BG)
    root.attributes("-fullscreen", True)
    root.attributes("-topmost", True)

    canvas = tk.Canvas(root, bg=BG, highlightthickness=0)
    canvas.pack(fill="both", expand=True)

    w = root.winfo_screenwidth()
    h = root.winfo_screenheight()

    particles = []
    colors = [SAGE, AMBER, "#9EB3C2", "#EAE6DF"] if held else [MUTED, AMBER]
    for _ in range(22 if held else 10):
        particles.append(
            {
                "x": random.randint(0, w),
                "y": random.randint(-h // 2, 0),
                "vy": random.uniform(1.2, 3.2),
                "vx": random.uniform(-0.6, 0.6),
                "r": random.randint(3, 6),
                "color": random.choice(colors),
            }
        )

    dots = [
        canvas.create_oval(
            p["x"], p["y"], p["x"] + p["r"], p["y"] + p["r"], fill=p["color"], outline=""
        )
        for p in particles
    ]

    card = tk.Frame(root, bg=CARD, padx=36, pady=28)
    card.place(relx=0.5, rely=0.5, anchor="center", width=660)

    headline = "SESSION COMPLETE" if held else "ENDED EARLY — PROGRESS KEPT"
    accent = SAGE if held else AMBER
    tk.Label(card, text=headline, font=("Segoe UI", 24, "bold"), fg=accent, bg=CARD).pack(pady=(0, 4))
    tk.Label(
        card,
        text=block_name or "Study block",
        font=("Segoe UI", 16),
        fg=FG,
        bg=CARD,
    ).pack(pady=(0, 10))

    phone_part = f"  ·  {phone_breaches} phone alerts" if phone_breaches > 0 else ""
    summary = (
        f"{minutes} min protected  ·  {urge_count} urges noticed{phone_part}  ·  "
        f"Weekly total: {stats.get('weekly_minutes', minutes)} min"
    )
    tk.Label(card, text=summary, font=("Segoe UI", 11), fg=MUTED, bg=CARD).pack(pady=(0, 8))

    if not held:
        note = (
            f"Logged context: {reason_tag}. Every minute still counts toward your week."
            if reason_tag
            else "No reset, no shame — your focused minutes still count toward your week."
        )
        tk.Label(card, text=note, font=("Segoe UI", 10), fg=AMBER, bg=CARD, wraplength=580).pack(pady=(0, 8))

    if recall_file:
        tk.Label(
            card,
            text=f"Recall note saved: {recall_file}",
            font=("Segoe UI", 9),
            fg=SAGE,
            bg=CARD,
            wraplength=580,
        ).pack(pady=(0, 8))

    if parked:
        pl_frame = tk.Frame(card, bg=INPUT, padx=14, pady=10)
        pl_frame.pack(fill="x", pady=(8, 12))
        hdr = tk.Frame(pl_frame, bg=INPUT)
        hdr.pack(fill="x")
        tk.Label(
            hdr,
            text=f"Distraction Parking Lot ({len(parked)} captured)",
            font=("Segoe UI", 10, "bold"),
            fg=AMBER,
            bg=INPUT,
        ).pack(side="left")

        copied_lbl = tk.Label(hdr, text="", font=("Segoe UI", 9), fg=SAGE, bg=INPUT)
        copied_lbl.pack(side="right", padx=(0, 8))

        def copy_parked() -> None:
            try:
                root.clipboard_clear()
                root.clipboard_append("\n".join(f"- {item}" for item in parked))
                copied_lbl.config(text="Copied")
            except Exception:
                pass

        tk.Button(
            hdr,
            text="Copy all",
            command=copy_parked,
            bg=CARD,
            fg=FG,
            relief="flat",
            padx=8,
            pady=2,
            font=("Segoe UI", 9),
        ).pack(side="right")

        for item in parked[:8]:
            tk.Label(
                pl_frame,
                text=f"• {item}",
                font=("Segoe UI", 10),
                fg=FG,
                bg=INPUT,
                anchor="w",
                justify="left",
                wraplength=560,
            ).pack(fill="x", pady=1)
        if len(parked) > 8:
            tk.Label(
                pl_frame,
                text=f"... and {len(parked) - 8} more (click Copy all)",
                font=("Segoe UI", 9),
                fg=MUTED,
                bg=INPUT,
                anchor="w",
            ).pack(fill="x")

    alive = [True]

    def finish(_event=None) -> None:
        alive[0] = False
        root.destroy()

    tk.Button(
        card,
        text="Collect win" if held else "Continue",
        command=finish,
        bg=accent,
        fg="#0E1014",
        activebackground="#6FA088" if held else "#C29263",
        relief="flat",
        padx=24,
        pady=10,
        font=("Segoe UI", 12, "bold"),
    ).pack(pady=(12, 2))

    root.bind("<Escape>", finish)
    root.bind("<Return>", finish)

    def animate() -> None:
        if not alive[0]:
            return
        for i, p in enumerate(particles):
            p["y"] += p["vy"]
            p["x"] += p["vx"]
            if p["y"] > h:
                p["y"] = random.randint(-30, 0)
                p["x"] = random.randint(0, w)
            canvas.coords(dots[i], p["x"], p["y"], p["x"] + p["r"], p["y"] + p["r"])
        root.after(45, animate)

    animate()
    root.mainloop()

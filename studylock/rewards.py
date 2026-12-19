from __future__ import annotations

import random
import tkinter as tk


def show_completion_card(
    *,
    block_name: str,
    minutes: int,
    urge_count: int,
    held: bool,
) -> None:
    """Peak-end rule: memorable win screen so the brain tags the block as rewarding."""
    root = tk.Tk()
    root.title("StudyLock — Block complete")
    root.configure(bg="#050505")
    root.attributes("-fullscreen", True)
    root.attributes("-topmost", True)

    canvas = tk.Canvas(root, bg="#050505", highlightthickness=0)
    canvas.pack(fill="both", expand=True)

    w = root.winfo_screenwidth()
    h = root.winfo_screenheight()

    particles = []
    colors = ["#3b82f6", "#22c55e", "#eab308", "#f472b6", "#a78bfa", "#ffffff"]
    for _ in range(80):
        particles.append(
            {
                "x": random.randint(0, w),
                "y": random.randint(-h, 0),
                "vy": random.uniform(2.5, 7.0),
                "vx": random.uniform(-1.5, 1.5),
                "r": random.randint(3, 8),
                "color": random.choice(colors),
            }
        )

    title = canvas.create_text(
        w // 2, h // 2 - 80,
        text="BLOCK COMPLETE",
        fill="#ffffff",
        font=("Segoe UI", 42, "bold"),
    )
    sub = canvas.create_text(
        w // 2, h // 2 - 20,
        text=block_name or "Study session",
        fill="#93c5fd",
        font=("Segoe UI", 20),
    )
    stats = canvas.create_text(
        w // 2, h // 2 + 40,
        text=f"{minutes} min protected   ·   {urge_count} urges ridden   ·   {"held the line" if held else "ended early — not yet, next block"}",
        fill="#9ca3af",
        font=("Segoe UI", 14),
    )
    tip = canvas.create_text(
        w // 2, h // 2 + 100,
        text="Your brain just paired focus with a win. Come back for the next block.",
        fill="#6b7280",
        font=("Segoe UI", 12),
    )

    btn_y = h // 2 + 170
    close_id = canvas.create_rectangle(
        w // 2 - 90, btn_y, w // 2 + 90, btn_y + 44,
        fill="#3b82f6", outline="",
    )
    close_txt = canvas.create_text(
        w // 2, btn_y + 22, text="Collect win",
        fill="#ffffff", font=("Segoe UI", 13, "bold"),
    )

    def finish(_event=None) -> None:
        root.destroy()

    canvas.tag_bind(close_id, "<Button-1>", finish)
    canvas.tag_bind(close_txt, "<Button-1>", finish)
    root.bind("<Escape>", finish)
    root.bind("<Return>", finish)

    dots = []
    for p in particles:
        dots.append(
            canvas.create_oval(
                p["x"], p["y"], p["x"] + p["r"], p["y"] + p["r"],
                fill=p["color"], outline="",
            )
        )

    def animate() -> None:
        for i, p in enumerate(particles):
            p["y"] += p["vy"]
            p["x"] += p["vx"]
            if p["y"] > h:
                p["y"] = random.randint(-40, 0)
                p["x"] = random.randint(0, w)
            canvas.coords(dots[i], p["x"], p["y"], p["x"] + p["r"], p["y"] + p["r"])
        root.after(33, animate)

    animate()
    root.mainloop()

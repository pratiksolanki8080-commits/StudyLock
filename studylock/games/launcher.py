from __future__ import annotations

import random
import subprocess
import threading
import time
import webbrowser
import tkinter as tk
from tkinter import messagebox

# Open Spotify (app URI first, web fallback)
SPOTIFY_FOCUS = "https://open.spotify.com/genre/0JQ5DJlgRkc0ujFHUshtpT"  # focus / study-ish browse
SPOTIFY_URI = "spotify:search:lofi%20focus"


def open_game_launcher(break_minutes: int = 10) -> None:
    """Post-block break: Games · Meditation · Music — hard stop when time ends."""
    root = tk.Tk()
    root.title("StudyLock — Break")
    root.configure(bg="#0a0a0a")
    root.geometry("640x520")
    root.attributes("-topmost", True)

    end_at = time.time() + max(1, break_minutes) * 60
    state = {"mode": None, "stop": False, "children": []}

    header = tk.Frame(root, bg="#0a0a0a")
    header.pack(fill="x", pady=14, padx=16)
    tk.Label(
        header, text="BREAK", font=("Segoe UI", 22, "bold"), fg="#fff", bg="#0a0a0a",
    ).pack(side="left")
    timer_lbl = tk.Label(header, text="", font=("Consolas", 16), fg="#4ade80", bg="#0a0a0a")
    timer_lbl.pack(side="right")

    body = tk.Frame(root, bg="#0a0a0a")
    body.pack(expand=True, fill="both", padx=20, pady=8)

    def clear_body() -> None:
        for w in body.winfo_children():
            w.destroy()

    def hard_stop() -> None:
        state["stop"] = True
        # Pause media (Spotify / browser) best-effort
        try:
            import keyboard

            keyboard.send("play/pause media")
        except Exception:
            try:
                subprocess.run(
                    [
                        "powershell",
                        "-NoProfile",
                        "-Command",
                        "(New-Object -ComObject WScript.Shell).SendKeys([char]179)",
                    ],
                    capture_output=True,
                    check=False,
                )
            except Exception:
                pass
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
            messagebox.showinfo("Break over", "Break ended. Music / games / meditation stopped.", parent=root)
            hard_stop()
            return
        root.after(400, tick)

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
            text="You earned this. Pick one — everything stops when the timer hits zero.",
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

        card("Games", "Addictive quick hits — snake, stack, flappy, 2048, aim…", show_games)
        card("Meditation", "Guided voice + quiet timer (optional music before you start)", show_meditation)
        card("Music (Spotify)", "Opens Spotify focus search — pause auto-sent when break ends", open_spotify)

    def show_games() -> None:
        clear_body()
        tk.Label(body, text="Games", font=("Segoe UI", 16, "bold"), fg="#fff", bg="#0a0a0a").pack(anchor="w")
        grid = tk.Frame(body, bg="#0a0a0a")
        grid.pack(expand=True, fill="both", pady=10)
        games = [
            ("Stack Tower", _game_stack),
            ("Flappy Run", _game_flappy),
            ("Snake", _game_snake),
            ("2048", _game_2048),
            ("Brick Break", _game_bricks),
            ("Aim Rush", _game_aim),
            ("Sequence", _game_sequence),
            ("Memory Flip", _game_memory),
            ("Reaction", _game_reaction),
            ("Pong", _game_pong),
            ("Clicker", _game_clicker),
            ("Mini Chess", _game_minichess),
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
        tk.Button(
            body, text="← Back", command=show_menu, bg="#222", fg="#ccc", relief="flat",
        ).pack(pady=6)

    def show_meditation() -> None:
        clear_body()
        tk.Label(body, text="Guided meditation", font=("Segoe UI", 16, "bold"), fg="#fff", bg="#0a0a0a").pack(anchor="w")
        tk.Label(
            body,
            text="Short spoken cues (Windows voice). Optional: start Spotify first, then begin.",
            fg="#94a3b8", bg="#0a0a0a", wraplength=560, justify="left",
        ).pack(anchor="w", pady=8)

        music = tk.BooleanVar(value=False)
        tk.Checkbutton(
            body, text="Open Spotify focus music before starting",
            variable=music, fg="#e2e8f0", bg="#0a0a0a", selectcolor="#222",
            activebackground="#0a0a0a",
        ).pack(anchor="w", pady=4)

        status = tk.Label(body, text="", fg="#86efac", bg="#0a0a0a", font=("Segoe UI", 12))
        status.pack(pady=12)

        def begin() -> None:
            if music.get():
                open_spotify()
            status.config(text="Meditation running… stay with the breath.")
            threading.Thread(
                target=_guided_meditation,
                args=(end_at, lambda t: status.config(text=t), lambda: state["stop"]),
                daemon=True,
            ).start()

        tk.Button(
            body, text="Begin meditation", command=begin,
            bg="#8b5cf6", fg="#fff", relief="flat", padx=16, pady=10,
            font=("Segoe UI", 11, "bold"),
        ).pack(pady=10)
        tk.Button(body, text="← Back", command=show_menu, bg="#222", fg="#ccc", relief="flat").pack()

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
    """Windows TTS — no extra packages."""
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


# ----- games (addictive / fast feedback) -----

def _game_stack(win: tk.Toplevel) -> None:
    win.title("Stack Tower")
    w, h = 320, 480
    c = tk.Canvas(win, width=w, height=h, bg="#0f172a", highlightthickness=0)
    c.pack()
    layer_h = 18
    base = [w // 2 - 50, h - 40, w // 2 + 50, h - 40 + layer_h]
    stack = [base[:]]
    moving = [w // 2 - 50, 80, w // 2 + 50, 80 + layer_h]
    dir_ = {"v": 4}
    score = {"v": 0}
    alive = {"v": True}
    lbl = tk.Label(win, text="Click / Space to drop", fg="#94a3b8", bg="#111")
    lbl.pack()

    def draw() -> None:
        c.delete("all")
        for i, s in enumerate(stack):
            color = "#22c55e" if i == len(stack) - 1 else "#3b82f6"
            c.create_rectangle(*s, fill=color, outline="")
        c.create_rectangle(*moving, fill="#f59e0b", outline="")

    def tick() -> None:
        if not alive["v"]:
            return
        moving[0] += dir_["v"]
        moving[2] += dir_["v"]
        if moving[2] >= w or moving[0] <= 0:
            dir_["v"] *= -1
        draw()
        win.after(16, tick)

    def drop(_e=None) -> None:
        if not alive["v"]:
            return
        prev = stack[-1]
        left = max(moving[0], prev[0])
        right = min(moving[2], prev[2])
        if right - left < 12:
            alive["v"] = False
            messagebox.showinfo("Stack", f"Tower height: {score['v']}", parent=win)
            return
        top = prev[1] - layer_h
        stack.append([left, top, right, top + layer_h])
        moving[0], moving[1], moving[2], moving[3] = left, 60, right, 60 + layer_h
        score["v"] += 1
        # scroll down if high
        if top < 100:
            shift = 40
            for s in stack:
                s[1] += shift
                s[3] += shift
        lbl.config(text=f"Height {score['v']}")
        if abs(dir_["v"]) < 10:
            dir_["v"] = (4 + score["v"] // 5) * (1 if dir_["v"] > 0 else -1)

    win.bind("<space>", drop)
    c.bind("<Button-1>", drop)
    win.focus_force()
    tick()


def _game_flappy(win: tk.Toplevel) -> None:
    win.title("Flappy Run")
    w, h = 400, 500
    c = tk.Canvas(win, width=w, height=h, bg="#0c4a6e", highlightthickness=0)
    c.pack()
    bird = [80, h // 2]
    vel = {"v": 0.0}
    pipes: list[list[float]] = []
    score = {"v": 0}
    alive = {"v": True}

    def flap(_e=None) -> None:
        if alive["v"]:
            vel["v"] = -7.5

    win.bind("<space>", flap)
    c.bind("<Button-1>", flap)
    win.focus_force()

    def spawn() -> None:
        gap = 130
        top = random.randint(60, h - gap - 60)
        pipes.append([w, top, gap])

    spawn()

    def loop() -> None:
        if not alive["v"]:
            return
        vel["v"] += 0.45
        bird[1] += vel["v"]
        for p in pipes:
            p[0] -= 3.2
        if pipes and pipes[0][0] < -60:
            pipes.pop(0)
            score["v"] += 1
            spawn()
        c.delete("all")
        c.create_oval(bird[0] - 12, bird[1] - 12, bird[0] + 12, bird[1] + 12, fill="#fde047", outline="")
        for x, top, gap in pipes:
            c.create_rectangle(x, 0, x + 50, top, fill="#16a34a", outline="")
            c.create_rectangle(x, top + gap, x + 50, h, fill="#16a34a", outline="")
            if (
                bird[0] + 10 > x and bird[0] - 10 < x + 50
                and (bird[1] - 10 < top or bird[1] + 10 > top + gap)
            ):
                alive["v"] = False
                messagebox.showinfo("Flappy", f"Score {score['v']}", parent=win)
                return
        if bird[1] > h or bird[1] < 0:
            alive["v"] = False
            messagebox.showinfo("Flappy", f"Score {score['v']}", parent=win)
            return
        c.create_text(w // 2, 30, text=str(score["v"]), fill="#fff", font=("Segoe UI", 20, "bold"))
        win.after(16, loop)

    loop()


def _game_snake(win: tk.Toplevel) -> None:
    win.title("Snake")
    cell, cols, rows = 16, 28, 20
    canvas = tk.Canvas(win, width=cols * cell, height=rows * cell, bg="#0f172a", highlightthickness=0)
    canvas.pack(padx=8, pady=8)
    snake = [[8, 8], [7, 8], [6, 8]]
    direction = {"d": (1, 0)}
    food = [12, 8]
    alive = {"v": True}

    def key(e) -> None:
        m = {"Up": (0, -1), "Down": (0, 1), "Left": (-1, 0), "Right": (1, 0)}
        if e.keysym in m:
            nd = m[e.keysym]
            if (nd[0] * -1, nd[1] * -1) != direction["d"]:
                direction["d"] = nd

    win.bind("<Key>", key)
    win.focus_force()

    def step() -> None:
        if not alive["v"]:
            return
        dx, dy = direction["d"]
        head = [snake[0][0] + dx, snake[0][1] + dy]
        if head[0] < 0 or head[1] < 0 or head[0] >= cols or head[1] >= rows or head in snake:
            alive["v"] = False
            messagebox.showinfo("Snake", f"Score {len(snake)}", parent=win)
            return
        snake.insert(0, head)
        if head == food:
            while food in snake:
                food[0], food[1] = random.randint(0, cols - 1), random.randint(0, rows - 1)
        else:
            snake.pop()
        canvas.delete("all")
        canvas.create_rectangle(food[0] * cell, food[1] * cell, food[0] * cell + cell, food[1] * cell + cell, fill="#f43f5e", outline="")
        for x, y in snake:
            canvas.create_rectangle(x * cell, y * cell, x * cell + cell, y * cell + cell, fill="#22c55e", outline="")
        win.after(80, step)

    step()


def _game_2048(win: tk.Toplevel) -> None:
    win.title("2048")
    grid = [[0] * 4 for _ in range(4)]

    def spawn() -> None:
        empty = [(r, c) for r in range(4) for c in range(4) if grid[r][c] == 0]
        if empty:
            r, c = random.choice(empty)
            grid[r][c] = 4 if random.random() < 0.1 else 2

    def compress(row: list[int]) -> list[int]:
        arr = [x for x in row if x]
        out: list[int] = []
        i = 0
        while i < len(arr):
            if i + 1 < len(arr) and arr[i] == arr[i + 1]:
                out.append(arr[i] * 2)
                i += 2
            else:
                out.append(arr[i])
                i += 1
        return out + [0] * (4 - len(out))

    labels: list[list[tk.Label]] = []
    frame = tk.Frame(win, bg="#111")
    frame.pack(padx=10, pady=10)
    colors = {0: "#1e293b", 2: "#334155", 4: "#475569", 8: "#b45309", 16: "#c2410c", 32: "#dc2626", 64: "#e11d48", 128: "#7c3aed", 256: "#6d28d9", 512: "#2563eb", 1024: "#0891b2", 2048: "#ca8a04"}

    def draw() -> None:
        for r in range(4):
            for c in range(4):
                v = grid[r][c]
                labels[r][c].config(text=str(v) if v else "", bg=colors.get(v, "#0f172a"))

    for r in range(4):
        row_l = []
        for c in range(4):
            lb = tk.Label(frame, width=6, height=3, font=("Segoe UI", 16, "bold"), fg="#f8fafc", bg="#1e293b")
            lb.grid(row=r, column=c, padx=4, pady=4)
            row_l.append(lb)
        labels.append(row_l)

    def move(dx: int, dy: int) -> None:
        old = [row[:] for row in grid]
        if dx:
            for r in range(4):
                row = grid[r][:]
                grid[r] = compress(row) if dx < 0 else compress(row[::-1])[::-1]
        else:
            for c in range(4):
                col = [grid[r][c] for r in range(4)]
                new = compress(col) if dy < 0 else compress(col[::-1])[::-1]
                for r in range(4):
                    grid[r][c] = new[r]
        if grid != old:
            spawn()
            draw()

    def key(e) -> None:
        m = {"Up": (0, -1), "Down": (0, 1), "Left": (-1, 0), "Right": (1, 0)}
        if e.keysym in m:
            move(*m[e.keysym])

    spawn()
    spawn()
    draw()
    win.bind("<Key>", key)
    win.focus_force()


def _game_bricks(win: tk.Toplevel) -> None:
    win.title("Brick Break")
    w, h = 420, 360
    c = tk.Canvas(win, width=w, height=h, bg="#0f172a", highlightthickness=0)
    c.pack()
    paddle = c.create_rectangle(w // 2 - 40, h - 20, w // 2 + 40, h - 10, fill="#3b82f6", outline="")
    ball = c.create_oval(w // 2 - 6, h // 2, w // 2 + 6, h // 2 + 12, fill="#fff", outline="")
    vel = {"x": 3.5, "y": -3.5}
    bricks = []
    for r in range(4):
        for col in range(8):
            x1, y1 = 20 + col * 48, 30 + r * 22
            bricks.append(c.create_rectangle(x1, y1, x1 + 44, y1 + 18, fill="#f43f5e", outline=""))

    def move(e) -> None:
        x = e.x
        c.coords(paddle, x - 40, h - 20, x + 40, h - 10)

    c.bind("<Motion>", move)

    def loop() -> None:
        c.move(ball, vel["x"], vel["y"])
        x1, y1, x2, y2 = c.coords(ball)
        if x1 <= 0 or x2 >= w:
            vel["x"] *= -1
        if y1 <= 0:
            vel["y"] *= -1
        px1, py1, px2, py2 = c.coords(paddle)
        if y2 >= py1 and x2 >= px1 and x1 <= px2 and vel["y"] > 0:
            vel["y"] *= -1
        for b in bricks[:]:
            bx1, by1, bx2, by2 = c.coords(b)
            if x2 >= bx1 and x1 <= bx2 and y2 >= by1 and y1 <= by2:
                c.delete(b)
                bricks.remove(b)
                vel["y"] *= -1
                break
        if not bricks:
            messagebox.showinfo("Bricks", "Cleared!", parent=win)
            return
        if y2 >= h:
            messagebox.showinfo("Bricks", "Miss.", parent=win)
            return
        win.after(16, loop)

    loop()


def _game_aim(win: tk.Toplevel) -> None:
    win.title("Aim Rush")
    w, h = 480, 360
    c = tk.Canvas(win, width=w, height=h, bg="#0f172a", highlightthickness=0)
    c.pack()
    score = {"v": 0}
    status = tk.Label(win, text="Score: 0", fg="#e2e8f0", bg="#111")
    status.pack()
    tid = {"id": None}

    def spawn() -> None:
        if tid["id"]:
            c.delete(tid["id"])
        r = random.randint(12, 22)
        x, y = random.randint(r, w - r), random.randint(r, h - r)
        tid["id"] = c.create_oval(x - r, y - r, x + r, y + r, fill="#f43f5e", outline="")

    def click(e) -> None:
        if not tid["id"]:
            return
        x1, y1, x2, y2 = c.coords(tid["id"])
        if x1 <= e.x <= x2 and y1 <= e.y <= y2:
            score["v"] += 1
            status.config(text=f"Score: {score['v']}")
            spawn()

    c.bind("<Button-1>", click)
    spawn()


def _game_sequence(win: tk.Toplevel) -> None:
    win.title("Sequence")
    seq: list[int] = []
    state = {"accept": False, "pos": 0}
    status = tk.Label(win, text="Watch", fg="#e2e8f0", bg="#111", font=("Segoe UI", 12))
    status.pack(pady=8)
    colors = ["#ef4444", "#22c55e", "#3b82f6", "#eab308"]
    btns: list[tk.Button] = []

    def flash(i: int, on: bool) -> None:
        btns[i].config(bg="#fff" if on else colors[i])

    def play(idx: int = 0) -> None:
        state["accept"] = False
        if idx >= len(seq):
            state["accept"] = True
            state["pos"] = 0
            status.config(text=f"Go — level {len(seq)}")
            return
        flash(seq[idx], True)
        win.after(380, lambda: (flash(seq[idx], False), win.after(160, lambda: play(idx + 1))))

    def nxt() -> None:
        seq.append(random.randint(0, 3))
        win.after(350, play)

    def press(i: int) -> None:
        if not state["accept"]:
            return
        if i != seq[state["pos"]]:
            messagebox.showinfo("Sequence", f"Level {len(seq)}", parent=win)
            seq.clear()
            nxt()
            return
        state["pos"] += 1
        if state["pos"] >= len(seq):
            win.after(400, nxt)

    row = tk.Frame(win, bg="#111")
    row.pack(pady=12)
    for i in range(4):
        b = tk.Button(row, width=8, height=4, bg=colors[i], relief="flat", command=lambda i=i: press(i))
        b.grid(row=0, column=i, padx=6)
        btns.append(b)
    nxt()


def _game_memory(win: tk.Toplevel) -> None:
    win.title("Memory Flip")
    symbols = list("AABBCCDDEEFFGGHH")
    random.shuffle(symbols)
    first = {"i": None}
    buttons: list[tk.Button] = []
    locked = {"v": False}
    matched = {"n": 0}

    def click(i: int) -> None:
        if locked["v"]:
            return
        b = buttons[i]
        if b["text"] != "?":
            return
        b.config(text=symbols[i], bg="#334155")
        if first["i"] is None:
            first["i"] = i
            return
        j = first["i"]
        first["i"] = None
        if symbols[i] == symbols[j]:
            matched["n"] += 1
            buttons[i].config(bg="#166534")
            buttons[j].config(bg="#166534")
            if matched["n"] == 8:
                messagebox.showinfo("Memory", "Cleared", parent=win)
        else:
            locked["v"] = True

            def hide() -> None:
                buttons[i].config(text="?", bg="#1e293b")
                buttons[j].config(text="?", bg="#1e293b")
                locked["v"] = False

            win.after(500, hide)

    frame = tk.Frame(win, bg="#111")
    frame.pack(padx=12, pady=12)
    for i in range(16):
        b = tk.Button(frame, text="?", width=4, height=2, font=("Segoe UI", 14, "bold"), bg="#1e293b", fg="#f1f5f9", relief="flat", command=lambda i=i: click(i))
        b.grid(row=i // 4, column=i % 4, padx=4, pady=4)
        buttons.append(b)


def _game_reaction(win: tk.Toplevel) -> None:
    win.title("Reaction")
    state = {"t0": 0.0, "armed": False}
    lbl = tk.Label(win, text="Start → wait for green → click", fg="#e5e7eb", bg="#111")
    lbl.pack(pady=12)
    panel = tk.Frame(win, width=320, height=200, bg="#1f2937")
    panel.pack(padx=20, pady=10)
    panel.pack_propagate(False)

    def arm() -> None:
        panel.config(bg="#1f2937")
        state["armed"] = False

        def go() -> None:
            state["armed"] = True
            state["t0"] = time.time()
            panel.config(bg="#22c55e")
            lbl.config(text="CLICK")

        win.after(random.randint(1000, 3000), go)

    def click(_e=None) -> None:
        if not state["armed"]:
            lbl.config(text="Too early")
            return
        ms = int((time.time() - state["t0"]) * 1000)
        state["armed"] = False
        lbl.config(text=f"{ms} ms")
        panel.config(bg="#1f2937")

    panel.bind("<Button-1>", click)
    tk.Button(win, text="Start", command=arm, bg="#3b82f6", fg="#fff", relief="flat").pack(pady=8)


def _game_pong(win: tk.Toplevel) -> None:
    win.title("Pong")
    w, h = 480, 320
    c = tk.Canvas(win, width=w, height=h, bg="#0f172a", highlightthickness=0)
    c.pack(padx=8, pady=8)
    paddle = c.create_rectangle(w // 2 - 40, h - 24, w // 2 + 40, h - 12, fill="#3b82f6", outline="")
    ball = c.create_oval(w // 2 - 7, h // 2 - 7, w // 2 + 7, h // 2 + 7, fill="#f8fafc", outline="")
    vel = {"x": 3.5, "y": -3.5}

    def move(e) -> None:
        c.coords(paddle, e.x - 40, h - 24, e.x + 40, h - 12)

    c.bind("<Motion>", move)

    def step() -> None:
        c.move(ball, vel["x"], vel["y"])
        x1, y1, x2, y2 = c.coords(ball)
        if x1 <= 0 or x2 >= w:
            vel["x"] *= -1
        if y1 <= 0:
            vel["y"] *= -1
        px1, py1, px2, py2 = c.coords(paddle)
        if y2 >= py1 and x2 >= px1 and x1 <= px2 and vel["y"] > 0:
            vel["y"] *= -1
        if y2 >= h:
            messagebox.showinfo("Pong", "Miss", parent=win)
            return
        win.after(16, step)

    step()


def _game_clicker(win: tk.Toplevel) -> None:
    win.title("Clicker")
    score = {"v": 0, "p": 1}
    lbl = tk.Label(win, text="0", font=("Segoe UI", 32, "bold"), fg="#f8fafc", bg="#111")
    lbl.pack(pady=16)

    def hit() -> None:
        score["v"] += score["p"]
        lbl.config(text=str(score["v"]))

    def upgrade() -> None:
        if score["v"] >= 20 * score["p"]:
            score["v"] -= 20 * score["p"]
            score["p"] += 1
            lbl.config(text=str(score["v"]))
            up.config(text=f"Upgrade power ({score['p']}) — cost {20 * score['p']}")

    tk.Button(win, text="HIT", font=("Segoe UI", 16, "bold"), width=12, height=2, bg="#e11d48", fg="#fff", relief="flat", command=hit).pack(pady=8)
    up = tk.Button(win, text="Upgrade power (1) — cost 20", command=upgrade, bg="#3b82f6", fg="#fff", relief="flat")
    up.pack(pady=8)


def _game_minichess(win: tk.Toplevel) -> None:
    win.title("Mini Chess")
    size = 5
    board = [[""] * size for _ in range(size)]
    for c in range(size):
        board[1][c] = "p"
        board[size - 2][c] = "P"
    board[0][size // 2] = "k"
    board[size - 1][size // 2] = "K"
    sel = {"r": None, "c": None}
    labels: list[list[tk.Label]] = []
    turn = {"white": True}

    def redraw() -> None:
        for r in range(size):
            for c in range(size):
                bg = "#334155" if (r + c) % 2 == 0 else "#1e293b"
                if sel["r"] == r and sel["c"] == c:
                    bg = "#2563eb"
                labels[r][c].config(text=board[r][c], bg=bg)

    def click(r: int, c: int) -> None:
        piece = board[r][c]
        if sel["r"] is None:
            if not piece:
                return
            if piece.isupper() != turn["white"]:
                return
            sel["r"], sel["c"] = r, c
            redraw()
            return
        sr, sc = sel["r"], sel["c"]
        sel["r"] = sel["c"] = None
        if abs(sr - r) <= 1 and abs(sc - c) <= 1 and (sr != r or sc != c):
            if board[r][c] and board[r][c].isupper() == board[sr][sc].isupper():
                redraw()
                return
            board[r][c] = board[sr][sc]
            board[sr][sc] = ""
            turn["white"] = not turn["white"]
        redraw()

    frame = tk.Frame(win, bg="#111")
    frame.pack(padx=10, pady=10)
    for r in range(size):
        row = []
        for c in range(size):
            lb = tk.Label(frame, width=3, height=1, font=("Segoe UI", 18, "bold"), fg="#f8fafc", bg="#1e293b")
            lb.grid(row=r, column=c, padx=2, pady=2)
            lb.bind("<Button-1>", lambda e, r=r, c=c: click(r, c))
            row.append(lb)
        labels.append(row)
    redraw()

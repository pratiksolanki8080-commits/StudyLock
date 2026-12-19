from __future__ import annotations

import random
import time
import tkinter as tk
from tkinter import messagebox


def open_game_launcher(break_minutes: int = 10) -> None:
    """Ultimate break: pick a game while the break timer runs."""
    root = tk.Tk()
    root.title("StudyLock — Break arena")
    root.configure(bg="#0a0a0a")
    root.geometry("720x560")
    root.attributes("-topmost", True)

    end_at = time.time() + max(1, break_minutes) * 60

    header = tk.Frame(root, bg="#0a0a0a")
    header.pack(fill="x", pady=12, padx=16)
    tk.Label(
        header, text="BREAK ARENA", font=("Segoe UI", 22, "bold"),
        fg="#ffffff", bg="#0a0a0a",
    ).pack(side="left")
    timer_lbl = tk.Label(
        header, text="", font=("Consolas", 16), fg="#4ade80", bg="#0a0a0a",
    )
    timer_lbl.pack(side="right")

    tk.Label(
        root,
        text="You earned this. Play something sharp — then back to the mission.",
        fg="#9ca3af", bg="#0a0a0a", font=("Segoe UI", 11),
    ).pack(pady=(0, 10))

    grid = tk.Frame(root, bg="#0a0a0a")
    grid.pack(expand=True, fill="both", padx=16, pady=8)

    games = [
        ("Memory Match", _game_memory),
        ("Sequence Mind", _game_sequence),
        ("Snake", _game_snake),
        ("2048", _game_2048),
        ("Reaction Lab", _game_reaction),
        ("Tic-Tac-Toe", _game_ttt),
        ("Mini Chess", _game_minichess),
        ("Number Hunt", _game_number_hunt),
        ("Typing Sprint", _game_typing),
        ("Pong", _game_pong),
        ("Aim Trainer", _game_aim),
        ("Sudoku 4×4", _game_sudoku4),
    ]

    def run_game(fn) -> None:
        win = tk.Toplevel(root)
        win.configure(bg="#111")
        win.attributes("-topmost", True)
        fn(win)

    for i, (name, fn) in enumerate(games):
        r, c = divmod(i, 3)
        b = tk.Button(
            grid, text=name, font=("Segoe UI", 12, "bold"),
            bg="#1e1e1e", fg="#f8fafc", activebackground="#3b82f6",
            activeforeground="#fff", relief="flat", padx=12, pady=18,
            command=lambda f=fn: run_game(f),
        )
        b.grid(row=r, column=c, sticky="nsew", padx=8, pady=8)

    for i in range(3):
        grid.columnconfigure(i, weight=1)
    for i in range(4):
        grid.rowconfigure(i, weight=1)

    def tick() -> None:
        left = int(max(0, end_at - time.time()))
        m, s = divmod(left, 60)
        timer_lbl.config(text=f"break {m:02d}:{s:02d}")
        if left <= 0:
            messagebox.showinfo("Break over", "Break complete. Nice work.", parent=root)
            root.destroy()
            return
        root.after(500, tick)

    tick()
    root.mainloop()


# ---------- individual games ----------

def _game_memory(win: tk.Toplevel) -> None:
    win.title("Memory Match")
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
                messagebox.showinfo("Memory", "Board cleared. Working memory reps +1.", parent=win)
        else:
            locked["v"] = True

            def hide() -> None:
                buttons[i].config(text="?", bg="#1e293b")
                buttons[j].config(text="?", bg="#1e293b")
                locked["v"] = False

            win.after(550, hide)

    frame = tk.Frame(win, bg="#111")
    frame.pack(padx=12, pady=12)
    for i in range(16):
        b = tk.Button(
            frame, text="?", width=4, height=2, font=("Segoe UI", 14, "bold"),
            bg="#1e293b", fg="#f1f5f9", relief="flat",
            command=lambda i=i: click(i),
        )
        b.grid(row=i // 4, column=i % 4, padx=4, pady=4)
        buttons.append(b)


def _game_sequence(win: tk.Toplevel) -> None:
    win.title("Sequence Mind")
    seq: list[int] = []
    state = {"accept": False, "pos": 0, "level": 0}
    status = tk.Label(win, text="Watch the sequence", fg="#e2e8f0", bg="#111", font=("Segoe UI", 12))
    status.pack(pady=8)
    colors = ["#ef4444", "#22c55e", "#3b82f6", "#eab308"]
    btns: list[tk.Button] = []

    def flash(i: int, on: bool) -> None:
        btns[i].config(bg="#ffffff" if on else colors[i])

    def play_seq(idx: int = 0) -> None:
        state["accept"] = False
        if idx >= len(seq):
            state["accept"] = True
            state["pos"] = 0
            status.config(text=f"Your turn — level {state['level']}")
            return
        flash(seq[idx], True)
        win.after(400, lambda: (flash(seq[idx], False), win.after(200, lambda: play_seq(idx + 1))))

    def next_round() -> None:
        seq.append(random.randint(0, 3))
        state["level"] = len(seq)
        status.config(text=f"Level {state['level']}")
        win.after(400, play_seq)

    def press(i: int) -> None:
        if not state["accept"]:
            return
        if i != seq[state["pos"]]:
            messagebox.showinfo("Sequence", f"Missed at level {state['level']}.", parent=win)
            seq.clear()
            next_round()
            return
        state["pos"] += 1
        if state["pos"] >= len(seq):
            status.config(text="Good. Next…")
            win.after(500, next_round)

    row = tk.Frame(win, bg="#111")
    row.pack(pady=12)
    for i in range(4):
        b = tk.Button(
            row, width=8, height=4, bg=colors[i], relief="flat",
            command=lambda i=i: press(i),
        )
        b.grid(row=0, column=i, padx=6)
        btns.append(b)
    next_round()


def _game_snake(win: tk.Toplevel) -> None:
    win.title("Snake")
    cell = 16
    cols, rows = 28, 20
    canvas = tk.Canvas(win, width=cols * cell, height=rows * cell, bg="#0f172a", highlightthickness=0)
    canvas.pack(padx=8, pady=8)
    snake = [[8, 8], [7, 8], [6, 8]]
    direction = {"d": (1, 0)}
    food = [random.randint(0, cols - 1), random.randint(0, rows - 1)]
    alive = {"v": True}

    def place_food() -> None:
        while True:
            f = [random.randint(0, cols - 1), random.randint(0, rows - 1)]
            if f not in snake:
                food[0], food[1] = f
                return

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
        if (
            head[0] < 0 or head[1] < 0 or head[0] >= cols or head[1] >= rows or head in snake
        ):
            alive["v"] = False
            messagebox.showinfo("Snake", f"Score: {len(snake)}", parent=win)
            return
        snake.insert(0, head)
        if head == food:
            place_food()
        else:
            snake.pop()
        canvas.delete("all")
        canvas.create_rectangle(
            food[0] * cell, food[1] * cell, food[0] * cell + cell, food[1] * cell + cell,
            fill="#f43f5e", outline="",
        )
        for x, y in snake:
            canvas.create_rectangle(
                x * cell, y * cell, x * cell + cell, y * cell + cell,
                fill="#22c55e", outline="",
            )
        win.after(90, step)

    step()


def _game_2048(win: tk.Toplevel) -> None:
    win.title("2048")
    grid = [[0] * 4 for _ in range(4)]

    def spawn() -> None:
        empty = [(r, c) for r in range(4) for c in range(4) if grid[r][c] == 0]
        if not empty:
            return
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
    colors = {
        0: "#1e293b", 2: "#334155", 4: "#475569", 8: "#b45309",
        16: "#c2410c", 32: "#dc2626", 64: "#e11d48", 128: "#7c3aed",
        256: "#6d28d9", 512: "#2563eb", 1024: "#0891b2", 2048: "#ca8a04",
    }

    def draw() -> None:
        for r in range(4):
            for c in range(4):
                v = grid[r][c]
                labels[r][c].config(
                    text=str(v) if v else "",
                    bg=colors.get(v, "#0f172a"),
                )

    for r in range(4):
        row_l = []
        for c in range(4):
            lb = tk.Label(
                frame, width=6, height=3, font=("Segoe UI", 16, "bold"),
                fg="#f8fafc", bg="#1e293b",
            )
            lb.grid(row=r, column=c, padx=4, pady=4)
            row_l.append(lb)
        labels.append(row_l)

    def move(dx: int, dy: int) -> None:
        nonlocal grid
        old = [row[:] for row in grid]
        if dx:
            for r in range(4):
                row = grid[r][:]
                if dx < 0:
                    grid[r] = compress(row)
                else:
                    grid[r] = compress(row[::-1])[::-1]
        else:
            for c in range(4):
                col = [grid[r][c] for r in range(4)]
                if dy < 0:
                    new = compress(col)
                else:
                    new = compress(col[::-1])[::-1]
                for r in range(4):
                    grid[r][c] = new[r]
        if grid != old:
            spawn()
            draw()

    def key(e) -> None:
        m = {"Up": (0, -1), "Down": (0, 1), "Left": (-1, 0), "Right": (1, 0)}
        if e.keysym in m:
            dx, dy = m[e.keysym]
            move(dx, dy)

    spawn()
    spawn()
    draw()
    win.bind("<Key>", key)
    win.focus_force()


def _game_reaction(win: tk.Toplevel) -> None:
    win.title("Reaction Lab")
    state = {"t0": 0.0, "armed": False}
    lbl = tk.Label(win, text="Click Start. Wait for GREEN. Click fast.", fg="#e5e7eb", bg="#111", font=("Segoe UI", 12))
    lbl.pack(pady=12)
    panel = tk.Frame(win, width=320, height=200, bg="#1f2937")
    panel.pack(padx=20, pady=10)
    panel.pack_propagate(False)

    def arm() -> None:
        panel.config(bg="#1f2937")
        lbl.config(text="Wait…")
        state["armed"] = False

        def go() -> None:
            state["armed"] = True
            state["t0"] = time.time()
            panel.config(bg="#22c55e")
            lbl.config(text="CLICK!")

        win.after(random.randint(1200, 3500), go)

    def click(_e=None) -> None:
        if not state["armed"]:
            lbl.config(text="Too early.")
            return
        ms = int((time.time() - state["t0"]) * 1000)
        state["armed"] = False
        lbl.config(text=f"{ms} ms — again?")
        panel.config(bg="#1f2937")

    panel.bind("<Button-1>", click)
    tk.Button(win, text="Start", command=arm, bg="#3b82f6", fg="#fff", relief="flat", padx=16, pady=8).pack(pady=8)


def _game_ttt(win: tk.Toplevel) -> None:
    win.title("Tic-Tac-Toe")
    board = [""] * 9
    turn = {"p": "X"}
    buttons: list[tk.Button] = []

    def winner() -> str:
        lines = [(0, 1, 2), (3, 4, 5), (6, 7, 8), (0, 3, 6), (1, 4, 7), (2, 5, 8), (0, 4, 8), (2, 4, 6)]
        for a, b, c in lines:
            if board[a] and board[a] == board[b] == board[c]:
                return board[a]
        if all(board):
            return "draw"
        return ""

    def ai() -> None:
        opts = [i for i, v in enumerate(board) if not v]
        if not opts:
            return
        # win/block trivial
        for mark in ("O", "X"):
            for i in opts:
                board[i] = mark
                if winner() == mark:
                    if mark == "O":
                        buttons[i].config(text="O")
                        return
                    board[i] = ""
                    break
                board[i] = ""
            else:
                continue
            board[i] = "O"
            buttons[i].config(text="O")
            return
        i = random.choice(opts)
        board[i] = "O"
        buttons[i].config(text="O")

    def click(i: int) -> None:
        if board[i] or winner():
            return
        board[i] = "X"
        buttons[i].config(text="X")
        w = winner()
        if w:
            messagebox.showinfo("TTT", "Draw" if w == "draw" else f"{w} wins", parent=win)
            return
        ai()
        w = winner()
        if w:
            messagebox.showinfo("TTT", "Draw" if w == "draw" else f"{w} wins", parent=win)

    frame = tk.Frame(win, bg="#111")
    frame.pack(padx=12, pady=12)
    for i in range(9):
        b = tk.Button(
            frame, text="", width=4, height=2, font=("Segoe UI", 18, "bold"),
            bg="#1e293b", fg="#f8fafc", relief="flat", command=lambda i=i: click(i),
        )
        b.grid(row=i // 3, column=i % 3, padx=4, pady=4)
        buttons.append(b)


def _game_minichess(win: tk.Toplevel) -> None:
    """Simplified 5x5 chess-like: kings + pawns. Fun, not FIDE."""
    win.title("Mini Chess (5×5)")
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
                piece = board[r][c]
                bg = "#334155" if (r + c) % 2 == 0 else "#1e293b"
                if sel["r"] == r and sel["c"] == c:
                    bg = "#2563eb"
                labels[r][c].config(text=piece, bg=bg)

    def click(r: int, c: int) -> None:
        piece = board[r][c]
        if sel["r"] is None:
            if not piece:
                return
            is_white = piece.isupper()
            if is_white != turn["white"]:
                return
            sel["r"], sel["c"] = r, c
            redraw()
            return
        sr, sc = sel["r"], sel["c"]
        sel["r"] = sel["c"] = None
        # very loose movement: any adjacent square / pawn forward
        if abs(sr - r) <= 1 and abs(sc - c) <= 1 and (sr != r or sc != c):
            target = board[r][c]
            if target and target.isupper() == board[sr][sc].isupper():
                redraw()
                return
            board[r][c] = board[sr][sc]
            board[sr][sc] = ""
            turn["white"] = not turn["white"]
        redraw()

    frame = tk.Frame(win, bg="#111")
    frame.pack(padx=10, pady=10)
    tk.Label(win, text="K/k kings · P/p pawns · adjacent moves · local multiplayer",
             fg="#94a3b8", bg="#111").pack()
    for r in range(size):
        row = []
        for c in range(size):
            lb = tk.Label(
                frame, width=3, height=1, font=("Segoe UI", 18, "bold"),
                fg="#f8fafc", bg="#1e293b",
            )
            lb.grid(row=r, column=c, padx=2, pady=2)
            lb.bind("<Button-1>", lambda e, r=r, c=c: click(r, c))
            row.append(lb)
        labels.append(row)
    redraw()


def _game_number_hunt(win: tk.Toplevel) -> None:
    win.title("Number Hunt")
    n = 25
    nums = list(range(1, n + 1))
    random.shuffle(nums)
    next_n = {"v": 1}
    status = tk.Label(win, text="Tap 1 → 25 in order", fg="#e2e8f0", bg="#111", font=("Segoe UI", 12))
    status.pack(pady=6)
    t0 = time.time()
    frame = tk.Frame(win, bg="#111")
    frame.pack(padx=8, pady=8)

    def click(v: int, b: tk.Button) -> None:
        if v != next_n["v"]:
            return
        b.config(state="disabled", bg="#14532d")
        next_n["v"] += 1
        if next_n["v"] > n:
            dt = time.time() - t0
            messagebox.showinfo("Hunt", f"Cleared in {dt:.1f}s", parent=win)

    for i, v in enumerate(nums):
        b = tk.Button(
            frame, text=str(v), width=4, height=2, font=("Segoe UI", 11, "bold"),
            bg="#1e293b", fg="#f8fafc", relief="flat",
        )
        b.config(command=lambda v=v, b=b: click(v, b))
        b.grid(row=i // 5, column=i % 5, padx=3, pady=3)


def _game_typing(win: tk.Toplevel) -> None:
    win.title("Typing Sprint")
    samples = [
        "focus is a muscle you train in silence",
        "deep work beats shallow scrolling every time",
        "one more block and the mountain moves",
        "attention is the rarest currency you spend",
    ]
    target = random.choice(samples)
    tk.Label(win, text=target, fg="#93c5fd", bg="#111", font=("Segoe UI", 12), wraplength=420).pack(pady=12, padx=12)
    entry = tk.Entry(win, font=("Consolas", 12), width=48, bg="#1e293b", fg="#f8fafc", insertbackground="#fff")
    entry.pack(pady=8)
    entry.focus_force()
    t0 = {"v": time.time()}

    def check(_e=None) -> None:
        if entry.get().strip() == target:
            dt = time.time() - t0["v"]
            wpm = (len(target.split()) / max(dt, 0.1)) * 60
            messagebox.showinfo("Typing", f"{dt:.1f}s · {wpm:.0f} WPM", parent=win)

    entry.bind("<Return>", check)


def _game_pong(win: tk.Toplevel) -> None:
    win.title("Pong")
    w, h = 480, 320
    c = tk.Canvas(win, width=w, height=h, bg="#0f172a", highlightthickness=0)
    c.pack(padx=8, pady=8)
    paddle = c.create_rectangle(w // 2 - 40, h - 24, w // 2 + 40, h - 12, fill="#3b82f6", outline="")
    ball = c.create_oval(w // 2 - 7, h // 2 - 7, w // 2 + 7, h // 2 + 7, fill="#f8fafc", outline="")
    vel = {"x": 3.5, "y": -3.5}

    def move(e) -> None:
        x = e.x
        c.coords(paddle, x - 40, h - 24, x + 40, h - 12)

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
            messagebox.showinfo("Pong", "Miss — try again.", parent=win)
            return
        win.after(16, step)

    step()


def _game_aim(win: tk.Toplevel) -> None:
    win.title("Aim Trainer")
    w, h = 480, 360
    c = tk.Canvas(win, width=w, height=h, bg="#0f172a", highlightthickness=0)
    c.pack(padx=8, pady=8)
    score = {"v": 0}
    status = tk.Label(win, text="Score: 0", fg="#e2e8f0", bg="#111")
    status.pack()
    target = {"id": None}

    def spawn() -> None:
        if target["id"]:
            c.delete(target["id"])
        r = 16
        x = random.randint(r, w - r)
        y = random.randint(r, h - r)
        target["id"] = c.create_oval(x - r, y - r, x + r, y + r, fill="#f43f5e", outline="")

    def click(e) -> None:
        if not target["id"]:
            return
        x1, y1, x2, y2 = c.coords(target["id"])
        if x1 <= e.x <= x2 and y1 <= e.y <= y2:
            score["v"] += 1
            status.config(text=f"Score: {score['v']}")
            spawn()

    c.bind("<Button-1>", click)
    spawn()


def _game_sudoku4(win: tk.Toplevel) -> None:
    win.title("Sudoku 4×4")
    # Simple fixed puzzle
    puzzle = [
        [1, 0, 0, 4],
        [0, 0, 1, 0],
        [0, 4, 0, 0],
        [2, 0, 0, 3],
    ]
    solution = [
        [1, 3, 2, 4],
        [4, 2, 1, 3],
        [3, 4, 2, 1],
        [2, 1, 4, 3],
    ]
    entries: list[list[tk.Entry]] = []
    frame = tk.Frame(win, bg="#111")
    frame.pack(padx=12, pady=12)
    for r in range(4):
        row = []
        for c in range(4):
            e = tk.Entry(frame, width=3, font=("Consolas", 16), justify="center",
                         bg="#1e293b", fg="#f8fafc", insertbackground="#fff")
            e.grid(row=r, column=c, padx=3, pady=3)
            if puzzle[r][c]:
                e.insert(0, str(puzzle[r][c]))
                e.config(state="disabled", disabledbackground="#334155", disabledforeground="#fff")
            row.append(e)
        entries.append(row)

    def check() -> None:
        for r in range(4):
            for c in range(4):
                val = entries[r][c].get().strip()
                if val != str(solution[r][c]):
                    messagebox.showinfo("Sudoku", "Not yet — keep going.", parent=win)
                    return
        messagebox.showinfo("Sudoku", "Solved.", parent=win)

    tk.Button(win, text="Check", command=check, bg="#3b82f6", fg="#fff", relief="flat", padx=12, pady=6).pack(pady=8)

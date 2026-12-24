from __future__ import annotations

import random
import time
import tkinter as tk
from tkinter import messagebox


def _game_stack(win: tk.Toplevel) -> None:
    win.title("Stack Tower")
    w, h = 320, 480
    c = tk.Canvas(win, width=w, height=h, bg="#0A100D", highlightthickness=0)
    c.pack()
    layer_h = 18
    base = [w // 2 - 50, h - 40, w // 2 + 50, h - 40 + layer_h]
    stack = [base[:]]
    moving = [w // 2 - 50, 80, w // 2 + 50, 80 + layer_h]
    dir_ = {"v": 4}
    score = {"v": 0}
    alive = {"v": True}
    lbl = tk.Label(win, text="Click / Space to drop", fg="#A1ADA3", bg="#121D17")
    lbl.pack()

    def draw() -> None:
        c.delete("all")
        for i, s in enumerate(stack):
            color = "#A7C5A5" if i == len(stack) - 1 else "#5C8B73"
            c.create_rectangle(*s, fill=color, outline="")
        c.create_rectangle(*moving, fill="#E0B05C", outline="")

    def tick() -> None:
        if not alive["v"]:
            return
        moving[0] += dir_["v"]
        moving[2] += dir_["v"]
        if moving[2] >= w or moving[0] <= 0:
            dir_["v"] *= -1
        draw()
        win.after(20, tick)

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
        if top < 100:
            shift = 40
            for s in stack:
                s[1] += shift
                s[3] += shift
        lbl.config(text=f"Height {score['v']}")

    win.bind("<space>", drop)
    c.bind("<Button-1>", drop)
    win.focus_force()
    tick()


def _game_flappy(win: tk.Toplevel) -> None:
    win.title("Flappy Run")
    w, h = 400, 500
    c = tk.Canvas(win, width=w, height=h, bg="#294D50", highlightthickness=0)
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
        c.create_oval(bird[0] - 12, bird[1] - 12, bird[0] + 12, bird[1] + 12, fill="#F2CB78", outline="")
        for x, top, gap in pipes:
            c.create_rectangle(x, 0, x + 50, top, fill="#7FA982", outline="")
            c.create_rectangle(x, top + gap, x + 50, h, fill="#7FA982", outline="")
            if bird[0] + 10 > x and bird[0] - 10 < x + 50 and (bird[1] - 10 < top or bird[1] + 10 > top + gap):
                alive["v"] = False
                messagebox.showinfo("Flappy", f"Score {score['v']}", parent=win)
                return
        if bird[1] > h or bird[1] < 0:
            alive["v"] = False
            messagebox.showinfo("Flappy", f"Score {score['v']}", parent=win)
            return
        c.create_text(w // 2, 30, text=str(score["v"]), fill="#F2F0E9", font=("Segoe UI", 20, "bold"))
        win.after(20, loop)

    loop()


def _game_snake(win: tk.Toplevel) -> None:
    win.title("Snake")
    cell, cols, rows = 18, 26, 18
    status = tk.Label(win, bg="#121D17", fg="#E0B05C", pady=8, font=("Segoe UI", 11, "bold"))
    status.pack(fill="x")
    board = tk.Canvas(win, width=cell * cols, height=cell * rows, bg="#0A100D", highlightthickness=0)
    board.pack(padx=8, pady=8)
    snake = [(8, 8), (7, 8), (6, 8)]
    food = (12, 8)
    direction = pending = (1, 0)
    moves = {"up": (0, -1), "down": (0, 1), "left": (-1, 0), "right": (1, 0)}
    moves.update({"w": moves["up"], "s": moves["down"], "a": moves["left"], "d": moves["right"]})

    def key(event) -> None:
        nonlocal pending
        move = moves.get(event.keysym.lower())
        if move and move != (-direction[0], -direction[1]):
            pending = move

    def draw() -> None:
        status.config(text=f"Snake    ·    Apples  {len(snake) - 3}    ·    Arrows or WASD")
        board.delete("all")
        x, y = food[0] * cell, food[1] * cell
        board.create_oval(x+2, y+2, x+cell-2, y+cell-2, fill="#E0B05C", outline="")
        for index, (col, row) in enumerate(snake):
            x, y = col * cell, row * cell
            board.create_rectangle(x+1, y+1, x+cell-1, y+cell-1,
                                   fill="#ECF8DE" if index == 0 else "#83B692", outline="")

    def step() -> None:
        nonlocal food, direction
        direction = pending
        x, y = snake[0][0] + direction[0], snake[0][1] + direction[1]
        head = (x, y)
        if not (0 <= x < cols and 0 <= y < rows) or (head in snake and head != snake[-1]):
            status.config(text=f"Round complete    ·    Apples  {len(snake) - 3}")
            return
        snake.insert(0, head)
        if head != food:
            snake.pop()
        else:
            occupied = set(snake)
            empty = [(i, j) for i in range(cols) for j in range(rows) if (i, j) not in occupied]
            if not empty:
                draw()
                status.config(text="Perfect round! Board cleared.")
                return
            food = random.choice(empty)
        draw()
        win.after(max(78, 155 - 5 * (len(snake) - 3)), step)

    win.bind("<Key>", key)
    win.focus_set()
    draw()
    win.after(900, step)


def _game_2048(win: tk.Toplevel) -> None:
    win.title("2048")
    grid = [[0] * 4 for _ in range(4)]

    def spawn() -> None:
        empty = [(r, c) for r in range(4) for c in range(4) if grid[r][c] == 0]
        if empty:
            r, c = random.choice(empty)
            grid[r][c] = 4 if random.random() < 0.1 else 2

    def compress(row):
        arr = [x for x in row if x]
        out = []
        i = 0
        while i < len(arr):
            if i + 1 < len(arr) and arr[i] == arr[i + 1]:
                out.append(arr[i] * 2)
                i += 2
            else:
                out.append(arr[i])
                i += 1
        return out + [0] * (4 - len(out))

    labels = []
    frame = tk.Frame(win, bg="#121D17")
    frame.pack(padx=10, pady=10)
    colors = {0: "#17251D", 2: "#29392E", 4: "#34483A", 8: "#B9813F", 16: "#C47E59", 32: "#C75F55", 64: "#BE6E61", 128: "#6D8C7A", 256: "#587B66", 512: "#557E64", 1024: "#5D9C97", 2048: "#B9813F"}

    def draw() -> None:
        for r in range(4):
            for c in range(4):
                v = grid[r][c]
                labels[r][c].config(text=str(v) if v else "", bg=colors.get(v, "#0A100D"))

    for r in range(4):
        row_l = []
        for c in range(4):
            lb = tk.Label(frame, width=6, height=3, font=("Segoe UI", 16, "bold"), fg="#F2F0E9", bg="#17251D")
            lb.grid(row=r, column=c, padx=4, pady=4)
            row_l.append(lb)
        labels.append(row_l)

    def move(dx, dy) -> None:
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
    c = tk.Canvas(win, width=w, height=h, bg="#0A100D", highlightthickness=0)
    c.pack()
    paddle = c.create_rectangle(w // 2 - 40, h - 20, w // 2 + 40, h - 10, fill="#5C8B73", outline="")
    ball = c.create_oval(w // 2 - 6, h // 2, w // 2 + 6, h // 2 + 12, fill="#F2F0E9", outline="")
    vel = {"x": 3.5, "y": -3.5}
    bricks = []
    for r in range(4):
        for col in range(8):
            x1, y1 = 20 + col * 48, 30 + r * 22
            bricks.append(c.create_rectangle(x1, y1, x1 + 44, y1 + 18, fill="#DB7D70", outline=""))

    def move(e) -> None:
        c.coords(paddle, e.x - 40, h - 20, e.x + 40, h - 10)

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
        win.after(20, loop)

    loop()


def _game_aim(win: tk.Toplevel) -> None:
    win.title("Aim Rush")
    w, h = 480, 330
    status = tk.Label(win, fg="#F2F0E9", bg="#121D17", font=("Segoe UI", 11, "bold"), pady=8)
    status.pack(fill="x")
    board = tk.Canvas(win, width=w, height=h, bg="#0A100D", highlightthickness=0, cursor="crosshair")
    board.pack()
    hits = shots = streak = best = 0
    x = y = radius = 0
    deadline = time.monotonic() + 30

    def spawn() -> None:
        nonlocal x, y, radius
        radius = max(13, 28 - hits // 2)
        x, y = random.randint(radius, w-radius), random.randint(radius, h-radius)
        board.delete("all")
        for size, colour in ((radius, "#A7C5A5"), (radius * .72, "#203A2A"), (radius * .36, "#E0B05C")):
            board.create_oval(x-size, y-size, x+size, y+size, fill=colour, outline="")

    def click(event) -> None:
        nonlocal hits, shots, streak, best
        if time.monotonic() >= deadline:
            return
        shots += 1
        if (event.x - x)**2 + (event.y - y)**2 <= radius**2:
            hits += 1
            streak += 1
            best = max(best, streak)
            spawn()
        else:
            streak = 0

    def update() -> None:
        left = deadline - time.monotonic()
        accuracy = f"{hits / shots:.0%}" if shots else "—"
        if left <= 0:
            board.delete("all")
            board.create_text(w/2, h/2, text=f"Best streak   {best}", fill="#E0B05C", font=("Segoe UI", 22, "bold"))
            board.unbind("<Button-1>")
            clock = "Finished"
        else:
            clock = f"{int(left + .999)}s"
            win.after(150, update)
        status.config(text=f"{clock}    ·    {hits} hits    ·    {accuracy} accuracy    ·    {streak} in a row")

    board.bind("<Button-1>", click)
    spawn()
    update()


def _game_sequence(win: tk.Toplevel) -> None:
    win.title("Sequence")
    seq: list[int] = []
    state = {"accept": False, "pos": 0}
    status = tk.Label(win, text="Watch", fg="#F2F0E9", bg="#121D17")
    status.pack(pady=8)
    colors = ["#D27064", "#A7C5A5", "#5C8B73", "#D4A34F"]
    btns = []

    def flash(i, on) -> None:
        btns[i].config(bg="#F2F0E9" if on else colors[i])

    def play(idx=0) -> None:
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

    def press(i) -> None:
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

    row = tk.Frame(win, bg="#121D17")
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
    buttons = []
    locked = {"v": False}
    matched = {"n": 0}

    def click(i) -> None:
        if locked["v"]:
            return
        b = buttons[i]
        if b["text"] != "?":
            return
        b.config(text=symbols[i], bg="#29392E")
        if first["i"] is None:
            first["i"] = i
            return
        j = first["i"]
        first["i"] = None
        if symbols[i] == symbols[j]:
            matched["n"] += 1
            buttons[i].config(bg="#365C40")
            buttons[j].config(bg="#365C40")
            if matched["n"] == 8:
                messagebox.showinfo("Memory", "Cleared", parent=win)
        else:
            locked["v"] = True

            def hide() -> None:
                buttons[i].config(text="?", bg="#17251D")
                buttons[j].config(text="?", bg="#17251D")
                locked["v"] = False

            win.after(500, hide)

    frame = tk.Frame(win, bg="#121D17")
    frame.pack(padx=12, pady=12)
    for i in range(16):
        b = tk.Button(frame, text="?", width=4, height=2, font=("Segoe UI", 14, "bold"), bg="#17251D", fg="#F2F0E9", relief="flat", command=lambda i=i: click(i))
        b.grid(row=i // 4, column=i % 4, padx=4, pady=4)
        buttons.append(b)


def _game_reaction(win: tk.Toplevel) -> None:
    win.title("Reaction")
    state = {"t0": 0.0, "armed": False}
    lbl = tk.Label(win, text="Start → wait for green → click", fg="#F2F0E9", bg="#121D17")
    lbl.pack(pady=12)
    panel = tk.Frame(win, width=320, height=200, bg="#17251D")
    panel.pack(padx=20, pady=10)
    panel.pack_propagate(False)

    def arm() -> None:
        panel.config(bg="#17251D")
        state["armed"] = False

        def go() -> None:
            state["armed"] = True
            state["t0"] = time.time()
            panel.config(bg="#A7C5A5")
            lbl.config(text="CLICK")

        win.after(random.randint(1000, 3000), go)

    def click(_e=None) -> None:
        if not state["armed"]:
            lbl.config(text="Too early")
            return
        ms = int((time.time() - state["t0"]) * 1000)
        state["armed"] = False
        lbl.config(text=f"{ms} ms")
        panel.config(bg="#17251D")

    panel.bind("<Button-1>", click)
    tk.Button(win, text="Start", command=arm, bg="#5C8B73", fg="#F2F0E9", relief="flat").pack(pady=8)


def _game_pong(win: tk.Toplevel) -> None:
    win.title("Pong")
    w, h = 480, 320
    c = tk.Canvas(win, width=w, height=h, bg="#0A100D", highlightthickness=0)
    c.pack(padx=8, pady=8)
    paddle = c.create_rectangle(w // 2 - 40, h - 24, w // 2 + 40, h - 12, fill="#5C8B73", outline="")
    ball = c.create_oval(w // 2 - 7, h // 2 - 7, w // 2 + 7, h // 2 + 7, fill="#F2F0E9", outline="")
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
        win.after(20, step)

    step()


def _game_clicker(win: tk.Toplevel) -> None:
    win.title("Clicker")
    score = {"v": 0, "p": 1}
    lbl = tk.Label(win, text="0", font=("Segoe UI", 32, "bold"), fg="#F2F0E9", bg="#121D17")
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

    tk.Button(win, text="HIT", font=("Segoe UI", 16, "bold"), width=12, height=2, bg="#BE6E61", fg="#F2F0E9", relief="flat", command=hit).pack(pady=8)
    up = tk.Button(win, text="Upgrade power (1) — cost 20", command=upgrade, bg="#5C8B73", fg="#F2F0E9", relief="flat")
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
    labels = []
    turn = {"white": True}

    def redraw() -> None:
        for r in range(size):
            for c in range(size):
                bg = "#29392E" if (r + c) % 2 == 0 else "#17251D"
                if sel["r"] == r and sel["c"] == c:
                    bg = "#557E64"
                labels[r][c].config(text=board[r][c], bg=bg)

    def click(r, c) -> None:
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

    frame = tk.Frame(win, bg="#121D17")
    frame.pack(padx=10, pady=10)
    for r in range(size):
        row = []
        for c in range(size):
            lb = tk.Label(frame, width=3, height=1, font=("Segoe UI", 18, "bold"), fg="#F2F0E9", bg="#17251D")
            lb.grid(row=r, column=c, padx=2, pady=2)
            lb.bind("<Button-1>", lambda e, r=r, c=c: click(r, c))
            row.append(lb)
        labels.append(row)
    redraw()


def _game_minesweeper(win: tk.Toplevel) -> None:
    """Compact 8x8 Minesweeper with first-click safety, flags and flood reveal."""
    win.title("Minesweeper")
    win.geometry("520x590")
    win.configure(bg="#0A100D")
    size, mine_count = 8, 10
    palette = ["", "#A7C5A5", "#7FB2A0", "#E0B05C", "#6D8C7A", "#D27064", "#5D9C97", "#F2F0E9", "#F2F0E9"]

    header = tk.Frame(win, bg="#0A100D")
    header.pack(fill="x", padx=18, pady=(18, 8))
    status = tk.Label(header, text="Find the 10 hidden mines.", bg="#0A100D", fg="#F2F0E9", font=("Segoe UI", 12, "bold"))
    status.pack(side="left")
    counter = tk.Label(header, text="", bg="#0A100D", fg="#E0B05C", font=("Consolas", 12, "bold"))
    counter.pack(side="right")

    board: list[list[bool]] = []
    numbers: list[list[int]] = []
    revealed: list[list[bool]] = []
    flags: list[list[bool]] = []
    buttons: list[list[tk.Button]] = []
    started = {"value": False}
    ended = {"value": False}
    revealed_count = {"value": 0}

    instructions = tk.Label(win, text="Left click: reveal   ·   Right click: flag", bg="#0A100D", fg="#A1ADA3", font=("Segoe UI", 9))
    instructions.pack(pady=(0, 10))

    grid = tk.Frame(win, bg="#29392E", padx=3, pady=3)
    grid.pack(padx=16, pady=4)

    for row in range(size):
        button_row = []
        for col in range(size):
            button = tk.Button(
                grid, text="", width=4, height=2, font=("Segoe UI", 11, "bold"),
                bg="#17251D", fg="#F2F0E9", activebackground="#29392E",
                relief="flat", bd=0,
            )
            button.grid(row=row, column=col, padx=2, pady=2, sticky="nsew")
            button.bind("<Button-1>", lambda event, r=row, c=col: reveal(r, c))
            button.bind("<Button-3>", lambda event, r=row, c=col: toggle_flag(r, c))
            button_row.append(button)
        buttons.append(button_row)

    def neighbours(row: int, col: int):
        for dr in (-1, 0, 1):
            for dc in (-1, 0, 1):
                if dr == 0 and dc == 0:
                    continue
                rr, cc = row + dr, col + dc
                if 0 <= rr < size and 0 <= cc < size:
                    yield rr, cc

    def place_mines(safe_row: int, safe_col: int) -> None:
        candidates = [(r, c) for r in range(size) for c in range(size) if (r, c) != (safe_row, safe_col)]
        for row, col in random.sample(candidates, mine_count):
            board[row][col] = True
        for row in range(size):
            for col in range(size):
                numbers[row][col] = sum(1 for rr, cc in neighbours(row, col) if board[rr][cc])

    def update_counter() -> None:
        counter.config(text=f"⚑ {sum(sum(1 for x in row if x) for row in flags):02d} / {mine_count:02d}")

    def render() -> None:
        for row in range(size):
            for col in range(size):
                btn = buttons[row][col]
                if revealed[row][col]:
                    if board[row][col]:
                        btn.config(text="✹", bg="#C75F55", fg="#0A100D", state="disabled")
                    else:
                        n = numbers[row][col]
                        btn.config(
                            text=str(n) if n else "",
                            bg="#29392E",
                            fg=palette[min(n, len(palette) - 1)] if n else "#A1ADA3",
                            state="disabled",
                        )
                elif flags[row][col]:
                    btn.config(text="⚑", bg="#365C40", fg="#E0B05C")
                else:
                    btn.config(text="", bg="#17251D", fg="#F2F0E9", state="normal")
        update_counter()

    def finish(won: bool) -> None:
        ended["value"] = True
        for row in range(size):
            for col in range(size):
                if board[row][col]:
                    revealed[row][col] = True
        render()
        status.config(
            text="Board cleared. Nicely done." if won else "Mine hit. Take the next round.",
            fg="#A7C5A5" if won else "#D27064",
        )
        for row in range(size):
            for col in range(size):
                buttons[row][col].config(state="disabled")

    def reveal(row: int, col: int) -> None:
        if ended["value"] or flags[row][col] or revealed[row][col]:
            return
        if not started["value"]:
            started["value"] = True
            place_mines(row, col)
        if board[row][col]:
            revealed[row][col] = True
            finish(False)
            return
        stack = [(row, col)]
        while stack:
            rr, cc = stack.pop()
            if revealed[rr][cc] or flags[rr][cc] or board[rr][cc]:
                continue
            revealed[rr][cc] = True
            revealed_count["value"] += 1
            if numbers[rr][cc] == 0:
                stack.extend(neighbours(rr, cc))
        render()
        if revealed_count["value"] == size * size - mine_count:
            finish(True)

    def toggle_flag(row: int, col: int) -> None:
        if ended["value"] or revealed[row][col]:
            return
        flags[row][col] = not flags[row][col]
        render()

    def reset() -> None:
        board[:] = [[False] * size for _ in range(size)]
        numbers[:] = [[0] * size for _ in range(size)]
        revealed[:] = [[False] * size for _ in range(size)]
        flags[:] = [[False] * size for _ in range(size)]
        started["value"] = False
        ended["value"] = False
        revealed_count["value"] = 0
        status.config(text="Find the 10 hidden mines.", fg="#F2F0E9")
        render()

    footer = tk.Frame(win, bg="#0A100D")
    footer.pack(fill="x", padx=18, pady=16)
    tk.Button(
        footer, text="New board", command=reset, bg="#A7C5A5", fg="#0A100D",
        activebackground="#7FA982", relief="flat", font=("Segoe UI", 10, "bold"),
        padx=18, pady=8,
    ).pack(side="right")
    reset()


def _game_wordle(win: tk.Toplevel) -> None:
    """Six-guess five-letter word puzzle with proper duplicate-letter scoring."""
    win.title("Word Sprint")
    win.geometry("480x620")
    win.configure(bg="#0A100D")
    answers = [
        "focus", "learn", "build", "brain", "clear", "habit", "think",
        "write", "plant", "study", "light", "calmly", "shift", "dream",
        "solve", "quiet", "craft", "drive", "skill", "trust",
    ]
    answers = [word for word in answers if len(word) == 5]
    answer = random.choice(answers)
    guesses: list[str] = []
    finished = {"value": False}

    tk.Label(win, text="WORD SPRINT", bg="#0A100D", fg="#E0B05C", font=("Segoe UI", 9, "bold")).pack(pady=(18, 4))
    tk.Label(win, text="Six tries. Five letters.", bg="#0A100D", fg="#F2F0E9", font=("Segoe UI", 23, "bold")).pack()
    tk.Label(win, text="Green is correct · Gold is in the word · Grey is not in the word", bg="#0A100D", fg="#A1ADA3", font=("Segoe UI", 9)).pack(pady=(6, 16))

    board = tk.Frame(win, bg="#0A100D")
    board.pack(pady=4)
    rows: list[list[tk.Label]] = []
    for row in range(6):
        label_row = []
        for col in range(5):
            cell = tk.Label(
                board, text="", width=3, height=1, bg="#17251D", fg="#F2F0E9",
                font=("Segoe UI", 17, "bold"), relief="solid", bd=1,
                highlightthickness=1, highlightbackground="#29392E",
            )
            cell.grid(row=row, column=col, padx=4, pady=4, ipadx=2, ipady=9)
            label_row.append(cell)
        rows.append(label_row)

    message = tk.Label(win, text="Enter any five-letter word.", bg="#0A100D", fg="#A1ADA3", font=("Segoe UI", 10))
    message.pack(pady=(12, 8))
    entry = tk.Entry(
        win, width=12, justify="center", bg="#17251D", fg="#F2F0E9",
        insertbackground="#F2F0E9", relief="flat", font=("Consolas", 18, "bold"),
    )
    entry.pack(ipady=9)
    entry.focus_set()

    def score_guess(guess: str) -> list[str]:
        result = ["#34483A"] * 5
        remaining: dict[str, int] = {}
        for index, letter in enumerate(answer):
            if guess[index] == letter:
                result[index] = "#365C40"
            else:
                remaining[letter] = remaining.get(letter, 0) + 1
        for index, letter in enumerate(guess):
            if result[index] == "#365C40":
                continue
            if remaining.get(letter, 0) > 0:
                result[index] = "#B9813F"
                remaining[letter] -= 1
        return result

    def submit(_event=None) -> None:
        if finished["value"]:
            return
        guess = entry.get().strip().lower()
        if len(guess) != 5 or not guess.isalpha():
            message.config(text="Enter exactly five letters.", fg="#D27064")
            return
        row = len(guesses)
        guesses.append(guess)
        colors = score_guess(guess)
        for col, letter in enumerate(guess):
            rows[row][col].config(text=letter.upper(), bg=colors[col])
        entry.delete(0, "end")
        if guess == answer:
            finished["value"] = True
            message.config(text=f"Correct — solved in {len(guesses)} {'try' if len(guesses) == 1 else 'tries'}.", fg="#A7C5A5")
            entry.config(state="disabled")
        elif len(guesses) >= 6:
            finished["value"] = True
            message.config(text=f"Out of tries. The word was {answer.upper()}.", fg="#D27064")
            entry.config(state="disabled")
        else:
            message.config(text=f"{6 - len(guesses)} tries remaining.", fg="#A1ADA3")

    entry.bind("<Return>", submit)
    tk.Button(
        win, text="Submit word", command=submit, bg="#A7C5A5", fg="#0A100D",
        activebackground="#7FA982", relief="flat", font=("Segoe UI", 10, "bold"),
        padx=20, pady=8,
    ).pack(pady=12)
    tk.Button(
        win, text="Close puzzle", command=win.destroy, bg="#17251D", fg="#F2F0E9",
        activebackground="#29392E", relief="flat", font=("Segoe UI", 9),
        padx=16, pady=6,
    ).pack(pady=(0, 14))

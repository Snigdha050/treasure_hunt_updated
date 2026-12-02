import tkinter as tk
from tkinter import messagebox, simpledialog
import random
import math
import time

from game_backend import init_db, create_game, save_game_graph, finish_game, get_leaderboard
from game_logic import generate_graph, get_hint

# ----------------------------------------------------------------------
# THEME  (all colors live here so the whole game stays visually consistent)
# Pirate treasure-map theme: aged parchment, rope, wood, wax-seal red.
# ----------------------------------------------------------------------
BG_DEEP = "#dcc189"      # aged parchment (main background)
BG_PANEL = "#c9a86a"     # weathered map panel / top bar
BG_PANEL_2 = "#b8956a"   # darker parchment panel (dashboard rows)
STROKE = "#6b4423"       # dark wood-brown outline / ink lines
GOLD = "#8a5a1e"         # old ink gold-brown for headings
GOLD_DIM = "#a9772f"     # dimmer ink-gold for rules/dividers
TEXT = "#3a2414"         # dark sepia ink (main text)
TEXT_DIM = "#6b5233"     # faded sepia ink (secondary text)
GREEN = "#4c7a3d"        # jungle green (go / reachable)
GREEN_HI = "#6a9f56"
BLUE = "#3f6f8f"         # sea blue (info / leaderboard)
BLUE_HI = "#5b93b8"
RED = "#8c2e21"          # wax-seal red (danger / exit / trap)
RED_HI = "#b3402e"
SLATE = "#7a6242"        # driftwood brown (neutral buttons)
SLATE_HI = "#93794f"

F_TITLE = ("Georgia", 30, "bold")
F_H1 = ("Georgia", 17, "bold")
F_H2 = ("Georgia", 12, "bold")
F_BODY = ("Georgia", 11)
F_MONO = ("Consolas", 11)
F_BTN = ("Georgia", 11, "bold")


def round_rect(canvas, x1, y1, x2, y2, r=16, **kw):
    """Rounded rectangle helper for the canvas-drawn panels."""
    pts = [
        x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r,
        x2, y2 - r, x2, y2, x2 - r, y2, x1 + r, y2,
        x1, y2, x1, y2 - r, x1, y1 + r, x1, y1,
    ]
    return canvas.create_polygon(pts, smooth=True, **kw)


class GameButton(tk.Canvas):
    """A flat, rounded, hover-animated button drawn on a canvas."""

    def __init__(self, parent, text, command, color=GREEN, hover=GREEN_HI,
                 width=150, height=44, bg=BG_PANEL, fg="white", font=F_BTN):
        super().__init__(parent, width=width, height=height, bg=bg,
                         highlightthickness=0, cursor="hand2")
        self.command = command
        self.color = color
        self.hover = hover
        self.shadow = round_rect(self, 3, 5, width - 1, height - 1, 12,
                                 fill="#000000", outline="")
        self.body = round_rect(self, 2, 2, width - 2, height - 4, 12,
                               fill=color, outline="")
        self.label = self.create_text(width / 2, height / 2 - 1, text=text,
                                      fill=fg, font=font)
        for tag in ("<Button-1>",):
            self.bind(tag, self._click)
        self.bind("<Enter>", self._enter)
        self.bind("<Leave>", self._leave)

    def _enter(self, _=None):
        self.itemconfig(self.body, fill=self.hover)
        self.move(self.body, 0, -1)
        self.move(self.label, 0, -1)

    def _leave(self, _=None):
        self.itemconfig(self.body, fill=self.color)
        self.move(self.body, 0, 1)
        self.move(self.label, 0, 1)

    def _click(self, _=None):
        if self.command:
            self.command()

    def set_text(self, text):
        self.itemconfig(self.label, text=text)

    def set_color(self, color, hover):
        self.color, self.hover = color, hover
        self.itemconfig(self.body, fill=color)


class TreasureGame:

    def __init__(self, root):
        self.root = root
        self.root.title("Treasure Hunt — A Graph Adventure")
        self.root.geometry("1180x760")
        self.root.minsize(1180, 760)
        self.root.configure(bg=BG_DEEP)

        self.moves = 0
        self.start_time = 0
        self.move_history = []
        self.timer_running = False
        self.leaderboard_open = False   # leaderboard is CLOSED on first load
        self.lb_btn = None

        init_db()
        self.player_name = "Player"
        self.game_id = None

        self._build_layout()
        self.root.bind("<Tab>", self.show_rules)
        self.front_page()

    # ------------------------------------------------------------------
    # LAYOUT
    # ------------------------------------------------------------------
    def _build_layout(self):
        # top bar
        top = tk.Frame(self.root, bg=BG_PANEL, height=62)
        top.pack(fill="x")
        top.pack_propagate(False)
        tk.Label(top, text="🏴‍☠️  PIRATE'S TREASURE MAP", font=("Georgia", 18, "bold"),
                 fg=GOLD, bg=BG_PANEL).pack(side="left", padx=22)
        tk.Label(top, text="press  TAB  for the ship's log", font=F_BODY,
                 fg=TEXT_DIM, bg=BG_PANEL).pack(side="right", padx=22)
        tk.Frame(self.root, bg=GOLD_DIM, height=2).pack(fill="x")

        self.main = tk.Frame(self.root, bg=BG_DEEP)
        self.main.pack(fill="both", expand=True)

        self.left = tk.Frame(self.main, bg=BG_DEEP)
        self.left.pack(side="left", fill="both", expand=True, padx=(18, 10), pady=14)

        self.right = tk.Frame(self.main, bg=BG_PANEL, width=300)
        self.right.pack(side="right", fill="y", padx=(0, 0))
        self.right.pack_propagate(False)

        # status strip
        strip = tk.Frame(self.left, bg=BG_DEEP)
        strip.pack(fill="x")

        strip_left = tk.Frame(strip, bg=BG_DEEP)
        strip_left.pack(side="left", fill="x", expand=True)
        self.info = tk.Label(strip_left, text="", font=F_H1, fg=TEXT, bg=BG_DEEP)
        self.info.pack(anchor="w")
        self.hint = tk.Label(strip_left, text="", font=("Segoe UI", 13, "bold"),
                             fg=GOLD, bg=BG_DEEP)
        self.hint.pack(anchor="w", pady=(2, 8))

        # Exit Level button — lives outside self.bottom so update_ui()'s
        # per-move redraw doesn't wipe it. Shown only while a level is
        # actually in progress (see start_game / exit_level / _hide_exit_btn).
        self.exit_btn = GameButton(strip, "✕  EXIT LEVEL", self.exit_level,
                                   RED, RED_HI, width=150, height=38,
                                   bg=BG_DEEP, font=("Segoe UI", 10, "bold"))

        self.canvas = tk.Canvas(self.left, width=790, height=470, bg=BG_DEEP,
                                highlightthickness=0)
        self.canvas.pack()

        self.bottom = tk.Frame(self.left, bg=BG_DEEP)
        self.bottom.pack(fill="x", pady=12)

        self.dashboard()

    def _stage(self, title=None):
        """Clear the canvas and paint the framed parchment 'stage' backdrop."""
        self.canvas.delete("all")
        w, h = 790, 470
        # aged paper base with a darker inked border, like a map page
        self.canvas.create_rectangle(0, 0, w, h, fill="#e6cd94", outline="")
        round_rect(self.canvas, 4, 4, w - 4, h - 4, 18, fill="#e6cd94",
                   outline=STROKE, width=3)
        # subtle "burn ring" vignette, warm parchment tones instead of dark rings
        for i, c in enumerate(("#d8b976", "#cfae6a")):
            self.canvas.create_oval(-160 + i * 40, -160 + i * 40,
                                    w + 160 - i * 40, h + 160 - i * 40,
                                    outline=c, width=26)
        # scattered ink "age spots" for texture
        rng = random.Random(42)
        for _ in range(50):
            x, y = rng.randint(20, w - 20), rng.randint(20, h - 20)
            self.canvas.create_oval(x, y, x + 1, y + 1, fill="#a9884f", outline="")
        # a faint compass rose in the corner, purely decorative
        cx, cy, r = w - 55, h - 55, 26
        self.canvas.create_oval(cx - r, cy - r, cx + r, cy + r, outline=GOLD_DIM, width=1)
        for ang in range(0, 360, 45):
            rad = math.radians(ang)
            self.canvas.create_line(cx, cy, cx + r * math.cos(rad), cy + r * math.sin(rad),
                                    fill=GOLD_DIM, width=1)
        self.canvas.create_text(cx, cy - r - 12, text="N", fill=GOLD_DIM,
                                font=("Georgia", 9, "bold"))
        if title:
            self.canvas.create_text(w / 2 + 1, 47, text=title, fill=STROKE,
                                    font=("Georgia", 22, "bold"))
            self.canvas.create_text(w / 2, 46, text=title, fill=GOLD,
                                    font=("Georgia", 22, "bold"))

    def _clear_bottom(self):
        for w in self.bottom.winfo_children():
            w.destroy()

    def _hide_exit_btn(self):
        self.exit_btn.pack_forget()

    def _show_exit_btn(self):
        self.exit_btn.pack(side="right", anchor="n", pady=(2, 0))

    def exit_level(self):
        """Bail out of the current level and return to the home screen."""
        if self.timer_running:
            leave = messagebox.askyesno(
                "Exit Level",
                "Leave this level and return to the home screen?\n"
                "This run won't be saved to the leaderboard.")
            if not leave:
                return
        self.timer_running = False
        self._hide_exit_btn()
        self.front_page()

    # ------------------------------------------------------------------
    # FRONT PAGE
    # ------------------------------------------------------------------
    def front_page(self):
        self.timer_running = False
        self.leaderboard_open = False
        self._hide_exit_btn()
        self._clear_bottom()
        self._stage()
        self.reset_dashboard()

        self.info.config(text="Ahoy, adventurer.")
        self.hint.config(text="📜  Press TAB for the ship's log")

        self.canvas.create_text(395, 130, text="TREASURE MAP", fill=GOLD,
                                font=F_TITLE)
        self.canvas.create_line(255, 162, 535, 162, fill=GOLD_DIM, width=2)
        self.canvas.create_text(395, 192,
                                text="Chart a course across the isles and claim the gold\n"
                                     "before your lives run out.",
                                fill=TEXT_DIM, font=F_BODY, justify="center")
        self.canvas.create_text(395, 300, text="🗺️", font=("Segoe UI Emoji", 92))
        self.canvas.create_text(395, 400, text="uncharted isles  •  BFS hints  •  cursed traps  •  hidden scrolls",
                                fill=TEXT_DIM, font=("Georgia", 10))

        bar = tk.Frame(self.bottom, bg=BG_DEEP)
        bar.pack()
        GameButton(bar, "▶  START GAME", self.ask_name_and_continue,
                   GREEN, GREEN_HI, width=190, height=50, bg=BG_DEEP,
                   font=("Segoe UI", 13, "bold")).pack(side="left", padx=10)
        self.lb_btn = GameButton(bar, "🏆  LEADERBOARD", self.toggle_leaderboard,
                                 BLUE, BLUE_HI, width=190, height=50, bg=BG_DEEP,
                                 font=("Segoe UI", 13, "bold"))
        self.lb_btn.pack(side="left", padx=10)

    # ------------------------------------------------------------------
    # LEADERBOARD  (toggle: click opens, clicking again closes)
    # ------------------------------------------------------------------
    def toggle_leaderboard(self):
        if self.leaderboard_open:
            self.front_page()
        else:
            self.show_leaderboard()

    def show_leaderboard(self):
        self.timer_running = False
        self.leaderboard_open = True
        self._hide_exit_btn()
        self._clear_bottom()
        self._stage("LEADERBOARD")

        self.info.config(text="🏆  Captain's Hall of Fame")
        self.hint.config(text="Top 10 voyages recorded on this ship")

        rows = get_leaderboard(10)
        if not rows:
            self.canvas.create_text(395, 235,
                                    text="No runs recorded yet.\nStart a game and set the first record!",
                                    fill=TEXT_DIM, font=("Segoe UI", 14), justify="center")
        else:
            round_rect(self.canvas, 60, 82, 730, 112, 8, fill=BG_PANEL_2, outline="")
            head = f"{'#':<3}{'PLAYER':<14}{'LEVEL':<9}{'SCORE':<8}{'MOVES':<8}{'TIME':<8}{'RESULT':<8}"
            self.canvas.create_text(90, 97, text=head, fill=TEXT_DIM, anchor="w",
                                    font=("Consolas", 11, "bold"))
            y = 132
            for i, row in enumerate(rows, 1):
                name, difficulty, score, moves, time_taken, status, _ = row
                if i % 2 == 0:
                    round_rect(self.canvas, 60, y - 14, 730, y + 14, 8,
                               fill="#cbb07a", outline="")
                medal = {1: "🥇", 2: "🥈", 3: "🥉"}.get(i, f"{i}")
                line = (f"{medal:<3}{str(name)[:13]:<14}{difficulty:<9}"
                        f"{score if score is not None else '-':<8}"
                        f"{moves if moves is not None else '-':<8}"
                        f"{(str(time_taken) + 's') if time_taken is not None else '-':<8}"
                        f"{status.upper():<8}")
                self.canvas.create_text(90, y, text=line, anchor="w",
                                        fill=GREEN_HI if status == "won" else RED_HI,
                                        font=F_MONO)
                y += 30

        bar = tk.Frame(self.bottom, bg=BG_DEEP)
        bar.pack()
        GameButton(bar, "✕  CLOSE LEADERBOARD", self.toggle_leaderboard,
                   SLATE, SLATE_HI, width=230, height=46, bg=BG_DEEP).pack()

    def ask_name_and_continue(self):
        name = simpledialog.askstring("Player Name", "Enter your name:", parent=self.root)
        self.player_name = name.strip() if name and name.strip() else "Player"
        self.show_menu()

    # ------------------------------------------------------------------
    # DASHBOARD
    # ------------------------------------------------------------------
    def dashboard(self):
        tk.Frame(self.right, bg=STROKE, width=2).place(x=0, y=0, relheight=1)
        tk.Label(self.right, text="DASHBOARD", font=("Segoe UI", 13, "bold"),
                 fg=GOLD, bg=BG_PANEL).pack(pady=(20, 4))
        tk.Label(self.right, text="live run statistics", font=("Segoe UI", 9),
                 fg=TEXT_DIM, bg=BG_PANEL).pack()
        tk.Frame(self.right, bg=STROKE, height=1).pack(fill="x", padx=20, pady=14)

        self.lbl_player = self.make_stat("PLAYER", "—")
        self.lbl_level = self.make_stat("LEVEL", "—")
        self.lbl_score = self.make_stat("SCORE", "—")
        self.lbl_lives = self.make_stat("LIVES", "—")
        self.lbl_moves = self.make_stat("MOVES", "—")
        self.lbl_time = self.make_stat("TIME", "0s")

        tk.Frame(self.right, bg=STROKE, height=1).pack(fill="x", padx=20, pady=12)
        self.lbl_visited = self.make_block("VISITED NODES")
        self.lbl_path = self.make_block("PATH TAKEN")

    def reset_dashboard(self):
        self.player_name = "Player"
        self.lbl_player.config(text="—")
        self.lbl_level.config(text="—")
        self.lbl_score.config(text="—")
        self.lbl_lives.config(text="—")
        self.lbl_moves.config(text="—")
        self.lbl_time.config(text="0s")
        self.lbl_visited.config(text="—")
        self.lbl_path.config(text="—")

    def make_stat(self, name, value):
        row = tk.Frame(self.right, bg=BG_PANEL_2)
        row.pack(fill="x", padx=18, pady=4)
        tk.Label(row, text=name, font=("Segoe UI", 9, "bold"), fg=TEXT_DIM,
                 bg=BG_PANEL_2).pack(side="left", padx=12, pady=8)
        val = tk.Label(row, text=value, font=("Segoe UI", 12, "bold"), fg=TEXT,
                       bg=BG_PANEL_2)
        val.pack(side="right", padx=12)
        return val

    def make_block(self, name):
        tk.Label(self.right, text=name, font=("Segoe UI", 9, "bold"),
                 fg=TEXT_DIM, bg=BG_PANEL).pack(anchor="w", padx=20, pady=(8, 2))
        lbl = tk.Label(self.right, text="—", font=F_BODY, fg=TEXT, bg=BG_PANEL,
                       anchor="w", justify="left", wraplength=250)
        lbl.pack(fill="x", padx=20)
        return lbl

    # ------------------------------------------------------------------
    # RULES
    # ------------------------------------------------------------------
    def show_rules(self, event=None):
        rules = (
            "SHIP'S LOG\n\n"
            "The map is a graph of isles. Sail between connected isles and read\n"
            "the hint after every move — it tells you how close the treasure is.\n\n"
            "HINTS\n"
            "  🔥 hot / very close  =  almost there\n"
            "  ❄️ cold / far        =  wrong direction\n\n"
            "ISLE COLORS\n"
            "  green (glowing) = you are here\n"
            "  light green     = you can sail here\n"
            "  tan             = already explored\n"
            "  pale gold       = uncharted\n\n"
            "EVENTS\n"
            "  ☠️ Cursed isle : -1 life, -20 score\n"
            "  📜 Hidden scroll : +1 life or +20 score\n"
            "  Each move costs 5 score\n\n"
            "GOAL\n"
            "  Find the treasure 💰 before your lives hit zero."
        )
        messagebox.showinfo("Ship's Log", rules)

    # ------------------------------------------------------------------
    # MENU
    # ------------------------------------------------------------------
    def show_menu(self):
        self.timer_running = False
        self.leaderboard_open = False
        self._hide_exit_btn()
        self._clear_bottom()
        self._stage("CHOOSE YOUR VOYAGE")

        self.info.config(text=f"Ready to set sail, {self.player_name}?")
        self.hint.config(text="Bigger maps mean fewer lives and vaguer hints")

        cards = [
            ("EASY", "5 isles  •  5 lives  •  clear hints", GREEN, "easy", 155),
            ("MEDIUM", "10 isles  •  3 lives  •  vague hints", BLUE, "medium", 265),
            ("HARD", "15 isles  •  2 lives  •  cryptic hints", RED, "hard", 375),
        ]
        for label, desc, color, key, y in cards:
            round_rect(self.canvas, 130, y - 34, 660, y + 34, 14,
                       fill=BG_PANEL_2, outline=STROKE, width=1)
            self.canvas.create_oval(158, y - 9, 176, y + 9, fill=color, outline="")
            self.canvas.create_text(196, y - 10, text=label, anchor="w", fill=TEXT,
                                    font=("Segoe UI", 14, "bold"))
            self.canvas.create_text(196, y + 13, text=desc, anchor="w",
                                    fill=TEXT_DIM, font=("Segoe UI", 10))

        bar = tk.Frame(self.bottom, bg=BG_DEEP)
        bar.pack()
        for label, color, hover, key in (("EASY", GREEN, GREEN_HI, "easy"),
                                        ("MEDIUM", BLUE, BLUE_HI, "medium"),
                                        ("HARD", RED, RED_HI, "hard")):
            GameButton(bar, label, lambda k=key: self.start_game(k), color, hover,
                       width=140, bg=BG_DEEP).pack(side="left", padx=8)
        GameButton(bar, "← Back", self.front_page, SLATE, SLATE_HI,
                   width=110, bg=BG_DEEP).pack(side="left", padx=8)

    # ------------------------------------------------------------------
    # GAME
    # ------------------------------------------------------------------
    def start_game(self, difficulty):
        self.difficulty = difficulty
        self.leaderboard_open = False
        n = {"easy": 5, "medium": 10, "hard": 15}[difficulty]

        self.graph = generate_graph(n)
        self.current = list(self.graph.keys())[0]

        nodes = list(self.graph.keys())[1:]
        self.treasure = random.choice(nodes)

        remain = [x for x in nodes if x != self.treasure]
        self.traps = random.sample(remain, min(2, len(remain)))

        remain = [x for x in remain if x not in self.traps]
        self.notes = random.sample(remain, min(3, len(remain)))

        self.visited = {self.current}
        self.move_history = [self.current]

        self.lives = {"easy": 5, "medium": 3, "hard": 2}[difficulty]
        self.score = 100
        self.moves = 0

        self.start_time = time.time()
        self.timer_running = True

        self.game_id = create_game(self.player_name, difficulty)
        save_game_graph(self.game_id, self.graph, treasure=self.treasure,
                        traps=self.traps, notes=self.notes, start=self.current)

        self.pos = {}
        cx, cy, r = 395, 245, 180
        for i, node in enumerate(self.graph):
            ang = 2 * math.pi * i / len(self.graph) - math.pi / 2
            self.pos[node] = (cx + r * math.cos(ang), cy + r * math.sin(ang))

        self.lbl_player.config(text=self.player_name[:12])
        self._show_exit_btn()
        self.update_ui()
        self.update_timer()

    def update_timer(self):
        if self.timer_running:
            elapsed = int(time.time() - self.start_time)
            self.lbl_time.config(text=f"{elapsed}s")
            self.root.after(1000, self.update_timer)

    def draw_graph(self):
        self._stage()
        reachable = self.graph[self.current]

        for n in self.graph:
            for nei in self.graph[n]:
                x1, y1 = self.pos[n]
                x2, y2 = self.pos[nei]
                active = n == self.current or nei == self.current
                self.canvas.create_line(x1, y1, x2, y2,
                                        fill=GOLD if active else STROKE,
                                        width=3 if active else 2,
                                        dash=(1,) if active else (4, 3))

        for n in self.graph:
            x, y = self.pos[n]
            if n == self.current:
                fill, ring = GREEN, GREEN_HI
            elif n in reachable:
                fill, ring = "#8a9f5a", GREEN_HI
            elif n in self.visited:
                fill, ring = "#8a7048", BLUE_HI
            else:
                fill, ring = "#d3b878", STROKE

            if n == self.current:
                for pad, col in ((14, "#c9a86a"), (8, "#b8956a")):
                    self.canvas.create_oval(x - 20 - pad, y - 20 - pad,
                                            x + 20 + pad, y + 20 + pad,
                                            outline=col, width=2)
            self.canvas.create_oval(x - 20, y - 20, x + 20, y + 20,
                                    fill=fill, outline=ring, width=2)

            # pirate-map iconography: only reveal a node's true role once
            # the player has actually discovered it, to preserve mystery
            if n == self.current and n == self.treasure:
                icon = "💰"
            elif n == self.current and n in self.traps:
                icon = "☠️"
            elif n in self.visited and n in self.notes:
                icon = "📜"
            else:
                icon = None

            if icon:
                self.canvas.create_text(x, y - 26, text=icon, font=("Segoe UI Emoji", 14))
            self.canvas.create_text(x, y, text=n, fill="white",
                                    font=("Georgia", 11, "bold"))

        # legend
        legend = [("you are here", GREEN), ("can move", GREEN_HI),
                  ("explored", BLUE_HI), ("uncharted", "#d3b878")]
        lx = 40
        for text, col in legend:
            self.canvas.create_oval(lx, 436, lx + 12, 448, fill=col, outline="")
            self.canvas.create_text(lx + 20, 442, text=text, anchor="w",
                                    fill=TEXT_DIM, font=("Georgia", 9))
            lx += 100 + len(text) * 2

    def update_ui(self):
        hearts = "❤" * max(self.lives, 0)
        self.info.config(text=f"📍 Isle {self.current}      {hearts}      ⭐ {self.score}")
        self.hint.config(text=get_hint(self.graph, self.current,
                                       self.treasure, self.difficulty))
        self.draw_graph()

        self.lbl_level.config(text=self.difficulty.upper())
        self.lbl_score.config(text=str(self.score))
        self.lbl_lives.config(text=str(self.lives))
        self.lbl_moves.config(text=str(self.moves))
        self.lbl_visited.config(
            text=f"{len(self.visited)} of {len(self.graph)}  —  " + ", ".join(sorted(self.visited)))
        self.lbl_path.config(text=" → ".join(self.move_history))

        self._clear_bottom()
        wrap = tk.Frame(self.bottom, bg=BG_DEEP)
        wrap.pack()
        tk.Label(wrap, text="SAIL TO", font=("Georgia", 9, "bold"),
                 fg=TEXT_DIM, bg=BG_DEEP).pack(anchor="w", padx=4)
        row = tk.Frame(wrap, bg=BG_DEEP)
        row.pack()
        for node in self.graph[self.current]:
            GameButton(row, node, lambda x=node: self.move(x), SLATE, GREEN,
                       width=64, height=42, bg=BG_DEEP).pack(side="left", padx=5)

    def move(self, node):
        self.current = node
        self.visited.add(node)
        self.move_history.append(node)
        self.moves += 1
        self.score -= 5

        if node in self.traps:
            self.lives -= 1
            self.score -= 20
            messagebox.showwarning(
                "Cursed Isle!",
                "☠️  You've stumbled onto a cursed isle!\n\n-1 life\n-20 score\n\nSail more carefully, matey.")

        if node in self.notes:
            self.notes.remove(node)
            if random.choice(["life", "score"]) == "life":
                self.lives += 1
                messagebox.showinfo("Hidden Scroll", "📜  You found a hidden scroll!\n\n+1 life gained.")
            else:
                self.score += 20
                messagebox.showinfo("Hidden Scroll", "📜  You found a hidden scroll!\n\n+20 score gained.")

        if node == self.treasure:
            self.win()
            return
        if self.lives <= 0:
            self.game_over()
            return
        self.update_ui()

    # ------------------------------------------------------------------
    # END STATES
    # ------------------------------------------------------------------
    def win(self):
        self.timer_running = False
        self._hide_exit_btn()
        elapsed = int(time.time() - self.start_time)
        finish_game(self.game_id, self.score, self.moves, elapsed, "won")

        self.info.config(text="🎉  TREASURE CLAIMED")
        self.hint.config(text="X marks the spot — well sailed!")
        self._stage()
        self.canvas.create_text(395, 150, text="VICTORY", fill=GOLD,
                                font=("Georgia", 34, "bold"))
        self.canvas.create_text(395, 235, text="🏴‍☠️💰", font=("Segoe UI Emoji", 64))
        self.canvas.create_text(395, 330,
                                text=f"{self.player_name}  •  {self.difficulty.upper()}\n"
                                     f"score {self.score}   •   {self.moves} moves   •   {elapsed}s",
                                fill=TEXT, font=("Georgia", 13, "bold"), justify="center")
        self.end_buttons(True)

    def game_over(self):
        self.timer_running = False
        self._hide_exit_btn()
        elapsed = int(time.time() - self.start_time)
        finish_game(self.game_id, self.score, self.moves, elapsed, "lost")

        self.info.config(text="💀  MAROONED")
        self.hint.config(text="The treasure stays buried…")
        self._stage()
        self.canvas.create_text(395, 150, text="GAME OVER", fill=RED_HI,
                                font=("Georgia", 34, "bold"))
        self.canvas.create_text(395, 235, text="💀", font=("Segoe UI Emoji", 84))
        self.canvas.create_text(395, 330,
                                text=f"The treasure was buried at isle {self.treasure}\n"
                                     f"score {self.score}   •   {self.moves} moves   •   {elapsed}s",
                                fill=TEXT, font=("Georgia", 13, "bold"), justify="center")
        self.end_buttons(False)

    def end_buttons(self, win):
        self._clear_bottom()
        self.leaderboard_open = False
        bar = tk.Frame(self.bottom, bg=BG_DEEP)
        bar.pack()
        if win and self.difficulty != "hard":
            GameButton(bar, "Next Level ▶", self.next_level, GREEN, GREEN_HI,
                       width=140, bg=BG_DEEP).pack(side="left", padx=6)
        GameButton(bar, "🏆 Leaderboard", self.toggle_leaderboard, BLUE, BLUE_HI,
                   width=150, bg=BG_DEEP).pack(side="left", padx=6)
        GameButton(bar, "↻ Play Again", self.show_menu, SLATE, SLATE_HI,
                   width=140, bg=BG_DEEP).pack(side="left", padx=6)
        GameButton(bar, "✕ Exit", self.root.destroy, RED, RED_HI,
                   width=110, bg=BG_DEEP).pack(side="left", padx=6)

    def next_level(self):
        order = ["easy", "medium", "hard"]
        i = order.index(self.difficulty)
        if i < 2:
            self.start_game(order[i + 1])
        else:
            self.show_menu()


if __name__ == "__main__":
    root = tk.Tk()
    app = TreasureGame(root)
    root.mainloop()

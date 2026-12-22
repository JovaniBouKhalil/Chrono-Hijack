"""Chrono Hijack: playable, dependency-free Tkinter prototype.

Run: python chrono_hijack.py
"""

from __future__ import annotations

import queue
import random
import threading
import tkinter as tk
from tkinter import ttk
from pathlib import Path

from chrono_core import (
    Action,
    BOARD_SIZE,
    GameState,
    MAX_DECISIONS,
    apply_action,
    choose_ai_action,
    destination,
    legal_actions,
    new_game,
    result,
    SearchStats,
)
from tutorial import open_tutorial


BG = "#171522"
PANEL = "#29283b"
PANEL_DARK = "#201f30"
SUBTLE = "#a6a3b7"
TEXT = "#f4f2ff"
BLUE = "#49d5ff"
RED = "#ef5261"
GOLD = "#f4c34d"
GREEN = "#7ee0a3"
FONT = "Consolas"
CELL = 96
BOARD_X = 33
BOARD_Y = 68
CELL_CENTER = CELL // 2

ACTION_LABELS = {
    None: "Nothing queued",
    "UP": "Move up",
    "DOWN": "Move down",
    "LEFT": "Move left",
    "RIGHT": "Move right",
    "WAIT": "Wait in place",
}


def label(parent: tk.Widget, text: str, size: int = 12, color: str = TEXT, **kwargs) -> tk.Label:
    return tk.Label(
        parent,
        text=text,
        font=(FONT, size),
        fg=color,
        bg=kwargs.pop("bg", PANEL),
        **kwargs,
    )


class ChronoApp:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.state: GameState = new_game(randomize=True, human_at_bottom=True)
        self.ai_busy = False
        self.ai_generation = 0
        self.ai_results: queue.Queue[tuple[int, GameState, Action | None, SearchStats | None, Exception | None]] = queue.Queue()
        self.shield_armed = False
        self.ai_stats = "AI search: waiting for first move"
        self.special_flash: tuple[tuple[int, int], str, str] | None = None
        self.flash_generation = 0
        self.special_notice: str | None = None
        self.special_from_ai = False
        self.hovered_cell: tuple[int, int] | None = None
        self.player_selected = False
        self.asset_root = (
            Path(__file__).parent / "assets" / "scifi_pack" /
            "Generic_SciFi_Sprite_Pack"
        )
        self.images: dict[str, tk.PhotoImage] = {}
        asset_files = {
            "floor_metal": ("tiles/1x/floor_metal.png", 6),
            "floor_seam": ("tiles/1x/floor_metal_seam.png", 6),
            "crystal": ("items/4x/crystal_blue.png", 1),
            "human": ("characters/captain/4x/captain_idle_down_0.png", 1),
            "ai": ("monsters/1x/security_drone_0.png", 6),
            "shield": ("effects/4x/energy_shield_0.png", 1),
            "select": ("tiles/4x/teleport_pad_0.png", 1),
            "wait_icon": ("items/1x/holo_disk.png", 1),
            "steal_icon": ("items/1x/scanner.png", 1),
            "rewind_icon": ("items/1x/data_chip.png", 1),
            "shield_icon": ("items/1x/shield_generator.png", 1),
        }
        for name, (relative_path, zoom) in asset_files.items():
            try:
                image = tk.PhotoImage(file=str(self.asset_root / relative_path))
                self.images[name] = image.zoom(zoom, zoom) if zoom > 1 else image
            except tk.TclError:
                pass
        # Generated once per application launch and deliberately preserved by
        # Restart, so each run has its own stable station floor.
        self.board_layout = tuple(
            random.choices(
                ("floor_metal", "floor_seam"), weights=(70, 30),
                k=BOARD_SIZE * BOARD_SIZE,
            )
        )

        root.title("Chrono Hijack — AI Strategy Prototype")
        root.geometry("1010x745")
        root.minsize(1000, 700)
        root.configure(bg=BG)
        style = ttk.Style(root)
        style.theme_use("clam")
        style.configure("TSeparator", background="#46445a")
        style.configure(
            "TCombobox", fieldbackground=PANEL_DARK, background="#4a4860",
            foreground=TEXT, arrowcolor=BLUE, bordercolor="#646078",
            lightcolor="#646078", darkcolor="#646078", font=(FONT, 10),
        )
        style.map("TCombobox", fieldbackground=[("readonly", PANEL_DARK)],
                  foreground=[("readonly", TEXT)])

        heading = tk.Frame(root, bg=BG)
        heading.pack(fill="x", padx=25, pady=(16, 8))
        label(heading, "CHRONO  /  HIJACK", 23, TEXT, bg=BG, anchor="w").pack(side="left")
        label(heading, "PLAN  •  STEAL  •  OUTSMART", 10, GOLD, bg=BG).pack(side="right", pady=8)

        content = tk.Frame(root, bg=BG)
        content.pack(fill="both", expand=True, padx=23, pady=(0, 12))

        board_panel = tk.Frame(content, bg=PANEL, highlightbackground="#5a586c", highlightthickness=2)
        board_panel.pack(side="left", fill="y", padx=(0, 16))
        self.canvas = tk.Canvas(
            board_panel,
            width=547,
            height=560,
            bg=PANEL,
            highlightthickness=0,
        )
        self.canvas.pack()
        self.canvas.bind("<Button-1>", self.on_board_click)
        self.canvas.bind("<Motion>", self.on_board_hover)
        self.canvas.bind("<Leave>", self.on_board_leave)

        sidebar = tk.Frame(content, bg=PANEL, width=376, highlightbackground="#5a586c", highlightthickness=2)
        sidebar.pack(side="left", fill="both", expand=True)
        sidebar.pack_propagate(False)

        label(sidebar, "MATCH STATUS", 11, GOLD, anchor="w").pack(fill="x", padx=20, pady=(13, 6))
        self.score_text = tk.StringVar()
        label(sidebar, "", 10, TEXT, anchor="w", justify="left", textvariable=self.score_text).pack(
            fill="x", padx=20
        )

        self.turn_text = tk.StringVar()
        label(sidebar, "", 11, SUBTLE, anchor="w", textvariable=self.turn_text).pack(
            fill="x", padx=20, pady=(5, 15)
        )

        ttk.Separator(sidebar).pack(fill="x", padx=20)
        label(sidebar, "FUTURE ACTIONS", 11, GOLD, anchor="w").pack(fill="x", padx=20, pady=(14, 5))
        self.future_text = tk.StringVar()
        label(sidebar, "", 12, TEXT, anchor="w", justify="left", textvariable=self.future_text).pack(
            fill="x", padx=20, pady=(0, 10)
        )
        ttk.Separator(sidebar).pack(fill="x", padx=20)
        difficulty_row = tk.Frame(sidebar, bg=PANEL)
        difficulty_row.pack(fill="x", padx=20, pady=(13, 6))
        label(difficulty_row, "AI DIFFICULTY", 11, GOLD).pack(side="left")
        self.difficulty = tk.StringVar(value="Medium")
        self.difficulty_box = ttk.Combobox(
            difficulty_row,
            textvariable=self.difficulty,
            values=("Easy", "Medium", "Hard"),
            width=11,
            state="readonly",
            font=(FONT, 10),
        )
        self.difficulty_box.pack(side="right")

        self.buttons: dict[str, tk.Button] = {}
        ability_row = tk.Frame(sidebar, bg=PANEL)
        ability_row.pack(fill="x", padx=23, pady=(12, 10))
        for action, text, color in (
            ("WAIT", "WAIT", "#35435f"),
            ("STEAL", "TIME STEAL", "#7347a4"),
            ("REWIND", "REWIND", "#9c4b78"),
            ("SHIELD", "SHIELD", "#89723b"),
        ):
            button = tk.Button(
                ability_row,
                text=text,
                font=(FONT, 8, "bold"),
                bg=color,
                fg=TEXT,
                relief="ridge",
                bd=2,
                padx=5,
                pady=9,
                activebackground="#68657a",
                image=self.images.get(f"{action.lower()}_icon"),
                compound="left",
                command=lambda a=action: self.human_action(a),
                cursor="hand2",
            )
            button.pack(side="left", fill="x", expand=True, padx=3)
            self.buttons[action] = button

        self.status = tk.StringVar()
        self.status_label = label(
            sidebar, "", 10, GREEN, anchor="w", justify="left",
            wraplength=330, textvariable=self.status,
        )
        self.status_label.configure(font=(FONT, 10, "bold"))
        self.status_label.pack(
            fill="x", padx=20, pady=(0, 6)
        )
        self.ai_info = tk.StringVar()
        label(sidebar, "", 9, SUBTLE, anchor="w", textvariable=self.ai_info).pack(
            fill="x", padx=20, pady=(0, 8)
        )

        ttk.Separator(sidebar).pack(fill="x", padx=20)
        label(sidebar, "GAME LOG", 11, GOLD, anchor="w").pack(fill="x", padx=20, pady=(10, 5))
        self.log_box = tk.Text(
            sidebar,
            height=4,
            bg=PANEL_DARK,
            fg=SUBTLE,
            font=("Consolas", 9),
            relief="flat",
            wrap="word",
            padx=10,
            pady=7,
            state="disabled",
        )
        self.log_box.pack(fill="both", expand=True, padx=20, pady=(0, 10))

        footer = tk.Frame(root, bg=BG)
        footer.pack(fill="x", padx=26, pady=(0, 13))
        tk.Button(
            footer,
            text="↻  NEW GAME",
            font=(FONT, 10, "bold"),
            bg="#3c5263",
            fg=TEXT,
            relief="ridge",
            bd=2,
            padx=20,
            pady=8,
            command=self.restart,
            cursor="hand2",
        ).pack(side="left")
        tk.Button(
            footer,
            text="?  GUIDED TUTORIAL",
            font=(FONT, 10, "bold"),
            bg="#514c68", fg=TEXT, relief="ridge", bd=2,
            padx=17, pady=8, command=lambda: open_tutorial(self.root),
            cursor="hand2",
        ).pack(side="left", padx=(11, 0))
        label(
            footer,
            "Click captain: move  •  S: steal  •  W: rewind  •  H: shield",
            9,
            SUBTLE,
            bg=BG,
        ).pack(side="right")

        root.bind("s", lambda event: self.human_action("STEAL"))
        root.bind("w", lambda event: self.human_action("REWIND"))
        root.bind("h", lambda event: self.human_action("SHIELD"))
        root.bind("r", lambda event: self.restart())

        self.write_log("Random crystal map generated. Blue programs first.")
        self.refresh()

    def write_log(self, message: str) -> None:
        self.log_box.configure(state="normal")
        self.log_box.insert("1.0", "• " + message + "\n")
        self.log_box.configure(state="disabled")

    def board_cell_at(self, x: int, y: int) -> tuple[int, int] | None:
        """Translate a canvas point into a board coordinate."""
        col = (x - BOARD_X) // CELL
        row = (y - BOARD_Y) // CELL
        if 0 <= row < BOARD_SIZE and 0 <= col < BOARD_SIZE:
            return int(row), int(col)
        return None

    def clickable_moves(self) -> dict[tuple[int, int], Action]:
        """Map adjacent destination cells to currently legal human moves."""
        if (
            not self.player_selected
            or self.ai_busy
            or self.state.current != 0
            or result(self.state) is not None
        ):
            return {}
        moves: dict[tuple[int, int], Action] = {}
        for action in ("UP", "DOWN", "LEFT", "RIGHT"):
            chosen: Action = f"SHIELD_{action}" if self.shield_armed else action  # type: ignore[assignment]
            if chosen in legal_actions(self.state):
                moves[destination(self.state.positions[0], action)] = chosen
        return moves

    def on_board_click(self, event: tk.Event) -> None:
        cell = self.board_cell_at(event.x, event.y)
        can_select = (
            not self.ai_busy
            and self.state.current == 0
            and result(self.state) is None
        )
        if can_select and cell == self.state.positions[0]:
            self.player_selected = not self.player_selected
            self.hovered_cell = None
            self.draw_board()
            return
        action = self.clickable_moves().get(cell)
        if action is not None:
            self.human_action(action)
        elif self.player_selected:
            self.player_selected = False
            self.hovered_cell = None
            self.draw_board()

    def on_board_hover(self, event: tk.Event) -> None:
        cell = self.board_cell_at(event.x, event.y)
        hovered = cell if cell in self.clickable_moves() else None
        on_player = (
            cell == self.state.positions[0]
            and not self.ai_busy
            and self.state.current == 0
            and result(self.state) is None
        )
        self.canvas.configure(cursor="hand2" if hovered or on_player else "")
        if hovered != self.hovered_cell:
            self.hovered_cell = hovered
            self.draw_board()

    def on_board_leave(self, _event: tk.Event) -> None:
        if self.hovered_cell is not None:
            self.hovered_cell = None
            self.canvas.configure(cursor="")
            self.draw_board()

    def restart(self) -> None:
        self.state = new_game(randomize=True, human_at_bottom=True)
        self.ai_busy = False
        self.ai_generation += 1
        self.shield_armed = False
        self.ai_stats = "AI search: waiting for first move"
        self.special_flash = None
        self.flash_generation += 1
        self.special_notice = None
        self.special_from_ai = False
        self.hovered_cell = None
        self.player_selected = False
        self.log_box.configure(state="normal")
        self.log_box.delete("1.0", "end")
        self.log_box.configure(state="disabled")
        self.write_log("Fresh crystal map! Blue programs first.")
        self.refresh()

    def describe_transition(self, before: GameState, action: Action, after: GameState) -> None:
        actor = "Blue" if before.current == 0 else "Red AI"
        incoming = 1 - before.current
        incoming_name = "Blue" if incoming == 0 else "Red AI"
        if action == "STEAL":
            stolen = before.pending[incoming]
            self.write_log(f"{actor} STOLE {stolen}; {incoming_name} must wait!")
            self.special_notice = (
                f"AI USED TIME STEAL! Your {stolen} was canceled; AI copied it."
                if before.current == 1 else
                f"YOU USED TIME STEAL! AI's {stolen} was canceled."
            )
            self.special_flash = (before.positions[incoming], "TIME STEAL!", "#c6a0ff")
            self.special_from_ai = before.current == 1
            self.flash_generation += 1
            generation = self.flash_generation
            self.root.after(1100, lambda: self.clear_special_flash(generation))
        elif action == "REWIND":
            prior_move = before.last_moves[incoming]
            assert prior_move is not None
            self.write_log(f"{actor} REWOUND {incoming_name}'s latest move!")
            if prior_move.collected_crystal:
                self.write_log(f"{incoming_name} lost a crystal. It returned to the map!")
            detail = " A crystal was restored!" if prior_move.collected_crystal else ""
            self.special_notice = (
                "AI USED REWIND! Your last movement was undone." + detail
                if before.current == 1 else
                "YOU USED REWIND! AI's last movement was undone." + detail
            )
            self.special_flash = (before.positions[incoming], "REWIND!", "#efa0e8")
            self.special_from_ai = before.current == 1
            self.flash_generation += 1
            generation = self.flash_generation
            self.root.after(1100, lambda: self.clear_special_flash(generation))
        elif action.startswith("SHIELD_"):
            direction = action.removeprefix("SHIELD_")
            self.write_log(f"{actor} SHIELDED {direction}; Time Steal cannot cancel it!")
            self.special_notice = (
                f"AI ACTIVATED TIME SHIELD! Its {direction} is protected from theft."
                if before.current == 1 else
                f"YOU ACTIVATED TIME SHIELD! Your {direction} cannot be stolen."
            )
            self.special_flash = (before.positions[before.current], "SHIELDED!", GOLD)
            self.special_from_ai = before.current == 1
            self.flash_generation += 1
            generation = self.flash_generation
            self.root.after(1100, lambda: self.clear_special_flash(generation))
        else:
            self.write_log(f"{actor} scheduled {action}.")

        old = before.positions[incoming]
        new = after.positions[incoming]
        due = "WAIT" if action in ("STEAL", "REWIND") else before.pending[incoming]
        if due in ("UP", "DOWN", "LEFT", "RIGHT"):
            if new == old:
                self.write_log(f"{incoming_name}'s {due} was blocked.")
            else:
                self.write_log(f"{incoming_name} executed {due}.")
        if after.scores[incoming] > before.scores[incoming]:
            self.write_log(f"{incoming_name} collected a Time Crystal!")

    def human_action(self, action: Action) -> None:
        if self.ai_busy or result(self.state) is not None or self.state.current != 0:
            return
        if action == "SHIELD":
            shield_moves = tuple(a for a in legal_actions(self.state) if a.startswith("SHIELD_"))
            if not shield_moves:
                self.status.set("You have no Time Shield charge or legal shielded moves.")
                return
            self.shield_armed = not self.shield_armed
            self.player_selected = False
            self.refresh()
            return
        if self.shield_armed and action in ("UP", "DOWN", "LEFT", "RIGHT"):
            action = f"SHIELD_{action}"  # type: ignore[assignment]
        if action not in legal_actions(self.state):
            self.status.set("That action isn't currently available.")
            return
        self.shield_armed = False
        self.player_selected = False
        self.hovered_cell = None
        # A special-action notification remains visible until the human acts.
        self.special_notice = None
        old = self.state
        self.state = apply_action(old, action)
        self.describe_transition(old, action, self.state)
        self.refresh()
        if result(self.state) is None and self.state.current == 1:
            self.ai_busy = True
            self.refresh()
            self.root.after(260, self.ai_turn)

    def ai_turn(self) -> None:
        if result(self.state) is not None or self.state.current != 1:
            self.ai_busy = False
            self.refresh()
            return
        level = self.difficulty.get()
        self.status.set(f"{level} AI is evaluating future actions… please wait.")
        self.ai_generation += 1
        generation = self.ai_generation
        snapshot = self.state
        threading.Thread(
            target=self.compute_ai,
            args=(snapshot, level, generation),
            daemon=True,
        ).start()
        self.root.after(60, self.poll_ai_result)

    def compute_ai(self, snapshot: GameState, level: str, generation: int) -> None:
        try:
            move, stats = choose_ai_action(snapshot, level=level, ai_player=1)
            self.ai_results.put((generation, snapshot, move, stats, None))
        except Exception as exc:
            self.ai_results.put((generation, snapshot, None, None, exc))

    def poll_ai_result(self) -> None:
        if not self.ai_busy:
            return
        try:
            while True:
                generation, snapshot, move, stats, error = self.ai_results.get_nowait()
                if generation != self.ai_generation or snapshot != self.state:
                    continue
                if error is not None or move is None or stats is None:
                    self.write_log(f"AI search error: {error}. Playing a legal fallback move.")
                    move = legal_actions(self.state)[0]
                    stats = SearchStats(0, 0, 0, 0.0)
                self.complete_ai_turn(move, stats)
                return
        except queue.Empty:
            self.root.after(60, self.poll_ai_result)

    def complete_ai_turn(self, move: Action, stats: SearchStats) -> None:
        old = self.state
        self.state = apply_action(old, move)
        self.describe_transition(old, move, self.state)
        self.ai_stats = (
            f"AI: depth {stats.depth}  ·  {stats.nodes:,} nodes  ·  "
            f"{stats.prunes:,} prunes  ·  {stats.elapsed_seconds:.2f}s"
        )
        self.ai_busy = False
        self.refresh()

    def clear_special_flash(self, generation: int) -> None:
        if generation != self.flash_generation:
            return
        self.special_flash = None
        self.draw_board()

    def refresh(self) -> None:
        state = self.state
        final = result(state)
        self.score_text.set(
            f"🔵 YOU  {state.scores[0]}/3   ·   Steal {state.steals[0]}   ·   Rewind {state.rewinds[0]}   ·   Shield {state.shields[0]}\n"
            f"🔴 AI    {state.scores[1]}/3   ·   Steal {state.steals[1]}   ·   Rewind {state.rewinds[1]}   ·   Shield {state.shields[1]}"
        )
        self.future_text.set(
            f"YOU WILL:  {ACTION_LABELS[state.pending[0]]}"
            f"{'  [PROTECTED]' if state.protected[0] else ''}\n"
            f"AI WILL:    {ACTION_LABELS[state.pending[1]]}"
            f"{'  [PROTECTED]' if state.protected[1] else ''}"
        )
        self.turn_text.set(f"Turn decisions: {state.decisions}/{MAX_DECISIONS}")
        self.ai_info.set(self.ai_stats)
        self.status_label.configure(fg=GREEN, bg=PANEL)
        if final == 0:
            self.status.set("YOU WIN! You controlled the future.")
        elif final == 1:
            self.status.set("AI WINS! Try another strategy or difficulty.")
        elif final == "draw":
            self.status.set("DRAW! Both players collected the same number of crystals.")
        elif self.ai_busy or state.current == 1:
            self.status.set("AI is thinking…")
        elif self.shield_armed:
            instruction = "choose a teleport pad" if self.player_selected else "click your captain"
            self.status.set(f"TIME SHIELD ARMED! Now {instruction}.")
            self.status_label.configure(fg="#ffe5ac", bg="#514126")
        elif self.special_notice:
            self.status.set(self.special_notice)
            self.status_label.configure(
                fg="#ffd7e6" if self.special_from_ai else "#e6d5ff",
                bg="#69314c" if self.special_from_ai else "#46366f",
            )
        else:
            steal = " Time Steal is available!" if "STEAL" in legal_actions(state) else ""
            rewind = " Rewind is ready!" if "REWIND" in legal_actions(state) else ""
            instruction = (
                "Choose one of the highlighted destinations."
                if self.player_selected else
                "Your turn: click your captain, then choose a destination."
            )
            self.status.set(instruction + steal + rewind)

        allowed = legal_actions(state) if not self.ai_busy and state.current == 0 else ()
        for action, button in self.buttons.items():
            if action == "SHIELD":
                enabled = any(candidate.startswith("SHIELD_") for candidate in allowed)
            elif self.shield_armed and action in ("UP", "DOWN", "LEFT", "RIGHT"):
                enabled = f"SHIELD_{action}" in allowed
            else:
                enabled = action in allowed
            button.configure(state="normal" if enabled else "disabled")
        self.buttons["SHIELD"].configure(bg="#c69a42" if self.shield_armed else "#89723b")

        self.draw_board()

    def draw_board(self) -> None:
        c = self.canvas
        c.delete("all")
        c.create_text(
            BOARD_X,
            33,
            anchor="w",
            text="THE TIME VAULT",
            fill=GOLD,
            font=(FONT, 13, "bold"),
        )
        c.create_text(
            BOARD_X + BOARD_SIZE * CELL,
            33,
            anchor="e",
            text="5 x 5  /  FIRST TO 3 CRYSTALS",
            fill=SUBTLE,
            font=(FONT, 9),
        )
        # The board, characters, pickups and effects all come from the same
        # free sci-fi sprite pack, keeping one deliberate visual language.
        c.create_rectangle(BOARD_X - 8, BOARD_Y - 8,
                           BOARD_X + BOARD_SIZE * CELL + 4,
                           BOARD_Y + BOARD_SIZE * CELL + 4,
                           fill="#12111c", outline="#6c687b", width=3)
        clickable = self.clickable_moves()
        for row in range(BOARD_SIZE):
            for col in range(BOARD_SIZE):
                x = BOARD_X + col * CELL
                y = BOARD_Y + row * CELL
                cell = (row, col)
                shade = "#242334" if (row + col) % 2 == 0 else "#29283a"
                outline = "#484659"
                width = 1
                c.create_rectangle(x, y, x + CELL, y + CELL,
                                   fill=shade, outline=outline, width=width)
                floor_key = self.board_layout[row * BOARD_SIZE + col]
                if floor_key in self.images:
                    c.create_image(x + CELL_CENTER, y + CELL_CENTER,
                                   image=self.images[floor_key])
                if cell in clickable:
                    if "select" in self.images:
                        c.create_image(x + CELL_CENTER, y + CELL_CENTER,
                                       image=self.images["select"])

                if (row, col) in self.state.crystals:
                    cx, cy = x + CELL_CENTER, y + CELL_CENTER
                    if "crystal" in self.images:
                        c.create_image(cx, cy, image=self.images["crystal"])
                    else:
                        c.create_polygon(
                            cx, cy - 21, cx + 17, cy, cx, cy + 21, cx - 17, cy,
                            fill=GOLD, outline="#d8ffff", width=2,
                        )

        for player, color, short in ((0, BLUE, "B"), (1, RED, "R")):
            row, col = self.state.positions[player]
            x = BOARD_X + col * CELL + CELL_CENTER
            y = BOARD_Y + row * CELL + CELL_CENTER
            queued = self.state.pending[player]
            if queued in ("UP", "DOWN", "LEFT", "RIGHT"):
                target = destination((row, col), queued)
                if 0 <= target[0] < BOARD_SIZE and 0 <= target[1] < BOARD_SIZE:
                    tx = BOARD_X + target[1] * CELL + CELL_CENTER
                    ty = BOARD_Y + target[0] * CELL + CELL_CENTER
                    c.create_line(
                        x, y, tx, ty, fill=GOLD if self.state.protected[player] else color,
                        width=3, dash=(5, 4), arrow="last",
                    )

            if self.state.protected[player] and "shield" in self.images:
                c.create_image(x, y, image=self.images["shield"])
            sprite = self.images.get("human" if player == 0 else "ai")
            if sprite is not None:
                c.create_image(x, y, image=sprite)
            else:
                c.create_oval(x - 24, y - 24, x + 24, y + 24,
                              fill=color, outline=TEXT, width=2)
                c.create_text(x, y, text=short, fill=BG, font=(FONT, 18, "bold"))

        if self.special_flash is not None:
            (row, col), title, color = self.special_flash
            cx = BOARD_X + col * CELL + CELL_CENTER
            cy = BOARD_Y + row * CELL + CELL_CENTER
            c.create_oval(cx - 35, cy - 35, cx + 35, cy + 35, outline=color, width=4)
            c.create_text(cx, cy - 43, text=title, fill=color, font=(FONT, 10, "bold"))

        final = result(self.state)
        if final is not None:
            c.create_rectangle(75, 266, 511, 389, fill="#0c1426", outline=GOLD, width=2)
            if final == "draw":
                heading, color = "TEMPORAL STALEMATE", GOLD
                subtitle = "Both players collected the same number of crystals."
            elif final == 0:
                heading, color = "YOU BROKE THE TIMELINE!", BLUE
                subtitle = "Victory! Press R for a new randomized match."
            else:
                heading, color = "THE AI STOLE THE FUTURE", RED
                subtitle = "Defeat. Try a different opening or AI difficulty."
            c.create_text(293, 309, text=heading, fill=color, font=(FONT, 17, "bold"))
            c.create_text(293, 352, text=subtitle, fill=TEXT, font=(FONT, 10))


def main() -> None:
    root = tk.Tk()
    ChronoApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()

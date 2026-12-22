"""A small, self-contained, visual walk-through of the game rules.

This screen is optional: the actual game rules live in chrono_core.py.
"""

import tkinter as tk
from pathlib import Path


BG = "#171522"
PANEL = "#29283b"
TEXT = "#f3f6ff"
SUBTLE = "#aaa7b9"
BLUE = "#49d5ff"
RED = "#ef5261"
GOLD = "#f4c34d"
FONT = "Consolas"


STEPS = [
    {
        "title": "1. GET THREE TIME CRYSTALS",
        "explanation": "Blue is you; Red is the AI. Five crystals are randomly placed in mirrored locations at the start of each match. The first to collect three wins. You cannot enter your opponent's square.",
        "tip": "The crystals change positions every new game, but both players start equally far from the mirrored pairs.",
        "blue": (4, 2), "red": (0, 2),
        "crystals": [(1, 0), (1, 3), (2, 2), (3, 0), (3, 3)],
    },
    {
        "title": "2. PROGRAM THE FUTURE",
        "explanation": "When Blue chooses RIGHT, Blue does NOT move immediately. RIGHT is placed in Blue's public queue. Red makes a decision next, and only then does Blue's RIGHT execute. Red can see and plan against Blue's queued move.",
        "tip": "This one-turn delay is the central twist: predicting the opponent matters more than reflexes.",
        "blue": (4, 2), "red": (0, 2),
        "crystals": [(1, 1), (1, 3), (2, 2), (3, 1), (3, 3)],
        "blue_arrow": "RIGHT", "footnote": "BLUE'S FUTURE MOVE: RIGHT (not executed yet)",
    },
    {
        "title": "3. STEAL AN OPPONENT'S FUTURE",
        "explanation": "If Red has LEFT queued, Blue is within two squares, and Red is not shielded, Blue can choose TIME STEAL. Red's LEFT becomes WAIT. Blue copies LEFT into Blue's queue, spending one of Blue's two Steal charges.",
        "tip": "Steal takes your entire turn. The copied movement might later be blocked; the AI must plan around that risk.",
        "blue": (2, 1), "red": (2, 3),
        "crystals": [(1, 0), (1, 4), (2, 2), (3, 0), (3, 4)],
        "red_arrow": "LEFT", "footnote": "RED'S QUEUED LEFT CAN BE STOLEN BY BLUE",
    },
    {
        "title": "4. REWIND THE PAST",
        "explanation": "A player has one Rewind for the whole match. If Red just moved from (3,2) to (2,2), and Blue is within three squares, Blue can undo that move. If Red got a crystal on the move, the crystal comes back and Red loses the point.",
        "tip": "Rewind also cancels Red's next queued action. It cannot rewind a completed match or move Red into Blue's square.",
        "blue": (1, 1), "red": (2, 2),
        "crystals": [(1, 0), (1, 3), (3, 0), (3, 4)],
        "ghost": (3, 2), "footnote": "REWIND RETURNS RED TO THE DASHED CIRCLE",
    },
    {
        "title": "5. PROTECT ONE FUTURE MOVE",
        "explanation": "Press SHIELD, click your captain, then choose a teleport pad. You spend your single Time Shield charge to protect that queued direction. Your opponent cannot Time Steal it, although a valid Rewind can still cancel it.",
        "tip": "Shield is most useful when the opponent is close enough to steal a critical crystal-grabbing move.",
        "blue": (2, 1), "red": (2, 3),
        "crystals": [(1, 0), (1, 4), (2, 2), (3, 0), (3, 4)],
        "blue_arrow": "RIGHT", "protected": True,
        "footnote": "GOLD RING + GOLD ARROW = TIME SHIELD ACTIVE",
    },
    {
        "title": "6. BEAT MINIMAX, NOT A SCRIPT",
        "explanation": "The AI generates legal moves, simulates possible answers for both players, and evaluates future board states. Minimax assumes that you try to stop its plan. Alpha-beta pruning skips branches that cannot improve the choice.",
        "tip": "Easy looks up to 4 decisions ahead; Medium up to 7; Hard up to 13, subject to time limits. The AI does not know hidden moves: all queues are public.",
        "blue": (1, 1), "red": (3, 2),
        "crystals": [(1, 3), (2, 2), (3, 1)],
        "red_arrow": "UP", "footnote": "CHOOSE DIFFICULTY IN THE MAIN WINDOW",
    },
]


def open_tutorial(parent: tk.Tk) -> None:
    """Open a click-through tutorial; never changes the live match state."""
    window = tk.Toplevel(parent)
    window.title("Chrono Hijack | Guided Tutorial")
    window.geometry("800x700")
    window.minsize(760, 660)
    window.configure(bg=BG)
    window.transient(parent)

    asset_root = (
        Path(__file__).parent / "assets" / "scifi_pack" /
        "Generic_SciFi_Sprite_Pack"
    )
    images: dict[str, tk.PhotoImage] = {}
    for name, relative in {
        "floor": "tiles/4x/floor_metal.png",
        "crystal": "items/4x/crystal_blue.png",
        "blue": "characters/captain/4x/captain_idle_down_0.png",
        "red": "monsters/4x/security_drone_0.png",
        "shield": "effects/4x/energy_shield_0.png",
    }.items():
        try:
            images[name] = tk.PhotoImage(file=str(asset_root / relative))
        except tk.TclError:
            pass

    index = 0
    tk.Label(
        window, text="CHRONO HIJACK  /  FIRST MISSION",
        font=(FONT, 18, "bold"), fg=GOLD, bg=BG,
    ).pack(anchor="w", padx=30, pady=(23, 5))
    tk.Label(
        window, text="Use PREVIOUS and NEXT to learn the mechanics. Your current match will not reset.",
        font=(FONT, 10), fg=SUBTLE, bg=BG,
    ).pack(anchor="w", padx=31, pady=(0, 15))

    panel = tk.Frame(window, bg=PANEL, highlightbackground="#344060", highlightthickness=1)
    panel.pack(fill="both", expand=True, padx=28, pady=(0, 12))
    title = tk.Label(
        panel, font=(FONT, 16, "bold"), fg=TEXT, bg=PANEL, anchor="w",
    )
    title.pack(fill="x", padx=23, pady=(21, 10))
    body = tk.Label(
        panel, font=(FONT, 11), fg=TEXT, bg=PANEL, anchor="w",
        justify="left", wraplength=700,
    )
    body.pack(fill="x", padx=23)
    canvas = tk.Canvas(panel, width=480, height=355, bg=PANEL, highlightthickness=0)
    canvas.pack(pady=(7, 0))
    tip = tk.Label(
        panel, font=(FONT, 10, "italic"), fg=GOLD, bg=PANEL,
        anchor="w", justify="left", wraplength=705,
    )
    tip.pack(fill="x", padx=23, pady=(5, 19))

    nav = tk.Frame(window, bg=BG)
    nav.pack(fill="x", padx=29, pady=(0, 20))
    count = tk.Label(nav, fg=SUBTLE, bg=BG, font=(FONT, 10))
    count.pack(side="left")

    def draw(step: dict) -> None:
        canvas.delete("all")
        size = 64
        start_x, start_y = 80, 8
        for r in range(5):
            for c in range(5):
                x, y = start_x + c * size, start_y + r * size
                fill = "#242334" if (r + c) % 2 == 0 else "#29283a"
                canvas.create_rectangle(x, y, x + size - 3, y + size - 3,
                                        fill=fill, outline="#4d4a60")
                if "floor" in images:
                    canvas.create_image(x + size / 2, y + size / 2,
                                        image=images["floor"])
                if (r, c) in step["crystals"]:
                    cx, cy = x + size / 2 - 1, y + size / 2 - 1
                    if "crystal" in images:
                        canvas.create_image(cx, cy, image=images["crystal"])
                    else:
                        canvas.create_polygon(cx, cy - 16, cx + 13, cy, cx, cy + 16, cx - 13, cy,
                                              fill=GOLD, outline="#fff0bf", width=2)
        if "ghost" in step:
            r, c = step["ghost"]
            x, y = start_x + c * size + 28, start_y + r * size + 28
            canvas.create_oval(x - 19, y - 19, x + 19, y + 19,
                               outline=RED, dash=(5, 4), width=3)

        for key, color, letter in (("blue", BLUE, "B"), ("red", RED, "R")):
            r, c = step[key]
            x, y = start_x + c * size + 28, start_y + r * size + 28
            if key == "blue" and step.get("protected") and "shield" in images:
                canvas.create_image(x, y, image=images["shield"])
            sprite = images.get(key)
            if sprite is not None:
                canvas.create_image(x, y, image=sprite)
            else:
                canvas.create_oval(x - 20, y - 20, x + 20, y + 20,
                                   fill=color, outline="#ffffff", width=1)
                canvas.create_text(x, y, text=letter, font=(FONT, 15, "bold"), fill=BG)
            arrow = step.get(f"{key}_arrow")
            if arrow:
                shifts = {"UP": (-size, 0), "DOWN": (size, 0),
                          "LEFT": (0, -size), "RIGHT": (0, size)}
                dr, dc = shifts[arrow]
                canvas.create_line(x, y, x + dc, y + dr, dash=(5, 3), width=4,
                                   fill=GOLD if key == "blue" and step.get("protected") else color,
                                   arrow="last")

        canvas.create_text(240, 330, text=step.get("footnote", "BLUE = HUMAN   |   RED = AI"),
                           fill=GOLD if step.get("footnote") else SUBTLE,
                           font=(FONT, 10, "bold"))

    def render() -> None:
        step = STEPS[index]
        title.configure(text=step["title"])
        body.configure(text=step["explanation"])
        tip.configure(text="TACTICAL TIP   " + step["tip"])
        count.configure(text=f"STEP {index + 1} OF {len(STEPS)}")
        previous.configure(state="normal" if index else "disabled")
        following.configure(text="FINISH" if index == len(STEPS) - 1 else "NEXT  →")
        draw(step)

    def navigate(step: int) -> None:
        nonlocal index
        if index == len(STEPS) - 1 and step > 0:
            window.destroy()
            return
        index = min(max(index + step, 0), len(STEPS) - 1)
        render()

    previous = tk.Button(
        nav, text="←  PREVIOUS", command=lambda: navigate(-1),
        font=(FONT, 10, "bold"), bg="#3c3a50", fg=TEXT,
        relief="ridge", bd=2, padx=22, pady=9,
    )
    previous.pack(side="right", padx=(0, 8))
    following = tk.Button(
        nav, text="NEXT  →", command=lambda: navigate(1),
        font=(FONT, 10, "bold"), bg="#514c68", fg=TEXT,
        relief="ridge", bd=2, padx=22, pady=9,
    )
    following.pack(side="right", padx=(0, 8))
    render()


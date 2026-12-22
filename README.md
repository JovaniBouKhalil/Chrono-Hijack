# Chrono Hijack - AI Minimax Game

**A playable two-player strategy-game prototype with a Human vs AI mode.**

The central mechanics are **stealing a future movement**, **rewinding the rival's previous movement**, and **shielding your own next movement against theft**. Both players must plan one turn ahead. The board, pending actions, and special-ability charges are completely visible, so it is a deterministic, perfect-information Minimax game after the map is generated.

## Run on Windows, macOS, or Linux

1. Install Python 3.10 or later. On Windows, make sure **Tkinter** is installed (it is included in most python.org installers).
2. Extract this ZIP into a folder.
3. Open a terminal inside the `chrono_hijack` folder.
4. Run:

   ```bash
   python chrono_hijack.py
   ```

No external Python packages are needed. On some Linux distributions, you may need to install the OS package `python3-tk`.

## Rules (submission build)

- The board is **5 × 5**. The Blue human starts at the bottom at `(4,2)`; Red AI starts at the top at `(0,2)`.
- Five crystals appear in **new randomized locations every match**. Two top-half locations are randomly selected and reflected onto the bottom half; a fifth crystal appears in the middle row. This keeps the map approximately symmetric and avoids placing crystals on either player's starting square.
- The first player to collect **3 crystals** wins.
- Players alternate turns. On your turn you **program your next action**: move up/down/left/right or wait. This programmed move executes **at the start of your next turn**, not now.
- You can only program a directional move if its destination is currently inside the board and not occupied by the rival. If it later becomes blocked before execution, your character stays put.
- Both players' pending actions are **public**, so the AI is working with perfect information.
- Each player can use **Time Steal twice per match**. To steal, be at most **2 Manhattan-distance squares** from the rival and have a rival movement waiting in their queue.
- Stealing uses your entire programming action: you take the rival's queued *direction* as your own next move, and replace their pending action with `WAIT`. The direction can be blocked when it later executes.
- **Time Shield:** Each player receives **one shield charge per match**. Choose `SHIELD`, click the captain, then choose a teleport pad to schedule a *shielded movement*. It executes normally on your next turn, but your opponent cannot Time Steal it in between. The charge is consumed when you program the protected movement. The protection expires after that move executes (or if Rewind cancels it). Rewind can still interrupt a shielded move.
- **Rewind** can be used **once per player per match**, when you are within 3 Manhattan-distance squares of the opponent and the opponent has an eligible last executed movement. Rewind:
  - Returns the opponent to the square they occupied before their last successful movement.
  - If that movement collected a crystal, restores the crystal and deducts one from their score.
  - Cancels the opponent's queued movement (forces `WAIT`), and also uses up your own programming action.
  - Is not legal if the destination square is occupied by you or if the previous movement cannot be reversed. Once someone has already won, the game has ended and cannot be rewound.
- A crystal is collected only when a character actually enters its square. Two players cannot occupy the same square.
- After **30 scheduling decisions**, if nobody has collected 3 crystals, the player with more collected crystals wins; equal scores produce a draw. **Important:** the final queued movement also resolves, so both players get to execute their last programmed movement. If the opponent's due move scores the third crystal first, that win takes precedence.
- Initially, both action queues are empty. The first two turns are mainly about programming movement.

### Small example

1. Blue schedules `RIGHT`.
2. Red schedules `WAIT`, so Blue's `RIGHT` executes and moves Blue one square.
3. Blue may now schedule another action. When the players get close enough later in the match, Red may choose `STEAL` to cancel and copy Blue's next move.

## Controls

| Key | Action |
| --- | --- |
| Click the captain, then a teleport pad | Program movement |
| WAIT button | Wait |
| S | Time Steal (if available) |
| W | Rewind the opponent (if available) |
| H, then click the captain and a teleport pad | Use your one Time Shield on a scheduled direction |
| R | Restart |

You can also click the on-screen controls. Select the AI level using the dropdown.

For board movement, click the Blue captain first. Legal adjacent destinations then
light up; click one to queue that move.

**New for the presentation:** Click **GUIDED TUTORIAL** to open a six-step illustrated walkthrough of the game. On victory, defeat, or draw the board displays a large result banner.

**Special-action feedback:** Whenever the AI uses Time Steal, Rewind, or Time Shield, the game shows a colored warning, explains what happened, highlights the affected character, and records the action in the game log. The warning remains visible until you choose your next action. A protected pending movement is also labeled `[SHIELDED]` with a golden indicator.

## Artificial intelligence

The file `chrono_core.py` has the complete pure state-transition model. `choose_ai_action()` searches with **Minimax and alpha-beta pruning**, using iterative deepening, heuristic ordering, and a transposition table. The AI assumes its opponent also plays strategically. Search runs in a background thread so the window remains responsive while Hard is thinking.

Difficulty settings:

| Level | Behavior |
| --- | --- |
| Easy | Search up to 4 decisions, ~0.75 s; makes a random legal move only occasionally |
| Medium | Search up to 7 decisions, ~1.8 s; comparable to the previous Hard level |
| Hard | Search up to 13 decisions, ~6 s; deep tactical search and transposition caching |

The heuristic includes the crystal-count difference, distance to uncollected crystals, remaining Time Steals, Rewinds and Shields, and a bonus for upcoming captures. A win or loss always dominates the heuristic. The UI reports **achieved** depth (which can be below the target when a time budget expires), nodes searched, branches pruned, and search time. Randomness occurs **only before play starts** (apart from Easy's occasional randomized choice); no dice or hidden information interfere with Minimax during a match. Hard is strong but is not mathematically guaranteed to be unbeatable.

## Submitted files

| File | Why it exists |
| --- | --- |
| `chrono_core.py` | Immutable game state, all rules, heuristic evaluation, Minimax + alpha-beta, AI action explanation |
| `chrono_hijack.py` | Tkinter interface, controls, special-action warnings, AI thread and scores |
| `tutorial.py` | Six-step graphical tutorial, separate from the actual rules |
| `Chrono_Hijack_Summary.pdf` | Two-page explanation of the design choices and how to run the code |

## Art asset license

The interface uses one consistent pack: **Generic Sci-Fi Sprite Pack** by
[TheDinoSet](https://thedinoset.itch.io/free-sci-fi-pixel-art-asset-pack-100-16x16-sprites-space-characters-aliens-ite).
Its included license permits personal and commercial use, editing, recoloring,
resizing, and combining. Credit is appreciated but not required. The original
`LICENSE.txt` is preserved under
`assets/scifi_pack/Generic_SciFi_Sprite_Pack/`.

## Originality note

The general ideas of queued/programmed actions and time-manipulation games already exist. The prototype's distinctive designed combination is **public delayed movements + stealing a direction + defensive Time Shield choices + reversing and undoing a rival's past movement + mirrored randomized collectible maps**. We should not claim that every individual mechanic has never appeared elsewhere, and we should verify overlap before the final submission.

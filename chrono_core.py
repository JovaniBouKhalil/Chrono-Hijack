"""Pure, deterministic rules and Minimax AI for Chrono Hijack.

No GUI dependencies: this module can be unit-tested or used by another frontend.
"""

from __future__ import annotations

from dataclasses import dataclass
import random
import time
from typing import Literal


Position = tuple[int, int]
Action = Literal[
    "UP", "DOWN", "LEFT", "RIGHT", "WAIT", "STEAL", "REWIND",
    "SHIELD_UP", "SHIELD_DOWN", "SHIELD_LEFT", "SHIELD_RIGHT",
]
Outcome = int | Literal["draw"] | None

BOARD_SIZE = 5
WIN_SCORE = 3
MAX_DECISIONS = 30
STARTING_STEALS = 2
STEAL_RANGE = 2
STARTING_REWINDS = 1
REWIND_RANGE = 3
STARTING_SHIELDS = 1
CRYSTAL_POSITIONS: frozenset[Position] = frozenset(
    {(1, 1), (1, 3), (2, 2), (3, 1), (3, 3)}
)
VECTORS: dict[str, Position] = {
    "UP": (-1, 0),
    "DOWN": (1, 0),
    "LEFT": (0, -1),
    "RIGHT": (0, 1),
}


@dataclass(frozen=True, slots=True)
class MoveRecord:
    origin: Position
    destination: Position
    collected_crystal: bool


@dataclass(frozen=True, slots=True)
class GameState:
    positions: tuple[Position, Position]
    crystals: frozenset[Position]
    scores: tuple[int, int]
    pending: tuple[str | None, str | None]
    steals: tuple[int, int]
    rewinds: tuple[int, int]
    shields: tuple[int, int]
    protected: tuple[bool, bool]
    last_moves: tuple[MoveRecord | None, MoveRecord | None]
    current: int
    decisions: int = 0


@dataclass(frozen=True, slots=True)
class SearchStats:
    depth: int
    nodes: int
    prunes: int
    elapsed_seconds: float
    # A depth-limited Minimax score, from the AI player's point of view.
    # This is a search estimate, NOT a guaranteed win probability.
    best_score: float | None = None


def new_game(
    first_player: int = 0,
    randomize: bool = False,
    rng: random.Random | None = None,
    human_at_bottom: bool = False,
) -> GameState:
    """Create a match; the UI can orient player 0 at the bottom."""
    if first_player not in (0, 1):
        raise ValueError("first_player must be 0 or 1")
    if randomize:
        # Vertical mirrored pairs give both sides equally placed crystals.
        randomizer = rng if rng is not None else random.Random()
        # Keep the gems close enough to the contested center to avoid long,
        # uneventful opening moves, while still generating varied maps.
        upper = [(1, c) for c in range(BOARD_SIZE)]
        while True:
            pair = randomizer.sample(upper, 2)
            if manhattan(pair[0], pair[1]) >= 2:
                break
        crystals = set(pair)
        crystals.update((BOARD_SIZE - 1 - r, c) for r, c in pair)
        crystals.add((2, randomizer.choice((1, 2, 3))))
    else:
        crystals = set(CRYSTAL_POSITIONS)

    return GameState(
        positions=((4, 2), (0, 2)) if human_at_bottom else ((0, 2), (4, 2)),
        crystals=frozenset(crystals),
        scores=(0, 0),
        pending=(None, None),
        steals=(STARTING_STEALS, STARTING_STEALS),
        rewinds=(STARTING_REWINDS, STARTING_REWINDS),
        shields=(STARTING_SHIELDS, STARTING_SHIELDS),
        protected=(False, False),
        last_moves=(None, None),
        current=first_player,
    )


def manhattan(a: Position, b: Position) -> int:
    return abs(a[0] - b[0]) + abs(a[1] - b[1])


def destination(position: Position, direction: str) -> Position:
    dr, dc = VECTORS[direction]
    return position[0] + dr, position[1] + dc


def is_open(position: Position, other_position: Position) -> bool:
    row, col = position
    return 0 <= row < BOARD_SIZE and 0 <= col < BOARD_SIZE and position != other_position


def result(state: GameState) -> Outcome:
    if state.scores[0] >= WIN_SCORE:
        return 0
    if state.scores[1] >= WIN_SCORE:
        return 1
    if state.decisions >= MAX_DECISIONS:
        if state.scores[0] == state.scores[1]:
            return "draw"
        return 0 if state.scores[0] > state.scores[1] else 1
    return None


def legal_actions(state: GameState) -> tuple[Action, ...]:
    if result(state) is not None:
        return ()
    player = state.current
    opponent = 1 - player
    actions: list[Action] = []
    for direction in VECTORS:
        target = destination(state.positions[player], direction)
        if is_open(target, state.positions[opponent]):
            actions.append(direction)  # type: ignore[arg-type]
            if state.shields[player] > 0:
                actions.append(f"SHIELD_{direction}")  # type: ignore[arg-type]
    actions.append("WAIT")
    if (
        state.steals[player] > 0
        and state.pending[opponent] in VECTORS
        and not state.protected[opponent]
        and manhattan(state.positions[player], state.positions[opponent]) <= STEAL_RANGE
    ):
        actions.append("STEAL")
    last_opponent_move = state.last_moves[opponent]
    if (
        state.rewinds[player] > 0
        and last_opponent_move is not None
        and state.positions[opponent] == last_opponent_move.destination
        and last_opponent_move.origin != state.positions[player]
        and manhattan(state.positions[player], state.positions[opponent]) <= REWIND_RANGE
    ):
        actions.append("REWIND")
    return tuple(actions)


def strategic_actions(state: GameState) -> tuple[Action, ...]:
    """Safely remove shield actions that cannot prevent any Time Steal.

    The interface still offers every legal move. For AI search, spending a
    unique Shield when the opponent won't be able to steal the scheduled move
    is strictly dominated by programming the same direction unshielded.
    """
    candidates = legal_actions(state)
    filtered = []
    for action in candidates:
        if action.startswith("SHIELD_"):
            ordinary_move = action.removeprefix("SHIELD_")
            next_state = apply_action(state, ordinary_move)  # type: ignore[arg-type]
            if "STEAL" not in legal_actions(next_state):
                continue
        filtered.append(action)
    return tuple(filtered)


def apply_action(state: GameState, action: Action) -> GameState:
    """Schedule an action, then execute the *next* player's pending action.

    Each returned state is at a decision point. The current player's earlier
    action has already executed, and only the other player may have a queue.
    """
    if action not in legal_actions(state):
        raise ValueError(f"Illegal action: {action}")

    player = state.current
    opponent = 1 - player
    pending = list(state.pending)
    steals = list(state.steals)
    rewinds = list(state.rewinds)
    shields = list(state.shields)
    protected = list(state.protected)
    last_moves = list(state.last_moves)
    positions = list(state.positions)
    scores = list(state.scores)
    crystals = set(state.crystals)

    if action.startswith("SHIELD_"):
        pending[player] = action.removeprefix("SHIELD_")
        shields[player] -= 1
        protected[player] = True
    elif action == "STEAL":
        pending[player] = pending[opponent]
        pending[opponent] = "WAIT"
        protected[player] = False
        protected[opponent] = False
        steals[player] -= 1
    elif action == "REWIND":
        record = last_moves[opponent]
        assert record is not None  # Guaranteed by legal_actions.
        positions[opponent] = record.origin
        if record.collected_crystal:
            scores[opponent] -= 1
            crystals.add(record.destination)
        # Cancel their next movement as part of the temporal reset.
        pending[player] = "WAIT"
        pending[opponent] = "WAIT"
        protected[player] = False
        protected[opponent] = False
        last_moves[opponent] = None
        rewinds[player] -= 1
    else:
        pending[player] = action
        protected[player] = False

    def execute_pending(which: int) -> None:
        """Resolve one pending move and its crystal collection exactly once."""
        due_action = pending[which]
        last_moves[which] = None
        if due_action in VECTORS:
            target = destination(positions[which], due_action)
            if is_open(target, positions[1 - which]):
                origin = positions[which]
                positions[which] = target
                collected = target in crystals
                if collected:
                    crystals.remove(target)
                    scores[which] += 1
                last_moves[which] = MoveRecord(origin, target, collected)
        pending[which] = None
        protected[which] = False

    # The opponent now gets to make a decision: their old queued move executes.
    execute_pending(opponent)

    # At the fixed move limit both players have made an equal number of
    # decisions. Resolve the last programmed move rather than discarding it.
    # A third crystal collected by the opponent ends the match immediately;
    # otherwise the actor's final pending movement gets its fair chance.
    if state.decisions + 1 == MAX_DECISIONS:
        if scores[opponent] >= WIN_SCORE:
            pending[player] = None
            protected[player] = False
        else:
            execute_pending(player)
    return GameState(
        positions=(positions[0], positions[1]),
        crystals=frozenset(crystals),
        scores=(scores[0], scores[1]),
        pending=(pending[0], pending[1]),
        steals=(steals[0], steals[1]),
        rewinds=(rewinds[0], rewinds[1]),
        shields=(shields[0], shields[1]),
        protected=(protected[0], protected[1]),
        last_moves=(last_moves[0], last_moves[1]),
        current=opponent,
        decisions=state.decisions + 1,
    )


def evaluate(state: GameState, ai_player: int) -> float:
    """Higher values are better for ai_player; terminal results dominate."""
    final = result(state)
    if final == ai_player:
        return 100_000 + (MAX_DECISIONS - state.decisions) * 100
    if final == 1 - ai_player:
        return -100_000 - (MAX_DECISIONS - state.decisions) * 100
    if final == "draw":
        return 0.0

    other = 1 - ai_player
    value = 1000.0 * (state.scores[ai_player] - state.scores[other])
    value += 16.0 * (state.steals[ai_player] - state.steals[other])
    value += 55.0 * (state.rewinds[ai_player] - state.rewinds[other])
    value += 40.0 * (state.shields[ai_player] - state.shields[other])
    value += 30.0 * (int(state.protected[ai_player]) - int(state.protected[other]))

    if state.crystals:
        near_ai = min(manhattan(state.positions[ai_player], c) for c in state.crystals)
        near_other = min(manhattan(state.positions[other], c) for c in state.crystals)
        value += 35.0 * (near_other - near_ai)

        for player in (0, 1):
            queued = state.pending[player]
            if queued in VECTORS:
                landing = destination(state.positions[player], queued)
                if landing in state.crystals and is_open(landing, state.positions[1 - player]):
                    value += 90.0 if player == ai_player else -90.0

    return value


class _SearchTimeout(Exception):
    pass


def choose_ai_action(
    state: GameState,
    level: str = "Medium",
    ai_player: int | None = None,
    rng: random.Random | None = None,
) -> tuple[Action, SearchStats]:
    """Iterative-deepening alpha-beta with a time budget.

    All levels use the same fair rules. Hard searches substantially deeper,
    with move ordering, transposition-table bounds and alpha-beta pruning.
    """
    if ai_player is None:
        ai_player = state.current
    if ai_player != state.current:
        raise ValueError("AI can only choose an action on its own turn")
    moves = strategic_actions(state)
    if not moves:
        raise ValueError("Cannot choose a move in a finished game")
    if level not in ("Easy", "Medium", "Hard"):
        raise ValueError("Unknown AI level")

    randomizer = rng or random.Random()
    if level == "Easy" and randomizer.random() < 0.08:
        return randomizer.choice(moves), SearchStats(0, 0, 0, 0.0)

    depth_limit, time_budget = {
        "Easy": (4, 0.75),
        "Medium": (7, 1.80),
        "Hard": (13, 6.00),
    }[level]
    started = time.perf_counter()
    deadline = started + time_budget
    total_nodes = 0
    total_prunes = 0
    completed_depth = 0
    best_action: Action = moves[0]
    best_score: float | None = None
    principal = best_action
    # Entries are (value, bound_type, most_promising_move). Values are from
    # ai_player's perspective and can be reused across iterative depths.
    transpositions: dict[tuple[GameState, int], tuple[float, str, Action | None]] = {}

    for depth in range(1, depth_limit + 1):
        nodes = 0
        prunes = 0

        def visit(position: GameState, remaining: int, alpha: float, beta: float) -> float:
            nonlocal nodes, prunes
            nodes += 1
            if nodes % 64 == 0 and time.perf_counter() >= deadline:
                raise _SearchTimeout
            if result(position) is not None or remaining == 0:
                return evaluate(position, ai_player)

            original_alpha, original_beta = alpha, beta
            key = (position, remaining)
            entry = transpositions.get(key)
            preferred: Action | None = None
            if entry is not None:
                cached_value, bound, preferred = entry
                if bound == "EXACT":
                    return cached_value
                if bound == "LOWER":
                    alpha = max(alpha, cached_value)
                elif bound == "UPPER":
                    beta = min(beta, cached_value)
                if alpha >= beta:
                    return cached_value

            maximizing = position.current == ai_player
            choices = strategic_actions(position)
            successors = [(move, apply_action(position, move)) for move in choices]
            successors.sort(key=lambda item: evaluate(item[1], ai_player), reverse=maximizing)
            if preferred is not None:
                for i, (candidate, _) in enumerate(successors):
                    if candidate == preferred:
                        successors.insert(0, successors.pop(i))
                        break

            best_child: Action | None = None
            if maximizing:
                value = float("-inf")
                for move, successor in successors:
                    child_value = visit(successor, remaining - 1, alpha, beta)
                    if child_value > value:
                        value = child_value
                        best_child = move
                    alpha = max(alpha, value)
                    if alpha >= beta:
                        prunes += 1
                        break
            else:
                value = float("inf")
                for move, successor in successors:
                    child_value = visit(successor, remaining - 1, alpha, beta)
                    if child_value < value:
                        value = child_value
                        best_child = move
                    beta = min(beta, value)
                    if alpha >= beta:
                        prunes += 1
                        break

            if len(transpositions) < 120_000:
                if value <= original_alpha:
                    flag = "UPPER"
                elif value >= original_beta:
                    flag = "LOWER"
                else:
                    flag = "EXACT"
                transpositions[key] = (value, flag, best_child)
            return value

        try:
            ordered_roots = [principal] + [move for move in moves if move != principal]
            ordered_roots.sort(
                key=lambda move: (move == principal, evaluate(apply_action(state, move), ai_player)),
                reverse=True,
            )
            local_best = best_action
            local_score = float("-inf")
            alpha, beta = float("-inf"), float("inf")
            for move in ordered_roots:
                score = visit(apply_action(state, move), depth - 1, alpha, beta)
                if score > local_score:
                    local_score = score
                    local_best = move
                alpha = max(alpha, local_score)
                if time.perf_counter() >= deadline:
                    raise _SearchTimeout
        except _SearchTimeout:
            total_nodes += nodes
            total_prunes += prunes
            break

        total_nodes += nodes
        total_prunes += prunes
        best_action = local_best
        best_score = local_score
        principal = local_best
        completed_depth = depth

    return best_action, SearchStats(
        completed_depth,
        total_nodes,
        total_prunes,
        time.perf_counter() - started,
        best_score,
    )


def explain_ai_choice(state: GameState, action: Action) -> str:
    """Explain concrete consequences, not invented private AI reasoning.

    Minimax picks the action using recursive scoring. This concise description
    reports what that action does in the current position, and deliberately
    does not claim access to a human-like motivation or a win probability.
    """
    rival = 1 - state.current
    if action == "STEAL":
        note = f"Copies your {state.pending[rival]} and cancels that queued move."
    elif action == "REWIND":
        last = state.last_moves[rival]
        note = "Reverses your last move"
        if last and last.collected_crystal:
            note += " and takes back its crystal"
        note += "."
    else:
        protected = action.startswith("SHIELD_")
        move = action.removeprefix("SHIELD_") if protected else action
        if move == "WAIT":
            note = "Waits now to preserve its position and remaining abilities."
        else:
            landing = destination(state.positions[state.current], move)
            if landing in state.crystals:
                note = f"Queues {move} toward a crystal at {landing}."
            else:
                note = f"Queues {move} toward {landing} for its next turn."
            if protected:
                note += " Time Shield prevents you from stealing this move."
    return note

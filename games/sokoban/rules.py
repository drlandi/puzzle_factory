from dataclasses import dataclass
from typing import Final

from engine.base import Game, IllegalMoveError


@dataclass(frozen=True)
class SokobanState:
    walls: frozenset[tuple[int, int]]
    goals: frozenset[tuple[int, int]]
    boxes: frozenset[tuple[int, int]]
    player: tuple[int, int]
    height: int
    width: int


class SokobanGame(Game[SokobanState, str]):
    def __init__(self, level_text: str) -> None:
        self._initial_state = self.deserialize(level_text)

    def initial_state(self) -> SokobanState:
        return self._initial_state

    def legal_moves(self, state: SokobanState) -> list[str]:
        return [m for m in ["U", "D", "L", "R"] if self._can_move(state, m)]

    def _can_move(self, state: SokobanState, move: str) -> bool:
        dr, dc = self._delta(move)
        nr, nc = state.player[0] + dr, state.player[1] + dc

        if not (0 <= nr < state.height and 0 <= nc < state.width) or (nr, nc) in state.walls:
            return False

        if (nr, nc) in state.boxes:
            tr, tc = nr + dr, nc + dc
            if (
                not (0 <= tr < state.height and 0 <= tc < state.width)
                or (tr, tc) in state.walls
                or (tr, tc) in state.boxes
            ):
                return False
        return True

    def _delta(self, move: str) -> tuple[int, int]:
        mapping: Final = {"U": (-1, 0), "D": (1, 0), "L": (0, -1), "R": (0, 1)}
        if move not in mapping:
            raise IllegalMoveError("Invalid move")
        return mapping[move]

    def apply(self, state: SokobanState, move: str) -> SokobanState:
        if move not in ["U", "D", "L", "R"] or not self._can_move(state, move):
            raise IllegalMoveError("Illegal move")

        dr, dc = self._delta(move)
        nr, nc = state.player[0] + dr, state.player[1] + dc

        new_boxes = set(state.boxes)
        if (nr, nc) in new_boxes:
            new_boxes.remove((nr, nc))
            new_boxes.add((nr + dr, nc + dc))

        return SokobanState(
            walls=state.walls,
            goals=state.goals,
            boxes=frozenset(new_boxes),
            player=(nr, nc),
            height=state.height,
            width=state.width,
        )

    def is_won(self, state: SokobanState) -> bool:
        return state.boxes == state.goals

    def serialize(self, state: SokobanState) -> str:
        rows = []
        for r in range(state.height):
            row_chars = []
            for c in range(state.width):
                pos = (r, c)
                is_p = pos == state.player
                is_b = pos in state.boxes
                is_g = pos in state.goals
                is_w = pos in state.walls

                if is_p and is_g:
                    row_chars.append("+")
                elif is_p:
                    row_chars.append("@")
                elif is_b and is_g:
                    row_chars.append("*")
                elif is_b:
                    row_chars.append("$")
                elif is_g:
                    row_chars.append(".")
                elif is_w:
                    row_chars.append("#")
                else:
                    row_chars.append(" ")
            rows.append("".join(row_chars))
        return "\n".join(rows)

    def deserialize(self, text: str) -> SokobanState:
        raw_lines = text.splitlines()
        
        # Strip only leading and trailing empty lines
        start = 0
        while start < len(raw_lines) and not raw_lines[start].strip():
            start += 1
        end = len(raw_lines)
        while end > start and not raw_lines[end - 1].strip():
            end -= 1
            
        lines = raw_lines[start:end]
        if not lines:
            raise ValueError("Invalid level")

        height = len(lines)
        width = max(len(line) for line in lines)
        walls: set[tuple[int, int]] = set()
        goals: set[tuple[int, int]] = set()
        boxes: set[tuple[int, int]] = set()
        player: tuple[int, int] | None = None

        for r, row in enumerate(lines):
            for c, char in enumerate(row):
                if char == "#":
                    walls.add((r, c))
                elif char == "@":
                    if player: raise ValueError("Multiple players")
                    player = (r, c)
                elif char == "+":
                    if player: raise ValueError("Multiple players")
                    player = (r, c)
                    goals.add((r, c))
                elif char == "$":
                    boxes.add((r, c))
                elif char == "*":
                    boxes.add((r, c))
                    goals.add((r, c))
                elif char == ".":
                    goals.add((r, c))
                elif char == " ":
                    pass
                else:
                    raise ValueError(f"Unknown char: {char}")
            for c in range(len(row), width):
                walls.add((r, c))

        if player is None or not boxes or len(boxes) != len(goals):
            raise ValueError("Invalid structure")

        return SokobanState(
            frozenset(walls), frozenset(goals), frozenset(boxes), player, height, width
        )

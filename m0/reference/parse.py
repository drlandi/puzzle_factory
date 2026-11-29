"""Reference solution for T1 (parse_level). Also provided as a given file to T2 and T3."""

from state import Cell, LevelError, State

_VALID = set("# .$*@+")


def parse_level(text: str) -> State:
    lines = text.split("\n")
    while lines and not lines[0].strip(" "):
        lines.pop(0)
    while lines and not lines[-1].strip(" "):
        lines.pop()
    if not lines:
        raise LevelError("empty")
    for line in lines:
        for ch in line:
            if ch not in _VALID:
                raise LevelError("bad_char", f"unexpected character {ch!r}")
    walls: set[Cell] = set()
    goals: set[Cell] = set()
    boxes: set[Cell] = set()
    players: list[Cell] = []
    for r, line in enumerate(lines):
        for c, ch in enumerate(line):
            if ch == "#":
                walls.add((r, c))
            if ch in ".*+":
                goals.add((r, c))
            if ch in "$*":
                boxes.add((r, c))
            if ch in "@+":
                players.append((r, c))
    if not players:
        raise LevelError("no_player")
    if len(players) > 1:
        raise LevelError("multiple_players")
    if len(boxes) != len(goals):
        raise LevelError("box_goal_mismatch")
    return State(
        height=len(lines),
        width=max(len(line) for line in lines),
        walls=frozenset(walls),
        goals=frozenset(goals),
        boxes=frozenset(boxes),
        player=players[0],
    )

"""Level pack loading and checking for the math grid game (see GAME_SPEC.md)."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from engine.search import SearchLimitError
from games.math_grid.solver import solve

_NAME_RE = re.compile(r"[a-z0-9_]+")
_DIGITS_RE = re.compile(r"[0-9]+")


@dataclass(frozen=True)
class Level:
    name: str
    text: str
    min_moves: int


def load_levels(directory: Path | None = None) -> list[Level]:
    """Read the level pack from ``directory`` (default: level_data next to us)."""
    if directory is None:
        directory = Path(__file__).parent / "level_data"

    index_path = directory / "index.txt"
    if not index_path.exists():
        raise ValueError(f"index.txt not found in {directory}")

    levels: list[Level] = []
    seen_names: set[str] = set()
    found_files: set[str] = set()

    for line in index_path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue

        parts = stripped.split()
        if len(parts) != 2:
            raise ValueError(f"Invalid index line: {line!r}")

        name, min_moves_str = parts
        if _NAME_RE.fullmatch(name) is None:
            raise ValueError(f"Invalid level name: {name!r}")

        if name in seen_names:
            raise ValueError(f"Duplicate level name: {name!r}")

        if _DIGITS_RE.fullmatch(min_moves_str) is None:
            raise ValueError(f"Invalid min_moves: {min_moves_str!r}")

        min_moves = int(min_moves_str)
        if min_moves < 1:
            raise ValueError(f"min_moves must be >= 1: {min_moves}")

        text_path = directory / f"{name}.txt"
        if not text_path.exists():
            raise ValueError(f"Level file missing: {text_path.name}")

        text = text_path.read_text(encoding="utf-8").rstrip("\n")
        levels.append(Level(name, text, min_moves))
        seen_names.add(name)
        found_files.add(f"{name}.txt")

    for entry in directory.glob("*.txt"):
        if entry.name != "index.txt" and entry.name not in found_files:
            raise ValueError(f"File in directory not listed in index: {entry.name}")

    return levels


def check_levels(levels: list[Level], max_states: int = 200_000) -> list[str]:
    """Return one problem string per bad level (empty list means all fine)."""
    problems: list[str] = []
    for level in levels:
        try:
            solution = solve(level.text, max_states=max_states)
        except ValueError:
            problems.append(f"Level {level.name} is invalid")
            continue
        except SearchLimitError:
            problems.append(f"Level {level.name} reached search limit")
            continue

        if solution is None:
            problems.append(f"Level {level.name} is unsolvable")
        elif len(solution.moves) == 0:
            problems.append(f"Level {level.name} is already solved")
        elif len(solution.moves) != level.min_moves:
            problems.append(
                f"Level {level.name} has wrong min_moves "
                f"(expected {level.min_moves}, got {len(solution.moves)})"
            )

    return problems

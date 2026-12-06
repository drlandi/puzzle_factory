import re
from dataclasses import dataclass
from pathlib import Path

from engine.search import SearchLimitError
from games.lights_out.solver import solve


@dataclass(frozen=True)
class Level:
    name: str
    text: str
    min_presses: int


def load_levels(directory: Path | None = None) -> list[Level]:
    if directory is None:
        directory = Path(__file__).parent / "level_data"

    index_path = directory / "index.txt"
    if not index_path.exists():
        raise ValueError("index.txt not found")

    levels: list[Level] = []
    seen_names: set[str] = set()
    found_files: set[str] = set()

    for line in index_path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue

        parts = stripped.split()
        if len(parts) != 2:
            raise ValueError(f"Invalid index line: {line}")

        name, min_presses_str = parts
        if not re.fullmatch(r"[a-z0-9_]+", name):
            raise ValueError(f"Invalid level name: {name}")

        if name in seen_names:
            raise ValueError(f"Duplicate level name: {name}")

        if not re.fullmatch(r"[0-9]+", min_presses_str):
            raise ValueError(f"Invalid min_presses: {min_presses_str}")

        min_presses = int(min_presses_str)
        if min_presses < 1:
            raise ValueError(f"min_presses must be >= 1: {min_presses}")

        text_path = directory / f"{name}.txt"
        if not text_path.exists():
            raise ValueError(f"Level file missing: {text_path.name}")

        text = text_path.read_text(encoding="utf-8").rstrip("\n")
        levels.append(Level(name, text, min_presses))
        seen_names.add(name)
        found_files.add(f"{name}.txt")

    for f in directory.glob("*.txt"):
        if f.name != "index.txt" and f.name not in found_files:
            raise ValueError(f"File in directory not listed in index: {f.name}")

    return levels


def check_levels(levels: list[Level], max_states: int = 200_000) -> list[str]:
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
        elif len(solution.presses) == 0:
            problems.append(f"Level {level.name} is already won")
        elif len(solution.presses) != level.min_presses:
            problems.append(
                f"Level {level.name} has wrong min_presses (expected {level.min_presses}, "
                f"got {len(solution.presses)})"
            )

    return problems

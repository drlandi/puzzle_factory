import re
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Level:
    name: str
    text: str
    min_moves: int


def load_levels(directory: Path | None = None) -> list[Level]:
    if directory is None:
        directory = Path(__file__).parent / "level_data"

    index_file = directory / "index.txt"
    if not index_file.exists():
        return []

    levels: list[Level] = []
    seen_names: set[str] = set()

    for line in index_file.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue

        parts = line.split()
        if len(parts) != 2:
            raise ValueError("Invalid index format")

        name, min_moves_str = parts
        if not re.fullmatch(r"[a-z0-9_]+", name):
            raise ValueError("Invalid level name")
        if not re.fullmatch(r"[0-9]+", min_moves_str):
            raise ValueError("Invalid min_moves format")

        min_moves = int(min_moves_str)
        if min_moves < 1:
            raise ValueError("min_moves must be >= 1")
        if name in seen_names:
            raise ValueError("Duplicate level name")

        txt_path = directory / f"{name}.txt"
        if not txt_path.exists():
            raise ValueError("Level file missing")

        levels.append(Level(name, txt_path.read_text(encoding="utf-8").rstrip("\n"), min_moves))
        seen_names.add(name)

    for path in directory.glob("*.txt"):
        if path.stem not in seen_names:
            raise ValueError("File not in index")

    return levels


def check_levels(levels: list[Level], max_states: int = 200_000) -> list[str]:
    from games.sokoban.solver import solve

    problems = []
    for lv in levels:
        try:
            sol = solve(lv.text, max_states=max_states)
        except RuntimeError as e:
            if "search limit" in str(e).lower():
                problems.append(f"{lv.name}: search limit")
            else:
                problems.append(f"{lv.name}: {e}")
            continue
        except ValueError as e:
            problems.append(f"{lv.name}: {e}")
            continue

        if sol is None:
            problems.append(f"{lv.name}: unsolvable")
        elif len(sol.moves) == 0:
            problems.append(f"{lv.name}: already won")
        elif len(sol.moves) != lv.min_moves:
            problems.append(f"{lv.name}: min_moves mismatch")
    return problems

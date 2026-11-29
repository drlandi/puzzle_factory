"""The benchmark's own tests are tested: the reference solutions pass everything, and
deliberately broken variants (mutants) are caught by the hidden tests."""

from pathlib import Path

import pytest

from m0.run import M0_DIR, TASKS, run_checker, run_pytest

REFERENCE_FILE = {
    "t1_parse": "parse.py",
    "t2_move": "moves.py",
    "t3_undo": "undo.py",
    "t4_solver": "solver.py",
    "t5_deadlock": "deadlock.py",
}


def reference_source(task: str) -> str:
    return (M0_DIR / "reference" / REFERENCE_FILE[task]).read_text(encoding="utf-8")


@pytest.mark.parametrize("task", list(TASKS))
def test_reference_passes_visible_and_hidden(task: str) -> None:
    code = reference_source(task)
    for test_name in ("test_visible.py", "test_hidden.py"):
        ok, passed, failed, output = run_pytest(TASKS[task], code, test_name)
        assert ok and failed == 0 and passed > 0, output


@pytest.mark.parametrize("task", list(TASKS))
def test_reference_is_clean_for_ruff_and_mypy(task: str) -> None:
    code = reference_source(task)
    assert run_checker(TASKS[task], code, "ruff") in (True, None)
    assert run_checker(TASKS[task], code, "mypy") in (True, None)


# (task, text to find in the reference, replacement). Each mutant is one realistic mistake.
MUTANTS = [
    ("t1_parse", "if len(players) > 1:", "if False:"),
    ("t1_parse", 'lines = text.split("\\n")', 'lines = [x.strip() for x in text.split("\\n")]'),
    ("t1_parse", "players.append((r, c))", "players.append((c, r))"),
    ("t1_parse", 'if ch in ".*+":', 'if ch in ".+":'),
    ("t1_parse", "max(len(line) for line in lines)", "min(len(line) for line in lines)"),
    ("t1_parse", 'raise LevelError("empty")', 'raise LevelError("no_player")'),
    ("t1_parse", "if ch not in _VALID:", "if ch not in _VALID and ch != '\\r':"),
    ("t2_move", "or beyond in boxes", ""),
    ("t2_move", "not _inside(state, beyond) or ", ""),
    ("t2_move", '"U": (-1, 0), "D": (1, 0)', '"U": (1, 0), "D": (-1, 0)'),
    ("t2_move", "return all(box in state.goals for box in state.boxes)",
     "return any(box in state.goals for box in state.boxes)"),
    ("t2_move", "        return None\n    boxes", "        return state\n    boxes"),
    ("t2_move", "if not _inside(state, target) or target in state.walls:", "if target in state.walls:"),
    ("t2_move", "if move not in _DELTAS:", "if move.upper() not in _DELTAS:"),
    ("t3_undo", "self._state = self._history.pop()", "self._state = self._history[-1]"),
    ("t3_undo", "        if new is None:\n            return False\n",
     "        if new is None:\n            self._history.append(self._state)\n            return False\n"),
    ("t3_undo", "        self._history.append(self._state)\n        self._state = new\n        return True",
     "        self._history.append(new)\n        self._state = new\n        return True"),
    ("t3_undo", "        if new is None:\n            return False\n", "        if new is None:\n            return True\n"),
    ("t3_undo", "        self._history: list[State] = []\n", "        self._history = SHARED\n"),
]  # fmt: skip


# Mistakes that need several edits at once: (task, [(find, replace), ...])
MULTI_MUTANTS = [
    # remembers only where the player has been, not where the boxes are
    ("t4_solver", [("seen = {state}", "seen = {state.player}"),
                   ("following in seen", "following.player in seen"),
                   ("seen.add(following)", "seen.add(following.player)")]),
    # gives up after 10 moves
    ("t4_solver", [("current, path = queue.popleft()",
                    "current, path = queue.popleft()\n        if len(path) > 10:\n            continue")]),
    # depth-first instead of breadth-first: finds a solution, not a shortest one
    ("t4_solver", [("queue.popleft()", "queue.pop()")]),
    # says "already solved" is unsolvable
    ("t4_solver", [('return ""', "return None")]),
    # says "unsolvable" is solved
    ("t4_solver", [("    return None\n", '    return ""\n')]),
    # forgets the shortcut for an already solved level
    ("t4_solver", [('    if is_won(state):\n        return ""\n', "")]),
    # ignores where the player must stand
    ("t5_deadlock", [("if ahead in alive and behind in floor:", "if ahead in alive:")]),
    # only horizontal pushes
    ("t5_deadlock", [("_DIRECTIONS = [(-1, 0), (1, 0), (0, -1), (0, 1)]", "_DIRECTIONS = [(0, -1), (0, 1)]")]),
    # goals are not alive
    ("t5_deadlock", [("alive = set(state.goals)", "alive = set()")]),
    # "any box" becomes "all boxes"
    ("t5_deadlock", [("return any(box in dead for box in state.boxes)", "return all(box in dead for box in state.boxes)")]),
    # walls counted as floor
    ("t5_deadlock", [("if (r, c) not in state.walls", "if True")]),
    # outside of the grid treated as floor behind the box
    ("t5_deadlock", [("behind in floor", "behind not in state.walls")]),
]  # fmt: skip


@pytest.mark.parametrize(("task", "edits"), MULTI_MUTANTS)
def test_hidden_tests_catch_multi_edit_mistake(task: str, edits: list[tuple[str, str]]) -> None:
    code = reference_source(task)
    for old, new in edits:
        assert old in code, f"mutant is stale: {old!r}"
        code = code.replace(old, new, 1)
    ok, _passed, failed, output = run_pytest(TASKS[task], code, "test_hidden.py")
    assert not ok and failed > 0, f"hidden tests did not notice: {edits}\n{output[-500:]}"


@pytest.mark.parametrize(("task", "old", "new"), MUTANTS)
def test_hidden_tests_catch_this_mistake(task: str, old: str, new: str) -> None:
    code = reference_source(task)
    assert old in code, f"mutant is stale: {old!r}"
    broken = code.replace(old, new, 1)
    if "SHARED" in new:
        broken = broken.replace("class Game:", "SHARED: list[State] = []\n\n\nclass Game:", 1)
    ok, _passed, failed, output = run_pytest(TASKS[task], broken, "test_hidden.py")
    assert not ok and failed > 0, f"hidden tests did not notice: {new!r}\n{output[-500:]}"


def test_task_files_exist() -> None:
    for name in TASKS:
        for file in ("task.md", "test_visible.py", "test_hidden.py"):
            assert (M0_DIR / "tasks" / name / file).is_file()
    assert isinstance(M0_DIR, Path)

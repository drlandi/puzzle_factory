"""Tests for the playable Session, including exact (golden) frames. Human-approved by merging.

Skipped until games/sokoban/session.py exists.
"""

import pytest

pytest.importorskip("games.sokoban.session")

from games.sokoban.levels import Level
from games.sokoban.session import Session

PUSH = Level("first_push", "#####\n#@$.#\n#####", 1)
WALK = Level("long_corridor", "#######\n#@ $ .#\n#######", 3)
KEY_FOR_MOVE = str.maketrans("UDLR", "wsad")
KEYS = "Keys: wasd/arrows move, u undo, r restart, q quit"


def press(session: Session, keys: str) -> None:
    for key in keys:
        session.handle_key(key)


def test_empty_level_list_is_refused() -> None:
    with pytest.raises(ValueError):
        Session([])


def test_first_frame_is_exact() -> None:
    assert Session([PUSH, WALK]).frame() == (
        "Sokoban - level 1/2: first_push\n"
        "#####\n#@$.#\n#####\n"
        "Moves: 0  Pushes: 0  Best: 1\n"
        "\n" + KEYS
    )


def test_initial_attributes() -> None:
    s = Session([PUSH, WALK])
    assert (s.level_index, s.moves, s.pushes, s.done) == (0, 0, 0, False)


def test_walk_counts_a_move_but_not_a_push() -> None:
    s = Session([WALK])
    s.handle_key("d")
    assert (s.moves, s.pushes) == (1, 0)
    assert s.frame().split("\n")[1:4] == ["#######", "# @$ .#", "#######"]


def test_arrows_work_like_wasd() -> None:
    a, b = Session([WALK]), Session([WALK])
    a.handle_key("d")
    b.handle_key("RIGHT")
    assert a.state == b.state and a.moves == b.moves == 1
    b.handle_key("LEFT")
    assert b.state == Session([WALK]).state and b.moves == 2


def test_illegal_moves_change_nothing() -> None:
    s = Session([WALK])
    press(s, "wsa")  # wall above, wall below, wall to the left
    assert (s.moves, s.pushes) == (0, 0)
    assert s.state == Session([WALK]).state


def test_unknown_keys_are_ignored() -> None:
    s = Session([WALK])
    press(s, "xyz?")
    s.handle_key("ESC")
    assert (s.moves, s.pushes, s.done) == (0, 0, False)


def test_push_and_win_frame_is_exact() -> None:
    s = Session([PUSH, WALK])
    s.handle_key("d")
    assert (s.moves, s.pushes) == (1, 1)
    assert s.frame() == (
        "Sokoban - level 1/2: first_push\n"
        "#####\n# @*#\n#####\n"
        "Moves: 1  Pushes: 1  Best: 1\n"
        "Solved! Press n for the next level.\n" + KEYS
    )


def test_last_level_win_message() -> None:
    s = Session([PUSH])
    s.handle_key("d")
    assert s.frame().split("\n")[-2] == "Solved the last level! Press n to finish."


def test_moves_are_ignored_after_the_win() -> None:
    s = Session([PUSH])
    press(s, "dad")
    assert (s.moves, s.pushes) == (1, 1)


def test_undo_restores_state_and_counters() -> None:
    s = Session([WALK])
    start = s.state
    press(s, "dd")  # walk, then push
    assert (s.moves, s.pushes) == (2, 1)
    s.handle_key("u")
    assert (s.moves, s.pushes) == (1, 0)
    s.handle_key("u")
    assert (s.moves, s.pushes) == (0, 0) and s.state == start


def test_undo_with_nothing_to_undo_does_nothing() -> None:
    s = Session([WALK])
    s.handle_key("u")
    assert (s.moves, s.pushes) == (0, 0)


def test_undo_does_not_count_ignored_moves() -> None:
    s = Session([WALK])
    press(s, "dw")  # one real move, one ignored
    s.handle_key("u")
    assert s.state == Session([WALK]).state and s.moves == 0


def test_restart_resets_level_counters_and_history() -> None:
    s = Session([WALK])
    press(s, "dd")
    s.handle_key("r")
    assert s.state == Session([WALK]).state and (s.moves, s.pushes) == (0, 0)
    s.handle_key("u")  # history is gone, so nothing to undo
    assert s.moves == 0


def test_n_does_nothing_before_the_level_is_won() -> None:
    s = Session([PUSH, WALK])
    s.handle_key("n")
    assert s.level_index == 0 and not s.done


def test_n_after_win_goes_to_next_level_with_fresh_counters() -> None:
    s = Session([PUSH, WALK])
    press(s, "dn")
    assert s.level_index == 1 and (s.moves, s.pushes) == (0, 0) and not s.done
    assert s.frame().split("\n")[0] == "Sokoban - level 2/2: long_corridor"
    assert s.frame().split("\n")[-3] == "Moves: 0  Pushes: 0  Best: 3"


def test_n_on_the_last_won_level_finishes() -> None:
    s = Session([PUSH])
    press(s, "dn")
    assert s.done


def test_q_quits_and_later_keys_are_ignored() -> None:
    s = Session([WALK])
    press(s, "qd")
    assert s.done and s.moves == 0


def test_whole_play_through_a_level_with_a_real_pack() -> None:
    from games.sokoban.levels import load_levels
    from games.sokoban.solver import solve

    levels = load_levels()[:4]
    s = Session(levels)
    for level in levels:
        solution = solve(level.text)
        assert solution is not None
        press(s, solution.moves.translate(KEY_FOR_MOVE))
        assert s.moves == level.min_moves
        s.handle_key("n")
    assert s.done

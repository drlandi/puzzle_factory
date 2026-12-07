"""Tests for the sliding puzzle terminal session. Skipped until session.py exists."""

import pytest

pytest.importorskip("games.sliding_puzzle.session")

from games.sliding_puzzle.levels import Level
from games.sliding_puzzle.session import Session

KEYS = "Keys: wasd/arrows slide a tile, u undo, r restart, q quit"
ONE = Level("one", "1 2\n. 3", 1)  # the empty cell must move R: tile 3 slides left ("a")
TWO = Level("two", "1 .\n3 2", 1)  # the empty cell must move D: tile 2 slides up ("w")


def test_empty_pack_is_refused() -> None:
    with pytest.raises(ValueError):
        Session([])


def test_first_frame_is_exact() -> None:
    assert Session([ONE, TWO]).frame() == (
        "Sliding puzzle - level 1/2: one\n  1  2\n  .  3\nMoves: 0  Best: 1\n\n" + KEYS
    )


def test_attributes_at_start() -> None:
    s = Session([ONE, TWO])
    assert (s.level_index, s.moves, s.done) == (0, 0, False)
    assert s.state.tiles == (1, 2, 0, 3)


def test_the_key_names_the_direction_the_tile_slides() -> None:
    # empty cell at the centre of a 3x3; neighbours 2 (above), 4 (left), 6 (right), 8 (below)
    level = Level("c", "1 2 3\n4 . 6\n7 8 5", 1)
    expected = {
        "w": (1, 2, 3, 4, 8, 6, 7, 0, 5),  # tile below (8) slides up
        "UP": (1, 2, 3, 4, 8, 6, 7, 0, 5),
        "s": (1, 0, 3, 4, 2, 6, 7, 8, 5),  # tile above (2) slides down
        "DOWN": (1, 0, 3, 4, 2, 6, 7, 8, 5),
        "a": (1, 2, 3, 4, 6, 0, 7, 8, 5),  # tile on the right (6) slides left
        "LEFT": (1, 2, 3, 4, 6, 0, 7, 8, 5),
        "d": (1, 2, 3, 0, 4, 6, 7, 8, 5),  # tile on the left (4) slides right
        "RIGHT": (1, 2, 3, 0, 4, 6, 7, 8, 5),
    }
    for key, tiles in expected.items():
        s = Session([level])
        s.handle_key(key)
        assert s.state.tiles == tiles, key
        assert s.moves == 1, key


def test_impossible_slides_are_ignored_and_not_counted() -> None:
    s = Session([Level("c", "1 2\n3 .", 1)])  # empty cell bottom-right
    before = s.state
    s.handle_key("w")  # tile below the empty cell: none
    s.handle_key("a")  # tile to the right: none
    s.handle_key("UP")
    s.handle_key("LEFT")
    assert s.state == before and s.moves == 0


def test_unknown_keys_are_ignored() -> None:
    s = Session([ONE])
    before = s.frame()
    for key in ["x", "W", "A", "", "ESC", "ENTER", "ww", "TAB"]:
        s.handle_key(key)
    assert s.frame() == before and not s.done


def test_solving_the_level_shows_the_status_and_blocks_slides() -> None:
    s = Session([ONE, TWO])
    s.handle_key("a")
    assert s.frame() == (
        "Sliding puzzle - level 1/2: one\n  1  2\n  3  .\nMoves: 1  Best: 1\nSolved! Press n for the next level.\n"
        + KEYS
    )
    s.handle_key("d")  # would slide a tile back, but the level is solved
    assert s.moves == 1 and s.state.tiles == (1, 2, 3, 0)


def test_n_does_nothing_before_the_level_is_solved() -> None:
    s = Session([ONE, TWO])
    s.handle_key("n")
    assert s.level_index == 0 and not s.done


def test_next_level_resets_the_counters() -> None:
    s = Session([ONE, TWO])
    s.handle_key("a")
    s.handle_key("n")
    assert s.level_index == 1 and s.moves == 0 and not s.done
    assert s.frame().startswith("Sliding puzzle - level 2/2: two\n  1  .\n  3  2\n")
    s.handle_key("u")  # history was cleared
    assert s.moves == 0 and s.state.tiles == (1, 0, 3, 2)


def test_last_level_status_and_finish() -> None:
    s = Session([ONE])
    s.handle_key("a")
    assert "Solved the last level! Press n to finish." in s.frame().split("\n")
    s.handle_key("n")
    assert s.done


def test_undo_restores_state_and_count() -> None:
    level = Level("c", "1 2 3\n4 . 6\n7 8 5", 1)
    s = Session([level])
    s.handle_key("w")
    s.handle_key("a")
    assert s.moves == 2
    s.handle_key("u")
    assert s.moves == 1 and s.state.tiles == (1, 2, 3, 4, 8, 6, 7, 0, 5)
    s.handle_key("u")
    assert s.moves == 0 and s.state.tiles == (1, 2, 3, 4, 0, 6, 7, 8, 5)
    s.handle_key("u")
    assert s.moves == 0 and s.state.tiles == (1, 2, 3, 4, 0, 6, 7, 8, 5)


def test_undo_works_after_the_level_is_solved() -> None:
    s = Session([ONE])
    s.handle_key("a")
    s.handle_key("u")
    assert s.moves == 0 and s.state.tiles == (1, 2, 0, 3) and s.frame().split("\n")[4] == ""


def test_ignored_slides_leave_nothing_to_undo() -> None:
    s = Session([Level("c", "1 2\n3 .", 1)])
    s.handle_key("w")
    s.handle_key("u")
    assert s.moves == 0 and s.state.tiles == (1, 2, 3, 0)


def test_restart_resets_state_count_and_history() -> None:
    level = Level("c", "1 2 3\n4 . 6\n7 8 5", 1)
    s = Session([level])
    s.handle_key("w")
    s.handle_key("a")
    s.handle_key("r")
    assert s.moves == 0 and s.state.tiles == (1, 2, 3, 4, 0, 6, 7, 8, 5)
    s.handle_key("u")
    assert s.moves == 0 and s.state.tiles == (1, 2, 3, 4, 0, 6, 7, 8, 5)


def test_restart_after_solving() -> None:
    s = Session([ONE])
    s.handle_key("a")
    s.handle_key("r")
    assert s.moves == 0 and s.state.tiles == (1, 2, 0, 3) and not s.done


def test_quit_sets_done_and_everything_after_is_ignored() -> None:
    s = Session([ONE, TWO])
    s.handle_key("q")
    assert s.done
    frame = s.frame()
    for key in ["a", "w", "u", "r", "n"]:
        s.handle_key(key)
    assert s.frame() == frame and s.done and s.moves == 0


def test_done_after_finishing_ignores_keys() -> None:
    s = Session([ONE])
    s.handle_key("a")
    s.handle_key("n")
    s.handle_key("u")
    s.handle_key("r")
    assert s.done and s.moves == 1


def test_frame_aligns_two_digit_tiles_in_three_characters() -> None:
    level = Level("big", "1 2 3 4\n5 6 7 8\n9 10 11 12\n13 14 . 15", 1)
    assert Session([level]).frame() == (
        "Sliding puzzle - level 1/1: big\n  1  2  3  4\n  5  6  7  8\n  9 10 11 12\n 13 14  . 15\n"
        "Moves: 0  Best: 1\n\n" + KEYS
    )


def test_frame_has_no_trailing_newline_and_updates_after_moves() -> None:
    s = Session([Level("c", "1 2 3\n4 . 6\n7 8 5", 3)])
    s.handle_key("w")
    s.handle_key("s")
    s.handle_key("a")
    frame = s.frame()
    assert not frame.endswith("\n")
    assert frame.split("\n")[4] == "Moves: 3  Best: 3"

"""Tests for the math grid terminal session. Skipped until session.py exists."""

import pytest

pytest.importorskip("games.math_grid.session")

from games.math_grid.levels import Level
from games.math_grid.session import Session

KEYS = "Keys: w/s a/d or arrows move, + - * set, x clear, u undo, r restart, q quit"
TEXT_ONE = "1 2 3 4\n1 2 4 -2\n1 2 3 7\n4 3 2 -2"
ONE = Level("one", TEXT_ONE, 6)
TEXT_TWO = "4 3 2 1\n1 2 3 6\n2 3 4 10\n3 2 1 -1"
TWO = Level("two", TEXT_TWO, 6)

# winning key script for ONE, cursor starting at row 0 slot 0
WIN_ONE = ["*", "RIGHT", "-", "DOWN", "LEFT", "+", "RIGHT", "*", "DOWN", "LEFT", "-", "RIGHT", "*"]


def number_row(numbers: tuple[int, ...]) -> str:
    return "".join(f"{n:^5}" for n in numbers)


def frame_lines(s: Session) -> list[str]:
    return s.frame().split("\n")


def press(s: Session, keys: list[str]) -> None:
    for key in keys:
        s.handle_key(key)


def test_empty_pack_is_refused() -> None:
    with pytest.raises(ValueError):
        Session([])


def test_first_frame_is_exact() -> None:
    expected = "\n".join(
        [
            "Math grid - level 1/2: one",
            number_row((1, 2, 3, 4)),
            "  1  > _ <  2  [ _ ]  4  = -2",
            "  1  [ _ ]  2  [ _ ]  3  =  7",
            "  4  [ _ ]  3  [ _ ]  2  = -2",
            "Moves: 0  Best: 6",
            "",
            KEYS,
        ]
    )
    assert Session([ONE, TWO]).frame() == expected


def test_frame_lines_formatting_pieces() -> None:
    s = Session([ONE])
    lines = frame_lines(s)
    assert lines[1] == number_row((1, 2, 3, 4))
    assert lines[2] == ("  1  " + "> _ <" + "  2  " + "[ _ ]" + "  4  " + "=" + " -2  ").rstrip()
    assert not s.frame().endswith("\n")
    assert len(lines) == 8


def test_attributes_at_start() -> None:
    s = Session([ONE, TWO])
    assert (s.level_index, s.moves, s.done) == (0, 0, False)
    assert (s.cursor_row, s.cursor_slot) == (0, 0)
    assert s.state.ops == (("", ""), ("", ""), ("", ""))


def test_cursor_movement_and_clamping() -> None:
    s = Session([ONE])
    s.handle_key("UP")
    s.handle_key("w")
    assert s.cursor_row == 0
    s.handle_key("DOWN")
    assert s.cursor_row == 1
    s.handle_key("s")
    assert s.cursor_row == 2
    s.handle_key("DOWN")
    s.handle_key("s")
    assert s.cursor_row == 2
    s.handle_key("UP")
    assert s.cursor_row == 1
    s.handle_key("w")
    assert s.cursor_row == 0
    s.handle_key("RIGHT")
    assert s.cursor_slot == 1
    s.handle_key("d")
    assert s.cursor_slot == 1
    s.handle_key("LEFT")
    assert s.cursor_slot == 0
    s.handle_key("RIGHT")
    s.handle_key("a")
    assert s.cursor_slot == 0
    assert s.moves == 0


def test_cursor_is_drawn_on_the_right_cell() -> None:
    s = Session([ONE])
    press(s, ["DOWN", "RIGHT"])
    lines = frame_lines(s)
    assert lines[2] == "  1  [ _ ]  2  [ _ ]  4  = -2"
    assert lines[3] == "  1  [ _ ]  2  > _ <  3  =  7"
    press(s, ["DOWN", "LEFT"])
    lines = frame_lines(s)
    assert lines[4] == "  4  > _ <  3  [ _ ]  2  = -2"


def test_setting_operators_counts_moves_and_does_not_move_cursor() -> None:
    s = Session([ONE])
    s.handle_key("+")
    assert s.state.ops[0] == ("+", "") and s.moves == 1
    assert (s.cursor_row, s.cursor_slot) == (0, 0)
    s.handle_key("-")
    assert s.state.ops[0] == ("-", "") and s.moves == 2
    s.handle_key("*")
    assert s.state.ops[0] == ("*", "") and s.moves == 3
    assert frame_lines(s)[2] == "  1  > * <  2  [ _ ]  4  = -2"
    assert frame_lines(s)[5] == "Moves: 3  Best: 6"


def test_setting_same_operator_is_ignored_and_not_counted() -> None:
    s = Session([ONE])
    s.handle_key("+")
    s.handle_key("+")
    assert s.moves == 1
    s.handle_key("u")
    assert s.moves == 0 and s.state.ops[0] == ("", "")
    s.handle_key("u")
    assert s.moves == 0


def test_setting_in_every_cell() -> None:
    s = Session([ONE])
    press(s, ["+", "RIGHT", "-", "DOWN", "*", "LEFT", "+", "DOWN", "-", "RIGHT", "*"])
    assert s.state.ops == (("+", "-"), ("+", "*"), ("-", "*"))
    assert s.moves == 6


def test_clear_operator() -> None:
    s = Session([ONE])
    press(s, ["+", "x"])
    assert s.state.ops[0] == ("", "") and s.moves == 2
    assert frame_lines(s)[2].startswith("  1  > _ <")


def test_clear_empty_cell_is_ignored() -> None:
    s = Session([ONE])
    s.handle_key("x")
    assert s.moves == 0 and s.state.ops[0] == ("", "")
    s.handle_key("u")
    assert s.moves == 0


def test_clear_is_undoable() -> None:
    s = Session([ONE])
    press(s, ["*", "x"])
    s.handle_key("u")
    assert s.state.ops[0] == ("*", "") and s.moves == 1
    s.handle_key("u")
    assert s.state.ops[0] == ("", "") and s.moves == 0


def test_unknown_keys_are_ignored() -> None:
    s = Session([ONE])
    before = s.frame()
    for key in ["W", "A", "S", "D", "X", "U", "R", "Q", "N", "/", "", "ESC", "ENTER", "++", "1", "TAB"]:
        s.handle_key(key)
    assert s.frame() == before and not s.done and s.moves == 0


def test_undo_restores_previous_operators_in_order() -> None:
    s = Session([ONE])
    press(s, ["+", "RIGHT", "-", "DOWN", "*"])
    assert s.moves == 3
    s.handle_key("u")
    assert s.state.ops == (("+", "-"), ("", ""), ("", "")) and s.moves == 2
    s.handle_key("u")
    assert s.state.ops == (("+", ""), ("", ""), ("", "")) and s.moves == 1
    s.handle_key("u")
    assert s.state.ops == (("", ""), ("", ""), ("", "")) and s.moves == 0


def test_undo_does_not_move_cursor() -> None:
    s = Session([ONE])
    press(s, ["+", "DOWN", "RIGHT", "*"])
    s.handle_key("u")
    assert (s.cursor_row, s.cursor_slot) == (1, 1)


def test_solving_shows_status_and_blocks_edits() -> None:
    s = Session([ONE, TWO])
    press(s, WIN_ONE)
    assert s.state.ops == (("*", "-"), ("+", "*"), ("-", "*"))
    assert s.moves == 6
    lines = frame_lines(s)
    assert lines[5] == "Moves: 6  Best: 6"
    assert lines[6] == "Solved! Press n for the next level."
    assert lines[7] == KEYS
    for key in ["+", "-", "*", "x"]:
        s.handle_key(key)
    assert s.moves == 6 and s.state.ops == (("*", "-"), ("+", "*"), ("-", "*"))


def test_cursor_still_moves_when_solved() -> None:
    s = Session([ONE, TWO])
    press(s, WIN_ONE)
    press(s, ["UP", "LEFT"])
    assert (s.cursor_row, s.cursor_slot) == (1, 0)
    assert s.moves == 6


def test_undo_works_after_solved() -> None:
    s = Session([ONE])
    press(s, WIN_ONE)
    s.handle_key("u")
    assert s.moves == 5 and s.state.ops[2] == ("-", "")
    assert frame_lines(s)[6] == ""
    s.handle_key("*")
    assert frame_lines(s)[6] == "Solved the last level! Press n to finish."


def test_n_does_nothing_before_solved() -> None:
    s = Session([ONE, TWO])
    s.handle_key("n")
    assert s.level_index == 0 and not s.done


def test_next_level_resets_everything() -> None:
    s = Session([ONE, TWO])
    press(s, WIN_ONE)
    s.handle_key("n")
    assert s.level_index == 1 and s.moves == 0 and not s.done
    assert (s.cursor_row, s.cursor_slot) == (0, 0)
    assert s.state.ops == (("", ""), ("", ""), ("", ""))
    lines = frame_lines(s)
    assert lines[0] == "Math grid - level 2/2: two"
    assert lines[1] == number_row((4, 3, 2, 1))
    s.handle_key("u")
    assert s.moves == 0


def test_last_level_status_and_finish() -> None:
    s = Session([ONE])
    press(s, WIN_ONE)
    assert frame_lines(s)[6] == "Solved the last level! Press n to finish."
    s.handle_key("n")
    assert s.done


def test_restart_resets_state_cursor_count_and_history() -> None:
    s = Session([ONE])
    press(s, ["+", "DOWN", "RIGHT", "*"])
    s.handle_key("r")
    assert s.moves == 0 and s.state.ops == (("", ""), ("", ""), ("", ""))
    assert (s.cursor_row, s.cursor_slot) == (0, 0)
    s.handle_key("u")
    assert s.moves == 0 and s.state.ops == (("", ""), ("", ""), ("", ""))


def test_restart_after_solved() -> None:
    s = Session([ONE])
    press(s, WIN_ONE)
    s.handle_key("r")
    assert s.moves == 0 and not s.done
    assert frame_lines(s)[6] == ""
    s.handle_key("+")
    assert s.moves == 1


def test_quit_sets_done_and_everything_after_is_ignored() -> None:
    s = Session([ONE, TWO])
    s.handle_key("q")
    assert s.done
    frame = s.frame()
    for key in ["+", "-", "*", "x", "u", "r", "n", "DOWN", "RIGHT", "w", "d"]:
        s.handle_key(key)
    assert s.frame() == frame and s.done and s.moves == 0
    assert (s.cursor_row, s.cursor_slot) == (0, 0)


def test_done_after_finishing_ignores_keys() -> None:
    s = Session([ONE])
    press(s, WIN_ONE)
    s.handle_key("n")
    for key in ["u", "r", "x", "+"]:
        s.handle_key(key)
    assert s.done and s.moves == 6


def test_frame_header_counts_levels() -> None:
    s = Session([ONE, TWO, ONE])
    assert frame_lines(s)[0] == "Math grid - level 1/3: one"


def test_frame_negative_and_wide_targets_are_rstripped() -> None:
    level = Level("w", "1 2 3 4\n1 2 3 -99\n2 3 4 24\n3 2 1 0", 6)
    lines = frame_lines(Session([level]))
    assert lines[2] == "  1  > _ <  2  [ _ ]  3  = -99"
    assert lines[3] == "  2  [ _ ]  3  [ _ ]  4  = 24"
    assert lines[4] == "  3  [ _ ]  2  [ _ ]  1  =  0"
    for line in lines[2:5]:
        assert line == line.rstrip()


def test_frame_shows_set_operators_in_the_rows() -> None:
    s = Session([ONE])
    press(s, ["+", "RIGHT", "*", "DOWN", "-"])
    lines = frame_lines(s)
    assert lines[2] == "  1  [ + ]  2  [ * ]  4  = -2"
    assert lines[3] == "  1  [ _ ]  2  > - <  3  =  7"

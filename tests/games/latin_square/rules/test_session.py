"""Tests for the Latin square terminal session. Skipped until session.py exists."""

import pytest

pytest.importorskip("games.latin_square.session")

from games.latin_square.levels import Level
from games.latin_square.session import Session

KEYS = "Keys: wasd/arrows move, 1-4 write, u undo, r restart, q quit"
ONE = Level("one", "123.\n3412\n2143\n4321", 1)
TWO = Level("two", "1234\n3412\n2143\n432.", 1)
BIG = Level("big", "1...\n..3.\n.4..\n...2", 12)


def lines(session: Session) -> list[str]:
    return session.frame().split("\n")


def test_empty_pack_is_refused() -> None:
    with pytest.raises(ValueError):
        Session([])


def test_first_frame_is_exact() -> None:
    assert Session([ONE, TWO]).frame() == (
        "Latin square - level 1/2: one\n"
        "[1] 2  3  . \n"
        " 3  4  1  2 \n"
        " 2  1  4  3 \n"
        " 4  3  2  1 \n"
        "Moves: 0  Best: 1\n"
        "\n" + KEYS
    )


def test_attributes_at_start() -> None:
    s = Session([ONE, TWO])
    assert (s.level_index, s.moves, s.done, s.cursor) == (0, 0, False, 0)
    assert s.state.cells == (1, 2, 3, 0, 3, 4, 1, 2, 2, 1, 4, 3, 4, 3, 2, 1)


def test_cursor_moves_in_all_directions() -> None:
    for key, start_moves, expected in [
        ("DOWN", ["RIGHT"], 5),
        ("s", ["RIGHT"], 5),
        ("RIGHT", [], 1),
        ("d", [], 1),
    ]:
        s = Session([BIG])
        for k in start_moves:
            s.handle_key(k)
        s.handle_key(key)
        assert s.cursor == expected, key
    s = Session([BIG])
    for k in ["DOWN", "DOWN", "RIGHT", "RIGHT", "RIGHT"]:
        s.handle_key(k)
    assert s.cursor == 11
    s.handle_key("UP")
    assert s.cursor == 7
    s.handle_key("w")
    assert s.cursor == 3
    s.handle_key("LEFT")
    assert s.cursor == 2
    s.handle_key("a")
    assert s.cursor == 1


def test_cursor_does_not_wrap_or_leave_the_board() -> None:
    s = Session([BIG])
    for key in ["UP", "w", "LEFT", "a"]:
        s.handle_key(key)
        assert s.cursor == 0
    for _ in range(6):
        s.handle_key("RIGHT")
    assert s.cursor == 3
    s.handle_key("d")
    assert s.cursor == 3
    for _ in range(6):
        s.handle_key("DOWN")
    assert s.cursor == 15
    s.handle_key("s")
    assert s.cursor == 15
    s.handle_key("RIGHT")
    assert s.cursor == 15


def test_number_keys_write_at_the_cursor() -> None:
    s = Session([BIG])
    s.handle_key("RIGHT")
    s.handle_key("2")
    assert s.state.cells[1] == 2 and s.moves == 1
    s.handle_key("4")
    assert s.state.cells[1] == 4 and s.moves == 2
    assert s.cursor == 1


def test_writing_on_a_given_or_the_same_value_is_ignored() -> None:
    s = Session([BIG])
    before = s.state
    s.handle_key("2")  # cursor 0 is a given
    s.handle_key("1")
    assert s.state == before and s.moves == 0
    s.handle_key("RIGHT")
    s.handle_key("3")
    s.handle_key("3")  # same value again
    assert s.moves == 1
    s.handle_key("u")
    assert s.moves == 0 and s.state == before  # only one entry in the history


def test_unknown_keys_are_ignored() -> None:
    s = Session([BIG])
    before = s.frame()
    for key in ["x", "W", "A", "S", "D", "U", "R", "N", "Q", "0", "5", "", "ESC", "ENTER", "11"]:
        s.handle_key(key)
    assert s.frame() == before and not s.done and s.cursor == 0


def test_frame_marks_the_cursor_and_conflicts() -> None:
    s = Session([BIG])
    s.handle_key("RIGHT")
    s.handle_key("1")  # clashes with the given 1 at cell 0
    s.handle_key("RIGHT")
    assert lines(s) == [
        "Latin square - level 1/1: big",
        "!1 !1 [.] . ",
        " .  .  3  . ",
        " .  4  .  . ",
        " .  .  .  2 ",
        "Moves: 1  Best: 12",
        "Conflicts: 2",
        KEYS,
    ]


def test_cursor_on_a_conflict_cell_shows_the_cursor_mark() -> None:
    s = Session([BIG])
    s.handle_key("RIGHT")
    s.handle_key("1")
    assert lines(s)[1] == "!1 [1] .  . "
    assert lines(s)[6] == "Conflicts: 2"
    s2 = Session([BIG])
    s2.handle_key("RIGHT")
    s2.handle_key("1")
    s2.handle_key("LEFT")
    assert lines(s2)[1] == "[1] !1  .  . "


def test_board_line_examples_from_the_spec() -> None:
    level = Level("ex", "1.3.\n....\n....\n....", 13)
    s = Session([level])
    s.handle_key("RIGHT")
    s.handle_key("2")
    s.handle_key("RIGHT")
    assert lines(s)[1] == " 1  2 [3] . "
    s.handle_key("4")
    s.handle_key("3")  # cell 2 is a given, ignored
    assert lines(s)[1] == " 1  2 [3] . "


def test_conflicts_in_columns_are_flagged() -> None:
    s = Session([BIG])
    s.handle_key("DOWN")
    s.handle_key("1")
    s.handle_key("RIGHT")
    assert lines(s)[1] == "!1  .  .  . "
    assert lines(s)[2] == "!1 [.] 3  . "
    assert lines(s)[6] == "Conflicts: 2"


def test_conflict_count_counts_cells() -> None:
    s = Session([BIG])
    for key in ["RIGHT", "1", "RIGHT", "1", "RIGHT", "1"]:
        s.handle_key(key)
    assert lines(s)[6] == "Conflicts: 4"


def test_status_line_is_empty_without_conflicts() -> None:
    s = Session([BIG])
    s.handle_key("RIGHT")
    s.handle_key("2")
    assert lines(s)[6] == ""
    assert lines(s)[5] == "Moves: 1  Best: 12"


def test_solving_shows_the_status_and_blocks_writes_and_undo() -> None:
    s = Session([ONE, TWO])
    for _ in range(3):
        s.handle_key("RIGHT")
    s.handle_key("4")
    assert s.frame() == (
        "Latin square - level 1/2: one\n"
        " 1  2  3 [4]\n"
        " 3  4  1  2 \n"
        " 2  1  4  3 \n"
        " 4  3  2  1 \n"
        "Moves: 1  Best: 1\n"
        "Solved! Press n for the next level.\n" + KEYS
    )
    s.handle_key("1")
    assert s.moves == 1 and s.state.cells[3] == 4
    s.handle_key("u")
    assert s.moves == 1 and s.state.cells[3] == 4
    s.handle_key("LEFT")
    assert s.cursor == 2  # cursor keys still work


def test_wrong_fill_is_not_solved_and_can_be_fixed() -> None:
    s = Session([ONE])
    for _ in range(3):
        s.handle_key("RIGHT")
    s.handle_key("1")
    assert lines(s)[6] == "Conflicts: 4" or lines(s)[6].startswith("Conflicts:")
    assert not any("Solved" in line for line in lines(s))
    s.handle_key("n")
    assert not s.done and s.level_index == 0
    s.handle_key("4")
    assert any("Solved" in line for line in lines(s))
    assert s.moves == 2


def test_n_does_nothing_before_the_level_is_solved() -> None:
    s = Session([ONE, TWO])
    s.handle_key("n")
    assert s.level_index == 0 and not s.done


def test_next_level_resets_everything() -> None:
    s = Session([ONE, TWO])
    for _ in range(3):
        s.handle_key("RIGHT")
    s.handle_key("4")
    s.handle_key("n")
    assert s.level_index == 1 and s.moves == 0 and s.cursor == 0 and not s.done
    assert s.frame().startswith("Latin square - level 2/2: two\n[1] 2  3  4 \n")
    s.handle_key("u")  # history was cleared
    assert s.moves == 0 and s.state.cells[15] == 0
    assert lines(s)[5] == "Moves: 0  Best: 1"


def test_last_level_status_and_finish() -> None:
    s = Session([ONE])
    for _ in range(3):
        s.handle_key("RIGHT")
    s.handle_key("4")
    assert "Solved the last level! Press n to finish." in lines(s)
    s.handle_key("n")
    assert s.done


def test_undo_restores_state_and_count() -> None:
    s = Session([BIG])
    s.handle_key("RIGHT")
    s.handle_key("2")
    s.handle_key("3")
    assert s.moves == 2 and s.state.cells[1] == 3
    s.handle_key("u")
    assert s.moves == 1 and s.state.cells[1] == 2
    s.handle_key("u")
    assert s.moves == 0 and s.state.cells[1] == 0
    s.handle_key("u")
    assert s.moves == 0 and s.state.cells[1] == 0
    assert s.cursor == 1  # undo does not move the cursor


def test_ignored_writes_leave_nothing_to_undo() -> None:
    s = Session([BIG])
    s.handle_key("2")  # on a given
    s.handle_key("u")
    assert s.moves == 0 and s.state.cells[0] == 1


def test_restart_resets_state_count_history_and_cursor() -> None:
    s = Session([BIG])
    s.handle_key("RIGHT")
    s.handle_key("2")
    s.handle_key("DOWN")
    s.handle_key("r")
    assert s.moves == 0 and s.cursor == 0 and s.state.cells[1] == 0
    s.handle_key("u")
    assert s.moves == 0 and s.state.cells[1] == 0


def test_restart_after_solving() -> None:
    s = Session([ONE])
    for _ in range(3):
        s.handle_key("RIGHT")
    s.handle_key("4")
    s.handle_key("r")
    assert s.moves == 0 and s.cursor == 0 and s.state.cells[3] == 0 and not s.done
    assert lines(s)[6] == ""


def test_quit_sets_done_and_everything_after_is_ignored() -> None:
    s = Session([ONE, TWO])
    s.handle_key("q")
    assert s.done
    frame = s.frame()
    for key in ["RIGHT", "1", "u", "r", "n", "s"]:
        s.handle_key(key)
    assert s.frame() == frame and s.done and s.moves == 0 and s.cursor == 0


def test_done_after_finishing_ignores_keys() -> None:
    s = Session([ONE])
    for _ in range(3):
        s.handle_key("RIGHT")
    s.handle_key("4")
    s.handle_key("n")
    s.handle_key("u")
    s.handle_key("r")
    s.handle_key("LEFT")
    assert s.done and s.moves == 1 and s.cursor == 3


def test_frame_has_no_trailing_newline_and_counts_moves() -> None:
    s = Session([BIG])
    s.handle_key("RIGHT")
    s.handle_key("2")
    s.handle_key("3")
    frame = s.frame()
    assert not frame.endswith("\n")
    assert frame.split("\n")[5] == "Moves: 2  Best: 12"
    assert len(frame.split("\n")) == 8


def test_header_shows_level_position() -> None:
    s = Session([ONE, TWO, BIG])
    assert lines(s)[0] == "Latin square - level 1/3: one"
    s.handle_key("RIGHT")
    s.handle_key("RIGHT")
    s.handle_key("RIGHT")
    s.handle_key("4")
    s.handle_key("n")
    assert lines(s)[0] == "Latin square - level 2/3: two"

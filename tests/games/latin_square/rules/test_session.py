"""Tests for the latin square terminal session. Skipped until session.py exists."""

import pytest

pytest.importorskip("games.latin_square.session")

from games.latin_square.levels import Level
from games.latin_square.session import Session

KEYS = "Keys: wasd/arrows move, 1-4 fill, u undo, r restart, q quit"
ONE = Level("one", "1234\n3412\n2143\n432.", 1)
TWO = Level("two", "1234\n3412\n2143\n43.1", 1)


def lines(session: Session) -> list[str]:
    return session.frame().split("\n")


def test_empty_pack_is_refused() -> None:
    with pytest.raises(ValueError):
        Session([])


def test_first_frame_is_exact() -> None:
    assert Session([ONE, TWO]).frame() == (
        "Latin square - level 1/2: one\n"
        "[1] 2  3  4 \n"
        " 3  4  1  2 \n"
        " 2  1  4  3 \n"
        " 4  3  2  . \n"
        "Moves: 0  Best: 1\n"
        "\n" + KEYS
    )


def test_frame_shape() -> None:
    frame = Session([ONE]).frame()
    rows = frame.split("\n")
    assert len(rows) == 8 and not frame.endswith("\n")
    assert all(len(r) == 12 for r in rows[1:5])


def test_attributes_at_start() -> None:
    s = Session([ONE, TWO])
    assert (s.level_index, s.moves, s.done, s.cursor) == (0, 0, False, 0)
    assert s.state.cells[15] == 0


def test_cursor_moves_with_letters_and_arrows() -> None:
    s = Session([Level("e", "....\n....\n....\n....", 16)])
    for key in ["d", "RIGHT"]:
        s.handle_key(key)
    assert s.cursor == 2
    for key in ["s", "DOWN"]:
        s.handle_key(key)
    assert s.cursor == 10
    for key in ["a", "LEFT"]:
        s.handle_key(key)
    assert s.cursor == 8
    for key in ["w", "UP"]:
        s.handle_key(key)
    assert s.cursor == 0


def test_cursor_is_ignored_at_edges() -> None:
    s = Session([Level("e", "....\n....\n....\n....", 16)])
    for key in ["w", "UP", "a", "LEFT"]:
        s.handle_key(key)
    assert s.cursor == 0
    for key in ["d", "d", "d", "d", "RIGHT"]:
        s.handle_key(key)
    assert s.cursor == 3  # no wrap to the next row
    for key in ["s", "s", "s", "s", "DOWN"]:
        s.handle_key(key)
    assert s.cursor == 15
    for key in ["d", "s", "RIGHT", "DOWN"]:
        s.handle_key(key)
    assert s.cursor == 15


def test_cursor_rendering_follows_the_cursor() -> None:
    s = Session([ONE])
    s.handle_key("d")
    s.handle_key("s")
    assert lines(s)[1] == " 1  2  3  4 "
    assert lines(s)[2] == " 3 [4] 1  2 "
    for _ in range(2):
        s.handle_key("s")
    s.handle_key("d")
    assert lines(s)[4] == " 4  3 [2] . "
    s.handle_key("d")
    assert lines(s)[4] == " 4  3  2 [.]"


def test_writing_a_number_updates_state_and_moves() -> None:
    s = Session([Level("e", "....\n....\n....\n....", 16)])
    s.handle_key("3")
    assert s.state.cells[0] == 3 and s.moves == 1
    assert lines(s)[1] == "[3] .  .  . "
    assert lines(s)[5] == "Moves: 1  Best: 16"
    s.handle_key("d")
    s.handle_key("4")
    assert s.state.cells[1] == 4 and s.moves == 2


def test_illegal_writes_are_ignored_and_not_counted() -> None:
    s = Session([Level("a", "1...\n....\n....\n....", 15)])
    before = s.state
    s.handle_key("1")  # fixed cell
    s.handle_key("2")  # fixed cell
    assert s.state == before and s.moves == 0
    s.handle_key("d")
    s.handle_key("1")  # row conflict
    assert s.state == before and s.moves == 0
    s.handle_key("s")
    s.handle_key("a")
    s.handle_key("1")  # column conflict: cursor at index 4, column 0 has the 1
    assert s.state == before and s.moves == 0
    s.handle_key("2")
    assert s.state.cells[4] == 2 and s.moves == 1
    s.handle_key("3")  # cell already filled
    s.handle_key("4")
    assert s.state.cells[4] == 2 and s.moves == 1


def test_unknown_keys_are_ignored() -> None:
    s = Session([ONE])
    before = s.frame()
    for key in [
        "x", "W", "A", "S", "D", "", "ESC", "ENTER", "ww", "TAB", "0", "5", "9", "U", "Q", "R", "N",
    ]:  # fmt: skip
        s.handle_key(key)
    assert s.frame() == before and not s.done


def test_solving_shows_the_status_and_blocks_numbers() -> None:
    s = Session([ONE, TWO])
    for _ in range(3):
        s.handle_key("s")
    for _ in range(3):
        s.handle_key("d")
    s.handle_key("1")
    assert s.frame() == (
        "Latin square - level 1/2: one\n"
        " 1  2  3  4 \n"
        " 3  4  1  2 \n"
        " 2  1  4  3 \n"
        " 4  3  2 [1]\n"
        "Moves: 1  Best: 1\n"
        "Solved! Press n for the next level.\n" + KEYS
    )
    s.handle_key("w")  # cursor keys still work
    assert s.cursor == 11
    s.handle_key("s")
    s.handle_key("2")  # numbers ignored when solved
    assert s.moves == 1 and s.state.cells[15] == 1


def test_n_does_nothing_before_the_level_is_solved() -> None:
    s = Session([ONE, TWO])
    s.handle_key("n")
    assert s.level_index == 0 and not s.done


def solve_one(s: Session, cell: int, value: int) -> None:
    while s.cursor != cell:
        row, col = divmod(s.cursor, 4)
        trow, tcol = divmod(cell, 4)
        if row < trow:
            s.handle_key("s")
        elif row > trow:
            s.handle_key("w")
        elif col < tcol:
            s.handle_key("d")
        else:
            s.handle_key("a")
    s.handle_key(str(value))


def test_next_level_resets_everything() -> None:
    s = Session([ONE, TWO])
    solve_one(s, 15, 1)
    s.handle_key("n")
    assert s.level_index == 1 and s.moves == 0 and s.cursor == 0 and not s.done
    assert lines(s)[0] == "Latin square - level 2/2: two"
    assert lines(s)[4] == " 4  3  .  1 "
    s.handle_key("u")  # history cleared
    assert s.moves == 0 and s.state.cells[14] == 0


def test_last_level_status_and_finish() -> None:
    s = Session([ONE])
    solve_one(s, 15, 1)
    assert lines(s)[6] == "Solved the last level! Press n to finish."
    s.handle_key("n")
    assert s.done


def test_not_stuck_while_moves_exist() -> None:
    s = Session([Level("st", "123.\n...4\n....\n....", 10)])
    assert lines(s)[6] == ""


def test_undo_restores_state_and_count_and_keeps_cursor() -> None:
    s = Session([Level("e", "....\n....\n....\n....", 16)])
    s.handle_key("1")
    s.handle_key("d")
    s.handle_key("2")
    assert s.moves == 2
    s.handle_key("u")
    assert s.moves == 1 and s.state.cells[1] == 0 and s.state.cells[0] == 1
    assert s.cursor == 1
    s.handle_key("u")
    assert s.moves == 0 and s.state.cells[0] == 0 and s.cursor == 1
    s.handle_key("u")
    assert s.moves == 0 and s.state.cells[0] == 0


def test_undo_works_after_the_level_is_solved() -> None:
    s = Session([ONE])
    solve_one(s, 15, 1)
    s.handle_key("u")
    assert s.moves == 0 and s.state.cells[15] == 0 and lines(s)[6] == ""


def test_ignored_writes_leave_nothing_to_undo() -> None:
    s = Session([Level("a", "1...\n....\n....\n....", 15)])
    s.handle_key("2")
    s.handle_key("u")
    assert s.moves == 0 and s.state.cells[0] == 1


def test_restart_resets_state_count_cursor_and_history() -> None:
    s = Session([Level("e", "....\n....\n....\n....", 16)])
    s.handle_key("1")
    s.handle_key("d")
    s.handle_key("s")
    s.handle_key("2")
    s.handle_key("r")
    assert s.moves == 0 and s.cursor == 0 and s.state.cells == (0,) * 16
    s.handle_key("u")
    assert s.moves == 0 and s.state.cells == (0,) * 16


def test_restart_after_solving() -> None:
    s = Session([ONE])
    solve_one(s, 15, 1)
    s.handle_key("r")
    assert s.moves == 0 and s.cursor == 0 and s.state.cells[15] == 0 and not s.done


def test_quit_sets_done_and_everything_after_is_ignored() -> None:
    s = Session([ONE, TWO])
    s.handle_key("q")
    assert s.done
    frame = s.frame()
    for key in ["d", "s", "1", "u", "r", "n"]:
        s.handle_key(key)
    assert s.frame() == frame and s.done and s.moves == 0 and s.cursor == 0


def test_done_after_finishing_ignores_keys() -> None:
    s = Session([ONE])
    solve_one(s, 15, 1)
    s.handle_key("n")
    assert s.done
    s.handle_key("u")
    s.handle_key("r")
    s.handle_key("w")
    assert s.done and s.moves == 1 and s.cursor == 15


def test_clue_cells_look_like_player_cells() -> None:
    s = Session([Level("a", "1...\n....\n....\n....", 15)])
    s.handle_key("d")
    s.handle_key("2")
    assert lines(s)[1] == " 1 [2] .  . "


def test_frame_title_and_best() -> None:
    s = Session([Level("e", "....\n....\n....\n....", 16), ONE])
    assert lines(s)[0] == "Latin square - level 1/2: e"
    assert lines(s)[5] == "Moves: 0  Best: 16"
    assert lines(s)[7] == KEYS

"""Tests for the Lights Out Session, including exact (golden) frames. Human-approved by merging.

Skipped until games/lights_out/session.py exists.
"""

import pytest

pytest.importorskip("games.lights_out.session")

from games.lights_out.levels import Level
from games.lights_out.session import Session

ONE = Level("first_press", "111\n010\n000", 1)  # press (0, 1) to win
KEYS = "Keys: wasd/arrows move cursor, space press, u undo, r restart, q quit"
SOLO = Level("solo", "1", 1)
SOLO2 = Level("solo_two", "1", 1)


def press(session: Session, keys: str) -> None:
    for key in keys:
        session.handle_key(key)


def test_empty_level_list_is_refused() -> None:
    with pytest.raises(ValueError):
        Session([])


def test_first_frame_is_exact() -> None:
    assert Session([ONE, SOLO]).frame() == (
        "Lights Out - level 1/2: first_press\n"
        "[O] O  O \n"
        " .  O  . \n"
        " .  .  . \n"
        "Presses: 0  Best: 1\n"
        "\n" + KEYS
    )


def test_initial_attributes() -> None:
    s = Session([ONE, SOLO])
    assert (s.level_index, s.presses, s.cursor, s.done) == (0, 0, (0, 0), False)
    assert s.state.height == 3 and s.state.width == 3


def test_cursor_moves_and_stops_at_the_edges() -> None:
    s = Session([ONE])
    press(s, "ss")
    assert s.cursor == (2, 0)
    press(s, "s")
    assert s.cursor == (2, 0)
    press(s, "ddd")
    assert s.cursor == (2, 2)
    press(s, "ww")
    assert s.cursor == (0, 2)
    press(s, "w")
    assert s.cursor == (0, 2)
    press(s, "aaa")
    assert s.cursor == (0, 0)


def test_arrows_work_like_wasd() -> None:
    a, b = Session([ONE]), Session([ONE])
    for letter, arrow in zip("sdwa", ["DOWN", "RIGHT", "UP", "LEFT"], strict=True):
        a.handle_key(letter)
        b.handle_key(arrow)
        assert a.cursor == b.cursor


def test_moving_the_cursor_is_not_a_press() -> None:
    s = Session([ONE])
    press(s, "dds")
    assert s.presses == 0 and s.state == Session([ONE]).state


def test_space_presses_the_cell_under_the_cursor() -> None:
    s = Session([ONE])
    press(s, "d ")
    assert s.presses == 1
    assert s.state.lit == frozenset()
    assert s.frame().split("\n")[1:4] == [" . [.] . ", " .  .  . ", " .  .  . "]


def test_cursor_stays_after_a_press() -> None:
    s = Session([SOLO, SOLO2])
    s.handle_key(" ")
    assert s.cursor == (0, 0)


def test_undo_restores_state_and_count_but_not_the_cursor() -> None:
    s = Session([ONE])
    start = s.state
    press(s, "d ")
    press(s, "s")
    assert s.cursor == (1, 1)
    s.handle_key("u")
    assert s.state == start and s.presses == 0 and s.cursor == (1, 1)


def test_undo_with_nothing_to_undo_does_nothing() -> None:
    s = Session([ONE])
    s.handle_key("u")
    assert s.presses == 0 and s.state == Session([ONE]).state


def test_undo_goes_back_one_press_at_a_time() -> None:
    level = Level("big", "111\n111\n111", 1)
    s = Session([level])
    press(s, " d d ")
    assert s.presses == 3
    press(s, "uu")
    assert s.presses == 1
    s.handle_key("u")
    assert s.presses == 0 and s.state == Session([level]).state


def test_restart_resets_everything_including_the_cursor() -> None:
    s = Session([ONE])
    press(s, "ds d ")
    s.handle_key("r")
    assert (s.presses, s.cursor) == (0, (0, 0)) and s.state == Session([ONE]).state
    s.handle_key("u")
    assert s.presses == 0  # history was cleared


def test_winning_shows_the_status_line_and_blocks_presses() -> None:
    s = Session([ONE, SOLO])
    press(s, "d ")
    assert s.frame().split("\n")[-2] == "Solved! Press n for the next level."
    s.handle_key(" ")
    assert s.presses == 1 and s.state.lit == frozenset()


def test_cursor_still_moves_when_the_level_is_won() -> None:
    s = Session([ONE, SOLO])
    press(s, "d ")
    s.handle_key("s")
    assert s.cursor == (1, 1)


def test_undo_after_winning_makes_the_level_playable_again() -> None:
    s = Session([ONE, SOLO])
    press(s, "d u")
    assert s.presses == 0 and "Solved" not in s.frame()


def test_n_does_nothing_before_the_level_is_won() -> None:
    s = Session([ONE, SOLO])
    s.handle_key("n")
    assert s.level_index == 0 and not s.done


def test_n_after_win_goes_to_next_level_with_fresh_counters_and_cursor() -> None:
    s = Session([ONE, SOLO])
    press(s, "d n")
    assert (s.level_index, s.presses, s.cursor, s.done) == (1, 0, (0, 0), False)
    assert s.frame().split("\n")[0] == "Lights Out - level 2/2: solo"
    assert s.frame().split("\n")[-3] == "Presses: 0  Best: 1"


def test_last_level_status_and_n_finishes() -> None:
    s = Session([SOLO])
    s.handle_key(" ")
    assert s.frame().split("\n")[-2] == "Solved the last level! Press n to finish."
    s.handle_key("n")
    assert s.done


def test_q_quits_and_later_keys_are_ignored() -> None:
    s = Session([ONE])
    press(s, "q")
    assert s.done
    press(s, "d ")
    assert s.presses == 0 and s.cursor == (0, 0)


def test_unknown_keys_are_ignored() -> None:
    s = Session([ONE])
    before = (s.state, s.cursor, s.presses, s.done)
    press(s, "xyz12")
    s.handle_key("ESC")
    assert (s.state, s.cursor, s.presses, s.done) == before


def test_frame_marks_the_cursor_cell_on_and_off() -> None:
    s = Session([ONE])
    press(s, "dd")
    lines = s.frame().split("\n")
    assert lines[1] == " O  O [O]"
    s.handle_key("s")
    assert s.frame().split("\n")[2] == " .  O [.]"


def test_frame_always_has_the_same_number_of_lines() -> None:
    s = Session([ONE, SOLO])
    count = len(s.frame().split("\n"))
    press(s, "d ")
    assert len(s.frame().split("\n")) == count


def test_win_requires_all_lights_off() -> None:
    two_lights = Level("two", "11\n11", 1)
    s = Session([two_lights])
    s.handle_key(" ")
    assert "Solved" not in s.frame()

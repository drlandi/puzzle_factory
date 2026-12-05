"""Tests for make_key_reader: like read_key, but a character after ESC is not lost.

Human-approved by merging. Skipped until engine/terminal.py has make_key_reader.
"""

from collections.abc import Callable

import pytest

terminal = pytest.importorskip("engine.terminal")
if not hasattr(terminal, "make_key_reader"):
    pytest.skip("make_key_reader does not exist yet", allow_module_level=True)

make_key_reader = terminal.make_key_reader


def chars(text: str) -> Callable[[], str]:
    items = iter(text)
    return lambda: next(items, "")


def test_plain_keys_and_arrows_as_before() -> None:
    reader = make_key_reader(chars("w\x1b[Ad"))
    assert [reader(), reader(), reader()] == ["w", "UP", "d"]


def test_character_after_a_lone_escape_is_not_lost() -> None:
    reader = make_key_reader(chars("\x1bx"))
    assert reader() == "ESC"
    assert reader() == "x"


def test_a_movement_key_after_escape_still_moves() -> None:
    reader = make_key_reader(chars("\x1bwa"))
    assert [reader(), reader(), reader()] == ["ESC", "w", "a"]


def test_escape_followed_by_an_arrow_sequence() -> None:
    reader = make_key_reader(chars("\x1b\x1b[B"))
    assert reader() == "ESC"
    assert reader() == "DOWN"  # the character after ESC starts a new key


def test_escape_at_end_of_input_then_eof() -> None:
    reader = make_key_reader(chars("\x1b"))
    assert reader() == "ESC"
    with pytest.raises(EOFError):
        reader()


def test_unknown_bracket_sequence_is_one_esc_and_consumed_whole() -> None:
    reader = make_key_reader(chars("\x1b[Zq"))
    assert reader() == "ESC"
    assert reader() == "q"


def test_ctrl_c_character_is_quit_and_eof_raises() -> None:
    reader = make_key_reader(chars("\x03"))
    assert reader() == "q"
    with pytest.raises(EOFError):
        reader()


def test_two_readers_do_not_share_pushed_back_characters() -> None:
    first = make_key_reader(chars("\x1bx"))
    second = make_key_reader(chars("y"))
    assert first() == "ESC"
    assert second() == "y"
    assert first() == "x"

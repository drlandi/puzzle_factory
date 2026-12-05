"""Tests for the generic terminal loop. Human-approved by merging. Skipped until engine/terminal.py exists."""

from collections.abc import Callable

import pytest

pytest.importorskip("engine.terminal")

from engine.terminal import CLEAR, read_key, run


def chars(text: str) -> Callable[[], str]:
    """A read_char that returns the characters of `text`, then "" forever."""
    items = iter(text)
    return lambda: next(items, "")


class Fake:
    def __init__(self, stop_after: int = 99) -> None:
        self.keys: list[str] = []
        self.stop_after = stop_after
        self.done = False

    def handle_key(self, key: str) -> None:
        self.keys.append(key)
        if len(self.keys) >= self.stop_after:
            self.done = True

    def frame(self) -> str:
        return f"frame{len(self.keys)}"


def test_clear_constant() -> None:
    assert CLEAR == "\x1b[2J\x1b[H"


def test_plain_characters_are_returned_as_they_are() -> None:
    assert read_key(chars("w")) == "w"
    assert read_key(chars("Q")) == "Q"
    assert read_key(chars(" ")) == " "


@pytest.mark.parametrize(
    ("raw", "key"),
    [("\x1b[A", "UP"), ("\x1b[B", "DOWN"), ("\x1b[C", "RIGHT"), ("\x1b[D", "LEFT")],
)
def test_arrow_escape_sequences(raw: str, key: str) -> None:
    assert read_key(chars(raw)) == key


def test_lone_or_unknown_escape_is_esc() -> None:
    assert read_key(chars("\x1bx")) == "ESC"
    assert read_key(chars("\x1b")) == "ESC"
    assert read_key(chars("\x1b[Z")) == "ESC"  # a bracket sequence that is not an arrow key


def test_ctrl_c_is_quit() -> None:
    assert read_key(chars("\x03")) == "q"


def test_end_of_input_raises_eof() -> None:
    with pytest.raises(EOFError):
        read_key(chars(""))


def test_reads_one_key_at_a_time() -> None:
    reader = chars("ab")
    assert read_key(reader) == "a"
    assert read_key(reader) == "b"


def test_run_writes_first_frame_then_one_per_key_and_stops_when_done() -> None:
    fake = Fake(stop_after=2)
    out: list[str] = []
    keys = iter(["a", "b", "c"])
    run(fake, lambda: next(keys), out.append)
    assert fake.keys == ["a", "b"]
    assert out == [CLEAR + "frame0\n", CLEAR + "frame1\n", CLEAR + "frame2\n"]


def test_run_stops_quietly_on_end_of_input() -> None:
    fake = Fake()
    out: list[str] = []

    def read() -> str:
        raise EOFError

    run(fake, read, out.append)
    assert out == [CLEAR + "frame0\n"] and fake.keys == []


def test_run_does_not_read_when_session_is_already_done() -> None:
    fake = Fake()
    fake.done = True
    out: list[str] = []

    def read() -> str:
        raise AssertionError("must not read")

    run(fake, read, out.append)
    assert out == [CLEAR + "frame0\n"]

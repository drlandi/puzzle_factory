from collections.abc import Callable
from typing import Final, Protocol

CLEAR: Final = "\x1b[2J\x1b[H"


class Playable(Protocol):
    def handle_key(self, key: str) -> None: ...
    def frame(self) -> str: ...
    @property
    def done(self) -> bool: ...


def read_key(read_char: Callable[[], str]) -> str:
    c = read_char()
    if c == "":
        raise EOFError
    if c == "\x03":
        return "q"
    if c == "\x1b":
        c2 = read_char()
        if c2 == "[":
            c3 = read_char()
            mapping: Final = {"A": "UP", "B": "DOWN", "C": "RIGHT", "D": "LEFT"}
            return mapping.get(c3, "ESC")
        return "ESC"
    return c


def run(session: Playable, read_key_func: Callable[[], str], write: Callable[[str], None]) -> None:
    def refresh() -> None:
        write(CLEAR + session.frame() + "\n")

    refresh()
    while not session.done:
        try:
            key = read_key_func()
        except EOFError:
            break
        session.handle_key(key)
        refresh()

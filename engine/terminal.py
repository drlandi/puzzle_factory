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


def make_key_reader(read_char: Callable[[], str]) -> Callable[[], str]:
    pending: list[str] = []

    def next_char() -> str:
        if pending:
            return pending.pop()
        return read_char()

    def reader() -> str:
        c = next_char()
        if c == "":
            raise EOFError
        if c == "\x03":
            return "q"
        if c == "\x1b":
            c2 = next_char()
            if c2 == "[":
                c3 = next_char()
                mapping: Final = {"A": "UP", "B": "DOWN", "C": "RIGHT", "D": "LEFT"}
                if c3 in mapping:
                    return mapping[c3]
                if c3 != "":
                    pending.append(c3)
                return "ESC"
            if c2 != "":
                pending.append(c2)
            return "ESC"
        return c

    return reader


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

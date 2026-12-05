from collections.abc import Callable
from typing import Final, Protocol

CLEAR: Final = "\x1b[2J\x1b[H"


class Playable(Protocol):
    done: bool

    def handle_key(self, key: str) -> None: ...
    def frame(self) -> str: ...


def read_key(read_char: Callable[[], str]) -> str:
    c = read_char()
    if c == "":
        raise EOFError
    if c == "\x03":
        return "q"
    if c == "\x1b":
        seq = read_char()
        if seq == "[":
            code = read_char()
            if code == "A":
                return "UP"
            if code == "B":
                return "DOWN"
            if code == "C":
                return "RIGHT"
            if code == "D":
                return "LEFT"
        return "ESC"
    return c


def make_key_reader(read_char: Callable[[], str]) -> Callable[[], str]:
    buffer: list[str] = []

    def reader() -> str:
        if buffer:
            return buffer.pop(0)

        char = read_char()
        if char == "":
            raise EOFError

        if char == "\x03":
            return "q"

        if char == "\x1b":
            seq = read_char()
            if seq == "[":
                code = read_char()
                if code in ("A", "B", "C", "D"):
                    return {"A": "UP", "B": "DOWN", "C": "RIGHT", "D": "LEFT"}[code]
                if code != "":
                    buffer.append(code)
                return "ESC"
            if seq != "":
                buffer.append(seq)
            return "ESC"

        return char

    return reader


def run(session: Playable, read_key: Callable[[], str], write: Callable[[str], None]) -> None:
    write(CLEAR + session.frame() + "\n")
    while not session.done:
        try:
            key = read_key()
        except EOFError:
            break
        session.handle_key(key)
        write(CLEAR + session.frame() + "\n")

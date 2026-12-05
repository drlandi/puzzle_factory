"""Tests for the generic search. Human-approved by merging. Skipped until engine/search.py exists."""

import pytest

pytest.importorskip("engine.search")

from engine.base import Game, IllegalMoveError
from engine.search import SearchLimitError, shortest_path


class Counter(Game[int, str]):
    """Toy game: start at `start`; moves are +1 and *2; won when the number equals `target`."""

    def __init__(self, start: int, target: int, limit: int = 1000) -> None:
        self.start, self.target, self.limit = start, target, limit

    def initial_state(self) -> int:
        return self.start

    def legal_moves(self, state: int) -> list[str]:
        moves = []
        if state + 1 <= self.limit:
            moves.append("+")
        if state * 2 <= self.limit:
            moves.append("*")
        return moves

    def apply(self, state: int, move: str) -> int:
        if move not in self.legal_moves(state):
            raise IllegalMoveError(move)
        return state + 1 if move == "+" else state * 2

    def is_won(self, state: int) -> bool:
        return state == self.target

    def serialize(self, state: int) -> str:
        return str(state)

    def deserialize(self, text: str) -> int:
        return int(text)


def replay(game: Counter, moves: list[str]) -> int:
    state = game.initial_state()
    for move in moves:
        state = game.apply(state, move)
    return state


def test_already_won_start_returns_empty_list() -> None:
    assert shortest_path(Counter(5, 5)) == []


def test_finds_a_shortest_path() -> None:
    game = Counter(1, 10)  # 1 -> 2 -> 4 -> 5 -> 10 is 4 moves; nothing shorter exists
    path = shortest_path(game)
    assert path is not None and len(path) == 4
    assert replay(game, path) == 10


def test_path_is_shortest_on_several_targets() -> None:
    for target, length in [(2, 1), (3, 2), (8, 3), (7, 4), (16, 4)]:
        game = Counter(1, target)
        path = shortest_path(game)
        assert path is not None and len(path) == length, target
        assert replay(game, path) == target


def test_unreachable_target_returns_none() -> None:
    assert shortest_path(Counter(10, 3)) is None  # numbers only grow


def test_limit_raises_instead_of_guessing() -> None:
    with pytest.raises(SearchLimitError):
        shortest_path(Counter(1, 999), max_states=5)


def test_limit_is_not_hit_when_the_answer_is_close() -> None:
    assert shortest_path(Counter(1, 2), max_states=5) is not None


def test_ties_follow_the_order_of_legal_moves() -> None:
    # 1 -> 2 can be done by "+" or by "*"; legal_moves lists "+" first, so "+" wins.
    assert shortest_path(Counter(1, 2)) == ["+"]


def test_same_input_gives_same_output() -> None:
    assert shortest_path(Counter(1, 37)) == shortest_path(Counter(1, 37))


def test_search_limit_error_is_a_runtime_error() -> None:
    assert issubclass(SearchLimitError, RuntimeError)


class Cycle(Game[int, str]):
    """Two states, 0 and 1, that only lead to each other. Never won."""

    def initial_state(self) -> int:
        return 0

    def legal_moves(self, state: int) -> list[str]:
        return ["flip"]

    def apply(self, state: int, move: str) -> int:
        return 1 - state

    def is_won(self, state: int) -> bool:
        return False

    def serialize(self, state: int) -> str:
        return str(state)

    def deserialize(self, text: str) -> int:
        return int(text)


@pytest.mark.xfail(reason="fixed by the batch builder issue", strict=False)
def test_start_state_is_counted_once_when_a_move_returns_to_it() -> None:
    # exactly 2 distinct states exist, so a limit of 2 is enough to prove "unsolvable"
    assert shortest_path(Cycle(), max_states=2) is None


def test_one_state_too_few_still_raises() -> None:
    with pytest.raises(SearchLimitError):
        shortest_path(Cycle(), max_states=1)

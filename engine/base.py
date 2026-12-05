"""The Game interface: what every puzzle game must provide. PROTECTED PATH (SPEC.md section 4).

A game is a set of pure functions over immutable states. No input, no output, no randomness here.
Everything else in the factory (solver, level checks, terminal loop, replay tests) talks to games only
through this interface, so changing it affects every game and needs human approval.
"""

from abc import ABC, abstractmethod
from typing import Generic, TypeVar

State = TypeVar("State")
Move = TypeVar("Move")


class IllegalMoveError(ValueError):
    """`apply` was given a move that is not in `legal_moves(state)`."""


class Game(ABC, Generic[State, Move]):
    @abstractmethod
    def initial_state(self) -> State:
        """The starting state of this game's level."""

    @abstractmethod
    def legal_moves(self, state: State) -> list[Move]:
        """Moves that change the state, in a fixed, documented order."""

    @abstractmethod
    def apply(self, state: State, move: Move) -> State:
        """A NEW state. Never modifies `state`. Raises IllegalMoveError for an illegal move."""

    @abstractmethod
    def is_won(self, state: State) -> bool:
        """True when the win condition holds."""

    @abstractmethod
    def serialize(self, state: State) -> str:
        """Text form of a state. `deserialize(serialize(s)) == s` must hold."""

    @abstractmethod
    def deserialize(self, text: str) -> State:
        """Parse the text form. Raises ValueError if the text is not a valid state."""

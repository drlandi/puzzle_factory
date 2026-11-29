"""The factory's model router: role -> model, cost logging and spending limits."""

from .router import Completion, Router, build_router

__all__ = ["Completion", "Router", "build_router"]

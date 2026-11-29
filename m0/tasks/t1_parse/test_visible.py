import pytest
from parse import parse_level
from state import LevelError


def test_simple_level() -> None:
    state = parse_level("#####\n#@$.#\n#####")
    assert (state.height, state.width) == (3, 5)
    assert state.player == (1, 1)
    assert state.boxes == frozenset({(1, 2)})
    assert state.goals == frozenset({(1, 3)})
    assert (0, 0) in state.walls and (1, 4) in state.walls and (1, 2) not in state.walls


def test_empty_text_is_rejected() -> None:
    with pytest.raises(LevelError) as info:
        parse_level("  \n")
    assert info.value.code == "empty"


def test_missing_player_is_rejected() -> None:
    with pytest.raises(LevelError) as info:
        parse_level("#$.#")
    assert info.value.code == "no_player"

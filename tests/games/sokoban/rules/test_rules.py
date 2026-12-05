"""Sokoban rule tests. Human-approved by merging; the builder may not change them.

They check games/sokoban/GAME_SPEC.md. Until games/sokoban/rules.py exists they are skipped.
"""

import dataclasses

import pytest

pytest.importorskip("games.sokoban.rules")

from engine.base import Game, IllegalMoveError
from games.sokoban.rules import SokobanGame

CORRIDOR = "#####\n#@$.#\n#####"
PLAZA = "#######\n#  .  #\n# $@  #\n#  $  #\n#  .  #\n#######"


def game(level: str) -> SokobanGame:
    return SokobanGame(level)


def play(level: str, moves: str) -> str:
    g = game(level)
    state = g.initial_state()
    for move in moves:
        state = g.apply(state, move)
    return g.serialize(state)


def test_is_a_game() -> None:
    assert isinstance(game(CORRIDOR), Game)


# ---- parsing -------------------------------------------------------------------------------


def test_parse_positions() -> None:
    state = game(CORRIDOR).initial_state()
    assert state.player == (1, 1)
    assert state.boxes == frozenset({(1, 2)})
    assert state.goals == frozenset({(1, 3)})
    assert (0, 0) in state.walls and (1, 4) in state.walls and (1, 2) not in state.walls
    assert (state.height, state.width) == (3, 5)


def test_parse_player_on_goal_and_box_on_goal() -> None:
    state = game("#####\n#+*$#\n#####").initial_state()
    assert state.player == (1, 1)
    assert state.boxes == frozenset({(1, 2), (1, 3)})
    assert state.goals == frozenset({(1, 1), (1, 2)})


def test_trailing_newline_and_blank_lines_are_ignored() -> None:
    plain = game(CORRIDOR).initial_state()
    assert game("\n" + CORRIDOR + "\n\n").initial_state() == plain


def test_interior_all_space_rows_are_kept() -> None:
    # Regression: found by the reviewer on PR #21 (rows made only of spaces were dropped).
    level = "#####\n#@  #\n     \n# $.#\n#####"
    state = game(level).initial_state()
    assert state.height == 5
    assert state.boxes == frozenset({(3, 2)})
    assert state.player == (1, 1)
    assert state.goals == frozenset({(3, 3)})


def test_short_rows_are_padded_with_walls() -> None:
    state = game("#####\n#@$.#\n###").initial_state()
    assert (state.height, state.width) == (3, 5)
    assert (2, 3) in state.walls and (2, 4) in state.walls


@pytest.mark.parametrize(
    "bad",
    [
        "#####\n# $.#\n#####",  # no player
        "#####\n#@@$.#\n#####",  # two players
        "#####\n#@ .#\n#####",  # no box
        "#####\n#@$ #\n#####",  # box but no goal
        "#####\n#@$$.#\n#####",  # two boxes, one goal
        "#####\n#@*.#\n#####",  # one box, two goals
        "#####\n#@$.?#\n#####",  # unknown character
        "",
    ],
)
def test_invalid_levels_raise_value_error(bad: str) -> None:
    with pytest.raises(ValueError):
        SokobanGame(bad)


def test_deserialize_invalid_text_raises_value_error() -> None:
    with pytest.raises(ValueError):
        game(CORRIDOR).deserialize("###\n#x#\n###")


# ---- moves ---------------------------------------------------------------------------------


def test_walk_into_empty_floor() -> None:
    g = game(PLAZA)
    state = g.apply(g.initial_state(), "R")
    assert state.player == (2, 4)
    assert state.boxes == g.initial_state().boxes


def test_walls_block() -> None:
    g = game(CORRIDOR)
    for move in "UDL":
        with pytest.raises(IllegalMoveError):
            g.apply(g.initial_state(), move)


def test_push_moves_box_and_player() -> None:
    g = game(PLAZA)
    state = g.apply(g.initial_state(), "L")
    assert state.player == (2, 2)
    assert state.boxes == frozenset({(2, 1), (3, 3)})


def test_push_down_then_walk_up() -> None:
    g = game(PLAZA)
    state = g.apply(g.initial_state(), "D")
    assert state.player == (3, 3)
    assert state.boxes == frozenset({(2, 2), (4, 3)})
    assert g.apply(state, "U").player == (2, 3)


def test_push_into_wall_is_illegal() -> None:
    g = game("#####\n#@$##\n#.  #\n#####")
    with pytest.raises(IllegalMoveError):
        g.apply(g.initial_state(), "R")


def test_push_into_box_is_illegal() -> None:
    g = game("######\n#@$$.#\n#   .#\n######")
    with pytest.raises(IllegalMoveError):
        g.apply(g.initial_state(), "R")


def test_push_into_padding_wall_of_a_short_row_is_illegal() -> None:
    g = game("####\n#@$\n#.#\n###")
    with pytest.raises(IllegalMoveError):
        g.apply(g.initial_state(), "R")


def test_goals_are_not_obstacles_and_are_kept() -> None:
    level = "######\n#@.$ #\n#  .$#\n######"
    assert play(level, "R") == "######\n# +$ #\n#  .$#\n######"
    assert play(level, "RR") == "######\n# .@$#\n#  .$#\n######"


def test_box_pushed_onto_goal() -> None:
    assert play(CORRIDOR, "R") == "#####\n# @*#\n#####"


@pytest.mark.parametrize("bad", ["X", "", "UU", "u"])
def test_unknown_move_raises(bad: str) -> None:
    g = game(PLAZA)
    with pytest.raises(IllegalMoveError):
        g.apply(g.initial_state(), bad)


def test_legal_moves_order_and_content() -> None:
    g = game(PLAZA)
    assert g.legal_moves(g.initial_state()) == ["U", "D", "L", "R"]
    corridor = game(CORRIDOR)
    assert corridor.legal_moves(corridor.initial_state()) == ["R"]


def test_legal_moves_exclude_blocked_pushes() -> None:
    g = game("#####\n#@$##\n#.  #\n#####")
    assert g.legal_moves(g.initial_state()) == ["D"]


def test_every_legal_move_applies_and_changes_the_state() -> None:
    g = game(PLAZA)
    state = g.initial_state()
    for move in g.legal_moves(state):
        assert g.apply(state, move) != state


# ---- purity --------------------------------------------------------------------------------


def test_apply_returns_new_state_and_leaves_old_unchanged() -> None:
    g = game(PLAZA)
    before = g.initial_state()
    snapshot = g.serialize(before)
    after = g.apply(before, "L")
    assert after is not before and after != before
    assert g.serialize(before) == snapshot


def test_states_are_frozen_hashable_and_equal_by_value() -> None:
    g = game(PLAZA)
    a, b = g.initial_state(), g.initial_state()
    assert a == b and hash(a) == hash(b) and len({a, b}) == 1
    with pytest.raises(dataclasses.FrozenInstanceError):
        a.player = (0, 0)  # type: ignore[misc]


def test_walking_away_and_back_gives_an_equal_state() -> None:
    g = game(PLAZA)
    assert g.apply(g.apply(g.initial_state(), "R"), "L") == g.initial_state()


# ---- win condition -------------------------------------------------------------------------


def test_is_won_only_when_all_boxes_on_goals() -> None:
    g = game(CORRIDOR)
    start = g.initial_state()
    assert not g.is_won(start)
    assert g.is_won(g.apply(start, "R"))


def test_is_won_needs_every_box() -> None:
    g = game("#######\n#@$.$.#\n#######")
    assert not g.is_won(g.apply(g.initial_state(), "R"))


def test_player_position_does_not_matter_and_won_start_is_valid() -> None:
    g = game("#####\n#*@ #\n#####")
    assert g.is_won(g.initial_state())
    assert g.is_won(g.apply(g.initial_state(), "R"))


# ---- serialization -------------------------------------------------------------------------


@pytest.mark.parametrize(
    "level", [CORRIDOR, PLAZA, "#####\n#+$ #\n#####", "#####\n#@* #\n#####"]
)
def test_round_trip_text(level: str) -> None:
    g = game(level)
    assert g.serialize(g.initial_state()) == level


def test_round_trip_state_after_moves() -> None:
    g = game(PLAZA)
    state = g.initial_state()
    for move in "LDRU":
        state = g.apply(state, move)
        assert g.deserialize(g.serialize(state)) == state


def test_serialize_of_ragged_level_is_rectangular() -> None:
    g = game("#####\n#@$.#\n###")
    assert g.serialize(g.initial_state()).split("\n") == ["#####", "#@$.#", "#####"]

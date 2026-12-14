"""The core new-game factory reproduces the HTTP route for the same seed (T-0006).

``core.new_game.create_game`` must assemble exactly what ``POST /game/new`` assembled
before the refactor: same players, home tiles, decks, speaker and settings, drawing from
the seed in the same order. The bot arena (T-0010) relies on that equality.
"""

from __future__ import annotations

import random
from typing import Any, cast

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from src.api.app import create_app
from src.api.context import AppContext
from src.api.schemas import NewGamePlayer
from src.core import objectives, variants
from src.core.game_state import GameState
from src.core.new_game import NewGameOptions, create_game
from src.core.registry import StaticDataRegistry

# A ready map with home tiles on the ring-3 corners (Milty draft style, docs/RULES.md 2a).
MILTY = (
    "29 33 72 117 46 76 49 115 59 116 35 80 69 25 110 105 36 79 "
    "8 111 45 54 64 60 53 47 100 51 43 24 96 78 67 95 23 102"
)

# name, request payload (players/map/seed); 3 and 6 players, random map, off-board homes.
CASES: list[tuple[str, dict[str, Any]]] = [
    (
        "3p_ghost_off_board",
        {
            "seed": 11,
            "players": [
                {"faction_id": "ghost"},
                {"faction_id": "sol"},
                {"faction_id": "letnev"},
            ],
        },
    ),
    (
        "6p_random_map",
        {
            "seed": 12,
            "random_map": True,
            "players": [
                {"faction_id": "sol"},
                {"faction_id": "letnev"},
                {"faction_id": "hacan"},
                {"faction_id": "jolnar"},
                {"faction_id": "arborec"},
                {"faction_id": "ghost"},
            ],
        },
    ),
    (
        "6p_crimson_off_board",
        {
            "seed": 13,
            "players": [
                {"faction_id": "crimson"},
                {"faction_id": "letnev"},
                {"faction_id": "hacan"},
                {"faction_id": "jolnar"},
                {"faction_id": "arborec"},
                {"faction_id": "mentak"},
            ],
        },
    ),
]


@pytest.fixture
def app() -> FastAPI:
    return create_app()


def _options(payload: dict[str, Any]) -> NewGameOptions:
    """Build the factory options exactly as the route does for this payload."""
    variant_ids, agenda_variant = variants.resolve_new_game(None, "standard")
    raw_players = cast("list[dict[str, Any]]", payload["players"])
    players = [NewGamePlayer.model_validate(player) for player in raw_players]
    return NewGameOptions(
        players=players,
        map_string=cast("str | None", payload.get("map_string")),
        random_map=bool(payload.get("random_map", False)),
        include_center=bool(payload.get("include_center", True)),
        variant_ids=variant_ids,
        agenda_variant=agenda_variant,
        vps_to_win=cast("Any", payload.get("vps_to_win", 10)),
        speaker_index=cast("int | None", payload.get("speaker_index")),
    )


def _http_game(
    app: FastAPI, payload: dict[str, Any]
) -> tuple[GameState, list[dict[str, object]]]:
    """Create a game through ``POST /game/new`` and read the committed state and map."""
    client = TestClient(app)
    response = client.post("/game/new", json=payload)
    assert response.status_code == 200, response.text
    ctx: AppContext = app.state.ctx
    return ctx.service.current_state(), ctx.current_grid.to_placements()


def _core_game(
    app: FastAPI, options: NewGameOptions, seed: int
) -> tuple[GameState, list[dict[str, object]]]:
    """Create the same game straight from ``core.new_game.create_game``."""
    ctx: AppContext = app.state.ctx
    registry = ctx.registry_for(tuple(options.variant_ids))
    state, grid = create_game(registry, options, random.Random(seed))
    return state, grid.to_placements()


@pytest.mark.parametrize(("payload",), [pytest.param(c, id=name) for name, c in CASES])
def test_core_factory_matches_the_endpoint(app: FastAPI, payload: dict[str, Any]) -> None:
    """Same seed + same options through the route and through core = the same game."""
    http_state, http_placements = _http_game(app, payload)
    core_state, core_placements = _core_game(app, _options(payload), int(payload["seed"]))

    assert core_state.model_dump(mode="json") == http_state.model_dump(mode="json")
    assert core_placements == http_placements


def test_same_seed_twice_is_the_same_game_and_a_new_seed_is_not() -> None:
    registry = StaticDataRegistry()
    players = [
        NewGamePlayer(faction_id=fid, control_type="HUMAN")
        for fid in ("sol", "letnev", "hacan", "jolnar")
    ]
    options = NewGameOptions(players=players)

    first_state, first_grid = create_game(registry, options, random.Random(7))
    second_state, second_grid = create_game(registry, options, random.Random(7))
    other_state, _other_grid = create_game(registry, options, random.Random(8))

    assert first_state.model_dump(mode="json") == second_state.model_dump(mode="json")
    assert first_grid.to_placements() == second_grid.to_placements()
    assert first_state.model_dump(mode="json") != other_state.model_dump(mode="json")


def test_unknown_tile_raises_value_error() -> None:
    options = NewGameOptions(
        players=[NewGamePlayer(faction_id="sol")], map_string="1 999999"
    )
    with pytest.raises(ValueError, match="Unknown tiles in the map string: 999999"):
        create_game(StaticDataRegistry(), options, random.Random(1))


def test_duplicate_faction_raises_value_error() -> None:
    options = NewGameOptions(
        players=[
            NewGamePlayer(faction_id="sol"),
            NewGamePlayer(faction_id="sol"),
        ]
    )
    with pytest.raises(ValueError, match="Duplicate faction 'sol'"):
        create_game(StaticDataRegistry(), options, random.Random(2))


def test_taken_home_position_raises_value_error() -> None:
    options = NewGameOptions(
        players=[
            NewGamePlayer(faction_id="sol", home_position="301"),
            NewGamePlayer(faction_id="letnev", home_position="301"),
        ]
    )
    with pytest.raises(ValueError, match="Home position '301' of player 'p2' is already"):
        create_game(StaticDataRegistry(), options, random.Random(3))


def test_missing_home_position_raises_value_error() -> None:
    options = NewGameOptions(
        players=[NewGamePlayer(faction_id="sol", home_position="999")]
    )
    with pytest.raises(ValueError, match="does not exist on this map"):
        create_game(StaticDataRegistry(), options, random.Random(4))


def test_create_game_does_not_mutate_the_input_players() -> None:
    """Auto faction/colour assignment works on copies — the caller's DTOs stay untouched."""
    players = [
        NewGamePlayer(color="white"),
        NewGamePlayer(home_position="313"),
        NewGamePlayer(faction_id="sol", home_position="304"),
    ]
    before = [player.model_dump(mode="json") for player in players]
    options = NewGameOptions(players=players, map_string=MILTY)

    create_game(StaticDataRegistry(), options, random.Random(21))

    assert [player.model_dump(mode="json") for player in players] == before


def _four_player_options(**kwargs: Any) -> NewGameOptions:
    players = [
        NewGamePlayer(faction_id=fid) for fid in ("sol", "letnev", "hacan", "jolnar")
    ]
    return NewGameOptions(players=players, **kwargs)


def test_default_vp_target_is_10_and_speaker_draw_is_seeded_random() -> None:
    """No VP/speaker settings: 10 VP and the seeded random speaker draw (R24, R41.1a)."""
    registry = StaticDataRegistry()
    first_state, _ = create_game(registry, _four_player_options(), random.Random(7))
    second_state, _ = create_game(registry, _four_player_options(), random.Random(7))

    assert first_state.vps_to_win == 10
    assert first_state.speaker_id is not None
    assert first_state.speaker_id in first_state.seating_order
    assert second_state.speaker_id == first_state.speaker_id


def test_vp_target_12_ends_game_at_12_not_at_10() -> None:
    """A 12-VP game does not end at 10; the 12th point wins (R41.1a)."""
    state, _grid = create_game(
        StaticDataRegistry(),
        _four_player_options(vps_to_win=12),
        random.Random(5),
    )
    assert state.vps_to_win == 12

    objectives.award_points(state, "p1", 10)
    assert state.winner_id is None

    objectives.award_points(state, "p1", 2)
    assert state.winner_id == "p1"
    assert state.end_reason == "victory_points"


def test_speaker_index_fixes_the_first_speaker() -> None:
    """``speaker_index=2`` puts the token on the third player, regardless of seed (R24)."""
    registry = StaticDataRegistry()
    for seed in (5, 999):
        state, _grid = create_game(
            registry, _four_player_options(speaker_index=2), random.Random(seed)
        )
        assert state.speaker_id == "p3"


def test_speaker_index_indexes_the_seating_order() -> None:
    """T-0512: ``speaker_index`` names a position in the seating order
    (clockwise from player 1), not the request order.

    Homes are handed out of request order (p1 -> 301, p2 -> 316, p3 -> 304),
    so the seating order is [p1, p3, p2]: index 1 is p3, where request order
    would have given p2.
    """
    registry = StaticDataRegistry()
    players = [
        NewGamePlayer(faction_id="sol", home_position="301"),
        NewGamePlayer(faction_id="letnev", home_position="316"),
        NewGamePlayer(faction_id="hacan", home_position="304"),
    ]
    state, _grid = create_game(
        registry,
        NewGameOptions(players=players, speaker_index=1),
        random.Random(5),
    )
    assert state.seating_order == ["p1", "p3", "p2"]
    assert state.speaker_id == "p3"


def test_speaker_index_out_of_range_raises_value_error() -> None:
    options = NewGameOptions(
        players=[NewGamePlayer(faction_id="sol"), NewGamePlayer(faction_id="letnev")],
        speaker_index=2,
    )
    with pytest.raises(ValueError, match="speaker_index 2 is out of range for 2 players"):
        create_game(StaticDataRegistry(), options, random.Random(1))


def test_invalid_vp_target_raises_value_error() -> None:
    options = NewGameOptions(
        players=[NewGamePlayer(faction_id="sol")],
        vps_to_win=cast("Any", 11),
    )
    with pytest.raises(ValueError, match="Invalid vps_to_win 11"):
        create_game(StaticDataRegistry(), options, random.Random(1))


def test_new_game_api_forwards_vp_target_and_speaker_index(app: FastAPI) -> None:
    payload: dict[str, Any] = {
        "seed": 11,
        "vps_to_win": 14,
        "speaker_index": 1,
        "players": [
            {"faction_id": "sol"},
            {"faction_id": "letnev"},
            {"faction_id": "hacan"},
        ],
    }
    state, _placements = _http_game(app, payload)

    assert state.vps_to_win == 14
    assert state.speaker_id == "p2"


@pytest.mark.parametrize("speaker_index", [2, -1])
def test_new_game_api_rejects_out_of_range_speaker_index(
    app: FastAPI, speaker_index: int
) -> None:
    payload: dict[str, Any] = {
        "speaker_index": speaker_index,
        "players": [{"faction_id": "sol"}, {"faction_id": "letnev"}],
    }

    response = TestClient(app).post("/game/new", json=payload)

    assert response.status_code == 422


def test_new_game_api_rejects_invalid_vp_target(app: FastAPI) -> None:
    payload: dict[str, Any] = {
        "vps_to_win": 11,
        "players": [{"faction_id": "sol"}, {"faction_id": "letnev"}],
    }

    response = TestClient(app).post("/game/new", json=payload)

    assert response.status_code == 422

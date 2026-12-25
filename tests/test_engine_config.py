"""GET /engine/config advertises the default map a new game really gets (T-0923)."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from src import config
from src.api.app import create_app
from src.core.event_store import EventStore
from src.core.map_string import parse_map_string, resolve_tile_id
from src.core.new_game import OFF_BOARD_HEX
from src.core.registry import StaticDataRegistry


def _registry(*, thunders_edge: bool) -> StaticDataRegistry:
    sources = [
        source
        for source in config.load_enabled_sources()
        if thunders_edge or source != "thunders_edge"
    ]
    return StaticDataRegistry(enabled_sources=sources)


def _created_game(
    registry: StaticDataRegistry,
) -> tuple[dict[str, object], dict[str, str]]:
    """Create a game without a map; return (engine config, board position -> system id)."""
    client = TestClient(create_app(registry=registry, store=EventStore(":memory:")))
    engine_config = client.get("/engine/config").json()
    response = client.post("/game/new", json={"players": [{"faction_id": "sol"}]})
    assert response.status_code == 200, response.text
    tiles = client.get("/map").json()["tiles"]
    board = {tile["position"]: tile["system_id"] for tile in tiles}
    return engine_config, board


@pytest.mark.parametrize("thunders_edge", [False, True])
def test_engine_config_matches_a_created_game(thunders_edge: bool) -> None:
    registry = _registry(thunders_edge=thunders_edge)
    engine_config, board = _created_game(registry)
    # Centre: the value the server advertises is the tile the game really put at 000.
    assert board["000"] == engine_config["center_system_id"]
    # The default map string is the whole board a game without a map really gets:
    # every position matches, in both directions (no missing, no extra tiles). Excluded:
    # the centre, the map's home slots, and the synthetic off-board corners.
    expected: dict[str, str] = {}
    excluded = set(OFF_BOARD_HEX)
    for tile in parse_map_string(
        str(engine_config["default_map_string"]), include_center=False
    ):
        if tile.is_home_slot:
            excluded.add(tile.position)
            continue
        system_id = resolve_tile_id(tile.tile_id, registry)
        assert system_id is not None
        expected[tile.position] = system_id
    actual = {
        position: system_id
        for position, system_id in board.items()
        if position != "000" and position not in excluded
    }
    assert actual == expected


def test_center_tile_differs_with_and_without_thunders_edge() -> None:
    with_te_config, with_te_board = _created_game(_registry(thunders_edge=True))
    without_te_config, without_te_board = _created_game(_registry(thunders_edge=False))
    assert with_te_board["000"] == with_te_config["center_system_id"]
    assert without_te_board["000"] == without_te_config["center_system_id"]
    assert with_te_board["000"] != without_te_board["000"]

"""Save story preview (T-0477): a saved game's players/VP/round/activity, read-only.

The story endpoint must answer from the save file alone: it never loads the save into the
running game, never writes the file, leaks no hands/secrets, 404s unknown names, reports
unreadable saves as ``broken``, and is host-only like the save list.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from src.api.app import create_app
from src.api.saves import SaveManager
from src.api.seats import SEAT_TOKEN_HEADER
from src.core.activity import Activity, ActivityAction
from src.core.event_store import EventStore
from src.core.game_state import ControlType, GameState, Phase, PlayerState
from src.core.registry import StaticDataRegistry
from tests.setup_helpers import enter_client

SECRET = "zz_private_hand_card"
REMOTE = {"X-Forwarded-For": "10.147.17.5"}


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    return StaticDataRegistry()


def _activity(action: ActivityAction, round_number: int) -> Activity:
    return Activity(kind="turn", action=action, round=round_number, phase="action")


def _legacy_game_new_json(round_number: int) -> str:
    """Raw stored entry with an action outside today's vocabulary; old saves still load."""
    return json.dumps(
        {"kind": "turn", "action": "game.new", "round": round_number, "phase": "action"}
    )


def _state(round_number: int, vp1: int, vp2: int) -> GameState:
    state = GameState(
        round_number=round_number,
        phase=Phase.ACTION,
        active_player_id="p1",
        speaker_id="p1",
        vps_to_win=10,
        players={
            "p1": PlayerState(
                player_id="p1",
                display_name="Ada",
                faction="sol",
                color="blue",
                victory_points=vp1,
            ),
            "p2": PlayerState(
                player_id="p2",
                faction="arborec",
                color="green",
                victory_points=vp2,
                control_type=ControlType.BOT,
            ),
        },
    )
    state.players["p1"].private.action_cards = [SECRET]
    return state


def _craft_save(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    store = EventStore(path)
    try:
        store.commit(
            _state(1, 0, 0),
            label="game:new",
            activity_json=_legacy_game_new_json(1),
        )
        store.commit(
            _state(3, 4, 2),
            label="objective:score",
            activity_json=_activity("objective.score", 3).model_dump_json(),
        )
    finally:
        store.close()


def _app(registry: StaticDataRegistry, saves: Path) -> TestClient:
    return enter_client(
        create_app(registry=registry, store=EventStore(":memory:"), saves_dir=saves)
    )


def test_story_returns_public_facts_and_leaves_running_game_and_file_untouched(
    registry: StaticDataRegistry, tmp_path: Path
) -> None:
    saves = tmp_path / "saves"
    _craft_save(saves / "saga.db")
    client = _app(registry, saves)
    # A different live game, started after the saga was saved.
    res = client.post(
        "/game/new",
        json={
            "players": [
                {"faction_id": "hacan"},
                {"faction_id": "sol"},
                {"faction_id": "arborec"},
            ]
        },
    )
    assert res.status_code == 200, res.text
    live_before = client.get("/state").json()
    saves_before = client.get("/saves").json()
    file_before = hashlib.sha256((saves / "saga.db").read_bytes()).hexdigest()

    res = client.get("/saves/saga.db/story")
    assert res.status_code == 200, res.text
    story = res.json()
    assert story["name"] == "saga.db"
    assert story["broken"] is False
    assert story["round_number"] == 3
    assert story["phase"] == "ACTION"  # same casing as the /saves list entries
    assert story["vps_to_win"] == 10
    assert story["players"] == [
        {"id": "p1", "name": "Ada", "faction_id": "sol", "color": "blue",
         "victory_points": 4, "is_bot": False},
        {"id": "p2", "name": "arborec", "faction_id": "arborec", "color": "green",
         "victory_points": 2, "is_bot": True},
    ]
    # Activity in the feed shape / order the live feed serves, last entries only on request.
    feed = story["activity"]
    assert [e["seq"] for e in feed["entries"]] == sorted(e["seq"] for e in feed["entries"])
    # The legacy "game.new" action is outside the closed vocabulary; from_stored maps it
    # to "update".
    assert [e["activity"]["action"] for e in feed["entries"]] == ["update", "objective.score"]
    assert feed["entries"][-1]["is_current"] is True
    assert feed["current_seq"] == feed["entries"][-1]["seq"]
    assert feed["players"]["p1"] == {
        "faction": "sol", "color": "blue", "display_name": "Ada", "is_bot": False,
    }
    # No private state rides along: hands stay in the save file.
    assert SECRET not in res.text

    assert client.get("/state").json() == live_before  # running game untouched
    assert client.get("/saves").json() == saves_before  # still the same current save
    assert hashlib.sha256((saves / "saga.db").read_bytes()).hexdigest() == file_before


def test_story_limit_keeps_only_the_last_entries(tmp_path: Path) -> None:
    saves = tmp_path / "saves"
    _craft_save(saves / "saga.db")
    story = SaveManager(saves).story("saga.db", limit=1)
    assert story is not None and story.broken is False
    assert [e.activity.action for e in story.entries] == ["objective.score"]


def test_unknown_and_traversal_names_are_404(
    registry: StaticDataRegistry, tmp_path: Path
) -> None:
    saves = tmp_path / "saves"
    _craft_save(saves / "saga.db")
    # A real save outside the saves directory must never be reachable through it.
    _craft_save(tmp_path / "evil.db")
    client = _app(registry, saves)
    assert client.get("/saves/missing.db/story").status_code == 404
    assert client.get("/saves/%2E%2E%2Fevil.db/story").status_code == 404
    manager = SaveManager(saves)
    assert manager.story("../evil.db") is None
    assert manager.story("..\\evil.db") is None


def test_broken_save_reports_broken_instead_of_crashing(
    registry: StaticDataRegistry, tmp_path: Path
) -> None:
    saves = tmp_path / "saves"
    saves.mkdir(parents=True)
    bad = saves / "bad.db"
    bad.write_bytes(b"not a database")
    client = _app(registry, saves)
    res = client.get("/saves/bad.db/story")
    assert res.status_code == 200, res.text
    story = res.json()
    assert story["broken"] is True
    assert story["players"] == []
    assert story["activity"]["entries"] == []
    assert bad.read_bytes() == b"not a database"  # read-only: garbage left as-is


def test_legacy_save_still_tells_its_story(tmp_path: Path) -> None:
    """A pre-versioning snapshot (removed fields, no schema version) migrates, not 'broken'."""
    saves = tmp_path / "saves"
    saves.mkdir(parents=True)
    path = saves / "old.db"
    store = EventStore(path)
    seq = store.commit(
        _state(2, 1, 0), label="old", activity_json=_legacy_game_new_json(2)
    )
    raw = json.loads(_state(2, 1, 0).model_dump_json())
    raw["auto_scored"] = {"p1": ["secret"]}  # a field the current model no longer knows
    store._conn.execute(  # noqa: SLF001 — simulating a legacy save file
        "UPDATE snapshots SET state_json = ?, schema_version = NULL WHERE seq = ?",
        (json.dumps(raw), seq),
    )
    store._conn.commit()
    store.close()

    story = SaveManager(saves).story("old.db")
    assert story is not None and story.broken is False
    assert story.round_number == 2
    assert story.players[0].victory_points == 1


def test_guest_cannot_read_a_save_story(registry: StaticDataRegistry, tmp_path: Path) -> None:
    saves = tmp_path / "saves"
    _craft_save(saves / "saga.db")
    client = _app(registry, saves)
    assert client.post("/lobby/open").status_code == 200
    joined = client.post("/lobby/join", json={"name": "Ola"}, headers=REMOTE).json()
    guest = {SEAT_TOKEN_HEADER: joined["token"], **REMOTE}
    assert client.get("/saves/saga.db/story", headers=guest).status_code == 403
    assert client.get("/saves", headers=guest).status_code == 403
    # The host computer still can.
    assert client.get("/saves/saga.db/story").status_code == 200

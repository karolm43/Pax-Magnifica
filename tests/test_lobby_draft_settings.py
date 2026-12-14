"""Host lobby settings in the shared draft (T-0473 attempt 2, T-0467/T-0468 contracts).

The host's VP target, first speaker, undo policy and clock ride the lobby draft like
the other host-only keys: a guest sees them live, only the host may change them, bad
values are 422, and the settings-change log (T-0470) fires for them. API-level tests
mirror the draft scenarios in ``test_network_game.py``.
"""

from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient

from src.api import lobby_draft
from src.api.app import create_app
from src.api.seats import SEAT_TOKEN_HEADER
from src.core.event_store import EventStore
from src.core.registry import StaticDataRegistry
from tests.setup_helpers import enter_client

REMOTE = {"X-Forwarded-For": "10.147.17.5"}


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    return StaticDataRegistry()


def _slot(name: str, control: str = "HUMAN") -> dict[str, object]:
    return {"name": name, "controlType": control, "factionId": "", "color": "", "seat": None}


def _client(registry: StaticDataRegistry) -> TestClient:
    client = enter_client(create_app(registry=registry, store=EventStore(":memory:")))
    assert client.post("/lobby/open", json={"reset": True}).status_code == 200
    return client


def _put_draft(client: TestClient, **settings: object) -> dict[str, Any]:
    draft: dict[str, object] = {
        "slots": [_slot("Host"), _slot(""), _slot("", "BOT")],
        "mapString": "",
        "step": 0,
        **settings,
    }
    res = client.put("/lobby/draft", json={"draft": draft})
    assert res.status_code == 200, res.text
    result: dict[str, Any] = res.json()["draft"]
    return result


def _guest_headers(client: TestClient) -> dict[str, str]:
    joined = client.post("/lobby/join", json={"name": "Ania"}, headers=REMOTE).json()
    return {SEAT_TOKEN_HEADER: joined["token"], **REMOTE}


def test_put_draft_persists_host_settings_and_guest_sees_them(
    registry: StaticDataRegistry,
) -> None:
    client = _client(registry)
    settings = {
        "vpsToWin": 12,
        "speakerIndex": 1,
        "undoPolicy": "host",
        "clockPreset": "blitz",
        "chessClock": {"total_minutes": 60, "increment_seconds": 30},
    }
    draft = _put_draft(client, **settings)
    for key, value in settings.items():
        assert draft[key] == value

    guest = _guest_headers(client)
    seen = client.get("/lobby", headers=guest).json()["draft"]
    for key, value in settings.items():
        assert seen[key] == value


def test_put_draft_defaults_when_settings_absent(registry: StaticDataRegistry) -> None:
    client = _client(registry)
    draft = _put_draft(client)
    assert draft["vpsToWin"] == 10
    assert draft["speakerIndex"] is None
    assert draft["undoPolicy"] == "everyone"
    assert draft["clockPreset"] == "off"
    assert draft["chessClock"] is None


def test_host_patch_persists_each_setting(registry: StaticDataRegistry) -> None:
    client = _client(registry)
    _put_draft(client)
    guest = _guest_headers(client)

    patches: list[dict[str, object]] = [
        {"vpsToWin": 14},
        {"speakerIndex": 2},
        {"undoPolicy": "off"},
        {"clockPreset": "custom"},
        {"chessClock": {"total_minutes": 90, "increment_seconds": 45}},
        {"clockPreset": "off", "chessClock": None},
    ]
    for patch in patches:
        res = client.patch("/lobby/draft", json=patch)
        assert res.status_code == 200, res.text
        for key, value in patch.items():
            assert res.json()["draft"][key] == value
            # ...and the guest sees the same value on the next poll.
            seen = client.get("/lobby", headers=guest).json()["draft"]
            assert seen[key] == value


def test_speaker_index_explicit_null_means_random(registry: StaticDataRegistry) -> None:
    client = _client(registry)
    _put_draft(client)
    fixed = client.patch("/lobby/draft", json={"speakerIndex": 1})
    assert fixed.json()["draft"]["speakerIndex"] == 1
    cleared = client.patch("/lobby/draft", json={"speakerIndex": None})
    assert cleared.status_code == 200, cleared.text
    assert cleared.json()["draft"]["speakerIndex"] is None


@pytest.mark.parametrize(
    "patch",
    [
        {"vpsToWin": 11},
        {"vpsToWin": "12"},
        {"vpsToWin": True},
        {"speakerIndex": 3},
        {"speakerIndex": -1},
        {"speakerIndex": True},
        {"speakerIndex": "first"},
        {"undoPolicy": "nobody"},
        {"undoPolicy": 1},
        {"clockPreset": "turbo"},
        {"clockPreset": 60},
        {"chessClock": {"total_minutes": 0, "increment_seconds": 30}},
        {"chessClock": {"total_minutes": 1441, "increment_seconds": 30}},
        {"chessClock": {"total_minutes": 60, "increment_seconds": 3601}},
        {"chessClock": {"total_minutes": 60, "increment_seconds": -1}},
        {"chessClock": {"increment_seconds": 30}},
        {"chessClock": {"total_minutes": 60, "zone": "x"}},
        {"chessClock": "soon"},
    ],
)
def test_invalid_setting_values_are_422_and_keep_the_draft(
    registry: StaticDataRegistry, patch: dict[str, object]
) -> None:
    client = _client(registry)
    before = _put_draft(client, vpsToWin=12)
    res = client.patch("/lobby/draft", json=patch)
    assert res.status_code == 422, res.text
    assert client.get("/lobby").json()["draft"]["vpsToWin"] == before["vpsToWin"]


def test_put_with_invalid_settings_is_422(registry: StaticDataRegistry) -> None:
    client = _client(registry)
    draft = {
        "slots": [_slot("Host"), _slot("")],
        "mapString": "",
        "step": 0,
        "vpsToWin": 11,
    }
    res = client.put("/lobby/draft", json={"draft": draft})
    assert res.status_code == 422, res.text


@pytest.mark.parametrize(
    "patch",
    [
        {"vpsToWin": 14},
        {"speakerIndex": 0},
        {"undoPolicy": "off"},
        {"clockPreset": "relaxed"},
        {"chessClock": {"total_minutes": 240, "increment_seconds": 120}},
    ],
)
def test_guest_patch_of_settings_is_403(
    registry: StaticDataRegistry, patch: dict[str, object]
) -> None:
    client = _client(registry)
    _put_draft(client)
    guest = _guest_headers(client)
    res = client.patch("/lobby/draft", json=patch, headers=guest)
    assert res.status_code == 403, res.text


def test_settings_events_emit_the_change_codes() -> None:
    before = {
        "slots": [_slot("Host"), _slot("")],
        "vpsToWin": 10,
        "speakerIndex": None,
        "undoPolicy": "everyone",
        "clockPreset": "off",
        "chessClock": None,
    }
    after = {
        **before,
        "vpsToWin": 12,
        "speakerIndex": 1,
        "undoPolicy": "host",
        "clockPreset": "blitz",
        "chessClock": {"total_minutes": 60, "increment_seconds": 30},
    }
    events = lobby_draft.settings_events(before, after)
    by_code = {event["code"]: event["params"] for event in events}
    assert by_code["vps_changed"] == {"vpsToWin": 12}
    assert by_code["speaker_changed"] == {"speakerIndex": 1}
    assert by_code["undo_policy_changed"] == {"undoPolicy": "host"}
    assert by_code["clock_preset_changed"] == {"clockPreset": "blitz"}


def test_host_setting_change_reaches_the_lobby_log(registry: StaticDataRegistry) -> None:
    client = _client(registry)
    _put_draft(client)
    guest = _guest_headers(client)
    res = client.patch("/lobby/draft", json={"vpsToWin": 14, "undoPolicy": "off"})
    assert res.status_code == 200, res.text
    log = client.get("/lobby/chat?after=0", headers=guest).json()["messages"]
    system = [m for m in log if m["kind"] == "system"]
    assert {"kind": "system", "code": "vps_changed", "params": {"vpsToWin": 14}} in (
        {"kind": m["kind"], "code": m["code"], "params": m["params"]} for m in system
    )
    assert any(
        m["code"] == "undo_policy_changed" and m["params"] == {"undoPolicy": "off"}
        for m in system
    )


def test_shrinking_player_count_clamps_fixed_speaker(
    registry: StaticDataRegistry,
) -> None:
    """T-0512: a PUT that shrinks the player count while still carrying the
    old fixed ``speakerIndex`` clamps it to the last seat instead of 422ing
    the whole count change; a PATCH out of range still 422s."""
    client = _client(registry)
    _put_draft(client, speakerIndex=2)
    two = {
        "slots": [_slot("Host"), _slot("")],
        "mapString": "",
        "step": 0,
        "speakerIndex": 2,  # stale: only two seats now
    }
    res = client.put("/lobby/draft", json={"draft": two})
    assert res.status_code == 200, res.text
    assert res.json()["draft"]["speakerIndex"] == 1
    assert len(res.json()["draft"]["slots"]) == 2
    # The PATCH path stays strict (no silent clamp of a live edit).
    assert client.patch("/lobby/draft", json={"speakerIndex": 5}).status_code == 422


def test_custom_chess_clock_change_reaches_the_lobby_log(
    registry: StaticDataRegistry,
) -> None:
    """T-0512: changing the custom clock VALUES (not just the preset) writes
    a ``clock_changed`` system line with the new chessClock params."""
    client = _client(registry)
    _put_draft(
        client,
        clockPreset="custom",
        chessClock={"total_minutes": 60, "increment_seconds": 30},
    )
    guest = _guest_headers(client)
    res = client.patch(
        "/lobby/draft",
        json={"chessClock": {"total_minutes": 90, "increment_seconds": 45}},
    )
    assert res.status_code == 200, res.text
    log = client.get("/lobby/chat?after=0", headers=guest).json()["messages"]
    assert any(
        m["kind"] == "system"
        and m["code"] == "clock_changed"
        and m["params"] == {"chessClock": {"total_minutes": 90, "increment_seconds": 45}}
        for m in log
    )
    # Re-sending the same values adds nothing.
    seq = log[-1]["seq"] if log else 0
    assert (
        client.patch(
            "/lobby/draft",
            json={"chessClock": {"total_minutes": 90, "increment_seconds": 45}},
        ).status_code
        == 200
    )
    fresh = client.get(f"/lobby/chat?after={seq}", headers=guest).json()["messages"]
    assert fresh == []


def test_clean_chess_clock_increment_defaults_to_zero() -> None:
    assert lobby_draft.clean_chess_clock({"total_minutes": 60}) == {
        "total_minutes": 60,
        "increment_seconds": 0,
    }
    assert lobby_draft.clean_chess_clock(None) is None
    with pytest.raises(ValueError):
        lobby_draft.clean_chess_clock({"total_minutes": True})

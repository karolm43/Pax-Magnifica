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


def test_first_put_clamps_a_stale_fixed_speaker(
    registry: StaticDataRegistry,
) -> None:
    """T-0512 (kept under T-0533): the FIRST PUT still clamps a fixed
    ``speakerIndex`` past the last seat to the last seat instead of 422ing the
    whole draft; a PATCH out of range still 422s. (Shrinking the count itself
    after opening is now fixed — see the fixed-field tests below.)"""
    client = _client(registry)
    draft = {
        "slots": [_slot("Host"), _slot("")],
        "mapString": "",
        "step": 0,
        "speakerIndex": 5,  # stale: only two seats
    }
    res = client.put("/lobby/draft", json={"draft": draft})
    assert res.status_code == 200, res.text
    assert res.json()["draft"]["speakerIndex"] == 1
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


# ── Fixed after open + lobby type / faction mode (R44.5c, T-0533) ─────────────

FIXED_PATCHES: list[dict[str, object]] = [
    {"lobbyType": "milty"},
    {"factionMode": "random"},
    {"pax": True},
    {"paxShardCopies": 1},
    {"factionPool": ["sol"]},
    {"drawTwo": True},
]


def test_new_fields_default_and_round_trip(registry: StaticDataRegistry) -> None:
    """An old-shape first PUT (no lobbyType/factionMode keys) is stored with the
    defaults, and explicit values round-trip to the guest."""
    client = _client(registry)
    draft = _put_draft(client)  # no new keys
    assert draft["lobbyType"] == "random"
    assert draft["factionMode"] == "choose"

    client2 = _client(registry)
    draft2 = _put_draft(client2, lobbyType="random", factionMode="random")
    assert draft2["lobbyType"] == "random"
    assert draft2["factionMode"] == "random"
    guest = _guest_headers(client2)
    seen = client2.get("/lobby", headers=guest).json()["draft"]
    assert seen["lobbyType"] == "random"
    assert seen["factionMode"] == "random"
    # (Milty + "random" normalizes to choose instead — attempt 2 test below.)


@pytest.mark.parametrize("patch", FIXED_PATCHES)
def test_fixed_fields_refused_after_open_via_patch(
    registry: StaticDataRegistry, patch: dict[str, object]
) -> None:
    client = _client(registry)
    before = _put_draft(client, pax=False, paxShardCopies=2, factionPool=None, drawTwo=False)
    res = client.patch("/lobby/draft", json=patch)
    assert res.status_code == 422, res.text
    assert "fixed when the lobby opened" in res.json()["detail"]
    after = client.get("/lobby").json()["draft"]
    for key in patch:
        assert after[key] == before[key]


def test_fixed_fields_refused_after_open_via_put(registry: StaticDataRegistry) -> None:
    client = _client(registry)
    _put_draft(client, pax=True, lobbyType="random")
    changed_type = {
        "slots": [_slot("Host"), _slot(""), _slot("", "BOT")],
        "mapString": "",
        "step": 0,
        "pax": True,
        "lobbyType": "milty",
    }
    res = client.put("/lobby/draft", json={"draft": changed_type})
    assert res.status_code == 422, res.text
    assert client.get("/lobby").json()["draft"]["lobbyType"] == "random"

    flipped_pax = {**changed_type, "lobbyType": "random", "pax": False}
    res2 = client.put("/lobby/draft", json={"draft": flipped_pax})
    assert res2.status_code == 422, res2.text


def test_player_count_fixed_after_open_via_put(registry: StaticDataRegistry) -> None:
    client = _client(registry)
    _put_draft(client)
    two = {"slots": [_slot("Host"), _slot("")], "mapString": "", "step": 0}
    res = client.put("/lobby/draft", json={"draft": two})
    assert res.status_code == 422, res.text
    assert "player count is fixed" in res.json()["detail"]


def test_editable_fields_still_patch_after_open(registry: StaticDataRegistry) -> None:
    client = _client(registry)
    _put_draft(client)
    patches: list[dict[str, object]] = [
        {"vpsToWin": 14},
        {"undoPolicy": "host"},
        {"clockPreset": "blitz"},
        {"mapString": "6p-random"},
        {"speakerIndex": 1},
    ]
    for patch in patches:
        res = client.patch("/lobby/draft", json=patch)
        assert res.status_code == 200, (patch, res.text)
        for key, value in patch.items():
            assert res.json()["draft"][key] == value


def test_resending_same_fixed_values_is_allowed(registry: StaticDataRegistry) -> None:
    """Idempotent retry (StrictMode double PUT / a client re-send): identical
    fixed values are not a change."""
    client = _client(registry)
    first = _put_draft(client, lobbyType="milty", pax=True, paxShardCopies=2)
    again = {
        "slots": [_slot("Host"), _slot(""), _slot("", "BOT")],
        "mapString": "",
        "step": 0,
        "lobbyType": "milty",
        "pax": True,
        "paxShardCopies": 2,
        "vpsToWin": 12,
    }
    res = client.put("/lobby/draft", json={"draft": again})
    assert res.status_code == 200, res.text
    assert res.json()["draft"]["vpsToWin"] == 12
    assert res.json()["draft"]["lobbyType"] == first["lobbyType"]
    patch = client.patch("/lobby/draft", json={"lobbyType": "milty", "pax": True})
    assert patch.status_code == 200, patch.text


def test_reset_reopens_fixed_fields(registry: StaticDataRegistry) -> None:
    client = _client(registry)
    _put_draft(client, lobbyType="random", pax=False)
    assert client.patch("/lobby/draft", json={"lobbyType": "milty"}).status_code == 422
    assert client.post("/lobby/open", json={"reset": True}).status_code == 200
    draft = _put_draft(client, lobbyType="milty", pax=True)
    assert draft["lobbyType"] == "milty"
    assert draft["pax"] is True


def test_invalid_new_field_values_are_422(registry: StaticDataRegistry) -> None:
    client = _client(registry)
    _put_draft(client)
    assert client.patch("/lobby/draft", json={"lobbyType": "texas"}).status_code == 422
    assert client.patch("/lobby/draft", json={"factionMode": "bags"}).status_code == 422
    raw = {"slots": [_slot("Host")], "mapString": "", "step": 0, "lobbyType": "texas"}
    res = client.put("/lobby/draft", json={"draft": raw})
    assert res.status_code == 422, res.text


def test_random_faction_mode_forces_random_and_refuses_picks(
    registry: StaticDataRegistry,
) -> None:
    client = _client(registry)
    draft = {
        "slots": [
            _slot("Host"),
            {**_slot("Ania"), "factionId": "sol", "startingTech": ["amd"]},
            _slot("", "BOT"),
        ],
        "mapString": "",
        "step": 0,
        "factionMode": "random",
    }
    res = client.put("/lobby/draft", json={"draft": draft})
    assert res.status_code == 200, res.text
    for slot in res.json()["draft"]["slots"]:
        assert slot["factionId"] == lobby_draft.RANDOM_FACTION

    guest = _guest_headers(client)
    refused = client.patch(
        "/lobby/draft",
        json={"slots": {"1": {"factionId": "hacan"}}},
        headers=guest,
    )
    assert refused.status_code == 422, refused.text
    refused_host = client.patch(
        "/lobby/draft", json={"slots": {"0": {"factionId": "hacan"}}}
    )
    assert refused_host.status_code == 422, refused_host.text
    # Clearing back to Random is not a pick and stays legal.
    ok = client.patch(
        "/lobby/draft",
        json={"slots": {"1": {"factionId": lobby_draft.RANDOM_FACTION}}},
        headers=guest,
    )
    assert ok.status_code == 200, ok.text


def test_old_draft_with_starting_tech_loads_and_guest_cannot_patch_it(
    registry: StaticDataRegistry,
) -> None:
    """T-0595: starting technology left the lobby — an old draft carrying the
    key still loads (ignored), but the key is no longer a guest-editable field."""
    client = _client(registry)
    draft = {
        "slots": [
            {**_slot("Host"), "factionId": "sol", "startingTech": ["amd"]},
            _slot(""),
            _slot("", "BOT"),
        ],
        "mapString": "",
        "step": 0,
    }
    res = client.put("/lobby/draft", json={"draft": draft})
    assert res.status_code == 200, res.text
    assert res.json()["draft"]["slots"][0]["factionId"] == "sol"

    guest = _guest_headers(client)
    refused = client.patch(
        "/lobby/draft",
        json={"slots": {"1": {"startingTech": ["amd"]}}},
        headers=guest,
    )
    assert refused.status_code == 403, refused.text


def test_choose_mode_still_allows_guest_pick(registry: StaticDataRegistry) -> None:
    client = _client(registry)
    _put_draft(client)
    guest = _guest_headers(client)
    res = client.patch(
        "/lobby/draft", json={"slots": {"1": {"factionId": "sol"}}}, headers=guest
    )
    assert res.status_code == 200, res.text


def test_old_draft_without_new_fields_patches_with_defaults() -> None:
    """A draft restored from an older save (no lobbyType/factionMode keys) still
    patches: defaults are the current values, so only a real change refuses."""
    draft = lobby_draft.new_draft(
        {"slots": [_slot("Host"), _slot("")], "mapString": "", "step": 0}, 0
    )
    for key in ("lobbyType", "factionMode"):
        draft.pop(key, None)  # simulate the older stored shape
    patched = lobby_draft.apply_patch(draft, "host", True, {"vpsToWin": 12})
    assert patched["vpsToWin"] == 12
    with pytest.raises(ValueError, match="fixed when the lobby opened"):
        lobby_draft.apply_patch(draft, "host", True, {"lobbyType": "milty"})


# ── Attempt 2: Milty has no faction mode; map/speaker are Random-only edits ────


def test_milty_patch_of_map_and_speaker_refused(registry: StaticDataRegistry) -> None:
    """R44.5c: map and first speaker are editable after opening for Random ONLY;
    on a Milty draft changing either is 422 (re-sending the value is fine)."""
    client = _client(registry)
    _put_draft(client, lobbyType="milty")
    assert client.patch("/lobby/draft", json={"mapString": "6p-random"}).status_code == 422
    assert client.patch("/lobby/draft", json={"speakerIndex": 1}).status_code == 422
    assert client.patch("/lobby/draft", json={"mapString": ""}).status_code == 200
    assert client.patch("/lobby/draft", json={"speakerIndex": None}).status_code == 200
    # Editable fields still patch on Milty.
    assert client.patch("/lobby/draft", json={"vpsToWin": 12}).status_code == 200


def test_milty_put_normalizes_random_only_fields(
    registry: StaticDataRegistry,
) -> None:
    """Milty has no faction mode: a PUT carrying factionMode="random" (plus a map
    string / fixed speaker) is normalized — stored as choose with the neutral map
    and speaker, and slot factions are NOT forced to RANDOM."""
    client = _client(registry)
    draft = {
        "slots": [
            {**_slot("Host"), "factionId": "sol"},
            _slot(""),
            _slot("", "BOT"),
            _slot(""),
            _slot(""),
            _slot(""),
        ],
        "mapString": "23 49 77",
        "step": 0,
        "lobbyType": "milty",
        "factionMode": "random",
        "speakerIndex": 2,
    }
    res = client.put("/lobby/draft", json={"draft": draft})
    assert res.status_code == 200, res.text
    stored = res.json()["draft"]
    assert stored["factionMode"] == "choose"
    assert stored["mapString"] == ""
    assert stored["speakerIndex"] is None
    assert stored["slots"][0]["factionId"] == "sol"


def test_random_factions_with_draw_two_is_refused(registry: StaticDataRegistry) -> None:
    """The combination cannot be created: random factions are dealt at start."""
    client = _client(registry)
    raw = {
        "slots": [_slot("Host"), _slot("")],
        "mapString": "",
        "step": 0,
        "factionMode": "random",
        "drawTwo": True,
    }
    res = client.put("/lobby/draft", json={"draft": raw})
    assert res.status_code == 422, res.text
    assert client.get("/lobby").json()["draft"] is None


def test_clean_chess_clock_increment_defaults_to_zero() -> None:
    assert lobby_draft.clean_chess_clock({"total_minutes": 60}) == {
        "total_minutes": 60,
        "increment_seconds": 0,
    }
    assert lobby_draft.clean_chess_clock(None) is None
    with pytest.raises(ValueError):
        lobby_draft.clean_chess_clock({"total_minutes": True})

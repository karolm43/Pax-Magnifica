"""Milty lobby API (R44.5d, T-0534): generate/accept/start/ban/pick/bots, game start.

The host preview from ``/lobby/milty/generate`` is stateless, so a guest's
lobby view (the only lobby broadcast/poll path) carries no slices or factions
until the host accepts; after acceptance the draft is public to every member.
"""

from __future__ import annotations

import copy
import random
from typing import Any

import pytest
from fastapi.testclient import TestClient

from src.api import lobby_draft
from src.api.app import create_app
from src.api.context import SEATS_META_KEY
from src.api.seats import SEAT_TOKEN_HEADER
from src.core.event_store import EventStore
from src.core.map_string import build_grid_from_map_string
from src.core.milty_draft import HOME_POSITIONS, draw_factions
from src.core.milty_slices import (
    SliceSettings,
    generate_slices,
    slice_positions,
    slice_value,
    tile_tiers,
)
from src.core.registry import StaticDataRegistry
from tests.setup_helpers import close_client, enter_client

REMOTE = {"X-Forwarded-For": "10.147.17.5"}


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    return StaticDataRegistry()


@pytest.fixture(scope="module")
def proposal(registry: StaticDataRegistry) -> dict[str, Any]:
    """One generated proposal, reused as the accepted draft in fresh lobbies."""
    slices = [list(tiles) for tiles in generate_slices(registry, random.Random(42), 6)]
    return {
        "slices": slices,
        "factions": draw_factions(registry, random.Random(42), 6, False),
        "factions_with_bans": draw_factions(registry, random.Random(42), 6, True),
    }


def _slot(name: str, control: str = "HUMAN") -> dict[str, object]:
    return {"name": name, "controlType": control, "factionId": "", "color": "", "seat": None}


def _six_slots() -> list[dict[str, object]]:
    return [_slot("Host"), _slot(""), *[_slot("", "BOT") for _ in range(4)]]


def _client(registry: StaticDataRegistry) -> TestClient:
    client = enter_client(create_app(registry=registry, store=EventStore(":memory:")))
    assert client.post("/lobby/open", json={"reset": True}).status_code == 200
    return client


def _put_draft(
    client: TestClient, slots: list[dict[str, object]] | None = None, **settings: object
) -> dict[str, Any]:
    # The stored Milty settings (attempt 2): the proposal fixture is a
    # 6-slice / 6-faction draft, so the defaults here must match it.
    milty_settings: dict[str, object] = {
        "sliceCount": 6,
        "factionCount": 6,
        "bans": False,
    }
    supplied = settings.pop("miltySettings", None)
    if isinstance(supplied, dict):
        milty_settings.update(supplied)
    draft: dict[str, object] = {
        "slots": slots if slots is not None else _six_slots(),
        "mapString": "",
        "step": 0,
        "lobbyType": "milty",
        "pax": False,
        "miltySettings": milty_settings,
        **settings,
    }
    res = client.put("/lobby/draft", json={"draft": draft})
    assert res.status_code == 200, res.text
    result: dict[str, Any] = res.json()["draft"]
    return result


def _join(client: TestClient, name: str = "Ania") -> dict[str, str]:
    res = client.post("/lobby/join", json={"name": name}, headers=REMOTE)
    assert res.status_code == 200, res.text
    return {SEAT_TOKEN_HEADER: res.json()["token"], **REMOTE}


def _view(client: TestClient, headers: dict[str, str] | None = None) -> dict[str, Any]:
    res = client.get("/lobby", headers=headers)
    assert res.status_code == 200, res.text
    body: dict[str, Any] = res.json()
    return body


def _milty(client: TestClient, headers: dict[str, str] | None = None) -> dict[str, Any]:
    view = _view(client, headers)
    milty: dict[str, Any] = view["draft"]["milty"]
    assert view["milty"] == milty
    assert view["miltyMap"] == milty["mapString"]
    return milty


def _accept(
    client: TestClient,
    proposal: dict[str, Any],
    *,
    bans: bool = False,
    slices: list[list[str]] | None = None,
    factions: list[str] | None = None,
    slice_count: int | None = None,
    faction_count: int | None = None,
) -> Any:
    pool = factions if factions is not None else (
        proposal["factions_with_bans"] if bans else proposal["factions"]
    )
    given_slices = copy.deepcopy(slices if slices is not None else proposal["slices"])
    return client.post(
        "/lobby/milty/accept",
        json={
            "sliceCount": slice_count if slice_count is not None else len(given_slices),
            "factionCount": faction_count if faction_count is not None else 6,
            "bans": bans,
            "slices": given_slices,
            "factions": list(pool),
        },
    )


def _accepted_client(
    registry: StaticDataRegistry, proposal: dict[str, Any], *, bans: bool = False
) -> TestClient:
    client = _client(registry)
    _put_draft(client, miltySettings={"bans": bans})
    # Joining opens only after accept (T-0599 attempt 2).
    res = _accept(client, proposal, bans=bans)
    assert res.status_code == 200, res.text
    _join(client)
    return client


def _first_legal(milty: dict[str, Any]) -> tuple[str, Any]:
    legal = milty["legalActions"]
    if milty["currentTurn"]["action"] == "ban":
        return "ban", legal["ban"][0]
    for kind in ("slice", "faction", "position"):
        if legal[kind]:
            return kind, legal[kind][0]
    raise AssertionError("no legal action")


def _act_current(client: TestClient, headers: dict[str, str] | None = None) -> Any:
    milty = _milty(client, headers)
    kind, value = _first_legal(milty)
    if kind == "ban":
        return client.post("/lobby/milty/ban", json={"factionId": value}, headers=headers)
    return client.post(
        "/lobby/milty/pick", json={"kind": kind, "value": value}, headers=headers
    )


def _drive_to_done(
    client: TestClient,
    guest_headers: dict[int, dict[str, str]] | None = None,
    *,
    human_seats: frozenset[int] = frozenset({0, 1}),
) -> dict[str, Any]:
    """Act for every human turn (bots must already have chained server-side)."""
    headers_by_seat = guest_headers or {}
    for _ in range(60):
        milty = _milty(client)
        if milty["phase"] == "done":
            return _view(client)
        turn = milty["currentTurn"]
        assert turn is not None
        seat = int(turn["seat"])
        assert seat in human_seats, f"bot turn for seat {seat} leaked to the client"
        res = _act_current(client, headers_by_seat.get(seat))
        assert res.status_code == 200, res.text
    raise AssertionError("draft did not finish")


def _new_game_players(slots: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Request players in slot order, with deliberately wrong draft fields."""
    return [
        {
            "name": str(slot.get("name") or f"Bot {index + 1}"),
            "faction_id": "sol",
            "home_position": "301",
            "control_type": slot.get("controlType", "HUMAN"),
            **({"difficulty": "EASY"} if slot.get("controlType") == "BOT" else {}),
        }
        for index, slot in enumerate(slots)
    ]


def _restarted_lobby_view(registry: StaticDataRegistry, seats_json: str) -> dict[str, Any]:
    """A fresh app whose seats load from the persisted lobby JSON (restart)."""
    store = EventStore(":memory:")
    store.set_meta(SEATS_META_KEY, seats_json)
    client = enter_client(create_app(registry=registry, store=store))
    try:
        return _view(client)
    finally:
        close_client(client)


def _use_milty_seed(client: TestClient, seed: int) -> None:
    """Inject the server-side Milty RNG (attempt 2): start/bot turns draw
    from the app factory, never from a client-supplied seed."""
    ctx = client.app.state.ctx  # type: ignore[attr-defined]
    ctx.milty_rng = lambda: random.Random(seed)


def _seed_starting_with(prefix: list[int]) -> int:
    for seed in range(1000):
        order = list(range(6))
        random.Random(seed).shuffle(order)
        if order[: len(prefix)] == prefix:
            return seed
    raise AssertionError("no seed")  # pragma: no cover


# --- generate --------------------------------------------------------------------


def test_generate_is_host_only_stateless_and_invisible_to_guests(
    registry: StaticDataRegistry,
) -> None:
    client = _client(registry)
    _put_draft(client)
    # T-0599 attempt 2: no guest can join (or hold a token) before accept, so
    # "invisible to guests" now starts from there being no guest at all.
    before = _view(client)["draft"]

    refused = client.post(
        "/lobby/milty/generate", json={"seed": 42, "sliceCount": 6, "factionCount": 6},
        headers=REMOTE,
    )
    assert refused.status_code in (401, 403), refused.text  # no guest token exists pre-accept

    res = client.post(
        "/lobby/milty/generate", json={"seed": 42, "sliceCount": 6, "factionCount": 6}
    )
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["seed"] == 42
    assert body["maxSliceCount"] >= 6
    assert len(body["slices"]) == 6
    assert len(body["factions"]) == 6
    for entry in body["slices"]:
        assert len(entry["tiles"]) == 5
        assert entry["value"] == entry["total"]
        assert entry["breakdown"] and entry["optimal"] and entry["features"]

    # Nothing stored: the host view is unchanged and carries no milty anywhere.
    view = _view(client)
    assert view["draft"] == before
    assert "milty" not in view["draft"]
    assert "miltyMap" not in view["draft"]
    assert view["milty"] is None and view["miltyMap"] is None
    assert str(body["slices"][0]["tiles"]) not in view["draft"].__repr__()

    # After accept the same slices become public: a guest joins and sees them.
    accepted = client.post(
        "/lobby/milty/accept",
        json={
            "sliceCount": 6, "factionCount": 6, "bans": False,
            "slices": [s["tiles"] for s in body["slices"]], "factions": body["factions"],
        },
    )
    assert accepted.status_code == 200, accepted.text
    guest = _join(client)
    assert _view(client, guest)["draft"] == _view(client)["draft"]
    assert [s["tiles"] for s in _milty(client, guest)["slices"]] == [
        s["tiles"] for s in body["slices"]
    ]


def test_generate_rerolls_before_accept(registry: StaticDataRegistry) -> None:
    client = _client(registry)
    _put_draft(client)
    first = client.post(
        "/lobby/milty/generate", json={"seed": 42, "sliceCount": 6, "factionCount": 6}
    ).json()

    one = client.post(
        "/lobby/milty/generate",
        json={
            "seed": 43, "sliceCount": 6, "factionCount": 6, "reroll": "slice", "index": 0,
            "slices": [s["tiles"] for s in first["slices"]], "factions": first["factions"],
        },
    )
    assert one.status_code == 200, one.text
    tiles = [s["tiles"] for s in one.json()["slices"]]
    assert tiles[1:] == [s["tiles"] for s in first["slices"][1:]]
    assert one.json()["factions"] == first["factions"]
    assert not set(tiles[0]) & set(t for other in tiles[1:] for t in other)

    fac = client.post(
        "/lobby/milty/generate",
        json={
            "seed": 44, "sliceCount": 6, "factionCount": 6, "reroll": "factions",
            "slices": tiles, "factions": first["factions"],
        },
    )
    assert fac.status_code == 200, fac.text
    assert [s["tiles"] for s in fac.json()["slices"]] == tiles
    assert len(fac.json()["factions"]) == 6

    assert client.post(
        "/lobby/milty/generate", json={"reroll": "slice", "index": 0}
    ).status_code == 422
    assert client.post(
        "/lobby/milty/generate", json={"reroll": "everything"}
    ).status_code == 422
    assert client.post(
        "/lobby/milty/generate", json={"seed": 1, "sliceCount": 3}
    ).status_code == 422


def test_generate_ignores_leftover_draft_of_a_closed_lobby(
    registry: StaticDataRegistry, proposal: dict[str, Any]
) -> None:
    """T-0599: a draft left over from an earlier lobby (persisted in the save
    while the lobby itself is closed) must not refuse the host preview for a
    NEW Milty lobby — neither a Random leftover nor an accepted Milty one."""
    random_client = _client(registry)
    random_draft = {
        "slots": [_slot("Host"), _slot(""), _slot("", "BOT")],
        "mapString": "", "step": 0, "lobbyType": "random",
    }
    assert random_client.put("/lobby/draft", json={"draft": random_draft}).status_code == 200
    assert random_client.post("/lobby/close", json={}).status_code == 200

    res = random_client.post(
        "/lobby/milty/generate", json={"seed": 42, "sliceCount": 6, "factionCount": 6}
    )
    assert res.status_code == 200, res.text
    assert len(res.json()["slices"]) == 6
    assert len(res.json()["factions"]) == 6

    accepted_client = _accepted_client(registry, proposal)
    assert accepted_client.post("/lobby/close", json={}).status_code == 200
    res_accepted = accepted_client.post(
        "/lobby/milty/generate", json={"seed": 42, "sliceCount": 6, "factionCount": 6}
    )
    assert res_accepted.status_code == 200, res_accepted.text
    assert len(res_accepted.json()["slices"]) == 6


def test_generate_still_refuses_a_live_random_lobby(registry: StaticDataRegistry) -> None:
    """T-0599 guard: ignoring the leftover applies only to a CLOSED lobby; a
    live (open) Random lobby's draft still refuses the Milty preview, and a
    live Milty lobby's stored settings stay authoritative (covered below)."""
    client = _client(registry)
    random_draft = {
        "slots": [_slot("Host"), _slot(""), _slot("", "BOT")],
        "mapString": "", "step": 0, "lobbyType": "random",
    }
    assert client.put("/lobby/draft", json={"draft": random_draft}).status_code == 200
    res = client.post(
        "/lobby/milty/generate", json={"seed": 42, "sliceCount": 6, "factionCount": 6}
    )
    assert res.status_code == 422, res.text
    assert "not a Milty" in res.json()["detail"]


def test_creator_preopen_sequence_replaces_leftover_random_draft(
    registry: StaticDataRegistry,
) -> None:
    """T-0599 creator flow (server side): starting from a leftover Random
    draft, the creator's pre-generate sequence — open reset UNLISTED, PUT the
    Milty draft, then generate — succeeds, stays unlisted, and stores no
    preview (no ``milty`` key before accept)."""
    client = _client(registry)
    random_draft = {
        "slots": [_slot("Host"), _slot(""), _slot("", "BOT")],
        "mapString": "", "step": 0, "lobbyType": "random",
    }
    assert client.put("/lobby/draft", json={"draft": random_draft}).status_code == 200

    opened = client.post(
        "/lobby/open",
        json={"reset": True, "name": "Friday", "host_name": "Host", "listed": False},
    )
    assert opened.status_code == 200, opened.text
    assert opened.json()["listed"] is False
    _put_draft(client)

    res = client.post(
        "/lobby/milty/generate", json={"seed": 42, "sliceCount": 6, "factionCount": 6}
    )
    assert res.status_code == 200, res.text
    view = _view(client)
    assert view["listed"] is False
    assert view["draft"]["lobbyType"] == "milty"
    assert view["draft"]["miltySettings"]["sliceCount"] == 6
    assert "milty" not in view["draft"]


def test_guest_join_and_listing_refused_before_milty_accept_allowed_after(
    registry: StaticDataRegistry, proposal: dict[str, Any]
) -> None:
    """T-0599 attempt 2: the prepared (unlisted) Milty lobby is not joinable
    and not listed/advertised before accept — R44 44.5c opens the lobby only
    after accept. After accept, joining and listing work as usual."""
    client = _client(registry)
    _put_draft(client)  # prepared: milty draft stored, nothing accepted yet

    refused = client.post("/lobby/join", json={"name": "Sneaky"}, headers=REMOTE)
    assert refused.status_code == 422, refused.text
    assert "still preparing the Milty draft" in refused.json()["detail"]

    listings = client.get("/lobbies").json()["lobbies"]
    assert all(entry["own"] is not True for entry in listings), listings

    assert _accept(client, proposal).status_code == 200
    joined = client.post("/lobby/join", json={"name": "Ania"}, headers=REMOTE)
    assert joined.status_code == 200, joined.text
    listings_after = client.get("/lobbies").json()["lobbies"]
    assert any(entry["own"] is True for entry in listings_after), listings_after


def test_random_lobby_join_and_listing_unaffected_by_milty_preparing_rule(
    registry: StaticDataRegistry,
) -> None:
    """Guard: the preparing rule is Milty-only — a live Random lobby still
    accepts joins and shows its own ad immediately."""
    client = _client(registry)
    draft = {
        "slots": [_slot("Host"), _slot(""), _slot("", "BOT")],
        "mapString": "", "step": 0, "lobbyType": "random",
    }
    assert client.put("/lobby/draft", json={"draft": draft}).status_code == 200
    assert client.post("/lobby/join", json={"name": "Ania"}, headers=REMOTE).status_code == 200
    listings = client.get("/lobbies").json()["lobbies"]
    assert any(entry["own"] is True for entry in listings), listings


# --- accept ------------------------------------------------------------------------


def test_accept_validates_and_is_visible_to_guests(
    registry: StaticDataRegistry, proposal: dict[str, Any]
) -> None:
    client3 = _client(registry)
    _put_draft(client3)
    # No guest token can exist before accept (attempt 2); an unauthenticated
    # remote caller is refused the host-only accept just the same.
    guest_refused = client3.post(
        "/lobby/milty/accept",
        json={
            "sliceCount": 6, "factionCount": 6, "bans": False,
            "slices": proposal["slices"], "factions": proposal["factions"],
        },
        headers=REMOTE,
    )
    assert guest_refused.status_code in (401, 403), guest_refused.text

    slices: list[list[str]] = copy.deepcopy(proposal["slices"])
    dup = copy.deepcopy(slices)
    dup[1][0] = dup[0][0]
    assert _accept(client3, proposal, slices=dup).status_code == 422
    almost = copy.deepcopy(slices)
    almost[0][0] = "000"  # Mecatol Rex is not in the slice pool
    assert _accept(client3, proposal, slices=almost).status_code == 422
    short = copy.deepcopy(slices)
    short[0] = short[0][:4]
    assert _accept(client3, proposal, slices=short).status_code == 422
    assert _accept(client3, proposal, slice_count=7).status_code == 422
    assert _accept(client3, proposal, faction_count=9).status_code == 422
    bad_factions = list(proposal["factions"])
    bad_factions[0] = "zz_nope"
    assert _accept(client3, proposal, factions=bad_factions).status_code == 422
    dup_factions = list(proposal["factions"])
    dup_factions[1] = dup_factions[0]
    assert _accept(client3, proposal, factions=dup_factions).status_code == 422

    ok = _accept(client3, proposal)
    assert ok.status_code == 200, ok.text
    guest3 = _join(client3)  # guests join only after accept (attempt 2)
    version = _view(client3)["draft"]["version"]
    milty = _milty(client3, guest3)
    assert milty["phase"] == "waiting"
    assert [s["tiles"] for s in milty["slices"]] == slices
    assert milty["factions"] == proposal["factions"]
    assert all(p == {"slice": None, "faction": None, "position": None} for p in milty["picks"])
    assert len(_view(client3, guest3)["miltyMap"].split()) == 36

    # Double-submit: refused cleanly, the accepted draft is untouched.
    assert _accept(client3, proposal).status_code == 422
    assert _view(client3)["draft"]["version"] == version
    assert _milty(client3, guest3)["slices"] == milty["slices"]

    # Reroll / regenerate after accept: fixed.
    assert client3.post(
        "/lobby/milty/generate", json={"seed": 1, "reroll": "all", "sliceCount": 6}
    ).status_code == 422
    assert client3.post(
        "/lobby/milty/generate", json={"seed": 1, "sliceCount": 6}
    ).status_code == 422


def test_accept_refused_for_random_lobby_and_wrong_seat_count(
    registry: StaticDataRegistry, proposal: dict[str, Any]
) -> None:
    random_client = _client(registry)
    draft = {
        "slots": [_slot("Host"), _slot(""), _slot("", "BOT")],
        "mapString": "", "step": 0, "lobbyType": "random",
    }
    assert random_client.put("/lobby/draft", json={"draft": draft}).status_code == 200
    assert _accept(random_client, proposal).status_code == 422

    milty_client = _client(registry)
    _put_draft(milty_client, slots=[_slot("Host"), _slot(""), _slot("", "BOT")])
    assert _accept(milty_client, proposal).status_code == 422


def test_accept_refuses_slices_violating_the_stored_settings(
    registry: StaticDataRegistry, proposal: dict[str, Any]
) -> None:
    def fresh_client(milty_settings: dict[str, Any] | None = None) -> TestClient:
        fresh = _client(registry)
        _put_draft(fresh, miltySettings=milty_settings or {})
        return fresh

    # A crafted set drawn under loose limits: values outside 9..13.
    loose = SliceSettings(
        value_min=0,
        value_max=100,
        min_optimal_resources=0,
        min_optimal_influence=0,
        min_alpha_wormholes=0,
        min_beta_wormholes=0,
        min_legendary_planets=0,
    )
    crafted: list[list[str]] = []
    for seed in range(20):
        candidate = generate_slices(registry, random.Random(seed), 6, loose)
        if any(not 9 <= slice_value(tiles, registry).total <= 13 for tiles in candidate):
            crafted = [list(tiles) for tiles in candidate]
            break
    assert crafted, "no loose set violated the default value range"
    client = fresh_client()
    refused = _accept(client, proposal, slices=crafted)
    assert refused.status_code == 422, refused.text
    assert "value" in refused.json()["detail"]

    # Tier composition: swapping a red tile for a blue one breaks 1H/1M/1L+2R.
    tiers = tile_tiers(registry)
    swapped: list[list[str]] = copy.deepcopy(proposal["slices"])
    red_index = next(i for i, t in enumerate(swapped[0]) if tiers[t] == "red")
    blue_index = next(i for i, t in enumerate(swapped[1]) if tiers[t] != "red")
    swapped[0][red_index], swapped[1][blue_index] = swapped[1][blue_index], swapped[0][red_index]
    refused_tiers = _accept(client, proposal, slices=swapped)
    assert refused_tiers.status_code == 422, refused_tiers.text
    assert "must hold one high" in refused_tiers.json()["detail"]

    # Whole-draft limits from the stored settings, not the body's.
    wormholes = fresh_client({"sliceSettings": {"minAlphaWormholes": 6}})
    refused_alpha = _accept(wormholes, proposal)
    assert refused_alpha.status_code == 422, refused_alpha.text
    assert "alpha wormhole" in refused_alpha.json()["detail"]

    legendaries = fresh_client(
        {"sliceSettings": {"minLegendaryPlanets": 0, "maxLegendaryPlanets": 0}}
    )
    refused_legendary = _accept(legendaries, proposal)
    assert refused_legendary.status_code == 422, refused_legendary.text
    assert "legendary planet" in refused_legendary.json()["detail"]

    optimal = fresh_client({"sliceSettings": {"minOptimalResources": 99}})
    refused_optimal = _accept(optimal, proposal)
    assert refused_optimal.status_code == 422, refused_optimal.text
    assert "optimal resources" in refused_optimal.json()["detail"]


def test_accept_refuses_same_family_and_mentor_factions(
    registry: StaticDataRegistry, proposal: dict[str, Any]
) -> None:
    client = _client(registry)
    _put_draft(client)
    same_family = ["keleresa", "keleresx", *proposal["factions"][2:]]
    refused = _accept(client, proposal, factions=same_family)
    assert refused.status_code == 422, refused.text
    assert "same" in refused.json()["detail"] and "family" in refused.json()["detail"]

    mentor = ["keleresm", "mentak", *proposal["factions"][2:]]  # keleresm's mentor is mentak
    refused_mentor = _accept(client, proposal, factions=mentor)
    assert refused_mentor.status_code == 422, refused_mentor.text
    assert "variant of" in refused_mentor.json()["detail"]


def test_stored_milty_settings_fixed_and_body_loosening_refused(
    registry: StaticDataRegistry, proposal: dict[str, Any]
) -> None:
    client = _client(registry)
    draft = _put_draft(client)
    stored = draft["miltySettings"]
    assert stored["sliceCount"] == 6
    assert stored["factionCount"] == 6
    assert stored["bans"] is False
    assert stored["sliceSettings"]["useTiers"] is True
    assert stored["sliceSettings"]["valueMin"] == 9.0

    changed = {**stored, "sliceCount": 7}
    assert client.patch("/lobby/draft", json={"miltySettings": changed}).status_code == 422
    assert client.patch("/lobby/draft", json={"miltySettings": stored}).status_code == 200

    put_body = {
        "slots": copy.deepcopy(draft["slots"]), "mapString": "", "step": 0,
        "lobbyType": "milty", "pax": False, "miltySettings": changed,
    }
    assert client.put("/lobby/draft", json={"draft": put_body}).status_code == 422

    # Body-supplied settings that differ from the stored ones are refused.
    assert client.post(
        "/lobby/milty/generate", json={"seed": 1, "sliceCount": 7}
    ).status_code == 422
    loosened = client.post(
        "/lobby/milty/generate",
        json={"seed": 1, "sliceSettings": {"valueMin": 0, "valueMax": 100}},
    )
    assert loosened.status_code == 422, loosened.text
    assert "fixed" in loosened.json()["detail"]
    # An identical echo is fine, and the loosened accept stored nothing.
    assert client.post(
        "/lobby/milty/generate", json={"seed": 42, "sliceCount": 6, "factionCount": 6}
    ).status_code == 200
    loosened_accept = client.post(
        "/lobby/milty/accept",
        json={
            "sliceCount": 6, "factionCount": 6, "bans": False,
            "sliceSettings": {"valueMin": 0, "valueMax": 100},
            "slices": proposal["slices"], "factions": proposal["factions"],
        },
    )
    assert loosened_accept.status_code == 422, loosened_accept.text
    assert "fixed" in loosened_accept.json()["detail"]
    assert _accept(client, proposal).status_code == 200
    # Guests exist only after accept (attempt 2); their patch is still refused.
    guest = _join(client)
    assert client.patch(
        "/lobby/draft", json={"miltySettings": changed}, headers=guest
    ).status_code == 403


def test_reroll_factions_validates_the_echoed_slices(
    registry: StaticDataRegistry, proposal: dict[str, Any]
) -> None:
    client = _client(registry)
    _put_draft(client)
    slices: list[list[str]] = copy.deepcopy(proposal["slices"])

    def reroll(given: list[list[str]]) -> Any:
        return client.post(
            "/lobby/milty/generate",
            json={"seed": 3, "reroll": "factions", "slices": given},
        )

    duplicated = copy.deepcopy(slices)
    duplicated[1][0] = duplicated[0][0]
    assert reroll(duplicated).status_code == 422
    unknown = copy.deepcopy(slices)
    unknown[0][0] = "000"
    assert reroll(unknown).status_code == 422
    assert reroll(slices[:5]).status_code == 422  # not the stored slice count
    tiers = tile_tiers(registry)
    swapped = copy.deepcopy(slices)
    red_index = next(i for i, t in enumerate(swapped[0]) if tiers[t] == "red")
    blue_index = next(i for i, t in enumerate(swapped[1]) if tiers[t] != "red")
    swapped[0][red_index], swapped[1][blue_index] = (
        swapped[1][blue_index],
        swapped[0][red_index],
    )
    bad_tiers = reroll(swapped)
    assert bad_tiers.status_code == 422, bad_tiers.text
    assert "must hold one high" in bad_tiers.json()["detail"]
    assert reroll(slices).status_code == 200


def test_old_draft_without_milty_settings_gets_defaults() -> None:
    """Defaults for old drafts (attempt 2): a stored draft predating the key
    reads as the Milty defaults, and changing them is still refused."""
    draft = lobby_draft.new_draft(
        {"slots": [_slot("Host"), _slot("")], "mapString": "", "step": 0, "lobbyType": "milty"},
        0,
    )
    assert draft["miltySettings"] == {
        "sliceCount": 7,
        "factionCount": 9,
        "bans": False,
        "sliceSettings": SliceSettings().to_dict(),
    }
    draft.pop("miltySettings")  # simulate the older stored shape
    assert lobby_draft.milty_settings_of(draft)["sliceCount"] == 7
    patched = lobby_draft.apply_patch(draft, "host", True, {"vpsToWin": 12})
    assert patched["vpsToWin"] == 12
    with pytest.raises(ValueError, match="fixed when the lobby opened"):
        lobby_draft.apply_patch(draft, "host", True, {"miltySettings": {"sliceCount": 8}})


# --- fixed after open ----------------------------------------------------------------


def test_patch_cannot_change_milty_faction_seat_or_speaker(
    registry: StaticDataRegistry, proposal: dict[str, Any]
) -> None:
    client = _accepted_client(registry, proposal)
    assert client.patch("/lobby/draft", json={"milty": {"draft": {}}}).status_code == 422
    assert client.patch("/lobby/draft", json={"miltyMap": "1 2 3"}).status_code == 422
    assert client.patch(
        "/lobby/draft", json={"slots": {"0": {"factionId": "sol"}}}
    ).status_code == 422
    assert client.patch(
        "/lobby/draft", json={"slots": {"0": {"seat": 3}}}
    ).status_code == 422
    assert client.patch("/lobby/draft", json={"speakerIndex": 1}).status_code == 422
    # Colours and names still patch.
    assert client.patch(
        "/lobby/draft", json={"slots": {"0": {"color": "blue", "name": "Boss"}}}
    ).status_code == 200
    # Re-sending the same fixed values is a harmless retry.
    current = _view(client)["draft"]["slots"][0]
    assert client.patch(
        "/lobby/draft",
        json={"slots": {"0": {"factionId": current["factionId"], "seat": current["seat"]}}},
    ).status_code == 200

    # A PUT carrying a milty cannot set or change it; changing a fixed slot
    # field through a PUT is refused too.
    view_draft = _view(client)["draft"]
    slots = copy.deepcopy(view_draft["slots"])
    put_body = {
        "slots": slots, "mapString": "", "step": 0, "lobbyType": "milty", "pax": False,
        "miltySettings": copy.deepcopy(view_draft["miltySettings"]),
        "milty": {"draft": {"phase": "done"}},
    }
    put = client.put("/lobby/draft", json={"draft": put_body})
    assert put.status_code == 200, put.text
    assert [s["tiles"] for s in put.json()["draft"]["milty"]["slices"]] == proposal["slices"]
    changed = copy.deepcopy(put_body)
    changed["slots"] = copy.deepcopy(slots)
    changed["slots"][0]["factionId"] = "sol"
    assert client.put("/lobby/draft", json={"draft": changed}).status_code == 422


def test_guest_patch_of_faction_and_seat_refused_but_color_ok(
    registry: StaticDataRegistry, proposal: dict[str, Any]
) -> None:
    client = _client(registry)
    _put_draft(client)
    assert _accept(client, proposal).status_code == 200
    guest = _join(client)
    assert client.patch(
        "/lobby/draft", json={"slots": {"1": {"factionId": "sol"}}}, headers=guest
    ).status_code == 422
    assert client.patch(
        "/lobby/draft", json={"slots": {"1": {"seat": 4}}}, headers=guest
    ).status_code == 422
    assert client.patch(
        "/lobby/draft", json={"slots": {"1": {"color": "purple"}}}, headers=guest
    ).status_code == 200


def test_put_cannot_set_milty_on_a_fresh_lobby(registry: StaticDataRegistry) -> None:
    client = _client(registry)
    draft: dict[str, Any] = {
        "slots": _six_slots(), "mapString": "", "step": 0, "lobbyType": "milty",
        "pax": False, "milty": {"draft": {}, "config": {}, "sliceValues": []},
    }
    res = client.put("/lobby/draft", json={"draft": draft})
    assert res.status_code == 200, res.text
    assert "milty" not in res.json()["draft"]


# --- start / ban / pick ----------------------------------------------------------------


def test_start_refused_with_empty_seat_and_for_guests(
    registry: StaticDataRegistry, proposal: dict[str, Any]
) -> None:
    client = _client(registry)
    _put_draft(client)
    assert _accept(client, proposal).status_code == 200
    guest = _join(client)  # fills seat 2; the guest still may not start it
    assert client.post("/lobby/milty/start", json={"seed": 1}, headers=guest).status_code == 403

    empty_client = _client(registry)
    _put_draft(empty_client)
    assert _accept(empty_client, proposal).status_code == 200
    res = empty_client.post("/lobby/milty/start", json={"seed": 1})
    assert res.status_code == 422, res.text
    assert "2" in res.json()["detail"]  # seat 2 (1-based) is the empty human seat
    assert _milty(empty_client)["phase"] == "waiting"


def test_full_draft_with_bans_two_humans_and_four_bots(
    registry: StaticDataRegistry, proposal: dict[str, Any]
) -> None:
    client = _client(registry)
    _put_draft(client, miltySettings={"bans": True})
    assert _accept(client, proposal, bans=True).status_code == 200
    guest = _join(client)

    started = client.post("/lobby/milty/start", json={})
    assert started.status_code == 200, started.text
    milty = _milty(client, guest)
    assert milty["phase"] in ("banning", "picking")
    assert milty["currentTurn"] is not None
    assert milty["currentTurn"]["seat"] in (0, 1)  # bots already chained

    _drive_to_done(client, {1: guest})
    milty = _milty(client, guest)
    assert milty["phase"] == "done"
    assert len(milty["banned"]) == 6
    assert len(set(milty["banned"].values())) == 6
    assert milty["remainingFactions"] == [
        f for f in proposal["factions_with_bans"] if f not in milty["banned"].values()
    ]
    picks = milty["picks"]
    assert all(p["slice"] is not None and p["faction"] and p["position"] for p in picks)
    assert sorted(p["slice"] for p in picks) == list(range(6))
    assert sorted(p["position"] for p in picks) == [1, 2, 3, 4, 5, 6]
    assert {p["faction"] for p in picks} == set(milty["remainingFactions"])

    log = client.get("/lobby/chat?after=0", headers=guest).json()["messages"]
    codes = [m["code"] for m in log if m["kind"] == "system"]
    assert codes.count("milty_accepted") == 1
    assert codes.count("milty_draft_started") == 1
    assert codes.count("milty_ban") == 6
    assert codes.count("milty_pick") == 18
    assert str(proposal["slices"]) not in repr(log)


def test_several_bots_in_a_row_act_at_once_from_start(
    registry: StaticDataRegistry, proposal: dict[str, Any]
) -> None:
    client = _client(registry)
    _put_draft(client, miltySettings={"bans": True})
    assert _accept(client, proposal, bans=True).status_code == 200
    _join(client)  # seat 2 filled, so the start itself is legal
    _use_milty_seed(client, _seed_starting_with([3, 4, 5, 2]))  # server RNG: bots first
    # A client seed must be ignored: this one would open with the humans.
    res = client.post("/lobby/milty/start", json={"seed": _seed_starting_with([0, 1])})
    assert res.status_code == 200, res.text
    milty = _milty(client)
    first = milty["history"][:5]
    assert [entry["action"] for entry in first] == ["start", "ban", "ban", "ban", "ban"]
    assert [entry["seat"] for entry in first[1:]] == [3, 4, 5, 2]
    assert milty["currentTurn"]["seat"] in (0, 1)  # a human seat is next


def test_guest_out_of_turn_wrong_seat_and_double_submit(
    registry: StaticDataRegistry, proposal: dict[str, Any]
) -> None:
    client = _client(registry)
    _put_draft(client)
    assert _accept(client, proposal).status_code == 200
    guest = _join(client)
    _use_milty_seed(client, _seed_starting_with([0, 1]))
    assert client.post("/lobby/milty/start", json={}).status_code == 200

    milty = _milty(client, guest)
    turn_seat = int(milty["currentTurn"]["seat"])
    kind, value = _first_legal(milty)
    payload = {"kind": kind, "value": value}
    if turn_seat == 1:
        # Guest's turn: acting for the host's seat is the wrong actor.
        assert turn_seat == 1
        wrong = client.post(
            "/lobby/milty/pick", json={**payload, "seat": 0}, headers=guest
        )
        assert wrong.status_code == 403, wrong.text
    else:
        # Host's turn: the guest may not act at all (403), and naming their
        # own not-yet-due seat is a turn refusal from the draft rules (422).
        no_seat = client.post("/lobby/milty/pick", json=payload, headers=guest)
        assert no_seat.status_code == 403, no_seat.text
        own_seat = client.post(
            "/lobby/milty/pick", json={**payload, "seat": 1}, headers=guest
        )
        assert own_seat.status_code == 422, own_seat.text

    # The host may pick for any seat (here: whoever's turn it is).
    acted = client.post("/lobby/milty/pick", json=payload)
    assert acted.status_code == 200, acted.text
    picks_after = copy.deepcopy(_milty(client)["picks"])
    # Repeating the identical pick is refused cleanly, never duplicated.
    again = client.post("/lobby/milty/pick", json=payload)
    assert again.status_code == 422, again.text
    assert _milty(client)["picks"] == picks_after


@pytest.mark.parametrize("bans", [False, True])
def test_admin_guest_picks_and_bans_only_for_the_own_seat(
    registry: StaticDataRegistry, proposal: dict[str, Any], bans: bool
) -> None:
    client = _client(registry)
    _put_draft(client, miltySettings={"bans": bans})
    assert _accept(client, proposal, bans=bans).status_code == 200
    app = client.app
    app.state.accounts.create_admin("Root", "correct horse battery")  # type: ignore[attr-defined]
    admin = enter_client(app)
    login = {"nick": "Root", "password": "correct horse battery"}
    assert admin.post("/account/login", json=login, headers=REMOTE).status_code == 200
    seat = _join(admin, "Root")
    assert admin.get("/network/me", headers=seat).json()["admin"] is True
    _use_milty_seed(client, _seed_starting_with([0, 1]))
    assert client.post("/lobby/milty/start", json={}).status_code == 200

    before = _milty(client)
    assert before["currentTurn"]["seat"] == 0  # the host's turn; Root sits second
    kind, value = _first_legal(before)
    assert (kind == "ban") is bans
    path = "/lobby/milty/ban" if bans else "/lobby/milty/pick"
    body = {"factionId": value} if bans else {"kind": kind, "value": value}
    for payload in (body, {**body, "seat": 0}):
        assert admin.post(path, json=payload, headers=seat).status_code == 403
    assert _milty(client) == before
    assert client.post(path, json=body).status_code == 200
    assert _milty(client)["currentTurn"]["seat"] == 1
    assert _act_current(admin, seat).status_code == 200


def test_guest_leaving_mid_draft_keeps_the_seats_picks(
    registry: StaticDataRegistry, proposal: dict[str, Any]
) -> None:
    client = _client(registry)
    _put_draft(client)
    assert _accept(client, proposal).status_code == 200
    guest = _join(client)
    assert client.post("/lobby/milty/start", json={}).status_code == 200

    # The host acts for everyone until the guest's seat holds a pick.
    for _ in range(30):
        if _milty(client)["picks"][1] != {"slice": None, "faction": None, "position": None}:
            break
        assert _act_current(client).status_code == 200
    kept = copy.deepcopy(_milty(client)["picks"][1])
    assert kept != {"slice": None, "faction": None, "position": None}

    assert client.post("/lobby/leave", json={}, headers=guest).status_code == 200
    view = _view(client)
    assert view["draft"]["owners"][1] is None
    assert view["draft"]["milty"]["picks"][1] == kept

    newcomer = _join(client, "Bartek")
    view = _view(client, newcomer)
    assert view["draft"]["owners"][1] is not None
    assert view["draft"]["milty"]["picks"][1] == kept

    _drive_to_done(client, {1: newcomer})
    final_picks = _milty(client)["picks"][1]
    for field, kept_value in kept.items():
        if kept_value is not None:
            assert final_picks[field] == kept_value


# --- /game/new -----------------------------------------------------------------------


def test_game_new_before_done_refused_and_after_done_uses_the_draft(
    registry: StaticDataRegistry, proposal: dict[str, Any]
) -> None:
    client = _client(registry)
    _put_draft(client)
    assert _accept(client, proposal).status_code == 200
    _join(client)
    slots = _view(client)["draft"]["slots"]
    players = _new_game_players(slots)

    early = client.post(
        "/game/new",
        json={"players": players, "map_string": "23 49", "speaker_index": 5, "seed": 99},
    )
    assert early.status_code == 422, early.text

    assert client.post("/lobby/milty/start", json={}).status_code == 200
    final = _drive_to_done(client)
    picks = final["draft"]["milty"]["picks"]
    speaker_seat = next(i for i, p in enumerate(picks) if p["position"] == 1)

    res = client.post(
        "/game/new",
        json={"players": players, "map_string": "23 49", "speaker_index": 5, "seed": 99},
    )
    assert res.status_code == 200, res.text
    state = client.get("/state").json()["state"]
    for seat, seat_picks in enumerate(picks):
        player = state["players"][f"p{seat + 1}"]
        assert player["faction"] == seat_picks["faction"]
        assert player["home_position"] == HOME_POSITIONS[seat_picks["position"] - 1]
    assert state["speaker_id"] == f"p{speaker_seat + 1}"
    assert state["players"][state["speaker_id"]]["home_position"] == "301"

    # The assembled map parses back to the picked slices at the picked homes.
    milty_map = _view(client)["miltyMap"]
    grid = build_grid_from_map_string(milty_map, registry)
    systems = {t["position"]: t["system_id"] for t in res.json()["tiles"]}
    for seat_picks in picks:
        home = HOME_POSITIONS[seat_picks["position"] - 1]
        tiles = proposal["slices"][seat_picks["slice"]]
        for position, tile in zip(slice_positions(home), tiles, strict=True):
            assert systems[position] == tile
            assert grid.system_id_at(position) == tile

    # Once the game started every Milty endpoint is locked (409).
    assert client.post("/lobby/milty/generate", json={"seed": 1}).status_code == 409
    assert client.post("/lobby/milty/start", json={"seed": 1}).status_code == 409
    assert _accept(client, proposal).status_code == 409


# --- persistence ----------------------------------------------------------------------


def test_milty_draft_round_trips_through_restart_in_every_phase(
    registry: StaticDataRegistry, proposal: dict[str, Any]
) -> None:
    client = _client(registry)
    _put_draft(client, miltySettings={"bans": True})
    seats = client.app.state.ctx.seats  # type: ignore[attr-defined]

    # An old-shape lobby (no milty yet) still loads after a restart.
    before_accept = _restarted_lobby_view(registry, seats.to_json())
    assert "milty" not in before_accept["draft"]

    assert _accept(client, proposal, bans=True).status_code == 200
    guest = _join(client)  # guests join only after accept (attempt 2)
    waiting = _milty(client)
    assert waiting["phase"] == "waiting"
    restarted = _restarted_lobby_view(registry, seats.to_json())
    assert restarted["draft"]["milty"] == waiting

    _use_milty_seed(client, _seed_starting_with([0, 1]))
    assert client.post("/lobby/milty/start", json={}).status_code == 200
    banning = _milty(client)
    assert banning["phase"] == "banning"
    assert _restarted_lobby_view(registry, seats.to_json())["draft"]["milty"] == banning

    # Drive into the picking phase and snapshot it there too.
    for _ in range(12):
        if _milty(client)["phase"] == "picking":
            break
        assert _act_current(
            client, guest if _milty(client)["currentTurn"]["seat"] == 1 else None
        ).status_code == 200
    picking = _milty(client)
    assert picking["phase"] == "picking"
    assert _restarted_lobby_view(registry, seats.to_json())["draft"]["milty"] == picking

    _drive_to_done(client, {1: guest})
    done = _milty(client)
    assert done["phase"] == "done"
    assert _restarted_lobby_view(registry, seats.to_json())["draft"]["milty"] == done

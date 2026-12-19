"""Neutral units: SUSTAIN DAMAGE before losses, and the speaker's decisions outside combat.

``R_neutral_units`` notes/9 - neutral units with SUSTAIN DAMAGE cancel hits BEFORE the remaining
hits are assigned (the dreadnought sustains, the cheaper destroyer is not destroyed) - and
notes/10.1 - during combat hits always follow the neutral reference card, while OUTSIDE combat
(Space Cannon, Bombardment) the speaker chooses which neutral units are hit.

Each test marks the ``@ruling(...)`` point it checks (guard ``tests/test_ruling_coverage.py``).
"""

from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient

from src.api.app import create_app
from src.core import battle, invasion, space_cannon
from src.core.event_store import EventStore
from src.core.game_state import (
    GameState,
    Phase,
    PlayerState,
    SystemState,
    TacticalStep,
)
from src.core.hex_grid import HexGrid
from src.core.invasion import BombardAssignment
from src.core.neutral import NEUTRAL_PLAYER_ID
from src.core.registry import StaticDataRegistry
from tests.rulings import ruling

_TILE = "09"  # two planets: maaluuk (west) and druaa
_PLANET = "maaluuk"
_NEUTRAL = NEUTRAL_PLAYER_ID


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    return StaticDataRegistry()


def _grid() -> HexGrid:
    grid = HexGrid()
    grid.place_system("000", _TILE, anomalies=set())
    grid.build_edges()
    return grid


def _state(
    space: dict[str, dict[str, int]] | None = None,
    planets: dict[str, dict[str, dict[str, int]]] | None = None,
    *,
    speaker: str = "p2",
    step: TacticalStep = TacticalStep.SPACE_CANNON,
) -> GameState:
    """p1 is the active player in system 000; p2 is the speaker (decides for the neutral units)."""
    system = SystemState(position="000", system_id=_TILE)
    for pid, by_type in (space or {}).items():
        system.space_units[pid] = dict(by_type)
    for planet, by_player in (planets or {}).items():
        for pid, by_type in by_player.items():
            system.planet_units.setdefault(planet, {})[pid] = dict(by_type)
    return GameState(
        phase=Phase.ACTION,
        active_player_id="p1",
        active_system="000",
        tactical_step=step,
        speaker_id=speaker,
        seating_order=["p1", "p2"],
        players={pid: PlayerState(player_id=pid, color=pid) for pid in ("p1", "p2")},
        systems={"000": system},
        rng_seed=1,
    )


def _neutral_units(
    state: GameState, registry: StaticDataRegistry
) -> tuple[list[battle.CombatUnit], dict[str, float]]:
    """Neutral ships in the space area of 000 with their costs (from the unit data)."""
    units = battle.combat_units(
        state, _grid(), registry, kind="space", position="000", planet=None,
        player_id=_NEUTRAL,
    )
    costs = {
        u.base_type: (registry.units[u.unit_id].cost or 0.0)
        for u in units
        if u.unit_id in registry.units
    }
    return units, costs


def _client(registry: StaticDataRegistry, state: GameState) -> TestClient:
    app = create_app(registry=registry, store=EventStore(":memory:"), initial_state=state)
    return TestClient(app)


# ===================================================================== notes/9: SUSTAIN DAMAGE


@ruling("R_neutral_units/notes/9")
def test_neutral_sustain_damage_preempts_the_reference_card_order(
    registry: StaticDataRegistry,
) -> None:
    """One neutral destroyer + one dreadnought with one hit: the DREADNOUGHT sustains it."""
    state = _state(space={_NEUTRAL: {"destroyer": 1, "dreadnought": 1}})
    units, costs = _neutral_units(state, registry)
    by_type = {u.base_type: u for u in units}
    assert costs["destroyer"] < costs["dreadnought"]  # cheapest = lowest on the reference card

    sustain, destroy, destroy_damaged = battle.neutral_loss_choice(units, costs, 1)
    assert sustain == {"dreadnought": 1}
    assert destroy == {} and destroy_damaged == {}

    # The plan is a real assignment: the dreadnought ends up damaged, nothing is destroyed.
    plan = battle.plan_losses(
        by_type, sustain, destroy, destroy_damaged, 1,
        battle.sustain_cancels(state, _NEUTRAL),
    )
    applied = state.clone()
    battle.apply_losses(applied, "000", "space", _NEUTRAL, by_type, plan)
    system = applied.systems["000"]
    assert system.space_units[_NEUTRAL] == {"destroyer": 1, "dreadnought": 1}
    assert system.damaged_units["space"][_NEUTRAL]["dreadnought"] == 1

    # Spare hits after the sustain still take the cheapest unit (destroyer) - never the reverse.
    sustain, destroy, destroy_damaged = battle.neutral_loss_choice(units, costs, 2)
    assert sustain == {"dreadnought": 1}
    assert destroy == {"destroyer": 1} and destroy_damaged == {}


# ============================================== notes/10.1: the speaker decides outside combat


def _space_cannon_hit(
    state: GameState, registry: StaticDataRegistry, shooter: str = "p1"
) -> GameState:
    """Open the Space Cannon window and fire one PDS die until it hits (dice are seeded)."""
    opened = space_cannon.open_offense(state, _grid(), registry)
    for seed in range(1, 400):
        candidate = opened.clone()
        candidate.rng_seed = seed
        fired = space_cannon.fire_offense(candidate, _grid(), registry, shooter, _NEUTRAL)
        if space_cannon.pending_hits(fired) is not None:
            return fired
    raise AssertionError("no seed produced a Space Cannon hit")


@ruling("R_neutral_units/notes/10.1")
def test_speaker_assigns_space_cannon_hits_against_neutral_ships(
    registry: StaticDataRegistry,
) -> None:
    """Neutral ships are a legal target and the hit plan is the SPEAKER's free choice."""
    state = _state(
        space={_NEUTRAL: {"destroyer": 1, "cruiser": 1}},
        planets={_PLANET: {"p1": {"pds": 1}}},
    )
    assert _NEUTRAL in space_cannon.offense_targets(state, "p1")

    hit = _space_cannon_hit(state, registry)
    pending = space_cannon.pending_hits(hit)
    assert pending is not None
    assert pending.target == _NEUTRAL and pending.hits == 1

    # The active player shot, but decides nothing for the neutral ships.
    with pytest.raises(ValueError, match="decides for the neutral"):
        space_cannon.assign_hits(hit, _NEUTRAL, {"destroyer": 1}, decider="p1", registry=registry)

    # The speaker picks the CRUISER although the destroyer is lower on the reference card:
    # outside combat the order does not bind (notes/10.1).
    after = space_cannon.assign_hits(
        hit, _NEUTRAL, {"cruiser": 1}, decider="p2", registry=registry
    )
    assert after.systems["000"].space_units[_NEUTRAL] == {"destroyer": 1}

    # The speaker may also spend the neutral SUSTAIN DAMAGE the plan was built for.
    tough = _state(
        space={_NEUTRAL: {"destroyer": 1, "dreadnought": 1}},
        planets={_PLANET: {"p1": {"pds": 1}}},
    )
    sustained = space_cannon.assign_hits(
        _space_cannon_hit(tough, registry), _NEUTRAL, None,
        sustain={"dreadnought": 1}, decider="p2", registry=registry,
    )
    system = sustained.systems["000"]
    assert system.space_units[_NEUTRAL] == {"destroyer": 1, "dreadnought": 1}
    assert system.damaged_units["space"][_NEUTRAL]["dreadnought"] == 1


@ruling("R_neutral_units/notes/10.1")
def test_api_only_the_speaker_assigns_space_cannon_hits_against_neutral_ships(
    registry: StaticDataRegistry,
) -> None:
    """``POST /tactical/space-cannon/assign``: the speaker answers for the neutral ships."""
    state = _state(
        space={_NEUTRAL: {"destroyer": 1, "cruiser": 1}},
        planets={_PLANET: {"p1": {"pds": 1}}},
    )
    client = _client(registry, _space_cannon_hit(state, registry))

    panel: dict[str, Any] = client.get("/tactical/space-cannon").json()
    assert panel["pending"]["target"] == _NEUTRAL
    assert {s["baseType"] for s in panel["targetShips"]} == {"destroyer", "cruiser"}

    body = {
        "faction": _NEUTRAL,
        "losses": [{"baseType": "destroyer", "count": 1}],
    }
    denied = client.post(
        "/tactical/space-cannon/assign", json=body, headers={"X-Actor-Id": "p1"}
    )
    assert denied.status_code == 403

    assigned = client.post(
        "/tactical/space-cannon/assign", json=body, headers={"X-Actor-Id": "p2"}
    )
    assert assigned.status_code == 200
    neutral_ships = assigned.json()["state"]["systems"]["000"]["space_units"][_NEUTRAL]
    assert neutral_ships == {"cruiser": 1}


@ruling("R_neutral_units/notes/10.1")
def test_api_space_cannon_assign_neutral_group_must_be_neutral_or_the_speaker(
    registry: StaticDataRegistry,
) -> None:
    """T-0750: a bogus or another player's group is rejected (422), state untouched; the
    speaker's own faction is the documented alternative to ``neutral``."""
    state = _state(
        space={_NEUTRAL: {"destroyer": 1, "cruiser": 1}},
        planets={_PLANET: {"p1": {"pds": 1}}},
    )
    client = _client(registry, _space_cannon_hit(state, registry))
    before_state = client.get("/state").json()["state"]
    before_pending = client.get("/tactical/space-cannon").json()["pending"]

    for faction in ("bogus-faction", "p1"):
        rejected = client.post(
            "/tactical/space-cannon/assign",
            json={"faction": faction, "losses": [{"baseType": "destroyer", "count": 1}]},
            headers={"X-Actor-Id": "p2"},
        )
        assert rejected.status_code == 422
        detail = rejected.json()["detail"]
        assert "neutral" in detail and "speaker" in detail
        assert client.get("/tactical/space-cannon").json()["pending"] == before_pending
        assert client.get("/state").json()["state"] == before_state

    assigned = client.post(
        "/tactical/space-cannon/assign",
        json={"faction": "p2", "losses": [{"baseType": "destroyer", "count": 1}]},
        headers={"X-Actor-Id": "p2"},
    )
    assert assigned.status_code == 200
    neutral_ships = assigned.json()["state"]["systems"]["000"]["space_units"][_NEUTRAL]
    assert neutral_ships == {"cruiser": 1}

    # Documented own-faction form: the speaker's faction key resolves to the speaker.
    keyed = _state(
        space={_NEUTRAL: {"destroyer": 1, "cruiser": 1}},
        planets={_PLANET: {"p1": {"pds": 1}}},
    )
    keyed.players["p2"].faction = "xxcha"
    keyed_client = _client(registry, _space_cannon_hit(keyed, registry))
    by_faction = keyed_client.post(
        "/tactical/space-cannon/assign",
        json={"faction": "xxcha", "losses": [{"baseType": "destroyer", "count": 1}]},
        headers={"X-Actor-Id": "p2"},
    )
    assert by_faction.status_code == 200

    # Trusted mode (no X-Actor-Id): the speaker's own group is accepted, a bogus one is not.
    trusted_state = _state(
        space={_NEUTRAL: {"destroyer": 1, "cruiser": 1}},
        planets={_PLANET: {"p1": {"pds": 1}}},
    )
    trusted_client = _client(registry, _space_cannon_hit(trusted_state, registry))
    trusted_before = trusted_client.get("/state").json()["state"]
    trusted_bogus = trusted_client.post(
        "/tactical/space-cannon/assign",
        json={"faction": "bogus-faction", "losses": [{"baseType": "destroyer", "count": 1}]},
    )
    assert trusted_bogus.status_code == 422
    assert trusted_client.get("/state").json()["state"] == trusted_before
    trusted_ok = trusted_client.post(
        "/tactical/space-cannon/assign",
        json={"faction": "p2", "losses": [{"baseType": "destroyer", "count": 1}]},
    )
    assert trusted_ok.status_code == 200


def _bombarded_neutral(
    registry: StaticDataRegistry,
) -> tuple[GameState, int]:
    """2 dreadnoughts bombard neutral infantry; returns the state waiting for losses + hits."""
    base = invasion.begin_invasion(
        _state(
            {"p1": {"dreadnought": 2}},
            {_PLANET: {_NEUTRAL: {"infantry": 3}}},
            step=TacticalStep.INVASION,
        ),
        _grid(),
        registry,
    )
    for seed in range(1, 400):
        candidate = base.clone()
        candidate.rng_seed = seed
        rolled = invasion.bombard(
            candidate, _grid(), registry, [BombardAssignment("dreadnought", _PLANET, 2)]
        )
        assert rolled.invasion is not None
        pending = sum(rolled.invasion.bombard_pending.values())
        if pending > 0:
            return rolled, pending
    raise AssertionError("no seed produced a bombardment hit")


@ruling("R_neutral_units/notes/10.1")
def test_speaker_assigns_bombardment_hits_against_neutral_ground_forces(
    registry: StaticDataRegistry,
) -> None:
    """Bombardment losses of neutral ground forces wait for the speaker, then they apply."""
    rolled, pending = _bombarded_neutral(registry)
    assert rolled.invasion is not None
    assert rolled.invasion.bombard_pending  # nobody auto-assigns: the speaker must decide
    left_before = rolled.systems["000"].planet_units[_PLANET][_NEUTRAL]["infantry"]
    assert left_before == 3  # nothing destroyed before the decision

    required = invasion.required_bombard_hits(rolled, _grid(), registry, _PLANET)
    assert required == min(pending, 3)

    with pytest.raises(ValueError, match="decides for the neutral"):
        invasion.assign_bombard_hits(
            rolled, _grid(), registry, _PLANET, _NEUTRAL,
            sustain={}, destroy={"infantry": required}, destroy_damaged={}, decider="p1",
        )

    after = invasion.assign_bombard_hits(
        rolled, _grid(), registry, _PLANET, _NEUTRAL,
        sustain={}, destroy={"infantry": required}, destroy_damaged={}, decider="p2",
    )
    assert after.invasion is not None and not after.invasion.bombard_pending
    left = after.systems["000"].planet_units[_PLANET][_NEUTRAL]["infantry"]
    assert left == left_before - required


@ruling("R_neutral_units/notes/10.1")
def test_api_only_the_speaker_assigns_bombardment_hits_against_neutral_ground_forces(
    registry: StaticDataRegistry,
) -> None:
    """``POST /tactical/invasion/bombard/assign``: the speaker answers for the neutral forces."""
    rolled, pending = _bombarded_neutral(registry)
    required = invasion.required_bombard_hits(rolled, _grid(), registry, _PLANET)
    client = _client(registry, rolled)

    body = {
        "planet": _PLANET,
        "faction": _NEUTRAL,
        "destroy": [{"baseType": "infantry", "count": required}],
    }
    denied = client.post(
        "/tactical/invasion/bombard/assign", json=body, headers={"X-Actor-Id": "p1"}
    )
    assert denied.status_code == 403

    assigned = client.post(
        "/tactical/invasion/bombard/assign", json=body, headers={"X-Actor-Id": "p2"}
    )
    assert assigned.status_code == 200
    view: dict[str, Any] = client.get("/tactical/invasion").json()
    assert view["bombard"]["pending"] == []
    planet = next(p for p in view["planets"] if p["planet"] == _PLANET)
    left = sum(u["count"] for u in planet["forces"].get(_NEUTRAL, []))
    assert left == max(0, 3 - required)
    assert pending > 0


@ruling("R_neutral_units/notes/10.1")
def test_api_bombard_assign_neutral_group_must_be_neutral_or_the_speaker(
    registry: StaticDataRegistry,
) -> None:
    """T-0750: a bogus or another player's group is rejected (422), state untouched; the
    speaker's own faction is the documented alternative to ``neutral``."""
    rolled, pending = _bombarded_neutral(registry)
    assert rolled.invasion is not None
    required = invasion.required_bombard_hits(rolled, _grid(), registry, _PLANET)
    client = _client(registry, rolled)
    before_state = client.get("/state").json()["state"]
    before_pending = client.get("/tactical/invasion").json()["bombard"]["pending"]

    for faction in ("bogus-faction", "p1"):
        body = {
            "planet": _PLANET,
            "faction": faction,
            "destroy": [{"baseType": "infantry", "count": required}],
        }
        rejected = client.post(
            "/tactical/invasion/bombard/assign", json=body, headers={"X-Actor-Id": "p2"}
        )
        assert rejected.status_code == 422
        detail = rejected.json()["detail"]
        assert _PLANET in detail and "neutral" in detail
        assert client.get("/tactical/invasion").json()["bombard"]["pending"] == before_pending
        assert client.get("/state").json()["state"] == before_state

    assigned = client.post(
        "/tactical/invasion/bombard/assign",
        json={
            "planet": _PLANET,
            "faction": "p2",
            "destroy": [{"baseType": "infantry", "count": required}],
        },
        headers={"X-Actor-Id": "p2"},
    )
    assert assigned.status_code == 200
    view: dict[str, Any] = client.get("/tactical/invasion").json()
    assert view["bombard"]["pending"] == []
    planet = next(p for p in view["planets"] if p["planet"] == _PLANET)
    left = sum(u["count"] for u in planet["forces"].get(_NEUTRAL, []))
    assert left == max(0, 3 - required)
    assert pending > 0

    # Documented own-faction form: the speaker's faction key resolves to the speaker.
    keyed, _ = _bombarded_neutral(registry)
    keyed.players["p2"].faction = "xxcha"
    keyed_required = invasion.required_bombard_hits(keyed, _grid(), registry, _PLANET)
    keyed_client = _client(registry, keyed)
    by_faction = keyed_client.post(
        "/tactical/invasion/bombard/assign",
        json={
            "planet": _PLANET,
            "faction": "xxcha",
            "destroy": [{"baseType": "infantry", "count": keyed_required}],
        },
        headers={"X-Actor-Id": "p2"},
    )
    assert by_faction.status_code == 200

    # Trusted mode (no X-Actor-Id): the speaker's own group is accepted, a bogus one is not.
    trusted, _ = _bombarded_neutral(registry)
    trusted_required = invasion.required_bombard_hits(trusted, _grid(), registry, _PLANET)
    trusted_client = _client(registry, trusted)
    trusted_before = trusted_client.get("/state").json()["state"]
    trusted_bogus = trusted_client.post(
        "/tactical/invasion/bombard/assign",
        json={
            "planet": _PLANET,
            "faction": "bogus-faction",
            "destroy": [{"baseType": "infantry", "count": trusted_required}],
        },
    )
    assert trusted_bogus.status_code == 422
    assert trusted_client.get("/state").json()["state"] == trusted_before
    trusted_ok = trusted_client.post(
        "/tactical/invasion/bombard/assign",
        json={
            "planet": _PLANET,
            "faction": "p2",
            "destroy": [{"baseType": "infantry", "count": trusted_required}],
        },
    )
    assert trusted_ok.status_code == 200


def _bombarded_neutral_coexistence(
    registry: StaticDataRegistry,
) -> tuple[GameState, int]:
    """2 dreadnoughts bombard neutral + p2 infantry sharing one planet; returns waiting state."""
    base = invasion.begin_invasion(
        _state(
            {"p1": {"dreadnought": 2}},
            {_PLANET: {_NEUTRAL: {"infantry": 3}, "p2": {"infantry": 2}}},
            step=TacticalStep.INVASION,
        ),
        _grid(),
        registry,
    )
    for seed in range(1, 400):
        candidate = base.clone()
        candidate.rng_seed = seed
        rolled = invasion.bombard(
            candidate, _grid(), registry,
            [BombardAssignment("dreadnought", _PLANET, 2, _NEUTRAL)],
        )
        assert rolled.invasion is not None
        pending = sum(rolled.invasion.bombard_pending.values())
        if pending > 0:
            return rolled, pending
    raise AssertionError("no seed produced a bombardment hit")


@ruling("R_neutral_units/notes/10.1")
def test_api_speaker_assigns_neutral_bombard_hits_on_a_coexistence_planet(
    registry: StaticDataRegistry,
) -> None:
    """T-0755: a ``planet@neutral`` coexistence key must count as neutral in the route."""
    rolled, pending = _bombarded_neutral_coexistence(registry)
    assert rolled.invasion is not None
    required = invasion.required_bombard_hits(
        rolled, _grid(), registry, _PLANET, _NEUTRAL
    )
    assert required == min(pending, 3)
    assert f"{_PLANET}@{_NEUTRAL}" in rolled.invasion.bombard_pending
    client = _client(registry, rolled)

    body = {
        "planet": _PLANET,
        "faction": _NEUTRAL,
        "destroy": [{"baseType": "infantry", "count": required}],
    }
    denied = client.post(
        "/tactical/invasion/bombard/assign", json=body, headers={"X-Actor-Id": "p1"}
    )
    assert denied.status_code == 403

    assigned = client.post(
        "/tactical/invasion/bombard/assign", json=body, headers={"X-Actor-Id": "p2"}
    )
    assert assigned.status_code == 200, assigned.text
    planet_units = assigned.json()["state"]["systems"]["000"]["planet_units"][_PLANET]
    assert planet_units[_NEUTRAL].get("infantry", 0) == 3 - required
    assert planet_units["p2"] == {"infantry": 2}


def _bombarded_coexistence_both(
    registry: StaticDataRegistry, *, speaker: str = "p2"
) -> tuple[GameState, int, int]:
    """4 dreadnoughts bombard the neutral and p2 groups on one shared planet.

    Returns the state waiting for both assignments plus the pending hits of each group.
    """
    base_state = _state(
        {"p1": {"dreadnought": 4}},
        {_PLANET: {_NEUTRAL: {"infantry": 3}, "p2": {"infantry": 3}}},
        speaker=speaker,
        step=TacticalStep.INVASION,
    )
    if speaker not in base_state.players:
        base_state.players[speaker] = PlayerState(player_id=speaker, color=speaker)
        base_state.seating_order.append(speaker)
    base = invasion.begin_invasion(base_state, _grid(), registry)
    neutral_key = f"{_PLANET}@{_NEUTRAL}"
    p2_key = f"{_PLANET}@p2"
    for seed in range(1, 400):
        candidate = base.clone()
        candidate.rng_seed = seed
        rolled = invasion.bombard(
            candidate, _grid(), registry,
            [
                BombardAssignment("dreadnought", _PLANET, 2, _NEUTRAL),
                BombardAssignment("dreadnought", _PLANET, 2, "p2"),
            ],
        )
        assert rolled.invasion is not None
        pending = rolled.invasion.bombard_pending
        if pending.get(neutral_key, 0) > 0 and pending.get(p2_key, 0) > 0:
            return rolled, pending[neutral_key], pending[p2_key]
    raise AssertionError("no seed produced hits on both groups")


@ruling("R_neutral_units/notes/10.1")
def test_api_bombard_assign_picks_the_claimed_group_on_a_coexistence_planet(
    registry: StaticDataRegistry,
) -> None:
    """T-0755 rework: with both groups pending, ``faction`` names the group.

    The speaker is p3 (not the co-defending p2), so p2 posting its own faction must reach the
    normal defender branch instead of the speaker-only neutral branch.
    """
    # --- non-speaker co-defender p2 assigns its own group; speaker is p3
    rolled, neutral_hits, p2_hits = _bombarded_coexistence_both(registry, speaker="p3")
    client = _client(registry, rolled)
    p2_required = invasion.required_bombard_hits(rolled, _grid(), registry, _PLANET, "p2")
    assert p2_required == min(p2_hits, 3)
    before_state = client.get("/state").json()["state"]

    # Bogus faction on the coexistence planet: a non-speaker is refused by the speaker check
    # (403), while the speaker reaches the allowed-groups guard (422) because the neutral
    # group is pending on this planet.
    bogus_body = {
        "planet": _PLANET,
        "faction": "bogus-faction",
        "destroy": [{"baseType": "infantry", "count": p2_required}],
    }
    non_speaker_bogus = client.post(
        "/tactical/invasion/bombard/assign", json=bogus_body, headers={"X-Actor-Id": "p2"}
    )
    assert non_speaker_bogus.status_code == 403
    speaker_bogus = client.post(
        "/tactical/invasion/bombard/assign", json=bogus_body, headers={"X-Actor-Id": "p3"}
    )
    assert speaker_bogus.status_code == 422
    assert "neutral" in speaker_bogus.json()["detail"]
    assert client.get("/state").json()["state"] == before_state

    own = client.post(
        "/tactical/invasion/bombard/assign",
        json={
            "planet": _PLANET,
            "faction": "p2",
            "destroy": [{"baseType": "infantry", "count": p2_required}],
        },
        headers={"X-Actor-Id": "p2"},
    )
    assert own.status_code == 200, own.text
    planet_units = own.json()["state"]["systems"]["000"]["planet_units"][_PLANET]
    assert planet_units["p2"].get("infantry", 0) == 3 - p2_required
    assert planet_units[_NEUTRAL].get("infantry", 0) == 3
    view = client.get("/tactical/invasion").json()
    assert [(p["planet"], p["defender"]) for p in view["bombard"]["pending"]] == [
        (_PLANET, _NEUTRAL)
    ]

    # Speaker p3 still answers for the remaining neutral group through their own faction key.
    neutral_required = invasion.required_bombard_hits(
        rolled, _grid(), registry, _PLANET, _NEUTRAL
    )
    assert neutral_required == min(neutral_hits, 3)
    neutral = client.post(
        "/tactical/invasion/bombard/assign",
        json={
            "planet": _PLANET,
            "faction": "p3",
            "destroy": [{"baseType": "infantry", "count": neutral_required}],
        },
        headers={"X-Actor-Id": "p3"},
    )
    assert neutral.status_code == 200, neutral.text
    planet_units = neutral.json()["state"]["systems"]["000"]["planet_units"][_PLANET]
    assert planet_units[_NEUTRAL].get("infantry", 0) == 3 - neutral_required
    assert planet_units["p2"].get("infantry", 0) == 3 - p2_required
    assert client.get("/tactical/invasion").json()["bombard"]["pending"] == []

    # --- speaker p2 (a co-defender) assigns the neutral group by naming it explicitly
    both, neutral_hits, _ = _bombarded_coexistence_both(registry, speaker="p2")
    both_client = _client(registry, both)
    neutral_required = invasion.required_bombard_hits(
        both, _grid(), registry, _PLANET, _NEUTRAL
    )
    assert neutral_required == min(neutral_hits, 3)
    by_name = both_client.post(
        "/tactical/invasion/bombard/assign",
        json={
            "planet": _PLANET,
            "faction": _NEUTRAL,
            "destroy": [{"baseType": "infantry", "count": neutral_required}],
        },
        headers={"X-Actor-Id": "p2"},
    )
    assert by_name.status_code == 200, by_name.text
    planet_units = by_name.json()["state"]["systems"]["000"]["planet_units"][_PLANET]
    assert planet_units[_NEUTRAL].get("infantry", 0) == 3 - neutral_required
    assert planet_units["p2"].get("infantry", 0) == 3
    pending = both_client.get("/tactical/invasion").json()["bombard"]["pending"]
    assert [(p["planet"], p["defender"]) for p in pending] == [(_PLANET, "p2")]

    # --- bot HTTP path: request_for sends faction=target or player_id for both groups
    from src.api.bot_http import request_for
    from src.engine.actions_tactical import InvasionBombardAssign

    bot_state, neutral_hits, _ = _bombarded_coexistence_both(registry, speaker="p3")
    bot_client = _client(registry, bot_state)
    p2_required = invasion.required_bombard_hits(
        bot_state, _grid(), registry, _PLANET, "p2"
    )
    path, body = request_for(
        InvasionBombardAssign(
            player_id="p2", planet=_PLANET, destroy={"infantry": p2_required}
        )
    )
    assert body is not None and body["faction"] == "p2"
    bot_own = bot_client.post(path, json=body, headers={"X-Actor-Id": "p2"})
    assert bot_own.status_code == 200, bot_own.text
    neutral_required = invasion.required_bombard_hits(
        bot_state, _grid(), registry, _PLANET, _NEUTRAL
    )
    path, body = request_for(
        InvasionBombardAssign(
            player_id="p3", target=_NEUTRAL, planet=_PLANET,
            destroy={"infantry": neutral_required},
        )
    )
    assert body is not None and body["faction"] == _NEUTRAL
    bot_neutral = bot_client.post(path, json=body, headers={"X-Actor-Id": "p3"})
    assert bot_neutral.status_code == 200, bot_neutral.text
    planet_units = bot_neutral.json()["state"]["systems"]["000"]["planet_units"][_PLANET]
    assert planet_units[_NEUTRAL].get("infantry", 0) == 3 - neutral_required
    assert planet_units["p2"].get("infantry", 0) == 3 - p2_required

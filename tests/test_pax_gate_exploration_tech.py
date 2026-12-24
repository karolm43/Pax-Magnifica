"""The PAX gate for exploration handlers, technology windows and the GLS core path (T-0097).

R67 §67.8 point 7: every mechanism that serves the official card must serve the PAX card too -
no official logic may run under PAX text. A replaced component with no PAX registration is
inert (it is not resolved by hand). An official game answers exactly as before.

- ``exploration``: instant handlers and the DMZ attach branch are gated by the card's
  ``explores:<id>``, not by its name (the PAX card keeps the official id);
- ``tech_effects``: ``TECH_CONTEXTS`` entries are skipped for a replaced technology;
- ``space_cannon``: the official Graviton Laser System rule runs only while
  ``technologies:gls`` is the official version, and the Space Cannon web-data says whether
  its exhaust is available.
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import replace
from typing import Any

import pytest

from src.core import (
    exploration,
    invasion,
    planet_stats,
    rules_hooks,
    space_cannon,
    tech_effects,
    variants,
)
from src.core.components import ComponentCategory, ExplorationDef
from src.core.game_state import (
    ExplorationState,
    ExploreCurrent,
    GameState,
    InvasionPhase,
    InvasionState,
    PlayerState,
    SystemState,
    TacticalStep,
)
from src.core.registry import StaticDataRegistry
from tests.test_exploration import (
    _CULT,
    _IND,
    _choice_card_id,
    _settled,
    _state,
    _with_card,
)

SOURCE = "black_spectrum"


@pytest.fixture(scope="module")
def official() -> StaticDataRegistry:
    return StaticDataRegistry()


@pytest.fixture(scope="module")
def pax() -> StaticDataRegistry:
    return StaticDataRegistry(content_set=variants.PAX)


@pytest.fixture(autouse=True)
def _bound(official: StaticDataRegistry) -> Iterator[None]:
    """Each test starts on the official registry; a PAX path gets its registry explicitly."""
    rules_hooks.bind_registry(official)
    yield
    rules_hooks.bind_registry(official)


def _card(registry: StaticDataRegistry, card_id: str) -> ExplorationDef:
    card = registry.catalog.get(ComponentCategory.EXPLORATION, card_id)
    assert isinstance(card, ExplorationDef)
    return card


# --- E1: exploration handlers ------------------------------------------------------------------


def test_pax_dmz_moves_units_to_another_controlled_planet(
    official: StaticDataRegistry, pax: StaticDataRegistry
) -> None:
    state = _state(planets={_CULT: {"infantry": 2, "pds": 1}})
    state.systems["000"].planet_owners[_IND] = "p1"

    # Official: unchanged - structures return, ground forces go to orbit (then capacity removes
    # them, RULES.md 39.6 C5).
    done = exploration.resolve(
        _with_card(state.clone(), official, "Demilitarized Zone"), official, "attach"
    )
    assert done.systems["000"].planet_units.get(_CULT, {}) == {}

    # PAX: the card keeps the official id (``explores:dmz``) but carries the PAX text; the
    # units are placed on another planet the player controls.
    assert pax.variant_replaced["explores:dmz"] == SOURCE
    assert "another planet" in (_card(pax, "dmz").texts.get("text") or "")

    kept = exploration.resolve(
        _with_card(state.clone(), pax, "Demilitarized Zone"), pax, "attach", param=_IND
    )
    system = kept.systems["000"]
    assert system.planet_units.get(_CULT, {}) == {}
    assert system.planet_units[_IND]["p1"] == {"infantry": 2, "pds": 1}
    assert not system.space_units.get("p1")
    assert kept.planet_attachments == {_CULT: ["dmz"]}


def test_pax_dmz_capacity_check_uses_its_own_system(
    monkeypatch: pytest.MonkeyPatch, pax: StaticDataRegistry
) -> None:
    """T-0120 review: the next queued planet lies in another system; capacity still checks the
    system the DMZ was attached in, before that planet is explored."""
    from src.core import capacity

    state = _state(planets={_CULT: {"infantry": 1}})
    state.systems["001"] = SystemState(position="001", system_id="107")
    state.decks.exploration_deck["industrial"] = [_choice_card_id(pax, "industrial")]
    card_state = _with_card(state, pax, "Demilitarized Zone")
    assert card_state.exploration is not None
    card_state.exploration.queue = [_IND]
    card_state.exploration.planet_positions[_IND] = "001"
    calls: list[str] = []

    def check(current: GameState, registry: StaticDataRegistry, position: str) -> GameState:
        calls.append(position)
        return current

    monkeypatch.setattr(capacity, "open_capacity_check", check)
    # No other controlled planet: only the space area is offered.
    done = exploration.resolve(card_state, pax, "attach_space")
    assert calls == ["000"]  # capacity checked the DMZ's system
    done = _settled(done, pax)
    assert done.exploration is not None
    assert done.exploration.position == "001"  # the next card's system


def test_pax_dmz_still_blocks_placement(pax: StaticDataRegistry) -> None:
    # The ongoing restriction is identical in both texts: the attachment stays and still blocks
    # committing/producing/placing on the planet.
    state = _state(planets={_CULT: {"infantry": 1}})
    kept = exploration.resolve(
        _with_card(state, pax, "Demilitarized Zone"), pax, "attach_space"
    )
    assert planet_stats.is_demilitarized(kept, _CULT)

    kept.invasion = InvasionState(
        position="000", attacker="p1", phase=InvasionPhase.COMMIT
    )
    assert _CULT not in invasion.deploy_planets(kept, pax)


def test_pax_instant_card_is_coded_not_inert(
    official: StaticDataRegistry, pax: StaticDataRegistry
) -> None:
    state = _state(planets={_CULT: {"infantry": 1}})

    official_options = {o.id for o in exploration.options_for(
        _with_card(state.clone(), official, "Freelancers"), official
    )}
    assert "produce" in official_options

    pax_card = _with_card(state.clone(), pax, "Freelancers (1)")
    pax_options = {o.id for o in exploration.options_for(pax_card, pax)}
    assert "produce" in pax_options and "inert" not in pax_options
    done = exploration.resolve(pax_card, pax, "produce")
    assert done.exploration is not None
    grant = done.production_grant
    assert grant is not None and grant.cost_delta == -1.0
    entry = done.exploration.log[-1]
    assert "cost -1" in entry["summary"]
    assert entry["fate"] == "discarded"


def test_a_renamed_pax_card_still_misses_the_official_handler(
    pax: StaticDataRegistry,
) -> None:
    # The PAX entry keeps the official id; a future rename without the "(1)" suffix would match
    # the name-keyed official table. The gate is keyed by the card id, so it still misses.
    renamed = _card(pax, "frln1").model_copy(update={"name": "Freelancers"})
    assert exploration._instant_handler(pax, renamed) == (None, None)  # noqa: SLF001
    # Without a replacement the same name does resolve (official catalog).
    assert exploration._instant_handler(  # noqa: SLF001
        StaticDataRegistry(), _card(StaticDataRegistry(), "frln1")
    )[1] is not None


def test_pax_keeps_handlers_for_unreplaced_explores(pax: StaticDataRegistry) -> None:
    """Cards PAX did not replace keep their official handler in a PAX game."""
    replaced = {
        key.partition(":")[2]
        for key in pax.variant_replaced
        if key.startswith("explores:")
    }
    for card_id in ("dv1", "ed1", "ms1"):  # Derelict Vessel, Enigmatic Device, Merchant Station
        assert card_id not in replaced
        options, apply = exploration._instant_handler(pax, _card(pax, card_id))  # noqa: SLF001
        assert options is not None and apply is not None, card_id


def test_register_instant_variant_api(
    monkeypatch: pytest.MonkeyPatch, official: StaticDataRegistry, pax: StaticDataRegistry
) -> None:
    def options(
        _state: GameState, _ex: ExplorationState, _cur: ExploreCurrent
    ) -> list[exploration.ExploreOption]:
        return [exploration.ExploreOption("test", "Test option")]

    def apply(
        _state: GameState,
        _ex: ExplorationState,
        _cur: ExploreCurrent,
        _option: str,
        _param: str | None,
    ) -> str:
        return "Test applied."

    # Options without an apply handler are a bug: the card would show a choice it cannot resolve.
    with pytest.raises(ValueError, match="options and apply"):
        exploration.register_instant("Half Card", options)

    test_card = _card(pax, "frln1").model_copy(
        update={"id": "testcard", "name": "Test Card"}
    )
    exploration.register_instant("Test Card", options, apply, variant=SOURCE)
    try:
        monkeypatch.setitem(pax.variant_replaced, "explores:testcard", SOURCE)
        assert exploration._instant_handler(pax, test_card) == (options, apply)  # noqa: SLF001
        assert exploration._instant_handler(  # noqa: SLF001
            official, test_card
        ) == (None, None)
    finally:
        exploration._VARIANT_INSTANT.pop((SOURCE, "test card"), None)  # noqa: SLF001


def test_inherit_official_runs_the_official_handler_first(
    monkeypatch: pytest.MonkeyPatch, pax: StaticDataRegistry
) -> None:
    key = "explores:frln1"
    monkeypatch.setattr(
        pax, "variant_plan", replace(pax.variant_plan, inherit_official=frozenset({key}))
    )
    calls: list[str] = []

    def official_options(
        _state: GameState, _ex: ExplorationState, _cur: ExploreCurrent
    ) -> list[exploration.ExploreOption]:
        return [exploration.ExploreOption("produce", "Produce 1 unit")]

    def official_apply(
        _state: GameState,
        _ex: ExplorationState,
        _cur: ExploreCurrent,
        _option: str,
        _param: str | None,
    ) -> str:
        calls.append("official")
        return "official"

    def variant_apply(
        _state: GameState,
        _ex: ExplorationState,
        _cur: ExploreCurrent,
        _option: str,
        _param: str | None,
    ) -> str:
        calls.append("delta")
        return "PAX delta."

    # An inherited card keeps the official registration (reachable under its name) AND runs the
    # PAX registration as a delta after it.
    monkeypatch.setitem(
        exploration._INSTANT_OPTIONS, "freelancers (1)", official_options  # noqa: SLF001
    )
    monkeypatch.setitem(
        exploration._INSTANT_APPLY, "freelancers (1)", official_apply  # noqa: SLF001
    )
    exploration.register_instant("Freelancers (1)", official_options, variant_apply, variant=SOURCE)
    try:
        done = exploration.resolve(
            _with_card(_state(), pax, "Freelancers (1)"), pax, "produce"
        )
        assert calls == ["official", "delta"]
        assert done.exploration_outcomes[-1]["summary"] == "PAX delta."
    finally:
        exploration._VARIANT_INSTANT.pop((SOURCE, "freelancers (1)"), None)  # noqa: SLF001
        # The production PAX handler was replaced by this test's probe; put it back.
        exploration.register_instant(
            "Freelancers (1)",
            exploration._opts_freelancers_pax,  # noqa: SLF001
            exploration._apply_freelancers_pax,  # noqa: SLF001
            variant=SOURCE,
        )


# --- T3: technology window table ---------------------------------------------------------------


def _tech_state() -> GameState:
    return GameState(
        players={
            "p1": PlayerState(
                player_id="p1",
                color="red",
                technologies=["gls", "st", "det"],
                exhausted_technologies=["st"],
            )
        }
    )


def test_pax_active_techs_include_replaced_technologies(
    official: StaticDataRegistry, pax: StaticDataRegistry
) -> None:
    state = _tech_state()

    official_rows = {r["alias"] for r in tech_effects.active_techs(state, official, "p1")}
    assert official_rows == {"gls", "st", "det"}

    # ``gls`` and ``st`` are replaced in PAX; both have a PAX window registration (T-0110), so
    # they show with their own contexts instead of the official ones.
    assert pax.variant_replaced["technologies:gls"] == SOURCE
    assert pax.variant_replaced["technologies:st"] == SOURCE
    pax_rows = {r["alias"] for r in tech_effects.active_techs(state, pax, "p1")}
    assert pax_rows == {"gls", "st", "det"}

    gls = next(r for r in tech_effects.active_techs(state, pax, "p1") if r["alias"] == "gls")
    assert gls["contexts"] == ["spaceCannon", "combat"]


def test_variant_tech_contexts_show_only_in_pax(
    monkeypatch: pytest.MonkeyPatch, official: StaticDataRegistry, pax: StaticDataRegistry
) -> None:
    previous = tech_effects._VARIANT_CONTEXTS.get((SOURCE, "gls"))  # noqa: SLF001
    tech_effects.register_contexts(
        "gls", tech_effects.TechContexts(("combat",), exhausts=True),
        variant=SOURCE,
    )
    try:
        state = _tech_state()
        pax_row = next(
            r for r in tech_effects.active_techs(state, pax, "p1") if r["alias"] == "gls"
        )
        assert pax_row["contexts"] == ["combat"]
        assert pax_row["state"] == "ready"

        official_row = next(
            r for r in tech_effects.active_techs(state, official, "p1") if r["alias"] == "gls"
        )
        assert official_row["contexts"] == ["spaceCannon"]
    finally:
        if previous is None:
            tech_effects._VARIANT_CONTEXTS.pop((SOURCE, "gls"), None)  # noqa: SLF001
        else:
            tech_effects._VARIANT_CONTEXTS[(SOURCE, "gls")] = previous  # noqa: SLF001


def test_inherited_tech_keeps_official_windows_and_adds_the_delta(
    monkeypatch: pytest.MonkeyPatch, pax: StaticDataRegistry
) -> None:
    key = "technologies:gls"
    monkeypatch.setattr(
        pax, "variant_plan", replace(pax.variant_plan, inherit_official=frozenset({key}))
    )
    previous = tech_effects._VARIANT_CONTEXTS.get((SOURCE, "gls"))  # noqa: SLF001
    tech_effects.register_contexts(
        "gls", tech_effects.TechContexts(("combat",)), variant=SOURCE
    )
    try:
        row = next(
            r
            for r in tech_effects.active_techs(_tech_state(), pax, "p1")
            if r["alias"] == "gls"
        )
        assert row["contexts"] == ["spaceCannon", "combat"]  # official first, delta after
        assert row["state"] == "ready"
    finally:
        if previous is None:
            tech_effects._VARIANT_CONTEXTS.pop((SOURCE, "gls"), None)  # noqa: SLF001
        else:
            tech_effects._VARIANT_CONTEXTS[(SOURCE, "gls")] = previous  # noqa: SLF001


# --- T2: Graviton Laser System -----------------------------------------------------------------


def _fire(
    registry: StaticDataRegistry, *, exhaust_gls: bool, seed: int = 1
) -> GameState:
    from tests.test_space_cannon import _grid
    from tests.test_space_cannon import _state as cannon_state

    state = cannon_state(
        pds={"p2": 3}, ships={"p1": {"destroyer": 2, "fighter": 2}},
        techs={"p2": ["gls"]}, seed=seed,
    )
    opened = space_cannon.open_offense(state, _grid(), registry)
    return space_cannon.fire_offense(
        opened, _grid(), registry, "p2", "p1", exhaust_gls=exhaust_gls
    )


def _one_hit(registry: StaticDataRegistry, *, exhaust_gls: bool) -> GameState:
    for seed in range(1, 200):
        fired = _fire(registry, exhaust_gls=exhaust_gls, seed=seed)
        pending = space_cannon.pending_hits(fired)
        if pending is not None and pending.hits == 1:
            return fired
    raise AssertionError("no seed with exactly one hit")


def _last_modifier(state: GameState, roller: str) -> int:
    entries = [e for e in space_cannon.read_log(state) if e.get("roller") == roller]
    assert entries, "no Space Cannon log entry"
    return int(entries[-1]["rolls"][0]["modifier"])


def test_pax_gls_runs_where_the_official_rule_ran(
    official: StaticDataRegistry, pax: StaticDataRegistry
) -> None:
    """T-0110: the PAX card is exhaustable, forces non-fighter assignment and adds +1 per die."""
    # Official: unchanged - the card can be exhausted and forces non-fighter assignment.
    fired = _one_hit(official, exhaust_gls=True)
    assert "gls" in fired.players["p2"].exhausted_technologies
    assert _last_modifier(fired, "p2") == 0
    with pytest.raises(ValueError, match="non-fighter"):
        space_cannon.assign_hits(fired, "p1", {"fighter": 1}, registry=official)

    # PAX: the same assignment rule plus +1 to every die of the Space Cannon roll.
    pax_fired = _one_hit(pax, exhaust_gls=True)
    assert "gls" in pax_fired.players["p2"].exhausted_technologies
    assert _last_modifier(pax_fired, "p2") == 1
    with pytest.raises(ValueError, match="non-fighter"):
        space_cannon.assign_hits(pax_fired, "p1", {"fighter": 1}, registry=pax)


def test_pax_gls_without_exhaust_leaves_the_official_rule_off(
    official: StaticDataRegistry, pax: StaticDataRegistry
) -> None:
    pax_fired = _one_hit(pax, exhaust_gls=False)
    assert "gls" not in pax_fired.players["p2"].exhausted_technologies
    assert _last_modifier(pax_fired, "p2") == 0
    done = space_cannon.assign_hits(pax_fired, "p1", {"fighter": 1}, registry=pax)
    assert done.systems["000"].space_units["p1"] == {"destroyer": 2, "fighter": 1}


def test_pax_assign_hits_applies_the_pax_gls_flag(
    official: StaticDataRegistry, pax: StaticDataRegistry
) -> None:
    # A window with ``gls=1`` produced by the PAX rule keeps the assignment restriction in PAX.
    fired = _one_hit(pax, exhaust_gls=True)
    assert int((fired.pending_window.context if fired.pending_window else {}).get("gls", 0)) == 1
    with pytest.raises(ValueError, match="non-fighter"):
        space_cannon.assign_hits(fired, "p1", {"fighter": 1}, registry=pax)


def test_gls_exhaust_available_flag(
    official: StaticDataRegistry, pax: StaticDataRegistry
) -> None:
    ready = GameState(
        players={
            "p1": PlayerState(player_id="p1", color="red", technologies=["gls"]),
            "p2": PlayerState(player_id="p2", color="blue"),
        }
    )
    assert space_cannon.gls_exhaust_available(ready, official, "p1") is True
    assert space_cannon.gls_exhaust_available(ready, pax, "p1") is True
    assert space_cannon.gls_exhaust_available(ready, official, "p2") is False
    exhausted = ready.clone()
    exhausted.players["p1"].exhausted_technologies = ["gls"]
    assert space_cannon.gls_exhaust_available(exhausted, official, "p1") is False
    assert space_cannon.gls_exhaust_available(exhausted, pax, "p1") is False


def test_space_cannon_panel_reports_the_gls_flag(
    official: StaticDataRegistry, pax: StaticDataRegistry
) -> None:
    """The Space Cannon step web-data carries the gate result (the panel shows no dead toggle)."""
    from tests.test_space_cannon import _client
    from tests.test_space_cannon import _state as cannon_state

    for registry, expected in ((official, True), (pax, True)):
        state = cannon_state(
            pds={"p2": 1}, ships={"p1": {"destroyer": 2}}, techs={"p2": ["gls"]}
        )
        state.tactical_step = TacticalStep.MOVEMENT
        if registry is pax:
            state.decks.content_set = variants.PAX
        else:
            state.decks.content_set = "official"
        client = _client(registry, state)
        assert client.post("/tactical/step/next").status_code == 200
        panel: dict[str, Any] = client.get("/tactical/space-cannon").json()
        assert panel["sides"][0]["glsExhaustAvailable"] is expected


# --- Guard: the title table is still complete for the official catalog -------------------------


def test_official_tech_contexts_cover_the_pool(official: StaticDataRegistry) -> None:
    from src.core import technology

    assert set(technology.generic_pool(official)) <= set(tech_effects.TECH_CONTEXTS)


def test_pax_replaced_explores_are_registered(
    pax: StaticDataRegistry,
) -> None:
    """Every replaced instant card has a PAX handler (no interim inert card is left)."""
    replaced = {
        key.partition(":")[2]
        for key in pax.variant_replaced
        if key.startswith("explores:")
    }
    checked: list[str] = []
    for card_id in sorted(replaced):
        card = _card(pax, card_id)
        if (card.resolution or "").lower() != "instant":
            continue
        checked.append(card_id)
        options, apply = exploration._instant_handler(pax, card)  # noqa: SLF001
        assert options is not None and apply is not None, card_id
    assert checked, "the PAX overlay replaces no instant exploration card"

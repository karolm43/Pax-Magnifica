"""Leaders, the leader sheet and technology synergy - ``R_leaders``, ``R_leader_sheet``,
``R_synergy`` point by point.

Every test marks the ``@ruling(...)`` points it checks (guard ``tests/test_ruling_coverage.py``);
statuses without a test live in ``tests/rulings_status.json``.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterator
from typing import Any

import pytest

from src.core import (
    board_graph,
    economy,
    exhaust,
    faction_components,
    leaders,
    objective_progress,
    rules_hooks,
    step_settle,
    technology,
)
from src.core.components import ComponentCategory
from src.core.game_events import GameEvent, Moment
from src.core.game_state import (
    GameState,
    PendingOffer,
    Phase,
    PlayerState,
    SystemState,
)
from src.core.hex_grid import HexGrid
from src.core.hooks.factions import keleres, titans
from src.core.registry import StaticDataRegistry
from tests.factions.test_keleres import _accept, _fire, _offers
from tests.factions.test_keleres import _state as keleres_state
from tests.factions.test_titans import ELYSIUM as TITANS_ELYSIUM
from tests.factions.test_titans import _state as titans_state
from tests.rulings import ruling


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    reg = StaticDataRegistry()
    rules_hooks.bind_registry(reg)
    return reg


@pytest.fixture(autouse=True)
def _bound(registry: StaticDataRegistry) -> Iterator[None]:
    rules_hooks.bind_registry(registry)
    board_graph.bind_grid_provider(None)
    yield
    board_graph.bind_grid_provider(None)


def _state(faction: str = "hacan", trade_goods: int = 0) -> GameState:
    """p1 (red, active) owns a planet and a cruiser; p2 (blue, Sol) sits far away."""
    return GameState(
        phase=Phase.ACTION,
        active_player_id="p1",
        speaker_id="p2",
        seating_order=["p1", "p2"],
        players={
            "p1": PlayerState(
                player_id="p1", color="red", faction=faction, trade_goods=trade_goods,
                home_position="000", commodities=0,
            ),
            "p2": PlayerState(
                player_id="p2", color="blue", faction="sol", home_position="201",
                commodities=0, commodity_value=2,
            ),
        },
        systems={
            "000": SystemState(
                position="000", system_id="18", planet_owners={"jord": "p1"},
                planet_units={"jord": {"p1": {"infantry": 1}}},
                space_units={"p1": {"cruiser": 1}},
            ),
            "201": SystemState(
                position="201", system_id="19", space_units={"p2": {"cruiser": 1}},
            ),
        },
    )


def _score_public(state: GameState, registry: StaticDataRegistry, count: int) -> None:
    ids = list(registry.catalog.all(ComponentCategory.PUBLIC_OBJECTIVE))[:count]
    for objective_id in ids:
        state.objectives.scored.setdefault(objective_id, []).append("p1")


def _owned_leader_source(player_id: str, leader_id: str) -> rules_hooks.HookSource:
    return rules_hooks.HookSource(rules_hooks.SOURCE_LEADER, leader_id)


# =============================================================== three leaders (R_leaders 1)


@ruling("R_leaders/rules-reference/1")
def test_every_faction_has_an_agent_a_commander_and_a_hero(
    registry: StaticDataRegistry,
) -> None:
    factions = [f for f in registry.factions.values() if f.leaders]
    assert len(factions) >= 20
    for faction in factions:
        types = Counter(registry.leaders[leader_id].type for leader_id in faction.leaders)
        assert types["commander"] == 1, faction
        assert types["hero"] == 1, faction
        assert types["agent"] >= 1, faction
        assert sum(types.values()) == len(faction.leaders), faction  # every id resolves


@ruling("R_leaders/rules-reference/1.1", "R_leaders/rules-reference/2.2")
def test_the_nomad_has_five_leaders_and_its_extra_agents_start_readied(
    registry: StaticDataRegistry,
) -> None:
    nomad = registry.factions["nomad"]
    types = Counter(registry.leaders[leader_id].type for leader_id in nomad.leaders)
    assert (len(nomad.leaders), types["agent"], types["commander"], types["hero"]) == (
        5, 3, 1, 1,
    )
    # The Company: "take the 2 additional Nomad faction agents ... you have 3 agents".
    ability = next(a for a in registry.catalog.faction_bundle("nomad").abilities
                   if a.id == "the_company")
    text = f"{ability.window_effect or ''} {ability.permanent_effect or ''}".lower()
    assert "2 additional" in text and "3 agents" in text
    state = _state(faction="nomad")
    for leader_id in nomad.leaders:
        if registry.leaders[leader_id].type == "agent":
            assert leaders.state_of(state, registry, "p1", leader_id) == leaders.UNLOCKED
    # Every other faction starts with exactly three leaders.
    assert all(
        len(faction.leaders) == 3
        for faction_id, faction in registry.factions.items()
        if faction.leaders and faction_id != "nomad"
    )


# ================================================================ default states (R_leaders 2, 3)


@ruling(
    "R_leaders/rules-reference/2",
    "R_leader_sheet/rules-reference/1.1",
)
def test_leaders_start_on_the_faceup_side_of_their_slot(registry: StaticDataRegistry) -> None:
    """Setup: the agent (1 hash mark) is ready; commander (2) and hero (3) start locked."""
    state = _state()
    for player_id in ("p1", "p2"):
        for leader_id in leaders.leaders_of(registry, state.players[player_id]):
            leader = registry.leaders[leader_id]
            expected = leaders.UNLOCKED if leader.type == "agent" else leaders.LOCKED
            assert leaders.default_state(registry, leader_id) == expected
            assert leaders.state_of(state, registry, player_id, leader_id) == expected


@ruling("R_leaders/rules-reference/3")
def test_agent_is_readied_exhausts_to_use_and_readies_in_the_ready_cards_step(
    registry: StaticDataRegistry,
) -> None:
    state = _state()
    agent = "hacanagent"
    assert leaders.is_ready(state, registry, "p1", agent)
    leaders.pay_usage(state, registry, "p1", agent)
    assert leaders.state_of(state, registry, "p1", agent) == leaders.EXHAUSTED
    with pytest.raises(ValueError, match="exhausted"):
        leaders.pay_usage(state, registry, "p1", agent)
    # The Ready Cards step of the status phase readies exhausted leaders (status_phase: step 6).
    exhaust.ready_all_leaders(state, "p1")
    assert leaders.state_of(state, registry, "p1", agent) == leaders.UNLOCKED


# ========================================================================== commanders (4, notes)


@ruling("R_leaders/rules-reference/4", "R_leaders/rules-reference/4.2")
def test_commander_is_locked_until_its_unlock_condition_is_met(
    registry: StaticDataRegistry,
) -> None:
    state = _state(trade_goods=9)  # Carth: "Have 10 trade goods."
    commander = "hacancommander"
    assert leaders.state_of(state, registry, "p1", commander) == leaders.LOCKED
    reason = leaders.use_reason(state, registry, "p1", commander)
    assert reason is not None and "Unlock" in reason
    with pytest.raises(ValueError, match="locked"):
        leaders.pay_usage(state, registry, "p1", commander)
    assert leaders.refresh_unlocks(state, registry) == []
    state.players["p1"].trade_goods = 10
    assert leaders.refresh_unlocks(state, registry) == [commander]
    assert leaders.state_of(state, registry, "p1", commander) == leaders.UNLOCKED
    assert leaders.use_reason(state, registry, "p1", commander) is None


@ruling("R_leaders/rules-reference/4.1")
def test_every_commander_has_a_unique_unlock_condition(registry: StaticDataRegistry) -> None:
    conditions = [
        leader.unlock_condition
        for leader in registry.leaders.values()
        if leader.type == "commander"
    ]
    assert len(conditions) >= 20
    assert all(c and c != "Always Unlocked" for c in conditions)
    assert len(set(conditions)) == len(conditions)  # unique per faction


@ruling("R_leaders/rules-reference/4.3")
def test_commander_cannot_unlock_while_an_ability_is_being_resolved(
    registry: StaticDataRegistry,
) -> None:
    state = _state(trade_goods=10)
    state.pending_offers = [
        PendingOffer(id="o1", player_id="p1", event="x", moment="after", hook_seq=0)
    ]
    assert leaders.refresh_unlocks(state, registry) == []
    assert leaders.state_of(state, registry, "p1", "hacancommander") == leaders.LOCKED
    state.pending_offers = []
    assert leaders.refresh_unlocks(state, registry) == ["hacancommander"]


@ruling("R_leaders/rules-reference/4.4")
def test_an_unlocked_commander_never_flips_back(registry: StaticDataRegistry) -> None:
    state = _state(trade_goods=10)
    assert leaders.refresh_unlocks(state, registry) == ["hacancommander"]
    state.players["p1"].trade_goods = 0  # no longer meets the unlock condition
    assert leaders.refresh_unlocks(state, registry) == []
    assert leaders.state_of(state, registry, "p1", "hacancommander") == leaders.UNLOCKED


@ruling("R_leaders/rules-reference/5")
def test_a_commander_is_never_exhausted(registry: StaticDataRegistry) -> None:
    for leader in registry.leaders.values():
        if leader.type == "commander":
            assert leaders.usage_cost(registry, leader.id) is None, leader.id
    state = _state(trade_goods=10)
    assert leaders.refresh_unlocks(state, registry) == ["hacancommander"]
    leaders.pay_usage(state, registry, "p1", "hacancommander")
    assert leaders.state_of(state, registry, "p1", "hacancommander") == leaders.UNLOCKED


# ==================================================================== Alliance note (6, 6.1)


@ruling("R_leaders/rules-reference/6")
def test_alliance_note_lets_another_player_use_an_unlocked_commander(
    registry: StaticDataRegistry,
) -> None:
    state = _state(trade_goods=5)
    state.players["p2"].promissory_notes_in_play = ["red_an"]
    # Locked commander: the note shares nothing yet.
    assert _owned_leader_source("p2", "hacancommander") not in rules_hooks.owned_sources(
        state, "p2"
    )
    state.players["p1"].leader_states = {"hacancommander": leaders.UNLOCKED}
    assert _owned_leader_source("p2", "hacancommander") in rules_hooks.owned_sources(
        state, "p2"
    )
    # The owner still holds the same source (6.1).
    assert _owned_leader_source("p1", "hacancommander") in rules_hooks.owned_sources(
        state, "p1"
    )


@ruling("R_leaders/rules-reference/6.1")
def test_commander_owner_keeps_using_the_ability_with_alliance_out(
    registry: StaticDataRegistry,
) -> None:
    state = _state()
    state.players["p1"].leader_states = {"hacancommander": leaders.UNLOCKED}
    state.players["p2"].promissory_notes_in_play = ["red_an"]
    assert leaders.use_reason(state, registry, "p1", "hacancommander") is None
    assert faction_components.block_reason(
        state, registry, "p1", "leader", "hacancommander"
    ) is None
    assert _owned_leader_source("p1", "hacancommander") in rules_hooks.owned_sources(
        state, "p1"
    )


def _action_commander(
    registry: StaticDataRegistry, monkeypatch: pytest.MonkeyPatch
) -> str:
    """A commander whose ability is an ``ACTION:`` — no enabled source has one today.

    The engine must still follow the ruling (R_leaders 6: Alliance shares the commander's ability
    with no ability-type limit), so the test patches the leader definition instead of enabling a
    source (nomadfalcon / wftv stay off) or hardcoding data.
    """
    base = registry.leaders["letnevcommander"]
    monkeypatch.setitem(
        registry.leaders,
        "letnevcommander",
        base.model_copy(
            update={"ability_window": "ACTION:", "ability_text": "Gain 1 trade good."}
        ),
    )
    return "letnevcommander"


@ruling("R_leaders/rules-reference/6")
def test_alliance_holder_plays_a_borrowed_action_commander(
    registry: StaticDataRegistry, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The holder performs the borrowed ``ACTION:`` as their own component action (61.3)."""
    commander = _action_commander(registry, monkeypatch)
    state = _state(faction="letnev")  # p1 = Letnev owner, p2 = Sol holder
    state.active_player_id = "p2"
    state.players["p1"].leader_states = {commander: leaders.UNLOCKED}
    state.players["p2"].promissory_notes_in_play = ["red_an"]
    assert faction_components.borrowed_commanders(state, "p2") == [commander]

    rows = {r["component_id"]: r for r in faction_components.playability(state, registry, "p2")}
    assert rows[commander]["playable"] is True, rows[commander]["reason"]

    after, _implemented = faction_components.play(state, registry, "p2", "leader", commander)
    assert after.players["p2"].took_action_this_turn is True  # the use costs the action
    # A commander is never exhausted: the borrowed card changes nothing at the owner.
    assert after.players["p1"].leader_states[commander] == leaders.UNLOCKED
    assert commander not in after.players["p2"].leader_states


@ruling("R_leaders/rules-reference/6")
def test_a_locked_borrowed_action_commander_is_not_offered(
    registry: StaticDataRegistry, monkeypatch: pytest.MonkeyPatch
) -> None:
    commander = _action_commander(registry, monkeypatch)
    state = _state(faction="letnev")
    state.active_player_id = "p2"
    state.players["p2"].promissory_notes_in_play = ["red_an"]
    assert faction_components.borrowed_commanders(state, "p2") == []
    rows = {r["component_id"] for r in faction_components.playability(state, registry, "p2")}
    assert commander not in rows
    assert faction_components.block_reason(state, registry, "p2", "leader", commander) == (
        f"{commander} is not your component."
    )
    with pytest.raises(ValueError):
        faction_components.play(state, registry, "p2", "leader", commander)


@ruling("R_leaders/rules-reference/6.1")
def test_the_owner_still_plays_an_action_commander_with_alliance_out(
    registry: StaticDataRegistry, monkeypatch: pytest.MonkeyPatch
) -> None:
    commander = _action_commander(registry, monkeypatch)
    state = _state(faction="letnev")
    state.players["p1"].leader_states = {commander: leaders.UNLOCKED}
    state.players["p2"].promissory_notes_in_play = ["red_an"]
    assert faction_components.block_reason(state, registry, "p1", "leader", commander) is None
    after, _implemented = faction_components.play(state, registry, "p1", "leader", commander)
    assert after.players["p1"].took_action_this_turn is True
    assert after.players["p1"].leader_states[commander] == leaders.UNLOCKED


@ruling("R_leaders/rules-reference/6")
def test_api_a_borrowed_action_commander_is_playable(
    registry: StaticDataRegistry, monkeypatch: pytest.MonkeyPatch
) -> None:
    """End-to-end bug: the modal offered the borrowed commander and the play returned 422."""
    from tests.factions.flow_harness import Flow  # local: the harness builds a whole game

    commander = _action_commander(registry, monkeypatch)
    with Flow(registry, "letnev") as flow:
        color = flow.state()["players"][flow.me]["color"]
        note = flow.give_note(f"{color}_an", flow.other)

        def alliance(s: dict[str, Any]) -> None:
            s["players"][flow.me]["leader_states"][commander] = "unlocked"
            rival = s["players"][flow.other]
            rival["private"]["promissory_notes"].remove(note)
            rival["promissory_notes_in_play"].append(note)

        flow.edit(alliance, active=flow.other)
        row = flow.playable(flow.other)[commander]
        assert row["playable"], row["reason"]
        flow.use("leader", commander, pid=flow.other)
        state = flow.state()
        assert state["players"][flow.other]["took_action_this_turn"] is True
        assert state["players"][flow.me]["leader_states"][commander] == "unlocked"


# =============================================================================== heroes (7 - 9)


@ruling("R_leaders/rules-reference/7", "R_leaders/rules-reference/7.3")
def test_hero_is_locked_until_its_unlock_condition_is_met(registry: StaticDataRegistry) -> None:
    state = _state()
    hero = "hacanhero"
    assert leaders.state_of(state, registry, "p1", hero) == leaders.LOCKED
    reason = leaders.use_reason(state, registry, "p1", hero)
    assert reason is not None and "Unlock" in reason
    _score_public(state, registry, 2)
    state.players["p1"].scored_secrets = ["secret"]
    assert leaders.refresh_unlocks(state, registry) == [hero]
    assert leaders.state_of(state, registry, "p1", hero) == leaders.UNLOCKED


@ruling("R_leaders/rules-reference/7.1")
def test_three_scored_objectives_of_any_kind_unlock_heroes(
    registry: StaticDataRegistry,
) -> None:
    state = _state()
    _score_public(state, registry, 1)
    state.players["p1"].scored_secrets = ["a", "b"]
    assert leaders.refresh_unlocks(state, registry) == ["hacanhero"]
    # The shared condition is registered and used by the heroes that carry it in the data.
    heroes = [leader for leader in registry.leaders.values() if leader.type == "hero"]
    conditions = Counter(leader.unlock_condition for leader in heroes)
    shared, count = conditions.most_common(1)[0]
    assert count >= 30  # every hero except the documented card exception
    sample = next(leader for leader in heroes if leader.unlock_condition == shared)
    assert leaders.unlock_predicate(registry, sample.id) is not None


@ruling("R_leaders/rules-reference/7.2")
def test_victory_points_do_not_unlock_heroes(registry: StaticDataRegistry) -> None:
    state = _state()
    state.players["p1"].victory_points = 10
    state.objectives.scored["custodians"] = ["p1", "p1", "p1"]  # points, not objectives
    assert leaders.refresh_unlocks(state, registry) == []
    assert leaders.scored_objectives_count(state, registry, "p1") == 0


@ruling("R_leaders/rules-reference/7.4")
def test_an_unlocked_hero_never_flips_back(registry: StaticDataRegistry) -> None:
    state = _state()
    _score_public(state, registry, 3)
    assert leaders.refresh_unlocks(state, registry) == ["hacanhero"]
    state.objectives.scored.clear()
    assert leaders.refresh_unlocks(state, registry) == []
    assert leaders.state_of(state, registry, "p1", "hacanhero") == leaders.UNLOCKED


@ruling("R_leaders/rules-reference/8")
def test_a_hero_is_never_exhausted(registry: StaticDataRegistry) -> None:
    for leader in registry.leaders.values():
        if leader.type == "hero":
            assert leaders.usage_cost(registry, leader.id) != "exhaust", leader.id
    state = _state()
    state.players["p1"].leader_states = {"hacanhero": leaders.UNLOCKED}
    leaders.pay_usage(state, registry, "p1", "hacanhero")
    assert leaders.state_of(state, registry, "p1", "hacanhero") == leaders.PURGED


@ruling("R_leaders/rules-reference/9")
def test_a_hero_is_purged_after_its_abilities_are_resolved(
    registry: StaticDataRegistry,
) -> None:
    state = _state()
    state.players["p1"].leader_states = {"hacanhero": leaders.UNLOCKED}
    assert leaders.usage_cost(registry, "hacanhero") == "purge"
    leaders.pay_usage(state, registry, "p1", "hacanhero")
    assert leaders.state_of(state, registry, "p1", "hacanhero") == leaders.PURGED
    # No hero is exhausted by using it: a hero either purges or never has an ACTION to resolve.
    for leader in registry.leaders.values():
        if leader.type != "hero" or leaders.usage_cost(registry, leader.id) is not None:
            continue
        text = f"{leader.ability_window or ''} {leader.ability_text or ''}".upper()
        if "ACTION" not in text or "ATTACH THIS CARD" in text:
            continue  # a passive hero, or the Titans card that attaches to Elysium instead
        # A purge printed for a later moment ("At the end of that game round, purge this card",
        # Darktalon Treilla / Ahk-Syl Siven) is not paid on use: the card stays in play and the
        # declared round-end hook (`purges_leader`) purges it then - RULES.md 62.2 / 62.21.
        assert leaders._deferred_purge(registry, leader.id), leader.id  # noqa: SLF001


@ruling("R_leaders/rules-reference/9.1")
def test_the_titans_hero_attaches_to_elysium_instead_of_being_purged(
    registry: StaticDataRegistry,
) -> None:
    state = titans_state()
    state.players["p1"].leader_states[titans.HERO] = leaders.UNLOCKED
    assert leaders.usage_cost(registry, titans.HERO) is None
    work = state.clone()
    assert faction_components.run_action_effect(
        work, registry, "p1", f"leader:{titans.HERO}", {}
    )
    assert leaders.state_of(work, registry, "p1", titans.HERO) != leaders.PURGED
    assert titans.HERO in work.planet_attachments[TITANS_ELYSIUM]


# ========================================================================== notes (R_leaders)


@ruling("R_leaders/notes/1")
def test_commander_ability_does_not_apply_to_the_ability_that_unlocked_it(
    registry: StaticDataRegistry,
) -> None:
    """Suffi An: the card play that unlocks the commander does not open the extra action from
    that same play (the unlock happens after the effect is resolved)."""
    state = keleres_state(registry)
    state.players["p1"].trade_goods = 2
    work = _fire(
        state, GameEvent.COMPONENT_ACTION, Moment.AFTER, "p1",
        player="p1", component="messiah",
    )
    assert leaders.state_of(work, registry, "p1", keleres.COMMANDER) == leaders.LOCKED
    assert not _offers(work, "p1", "perform an additional action")
    after = _accept(work, "p1", "Suffi An: spend 1 trade good")
    assert leaders.state_of(after, registry, "p1", keleres.COMMANDER) == leaders.UNLOCKED


@ruling("R_leaders/notes/2")
def test_commander_may_unlock_between_two_abilities_of_the_same_window(
    registry: StaticDataRegistry,
) -> None:
    state = _state(trade_goods=9)
    # First ability of the window: the 10th trade good -> the commit unlocks the commander.
    economy.gain_trade_goods(state, "p1", 1)
    settled = step_settle.settle_step(state, registry, 0.0, "action-card:play")
    assert leaders.state_of(settled, registry, "p1", "hacancommander") == leaders.UNLOCKED
    # The second ability in the same window may already use it.
    assert leaders.use_reason(settled, registry, "p1", "hacancommander") is None


@ruling("R_leaders/notes/3")
def test_using_an_agent_on_behalf_of_another_player_is_not_a_transaction(
    registry: StaticDataRegistry,
) -> None:
    state = _state(faction="hacan")
    assert transaction_neighbours(state) == set()
    after, implemented = faction_components.play(
        state, registry, "p1", "leader", "hacanagent", {"target": "p2"}
    )
    assert implemented
    assert after.players["p2"].commodities == 2  # Carth replenished p2's commodities
    assert after.players["p1"].transacted_with == []


def transaction_neighbours(state: GameState) -> set[str]:
    """The players neighbouring p1 - empty here: no shared system and no grid adjacency."""
    from src.core import neighbors

    grid = HexGrid()
    grid.place_system("000", "18")
    grid.place_system("201", "20")
    grid.build_edges()
    assert not grid.are_adjacent("000", "201")
    return neighbors.neighbors_of("p1", state, grid)


# ================================================================== technology synergy (R_synergy)


def _synergy_pair(registry: StaticDataRegistry) -> tuple[str, str]:
    breakthrough = registry.breakthrough_for_faction("empyrean")
    assert breakthrough is not None
    pair = [c for c in breakthrough.synergy if c in technology.COLORS]
    assert len(pair) == 2
    return pair[0], pair[1]


def _tech_with(registry: StaticDataRegistry, requirements: dict[str, int]) -> str:
    for tech in technology.generic_pool(registry).values():
        if not tech.faction and technology.prerequisites(tech) == requirements:
            return tech.id
    raise AssertionError(requirements)


def _tech_of_color(registry: StaticDataRegistry, color: str, symbols: int) -> str:
    for tech in technology.generic_pool(registry).values():
        if (
            not tech.faction
            and technology.tech_color(tech) == color
            and sum(technology.prerequisites(tech).values()) == symbols
        ):
            return tech.id
    raise AssertionError((color, symbols))


def _research_state(registry: StaticDataRegistry, techs: list[str]) -> GameState:
    state = _state()
    state.players["p1"].faction = "empyrean"
    state.players["p1"].technologies = list(techs)
    state.players["p1"].breakthrough_unlocked = False
    return state


@ruling("R_synergy/notes/1")
def test_a_breakthrough_grants_synergy_between_two_colours(
    registry: StaticDataRegistry,
) -> None:
    pair = _synergy_pair(registry)
    state = _research_state(registry, [])
    assert technology.synergy(state, registry, "p1") is None  # locked breakthrough
    state.players["p1"].breakthrough_unlocked = True
    assert technology.synergy(state, registry, "p1") == pair
    view = technology.breakthrough_view(state, registry, "p1")
    assert view is not None and view["active"] is True and set(view["synergy"]) == set(pair)


@ruling("R_synergy/notes/2")
def test_synergy_counts_for_research_and_technology_specialties(
    registry: StaticDataRegistry,
) -> None:
    a, b = _synergy_pair(registry)
    owned = _tech_of_color(registry, a, 0)
    wants_b = _tech_with(registry, {b: 1})
    state = _research_state(registry, [owned])
    with pytest.raises(ValueError, match="missing"):
        technology.research(state, registry, "p1", wants_b)
    state.players["p1"].breakthrough_unlocked = True
    done = technology.research(state, registry, "p1", wants_b)
    assert wants_b in done.players["p1"].technologies
    # A specialty of one colour of the pair may skip the other colour.
    planet = next(
        p.id for p in registry.planets.values()
        if [s.upper() for s in (p.tech_specialties or [])] == [a]
    )
    planet_state = _research_state(registry, [])
    planet_state.players["p1"].breakthrough_unlocked = True
    planet_state.systems["000"].planet_owners[planet] = "p1"
    tier_b = _tech_with(registry, {b: 1})
    done = technology.research(planet_state, registry, "p1", tier_b, [planet])
    assert planet in done.players["p1"].exhausted_planets


@ruling("R_synergy/notes/3")
def test_synergy_counts_for_technology_colour_objectives(
    registry: StaticDataRegistry,
) -> None:
    a, _b = _synergy_pair(registry)
    techs = [
        tech.id for tech in technology.generic_pool(registry).values()
        if technology.tech_color(tech) == a
    ][:4]
    state = _research_state(registry, techs)
    grid = HexGrid()
    view = objective_progress.View(state, registry, grid, "p1")
    assert objective_progress._p_diversify(view) == 1  # only colour a has >= 2
    state.players["p1"].breakthrough_unlocked = True
    view = objective_progress.View(state, registry, grid, "p1")
    assert objective_progress._p_diversify(view) == 2


@ruling(
    "R_synergy/notes/4",
    "R_synergy/notes/5",
)
def test_each_technology_is_treated_as_one_colour_at_a_time(
    registry: StaticDataRegistry,
) -> None:
    a, b = _synergy_pair(registry)
    mixed = _tech_with(registry, {a: 1, b: 1})
    one = _research_state(registry, [_tech_of_color(registry, a, 0)])
    one.players["p1"].breakthrough_unlocked = True
    # A single technology covers exactly one symbol - it cannot be both colours at once.
    assert technology.missing_prerequisites(one, registry, "p1", registry.technologies[mixed]) \
        .total() == 1
    two = _research_state(
        registry, [_tech_of_color(registry, a, 0), _tech_of_color(registry, a, 1)]
    )
    two.players["p1"].breakthrough_unlocked = True
    assert technology.missing_prerequisites(two, registry, "p1", registry.technologies[mixed]) \
        .total() == 0  # each technology makes its own choice


@ruling("R_synergy/notes/6", "R_synergy/notes/6.1")
def test_the_same_technology_may_be_different_colours_at_different_times(
    registry: StaticDataRegistry,
) -> None:
    """The ruling's example: one biotic technology first counts as propulsion, then as biotic."""
    biotic, propulsion = _synergy_pair(registry)
    assert {biotic, propulsion} == {"BIOTIC", "PROPULSION"}
    basic = _tech_of_color(registry, biotic, 0)
    tier_propulsion = _tech_with(registry, {propulsion: 1})
    tier_biotic_x2 = _tech_with(registry, {biotic: 2})
    state = _research_state(registry, [basic])
    state.players["p1"].breakthrough_unlocked = True
    first = technology.research(state, registry, "p1", tier_propulsion)
    assert tier_propulsion in first.players["p1"].technologies
    missing_before = technology.missing_prerequisites(
        state, registry, "p1", registry.technologies[tier_biotic_x2]
    )
    assert missing_before.total() == 1  # only the basic biotic technology so far
    second = technology.research(first, registry, "p1", tier_biotic_x2)
    assert tier_biotic_x2 in second.players["p1"].technologies  # basic biotic + new one as biotic

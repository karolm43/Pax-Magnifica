"""The Nekro Virus — rulings of OTHER components that involve the Nekro (RULES.md 62.24).

Cross-file contract: ``F_<other faction>.md`` / ``C_<type>.md`` points that waited for the Nekro
(``requires: faction:nekro`` in ``tests/rulings_status.json``) plus the remaining F_nekro points
that need another faction or card. Board and helpers: ``test_nekro.py``.
"""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

import pytest

from src.core import (
    agenda_phase,
    battle,
    battle_units,
    research_offer,
    rules_hooks,
    technology,
    triggers,
)
from src.core.combat import resolve_unit_variant
from src.core.game_events import GameEvent, Moment
from src.core.game_state import ActiveCombat, GameState
from src.core.hooks import agendas_directives, agendas_laws, relics_passive, technologies_combat
from src.core.hooks.action_cards_economy import divert_funding
from src.core.hooks.factions import cabal, jolnar, nekro, winnu
from src.core.hooks.reactions_combat import _prototype_options
from src.core.registry import StaticDataRegistry
from src.core.state_grid import grid_from_state
from tests.factions.test_nekro import (
    EMPTY,
    _agenda_state,
    _combat,
    _destroy,
    _offers,
    _state,
)
from tests.rulings import ruling


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    reg = StaticDataRegistry()
    rules_hooks.bind_registry(reg)
    return reg


@pytest.fixture(autouse=True)
def _bound(registry: StaticDataRegistry) -> Iterator[None]:
    from src.core import board_graph

    rules_hooks.bind_registry(registry)
    yield
    board_graph.bind_grid_provider(None)


def _alastor(state: GameState, units: dict[str, int], rival: dict[str, int]) -> GameState:
    state.systems[EMPTY].space_units = {"p1": {"flagship": 1, **units}, "p2": dict(rival)}
    _combat(state)
    assert state.active_combat is not None
    state.active_combat.ground_as_ships = {
        "p1": {bt: n for bt, n in units.items() if bt in ("infantry", "mech")}
    }
    return state


# ================================================================================ Xxcha / agenda


@ruling("F_xxcha/elder-qanoj/4", "F_nekro/galactic-threat/2")
def test_nekro_z_sojuszem_xxcha_glosuje(registry: StaticDataRegistry) -> None:
    state = _agenda_state(registry)
    xxcha = state.players["p2"]
    xxcha.faction = "xxcha"
    xxcha.leader_states = {"xxchacommander": "unlocked"}
    state.players["p1"].promissory_notes_in_play = [f"{xxcha.color}_an"]
    after = agenda_phase.reveal_agenda(state, registry, "p2")
    assert after.agenda is not None and "p1" not in after.agenda.blocked
    # Without the Alliance the Nekro cannot vote (pair test).
    state.players["p1"].promissory_notes_in_play = []
    blocked = agenda_phase.reveal_agenda(state, registry, "p2")
    assert blocked.agenda is not None and "p1" in blocked.agenda.blocked


@ruling("C_agendas/committee-formation/3")
def test_committee_formation_bez_glosowania(registry: StaticDataRegistry) -> None:
    state = _agenda_state(registry)
    state.decks.agenda_laws = {"committee": "p1"}
    after = agenda_phase.reveal_agenda(state, registry, "p2")
    assert _offers(after, "p1", "Committee Formation")


@ruling("C_agendas/antiintellectual-revolution/2")
def test_revolution_against_liczy_asymilatory(registry: StaticDataRegistry) -> None:
    state = _state(registry)
    planets = ["mordaiii", "a", "b", "c", "d"]
    state.players["p1"].controlled_planets = planets
    assert technology.owned_cards(state, "p1") == ["dxa", "vax", "vay"]
    technology.assimilate(state, "p1", "vax", "ac2")
    # The copy is not an owned card: still 3 (the assimilator counts, copying or not).
    assert technology.owned_cards(state, "p1") == ["dxa", "vax", "vay"]
    ready, count = agendas_directives._revolution_targets(state, "p1")
    assert count == min(3, len(ready))


@ruling("C_agendas/publicize-weapon-schematics/4")
def test_schematics_kopia_war_sun(registry: StaticDataRegistry) -> None:
    state = _state(registry)
    assert not agendas_laws.owns_war_sun_tech(state, registry, "p1")
    technology.assimilate(state, "p1", "vax", "pws2")
    assert agendas_laws.owns_war_sun_tech(state, registry, "p1")


@ruling("C_agendas/antiintellectual-revolution/1.1", "C_relics/the-prophets-tears/2")
def test_propagation_law_i_lzy(registry: StaticDataRegistry) -> None:
    state = _state(registry)
    state.decks.agenda_laws = {"revolution": "for"}
    state.players["p1"].relics = ["prophetstears"]
    state.systems[EMPTY].space_units = {"p1": {"cruiser": 1}}
    tech = next(t for t in technology.tech_pool(state, registry, "p1").values()
                if not t.requirements and not t.faction and "UNITUPGRADE" not in t.types)
    after = technology.research(state, registry, "p1", tech.id)
    assert not _offers(after, "p1", "Anti-Intellectual Revolution")
    assert _offers(after, "p1", "Prophet's Tears")


# ======================================================================== Technology & research


@ruling("F_nekro/propagation/1", "F_nekro/propagation/1.1")
def test_propagation_sekundarna_technology_placi(registry: StaticDataRegistry) -> None:
    from src.core.strategy_cards.base import CardContext
    from src.core.strategy_cards.technology import _card_cost, _secondary

    state = _state(registry)
    state.players["p1"].trade_goods = 4
    tech = next(t for t in technology.tech_pool(state, registry, "p1").values()
                if not t.requirements and not t.faction and "UNITUPGRADE" not in t.types)
    _secondary(state, CardContext(registry=registry), "p1",
               {"tech": tech.id, "planets": [], "trade_goods": 4})
    assert state.players["p1"].trade_goods == 0  # still pays four resources (1)
    assert tech.id not in state.players["p1"].technologies
    assert _offers(state, "p1", "Propagation")
    # Minister of Sciences: free (1.1).
    state.decks.agenda_laws = {"minister_sciences": "p1"}
    assert _card_cost(state, "p1", 4) == 0


@ruling("F_nekro/propagation/4", "F_nekro/propagation/4.1")
def test_reveal_prototype_wymaga_ulepszenia(registry: StaticDataRegistry) -> None:
    state = _state(registry)
    state.systems[EMPTY].space_units = {"p1": {"dreadnought": 1, "fighter": 2},
                                        "p2": {"cruiser": 1}}
    _combat(state)
    # Every colour covered, so the upgrades are researchable (what the card "could research").
    state.players["p1"].technologies += [
        t.id for t in technology.generic_pool(registry).values()
        if "UNITUPGRADE" not in t.types and t.id != "asc"
    ]
    options = {t.id for t in _prototype_options(state, registry, "p1")}
    assert {"dn2", "ff2"} <= options
    state.players["p1"].technologies += ["dn2", "ff2"]
    assert _prototype_options(state, registry, "p1") == []  # nothing left to research (4.1)


@ruling("C_action_cards/divert-funding/6")
def test_divert_funding_daje_zetony(registry: StaticDataRegistry) -> None:
    state = _state(registry)
    state.players["p1"].technologies.append("nm")
    work = state.clone()
    divert_funding(work, registry, "p1", {"return_technology": "nm"})
    assert "nm" not in work.players["p1"].technologies
    offer = next(o for o in triggers.offers_for(work, "p1") if "Divert Funding" in o.label)
    view = research_offer.research_input(work, registry, "p1", 0)["research"]
    assert view["replaced"] == {"name": "Propagation", "tokens": 3}
    assert view["tree"] == []  # no technology pick when Propagation replaces the research
    done = triggers.accept_offer(
        work, "p1", offer.id, {"research": {"planets": [], "trade_goods": 0}}
    )
    assert done.players["p1"].technologies == work.players["p1"].technologies
    assert _offers(done, "p1", "Propagation")


@ruling("C_relics/book-of-latvinia/3")
def test_book_of_latvinia_szesc_zetonow(registry: StaticDataRegistry) -> None:
    state = _state(registry)
    no_prereq = [t.id for t in technology.tech_pool(state, registry, "p1").values()
                 if not technology.prerequisites(t)]
    state.players["p1"].technologies = sorted(set(state.players["p1"].technologies)
                                              | set(no_prereq))
    options = relics_passive._no_prerequisite_techs(state, registry, "p1")
    assert len(options) >= 2  # owned ones too: the Nekro "would research" them
    work = state.clone()
    chosen = [options[0].id, options[1].id]
    relics_passive.book_gained(work, "p1", {"params": {"technologies": chosen}})
    gained = 0
    for _ in range(2):
        offer = _offers(work, "p1", "Propagation")[0]
        work = triggers.accept_offer(work, "p1", offer.id,
                                     {f"token_{k}": "fleet" for k in (1, 2, 3)})
        gained += 3
    assert gained == 6 and work.players["p1"].fleet_cc == 3 + 6


# ================================================================================ Valefar copies


@ruling("F_mentak/corsair/3", "F_mentak/corsair/4")
def test_valefar_corsair_i_cruiser_ii(registry: StaticDataRegistry) -> None:
    state = _state(registry, other="mentak")
    mentak = state.players["p2"]
    mentak.technologies = ["cr2"]
    mentak.breakthrough_unlocked = True
    assert "cr2" in nekro.gainable_techs(state, registry, "p1", ["p2"])  # Cruiser II under it
    targets = nekro.assimilable_techs(state, registry, "p1", ["p2"])
    assert all("corsair" not in t for t in targets)  # the Corsair card is not a technology


@ruling("F_jol_nar/rin-the-masters-legacy-genetic-memory/5", "F_nekro/valefar-assimilator/8")
def test_valefar_zostaje_po_wymianie_jol_nar(registry: StaticDataRegistry) -> None:
    state = _state(registry, other="jolnar")
    state.players["p2"].technologies = ["scc"]
    technology.assimilate(state, "p1", "vax", "scc")
    technology.return_technology(state, "p2", "scc")  # Genetic Memory swap
    assert state.players["p1"].assimilated == {"vax": "scc"}


@ruling("F_jol_nar/rin-the-masters-legacy-genetic-memory/4")
def test_genetic_memory_bez_acidos(registry: StaticDataRegistry) -> None:
    state = _state(registry, other="jolnar")
    jol = state.players["p2"]
    jol.leader_states = {jolnar.HERO: "unlocked"}
    jol.technologies = ["nm"]
    state.players["p1"].leader_states = {nekro.COMMANDER: "unlocked"}
    jol.promissory_notes_in_play = [f"{state.players['p1'].color}_an"]
    work = state.clone()
    jolnar.genetic_memory(work, registry, "p2", {"tech:nm": "sdn"})
    assert "sdn" in work.players["p2"].technologies
    assert not _offers(work, "p2", "Nekro Acidos")
    # An ordinary gain through the Alliance does offer it (pair test).
    other = state.clone()
    technology.grant_technology(other, "p2", "sdn")
    assert _offers(other, "p2", "Nekro Acidos")


@ruling("F_nekro/valefar-assimilator/7", "F_nekro/the-alastor/6.1",
        "F_nekro/valefar-assimilator-z/1")
def test_valefar_memoria_ii_zastepuje_alastor(registry: StaticDataRegistry) -> None:
    state = _state(registry, other="nomad")
    technology.assimilate(state, "p1", "vax", "m2")
    p1 = state.players["p1"]
    flagship = resolve_unit_variant(registry, p1.faction, p1.technologies, "flagship")
    assert flagship is not None and flagship.id == "nomad_flagship2"
    sources = rules_hooks.owned_sources(state, "p1")
    assert rules_hooks.HookSource(rules_hooks.SOURCE_UNIT, nekro.FLAGSHIP) not in sources
    # Z tokens keep granting flagship texts on top of the copied Memoria II (z 1).
    p1.assimilated_flagships = ["mahact"]
    assert rules_hooks.HookSource(rules_hooks.SOURCE_UNIT, "mahact_flagship") in (
        rules_hooks.owned_sources(state, "p1")
    )


@ruling("F_vuilraith/it-feeds-on-carrion-dimensional-anchor/6")
def test_valefar_dimensional_tear_ii(registry: StaticDataRegistry) -> None:
    state = _state(registry, other="cabal")
    state.systems[EMPTY].space_units = {"p1": {"spacedock": 1}}
    assert EMPTY not in cabal._tear_positions(state)
    technology.assimilate(state, "p1", "vax", "dt2")
    assert EMPTY in cabal._tear_positions(state)  # the Nekro docks are Dimensional Tears too


@ruling("F_nekro/valefar-assimilator-z/5", "R_capture/notes/3")
def test_valefar_z_terror_between(registry: StaticDataRegistry) -> None:
    state = _state(registry, other="cabal")
    state.players["p1"].assimilated_flagships = ["cabal"]
    state.systems[EMPTY].space_units = {"p1": {"flagship": 1, "cruiser": 1}, "p2": {"fighter": 1}}
    ctx: dict[str, Any] = {"position": EMPTY, "player": "p2", "base_type": "fighter"}
    assert rules_hooks.permits(rules_hooks.POINT_CAPTURE_DESTROYED, state, "p1", ctx)
    own = {**ctx, "player": "p1", "base_type": "cruiser"}
    assert rules_hooks.permits(rules_hooks.POINT_CAPTURE_DESTROYED, state, "p1", own)


# ==================================================================================== The Alastor


@ruling("C_technology/assault-cannon/3.2", "F_nekro/the-alastor/1.1", "F_nekro/the-alastor/9")
def test_alastor_assault_cannon(registry: StaticDataRegistry) -> None:
    state = _alastor(_state(registry), {"infantry": 2}, {"cruiser": 2})
    state.players["p1"].technologies.append("asc")
    ctx = {"kind": "space", "position": EMPTY, "attacker": "p1", "defender": "p2"}
    assert technologies_combat._assault_cannon_ready(state, "p1", ctx)
    assert state.active_combat is not None
    state.active_combat.ground_as_ships = {}
    assert not technologies_combat._assault_cannon_ready(state, "p1", ctx)


@ruling("F_winnu/salai-sai-corian/2", "F_nekro/the-alastor/1.2")
def test_alastor_salai_sai_corian(registry: StaticDataRegistry) -> None:
    state = _alastor(_state(registry, other="winnu"), {"infantry": 3}, {"flagship": 1})
    state.active_combat = ActiveCombat(kind="space", position=EMPTY, attacker="p2",
                                       defender="p1", ground_as_ships={"p1": {"infantry": 3}})
    extra = winnu.salai_sai_corian(state, "p2", {"base_type": "flagship", "kind": "space"})
    unit = registry.units[winnu.FLAGSHIP]
    assert extra == 4 - (unit.combat_die_count or 1)  # The Alastor + 3 infantry


@ruling("F_argent/raid-formation/6")
def test_alastor_raid_formation(registry: StaticDataRegistry) -> None:
    state = _alastor(_state(registry, other="argent"), {"mech": 1}, {"destroyer": 2})
    fresh, _hurt = battle.raid_targets(state, grid_from_state(state, registry), registry, "p1")
    assert fresh.get("mech") == 1 and fresh.get("flagship") == 1


@ruling("C_relics/metali-void-shielding/5")
def test_alastor_metali_void_shielding(registry: StaticDataRegistry) -> None:
    state = _alastor(_state(registry), {"infantry": 2}, {"cruiser": 2})
    state.players["p1"].relics = ["metalivoidshielding"]
    units = battle_units.combat_units(state, grid_from_state(state, registry), registry,
                                      kind="space", position=EMPTY, planet=None, player_id="p1")
    infantry = next(u for u in units if u.base_type == "infantry")
    assert infantry.granted == 1


@ruling("F_nekro/the-alastor/3")
def test_alastor_zniszczony_przed_uzyciem(registry: StaticDataRegistry) -> None:
    state = _state(registry)
    state.systems[EMPTY].space_units = {"p1": {"flagship": 1, "infantry": 2}, "p2": {"cruiser": 1}}
    _combat(state)
    ctx = {"kind": "space", "position": EMPTY}
    assert nekro._alastor_ready(state, "p1", ctx)
    gone = _destroy(state, "p1", "flagship")
    assert not nekro._alastor_ready(gone, "p1", ctx)  # stale offer is dropped


@ruling("leaders:nekrohero#unlock")
def test_flayesh_odblokowanie(registry: StaticDataRegistry) -> None:
    from src.core import leaders

    state = _state(registry)
    fn = leaders.unlock_predicate(registry, nekro.HERO)
    assert fn is not None and not fn(state, registry, "p1")
    state.players["p1"].scored_secrets = ["a", "b", "c"]
    assert fn(state, registry, "p1")


def test_singularity_bez_gry_poza_walka_o_tym_systemie(registry: StaticDataRegistry) -> None:
    """Destruction in ANOTHER system during a combat (e.g. a Space Cannon elsewhere) is not
    "during this combat"."""
    state = _state(registry)
    state.players["p2"].technologies = ["nm"]
    state.systems[EMPTY].space_units = {"p1": {"cruiser": 1}, "p2": {"cruiser": 1}}
    _combat(state, position="103")
    work = state.clone()
    triggers.fire(work, GameEvent.UNIT_DESTROYED, Moment.AFTER, subject="p2",
                  ctx={"player": "p2", "base_type": "cruiser", "zone": "space",
                       "position": EMPTY, "count": 1})
    assert not _offers(work, "p1", "Technological Singularity")


pytest_plugins: list[str] = []


@ruling("C_relics/book-of-latvinia/3")
def test_book_of_latvinia_nekro_must_take_both(registry: StaticDataRegistry) -> None:
    state = _state(registry)
    view = relics_passive.book_inputs(state, registry, "p1", {})[0]
    assert view["kind"] == "choice" and view["always"] is True
    assert [option["value"] for option in view["options"]] == [2]
    assert "2 researches" in view["options"][0]["label"]
    assert "6 command tokens" in view["options"][0]["label"]
    with pytest.raises(ValueError, match="six command tokens"):
        relics_passive.book_gained(state.clone(), "p1", {"params": {"researches": 1}})
    work = state.clone()
    relics_passive.book_gained(work, "p1", {"params": {"researches": 2}})
    assert len(_offers(work, "p1", "Propagation")) == 2


def test_ixthian_artifact_nekro_question_and_two_researches(
    registry: StaticDataRegistry,
) -> None:
    state = _state(registry)
    inputs = agendas_directives._artifact_research_inputs(  # noqa: SLF001
        state, registry, "p1", {}
    )
    assert len(inputs) == 1
    field = inputs[0]
    assert field["kind"] == "choice" and field["always"] is True
    assert [option["value"] for option in field["options"]] == [0, 1, 2]
    two = next(option for option in field["options"] if option["value"] == 2)
    assert "2 researches" in two["label"] and "6 command tokens" in two["label"]
    work = state.clone()
    agendas_directives._artifact_research(  # noqa: SLF001
        work, "p1", {"params": {"researches": 2}}
    )
    assert work.players["p1"].technologies == state.players["p1"].technologies
    assert len(_offers(work, "p1", "Propagation")) == 2


# ============================================================ Engine-gap closures (RULES.md 62.24)


def _space_units(state: GameState, registry: StaticDataRegistry, pid: str, position: str
                 ) -> dict[str, Any]:
    grid = grid_from_state(state, registry)
    return {u.base_type: u for u in battle_units.combat_units(
        state, grid, registry, kind="space", position=position, planet=None, player_id=pid)}


@ruling("F_nekro/the-alastor/8")
def test_alastor_pds_hel_titan_ii(registry: StaticDataRegistry) -> None:
    """A copied Hel Titan II makes the PDS a ground force: The Alastor may choose it on its
    planet; it fights with the Hel Titan II values and stays on the planet."""
    from tests.factions.test_nekro import TARMANN, _inputs

    state = _state(registry, other="titans")
    state.players["p2"].technologies = ["ht2"]
    _combat(state, position=TARMANN)
    system = state.systems[TARMANN]
    system.space_units = {"p1": {"flagship": 1}, "p2": {"cruiser": 2}}
    system.planet_units = {"tarmann": {"p1": {"pds": 1}}}
    ctx = {"kind": "space", "position": TARMANN, "attacker": "p1", "defender": "p2"}
    plain = state.clone()
    triggers.fire(plain, GameEvent.COMBAT, Moment.START, subject="p1", ctx=ctx)
    assert not _offers(plain, "p1", "The Alastor")  # a plain PDS is not a ground force
    technology.assimilate(state, "p1", "vax", "ht2")
    triggers.fire(state, GameEvent.COMBAT, Moment.START, subject="p1", ctx=ctx)
    offer = _offers(state, "p1", "The Alastor")[0]
    field = next(f for f in _inputs(state, registry, offer) if f["key"] == "on_planets")
    assert [o["value"] for o in field["options"]] == ["tarmann|pds|0"]
    done = triggers.accept_offer(state, "p1", offer.id, {"on_planets": ["tarmann|pds|0"]})
    units = _space_units(done, registry, "p1", TARMANN)
    assert units["pds"].unit_id == "titans_pds2" and units["pds"].count == 1
    plan = battle.plan_losses(units, {}, {"pds": 1}, {}, 1)
    battle.apply_losses(done, TARMANN, "space", "p1", units, plan)
    assert not done.systems[TARMANN].planet_units.get("tarmann", {}).get("p1")


@ruling("F_saar/floating-factory/14.1")
def test_alastor_ground_forces_on_planet_blockade_floating_factory(
    registry: StaticDataRegistry,
) -> None:
    from tests.factions.test_nekro import TARMANN

    def end(chosen: bool) -> GameState:
        state = _state(registry, other="saar")
        system = state.systems[TARMANN]
        system.space_units = {"p2": {"spacedock": 1}}
        system.planet_units = {"tarmann": {"p1": {"infantry": 1}}}
        _combat(state, position=TARMANN)
        assert state.active_combat is not None
        if chosen:
            state.active_combat.ground_on_planets_as_ships = {
                "p1": {"infantry": {"tarmann": 1}}}
        triggers.fire(state, GameEvent.COMBAT, Moment.END,
                      ctx={"kind": "space", "position": TARMANN, "winner": "p1"})
        return state

    assert not end(True).systems[TARMANN].space_units.get("p2")  # blockaded from the planet
    assert end(False).systems[TARMANN].space_units["p2"] == {"spacedock": 1}


def _assign_state(registry: StaticDataRegistry, queue: list[str]) -> GameState:
    """p1 (Nekro) fights only with 1 infantry via The Alastor (already destroyed) and meets the
    other elimination conditions; p2 has a flagship and a cruiser; 1 hit each."""
    from src.core import timing
    from src.core.game_state import CombatStep, WindowType
    from tests.factions.test_nekro import HOME

    state = _state(registry)
    state.players["p1"].controlled_planets = []
    state.systems[HOME].planet_owners = {}
    state.systems[HOME].space_units = {"p1": {"carrier": 1}}
    state.systems[EMPTY].space_units = {"p1": {"infantry": 1},
                                        "p2": {"flagship": 1, "cruiser": 1}}
    state.active_system = EMPTY
    state.active_combat = ActiveCombat(
        kind="space", position=EMPTY, attacker="p1", defender="p2", step=CombatStep.ASSIGN,
        pending_hits={"p1": 1, "p2": 1}, ground_as_ships={"p1": {"infantry": 1}},
        log=[{"round": 1, "phase": "COMBAT", "rolls": {}, "hits": {}, "losses": {},
              "sustained": {}}],
    )
    state.players["p1"].private.secret_objectives = ["dtgs"]
    return timing.open_window(state, WindowType.COMBAT_ASSIGN_HITS, queue,
                              context={"position": EMPTY})


def _assign(state: GameState, registry: StaticDataRegistry, pid: str, base_type: str
            ) -> GameState:
    return battle.assign_combat_hits(state, grid_from_state(state, registry), registry, pid,
                                     sustain={}, destroy={base_type: 1}, destroy_damaged={})


@ruling("F_nekro/the-alastor/10")
def test_alastor_last_ground_force_eliminates_at_once(registry: StaticDataRegistry) -> None:
    # The Nekro assigns first: eliminated before the opponent has even assigned its hits.
    first = _assign(_assign_state(registry, ["p1", "p2"]), registry, "p1", "infantry")
    assert "p1" not in first.players
    assert first.pending_window is not None and first.pending_window.current_responder == "p2"
    # The opponent's flagship dies in the SAME Assign Hits step: no Destroy Their Greatest Ship.
    state = _assign(_assign_state(registry, ["p2", "p1"]), registry, "p2", "flagship")
    assert state.active_combat is not None
    assert state.active_combat.deferred_scores == [{"player": "p1", "objective": "dtgs"}]
    assert state.players["p1"].private.claimable_objectives == []
    out = _assign(state, registry, "p1", "infantry")
    assert "p1" not in out.players
    assert out.eliminated_players[-1].player_id == "p1"
    # Pair: a Nekro that survives the step may score it right after assigning.
    alive = _assign_state(registry, ["p2", "p1"])
    alive.players["p1"].controlled_planets = ["mordaiii"]
    scored = _assign(_assign(alive, registry, "p2", "flagship"), registry, "p1", "infantry")
    assert "p1" in scored.players
    assert "dtgs" in [c.objective for c in scored.players["p1"].private.claimable_objectives]


@ruling("F_nekro/the-alastor/10.1")
def test_alastor_direct_hit_flagship_scores_and_wins_first(registry: StaticDataRegistry) -> None:
    from src.core import objective_events, unit_ops

    state = _assign_state(registry, ["p2", "p1"])
    state.players["p1"].victory_points = state.vps_to_win - 1
    # Direct Hit: a reaction, not the simultaneous assignment - claimable at once.
    unit_ops.remove_units(state, state.systems[EMPTY], "space", "p2", "flagship", 1,
                          unit_ops.UnitCause.DESTROYED)
    state = objective_events.claim(state, registry, "p1", "dtgs")
    assert "dtgs" in state.players["p1"].scored_secrets and state.winner_id == "p1"
    out = _assign(_assign(state, registry, "p2", "cruiser"), registry, "p1", "infantry")
    assert "p1" in out.players  # won the game before the elimination


def _wormhole_combat(registry: StaticDataRegistry) -> GameState:
    """p1 (Nekro: The Alastor + infantry) vs Creuss (Dimensional Splicer) in a wormhole system;
    the start-of-combat window is open and a Creuss cruiser has just been destroyed."""
    from src.core.game_state import SystemState
    from tests.factions.test_nekro import EMPTY_B

    state = _state(registry, other="ghost")
    state.players["p2"].technologies = ["ds"]
    state.systems[EMPTY_B] = SystemState(position=EMPTY_B, system_id="26")  # Lodor (alpha)
    state.systems[EMPTY_B].space_units = {"p1": {"flagship": 1, "infantry": 1},
                                          "p2": {"cruiser": 2}}
    _combat(state, position=EMPTY_B)
    triggers.fire(state, GameEvent.COMBAT, Moment.START, subject="p1",
                  ctx={"kind": "space", "position": EMPTY_B, "attacker": "p1",
                       "defender": "p2"})
    return _destroy(state, "p2", "cruiser", position=EMPTY_B)


@ruling("F_nekro/technological-singularity/5", "F_nekro/technological-singularity/5.1")
def test_singularity_copy_used_in_the_same_window(registry: StaticDataRegistry) -> None:
    from tests.factions.test_nekro import EMPTY_B

    state = _wormhole_combat(registry)
    assert state.pending_window is not None
    assert state.pending_window.event_ctx["position"] == EMPTY_B
    assert not _offers(state, "p1", "Dimensional Splicer")
    offer = _offers(state, "p1", "Technological Singularity")[0]
    after = triggers.accept_offer(state, "p1", offer.id, {"token": "vax", "technology": "ds"})
    splicer = _offers(after, "p1", "Dimensional Splicer")
    assert len(splicer) == 1
    assert (splicer[0].event, splicer[0].moment) == ("combat", "start")
    assert splicer[0].ctx["position"] == EMPTY_B
    window = after.pending_window
    assert window is not None and "p1" in window.queue[window.cursor:]
    # Outside an open window nothing is offered (pair).
    lone = state.clone()
    lone.pending_window = None
    quiet = triggers.accept_offer(lone, "p1", offer.id, {"token": "vax", "technology": "ds"})
    assert not _offers(quiet, "p1", "Dimensional Splicer")


def _singularity_assign(registry: StaticDataRegistry, assigned: bool) -> GameState:
    """p2 (owns Infantry II) loses a cruiser in an Assign Hits step - by its own hit assignment
    (``assigned``) or by a Direct Hit - and the Nekro may gain Infantry II by Singularity."""
    from src.core import unit_ops

    state = _assign_state(registry, ["p1", "p2"])
    state.players["p1"].controlled_planets = ["mordaiii"]
    state.players["p2"].technologies = ["inf2"]
    assert state.active_combat is not None
    state.active_combat.assigning_losses = "p2" if assigned else ""
    unit_ops.remove_units(state, state.systems[EMPTY], "space", "p2", "cruiser", 1,
                          unit_ops.UnitCause.DESTROYED)
    state.active_combat.assigning_losses = ""
    offer = _offers(state, "p1", "Technological Singularity")[0]
    assert offer.ctx["assigned"] is assigned
    return state


@ruling("F_nekro/technological-singularity/6")
def test_singularity_infantry_ii_not_for_same_step_losses(registry: StaticDataRegistry) -> None:
    from src.core import unit_ops

    state = _singularity_assign(registry, assigned=True)
    offer = _offers(state, "p1", "Technological Singularity")[0]
    state = triggers.accept_offer(state, "p1", offer.id, {"technology": "inf2"})
    assert "inf2" in state.players["p1"].technologies
    seq = state.table_roll_seq
    out = _assign(state, registry, "p1", "infantry")  # destroyed by the same step
    assert out.table_roll_seq == seq and out.players["p1"].infantry_ii_on_card == 0
    # Pair: infantry destroyed outside that assignment roll as usual.
    later = state.clone()
    later.systems[EMPTY].space_units["p1"] = {"infantry": 2}
    unit_ops.remove_units(later, later.systems[EMPTY], "space", "p1", "infantry", 1,
                          unit_ops.UnitCause.DESTROYED)
    assert later.table_roll_seq == seq + 1


@ruling("F_nekro/technological-singularity/6.1")
def test_singularity_direct_hit_infantry_ii_rolls_for_the_step(
    registry: StaticDataRegistry,
) -> None:
    state = _singularity_assign(registry, assigned=False)
    assert state.active_combat is not None
    state.active_combat.log[-1]["losses"] = {"p1": {"infantry": 2}}  # assigned earlier in it
    seq = state.table_roll_seq
    offer = _offers(state, "p1", "Technological Singularity")[0]
    out = triggers.accept_offer(state, "p1", offer.id, {"technology": "inf2"})
    assert out.table_roll_seq == seq + 1
    assert out.table_roll is not None and len(out.table_roll["dice"]) == 2


@ruling("F_nekro/valefar-assimilator/6.2", "F_nekro/valefar-assimilator/11.5")
def test_valefar_infantry_on_the_card_in_effect(registry: StaticDataRegistry) -> None:
    from src.core.hooks import technologies_passive as tp

    state = _state(registry, other="sol", third="arborec")
    state.players["p2"].technologies = ["so2"]
    state.players["p3"].technologies = ["lw2"]
    p1 = state.players["p1"]
    p1.technologies = [*p1.technologies, "inf2"]
    p1.infantry_ii_on_card = 2
    assert tp.card_in_effect(state, "p1", "inf2")
    # 6.2: the faction upgrade takes over - the units are on that card now (one roll each).
    technology.assimilate(state, "p1", "vax", "so2")
    assert p1.infantry_ii_on_card == 2
    assert tp.card_in_effect(state, "p1", "so2") and not tp.card_in_effect(state, "p1", "inf2")
    state.systems[EMPTY].space_units = {"p1": {"infantry": 1}}
    seq = state.table_roll_seq
    assert _destroy(state, "p1", "infantry").table_roll_seq == seq + 1  # Spec Ops II only
    # 11.5: the token moves to another faction infantry upgrade - the units stay.
    technology.assimilate(state, "p1", "vax", "lw2")
    assert p1.infantry_ii_on_card == 2
    # Lost while owning the generic card - transferred to Infantry II.
    technology.release_assimilated(state, "p1", "vax")
    assert p1.infantry_ii_on_card == 2 and tp.card_in_effect(state, "p1", "inf2")
    # Lost without any infantry upgrade - back to reinforcements.
    p1.technologies = [t for t in p1.technologies if t != "inf2"]
    technology.assimilate(state, "p1", "vax", "so2")
    technology.release_assimilated(state, "p1", "vax")
    assert p1.infantry_ii_on_card == 0


@ruling("F_nekro/valefar-assimilator/10.1")
def test_valefar_floating_factory_and_vortex_return_captured_first(
    registry: StaticDataRegistry,
) -> None:
    from src.core import capture, floating_structures

    state = _state(registry, third="saar")
    state.players["p3"].technologies = ["ffac2"]
    technology.assimilate(state, "p1", "vax", "ffac2")
    state.players["p1"].captured_units = {"p2": {"fighter": 2}}
    state.systems[EMPTY].space_units = {"p1": {"spacedock": 1}, "p2": {"cruiser": 1}}
    assert capture.blockaders(state, "p1") == {"p2"}
    destroyed = floating_structures.destroy_blockaded(state, EMPTY)
    assert destroyed == {"p1": {"spacedock": 1}}
    assert not state.players["p1"].captured_units.get("p2")  # returned before the dock died


def _stalemate_combat(registry: StaticDataRegistry, techs: list[str]) -> GameState:
    state = _state(registry, other="letnev")
    state.players["p2"].technologies = ["nes", "da"]
    p1 = state.players["p1"]
    if "da" in techs:
        p1.technologies = [*p1.technologies, "da"]
    if "nes" in techs:
        technology.assimilate(state, "p1", "vax", "nes")
    state.systems[EMPTY].space_units = {"p1": {"dreadnought": 2}, "p2": {"dreadnought": 2}}
    state.active_system = EMPTY
    _combat(state)
    return state


@ruling("F_nekro/valefar-assimilator/10.2")
def test_valefar_nes_duranium_stalemate_forces_retreat(registry: StaticDataRegistry) -> None:
    from src.core import battle_stalemate

    state = _stalemate_combat(registry, ["nes", "da"])
    grid = grid_from_state(state, registry)
    sides = {pid: battle.side_units(state, grid, registry, pid) for pid in ("p1", "p2")}
    assert battle_stalemate.is_stalemate(state, sides)
    assert state.active_combat is not None
    assert not battle._stalemate_forced(state, grid, registry, state.active_combat)
    assert state.active_combat.retreating == ["p1"]  # the attacker must retreat (to its home)
    # Without a legal retreat the attacker destroys all its units in the combat.
    stuck = _stalemate_combat(registry, ["nes", "da"])
    assert stuck.active_combat is not None
    stuck.active_combat.no_retreat = True
    assert battle._stalemate_forced(stuck, grid, registry, stuck.active_combat)
    assert not stuck.systems[EMPTY].space_units.get("p1")
    # Without Duranium Armor the Nekro can lose units: no stalemate (pair).
    plain = _stalemate_combat(registry, ["nes"])
    sides = {pid: battle.side_units(plain, grid, registry, pid) for pid in ("p1", "p2")}
    assert not battle_stalemate.is_stalemate(plain, sides)


def test_stalemate_letnev_duranium_armor_vs_galvanized_cruiser(
    registry: StaticDataRegistry,
) -> None:
    from src.core import battle_stalemate

    state = _state(registry, other="letnev")
    state.players["p2"].technologies = ["da"]
    state.systems[EMPTY].space_units = {"p1": {"cruiser": 1}, "p2": {"dreadnought": 2}}
    state.systems[EMPTY].galvanized_units = {"space": {"p1": {"cruiser": 1}}}
    state.active_system = EMPTY
    _combat(state)
    grid = grid_from_state(state, registry)
    sides = {pid: battle.side_units(state, grid, registry, pid) for pid in ("p1", "p2")}
    assert not battle_stalemate.invulnerable(state, "p2", sides["p2"], sides["p1"])
    assert not battle_stalemate.is_stalemate(state, sides)


def test_stalemate_broken_by_galvanized_dreadnought(registry: StaticDataRegistry) -> None:
    from src.core import battle_stalemate

    state = _stalemate_combat(registry, ["nes", "da"])
    state.systems[EMPTY].galvanized_units = {"space": {"p1": {"dreadnought": 1}}}
    grid = grid_from_state(state, registry)
    sides = {pid: battle.side_units(state, grid, registry, pid) for pid in ("p1", "p2")}
    assert not battle_stalemate.is_stalemate(state, sides)


@ruling("F_nekro/valefar-assimilator/10.5")
def test_valefar_exotrireme_both_sides_alternate(registry: StaticDataRegistry) -> None:
    from src.core import offers

    state = _state(registry, other="sardakk")
    state.players["p2"].technologies = ["exo2"]
    technology.assimilate(state, "p1", "vax", "exo2")
    state.systems[EMPTY].space_units = {"p1": {"dreadnought": 2}, "p2": {"dreadnought": 4}}
    _combat(state)
    triggers.fire(state, GameEvent.COMBAT_ROUND, Moment.END, ctx={
        "kind": "space", "round": 1, "position": EMPTY, "planet": "", "attacker": "p1",
        "defender": "p2", "phase": "combat", "sustained": {}})
    order: list[str] = []
    while state.pending_window is not None:
        pid = state.pending_window.current_responder
        assert pid is not None
        offer = next(o for o in state.pending_offers if o.player_id == pid)
        field = offers.offer_view(state, registry, offer)["inputs"][0]
        ships = [o["value"] for o in field["options"]][:2]
        state = triggers.accept_offer(state, pid, offer.id, {"ships": ships})
        order.append(pid)
    # The ruling's example: attacker 1 / defender 2, then defender 1 / attacker none.
    assert order == ["p1", "p2"]
    assert state.systems[EMPTY].space_units == {"p2": {"dreadnought": 1}}


def _planets(registry: StaticDataRegistry, system_id: str) -> list[str]:
    return list(registry.systems[system_id].planets)


@ruling("F_nekro/valefar-assimilator/11.1")
def test_valefar_lost_floating_factory_docks_land(registry: StaticDataRegistry) -> None:
    from src.core.game_state import SystemState
    from tests.factions.test_nekro import TARMANN, WELLON

    def setup() -> GameState:
        state = _state(registry, other="saar", third="mentak")
        state.players["p2"].technologies = ["ffac2"]
        state.players["p3"].technologies = ["mc"]
        technology.assimilate(state, "p1", "vax", "ffac2")
        for pos in (EMPTY, TARMANN, WELLON):
            state.systems[pos].space_units = {"p1": {"spacedock": 1}}
        state.systems[TARMANN].planet_owners = {"tarmann": "p1"}
        state.systems[WELLON] = SystemState(position=WELLON, system_id="27")  # two planets
        state.systems[WELLON].space_units = {"p1": {"spacedock": 1}}
        wellon = state.systems[WELLON]
        wellon.planet_owners = {p: "p1" for p in _planets(registry, wellon.system_id)}
        return state

    state = setup()
    technology.release_assimilated(state, "p1", "vax")
    assert not state.systems[EMPTY].space_units.get("p1")  # no planet: to reinforcements
    assert state.systems[TARMANN].planet_units["tarmann"]["p1"] == {"spacedock": 1}
    assert technology.stranded_structure_choices(state, "p1") == {
        WELLON: (1, sorted(state.systems[WELLON].planet_owners))}
    # Moving the token (Singularity / Galactic Threat): the Nekro picks the planet on the map.
    moved = setup()
    nekro.apply_gain(moved, registry, "p1", ["p3"], {"token": "vax", "technology": "mc"},
                     "abilities:technological_singularity")
    offer = _offers(moved, "p1", "space docks")[0]
    planet = sorted(moved.systems[WELLON].planet_owners)[0]
    done = triggers.accept_offer(moved, "p1", offer.id, {f"docks_{WELLON}": [planet]})
    assert done.systems[WELLON].planet_units[planet]["p1"] == {"spacedock": 1}
    assert not done.systems[WELLON].space_units.get("p1")

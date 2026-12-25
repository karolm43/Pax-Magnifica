"""The Yin Brotherhood — komplet komponentów frakcji (RULES.md 62.10) i rulingi F_yin."""

from __future__ import annotations

import pytest

from src.core import (
    battle,
    breakthrough,
    damage,
    rules_hooks,
    technology,
    triggers,
    unit_ops,
)
from src.core.game_events import GameEvent, Moment
from src.core.game_state import (
    ActiveCombat,
    CombatStep,
    GameState,
    Phase,
    PlayerState,
    SystemState,
    TimingWindow,
    WindowType,
)
from src.core.hooks.factions import yin
from src.core.reaction_cards import OpenWindow
from src.core.registry import StaticDataRegistry
from src.core.rules_hooks import SOURCE_LEADER, HookSource
from src.core.state_grid import grid_from_state
from src.core.unit_ops import UnitCause
from tests.factions.completeness import missing_components
from tests.rulings import ruling


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    reg = StaticDataRegistry()
    rules_hooks.bind_registry(reg)
    return reg


def _planet(registry: StaticDataRegistry, system_id: str) -> str:
    return registry.systems[system_id].planets[0]


def _state(registry: StaticDataRegistry) -> GameState:
    """p1 = Yin (aktywny, dom w 103), p2 = Sol; 101/102 zwykłe systemy, 000 = Mecatol Rex."""
    p1 = PlayerState(player_id="p1", color="black", faction="yin")
    p2 = PlayerState(player_id="p2", color="blue", faction="sol")
    mine = _planet(registry, "20")
    state = GameState(
        phase=Phase.ACTION,
        active_player_id="p1",
        seating_order=["p1", "p2"],
        players={"p1": p1, "p2": p2},
        systems={
            "000": SystemState(position="000", system_id="18"),
            "101": SystemState(position="101", system_id="20", planet_owners={mine: "p1"}),
            "102": SystemState(position="102", system_id="21"),
            "103": SystemState(position="103", system_id="03"),
        },
    )
    state.players["p1"].controlled_planets = [mine]
    return state


def test_kompletnosc_yin(registry: StaticDataRegistry) -> None:
    assert missing_components(registry, "yin") == []


# -------------------------------------------------------------------------------- Devotion


def test_devotion_notatka_ma_system_statek_i_ofiare(registry: StaticDataRegistry) -> None:
    """RULES.md 64.5: the note names the combat system, the sacrificed ship and the rival."""
    state = _state(registry)
    system = state.systems["102"]
    system.space_units = {"p1": {"cruiser": 1}, "p2": {"dreadnought": 1}}
    state.active_combat = ActiveCombat(kind="space", position="102", attacker="p1",
                                       defender="p2")
    yin.devotion(state, "p1", {"params": {"ship": "cruiser", "target": "dreadnought"}})
    note = next(n for n in reversed(state.ability_notes)
                if n["component"] == "abilities:devotion")
    assert note["component"] == "abilities:devotion"
    assert note["position"] == "102"
    assert note["units"] == {"cruiser": 1}
    assert note["victim"] == "p2"


def test_devotion_uszkodzony_cel_plus_sustain_innego_statku(
    registry: StaticDataRegistry,
) -> None:
    """F_yin: trafienie Devotion na uszkodzonym pancerniku + Sustain drugiego pancernika
    jest legalnym planem (1 ginie, drugi zostaje uszkodzony)."""
    state = _state(registry)
    system = state.systems["102"]
    system.space_units = {"p1": {"cruiser": 1}, "p2": {"dreadnought": 2}}
    damage.set_damaged(system, "space", "p2", "dreadnought", 1)
    state.active_combat = ActiveCombat(
        kind="space", position="102", attacker="p1", defender="p2", step=CombatStep.ASSIGN,
    )
    combat = state.active_combat
    battle.add_round_end_hits(
        state, "p2", 1, only=["dreadnought"], damaged=True, chooser="p1", label="Devotion"
    )
    combat.pending_hits = {"p2": 2}  # trafienie Devotion + zwykłe trafienie rundy
    state.pending_window = TimingWindow(
        window_type=WindowType.COMBAT_ASSIGN_HITS, queue=["p2"]
    )
    after = battle.assign_combat_hits(
        state, grid_from_state(state, registry), registry, "p2",
        sustain={"dreadnought": 1}, destroy={}, destroy_damaged={"dreadnought": 1},
    )
    after_system = after.systems["102"]
    assert after_system.space_units["p2"] == {"dreadnought": 1}
    assert damage.damaged_count(after_system, "space", "p2", "dreadnought") == 1
    assert after_system.space_units["p1"] == {"cruiser": 1}


# ------------------------------------------------------------------------------- Van Hauge


@ruling("F_yin/van-hauge/2", "units:yin_flagship#1")
def test_van_hauge_niszczy_wszystkie_statki_bez_sil_naziemnych(
    registry: StaticDataRegistry,
) -> None:
    state = _state(registry)
    system = state.systems["102"]
    planet = _planet(registry, "21")
    system.space_units = {
        "p1": {"flagship": 1, "cruiser": 1, "infantry": 2},
        "p2": {"destroyer": 2, "fighter": 1},
    }
    system.planet_units = {planet: {"p2": {"infantry": 1}}}
    unit_ops.remove_units(state, system, "space", "p1", "flagship", 1, UnitCause.DESTROYED)
    assert system.space_units.get("p2", {}).get("destroyer", 0) == 0
    assert system.space_units.get("p2", {}).get("fighter", 0) == 0
    assert system.space_units["p1"].get("cruiser", 0) == 0
    assert system.space_units["p1"]["infantry"] == 2  # siły naziemne zostają (F_yin)
    assert system.planet_units[planet]["p2"] == {"infantry": 1}
    # RULES.md 64.5: the note names the system and every ship the flagship took with it.
    note = state.ability_notes[-1]
    assert note["component"] == "units:yin_flagship"
    assert note["position"] == "102"
    assert note["lost"] == {"cruiser": 1, "destroyer": 2, "fighter": 1}
    assert "victim" not in note  # both sides lost ships


def test_cudzy_flagowiec_nie_dziala_jak_van_hauge(registry: StaticDataRegistry) -> None:
    state = _state(registry)
    system = state.systems["102"]
    system.space_units = {"p1": {"cruiser": 1}, "p2": {"flagship": 1, "destroyer": 1}}
    unit_ops.remove_units(state, system, "space", "p2", "flagship", 1, UnitCause.DESTROYED)
    assert system.space_units["p1"]["cruiser"] == 1
    assert system.space_units["p2"]["destroyer"] == 1


# ------------------------------------------------------------------------ Yin Ascendant


@ruling("F_yin/yin-ascendant/1", "breakthroughs:yinbt#1")
def test_yin_ascendant_przy_zdobyciu_i_celu_publicznym(registry: StaticDataRegistry) -> None:
    state = _state(registry)
    breakthrough.unlock_breakthrough(state, registry, "p1")
    gained = yin.alliance_factions(state, "p1")
    assert len(gained) == 1 and gained[0] not in ("yin", "sol")
    commander = next(
        lid for lid in registry.factions[gained[0]].leaders
        if registry.leaders[lid].type == "commander"
    )
    assert HookSource(SOURCE_LEADER, commander) in rules_hooks.owned_sources(state, "p1")
    triggers.fire(
        state, GameEvent.OBJECTIVE_SCORED, Moment.AFTER, subject="p1",
        ctx={"player": "p1", "objective": "x", "secret": "true"},
    )
    assert len(yin.alliance_factions(state, "p1")) == 1  # cel tajny - bez sojuszu
    triggers.fire(
        state, GameEvent.OBJECTIVE_SCORED, Moment.AFTER, subject="p1",
        ctx={"player": "p1", "objective": "x", "secret": "false"},
    )
    both = yin.alliance_factions(state, "p1")
    assert len(both) == 2 and len(set(both)) == 2  # bez powtórek („unused”)


def test_bez_przelomu_cel_nie_daje_sojuszu(registry: StaticDataRegistry) -> None:
    state = _state(registry)
    triggers.fire(
        state, GameEvent.OBJECTIVE_SCORED, Moment.AFTER, subject="p1",
        ctx={"player": "p1", "objective": "x", "secret": "false"},
    )
    assert yin.alliance_factions(state, "p1") == []


# ------------------------------------------------------------------------- Brother Omar


def test_omar_spelnia_zielony_prerekwizyt(registry: StaticDataRegistry) -> None:
    state = _state(registry)
    tech = registry.technologies["dxa"]  # wymaga 1 zielonego
    assert technology.missing_prerequisites(state, registry, "p1", tech)
    state.players["p1"].leader_states = {"yincommander": "unlocked"}
    assert not technology.missing_prerequisites(state, registry, "p1", tech)


@ruling("leaders:yincommander#2")
def test_omar_zwrot_piechoty_tylko_dla_technologii_innego_gracza(
    registry: StaticDataRegistry,
) -> None:
    state = _state(registry)
    planet = _planet(registry, "20")
    state.systems["101"].planet_units = {planet: {"p1": {"infantry": 2}}}
    state.players["p1"].leader_states = {"yincommander": "unlocked"}
    skip = f"{technology.INFANTRY_SKIP_PREFIX}101|{planet}"
    with pytest.raises(ValueError, match="another player owns"):
        technology.plan_research(state, registry, "p1", "fl", [skip])
    state.players["p2"].technologies = ["fl"]
    assert skip in [v for v, _ in technology.skip_choices(state, registry, "p1")]
    plan = technology.plan_research(state, registry, "p1", "fl", [skip])
    after = state.clone()
    technology.apply_research(after, "p1", plan)
    assert "fl" in after.players["p1"].technologies
    assert after.systems["101"].planet_units[planet]["p1"]["infantry"] == 1


def test_bez_omara_nie_ma_skipu_piechoty(registry: StaticDataRegistry) -> None:
    state = _state(registry)
    planet = _planet(registry, "20")
    state.systems["101"].planet_units = {planet: {"p1": {"infantry": 2}}}
    state.players["p2"].technologies = ["fl"]
    skip = f"{technology.INFANTRY_SKIP_PREFIX}101|{planet}"
    assert skip not in [v for v, _ in technology.skip_choices(state, registry, "p1")]
    with pytest.raises(ValueError):
        technology.plan_research(state, registry, "p1", "fl", [skip])


# ----------------------------------------------------------------- walka: rulingi F_yin


def _ground(state: GameState, registry: StaticDataRegistry, p2_units: dict[str, int]) -> None:
    planet = _planet(registry, "21")
    state.systems["102"].planet_units = {planet: {"p1": {"infantry": 2}, "p2": p2_units}}
    state.active_combat = ActiveCombat(
        kind="ground", position="102", planet=planet, attacker="p1", defender="p2",
    )


def test_strona_bez_sil_przegrywa_bez_rzutu(registry: StaticDataRegistry) -> None:
    state = _state(registry)
    _ground(state, registry, {})
    after = battle.roll_round(state, grid_from_state(state, registry), registry)
    assert after.active_combat is not None
    assert after.active_combat.step is CombatStep.DONE
    assert after.active_combat.winner == "p1"
    assert after.active_combat.log == []


def test_indoctrination_tylko_przeciw_piechocie(registry: StaticDataRegistry) -> None:
    state = _state(registry)
    state.players["p1"].trade_goods = 3
    _ground(state, registry, {"mech": 1})
    assert not yin._indoctrination_ready(state, "p1", {"kind": "ground"})  # same mechy (F_yin)
    _ground(state, registry, {"mech": 1, "infantry": 1})
    assert yin._indoctrination_ready(state, "p1", {"kind": "ground"})


def test_indoctrination_notatka_ma_ofiare(registry: StaticDataRegistry) -> None:
    """RULES.md 64.5: the note names the rival whose infantry was replaced (the mark's colour)."""
    state = _state(registry)
    state.players["p1"].trade_goods = 2
    _ground(state, registry, {"infantry": 2})
    yin.indoctrination(state, "p1", {
        "params": {"unit": "infantry", "planets": [], "trade_goods": 2},
    })
    note = next(n for n in state.ability_notes if n["component"] == "abilities:indoctrination")
    assert note["victim"] == "p2"
    assert note["units"] == {"infantry": 1}


def test_indoctrination_mech_notatka_ma_ofiare_i_mech(registry: StaticDataRegistry) -> None:
    state = _state(registry)
    state.players["p1"].trade_goods = 3
    _ground(state, registry, {"infantry": 2})
    yin.indoctrination(state, "p1", {
        "params": {"unit": "mech", "planets": [], "trade_goods": 3},
    })
    note = next(n for n in state.ability_notes if n["component"] == "abilities:indoctrination")
    assert note["victim"] == "p2"
    assert note["units"] == {"mech": 1}


def test_greyfire_nie_przeciw_yin_i_od_dwoch_sil(registry: StaticDataRegistry) -> None:
    state = _state(registry)
    window = OpenWindow(GameEvent.COMBAT, Moment.START, {})
    _ground(state, registry, {"infantry": 2})
    # Posiadacz p2 walczy z Yin - notka niezagrywalna.
    assert yin._greyfire_condition(state, registry, "p2", window) is not None
    state.players["p1"].faction = "letnev"
    assert yin._greyfire_condition(state, registry, "p2", window) is None
    _ground(state, registry, {"infantry": 1})
    state.systems["102"].planet_units[_planet(registry, "21")]["p1"] = {"infantry": 1}
    assert yin._greyfire_condition(state, registry, "p2", window) is not None


def test_hit_target_if_able(registry: StaticDataRegistry) -> None:
    """Impulse Core: bez nie-myśliwców przeciwnik przypisuje trafienie dowolnie („if able”)."""
    state = _state(registry)
    state.systems["102"].space_units = {"p1": {"cruiser": 1}, "p2": {"fighter": 2}}
    state.active_combat = ActiveCombat(
        kind="space", position="102", attacker="p1", defender="p2",
    )
    params = {"params": {"ship": "cruiser"}}
    yin.impulse_core(state, "p1", params)
    combat = state.active_combat
    assert combat.start_hits == {"p2": 1}
    assert "p2" not in combat.hit_targets  # brak nie-myśliwców - bez wymogu celu


# --------------------------------------------------------------------- Brother Milor Ω


@ruling("F_yin/brother-milor-omega-replaced-by-omega-omega/2")
def test_milor_tylko_w_fazie_akcji_i_w_walce(registry: StaticDataRegistry) -> None:
    state = _state(registry)
    ctx = {"player": "p2", "base_type": "destroyer", "zone": "space", "position": "102"}
    assert not yin._milor_ready(state, "p1", ctx)  # brak walki
    state.active_combat = ActiveCombat(kind="space", position="102", attacker="p1", defender="p2")
    assert yin._milor_ready(state, "p1", ctx)
    state.phase = Phase.STATUS
    assert not yin._milor_ready(state, "p1", ctx)  # F_yin Ω: tylko faza akcji


# --------------------------------------------------------------- Quantum Dissemination


def test_dissemination_bez_domow_i_mecatolu_z_custodians(registry: StaticDataRegistry) -> None:
    state = _state(registry)
    targets = {planet for _, planet in yin.dissemination_targets(state, registry)}
    assert "darien" not in targets  # planeta domowa
    assert "mr" not in targets  # żeton Custodians (R_custodians_token)
    assert _planet(registry, "21") in targets and _planet(registry, "20") in targets
    state.custodians_removed = True
    assert "mr" in {p for _, p in yin.dissemination_targets(state, registry)}


def test_dissemination_kolejka_systemow(registry: StaticDataRegistry) -> None:
    state = _state(registry)
    a, b = _planet(registry, "20"), _planet(registry, "21")
    yin.quantum_dissemination(
        state, registry, "p1", {"planet1": f"101|{a}", "planet2": f"102|{b}", "planet3": "none"},
    )
    inv = state.invasion
    assert inv is not None and inv.source == "leaders:yinhero"
    assert inv.position == "101" and inv.queue[0]["position"] == "102"
    assert state.systems["102"].planet_units[b]["p1"]["infantry"] == 1


def test_dissemination_notuje_planety_i_liczbe_piechoty(registry: StaticDataRegistry) -> None:
    """RULES.md 64.4: the hero entry names the planets and how many infantry really landed."""
    state = _state(registry)
    a, b = _planet(registry, "20"), _planet(registry, "21")
    yin.quantum_dissemination(
        state, registry, "p1",
        {"planet1": f"101|{a}", "planet2": f"101|{a}", "planet3": f"102|{b}"},
    )
    drops = [e for e in state.active_effects if e.key == "leaders:yinhero:drop"]
    assert len(drops) == 1
    assert drops[0].owner == "p1"
    assert drops[0].data["hero_units"] == {a: 2, b: 1}
    assert drops[0].data.get("silent") is True


def test_dissemination_zamkniecie_otwiera_kolejny_system(registry: StaticDataRegistry) -> None:
    from src.core import invasion
    from src.core.game_state import InvasionPhase

    state = _state(registry)
    a, b = _planet(registry, "20"), _planet(registry, "21")
    yin.quantum_dissemination(
        state, registry, "p1", {"planet1": f"101|{a}", "planet2": f"102|{b}", "planet3": "none"},
    )
    grid = grid_from_state(state, registry)
    state = invasion.advance(state, grid, registry)  # COMMIT -> (brak walki) ESTABLISH
    assert state.invasion is not None and state.invasion.phase is InvasionPhase.ESTABLISH
    state.exploration = None  # wynik eksploracji nieistotny dla kolejki
    state = invasion.advance(state, grid, registry)
    assert state.invasion is not None and state.invasion.position == "102"
    assert state.invasion.phase is InvasionPhase.COMMIT and not state.invasion.queue


def test_okno_badania_pokazuje_skip_piechoty(registry: StaticDataRegistry) -> None:
    from src.core.strategy_cards.technology import research_view

    state = _state(registry)
    planet = _planet(registry, "20")
    state.systems["101"].planet_units = {planet: {"p1": {"infantry": 1}}}
    state.players["p1"].leader_states = {"yincommander": "unlocked"}
    state.players["p2"].technologies = ["fl"]
    view = research_view(state, registry, "p1", 6)
    assert [s["value"] for s in view["infantry_skips"]] == [f"infantry:101|{planet}"]
    row = next(r for r in view["tree"] if r["id"] == "fl")
    assert row["status"] == "skippable" and row["infantrySkip"] is True


def _specialty_planets(
    registry: StaticDataRegistry, specs: tuple[str, ...], count: int
) -> list[str]:
    """Planets whose printed technology specialties are exactly ``specs`` (data-driven)."""
    found = [
        p.id
        for p in registry.planets.values()
        if tuple(s.upper() for s in (p.tech_specialties or [])) == specs
    ]
    assert len(found) >= count, specs
    return found[:count]


def test_research_view_lists_every_symbol_source(registry: StaticDataRegistry) -> None:
    """The view names every source per colour: Brother Omar (effect), a ready and an exhausted
    specialty planet (one entry per specialty), and owned technologies. ``owned_colors`` still
    counts technologies only; Psychoarchaeology makes the exhausted planet usable."""
    from src.core.strategy_cards.technology import research_view

    state = _state(registry)
    ready_biotic, tired_biotic = _specialty_planets(registry, ("BIOTIC",), 2)
    two_specs = _specialty_planets(registry, ("WARFARE", "CYBERNETIC"), 1)[0]
    owners = state.systems["101"].planet_owners
    owners.update({ready_biotic: "p1", tired_biotic: "p1", two_specs: "p1"})
    state.players["p1"].exhausted_planets = [tired_biotic]
    state.players["p1"].technologies = ["dxa"]  # a BIOTIC technology
    state.players["p1"].leader_states = {"yincommander": "unlocked"}

    view = research_view(state, registry, "p1", 0)
    assert view["specialty_without_exhaust"] is False
    assert view["owned_colors"] == {"BIOTIC": 1}  # Omar does NOT count as a technology
    biotic = view["symbol_sources"]["BIOTIC"]
    assert {"kind": "technology", "id": "dxa", "name": registry.technologies["dxa"].name} in biotic
    omar = [s for s in biotic if s["kind"] == "effect"]
    assert len(omar) == 1 and "Omar" in omar[0]["name"]
    # The effect entries are exactly the virtual prerequisites, per colour (no more, no less).
    virtual = technology.virtual_prerequisites(state, "p1")
    for color in technology.COLORS:
        effects = [
            s for s in view["symbol_sources"].get(color, []) if s["kind"] == "effect"
        ]
        assert len(effects) == virtual.get(color, 0), color
    by_id = {s["id"]: s for s in biotic if s["kind"] == "planet"}
    assert by_id[ready_biotic]["usable"] is True
    assert by_id[tired_biotic]["usable"] is False  # exhausted: listed, but not usable now
    # One entry per specialty of the two-specialty planet, under each of its colours.
    for color in ("WARFARE", "CYBERNETIC"):
        entries = [s for s in view["symbol_sources"][color] if s["id"] == two_specs]
        assert len(entries) == 1 and entries[0]["kind"] == "planet"
        assert entries[0]["usable"] is True

    # Psychoarchaeology: exhausted planets give their specialty, so it counts as usable.
    state.players["p1"].technologies = [*state.players["p1"].technologies, "pa"]
    view = research_view(state, registry, "p1", 0)
    assert view["specialty_without_exhaust"] is True
    tired = [s for s in view["symbol_sources"]["BIOTIC"] if s["id"] == tired_biotic]
    assert tired and all(s["usable"] is True for s in tired)


def test_exhausted_two_specialty_planet_listed_twice_not_usable(
    registry: StaticDataRegistry,
) -> None:
    """An exhausted planet with two specialties appears once per specialty (both colours)
    with ``usable`` False; Psychoarchaeology makes both entries usable."""
    from src.core.strategy_cards.technology import research_view

    state = _state(registry)
    two_specs = _specialty_planets(registry, ("WARFARE", "CYBERNETIC"), 1)[0]
    state.systems["101"].planet_owners[two_specs] = "p1"
    state.players["p1"].exhausted_planets = [two_specs]

    view = research_view(state, registry, "p1", 0)
    for color in ("WARFARE", "CYBERNETIC"):
        entries = [s for s in view["symbol_sources"][color] if s["id"] == two_specs]
        assert len(entries) == 1 and entries[0]["kind"] == "planet"
        assert entries[0]["usable"] is False

    state.players["p1"].technologies = ["pa"]  # Psychoarchaeology
    view = research_view(state, registry, "p1", 0)
    for color in ("WARFARE", "CYBERNETIC"):
        entries = [s for s in view["symbol_sources"][color] if s["id"] == two_specs]
        assert len(entries) == 1 and entries[0]["usable"] is True


def test_psychoarchaeology_same_specialty_planet_covers_both_researches(
    registry: StaticDataRegistry,
) -> None:
    """Through the engine: with Psychoarchaeology the SAME specialty planet covers a missing
    symbol in the first research and again in the second - it is never exhausted."""
    from collections import Counter

    state = _state(registry)
    planet = _specialty_planets(registry, ("BIOTIC",), 1)[0]
    state.systems["101"].planet_owners[planet] = "p1"
    state.players["p1"].technologies = ["pa"]  # Psychoarchaeology

    def one_missing_biotic() -> str:
        owned = set(state.players["p1"].technologies)
        for tech in technology.tech_pool(state, registry, "p1").values():
            if tech.id not in owned and technology.missing_prerequisites(
                state, registry, "p1", tech
            ) == Counter({"BIOTIC": 1}):
                return tech.id
        raise AssertionError("no technology with exactly one missing BIOTIC prerequisite")

    for _ in range(2):
        tech_id = one_missing_biotic()
        plan = technology.plan_research(state, registry, "p1", tech_id, [planet])
        assert plan.exhaust_planets == (planet,)
        technology.apply_research(state, "p1", plan)
        assert tech_id in state.players["p1"].technologies
        assert planet not in state.players["p1"].exhausted_planets


def test_dissemination_cala_plansza_nie_tylko_systemy_z_jednostkami(
    registry: StaticDataRegistry,
) -> None:
    """Błąd zgłoszony przez użytkownika: cele były tylko w systemach z wpisem w stanie (tam, gdzie
    coś stało). „Any non-home planets” = każda planeta na planszy (siatka mapy)."""
    from src.api.demo_map import build_demo_grid
    from src.core import board_graph

    grid = build_demo_grid(registry)
    previous = board_graph.grid_provider()
    board_graph.bind_grid_provider(lambda: grid)
    try:
        state = _state(registry)
        # 102 bez wpisu w stanie (nic tam nie stoi) - kafel z siatki mapy (Industrex).
        empty = "102"
        del state.systems[empty]
        planet = registry.systems[grid.system_id_at(empty)].planets[0]
        assert (empty, planet) in yin.dissemination_targets(state, registry)
        yin.quantum_dissemination(
            state, registry, "p1",
            {"planet1": f"{empty}|{planet}", "planet2": "none", "planet3": "none"},
        )
        assert state.systems[empty].planet_units[planet]["p1"]["infantry"] == 1
    finally:
        board_graph.bind_grid_provider(previous)


def test_indoctrination_platnosc_wedlug_wybranej_jednostki(
    registry: StaticDataRegistry,
) -> None:
    """The payment block follows the CHOSEN replacement's cost (infantry 2, mech 3), never the
    cheapest option: with Mirror Computing 2 TG the default infantry pays 1 TG and the chosen
    mech pays 2 TG (one TG would cover only 2 influence)."""
    from src.core import offer_inputs as oi
    from src.core import payment

    state = _state(registry)
    state.players["p1"].technologies = ["mc"]
    state.players["p1"].trade_goods = 2
    state.players["p1"].exhausted_planets = list(state.players["p1"].controlled_planets)
    _ground(state, registry, {"infantry": 1})
    inputs = yin.indoctrination_inputs(state, registry, "p1", {})
    units = [o["value"] for i in inputs if i["key"] == "unit" for o in i["options"]]
    assert units == ["infantry", "mech"]
    infantry = oi.validate_params(inputs, oi.minimal_params(inputs))
    assert (infantry["unit"], infantry["trade_goods"]) == ("infantry", 1)
    assert payment.validate_payment(state, registry, "p1", "influence", [], 1) >= 2
    mech = oi.validate_params(inputs, oi.minimal_params(inputs, {"unit": "mech"}))
    assert (mech["unit"], mech["trade_goods"]) == ("mech", 2)
    assert payment.validate_payment(state, registry, "p1", "influence", [], 2) >= 3
    state.players["p1"].trade_goods = 1  # covers infantry (2), not the mech (3)
    inputs = yin.indoctrination_inputs(state, registry, "p1", {})
    units = [o["value"] for i in inputs if i["key"] == "unit" for o in i["options"]]
    assert units == ["infantry"]

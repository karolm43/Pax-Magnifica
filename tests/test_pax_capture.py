"""PAX capture mechanics and the seven PAX cards that capture (T-0112, R61.5, R67 §67.10).

Three shared mechanics have their own tests (``core/capture.py``):

- ``place_captured``: put a captured ship/mech or fighter/infantry token back on the board;
- ``produce_from_captured``: return a captured unit as a cost, then place a unit of the same type
  from the capturer's pieces (production limits / R_capture notes/6 through
  ``board_reinforcements``);
- ``ready_gained_planet``: "gain that planet readied" when the infantry count beats the value.

Each card then has one ``PaxCardCase`` driven through the real effect path (dice from the seedable
RNG, units really removed/placed) and its extra clauses are tested separately. Texts:
``assets/data/units/black_spectrum.json``, ``technologies/black_spectrum.json``,
``action_cards/black_spectrum.json``, ``genericcards/black_spectrum_firmament_plots.json``.
Rulings: ``R_capture.md``, ``C_units.md``, ``C_technology.md``, ``C_action_cards.md``,
``F_mahact.md``, ``F_arborec.md``, ``F_sol.md``, ``R62.md:495`` (official Seethe assumption).
"""

from __future__ import annotations

from collections.abc import Callable

import pytest

from src.core import (
    action_cards,
    battle,
    board_reinforcements,
    capture,
    control,
    economy,
    fracture,
    invasion,
    leaders,
    objective_progress,
    objectives,
    plots,
    production,
    reaction_cards,
    rules_hooks,
    space_cannon,
    strategic_action,
    technology,
    timing,
    triggers,
    unit_ops,
)
from src.core.combat import resolve_unit_variant
from src.core.game_events import GameEvent, Moment
from src.core.game_state import (
    ActiveCombat,
    CombatStep,
    EliminatedPlayer,
    GameState,
    InvasionPhase,
    InvasionState,
    PendingOffer,
    Phase,
    PlayerState,
    PlotCard,
    SystemState,
    TacticalStep,
    WindowType,
)
from src.core.hooks.factions import firmament as fm
from src.core.registry import StaticDataRegistry
from src.core.state_grid import grid_from_state
from src.core.unit_ops import UnitCause
from tests.pax_kit import PaxCardCase, PaxGame, PaxRun, bound_registry, run_pax_case
from tests.test_pax_ruling_coverage import pax_ruling

HOME = "000"
FIELD = "101"
WARSUN = "102"
BUILD = "103"
INFLUENCE = "104"
HOME_PLANET = "hp"
FIELD_PLANET = "lodor"  # system 26: 3 resources, 1 influence
INFLUENCE_PLANET = "wellon"  # system 19: 1 resource, 2 influence
BUILD_PLANET = "buildp"

PAX = "black_spectrum"


# ===================================================================================== helpers


def _check(condition: object, message: str) -> None:
    assert condition, message


@pytest.fixture(autouse=True)
def _bound(registry: StaticDataRegistry) -> None:
    """Plain mechanic tests read static data through the bound registry."""
    rules_hooks.bind_registry(registry)


def _players(*ids: str) -> dict[str, PlayerState]:
    return {pid: PlayerState(player_id=pid, color=pid) for pid in ids}


def _base(seed: int) -> GameState:
    """p1 (Sol) and p2 (Mahact); no home planet, one field planet each side owns/unowns."""
    return GameState(
        phase=Phase.ACTION,
        active_player_id="p1",
        seating_order=["p1", "p2"],
        players={
            "p1": PlayerState(player_id="p1", color="red", faction="sol", home_position=HOME,
                              commodity_value=3),
            "p2": PlayerState(player_id="p2", color="blue", faction="hacan",
                              commodity_value=3),
        },
        systems={
            HOME: SystemState(position=HOME, system_id="19"),
            FIELD: SystemState(
                position=FIELD, system_id="26", planet_owners={FIELD_PLANET: "p2"},
                planet_units={FIELD_PLANET: {"p2": {"infantry": 1}}},
            ),
            WARSUN: SystemState(position=WARSUN, system_id="64"),
            BUILD: SystemState(
                position=BUILD, system_id="35", planet_owners={BUILD_PLANET: "p1"},
                planet_units={BUILD_PLANET: {"p1": {"spacedock": 1}}},
            ),
            INFLUENCE: SystemState(
                position=INFLUENCE, system_id="19",
                planet_owners={INFLUENCE_PLANET: "p1"},
                planet_units={INFLUENCE_PLANET: {"p1": {"infantry": 2}}},
            ),
        },
        rng_seed=seed,
    )


def _techs(state: GameState, player_id: str, *aliases: str) -> None:
    state.players[player_id].technologies = list(aliases)


def _carry(source: GameState, built: GameState) -> GameState:
    """The kit sets the content set BEFORE ``setup``; a hand-built state must keep it."""
    built.decks.content_set = source.decks.content_set
    return built


# ================================================================== mechanic 1: place captured


def test_place_captured_token_returns_it_to_the_board(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    for reg in (registry, pax_registry):
        state = _base(1)
        state.players["p1"].captured_tokens = {"infantry": 2}
        with bound_registry(reg):
            placed = capture.place_captured(state, "p1", "infantry", HOME, HOME_PLANET, 2)
        assert placed == 2
        assert state.players["p1"].captured_tokens == {}
        assert state.systems[HOME].planet_units[HOME_PLANET]["p1"] == {"infantry": 2}


def test_place_captured_ship_returns_to_its_owner(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    for reg in (registry, pax_registry):
        state = _base(1)
        state.players["p1"].captured_units = {"p2": {"destroyer": 1}}
        with bound_registry(reg):
            capture.place_captured(state, "p1", "destroyer", FIELD, "space", owner="p2")
        assert state.players["p1"].captured_units == {}
        assert state.systems[FIELD].space_units["p2"] == {"destroyer": 1}


def test_place_captured_refuses_a_wrong_zone_and_an_empty_sheet() -> None:
    state = _base(1)
    state.players["p1"].captured_tokens = {"infantry": 1}
    with pytest.raises(ValueError, match="not captured"):
        capture.place_captured(state, "p1", "fighter", HOME, "space", 1)
    state.players["p1"].captured_units = {"p2": {"cruiser": 1}}
    with pytest.raises(ValueError, match="cannot be placed"):
        capture.place_captured(state, "p1", "cruiser", FIELD, FIELD_PLANET, owner="p2")
    # Infantry may go into a war sun / flagship space area (the PAX infantry cards' clause).
    state.players["p1"].captured_tokens = {"infantry": 1}
    capture.place_captured(state, "p1", "infantry", WARSUN, "space", 1)
    assert state.systems[WARSUN].space_units["p1"] == {"infantry": 1}


# ============================================================== mechanic 2: produce from captured


def test_produce_from_captured_returns_the_cost_and_places_a_new_unit() -> None:
    state = _base(1)
    state.players["p1"].captured_units = {"p1": {"cruiser": 1}}
    before = unit_ops.count_in_zone(state.systems[FIELD], "space", "p1", "cruiser")
    placed = capture.produce_from_captured(
        state, "p1", "cruiser", FIELD, "space", owner="p1"
    )
    assert placed == 1
    assert state.players["p1"].captured_units == {}
    assert unit_ops.count_in_zone(state.systems[FIELD], "space", "p1", "cruiser") == before + 1


def test_produce_from_captured_uses_reinforcements_when_the_unit_was_foreign() -> None:
    state = _base(1)
    state.players["p1"].captured_tokens = {"fighter": 1}
    capture.produce_from_captured(state, "p1", "fighter", FIELD, "space")
    assert state.players["p1"].captured_tokens == {}
    assert state.systems[FIELD].space_units["p1"] == {"fighter": 1}


# ============================================================== mechanic 3: gained planet readied


def test_ready_gained_planet_counts_infantry_over_resources() -> None:
    state = _base(1)
    state.systems[FIELD].planet_owners[FIELD_PLANET] = "p1"
    state.systems[FIELD].planet_units[FIELD_PLANET] = {"p1": {"infantry": 1, "mech": 1}}
    state.players["p1"].exhausted_planets = [FIELD_PLANET]
    # Lodor: 3 resources. One infantry + one mech: mechs do not count, so not readied.
    assert capture.ready_gained_planet(state, "p1", FIELD, FIELD_PLANET) is False
    assert FIELD_PLANET in state.players["p1"].exhausted_planets
    state.systems[FIELD].planet_units[FIELD_PLANET] = {"p1": {"infantry": 4, "mech": 1}}
    assert capture.ready_gained_planet(state, "p1", FIELD, FIELD_PLANET) is True
    assert FIELD_PLANET not in state.players["p1"].exhausted_planets


def test_ready_gained_planet_spec_ops_uses_resource_or_influence() -> None:
    state = _base(1)
    # Lodor: 3 resources, 1 influence. Two infantry beat the influence but not the resources.
    state.systems[FIELD].planet_owners[FIELD_PLANET] = "p1"
    state.systems[FIELD].planet_units[FIELD_PLANET] = {"p1": {"infantry": 2}}
    state.players["p1"].exhausted_planets = [FIELD_PLANET]
    assert capture.ready_gained_planet(state, "p1", FIELD, FIELD_PLANET) is False
    assert capture.ready_gained_planet(
        state, "p1", FIELD, FIELD_PLANET, compare_influence=True
    ) is True
    assert FIELD_PLANET not in state.players["p1"].exhausted_planets


def test_ready_gained_planet_requires_control() -> None:
    state = _base(1)
    state.systems[FIELD].planet_owners[FIELD_PLANET] = "p2"
    state.systems[FIELD].planet_units[FIELD_PLANET] = {"p1": {"infantry": 5}}
    assert capture.ready_gained_planet(state, "p1", FIELD, FIELD_PLANET) is False


# ======================================================================= thresholds from assets


def test_pax_thresholds_come_from_the_card_text(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    from src.core.hooks import technologies_passive

    with bound_registry(registry):
        assert technologies_passive.revive_threshold("inf2") == 6
        assert technologies_passive.revive_threshold("so2") == 5
    with bound_registry(pax_registry):
        assert technologies_passive.revive_threshold("inf2") == 6
        assert technologies_passive.revive_threshold("so2") == 5  # "5-10", not the 6 fallback
        assert technologies_passive.revive_threshold("lw2") == 6


# ============================================================================ Infantry II (PAX)


def _infantry_state(seed: int, alias: str, unit_kind: str) -> GameState:
    """p1 has the upgrade, no home planet, six infantry on the field and a war sun in orbit."""
    state = _base(seed)
    _techs(state, "p1", alias)
    system = state.systems[FIELD]
    system.planet_units = {
        FIELD_PLANET: {"p1": {"infantry": 6}, "p2": {"infantry": 1}},
    }
    state.systems[WARSUN].space_units = {"p1": {"warsun": 1, "flagship": 1}}
    state.players["p1"].faction = unit_kind
    return state


def _infantry_setup(
    alias: str, unit_kind: str
) -> Callable[[GameState, StaticDataRegistry], GameState]:
    def setup(state: GameState, _registry: StaticDataRegistry) -> GameState:
        return _carry(state, _infantry_state(int(state.rng_seed or 0), alias, unit_kind))

    return setup


def _destroy_and_return(state: GameState) -> None:
    """The real destruction (dice roll from the seed) and the start-of-turn placement."""
    unit_ops.remove_units(
        state, state.systems[FIELD], FIELD_PLANET, "p1", "infantry", 6, UnitCause.DESTROYED
    )
    triggers.fire(state, GameEvent.TURN, Moment.START, subject="p1", ctx={"player": "p1"})


def _warsun_infantry(run: PaxRun) -> int:
    return int(run.after.systems[WARSUN].space_units.get("p1", {}).get("infantry", 0))


def _inf2_case() -> PaxCardCase:
    setup = _infantry_setup("inf2", "sol")

    return PaxCardCase(
        component_key="technologies:inf2",
        setup=setup,
        act=lambda game: _destroy_and_return(game.state),
        label="turn:start:p1",
        expect_official=lambda run: _check(
            _warsun_infantry(run) == 0,
            "official Infantry II: no home planet, the rolled infantry return to reserve",
        ),
        expect_pax=lambda run: _check(
            _warsun_infantry(run) > 0 and run.after.players["p1"].captured_tokens == {},
            "PAX Infantry II: rolled infantry are captured and placed by the war sun",
        ),
        outcome=_warsun_infantry,
        visible=True,
    )


def _so2_case() -> PaxCardCase:
    setup = _infantry_setup("so2", "sol")

    return PaxCardCase(
        component_key="technologies:so2",
        setup=setup,
        act=lambda game: _destroy_and_return(game.state),
        label="turn:start:p1",
        expect_official=lambda run: _check(
            _warsun_infantry(run) == 0, "official Spec Ops II: no ship placement clause"
        ),
        expect_pax=lambda run: _check(
            _warsun_infantry(run) > 0 and run.after.players["p1"].captured_tokens == {},
            "PAX Spec Ops II: captured infantry return to the war sun",
        ),
        outcome=_warsun_infantry,
        visible=True,
    )


def _lw2_setup(state: GameState, _registry: StaticDataRegistry) -> GameState:
    base = _infantry_setup("lw2", "arborec")(state, _registry)
    # Letani Warrior II places on a planet with a structure (no home-system clause).
    base.systems[BUILD].planet_units[BUILD_PLANET]["p1"]["infantry"] = 0
    return base


def _lw2_case() -> PaxCardCase:
    def placed(run: PaxRun) -> int:
        return int(
            run.after.systems[BUILD].planet_units[BUILD_PLANET]["p1"].get("infantry", 0)
        )

    def act(game: PaxGame) -> None:
        _destroy_and_return(game.state)
        offers = [offer for offer in game.state.pending_offers if offer.player_id == "p1"]
        if offers:
            waiting = game.state.players["p1"].infantry_ii_on_card
            params = {
                f"infantry_{i}": f"{BUILD}|{BUILD_PLANET}" for i in range(1, waiting + 1)
            }
            game.state = triggers.accept_offer(game.state, "p1", offers[0].id, params)

    return PaxCardCase(
        component_key="technologies:lw2",
        setup=_lw2_setup,
        act=act,
        label="turn:start:p1",
        expect_official=lambda run: _check(
            placed(run) == 0, "official Letani Warrior II: only a home planet, none controlled"
        ),
        expect_pax=lambda run: _check(
            placed(run) > 0, "PAX Letani Warrior II: placed on the planet with a structure"
        ),
        outcome=placed,
        visible=True,
    )


_cl2_setup = _infantry_setup("cl2", "mahact")


def _cl2_case() -> PaxCardCase:
    def act(game: PaxGame) -> None:
        unit_ops.remove_units(
            game.state, game.state.systems[FIELD], FIELD_PLANET, "p1", "infantry", 1,
            UnitCause.DESTROYED,
        )
        offers = [offer for offer in game.state.pending_offers if offer.player_id == "p1"]
        if offers:
            game.state = triggers.accept_offer(
                game.state, "p1", offers[0].id, {"pick": "gain"}
            )
        triggers.fire(game.state, GameEvent.TURN, Moment.START, subject="p1",
                      ctx={"player": "p1"})

    def observed(run: PaxRun) -> tuple[int, int, int]:
        return (
            _warsun_infantry(run),
            int(run.after.players["p1"].infantry_ii_on_card),
            int(run.after.players["p1"].commodities),
        )

    return PaxCardCase(
        component_key="technologies:cl2",
        setup=_cl2_setup,
        act=act,
        label="turn:start:p1",
        expect_official=lambda run: _check(
            observed(run) == (0, 1, 1),
            "official Crimson Legionnaire II: on the card, no war sun placement",
        ),
        expect_pax=lambda run: _check(
            observed(run) == (1, 0, 1),
            "PAX Crimson Legionnaire II: on the card, then placed by the war sun",
        ),
        outcome=lambda run: observed(run)[0],
        visible=True,
    )


INFANTRY_CASES = {
    "inf2": _inf2_case,
    "so2": _so2_case,
    "lw2": _lw2_case,
    "cl2": _cl2_case,
}
INFANTRY_FACTORIES = {
    "inf2": lambda seed: _infantry_state(seed, "inf2", "sol"),
    "so2": lambda seed: _infantry_state(seed, "so2", "sol"),
    "lw2": lambda seed: _infantry_state(seed, "lw2", "arborec"),
    "cl2": lambda seed: _infantry_state(seed, "cl2", "mahact"),
}


@pytest.mark.parametrize("alias", sorted(INFANTRY_CASES))
def test_pax_infantry_card(
    alias: str, registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    result = run_pax_case(
        INFANTRY_CASES[alias](),
        state_factory=INFANTRY_FACTORIES[alias],
        official=registry,
        pax=pax_registry,
    )
    assert result.pax.mode != result.official.mode


def test_pax_spec_ops_readies_a_gained_planet(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    """Spec Ops II: more infantry than the resource OR influence value readies the planet."""
    for reg, active in ((registry, False), (pax_registry, True)):
        state = _base(1)
        state.decks.content_set = "pax-1.1" if active else "official"
        _techs(state, "p1", "so2")
        state.systems[FIELD].planet_units[FIELD_PLANET] = {"p1": {"infantry": 2}}
        with bound_registry(reg):
            control.set_planet_control(
                state, FIELD, FIELD_PLANET, "p1", reg, exhausted=True
            )
        if active:
            assert FIELD_PLANET not in state.players["p1"].exhausted_planets
        else:
            assert FIELD_PLANET in state.players["p1"].exhausted_planets


def test_pax_crimson_legionnaire_readies_a_gained_planet(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    for reg, active in ((registry, False), (pax_registry, True)):
        state = _base(1)
        state.decks.content_set = "pax-1.1" if active else "official"
        _techs(state, "p1", "cl2")
        state.players["p1"].faction = "mahact"
        state.systems[FIELD].planet_units[FIELD_PLANET] = {"p1": {"infantry": 4}}
        with bound_registry(reg):
            control.set_planet_control(
                state, FIELD, FIELD_PLANET, "p1", reg, exhausted=True
            )
        assert (FIELD_PLANET not in state.players["p1"].exhausted_planets) is active


# ====================================================================== Self-Assembly Routines


def _sar_state(seed: int) -> GameState:
    state = _base(seed)
    _techs(state, "p1", "sar")
    state.systems[WARSUN].space_units = {"p1": {"cruiser": 1}}
    return state


def _sar_case() -> PaxCardCase:
    def act(game: PaxGame) -> None:
        unit_ops.remove_units(
            game.state, game.state.systems[WARSUN], "space", "p1", "cruiser", 1,
            UnitCause.DESTROYED,
        )
        offers = [offer for offer in game.state.pending_offers if offer.player_id == "p1"]
        if offers:  # PAX: the explicit "exhaust to capture" offer; official: none
            game.state = triggers.accept_offer(game.state, "p1", offers[0].id, {})

    def captured(run: PaxRun) -> int:
        return int(run.after.players["p1"].captured_units.get("p1", {}).get("cruiser", 0))

    return PaxCardCase(
        component_key="technologies:sar",
        act=act,
        label="battle:destroy:102",
        expect_official=lambda run: _check(
            captured(run) == 0 and "sar" not in run.after.players["p1"].exhausted_technologies,
            "official Self-Assembly Routines: no capture clause, the card stays ready",
        ),
        expect_pax=lambda run: _check(
            captured(run) == 1 and "sar" in run.after.players["p1"].exhausted_technologies,
            "PAX Self-Assembly Routines: captures the destroyed cruiser and exhausts",
        ),
        outcome=captured,
        visible=True,
    )


def test_pax_self_assembly_reproduces_a_unit_once_per_combat(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    for reg, active in ((registry, False), (pax_registry, True)):
        state = _base(1)
        _techs(state, "p1", "sar")
        state.decks.content_set = "pax-1.1" if active else "official"
        state.players["p1"].captured_units = {"p1": {"cruiser": 1}}
        state.active_combat = ActiveCombat(
            kind="space", position=WARSUN, attacker="p1", defender="p2",
        )
        with bound_registry(reg):
            triggers.fire(
                state, GameEvent.COMBAT_ROUND, Moment.END, subject="p1",
                ctx={"player": "p1", "phase": "combat", "attacker": "p1",
                     "defender": "p2", "position": WARSUN, "kind": "space"},
            )
            offers = [offer for offer in state.pending_offers if offer.player_id == "p1"]
            if offers:
                state = triggers.accept_offer(
                    state, "p1", offers[0].id, {"unit": "p1|cruiser"}
                )
        if active:
            assert state.players["p1"].captured_units == {}
            assert unit_ops.count_in_zone(
                state.systems[WARSUN], "space", "p1", "cruiser"
            ) == 1
        else:
            assert state.players["p1"].captured_units == {"p1": {"cruiser": 1}}
            assert unit_ops.count_in_zone(
                state.systems[WARSUN], "space", "p1", "cruiser"
            ) == 0
        if not active:
            continue
        # Once per combat: a second end of round in the same combat offers nothing.
        with bound_registry(reg):
            triggers.fire(
                state, GameEvent.COMBAT_ROUND, Moment.END, subject="p1",
                ctx={"player": "p1", "phase": "combat", "attacker": "p1",
                     "defender": "p2", "position": WARSUN, "kind": "space"},
            )
        assert not [offer for offer in state.pending_offers if offer.player_id == "p1"]


def test_pax_self_assembly_does_not_run_the_official_mech_clause(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    for reg, expected in ((registry, 1), (pax_registry, 0)):
        state = _base(1)
        _techs(state, "p1", "sar")
        state.systems[WARSUN].space_units = {"p1": {"mech": 1}}
        with bound_registry(reg):
            unit_ops.remove_units(
                state, state.systems[WARSUN], "space", "p1", "mech", 1, UnitCause.DESTROYED
            )
        assert state.players["p1"].trade_goods == expected


# ================================================================================== Salvage


def _salvage_state(seed: int, defender_units: dict[str, int]) -> GameState:
    state = _base(seed)
    state.active_system = FIELD
    state.players["p1"].private.action_cards = ["salvage"]
    state.systems[FIELD].space_units = {"p1": {"destroyer": 1}, "p2": dict(defender_units)}
    state.active_combat = ActiveCombat(
        kind="space", position=FIELD, attacker="p1", defender="p2",
        step=CombatStep.ASSIGN, pending_hits={"p2": 1},
        log=[{"round": 1, "phase": "COMBAT", "rolls": {}, "hits": {"p1": 1},
              "losses": {}, "sustained": {}}],
    )
    state = timing.open_window(
        state, WindowType.COMBAT_ASSIGN_HITS, ["p2"], context={"position": FIELD}
    )
    return state


def _play_salvage(state: GameState, registry: StaticDataRegistry, base_type: str) -> GameState:
    from src.core import state_grid

    try:
        state, _implemented = action_cards.play_action_card(
            state, registry, "p1", "salvage"
        )
    except ValueError:
        return state
    grid = state_grid.grid_from_state(state, registry)
    return battle.assign_combat_hits(
        state, grid, registry, "p2", sustain={}, destroy={base_type: 1}, destroy_damaged={}
    )


def _salvage_case() -> PaxCardCase:
    def act(game: PaxGame) -> GameState:
        return _play_salvage(game.state, game.registry, "destroyer")

    def outcome(run: PaxRun) -> tuple[int, int]:
        return (
            int(run.after.players["p1"].captured_units.get("p2", {}).get("destroyer", 0)),
            int(run.after.players["p1"].trade_goods),
        )

    return PaxCardCase(
        component_key="action_cards:salvage",
        act=act,
        label="battle:assign:p2",
        expect_official=lambda run: _check(
            outcome(run) == (0, 0), "official Salvage: different window (after winning combat)"
        ),
        expect_pax=lambda run: _check(
            outcome(run) == (1, 1),
            "PAX Salvage: captures the destroyed destroyer and gains 1 trade good",
        ),
        outcome=outcome,
        visible=True,
    )


def _salvage_case_factory(seed: int) -> GameState:
    return _salvage_state(seed, {"destroyer": 1})


def test_pax_salvage_is_playable_with_nothing_to_capture(
    pax_registry: StaticDataRegistry,
) -> None:
    """[A] the card may be played while there is nothing to capture, and it has no effect."""
    state = _salvage_state(1, {"destroyer": 1})
    state.decks.content_set = "pax-1.1"
    assert state.active_combat is not None
    state.active_combat.pending_hits = {}  # the Assign Hits step with no hits left to assign
    with bound_registry(pax_registry):
        rows = action_cards.playability(state, pax_registry, "p1")
        row = next(r for r in rows if r["card_id"] == "salvage")
        assert row["playable"], "the step, not the number of hits, is the window"
        after, implemented = action_cards.play_action_card(
            state, pax_registry, "p1", "salvage"
        )
    assert implemented
    assert after.players["p1"].captured_units == {}
    assert after.players["p1"].trade_goods == 0


def test_pax_salvage_fighters_become_tokens_without_trade_goods(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    for reg, active in ((registry, False), (pax_registry, True)):
        state = _salvage_state(1, {"fighter": 1})
        state.decks.content_set = "pax-1.1" if active else "official"
        with bound_registry(reg):
            after = _play_salvage(state, reg, "fighter")
        if active:
            assert after.players["p1"].captured_tokens == {"fighter": 1}
            assert after.players["p1"].trade_goods == 0
        else:
            assert after.players["p1"].captured_tokens == {}


# =================================================================================== Seethe


def _seethe_state(seed: int) -> GameState:
    state = _base(seed)
    state.players["p1"].faction = "obsidian"
    state.players["p1"].plots = [
        PlotCard(identifier=1, tokens=["p2"], plot="seethe"),
    ]
    state.systems[FIELD].planet_units = {
        FIELD_PLANET: {
            "p2": {"infantry": 1, "pds": 1},
        },
    }
    state.systems[WARSUN].space_units = {"p1": {"cruiser": 1}}
    return state


def _seethe_case() -> PaxCardCase:
    def act(game: PaxGame) -> None:
        triggers.fire(
            game.state, GameEvent.FACTION_ABILITY_USED, Moment.AFTER, subject="p1",
            ctx={"player": "p1", "ability": "obsidian:seethe_reveal", "target": "p1",
                 "puppet": "p2"},
        )
        offers = [offer for offer in game.state.pending_offers if offer.player_id == "p1"]
        if offers:
            game.state = triggers.accept_offer(
                game.state, "p1", offers[0].id, {"planet": FIELD_PLANET}
            )

    def captured(run: PaxRun) -> int:
        return int(run.after.players["p1"].captured_tokens.get("infantry", 0))

    def pds_left(run: PaxRun) -> int:
        by_player = run.after.systems[FIELD].planet_units.get(FIELD_PLANET, {})
        return int(by_player.get("p2", {}).get("pds", 0))

    return PaxCardCase(
        component_key="genericcards:seethe",
        act=act,
        label="faction:ability:obsidian:seethe_reveal",
        expect_official=lambda run: _check(
            captured(run) == 0 and pds_left(run) == 0,
            "official Seethe: destroys every unit on the planet",
        ),
        expect_pax=lambda run: _check(
            captured(run) == 1 and pds_left(run) == 1,
            "PAX Seethe: captures the puppet's unit and the structure stays",
        ),
        outcome=captured,
        visible=True,
    )


def _reveal_seethe(state: GameState) -> GameState:
    """Fire the Seethe reveal and accept the plot's planet pick (the real trigger path)."""
    triggers.fire(
        state, GameEvent.FACTION_ABILITY_USED, Moment.AFTER, subject="p1",
        ctx={"player": "p1", "ability": "obsidian:seethe_reveal", "target": "p1",
             "puppet": "p2"},
    )
    offers = [offer for offer in state.pending_offers if offer.player_id == "p1"]
    assert offers
    return triggers.accept_offer(state, "p1", offers[0].id, {"planet": FIELD_PLANET})


@pax_ruling("F_firmament/seethe/7")
def test_pax_seethe_keeps_the_puppets_planet_and_structure_without_an_obsidian_unit(
    pax_registry: StaticDataRegistry,
) -> None:
    """F_firmament Seethe 7 (user 2026-12-08): with no Obsidian unit on the planet the puppet keeps
    the planet and its PDS (the structures stay); only its ground forces are captured."""
    state = _seethe_state(1)
    state.decks.content_set = "pax-1.1"
    with bound_registry(pax_registry):
        state = _reveal_seethe(state)
    assert state.players["p1"].captured_tokens == {"infantry": 1}
    assert state.systems[FIELD].planet_owners[FIELD_PLANET] == "p2"
    assert unit_ops.count_in_zone(
        state.systems[FIELD], FIELD_PLANET, "p2", "pds"
    ) == 1
    assert unit_ops.count_in_zone(
        state.systems[FIELD], FIELD_PLANET, "p2", "infantry"
    ) == 0


@pax_ruling("F_firmament/seethe/7")
def test_pax_seethe_destroys_the_exposed_structures_and_keeps_the_puppets_planet(
    pax_registry: StaticDataRegistry,
) -> None:
    """F_firmament Seethe 7 (user 2026-12-08): with an Obsidian unit on the planet the puppet's
    exposed PDS and space dock are destroyed, but the structure-only puppet keeps the planet
    (R_pds 14 / R_space_dock 15 - Thunder's Edge 4.1/4.2)."""
    state = _seethe_state(1)
    state.decks.content_set = "pax-1.1"
    state.systems[FIELD].planet_units[FIELD_PLANET]["p2"]["spacedock"] = 1
    state.systems[FIELD].planet_units[FIELD_PLANET]["p1"] = {"infantry": 1}
    with bound_registry(pax_registry):
        state = _reveal_seethe(state)
    assert state.players["p1"].captured_tokens == {"infantry": 1}
    assert state.systems[FIELD].planet_owners[FIELD_PLANET] == "p2"
    assert unit_ops.count_in_zone(
        state.systems[FIELD], FIELD_PLANET, "p2", "pds"
    ) == 0
    assert unit_ops.count_in_zone(
        state.systems[FIELD], FIELD_PLANET, "p2", "spacedock"
    ) == 0
    assert unit_ops.count_in_zone(
        state.systems[FIELD], FIELD_PLANET, "p1", "infantry"
    ) == 1


def test_pax_seethe_reveal_never_captures_the_obsidians_own_units(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    """F_firmament Seethe 2 (user 2026-12-07): the reveal takes the units of OTHER players only.

    The Obsidian's own infantry stands on the planet too (a coexisting unit in a PAX game); the
    capture leaves it where it is and takes only the puppeted player's pieces.
    """
    del registry  # the PAX registry drives the clause
    state = _seethe_state(1)
    state.decks.content_set = "pax-1.1"
    state.systems[FIELD].planet_units[FIELD_PLANET]["p1"] = {"infantry": 1}
    with bound_registry(pax_registry):
        triggers.fire(
            state, GameEvent.FACTION_ABILITY_USED, Moment.AFTER, subject="p1",
            ctx={"player": "p1", "ability": "obsidian:seethe_reveal", "target": "p1",
                 "puppet": "p2"},
        )
        offers = [offer for offer in state.pending_offers if offer.player_id == "p1"]
        assert offers
        state = triggers.accept_offer(state, "p1", offers[0].id, {"planet": FIELD_PLANET})
    assert state.players["p1"].captured_tokens.get("infantry") == 1  # only the puppet's unit
    assert unit_ops.count_in_zone(
        state.systems[FIELD], FIELD_PLANET, "p1", "infantry"
    ) == 1  # its own unit stayed


def test_pax_seethe_status_returns_and_replaces(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    for reg, active in ((registry, False), (pax_registry, True)):
        state = _seethe_state(1)
        state.decks.content_set = "pax-1.1" if active else "official"
        state.players["p1"].captured_units = {"p2": {"destroyer": 1}}
        with bound_registry(reg):
            triggers.fire(
                state, GameEvent.PHASE, Moment.START, ctx={"phase": "status"}
            )
            if active:
                offers = [offer for offer in state.pending_offers if offer.player_id == "p1"]
                if offers:
                    state = triggers.accept_offer(
                        state, "p1", offers[0].id,
                        {"ships": [f"p2|destroyer>{WARSUN}|space"]},
                    )
        if active:
            assert state.players["p1"].captured_units == {}
            assert unit_ops.count_in_zone(
                state.systems[WARSUN], "space", "p1", "destroyer"
            ) == 1
        else:
            # Official Seethe's status clause destroys an infantry instead - nothing to return.
            assert state.players["p1"].captured_units == {"p2": {"destroyer": 1}}


def test_pax_seethe_status_is_optional(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    """F_firmament Seethe 5 (user 2026-12-07): the Obsidian may keep every captured unit."""
    del registry  # the PAX registry drives the clause
    state = _seethe_state(1)
    state.decks.content_set = "pax-1.1"
    state.players["p1"].captured_units = {"p2": {"destroyer": 1}}
    with bound_registry(pax_registry):
        triggers.fire(state, GameEvent.PHASE, Moment.START, ctx={"phase": "status"})
        offers = [offer for offer in state.pending_offers if offer.player_id == "p1"]
        assert offers, "the status return is offered"
        assert not offers[0].mandatory, "the return is optional"
        state = triggers.decline_offer(state, "p1", offers[0].id)
    assert state.players["p1"].captured_units == {"p2": {"destroyer": 1}}
    assert unit_ops.count_in_zone(state.systems[WARSUN], "space", "p1", "destroyer") == 0


def test_pax_seethe_returns_a_ground_force_into_a_space_area_with_room(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    """F_firmament Seethe 6 (user 2026-12-07): a returned ground force may go to space when the
    Obsidian's ships there have the capacity for it (C_capacity)."""
    del registry  # the PAX registry drives the clause
    state = _seethe_state(1)
    state.decks.content_set = "pax-1.1"
    state.players["p1"].captured_units = {"p2": {"mech": 1}}
    state.systems[BUILD].space_units["p1"] = {"carrier": 1}  # capacity 4, room for 1 mech
    with bound_registry(pax_registry):
        triggers.fire(state, GameEvent.PHASE, Moment.START, ctx={"phase": "status"})
        offers = [offer for offer in state.pending_offers if offer.player_id == "p1"]
        assert offers
        state = triggers.accept_offer(
            state, "p1", offers[0].id,
            {"ground:mech": [f"p2|mech>{BUILD}|space"]},
        )
    assert state.players["p1"].captured_units == {}
    assert unit_ops.count_in_zone(state.systems[BUILD], "space", "p1", "mech") == 1


def test_pax_seethe_status_takes_a_unit_from_the_board_when_reinforcements_are_empty(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    state = _seethe_state(1)
    state.decks.content_set = "pax-1.1"
    # Use the mech pool: 4 mechs on the board = none left in reinforcements, so a board source
    # is needed (R_capture notes/6).
    state.players["p1"].captured_units = {"p2": {"mech": 1}}
    state.systems[INFLUENCE].planet_units[INFLUENCE_PLANET]["p1"]["mech"] = 1
    state.systems[BUILD].planet_units[BUILD_PLANET]["p1"]["mech"] = 3
    with bound_registry(pax_registry):
        triggers.fire(state, GameEvent.PHASE, Moment.START, ctx={"phase": "status"})
        offers = [offer for offer in state.pending_offers if offer.player_id == "p1"]
        assert offers, "the status offer appears with a board source"
        take = f"p2|mech>{INFLUENCE}|{INFLUENCE_PLANET}"
        board = f"p2|mech|{BUILD}|{BUILD_PLANET}>{INFLUENCE}|{INFLUENCE_PLANET}"
        state = triggers.accept_offer(
            state, "p1", offers[0].id,
            {"ground:mech": [take], "take_ground:mech": [board]},
        )
    assert state.players["p1"].captured_units == {}
    assert unit_ops.count_in_zone(
        state.systems[BUILD], BUILD_PLANET, "p1", "mech"
    ) == 2
    assert unit_ops.count_in_zone(
        state.systems[INFLUENCE], INFLUENCE_PLANET, "p1", "mech"
    ) == 2


# ================================================================ review-fix clause tests


def _blockade_p1(state: GameState) -> None:
    """p1's dock on Build is blockaded by p2 (p1 has no ships in that system)."""
    state.systems[BUILD].space_units = {"p2": {"destroyer": 1}}


def test_on_destroyed_returns_none_when_the_blockade_refuses() -> None:
    """The central point reports no capture, so no effect can pay for a refused one."""
    state = _base(1)
    _blockade_p1(state)
    state.systems[FIELD].space_units = {"p2": {"destroyer": 1}}
    state.active_combat = ActiveCombat(
        kind="space", position=FIELD, attacker="p1", defender="p2",
    )
    # A synthetic PERMIT (e.g. Devour) agrees; the blockade rule still refuses p1.
    with rules_hooks.temporary_hooks():
        rules_hooks.register(
            rules_hooks.POINT_CAPTURE_DESTROYED,
            rules_hooks.HookSource(rules_hooks.SOURCE_FACTION, "sol"),
            rules_hooks.HookKind.PERMIT,
            covers="units:sol_mech",
        )(lambda _state, _pid, _ctx: True)
        result = capture.on_destroyed(
            state, FIELD, "space", "p2", "destroyer", 1
        )
    assert result is None
    assert state.players["p1"].captured_units == {}
    assert not [n for n in state.ability_notes if "captured" in n.get("detail", "")]


def test_pax_seethe_capture_marker_is_not_burned_by_a_refused_capture() -> None:
    state = _seethe_state(1)
    state.decks.content_set = "pax-1.1"
    _blockade_p1(state)  # p2 blockades the Obsidian's dock -> may_capture_from is False
    state.systems[FIELD].space_units = {"p2": {"destroyer": 1}}
    state.active_combat = ActiveCombat(
        kind="space", position=FIELD, attacker="p2", defender="p1",
    )
    pax = StaticDataRegistry(content_set="pax-1.1")
    with bound_registry(pax):
        unit_ops.remove_units(
            state, state.systems[FIELD], "space", "p2", "destroyer", 1, UnitCause.DESTROYED
        )
        assert state.players["p1"].captured_units == {}
        assert not any(
            effect.key == "genericcards:seethe:combat" for effect in state.active_effects
        )
        # The blockade lifted: the first real capture still works this combat.
        state.systems[BUILD].space_units = {}
        state.systems[FIELD].space_units = {"p2": {"destroyer": 1}}
        unit_ops.remove_units(
            state, state.systems[FIELD], "space", "p2", "destroyer", 1, UnitCause.DESTROYED
        )
        assert state.players["p1"].captured_units == {"p2": {"destroyer": 1}}
        assert any(
            effect.key == "genericcards:seethe:combat" for effect in state.active_effects
        )


def test_pax_self_assembly_capture_is_an_explicit_offer() -> None:
    state = _sar_state(1)
    state.decks.content_set = "pax-1.1"
    state.systems[WARSUN].space_units = {"p1": {"cruiser": 2}}
    with bound_registry(StaticDataRegistry(content_set="pax-1.1")):
        unit_ops.remove_units(
            state, state.systems[WARSUN], "space", "p1", "cruiser", 1, UnitCause.DESTROYED
        )
        offers = [offer for offer in triggers.offers_for(state, "p1")]
        assert offers and "Self-Assembly" in offers[0].label
        assert state.players["p1"].captured_units == {}
        assert "sar" not in state.players["p1"].exhausted_technologies
        state = triggers.decline_offer(state, "p1", offers[0].id)
        assert state.players["p1"].captured_units == {}
        assert "sar" not in state.players["p1"].exhausted_technologies
        unit_ops.remove_units(
            state, state.systems[WARSUN], "space", "p1", "cruiser", 1, UnitCause.DESTROYED
        )
        offers = [offer for offer in triggers.offers_for(state, "p1")]
        assert offers
        state = triggers.accept_offer(state, "p1", offers[0].id, {})
    assert state.players["p1"].captured_units == {"p1": {"cruiser": 1}}
    assert "sar" in state.players["p1"].exhausted_technologies


def test_pax_self_assembly_does_not_offer_a_unit_another_effect_captured() -> None:
    state = _sar_state(1)
    state.decks.content_set = "pax-1.1"
    with rules_hooks.temporary_hooks():
        rules_hooks.register(
            rules_hooks.POINT_CAPTURE_DESTROYED,
            rules_hooks.HookSource(rules_hooks.SOURCE_FACTION, "hacan"),
            rules_hooks.HookKind.PERMIT,
            covers="units:hacan_mech",
        )(lambda _state, _pid, _ctx: True)
        with bound_registry(StaticDataRegistry(content_set="pax-1.1")):
            unit_ops.remove_units(
                state, state.systems[WARSUN], "space", "p1", "cruiser", 1,
                UnitCause.DESTROYED,
            )
    assert state.players["p2"].captured_units == {"p1": {"cruiser": 1}}
    assert not [offer for offer in state.pending_offers if offer.player_id == "p1"]
    assert "sar" not in state.players["p1"].exhausted_technologies


def test_pax_self_assembly_reproduce_uses_a_board_source() -> None:
    state = _base(1)
    _techs(state, "p1", "sar")
    state.decks.content_set = "pax-1.1"
    state.players["p1"].captured_units = {"p2": {"mech": 1}}
    state.systems[BUILD].planet_units[BUILD_PLANET] = {"p1": {"mech": 4}}
    state.systems[FIELD].planet_units[FIELD_PLANET] = {
        "p1": {"infantry": 1}, "p2": {"infantry": 1},
    }
    state.active_combat = ActiveCombat(
        kind="ground", position=FIELD, planet=FIELD_PLANET, attacker="p1", defender="p2",
    )
    with bound_registry(StaticDataRegistry(content_set="pax-1.1")):
        # Four mechs on the board = none in reinforcements; a board source is needed.
        assert board_reinforcements.needs_board_source(state, "p1", "mech")
        triggers.fire(
            state, GameEvent.COMBAT_ROUND, Moment.END, subject="p1",
            ctx={"player": "p1", "phase": "combat", "attacker": "p1",
                 "defender": "p2", "position": FIELD, "planet": FIELD_PLANET,
                 "kind": "ground"},
        )
        offers = [offer for offer in triggers.offers_for(state, "p1")]
        assert offers
        state = triggers.accept_offer(
            state, "p1", offers[0].id,
            {"unit": "p2|mech", "source_mech": f"{BUILD}|{BUILD_PLANET}"},
        )
    assert state.players["p1"].captured_units == {}
    assert unit_ops.count_in_zone(state.systems[BUILD], BUILD_PLANET, "p1", "mech") == 3
    assert unit_ops.count_in_zone(state.systems[FIELD], FIELD_PLANET, "p1", "mech") == 1


def test_pax_salvage_needs_a_combat_participant() -> None:
    state = _salvage_state(1, {"destroyer": 1})
    state.players["p3"] = PlayerState(player_id="p3", color="green", faction="hacan")
    state.seating_order = ["p1", "p2", "p3"]
    with bound_registry(StaticDataRegistry(content_set="pax-1.1")):
        assert reaction_cards.window_for(state, StaticDataRegistry(content_set="pax-1.1"),
                                         "p3", "salvage") is None


def test_pax_salvage_pays_nothing_for_a_blockade_refusal() -> None:
    state = _salvage_state(1, {"destroyer": 1})
    state.decks.content_set = "pax-1.1"
    _blockade_p1(state)  # p2 blockades p1's dock: p1 cannot capture p2's ships
    with bound_registry(StaticDataRegistry(content_set="pax-1.1")):
        after = _play_salvage(state, StaticDataRegistry(content_set="pax-1.1"), "destroyer")
    assert after.players["p1"].captured_units == {}
    assert after.players["p1"].trade_goods == 0


def test_pax_seethe_pairs_never_mix_a_kind_with_the_wrong_zone() -> None:
    """A ship goes to space; a ground force goes to a controlled planet OR a space area with
    room for it (F_firmament Seethe 6, user decision 2026-12-07). Each captured type gets its own
    pair field, so a type is never paired with a zone that fits only another type."""
    state = _seethe_state(1)
    state.decks.content_set = "pax-1.1"
    state.players["p1"].captured_units = {"p2": {"destroyer": 1, "mech": 1}}
    state.systems[BUILD].space_units["p1"] = {"carrier": 1}  # capacity 4 in BUILD
    from src.core.hooks import firmament_pax as fp

    pax = StaticDataRegistry(content_set="pax-1.1")
    with bound_registry(pax):
        inputs = fp.seethe_status_inputs(state, pax, "p1", {})
    pairs = {
        str(item["key"]): item for item in inputs if item.get("kind") == "pairs"
    }
    ships = {target["value"] for target in pairs["ships"]["targets"]}
    assert ships == {f"{BUILD}|space", f"{INFLUENCE}|space", f"{WARSUN}|space"}
    assert "ground" not in pairs  # one field per captured type, not one shared ground list
    mech = {target["value"] for target in pairs["ground:mech"]["targets"]}
    assert {f"{BUILD}|{BUILD_PLANET}", f"{INFLUENCE}|{INFLUENCE_PLANET}"} <= mech
    assert f"{BUILD}|space" in mech  # the carrier can carry the returned mech
    assert f"{INFLUENCE}|space" not in mech  # no ship there to carry it
    assert f"{WARSUN}|space" not in mech  # a cruiser alone has no capacity


CASES = {
    "sar": _sar_case,
    "salvage": _salvage_case,
    "seethe": _seethe_case,
}
FACTORIES = {
    "sar": _sar_state,
    "salvage": _salvage_case_factory,
    "seethe": _seethe_state,
}


@pytest.mark.parametrize("key", sorted(CASES))
def test_pax_capture_card(
    key: str, registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    result = run_pax_case(
        CASES[key](),
        state_factory=FACTORIES[key],
        official=registry,
        pax=pax_registry,
    )
    assert result.pax.mode != result.official.mode


def test_zero_hit_assign_window_is_pax_only(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    """T-0204: a zero-hit Assign Hits window exists only where PAX Salvage can use it."""
    from src.core import reaction_cards

    def windows(reg: StaticDataRegistry) -> set[tuple[str, str]]:
        state = _salvage_state(1, {"destroyer": 1})
        state.decks.content_set = "pax-1.1" if reg is pax_registry else "official"
        assert state.active_combat is not None
        state.active_combat.pending_hits = {}
        with bound_registry(reg):
            return {(w.event.value, w.moment.value) for w in reaction_cards.open_windows(state)}

    assert ("combat.hits_assigned", "before") in windows(pax_registry)
    assert ("combat.hits_assigned", "before") not in windows(registry)


# ================================================================== T-0396: F_firmament WI-2 range
# Headings x-neural-parasite .. x-the-reaping (file order, incl. o-planesplitter between them).
# Scenarios adapted from tests/factions/test_firmament.py / tests/test_pax_mechs_breakthroughs.py
# but driven on the PAX registry (an official-set proof alone is not enough for a PAX point).

FM_MECATOL, FM_LODOR, FM_VEFUT, FM_TARMANN, FM_HOME, FM_JORD, FM_WELLON = (
    "000", "101", "102", "103", "104", "105", "106",
)


def _fm_state(reg: StaticDataRegistry) -> GameState:
    """p1 = Firmament (home 104), p2 = Sol (Jord 105), p3 = Hacan (Wellon 106); plots dealt."""
    p1 = PlayerState(player_id="p1", color="purple", faction="firmament", home_position=FM_HOME,
                     controlled_planets=["cronos", "tallin"], strategy_cards=[4])
    p2 = PlayerState(player_id="p2", color="blue", faction="sol", home_position=FM_JORD,
                     controlled_planets=["jord"], strategy_cards=[1])
    p3 = PlayerState(player_id="p3", color="green", faction="hacan", home_position=FM_WELLON,
                     controlled_planets=["wellon"], strategy_cards=[2])
    tiles = {FM_MECATOL: "18", FM_LODOR: "26", FM_VEFUT: "20", FM_TARMANN: "22",
             FM_HOME: "96a", FM_JORD: "01", FM_WELLON: "19"}
    systems = {p: SystemState(position=p, system_id=tile) for p, tile in tiles.items()}
    systems[FM_HOME].planet_owners = {"cronos": "p1", "tallin": "p1"}
    systems[FM_HOME].planet_units = {"cronos": {"p1": {"infantry": 1, "spacedock": 1}},
                                     "tallin": {"p1": {"infantry": 2}}}
    systems[FM_HOME].space_units = {"p1": {"carrier": 1, "fighter": 3}}
    systems[FM_JORD].planet_owners = {"jord": "p2"}
    systems[FM_JORD].planet_units = {"jord": {"p2": {"infantry": 2}}}
    systems[FM_WELLON].planet_owners = {"wellon": "p3"}
    systems[FM_WELLON].planet_units = {"wellon": {"p3": {"infantry": 1}}}
    state = GameState(
        phase=Phase.ACTION, active_player_id="p1", speaker_id="p1",
        seating_order=["p1", "p2", "p3"], players={"p1": p1, "p2": p2, "p3": p3},
        systems=systems, round_number=2, rng_seed=7,
    )
    for player in state.players.values():
        player.cc_reinf = 8
    plots.deal_hand(state, reg, "p1")
    return state


def _fm_offers(state: GameState, pid: str, label: str) -> list[PendingOffer]:
    return [o for o in triggers.offers_for(state, pid) if label in o.label]


def _fm_accept(
    state: GameState, pid: str, label: str, params: dict[str, object] | None = None
) -> GameState:
    offers = _fm_offers(state, pid, label)
    assert offers, label
    return triggers.accept_offer(state, pid, offers[0].id, params or {})


def _fm_place(state: GameState, plot: str, token: str, owner: str = "p1") -> GameState:
    work = state.clone()
    plots.place(work, owner, plot, token)
    return work


def _fm_flip(state: GameState, reg: StaticDataRegistry) -> GameState:
    work = state.clone()
    fn = rules_hooks.effect_for(f"abilities:{fm.PUPPETS}")
    assert fn is not None
    fn(work, reg, "p1", {})
    return work


def _fm_obsidian(reg: StaticDataRegistry, *placed: tuple[str, str]) -> GameState:
    state = _fm_state(reg)
    for plot, token in placed or ((fm.EXTRACT, "p3"),):
        state = _fm_place(state, plot, token)
    flipped = _fm_flip(state, reg)
    flipped.pending_offers = []
    flipped.pending_window = None
    return flipped


@pax_ruling("F_firmament/x-neural-parasite/1", "F_firmament/x-planesplitter/5")
def test_pax_obsidian_technologies_cannot_be_researched_but_can_be_gained(
    pax_registry: StaticDataRegistry,
) -> None:
    """x-neural-parasite 1 / x-planesplitter 5: cannot be researched; a "gain" effect can give
    it."""
    with bound_registry(pax_registry):
        state = _fm_obsidian(pax_registry)
        state.players["p1"].technologies = []
        with pytest.raises(ValueError, match="cannot be researched"):
            technology.research(state, pax_registry, "p1", fm.SPLITTER_O)
        with pytest.raises(ValueError, match="cannot be researched"):
            technology.research(state, pax_registry, "p1", fm.PARASITE_O)
        researchable = {t.id for t in technology.researchable_techs(state, pax_registry, "p1")}
        assert fm.PARASITE_O not in researchable and fm.SPLITTER_O not in researchable
        gained = technology.gain_technology(state, pax_registry, "p1", fm.PARASITE_O)
        assert fm.PARASITE_O in gained.players["p1"].technologies
        gained2 = technology.gain_technology(state, pax_registry, "p1", fm.SPLITTER_O)
        assert fm.SPLITTER_O in gained2.players["p1"].technologies


@pax_ruling("F_firmament/o-planesplitter/1")
def test_pax_planesplitter_firmament_puts_the_fracture_in_play_once(
    pax_registry: StaticDataRegistry,
) -> None:
    """o-planesplitter 1: gain puts The Fracture in play; already in play -> no further effect."""
    with bound_registry(pax_registry):
        state = _fm_state(pax_registry)
        technology.grant_technology(state, "p1", fm.SPLITTER_F)
        assert state.fracture.in_play and state.fracture.entered_by == "p1"
        again = _fm_state(pax_registry)
        again.fracture.in_play = True
        log = list(again.fracture.log)
        technology.grant_technology(again, "p1", fm.SPLITTER_F)
        assert again.fracture.log == log
        assert again.fracture.entered_by is None


@pax_ruling("F_firmament/o-planesplitter/2", "F_firmament/x-the-reaping/1")
def test_pax_flip_to_obsidian_flips_planesplitter_and_transfers_sowing_tg(
    pax_registry: StaticDataRegistry,
) -> None:
    """o-planesplitter 2 (card flips to Obsidian version) + x-the-reaping 1 (TG on The Sowing
    transfer to The Reaping when the card flips)."""
    with bound_registry(pax_registry):
        state = _fm_place(_fm_state(pax_registry), fm.ASSAIL, "p2")
        player = state.players["p1"]
        player.technologies = [fm.SPLITTER_F, fm.PARASITE_F]
        player.breakthrough_unlocked = True
        player.breakthrough_tg = 2
        done = _fm_flip(state, pax_registry)
        obs = done.players["p1"]
        assert obs.faction == "obsidian"
        assert obs.technologies == [fm.SPLITTER_O, fm.PARASITE_O]
        assert obs.breakthrough_tg == 2 and obs.breakthrough_unlocked
        reaping = pax_registry.breakthrough_for_faction(obs.faction)
        assert reaping is not None and reaping.id == fm.REAPING


@pax_ruling(
    "F_firmament/x-planesplitter/1", "F_firmament/x-planesplitter/2",
    "F_firmament/x-planesplitter/3", "F_firmament/x-planesplitter/4",
    "F_firmament/x-planesplitter/6",
)
def test_pax_planesplitter_obsidian_ingress_rules(pax_registry: StaticDataRegistry) -> None:
    """x-planesplitter 1-4,6: moves at the start of the primary (before secondaries/Coup),
    never into a token system or The Fracture; ground forces/structures alone qualify a system."""
    with bound_registry(pax_registry):
        state = _fm_obsidian(pax_registry)
        state.players["p1"].technologies = [fm.SPLITTER_O]
        state.systems[FM_JORD].ingress_token = True
        state.systems[FM_VEFUT].ingress_token = True
        state.systems[FM_LODOR].space_units["p1"] = {"destroyer": 1}
        state.systems["frac1"] = SystemState(position="frac1", system_id="fracture1")
        # The Obsidian has units IN the Fracture system itself: without the Fracture filter
        # this position would be a plain candidate (own system), with it, it is excluded.
        state.systems["frac1"].space_units["p1"] = {"destroyer": 1}
        assert fracture.is_fracture_position("frac1")
        # Point 6: a system with only the Obsidian's planet/structures (no ships) qualifies.
        state.systems[FM_TARMANN].planet_owners = {"tarmann": "p1"}
        state.systems[FM_TARMANN].planet_units = {"tarmann": {"p1": {"spacedock": 1}}}
        targets = fm.ingress_targets(state, "p1")
        assert "frac1" not in targets  # 3: never into The Fracture
        assert FM_VEFUT not in targets  # 2: already holds a token
        assert FM_MECATOL in targets  # adjacent to Lodor's destroyer
        assert FM_TARMANN in targets  # 6: structure-only system qualifies
        grid = grid_from_state(state, pax_registry)
        started = strategic_action.play_strategy_card(state, pax_registry, "p1", 4, grid=grid)
        offer = _fm_offers(started, "p1", "Planesplitter")
        assert offer  # 1,4: offered at declaration, before secondaries / Coup d'Etat resolve
        done = _fm_accept(started, "p1", "Planesplitter", {"from": FM_JORD, "to": FM_MECATOL})
        assert not done.systems[FM_JORD].ingress_token and done.systems[FM_MECATOL].ingress_token
        with pytest.raises(ValueError):
            fracture.move_ingress(done.clone(), FM_MECATOL, FM_VEFUT)
        with pytest.raises(ValueError, match="Fracture"):
            fracture.move_ingress(done.clone(), FM_MECATOL, "frac1")


@pax_ruling("F_firmament/o-heavens-eye/1", "F_firmament/o-heavens-eye/2")
def test_pax_heavens_eye_moves_repairs_and_can_sustain_again(
    pax_registry: StaticDataRegistry,
) -> None:
    """o-heavens-eye 1 (official rulings unchanged: +1 move / repair vs a token holder) and
    2 (the repair removes damage, so SUSTAIN DAMAGE is usable again in a later round)."""
    with bound_registry(pax_registry):
        state = _fm_place(_fm_state(pax_registry), fm.ASSAIL, "p2")
        state.systems[FM_HOME].space_units["p1"]["flagship"] = 1
        state.active_system = FM_TARMANN
        ctx = {"base_type": "flagship"}
        assert rules_hooks.modify(rules_hooks.POINT_MOVEMENT_MOVE_VALUE, state, "p1", 1, ctx) == 1
        state.systems[FM_TARMANN].space_units["p2"] = {"destroyer": 1}
        assert rules_hooks.modify(rules_hooks.POINT_MOVEMENT_MOVE_VALUE, state, "p1", 1, ctx) == 2
        state.systems[FM_TARMANN].space_units["p1"] = {"flagship": 1}
        state.systems[FM_TARMANN].damaged_units = {"space": {"p1": {"flagship": 1}}}
        flagship = pax_registry.units.get(fm.FLAGSHIP_F)
        assert flagship is not None and flagship.sustain_damage
        triggers.fire(state, GameEvent.COMBAT_ROUND, Moment.END,
                      ctx={"phase": "combat", "position": FM_TARMANN})
        # 2: damage removed by the repair, so the (undamaged) flagship may sustain again later.
        damaged = state.systems[FM_TARMANN].damaged_units.get("space", {}).get("p1", {})
        assert not damaged.get("flagship")


@pax_ruling("F_firmament/x-heavens-hollow/1")
def test_pax_heavens_hollow_is_the_plain_official_flagship(
    pax_registry: StaticDataRegistry, registry: StaticDataRegistry
) -> None:
    """x-heavens-hollow 1: all official rulings apply unchanged - the PAX unit is the official
    flagship (no special ability text, same stats, SUSTAIN DAMAGE, resolves for the Obsidian)."""
    with bound_registry(pax_registry):
        pax_unit = pax_registry.units.get(fm.FLAGSHIP_O)
        official_unit = registry.units.get(fm.FLAGSHIP_O)
        assert pax_unit is not None and official_unit is not None
        assert pax_unit.__dict__ == official_unit.__dict__
        assert not pax_unit.ability and pax_unit.sustain_damage and pax_unit.is_ship
        resolved = resolve_unit_variant(pax_registry, "obsidian", [], "flagship")
        assert resolved is not None and resolved.id == fm.FLAGSHIP_O


@pax_ruling(
    "F_firmament/o-myru-vos/1", "F_firmament/o-myru-vos/2", "F_firmament/o-myru-vos/3",
)
def test_pax_myru_vos_protects_only_the_moving_ship_types(
    pax_registry: StaticDataRegistry,
) -> None:
    """o-myru-vos 1 (space cannon cannot hit moving ships; non-transporting ships pass foreign
    ships), 2 (only ships that moved - a ship already in the active system can still be shot),
    3 (protection is per ship TYPE: identical ships are interchangeable)."""
    with bound_registry(pax_registry):
        state = _fm_state(pax_registry)
        state.active_player_id = "p2"
        state.active_system = FM_TARMANN
        # Two cruisers of the mover in the active system; only one of them will move.
        state.systems[FM_TARMANN].space_units = {"p2": {"destroyer": 1, "cruiser": 2}}
        triggers.fire(state, GameEvent.SYSTEM_ACTIVATED, Moment.AFTER, subject="p2",
                      ctx={"player": "p2", "position": FM_TARMANN})
        done = _fm_accept(state, "p1", "Myru Vos")
        assert leaders.state_of(done, pax_registry, "p1", fm.AGENT_F) == leaders.EXHAUSTED
        triggers.fire(done, GameEvent.SHIPS_MOVED, Moment.AFTER, subject="p2",
                      ctx={"player": "p2", "position": FM_TARMANN, "from": FM_VEFUT,
                           "ships": {"cruiser": 1}, "kind": "tactical"})
        immune = {"base_type": "cruiser", "shooter": "p3"}
        # 3: one cruiser moved -> the cruiser TYPE is immune (ships of a type are interchangeable).
        point = rules_hooks.POINT_SPACE_CANNON_OFFENSE_IMMUNE
        assert rules_hooks.permits(point, done, "p2", immune)
        # 2: the destroyer (already in the system, did not move) is still shootable.
        assert not rules_hooks.permits(rules_hooks.POINT_SPACE_CANNON_OFFENSE_IMMUNE, done, "p2",
                                       {**immune, "base_type": "destroyer"})
        assert space_cannon.offense_targets(done, "p3") == ["p2"]
        assert space_cannon.offense_ships(done, "p2") == {"destroyer": 1}
        assert set(space_cannon.combat_view(done, "p2", pax_registry)) == {"destroyer"}
        # 1 (second clause): pass foreign ships only when not transporting units.
        ctx = {"position": FM_VEFUT, "from": FM_LODOR, "base_type": "cruiser"}
        assert rules_hooks.permits(rules_hooks.POINT_MOVEMENT_PASS_FOREIGN_SHIPS, done, "p2",
                                   {**ctx, "transporting": False})
        assert not rules_hooks.permits(rules_hooks.POINT_MOVEMENT_PASS_FOREIGN_SHIPS, done, "p2",
                                       {**ctx, "transporting": True})
        # Per-type, never whole-fleet: a call without a type protects nothing.
        assert not rules_hooks.permits(point, done, "p2", {})


@pax_ruling("F_firmament/x-vos-hollow/1")
def test_pax_vos_hollow_is_the_official_agent(pax_registry: StaticDataRegistry) -> None:
    """x-vos-hollow 1: all official rulings apply unchanged - exhausting Vos Hollow makes the
    destroyed ship's opponent destroy 1 of their ships of the same type in the active system."""
    with bound_registry(pax_registry):
        state = _fm_obsidian(pax_registry)
        state.systems[FM_TARMANN].space_units = {"p2": {"destroyer": 2}, "p3": {"destroyer": 1}}
        state.active_system = FM_TARMANN
        state.active_combat = ActiveCombat(kind="space", position=FM_TARMANN, attacker="p2",
                                           defender="p3")
        triggers.fire(state, GameEvent.UNIT_DESTROYED, Moment.AFTER, subject="p3",
                      ctx={"player": "p3", "base_type": "destroyer", "zone": "space",
                           "position": FM_TARMANN, "count": 1})
        done = _fm_accept(state, "p1", "Vos Hollow")
        assert done.systems[FM_TARMANN].space_units["p2"]["destroyer"] == 1
        assert leaders.state_of(done, pax_registry, "p1", fm.AGENT_O) == leaders.EXHAUSTED


@pax_ruling(
    "F_firmament/o-captain-aroz/1", "F_firmament/o-captain-aroz/2",
    "F_firmament/o-captain-aroz/3",
)
def test_pax_captain_aroz_counts_planets_with_ships_for_secrets_only(
    pax_registry: StaticDataRegistry,
) -> None:
    """o-captain-aroz 1 (helps only secrets requiring planet control: Mechanize/Occupy gain
    nothing), 2 (Stake Your Claim with ships in a single-planet system), 3 (only the Firmament,
    only for secrets; the real controller keeps it for every objective)."""
    with bound_registry(pax_registry):
        state = _fm_place(_fm_state(pax_registry), fm.ASSAIL, "p2")
        unlock = leaders.unlock_predicate(pax_registry, fm.COMMANDER_F)
        assert unlock is not None and unlock(state, pax_registry, "p1")
        state.systems[FM_JORD].space_units["p1"] = {"cruiser": 1}
        grid = grid_from_state(state, pax_registry)
        baseline = {key: objective_progress.progress(state, pax_registry, grid, "p1", key)
                    for key in ("syc", "mtm", "otf")}
        state.players["p1"].leader_states = {fm.COMMANDER_F: leaders.UNLOCKED}
        secret = objective_progress.View(state, pax_registry, grid, "p1", secret=True)
        public = objective_progress.View(state, pax_registry, grid, "p1")
        assert "jord" in secret.owned and "jord" not in public.owned  # 3: secrets only
        assert "jord" not in secret.controlled  # never spendable control
        other = objective_progress.View(state, pax_registry, grid, "p2", secret=True)
        assert "jord" in other.owned  # 3: the real controller still counts it
        other_public = objective_progress.View(state, pax_registry, grid, "p2")
        assert "jord" in other_public.owned
        # 2: Stake Your Claim (syc) can be scored this way (0 without Aroz, 1 with it).
        assert baseline["syc"] == 0
        assert objective_progress.progress(state, pax_registry, grid, "p1", "syc") == 1
        # 1: secrets that do not require controlling planets gain nothing from Aroz.
        mtm = objective_progress.progress(state, pax_registry, grid, "p1", "mtm")
        otf = objective_progress.progress(state, pax_registry, grid, "p1", "otf")
        assert mtm == baseline["mtm"] and otf == baseline["otf"]


@pax_ruling("F_firmament/x-aroz-hollow/1")
def test_pax_aroz_hollow_is_the_official_commander(pax_registry: StaticDataRegistry) -> None:
    """x-aroz-hollow 1: all official rulings apply unchanged - +1 to combat rolls in The
    Fracture (and not elsewhere), unlock condition "units in The Fracture"."""
    with bound_registry(pax_registry):
        state = _fm_obsidian(pax_registry)
        unlock = leaders.unlock_predicate(pax_registry, fm.COMMANDER_O)
        assert unlock is not None and not unlock(state, pax_registry, "p1")
        state.systems["frac1"] = SystemState(position="frac1", system_id="fracture1",
                                             space_units={"p1": {"cruiser": 1}})
        assert unlock(state, pax_registry, "p1")
        state.players["p1"].leader_states[fm.COMMANDER_O] = leaders.UNLOCKED
        mod = rules_hooks.POINT_COMBAT_ROLL_MODIFIER
        assert rules_hooks.modify(mod, state, "p1", 0, {"position": "frac1"}) == 1
        assert rules_hooks.modify(mod, state, "p1", 0, {"position": FM_TARMANN}) == 0


@pax_ruling(
    "F_firmament/o-sharsiss-the-blade-beckons/1", "F_firmament/o-sharsiss-the-blade-beckons/2",
)
def test_pax_sharsiss_beckons_places_plots_without_own_or_duplicate_tokens(
    pax_registry: StaticDataRegistry,
) -> None:
    """o-sharsiss 1 (official effect unchanged) + 2 (never its own token; one plot never holds
    two tokens of the same player)."""
    with bound_registry(pax_registry):
        state = _fm_place(_fm_state(pax_registry), fm.ASSAIL, "p2")
        fn = rules_hooks.effect_for(f"leaders:{fm.HERO_F}")
        assert fn is not None
        work = state.clone()
        fn(work, pax_registry, "p1", {
            "plot": fm.SIPHON, "player": "p3", "extra_plot": "1", "extra_player": "p3"})
        assert [(c.identifier, c.tokens) for c in work.players["p1"].plots] == [
            (1, ["p2", "p3"]), (2, ["p3"])]
        with pytest.raises(ValueError, match="two of the same"):
            bad = state.clone()
            fn(bad, pax_registry, "p1", {
                "plot": fm.SIPHON, "player": "p3", "extra_plot": "new", "extra_player": "p3"})
        with pytest.raises(ValueError, match="another player"):
            bad2 = state.clone()
            fn(bad2, pax_registry, "p1", {"plot": fm.SIPHON, "player": "p1"})
        assert leaders.usage_cost(pax_registry, fm.HERO_F) == "purge"


@pax_ruling("F_firmament/x-sharsiss-hollow-the-blade-revealed/1")
def test_pax_sharsiss_hollow_is_the_official_hero(pax_registry: StaticDataRegistry) -> None:
    """x-sharsiss-hollow 1: all official rulings apply unchanged - Eternity's End readies all
    of the Obsidian's (controlled) planets and purges the card."""
    with bound_registry(pax_registry):
        state = _fm_obsidian(pax_registry)
        state.players["p1"].exhausted_planets = ["cronoshollow", "tallinhollow"]
        fn = rules_hooks.effect_for(f"leaders:{fm.HERO_O}")
        assert fn is not None
        work = state.clone()
        fn(work, pax_registry, "p1", {})
        assert work.players["p1"].exhausted_planets == []
        assert leaders.usage_cost(pax_registry, fm.HERO_O) == "purge"


def _fm_commit(state: GameState, reg: StaticDataRegistry, attacker: str,
               units: dict[str, int]) -> GameState:
    work = state.clone()
    work.active_player_id = attacker
    work.active_system = FM_JORD
    work.tactical_step = TacticalStep.INVASION
    work.systems[FM_JORD].space_units.setdefault(attacker, {}).update(units)
    work.invasion = InvasionState(position=FM_JORD, attacker=attacker, phase=InvasionPhase.COMMIT)
    return invasion.commit_ground_forces(work, reg, {"jord": dict(units)})


@pax_ruling("F_firmament/o-viper-ex23/1")
def test_pax_viper_ex23_usable_by_the_active_player(pax_registry: StaticDataRegistry) -> None:
    """o-viper-ex23 1: the Firmament may use the ability while it is the active player, to
    commit the mech and start coexisting (no offer without the mech on the planet)."""
    with bound_registry(pax_registry):
        state = _fm_state(pax_registry)
        committed = _fm_commit(state, pax_registry, "p1", {"mech": 1})
        done = _fm_accept(committed, "p1", "Viper EX-23", {"choice": "coexist"})
        assert done.invasion is not None and "jord" in done.invasion.coexist_planets
        plain = _fm_commit(state, pax_registry, "p1", {"infantry": 1})
        plain.systems[FM_JORD].space_units["p1"] = {}
        assert not _fm_offers(plain, "p1", "Viper EX-23")


@pax_ruling("F_firmament/o-viper-ex23/1")
def test_pax_viper_decline_is_asked_once_per_planet_per_invasion(
    pax_registry: StaticDataRegistry,
) -> None:
    """User decision 2026-12-16 (RULES.md 40.1 I7b): the PAX mech's declined coexist choice is
    remembered for the planet for the rest of the invasion; the next invasion asks again."""
    with bound_registry(pax_registry):
        state = _fm_state(pax_registry)
        committed = _fm_commit(state, pax_registry, "p1", {"mech": 1})
        declined = _fm_accept(committed, "p1", "Viper EX-23", {"choice": "fight"})
        assert declined.invasion is not None
        assert ("jord", "p1") in declined.invasion.coexist_declined
        work = declined.clone()
        work.systems[FM_JORD].space_units.setdefault("p1", {})["infantry"] = 1
        second = invasion.commit_ground_forces(
            work, pax_registry, {"jord": {"infantry": 1}}
        )
        assert not _fm_offers(second, "p1", "Viper EX-23")
        advanced = invasion.advance(
            second, grid_from_state(second, pax_registry), pax_registry
        )
        assert advanced.invasion is not None
        assert advanced.invasion.phase is InvasionPhase.GROUND_COMBAT
        assert "jord" in invasion.combat_planets(advanced, pax_registry)
        fresh = declined.clone()
        fresh.invasion = InvasionState(
            position=FM_JORD, attacker="p1", phase=InvasionPhase.COMMIT
        )
        fresh.systems[FM_JORD].space_units.setdefault("p1", {})["infantry"] = 1
        next_invasion = invasion.commit_ground_forces(
            fresh, pax_registry, {"jord": {"infantry": 1}}
        )
        assert _fm_offers(next_invasion, "p1", "Viper EX-23")


@pax_ruling("F_firmament/o-viper-ex23/3", "F_firmament/o-viper-ex23/4")
def test_pax_viper_deploy_targets_exclude_homes_and_secret_scorers(
    pax_registry: StaticDataRegistry,
) -> None:
    """o-viper-ex23 3 (a planet in ANY player's home system counts as home - an eliminated
    player's home included - so only non-home planets are legal) and 4 first clause (the
    controller must have no scored secret at placement)."""
    with bound_registry(pax_registry):
        state = _fm_state(pax_registry)
        # Tar'mann (non-home) owned by p2, who has scored a secret -> excluded (point 4).
        state.systems[FM_TARMANN].planet_owners = {"tarmann": "p2"}
        state.players["p2"].scored_secrets = ["destroy_heretics"]
        # Lodor (non-home) owned by p2 without... p2 has a secret, so use p3-owned-free lodor
        # owned by p2 too excluded; give lodor to p3 (no scored secret) -> the one legal target.
        state.systems[FM_LODOR].planet_owners = {"lodor": "p3"}
        # An eliminated player's home system (103 is p2's planet above; make 102 the eliminated
        # home): Vefut owned by p3 must be excluded even though that player is gone.
        state.systems[FM_VEFUT].planet_owners = {"vefutii": "p3"}
        state.eliminated_players = [EliminatedPlayer(
            player_id="p9", faction="sol", home_position=FM_VEFUT)]
        targets = fm.viper_deploy_targets(state, "p1")
        assert targets == [(FM_LODOR, "lodor")]
        assert (FM_TARMANN, "tarmann") not in targets  # controller scored a secret
        assert (FM_VEFUT, "vefutii") not in targets  # eliminated player's home still counts
        assert (FM_JORD, "jord") not in targets  # p2's home (any player)
        assert (FM_WELLON, "wellon") not in targets  # p3's home (any player)
        assert (FM_HOME, "cronos") not in targets  # own home


@pax_ruling("F_firmament/o-viper-ex23/2", "F_firmament/o-viper-ex23/4")
def test_pax_viper_deploys_at_end_of_status_once_from_reinforcements_and_stays(
    pax_registry: StaticDataRegistry,
) -> None:
    """o-viper-ex23 2 (DEPLOY at the end of the status phase, from reinforcements, once, and it
    coexists at once) and 4 second clause (a later secret score does not remove the mech)."""
    with bound_registry(pax_registry):
        from src.core import turn_flow

        state = _fm_state(pax_registry)
        state.decks.content_set = "pax-1.1"
        state.systems[FM_TARMANN].planet_owners = {"tarmann": "p2"}
        state.systems[FM_TARMANN].planet_units = {"tarmann": {"p2": {"infantry": 1}}}
        state.players["p2"].controlled_planets.append("tarmann")
        state.phase = Phase.STATUS
        assert unit_ops.count_in_zone(state.systems[FM_TARMANN], "tarmann", "p1", "mech") == 0
        mech_reinf = production.reinforcements_left(state, "p1", "mech")
        after = turn_flow.next_round(state)
        if _fm_offers(after, "p1", "Viper EX-23"):
            after = _fm_accept(after, "p1", "Viper EX-23", {"planet": f"{FM_TARMANN}|tarmann"})
        assert unit_ops.count_in_zone(after.systems[FM_TARMANN], "tarmann", "p1", "mech") == 1
        assert after.systems[FM_TARMANN].planet_owners["tarmann"] == "p2"  # controller keeps it
        assert "p1" in after.systems[FM_TARMANN].coexisting["tarmann"]  # coexists at once
        assert any(n.get("component") == f"units:{fm.MECH_F}" for n in after.ability_notes)
        # Once, from reinforcements: exactly one mech appeared and no board mech was consumed.
        total_mechs = sum(
            by.get("p1", {}).get("mech", 0)
            for system in after.systems.values()
            for by in system.planet_units.values()
        )
        assert total_mechs == 1
        assert mech_reinf == 4  # a full mech reinforcement pool before the DEPLOY
        assert production.reinforcements_left(after, "p1", "mech") == mech_reinf - 1
        # 4, second clause: scoring a secret later (a real score_secret call, not a direct
        # assignment) does not remove the deployed mech. p2 scores Threaten Enemies (te):
        # 3 non-fighter ships in Mecatol (000), a system adjacent to rival home systems.
        after.players["p2"].private.secret_objectives = ["te"]
        after.systems[FM_MECATOL].space_units["p2"] = {"cruiser": 3}
        after = objectives.score_secret(
            after, pax_registry, grid_from_state(after, pax_registry), "p2", "te"
        )
        assert "te" in after.players["p2"].scored_secrets
        assert unit_ops.count_in_zone(after.systems[FM_TARMANN], "tarmann", "p1", "mech") == 1


@pax_ruling("F_firmament/x-viper-hollow/1", "F_firmament/x-viper-hollow/2")
def test_pax_viper_hollow_takes_control_readied_when_flipped(
    pax_registry: StaticDataRegistry, registry: StaticDataRegistry
) -> None:
    """x-viper-hollow 1 (official rulings unchanged: gain control of the coexisting mech's
    planet on the flip) and 2 ("and ready it" adds no second step - the planet ends readied,
    the former controller coexists)."""
    with bound_registry(pax_registry):
        for reg in (pax_registry, registry):
            with bound_registry(reg):
                state = _fm_place(_fm_state(reg), fm.ASSAIL, "p2")
                state.systems[FM_LODOR].planet_owners = {"lodor": "p2"}
                state.systems[FM_LODOR].planet_units = {
                    "lodor": {"p2": {"infantry": 1}, "p1": {"mech": 1}}}
                state.systems[FM_LODOR].coexisting = {"lodor": ["p1"]}
                state.players["p2"].controlled_planets.append("lodor")
                state.players["p2"].exhausted_planets = ["lodor"]
                done = _fm_flip(state, reg)
                assert done.systems[FM_LODOR].planet_owners["lodor"] == "p1"
                assert "lodor" not in done.players["p1"].exhausted_planets  # readied (2)
                assert "p2" in done.systems[FM_LODOR].coexisting["lodor"]
                assert "p1" not in done.systems[FM_LODOR].coexisting["lodor"]


def _fm_sowing_state(reg: StaticDataRegistry) -> GameState:
    state = _fm_state(reg)
    state.players["p1"].breakthrough_unlocked = True
    state.players["p1"].trade_goods = 5
    state.pending_offers = []
    state.pending_window = None
    return state


@pax_ruling("F_firmament/o-the-sowing/1")
def test_pax_sowing_supply_tg_is_mandatory_own_placement_optional(
    pax_registry: StaticDataRegistry,
) -> None:
    """o-the-sowing 1: the trade good(s) from the supply are placed at the END of the status
    phase and that clause is mandatory (it lands even when the optional placement is declined)."""
    with bound_registry(pax_registry):
        state = _fm_sowing_state(pax_registry)
        state.players["p1"].scored_secrets = ["a", "b", "c"]
        state.players["p2"].scored_secrets = ["a", "b"]
        triggers.fire(state, GameEvent.PHASE, Moment.END, ctx={"phase": "status"})
        offers = _fm_offers(state, "p1", "The Sowing")
        assert offers and not offers[0].mandatory  # placing your own TG stays optional
        # The mandatory supply clause already resolved during the end-of-status fire.
        assert state.players["p1"].breakthrough_tg == 2  # 2 shared secrets
        assert state.players["p1"].trade_goods == 5  # nothing of your own taken yet
        state = triggers.decline_offer(state, "p1", offers[0].id)
        assert state.players["p1"].breakthrough_tg == 2
        assert state.players["p1"].trade_goods == 5


@pax_ruling("F_firmament/o-the-sowing/2")
def test_pax_sowing_counts_a_shared_secret_once(pax_registry: StaticDataRegistry) -> None:
    """o-the-sowing 2: a secret objective counts once, even when two other players have scored
    the same card."""
    with bound_registry(pax_registry):
        state = _fm_sowing_state(pax_registry)
        state.players["p1"].scored_secrets = ["a"]
        state.players["p2"].scored_secrets = ["a"]
        state.players["p3"].scored_secrets = ["a"]
        triggers.fire(state, GameEvent.PHASE, Moment.END, ctx={"phase": "status"})
        assert state.players["p1"].breakthrough_tg == 1  # once, not twice


@pax_ruling("F_firmament/o-the-sowing/3")
def test_pax_sowing_counts_a_secret_scored_through_plots_within_plots(
    pax_registry: StaticDataRegistry,
) -> None:
    """o-the-sowing 3: a foreign secret scored through Plots Within Plots counts, because the
    Firmament has scored it."""
    with bound_registry(pax_registry):
        state = _fm_sowing_state(pax_registry)
        state.players["p1"].scored_secrets = ["c"]
        state.players["p2"].scored_secrets = ["a", "c"]
        state.objectives.plot_scored = {"a": ["p1"]}  # exactly what a Plots score records
        triggers.fire(state, GameEvent.PHASE, Moment.END, ctx={"phase": "status"})
        assert state.players["p1"].breakthrough_tg == 2  # plot-scored "a" + own shared "c"


@pax_ruling("F_firmament/x-the-reaping/2")
def test_pax_reaping_harvest_is_two_separate_gains(
    pax_registry: StaticDataRegistry, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """x-the-reaping 2: the trade goods from The Reaping are gained as two separate gains, so
    a Mentak player may use Pillage for each (counted at the central TG point)."""
    with bound_registry(pax_registry):
        state = _fm_obsidian(pax_registry, (fm.ASSAIL, "p2"))
        state.players["p1"].breakthrough_unlocked = True
        state.players["p1"].breakthrough_tg = 3
        gains: list[int] = []
        real = economy.gain_trade_goods

        def counting(state_: GameState, pid: str, amount: int, *a: object, **k: object) -> object:
            gains.append(amount)
            return real(state_, pid, amount, *a, **k)  # type: ignore[arg-type]

        monkeypatch.setattr(economy, "gain_trade_goods", counting)
        tg = state.players["p1"].trade_goods
        triggers.fire(state, GameEvent.PHASE, Moment.START, ctx={"phase": "status"})
        assert gains == [3, 3]  # two separate gains of the amount on the card
        assert state.players["p1"].trade_goods == tg + 6
        assert state.players["p1"].breakthrough_tg == 0



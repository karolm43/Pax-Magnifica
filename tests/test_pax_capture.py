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
    reaction_cards,
    rules_hooks,
    timing,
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
    PlotCard,
    SystemState,
    WindowType,
)
from src.core.registry import StaticDataRegistry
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
        state.decks.content_set = "pax-1.0" if active else "official"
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
        state.decks.content_set = "pax-1.0" if active else "official"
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
        state.decks.content_set = "pax-1.0" if active else "official"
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
    state.decks.content_set = "pax-1.0"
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
        state.decks.content_set = "pax-1.0" if active else "official"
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
    state.decks.content_set = "pax-1.0"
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
    state.decks.content_set = "pax-1.0"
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
    state.decks.content_set = "pax-1.0"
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
        state.decks.content_set = "pax-1.0" if active else "official"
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
    state.decks.content_set = "pax-1.0"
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
    state.decks.content_set = "pax-1.0"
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
    state.decks.content_set = "pax-1.0"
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
    state.decks.content_set = "pax-1.0"
    _blockade_p1(state)  # p2 blockades the Obsidian's dock -> may_capture_from is False
    state.systems[FIELD].space_units = {"p2": {"destroyer": 1}}
    state.active_combat = ActiveCombat(
        kind="space", position=FIELD, attacker="p2", defender="p1",
    )
    pax = StaticDataRegistry(content_set="pax-1.0")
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
    state.decks.content_set = "pax-1.0"
    state.systems[WARSUN].space_units = {"p1": {"cruiser": 2}}
    with bound_registry(StaticDataRegistry(content_set="pax-1.0")):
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
    state.decks.content_set = "pax-1.0"
    with rules_hooks.temporary_hooks():
        rules_hooks.register(
            rules_hooks.POINT_CAPTURE_DESTROYED,
            rules_hooks.HookSource(rules_hooks.SOURCE_FACTION, "hacan"),
            rules_hooks.HookKind.PERMIT,
            covers="units:hacan_mech",
        )(lambda _state, _pid, _ctx: True)
        with bound_registry(StaticDataRegistry(content_set="pax-1.0")):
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
    state.decks.content_set = "pax-1.0"
    state.players["p1"].captured_units = {"p2": {"mech": 1}}
    state.systems[BUILD].planet_units[BUILD_PLANET] = {"p1": {"mech": 4}}
    state.systems[FIELD].planet_units[FIELD_PLANET] = {
        "p1": {"infantry": 1}, "p2": {"infantry": 1},
    }
    state.active_combat = ActiveCombat(
        kind="ground", position=FIELD, planet=FIELD_PLANET, attacker="p1", defender="p2",
    )
    with bound_registry(StaticDataRegistry(content_set="pax-1.0")):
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
    with bound_registry(StaticDataRegistry(content_set="pax-1.0")):
        assert reaction_cards.window_for(state, StaticDataRegistry(content_set="pax-1.0"),
                                         "p3", "salvage") is None


def test_pax_salvage_pays_nothing_for_a_blockade_refusal() -> None:
    state = _salvage_state(1, {"destroyer": 1})
    state.decks.content_set = "pax-1.0"
    _blockade_p1(state)  # p2 blockades p1's dock: p1 cannot capture p2's ships
    with bound_registry(StaticDataRegistry(content_set="pax-1.0")):
        after = _play_salvage(state, StaticDataRegistry(content_set="pax-1.0"), "destroyer")
    assert after.players["p1"].captured_units == {}
    assert after.players["p1"].trade_goods == 0


def test_pax_seethe_pairs_never_mix_a_kind_with_the_wrong_zone() -> None:
    """A ship goes to space; a ground force goes to a controlled planet OR a space area with
    room for it (F_firmament Seethe 6, user decision 2026-12-07). Each captured type gets its own
    pair field, so a type is never paired with a zone that fits only another type."""
    state = _seethe_state(1)
    state.decks.content_set = "pax-1.0"
    state.players["p1"].captured_units = {"p2": {"destroyer": 1, "mech": 1}}
    state.systems[BUILD].space_units["p1"] = {"carrier": 1}  # capacity 4 in BUILD
    from src.core.hooks import firmament_pax as fp

    pax = StaticDataRegistry(content_set="pax-1.0")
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
        state.decks.content_set = "pax-1.0" if reg is pax_registry else "official"
        assert state.active_combat is not None
        state.active_combat.pending_hits = {}
        with bound_registry(reg):
            return {(w.event.value, w.moment.value) for w in reaction_cards.open_windows(state)}

    assert ("combat.hits_assigned", "before") in windows(pax_registry)
    assert ("combat.hits_assigned", "before") not in windows(registry)

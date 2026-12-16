"""PAX action cards and plot cards (T-0115, R67 §67.8 point 7, R53/R62).

One :class:`~tests.pax_kit.PaxCardCase` per card: the same setup and act run once in an official
game and once in a PAX game (the kit checks the official game is untouched, the PAX card is
registered, the status is ``coded`` / ``partial`` and the result differs). Direct Hit has one case
(all four copies share the effect); the four plot cards of this ticket are cases too.

Clauses the kit cannot compare are declared ``partial`` (``rules_hooks.declare_partial``) and
listed in the ticket's ``## Result``. The Confusing Legal Text rank clause has a consumer
(``agenda_tally.voters_ranked``), so the card is ``coded``.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

import pytest

from src.core import (
    action_cards,
    agenda_phase,
    agenda_tally,
    offers,
    plots,
    reaction_cards,
    reaction_pause,
    rules_hooks,
    state_grid,
    strategic_action,
    triggers,
    variants,
)
from src.core.game_events import Duration, GameEvent, Moment
from src.core.game_state import (
    AgendaPhaseState,
    AgendaStep,
    AgendaVote,
    GameState,
    InvasionPhase,
    InvasionState,
    Phase,
    PlayerState,
    SystemState,
    TacticalStep,
    WindowType,
)
from src.core.hooks.factions import firmament as fm
from src.core.planet_stats import influence_of
from src.core.registry import StaticDataRegistry
from src.core.strategy_cards.common import placeable_structures
from tests.pax_kit import PaxCardCase, PaxGame, PaxRun, run_pax_case
from tests.test_pax_ruling_coverage import pax_ruling

PAX = variants.BLACK_SPECTRUM
LAW = "revolution"  # For/Against law (real card, no player election)
ELECT = "secret"  # Elect Player directive

ACTION_CARDS = (
    "bribery",
    "confusing",
    "const_rider",
    "dh1",
    "dh2",
    "dh3",
    "dh4",
    "ghost_squad",
    "hack",
    "overrule",
    "tactical",
)
PLOT_CARDS = (fm.ASSAIL, fm.ENERVATE, fm.EXTRACT, fm.SIPHON)


def _check(condition: object, message: str) -> None:
    assert condition, message


def _players(*ids: str) -> dict[str, PlayerState]:
    return {pid: PlayerState(player_id=pid, color=pid) for pid in ids}


def _carry(source: GameState, built: GameState) -> GameState:
    """The kit sets the content set BEFORE ``setup``; a hand-built state must keep it."""
    built.decks.content_set = source.decks.content_set
    return built


def _play(game: PaxGame, player: str, card: str, params: Mapping[str, Any]) -> GameState:
    """Real play path; a refused play (no window/target) leaves the state untouched."""
    try:
        new, _implemented = action_cards.play_action_card(
            game.state, game.registry, player, card, dict(params)
        )
    except ValueError:
        return game.state
    return new


def _counted_agenda(
    agenda_id: str,
    kind: str,
    outcomes: list[str],
    votes: Mapping[str, tuple[str, int]],
    pending: str,
) -> GameState:
    """Agenda phase paused in COUNTED (the pause before the outcome is resolved)."""
    state = GameState(
        phase=Phase.AGENDA,
        round_number=3,
        seating_order=["p1", "p2", "p3"],
        speaker_id="p2",
        active_player_id="p2",
        players=_players("p1", "p2", "p3"),
        agenda=AgendaPhaseState(
            step=AgendaStep.COUNTED,
            agenda_number=1,
            agenda_id=agenda_id,
            kind=kind,
            outcomes=outcomes,
            vote_order=["p3", "p1", "p2"],
            votes={
                pid: AgendaVote(outcome=outcome, votes=count)
                for pid, (outcome, count) in votes.items()
            },
            pending_outcome=pending,
        ),
    )
    return state


# ====================================================================================== Bribery


def _bribery_setup(state: GameState, _registry: StaticDataRegistry) -> GameState:
    """The speaker (p2) has cast votes; the votes are tallied and p2 holds Bribery + 3 TG."""
    built = _carry(state, _counted_agenda(
        LAW, "for_against", ["for", "against"],
        {"p1": ("against", 3), "p2": ("for", 2), "p3": ("against", 1)}, "against",
    ))
    built.players["p2"].private.action_cards = ["bribery"]
    built.players["p2"].trade_goods = 3
    return built


def _bribery_for(run: PaxRun) -> int:
    agenda = run.after.agenda
    assert agenda is not None
    return agenda_phase.totals(agenda).get("for", 0)


def _bribery_case() -> PaxCardCase:
    return PaxCardCase(
        component_key="action_cards:bribery",
        setup=_bribery_setup,
        act=lambda game: _play(game, "p2", "bribery", {"trade_goods": 2}),
        label="action-card:bribery",
        expect_official=lambda run: _check(
            _bribery_for(run) == 4, "official Bribery: 1 additional vote per trade good (2 + 2)"
        ),
        expect_pax=lambda run: _check(
            _bribery_for(run) == 6,
            "PAX Bribery: 2 additional votes per trade good (2 + 2 * 2)",
        ),
        outcome=_bribery_for,
    )


@pax_ruling("C_action_cards/bribery/2")
def test_pax_bribery_needs_a_cast_vote(pax_registry: StaticDataRegistry) -> None:
    """K8 (user 2026-12-08): a player who cast no vote cannot add any votes."""
    state = _counted_agenda(
        LAW, "for_against", ["for", "against"],
        {"p1": ("against", 3), "p3": ("against", 1)}, "against",
    )
    state.players["p2"].private.action_cards = ["bribery"]
    state.players["p2"].trade_goods = 3
    rules_hooks.bind_registry(pax_registry)
    try:
        row = next(
            r for r in action_cards.playability(state, pax_registry, "p2")
            if r["card_id"] == "bribery"
        )
        assert not row["playable"], row
        assert row["reason"]
        with pytest.raises(ValueError):
            action_cards.play_action_card(
                state, pax_registry, "p2", "bribery", {"trade_goods": 3}
            )
    finally:
        rules_hooks.bind_registry(None)


# =========================================================================== Confusing Legal Text


def _confusing_setup(state: GameState, _registry: StaticDataRegistry) -> GameState:
    """p1 is the player about to be elected; it holds Confusing Legal Text."""
    built = _carry(state, _counted_agenda(
        ELECT, "player", ["p1", "p2", "p3"],
        {"p1": ("p1", 5), "p2": ("p2", 2), "p3": ("p3", 1)}, "p1",
    ))
    built.players["p1"].private.action_cards = ["confusing"]
    return built


def _elected(run: PaxRun) -> str | None:
    return agenda_phase.elected_player(run.after)


def _confusing_case() -> PaxCardCase:
    return PaxCardCase(
        component_key="action_cards:confusing",
        setup=_confusing_setup,
        act=lambda game: _play(game, "p1", "confusing", {"player": "p2"}),
        label="action-card:confusing",
        # The elected-player swap is the same in both texts; the PAX role clause is exercised by
        # its own test (the rank read in ``agenda_tally``).
        same_in_both=True,
        expect_official=lambda run: _check(
            _elected(run) == "p2", "official Confusing Legal Text: p2 elected instead"
        ),
        expect_pax=lambda run: _check(
            _elected(run) == "p2", "PAX Confusing Legal Text: p2 elected instead"
        ),
        outcome=_elected,
    )


# =========================================================================== Construction Rider


def _rider_setup(state: GameState, registry: StaticDataRegistry) -> GameState:
    """A revealed law; p1 holds Construction Rider and controls a planet with no structures."""
    built = GameState(
        phase=Phase.AGENDA,
        round_number=3,
        seating_order=["p1", "p2", "p3"],
        speaker_id="p2",
        active_player_id="p2",
        custodians_removed=True,
        players=_players("p1", "p2", "p3"),
        agenda=AgendaPhaseState(),
    )
    built.decks.agenda_deck = [LAW]
    built.decks.agenda_deck_seeded = True
    planets = [
        planet for planet in sorted(registry.planets)
        if influence_of(built, registry, planet) >= 1
    ][:3]
    built.systems["101"] = SystemState(
        position="101",
        system_id="1",
        planet_owners={planets[0]: "p1", planets[1]: "p2", planets[2]: "p3"},
    )
    for pid in built.players:
        built.players[pid].cc_reinf = 6
    built.players["p1"].private.action_cards = ["const_rider"]
    return agenda_phase.reveal_agenda(_carry(state, built), registry, "p2")


_CONST_PLANET: dict[str, str] = {}


def _rider_planet(state: GameState) -> str:
    return next(
        planet
        for planet, owner in state.systems["101"].planet_owners.items()
        if owner == "p1"
    )


def _rider_act(game: PaxGame, structure: str = "pds") -> GameState:
    state = game.state
    planet = _rider_planet(state)
    state = _play(
        game, "p1", "const_rider",
        {"outcome": "for", "planet": planet, "structure": structure},
    )
    # p1 cannot vote (the prediction blocked it); p3 votes "for" with its planet, p2 abstains.
    p3_planet = next(
        p for p, owner in state.systems["101"].planet_owners.items() if owner == "p3"
    )
    state = agenda_phase.cast_vote(state, game.registry, "p3", "for", [p3_planet])
    while state.agenda is not None and state.agenda.step is AgendaStep.VOTE:
        voter = agenda_phase.current_voter(state)
        if voter is None:
            break
        state = agenda_phase.abstain(state, game.registry, voter)
    state = agenda_phase.confirm_outcome(state, game.registry, "p2")
    while (chooser := agenda_phase.rider_chooser(state)) is not None:
        options = agenda_phase.rider_options(state)
        state = agenda_phase.choose_rider(state, game.registry, chooser, options[0].card)
    return state


def _rider_units(run: PaxRun) -> dict[str, int]:
    planet = _rider_planet(run.after)
    system = run.after.systems["101"]
    return dict(system.planet_units.get(planet, {}).get("p1", {}))


def _const_rider_case() -> PaxCardCase:
    return PaxCardCase(
        component_key="action_cards:const_rider",
        setup=_rider_setup,
        act=_rider_act,
        label="action-card:const_rider",
        expect_official=lambda run: _check(
            _rider_units(run) == {"spacedock": 1},
            "official Construction Rider: a space dock from the reinforcements",
        ),
        expect_pax=lambda run: _check(
            _rider_units(run) == {"pds": 1}, "PAX Construction Rider: any one structure"
        ),
        outcome=lambda run: tuple(sorted(_rider_units(run))),
    )


# ================================================================================ Direct Hit


def _ground_sustain_state(registry: StaticDataRegistry) -> GameState:
    """Ground combat where p2's mech used SUSTAIN DAMAGE; p1 holds Direct Hit.

    Built through the real combat path (``start_combat`` -> roll -> assign hits) with a seed that
    gives p2 exactly one hit to assign; the mech cancels it with SUSTAIN DAMAGE.
    """
    from src.core import battle
    from tests.test_battle import _grid
    from tests.test_battle import _state as battle_state

    for seed in range(1, 400):
        state = battle_state(
            {},
            planet={"p1": {"infantry": 2}, "p2": {"mech": 1, "infantry": 2}},
            step=TacticalStep.INVASION,
            seed=seed,
        )
        with rules_hooks.temporary_hooks():
            rules_hooks.bind_registry(registry)
            grid = _grid()
            state = battle.start_combat(state, grid, registry, "pl")
            state.players["p1"].private.action_cards = ["dh1"]  # in hand BEFORE the sustain
            if (
                state.active_combat is not None
                and state.active_combat.step.name == "TRIGGERS"
            ):
                state = battle.resume_after_triggers(state, grid, registry)
            try:
                state = battle.roll_round(state, grid, registry)
            except ValueError:
                continue
            combat = state.active_combat
            window = state.pending_window
            if (
                combat is None
                or combat.kind != "ground"
                or combat.pending_hits.get("p2", 0) != 1
                or window is None
                or window.current_responder != "p2"
            ):
                continue
            state = battle.assign_combat_hits(
                state, grid, registry, "p2", sustain={"mech": 1}, destroy={},
                destroy_damaged={},
            )
        state.players["p1"].private.action_cards = ["dh1"]
        rules_hooks.bind_registry(registry)
        return state
    raise AssertionError("no seed produced a ground-combat SUSTAIN DAMAGE window")


def _dh_setup(source: GameState, registry: StaticDataRegistry) -> GameState:
    return _carry(source, _ground_sustain_state(registry))


def _dh_ships(run: PaxRun) -> dict[str, int]:
    return dict(run.after.systems["000"].planet_units["pl"].get("p2", {}))


def _dh_act(game: PaxGame) -> GameState:
    state = _play(game, "p1", "dh1", {"ship": "mech"})
    if state is game.state:
        return state
    rules_hooks.bind_registry(game.registry)
    from src.core import battle

    combat = state.active_combat
    if combat is not None and combat.sustain_hold:

        state = battle.release_sustain_hold(state, game.registry)
    return state


def _direct_hit_case() -> PaxCardCase:
    return PaxCardCase(
        component_key="action_cards:dh1",
        setup=_dh_setup,
        act=_dh_act,
        label="action-card:dh1",
        expect_official=lambda run: _check(
            _dh_ships(run).get("mech") == 1,
            "official Direct Hit: a ground force cannot be the target (it is a ship card)",
        ),
        expect_pax=lambda run: _check(
            "mech" not in _dh_ships(run), "PAX Direct Hit destroys the ground force"
        ),
        outcome=lambda run: tuple(sorted(_dh_ships(run))),
    )


# ============================================================================== Ghost Squad


def _ghost_setup(source: GameState, _registry: StaticDataRegistry) -> GameState:
    """p1 (defender) holds Ghost Squad; p2 just landed on one of p1's two planets."""
    center = SystemState(
        position="000",
        system_id="18",
        planet_owners={"pl1": "p1", "pl2": "p1"},
        planet_units={
            "pl1": {"p1": {}, "p2": {"infantry": 2}},
            "pl2": {"p1": {"infantry": 1}},
        },
    )
    built = GameState(
        phase=Phase.ACTION,
        active_player_id="p2",
        active_system="000",
        tactical_step=TacticalStep.INVASION,
        seating_order=["p1", "p2"],
        players=_players("p1", "p2"),
        systems={"000": center},
        invasion=InvasionState(
            position="000",
            attacker="p2",
            phase=InvasionPhase.COMMIT,
            last_commit={"pl1": {"infantry": 2}},
        ),
    )
    built.players["p1"].private.action_cards = ["ghost_squad"]
    return _carry(source, built)


def _ghost_infantry(run: PaxRun) -> int:
    system = run.after.systems["000"]
    return sum(
        system.planet_units.get(planet, {}).get("p1", {}).get("infantry", 0)
        for planet in ("pl1", "pl2")
    )


def _ghost_case() -> PaxCardCase:
    return PaxCardCase(
        component_key="action_cards:ghost_squad",
        setup=_ghost_setup,
        act=lambda game: _play(
            game, "p1", "ghost_squad",
            {
                "units": [{"planet": "pl2", "base_type": "infantry"}],
                "to_planet": "pl1",
            },
        ),
        label="action-card:ghost_squad",
        expect_official=lambda run: _check(
            _ghost_infantry(run) == 1, "official Ghost Squad: the move clause only"
        ),
        expect_pax=lambda run: _check(
            _ghost_infantry(run) == 2, "PAX Ghost Squad: places 1 infantry on that planet"
        ),
        outcome=_ghost_infantry,
    )


# =============================================================================== Hack Election


def _hack_vote_state(
    source: GameState,
    *,
    votes: Mapping[str, tuple[str, int]] | None = None,
    step: AgendaStep = AgendaStep.VOTE,
    last_vote_by: str | None = "p2",
    pending: str | None = None,
) -> GameState:
    """PAX Hack Election: p2 has just cast votes (the AFTER voted window is open)."""
    vote_map = dict(votes or {"p3": ("p3", 1), "p2": ("p2", 5)})
    built = GameState(
        phase=Phase.AGENDA,
        round_number=3,
        seating_order=["p1", "p2", "p3"],
        speaker_id="p2",
        active_player_id="p2",
        players=_players("p1", "p2", "p3"),
        agenda=AgendaPhaseState(
            step=step,
            agenda_number=1,
            agenda_id=ELECT,
            kind="player",
            outcomes=["p1", "p2", "p3"],
            vote_order=["p3", "p2", "p1"],
            votes={
                pid: AgendaVote(outcome=outcome, votes=count)
                for pid, (outcome, count) in vote_map.items()
            },
            last_vote_by=last_vote_by,
            pending_outcome=pending,
        ),
    )
    built.players["p1"].private.action_cards = ["hack"]
    return _carry(source, built)


def _hack_official_state(state: GameState) -> GameState:
    """Official Hack Election: an agenda just revealed (vote last window)."""
    built = GameState(
        phase=Phase.AGENDA,
        round_number=3,
        seating_order=["p1", "p2", "p3"],
        speaker_id="p2",
        active_player_id="p2",
        players=_players("p1", "p2", "p3"),
        agenda=AgendaPhaseState(
            step=AgendaStep.VOTE,
            agenda_number=1,
            agenda_id=ELECT,
            kind="player",
            outcomes=["p1", "p2", "p3"],
            vote_order=["p3", "p1", "p2"],
        ),
    )
    built.players["p1"].private.action_cards = ["hack"]
    return _carry(state, built)


def _hack_setup(state: GameState, registry: StaticDataRegistry) -> GameState:
    if registry.content_set == variants.PAX:
        return _hack_vote_state(state)
    return _hack_official_state(state)


def _hack_observation(run: PaxRun) -> tuple[Any, ...]:
    agenda = run.after.agenda
    if agenda is None:
        return ()
    return (
        tuple(agenda.vote_order),
        tuple(sorted((pid, vote.outcome, vote.votes) for pid, vote in agenda.votes.items())),
    )


def _hack_case() -> PaxCardCase:
    return PaxCardCase(
        component_key="action_cards:hack",
        setup=_hack_setup,
        act=lambda game: _play(game, "p1", "hack", {"outcome": "p1"}),
        label="action-card:hack",
        expect_official=lambda run: _check(
            run.after.agenda is not None
            and run.after.agenda.vote_order[-1] == "p1"
            and not run.after.agenda.votes,
            "official Hack Election: the player votes last (no votes move)",
        ),
        expect_pax=lambda run: _check(
            run.after.agenda is not None
            and run.after.agenda.votes["p2"].outcome == "p1"
            and run.after.agenda.votes["p2"].votes == 5,
            "PAX Hack Election moves p2's 5 votes to p1",
        ),
        outcome=_hack_observation,
    )


# =========================================================================== Tactical Bombardment


def _tactical_state(seed: int) -> GameState:
    center = SystemState(
        position="000",
        system_id="18",
        space_units={"p1": {"dreadnought": 1}},
        planet_owners={"pl": "p2"},
        planet_units={"pl": {"p2": {"infantry": 1}}},
    )
    state = GameState(
        phase=Phase.ACTION,
        active_player_id="p1",
        seating_order=["p1", "p2"],
        players=_players("p1", "p2"),
        systems={"000": center},
        rng_seed=seed,
    )
    state.players["p1"].private.action_cards = ["tactical"]
    return state


def _tactical_setup(state: GameState, _registry: StaticDataRegistry) -> GameState:
    # A seed whose single BOMBARDMENT die misses: the PAX card exhausts nothing, the official
    # card exhausts every ready planet of the other players.
    return _carry(state, _tactical_state(seed=_tactical_miss_seed()))


def _tactical_miss_seed() -> int:
    import random

    for seed in range(1, 400):
        if random.Random(f"{seed}:0").randint(1, 10) < 5:
            return seed
    raise AssertionError("no seed gives a bombardment miss")


def _tactical_exhausted(run: PaxRun) -> bool:
    return "pl" in run.after.players["p2"].exhausted_planets


def _tactical_case() -> PaxCardCase:
    return PaxCardCase(
        component_key="action_cards:tactical",
        setup=_tactical_setup,
        act=lambda game: _play(game, "p1", "tactical", {"position": "000"}),
        label="action-card:tactical",
        expect_official=lambda run: _check(
            _tactical_exhausted(run),
            "official Tactical Bombardment exhausts the other player's planet",
        ),
        expect_pax=lambda run: _check(
            not _tactical_exhausted(run), "PAX Tactical Bombardment missed: nothing exhausted"
        ),
        outcome=_tactical_exhausted,
    )


def _tactical_hit_state() -> GameState:
    import random

    for seed in range(1, 400):
        if random.Random(f"{seed}:0").randint(1, 10) >= 5:
            return _tactical_state(seed=seed)
    raise AssertionError("no seed gives a bombardment hit")


# ================================================================================ Overrule


def _overrule_gain_state(
    source: GameState,
    *,
    home_for_previous: bool = False,
    previous_cards: tuple[int, ...] = (5,),
    exhausted: tuple[int, ...] = (),
    hand: tuple[str, ...] = ("overrule",),
    previous: str | None = "p2",
    position: str = "000",
    planet: str = "pl",
    changes: list[dict[str, Any]] | None = None,
) -> GameState:
    """PAX Overrule: p1 just gained ``pl`` from p2 (the AFTER planet-gained window)."""
    state = GameState(
        phase=Phase.ACTION,
        round_number=2,
        active_player_id="p1",
        seating_order=["p1", "p2", "p3"],
        players=_players("p1", "p2", "p3"),
        systems={
            position: SystemState(
                position=position,
                system_id="18",
                planet_owners={planet: "p1"},
            )
        },
    )
    state.players["p1"].strategy_cards = [1]
    state.players["p1"].commodity_value = 2
    state.players["p1"].commodities = 0
    state.players["p1"].strategic_cc = 2
    state.players["p1"].private.action_cards = list(hand)
    state.players["p2"].strategy_cards = list(previous_cards)
    state.players["p2"].exhausted_strategy_cards = list(exhausted)
    state.players["p2"].home_position = position if home_for_previous else "105"
    state.players["p3"].strategy_cards = [2]
    state.control_changes = (
        list(changes)
        if changes is not None
        else [{"planet": planet, "position": position, "player": "p1", "previous": previous}]
    )
    return _carry(source, state)


def _overrule_trade_goods(run: PaxRun) -> int:
    return run.after.players["p1"].trade_goods


def _overrule_act(game: PaxGame) -> GameState:
    state = _play(game, "p1", "overrule", {"initiative": 5})
    if state is game.state:
        return state
    if state.pending_strategy is not None:
        state = strategic_action.submit_primary_step(
            state, game.registry, "p1", {"players": []}
        )
    elif state.pending_window is not None:
        state = strategic_action.resolve_secondary(
            state, game.registry, "p1", execute=True, payload={}
        )
    return state


def _overrule_case() -> PaxCardCase:
    return PaxCardCase(
        component_key="action_cards:overrule",
        setup=lambda state, _registry: _overrule_gain_state(state),
        act=_overrule_act,
        label="action-card:overrule",
        expect_official=lambda run: _check(
            _overrule_trade_goods(run) == 3,
            "official Overrule: the primary of Trade (3 trade goods)",
        ),
        expect_pax=lambda run: _check(
            _overrule_trade_goods(run) == 0
            and run.after.players["p1"].commodities == 2
            and run.after.players["p1"].strategic_cc == 2,
            "PAX Overrule: Trade's secondary without a command token",
        ),
        outcome=_overrule_trade_goods,
    )


# ================================================================================= plots


def _plot_state(
    source: GameState, plot: str, *, puppet_tokens: str = "p2"
) -> GameState:
    """The Obsidian (p1) with ``plot`` placed and puppeting p2; the Orchestra not yet fired."""
    state = GameState(
        phase=Phase.ACTION,
        active_player_id="p1",
        seating_order=["p1", "p2"],
        players=_players("p1", "p2"),
    )
    state.players["p1"].faction = fm.OBSIDIAN
    state.players["p1"].private.plot_hand = [plot]
    plots.place(state, "p1", plot, puppet_tokens)
    return _carry(source, state)


def _flip(game: PaxGame) -> GameState:
    """The Blade's Orchestra reveal (the official flow that reveals every in-play plot)."""
    state = game.state
    triggers.fire(
        state, GameEvent.FACTION_IN_PLAY, Moment.AFTER, subject="p1",
        ctx={"player": "p1", "faction": fm.OBSIDIAN, "previous": fm.FACTION, "position": "96a"},
    )
    return state


def _offers(state: GameState, player_id: str = "p1") -> list[Any]:
    return triggers.offers_for(state, player_id)


def _accept_first(state: GameState, params: Mapping[str, Any] | None = None) -> GameState:
    offers = _offers(state)
    if not offers:
        return state
    return triggers.accept_offer(state, "p1", offers[0].id, dict(params or {}))


# --- Assail


def _assail_setup(state: GameState, _registry: StaticDataRegistry) -> GameState:
    built = _plot_state(state, fm.ASSAIL)
    built.systems["000"] = SystemState(
        position="000", system_id="18", space_units={"p2": {"cruiser": 3}},
    )
    return built


def _assail_cruisers(run: PaxRun) -> int:
    system = run.after.systems.get("000")
    if system is None:
        return 0
    return system.space_units.get("p2", {}).get("cruiser", 0)


def _assail_act(game: PaxGame) -> GameState:
    state = _flip(game)
    return _accept_first(state, {"ship_type": "cruiser"})


def _assail_case() -> PaxCardCase:
    return PaxCardCase(
        component_key=f"genericcards:{fm.ASSAIL}",
        setup=_assail_setup,
        act=_assail_act,
        label="plot:reveal",
        expect_official=lambda run: _check(
            _assail_cruisers(run) == 3, "official Assail has no reveal clause"
        ),
        expect_pax=lambda run: _check(
            _assail_cruisers(run) == 1, "PAX Assail: the puppet destroys half (rounded up)"
        ),
        outcome=_assail_cruisers,
    )


# --- Enervate


def _enervate_setup(state: GameState, _registry: StaticDataRegistry) -> GameState:
    built = _plot_state(state, fm.ENERVATE)
    built.players["p2"].strategy_cards = [1]  # Leadership, readied
    return built


def _enervate_tokens(run: PaxRun) -> int:
    player = run.after.players["p1"]
    return player.tactical_cc + player.fleet_cc + player.strategic_cc


def _enervate_act(game: PaxGame) -> GameState:
    state = _flip(game)
    state = _accept_first(state, {"initiative": 1})
    if state.pending_strategy is not None:
        state = strategic_action.submit_primary_step(
            state, game.registry, "p1", {"planets": [], "trade_goods": 0}
        )
        state = strategic_action.submit_primary_step(
            state, game.registry, "p1", {"tactical": 1, "fleet": 1, "strategic": 1}
        )
    return state


def _enervate_case() -> PaxCardCase:
    return PaxCardCase(
        component_key=f"genericcards:{fm.ENERVATE}",
        setup=_enervate_setup,
        act=_enervate_act,
        label="plot:reveal",
        # T-0201 coded the "one borrow per puppeted player" queue: the clause is no longer partial.
        expect_official=lambda run: _check(
            _enervate_tokens(run) == 8, "official Enervate has no reveal clause"
        ),
        expect_pax=lambda run: _check(
            _enervate_tokens(run) == 11,
            "PAX Enervate: the puppet's Leadership primary (3 tokens) and the card exhausted",
        ),
        outcome=_enervate_tokens,
    )


# --- Siphon


def _siphon_setup(state: GameState, _registry: StaticDataRegistry) -> GameState:
    built = _plot_state(state, fm.SIPHON)
    built.players["p2"].relics = ["quantumcore"]
    return built


def _siphon_relics(run: PaxRun) -> int:
    return len(run.after.players["p1"].relics)


def _siphon_act(game: PaxGame) -> GameState:
    state = _flip(game)
    return _accept_first(state, {"relic": "quantumcore"})


def _siphon_case() -> PaxCardCase:
    return PaxCardCase(
        component_key=f"genericcards:{fm.SIPHON}",
        setup=_siphon_setup,
        act=_siphon_act,
        label="plot:reveal",
        expect_official=lambda run: _check(
            _siphon_relics(run) == 0, "official Siphon has no reveal clause"
        ),
        expect_pax=lambda run: _check(
            _siphon_relics(run) == 1, "PAX Siphon takes 1 of the puppet's relics"
        ),
        outcome=_siphon_relics,
    )


# --- Extract


def _extract_setup(state: GameState, _registry: StaticDataRegistry) -> GameState:
    built = _plot_state(state, fm.EXTRACT)
    built.players["p2"].technologies = ["gd"]
    return built


def _extract_puppet_techs(run: PaxRun) -> int:
    return len(run.after.players["p2"].technologies)


def _extract_act(game: PaxGame) -> GameState:
    state = _flip(game)
    return _accept_first(state, {"technology": "gd"})


def _extract_case() -> PaxCardCase:
    return PaxCardCase(
        component_key=f"genericcards:{fm.EXTRACT}",
        setup=_extract_setup,
        act=_extract_act,
        label="plot:reveal",
        expect_official=lambda run: _check(
            _extract_puppet_techs(run) == 1,
            "official Extract: the puppet keeps the technology",
        ),
        expect_pax=lambda run: _check(
            _extract_puppet_techs(run) == 0,
            "PAX Extract: the puppet returns it to its deck before the Obsidian gains it",
        ),
        outcome=_extract_puppet_techs,
    )


# ==================================================================================== cases


CASES: dict[str, Any] = {
    "bribery": _bribery_case,
    "confusing": _confusing_case,
    "const_rider": _const_rider_case,
    "dh1": _direct_hit_case,
    "ghost_squad": _ghost_case,
    "hack": _hack_case,
    "tactical": _tactical_case,
    "overrule": _overrule_case,
    "assail": _assail_case,
    "enervate": _enervate_case,
    "siphon": _siphon_case,
    "extract": _extract_case,
}


@pytest.mark.parametrize("name", sorted(CASES))
def test_pax_card_case(
    name: str, registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    result = run_pax_case(CASES[name](), official=registry, pax=pax_registry)
    assert result.pax.mode != result.official.mode


# ======================================================================= the Direct Hit copies


@pytest.mark.parametrize("card", ["dh1", "dh2", "dh3", "dh4"])
def test_every_direct_hit_copy_is_coded(pax_registry: StaticDataRegistry, card: str) -> None:
    rules_hooks.bind_registry(pax_registry)
    try:
        status = variants.pax_component_status(pax_registry, f"action_cards:{card}")
    finally:
        rules_hooks.bind_registry(None)
    assert status == variants.PAX_STATUS_CODED


# ================================================================================ the gate


@pax_ruling("C_action_cards/action-cards/1")
@pytest.mark.parametrize("card", ACTION_CARDS)
def test_pax_action_card_logic_is_registered_only_in_pax(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry, card: str
) -> None:
    """R67 §67.8 point 7: no official logic for a replaced card, no PAX logic in official."""
    key = f"action_cards:{card}"
    rules_hooks.bind_registry(registry)
    try:
        assert variants.pax_registered(registry, key) is False
        official_effect = rules_hooks.effect_for(key)
    finally:
        rules_hooks.bind_registry(None)
    rules_hooks.bind_registry(pax_registry)
    try:
        assert variants.pax_registered(pax_registry, key) is True
        pax_effect = rules_hooks.effect_for(key)
    finally:
        rules_hooks.bind_registry(None)
    assert pax_effect is not None
    assert pax_effect is not official_effect


@pytest.mark.parametrize(
    ("card", "window"),
    [
        ("bribery", (GameEvent.AGENDA_OUTCOME_RESOLVED, Moment.DURING)),
        ("hack", (GameEvent.AGENDA_VOTES_CAST, Moment.AFTER)),
        ("confusing", (GameEvent.AGENDA_OUTCOME_RESOLVED, Moment.DURING)),
        ("ghost_squad", (GameEvent.UNITS_COMMITTED, Moment.AFTER)),
        ("dh1", (GameEvent.UNIT_SUSTAIN_DAMAGE, Moment.AFTER)),
    ],
)
def test_reaction_override_follows_the_card_version(
    registry: StaticDataRegistry,
    pax_registry: StaticDataRegistry,
    card: str,
    window: tuple[GameEvent, Moment],
) -> None:
    """The override table is variant-aware: the PAX window/spec never changes an official game."""
    rules_hooks.bind_registry(registry)
    try:
        official = reaction_cards.spec_for(registry, card)
    finally:
        rules_hooks.bind_registry(None)
    rules_hooks.bind_registry(pax_registry)
    try:
        pax = reaction_cards.spec_for(pax_registry, card)
    finally:
        rules_hooks.bind_registry(None)
    assert official is not None and pax is not None
    assert window in pax.points
    if card == "ghost_squad":
        # The PAX place clause needs only the landed-on planet: its own condition.
        assert pax.condition is not official.condition
    elif card == "dh1":
        # Same window and condition; the PAX difference is the engine recording a ground
        # force's own SUSTAIN DAMAGE (``battle._note_sustains``).
        assert pax.condition is official.condition
    else:
        assert window not in official.points


def _tactical_two_planets(seed: int) -> GameState:
    """The same card, but p2 controls TWO ready planets: each step is a real choice."""
    state = _tactical_state(seed)
    system = state.systems["000"]
    system.planet_owners["pl2"] = "p2"
    system.planet_units["pl2"] = {"p2": {"infantry": 1}}
    return state


def test_tactical_bombardment_hits_are_assigned_by_the_card_player(
    pax_registry: StaticDataRegistry,
) -> None:
    """[U] 2026-12-07: the card's player assigns the hits, and the assignment is BINDING."""
    state = _tactical_two_planets(_tactical_hit_seed())
    rules_hooks.bind_registry(pax_registry)
    try:
        new, _implemented = action_cards.play_action_card(
            state, pax_registry, "p1", "tactical", {"position": "000"}
        )
        assign = [o for o in new.pending_offers if o.player_id == "p1"]
        assert assign, "the card's player assigns each hit"
        form = offers.offer_view(new, pax_registry, assign[0])["inputs"][0]
        options = [option["value"] for option in form["options"]]
        assert sorted(options) == ["pl", "pl2"], "every ready planet of the other players"
        done = triggers.accept_offer(new, "p1", assign[0].id, {"planets": ["pl2"]})
    finally:
        rules_hooks.bind_registry(None)
    assert done.players["p2"].exhausted_planets == ["pl2"], "exactly the assigned planet"
    assert not [o for o in done.pending_offers if o.player_id in ("p1", "p2")]
    assert all(e.key != "action_cards:tactical_pick" for e in done.active_effects)


def test_pax_construction_rider_offers_any_placeable_structure(
    pax_registry: StaticDataRegistry,
) -> None:
    state = _rider_setup(_tactical_state(1), pax_registry)
    rules_hooks.bind_registry(pax_registry)
    try:
        planet = _rider_planet(state)
        assert set(placeable_structures(state, "p1")[planet]) >= {"pds", "spacedock"}
        rows = action_cards.playability(state, pax_registry, "p1")
        row = next(r for r in rows if r["card_id"] == "const_rider")
        assert row["playable"]
    finally:
        rules_hooks.bind_registry(None)


@pax_ruling("C_action_cards/construction-rider/4")
def test_pax_construction_rider_space_dock_gives_no_production(
    pax_registry: StaticDataRegistry,
) -> None:
    """K7 (user 2026-12-08): owning the law still gives no PRODUCTION through the PAX rider.

    The official ruling relies on the official Minister of Industry text (a dock placed by its
    owner may use PRODUCTION), which the PAX Minister of Industry does not have.
    """
    # The PAX overlay replaces the official law in place under its canonical id (R67 §67.8), so
    # `minister_industry` is served from the PAX entry - never the official base card. The PAX
    # Minister of Industry carries no "when you place a space dock" clause (K7).
    law = agenda_phase.agenda_def(pax_registry, "minister_industry")
    assert law is not None
    assert law.raw.get("variantSource") == variants.ABSOL  # the PAX entry, not the base card
    assert "places a space dock" not in law.texts.get("text1", "")
    state = _rider_setup(_tactical_state(1), pax_registry)
    state.decks.agenda_laws["minister_industry"] = "p1"
    game = PaxGame(
        variants.PAX, pax_registry, state,
        state_grid.grid_from_state(state, pax_registry),
    )
    rules_hooks.bind_registry(pax_registry)
    try:
        after = _rider_act(game, "spacedock")
    finally:
        rules_hooks.bind_registry(None)
    planet = _rider_planet(after)
    assert after.systems["101"].planet_units[planet]["p1"] == {"spacedock": 1}
    assert after.production_grant is None
    assert not [o for o in after.pending_offers if o.label == "Minister of Industry"]


def _ghost_self_commit(state: GameState) -> GameState:
    """Turn the ghost setup so the holder p1 is the attacker who committed to their own pl1."""
    state.systems["000"].planet_units["pl1"] = {"p1": {"infantry": 2}}
    if state.invasion is not None:
        state.invasion.attacker = "p1"
        state.invasion.last_commit = {"pl1": {"infantry": 2}}
    state.active_player_id = "p1"
    return state


@pax_ruling("C_action_cards/ghost-squad/9")
def test_ghost_squad_pax_reacts_to_own_commit(
    pax_registry: StaticDataRegistry, registry: StaticDataRegistry
) -> None:
    """PAX "a player commits" includes the holder's own commit; official refuses it."""
    params = {
        "units": [{"planet": "pl2", "base_type": "infantry"}],
        "to_planet": "pl1",
    }
    pax_state = _ghost_self_commit(_ghost_setup(_tactical_state(1), pax_registry))
    rules_hooks.bind_registry(pax_registry)
    try:
        row = next(
            r for r in action_cards.playability(pax_state, pax_registry, "p1")
            if r["card_id"] == "ghost_squad"
        )
        assert row["playable"], row
        pax_new, implemented = action_cards.play_action_card(
            pax_state, pax_registry, "p1", "ghost_squad", dict(params)
        )
    finally:
        rules_hooks.bind_registry(None)
    assert implemented
    units = pax_new.systems["000"].planet_units
    # 2 committed on pl1 + 1 placed by the card + 1 moved from pl2.
    assert units["pl1"]["p1"] == {"infantry": 4}
    assert "infantry" not in units["pl2"].get("p1", {})

    official_state = _ghost_self_commit(_ghost_setup(_tactical_state(1), registry))
    rules_hooks.bind_registry(registry)
    try:
        row = next(
            r for r in action_cards.playability(official_state, registry, "p1")
            if r["card_id"] == "ghost_squad"
        )
        assert not row["playable"], row
        with pytest.raises(ValueError):
            action_cards.play_action_card(
                official_state, registry, "p1", "ghost_squad", dict(params)
            )
    finally:
        rules_hooks.bind_registry(None)


@pax_ruling("C_action_cards/ghost-squad/7")
def test_ghost_squad_pax_needs_no_second_planet(pax_registry: StaticDataRegistry) -> None:
    """The place clause alone makes the card playable on a single controlled planet."""
    state = _ghost_setup(_tactical_state(1), pax_registry)
    state.systems["000"].planet_owners = {"pl1": "p1"}
    state.systems["000"].planet_units.pop("pl2", None)
    rules_hooks.bind_registry(pax_registry)
    try:
        rows = action_cards.playability(state, pax_registry, "p1")
    finally:
        rules_hooks.bind_registry(None)
    row = next(r for r in rows if r["card_id"] == "ghost_squad")
    assert row["playable"]


def test_pax_overrule_does_not_need_a_vp_lead(pax_registry: StaticDataRegistry) -> None:
    """U2: the 2-VP lead is gone; the card is playable at any score after the gain."""
    state = _overrule_gain_state(_tactical_state(1))
    state.players["p1"].victory_points = 0
    state.players["p2"].victory_points = 9
    rules_hooks.bind_registry(pax_registry)
    try:
        row = next(
            r for r in action_cards.playability(state, pax_registry, "p1")
            if r["card_id"] == "overrule"
        )
        assert row["playable"], row
    finally:
        rules_hooks.bind_registry(None)


def test_pax_hack_election_moves_a_voters_votes(pax_registry: StaticDataRegistry) -> None:
    state = _hack_vote_state(_tactical_state(1))
    rules_hooks.bind_registry(pax_registry)
    try:
        new, implemented = action_cards.play_action_card(
            state, pax_registry, "p1", "hack", {"outcome": "p1"}
        )
    finally:
        rules_hooks.bind_registry(None)
    assert implemented
    agenda = new.agenda
    assert agenda is not None
    assert agenda.votes["p2"].outcome == "p1" and agenda.votes["p2"].votes == 5
    assert agenda_phase.totals(agenda) == {"p1": 5, "p2": 0, "p3": 1}


# ============================================================== review fixes (T-0115)


def _tactical_adjacent_state(seed: int) -> GameState:
    """The ready planet in 000; the only BOMBARDMENT unit sits in the adjacent system 101."""
    state = GameState(
        phase=Phase.ACTION,
        active_player_id="p1",
        seating_order=["p1", "p2"],
        players=_players("p1", "p2"),
        systems={
            "000": SystemState(
                position="000", system_id="18",
                planet_owners={"pl": "p2"}, planet_units={"pl": {"p2": {"infantry": 1}}},
            ),
            "101": SystemState(
                position="101", system_id="20", space_units={"p1": {"dreadnought": 1}},
            ),
        },
        rng_seed=seed,
    )
    state.players["p1"].private.action_cards = ["tactical"]
    return state


def test_tactical_bombardment_rolls_units_in_an_adjacent_system(
    pax_registry: StaticDataRegistry,
) -> None:
    """Finding 1: a ready planet next to your BOMBARDMENT unit is a legal target and it fires."""
    state = _tactical_adjacent_state(_tactical_hit_seed())
    rules_hooks.bind_registry(pax_registry)
    try:
        rows = action_cards.playability(state, pax_registry, "p1")
        row = next(r for r in rows if r["card_id"] == "tactical")
        assert row["playable"], "the target system has BOMBARDMENT units next to it"
        new, implemented = action_cards.play_action_card(
            state, pax_registry, "p1", "tactical", {"position": "000"}
        )
        assert implemented
        assert new.table_roll is not None
        assert new.table_roll["kind"] == "tactical_bombardment"
        assert len(new.table_roll["dice"]) == 1  # the dreadnought in 101 fired
        # One ready planet and one hit: both steps have a single legal answer (no offer).
        assert not [o for o in new.pending_offers if o.player_id in ("p1", "p2")]
    finally:
        rules_hooks.bind_registry(None)
    assert "pl" in new.players["p2"].exhausted_planets


def _tactical_hit_seed() -> int:
    import random

    for seed in range(1, 400):
        if random.Random(f"{seed}:0").randint(1, 10) >= 5:
            return seed
    raise AssertionError("no seed gives a bombardment hit")


@pax_ruling("C_action_cards/bribery/1")
def test_pax_bribery_allows_zero_trade_goods(pax_registry: StaticDataRegistry) -> None:
    """C_action_cards 27: spending zero trade goods is a legal play (finding 7)."""
    state = _bribery_setup(_tactical_state(1), pax_registry)
    assert state.agenda is not None
    before = agenda_phase.totals(state.agenda).get("for", 0)
    rules_hooks.bind_registry(pax_registry)
    try:
        rows = action_cards.playability(state, pax_registry, "p2")
        row = next(r for r in rows if r["card_id"] == "bribery")
        assert row["playable"]
        new, implemented = action_cards.play_action_card(
            state, pax_registry, "p2", "bribery", {"trade_goods": 0}
        )
    finally:
        rules_hooks.bind_registry(None)
    assert implemented
    agenda = new.agenda
    assert agenda is not None
    assert agenda_phase.totals(agenda).get("for", 0) == before
    assert new.players["p2"].trade_goods == 3


def _fire_reveal(state: GameState, puppet: str = "p2") -> GameState:
    """The Blade's Orchestra reveals the placed plot (the Obsidian's flow)."""
    triggers.fire(
        state, GameEvent.FACTION_IN_PLAY, Moment.AFTER, subject="p1",
        ctx={"player": "p1", "faction": fm.OBSIDIAN, "previous": fm.FACTION, "position": "96a"},
    )
    return state


def test_assail_lets_the_puppeted_player_choose_the_ships(
    pax_registry: StaticDataRegistry,
) -> None:
    """Finding 5: the puppeted player picks WHICH ships (systems/state), not map order."""
    from src.core.hooks import firmament_pax

    state = _plot_state(_tactical_state(1), fm.ASSAIL)
    state.systems["000"] = SystemState(
        position="000", system_id="18", space_units={"p2": {"cruiser": 2}},
    )
    state.systems["101"] = SystemState(
        position="101", system_id="20", space_units={"p2": {"cruiser": 1}},
    )
    rules_hooks.bind_registry(pax_registry)
    try:
        state = _fire_reveal(state)
        type_offers = [o for o in state.pending_offers if o.player_id == "p1"]
        assert type_offers
        state = triggers.accept_offer(
            state, "p1", type_offers[0].id, {"ship_type": "cruiser"}
        )
        pick = [o for o in state.pending_offers if o.player_id == "p2"]
        assert pick and pick[0].mandatory, "the puppeted player chooses the ships"
        form = firmament_pax._assail_pick_inputs(  # noqa: SLF001
            state, pax_registry, "p2", {"player": "p1", "puppet": "p2"}
        )
        options = [option["value"] for option in form[0]["options"]]
        assert len(options) == 3
        # The puppet keeps the ship in 101 and destroys both cruisers in 000.
        state = triggers.accept_offer(
            state, "p2", pick[0].id, {"ships": [v for v in options if v.startswith("000|")]},
        )
    finally:
        rules_hooks.bind_registry(None)
    assert state.systems["101"].space_units["p2"]["cruiser"] == 1
    assert "cruiser" not in state.systems["000"].space_units.get("p2", {})


def test_extract_names_a_technology_the_obsidian_already_owns(
    pax_registry: StaticDataRegistry,
) -> None:
    """Finding 12: the technology may be named anyway; only the gain is "if able"."""
    from src.core.hooks import firmament_pax

    state = _plot_state(_tactical_state(1), fm.EXTRACT)
    state.players["p2"].technologies = ["gd"]
    state.players["p1"].technologies = ["gd"]
    rules_hooks.bind_registry(pax_registry)
    try:
        state = _fire_reveal(state)
        offers = [o for o in state.pending_offers if o.player_id == "p1"]
        assert offers
        form = firmament_pax._extract_inputs(  # noqa: SLF001
            state, pax_registry, "p1", {"puppet": "p2"}
        )
        options = [option["value"] for option in form[0]["options"]]
        assert "gd" in options, "an owned technology can be named"
        state = triggers.accept_offer(state, "p1", offers[0].id, {"technology": "gd"})
    finally:
        rules_hooks.bind_registry(None)
    assert "gd" not in state.players["p2"].technologies  # returned to the puppet's deck
    assert state.players["p1"].technologies.count("gd") == 1  # no second copy


@pax_ruling("C_action_cards/construction-rider/5")
def test_pax_construction_rider_takes_a_structure_from_the_board(
    pax_registry: StaticDataRegistry,
) -> None:
    """Finding 3: an empty structure pool falls back to a unit on the board (official rider)."""
    from src.core.hooks import reactions_agenda

    state = _rider_setup(_tactical_state(1), pax_registry)
    target = _rider_planet(state)
    system = state.systems["101"]
    # The space-dock pool is empty (3 docks = the plastic cap) on three other planets.
    for planet in ("dock1", "dock2", "dock3"):
        system.planet_owners[planet] = "p1"
        system.planet_units[planet] = {"p1": {"spacedock": 1}}
    rules_hooks.bind_registry(pax_registry)
    try:
        fields = reactions_agenda._const_pax_inputs(  # noqa: SLF001
            state, pax_registry, "p1"
        )
        by_key = {field["key"]: field for field in fields}
        structures = {
            option["value"]["structure"] for option in by_key["structure_planet"]["options"]
        }
        assert structures <= {"pds", "spacedock"}, "the Ul sentinel is not a structure"
        assert "source_spacedock" in by_key
        data = reactions_agenda._const_pax_data(  # noqa: SLF001
            state, "p1",
            {"planet": target, "structure": "spacedock", "source_spacedock": "dock1"},
        )
        reactions_agenda._const_pax_reward(  # noqa: SLF001
            state, pax_registry, "p1", data, "for"
        )
    finally:
        rules_hooks.bind_registry(None)
    assert system.planet_units[target]["p1"].get("spacedock") == 1
    assert "spacedock" not in system.planet_units["dock1"].get("p1", {})

# =========================================================== T-0204: PAX card rulings


def _die_seed(value: int) -> int:
    """A seed whose FIRST d10 (``rng_counter == 0``) rolls ``value``."""
    import random

    for seed in range(1, 600):
        if random.Random(f"{seed}:0").randint(1, 10) == value:
            return seed
    raise AssertionError(f"no seed rolls {value}")


def test_tactical_bombardment_dice_get_the_roll_modifier(
    pax_registry: StaticDataRegistry,
) -> None:
    """Assail's +1 through ``rules_hooks.roll_vs`` turns a 4 into a hit on hits-on 5.

    Bunker's -4 never fires here: it is an invasion ability against its own player's planets.
    """
    state = _tactical_state(_die_seed(4))
    state.players["p1"].faction = fm.OBSIDIAN
    state.players["p1"].private.plot_hand = [fm.ASSAIL]
    plots.place(state, "p1", fm.ASSAIL, "p2", revealed=True)
    rules_hooks.bind_registry(pax_registry)
    try:
        new, _implemented = action_cards.play_action_card(
            state, pax_registry, "p1", "tactical", {"position": "000"}
        )
    finally:
        rules_hooks.bind_registry(None)
    assert new.table_roll is not None and new.table_roll["dice"] == [4]
    assert new.table_roll["modifier"] == 1 and new.table_roll["hits"] == 1
    assert "pl" in new.players["p2"].exhausted_planets, "4 + 1 (Assail) hits on 5"


def test_confusing_legal_text_role_outranks_the_votes(pax_registry: StaticDataRegistry) -> None:
    """[C] the declared top voter changes the rank for the rest of the agenda, no votes move."""
    state = _counted_agenda(
        LAW, "for_against", ["for", "against"],
        {"p1": ("for", 1), "p2": ("for", 5), "p3": ("against", 2)}, "for",
    )
    state.players["p1"].private.action_cards = ["confusing"]
    assert agenda_tally.top_voter(state, "for") == "p2"
    rules_hooks.bind_registry(pax_registry)
    try:
        rows = action_cards.playability(state, pax_registry, "p1")
        assert next(r for r in rows if r["card_id"] == "confusing")["playable"]
        new, implemented = action_cards.play_action_card(
            state, pax_registry, "p1", "confusing", {}
        )
    finally:
        rules_hooks.bind_registry(None)
    assert implemented
    assert agenda_tally.top_voter(new, "for") == "p1"
    # "The player who previously had the most votes is treated as having the most votes after you."
    assert agenda_tally.voters_ranked(new, "for") == ["p1", "p2"]
    assert new.agenda is not None and new.agenda.votes["p2"].votes == 5  # no votes moved


@pax_ruling("C_action_cards/confusing-legal-text/3", "C_action_cards/confusing-legal-text/4")
def test_confusing_legal_text_rank_swap_takes_a_player_who_voted_otherwise(
    pax_registry: StaticDataRegistry,
) -> None:
    """The card's player did not vote for the resolved outcome: the rank still moves to them."""
    state = _counted_agenda(
        LAW, "for_against", ["for", "against"],
        {"p1": ("against", 4), "p2": ("for", 5), "p3": ("against", 3)}, "for",
    )
    state.players["p1"].private.action_cards = ["confusing"]
    assert agenda_tally.top_voter(state, "for") == "p2"
    rules_hooks.bind_registry(pax_registry)
    try:
        new, implemented = action_cards.play_action_card(
            state, pax_registry, "p1", "confusing", {}
        )
    finally:
        rules_hooks.bind_registry(None)
    assert implemented
    assert agenda_tally.voters_ranked(new, "for") == ["p1", "p2"]
    assert agenda_tally.top_voter(new, "against") == "p1"  # the actual vote did not move
    assert new.agenda is not None and new.agenda.votes["p1"].outcome == "against"


def test_confusing_legal_text_rank_swap_takes_a_player_who_did_not_vote(
    pax_registry: StaticDataRegistry,
) -> None:
    """A player who abstained may still be treated as the top voter for the resolved outcome."""
    state = _counted_agenda(
        LAW, "for_against", ["for", "against"],
        {"p1": ("for", 5), "p2": ("against", 2)}, "for",
    )
    state.players["p3"].private.action_cards = ["confusing"]
    assert agenda_tally.top_voter(state, "for") == "p1"
    rules_hooks.bind_registry(pax_registry)
    try:
        new, implemented = action_cards.play_action_card(
            state, pax_registry, "p3", "confusing", {}
        )
    finally:
        rules_hooks.bind_registry(None)
    assert implemented
    assert agenda_tally.voters_ranked(new, "for") == ["p3", "p1"]


@pax_ruling("C_action_cards/confusing-legal-text/3", "C_action_cards/confusing-legal-text/4")
def test_confusing_legal_text_wins_a_zero_vote_outcome(
    pax_registry: StaticDataRegistry,
) -> None:
    """All abstain: the declared player is the top voter before and after the agenda resolves."""
    state = _counted_agenda(
        "economic_equality", "for_against", ["for", "against"], {}, "against",
    )
    state.decks.content_set = variants.PAX
    state.players["p1"].private.action_cards = ["confusing"]
    state.players["p1"].trade_goods = 4
    state.players["p2"].trade_goods = 4
    # Nobody voted: the speaker is the outcome's top voter (8.14c).
    assert agenda_tally.top_voter(state, "against") == "p2"
    rules_hooks.bind_registry(pax_registry)
    try:
        new, implemented = action_cards.play_action_card(
            state, pax_registry, "p1", "confusing", {}
        )
        assert implemented
        assert agenda_tally.top_voter(new, "against") == "p1"
        assert agenda_tally.voters_ranked(new, "against") == ["p1", "p2"]
        resolved = agenda_phase.confirm_outcome(new, pax_registry, "p2")
    finally:
        rules_hooks.bind_registry(None)
    assert resolved.agenda is not None and resolved.agenda.resolved_outcome == "against"
    # The card's record names the declared player instead of the speaker, and the treatment
    # lasts the rest of the agenda: the previous top voter (the speaker) stays second.
    assert resolved.agenda.deemed_top_voter == {"against": "p1"}
    assert agenda_tally.top_voter(resolved, "against") == "p1"
    assert agenda_tally.voters_ranked(resolved, "against") == ["p1", "p2"]
    # Downstream "most votes" read: Economic Equality doubles the top Against voter's TG.
    assert resolved.players["p1"].trade_goods == 8
    assert resolved.players["p2"].trade_goods == 3


def test_confusing_legal_text_is_not_offered_to_the_top_voter(
    pax_registry: StaticDataRegistry,
) -> None:
    """Nothing to change: the player already is the top voter and is not the elected player."""
    state = _counted_agenda(
        LAW, "for_against", ["for", "against"],
        {"p1": ("for", 5), "p2": ("for", 3), "p3": ("against", 2)}, "for",
    )
    state.players["p1"].private.action_cards = ["confusing"]
    assert agenda_tally.top_voter(state, "for") == "p1"
    rules_hooks.bind_registry(pax_registry)
    try:
        row = next(
            r for r in action_cards.playability(state, pax_registry, "p1")
            if r["card_id"] == "confusing"
        )
    finally:
        rules_hooks.bind_registry(None)
    assert row["playable"] is False


@pax_ruling("C_action_cards/hack-election/5")
def test_pax_hack_election_waits_for_another_players_vote(
    pax_registry: StaticDataRegistry,
) -> None:
    """P1: the PAX window is after another player's votes, not at the agenda reveal or own vote."""
    state = _hack_official_state(_tactical_state(1))
    rules_hooks.bind_registry(pax_registry)
    try:
        assert not _row(state, pax_registry, "p1", "hack")["playable"]
        voted = _hack_vote_state(_tactical_state(1))
        voted.players["p2"].private.action_cards = ["hack"]
        assert not _row(voted, pax_registry, "p2", "hack")["playable"]
    finally:
        rules_hooks.bind_registry(None)


@pax_ruling("C_action_cards/ghost-squad/8")
def test_ghost_squad_moves_from_several_planets(pax_registry: StaticDataRegistry) -> None:
    """The card says "from any planet": ground forces may come from more than one
    planet, but every source planet must differ from the destination."""
    state = _ghost_setup(_tactical_state(1), pax_registry)
    system = state.systems["000"]
    system.planet_owners["pl3"] = "p1"
    system.planet_units["pl1"] = {"p1": {"infantry": 1}, "p2": {"infantry": 2}}
    system.planet_units["pl2"] = {"p1": {"infantry": 1}}
    rules_hooks.bind_registry(pax_registry)
    try:
        new, implemented = action_cards.play_action_card(
            state, pax_registry, "p1", "ghost_squad",
            {
                "infantry_planet": "pl1",
                "units": [
                    {"planet": "pl1", "base_type": "infantry"},
                    {"planet": "pl2", "base_type": "infantry"},
                ],
                "to_planet": "pl3",
            },
        )
    finally:
        rules_hooks.bind_registry(None)
    assert implemented
    assert new.systems["000"].planet_units["pl3"]["p1"] == {"infantry": 2}
    assert "infantry" not in new.systems["000"].planet_units["pl2"].get("p1", {})
    # Negative case: every source planet must differ from the destination
    # ("any other planet") - moving pl2 infantry back onto pl2 is refused.
    rules_hooks.bind_registry(pax_registry)
    try:
        with pytest.raises(ValueError, match="different planet"):
            action_cards.play_action_card(
                state, pax_registry, "p1", "ghost_squad",
                {
                    "units": [{"planet": "pl2", "base_type": "infantry"}],
                    "to_planet": "pl2",
                },
            )
    finally:
        rules_hooks.bind_registry(None)


@pax_ruling(
    "C_action_cards/direct-hit/2", "C_action_cards/direct-hit/5"
)
def test_direct_hit_destroys_a_ground_force_that_sustained_against_space_cannon(
    pax_registry: StaticDataRegistry,
) -> None:
    """PAX Direct Hit: the Space Cannon Defense record names the planet, so a mech is a target."""
    from src.core import invasion
    from tests.test_invasion import _grid
    from tests.test_invasion import _state as invasion_state

    grid = _grid()
    rules_hooks.bind_registry(pax_registry)
    try:
        state = invasion.begin_invasion(
            invasion_state(
                {"p1": {"infantry": 1, "mech": 1}},
                {"maaluuk": {"p2": {"pds": 2}}},
                {"maaluuk": "p2"},
            ),
            grid,
            pax_registry,
        )
        state = invasion.commit_ground_forces(
            state, pax_registry, {"maaluuk": {"infantry": 1, "mech": 1}}
        )
        state = invasion.advance(state, grid, pax_registry)
        fired = None
        for seed in range(1, 600):
            candidate = state.clone()
            candidate.rng_seed = seed
            try:
                shot = invasion.defense_fire(candidate, grid, pax_registry, "maaluuk")
            except ValueError:
                continue
            if shot.invasion is not None and shot.invasion.defense_pending.get("maaluuk", 0):
                fired = shot
                break
        assert fired is not None, "no seed gave Space Cannon Defense hits"
        hit = invasion.assign_defense_hits(
            fired, grid, pax_registry, "maaluuk",
            sustain={"mech": 1}, destroy={}, destroy_damaged={},
        )
        trace = [entry for entry in hit.sustain_trace if entry["base_type"] == "mech"]
        assert trace, "the ground force's own SUSTAIN DAMAGE leaves a record"
        assert trace[0]["by"] == "p2" and trace[0]["zone"] == "maaluuk"
        hit.players["p2"].private.action_cards = ["dh1"]
        rows = action_cards.playability(hit, pax_registry, "p2")
        assert next(r for r in rows if r["card_id"] == "dh1")["playable"]
        done, implemented = action_cards.play_action_card(
            hit, pax_registry, "p2", "dh1", {"ship": "mech"}
        )
    finally:
        rules_hooks.bind_registry(None)
    assert implemented
    assert "mech" not in done.systems["000"].planet_units["maaluuk"].get("p1", {})


def _defended_landing(
    registry: StaticDataRegistry, planets: dict[str, dict[str, int]]
) -> tuple[GameState, Any]:
    """An invasion that lands on ``planets`` (planet -> units) and fires Space Cannon Defense.

    Returns the state right after every planet's Space Cannon roll produced hits, plus the grid.
    """
    from src.core import invasion
    from tests.test_invasion import _grid
    from tests.test_invasion import _state as invasion_state

    grid = _grid()
    landed: dict[str, int] = {}
    for counts in planets.values():
        for base_type, count in counts.items():
            landed[base_type] = landed.get(base_type, 0) + count
    state = invasion.begin_invasion(
        invasion_state(
            {"p1": landed},
            {planet: {"p2": {"pds": 2}} for planet in planets},
            {planet: "p2" for planet in planets},
        ),
        grid,
        registry,
    )
    state = invasion.commit_ground_forces(state, registry, planets)
    state = invasion.advance(state, grid, registry)
    for planet in planets:
        for seed in range(1, 600):
            candidate = state.clone()
            candidate.rng_seed = seed
            try:
                shot = invasion.defense_fire(candidate, grid, registry, planet)
            except ValueError:
                continue
            if shot.invasion is not None and shot.invasion.defense_pending.get(planet, 0):
                state = shot
                break
        else:  # pragma: no cover - a seed always exists
            raise AssertionError(f"no seed gave Space Cannon Defense hits on {planet}")
    return state, grid


@pax_ruling("C_action_cards/direct-hit/5")
def test_official_direct_hit_cannot_target_a_ground_force(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    """The official card reads ships in space: no trace, no offer against a landed mech."""
    from src.core import invasion

    state, grid = _defended_landing(registry, {"maaluuk": {"mech": 1}})
    state.decks.content_set = "official"
    hit = invasion.assign_defense_hits(
        state, grid, registry, "maaluuk", sustain={"mech": 1}, destroy={}, destroy_damaged={},
    )
    assert hit.sustain_trace == [], "the base game records no ground-force SUSTAIN DAMAGE"
    hit.players["p2"].private.action_cards = ["dh1"]
    rules_hooks.bind_registry(registry)
    try:
        rows = action_cards.playability(hit, registry, "p2")
        assert not next(r for r in rows if r["card_id"] == "dh1")["playable"]
    finally:
        rules_hooks.bind_registry(None)
    # The PAX text does see it (the same state, the PAX registry).
    pax_state, pax_grid = _defended_landing(pax_registry, {"maaluuk": {"mech": 1}})
    pax_state.decks.content_set = variants.PAX
    pax_hit = invasion.assign_defense_hits(
        pax_state, pax_grid, pax_registry, "maaluuk",
        sustain={"mech": 1}, destroy={}, destroy_damaged={},
    )
    assert [e["base_type"] for e in pax_hit.sustain_trace] == ["mech"]
    pax_hit.players["p2"].private.action_cards = ["dh1"]
    rules_hooks.bind_registry(pax_registry)
    try:
        rows = action_cards.playability(pax_hit, pax_registry, "p2")
        row = next(r for r in rows if r["card_id"] == "dh1")
        assert row["playable"]
        inputs = rules_hooks.inputs_for("action_cards:dh1")
        assert inputs is not None
        form = inputs(pax_hit, pax_registry, "p2")
        assert "on Maaluuk" in form[0]["options"][0]["label"], "the option names the planet"
    finally:
        rules_hooks.bind_registry(None)
    # The OFFICIAL card on a state that already carries the PAX record still sees no target.
    pax_hit.decks.content_set = "official"
    rules_hooks.bind_registry(registry)
    try:
        rows = action_cards.playability(pax_hit, registry, "p2")
        assert not next(r for r in rows if r["card_id"] == "dh1")["playable"]
        with pytest.raises(ValueError, match="no open window"):
            action_cards.play_action_card(pax_hit, registry, "p2", "dh1", {"ship": "mech"})
    finally:
        rules_hooks.bind_registry(None)


def test_direct_hit_keeps_a_record_for_each_defended_planet(
    pax_registry: StaticDataRegistry,
) -> None:
    """Two planets' Space Cannon Defense assignments both keep their Direct Hit window."""
    from src.core import invasion

    planets = {"maaluuk": {"mech": 1}, "druaa": {"mech": 1}}
    state, grid = _defended_landing(pax_registry, planets)
    state.decks.content_set = variants.PAX
    rules_hooks.bind_registry(pax_registry)
    try:
        for planet in planets:
            state = invasion.assign_defense_hits(
                state, grid, pax_registry, planet,
                sustain={"mech": 1}, destroy={}, destroy_damaged={},
            )
        zones = sorted(entry["zone"] for entry in state.sustain_trace)
        assert zones == ["druaa", "maaluuk"], "one record per defended planet, not the last one"
        hit = state
        hit.players["p2"].private.action_cards = ["dh1"]
        done, implemented = action_cards.play_action_card(
            hit, pax_registry, "p2", "dh1", {"ship": "mech"}
        )
    finally:
        rules_hooks.bind_registry(None)
    assert implemented
    assert "mech" not in done.systems["000"].planet_units["maaluuk"].get("p1", {})
    assert done.systems["000"].planet_units["druaa"]["p1"]["mech"] == 1, "the second stays"


def _tactical_mixed_owner_state(seed: int) -> GameState:
    """p1 (Obsidian) bombs a system with a ready planet of the puppeted p2 and of p3."""
    center = SystemState(
        position="000", system_id="18",
        space_units={"p1": {"dreadnought": 1}},
        planet_owners={"pl": "p2", "pl3": "p3"},
        planet_units={"pl": {"p2": {"infantry": 1}}, "pl3": {"p3": {"infantry": 1}}},
    )
    state = GameState(
        phase=Phase.ACTION,
        active_player_id="p1",
        seating_order=["p1", "p2", "p3"],
        players=_players("p1", "p2", "p3"),
        systems={"000": center},
        rng_seed=seed,
    )
    state.players["p1"].private.action_cards = ["tactical"]
    state.players["p1"].faction = fm.OBSIDIAN
    state.players["p1"].private.plot_hand = [fm.ASSAIL]
    plots.place(state, "p1", fm.ASSAIL, "p2", revealed=True)
    return state


def test_tactical_bombardment_applies_the_modifier_per_owner(
    pax_registry: StaticDataRegistry,
) -> None:
    """Assail's +1 is per target owner: a raw 4 hits the puppeted p2 and misses p3."""
    state = _tactical_mixed_owner_state(_die_seed(4))
    rules_hooks.bind_registry(pax_registry)
    try:
        new, _implemented = action_cards.play_action_card(
            state, pax_registry, "p1", "tactical", {"position": "000"}
        )
        assert new.table_roll is not None
        assert new.table_roll["dice"] == [4] and new.table_roll["hits"] == 1
        assert new.table_roll["modifier"] == 0, "no single modifier for mixed owners"
        assert "modifiers" in new.table_roll["summary"]
        # Only the puppeted owner's planet can take the hit, so the one legal answer is applied.
        assert not [o for o in new.pending_offers if o.player_id == "p1"]
    finally:
        rules_hooks.bind_registry(None)
    assert new.players["p2"].exhausted_planets == ["pl"]
    assert new.players["p3"].exhausted_planets == []


def test_confusing_legal_text_declining_the_swap_changes_nothing(
    pax_registry: StaticDataRegistry,
) -> None:
    """The swap is "may": declining it leaves the elected player and stamps no outcome change."""
    from src.core.hooks import reactions_agenda

    state = _counted_agenda(
        ELECT, "player", ["p1", "p2", "p3"],
        {"p1": ("p1", 5), "p2": ("p2", 2), "p3": ("p3", 1)}, "p1",
    )
    state.players["p1"].private.action_cards = ["confusing"]
    rules_hooks.bind_registry(pax_registry)
    try:
        fields = reactions_agenda.confusing_pax_inputs(state, pax_registry, "p1")
        player_field = next(f for f in fields if f["key"] == "player")
        assert [o["value"] for o in player_field["options"]][:1] == ["none"]
        new, implemented = action_cards.play_action_card(
            state, pax_registry, "p1", "confusing", {"player": "none"}
        )
    finally:
        rules_hooks.bind_registry(None)
    assert implemented
    assert new.agenda is not None and new.agenda.pending_outcome == "p1"
    keys = {effect.key for effect in new.active_effects}
    assert reactions_agenda.OUTCOME_CHANGED not in keys
    # p1 already is the top voter: no role_declared fact for a treatment that changes nothing.
    assert agenda_tally.ROLE_EFFECT not in keys


# ============================================================ T-0365: W3-AC-1 ruling points


def _row(state: GameState, registry: StaticDataRegistry, player: str, card: str) -> dict[str, Any]:
    return next(
        r for r in action_cards.playability(state, registry, player)
        if r["card_id"] == card
    )


@pax_ruling("C_action_cards/action-cards/2")
def test_pax_deck_replaces_official_cards_in_place(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    """The PAX deck keeps the official deck's canonical ids and counts: each replaced
    official card appears exactly as often as in the official deck (never beside its PAX
    version), and every other official action card is still there."""
    from collections import Counter

    official = Counter(variants.game_deck_ids(registry, "action_card"))
    pax = Counter(variants.game_deck_ids(pax_registry, "action_card"))
    assert pax == official
    replaced = (
        "bribery", "confusing", "const_rider", "dh1", "dh2", "dh3", "dh4",
        "ghost_squad", "hack", "overrule", "salvage", "tactical",
    )
    for card in replaced:
        assert pax[card] == official[card] >= 1, f"{card} dealt beside its PAX version"
    assert not [card for card in pax if card.startswith("bsp_")]


@pax_ruling("C_action_cards/action-cards/1")
def test_pax_bribery_runs_no_official_effect(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    """Same setup, same spend: the official Bribery adds 1 vote per trade good, the PAX
    Bribery adds 2 - the official effect never runs in a PAX game."""
    for reg, expected in ((registry, 4), (pax_registry, 6)):
        state = _bribery_setup(_tactical_state(1), reg)
        rules_hooks.bind_registry(reg)
        try:
            new, implemented = action_cards.play_action_card(
                state, reg, "p2", "bribery", {"trade_goods": 2}
            )
        finally:
            rules_hooks.bind_registry(None)
        assert implemented
        assert new.agenda is not None
        assert agenda_phase.totals(new.agenda).get("for", 0) == expected


@pax_ruling("C_action_cards/bribery/3")
def test_pax_bribery_comes_before_outcome_changing_cards(
    pax_registry: StaticDataRegistry,
) -> None:
    """Bribery is legal before Hack Election / Confusing Legal Text change the outcome,
    and no longer playable once either of them has."""
    # After Hack Election changed the outcome (the last voter has just cast votes).
    state = _hack_vote_state(
        _tactical_state(1),
        votes={"p1": ("p1", 2), "p2": ("p2", 5)},
        step=AgendaStep.COUNTED,
        pending="p2",
    )
    state.players["p2"].private.action_cards = ["bribery"]
    state.players["p2"].trade_goods = 2
    rules_hooks.bind_registry(pax_registry)
    try:
        assert _row(state, pax_registry, "p2", "bribery")["playable"]
        hacked, _ = action_cards.play_action_card(
            state, pax_registry, "p1", "hack", {"outcome": "p3"}
        )
        assert not _row(hacked, pax_registry, "p2", "bribery")["playable"]
        with pytest.raises(ValueError):
            action_cards.play_action_card(
                hacked, pax_registry, "p2", "bribery", {"trade_goods": 1}
            )
    finally:
        rules_hooks.bind_registry(None)
    # After Confusing Legal Text handed the election to another player.
    state = _counted_agenda(
        ELECT, "player", ["p1", "p2", "p3"],
        {"p1": ("p1", 5), "p2": ("p2", 2), "p3": ("p3", 1)}, "p1",
    )
    state.decks.content_set = variants.PAX
    state.players["p1"].private.action_cards = ["confusing"]
    state.players["p3"].trade_goods = 2
    state.players["p3"].private.action_cards = ["bribery"]
    rules_hooks.bind_registry(pax_registry)
    try:
        assert _row(state, pax_registry, "p3", "bribery")["playable"]
        changed, _ = action_cards.play_action_card(
            state, pax_registry, "p1", "confusing", {"player": "p2"}
        )
        assert not _row(changed, pax_registry, "p3", "bribery")["playable"]
    finally:
        rules_hooks.bind_registry(None)


@pax_ruling("C_action_cards/bribery/4")
def test_pax_bribery_tie_goes_to_the_speaker(pax_registry: StaticDataRegistry) -> None:
    """Bribery's added votes tie the tally: the speaker (p2) decides the tied outcome,
    and only the speaker may decide it."""
    state = _counted_agenda(
        LAW, "for_against", ["for", "against"],
        {"p1": ("against", 4), "p2": ("for", 2)}, "against",
    )
    state.decks.content_set = variants.PAX
    state.players["p2"].private.action_cards = ["bribery"]
    state.players["p2"].trade_goods = 3
    rules_hooks.bind_registry(pax_registry)
    try:
        new, implemented = action_cards.play_action_card(
            state, pax_registry, "p2", "bribery", {"trade_goods": 1}
        )
        assert implemented
        assert new.agenda is not None
        assert agenda_phase.totals(new.agenda) == {"for": 4, "against": 4}
        assert new.agenda.step is AgendaStep.TIEBREAK
        assert new.agenda.tied == ["for", "against"]
        with pytest.raises(ValueError):
            agenda_phase.decide_tie(new, pax_registry, "p1", "for")
        decided = agenda_phase.decide_tie(new, pax_registry, "p2", "for")
        assert decided.agenda is not None
        assert decided.agenda.pending_outcome == "for"
        decided = agenda_phase.confirm_outcome(decided, pax_registry, "p2")
    finally:
        rules_hooks.bind_registry(None)
    assert decided.agenda is not None
    assert decided.agenda.resolved_outcome == "for"


@pax_ruling("C_action_cards/bribery/5")
def test_pax_bribery_blocked_by_representative_government(
    pax_registry: StaticDataRegistry,
) -> None:
    """Representative Government "For" forbids additional votes, so PAX Bribery (which
    only adds votes) cannot be played while the law stands."""
    state = _bribery_setup(_tactical_state(1), pax_registry)
    state.decks.agenda_laws = {"rep_govt": "for"}
    state.players["p2"].trade_goods = 3
    rules_hooks.bind_registry(pax_registry)
    try:
        assert agenda_phase.votes_by_planet_count(state, "p2")
        row = _row(state, pax_registry, "p2", "bribery")
        assert not row["playable"], row
        # "no open window" is the generic reason when Representative Government filters
        # Bribery's window out, so the play path cannot surface the law's own message.
        with pytest.raises(ValueError, match="no open window"):
            action_cards.play_action_card(
                state, pax_registry, "p2", "bribery", {"trade_goods": 1}
            )
        from src.core.hooks import reactions_agenda

        with pytest.raises(ValueError, match="Representative Government"):
            reactions_agenda.bribery(state, pax_registry, "p2", {"trade_goods": 1})
    finally:
        rules_hooks.bind_registry(None)
    assert state.players["p2"].trade_goods == 3


@pax_ruling("C_action_cards/confusing-legal-text/1")
def test_pax_confusing_predictions_resolve_against_new_elected(
    pax_registry: StaticDataRegistry,
) -> None:
    """Predictions name the elected player: after Confusing Legal Text hands the election
    from p1 to p2, riders that predicted p2 settle as correct and the outcome is p2."""
    state = _rider_setup(_tactical_state(1), pax_registry)
    assert state.agenda is not None
    # Turn the revealed law into an election of a player.
    state.agenda.agenda_id = ELECT
    state.agenda.kind = "player"
    state.agenda.outcomes = ["p1", "p2", "p3"]
    rules_hooks.bind_registry(pax_registry)
    try:
        for pid in ("p2", "p3"):
            state.players[pid].private.action_cards = ["trade_rider"]
            state, implemented = action_cards.play_action_card(
                state, pax_registry, pid, "trade_rider", {"outcome": "p2"}
            )
            assert implemented
        state.players["p1"].private.action_cards = ["confusing"]
        state = agenda_phase.cast_vote(
            state, pax_registry, "p1", "p1", [_rider_planet(state)]
        )
        assert state.agenda is not None and state.agenda.step is AgendaStep.COUNTED
        assert agenda_phase.elected_player(state) == "p1"
        state, implemented = action_cards.play_action_card(
            state, pax_registry, "p1", "confusing", {"player": "p2"}
        )
        assert implemented
        assert agenda_phase.elected_player(state) == "p2"
        done = agenda_phase.confirm_outcome(state, pax_registry, "p2")
    finally:
        rules_hooks.bind_registry(None)
    assert done.agenda is not None
    assert done.agenda.resolved_outcome == "p2"
    riders = {note["player"]: note for note in done.agenda.history[-1]["riders"]}
    assert riders["p2"]["correct"] is True
    assert riders["p3"]["correct"] is True


@pax_ruling("C_action_cards/confusing-legal-text/2")
def test_pax_confusing_after_additional_votes_before_hidden_reveal(
    pax_registry: StaticDataRegistry,
) -> None:
    """Confusing Legal Text is played after an effect that cast additional votes
    (Bribery) and while a hidden (covert) agenda is still concealed."""
    state = _counted_agenda(
        LAW, "for_against", ["for", "against"],
        {"p1": ("for", 1), "p2": ("for", 5)}, "for",
    )
    state.decks.content_set = variants.PAX
    assert state.agenda is not None
    state.agenda.covert_card = "secret"  # a hidden agenda, not yet revealed
    state.players["p1"].private.action_cards = ["confusing", "bribery"]
    state.players["p1"].trade_goods = 2
    rules_hooks.bind_registry(pax_registry)
    try:
        bribed, _ = action_cards.play_action_card(
            state, pax_registry, "p1", "bribery", {"trade_goods": 1}
        )
        assert _row(bribed, pax_registry, "p1", "confusing")["playable"]
        new, implemented = action_cards.play_action_card(
            bribed, pax_registry, "p1", "confusing", {}
        )
    finally:
        rules_hooks.bind_registry(None)
    assert implemented
    assert new.agenda is not None
    assert new.agenda.covert_card == "secret"  # still hidden: resolution has not run
    assert new.agenda.step is AgendaStep.COUNTED
    assert agenda_tally.top_voter(new, "for") == "p1"


@pax_ruling("C_action_cards/construction-rider/1")
def test_pax_construction_rider_then_another_rider(
    pax_registry: StaticDataRegistry,
) -> None:
    """After Construction Rider, another rider predicting a different outcome may be
    played: both predictions stand for the same agenda."""
    from src.core.hooks import reactions_agenda

    state = _rider_setup(_tactical_state(1), pax_registry)
    planet = _rider_planet(state)
    rules_hooks.bind_registry(pax_registry)
    try:
        state, implemented = action_cards.play_action_card(
            state, pax_registry, "p1", "const_rider",
            {"outcome": "for", "planet": planet, "structure": "pds"},
        )
        assert implemented
        state.players["p1"].private.action_cards = ["trade_rider"]
        assert _row(state, pax_registry, "p1", "trade_rider")["playable"]
        state, implemented = action_cards.play_action_card(
            state, pax_registry, "p1", "trade_rider", {"outcome": "against"}
        )
        assert implemented
        assert sorted(reactions_agenda.predictions(state, "p1")) == [
            ("const_rider", "for"), ("trade_rider", "against")
        ]
    finally:
        rules_hooks.bind_registry(None)


@pax_ruling("C_action_cards/construction-rider/2")
def test_pax_rider_resolves_after_the_agenda_effect(
    pax_registry: StaticDataRegistry,
) -> None:
    """With two correct riders queued, the agenda's own effect (the law recorded) is
    already resolved while neither rider reward has been paid; the rewards land only
    when the rider chooser settles them."""
    state = _rider_setup(_tactical_state(1), pax_registry)
    planet = _rider_planet(state)
    rules_hooks.bind_registry(pax_registry)
    try:
        state, _ = action_cards.play_action_card(
            state, pax_registry, "p1", "const_rider",
            {"outcome": "for", "planet": planet, "structure": "pds"},
        )
        state.players["p1"].private.action_cards = ["trade_rider"]
        state, _ = action_cards.play_action_card(
            state, pax_registry, "p1", "trade_rider", {"outcome": "for"}
        )
        p3_planet = next(
            p for p, owner in state.systems["101"].planet_owners.items() if owner == "p3"
        )
        state = agenda_phase.cast_vote(state, pax_registry, "p3", "for", [p3_planet])
        while state.agenda is not None and state.agenda.step is AgendaStep.VOTE:
            voter = agenda_phase.current_voter(state)
            if voter is None:
                break
            state = agenda_phase.abstain(state, pax_registry, voter)
        state = agenda_phase.confirm_outcome(state, pax_registry, "p2")
        assert state.agenda is not None and state.agenda.resolved_outcome == "for"
        assert state.decks.agenda_laws.get(LAW) == "for"  # the agenda effect ran
        assert agenda_phase.rider_chooser(state) == "p1"  # riders still pending
        assert "pds" not in state.systems["101"].planet_units.get(planet, {}).get("p1", {})
        assert state.players["p1"].trade_goods == 0
        options = agenda_phase.rider_options(state)
        state = agenda_phase.choose_rider(state, pax_registry, "p1", options[0].card)
        while (chooser := agenda_phase.rider_chooser(state)) is not None:
            opts = agenda_phase.rider_options(state)
            state = agenda_phase.choose_rider(state, pax_registry, chooser, opts[0].card)
    finally:
        rules_hooks.bind_registry(None)
    assert state.systems["101"].planet_units[planet]["p1"].get("pds") == 1
    assert state.players["p1"].trade_goods > 0


@pax_ruling("C_action_cards/construction-rider/3")
def test_pax_construction_rider_by_a_player_who_cannot_vote(
    pax_registry: StaticDataRegistry,
) -> None:
    """A player blocked from voting on this agenda (cannot vote) may still play
    Construction Rider."""
    state = _rider_setup(_tactical_state(1), pax_registry)
    planet = _rider_planet(state)
    agenda_phase.block_voter(state, pax_registry, "p1")
    assert state.agenda is not None and "p1" in state.agenda.blocked
    rules_hooks.bind_registry(pax_registry)
    try:
        assert _row(state, pax_registry, "p1", "const_rider")["playable"]
        new, implemented = action_cards.play_action_card(
            state, pax_registry, "p1", "const_rider",
            {"outcome": "for", "planet": planet, "structure": "pds"},
        )
    finally:
        rules_hooks.bind_registry(None)
    assert implemented


@pax_ruling("C_action_cards/construction-rider/6")
def test_pax_construction_rider_one_structure_within_placement_limits(
    pax_registry: StaticDataRegistry,
) -> None:
    """"1 structure" is 1 PDS or 1 space dock, limited by the chosen planet's placement
    rules: a planet with a dock offers no dock, a planet with 2 PDS offers no PDS."""
    from src.core.hooks import reactions_agenda

    state = _rider_setup(_tactical_state(1), pax_registry)
    planet = _rider_planet(state)
    system = state.systems["101"]
    rules_hooks.bind_registry(pax_registry)
    try:
        def offered() -> set[str]:
            fields = reactions_agenda._const_pax_inputs(state, pax_registry, "p1")  # noqa: SLF001
            field = fields[0]
            return {
                str(option["value"]["structure"])
                for option in field["options"]
                if option["value"]["planet"] == planet
            }

        system.planet_units[planet] = {"p1": {"spacedock": 1}}
        assert offered() == {"pds"}
        with pytest.raises(ValueError):
            reactions_agenda._const_pax_data(  # noqa: SLF001
                state, "p1", {"planet": planet, "structure": "spacedock"}
            )
        system.planet_units[planet] = {"p1": {"pds": 2}}
        assert offered() == {"spacedock"}
        with pytest.raises(ValueError):
            reactions_agenda._const_pax_data(  # noqa: SLF001
                state, "p1", {"planet": planet, "structure": "pds"}
            )
    finally:
        rules_hooks.bind_registry(None)


@pax_ruling("C_action_cards/construction-rider/7")
def test_pax_construction_rider_saar_dock_needs_a_controlled_planet(
    pax_registry: StaticDataRegistry,
) -> None:
    """The Saar may place the space dock in a system containing a planet they
    control - and their dock floats in that system's space area, not on the planet
    (``floating_structures.landing_zone``). A PDS still goes on a planet they
    control: no structure is offered on the other player's planet in the system."""
    from src.core import floating_structures
    from src.core.hooks import reactions_agenda

    state = _rider_setup(_tactical_state(1), pax_registry)
    state.players["p1"].faction = "saar"  # Clan of Saar
    planet = _rider_planet(state)
    system = state.systems["101"]
    other = next(p for p, owner in system.planet_owners.items() if owner == "p2")
    rules_hooks.bind_registry(pax_registry)
    try:
        fields = reactions_agenda._const_pax_inputs(state, pax_registry, "p1")  # noqa: SLF001
        options = fields[0]["options"]
        assert {o["value"]["planet"] for o in options} == {planet}
        structures = {o["value"]["structure"] for o in options}
        assert structures == {"pds", "spacedock"}
        assert other not in {o["value"]["planet"] for o in options}
        # The Saar dock floats: its landing zone is the space area of the system.
        assert floating_structures.floats(state, "p1", "spacedock")
        assert floating_structures.landing_zone(state, "p1", "spacedock", planet) == "space"
        data = reactions_agenda._const_pax_data(  # noqa: SLF001
            state, "p1", {"planet": planet, "structure": "spacedock"}
        )
        reactions_agenda._const_pax_reward(state, pax_registry, "p1", data, "for")  # noqa: SLF001
        assert system.space_units.get("p1") == {"spacedock": 1}
        assert floating_structures.floating_in(state, "p1", "101") == {"spacedock": 1}
        assert "spacedock" not in system.planet_units.get(planet, {}).get("p1", {})
        # A PDS, by contrast, goes on the controlled planet itself.
        data = reactions_agenda._const_pax_data(  # noqa: SLF001
            state, "p1", {"planet": planet, "structure": "pds"}
        )
        reactions_agenda._const_pax_reward(state, pax_registry, "p1", data, "for")  # noqa: SLF001
    finally:
        rules_hooks.bind_registry(None)
    assert system.planet_units[planet]["p1"] == {"pds": 1}


@pax_ruling("C_action_cards/direct-hit/1", "C_action_cards/direct-hit/2")
def test_pax_direct_hit_for_each_sustained_unit_in_combat(
    pax_registry: StaticDataRegistry,
) -> None:
    """In combat, a Direct Hit may be played for each unit that used SUSTAIN DAMAGE,
    and each card destroys 1 unit: two copies take two sustained dreadnoughts."""
    from tests.test_battle import _grid
    from tests.test_reactions_combat import _sustain_state

    rules_hooks.bind_registry(pax_registry)
    try:
        state = _sustain_state(_grid(), pax_registry, ["dh1", "dh2"], [])
        combat = state.active_combat
        assert combat is not None and combat.sustained_ships
        before = state.systems["000"].space_units["p2"]["dreadnought"]
        new, implemented = action_cards.play_action_card(
            state, pax_registry, "p1", "dh1", {"ship": "dreadnought"}
        )
        assert implemented
        assert new.systems["000"].space_units["p2"]["dreadnought"] == before - 1
        assert _row(new, pax_registry, "p1", "dh2")["playable"]
        new, implemented = action_cards.play_action_card(
            new, pax_registry, "p1", "dh2", {"ship": "dreadnought"}
        )
        assert implemented
        assert new.systems["000"].space_units["p2"]["dreadnought"] == before - 2
    finally:
        rules_hooks.bind_registry(None)


@pax_ruling("C_action_cards/direct-hit/3")
def test_pax_direct_hit_outside_combat_enforces_capacity_at_once(
    pax_registry: StaticDataRegistry,
) -> None:
    """Outside combat (Space Cannon), destroying a capacity ship that sustained damage
    removes the fighters above capacity at once - no capacity window is left open."""
    from tests.test_reactions_combat import _state as combat_state

    state = combat_state({"cruiser": 1}, {"carrier": 1, "fighter": 4}, hand1=["dh1"])
    state.decks.content_set = variants.PAX
    state.active_system = "000"
    state.systems["000"].damaged_units = {"space": {"p2": {"carrier": 1}}}
    state.sustain_trace = [{
        "player": "p2", "base_type": "carrier", "by": "p1",
        "position": "000", "zone": "space", "count": 1,
    }]
    rules_hooks.bind_registry(pax_registry)
    try:
        assert _row(state, pax_registry, "p1", "dh1")["playable"]
        new, implemented = action_cards.play_action_card(
            state, pax_registry, "p1", "dh1", {"ship": "carrier"}
        )
    finally:
        rules_hooks.bind_registry(None)
    assert implemented
    assert not new.systems["000"].space_units.get("p2")
    assert not new.pending_offers
    assert new.pending_window is None


@pax_ruling("C_action_cards/direct-hit/4")
def test_pax_sustain_decision_waits_for_direct_hit(
    pax_registry: StaticDataRegistry,
) -> None:
    """After an opponent sustains, they do not decide another SUSTAIN DAMAGE until the
    Direct Hit window is used: the assign turn sits with the card holder, and their
    assignment attempt is refused while the window is open."""
    from src.core import battle
    from tests.test_battle import _grid
    from tests.test_reactions_combat import _sustain_state

    grid = _grid()
    rules_hooks.bind_registry(pax_registry)
    try:
        state = _sustain_state(grid, pax_registry, ["dh1"], [])
        window = state.pending_window
        assert window is not None and window.current_responder == "p1"
        with pytest.raises(ValueError, match="turn to assign"):
            battle.assign_combat_hits(
                state, grid, pax_registry, "p2",
                sustain={"dreadnought": 1}, destroy={}, destroy_damaged={},
            )
        before = state.systems["000"].space_units["p2"]["dreadnought"]
        new, implemented = action_cards.play_action_card(
            state, pax_registry, "p1", "dh1", {"ship": "dreadnought"}
        )
        assert implemented
        assert new.systems["000"].space_units["p2"]["dreadnought"] == before - 1
    finally:
        rules_hooks.bind_registry(None)


def _ghost_row(state: GameState, registry: StaticDataRegistry) -> dict[str, Any]:
    return _row(state, registry, "p1", "ghost_squad")


@pax_ruling("C_action_cards/ghost-squad/1")
def test_pax_ghost_squad_after_commit_assignment(
    pax_registry: StaticDataRegistry,
) -> None:
    """Ghost Squad is not playable before the commit and becomes playable once the
    active player has assigned (committed) the ground forces to planets."""
    from src.core import invasion
    from tests.test_invasion import _grid
    from tests.test_invasion import _state as invasion_state

    rules_hooks.bind_registry(pax_registry)
    try:
        state = invasion.begin_invasion(
            invasion_state(
                {"p1": {"infantry": 2}}, {"maaluuk": {"p2": {"pds": 1}}},
                {"maaluuk": "p2"},
            ),
            _grid(), pax_registry,
        )
        state.decks.content_set = variants.PAX
        state.players["p2"].private.action_cards = ["ghost_squad"]
        assert not _row(state, pax_registry, "p2", "ghost_squad")["playable"]
        state = invasion.commit_ground_forces(
            state, pax_registry, {"maaluuk": {"infantry": 1}}
        )
        assert _row(state, pax_registry, "p2", "ghost_squad")["playable"]
    finally:
        rules_hooks.bind_registry(None)


@pax_ruling("C_action_cards/ghost-squad/2")
def test_pax_ghost_squad_answers_component_commit_not_placement(
    pax_registry: StaticDataRegistry,
) -> None:
    """Any commitment can be answered - the Yin hero's component invasion opens the
    window - but ground forces placed directly on a planet without committing them
    (the Colonial Redistribution path: placement, not commitment) do not."""
    from src.core import invasion

    # (a) A component (hero) commitment, through start_component_invasion.
    hero_state = _ghost_setup(_tactical_state(1), pax_registry)
    hero_state.invasion = None
    hero_state.systems["000"].planet_units["pl1"] = {
        "p1": {}, "p2": {"infantry": 3},
    }
    rules_hooks.bind_registry(pax_registry)
    try:
        invasion.start_component_invasion(
            hero_state, "p2", "leaders:yinhero",
            {"000": {"pl1": {"infantry": 3}}}, space_cannon_defense=False,
        )
        assert _ghost_row(hero_state, pax_registry)["playable"]
    finally:
        rules_hooks.bind_registry(None)
    # (b) Placement with no commitment at all: forces are put on the planet
    # directly (unit_ops.place_units, the Colonial Redistribution path) - no
    # commitment is fired, so no window opens and the card is not playable.
    from src.core import unit_ops
    from src.core.unit_ops import UnitCause

    placed = _ghost_setup(_tactical_state(1), pax_registry)
    placed.invasion = None
    system = placed.systems["000"]
    system.planet_units["pl1"] = {"p1": {}}
    unit_ops.place_units(placed, system, "pl1", "p2", "infantry", 2, UnitCause.PLACED)
    assert placed.invasion is None
    assert system.planet_units["pl1"]["p2"] == {"infantry": 2}
    assert not _ghost_row(placed, pax_registry)["playable"]


@pax_ruling("C_action_cards/ghost-squad/3")
def test_pax_ghost_squad_may_move_zero_ground_forces(
    pax_registry: StaticDataRegistry,
) -> None:
    """Zero ground forces may be moved: the play still resolves (the PAX infantry is
    placed) and nothing leaves its planet."""
    state = _ghost_setup(_tactical_state(1), pax_registry)
    rules_hooks.bind_registry(pax_registry)
    try:
        new, implemented = action_cards.play_action_card(
            state, pax_registry, "p1", "ghost_squad",
            {"units": [], "to_planet": "pl1"},
        )
    finally:
        rules_hooks.bind_registry(None)
    assert implemented
    units = new.systems["000"].planet_units
    assert units["pl1"]["p1"] == {"infantry": 1}  # the placed infantry, nothing moved in
    assert units["pl2"]["p1"] == {"infantry": 1}  # untouched


@pax_ruling("C_action_cards/ghost-squad/4")
def test_pax_ghost_squad_ul_cannot_move_a_hel_titan(
    pax_registry: StaticDataRegistry,
) -> None:
    """A Hel-Titan (the Ul PDS) is not offered as a movable ground force and cannot be
    moved by Ghost Squad."""
    state = _ghost_setup(_tactical_state(1), pax_registry)
    state.players["p1"].faction = "titans"
    state.systems["000"].planet_units["pl2"] = {"p1": {"pds": 1}}
    rules_hooks.bind_registry(pax_registry)
    try:
        inputs = rules_hooks.inputs_for("action_cards:ghost_squad")
        assert inputs is not None
        fields = inputs(state, pax_registry, "p1")
        unit_field = next(f for f in fields if f["key"] == "units")
        assert all(
            option["value"].get("base_type") != "pds"
            for option in unit_field["options"]
        )
        with pytest.raises(ValueError):
            action_cards.play_action_card(
                state, pax_registry, "p1", "ghost_squad",
                {
                    "units": [{"planet": "pl2", "base_type": "pds"}],
                    "to_planet": "pl1",
                },
            )
    finally:
        rules_hooks.bind_registry(None)


@pax_ruling("C_action_cards/ghost-squad/5")
def test_pax_ghost_squad_chooses_among_landed_planets(
    pax_registry: StaticDataRegistry,
) -> None:
    """When the landing hit several planets the holder controls, the holder chooses
    which landed-on planet receives the placed infantry."""
    state = _ghost_setup(_tactical_state(1), pax_registry)
    assert state.invasion is not None
    state.invasion.last_commit = {"pl1": {"infantry": 2}, "pl2": {"infantry": 1}}
    rules_hooks.bind_registry(pax_registry)
    try:
        inputs = rules_hooks.inputs_for("action_cards:ghost_squad")
        assert inputs is not None
        fields = inputs(state, pax_registry, "p1")
        choice = next(f for f in fields if f["key"] == "infantry_planet")
        assert {o["value"] for o in choice["options"]} == {"pl1", "pl2"}
        new, implemented = action_cards.play_action_card(
            state, pax_registry, "p1", "ghost_squad",
            {
                "infantry_planet": "pl2",
                "units": [{"planet": "pl2", "base_type": "infantry"}],
                "to_planet": "pl1",
            },
        )
    finally:
        rules_hooks.bind_registry(None)
    assert implemented
    units = new.systems["000"].planet_units
    # pl2 received the placed infantry (1 already there + 1 placed - 1 moved out = 1)
    # and pl1 received the moved infantry with no placement.
    assert units["pl1"]["p1"].get("infantry") == 1
    assert units["pl2"]["p1"].get("infantry") == 1
    rules_hooks.bind_registry(pax_registry)
    try:
        with pytest.raises(ValueError):
            action_cards.play_action_card(
                state, pax_registry, "p1", "ghost_squad",
                {"infantry_planet": "pl3", "units": [], "to_planet": "pl1"},
            )
    finally:
        rules_hooks.bind_registry(None)


@pax_ruling("C_action_cards/hack-election/5")
def test_pax_hack_election_options_exclude_the_voters_outcome(
    pax_registry: StaticDataRegistry,
) -> None:
    """P1: the form offers every outcome of the agenda except the one the voter chose."""
    state = _hack_vote_state(_tactical_state(1))
    rules_hooks.bind_registry(pax_registry)
    try:
        inputs = rules_hooks.inputs_for("action_cards:hack")
        assert inputs is not None
        fields = inputs(state, pax_registry, "p1")
        assert len(fields) == 1 and fields[0]["key"] == "outcome"
        assert {o["value"] for o in fields[0]["options"]} == {"p1", "p3"}
        with pytest.raises(ValueError):
            action_cards.play_action_card(
                state, pax_registry, "p1", "hack", {"outcome": "p2"}
            )
        with pytest.raises(ValueError):
            action_cards.play_action_card(
                state, pax_registry, "p1", "hack", {"outcome": "nope"}
            )
    finally:
        rules_hooks.bind_registry(None)


@pax_ruling("C_action_cards/hack-election/5")
def test_pax_hack_election_moves_all_votes_and_closes_the_window(
    pax_registry: StaticDataRegistry,
) -> None:
    """P1: all votes of that voter move; the after-cast window closes after the change."""
    state = _hack_vote_state(_tactical_state(1))
    rules_hooks.bind_registry(pax_registry)
    try:
        new, implemented = action_cards.play_action_card(
            state, pax_registry, "p1", "hack", {"outcome": "p3"}
        )
        assert implemented
        assert new.agenda is not None
        assert new.agenda.votes["p2"].outcome == "p3"
        assert new.agenda.votes["p2"].votes == 5
        assert agenda_phase.totals(new.agenda) == {"p1": 0, "p2": 0, "p3": 6}
        assert new.agenda.last_vote_by is None
        assert any(
            effect.key == "action_cards:legal_text:outcome_changed"
            for effect in new.active_effects
        )
        new.players["p1"].private.action_cards = ["hack"]
        assert not _row(new, pax_registry, "p1", "hack")["playable"]
    finally:
        rules_hooks.bind_registry(None)


@pax_ruling("C_action_cards/hack-election/6")
def test_pax_hack_election_moves_additional_votes(
    pax_registry: StaticDataRegistry,
) -> None:
    """P1: votes added on the agenda by other effects move with the voter's ballot."""
    state = _hack_vote_state(
        _tactical_state(1), votes={"p3": ("p3", 1), "p2": ("p2", 2)}
    )
    rules_hooks.bind_registry(pax_registry)
    try:
        state = agenda_phase.add_votes(state, pax_registry, "p2", 5)
        assert state.agenda is not None and state.agenda.votes["p2"].votes == 7
        new, implemented = action_cards.play_action_card(
            state, pax_registry, "p1", "hack", {"outcome": "p1"}
        )
    finally:
        rules_hooks.bind_registry(None)
    assert implemented
    assert new.agenda is not None
    assert (new.agenda.votes["p2"].outcome, new.agenda.votes["p2"].votes) == ("p1", 7)
    assert agenda_phase.totals(new.agenda) == {"p1": 7, "p2": 0, "p3": 1}


@pax_ruling("C_action_cards/hack-election/5")
def test_pax_hack_election_opens_the_after_votes_pause(
    pax_registry: StaticDataRegistry,
) -> None:
    """P1: the per-voter after-cast point pauses; the next ballot waits for it."""
    state = _hack_vote_state(_tactical_state(1))
    state.decks.content_set = variants.PAX
    rules_hooks.bind_registry(pax_registry)
    try:
        reaction_pause.sync(state, pax_registry, now=100.0)
        pause = state.reaction_pause
        assert pause is not None
        assert (pause.event, pause.moment) == ("agenda.votes_cast", "after")
        assert pause.label == "After votes are cast"
        assert "p1" in pause.eligible
        voter = agenda_phase.current_voter(state)
        assert voter == "p1"
        with pytest.raises(ValueError, match="react"):
            agenda_phase.abstain(state, pax_registry, voter)
    finally:
        rules_hooks.bind_registry(None)


@pax_ruling("C_action_cards/hack-election/3")
def test_pax_hack_election_not_blocked_by_representative_government(
    pax_registry: StaticDataRegistry,
) -> None:
    """Representative Government does not block Hack Election: the card casts no
    additional votes, it only moves votes that were already cast."""
    state = _hack_vote_state(_tactical_state(1))
    state.decks.agenda_laws = {"rep_govt": "for"}
    rules_hooks.bind_registry(pax_registry)
    try:
        assert agenda_phase.votes_by_planet_count(state, "p1")
        assert _row(state, pax_registry, "p1", "hack")["playable"]
        new, implemented = action_cards.play_action_card(
            state, pax_registry, "p1", "hack", {"outcome": "p1"}
        )
    finally:
        rules_hooks.bind_registry(None)
    assert implemented
    assert new.agenda is not None
    assert new.agenda.votes["p2"].outcome == "p1"
    assert new.agenda.votes["p2"].votes == 5


@pax_ruling("C_action_cards/overrule/2")
def test_pax_overrule_chooses_one_of_the_previous_controllers_cards(
    pax_registry: StaticDataRegistry,
) -> None:
    """P2: the form lists that player's strategy cards (exhausted included) and nothing else."""
    state = _overrule_gain_state(
        _tactical_state(1), previous_cards=(2, 5), exhausted=(2,)
    )
    rules_hooks.bind_registry(pax_registry)
    try:
        assert _row(state, pax_registry, "p1", "overrule")["playable"]
        inputs = rules_hooks.inputs_for("action_cards:overrule")
        assert inputs is not None
        fields = inputs(state, pax_registry, "p1")
        assert len(fields) == 1 and fields[0]["key"] == "initiative"
        assert {o["value"] for o in fields[0]["options"]} == {2, 5}
        with pytest.raises(ValueError):
            action_cards.play_action_card(
                state, pax_registry, "p1", "overrule", {"initiative": 1}
            )
        # Card 2 is exhausted for p2, yet may be chosen; its state does not change.
        new, implemented = action_cards.play_action_card(
            state, pax_registry, "p1", "overrule", {"initiative": 2}
        )
        assert implemented and new.pending_window is not None
        assert new.pending_window.context["initiative"] == 2
        done = strategic_action.resolve_secondary(
            new, pax_registry, "p1", execute=True, payload={"planets": []}
        )
    finally:
        rules_hooks.bind_registry(None)
    assert done.players["p2"].strategy_cards == [2, 5]
    assert done.players["p2"].exhausted_strategy_cards == [2]


@pax_ruling("C_action_cards/overrule/4")
def test_pax_overrule_trigger_and_limits(pax_registry: StaticDataRegistry) -> None:
    """P2: previous controller must hold a card; one play per planet gained."""
    rules_hooks.bind_registry(pax_registry)
    try:
        no_card = _overrule_gain_state(_tactical_state(1), previous_cards=())
        assert not _row(no_card, pax_registry, "p1", "overrule")["playable"]
        with pytest.raises(ValueError):
            action_cards.play_action_card(
                no_card, pax_registry, "p1", "overrule", {"initiative": 5}
            )
        free_planet = _overrule_gain_state(_tactical_state(1), previous=None)
        assert not _row(free_planet, pax_registry, "p1", "overrule")["playable"]
        own_gain = _overrule_gain_state(_tactical_state(1), previous="p1")
        assert not _row(own_gain, pax_registry, "p1", "overrule")["playable"]
        twice = _overrule_gain_state(
            _tactical_state(1),
            hand=("overrule", "overrule"),
            home_for_previous=True,
        )
        played, implemented = action_cards.play_action_card(
            twice, pax_registry, "p1", "overrule", {"initiative": 5}
        )
        assert implemented and played.pending_strategy is not None
        assert not _row(played, pax_registry, "p1", "overrule")["playable"]
        with pytest.raises(ValueError):
            action_cards.play_action_card(
                played, pax_registry, "p1", "overrule", {"initiative": 5}
            )
    finally:
        rules_hooks.bind_registry(None)


@pax_ruling("C_action_cards/overrule/5")
def test_pax_overrule_exhausted_card_works_and_stays_exhausted(
    pax_registry: StaticDataRegistry,
) -> None:
    """P2: an exhausted strategy card works and its exhausted state does not change."""
    state = _overrule_gain_state(_tactical_state(1), previous_cards=(5,), exhausted=(5,))
    state.players["p1"].strategic_cc = 0
    rules_hooks.bind_registry(pax_registry)
    try:
        inputs = rules_hooks.inputs_for("action_cards:overrule")
        assert inputs is not None
        offered = {o["value"] for o in inputs(state, pax_registry, "p1")[0]["options"]}
        assert offered == {5}
        new, implemented = action_cards.play_action_card(
            state, pax_registry, "p1", "overrule", {"initiative": 5}
        )
        assert implemented and new.pending_window is not None
        done = strategic_action.resolve_secondary(
            new, pax_registry, "p1", execute=True, payload={}
        )
    finally:
        rules_hooks.bind_registry(None)
    assert done.players["p2"].strategy_cards == [5]
    assert done.players["p2"].exhausted_strategy_cards == [5]
    assert done.players["p1"].commodities == 2
    assert done.players["p1"].strategic_cc == 0


@pax_ruling("C_action_cards/overrule/3")
def test_pax_overrule_secondary_without_token_and_home_primary(
    pax_registry: StaticDataRegistry,
) -> None:
    """P2: non-home planet -> secondary with no command token (other costs apply);
    planet in the previous controller's home system -> primary alone, no secondary."""
    state = _overrule_gain_state(_tactical_state(1), previous_cards=(5,), exhausted=(5,))
    state.players["p1"].strategic_cc = 0  # an empty pool still resolves the free secondary
    rules_hooks.bind_registry(pax_registry)
    try:
        opened, implemented = action_cards.play_action_card(
            state, pax_registry, "p1", "overrule", {"initiative": 5}
        )
        assert implemented
        window = opened.pending_window
        assert window is not None and window.window_type is WindowType.STRATEGY_SECONDARY
        assert "p1" in str(window.context.get("no_cost", ""))
        assert "action_cards:overrule" in str(window.context.get("no_cost_why", ""))
        assert strategic_action.secondary_pass_forbidden(opened, "p1", pax_registry)
        with pytest.raises(ValueError, match="must resolve"):
            strategic_action.resolve_secondary(
                opened, pax_registry, "p1", execute=False
            )
        done = strategic_action.resolve_secondary(
            opened, pax_registry, "p1", execute=True, payload={}
        )
        assert done.players["p1"].strategic_cc == 0
        assert done.players["p1"].commodities == 2
        assert done.pending_window is None
        # The planet is in p1's home system, not in the previous controller's -> secondary.
        elsewhere = _overrule_gain_state(
            _tactical_state(1), previous_cards=(5,), exhausted=(5,)
        )
        elsewhere.players["p1"].home_position = "000"
        still_secondary, _ = action_cards.play_action_card(
            elsewhere, pax_registry, "p1", "overrule", {"initiative": 5}
        )
        assert still_secondary.pending_strategy is None
        assert still_secondary.pending_window is not None

        home = _overrule_gain_state(
            _tactical_state(1),
            home_for_previous=True,
            previous_cards=(5,),
            exhausted=(5,),
        )
        primary, implemented = action_cards.play_action_card(
            home, pax_registry, "p1", "overrule", {"initiative": 5}
        )
        assert implemented and primary.pending_strategy is not None
        assert primary.pending_strategy.initiative == 5
        assert primary.pending_strategy.owner_id == "p1"
        assert primary.pending_strategy.no_secondary is True
        assert primary.pending_strategy.secondary_players is None
        assert primary.pending_window is None
        assert not [o for o in primary.pending_offers if o.player_id in ("p2", "p3")]
        finished = strategic_action.submit_primary_step(
            primary, pax_registry, "p1", {"players": []}
        )
    finally:
        rules_hooks.bind_registry(None)
    assert finished.pending_strategy is None
    assert finished.pending_window is None
    assert finished.players["p1"].trade_goods == 3
    assert finished.players["p2"].strategy_cards == [5]
    assert finished.players["p2"].exhausted_strategy_cards == [5]
    assert finished.players["p1"].exhausted_strategy_cards == []


@pax_ruling(
    "C_action_cards/salvage/1",
    "C_action_cards/salvage/2",
    "C_action_cards/salvage/3",
)
def test_pax_salvage_captures_only_this_steps_losses(
    pax_registry: StaticDataRegistry,
) -> None:
    """At the Assign Hits pause of a space combat, Salvage captures only the opponent
    ships destroyed in that step: a fighter becomes a token (no trade good), a
    destroyer becomes a captured unit and 1 trade good, and a ship not destroyed in
    the step is not captured."""
    from tests.pax_kit import bound_registry
    from tests.test_pax_capture import _play_salvage, _salvage_state

    # A fighter destroyed in this step: token, no trade good; the destroyer standing
    # beside it (not destroyed this step) is not captured.
    state = _salvage_state(1, {"destroyer": 1, "fighter": 1})
    state.decks.content_set = variants.PAX
    with bound_registry(pax_registry):
        after = _play_salvage(state, pax_registry, "fighter")
    assert after.players["p1"].captured_tokens == {"fighter": 1}
    assert after.players["p1"].captured_units == {}
    assert after.players["p1"].trade_goods == 0
    assert after.systems["101"].space_units["p2"].get("destroyer") == 1
    # A non-fighter destroyed in this step: captured unit and 1 trade good.
    state = _salvage_state(1, {"destroyer": 1})
    state.decks.content_set = variants.PAX
    with bound_registry(pax_registry):
        after = _play_salvage(state, pax_registry, "destroyer")
    assert after.players["p1"].captured_units.get("p2", {}).get("destroyer") == 1
    assert after.players["p1"].trade_goods == 1


@pax_ruling("C_action_cards/salvage/4")
def test_pax_salvage_with_nothing_to_capture(pax_registry: StaticDataRegistry) -> None:
    """Salvage may be played at the Assign Hits step while there is nothing to
    capture; it then has no effect."""
    from tests.pax_kit import bound_registry
    from tests.test_pax_capture import _salvage_state

    state = _salvage_state(1, {"destroyer": 1})
    state.decks.content_set = variants.PAX
    assert state.active_combat is not None
    state.active_combat.pending_hits = {}
    with bound_registry(pax_registry):
        assert _row(state, pax_registry, "p1", "salvage")["playable"]
        after, implemented = action_cards.play_action_card(
            state, pax_registry, "p1", "salvage"
        )
    assert implemented
    assert after.players["p1"].captured_units == {}
    assert after.players["p1"].captured_tokens == {}
    assert after.players["p1"].trade_goods == 0
    assert after.systems["101"].space_units["p2"].get("destroyer") == 1


# ============================================================ T-0366: W3-AC-2 ruling points


def _two_hit_seed() -> int:
    """A seed whose first TWO d10s (one ``roll_dice`` call) both hit on 5."""
    import random

    for seed in range(1, 600):
        rng = random.Random(f"{seed}:0")
        if rng.randint(1, 10) >= 5 and rng.randint(1, 10) >= 5:
            return seed
    raise AssertionError("no seed gives two bombardment hits")


@pax_ruling("C_action_cards/tactical-bombardment/1")
def test_pax_tactical_bombardment_needs_a_bombardment_unit(
    pax_registry: StaticDataRegistry,
) -> None:
    """At least 1 unit with BOMBARDMENT is needed to play and to resolve the card: a
    cruiser (no BOMBARDMENT) in the system, and a dreadnought only in a system that is
    neither the chosen one nor next to it, both leave the card unplayable and the play
    itself is refused (nothing rolled, nothing exhausted)."""
    no_bombardment = _tactical_state(_tactical_hit_seed())
    no_bombardment.systems["000"].space_units = {"p1": {"cruiser": 1}}
    far_only = _tactical_state(_tactical_hit_seed())
    far_only.systems["000"].space_units = {}
    far_only.systems["202"] = SystemState(
        position="202", system_id="20", space_units={"p1": {"dreadnought": 1}},
    )
    for state in (no_bombardment, far_only):
        rules_hooks.bind_registry(pax_registry)
        try:
            row = _row(state, pax_registry, "p1", "tactical")
            assert not row["playable"], row
            assert row["reason"]
            with pytest.raises(ValueError):
                action_cards.play_action_card(
                    state, pax_registry, "p1", "tactical", {"position": "000"}
                )
        finally:
            rules_hooks.bind_registry(None)
        assert state.players["p2"].exhausted_planets == []
        assert state.table_roll is None


@pax_ruling("C_action_cards/tactical-bombardment/2")
def test_pax_tactical_bombardment_system_and_dice_from_both_places(
    pax_registry: StaticDataRegistry,
) -> None:
    """The chosen system needs another player's READY planet and BOMBARDMENT units in
    it or next to it, and the dice come from both places: a dreadnought in the system
    and one next to it roll 2 dice. An exhausted-only planet of another player and the
    card player's own ready planet alone make the system illegal."""
    state = _tactical_state(_two_hit_seed())
    state.systems["101"] = SystemState(
        position="101", system_id="20", space_units={"p1": {"dreadnought": 1}},
    )
    rules_hooks.bind_registry(pax_registry)
    try:
        assert _row(state, pax_registry, "p1", "tactical")["playable"]
        new, implemented = action_cards.play_action_card(
            state, pax_registry, "p1", "tactical", {"position": "000"}
        )
    finally:
        rules_hooks.bind_registry(None)
    assert implemented
    assert new.table_roll is not None
    assert len(new.table_roll["dice"]) == 2, "one die from each place (in + adjacent)"
    assert new.table_roll["hits"] == 1, "2 hits capped by the 1 ready planet"
    assert new.players["p2"].exhausted_planets == ["pl"]

    exhausted_only = _tactical_state(1)
    exhausted_only.players["p2"].exhausted_planets = ["pl"]
    own_only = _tactical_state(1)
    own_only.systems["000"].planet_owners = {"pl": "p1"}
    own_only.systems["000"].planet_units = {"pl": {"p1": {"infantry": 1}}}
    for ineligible in (exhausted_only, own_only):
        rules_hooks.bind_registry(pax_registry)
        try:
            assert not _row(ineligible, pax_registry, "p1", "tactical")["playable"]
            with pytest.raises(ValueError):
                action_cards.play_action_card(
                    ineligible, pax_registry, "p1", "tactical", {"position": "000"}
                )
        finally:
            rules_hooks.bind_registry(None)


@pax_ruling("C_action_cards/tactical-bombardment/4")
def test_pax_tactical_bombardment_no_capacity_or_fleet_pool_check(
    pax_registry: StaticDataRegistry,
) -> None:
    """No capacity / fleet-pool check follows the card, because it destroys nothing:
    p2's fleet in the bombarded system is already over capacity (carrier + 6 fighters,
    0 fleet tokens) before the play, yet after the hit exhausts the planet every unit
    stands, the overload is unchanged and no capacity window opens."""
    from src.core.capacity import capacity_report

    state = _tactical_state(_tactical_hit_seed())
    system = state.systems["000"]
    system.space_units["p2"] = {"carrier": 1, "fighter": 6}
    state.players["p2"].fleet_cc = 0
    rules_hooks.bind_registry(pax_registry)
    try:
        before = capacity_report(state, pax_registry, "000", "p2")
        excess_before = before.excess_for(before.cargo)
        assert excess_before > 0, "the setup really is over capacity"
        new, implemented = action_cards.play_action_card(
            state, pax_registry, "p1", "tactical", {"position": "000"}
        )
        after = capacity_report(new, pax_registry, "000", "p2")
    finally:
        rules_hooks.bind_registry(None)
    assert implemented
    assert new.players["p2"].exhausted_planets == ["pl"]
    assert new.systems["000"].space_units["p2"] == {"carrier": 1, "fighter": 6}
    assert new.systems["000"].planet_units == {"pl": {"p2": {"infantry": 1}}}
    assert new.players["p2"].fleet_cc == 0
    assert after.excess_for(after.cargo) == excess_before
    assert new.pending_window is None
    assert not new.pending_offers


@pax_ruling("C_action_cards/tactical-bombardment/6")
def test_pax_tactical_bombardment_bunker_ignored_assail_applies(
    pax_registry: StaticDataRegistry,
) -> None:
    """Bunker's -4 does not apply (it works only during an invasion, against the
    controller's own planets), while Assail's +1 does apply to the puppeted player's
    planets: with Bunker's hook live (-4 through the invasion modifier point) a raw 5
    still hits p3, and a raw 4 hits only the puppeted p2 (4 + 1 from Assail)."""
    from src.core import active_effects

    # Assail half: raw 4 misses without the +1, hits the puppeted p2's planet only.
    state = _tactical_mixed_owner_state(_die_seed(4))
    rules_hooks.bind_registry(pax_registry)
    try:
        new, _implemented = action_cards.play_action_card(
            state, pax_registry, "p1", "tactical", {"position": "000"}
        )
    finally:
        rules_hooks.bind_registry(None)
    assert new.table_roll is not None and new.table_roll["hits"] == 1
    assert new.players["p2"].exhausted_planets == ["pl"]
    assert new.players["p3"].exhausted_planets == []

    # Bunker half: p3's Bunker effect is live through the invasion modifier point,
    # yet the card's dice read p3 at +0 (not -4): a raw 5 hits p3's planet too.
    state = _tactical_mixed_owner_state(_die_seed(5))
    active_effects.add_effect(
        state, "action_cards:bunker", Duration.INVASION, owner="p3",
    )
    rules_hooks.bind_registry(pax_registry)
    try:
        assert rules_hooks.modify(
            rules_hooks.POINT_BOMBARDMENT_ROLL_MODIFIER, state, "p3", 0,
            {"planet": "pl3"},
        ) == -4, "Bunker's hook is live in this setup"
        new, _implemented = action_cards.play_action_card(
            state, pax_registry, "p1", "tactical", {"position": "000"}
        )
        assert new.table_roll is not None
        assert new.table_roll["hits"] == 2, "raw 5 hits p2 (+1) and p3 (+0, no Bunker)"
        assert "p2 +1" in new.table_roll["summary"]
        assert "p3 +0" in new.table_roll["summary"], "Bunker's -4 never entered the roll"
        # One hit per owner and one ready planet each: the single legal assignment
        # (pl + pl3) is applied without an offer.
        assert not [o for o in new.pending_offers if o.player_id == "p1"]
    finally:
        rules_hooks.bind_registry(None)
    assert new.players["p2"].exhausted_planets == ["pl"]
    assert new.players["p3"].exhausted_planets == ["pl3"]


@pax_ruling("C_action_cards/tactical-bombardment/3", "C_action_cards/tactical-bombardment/5")
def test_pax_tactical_bombardment_card_player_choice_is_binding(
    pax_registry: StaticDataRegistry,
) -> None:
    """User decision 2026-12-12: each hit exhausts 1 ready planet of another player and
    the player of the card chooses which planets. That choice is binding: p1 assigns the
    hit to pl2 (the non-default planet), and the owner p2 exhausts exactly pl2, choosing
    nothing (no owner offer)."""
    state = _tactical_two_planets(_tactical_hit_seed())
    rules_hooks.bind_registry(pax_registry)
    try:
        new, _implemented = action_cards.play_action_card(
            state, pax_registry, "p1", "tactical", {"position": "000"}
        )
        assign = [o for o in new.pending_offers if o.player_id == "p1"]
        assert assign, "the card's player assigns each hit"
        done = triggers.accept_offer(new, "p1", assign[0].id, {"planets": ["pl2"]})
        assert not [o for o in done.pending_offers if o.player_id == "p2"], (
            "the owner gets no choice"
        )
    finally:
        rules_hooks.bind_registry(None)
    assert done.players["p2"].exhausted_planets == ["pl2"], "exactly the assigned planet"
    assert all(e.key != "action_cards:tactical_pick" for e in done.active_effects)

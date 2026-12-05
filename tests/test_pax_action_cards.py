"""PAX action cards and plot cards (T-0115, R67 §67.8 point 7, R53/R62).

One :class:`~tests.pax_kit.PaxCardCase` per card: the same setup and act run once in an official
game and once in a PAX game (the kit checks the official game is untouched, the PAX card is
registered, the status is ``coded`` / ``partial`` and the result differs). Direct Hit has one case
(all four copies share the effect); the four plot cards of this ticket are cases too.

Clauses with no engine consumer yet are declared ``partial`` (``rules_hooks.declare_partial``)
and listed in the ticket's ``## Result``: Confusing Legal Text's proponent/dissenter reading and
Assail's flagship ability copy.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

import pytest

from src.core import (
    action_cards,
    agenda_phase,
    plots,
    reaction_cards,
    rules_hooks,
    strategic_action,
    triggers,
    variants,
)
from src.core.game_events import GameEvent, Moment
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
)
from src.core.hooks.factions import firmament as fm
from src.core.planet_stats import influence_of
from src.core.registry import StaticDataRegistry
from src.core.strategy_cards.common import placeable_structures
from tests.pax_kit import PaxCardCase, PaxGame, PaxRun, run_pax_case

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
        # The elected-player clause is the same in both texts; the PAX proponent/dissenter
        # reading is not automated (status ``partial``).
        same_in_both=True,
        partial=True,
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


def _rider_act(game: PaxGame) -> GameState:
    state = game.state
    planet = _rider_planet(state)
    state = _play(
        game, "p1", "const_rider",
        {"outcome": "for", "planet": planet, "structure": "pds"},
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


def _hack_setup(state: GameState, _registry: StaticDataRegistry) -> GameState:
    built = _carry(state, _counted_agenda(
        ELECT, "player", ["p1", "p2", "p3"],
        {"p1": ("p1", 2), "p2": ("p2", 5), "p3": ("p3", 1)}, "p2",
    ))
    built.players["p1"].private.action_cards = ["hack"]
    return built


def _hack_outcome(run: PaxRun) -> str | None:
    agenda = run.after.agenda
    return agenda.pending_outcome if agenda is not None else None


def _hack_case() -> PaxCardCase:
    return PaxCardCase(
        component_key="action_cards:hack",
        setup=_hack_setup,
        act=lambda game: _play(game, "p1", "hack", {"first": "p2", "second": "p3"}),
        label="action-card:hack",
        expect_official=lambda run: _check(
            _hack_outcome(run) == "p2",
            "official Hack Election votes last only (no switch at the tally)",
        ),
        expect_pax=lambda run: _check(
            _hack_outcome(run) == "p3",
            "PAX Hack Election switches 5 and 1 votes: p3 is ahead",
        ),
        outcome=_hack_outcome,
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


def _overrule_setup(source: GameState, _registry: StaticDataRegistry) -> GameState:
    state = GameState(
        phase=Phase.ACTION,
        active_player_id="p1",
        seating_order=["p1", "p2", "p3"],
        players=_players("p1", "p2", "p3"),
    )
    state.players["p1"].strategy_cards = [1]
    state.players["p1"].exhausted_strategy_cards = [1]  # chosen AND exhausted
    state.players["p2"].strategy_cards = [2]
    state.players["p3"].strategy_cards = [3]
    state.players["p1"].victory_points = 5
    state.players["p2"].victory_points = 3
    state.players["p3"].victory_points = 2
    state.players["p1"].private.action_cards = ["overrule"]
    return _carry(source, state)


def _overrule_tokens(run: PaxRun) -> int:
    player = run.after.players["p1"]
    return player.tactical_cc + player.fleet_cc + player.strategic_cc


def _overrule_act(game: PaxGame) -> GameState:
    state = _play(game, "p1", "overrule", {"initiative": 1})
    if state is game.state:
        return state
    if state.pending_strategy is not None:
        state = strategic_action.submit_primary_step(
            state, game.registry, "p1", {"planets": [], "trade_goods": 0}
        )
        state = strategic_action.submit_primary_step(
            state, game.registry, "p1", {"tactical": 1, "fleet": 1, "strategic": 1}
        )
    return state


def _overrule_case() -> PaxCardCase:
    return PaxCardCase(
        component_key="action_cards:overrule",
        setup=_overrule_setup,
        act=_overrule_act,
        label="action-card:overrule",
        expect_official=lambda run: _check(
            _overrule_tokens(run) == 8,
            "official Overrule: an exhausted strategy card is out of reach",
        ),
        expect_pax=lambda run: _check(
            _overrule_tokens(run) == 11,
            "PAX Overrule with the 2-VP lead: the primary of ANY card (3 tokens)",
        ),
        outcome=_overrule_tokens,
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
        partial=True,  # the flagship ability copy has no proxy (see the ticket's Result)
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
        # A plot with several control tokens resolves one borrowed strategic action (the rest of
        # the card is coded; the clause is declared partial).
        partial=True,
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
        ("hack", (GameEvent.AGENDA_OUTCOME_RESOLVED, Moment.DURING)),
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


def test_tactical_bombardment_hit_by_the_owner_choice(pax_registry: StaticDataRegistry) -> None:
    """A hit: the planet OWNER picks which planet is exhausted (user decision 2026-12-05)."""
    state = _tactical_hit_state()
    rules_hooks.bind_registry(pax_registry)
    try:
        new, _implemented = action_cards.play_action_card(
            state, pax_registry, "p1", "tactical", {"position": "000"}
        )
        offers = [o for o in new.pending_offers if o.player_id == "p2"]
        assert offers, "the planet owner assigns the hit"
        assert new.table_roll is not None and new.table_roll["kind"] == "tactical_bombardment"
        done = triggers.accept_offer(new, "p2", offers[0].id, {"planets": ["pl"]})
    finally:
        rules_hooks.bind_registry(None)
    assert "pl" in done.players["p2"].exhausted_planets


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


def test_overrule_pax_requires_the_vp_lead(pax_registry: StaticDataRegistry) -> None:
    state = _overrule_setup(_tactical_state(1), pax_registry)
    state.players["p1"].victory_points = 4  # only 1 ahead of p2
    rules_hooks.bind_registry(pax_registry)
    try:
        rows = action_cards.playability(state, pax_registry, "p1")
    finally:
        rules_hooks.bind_registry(None)
    row = next(r for r in rows if r["card_id"] == "overrule")
    assert not row["playable"]


def test_pax_hack_election_swaps_votes(pax_registry: StaticDataRegistry) -> None:
    state = _hack_setup(_tactical_state(1), pax_registry)
    rules_hooks.bind_registry(pax_registry)
    try:
        new, _implemented = action_cards.play_action_card(
            state, pax_registry, "p1", "hack", {"first": "p2", "second": "p3"}
        )
    finally:
        rules_hooks.bind_registry(None)
    agenda = new.agenda
    assert agenda is not None
    assert agenda.votes["p2"].votes == 1 and agenda.votes["p3"].votes == 5
    assert agenda.pending_outcome == "p3"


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
        offers = [o for o in new.pending_offers if o.player_id == "p2"]
        assert offers, "the hit is assigned by the planet's owner"
        done = triggers.accept_offer(new, "p2", offers[0].id, {"planets": ["pl"]})
    finally:
        rules_hooks.bind_registry(None)
    assert "pl" in done.players["p2"].exhausted_planets


def _tactical_hit_seed() -> int:
    import random

    for seed in range(1, 400):
        if random.Random(f"{seed}:0").randint(1, 10) >= 5:
            return seed
    raise AssertionError("no seed gives a bombardment hit")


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

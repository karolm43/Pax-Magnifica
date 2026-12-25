"""The Firmament / The Obsidian - every faction component (RULES.md 62.30), rulings F_firmament.

Scenarios through the real API: ``test_flows_firmament.py``.
"""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

import pytest

from src.core import (
    battle,
    board_graph,
    economy,
    elimination,
    fracture,
    leaders,
    objective_events,
    objective_progress,
    objectives,
    plots,
    promissory_notes,
    rules_hooks,
    space_cannon,
    status_phase,
    strategic_action,
    technology,
    triggers,
    visibility,
)
from src.core.combat import resolve_unit_variant
from src.core.game_events import GameEvent, Moment
from src.core.game_state import (
    ActiveCombat,
    GameState,
    Phase,
    PlayerState,
    StatusPhaseState,
    StatusStep,
    SystemState,
    TacticalStep,
)
from src.core.hex_grid import HexGrid
from src.core.hooks import promissory_generic
from src.core.hooks.factions import firmament as fm
from src.core.neutral import NEUTRAL_PLAYER_ID
from src.core.registry import StaticDataRegistry
from src.core.state_grid import grid_from_state
from tests.factions.completeness import missing_components
from tests.pax_kit import bound_registry
from tests.rulings import ruling
from tests.test_pax_ruling_coverage import pax_ruling

# Mecatol 18 (000), Lodor 26 (101), Vefut II 20 (102), Tar'mann 22 (103), Firmament home 96a (104),
# Jord 01 (105, p2), Wellon 19 (106, p3). Ring 1: 101..106 neighbours in a row, all touch 000.
MECATOL, LODOR, VEFUT, TARMANN, HOME, JORD, WELLON = (
    "000", "101", "102", "103", "104", "105", "106",
)


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    reg = StaticDataRegistry()
    rules_hooks.bind_registry(reg)
    return reg


@pytest.fixture(autouse=True)
def _bound(registry: StaticDataRegistry) -> Iterator[None]:
    rules_hooks.bind_registry(registry)
    previous = board_graph.grid_provider()
    board_graph.bind_grid_provider(None)
    yield
    board_graph.bind_grid_provider(previous)


def _state(registry: StaticDataRegistry, *, deal: bool = True) -> GameState:
    """p1 = Firmament (active, home 104), p2 = Sol (105), p3 = Hacan (Wellon, 106)."""
    p1 = PlayerState(player_id="p1", color="purple", faction="firmament", home_position=HOME,
                     controlled_planets=["cronos", "tallin"], strategy_cards=[4])
    p2 = PlayerState(player_id="p2", color="blue", faction="sol", home_position=JORD,
                     controlled_planets=["jord"], strategy_cards=[1])
    p3 = PlayerState(player_id="p3", color="green", faction="hacan", home_position=WELLON,
                     controlled_planets=["wellon"], strategy_cards=[2])
    tiles = {MECATOL: "18", LODOR: "26", VEFUT: "20", TARMANN: "22", HOME: "96a", JORD: "01",
             WELLON: "19"}
    systems = {p: SystemState(position=p, system_id=tile) for p, tile in tiles.items()}
    systems[HOME].planet_owners = {"cronos": "p1", "tallin": "p1"}
    systems[HOME].planet_units = {"cronos": {"p1": {"infantry": 1, "spacedock": 1}},
                                  "tallin": {"p1": {"infantry": 2}}}
    systems[HOME].space_units = {"p1": {"carrier": 1, "fighter": 3}}
    systems[JORD].planet_owners = {"jord": "p2"}
    systems[JORD].planet_units = {"jord": {"p2": {"infantry": 2}}}
    systems[WELLON].planet_owners = {"wellon": "p3"}
    systems[WELLON].planet_units = {"wellon": {"p3": {"infantry": 1}}}
    state = GameState(
        phase=Phase.ACTION, active_player_id="p1", speaker_id="p1",
        seating_order=["p1", "p2", "p3"], players={"p1": p1, "p2": p2, "p3": p3},
        systems=systems, round_number=2,
    )
    for player in state.players.values():
        player.cc_reinf = 8
    state.rng_seed = 7
    if deal:
        plots.deal_hand(state, registry, "p1")
    return state


def _offers(state: GameState, pid: str, label: str) -> list[Any]:
    return [o for o in triggers.offers_for(state, pid) if label in o.label]


def _inputs(state: GameState, offer: Any) -> list[dict[str, Any]]:
    hook = rules_hooks.hook_by_seq(offer.hook_seq)
    assert hook is not None and hook.inputs is not None
    return list(hook.inputs(state, rules_hooks.bound_registry(), offer.player_id, offer.ctx))


def _accept(state: GameState, pid: str, label: str, params: dict[str, Any] | None = None
            ) -> GameState:
    return triggers.accept_offer(state, pid, _offers(state, pid, label)[0].id, params)


def _options(inputs: list[dict[str, Any]], key: str) -> list[Any]:
    return [o["value"] for item in inputs if item["key"] == key for o in item["options"]]


def _effect(key: str, state: GameState, registry: StaticDataRegistry, pid: str,
            params: dict[str, Any]) -> GameState:
    work = state.clone()
    fn = rules_hooks.effect_for(key)
    assert fn is not None
    fn(work, registry, pid, params)
    return work


def _place(state: GameState, plot: str, token: str, owner: str = "p1") -> GameState:
    work = state.clone()
    plots.place(work, owner, plot, token)
    return work


def _flip(state: GameState, registry: StaticDataRegistry) -> GameState:
    return _effect(f"abilities:{fm.PUPPETS}", state, registry, "p1", {})


def _obsidian(registry: StaticDataRegistry, *placed: tuple[str, str]) -> GameState:
    """The Obsidian (p1) with revealed plots ``(plot, token owner)``."""
    state = _state(registry)
    for plot, token in placed or ((fm.EXTRACT, "p3"),):  # p3 owns no technology to extract
        plots.place(state, "p1", plot, token)
    flipped = _flip(state, registry)
    # Reveal decisions (Seethe / Extract) are tested on their own.
    flipped.pending_offers = []
    flipped.pending_window = None
    return flipped


def test_both_sides_have_every_component(registry: StaticDataRegistry) -> None:
    assert missing_components(registry, "firmament") == []
    assert missing_components(registry, "obsidian") == []


@ruling("abilities:nocturne#1")
def test_obsidian_cannot_be_chosen_at_setup(registry: StaticDataRegistry) -> None:
    assert registry.factions["firmament"].is_playable
    assert not registry.factions["obsidian"].is_playable


# ============================================================================== Plot cards


@ruling("F_firmament/o-plots-within-plots/4")
def test_plots_are_hidden_from_other_players(registry: StaticDataRegistry) -> None:
    state = _state(registry, deal=False)
    triggers.fire(state, GameEvent.FACTION_IN_PLAY, Moment.WHEN, subject="p1",
                  ctx={"player": "p1", "faction": "firmament"})
    assert sorted(state.players["p1"].private.plot_hand) == [
        "assail", "enervate", "extract", "seethe", "siphon"]
    placed = _place(state, fm.SEETHE, "p2")
    seen = visibility.project_for_viewer(placed, "p2")
    assert seen.players["p1"].private.plot_hand == []
    assert seen.players["p1"].private.plot_identities == {}
    assert seen.players["p1"].plots[0].plot is None  # a numbered seat only
    assert seen.players["p1"].plots[0].tokens == ["p2"]
    own = visibility.project_for_viewer(placed, "p1")
    assert own.players["p1"].private.plot_identities == {"1": fm.SEETHE}


@ruling("F_firmament/o-plots-within-plots/5", "F_firmament/o-plots-within-plots/6")
def test_plot_tokens_never_own_or_duplicate(registry: StaticDataRegistry) -> None:
    state = _state(registry)
    with pytest.raises(ValueError, match="own control token"):
        plots.place(state.clone(), "p1", fm.ASSAIL, "p1")
    placed = _place(state, fm.ASSAIL, "p2")
    with pytest.raises(ValueError, match="two of the same"):
        plots.add_token(placed.clone(), "p1", 1, "p2")
    plots.add_token(placed, "p1", 1, "p3")
    assert placed.players["p1"].plots[0].tokens == ["p2", "p3"]


@ruling("F_firmament/o-plots-within-plots/2")
def test_elimination_removes_tokens_and_returns_empty_plots(registry: StaticDataRegistry) -> None:
    state = _place(_place(_state(registry), fm.ASSAIL, "p2"), fm.SIPHON, "p3")
    plots.add_token(state, "p1", 2, "p2")
    elimination.eliminate(state, registry, "p2")
    cards = state.players["p1"].plots
    assert [(c.identifier, c.tokens) for c in cards] == [(2, ["p3"])]
    assert fm.ASSAIL in state.players["p1"].private.plot_hand


# ====================================================================== Plots Within Plots


def _scored_by_p2(state: GameState, objective: str) -> None:
    state.players["p2"].scored_secrets = [objective]


def _status(state: GameState) -> GameState:
    work = state.clone()
    work.phase = Phase.STATUS
    work.status = StatusPhaseState(step=StatusStep.SCORE_OBJECTIVES)
    return work


@ruling("abilities:plotsplots#1", "abilities:plotsplots#2", "abilities:plotsplots#3",
        "abilities:plotsplots#4")
def test_plots_within_plots_scores_another_players_secret(
    registry: StaticDataRegistry, monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(objectives, "evaluate", lambda *_a: (1, 1, True))
    state = _state(registry)
    _scored_by_p2(state, "mrm")
    state.players["p1"].private.secret_objectives = ["mtm"]
    state.players["p1"].scored_secrets = ["sai", "syc", "te"]  # at the secret limit
    work = _status(state)
    grid = grid_from_state(work, registry)
    assert objectives.foreign_secret_options(work, registry, "p1") == ["mrm"]
    work = status_phase.score_objective(work, registry, grid, "p1", "secret", "mtm")
    vps = work.players["p1"].victory_points
    # Neither the secret limit nor the one-secret-per-phase limit stops it (#3, #4).
    work = status_phase.score_objective(work, registry, grid, "p1", "plot", "mrm")
    assert work.players["p1"].victory_points == vps  # no victory point (#1)
    assert objectives.from_plots_scored(work, "p1", "mrm")
    work = _accept(work, "p1", "Place a plot card", {"plot": fm.EXTRACT})  # #2
    card = work.players["p1"].plots[0]
    assert card.tokens == ["p2"] and card.plot is None
    # RULES.md 64.5: the note names the pinned player's home, never the plot.
    placed = [n for n in work.ability_notes if n["detail"] == "places a plot card"]
    assert placed and placed[-1]["position"] == JORD
    assert work.players["p1"].private.plot_identities == {"1": fm.EXTRACT}
    with pytest.raises(ValueError, match="cannot score"):
        status_phase.score_objective(work, registry, grid, "p1", "plot", "mrm")


def test_plots_within_plots_scores_action_phase_secrets_by_claim(
    registry: StaticDataRegistry,
) -> None:
    state = _state(registry)
    _scored_by_p2(state, "btv")
    assert objective_events.offer_secret_if_held(state, "p1", "btv")
    assert objective_events.claimable(state, registry, "p1") == ["btv"]
    done = objective_events.claim(state, registry, "p1", "btv")
    assert done.players["p1"].victory_points == 0
    assert _offers(done, "p1", "Place a plot card")


@ruling("C_agendas/classified-document-leaks/8", "F_firmament/o-plots-within-plots/3")
def test_classified_document_leaks_on_a_plot_scored_secret(registry: StaticDataRegistry) -> None:
    state = _state(registry)
    _scored_by_p2(state, "mrm")
    state.objectives.plot_scored = {"mrm": ["p1"]}
    objectives.make_secret_public(state, "mrm")
    assert objectives.has_scored_public(state, "p1", "mrm")  # cannot score it again
    assert state.players["p1"].victory_points == 0  # and gains no victory point
    grid = grid_from_state(state, registry)
    assert "mrm" not in objectives.scoreable_public_objectives(
        state, registry, grid, "p1", ignore_phase=True)


# ===================================================================== Puppets of the Blade


def test_puppets_of_the_blade_needs_a_plot_in_play(registry: StaticDataRegistry) -> None:
    from src.core import faction_components

    state = _state(registry)
    assert faction_components.block_reason(state, registry, "p1", "ability", fm.PUPPETS)
    placed = _place(state, fm.SIPHON, "p2")
    assert faction_components.block_reason(placed, registry, "p1", "ability", fm.PUPPETS) is None


@ruling("abilities:puppetsoftheblade#1", "abilities:puppetsoftheblade#2",
        "F_firmament/o-puppets-of-the-blade/1", "F_firmament/o-puppets-of-the-blade/2",
        "F_firmament/o-puppets-of-the-blade/3", "abilities:bladesorchestra#1",
        "abilities:bladesorchestra#2", "technologies:planesplitter-firm#2",
        "technologies:parasite-firm#2", "breakthroughs:firmamentbt#2",
        "F_firmament/x-the-reaping/1", "units:firmament_mech#2")
def test_the_firmament_becomes_the_obsidian(registry: StaticDataRegistry) -> None:
    state = _place(_state(registry), fm.ASSAIL, "p2")
    player = state.players["p1"]
    player.technologies = [fm.SPLITTER_F, fm.PARASITE_F]
    player.exhausted_technologies = [fm.PARASITE_F]
    player.exhausted_planets = ["cronos"]
    player.breakthrough_unlocked = True
    player.breakthrough_tg = 2
    player.leader_states = {fm.HERO_F: leaders.PURGED, fm.COMMANDER_F: leaders.UNLOCKED}
    player.private.promissory_notes = [fm.BLACK_OPS]
    done = _flip(state, registry)
    obs = done.players["p1"]
    assert obs.faction == "obsidian"
    home = done.systems[HOME]
    assert home.system_id == "96b"
    assert home.planet_owners == {"cronoshollow": "p1", "tallinhollow": "p1"}
    assert home.planet_units["cronoshollow"]["p1"] == {"infantry": 1, "spacedock": 1}
    assert home.planet_units["tallinhollow"]["p1"] == {"infantry": 2}
    assert home.space_units["p1"] == {"carrier": 1, "fighter": 3}
    assert sorted(obs.controlled_planets) == ["cronoshollow", "tallinhollow"]
    assert obs.exhausted_planets == []  # readied by The Blade's Orchestra
    assert obs.technologies == [fm.SPLITTER_O, fm.PARASITE_O]
    assert obs.exhausted_technologies == [fm.PARASITE_O]
    assert obs.breakthrough_tg == 2 and obs.breakthrough_unlocked
    reaping = registry.breakthrough_for_faction(obs.faction)
    assert reaping is not None and reaping.id == fm.REAPING
    assert leaders.state_of(done, registry, "p1", fm.HERO_O) == leaders.LOCKED  # always gained
    assert leaders.state_of(done, registry, "p1", fm.AGENT_O) == leaders.UNLOCKED
    assert leaders.state_of(done, registry, "p1", fm.COMMANDER_O) == leaders.LOCKED
    assert obs.private.promissory_notes == [fm.MALEVOLENCY]
    assert fm.BLACK_OPS in done.decks.purged
    assert obs.plots[0].plot == fm.ASSAIL  # revealed
    mech = resolve_unit_variant(registry, obs.faction, obs.technologies, "mech")
    assert mech is not None and mech.id == fm.MECH_O
    assert obs.private.claimable_objectives == []  # no Become a Martyr (3)


@ruling("F_nekro/valefar-assimilator-z/7")
def test_a_nekro_copy_moves_to_heavens_hollow(registry: StaticDataRegistry) -> None:
    state = _place(_state(registry), fm.ASSAIL, "p2")
    state.players["p2"].assimilated_flagships = ["firmament"]
    done = _flip(state, registry)
    assert done.players["p2"].assimilated_flagships == ["obsidian"]


@ruling("F_yin/yin-ascendant/2")
def test_each_side_has_its_own_alliance_commander(registry: StaticDataRegistry) -> None:
    state = _place(_state(registry), fm.ASSAIL, "p2")
    note = promissory_generic.ALLIANCE.replace("<color>", "purple")
    state.players["p2"].promissory_notes_in_play = [note]
    state.players["p1"].leader_states = {fm.COMMANDER_F: leaders.UNLOCKED}
    assert promissory_generic.alliance_commanders(state, "p2") == [fm.COMMANDER_F]
    done = _flip(state, registry)
    done.players["p1"].leader_states[fm.COMMANDER_O] = leaders.UNLOCKED
    assert promissory_generic.alliance_commanders(done, "p2") == [fm.COMMANDER_O]


# ============================================================================= Marionettes


@ruling("abilities:marionettes#1")
def test_marionettes_puppets_only_on_revealed_plots(registry: StaticDataRegistry) -> None:
    state = _place(_state(registry), fm.ASSAIL, "p2")
    plots.add_token(state, "p1", 1, "p3")
    assert fm.puppeted(state, "p1", fm.ASSAIL) == []  # facedown, still the Firmament
    done = _flip(state, registry)
    assert fm.puppeted(done, "p1", fm.ASSAIL) == ["p2", "p3"]


@ruling("F_firmament/o-plots-within-plots/1")
def test_enervate_secondary_without_tokens_and_leadership_primary(
    registry: StaticDataRegistry,
) -> None:
    from src.core.strategy_cards import leadership

    state = _obsidian(registry, (fm.ENERVATE, "p2"))
    state.active_player_id = "p2"  # p2 resolves the primary of their card
    assert strategic_action.secondary_without_token(state, "p1", 4)
    assert leadership.as_primary(state, "p1")
    state.active_player_id = "p3"
    assert not strategic_action.secondary_without_token(state, "p1", 4)


@ruling("F_firmament/o-plots-within-plots/1")
def test_leadership_follow_as_primary_gains_three_more(registry: StaticDataRegistry) -> None:
    from src.core.strategy_cards import leadership
    from src.core.strategy_cards.base import CardContext

    state = _obsidian(registry, (fm.ENERVATE, "p2"))
    state.active_player_id = "p2"
    before = state.players["p1"].cc_reinf
    work = state.clone()
    assert leadership.SPEC.secondary is not None
    leadership.SPEC.secondary(work, CardContext(registry, None), "p1",
                              {"planets": [], "trade_goods": 0, "tactical": 3})
    assert work.players["p1"].cc_reinf == before - 3


@ruling("F_firmament/o-plots-within-plots/1")
def test_siphon_copies_commodity_gains(registry: StaticDataRegistry) -> None:
    state = _obsidian(registry, (fm.SIPHON, "p2"))
    state.players["p2"].commodity_value = 4
    tg = state.players["p1"].trade_goods
    economy.replenish_commodities(state, "p2")
    gained = state.players["p2"].commodities
    assert gained > 0 and state.players["p1"].trade_goods == tg + gained
    economy.replenish_commodities(state, "p2")  # already full: no gain, nothing copied
    assert state.players["p1"].trade_goods == tg + gained


def test_seethe_destroys_a_planet_on_reveal(registry: StaticDataRegistry) -> None:
    state = _state(registry)
    state.systems[LODOR].planet_owners = {"lodor": "p2"}
    state.systems[LODOR].planet_units = {"lodor": {"p2": {"infantry": 3, "pds": 1}}}
    plots.place(state, "p1", fm.SEETHE, "p2")
    done = _flip(state, registry)
    inputs = _inputs(done, _offers(done, "p1", "Seethe")[0])
    assert _options(inputs, "planet") == ["lodor"]  # Jord is a home planet
    done = _accept(done, "p1", "Seethe", {"planet": "lodor"})
    assert not any(done.systems[LODOR].planet_units.get("lodor", {}).get("p2", {}).values())
    # RULES.md 62.30/64.5: the effect names the burnt planet and the units that vanished.
    effect = next(e for e in done.active_effects if e.key == "plots:seethe")
    assert effect.data["planets"] == ["lodor"]
    assert effect.data["units"] == {"infantry": 3, "pds": 1}


def test_seethe_destroys_an_infantry_at_the_start_of_the_status_phase(
    registry: StaticDataRegistry,
) -> None:
    state = _obsidian(registry, (fm.SEETHE, "p2"))
    triggers.fire(state, GameEvent.PHASE, Moment.START, ctx={"phase": "status"})
    done = _accept(state, "p1", "Seethe", {"unit": f"{JORD}|jord"})
    assert done.systems[JORD].planet_units["jord"]["p2"]["infantry"] == 1


def _x89_firmament_state(registry: StaticDataRegistry) -> GameState:
    """p2 controls Lodor; p3 owns X-89 and sits on it next to p2's infantry."""
    state = _state(registry)
    system = state.systems[LODOR]
    system.planet_owners = {"lodor": "p2"}
    system.planet_units = {"lodor": {"p2": {"infantry": 1}, "p3": {"infantry": 3, "pds": 1}}}
    state.players["p3"].technologies = ["x89c4"]
    return state


def test_seethe_reveal_asks_x89_before_an_owners_ground_forces_leave(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    """T-0240: every owner's ground forces ask the point; the offered half stays on the planet.

    p2 has no card and loses its infantry at once; p3 owns X-89, keeps ceil(3 / 2) = 2 infantry
    and its PDS (not a ground force) is destroyed directly. The effect names the real losses.
    Under PAX the Seethe plot captures instead of destroying (``hooks/firmament_pax.py``), so the
    official site is called directly - the routing is what this test pins.
    """
    from src.core import offers

    state = _x89_firmament_state(registry)
    grid = grid_from_state(state, pax_registry)
    with bound_registry(pax_registry):
        work = state.clone()
        fm.seethe_reveal(work, "p1", {"player": "p1", "puppet": "p2",
                                      "params": {"planet": "lodor"}})
        offer = _offers(work, "p3", "X-89")[0]
        (form,) = _inputs(work, offer)
        assert form["kind"] == "multi" and (form["min"], form["max"]) == (2, 2)
        picks = [option["value"] for option in form["options"]][:2]
        done = offers.accept(work, grid, pax_registry, "p3", offer.id, {"survivors": picks})
    assert done.pending_destruction is None
    assert done.systems[LODOR].planet_units["lodor"]["p3"] == {"infantry": 2}
    assert done.systems[LODOR].planet_units["lodor"].get("p2") is None
    effect = next(e for e in done.active_effects if e.key == "plots:seethe")
    assert effect.data["units"] == {"infantry": 2, "pds": 1}


def test_seethe_status_asks_x89_for_the_one_infantry(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    """T-0240: the status-phase infantry on a planet is one ground force, so X-89 keeps it."""
    from src.core import offers

    state = _state(registry)
    state.players["p2"].technologies = ["x89c4"]
    grid = grid_from_state(state, pax_registry)
    with bound_registry(pax_registry):
        work = state.clone()
        fm.seethe_destroy(work, "p1", {"player": "p1", "puppet": "p2",
                                       "params": {"unit": f"{JORD}|jord"}})
        offer = _offers(work, "p2", "X-89")[0]
        (form,) = _inputs(work, offer)
        assert (form["min"], form["max"]) == (1, 1)
        done = offers.accept(
            work, grid, pax_registry, "p2", offer.id,
            {"survivors": [form["options"][0]["value"]]},
        )
    assert done.pending_destruction is None
    assert done.systems[JORD].planet_units["jord"]["p2"]["infantry"] == 2
    assert done.players["p2"].exhausted_technologies == ["x89c4"]
    assert "survives" in done.ability_notes[-1]["detail"]
    seethe_notes = [
        n for n in done.ability_notes
        if n["component"] == "abilities:marionettes" and "infantry" in n["detail"]
    ]
    assert len(seethe_notes) == 1, "the note is written once, after the answer"


def test_seethe_status_declined_x89_destroys_the_infantry_once_with_one_note(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    """T-0240: declining writes ONE note naming the destroyed infantry (``before`` is right)."""
    from src.core import offers

    state = _state(registry)
    state.players["p2"].technologies = ["x89c4"]
    grid = grid_from_state(state, pax_registry)
    with bound_registry(pax_registry):
        work = state.clone()
        fm.seethe_destroy(work, "p1", {"player": "p1", "puppet": "p2",
                                       "params": {"unit": f"{JORD}|jord"}})
        assert not [
            n for n in work.ability_notes if n["component"] == "abilities:marionettes"
        ], "no note before the answer"
        offer = _offers(work, "p2", "X-89")[0]
        done = offers.decline(work, grid, pax_registry, "p2", offer.id)
    assert done.pending_destruction is None
    assert done.systems[JORD].planet_units["jord"]["p2"]["infantry"] == 1
    seethe_notes = [
        n for n in done.ability_notes
        if n["component"] == "abilities:marionettes" and "infantry" in n["detail"]
    ]
    assert len(seethe_notes) == 1
    assert seethe_notes[0]["detail"].startswith("destroys 1 of ")
    assert seethe_notes[0]["detail"].endswith("'s infantry")


def test_assail_adds_one_to_rolls_against_the_puppet(registry: StaticDataRegistry) -> None:
    state = _obsidian(registry, (fm.ASSAIL, "p2"))
    for kind in ("combat", "afb", "space_cannon", "bombardment"):
        assert rules_hooks.roll_vs(state, "p1", "p2", kind) == 1
    assert rules_hooks.roll_vs(state, "p1", "p3", "combat") == 0
    assert rules_hooks.roll_vs(state, "p2", "p1", "combat") == 0


def test_assail_never_evaluated_against_neutral_units(registry: StaticDataRegistry) -> None:
    """T-0556: Assail only applies between two real players. AFB and a combat round against
    neutral units (the neutral side rolling as well as being rolled against) must not raise,
    must grant no Assail modifier and must write no Assail Activity note."""
    state = _obsidian(registry, (fm.ASSAIL, "p2"))
    assert fm.assail_modifier(state, "p1", "p2") == 1  # non-vacuous: the puppet still gets +1
    state.active_system = MECATOL
    state.tactical_step = TacticalStep.SPACE_COMBAT
    state.rng_seed = 11
    state.systems[MECATOL] = SystemState(
        position=MECATOL, system_id="18",
        space_units={"p1": {"destroyer": 2}, NEUTRAL_PLAYER_ID: {"destroyer": 1}},
    )
    with bound_registry(registry):
        started = battle.start_combat(state, HexGrid(), registry)
        assert started.active_combat is not None
        assert (started.active_combat.attacker, started.active_combat.defender) == (
            "p1", NEUTRAL_PLAYER_ID,
        )
        assert NEUTRAL_PLAYER_ID not in started.players
        resolved = battle.resolve_afb(started, HexGrid(), registry)
        assert resolved.active_combat is not None
        rolled = battle.roll_round(resolved, HexGrid(), registry)
    assail_notes = [
        n for n in rolled.ability_notes if n["component"] == f"genericcards:{fm.ASSAIL}"
    ]
    assert assail_notes == [], assail_notes
    assert fm.assail_modifier(rolled, NEUTRAL_PLAYER_ID, "p1") == 0
    assert fm.assail_modifier(rolled, "p1", NEUTRAL_PLAYER_ID) == 0
    assert fm.puppeted(rolled, NEUTRAL_PLAYER_ID, fm.ASSAIL) == []
    notes_before = len(rolled.ability_notes)
    fm.note_assail(rolled, "p1", NEUTRAL_PLAYER_ID, "afb", 2, 1)
    fm.note_assail(rolled, NEUTRAL_PLAYER_ID, "p1", "combat", 1, 1)
    assert len(rolled.ability_notes) == notes_before


@pax_ruling("F_firmament/assail/1")
def test_pax_assail_cannot_name_a_relic_unit(pax_registry: StaticDataRegistry) -> None:
    """Assail 1: plots count as faction abilities, so the Tyrant's Lament (an untyped relic
    unit immune to them) has no ship type for the Obsidian to name."""
    from src.core.hooks import firmament_pax
    from tests.test_pax_action_cards import _fire_reveal, _plot_state, _tactical_state

    state = _plot_state(_tactical_state(1), fm.ASSAIL)
    state.players["p2"].relics = ["absol_tyrantslament"]  # the unit's card, as in a real game
    state.systems["000"] = SystemState(
        position="000", system_id="18",
        space_units={"p2": {"cruiser": 2, "tyrantslament": 1}},
    )
    with bound_registry(pax_registry):
        rules_hooks.ensure_loaded()
        assert firmament_pax.assail_ship_types(state, "p2", "p1") == ["cruiser"]
        state = _fire_reveal(state)
        form = firmament_pax._assail_inputs(  # noqa: SLF001
            state, pax_registry, "p1", {"puppet": "p2"}
        )
        assert [o["value"] for o in form[0]["options"]] == ["cruiser"]


@pax_ruling("F_firmament/assail/2")
def test_pax_assail_puppet_picks_which_ships_are_destroyed(
    pax_registry: StaticDataRegistry,
) -> None:
    """Assail 2: the Obsidian only names the ship type; the puppeted player destroys the
    ships and picks WHICH copies die (half of the type, rounded up)."""
    from tests.test_pax_action_cards import _fire_reveal, _plot_state, _tactical_state

    state = _plot_state(_tactical_state(1), fm.ASSAIL)
    state.systems["000"] = SystemState(
        position="000", system_id="18", space_units={"p2": {"cruiser": 2}},
    )
    state.systems["101"] = SystemState(
        position="101", system_id="20", space_units={"p2": {"cruiser": 1}},
    )
    with bound_registry(pax_registry):
        rules_hooks.ensure_loaded()
        state = _fire_reveal(state)
        type_offer = next(o for o in state.pending_offers if o.player_id == "p1")
        state = triggers.accept_offer(state, "p1", type_offer.id, {"ship_type": "cruiser"})
        pick = next(o for o in state.pending_offers if o.player_id == "p2")
        assert pick.mandatory  # the puppeted player must choose the copies
        hook = rules_hooks.hook_by_seq(pick.hook_seq)
        assert hook is not None and hook.inputs is not None
        form = hook.inputs(state, pax_registry, "p2", pick.ctx)
        options = [o["value"] for o in form[0]["options"]]
        assert len(options) == 3
        # 2 of the 3 cruisers die (half rounded up); the puppet picks one cruiser in 000
        # and the one in 101, sparing the other 000 cruiser.
        in_000 = next(v for v in options if v.startswith("000|"))
        in_101 = next(v for v in options if v.startswith("101|"))
        state = triggers.accept_offer(state, "p2", pick.id, {"ships": [in_000, in_101]})
    assert state.systems["000"].space_units["p2"] == {"cruiser": 1}
    assert "cruiser" not in state.systems["101"].space_units.get("p2", {})


@pax_ruling("F_firmament/assail/3")
def test_pax_assail_copies_a_puppet_flagship_ability(pax_registry: StaticDataRegistry) -> None:
    """Assail 3: at the start of the Obsidian's turn their flagship may copy 1 puppeted
    flagship's text ability until the end of that turn ("you" = the Obsidian); a puppeted
    flagship without an ability gives nothing and is never offered."""
    from src.core import active_effects
    from src.core.game_events import Duration
    from src.core.hooks import firmament_pax
    from tests.test_pax_action_cards import _fire_reveal, _plot_state, _tactical_state

    with bound_registry(pax_registry):
        rules_hooks.ensure_loaded()
        # Saar's flagship prints no ability: nothing to copy.
        state = _plot_state(_tactical_state(1), fm.ASSAIL)
        state.players["p2"].faction = "saar"
        state = _fire_reveal(state)  # the Orchestra reveals Assail; p2 is puppeted
        assert not firmament_pax._assail_copy_ready(  # noqa: SLF001
            state, "p1", {"player": "p1"}
        )
        form = firmament_pax._assail_copy_inputs(state, pax_registry, "p1", {})
        assert form[0]["options"] == []
        # Sol's flagship has a text ability: it is offered and copied for this turn only.
        state = _plot_state(_tactical_state(1), fm.ASSAIL)
        state.players["p2"].faction = "sol"
        state = _fire_reveal(state)
        form = firmament_pax._assail_copy_inputs(state, pax_registry, "p1", {})
        assert [o["value"] for o in form[0]["options"]] == ["p2"]
        firmament_pax.assail_copy(state, "p1", {"params": {"puppet": "p2"}})
        (effect,) = active_effects.effects_for(state, "p1", firmament_pax.ASSAIL_COPY)
        assert effect.scope == Duration.TURN.value
        assert effect.data["unit"] == "sol_flagship"
        # The borrowed text acts for the Obsidian's flagship, not for the puppet.
        assert firmament_pax.assail_copied_flagship(state, "p1") == ["sol_flagship"]
        assert firmament_pax.assail_copied_flagship(state, "p2") == []


def test_extract_gains_a_technology_on_reveal_and_later(registry: StaticDataRegistry) -> None:
    state = _state(registry)
    state.players["p2"].technologies = ["gd", "sol_ca"]  # Gravity Drive + a faction tech
    plots.place(state, "p1", fm.EXTRACT, "p2")
    done = _flip(state, registry)
    inputs = _inputs(done, _offers(done, "p1", "Extract")[0])
    assert _options(inputs, "technology") == ["gd"]
    done = _accept(done, "p1", "Extract", {"technology": "gd"})
    assert "gd" in done.players["p1"].technologies
    done.players["p1"].trade_goods = 4
    technology.grant_technology(done, "p2", "nm")
    done = _accept(done, "p1", "Extract: gain", {"planets": [], "trade_goods": 4})
    assert "nm" in done.players["p1"].technologies and done.players["p1"].trade_goods == 0


# ============================================================================ Planesplitter


@ruling("technologies:planesplitter-firm#1", "F_firmament/o-planesplitter/1")
def test_planesplitter_puts_the_fracture_into_play(registry: StaticDataRegistry) -> None:
    state = _state(registry)
    technology.grant_technology(state, "p1", fm.SPLITTER_F)
    assert state.fracture.in_play and state.fracture.entered_by == "p1"
    again = _state(registry)
    again.fracture.in_play = True
    log = list(again.fracture.log)
    technology.grant_technology(again, "p1", fm.SPLITTER_F)
    assert again.fracture.log == log  # already in play - no effect


@ruling("technologies:planesplitter-obs#2", "technologies:parasite-obs#2",
        "F_firmament/x-planesplitter/5", "F_firmament/x-neural-parasite/1")
def test_obsidian_technologies_cannot_be_researched(registry: StaticDataRegistry) -> None:
    state = _obsidian(registry)
    state.players["p1"].technologies = []
    with pytest.raises(ValueError, match="cannot be researched"):
        technology.research(state, registry, "p1", fm.SPLITTER_O)
    assert fm.PARASITE_O not in {
        t.id for t in technology.researchable_techs(state, registry, "p1")}
    gained = technology.gain_technology(state, registry, "p1", fm.PARASITE_O)  # "gain" works
    assert fm.PARASITE_O in gained.players["p1"].technologies


def _ingress_board(registry: StaticDataRegistry) -> GameState:
    state = _obsidian(registry)
    state.players["p1"].technologies = [fm.SPLITTER_O]
    state.systems[JORD].ingress_token = True
    state.systems[VEFUT].ingress_token = True
    state.systems[LODOR].space_units["p1"] = {"destroyer": 1}
    state.systems["frac1"] = SystemState(position="frac1", system_id="fracture1")
    return state


@ruling("technologies:planesplitter-obs#1", "F_firmament/x-planesplitter/1",
        "F_firmament/x-planesplitter/2", "F_firmament/x-planesplitter/3",
        "F_firmament/x-planesplitter/4")
def test_planesplitter_moves_an_ingress_at_the_start_of_the_strategic_action(
    registry: StaticDataRegistry,
) -> None:
    state = _ingress_board(registry)
    assert "frac1" not in fm.ingress_targets(state, "p1")  # never into The Fracture (3)
    assert VEFUT not in fm.ingress_targets(state, "p1")  # already holds one (2)
    assert MECATOL in fm.ingress_targets(state, "p1")  # adjacent to Lodor
    grid = grid_from_state(state, registry)
    started = strategic_action.play_strategy_card(state, registry, "p1", 4, grid=grid)
    offer = _offers(started, "p1", "Planesplitter")
    assert offer  # offered when the action is declared - before secondaries / Coup (1, 4)
    done = _accept(started, "p1", "Planesplitter", {"from": JORD, "to": MECATOL})
    assert not done.systems[JORD].ingress_token and done.systems[MECATOL].ingress_token
    with pytest.raises(ValueError):
        fracture.move_ingress(done.clone(), MECATOL, VEFUT)


# ========================================================================== Neural Parasite


@ruling("technologies:parasite-firm#1")
def test_neural_parasite_places_an_infantry_at_home(registry: StaticDataRegistry) -> None:
    state = _state(registry)
    state.players["p1"].technologies = [fm.PARASITE_F]
    triggers.fire(state, GameEvent.PHASE, Moment.START, ctx={"phase": "status"})
    inputs = _inputs(state, _offers(state, "p1", "Neural Parasite")[0])
    assert sorted(_options(inputs, "planet")) == ["cronos", "tallin"]
    done = _accept(state, "p1", "Neural Parasite", {"planet": "tallin"})
    assert done.systems[HOME].planet_units["tallin"]["p1"]["infantry"] == 3


@ruling("technologies:parasite-obs#1")
def test_obsidian_neural_parasite_destroys_an_adjacent_infantry(
    registry: StaticDataRegistry,
) -> None:
    state = _obsidian(registry)
    state.players["p1"].technologies = [fm.PARASITE_O]
    triggers.fire(state, GameEvent.TURN, Moment.START, subject="p1", ctx={"player": "p1"})
    inputs = _inputs(state, _offers(state, "p1", "Neural Parasite")[0])
    assert _options(inputs, "unit") == [f"p2|{JORD}|jord"]  # Jord touches the home; Wellon not
    done = _accept(state, "p1", "Neural Parasite", {"unit": f"p2|{JORD}|jord"})
    assert done.systems[JORD].planet_units["jord"]["p2"]["infantry"] == 1
    # RULES.md 64.5: whose infantry died and what died (the redraw draws the real sprite).
    note = done.ability_notes[-1]
    assert note["component"] == "technologies:parasite-obs"
    assert note["victim"] == "p2" and note["lost"] == {"infantry": 1}


def test_neural_parasite_asks_x89_and_names_the_real_outcome(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    """T-0240: the Parasite's infantry on a planet asks the point; one note, after the answer."""
    from src.core import offers

    for decline in (False, True):
        state = _obsidian(registry)
        state.players["p1"].technologies = [fm.PARASITE_O]
        state.players["p2"].technologies = ["x89c4"]
        triggers.fire(state, GameEvent.TURN, Moment.START, subject="p1", ctx={"player": "p1"})
        grid = grid_from_state(state, pax_registry)
        with bound_registry(pax_registry):
            work = _accept(state, "p1", "Neural Parasite", {"unit": f"p2|{JORD}|jord"})
            offer = _offers(work, "p2", "X-89")[0]
            (form,) = _inputs(work, offer)
            if decline:
                done = offers.decline(work, grid, pax_registry, "p2", offer.id)
            else:
                done = offers.accept(
                    work, grid, pax_registry, "p2", offer.id,
                    {"survivors": [form["options"][0]["value"]]},
                )
        assert done.pending_destruction is None
        notes = [n for n in done.ability_notes
                 if n["component"] == "technologies:parasite-obs"]
        assert len(notes) == 1, "the note is written once, after the answer"
        if decline:
            assert done.systems[JORD].planet_units["jord"]["p2"]["infantry"] == 1
            assert notes[0]["lost"] == {"infantry": 1}
            assert "destroys 1" in notes[0]["detail"]
        else:
            assert done.systems[JORD].planet_units["jord"]["p2"]["infantry"] == 2
            assert notes[0]["lost"] == {}
            assert "survives" in notes[0]["detail"]


# ================================================================================ Myru Vos


@ruling("leaders:firmamentagent#1", "leaders:firmamentagent#2", "leaders:firmamentagent#3",
        "F_firmament/o-myru-vos/1")
def test_myru_vos_hides_only_the_moving_ships(registry: StaticDataRegistry) -> None:
    """F_firmament Myru Vos 2 (user 2026-12-07): the protection covers only the ships that moved,
    so a ship of the mover already in the active system can still be shot at."""
    state = _state(registry)
    state.active_player_id = "p2"
    state.active_system = TARMANN
    state.systems[TARMANN].space_units = {"p2": {"destroyer": 1, "cruiser": 1}}
    triggers.fire(state, GameEvent.SYSTEM_ACTIVATED, Moment.AFTER, subject="p2",
                  ctx={"player": "p2", "position": TARMANN})
    done = _accept(state, "p1", "Myru Vos")
    assert leaders.state_of(done, registry, "p1", fm.AGENT_F) == leaders.EXHAUSTED
    triggers.fire(done, GameEvent.SHIPS_MOVED, Moment.AFTER, subject="p2",
                  ctx={"player": "p2", "position": TARMANN, "from": VEFUT,
                       "ships": {"cruiser": 1}, "kind": "tactical"})
    immune = {"base_type": "cruiser", "shooter": "p3"}
    assert rules_hooks.permits(rules_hooks.POINT_SPACE_CANNON_OFFENSE_IMMUNE, done, "p2", immune)
    assert not rules_hooks.permits(rules_hooks.POINT_SPACE_CANNON_OFFENSE_IMMUNE, done, "p2",
                                   {**immune, "base_type": "destroyer"})
    # Space Cannon Offense still aims at the mover: only the ship that did not move is hittable.
    assert space_cannon.offense_targets(done, "p3") == ["p2"]
    assert space_cannon.offense_ships(done, "p2") == {"destroyer": 1}
    assert set(space_cannon.combat_view(done, "p2", registry)) == {"destroyer"}
    ctx = {"position": VEFUT, "from": LODOR, "base_type": "cruiser"}
    assert rules_hooks.permits(rules_hooks.POINT_MOVEMENT_PASS_FOREIGN_SHIPS, done, "p2",
                               {**ctx, "transporting": False})
    assert not rules_hooks.permits(rules_hooks.POINT_MOVEMENT_PASS_FOREIGN_SHIPS, done, "p2",
                                   {**ctx, "transporting": True})
    # Without the move (effect only) nothing is protected; the whole fleet stays shootable.
    assert not rules_hooks.permits(rules_hooks.POINT_SPACE_CANNON_OFFENSE_IMMUNE, done, "p3",
                                   {"shooter": "p1"})
    # The question is always per ship type: a call without one protects nothing (never the fleet).
    assert not rules_hooks.permits(rules_hooks.POINT_SPACE_CANNON_OFFENSE_IMMUNE, done, "p2", {})


# ============================================================================ Captain Aroz


@ruling("leaders:firmamentcommander#1", "leaders:firmamentcommander#unlock",
        "F_firmament/o-captain-aroz/1", "F_firmament/o-captain-aroz/2",
        "F_firmament/o-captain-aroz/3")
def test_captain_aroz_counts_planets_with_ships_for_secrets(registry: StaticDataRegistry) -> None:
    state = _state(registry)
    unlock = leaders.unlock_predicate(registry, fm.COMMANDER_F)
    assert unlock is not None and not unlock(state, registry, "p1")
    state = _place(state, fm.ASSAIL, "p2")
    assert unlock(state, registry, "p1")
    state.players["p1"].leader_states = {fm.COMMANDER_F: leaders.UNLOCKED}
    state.systems[JORD].space_units["p1"] = {"cruiser": 1}
    grid = grid_from_state(state, registry)
    secret = objective_progress.View(state, registry, grid, "p1", secret=True)
    public = objective_progress.View(state, registry, grid, "p1")
    assert "jord" in secret.owned and "jord" not in public.owned  # secrets only (3)
    assert "jord" not in secret.controlled  # never spendable
    other = objective_progress.View(state, registry, grid, "p2", secret=True)
    assert "jord" in other.owned  # the real controller still counts it (3)
    # Mechanize the Military needs no planet control: Aroz cannot help (1).
    assert objective_progress.progress(state, registry, grid, "p1", "mtm") == 0


# ================================================================================ Sharsiss


@ruling("leaders:firmamenthero#1", "leaders:firmamenthero#2", "leaders:firmamenthero#3",
        "leaders:firmamenthero#4")
def test_sharsiss_places_a_plot_and_another_token(registry: StaticDataRegistry) -> None:
    state = _place(_state(registry), fm.ASSAIL, "p2")
    done = _effect(f"leaders:{fm.HERO_F}", state, registry, "p1", {
        "plot": fm.SIPHON, "player": "p3", "extra_plot": "1", "extra_player": "p3"})
    cards = done.players["p1"].plots
    assert [(c.identifier, c.tokens) for c in cards] == [(1, ["p2", "p3"]), (2, ["p3"])]
    with pytest.raises(ValueError, match="two of the same"):
        _effect(f"leaders:{fm.HERO_F}", state, registry, "p1", {
            "plot": fm.SIPHON, "player": "p3", "extra_plot": "new", "extra_player": "p3"})
    with pytest.raises(ValueError, match="another player"):
        _effect(f"leaders:{fm.HERO_F}", state, registry, "p1", {"plot": fm.SIPHON,
                                                                   "player": "p1"})
    assert leaders.usage_cost(registry, fm.HERO_F) == "purge"


# ============================================================================= Heaven's Eye


@ruling("units:firmament_flagship#1", "F_nekro/valefar-assimilator-z/6")
def test_heavens_eye_moves_further_and_repairs(registry: StaticDataRegistry) -> None:
    state = _place(_state(registry), fm.ASSAIL, "p2")
    state.systems[HOME].space_units["p1"]["flagship"] = 1
    state.active_system = TARMANN
    ctx = {"base_type": "flagship"}
    assert rules_hooks.modify(rules_hooks.POINT_MOVEMENT_MOVE_VALUE, state, "p1", 1, ctx) == 1
    state.systems[TARMANN].space_units["p2"] = {"destroyer": 1}
    assert rules_hooks.modify(rules_hooks.POINT_MOVEMENT_MOVE_VALUE, state, "p1", 1, ctx) == 2
    state.systems[TARMANN].space_units["p1"] = {"flagship": 1}
    state.systems[TARMANN].damaged_units = {"space": {"p1": {"flagship": 1}}}
    triggers.fire(state, GameEvent.COMBAT_ROUND, Moment.END,
                  ctx={"phase": "combat", "position": TARMANN})
    assert not state.systems[TARMANN].damaged_units.get("space", {}).get("p1", {}).get("flagship")
    # A Nekro copy reads the Firmament's plots (F_nekro 6).
    assert fm._eye_active(state, "p3")


# ============================================================================ Viper EX-23


def _commit(state: GameState, attacker: str, units: dict[str, int]) -> GameState:
    """An invasion of Jord at the COMMIT step: ``attacker`` lands ``units``."""
    from src.core import invasion
    from src.core.game_state import InvasionPhase, InvasionState, TacticalStep

    work = state.clone()
    work.active_player_id = attacker
    work.active_system = JORD
    work.tactical_step = TacticalStep.INVASION
    work.systems[JORD].space_units.setdefault(attacker, {}).update(units)
    work.invasion = InvasionState(position=JORD, attacker=attacker, phase=InvasionPhase.COMMIT)
    return invasion.commit_ground_forces(work, registry_of(), {"jord": dict(units)})


def registry_of() -> StaticDataRegistry:
    registry: StaticDataRegistry | None = rules_hooks.bound_registry()
    assert registry is not None
    return registry


@ruling("units:firmament_mech#1", "F_firmament/o-viper-ex23/1")
def test_viper_lets_the_firmament_coexist_when_committing(registry: StaticDataRegistry) -> None:
    state = _state(registry)
    committed = _commit(state, "p1", {"mech": 1})  # the Firmament as the active player
    done = _accept(committed, "p1", "Viper EX-23", {"choice": "coexist"})
    assert done.invasion is not None and "jord" in done.invasion.coexist_planets
    plain = _commit(state, "p1", {"infantry": 1})  # without the mech: nothing to offer
    plain.systems[JORD].space_units["p1"] = {}
    assert not _offers(plain, "p1", "Viper EX-23")
    defending = _state(registry)
    defending.systems[JORD].planet_units["jord"]["p1"] = {"mech": 1}
    defending.systems[JORD].coexisting = {}
    defending.systems[JORD].planet_owners["jord"] = "p1"
    assert _offers(_commit(defending, "p2", {"infantry": 1}), "p1", "Viper EX-23")


@ruling("units:firmament_mech#1", "F_firmament/o-viper-ex23/1")
def test_viper_decline_is_asked_once_per_planet_per_invasion(
    registry: StaticDataRegistry,
) -> None:
    """User decision 2026-12-16 (RULES.md 40.1 I7b): a declined coexist choice is remembered for
    the planet for the rest of the invasion - later commits fight, the next invasion asks again."""
    from src.core import invasion
    from src.core.game_state import InvasionPhase, InvasionState

    state = _state(registry)
    committed = _commit(state, "p1", {"mech": 1})
    declined = _accept(committed, "p1", "Viper EX-23", {"choice": "fight"})
    assert declined.invasion is not None
    assert ("jord", "p1") in declined.invasion.coexist_declined
    assert "jord" not in declined.invasion.coexist_planets
    # Later commit to the same planet in the same invasion: no prompt, the planet is contested.
    work = declined.clone()
    work.systems[JORD].space_units.setdefault("p1", {})["infantry"] = 1
    second = invasion.commit_ground_forces(work, registry_of(), {"jord": {"infantry": 1}})
    assert not _offers(second, "p1", "Viper EX-23")
    advanced = invasion.advance(second, grid_from_state(second, registry), registry)
    assert advanced.invasion is not None
    assert advanced.invasion.phase is InvasionPhase.GROUND_COMBAT
    assert "jord" in invasion.combat_planets(advanced, registry)
    # A new invasion of the same system asks again.
    fresh = declined.clone()
    fresh.invasion = InvasionState(position=JORD, attacker="p1", phase=InvasionPhase.COMMIT)
    fresh.systems[JORD].space_units.setdefault("p1", {})["infantry"] = 1
    next_invasion = invasion.commit_ground_forces(fresh, registry_of(), {"jord": {"infantry": 1}})
    assert _offers(next_invasion, "p1", "Viper EX-23")


def test_invasion_declined_coexist_roundtrips_and_loads_old_saves() -> None:
    """The new ``InvasionState.coexist_declined`` field serialises and old saves still load."""
    import json

    from src.core import save_migrations
    from src.core.game_state import InvasionPhase, InvasionState

    state = GameState(players={"p1": PlayerState(player_id="p1")})
    state.invasion = InvasionState(
        position=JORD, attacker="p1", phase=InvasionPhase.COMMIT,
        coexist_declined=[("jord", "p1")],
    )
    loaded = save_migrations.load_state(
        state.model_dump_json(), save_migrations.CURRENT_SAVE_VERSION
    )
    assert loaded.invasion is not None
    assert loaded.invasion.coexist_declined == [("jord", "p1")]
    # A save written before the field existed loads with an empty list.
    old = json.loads(state.model_dump_json())
    invasion_raw = old["invasion"]
    assert isinstance(invasion_raw, dict)
    invasion_raw.pop("coexist_declined")
    old_loaded = save_migrations.load_state(
        json.dumps(old), save_migrations.CURRENT_SAVE_VERSION
    )
    assert old_loaded.invasion is not None
    assert old_loaded.invasion.coexist_declined == []


@ruling("units:obsidian_mech#1", "units:obsidian_mech#2")
def test_viper_hollow_takes_control_when_flipped(registry: StaticDataRegistry) -> None:
    state = _place(_state(registry), fm.ASSAIL, "p2")
    state.systems[LODOR].planet_owners = {"lodor": "p2"}
    state.systems[LODOR].planet_units = {"lodor": {"p2": {"infantry": 1}, "p1": {"mech": 1}}}
    state.systems[LODOR].coexisting = {"lodor": ["p1"]}
    done = _flip(state, registry)
    system = done.systems[LODOR]
    assert system.planet_owners["lodor"] == "p1"
    assert "p2" in system.coexisting["lodor"] and "p1" not in system.coexisting["lodor"]


# =================================================================== The Sowing / Reaping


@ruling("breakthroughs:firmamentbt#1")
def test_the_sowing_stores_trade_goods(registry: StaticDataRegistry) -> None:
    from src.core import breakthrough

    state = _state(registry)
    state.players["p1"].trade_goods = 5
    breakthrough.unlock_breakthrough(state, registry, "p1")
    assert _offers(state, "p1", "The Sowing")  # "When you gain this card"
    state.pending_offers = []
    state.pending_window = None
    triggers.fire(state, GameEvent.PHASE, Moment.START, ctx={"phase": "status"})
    inputs = _inputs(state, _offers(state, "p1", "The Sowing")[0])
    assert inputs[0]["max"] == 3
    done = _accept(state, "p1", "The Sowing", {"amount": 3})
    assert done.players["p1"].breakthrough_tg == 3 and done.players["p1"].trade_goods == 2


@ruling("breakthroughs:obsidianbt#1", "breakthroughs:obsidianbt#2",
        "F_firmament/x-the-reaping/2")
def test_the_reaping_harvests_twice(registry: StaticDataRegistry,
                                    monkeypatch: pytest.MonkeyPatch) -> None:
    state = _obsidian(registry, (fm.ASSAIL, "p2"))
    state.players["p1"].breakthrough_unlocked = True
    triggers.fire(state, GameEvent.COMBAT_WON, Moment.AFTER, subject="p1",
                  ctx={"winner": "p1", "attacker": "p1", "defender": "p2"})
    triggers.fire(state, GameEvent.COMBAT_WON, Moment.AFTER, subject="p1",
                  ctx={"winner": "p1", "attacker": "p1", "defender": "p3"})  # not puppeted
    assert state.players["p1"].breakthrough_tg == 1
    gains: list[int] = []
    real = economy.gain_trade_goods

    def counting(state_: GameState, pid: str, amount: int, *a: Any, **k: Any) -> Any:
        gains.append(amount)
        return real(state_, pid, amount, *a, **k)

    monkeypatch.setattr(economy, "gain_trade_goods", counting)
    tg = state.players["p1"].trade_goods
    triggers.fire(state, GameEvent.PHASE, Moment.START, ctx={"phase": "status"})
    assert gains == [1, 1]  # two separate gains (Pillage applies to each)
    assert state.players["p1"].trade_goods == tg + 2 and state.players["p1"].breakthrough_tg == 0


# ============================================================================== Vos Hollow


@ruling("leaders:obsidianagent#1", "leaders:obsidianagent#2")
def test_vos_hollow_makes_the_opponent_lose_a_ship_too(registry: StaticDataRegistry) -> None:
    state = _obsidian(registry)
    state.systems[TARMANN].space_units = {"p2": {"destroyer": 2}, "p3": {"destroyer": 1}}
    state.active_system = TARMANN
    state.active_combat = ActiveCombat(kind="space", position=TARMANN, attacker="p2",
                                       defender="p3")
    triggers.fire(state, GameEvent.UNIT_DESTROYED, Moment.AFTER, subject="p3",
                  ctx={"player": "p3", "base_type": "destroyer", "zone": "space",
                       "position": TARMANN, "count": 1})
    done = _accept(state, "p1", "Vos Hollow")
    assert done.systems[TARMANN].space_units["p2"]["destroyer"] == 1
    assert leaders.state_of(done, registry, "p1", fm.AGENT_O) == leaders.EXHAUSTED


# ============================================================================= Aroz Hollow


@ruling("leaders:obsidiancommander#1", "leaders:obsidiancommander#unlock")
def test_aroz_hollow_bonus_in_the_fracture(registry: StaticDataRegistry) -> None:
    state = _obsidian(registry)
    unlock = leaders.unlock_predicate(registry, fm.COMMANDER_O)
    assert unlock is not None and not unlock(state, registry, "p1")
    state.systems["frac1"] = SystemState(position="frac1", system_id="fracture1",
                                         space_units={"p1": {"cruiser": 1}})
    assert unlock(state, registry, "p1")
    state.players["p1"].leader_states[fm.COMMANDER_O] = leaders.UNLOCKED
    mod = rules_hooks.POINT_COMBAT_ROLL_MODIFIER
    assert rules_hooks.modify(mod, state, "p1", 0, {"position": "frac1"}) == 1
    assert rules_hooks.modify(mod, state, "p1", 0, {"position": TARMANN}) == 0


# ========================================================================= Sharsiss Hollow


@ruling("leaders:obsidianhero#1", "leaders:obsidianhero#2", "leaders:obsidianhero#unlock",
        "leaders:firmamenthero#unlock")
def test_sharsiss_hollow_readies_every_planet(registry: StaticDataRegistry) -> None:
    state = _obsidian(registry)
    state.players["p1"].exhausted_planets = ["cronoshollow", "tallinhollow"]
    done = _effect(f"leaders:{fm.HERO_O}", state, registry, "p1", {})
    assert done.players["p1"].exhausted_planets == []
    assert leaders.usage_cost(registry, fm.HERO_O) == "purge"
    for hero in (fm.HERO_F, fm.HERO_O):
        unlock = leaders.unlock_predicate(registry, hero)
        assert unlock is not None and not unlock(state, registry, "p1")


# ================================================================================ Black Ops


@ruling("promissory_notes:blackops#1", "promissory_notes:blackops#2",
        "F_firmament/o-black-ops/1")
def test_black_ops_plot_tokens_and_trade_goods(registry: StaticDataRegistry) -> None:
    state = _state(registry)
    state.players["p1"].private.promissory_notes = [fm.BLACK_OPS]
    promissory_notes.transfer(state, "p1", "p2", fm.BLACK_OPS)
    assert state.players["p2"].trade_goods == 2
    assert fm.BLACK_OPS not in state.players["p2"].private.promissory_notes
    assert fm.BLACK_OPS in state.decks.purged
    inputs = _inputs(state, _offers(state, "p1", "Place a plot card")[0])
    assert "none" in _options(inputs, "plot")
    skipped = _accept(state, "p1", "Place a plot card", {"plot": "none"})
    assert skipped.players["p1"].plots == []
    done = _accept(skipped, "p2", "Black Ops", {"pools": ["tactical", "fleet"]})
    assert done.players["p2"].cc_reinf == 6


# ============================================================================== Malevolency


@ruling("promissory_notes:malevolency#1", "promissory_notes:malevolency#2",
        "promissory_notes:malevolency#3", "F_firmament/x-malevolency/1")
def test_malevolency_is_passed_on_and_bleeds_fleet_tokens(registry: StaticDataRegistry) -> None:
    state = _obsidian(registry)
    state.systems[JORD].space_units["p1"] = {"destroyer": 1}  # neighbors with p2
    state.players["p1"].trade_goods = 1
    done = _effect(f"promissory_notes:{fm.MALEVOLENCY}", state, registry, "p1",
                   {"player": "p2", "planets": [], "trade_goods": 1, "__note": fm.MALEVOLENCY})
    assert fm.MALEVOLENCY in done.players["p2"].private.promissory_notes
    assert done.players["p1"].trade_goods == 0
    fleet = done.players["p2"].fleet_cc
    triggers.fire(done, GameEvent.PHASE, Moment.END, ctx={"phase": "status"})
    assert done.players["p2"].fleet_cc == fleet - 1
    assert fm.MALEVOLENCY in done.players["p2"].private.promissory_notes  # stays in the hand
    # The Obsidian holding it loses nothing.
    back = done.clone()
    promissory_notes.transfer(back, "p2", "p1", fm.MALEVOLENCY)
    fleet = back.players["p1"].fleet_cc
    triggers.fire(back, GameEvent.PHASE, Moment.END, ctx={"phase": "status"})
    assert back.players["p1"].fleet_cc == fleet


@ruling("promissory_notes:malevolency#1", "promissory_notes:malevolency#2",
        "F_firmament/x-malevolency/1")
def test_malevolency_is_revealed_even_with_an_empty_fleet_pool(
    registry: StaticDataRegistry,
) -> None:
    """The official status clause is mandatory and public (F_firmament x-malevolency 1): an empty
    fleet pool still resolves and says so (the PAX card replaces this hook with its own reveal)."""
    state = _obsidian(registry)
    state.players["p2"].private.promissory_notes = [fm.MALEVOLENCY]
    state.players["p2"].fleet_cc = 0
    notes = len(state.ability_notes)
    triggers.fire(state, GameEvent.PHASE, Moment.END, ctx={"phase": "status"})
    assert state.players["p2"].fleet_cc == 0
    assert fm.MALEVOLENCY in state.players["p2"].private.promissory_notes  # stays in the hand
    added = state.ability_notes[notes:]
    assert any(
        note["player"] == "p2"
        and note["component"] == f"promissory_notes:{fm.MALEVOLENCY}"
        and "empty" in note["detail"]
        for note in added
    ), added


def test_the_sowing_not_offered_with_lent_commodities_only(
    registry: StaticDataRegistry,
) -> None:
    """The Sowing places the player's trade goods as pieces: lent commodities alone do not pass."""
    from src.core import active_effects, breakthrough
    from src.core.game_events import Duration
    from src.core.hooks.factions.keleres import AGENT_GRANT

    state = _state(registry)
    state.players["p1"].trade_goods = 0
    state.players["p1"].commodities = 2
    state.players["p3"].faction = "keleresa"
    active_effects.add_effect(
        state, AGENT_GRANT, Duration.GAME, owner="p1",
        data={"by": "p3", "commodities_as_trade_goods": True},
    )
    breakthrough.unlock_breakthrough(state, registry, "p1")
    assert not _offers(state, "p1", "The Sowing")
    owned = _state(registry)
    owned.players["p1"].trade_goods = 2
    breakthrough.unlock_breakthrough(owned, registry, "p1")
    assert _offers(owned, "p1", "The Sowing")


def test_malevolency_playable_with_lent_commodities_only(
    registry: StaticDataRegistry,
) -> None:
    """Malevolency's play condition counts the opt-in like its form: p2 pays 1 influence with
    lent commodities alone (Xander agent of p3) and gives the card to a neighbor."""
    from src.core import active_effects, promissory_play, spend_scope
    from src.core.game_events import Duration
    from src.core.hooks.factions.keleres import AGENT_GRANT

    state = _obsidian(registry)
    state.players["p2"].private.promissory_notes = [fm.MALEVOLENCY]
    state.players["p2"].trade_goods = 0
    state.players["p2"].commodities = 1
    state.players["p2"].exhausted_planets = ["jord"]
    state.players["p3"].faction = "keleresa"
    active_effects.add_effect(
        state, AGENT_GRANT, Duration.GAME, owner="p2",
        data={"by": "p3", "commodities_as_trade_goods": True},
    )
    state.active_player_id = "p2"
    state.players["p2"].took_action_this_turn = True
    state.turn_active_system = "101"  # the end-of-tactical-action window is open
    rows = {r["note_id"]: r for r in promissory_play.playability(state, registry, "p2")}
    assert rows[fm.MALEVOLENCY]["playable"] is True, rows[fm.MALEVOLENCY]["reason"]
    played, implemented = promissory_play.play(
        state, registry, "p2", fm.MALEVOLENCY,
        {"player": "p1", "planets": [], "trade_goods": 1,
         spend_scope.FLAG: spend_scope.YES},
    )
    assert implemented
    assert fm.MALEVOLENCY in played.players["p1"].private.promissory_notes
    assert played.players["p2"].commodities == 0

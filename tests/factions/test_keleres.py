"""The Council Keleres - every faction component (RULES.md 62.25) and the F_keleres rulings.

Scenarios through the real API (offers, window uses, ACTIONs, notes): ``test_flows_keleres.py``.
Statuses without a test: ``tests/rulings_status.json``.

Board: 000 Mecatol Rex, 101 Keleres home (Argent variant: 93new - Valk, Ylir, Avar), 102 empty
(46), 103 empty (47), 104 the rival's home (Sol: Jord), 106 Wellon (19).
"""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from src.core import (
    action_budget,
    action_cards,
    active_effects,
    agenda_phase,
    board_graph,
    breakthrough,
    economy,
    elimination,
    faction_components,
    invasion,
    leaders,
    legendary_planets,
    neighbors,
    objectives,
    offer_inputs,
    offers,
    payment,
    production,
    reaction_cards,
    rules_hooks,
    setup_service,
    spend_scope,
    tactical,
    technology,
    triggers,
    turn_flow,
)
from src.core.game_events import Duration, GameEvent, Moment
from src.core.game_state import (
    ActiveCombat,
    AgendaPhaseState,
    AgendaStep,
    AgendaVote,
    GameState,
    InvasionPhase,
    InvasionState,
    Phase,
    PlayerState,
    SystemState,
)
from src.core.hex_grid import HexGrid
from src.core.hooks.factions import keleres
from src.core.objective_progress import View
from src.core.registry import StaticDataRegistry
from src.core.state_grid import grid_from_state
from tests.factions.completeness import missing_components
from tests.pax_kit import bound_registry
from tests.rulings import ruling

MECATOL, HOME, EMPTY, EMPTY_B, RIVAL, WELLON = "000", "101", "102", "103", "104", "106"
VARIANTS = ("keleresa", "keleresm", "keleresx")
HEROES = {"keleresa": keleres.KUUASI, "keleresm": keleres.HARKA, "keleresx": keleres.ODLYNN}
RIDER_OF = dict(zip(VARIANTS, keleres.RIDERS, strict=True))
PUBLIC_OBJECTIVES: list[str] = []


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    reg = StaticDataRegistry()
    rules_hooks.bind_registry(reg)
    return reg


@pytest.fixture(autouse=True)
def _bound(registry: StaticDataRegistry) -> Iterator[None]:
    rules_hooks.bind_registry(registry)
    yield
    board_graph.bind_grid_provider(None)


def _bind(state: GameState, registry: StaticDataRegistry) -> HexGrid:
    board_graph.bind_grid_provider(lambda: grid_from_state(state, registry))
    return grid_from_state(state, registry)


def _state(registry: StaticDataRegistry, variant: str = "keleresa", other: str = "sol",
           third: str | None = None) -> GameState:
    """p1 = the Keleres (active), p2 = ``other`` at 104, optional p3 = ``third``."""
    kel = registry.factions[variant]
    rival = registry.factions[other]
    home_planets = list(kel.home_planets)
    p1 = PlayerState(player_id="p1", color="red", faction=variant, home_position=HOME,
                     controlled_planets=home_planets)
    p2 = PlayerState(player_id="p2", color="blue", faction=other, home_position=RIVAL,
                     controlled_planets=list(rival.home_planets))
    players = {"p1": p1, "p2": p2}
    if third is not None:
        players["p3"] = PlayerState(player_id="p3", color="green", faction=third)
    systems = {
        MECATOL: SystemState(position=MECATOL, system_id="18"),
        HOME: SystemState(position=HOME, system_id=str(kel.home_system),
                          planet_owners={p: "p1" for p in home_planets},
                          space_units={"p1": {"carrier": 1}}),
        EMPTY: SystemState(position=EMPTY, system_id="46"),
        EMPTY_B: SystemState(position=EMPTY_B, system_id="47"),
        RIVAL: SystemState(position=RIVAL, system_id=str(rival.home_system),
                           planet_owners={p: "p2" for p in rival.home_planets}),
        WELLON: SystemState(position=WELLON, system_id="19"),
    }
    state = GameState(phase=Phase.ACTION, active_player_id="p1", speaker_id="p2",
                      seating_order=list(players), players=players, systems=systems, rng_seed=3)
    for player in state.players.values():
        player.cc_reinf = 8
        player.tactical_cc = 3
        player.leader_states = {}
        player.commodity_value = registry.factions[player.faction or ""].commodities
    _bind(state, registry)
    return state


def _offers(state: GameState, pid: str, label: str) -> list[Any]:
    return [o for o in triggers.offers_for(state, pid) if label in o.label]


def _inputs(state: GameState, registry: StaticDataRegistry, offer: Any) -> list[dict[str, Any]]:
    return offers.offer_view(state, registry, offer)["inputs"]  # type: ignore[no-any-return]


def _accept(state: GameState, pid: str, label: str, params: dict[str, Any] | None = None
            ) -> GameState:
    offer = _offers(state, pid, label)[0]
    return triggers.accept_offer(state, pid, offer.id, params or {})


def _use(state: GameState, registry: StaticDataRegistry, pid: str, kind: str, comp: str,
         params: dict[str, Any] | None = None) -> GameState:
    new_state, _implemented = faction_components.play(state, registry, pid, kind, comp, params)
    return new_state


def _fire(state: GameState, event: GameEvent, moment: Moment, subject: str | None = None,
          **ctx: Any) -> GameState:
    work = state.clone()
    triggers.fire(work, event, moment, subject=subject, ctx=ctx)
    return work


def test_keleres_komplet(registry: StaticDataRegistry) -> None:
    for variant in VARIANTS:
        assert missing_components(registry, variant) == [], variant


# ============================================================================ The Tribunii


@ruling("abilities:the_tribuni#1", "F_keleres/the-tribunii/1")
def test_tribunii_technologie_innych_graczy(registry: StaticDataRegistry) -> None:
    """After every other player has their starting technologies the Keleres takes 2 of theirs
    (non-faction) - a TechnologyOverlay pick, no "Auto"."""
    state = _state(registry, third="letnev")
    state.players["p2"].technologies = ["amd", "nm"]
    state.players["p3"].technologies = ["ps", "amd"]
    work = _fire(state, GameEvent.SETUP, Moment.DURING)
    offer = _offers(work, "p1", "The Tribunii")[0]
    field = _inputs(work, registry, offer)[0]
    # The rule's number, not the constant (user decision 2026-11-30, docs/rules/R16.md:46):
    # if TRIBUNI_TECHS ever drifts from 2, this assertion - not the implementation - is right.
    assert field["min"] == field["max"] == 2
    assert {o["value"] for o in field["options"]} == {"amd", "nm", "ps"}
    assert "auto" not in field
    after = triggers.accept_offer(work, "p1", offer.id, {"technologies": ["nm", "ps"]})
    assert after.players["p1"].technologies == ["nm", "ps"]
    with pytest.raises(ValueError, match="Wrong number"):
        triggers.accept_offer(work, "p1", offer.id, {"technologies": ["nm"]})


@ruling("F_keleres/the-tribunii/2")
def test_tribunii_jedna_unikalna_technologia(registry: StaticDataRegistry) -> None:
    state = _state(registry, third="letnev")
    state.players["p2"].technologies = ["amd"]
    state.players["p3"].technologies = ["amd"]
    work = _fire(state, GameEvent.SETUP, Moment.DURING)
    assert work.players["p1"].technologies == ["amd"]  # the one legal answer


@ruling("abilities:the_tribuni#1", "abilities:the_tribuni#2", "abilities:the_tribuni#3")
def test_tribunii_bohater_nieuzywanej_frakcji(registry: StaticDataRegistry) -> None:
    """The variant IS the hero: its mentor (from the data's faction name) must be unused; the
    variant brings that faction's home system; the other heroes are not in the game."""
    assert setup_service.variant_mentor(registry, "keleresm") == "mentak"
    assert setup_service.variant_mentor(registry, "keleresx") == "xxcha"
    assert setup_service.variant_mentor(registry, "keleresa") == "argent"
    assert setup_service.variant_mentor(registry, "sol") is None
    import random
    from types import SimpleNamespace

    def seat(faction: str | None) -> Any:
        return SimpleNamespace(faction_id=faction, starting_tech=None)

    seats = [seat("keleresm"), seat("mentak")]

    with pytest.raises(ValueError, match="unused faction"):
        setup_service._resolve_factions(seats, ["p1", "p2"], registry, random.Random(1))
    for seed in range(12):
        picked = setup_service._resolve_factions(
            [seat(None), seat("argent")], ["p1", "p2"], registry, random.Random(seed),
        )
        assert picked[0] != "keleresa"  # Argent is seated: never its Keleres
    for variant, hero in HEROES.items():
        faction = registry.factions[variant]
        assert faction.home_system  # "take that faction's home system"
        bundle = registry.catalog.faction_bundle(variant)
        heroes = [leader.id for leader in bundle.leaders if leader.type == "hero"]
        assert heroes == [hero]  # "The unchosen Keleres heroes are not used"


@ruling("abilities:the_tribuni#2")
def test_tribunii_tokeny_dowodzenia_i_kontroli_mentora(registry: StaticDataRegistry) -> None:
    """The token sub-clause of the asset text: "take that faction's home system, command
    tokens, and control tokens" (abilities:the_tribuni#2, assets/data/abilities/other.json).

    The engine does not model a per-faction plastic supply (tests/rulings_status.json,
    R_command_tokens/notes/1), so the clause is realised by the standard setup every player
    receives through ``faction_setup.apply_setup_to_state`` (the path ``new_game`` uses):
    the variant's home system mirrors the mentor's planet for planet (registry values, the
    Keleres-suffixed planet ids), every home planet starts controlled by the Keleres player
    (the control tokens), and the full starting command-token allocation is on the sheet
    (3 tactical / 3 fleet / 2 strategic) with 8 in reinforcements."""
    from src.core import command_tokens, faction_setup

    for variant in VARIANTS:
        mentor = setup_service.variant_mentor(registry, variant)
        assert mentor is not None, variant
        faction = registry.factions[variant]
        mentor_faction = registry.factions[mentor]
        mentor_values = [
            (registry.planets[p].resources, registry.planets[p].influence)
            for p in mentor_faction.home_planets
        ]
        variant_values = [
            (registry.planets[p].resources, registry.planets[p].influence)
            for p in faction.home_planets
        ]
        assert variant_values == mentor_values, variant  # the mentor's home system, mirrored

        state = faction_setup.apply_setup_to_state(
            GameState(), player_id="p1", color="red", faction=faction, home_position=HOME,
        )
        system = state.systems[HOME]
        assert system.system_id == faction.home_system, variant
        # Control tokens: every home planet of the mentor's system starts controlled.
        assert state.players["p1"].controlled_planets == faction.home_planets, variant
        assert system.planet_owners == {p: "p1" for p in faction.home_planets}, variant
        # Command tokens: the starting allocation, sheet + reinforcements.
        assert command_tokens.pool_count(state, "p1", "tactical") == 3, variant
        assert command_tokens.pool_count(state, "p1", "fleet") == 3, variant
        assert command_tokens.pool_count(state, "p1", "strategic") == 2, variant
        assert command_tokens.reinforcements(state, "p1") == 8, variant


def test_tribunii_liczba_technologii_to_decyzja_uzytkownika() -> None:
    """T-0363: the "2 technologies" of The Tribunii is the user's decision recorded in
    docs/rules/R16.md (2026-11-30, R16.md:46), not an assumption - the constant's comment
    in keleres.py must cite it and carry no ASSUMPTION marker."""
    source = Path(keleres.__file__).read_text(encoding="utf-8")
    line = next(ln for ln in source.splitlines() if ln.startswith("TRIBUNI_TECHS ="))
    assert "R16" in line
    assert "2026-11-30" in line
    assert "ASSUMPTION" not in line


# ======================================================================= Council Patronage


@ruling("abilities:council_patronage#1", "F_keleres/council-patronage/1",
        "F_keleres/council-patronage/2")
def test_council_patronage_start_fazy_strategii(registry: StaticDataRegistry) -> None:
    state = _state(registry)
    state.phase = Phase.STRATEGY
    state.players["p1"].commodities = state.players["p1"].commodity_value  # already at the max
    before = state.replenish_seq.get("p1", 0)
    work = _fire(state, GameEvent.PHASE, Moment.START, phase="strategy")
    assert work.players["p1"].trade_goods == 1
    assert work.replenish_seq.get("p1", 0) == before + 1  # replenished even at the maximum
    assert not _offers(work, "p1", "Council Patronage")  # mandatory, no decision
    state.players["p1"].commodities = 0
    work = _fire(state, GameEvent.PHASE, Moment.START, phase="strategy")
    assert work.players["p1"].commodities == work.players["p1"].commodity_value


# ============================================================================= Law's Order


def _laws_order(state: GameState, pay: str = "trade_good") -> GameState:
    work = _fire(state, GameEvent.TURN, Moment.START, "p2", player="p2")
    return _accept(work, "p1", "Law's Order", {"pay": pay})


@ruling("abilities:laws_order#1", "F_keleres/laws-order/1", "F_keleres/laws-order/2",
        "F_keleres/laws-order/3")
def test_laws_order_wszystkie_prawa_puste_do_konca_tury(registry: StaticDataRegistry) -> None:
    state = _state(registry)
    state.decks.agenda_laws = {"regulations": "for", "censure": "p2"}
    state.players["p1"].trade_goods = 2
    law_sources = {rules_hooks.HookSource(rules_hooks.SOURCE_AGENDA, "regulations"),
                   rules_hooks.HookSource(rules_hooks.SOURCE_AGENDA, "censure")}
    assert law_sources <= rules_hooks.owned_sources(state, "p2")
    work = _laws_order(state)
    assert work.players["p1"].trade_goods == 1
    for pid in ("p1", "p2"):  # every player, every law
        assert not law_sources & rules_hooks.owned_sources(work, pid)
    assert action_cards.forbidden_reason(work, "p2") is None  # Censure blank
    from src.core.hooks import agendas_laws

    assert agendas_laws._law(work, "regulations") is None
    ended = _fire(work, GameEvent.TURN, Moment.END, "p2", player="p2")
    assert law_sources <= rules_hooks.owned_sources(ended, "p2")


def test_laws_order_waluta_auto_i_brak_praw(registry: StaticDataRegistry) -> None:
    """⚠️ ASSUMPTION RULES.md 62.25: not offered without laws; "Auto" spends a commodity."""
    state = _state(registry)
    state.players["p1"].commodities = 1
    work = _fire(state, GameEvent.TURN, Moment.START, "p2", player="p2")
    assert not _offers(work, "p1", "Law's Order")
    state.decks.agenda_laws = {"regulations": "for"}
    work = _fire(state, GameEvent.TURN, Moment.START, "p2", player="p2")
    field = _inputs(work, registry, _offers(work, "p1", "Law's Order")[0])[0]
    assert field["auto"] == "commodity"
    after = _accept(work, "p1", "Law's Order", {"pay": "commodity"})
    assert after.players["p1"].commodities == 0


@ruling("F_keleres/laws-order/4", "F_keleres/laws-order/4.1")
def test_laws_order_political_censure_bez_utraty_punktu(registry: StaticDataRegistry) -> None:
    state = _state(registry)
    state.decks.agenda_laws = {"censure": "p1"}
    objectives.award_points(state, "p1", 1, source="agendas:censure")
    state.players["p1"].trade_goods = 1
    assert action_cards.forbidden_reason(state, "p1") is not None
    work = _laws_order(state)
    assert action_cards.forbidden_reason(work, "p1") is None  # may use action cards
    points = work.players["p1"].victory_points
    agenda_phase.repeal_law(work, "censure")  # Repeal Law this turn
    assert "censure" not in work.decks.agenda_laws
    assert work.players["p1"].victory_points == points  # no victory point lost


# ========================================================================= Executive Order


def _executive(registry: StaticDataRegistry, deck: list[str], *, other: str = "sol",
               third: str | None = None, side: str = "top") -> GameState:
    state = _state(registry, other=other, third=third)
    state.players["p1"].technologies = ["executiveorder"]
    state.decks.agenda_deck = list(deck)
    state.decks.agenda_deck_seeded = True
    return _play_eo(state, registry, side)


def _play_eo(state: GameState, registry: StaticDataRegistry, side: str) -> GameState:
    from src.core import component_action

    return component_action.play_component_action(
        state, "p1", "executiveorder", params={"card": side}
    )


@ruling("technologies:executiveorder#1", "technologies:executiveorder#2")
def test_executive_order_glosowanie_jak_mowca(registry: StaticDataRegistry) -> None:
    state = _executive(registry, ["regulations", "mutiny"], side="bottom")
    agenda = state.agenda
    assert agenda is not None and agenda.agenda_id == "mutiny" and agenda.executive == "p1"
    assert state.phase is Phase.ACTION
    assert "executiveorder" in state.players["p1"].exhausted_technologies
    assert agenda.vote_order == ["p2", "p1"]  # the Keleres is the speaker: votes last
    assert agenda_phase.agenda_speaker(state) == "p1"
    assert state.active_player_id == "p1"  # a voter never becomes the active player
    with pytest.raises(ValueError, match="Executive Order agenda"):
        turn_flow.end_turn(state, "p1")
    with pytest.raises(ValueError, match="Executive Order agenda"):
        action_budget.require_free_action(state, "p2")
    state = agenda_phase.abstain(state, registry, "p2")
    state = agenda_phase.abstain(state, registry, "p1")
    assert state.agenda is not None and state.agenda.step is AgendaStep.TIEBREAK
    state = agenda_phase.decide_tie(state, registry, "p1", "for")
    if state.agenda is not None and state.agenda.step is AgendaStep.COUNTED:
        state = agenda_phase.confirm_outcome(state, registry, "p1")
    state = agenda_phase.continue_agenda(state, registry, "p1")
    assert state.agenda is None and state.phase is Phase.ACTION
    assert state.active_player_id == "p1"


@ruling("technologies:executiveorder#3")
def test_executive_order_trade_goods_i_zasoby_jako_glosy(registry: StaticDataRegistry) -> None:
    state = _executive(registry, ["regulations"])
    state.players["p1"].trade_goods = 3
    rows = {r["planet"]: r["influence"] for r in agenda_phase.voting_planets(state, registry, "p1")}
    planet = registry.planets["valkk"]
    assert rows["valkk"] == max(planet.influence or 0, planet.resources or 0)
    assert agenda_phase.trade_goods_as_votes(state, "p1") == 3
    assert agenda_phase.trade_goods_as_votes(state, "p2") == 0
    state = agenda_phase.abstain(state, registry, "p2")
    state = agenda_phase.cast_vote(state, registry, "p1", "for", ["valkk"], trade_goods=2)
    assert state.players["p1"].trade_goods == 1
    assert state.agenda is not None and state.agenda.step is AgendaStep.COUNTED
    state = agenda_phase.confirm_outcome(state, registry, "p1")
    assert state.agenda is not None
    votes = state.agenda.history[-1]["votes"]["p1"]["votes"] if state.agenda.history else 0
    assert votes == rows["valkk"] + 2


@ruling("F_keleres/executive-order/1")
def test_executive_order_ridery_grywalne(registry: StaticDataRegistry) -> None:
    state = _executive(registry, ["regulations"])
    windows = {(w.event, w.moment) for w in reaction_cards.open_windows(state)}
    assert (GameEvent.AGENDA_REVEALED, Moment.AFTER) in windows


@ruling("F_keleres/executive-order/2")
def test_executive_order_karta_bez_praw_odkrywa_kolejna(registry: StaticDataRegistry) -> None:
    state = _executive(registry, ["abolishment", "regulations"])
    assert state.agenda is not None and state.agenda.agenda_id == "regulations"
    assert "abolishment" in state.decks.agenda_discard


def test_executive_order_bottom_draw_hides_the_bottom_agenda(
    registry: StaticDataRegistry,
) -> None:
    """T-0191 (official fix): pok.json notes - a bottom-drawn Covert Legislation hides the bottom
    card of the deck too. The official game has no Emergency Session, so nothing else changes."""
    state = _executive(registry, ["mutiny", "covert"], side="bottom")
    assert state.agenda is not None
    assert state.agenda.agenda_id == "covert"  # the bottom card of the deck
    assert state.agenda.covert_card == "mutiny"  # the hidden agenda follows it to the bottom
    assert state.decks.agenda_deck == []


@ruling("F_keleres/executive-order/3")
def test_executive_order_miscount_glosowanie_w_tej_samej_akcji(
    registry: StaticDataRegistry,
) -> None:
    state = _executive(registry, ["regulations"])
    state.decks.agenda_laws = {"censure": "p2"}
    assert state.agenda is not None
    state.agenda.step = AgendaStep.RESOLVED
    agenda_phase.schedule_revote(state, "censure")
    after = agenda_phase.continue_agenda(state, registry, "p1")
    assert after.agenda is not None and after.agenda.agenda_id == "censure"
    assert after.agenda.executive == "p1" and after.phase is Phase.ACTION


@ruling("F_keleres/executive-order/5")
def test_executive_order_bez_representative_government(registry: StaticDataRegistry) -> None:
    state = _executive(registry, ["mutiny"])
    state.decks.agenda_laws = {"rep_govt": "for"}
    assert not agenda_phase.single_vote(state, "p2")
    state.agenda = None
    state.phase = Phase.AGENDA
    state.agenda = AgendaPhaseState(step=AgendaStep.VOTE, agenda_id="mutiny")
    assert agenda_phase.single_vote(state, "p2")


@ruling("F_keleres/executive-order/10")
def test_executive_order_argent_nie_glosuje_pierwszy(registry: StaticDataRegistry) -> None:
    state = _executive(registry, ["mutiny"], other="argent", third="letnev")
    assert state.agenda is not None
    assert state.agenda.vote_order == ["p2", "p3", "p1"]  # seat order, the Keleres last
    state.agenda = None
    state.phase = Phase.AGENDA
    state.speaker_id = "p3"
    assert agenda_phase.vote_order(state)[0] == "p2"  # in the agenda phase Zeal: first


@ruling("F_keleres/executive-order/6", "F_keleres/executive-order/7")
def test_executive_order_bez_dictate_policy_i_drive_the_debate(
    registry: StaticDataRegistry,
) -> None:
    from src.core import objective_events

    state = _executive(registry, ["mutiny"])
    state.players["p1"].private.secret_objectives = ["dp", "dtd"]
    state.decks.agenda_laws = {"regulations": "for", "censure": "p2", "rep_govt": "for"}
    objective_events.on_laws_changed(state)
    objective_events.on_agenda_resolving(state, "player", "p1")
    assert not state.players["p1"].private.claimable_objectives


@ruling("F_keleres/executive-order/9")
def test_executive_order_efekt_na_start_fazy_strategii(registry: StaticDataRegistry) -> None:
    state = _executive(registry, ["arms_reduction"])
    state = agenda_phase.abstain(state, registry, "p2")
    state = agenda_phase.abstain(state, registry, "p1")
    state = agenda_phase.decide_tie(state, registry, "p1", "against")
    if state.agenda is not None and state.agenda.step is AgendaStep.COUNTED:
        state = agenda_phase.confirm_outcome(state, registry, "p1")
    state = agenda_phase.continue_agenda(state, registry, "p1")
    assert any("arms_reduction" in e.key for e in state.active_effects)  # still scheduled


@ruling("C_agendas/public-execution/2")
def test_public_execution_w_fazie_akcji_nie_blokuje_fazy_agendy(
    registry: StaticDataRegistry,
) -> None:
    state = _executive(registry, ["mutiny"])
    assert state.agenda is not None
    agenda_phase.block_voter_for_phase(state, "p2")
    state.agenda.step = AgendaStep.RESOLVED
    after = agenda_phase.continue_agenda(state, registry, "p1")
    assert after.agenda is None  # the executive session ends - phase_blocked goes with it
    after.phase = Phase.AGENDA
    after.agenda = AgendaPhaseState(step=AgendaStep.REVEAL)
    after.decks.agenda_deck = ["mutiny"]
    after.decks.agenda_deck_seeded = True
    opened = agenda_phase.reveal_agenda(after, registry, "p2")
    assert opened.agenda is not None and "p2" not in opened.agenda.blocked


def test_executive_order_nie_rusza_pasow(registry: StaticDataRegistry) -> None:
    state = _state(registry)
    state.players["p1"].transacted_with = ["p2"]
    state.players["p1"].technologies = ["executiveorder"]
    state.players["p2"].passed = True
    state.decks.agenda_deck = ["mutiny"]
    state.decks.agenda_deck_seeded = True
    state = _play_eo(state, registry, "top")
    state = agenda_phase.abstain(state, registry, "p2")
    state = agenda_phase.abstain(state, registry, "p1")
    assert state.players["p2"].passed and not state.players["p1"].passed
    assert state.players["p1"].transacted_with == ["p2"]  # still 1 transaction per turn


def test_executive_order_bot_glosuje_i_suffi_an_po_agendzie(registry: StaticDataRegistry) -> None:
    """Bots run the agenda in the action phase; the component action ends with the agenda."""
    from src.engine import actions as act
    from src.engine import legal

    state = _state(registry)
    ctx = act.EngineContext(registry=registry, grid=HexGrid())
    state.players["p1"].technologies = ["executiveorder"]
    state.players["p1"].leader_states = {keleres.COMMANDER: "unlocked"}
    state.decks.agenda_deck = ["mutiny"]
    state.decks.agenda_deck_seeded = True
    state = _play_eo(state, registry, "top")
    p2_actions = legal._agenda_phase(state, ctx, "p2")
    assert act.AgendaAbstain(player_id="p2") in p2_actions
    assert all(isinstance(a, act.AgendaAbstain | act.AgendaVote) for a in p2_actions)
    assert legal._agenda_phase(state, ctx, "p1") == []
    assert not _offers(state, "p1", "Suffi An")
    assert state.agenda is not None
    state.agenda.step = AgendaStep.RESOLVED
    assert legal._agenda_phase(state, ctx, "p1") == [act.AgendaContinue(player_id="p1")]
    after = agenda_phase.continue_agenda(state, registry, "p1")
    assert _offers(after, "p1", "Suffi An")


@ruling("F_keleres/executive-order/4")
def test_executive_order_kolejnosc_inicjatywy(registry: StaticDataRegistry) -> None:
    """Multi-player outcomes resolve in initiative order, whatever the Keleres' initiative."""
    state = _executive(registry, ["mutiny"], third="letnev")
    for pid, card in (("p1", 8), ("p2", 5), ("p3", 1)):
        state.players[pid].strategy_cards = [card]
    assert triggers.resolution_order(state)[0] == "p1"  # normally from the active player
    assert state.agenda is not None
    state.agenda.resolving = "mutiny"
    assert triggers.resolution_order(state) == ["p3", "p2", "p1"]


@ruling("F_keleres/executive-order/8")
def test_executive_order_koniec_nastepnej_fazy_agendy(registry: StaticDataRegistry) -> None:
    """Checks and Balances "Against" waits for the end of the NEXT agenda phase."""
    state = _executive(registry, ["checks"])
    work = _fire(state, GameEvent.AGENDA_OUTCOME_RESOLVED, Moment.DURING, agenda="checks",
                 outcome="against")

    def limited(s: GameState) -> bool:
        return bool(rules_hooks.forbidden(rules_hooks.POINT_PLANETS_READY_LIMIT, s, "p2"))

    if not limited(work):  # the card is the source only while it resolves
        assert state.agenda is not None
        state.agenda.resolving = "checks"
        work = _fire(state, GameEvent.AGENDA_OUTCOME_RESOLVED, Moment.DURING, agenda="checks",
                     outcome="against")
    work = _fire(work, GameEvent.PHASE, Moment.END, phase="action")
    assert limited(work)
    work = _fire(work, GameEvent.PHASE, Moment.END, phase="agenda")
    assert not limited(work)


# ================================================================ Agency Supply Network


WELLON_DOCK = f"{WELLON}|wellon|spacedock"


def test_asn_jedna_jednostka_a_nie_caly_system(registry: StaticDataRegistry) -> None:
    """"another of your UNIT'S PRODUCTION abilities": one dock, not both of the system; outside a
    tactical action another unit of the same system qualifies."""
    state = _asn_state(registry)
    state.active_system = None
    state.systems[HOME].planet_units["ylirk"] = {"p1": {"spacedock": 1}}
    ctx = {"player": "p1", "position": HOME, "producers": ["valkk|spacedock"]}
    units = keleres.asn_units(state, registry, "p1", ctx)
    assert set(units) == {f"{HOME}|ylirk|spacedock", WELLON_DOCK}
    work = _fire(state, GameEvent.PRODUCTION_USED, Moment.AFTER, "p1", **ctx)
    after = _accept(work, "p1", "Agency Supply Network", {"unit": f"{HOME}|ylirk|spacedock"})
    found = production.producers(after, registry, "p1", HOME)
    assert [(p.zone, p.count) for p in found] == [("ylirk", 1)]


def _asn_state(registry: StaticDataRegistry) -> GameState:
    state = _state(registry)
    state.players["p1"].technologies = ["asn"]
    state.systems[HOME].planet_units = {"valkk": {"p1": {"spacedock": 1}}}
    state.systems[WELLON].planet_owners = {"wellon": "p1"}
    state.systems[WELLON].planet_units = {"wellon": {"p1": {"spacedock": 1}}}
    state.players["p1"].controlled_planets.append("wellon")
    state.active_system = HOME
    state.production_used = 2
    return state


@ruling("technologies:asn#1", "technologies:asn#2", "F_keleres/agency-supply-network/2",
        "F_keleres/agency-supply-network/2.1", "F_keleres/agency-supply-network/4",
        "F_keleres/agency-supply-network/4.1")
def test_asn_druga_produkcja_raz_na_akcje(registry: StaticDataRegistry) -> None:
    state = _asn_state(registry)
    state.players["p1"].actions_this_turn = 1
    work = _fire(state, GameEvent.PRODUCTION_USED, Moment.AFTER, "p1", player="p1",
                 position=HOME)
    offer = _offers(work, "p1", "Agency Supply Network")[0]
    options = [o["value"] for o in _inputs(work, registry, offer)[0]["options"]]
    assert options == [WELLON_DOCK]  # nothing of the active system (2.1)
    after = triggers.accept_offer(work, "p1", offer.id, {"unit": WELLON_DOCK})
    grant = after.production_grant
    assert grant is not None and grant.position == WELLON and grant.standalone
    assert grant.restore_used == 2 and after.production_used == 0  # own, separate counter
    again = _fire(after, GameEvent.PRODUCTION_USED, Moment.AFTER, "p1", player="p1",
                  position=WELLON)
    assert not _offers(again, "p1", "Agency Supply Network")  # once per action
    finished = production.skip_grant(after)
    assert finished.production_grant is None and finished.production_used == 2
    finished.players["p1"].actions_this_turn = 2  # the next action
    later = _fire(finished, GameEvent.PRODUCTION_USED, Moment.AFTER, "p1", player="p1",
                  position=HOME)
    assert _offers(later, "p1", "Agency Supply Network")


@ruling("F_keleres/agency-supply-network/1", "F_keleres/custodia-vigilia/9.1")
def test_asn_produkcja_odpala_production_used(registry: StaticDataRegistry) -> None:
    """The second PRODUCTION is a normal one: "when/after a unit uses PRODUCTION" abilities
    (Sarween Tools, ASN's own window) trigger again - the grant is standalone, not a card grant."""
    state = _asn_state(registry)
    state.production_grant = None
    work = _fire(state, GameEvent.PRODUCTION_USED, Moment.AFTER, "p1", player="p1",
                 position=HOME)
    after = _accept(work, "p1", "Agency Supply Network", {"unit": WELLON_DOCK})
    assert production.active_grant(after, "p1") is None  # normal PRODUCTION rules apply
    assert production.standalone_grant(after) is not None


@ruling("F_keleres/agency-supply-network/3", "F_keleres/custodia-vigilia/9")
def test_asn_mecatol_z_custodia_vigilia(registry: StaticDataRegistry) -> None:
    state = _asn_state(registry)
    state.systems[MECATOL].planet_owners = {"mr": "p1"}
    state.offboard_planets = {legendary_planets.CUSTODIAN_FAVOUR_PLANET: "p1"}
    state.players["p1"].controlled_planets += ["mr", legendary_planets.CUSTODIAN_FAVOUR_PLANET]
    found = production.producers(state, registry, "p1", MECATOL)
    assert found and found[0].zone == "mr"  # Mecatol produces like a unit would
    home = keleres.asn_units(state, registry, "p1", {"player": "p1", "position": HOME})
    assert f"{MECATOL}|mr|mr" in home
    back = keleres.asn_units(state, registry, "p1", {"player": "p1", "position": MECATOL})
    assert f"{HOME}|valkk|spacedock" in back


# ============================================================ Xander Alexin Victori III


def _xander(state: GameState, pid: str = "p1") -> str:
    return str(state.players[pid].leader_states.get(keleres.AGENT, "unlocked"))


@ruling("leaders:keleresagent#1", "F_keleres/xander-alexin-victori-iii/1")
def test_xander_jedno_wydanie(registry: StaticDataRegistry) -> None:
    """Exhausted at the moment commodities are spent as trade goods, only for that spend."""
    state = _state(registry)
    state.players["p1"].commodities = 3
    state.players["p1"].trade_goods = 0
    work = state.clone()
    assert economy.spendable_trade_goods(work, "p1") == 0  # no opt-in: nothing pre-activated
    assert economy.lendable_commodities(work, "p1") == 3
    with spend_scope.commodities_as_trade_goods("p1"):
        assert economy.spendable_trade_goods(work, "p1") == 3
        economy.spend_as_trade_goods(work, "p1", 2)
        assert _xander(work) == "exhausted"
        assert economy.spendable_trade_goods(work, "p1") == 0  # a single instance
        with pytest.raises(ValueError, match="Not enough trade goods"):
            economy.spend_as_trade_goods(work, "p1", 1)
    assert work.players["p1"].commodities == 1
    assert not any(e.key.startswith(f"leaders:{keleres.AGENT}") for e in work.active_effects)


def test_xander_tylko_trade_goods_nie_wyczerpuje(registry: StaticDataRegistry) -> None:
    """Opting in but paying with trade goods only: no commodities spent, Xander stays ready."""
    state = _state(registry)
    state.players["p1"].commodities = 3
    state.players["p1"].trade_goods = 2
    work = state.clone()
    with spend_scope.commodities_as_trade_goods("p1"):
        economy.spend_as_trade_goods(work, "p1", 2)
    assert _xander(work) != "exhausted"
    assert work.players["p1"].commodities == 3


def test_xander_cala_platnosc_produkcji(registry: StaticDataRegistry) -> None:
    """One payment (PRODUCTION: planets + trade goods) is one instance of spending."""
    state = _state(registry)
    state.players["p1"].commodities = 2
    state.players["p1"].trade_goods = 1
    assert payment.validate_payment(state, registry, "p1", "resources", [], 1) == 1
    with pytest.raises(ValueError, match="Not enough trade goods"):
        payment.validate_payment(state, registry, "p1", "resources", [], 3)
    work = state.clone()
    with spend_scope.commodities_as_trade_goods("p1"):
        assert payment.validate_payment(work, registry, "p1", "resources", [], 3) == 3
        payment.apply_payment(work, "p1", [], 3)
    assert (work.players["p1"].trade_goods, work.players["p1"].commodities) == (0, 0)
    assert _xander(work) == "exhausted"


def test_xander_zgoda_dla_innego_gracza(registry: StaticDataRegistry) -> None:
    """Agreeing to another player's request only approves them: the card is exhausted when they
    spend commodities (objective "spend trade goods"), and nothing lingers afterwards."""
    from src.core import hex_grid, objective_payment

    state = _state(registry)
    state.players["p2"].trade_goods = 2
    state.players["p2"].commodities = 4
    with spend_scope.commodities_as_trade_goods("p2"):
        assert economy.spendable_trade_goods(state, "p2") == 2  # not approved
    work = _use(state, registry, "p1", "leader", keleres.AGENT, {"target": "p2"})
    assert _xander(work) != "exhausted"  # approval only - exhausted at the spend
    assert economy.spendable_trade_goods(work, "p2") == 2  # p2 has not opted in
    with spend_scope.commodities_as_trade_goods("p2"):
        paid = objective_payment.pay_for_objective(
            work, registry, hex_grid.HexGrid(), "p2", "trade_routes"
        )
    assert paid.players["p2"].trade_goods == 0
    assert paid.players["p2"].commodities == 1
    assert _xander(paid) == "exhausted"
    assert not any(e.key == keleres.AGENT_GRANT for e in paid.active_effects)
    with spend_scope.commodities_as_trade_goods("p2"):
        assert economy.spendable_trade_goods(paid, "p2") == 0


def test_xander_own_spend_drops_the_approval(registry: StaticDataRegistry) -> None:
    """The owner spends Xander themselves: an unused approval for another player is gone too, so
    readying Xander later in the same phase does not revive it."""
    state = _state(registry)
    state.players["p1"].commodities = 3
    state.players["p1"].trade_goods = 0
    work = _use(state, registry, "p1", "leader", keleres.AGENT, {"target": "p2"})
    assert any(e.key == keleres.AGENT_GRANT for e in work.active_effects)
    with spend_scope.commodities_as_trade_goods("p1"):
        economy.spend_as_trade_goods(work, "p1", 2)
    assert _xander(work) == "exhausted"
    assert not any(e.key == keleres.AGENT_GRANT for e in work.active_effects)


def test_xander_wlasciciel_nie_jest_celem(registry: StaticDataRegistry) -> None:
    """The owner uses the payment toggle; the approval form offers only the other players."""
    state = _state(registry)
    inputs = keleres.agent_inputs(state, registry, "p1")
    assert [o["value"] for o in inputs[0]["options"]] == ["p2"]
    with pytest.raises(ValueError):
        _use(state, registry, "p1", "leader", keleres.AGENT, {"target": "p1"})


def test_xander_karta_czekajaca_na_sabotage(registry: StaticDataRegistry) -> None:
    """The opt-in is part of the card's answer: it still holds when the held card resolves in a
    later request, and nothing is paid before that."""
    from src.core import card_hold
    from src.core.hooks.action_cards_board import mercenary_targets

    state = _state(registry)
    state.players["p1"].commodities, state.players["p1"].trade_goods = 2, 0
    state.players["p1"].private.action_cards = ["mercenarycontract"]
    state.players["p2"].private.action_cards = ["sabo1"]
    state.decks.action_card_deck = ["sabo2"]  # a Sabotage is still possible
    with spend_scope.potential():
        position, planet = mercenary_targets(state, registry, "p1")[0]
    _ok, inputs = action_cards.card_inputs(state, registry, "p1", "mercenarycontract")
    assert inputs[0]["key"] == spend_scope.FLAG
    assert [o["value"] for o in inputs[0]["options"]] == [spend_scope.YES]  # no other way to pay
    target = {"position": position, "planet": planet}
    with pytest.raises(ValueError):  # not opted in: refused when played, not when it resolves
        action_cards.play_action_card(
            state, registry, "p1", "mercenarycontract", target, now=100.0
        )
    held, _ = action_cards.play_action_card(
        state, registry, "p1", "mercenarycontract",
        {**target, spend_scope.FLAG: spend_scope.YES}, now=100.0,
    )
    assert held.held_play is not None
    assert held.players["p1"].commodities == 2 and _xander(held) != "exhausted"
    done = card_hold.resolve(GameState.model_validate(held.model_dump()), registry)
    assert done.players["p1"].commodities == 0 and _xander(done) == "exhausted"


def test_xander_munitions_nie_za_pozyczone_kommodity(registry: StaticDataRegistry) -> None:
    """Munitions Reserves spends 2 trade goods as such (T-0916): lent commodities alone are
    never offered; own trade goods pay it with no toggle."""
    state = _state(registry, other="letnev")
    state.players["p2"].commodities, state.players["p2"].trade_goods = 2, 0
    ctx = {"kind": "space", "attacker": "p1", "defender": "p2", "player": "p1", "position": EMPTY}
    hook = next(h for h in rules_hooks._REGISTRY
                if h.covers == "abilities:munitions" and h.optional)
    assert hook.condition is not None and hook.inputs is not None
    assert not hook.condition(state, "p2", ctx)  # not approved
    state = _use(state, registry, "p1", "leader", keleres.AGENT, {"target": "p2"})
    assert not hook.condition(state, "p2", ctx)  # commodities are not trade goods as such
    assert hook.inputs(state, registry, "p2", ctx) == []
    state.players["p2"].trade_goods = 2  # own trade goods cover it: no toggle to ask
    assert hook.condition(state, "p2", ctx)
    assert hook.inputs(state, registry, "p2", ctx) == []


def test_xander_limit_formularza_bez_zgody(registry: StaticDataRegistry) -> None:
    """Without the toggle the form keeps its old limit and "Auto"; with it, commodities count."""
    from src.core import spend_forms

    state = _state(registry)
    state.players["p1"].commodities, state.players["p1"].trade_goods = 3, 1

    def make() -> list[dict[str, Any]]:
        most = economy.spendable_trade_goods(state, "p1")
        return [offer_inputs.number("trade_goods", "Trade goods", 0, most, auto=most)]

    inputs = spend_forms.build(state, "p1", make)
    assert (inputs[1]["max"], inputs[1]["baseMax"], inputs[1]["auto"]) == (4, 1, 1)
    with pytest.raises(ValueError, match="out of range"):
        offer_inputs.validate_params(inputs, {"trade_goods": 2})
    assert offer_inputs.validate_params(inputs, {}) == {"trade_goods": 1}
    answer = {spend_scope.FLAG: spend_scope.YES, "trade_goods": 4}
    assert offer_inputs.validate_params(inputs, answer) == answer
    state.players["p1"].leader_states[keleres.AGENT] = "exhausted"
    assert len(spend_forms.build(state, "p1", make)) == 1  # no toggle


def test_xander_podglad_nigdy_nie_placi(registry: StaticDataRegistry) -> None:
    """``potential()`` only answers "could they pay?" - it never pays."""
    state = _state(registry)
    state.players["p1"].commodities, state.players["p1"].trade_goods = 3, 0
    with spend_scope.potential():
        assert economy.spendable_trade_goods(state, "p1") == 3
        with pytest.raises(ValueError, match="Not enough trade goods"):
            economy.spend_as_trade_goods(state, "p1", 1)
    assert state.players["p1"].commodities == 3 and _xander(state) != "exhausted"


def test_xander_leadership_szkic(registry: StaticDataRegistry) -> None:
    """Leadership pays at the end of the primary: its draft keeps the opt-in."""
    from src.core.strategy_cards import leadership
    from src.core.strategy_cards.base import CardContext

    state = _state(registry)
    state.players["p1"].commodities, state.players["p1"].trade_goods = 3, 0
    ctx = CardContext(registry, None)
    payload = {"planets": [], "trade_goods": 3}
    with pytest.raises(ValueError, match="Not enough trade goods"):
        leadership._on_step(state, ctx, "p1", "spend_influence", {}, payload)
    draft: dict[str, Any] = {}
    leadership._on_step(
        state, ctx, "p1", "spend_influence", draft, {**payload, spend_scope.FLAG: True}
    )
    assert _xander(state) != "exhausted"  # nothing is spent yet
    draft["pools"] = {"tactical": draft["gain"]}
    leadership._primary(state, ctx, "p1", draft)
    assert state.players["p1"].commodities == 0 and _xander(state) == "exhausted"


def test_xander_zwrot_oddaje_commodities(registry: StaticDataRegistry) -> None:
    """A refund never turns a spent commodity into a trade good."""
    state = _state(registry)
    state.players["p1"].commodities, state.players["p1"].trade_goods = 2, 1
    with spend_scope.commodities_as_trade_goods("p1"):
        commodities = economy.spend_as_trade_goods(state, "p1", 3)
    assert commodities == 2
    economy.refund_spent(state, "p1", 3, spent=3, commodities=commodities)
    assert (state.players["p1"].trade_goods, state.players["p1"].commodities) == (1, 2)


def test_xander_cel_punktowania_widzi_commodities(registry: StaticDataRegistry) -> None:
    """A "spend" objective affordable only with commodities can be scored, with the opt-in."""
    from src.core import objective_payment

    state = _state(registry)
    state.players["p1"].commodities, state.players["p1"].trade_goods = 3, 2
    grid = grid_from_state(state, registry)
    spec = objective_payment.spend_spec(state, registry, grid, "p1", "trade_routes")
    assert spec is not None and (spec["tradeGoods"], spec["commodities"]) == (2, 3)
    assert View(state, registry, grid, "p1").payable_trade_goods() == 5
    plain = objective_payment.ObjectivePayment(trade_goods=5)
    with pytest.raises(ValueError, match="Not enough trade goods"):
        objective_payment.pay_for_objective(state, registry, grid, "p1", "trade_routes", plain)
    paid = objective_payment.pay_for_objective(
        state, registry, grid, "p1", "trade_routes",
        plain.model_copy(update={"commodities_as_trade_goods": True}),
    )
    assert paid.players["p1"].commodities == 0 and _xander(paid) == "exhausted"


def test_xander_poza_tura_i_faza(registry: StaticDataRegistry) -> None:
    """At any time: also in another phase and on another player's turn."""
    state = _state(registry)
    state.phase = Phase.STATUS
    state.active_player_id = "p2"
    reason = faction_components.block_reason(state, registry, "p1", "leader", keleres.AGENT)
    assert reason is None


# ============================================================================== Suffi An


def _play_action_card(state: GameState, registry: StaticDataRegistry, card: str) -> GameState:
    state.players["p1"].private.action_cards = [card]
    new_state, _ = action_cards.play_action_card(state, registry, "p1", card, {})
    return new_state


@ruling("leaders:kelerescommander#unlock", "F_keleres/suffi-an/1", "F_keleres/suffi-an/3")
def test_suffi_an_odblokowanie_po_karcie_z_akcja(registry: StaticDataRegistry) -> None:
    state = _state(registry)
    state.players["p1"].trade_goods = 2
    work = _fire(state, GameEvent.COMPONENT_ACTION, Moment.AFTER, "p1", player="p1",
                 component="messiah")
    assert not _offers(work, "p1", "perform an additional action")  # still locked (3)
    after = _accept(work, "p1", "Suffi An: spend 1 trade good")
    assert after.players["p1"].trade_goods == 1  # independent of the card's own costs (1)
    assert leaders.state_of(after, registry, "p1", keleres.COMMANDER) == leaders.UNLOCKED
    other = _fire(state, GameEvent.COMPONENT_ACTION, Moment.AFTER, "p1", player="p1",
                  component="executiveorder")
    assert not _offers(other, "p1", "Suffi An: spend")  # not an action card


@ruling("leaders:kelerescommander#1", "F_keleres/suffi-an/2", "F_keleres/suffi-an/4")
def test_suffi_an_dodatkowe_akcje(registry: StaticDataRegistry) -> None:
    state = _state(registry)
    state.players["p1"].leader_states = {keleres.COMMANDER: "unlocked"}
    state.players["p1"].took_action_this_turn = True
    state.players["p1"].actions_this_turn = 1
    assert action_budget.actions_left(state, "p1") == 0
    work = _fire(state, GameEvent.COMPONENT_ACTION, Moment.AFTER, "p1", player="p1",
                 component="messiah")
    work = _accept(work, "p1", "Suffi An")
    assert action_budget.actions_left(work, "p1") == 1
    work.players["p1"].actions_this_turn = 2  # another component action - again (2)
    again = _fire(work, GameEvent.COMPONENT_ACTION, Moment.AFTER, "p1", player="p1",
                  component="messiah")
    again = _accept(again, "p1", "Suffi An")
    assert action_budget.actions_left(again, "p1") == 1
    ended = _fire(again, GameEvent.TURN, Moment.END, "p1", player="p1")
    assert active_effects.effects_for(ended, "p1", keleres.SUFFI) == []  # dies with the turn


@ruling("F_keleres/suffi-an/3.1")
def test_suffi_an_po_fleet_logistics(registry: StaticDataRegistry) -> None:
    state = _state(registry)
    state.players["p1"].technologies = ["fl"]
    state.players["p1"].leader_states = {keleres.COMMANDER: "unlocked"}
    state.players["p1"].took_action_this_turn = True
    state.players["p1"].actions_this_turn = 2  # card (unlock) + a second component action
    work = _fire(state, GameEvent.COMPONENT_ACTION, Moment.AFTER, "p1", player="p1",
                 component="messiah")
    work = _accept(work, "p1", "Suffi An")
    assert action_budget.actions_left(work, "p1") == 1  # a third action


@ruling("F_keleres/suffi-an/5")
def test_suffi_an_nie_daje_pasu_po_akcji(registry: StaticDataRegistry) -> None:
    state = _state(registry)
    state.players["p1"].took_action_this_turn = True
    state.players["p1"].actions_this_turn = 1
    active_effects.add_effect(state, keleres.SUFFI, Duration.TURN, owner="p1",
                              data={"count": 1})
    with pytest.raises(ValueError):
        turn_flow.pass_turn(state, "p1")


@ruling("F_keleres/suffi-an/6")
def test_suffi_an_dodatkowa_akcja_nieobowiazkowa(registry: StaticDataRegistry) -> None:
    state = _state(registry)
    state.players["p1"].took_action_this_turn = True
    state.players["p1"].actions_this_turn = 1
    active_effects.add_effect(state, keleres.SUFFI, Duration.TURN, owner="p1",
                              data={"count": 1})
    after = turn_flow.end_turn(state, "p1")  # the extra action may stay unused
    assert after.active_player_id == "p2"


@ruling("C_action_cards/puppets-on-a-string/6.2")
def test_suffi_an_w_akcji_puppets(registry: StaticDataRegistry) -> None:
    from src.core.game_state import BonusTurn

    state = _state(registry)
    state.players["p1"].leader_states = {keleres.COMMANDER: "unlocked"}
    state.players["p1"].passed = True
    state.players["p1"].took_action_this_turn = True
    state.players["p1"].actions_this_turn = 1
    state.bonus_turn = BonusTurn(player="p1", resume_player="p2", not_a_turn=True)
    work = _fire(state, GameEvent.COMPONENT_ACTION, Moment.AFTER, "p1", player="p1",
                 component="messiah")
    work = _accept(work, "p1", "Suffi An")
    assert action_budget.actions_left(work, "p1") == 1


# =================================================================== Kuuasi Aun Jalatai


def _overwing(registry: StaticDataRegistry, round_no: int = 1) -> GameState:
    state = _state(registry)
    state.players["p1"].leader_states = {keleres.KUUASI: "unlocked"}
    state.systems[HOME].space_units = {"p1": {"carrier": 1}, "p2": {"destroyer": 2}}
    state.active_combat = ActiveCombat(kind="space", position=HOME, attacker="p2",
                                       defender="p1", round=round_no)
    return _fire(state, GameEvent.COMBAT_ROUND, Moment.START, kind="space", position=HOME,
                 round=round_no, attacker="p2", defender="p1")


@ruling("leaders:keleresherokuuasi#1", "leaders:keleresherokuuasi#2",
        "F_keleres/kuuasi-aun-jalatai-overwing-zeta/1",
        "F_keleres/kuuasi-aun-jalatai-overwing-zeta/2",
        "F_keleres/kuuasi-aun-jalatai-overwing-zeta/2.1")
def test_overwing_zeta_flagowiec_i_dwa_okrety(registry: StaticDataRegistry) -> None:
    work = _overwing(registry, round_no=3)  # any round - also after Artemiris was destroyed
    offer = _offers(work, "p1", "Overwing Zeta")[0]
    assert {f["key"] for f in _inputs(work, registry, offer)} == {"cruiser", "destroyer"}
    with pytest.raises(ValueError, match="up to 2"):
        triggers.accept_offer(work, "p1", offer.id, {"cruiser": 2, "destroyer": 1})
    after = triggers.accept_offer(work, "p1", offer.id, {"cruiser": 1, "destroyer": 1})
    space = after.systems[HOME].space_units["p1"]
    assert space["flagship"] == 1 and space["cruiser"] == 1 and space["destroyer"] == 1
    assert after.players["p1"].leader_states[keleres.KUUASI] == "purged"
    areas = [e.data.get("areas") for e in after.active_effects if e.key == keleres.OVERWING]
    assert areas == [{HOME: "keleres_overwing"}]
    # Not participating / no planet of the Keleres in the system: nothing.
    state = _state(registry)
    state.players["p1"].leader_states = {keleres.KUUASI: "unlocked"}
    state.systems[EMPTY].space_units = {"p1": {"carrier": 1}, "p2": {"destroyer": 1}}
    state.active_combat = ActiveCombat(kind="space", position=EMPTY, attacker="p2", defender="p1")
    work = _fire(state, GameEvent.COMBAT_ROUND, Moment.START, kind="space", position=EMPTY)
    assert not _offers(work, "p1", "Overwing Zeta")
    state.systems[RIVAL].space_units = {"p2": {"destroyer": 1}}
    state.active_combat = ActiveCombat(kind="space", position=RIVAL, attacker="p2", defender="p2")
    work = _fire(state, GameEvent.COMBAT_ROUND, Moment.START, kind="space", position=RIVAL)
    assert not _offers(work, "p1", "Overwing Zeta")


@ruling("F_keleres/kuuasi-aun-jalatai-overwing-zeta/3")
def test_overwing_zeta_pula_floty_od_razu(registry: StaticDataRegistry) -> None:
    from src.core import fleet_pool

    work = _overwing(registry)
    work.players["p1"].fleet_cc = 1
    after = _accept(work, "p1", "Overwing Zeta", {"cruiser": 2, "destroyer": 0})
    assert "p1" in fleet_pool.players_with_excess(after, HOME)  # counted at once


@ruling("F_keleres/kuuasi-aun-jalatai-overwing-zeta/4")
def test_overwing_zeta_flagowiec_z_planszy(registry: StaticDataRegistry) -> None:
    work = _overwing(registry)
    work.systems[EMPTY].space_units = {"p1": {"flagship": 1}}
    offer = _offers(work, "p1", "Overwing Zeta")[0]
    fields = {f["key"]: f for f in _inputs(work, registry, offer)}
    source = fields["flagship_source"]["options"][1]["value"]
    assert source == f"{EMPTY}|space"
    after = triggers.accept_offer(work, "p1", offer.id,
                                  {"cruiser": 0, "destroyer": 0, "flagship_source": source})
    assert after.systems[HOME].space_units["p1"]["flagship"] == 1
    assert not after.systems[EMPTY].space_units.get("p1", {}).get("flagship")


@ruling("F_keleres/kuuasi-aun-jalatai-overwing-zeta/4")
def test_overwing_zeta_eskorta_z_planszy(registry: StaticDataRegistry) -> None:
    """"a ship": cruisers and destroyers too, only from systems without the own token."""
    work = _overwing(registry)
    work.systems[EMPTY].space_units = {"p1": {"cruiser": 6}}
    work.systems[EMPTY_B].space_units = {"p1": {"cruiser": 2}}
    work.systems[EMPTY_B].command_tokens = ["p1"]
    offer = _offers(work, "p1", "Overwing Zeta")[0]
    fields = {f["key"]: f for f in _inputs(work, registry, offer)}
    assert fields["cruiser"]["max"] == 0
    values = [o["value"] for o in fields["from_board"]["options"]]
    assert values == [f"cruiser|{EMPTY}|space"] * 2
    after = triggers.accept_offer(work, "p1", offer.id, {
        "cruiser": 0, "destroyer": 0, "from_board": values,
    })
    assert after.systems[HOME].space_units["p1"]["cruiser"] == 2
    assert after.systems[EMPTY].space_units["p1"]["cruiser"] == 4


@ruling("leaders:keleresherokuuasi#unlock", "leaders:keleresheroharka#unlock",
        "leaders:keleresheroodlynn#unlock")
def test_bohaterowie_odblokowanie_3_celami(registry: StaticDataRegistry) -> None:
    from src.core.components import ComponentCategory

    global PUBLIC_OBJECTIVES
    PUBLIC_OBJECTIVES = sorted(registry.catalog.all(ComponentCategory.PUBLIC_OBJECTIVE))[:3]
    for variant, hero in HEROES.items():
        state = _state(registry, variant=variant)
        assert leaders.state_of(state, registry, "p1", hero) == leaders.LOCKED
        state.objectives.scored = {o: ["p1"] for o in PUBLIC_OBJECTIVES}
        leaders.refresh_unlocks(state, registry)
        assert leaders.state_of(state, registry, "p1", hero) == leaders.UNLOCKED, variant


# ============================================================================ Harka Leeds


@ruling("leaders:keleresheroharka#1", "leaders:keleresheroharka#2",
        "leaders:keleresheroharka#3")
def test_erwans_covenant_trzy_karty_z_akcja(registry: StaticDataRegistry) -> None:
    state = _state(registry, variant="keleresm")
    state.players["p1"].leader_states = {keleres.HARKA: "unlocked"}
    reactions = [c for c in action_cards_ids(registry) if not keleres._action_card(registry, c)]
    actions = [c for c in action_cards_ids(registry) if keleres._action_card(registry, c)]
    deck = [reactions[0], actions[0], reactions[1], actions[1], actions[2], actions[3]]
    state.decks.action_card_deck = list(deck)
    after = _use(state, registry, "p1", "leader", keleres.HARKA)
    hand = after.players["p1"].private.action_cards
    assert sorted(hand) == sorted(actions[:3])
    assert sorted(after.decks.action_card_deck) == sorted([reactions[0], reactions[1],
                                                            actions[3]])
    assert after.players["p1"].leader_states[keleres.HARKA] == "purged"
    # Only the 3 drawn cards are public: the rest went back into the shuffled deck (user decision
    # 2026-12-01), so the reveal banner must not list them.
    reveal = after.card_reveal
    assert reveal is not None and {c.card for c in reveal.cards} == set(actions[:3])
    assert {c.outcome for c in reveal.cards} == {"drawn"}


def action_cards_ids(registry: StaticDataRegistry) -> list[str]:
    from src.core.components import ComponentCategory

    return sorted(registry.catalog.all(ComponentCategory.ACTION_CARD))


# ============================================================================ Odlynn Myrr


def _agenda(registry: StaticDataRegistry, variant: str = "keleresa") -> GameState:
    state = _state(registry, variant=variant)
    state.decks.action_card_deck = action_cards_ids(registry)[:5]
    state.phase = Phase.AGENDA
    state.agenda = AgendaPhaseState(step=AgendaStep.REVEAL)
    state.decks.agenda_deck = ["regulations"]
    state.decks.agenda_deck_seeded = True
    return agenda_phase.reveal_agenda(state, registry, "p2")


@ruling("leaders:keleresheroodlynn#1", "leaders:keleresheroodlynn#2",
        "leaders:keleresheroodlynn#3", "leaders:keleresheroodlynn#4",
        "F_keleres/odlynn-myrr-operation-archon/1", "F_keleres/odlynn-myrr-operation-archon/2")
def test_operation_archon_glosy_i_wyplata(registry: StaticDataRegistry) -> None:
    state = _state(registry, variant="keleresx")
    state.players["p1"].leader_states = {keleres.ODLYNN: "unlocked"}
    state.phase = Phase.AGENDA
    state.agenda = AgendaPhaseState(step=AgendaStep.REVEAL)
    state.decks.agenda_deck = ["regulations"]
    state.decks.agenda_deck_seeded = True
    work = agenda_phase.reveal_agenda(state, registry, "p2")
    work = _accept(work, "p1", "Operation Archon", {"votes": 6, "outcome": "for"})
    assert work.players["p1"].leader_states[keleres.ODLYNN] == "purged"
    assert agenda_phase.extra_votes(work, registry, "p1", base_votes=0) == 0  # only with votes
    assert agenda_phase.extra_votes(work, registry, "p1", base_votes=2) == 6
    work = agenda_phase.cast_vote(work, registry, "p1", "against", _voting(work, registry))
    assert work.agenda is not None and work.agenda.votes["p1"].votes >= 7
    tg = work.players["p1"].trade_goods
    work = agenda_phase.abstain(work, registry, "p2")
    if work.agenda is not None and work.agenda.step is AgendaStep.COUNTED:
        work = agenda_phase.confirm_outcome(work, registry, "p2")
    assert work.players["p1"].trade_goods == tg + 2  # p2 abstained, the Keleres voted elsewhere
    work = _accept(work, "p1", "Operation Archon: command tokens", {"pools": ["fleet", "fleet"]})
    assert work.players["p1"].fleet_cc >= 2


def _archon_state(registry: StaticDataRegistry, *, law: bool) -> GameState:
    """Keleresx at a revealed agenda; ``law`` = Representative Government "For" in play."""
    state = _state(registry, variant="keleresx")
    state.players["p1"].leader_states = {keleres.ODLYNN: "unlocked"}
    state.phase = Phase.AGENDA
    state.agenda = AgendaPhaseState(step=AgendaStep.REVEAL)
    state.decks.agenda_deck = ["regulations"]
    state.decks.agenda_deck_seeded = True
    if law:
        state.decks.agenda_laws = {"rep_govt": "for"}
    return agenda_phase.reveal_agenda(state, registry, "p2")


@ruling("leaders:keleresheroodlynn#1")
def test_operation_archon_bez_glosow_pod_representative_government(
    registry: StaticDataRegistry,
) -> None:
    """User decision 2026-12-03: under the law the form drops the votes; prediction/payout stay."""
    work = _archon_state(registry, law=True)
    offer = _offers(work, "p1", "Operation Archon")[0]
    assert [i["key"] for i in _inputs(work, registry, offer)] == ["outcome"]
    # A stale request still sending votes is accepted, and the votes count as 0.
    work = _accept(work, "p1", "Operation Archon", {"votes": 3, "outcome": "for"})
    assert work.players["p1"].leader_states[keleres.ODLYNN] == "purged"
    assert agenda_phase.extra_votes(work, registry, "p1", base_votes=2) == 0
    tg = work.players["p1"].trade_goods
    work = agenda_phase.cast_vote(work, registry, "p1", "for", [])  # exactly 1 vote
    assert work.agenda is not None and work.agenda.votes["p1"].votes == 1
    work = agenda_phase.abstain(work, registry, "p2")
    if work.agenda is not None and work.agenda.step is AgendaStep.COUNTED:
        work = agenda_phase.confirm_outcome(work, registry, "p2")
    # The payout is per player that did not vote as predicted, not per additional vote.
    assert work.players["p1"].trade_goods == tg + 1
    work = _accept(work, "p1", "Operation Archon: command tokens", {"pools": ["fleet"]})
    assert work.players["p1"].fleet_cc >= 1
    # Without the law nothing changes: the form still asks for the additional votes.
    control = _archon_state(registry, law=False)
    field = _offers(control, "p1", "Operation Archon")[0]
    assert [i["key"] for i in _inputs(control, registry, field)] == ["votes", "outcome"]


def test_operation_archon_votes_not_offered_under_pax_representative_government(
    pax_registry: StaticDataRegistry,
) -> None:
    """PAX Representative Government "For": no additional votes - Operation Archon's votes
    field is not offered and a stale request counts as 0 (prediction/payout stay)."""
    with bound_registry(pax_registry):
        work = _archon_state(pax_registry, law=True)
        offer = _offers(work, "p1", "Operation Archon")[0]
        assert [i["key"] for i in _inputs(work, pax_registry, offer)] == ["outcome"]
        work = _accept(work, "p1", "Operation Archon", {"votes": 3, "outcome": "for"})
        effect = next(
            e for e in work.active_effects if e.key == keleres.ARCHON and e.owner == "p1"
        )
        assert effect.data["votes"] == 0


@ruling("F_keleres/odlynn-myrr-operation-archon/3")
def test_operation_archon_deadly_plot(registry: StaticDataRegistry) -> None:
    state = _state(registry, variant="keleresx")
    state.players["p1"].leader_states = {keleres.ODLYNN: "unlocked"}
    state.phase = Phase.AGENDA
    state.agenda = AgendaPhaseState(step=AgendaStep.REVEAL)
    state.decks.agenda_deck = ["regulations"]
    state.decks.agenda_deck_seeded = True
    work = agenda_phase.reveal_agenda(state, registry, "p2")
    work = _accept(work, "p1", "Operation Archon", {"votes": 0, "outcome": "for"})
    assert work.agenda is not None
    work.agenda.votes = {"p2": AgendaVote(outcome="against", votes=3)}
    work.agenda.abstained = ["p1"]
    work.agenda.step = AgendaStep.COUNTED
    work.agenda.pending_outcome = "against"
    tg = work.players["p1"].trade_goods
    voided = agenda_phase.void_agenda(work)
    assert voided.players["p1"].trade_goods == tg + 2


# ========================================================================== Keleres Rider


def _voting(state: GameState, registry: StaticDataRegistry) -> list[str]:
    rows = agenda_phase.voting_planets(state, registry, "p1")
    return [str(r["planet"]) for r in rows if not r["exhausted"]][:1]


def _rider_ids(*clauses: int) -> list[str]:
    return [f"promissory_notes:{note}#{n}" for note in keleres.RIDERS for n in clauses]


@ruling(*_rider_ids(1, 2, 3, 4), "F_keleres/keleres-rider/2")
@pytest.mark.parametrize("variant", VARIANTS)
def test_keleres_rider_wyplata_po_efekcie(registry: StaticDataRegistry, variant: str) -> None:
    from src.core import promissory_play

    note = RIDER_OF[variant]
    state = _agenda(registry, variant)
    state.players["p2"].private.promissory_notes = [note]
    state.players["p1"].private.promissory_notes = []
    state, _ = promissory_play.play(state, registry, "p2", note, {"outcome": "for"})
    assert state.agenda is not None and "p2" in state.agenda.blocked
    assert note in state.players["p2"].promissory_notes_in_play
    hand = len(state.players["p2"].private.action_cards)
    tg = state.players["p2"].trade_goods
    state = agenda_phase.cast_vote(state, registry, "p1", "for", _voting(state, registry))
    if state.agenda is not None and state.agenda.step is AgendaStep.COUNTED:
        state = agenda_phase.confirm_outcome(state, registry, "p2")
    assert state.decks.agenda_laws.get("regulations") == "for"  # the agenda first (2)
    assert state.players["p2"].trade_goods == tg + 2
    assert len(state.players["p2"].private.action_cards) == hand + 1
    assert note in state.players["p1"].private.promissory_notes  # "Then, return this card"
    assert note not in state.players["p2"].promissory_notes_in_play


@ruling("F_keleres/keleres-rider/1", "F_keleres/keleres-rider/1.1")
def test_keleres_rider_potem_inne_ridery(registry: StaticDataRegistry) -> None:
    from src.core import promissory_play

    state = _agenda(registry)
    state.players["p2"].private.promissory_notes = ["ridera"]
    state, _ = promissory_play.play(state, registry, "p2", "ridera", {"outcome": "for"})
    windows = {(w.event, w.moment) for w in reaction_cards.open_windows(state)}
    assert (GameEvent.AGENDA_REVEALED, Moment.AFTER) in windows  # other riders still playable
    from src.core.hooks import reactions_agenda

    assert ("ridera", "for") in reactions_agenda.predictions(state, "p2")


@ruling("F_keleres/keleres-rider/3", "F_keleres/keleres-rider/4")
def test_keleres_rider_bez_glosu_i_bez_kart_akcji(registry: StaticDataRegistry) -> None:
    from src.core import promissory_play

    state = _agenda(registry)
    assert state.agenda is not None
    state.agenda.blocked = ["p2"]  # cannot vote
    state.decks.agenda_laws = {"censure": "p2"}  # cannot play action cards
    state.players["p2"].private.promissory_notes = ["ridera"]
    rows = {r["note_id"]: r for r in promissory_play.playability(state, registry, "p2")}
    assert rows["ridera"]["playable"], rows["ridera"]["reason"]


def test_keleres_rider_veto_zwraca_notke(registry: StaticDataRegistry) -> None:
    from src.core import promissory_play

    state = _agenda(registry)
    state.decks.agenda_deck = ["mutiny"]
    state.players["p2"].private.promissory_notes = ["ridera"]
    state, _ = promissory_play.play(state, registry, "p2", "ridera", {"outcome": "for"})
    after = agenda_phase.veto_agenda(state, registry)
    assert "ridera" in after.players["p1"].private.promissory_notes


# ============================================================================== Artemiris


@ruling("units:keleres_flagship#1", "F_keleres/artemiris/1")
def test_artemiris_aktywacja_za_2_wplywu(registry: StaticDataRegistry) -> None:
    state = _state(registry)
    state.systems[EMPTY].space_units = {"p1": {"flagship": 1}}
    state.active_player_id = "p2"
    grid = _bind(state, registry)
    rival_planets = list(state.players["p2"].controlled_planets)
    state.players["p2"].exhausted_planets = rival_planets  # 0 influence ready
    state.players["p2"].trade_goods = 1
    with pytest.raises(ValueError, match="Artemiris"):
        tactical.activate_system(state, grid, EMPTY)
    state.players["p2"].trade_goods = 2
    after = tactical.activate_system(state, grid, EMPTY)
    offer = _offers(after, "p2", "Artemiris")[0]
    assert offer.mandatory
    with pytest.raises(ValueError, match="pay first"):
        tactical.next_step(after, registry)
    minimal = offer_inputs.minimal_params(_inputs(after, registry, offer))
    assert minimal["trade_goods"] == 2  # a bot's simplest answer really pays
    paid = triggers.accept_offer(after, "p2", offer.id, {"planets": [], "trade_goods": 2})
    assert paid.players["p2"].trade_goods == 0
    own = _state(registry)
    own.systems[EMPTY].space_units = {"p1": {"flagship": 1}}
    mine = tactical.activate_system(own, _bind(own, registry), EMPTY)
    assert not _offers(mine, "p1", "Artemiris")  # only other players pay


# ============================================================================ Omniopiares


def _mech_invasion(registry: StaticDataRegistry, mechs: dict[str, int]) -> GameState:
    state = _state(registry)
    state.systems[HOME].planet_units = {p: {"p1": {"mech": n}} for p, n in mechs.items()}
    state.systems[HOME].space_units = {"p2": {"carrier": 1, "infantry": 3}}
    state.active_player_id = "p2"
    state.active_system = HOME
    state.invasion = InvasionState(position=HOME, attacker="p2", phase=InvasionPhase.COMMIT)
    state.players["p2"].exhausted_planets = list(state.players["p2"].controlled_planets)
    return state


@ruling("units:keleres_mech#1", "F_keleres/omniopiares/1")
def test_omniopiares_osobna_platnosc_za_kazdego_mecha(registry: StaticDataRegistry) -> None:
    state = _mech_invasion(registry, {"valkk": 2})
    jord = state.players["p2"].controlled_planets[0]
    state.players["p2"].exhausted_planets = []  # Jord: 2 influence, but ONE payment
    with pytest.raises(ValueError, match="cannot pay"):
        invasion.commit_ground_forces(state, registry, {"valkk": {"infantry": 1}})
    state.players["p2"].trade_goods = 1
    after = invasion.commit_ground_forces(state, registry, {"valkk": {"infantry": 1}})
    grid = _bind(after, registry)
    with pytest.raises(ValueError, match="pay first"):
        invasion.advance(after, grid, registry)
    with pytest.raises(ValueError, match="separate payment"):
        _accept(after, "p2", "Omniopiares", {"planets": [jord], "trade_goods": 1})
    paid = _accept(after, "p2", "Omniopiares", {"planets": [jord], "trade_goods": 0})
    assert triggers.unpaid_toll(paid) is not None  # the second mech
    paid = _accept(paid, "p2", "Omniopiares", {"planets": [], "trade_goods": 1})
    assert triggers.unpaid_toll(paid) is None
    more = invasion.commit_ground_forces(paid, registry, {"valkk": {"infantry": 1}})
    assert not _offers(more, "p2", "Omniopiares")  # paid once for this planet


def test_omniopiares_koszt_calego_zaangazowania(registry: StaticDataRegistry) -> None:
    """Two planets in one commit: both must be affordable, or the payment could never be made."""
    state = _mech_invasion(registry, {"valkk": 1, "ylirk": 1})
    state.players["p2"].trade_goods = 1
    both = {"valkk": {"infantry": 1}, "ylirk": {"infantry": 1}}
    with pytest.raises(ValueError, match="cannot pay"):
        invasion.commit_ground_forces(state, registry, both)
    assert invasion.commit_ground_forces(state, registry, {"valkk": {"infantry": 1}})


def test_omniopiares_tylko_zwykly_commit(registry: StaticDataRegistry) -> None:
    """Units a component places without the Commit Ground Forces step pay no toll (user
    decision 2026-11-30)."""
    state = _mech_invasion(registry, {"valkk": 2})
    state.invasion = None
    state.players["p2"].trade_goods = 3
    state.systems[HOME].planet_units["valkk"]["p2"] = {"infantry": 1}
    _bind(state, registry)
    invasion.start_component_invasion(
        state, "p2", "leaders:yinhero", {HOME: {"valkk": {"infantry": 1}}},
        space_cannon_defense=False,
    )
    assert state.invasion is not None and state.invasion.source
    assert not _offers(state, "p2", "Omniopiares")
    assert triggers.unpaid_toll(state) is None


# ================================================== I.I.H.Q. Modernization / Custodia Vigilia


CV = legendary_planets.CUSTODIAN_FAVOUR_PLANET


def _with_breakthrough(registry: StaticDataRegistry) -> GameState:
    state = _state(registry)
    work = state.clone()
    breakthrough.unlock_breakthrough(work, registry, "p1")
    return work


@ruling("breakthroughs:keleresbt#1", "F_keleres/custodia-vigilia/1",
        "F_keleres/custodia-vigilia/2", "F_keleres/custodia-vigilia/3")
def test_iihq_custodia_vigilia_poza_plansza(registry: StaticDataRegistry) -> None:
    state = _with_breakthrough(registry)
    assert state.offboard_planets == {CV: "p1"}
    assert CV in state.players["p1"].controlled_planets
    assert CV in state.players["p1"].exhausted_planets  # gained exhausted
    assert all(CV not in s.planet_owners and CV not in s.planet_units
               for s in state.systems.values())  # in no system: nothing can be placed there
    from src.core.hooks import card_labels

    assert card_labels.system_position_of_planet(state, CV) is None
    state.players["p1"].exhausted_planets = []
    ready = payment.ready_planet_values(state, registry, "p1", "influence")
    assert ready[CV] == registry.planets[CV].influence


@ruling("F_keleres/custodia-vigilia/2")
def test_custodia_vigilia_bez_jednostek(registry: StaticDataRegistry) -> None:
    """Effects that place units on "each planet you control" skip it (and do not crash)."""
    from src.core.hooks.action_cards import rise_of_a_messiah
    from src.core.hooks.card_helpers import controlled, controlled_cards

    state = _with_breakthrough(registry)
    assert CV not in controlled(state, "p1") and CV in controlled_cards(state, "p1")
    rise_of_a_messiah(state, registry, "p1", {})
    for planet in registry.factions["keleresa"].home_planets:
        assert state.systems[HOME].planet_units[planet]["p1"]["infantry"] == 1


@ruling("F_keleres/custodia-vigilia/10", "F_keleres/custodia-vigilia/10.1")
def test_custodia_vigilia_terraform(registry: StaticDataRegistry) -> None:
    from src.core import exploration
    from src.core.hooks.factions import titans

    state = _with_breakthrough(registry)
    assert CV in titans.terraform_targets(state, "p1")
    assert not exploration.explorable(registry, CV, state)
    state.planet_attachments = {CV: ["terraform"]}
    assert exploration.explorable(registry, CV, state)


@ruling("F_keleres/custodia-vigilia/4", "F_keleres/custodia-vigilia/4.1")
def test_custodia_vigilia_nie_do_utraty_i_bez_eliminacji(registry: StaticDataRegistry) -> None:
    state = _with_breakthrough(registry)
    for system in state.systems.values():  # everything else of the Keleres is gone
        system.planet_owners = {p: o for p, o in system.planet_owners.items() if o != "p1"}
        system.space_units.pop("p1", None)
        system.planet_units = {}
    state.players["p1"].controlled_planets = [CV]
    assert not elimination.meets_conditions(state, registry, "p1")
    assert state.offboard_planets[CV] == "p1"


@ruling("F_keleres/custodia-vigilia/5", "F_keleres/custodia-vigilia/6")
def test_custodia_vigilia_cele_i_agendy(registry: StaticDataRegistry) -> None:
    state = _with_breakthrough(registry)
    view = View(state, registry, _bind(state, registry), "p1")
    assert CV in view.controlled
    outcomes = agenda_phase.candidate_outcomes(state, registry, "planet")
    assert CV in outcomes
    rows = {r["planet"] for r in agenda_phase.voting_planets(state, registry, "p1")}
    assert CV in rows


@ruling("F_keleres/custodia-vigilia/5.1")
def test_custodia_vigilia_produkcja_mecatol_w_wartosci_systemu(
    registry: StaticDataRegistry,
) -> None:
    state = _with_breakthrough(registry)
    state.systems[MECATOL].planet_owners = {"mr": "p1"}
    grid = _bind(state, registry)
    value = production.system_production_value(state, grid, registry, "p1", MECATOL)
    assert value == legendary_planets.favour_production(registry)


@ruling("F_keleres/custodia-vigilia/7", "F_keleres/custodia-vigilia/8")
def test_custodia_vigilia_tylko_imperial_za_mecatol(registry: StaticDataRegistry) -> None:
    from src.core import command_tokens

    state = _with_breakthrough(registry)
    scored = _fire(state, GameEvent.OBJECTIVE_SCORED, Moment.AFTER, "p2", player="p2",
                   objective="x")
    assert not _offers(scored, "p1", "Custodian's Favour")
    work = _fire(state, GameEvent.IMPERIAL_VICTORY_POINT, Moment.AFTER, "p2", player="p2")
    work = _accept(work, "p1", "Custodian's Favour", {"pools": ["strategic", "strategic"]})
    assert command_tokens.can_spend_strategy_token(work, "p1")  # usable for the secondary now


@ruling("breakthroughs:keleresbt#2", "F_keleres/i-i-h-q-modernization/1")
def test_iihq_sasiedzi_przy_mecatol(registry: StaticDataRegistry) -> None:
    state = _with_breakthrough(registry)
    grid = _bind(state, registry)
    near = next(p for p in sorted(grid.neighbors(MECATOL))
                if p not in (HOME, RIVAL) and not grid.are_adjacent(p, HOME))
    state.systems.setdefault(near, SystemState(position=near, system_id="46"))
    state.systems[near].space_units = {"p2": {"destroyer": 1}}
    if grid.are_adjacent(HOME, RIVAL) or grid.are_adjacent(HOME, near):
        pytest.skip("test board puts the homes next to each other")
    grid = _bind(state, registry)
    found = neighbors.neighbors_by_player(state, grid)
    assert "p2" in found["p1"] and "p1" in found["p2"]  # symmetric
    without = _state(registry)
    without.systems[near] = SystemState(position=near, system_id="46",
                                        space_units={"p2": {"destroyer": 1}})
    assert "p2" not in neighbors.neighbors_by_player(without, _bind(without, registry))["p1"]


def test_iihq_tylko_przelom_nie_technologia(registry: StaticDataRegistry) -> None:
    """Thunder's Edge: I.I.H.Q. Modernization is the breakthrough, not a faction technology.

    The Codex III technology is replaced at load time (``registry`` keeps it only for a game
    without Thunder's Edge), so no Keleres variant can see it in the technology tree, while the
    breakthrough still grants Custodia Vigilia to each variant.
    """
    for variant in VARIANTS:
        state = _state(registry, variant)
        assert registry.factions[variant].faction_tech == ["executiveorder", "asn"]
        assert "iihq" not in technology.tech_pool(state, registry, "p1")
        assert all(row["id"] != "iihq"
                   for row in technology.tree_view(state, registry, "p1"))
        assert registry.breakthrough_for_faction(variant).id == "keleresbt"  # type: ignore[union-attr]
        gained = state.clone()
        breakthrough.unlock_breakthrough(gained, registry, "p1")
        assert gained.offboard_planets == {CV: "p1"}


def test_suffi_an_unlock_not_offered_with_lent_commodities_only(
    registry: StaticDataRegistry,
) -> None:
    """The unlock spends 1 trade good as such: lent commodities alone do not pass it."""
    state = _state(registry)
    state.players["p1"].trade_goods = 0
    state.players["p1"].commodities = 2
    work = _fire(state, GameEvent.COMPONENT_ACTION, Moment.AFTER, "p1", player="p1",
                 component="messiah")
    assert not _offers(work, "p1", "Suffi An: spend 1 trade good")
    state.players["p1"].trade_goods = 1
    work = _fire(state, GameEvent.COMPONENT_ACTION, Moment.AFTER, "p1", player="p1",
                 component="messiah")
    assert _offers(work, "p1", "Suffi An: spend 1 trade good")

"""The PAX gate outside the hook system (T-0096, R67 §67.8 point 7 + "Interim state").

Promissory-note conditions/action blockers, relic blockers, agent relics, on-lost effects and
relic planets, agenda riders, the Covert Legislation branch and Predictive Intelligence all ask
``core.variants.active_entries`` (built on ``entry_active`` / ``official_active``): an official
game answers exactly as before; in PAX a replaced card is inert - its official registration is
not reachable.

R67 §67.8 "Interim state until a card's stage ticket lands" (user decision 2026-12-05) writes
that rule down explicitly, including the surprising case tested below: the Absol Shard of the
Throne does not cost 1 VP when lost until its own stage ticket brings the shared part back as
``inherit_official`` or a full PAX registration. Covert Legislation got that ticket (T-0191), so
its official hidden draw now runs in a PAX game too.
"""

from __future__ import annotations

from typing import Any

import pytest

from src.api import web_agenda
from src.core import (
    active_effects,
    agenda_phase,
    agenda_riders,
    card_amounts,
    extra_dice,
    production,
    promissory_notes,
    promissory_play,
    relic_actions,
    relic_planets,
    relics,
    rules_hooks,
    variants,
)
from src.core.game_events import Duration
from src.core.game_state import (
    ActiveCombat,
    ActiveEffect,
    AgendaPhaseState,
    CombatStep,
    GameState,
    InvasionPhase,
    InvasionState,
    PendingRider,
    Phase,
    PlayerState,
    ProductionGrant,
    SystemState,
    TacticalStep,
    TimingWindow,
    TurnEndWindow,
    WindowType,
)
from src.core.hex_grid import HexGrid
from src.core.registry import StaticDataRegistry
from tests.test_pax_ruling_coverage import pax_ruling

SOURCE = "absol"
LAW = "revolution"  # For/Against, Law (base id, also present in the PAX agenda deck)
DIRECTIVE = "secret"  # Elect Player, Directive (base id, also present in the PAX agenda deck)


@pytest.fixture(scope="module")
def official() -> StaticDataRegistry:
    return StaticDataRegistry()


@pytest.fixture(scope="module")
def pax() -> StaticDataRegistry:
    return StaticDataRegistry(content_set=variants.PAX)


@pytest.fixture(autouse=True)
def _bound_and_loaded(official: StaticDataRegistry) -> Any:
    """Load the hook packages (they fill the side registries) and bind the official registry."""
    rules_hooks.all_hooks()
    rules_hooks.bind_registry(official)
    yield
    rules_hooks.bind_registry(official)


# --- State helpers -----------------------------------------------------------------------------


def _relic_state(relic_id: str) -> GameState:
    return GameState(
        phase=Phase.ACTION,
        active_player_id="p1",
        players={
            "p1": PlayerState(
                player_id="p1", color="red", faction="sol", commodity_value=2,
                commodities=4, victory_points=5, relics=[relic_id],
            ),
            "p2": PlayerState(player_id="p2", color="blue", faction="arborec"),
        },
    )


def _agenda_state(deck: list[str]) -> GameState:
    state = GameState(
        phase=Phase.AGENDA,
        round_number=3,
        seating_order=["p1", "p2", "p3"],
        speaker_id="p2",
        active_player_id="p2",
        custodians_removed=True,
        players={
            "p1": PlayerState(player_id="p1", color="red"),
            "p2": PlayerState(player_id="p2", color="blue"),
            "p3": PlayerState(player_id="p3", color="green"),
        },
        agenda=AgendaPhaseState(),
    )
    state.decks.agenda_deck = list(deck)
    state.decks.agenda_deck_seeded = True
    return state


def _note_state() -> GameState:
    """p1 is Muaat (owns Fires of the Gashlai), p2 holds the note."""
    state = GameState(
        phase=Phase.ACTION,
        active_player_id="p2",
        players={
            "p1": PlayerState(player_id="p1", color="red", faction="muaat"),
            "p2": PlayerState(player_id="p2", color="blue", faction="sol"),
        },
    )
    state.players["p2"].private.promissory_notes = ["fires"]
    return state


# --- N1: promissory-note conditions and action blockers ----------------------------------------


@pytest.mark.parametrize("template", ["malevolency", "antivirus", "favor"])
def test_replaced_note_condition_is_not_reachable_in_pax(
    official: StaticDataRegistry, pax: StaticDataRegistry, template: str
) -> None:
    """T-0119 codes the PAX text: the official condition is never served under PAX."""
    official_condition = promissory_play.condition_for(official, template)
    pax_condition = promissory_play.condition_for(pax, template)
    assert official_condition is not None
    assert pax_condition is not None
    assert pax_condition is not official_condition
    # The official evaluator is not reachable at all under the replaced note (R67.8).
    assert official_condition not in promissory_play.conditions_for(pax, template)


def test_replaced_note_action_blocker_is_not_reachable_in_pax(
    official: StaticDataRegistry, pax: StaticDataRegistry
) -> None:
    assert promissory_play.action_blocker_for(official, "fires") is not None
    assert promissory_play.action_blocker_for(pax, "fires") is None


def test_replaced_note_with_a_pax_registration_is_not_inert(
    official: StaticDataRegistry, pax: StaticDataRegistry
) -> None:
    """T-0119 codes Fires of the Gashlai; an inert note is still never playable (fail closed).

    The note's PAX effect runs from its registration (the free-prerequisite hook), so the
    interim "Replaced by the content set" refusal no longer applies; an official game is
    unchanged.
    """
    state = _note_state()
    assert not promissory_play.inert(pax, "fires")
    pax_rows = {row["note_id"]: row for row in promissory_play.playability(state, pax, "p2")}
    assert promissory_play.REPLACED_REASON not in str(pax_rows["fires"]["reason"])

    official_rows = {
        row["note_id"]: row for row in promissory_play.playability(state, official, "p2")
    }
    assert promissory_play.REPLACED_REASON not in str(official_rows["fires"]["reason"])


def test_note_registry_takes_a_variant_registration(
    monkeypatch: pytest.MonkeyPatch,
    official: StaticDataRegistry,
    pax: StaticDataRegistry,
) -> None:
    template = "test_pax_gate_note"

    def condition(
        _state: GameState, _registry: StaticDataRegistry, _player: str, _window: Any
    ) -> str | None:
        return None

    promissory_play.condition(template, variant=SOURCE)(condition)
    try:
        monkeypatch.setitem(
            pax.variant_replaced, promissory_play.effect_key(template), SOURCE
        )
        assert promissory_play.condition_for(pax, template) is condition
        assert promissory_play.condition_for(official, template) is None
    finally:
        promissory_play._VARIANT_CONDITIONS.pop((SOURCE, template), None)  # noqa: SLF001


# --- R1: relic blockers, agent relics, on-lost and relic planets -------------------------------


def test_titan_prototype_blocker_and_agent_relic_have_a_pax_delta(
    official: StaticDataRegistry, pax: StaticDataRegistry
) -> None:
    assert relic_actions.blocker_for(official, "titanprototype") is not None
    assert relic_actions.blocker_for(pax, "titanprototype") is not None

    rules_hooks.bind_registry(official)
    assert relic_actions.is_agent_relic("titanprototype") is True
    rules_hooks.bind_registry(pax)
    assert relic_actions.is_agent_relic("titanprototype") is True


def test_dynamis_core_on_lost_has_a_pax_delta(
    official: StaticDataRegistry, pax: StaticDataRegistry
) -> None:
    official_effect = relics.lost_effect_for(official, "dynamiscore")
    pax_effect = relics.lost_effect_for(pax, "dynamiscore")
    assert official_effect is not None
    assert pax_effect is not None and pax_effect is not official_effect


def test_dynamis_core_on_lost_caps_commodities_in_both(
    official: StaticDataRegistry, pax: StaticDataRegistry
) -> None:
    rules_hooks.bind_registry(official)
    state = _relic_state("dynamiscore")
    relics.transfer(state, "p1", "p2", "dynamiscore")
    assert state.players["p1"].commodities == 2

    rules_hooks.bind_registry(pax)
    state = _relic_state("dynamiscore")
    relics.transfer(state, "p1", "p2", "dynamiscore")
    assert state.players["p1"].commodities == 2


def test_official_shard_loss_loses_a_victory_point(official: StaticDataRegistry) -> None:
    rules_hooks.bind_registry(official)
    state = _relic_state("shard")
    relics.transfer(state, "p1", "p2", "shard")
    assert state.players["p1"].victory_points == 4


def test_pax_shard_loss_runs_the_pax_registration(pax: StaticDataRegistry) -> None:
    """T-0121: the Absol Shard text is coded, so its loss clause costs 1 VP in a PAX game.

    (The interim state of T-0101 made the card inert until its stage ticket; R67 §67.8 "Interim
    state" says the shared clause returns with the PAX registration.)
    """
    rules_hooks.bind_registry(pax)
    state = _relic_state("shard")
    relics.transfer(state, "p1", "p2", "shard")
    assert state.players["p1"].victory_points == 4


def test_relic_planet_value_is_gated(
    monkeypatch: pytest.MonkeyPatch,
    official: StaticDataRegistry,
    pax: StaticDataRegistry,
) -> None:
    # No live PAX replacement for The Triad today (audit R1), so the monkeypatch simulates a
    # future errata: the gate must then drop the official value function.
    assert relic_planets.value_for(official, "thetriad") is not None
    assert "thetriad" in relic_planets.registered(official)

    monkeypatch.setitem(pax.variant_replaced, "relics:thetriad", SOURCE)
    assert relic_planets.value_for(pax, "thetriad") is None
    assert "thetriad" not in relic_planets.registered(pax)


# --- A1: Covert Legislation and the agenda rider registry --------------------------------------


def test_covert_legislation_branch_runs_in_both_content_sets(
    official: StaticDataRegistry, pax: StaticDataRegistry
) -> None:
    """T-0191: the Absol Covert Legislation inherits the official hidden draw
    (``inherit_official``), so a PAX game hides the next agenda like the official card."""
    deck = [agenda_phase.COVERT_LEGISLATION, LAW]
    out = agenda_phase.reveal_agenda(_agenda_state(deck), official, "p2")
    assert out.agenda is not None
    assert out.agenda.agenda_id == agenda_phase.COVERT_LEGISLATION
    assert out.agenda.covert_card == LAW  # the hidden card was drawn too
    assert out.decks.agenda_deck == []

    pax_out = agenda_phase.reveal_agenda(_agenda_state(deck), pax, "p2")
    assert pax_out.agenda is not None
    assert pax_out.agenda.agenda_id == agenda_phase.COVERT_LEGISLATION
    assert pax_out.agenda.covert_card == LAW  # the official branch stays on under PAX
    assert pax_out.decks.agenda_deck == []


def test_construction_rider_registry_is_gated(
    official: StaticDataRegistry, pax: StaticDataRegistry
) -> None:
    """The PAX rider replaces the official one in place (T-0115): same key, own reward."""
    key = "action_cards:const_rider"
    assert agenda_riders.card_for(official, key) == "const_rider"
    assert agenda_riders.card_for(pax, key) == "const_rider"
    assert agenda_riders._CARDS[key] == "const_rider"  # noqa: SLF001
    assert ("black_spectrum", key) in agenda_riders._VARIANT_CARDS  # noqa: SLF001


def test_withhold_takes_only_rider_effects_of_the_version_in_play(
    official: StaticDataRegistry, pax: StaticDataRegistry
) -> None:
    """Both versions withhold the prediction; the set of riders in play is per version."""
    state = _agenda_state([LAW])
    state.active_effects = [
        ActiveEffect(
            id="r1", key="action_cards:const_rider", scope="agenda",
            owner="p1", data={"outcome": "for"},
        )
    ]

    # T-0115 codes the PAX rider: it is a rider in PAX too (a card with no PAX registration
    # would be inert and its prediction would never be withheld).
    rules_hooks.bind_registry(pax)
    held = agenda_riders.withhold(state)
    assert [effect.id for effect in held] == ["r1"]
    assert state.active_effects == []
    agenda_riders.restore(state, held)

    rules_hooks.bind_registry(official)
    held = agenda_riders.withhold(state)
    assert [effect.id for effect in held] == ["r1"]
    assert state.active_effects == []


# --- T1: Predictive Intelligence ---------------------------------------------------------------


def test_predictive_intelligence_ready_only_in_official(
    official: StaticDataRegistry, pax: StaticDataRegistry
) -> None:
    state = _agenda_state([LAW])
    state.players["p1"].technologies = [agenda_phase.PREDICTIVE_INTELLIGENCE]
    revealed = agenda_phase.reveal_agenda(state, official, "p2")

    assert agenda_phase.predictive_ready(revealed, "p1", official) is True
    assert agenda_phase.predictive_ready(revealed, "p1", pax) is False


def test_pax_cast_vote_rejects_the_official_predictive_bonus(
    pax: StaticDataRegistry,
) -> None:
    rules_hooks.bind_registry(pax)
    revealed = agenda_phase.reveal_agenda(_agenda_state([LAW]), pax, "p2")
    revealed.players["p1"].technologies = [agenda_phase.PREDICTIVE_INTELLIGENCE]
    # Voting order after speaker p2: p3 first, then p1.
    revealed = agenda_phase.abstain(revealed, pax, "p3")
    with pytest.raises(ValueError, match="Predictive Intelligence is not ready"):
        agenda_phase.cast_vote(
            revealed, pax, "p1", "for", [], use_predictive=True
        )


def test_api_shows_no_predictive_bonus_in_pax(
    official: StaticDataRegistry, pax: StaticDataRegistry
) -> None:
    state = _agenda_state([LAW])
    state.players["p1"].technologies = [agenda_phase.PREDICTIVE_INTELLIGENCE]

    official_payload = web_agenda.build_agenda_payload(
        agenda_phase.reveal_agenda(state.clone(), official, "p2"), official
    )
    assert official_payload is not None
    predictive = official_payload["voters"]["p1"]["predictive"]
    assert predictive["ready"] is True and predictive["votes"] == 3

    pax_payload = web_agenda.build_agenda_payload(
        agenda_phase.reveal_agenda(state.clone(), pax, "p2"), pax
    )
    assert pax_payload is not None
    predictive = pax_payload["voters"]["p1"]["predictive"]
    assert predictive["ready"] is False and predictive["votes"] == 0


def test_official_cast_vote_still_adds_the_predictive_votes(
    official: StaticDataRegistry,
) -> None:
    state = _agenda_state([LAW])
    state.systems["102"] = SystemState(position="102", system_id="19")  # Wellon (2 influence)
    state.systems["102"].planet_owners["wellon"] = "p1"
    state.players["p1"].technologies = [agenda_phase.PREDICTIVE_INTELLIGENCE]
    revealed = agenda_phase.reveal_agenda(state, official, "p2")
    revealed = agenda_phase.abstain(revealed, official, "p3")  # p3 votes first
    out = agenda_phase.cast_vote(
        revealed, official, "p1", "for", ["wellon"], use_predictive=True
    )
    assert out.agenda is not None
    assert out.agenda.votes["p1"].votes == 2 + agenda_phase.PREDICTIVE_VOTES


# --- Variant registrations are active only in PAX ---------------------------------------------


def test_on_lost_variant_registration_is_active_only_in_pax(
    monkeypatch: pytest.MonkeyPatch,
    official: StaticDataRegistry,
    pax: StaticDataRegistry,
) -> None:
    relic_id = "test_pax_gate_relic"

    def lost(_state: GameState, _player_id: str) -> None:
        raise AssertionError("variant loss effect must not run in the official game")

    relics.on_lost(relic_id, variant=SOURCE)(lost)
    try:
        monkeypatch.setitem(pax.variant_replaced, f"relics:{relic_id}", SOURCE)
        assert relics.lost_effect_for(pax, relic_id) is lost
        assert relics.lost_effect_for(official, relic_id) is None
    finally:
        relics._VARIANT_ON_LOST.pop((SOURCE, relic_id), None)  # noqa: SLF001


def test_relic_blocker_variant_registration_is_active_only_in_pax(
    monkeypatch: pytest.MonkeyPatch,
    official: StaticDataRegistry,
    pax: StaticDataRegistry,
) -> None:
    relic_id = "test_pax_gate_relic"

    def check(
        _state: GameState, _registry: StaticDataRegistry, _player_id: str
    ) -> str | None:
        return "blocked only in PAX"

    relic_actions.blocker(relic_id, variant=SOURCE)(check)
    try:
        monkeypatch.setitem(pax.variant_replaced, f"relics:{relic_id}", SOURCE)
        assert relic_actions.blocker_for(pax, relic_id) is check
        assert relic_actions.blocker_for(official, relic_id) is None
    finally:
        relic_actions._VARIANT_BLOCKERS.pop((SOURCE, relic_id), None)  # noqa: SLF001


def test_agent_relic_variant_registration_is_active_only_in_pax(
    monkeypatch: pytest.MonkeyPatch,
    official: StaticDataRegistry,
    pax: StaticDataRegistry,
) -> None:
    relic_id = "test_pax_gate_relic"
    relic_actions.declare_agent_relic(relic_id, variant=SOURCE)
    try:
        monkeypatch.setitem(pax.variant_replaced, f"relics:{relic_id}", SOURCE)
        rules_hooks.bind_registry(pax)
        assert relic_actions.is_agent_relic(relic_id) is True
        rules_hooks.bind_registry(official)
        assert relic_actions.is_agent_relic(relic_id) is False
    finally:
        relic_actions._VARIANT_AGENT_RELICS.discard(  # noqa: SLF001
            (SOURCE, relic_id)
        )


def test_relic_planet_variant_registration_is_active_only_in_pax(
    monkeypatch: pytest.MonkeyPatch,
    official: StaticDataRegistry,
    pax: StaticDataRegistry,
) -> None:
    relic_id = "test_pax_gate_relic"

    def value(_state: Any, _registry: Any, _player_id: str) -> int:
        return 7

    relic_planets.register(relic_id, variant=SOURCE)(value)
    try:
        monkeypatch.setitem(pax.variant_replaced, f"relics:{relic_id}", SOURCE)
        assert relic_planets.value_for(pax, relic_id) is value
        assert relic_planets.value_for(official, relic_id) is None
    finally:
        relic_planets._VARIANT_VALUES.pop((SOURCE, relic_id), None)  # noqa: SLF001


def test_settle_uses_the_rider_of_the_version_in_play(
    monkeypatch: pytest.MonkeyPatch,
    official: StaticDataRegistry,
    pax: StaticDataRegistry,
) -> None:
    calls: list[str] = []

    def official_settle(
        _state: GameState,
        _registry: StaticDataRegistry,
        _player_id: str,
        _data: Any,
        _resolved: str,
    ) -> None:
        calls.append("official")

    monkeypatch.setitem(
        agenda_riders._SETTLERS,  # noqa: SLF001
        "action_cards:const_rider",
        official_settle,
    )

    def rider_state() -> GameState:
        state = _agenda_state([LAW])
        assert state.agenda is not None
        state.agenda.resolved_outcome = "for"
        state.agenda.pending_riders = [
            PendingRider(
                effect_id="r1", player="p1", card="const_rider", predicted="for"
            )
        ]
        state.active_effects = [
            ActiveEffect(
                id="r1", key="action_cards:const_rider", scope="agenda",
                owner="p1", data={"outcome": "for"},
            )
        ]
        return state

    pax_state = rider_state()
    agenda_riders.settle(pax_state, pax, pax_state.agenda.pending_riders[0])  # type: ignore[union-attr]
    assert calls == []  # replaced rider: the official payout is not reachable

    official_state = rider_state()
    agenda_riders.settle(
        official_state, official, official_state.agenda.pending_riders[0]  # type: ignore[union-attr]
    )
    assert calls == ["official"]


# --- Explicit registry wins over the bound one -------------------------------------------------


def test_explicit_registry_beats_the_bound_one(
    official: StaticDataRegistry, pax: StaticDataRegistry
) -> None:
    state = _agenda_state([LAW])
    state.players["p1"].technologies = [agenda_phase.PREDICTIVE_INTELLIGENCE]
    revealed = agenda_phase.reveal_agenda(state, official, "p2")

    # The bound registry says official, the explicit one is PAX.
    rules_hooks.bind_registry(official)
    assert agenda_phase.predictive_ready(revealed, "p1", pax) is False

    # ... and the other way round.
    rules_hooks.bind_registry(pax)
    assert agenda_phase.predictive_ready(revealed, "p1", official) is True

    def rider_state() -> GameState:
        follower = _agenda_state([LAW])
        follower.active_effects = [
            ActiveEffect(
                id="r1", key="action_cards:const_rider", scope="agenda",
                owner="p1", data={"outcome": "for"},
            )
        ]
        return follower

    # Construction Rider is coded in PAX too (T-0115): the explicit registry picks the
    # SETTLER (the reward in play), not whether the prediction is a rider at all.
    key = "action_cards:const_rider"
    official_settler = agenda_riders._SETTLERS[key]  # noqa: SLF001
    rules_hooks.bind_registry(official)
    follower = rider_state()
    assert [effect.id for effect in agenda_riders.withhold(follower, pax)] == ["r1"]
    assert agenda_riders._active(  # noqa: SLF001
        agenda_riders._SETTLERS, agenda_riders._VARIANT_SETTLERS, pax, key,  # noqa: SLF001
    ) != [official_settler]

    rules_hooks.bind_registry(pax)
    follower = rider_state()
    assert [effect.id for effect in agenda_riders.withhold(follower, official)] == ["r1"]
    assert agenda_riders._active(  # noqa: SLF001
        agenda_riders._SETTLERS, agenda_riders._VARIANT_SETTLERS, official, key,  # noqa: SLF001
    ) == [official_settler]

    # A relic loss uses the explicit registry even when another one is bound.
    rules_hooks.bind_registry(official)
    transfer_state = _relic_state("shard")
    relics.transfer(transfer_state, "p1", "p2", "shard", registry=pax)
    assert transfer_state.players["p1"].victory_points == 4  # PAX Shard is coded (T-0121)

    rules_hooks.bind_registry(pax)
    transfer_state = _relic_state("shard")
    relics.transfer(transfer_state, "p1", "p2", "shard", registry=official)
    assert transfer_state.players["p1"].victory_points == 4


# --- PAX rulings W3-PN-3 (T-0382): spy-net ... war-funding ---------------------------------------
#
# Every test below body-checks one point of ``docs/rules_pax/C_promissory_notes.md`` in the
# PAX content set (the point text is quoted in the docstring). Official-only proofs elsewhere
# (yssaril/argent/letnev ruling tests) are not cited here: a PAX point needs the PAX path.


def _pn3_state() -> GameState:
    """p1 (red Sol) is the holder; p2 owns the note under test; p3 completes the table."""
    state = GameState(
        phase=Phase.ACTION,
        active_player_id="p1",
        seating_order=["p1", "p2", "p3"],
        players={
            "p1": PlayerState(player_id="p1", color="red", faction="sol", commodity_value=4),
            "p2": PlayerState(player_id="p2", color="blue", faction="sardakk"),
            "p3": PlayerState(player_id="p3", color="green", faction="arborec"),
        },
        systems={
            "101": SystemState(position="101", system_id="19"),
            "102": SystemState(position="102", system_id="115"),
        },
        rng_seed=2026,
    )
    state.systems["102"].planet_units = {"planetA": {"p1": {"infantry": 1}}}
    state.systems["102"].planet_owners = {"planetA": "p1"}
    return state


def _pn3_row(state: GameState, registry: StaticDataRegistry, note: str, player: str = "p1") -> Any:
    rows = {row["note_id"]: row for row in promissory_play.playability(state, registry, player)}
    assert note in rows, rows
    return rows[note]


def _pn3_effect(note: str) -> Any:
    effect = rules_hooks.effect_for(f"promissory_notes:{note}")
    assert effect is not None, note
    return effect


def _pn3_offer(state: GameState, fragment: str) -> Any:
    offer = next((o for o in state.pending_offers if fragment in o.label), None)
    assert offer is not None, [o.label for o in state.pending_offers]
    return offer


def _pn3_answer(state: GameState, offer: Any, params: dict[str, Any]) -> None:
    hook = rules_hooks.hook_by_seq(offer.hook_seq)
    assert hook is not None
    hook.fn(state, offer.owner_id or offer.player_id, {**offer.ctx, "params": params})


def _pn3_spy_state(hand: list[str]) -> GameState:
    """p1 holds the Yssaril p2's Spy Net at the start of p1's turn, Yssaril hand = ``hand``."""
    state = _pn3_state()
    state.players["p2"].faction = "yssaril"
    state.players["p1"].private.promissory_notes.append("spynet")
    state.players["p2"].private.action_cards = list(hand)
    state.turn_end_window = TurnEndWindow(next_player="p1")  # "at the start of your turn"
    return state


@pax_ruling("C_promissory_notes/spy-net/1")
def test_pax_spy_net_already_held_played_once_then_not_again_this_turn(
    pax: StaticDataRegistry,
) -> None:
    """Already has it: may play it, receive it again, but not play it again that turn."""
    rules_hooks.bind_registry(pax)
    state = _pn3_spy_state(["sabotage", "bribery"])
    assert _pn3_row(state, pax, "spynet")["playable"]
    played, _implemented = promissory_play.play(state, pax, "p1", "spynet")
    assert "spynet" in played.players["p2"].private.promissory_notes  # returned to the Yssaril
    promissory_notes.transfer(played, "p2", "p1", "spynet")  # received again in a transaction
    assert "spynet" in played.players["p1"].private.promissory_notes
    row = _pn3_row(played, pax, "spynet")
    assert not row["playable"]  # the start-of-turn timing has passed
    assert "already played in this timing window" in str(row["reason"])


@pax_ruling("C_promissory_notes/spy-net/2")
def test_pax_spy_net_received_at_turn_start_plays_at_once(pax: StaticDataRegistry) -> None:
    """Receiving it at the start of your turn lets you play it at once."""
    rules_hooks.bind_registry(pax)
    state = _pn3_spy_state(["sabotage", "bribery", "salvage"])
    state.players["p1"].private.promissory_notes.remove("spynet")
    state.players["p2"].private.promissory_notes.append("spynet")
    promissory_notes.transfer(state, "p2", "p1", "spynet")  # arrives at the start of p1's turn
    assert _pn3_row(state, pax, "spynet")["playable"]
    played, implemented = promissory_play.play(state, pax, "p1", "spynet")
    assert implemented
    assert "spynet" in played.players["p2"].private.promissory_notes  # returned after the play
    assert _pn3_offer(played, "show 2") is not None


@pax_ruling("C_promissory_notes/spy-net/3", "C_promissory_notes/spy-net/6")
def test_pax_spy_net_show_two_take_one_discard_the_other(pax: StaticDataRegistry) -> None:
    """Yssaril shows 2; holder takes 1, the other goes to the discard pile (not back to hand)."""
    rules_hooks.bind_registry(pax)
    state = _pn3_spy_state(["sabotage", "bribery", "salvage"])
    _pn3_effect("spynet")(state, pax, "p1", {"__owner": "p2", "__note": "spynet"})
    show = _pn3_offer(state, "show 2")
    assert show.player_id == "p2"  # the Yssaril's own decision
    _pn3_answer(state, show, {"cards": ["sabotage", "bribery"]})
    pick = _pn3_offer(state, "take 1")
    assert pick.player_id == "p1"  # the holder's pick
    assert [str(c) for c in pick.ctx.get("cards") or ()] == ["sabotage", "bribery"]
    _pn3_answer(state, pick, {"card": "sabotage"})
    assert state.players["p1"].private.action_cards == ["sabotage"]
    assert state.players["p2"].private.action_cards == ["salvage"]
    assert state.decks.action_card_discard == ["bribery"]  # discarded, not returned to the hand


@pax_ruling("C_promissory_notes/spy-net/4")
def test_pax_spy_net_needs_two_action_cards(pax: StaticDataRegistry) -> None:
    """The Yssaril needs at least 2 action cards to show."""
    rules_hooks.bind_registry(pax)
    state = _pn3_spy_state(["sabotage"])
    row = _pn3_row(state, pax, "spynet")
    assert not row["playable"]
    assert "fewer than 2 action cards" in str(row["reason"])
    with pytest.raises(ValueError, match="fewer than 2 action cards"):
        _pn3_effect("spynet")(state, pax, "p1", {"__owner": "p2", "__note": "spynet"})
    assert state.decks.action_card_discard == []  # nothing leaked into a discard


@pax_ruling("C_promissory_notes/spy-net/5")
def test_pax_spy_net_both_decisions_have_no_auto(pax: StaticDataRegistry) -> None:
    """The Yssaril's show-choice and the holder's pick are both decisions, with no auto."""
    from src.core.hooks import promissory_pax

    rules_hooks.bind_registry(pax)
    state = _pn3_spy_state(["sabotage", "bribery", "salvage"])
    _pn3_effect("spynet")(state, pax, "p1", {"__owner": "p2", "__note": "spynet"})
    show = _pn3_offer(state, "show 2")
    show_inputs = promissory_pax.spy_show_inputs(state, pax, show.player_id, show.ctx)
    assert len(show_inputs) == 1 and "auto" not in show_inputs[0]
    assert show_inputs[0]["min"] == show_inputs[0]["max"] == 2
    _pn3_answer(state, show, {"cards": ["sabotage", "bribery"]})
    pick = _pn3_offer(state, "take 1")
    pick_inputs = promissory_pax.spy_pick_inputs(state, pax, pick.player_id, pick.ctx)
    assert len(pick_inputs) == 1 and "auto" not in pick_inputs[0]
    assert {o["value"] for o in pick_inputs[0]["options"]} == {"sabotage", "bribery"}
    assert pick_inputs[0]["always"] is True  # a real decision, never silently auto-resolved


@pax_ruling("C_promissory_notes/spy-net/7")
def test_pax_spy_net_two_copies_count_as_two_cards(pax: StaticDataRegistry) -> None:
    """Two copies of one action card count as two cards for the show (cards, not names)."""
    from src.core.hooks import promissory_pax

    rules_hooks.bind_registry(pax)
    state = _pn3_spy_state(["sabotage", "sabotage", "bribery"])
    _pn3_effect("spynet")(state, pax, "p1", {"__owner": "p2", "__note": "spynet"})
    show = _pn3_offer(state, "show 2")
    inputs = promissory_pax.spy_show_inputs(state, pax, "p2", show.ctx)
    assert [o["value"] for o in inputs[0]["options"]] == ["sabotage", "sabotage", "bribery"]
    _pn3_answer(state, show, {"cards": ["sabotage", "sabotage"]})  # both copies are showable
    pick = _pn3_offer(state, "take 1")
    _pn3_answer(state, pick, {"card": "sabotage"})
    assert state.players["p1"].private.action_cards == ["sabotage"]
    assert state.players["p2"].private.action_cards == ["bribery"]
    assert state.decks.action_card_discard == ["sabotage"]  # the other copy is discarded


def _pn3_ambuscade_state() -> GameState:
    """p1 holds the Argent p2's Ambuscade; an invasion of planetA is under way."""
    state = _pn3_state()
    state.players["p2"].faction = "argent"
    state.players["p1"].private.promissory_notes.append("ambuscade")
    state.active_system = "102"
    state.systems["102"].planet_units.setdefault("planetA", {})["p2"] = {"infantry": 1}
    state.systems["102"].planet_owners["planetA"] = "p2"
    state.invasion = InvasionState(position="102", attacker="p1", phase=InvasionPhase.BOMBARDMENT)
    return state


@pax_ruling("C_promissory_notes/strike-wing-ambuscade/1")
def test_pax_ambuscade_gives_one_additional_die_to_a_unit_ability_roll(
    pax: StaticDataRegistry,
) -> None:
    """One chosen unit making a unit-ability roll rolls 1 additional die (the die source)."""
    rules_hooks.bind_registry(pax)
    state = _pn3_ambuscade_state()
    state.systems["102"].planet_owners["planetA"] = "p3"
    played, _implemented = promissory_play.play(state, pax, "p1", "ambuscade")
    assert active_effects.has_effect(played, "p1", "promissory_notes:ambuscade:die")
    assert "ambuscade" in played.players["p2"].private.promissory_notes  # returned to Argent
    rules_hooks.bind_registry(pax)
    sources = extra_dice.sources(played, "p1", rules_hooks.POINT_COMBAT_AFB_EXTRA_DICE)
    assert [(s.key, s.dice) for s in sources] == [("promissory_notes:ambuscade", 1)]
    assigned = extra_dice.assign(sources, {"destroyer": 9, "fighter": 7}, {})
    assert assigned == {}  # never silent: the holder picks the unit group ("auto" picks below)
    assigned = extra_dice.assign(
        sources, {"destroyer": 9, "fighter": 7}, {"promissory_notes:ambuscade": "destroyer"}
    )
    assert assigned == {"destroyer": 1}  # exactly one die, to one chosen unit group


@pax_ruling("C_promissory_notes/strike-wing-ambuscade/2")
def test_pax_ambuscade_only_against_units_not_controlled_by_argent(
    pax: StaticDataRegistry,
) -> None:
    """Limited to rolls against units not controlled by the Argent player."""
    rules_hooks.bind_registry(pax)
    state = _pn3_ambuscade_state()  # planetA is the Argent p2's: the targets are Argent's
    row = _pn3_row(state, pax, "ambuscade")
    assert not row["playable"]
    assert "not controlled by the Argent player" in str(row["reason"])
    state.systems["102"].planet_owners["planetA"] = "p3"  # targets no longer Argent-controlled
    assert _pn3_row(state, pax, "ambuscade")["playable"]


@pax_ruling("C_promissory_notes/strike-wing-ambuscade/3")
def test_pax_ambuscade_opponent_from_combat_or_invasion_and_none_allows(
    pax: StaticDataRegistry,
) -> None:
    """Opponent is read from the active combat or the invasion; no target controller allows it."""
    rules_hooks.bind_registry(pax)
    # From the invasion: the Argent-controlled planet blocks, a third player's planet allows.
    invasion = _pn3_ambuscade_state()
    assert not _pn3_row(invasion, pax, "ambuscade")["playable"]
    invasion.systems["102"].planet_owners["planetA"] = "p3"
    assert _pn3_row(invasion, pax, "ambuscade")["playable"]
    # No target controller known: the roll is allowed.
    invasion.systems["102"].planet_owners = {}
    assert _pn3_row(invasion, pax, "ambuscade")["playable"]
    # From the active combat: the opponent is the other combatant (the read the PAX
    # condition compares against the Argent owner; the invasion flips above prove the block).
    from src.core.hooks import promissory_pax

    combat_state = _pn3_state()
    combat_state.players["p2"].faction = "argent"
    combat_state.players["p1"].private.promissory_notes.append("ambuscade")
    combat_state.active_system = "102"
    combat_state.active_combat = ActiveCombat(
        position="102", attacker="p1", defender="p2", kind="space", step=CombatStep.AFB
    )
    assert promissory_pax._ambuscade_opponent(combat_state, "p1") == "p2"  # noqa: SLF001
    combat_state.active_combat.defender = "p3"
    assert promissory_pax._ambuscade_opponent(combat_state, "p1") == "p3"  # noqa: SLF001
    combat_state.active_combat = None
    combat_state.invasion = None
    assert promissory_pax._ambuscade_opponent(combat_state, "p1") is None  # noqa: SLF001


@pax_ruling("C_promissory_notes/strike-wing-ambuscade/4")
def test_pax_ambuscade_unit_ability_includes_afb_and_space_cannon(
    pax: StaticDataRegistry,
) -> None:
    """"Unit ability" includes anti-fighter barrage and space cannon (and bombardment)."""
    rules_hooks.bind_registry(pax)
    state = _pn3_ambuscade_state()
    state.systems["102"].planet_owners["planetA"] = "p3"
    played, _implemented = promissory_play.play(state, pax, "p1", "ambuscade")
    rules_hooks.bind_registry(pax)
    for point in (
        rules_hooks.POINT_COMBAT_AFB_EXTRA_DICE,
        rules_hooks.POINT_SPACE_CANNON_EXTRA_DICE,
        rules_hooks.POINT_BOMBARDMENT_EXTRA_DICE,
    ):
        assert rules_hooks.modify(point, played, "p1", 0, {}) == 1, point
        keys = [s.key for s in extra_dice.sources(played, "p1", point)]
        assert keys == ["promissory_notes:ambuscade"], point


def _pn3_tekklar_state(active: str = "p1") -> GameState:
    """Ground combat p1 (holder) vs p3 at 102; the N'orr is p2."""
    state = _pn3_state()
    state.players["p2"].faction = "sardakk"
    state.players["p1"].private.promissory_notes.append("tekklar")
    state.active_player_id = active
    state.active_combat = ActiveCombat(
        position="102", attacker="p1", defender="p3", kind="ground", step=CombatStep.ROLL
    )
    return state


@pax_ruling("C_promissory_notes/tekklar-legion/1")
def test_pax_tekklar_does_not_touch_afb_bombardment_or_space_cannon(
    pax: StaticDataRegistry,
) -> None:
    """It does not affect anti-fighter barrage, bombardment or space cannon rolls."""
    rules_hooks.bind_registry(pax)
    played, _implemented = promissory_play.play(_pn3_tekklar_state(), pax, "p1", "tekklar")
    rules_hooks.bind_registry(pax)
    combat_modifier = rules_hooks.modify(
        rules_hooks.POINT_COMBAT_ROLL_MODIFIER, played, "p1", 0, {"kind": "ground"}
    )
    assert combat_modifier == 2  # +1 base, +1 more as the active player: combat rolls do move
    for kind in ("afb", "bombardment", "space_cannon"):
        assert rules_hooks.roll_vs(played, "p1", "p3", kind) == 0, kind
    for point in (
        rules_hooks.POINT_COMBAT_AFB_EXTRA_DICE,
        rules_hooks.POINT_BOMBARDMENT_EXTRA_DICE,
        rules_hooks.POINT_SPACE_CANNON_EXTRA_DICE,
    ):
        assert "tekklar" not in [s.key for s in extra_dice.sources(played, "p1", point)], point
        assert rules_hooks.modify(point, played, "p1", 0, {}) == 0, point


@pax_ruling("C_promissory_notes/tekklar-legion/2")
def test_pax_tekklar_triggers_only_at_ground_combat_start_vs_non_norr(
    pax: StaticDataRegistry,
) -> None:
    """Triggers at the start of a ground combat against a player other than the N'orr."""
    rules_hooks.bind_registry(pax)
    state = _pn3_tekklar_state()
    assert _pn3_row(state, pax, "tekklar")["playable"]
    assert state.active_combat is not None
    state.active_combat.kind = "space"  # not a ground combat
    row = _pn3_row(state, pax, "tekklar")
    assert not row["playable"] and "invasion (ground) combat" in str(row["reason"])
    ground_vs_norr = _pn3_tekklar_state()
    assert ground_vs_norr.active_combat is not None
    ground_vs_norr.active_combat.defender = "p2"  # the N'orr itself
    row = _pn3_row(ground_vs_norr, pax, "tekklar")
    assert not row["playable"] and "other than the N'orr" in str(row["reason"])


@pax_ruling("C_promissory_notes/tekklar-legion/3", "C_promissory_notes/tekklar-legion/4")
def test_pax_tekklar_bonus_numbers_come_from_the_card_text(pax: StaticDataRegistry) -> None:
    """+1 per unit's combat rolls, +1 more while active; both numbers come from the card text."""
    rules_hooks.bind_registry(pax)
    assert card_amounts.card_amount(pax, "promissory_notes:tekklar", "bonus") == 1
    assert card_amounts.card_amount(pax, "promissory_notes:tekklar", "active_bonus") == 1
    for active, expected in (("p1", 2), ("p2", 1)):
        rules_hooks.bind_registry(pax)
        played, _implemented = promissory_play.play(
            _pn3_tekklar_state(active), pax, "p1", "tekklar"
        )
        rules_hooks.bind_registry(pax)
        modifier = rules_hooks.modify(
            rules_hooks.POINT_COMBAT_ROLL_MODIFIER, played, "p1", 0, {"kind": "ground"}
        )
        assert modifier == expected, active
        # The modifier is the holder's alone: the opponent gets nothing from the bonus effect.
        assert rules_hooks.modify(
            rules_hooks.POINT_COMBAT_ROLL_MODIFIER, played, "p3", 0, {"kind": "ground"}
        ) == 0


@pax_ruling("C_promissory_notes/tekklar-legion/5")
def test_pax_tekklar_returns_at_once_and_bonus_lasts_the_combat(pax: StaticDataRegistry) -> None:
    """The card returns as soon as the bonus is applied; the bonus lasts for the combat."""
    rules_hooks.bind_registry(pax)
    played, _implemented = promissory_play.play(_pn3_tekklar_state(), pax, "p1", "tekklar")
    assert "tekklar" in played.players["p2"].private.promissory_notes  # returned at once
    assert "tekklar" not in played.players["p1"].private.promissory_notes
    assert active_effects.has_effect(played, "p1", "promissory_notes:bsp_tekklar:bonus")
    assert active_effects.expire(played.clone(), Duration.COMBAT)  # combat-scoped effect
    rules_hooks.bind_registry(pax)
    assert rules_hooks.modify(
        rules_hooks.POINT_COMBAT_ROLL_MODIFIER, played, "p1", 0, {"kind": "ground"}
    ) == 2


@pax_ruling("C_promissory_notes/trade-convoys/1")
def test_pax_convoys_reduces_up_to_three_never_below_zero(pax: StaticDataRegistry) -> None:
    """Reduce the combined PRODUCTION value by up to 3, never below 0; 1 commodity per point."""
    rules_hooks.bind_registry(pax)
    planet = next(p for p in pax.planets.values() if (p.resources or 0) >= 2)
    assert card_amounts.card_amount(pax, "promissory_notes:convoys", "reduction") == 3
    assert card_amounts.card_amount(pax, "promissory_notes:convoys", "commodity") == 1

    def convoys_state() -> GameState:
        state = _pn3_state()
        state.players["p2"].faction = "hacan"
        state.players["p1"].private.promissory_notes.append("convoys")
        state.players["p1"].commodities = 0
        state.systems["102"].planet_units.setdefault(planet.id, {})["p1"] = {"spacedock": 1}
        state.systems["102"].planet_owners[planet.id] = "p1"
        state.active_system = "102"
        state.tactical_step = TacticalStep.PRODUCTION
        state.active_player_id = "p1"
        return state

    # A plain reduction: -2 PRODUCTION, +2 commodities.
    state = convoys_state()
    before = production.production_limit(state, None, pax, "p1")
    played, _impl = promissory_play.play(state, pax, "p1", "convoys", {"reduce": 2})
    assert production.production_limit(played, None, pax, "p1") == before - 2
    assert played.players["p1"].commodities == 2
    # Asking for more than the card allows is refused at the input, and clamped in the effect.
    state = convoys_state()
    before = production.production_limit(state, None, pax, "p1")
    with pytest.raises(ValueError, match="PRODUCTION to give up"):
        promissory_play.play(state, pax, "p1", "convoys", {"reduce": 99})
    clamp_state = convoys_state()
    _pn3_effect("convoys")(
        clamp_state, pax, "p1", {"reduce": 99, "__owner": "p2", "__note": "convoys"}
    )
    assert production.production_limit(clamp_state, None, pax, "p1") == max(0, before - 3)
    assert clamp_state.players["p1"].commodities == 3
    # Never below 0: a limit of 2 reduced by 3 lands on 0 and pays only 2 commodities.
    small = next(p for p in pax.planets.values() if p.resources == 0)
    state = convoys_state()
    state.systems["102"].planet_units.clear()
    state.systems["102"].planet_units[small.id] = {"p1": {"spacedock": 1}}
    state.systems["102"].planet_owners = {small.id: "p1"}
    before = production.production_limit(state, None, pax, "p1")
    assert before == 2
    _pn3_effect("convoys")(state, pax, "p1", {"reduce": 3, "__owner": "p2", "__note": "convoys"})
    assert production.production_limit(state, None, pax, "p1") == 0
    assert state.players["p1"].commodities == 2


@pax_ruling("C_promissory_notes/trade-convoys/2")
def test_pax_convoys_commodity_cap_applies(pax: StaticDataRegistry) -> None:
    """The commodity cap applies: commodities never exceed the commodity value."""
    rules_hooks.bind_registry(pax)
    planet = next(p for p in pax.planets.values() if (p.resources or 0) >= 4)
    state = _pn3_state()
    state.players["p2"].faction = "hacan"
    state.players["p1"].private.promissory_notes.append("convoys")
    state.players["p1"].commodities = 3  # commodity_value 4: room for exactly 1
    state.systems["102"].planet_units.setdefault(planet.id, {})["p1"] = {"spacedock": 1}
    state.systems["102"].planet_owners[planet.id] = "p1"
    state.active_system = "102"
    state.tactical_step = TacticalStep.PRODUCTION
    state.active_player_id = "p1"
    played, _impl = promissory_play.play(state, pax, "p1", "convoys", {"reduce": 2})
    assert played.players["p1"].commodities == 4  # capped, the second point is lost
    assert "convoys" in played.players["p2"].private.promissory_notes


@pax_ruling("C_promissory_notes/trade-convoys/3")
def test_pax_convoys_reduction_applies_before_order_and_is_consumed(
    pax: StaticDataRegistry,
) -> None:
    """Applied before the order's cost and consumed, not refunded by a split order."""
    rules_hooks.bind_registry(pax)
    planet = next(p for p in pax.planets.values() if (p.resources or 0) >= 2)
    state = _pn3_state()
    state.players["p2"].faction = "hacan"
    state.players["p1"].private.promissory_notes.append("convoys")
    state.players["p1"].commodities = 0
    state.players["p1"].trade_goods = 10
    state.systems["102"].planet_units.setdefault(planet.id, {})["p1"] = {"spacedock": 1}
    state.systems["102"].planet_owners[planet.id] = "p1"
    state.active_system = "102"
    state.tactical_step = TacticalStep.PRODUCTION
    state.active_player_id = "p1"
    before = production.production_limit(state, None, pax, "p1")
    played, _impl = promissory_play.play(state, pax, "p1", "convoys", {"reduce": 2})
    reduced = before - 2
    assert production.production_limit(played, None, pax, "p1") == reduced  # before any order
    for _ in range(2):  # split orders of the same production: capacity stays consumed
        played = production.produce(
            played, HexGrid(), pax, "p1", [production.ProductionOrder("infantry", 1, planet.id)]
        )
        assert production.production_limit(played, None, pax, "p1") == reduced
        assert active_effects.has_effect(played, "p1", "promissory_notes:bsp_convoys:reduce")


@pax_ruling("C_promissory_notes/trade-convoys/4")
def test_pax_convoys_ends_with_tactical_or_granted_production(pax: StaticDataRegistry) -> None:
    """Ends with that production: end of tactical action, or finish of a card-granted one."""
    rules_hooks.bind_registry(pax)
    planet = next(p for p in pax.planets.values() if (p.resources or 0) >= 2)

    def convoys_state() -> GameState:
        state = _pn3_state()
        state.players["p2"].faction = "hacan"
        state.players["p1"].private.promissory_notes.append("convoys")
        state.systems["102"].planet_units.setdefault(planet.id, {})["p1"] = {"spacedock": 1}
        state.systems["102"].planet_owners[planet.id] = "p1"
        state.active_system = "102"
        state.tactical_step = TacticalStep.PRODUCTION
        state.active_player_id = "p1"
        return state

    before = production.production_limit(convoys_state(), None, pax, "p1")
    played, _impl = promissory_play.play(convoys_state(), pax, "p1", "convoys", {"reduce": 1})
    assert active_effects.has_effect(played, "p1", "promissory_notes:bsp_convoys:reduce")
    active_effects.expire(played, Duration.TACTICAL_ACTION)  # end of the tactical action
    assert not active_effects.has_effect(played, "p1", "promissory_notes:bsp_convoys:reduce")
    assert production.production_limit(played, None, pax, "p1") == before

    granted = convoys_state()
    granted.production_grant = ProductionGrant(
        player_id="p1", position="102", standalone=True, source="test grant"
    )
    played, _impl = promissory_play.play(granted, pax, "p1", "convoys", {"reduce": 1})
    assert active_effects.has_effect(played, "p1", "promissory_notes:bsp_convoys:reduce")
    finished = production.skip_grant(played)  # the card-granted production finishes
    assert not active_effects.has_effect(finished, "p1", "promissory_notes:bsp_convoys:reduce")


@pax_ruling("C_promissory_notes/trade-convoys/5")
def test_pax_convoys_nothing_produced_end_of_action_clears_it(pax: StaticDataRegistry) -> None:
    """If nothing is produced, the end of the action clears the reduction."""
    rules_hooks.bind_registry(pax)
    planet = next(p for p in pax.planets.values() if (p.resources or 0) >= 2)
    state = _pn3_state()
    state.players["p2"].faction = "hacan"
    state.players["p1"].private.promissory_notes.append("convoys")
    state.systems["102"].planet_units.setdefault(planet.id, {})["p1"] = {"spacedock": 1}
    state.systems["102"].planet_owners[planet.id] = "p1"
    state.active_system = "102"
    state.tactical_step = TacticalStep.PRODUCTION
    state.active_player_id = "p1"
    before = production.production_limit(state, None, pax, "p1")
    played, _impl = promissory_play.play(state, pax, "p1", "convoys", {"reduce": 2})
    assert production.production_limit(played, None, pax, "p1") == before - 2
    active_effects.expire(played, Duration.TACTICAL_ACTION)  # no unit was produced at all
    assert production.production_limit(played, None, pax, "p1") == before


@pax_ruling("C_promissory_notes/trade-convoys/6")
def test_pax_convoys_zero_reduction_is_legal_and_returns(pax: StaticDataRegistry) -> None:
    """A 0 reduction is a legal play; 0 commodities gained and the card returns."""
    rules_hooks.bind_registry(pax)
    planet = next(p for p in pax.planets.values() if (p.resources or 0) >= 2)
    state = _pn3_state()
    state.players["p2"].faction = "hacan"
    state.players["p1"].private.promissory_notes.append("convoys")
    state.players["p1"].commodities = 0
    state.systems["102"].planet_units.setdefault(planet.id, {})["p1"] = {"spacedock": 1}
    state.systems["102"].planet_owners[planet.id] = "p1"
    state.active_system = "102"
    state.tactical_step = TacticalStep.PRODUCTION
    state.active_player_id = "p1"
    assert _pn3_row(state, pax, "convoys")["playable"]
    before = production.production_limit(state, None, pax, "p1")
    played, _impl = promissory_play.play(state, pax, "p1", "convoys", {"reduce": 0})
    assert played.players["p1"].commodities == 0
    assert production.production_limit(played, None, pax, "p1") == before
    assert active_effects.has_effect(played, "p1", "promissory_notes:bsp_convoys:reduce")
    assert "convoys" in played.players["p2"].private.promissory_notes  # the card returns
    assert "convoys" not in played.players["p1"].private.promissory_notes


def _pn3_war_state(defender: str = "p3", log_phase: str = "COMBAT") -> GameState:
    """Dice are on the table (ASSIGN window): p1 holds the Letnev p2's War Funding."""
    state = _pn3_state()
    state.players["p2"].faction = "letnev"
    state.players["p1"].private.promissory_notes.append("war_funding")
    combat = ActiveCombat(
        position="102", attacker="p1", defender=defender, kind="space",
        step=CombatStep.ASSIGN, round=1,
    )
    combat.rolls = {
        "p1": [{"name": "cruiser", "dice": [1, 2], "hitsOn": 5, "baseType": "cruiser", "hits": 0}],
        defender: [
            {"name": "destroyer", "dice": [3, 4], "hitsOn": 9, "baseType": "destroyer", "hits": 0}
        ],
    }
    combat.log = [{"phase": log_phase, "hits": {"p1": 0, defender: 0}}]
    combat.pending_hits = {"p1": 0, defender: 0}
    state.active_combat = combat
    state.pending_window = TimingWindow(
        window_type=WindowType.COMBAT_ASSIGN_HITS, queue=["p1", defender], cursor=0
    )
    return state


@pax_ruling("C_promissory_notes/war-funding/1")
def test_pax_war_funding_rerolls_only_combat_rolls_not_afb(pax: StaticDataRegistry) -> None:
    """May reroll only combat rolls, not anti-fighter barrage rolls or similar."""
    rules_hooks.bind_registry(pax)
    state = _pn3_war_state()
    assert _pn3_row(state, pax, "war_funding")["playable"]
    afb_state = _pn3_war_state(log_phase="AFB")  # the AFB rolls are on the table instead
    row = _pn3_row(afb_state, pax, "war_funding")
    assert not row["playable"] and "after you roll" in str(row["reason"])
    afb_assign = _pn3_war_state()
    assert afb_assign.active_combat is not None
    afb_assign.active_combat.afb_assign = True  # assigning AFB hits: also not the combat window
    assert not _pn3_row(afb_assign, pax, "war_funding")["playable"]
    inputs = rules_hooks.inputs_for("promissory_notes:war_funding")
    assert inputs is not None
    fields = inputs(state, pax, "p1")
    assert [f["key"] for f in fields] == ["dice"]  # the offered dice are the combat rolls' dice
    assert [o["value"] for o in fields[0]["options"]] == ["0:0", "0:1"]


@pax_ruling("C_promissory_notes/war-funding/2", "C_promissory_notes/war-funding/3")
def test_pax_war_funding_once_per_round_but_again_in_a_later_round(
    pax: StaticDataRegistry,
) -> None:
    """Cannot be played twice in the same round; may be received again and played later."""
    rules_hooks.bind_registry(pax)
    played, _impl = promissory_play.play(_pn3_war_state(), pax, "p1", "war_funding", {"dice": []})
    assert active_effects.has_effect(played, "p1", "promissory_notes:war_funding:played")
    assert "war_funding" in played.players["p2"].private.promissory_notes  # returned
    promissory_notes.transfer(played, "p2", "p1", "war_funding")  # received again
    row = _pn3_row(played, pax, "war_funding")
    assert not row["playable"]  # not twice in the same combat round
    assert "already played this combat round" in str(row["reason"])
    # A later round of the same combat: the round marker expires, the note plays again.
    active_effects.expire(played, Duration.COMBAT_ROUND)
    assert played.active_combat is not None
    played.active_combat.round = 2
    assert _pn3_row(played, pax, "war_funding")["playable"]
    replayed, _impl = promissory_play.play(played, pax, "p1", "war_funding", {"dice": []})
    assert "war_funding" in replayed.players["p2"].private.promissory_notes
    assert active_effects.has_effect(replayed, "p1", "promissory_notes:war_funding:played")


@pax_ruling("C_promissory_notes/war-funding/4")
def test_pax_war_funding_rerolls_any_number_of_own_dice_vs_non_letnev(
    pax: StaticDataRegistry,
) -> None:
    """After rolling vs a non-Letnev in space combat, reroll any number of your own dice."""
    rules_hooks.bind_registry(pax)
    state = _pn3_war_state()  # defender p3 (Arborec), owner p2 is the Letnev
    inputs = rules_hooks.inputs_for("promissory_notes:war_funding")
    assert inputs is not None
    fields = inputs(state, pax, "p1")
    assert fields[0]["min"] == 0 and fields[0]["max"] == 2  # any number, incl. all/none
    played, _impl = promissory_play.play(
        state, pax, "p1", "war_funding", {"dice": ["0:0", "0:1"]}
    )
    assert played.active_combat is not None
    assert len(played.active_combat.rolls["p1"][0]["dice"]) == 2
    rerolls = [r for r in played.table_rolls if r.get("kind") == "war_funding"]
    assert rerolls and len(rerolls[-1]["dice"]) == 2  # both chosen dice were rerolled
    assert "war_funding" in played.players["p2"].private.promissory_notes


@pax_ruling("C_promissory_notes/war-funding/5")
def test_pax_war_funding_cannot_reroll_opponent_dice(pax: StaticDataRegistry) -> None:
    """Cannot reroll the opponent's dice: the PAX text dropped that clause (official has it)."""
    rules_hooks.bind_registry(pax)
    state = _pn3_war_state()
    inputs = rules_hooks.inputs_for("promissory_notes:war_funding")
    assert inputs is not None
    assert [f["key"] for f in inputs(state, pax, "p1")] == ["dice"]  # no opponent choice at all
    played, _impl = promissory_play.play(
        state, pax, "p1", "war_funding", {"dice": ["0:0"]}
    )
    assert played.active_combat is not None
    assert played.active_combat.rolls["p3"][0]["dice"] == [3, 4]  # opponent dice untouched
    rerolls = [r for r in played.table_rolls if r.get("kind") == "war_funding"]
    assert rerolls and rerolls[-1]["playerId"] == "p1"


@pax_ruling("C_promissory_notes/war-funding/6")
def test_pax_war_funding_after_the_roll_before_hits_assigned(pax: StaticDataRegistry) -> None:
    """Played after the roll and before hits are assigned."""
    rules_hooks.bind_registry(pax)
    before_roll = _pn3_war_state()
    assert before_roll.active_combat is not None
    before_roll.active_combat.step = CombatStep.ROLL  # dice not rolled yet: no window is open
    assert not _pn3_row(before_roll, pax, "war_funding")["playable"]
    assigned = _pn3_war_state()
    assert assigned.active_combat is not None
    assigned.active_combat.log[-1]["losses"] = {"p3": ["cruiser"]}  # hits already assigned
    row = _pn3_row(assigned, pax, "war_funding")
    assert not row["playable"] and "after you roll" in str(row["reason"])
    assert _pn3_row(_pn3_war_state(), pax, "war_funding")["playable"]  # in between: playable


@pax_ruling("C_promissory_notes/war-funding/7")
def test_pax_war_funding_vs_letnev_does_not_trigger(pax: StaticDataRegistry) -> None:
    """A combat against the Letnev player does not trigger it."""
    rules_hooks.bind_registry(pax)
    state = _pn3_war_state(defender="p2")  # p2 is the Letnev owner
    row = _pn3_row(state, pax, "war_funding")
    assert not row["playable"]
    assert "other than the Letnev" in str(row["reason"])
    assert _pn3_row(_pn3_war_state(defender="p3"), pax, "war_funding")["playable"]

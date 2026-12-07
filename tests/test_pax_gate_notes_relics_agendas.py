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
    agenda_phase,
    agenda_riders,
    promissory_play,
    relic_actions,
    relic_planets,
    relics,
    rules_hooks,
    variants,
)
from src.core.game_state import (
    ActiveEffect,
    AgendaPhaseState,
    GameState,
    PendingRider,
    Phase,
    PlayerState,
)
from src.core.registry import StaticDataRegistry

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
    state.players["p1"].technologies = [agenda_phase.PREDICTIVE_INTELLIGENCE]
    revealed = agenda_phase.reveal_agenda(state, official, "p2")
    revealed = agenda_phase.abstain(revealed, official, "p3")  # p3 votes first
    out = agenda_phase.cast_vote(
        revealed, official, "p1", "for", [], use_predictive=True
    )
    assert out.agenda is not None
    assert out.agenda.votes["p1"].votes == agenda_phase.PREDICTIVE_VOTES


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

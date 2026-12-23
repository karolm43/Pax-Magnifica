"""Testy akcji strategicznej (E8-T3): primary + okno secondary (RULES.md 30)."""

from __future__ import annotations

from collections.abc import Iterator

import pytest

from src.core import command_tokens, rules_hooks, strategic_action, timing
from src.core.game_state import GameState, Phase, PlayerState, SystemState, WindowType
from src.core.registry import StaticDataRegistry
from src.core.strategy_cards.base import CardContext


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    return StaticDataRegistry()


@pytest.fixture(autouse=True)
def _restore_bound_registry() -> Iterator[None]:
    """Tests here bind the registry globally (``rules_hooks.bind_registry``) for the
    Scepter/Mahact/Winnu hook reads - restore the previous binding after each test so
    the leak cannot reach other modules sharing the worker."""
    previous = rules_hooks.bound_registry()
    yield
    rules_hooks.bind_registry(previous)


def _state_three() -> GameState:
    """Trzech graczy; p1 aktywny z kartą Leadership (inicjatywa 1)."""
    return GameState(
        phase=Phase.ACTION,
        active_player_id="p1",
        seating_order=["p1", "p2", "p3"],
        players={
            "p1": PlayerState(player_id="p1", color="red", strategy_cards=[1]),
            "p2": PlayerState(player_id="p2", color="green"),
            "p3": PlayerState(player_id="p3", color="blue"),
        },
    )


def _lead(state: GameState, registry: StaticDataRegistry) -> GameState:
    """Pełne primary Leadership: zagranie + bez wydawania wpływu + 3 żetony do taktycznej."""
    state = strategic_action.play_strategy_card(state, registry, "p1", 1)
    state = strategic_action.submit_primary_step(state, registry, "p1", {})
    return strategic_action.submit_primary_step(state, registry, "p1", {"tactical": 3})


def test_leadership_initiative_matches_registry(registry: StaticDataRegistry) -> None:
    """Stała inicjatywy Leadership zgadza się z danymi (nie z pamięci)."""
    cards = {c.name: c.initiative for c in registry.strategy_card_set()}
    assert cards["Leadership"] == strategic_action._LEADERSHIP_INITIATIVE


def test_play_leadership_primary_grants_three_tokens(
    registry: StaticDataRegistry,
) -> None:
    state = _state_three()
    before = state.players["p1"].tactical_cc
    new = _lead(state, registry)
    assert new.players["p1"].tactical_cc == before + 3
    assert new.players["p1"].cc_reinf == state.players["p1"].cc_reinf - 3
    # Karta oznaczona jako zagrana.
    assert 1 in new.players["p1"].exhausted_strategy_cards


def test_play_opens_secondary_window_for_others(
    registry: StaticDataRegistry,
) -> None:
    new = _lead(_state_three(), registry)
    assert new.pending_window is not None
    assert new.pending_window.window_type is WindowType.STRATEGY_SECONDARY
    # Kolejka od gracza po aktywnym (p1), zegarowo: p2, p3. Inicjator pominięty.
    assert new.pending_window.queue == ["p2", "p3"]
    assert new.pending_window.context == {"initiative": 1, "free": "", "cost": 0}
    assert new.pending_window.current_responder == "p2"


def test_play_rejects_card_not_owned(registry: StaticDataRegistry) -> None:
    with pytest.raises(ValueError, match="does not hold"):
        strategic_action.play_strategy_card(_state_three(), registry, "p1", 5)


def test_play_solo_opens_no_window(registry: StaticDataRegistry) -> None:
    """Solo (brak innych graczy) — zagranie karty NIE otwiera okna secondary.

    Regresja: puste okno (kolejka []) zostawałoby ustawione jako ``pending_window``
    i BLOKOWAŁO End turn na stałe (nikt by go nie zamknął). Bez respondentów = bez okna,
    więc aktywny gracz może od razu zakończyć turę. Akcja i tak jest zaliczona.
    """
    state = GameState(
        phase=Phase.ACTION,
        active_player_id="p1",
        seating_order=["p1"],
        players={"p1": PlayerState(player_id="p1", color="red", strategy_cards=[1])},
    )
    new = strategic_action.play_strategy_card(state, registry, "p1", 1)
    assert new.pending_window is None
    assert new.players["p1"].took_action_this_turn is True
    assert 1 in new.players["p1"].exhausted_strategy_cards


def test_play_rejects_unknown_player(registry: StaticDataRegistry) -> None:
    with pytest.raises(ValueError, match="That player is not in this game"):
        strategic_action.play_strategy_card(_state_three(), registry, "x", 1)


def test_play_rejects_when_window_already_open(registry: StaticDataRegistry) -> None:
    state = _state_three()
    state = timing.open_window(state, WindowType.REACTION, ["p2"])
    with pytest.raises(ValueError, match="timing window is already open"):
        strategic_action.play_strategy_card(state, registry, "p1", 1)


def test_secondary_advances_and_closes(registry: StaticDataRegistry) -> None:
    state = _lead(_state_three(), registry)
    # p2 wykonuje secondary (szkielet — brak efektu liczbowego w T3).
    state = strategic_action.resolve_secondary(state, registry, "p2", execute=True)
    assert state.pending_window is not None
    assert state.pending_window.current_responder == "p3"
    # p3 pasuje → okno dopełnione i zamknięte automatycznie.
    state = strategic_action.resolve_secondary(state, registry, "p3", execute=False)
    assert state.pending_window is None


def test_secondary_out_of_order_rejected(registry: StaticDataRegistry) -> None:
    state = _lead(_state_three(), registry)
    with pytest.raises(ValueError, match="out-of-order"):
        strategic_action.resolve_secondary(state, registry, "p3", execute=True)


def test_secondary_without_window_rejected(registry: StaticDataRegistry) -> None:
    with pytest.raises(ValueError, match="No open strategy card secondary window"):
        strategic_action.resolve_secondary(_state_three(), registry, "p2", execute=True)


def test_secondary_rejects_wrong_window_type(registry: StaticDataRegistry) -> None:
    state = _state_three()
    state = timing.open_window(state, WindowType.REACTION, ["p2"])
    with pytest.raises(ValueError, match="No open strategy card secondary window"):
        strategic_action.resolve_secondary(state, registry, "p2", execute=True)


def test_play_rejected_after_other_action_this_turn(registry: StaticDataRegistry) -> None:
    """Jedna akcja na turę: po tactical/component nie wolno zagrać karty strategii."""
    state = _state_three()
    state.players["p1"].took_action_this_turn = True
    with pytest.raises(ValueError, match="already took an action"):
        strategic_action.play_strategy_card(state, registry, "p1", 1)


def test_play_rejected_when_not_active_player(registry: StaticDataRegistry) -> None:
    state = _state_three()
    state.players["p2"].strategy_cards = [2]
    with pytest.raises(ValueError, match="not p2's turn"):
        strategic_action.play_strategy_card(state, registry, "p2", 2)


def test_play_rejected_outside_action_phase(registry: StaticDataRegistry) -> None:
    state = _state_three()
    state.phase = Phase.STRATEGY
    with pytest.raises(ValueError, match="action phase"):
        strategic_action.play_strategy_card(state, registry, "p1", 1)


def test_play_rejected_when_passed_or_exhausted(registry: StaticDataRegistry) -> None:
    passed = _state_three()
    passed.players["p1"].passed = True
    with pytest.raises(ValueError, match="passed"):
        strategic_action.play_strategy_card(passed, registry, "p1", 1)
    used = _state_three()
    used.players["p1"].exhausted_strategy_cards = [1]
    with pytest.raises(ValueError, match="already played"):
        strategic_action.play_strategy_card(used, registry, "p1", 1)


# --- Cannot-pay secondary skips (RULES.md 30.1a, T-0422) ---


def _state_tech() -> GameState:
    return GameState(
        phase=Phase.ACTION,
        active_player_id="p1",
        seating_order=["p1", "p2", "p3"],
        players={
            "p1": PlayerState(player_id="p1", color="red", strategy_cards=[7]),
            "p2": PlayerState(player_id="p2", color="green"),
            "p3": PlayerState(player_id="p3", color="blue"),
        },
    )


def _played_tech(state: GameState, registry: StaticDataRegistry) -> GameState:
    """Technology played by p1, both primaries declined - the secondary window opens."""
    state = strategic_action.play_strategy_card(state, registry, "p1", 7)
    state = strategic_action.submit_primary_step(state, registry, "p1", {"tech": None})
    return strategic_action.submit_primary_step(state, registry, "p1", {"tech": None})


def _skips(state: GameState) -> list[dict[str, object]]:
    return [e for e in state.ability_notes if e.get("secondary_skipped")]


def test_tokenless_respondent_is_skipped_and_next_player_is_asked(
    registry: StaticDataRegistry,
) -> None:
    state = _state_tech()
    state.players["p2"].strategic_cc = 0
    state.players["p2"].cc_reinf = 0  # no pool token and no Scepter route either
    played = _played_tech(state, registry)
    assert played.pending_window is not None
    assert played.pending_window.current_responder == "p3"  # p2 never got the prompt
    assert "p2" in played.pending_window.responded
    skips = _skips(played)
    assert len(skips) == 1
    assert skips[0]["player"] == "p2"
    assert skips[0]["detail"] == "cannot_pay:no_strategy_token"
    assert skips[0]["initiative"] == "7"


def test_leadership_tokenless_respondent_is_still_asked(
    registry: StaticDataRegistry,
) -> None:
    """Leadership costs no token (RULES.md 30.2) - never skipped."""
    state = _state_three()
    state.players["p2"].strategic_cc = 0
    played = _lead(state, registry)
    assert played.pending_window is not None
    assert played.pending_window.current_responder == "p2"
    assert _skips(played) == []


def test_trade_chosen_tokenless_player_still_resolves_free(
    registry: StaticDataRegistry,
) -> None:
    """A Trade-chosen player resolves the free secondary automatically (RULES.md 30.6)."""
    state = _state_three()
    state.players["p2"].strategic_cc = 0
    state.players["p2"].commodity_value = 3
    opened = timing.open_window(
        state, WindowType.STRATEGY_SECONDARY, ["p2", "p3"],
        context={"initiative": 5, "free": "p2", "cost": 1},
    )
    after = strategic_action._auto_resolve_free(opened, CardContext(registry, None))
    assert after.players["p2"].commodities == 3  # the free secondary resolved
    assert after.pending_window is not None
    assert after.pending_window.current_responder == "p3"
    assert _skips(after) == []


def test_scepter_holder_with_empty_pool_is_still_asked(
    registry: StaticDataRegistry,
) -> None:
    """Scepter of Emelpar pays from reinforcements (C_relics) - public, so no skip."""
    rules_hooks.bind_registry(registry)
    state = _state_tech()
    state.players["p2"].strategic_cc = 0
    state.players["p2"].relics = ["emelpar"]
    played = _played_tech(state, registry)
    assert played.pending_window is not None
    assert played.pending_window.current_responder == "p2"
    assert "scepter" in command_tokens.strategy_token_sources(played, "p2")
    assert _skips(played) == []


def test_mahact_with_jae_mir_kan_and_a_board_token_is_still_asked(
    registry: StaticDataRegistry,
) -> None:
    """Jae Mir Kan removes the active player's board token instead (RULES.md 62.23)."""
    rules_hooks.bind_registry(registry)
    state = _state_tech()
    state.players["p2"].faction = "mahact"
    state.players["p2"].strategic_cc = 0
    state.systems = {"105": SystemState(position="105", system_id="26", command_tokens=["p1"])}
    played = _played_tech(state, registry)
    assert played.pending_window is not None
    assert played.pending_window.current_responder == "p2"
    assert command_tokens.secondary_token_alternatives(played, "p2")
    assert _skips(played) == []


def test_winnu_acquiescence_in_a_hand_means_nobody_is_skipped(
    registry: StaticDataRegistry,
) -> None:
    """Acquiescence Ω in a hand is a private "maybe" (RULES.md 30.1a): while Winnu performs
    the strategic action, no token-less non-Winnu respondent is skipped - the decision
    must not reveal who holds the note."""
    rules_hooks.bind_registry(registry)
    state = _state_tech()
    state.players["p1"].faction = "winnu"
    state.players["p2"].strategic_cc = 0
    state.players["p3"].private.promissory_notes = ["acq"]
    played = _played_tech(state, registry)
    assert played.pending_window is not None
    assert played.pending_window.current_responder == "p2"
    assert _skips(played) == []


def test_winnu_acquiescence_in_winnus_own_hand_lets_the_skip_proceed(
    registry: StaticDataRegistry,
) -> None:
    """The note in Winnu's own hand is outside the privacy rule - the skip proceeds."""
    rules_hooks.bind_registry(registry)
    state = _state_tech()
    state.players["p1"].faction = "winnu"
    state.players["p1"].private.promissory_notes = ["acq"]
    state.players["p2"].strategic_cc = 0
    played = _played_tech(state, registry)
    assert played.pending_window is not None
    assert played.pending_window.current_responder == "p3"
    assert [s["player"] for s in _skips(played)] == ["p2"]


def test_technology_player_with_a_token_but_short_on_resources_is_still_asked(
    registry: StaticDataRegistry,
) -> None:
    """Only the token side is checked (RULES.md 30.1a): <4 resources never skips."""
    state = _state_tech()
    state.players["p2"].strategic_cc = 1
    state.players["p2"].trade_goods = 0
    played = _played_tech(state, registry)
    assert played.pending_window is not None
    assert played.pending_window.current_responder == "p2"
    assert _skips(played) == []


def test_hero_window_tokenless_player_is_still_asked(
    registry: StaticDataRegistry,
) -> None:
    """Mathis Mathinus' chosen players are asked in the hero window (not a strategic
    action - F_winnu/mathis-mathinus-imperial-seal/1), token or none."""
    state = _state_tech()
    state.players["p2"].strategic_cc = 0
    opened = timing.open_window(
        state, WindowType.STRATEGY_SECONDARY, ["p2", "p3"],
        context={"initiative": 5, "free": "", "cost": 1, strategic_action.HERO_KEY: 1},
    )
    after = strategic_action._auto_resolve_free(opened, CardContext(registry, None))
    assert after.pending_window is not None
    assert after.pending_window.current_responder == "p2"
    assert _skips(after) == []


def test_strategize_and_perfect_synthesis_windows_are_never_skipped(
    registry: StaticDataRegistry,
) -> None:
    def _asked(state: GameState) -> None:
        after = strategic_action._auto_resolve_free(state, CardContext(registry, None))
        assert after.pending_window is not None
        assert after.pending_window.current_responder == "p2"
        assert _skips(after) == []

    state = _state_tech()
    state.players["p2"].strategic_cc = 0
    strategic_action.begin_strategize_secondary(state, "p2", 7, must_resolve=True)
    _asked(state)

    state = _state_tech()
    state.players["p2"].strategic_cc = 0
    strategic_action.begin_strategize_secondary(state, "p2", 7, from_reinforcements=True)
    _asked(state)


def test_secondary_payment_options_perfect_synthesis_sheet_pools(
    registry: StaticDataRegistry,
) -> None:
    """Empty reinforcements (62.15): each sheet pool holding a token is a way to pay, and
    ``resolve_secondary`` accepts every one of them."""
    state = _state_tech()
    player = state.players["p2"]
    player.cc_reinf = 0
    player.tactical_cc, player.fleet_cc, player.strategic_cc = 2, 0, 3
    # Diplomacy's secondary (ready planets) resolves with an empty payload; Technology's
    # would demand a research choice on top of the token choice.
    strategic_action.begin_strategize_secondary(state, "p2", 2, from_reinforcements=True)

    options = strategic_action.secondary_payment_options(state, "p2")

    assert options == [{"token_pool": "tactical"}, {"token_pool": "strategic"}]
    for option in options:
        after = strategic_action.resolve_secondary(
            state, registry, "p2", execute=True, payload=dict(option)
        )
        pool = str(option["token_pool"])
        attr = {"tactical": "tactical_cc", "strategic": "strategic_cc"}[pool]
        assert getattr(after.players["p2"], attr) == getattr(player, attr) - 1
        assert after.players["p2"].cc_reinf == 1  # spent to reinforcements, then spent on follow


def test_secondary_payment_options_empty_sheet_must_resolve_can_pass(
    registry: StaticDataRegistry,
) -> None:
    """No token anywhere (empty reinforcements AND empty sheet): no way to pay, so a player
    who must resolve the secondary may pass - never a dead end. No card creates this state
    today (Strategize sets must_resolve, Perfect Synthesis sets from_reinforcements, never
    both); the combination is pinned against a future card combining them."""
    state = _state_tech()
    player = state.players["p2"]
    player.cc_reinf = 0
    player.tactical_cc = player.fleet_cc = player.strategic_cc = 0
    strategic_action.begin_strategize_secondary(
        state, "p2", 7, from_reinforcements=True, must_resolve=True
    )

    assert strategic_action.secondary_payment_options(state, "p2") == []
    assert not strategic_action.secondary_pass_forbidden(state, "p2", registry)
    after = strategic_action.resolve_secondary(state, registry, "p2", execute=False)
    assert after.pending_window is None


def test_secondary_payment_options_plain_pool_and_reinforcements(
    registry: StaticDataRegistry,
) -> None:
    """The ordinary ways stay: a strategy-pool token, or a reinforcement token under
    Perfect Synthesis (plain payload, no pool choice needed)."""
    state = _state_tech()
    strategic_action.begin_strategize_secondary(state, "p2", 7)
    state.players["p2"].strategic_cc = 1
    assert strategic_action.secondary_payment_options(state, "p2") == [{}]

    state = _state_tech()
    state.players["p2"].cc_reinf = 2
    strategic_action.begin_strategize_secondary(state, "p2", 7, from_reinforcements=True)
    assert strategic_action.secondary_payment_options(state, "p2") == [{}]

"""Testy fazy strategii (Etap E2) — czyste funkcje ``strategy_phase``.

Reguły: RULES.md 13 (wybór karty = transfer TG z karty do gracza; akumulacja +1 TG
na niewybranych kartach; oznaczenie zagranej). Dane kart z rejestru (zestaw PoK, 8 kart).
"""

from __future__ import annotations

import pytest

from src.core import exhaust, strategy_phase
from src.core.game_state import GameState, PlayerState
from src.core.models import StrategyCardDef
from src.core.registry import StaticDataRegistry


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    return StaticDataRegistry()


def _state() -> GameState:
    """Stan z 3 graczami, jawną kolejnością miejsc i mówcą p1.

    Po wprowadzeniu ``Pick_Count`` (RULES.md 13) ``pick_strategy_card`` waliduje
    kolejność (musi wybierać bieżący picker = mówca na start) oraz liczbę graczy
    (3–8). Dlatego fikstura ma 3 graczy, ``seating_order`` i ``speaker_id`` — picker
    jest deterministyczny (p1 pierwszy). Przy 3 graczach ``Pick_Count = 2``.
    """
    return GameState(
        seating_order=["p1", "p2", "p3"],
        speaker_id="p1",
        active_player_id="p1",
        players={
            "p1": PlayerState(player_id="p1"),
            "p2": PlayerState(player_id="p2"),
            "p3": PlayerState(player_id="p3"),
        },
    )


def test_available_initiatives_pok_set(registry: StaticDataRegistry) -> None:
    # Domyślny zestaw PoK ma 8 kart o inicjatywach 1..8.
    assert strategy_phase.available_initiatives(registry) == [1, 2, 3, 4, 5, 6, 7, 8]


def test_pick_assigns_card_and_sets_initiative(
    registry: StaticDataRegistry,
) -> None:
    state = strategy_phase.pick_strategy_card(_state(), registry, "p1", 1)
    assert state.players["p1"].strategy_cards == [1]
    assert 1 in strategy_phase.picked_initiatives(state)


def test_pick_transfers_trade_goods_from_card(
    registry: StaticDataRegistry,
) -> None:
    # 2 TG on initiative 5: they stay on the card until the choice is final - the next player
    # chooses (C_action_cards, Public Disgrace) - then the picker gains them.
    base = _state()
    base.strategy_card_tg = {5: 2}
    base.players["p1"].trade_goods = 1
    state = strategy_phase.pick_strategy_card(base, registry, "p1", 5)
    assert state.players["p1"].trade_goods == 1
    assert state.strategy_card_tg[5] == 2
    state = strategy_phase.pick_strategy_card(state, registry, str(state.active_player_id), 1)
    assert state.players["p1"].trade_goods == 3  # 1 + 2 z karty
    assert state.strategy_card_tg[5] == 0


def test_pick_rejects_already_picked(registry: StaticDataRegistry) -> None:
    state = strategy_phase.pick_strategy_card(_state(), registry, "p1", 3)
    with pytest.raises(ValueError, match="already taken"):
        strategy_phase.pick_strategy_card(state, registry, "p2", 3)


def test_pick_rejects_card_outside_set(registry: StaticDataRegistry) -> None:
    with pytest.raises(ValueError, match="not in the set"):
        strategy_phase.pick_strategy_card(_state(), registry, "p1", 9)


def test_pick_rejects_unknown_player(registry: StaticDataRegistry) -> None:
    with pytest.raises(ValueError, match="That player is not in this game"):
        strategy_phase.pick_strategy_card(_state(), registry, "ghost", 1)


def test_play_marks_exhausted(registry: StaticDataRegistry) -> None:
    state = strategy_phase.pick_strategy_card(_state(), registry, "p1", 2)
    played = strategy_phase.play_strategy_card(state, "p1", 2)
    assert 2 in played.players["p1"].exhausted_strategy_cards


def test_play_is_idempotent(registry: StaticDataRegistry) -> None:
    state = strategy_phase.pick_strategy_card(_state(), registry, "p1", 2)
    once = strategy_phase.play_strategy_card(state, "p1", 2)
    twice = strategy_phase.play_strategy_card(once, "p1", 2)
    assert twice.players["p1"].exhausted_strategy_cards == [2]


def test_play_rejects_card_not_owned(registry: StaticDataRegistry) -> None:
    with pytest.raises(ValueError, match="does not hold"):
        strategy_phase.play_strategy_card(_state(), "p1", 4)


def test_accumulate_adds_one_tg_to_unpicked(
    registry: StaticDataRegistry,
) -> None:
    # 3 graczy, Pick_Count=2: akumulacja wymaga ZAKOŃCZONEGO wyboru (guard R7.5).
    # Wybór jest RUNDOWY (p1, p2, p3, potem p1, p2, p3) — każdy bierze po 2 karty
    # (1–6); karty 7 i 8 zostają niewybrane.
    state = _state()  # speaker p1, kolejność p1, p2, p3
    for player_id, initiative in (
        ("p1", 1), ("p2", 2), ("p3", 3),  # runda 1
        ("p1", 4), ("p2", 5), ("p3", 6),  # runda 2
    ):
        state = strategy_phase.pick_strategy_card(
            state, registry, player_id, initiative
        )
    # Krok 2 (T-0323) położył TG już przy ostatnim wyborze — przed tą akumulacją.
    for init in [1, 2, 3, 4, 5, 6]:
        assert state.strategy_card_tg.get(init, 0) == 0
    for init in [7, 8]:
        assert state.strategy_card_tg[init] == 1
    acc = strategy_phase.accumulate_unpicked_tg(state, registry)
    # Wybrane karty 1..6 bez TG; niewybrane 7, 8 dostają +1.
    for init in [1, 2, 3, 4, 5, 6]:
        assert acc.strategy_card_tg.get(init, 0) == 0
    for init in [7, 8]:
        assert acc.strategy_card_tg[init] == 1
    # Powtórna akumulacja (bez nowego wyboru) NIE dokłada drugiej porcji: Krok 2
    # położył TG w tej rundzie (T-0323) — ścieżka końca rundy jest tego świadoma.
    acc2 = strategy_phase.accumulate_unpicked_tg(acc, registry)
    assert acc2.strategy_card_tg[7] == 1


def test_reset_returns_cards_to_pool_keeps_tg(
    registry: StaticDataRegistry,
) -> None:
    state = strategy_phase.pick_strategy_card(_state(), registry, "p1", 1)
    state = strategy_phase.play_strategy_card(state, "p1", 1)
    state.strategy_card_tg = {4: 3}
    reset = strategy_phase.reset_strategy_cards(state)
    assert reset.players["p1"].strategy_cards == []
    assert reset.players["p1"].exhausted_strategy_cards == []
    # Trade goods na kartach NIE są czyszczone (akumulują się między rundami).
    assert reset.strategy_card_tg == {4: 3}


def test_pick_does_not_mutate_input(registry: StaticDataRegistry) -> None:
    base = _state()
    strategy_phase.pick_strategy_card(base, registry, "p1", 1)
    assert base.players["p1"].strategy_cards == []  # wejście nietknięte


def _seated_state() -> GameState:
    """Stan z 3 graczami, jawną kolejnością miejsc i mówcą p2 (RULES.md 24)."""
    return GameState(
        seating_order=["p1", "p2", "p3"],
        speaker_id="p2",
        players={
            "p1": PlayerState(player_id="p1"),
            "p2": PlayerState(player_id="p2"),
            "p3": PlayerState(player_id="p3"),
        },
    )


def test_speaker_order_starts_from_speaker() -> None:
    # Mówca p2 → kolejność wyboru p2, p3, p1 (zegarowo od mówcy).
    state = _seated_state()
    assert strategy_phase.speaker_order(state) == ["p2", "p3", "p1"]


def test_speaker_order_fallback_without_seating() -> None:
    # Bez seating_order: kolejność po id, ale wciąż od mówcy, gdy znany.
    state = GameState(
        speaker_id="p2",
        players={
            "p1": PlayerState(player_id="p1"),
            "p2": PlayerState(player_id="p2"),
            "p3": PlayerState(player_id="p3"),
        },
    )
    assert strategy_phase.speaker_order(state) == ["p2", "p3", "p1"]


def test_next_picker_starts_with_speaker() -> None:
    assert strategy_phase.next_strategy_picker(_seated_state()) == "p2"


def test_pick_advances_active_in_speaker_order(
    registry: StaticDataRegistry,
) -> None:
    # 3 graczy → Pick_Count=2 (RULES.md 13): wybór jest RUNDOWY (tirules „Strategy
    # Phase", Step 1): najpierw KAŻDY bierze pierwszą kartę w speaker order, potem
    # KAŻDY drugą. Mówca p2, kolejność p2, p3, p1 → p2, p3, p1, p2, p3, p1.
    state = _seated_state()  # speaker p2, kolejność p2, p3, p1
    state.active_player_id = "p2"
    # Runda 1: p2 → p3 → p1.
    after = strategy_phase.pick_strategy_card(state, registry, "p2", 1)
    assert after.active_player_id == "p3"
    after = strategy_phase.pick_strategy_card(after, registry, "p3", 2)
    assert after.active_player_id == "p1"
    after = strategy_phase.pick_strategy_card(after, registry, "p1", 3)
    assert after.active_player_id == "p2"  # runda 1 kompletna → znów mówca p2
    # Runda 2: p2 → p3 → p1.
    after = strategy_phase.pick_strategy_card(after, registry, "p2", 4)
    assert after.active_player_id == "p3"
    after = strategy_phase.pick_strategy_card(after, registry, "p3", 5)
    assert after.active_player_id == "p1"
    # Ostatnia karta — wszyscy mają po 2 → brak kolejnego wybierającego, ale
    # aktywny NIE staje się None (RULES.md 31.4): wskazuje MÓWCĘ (p2), który
    # ogłosi przejście w fazę akcji przez /phase/next.
    after = strategy_phase.pick_strategy_card(after, registry, "p1", 6)
    assert after.active_player_id == "p2"
    # Wybór jest ukończony (gotowy do tranzycji) — potwierdza osobny mechanizm.
    strategy_phase.ensure_strategy_complete(after)


def test_reset_sets_active_to_speaker(registry: StaticDataRegistry) -> None:
    # Po rozdaniu kart i resecie faza strategii wraca do wyboru od mówcy.
    state = _seated_state()
    state = strategy_phase.pick_strategy_card(state, registry, "p2", 1)
    reset = strategy_phase.reset_strategy_cards(state)
    assert reset.active_player_id == "p2"  # mówca znów wybiera pierwszy


# --- validate_strategy_card_set (Task 2.17, Requirement 6.1, 6.2) ----------


def _card(initiative: int) -> object:
    """Minimalna atrapa karty z polem ``initiative`` (do testów walidacji)."""
    from src.core.models import StrategyCardDef

    return StrategyCardDef(
        id=f"sc{initiative}",
        name=f"Card {initiative}",
        source="pok",
        initiative=initiative,
    )


class _FakeRegistry:
    """Atrapa rejestru zwracająca ustaloną listę kart z ``strategy_card_set``."""

    def __init__(self, cards: list[object]) -> None:
        self._cards = cards

    def strategy_card_set(self, set_alias: str = "pok") -> list[object]:
        return self._cards


def test_validate_set_returns_eight_cards_for_pok(
    registry: StaticDataRegistry,
) -> None:
    # Prawdziwy zestaw PoK jest spójny: 8 kart, inicjatywy 1..8, bez duplikatów.
    cards = strategy_phase.validate_strategy_card_set(registry)
    assert len(cards) == 8
    assert sorted(c.initiative for c in cards) == [1, 2, 3, 4, 5, 6, 7, 8]


def test_validate_canonical_te_set_is_complete() -> None:
    """Kanoniczny zestaw TE (Thunder's Edge włączony) przechodzi walidację:
    8 kart z kompletem pól, a Construction/Warfare to warianty te4/te6 (RULES.md 14).
    """
    registry = StaticDataRegistry(
        enabled_sources=["base", "pok", "codex1", "codex2", "codex3", "codex4", "thunders_edge"]
    )
    cards = strategy_phase.validate_strategy_card_set(registry)
    assert len(cards) == 8
    ids = [c.id for c in cards]
    assert "te4construction" in ids
    assert "te6warfare" in ids


def test_validate_set_rejects_wrong_count() -> None:
    fake = _FakeRegistry([_card(i) for i in range(1, 8)])  # tylko 7 kart
    with pytest.raises(ValueError, match="Inconsistent card set"):
        strategy_phase.validate_strategy_card_set(fake)  # type: ignore[arg-type]


def test_validate_set_rejects_initiative_out_of_range() -> None:
    cards = [_card(i) for i in range(1, 8)] + [_card(9)]  # 8 kart, ale 9 poza 1..8
    fake = _FakeRegistry(cards)
    with pytest.raises(ValueError, match="outside range"):
        strategy_phase.validate_strategy_card_set(fake)  # type: ignore[arg-type]


def test_validate_set_rejects_duplicate_initiative() -> None:
    cards = [_card(i) for i in range(1, 8)] + [_card(1)]  # 8 kart, duplikat 1
    fake = _FakeRegistry(cards)
    with pytest.raises(ValueError, match="duplicate initiatives"):
        strategy_phase.validate_strategy_card_set(fake)  # type: ignore[arg-type]


# --- Testy brzegowe refaktoryzacji po przeglądzie semantycznym (znalezisko #7) ---


def test_ensure_complete_rejects_seating_players_mismatch() -> None:
    """Rozjazd seating_order↔players (znalezisko #1): gracz spoza niepustego
    ``seating_order`` (realna ścieżka God-Mode) → czytelny ValueError z
    ``ensure_strategy_complete`` ZANIM dojdzie do ``strict_initiative_order``.
    """
    state = GameState(
        seating_order=["p1", "p2"],  # p3 celowo poza listą miejsc
        speaker_id="p1",
        players={
            "p1": PlayerState(player_id="p1", strategy_cards=[1, 2]),
            "p2": PlayerState(player_id="p2", strategy_cards=[3, 4]),
            "p3": PlayerState(player_id="p3", strategy_cards=[5, 6]),
        },
    )
    with pytest.raises(ValueError, match="does not match the players"):
        strategy_phase.ensure_strategy_complete(state)


def test_ensure_complete_allows_empty_seating_order(
    registry: StaticDataRegistry,
) -> None:
    """Puste ``seating_order`` jest OK: ``speaker_order`` używa ``sorted(players)``,
    więc kompletny, poprawny set 3–8 graczy NIE rzuca (regresja po #1).
    """
    state = GameState(
        speaker_id="p1",
        players={
            "p1": PlayerState(player_id="p1", strategy_cards=[1, 2]),
            "p2": PlayerState(player_id="p2", strategy_cards=[3, 4]),
            "p3": PlayerState(player_id="p3", strategy_cards=[5, 6]),
        },
    )
    strategy_phase.ensure_strategy_complete(state)  # nie rzuca


def test_accumulate_rejects_wrong_player_count(
    registry: StaticDataRegistry,
) -> None:
    """Liczba graczy spoza 2–8 (znalezisko #2/#3): ``accumulate_unpicked_tg`` na
    stanie 1-osobowym RZUCA (zabezpiecza ścieżkę /round/next), zamiast cicho
    przepuścić akumulację. Dawny guard na ``next_strategy_picker`` by przepuścił.

    Uwaga: próg zmieniony na 2–8 (gra 2-osobowa jest teraz wspierana, ⚠️ ZAŁOŻENIE
    w RULES.md 13), więc nieobsługiwanym setem jest dopiero 1 gracz.
    """
    state = GameState(
        seating_order=["p1"],
        speaker_id="p1",
        players={
            "p1": PlayerState(player_id="p1"),
        },
    )
    with pytest.raises(ValueError, match="Invalid number of players"):
        strategy_phase.accumulate_unpicked_tg(state, registry)


def test_accumulate_incomplete_pick_keeps_message(
    registry: StaticDataRegistry,
) -> None:
    """Niekompletny wybór przy poprawnej liczbie graczy → komunikat akumulacji
    pozostaje bez zmian (kontrakt R7.5).
    """
    state = _state()  # 3 graczy, nikt nie wybrał kart
    with pytest.raises(ValueError, match="strategy phase not completed"):
        strategy_phase.accumulate_unpicked_tg(state, registry)


def _full_card(initiative: int) -> StrategyCardDef:
    """Karta z KOMPLETEM pól (nazwa/primary/secondary/kolor) — do testu #4."""
    return StrategyCardDef(
        id=f"sc{initiative}",
        name=f"Card {initiative}",
        source="pok",
        initiative=initiative,
        primaryTexts=["primary"],
        secondaryTexts=["secondary"],
        colourHexCode="#ffffff",
    )


def test_validate_set_rejects_missing_card_field() -> None:
    """Komplet pól karty (R6.4, przeniesiony do core — #4): karta bez nazwy →
    ValueError z ``validate_strategy_card_set`` (dawniej tylko w routerze).
    """
    cards: list[object] = [_full_card(i) for i in range(1, 8)]
    blank = _full_card(8)
    blank.name = ""  # brak nazwy — łamie komplet pól
    cards.append(blank)
    fake = _FakeRegistry(cards)
    with pytest.raises(ValueError, match="missing name field"):
        strategy_phase.validate_strategy_card_set(fake)  # type: ignore[arg-type]

# --- PAX Absol strategy-card exhaustion (T-0189, 8.23 / 84.1d / 84.2b) ------------------------


def _pax_state() -> GameState:
    """The 3-player strategy state of a PAX game (the content set is the rule gate)."""
    state = _state()
    state.decks.content_set = "pax-1.0"
    return state


def test_pax_picked_exhausted_pool_card_stays_exhausted(
    pax_registry: StaticDataRegistry,
) -> None:
    """84.1d: an exhausted card in the pool may be picked; it keeps its initiative and marker."""
    state = _pax_state()
    state.exhausted_pool_strategy_cards = [3]
    picked = strategy_phase.pick_strategy_card(state, pax_registry, "p1", 3)
    assert picked.players["p1"].strategy_cards == [3]
    assert picked.exhausted_pool_strategy_cards == []
    assert picked.players["p1"].exhausted_strategy_cards == [3]


def test_pax_agenda_exhaust_returns_the_card_trade_goods() -> None:
    """8.23: exhausting a pool card first returns its trade goods to the supply."""
    state = _pax_state()
    state.strategy_card_tg = {3: 2}
    assert exhaust.exhaust_strategy_card_by_initiative(state, 3) is None
    assert state.exhausted_pool_strategy_cards == [3]
    assert state.strategy_card_tg[3] == 0


def test_official_agenda_exhaust_leaves_the_pool_card_alone() -> None:
    """Official: a card in the pool has no exhausted state and keeps its trade goods."""
    state = _state()
    state.strategy_card_tg = {3: 2}
    assert exhaust.exhaust_strategy_card_by_initiative(state, 3) is None
    assert state.exhausted_pool_strategy_cards == []
    assert state.strategy_card_tg[3] == 2


def _picked_everything(state: GameState) -> GameState:
    """p1..p3 hold two cards each (Pick_Count 2): initiatives 7 and 8 stay unchosen."""
    state.players["p1"].strategy_cards = [1, 2]
    state.players["p2"].strategy_cards = [3, 4]
    state.players["p3"].strategy_cards = [5, 6]
    return state


def test_pax_unchosen_exhausted_card_gets_no_trade_good(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    """84.2b: the speaker places no trade good on an unchosen card that is exhausted."""
    official = _picked_everything(_state())
    official_acc = strategy_phase.accumulate_unpicked_tg(official, registry)
    # Official: no exhaustion state exists, both unchosen cards gain the trade good.
    assert official_acc.strategy_card_tg[7] == 1
    assert official_acc.strategy_card_tg[8] == 1
    state = _picked_everything(_pax_state())
    state.exhausted_pool_strategy_cards = [7]
    acc = strategy_phase.accumulate_unpicked_tg(state, pax_registry)
    assert acc.strategy_card_tg.get(7, 0) == 0  # exhausted: no trade good
    assert acc.strategy_card_tg[8] == 1


def test_pax_close_round_cards_skips_an_exhausted_unchosen_card(
    pax_registry: StaticDataRegistry,
) -> None:
    """84.2b at Step 2 (T-0323): an exhausted unchosen pool card gets no trade good,
    and the round end (``close_round_cards`` = ``POST /round/next``) adds nothing.

    Initiative 7 was exhausted by an agenda before the picks; Political Stability
    keeps p1's cards through the close, as before.
    """
    from src.core import active_effects
    from src.core.game_events import Duration

    state = _pax_state()
    state.exhausted_pool_strategy_cards = [7]
    for player_id, initiative in (
        ("p1", 1), ("p2", 2), ("p3", 3),
        ("p1", 4), ("p2", 5), ("p3", 6),
    ):
        state = strategy_phase.pick_strategy_card(state, pax_registry, player_id, initiative)
    # Step 2 landed with the last pick: 7 exhausted → nothing; 8 → +1.
    assert state.strategy_card_tg.get(7, 0) == 0
    assert state.strategy_card_tg[8] == 1
    active_effects.add_effect(state, strategy_phase.STABILITY_KEY, Duration.ROUND, owner="p1")
    closed = strategy_phase.close_round_cards(state, pax_registry)
    assert closed.strategy_card_tg.get(7, 0) == 0  # no second portion at the round change
    assert closed.strategy_card_tg[8] == 1
    assert closed.players["p1"].strategy_cards == [1, 4]  # Political Stability kept them
    assert closed.players["p2"].strategy_cards == []
    assert closed.exhausted_pool_strategy_cards == [7]  # readying is status step 6 only


def test_pax_undone_pick_returns_the_exhausted_card_to_the_pool(
    pax_registry: StaticDataRegistry,
) -> None:
    """Public Disgrace undoes the pick: the marker goes back to the pool with the card."""
    state = _pax_state()
    state.exhausted_pool_strategy_cards = [3]
    picked = strategy_phase.pick_strategy_card(state, pax_registry, "p1", 3)
    assert picked.exhausted_pool_strategy_cards == []
    assert picked.players["p1"].exhausted_strategy_cards == [3]
    strategy_phase.undo_last_pick(picked)
    assert picked.players["p1"].strategy_cards == []
    assert picked.exhausted_pool_strategy_cards == [3]
    assert 3 not in picked.players["p1"].exhausted_strategy_cards


# =========================================================================================
# The one pick predicate: forbidden cards and their card-text exceptions (T-0272)
# =========================================================================================


def _four_player_strategy_state() -> GameState:
    """Four players: ``Pick_Count`` 2 and 8 cards, so the last pick has one unchosen card left."""
    return GameState(
        seating_order=["p1", "p2", "p3", "p4"],
        speaker_id="p1",
        active_player_id="p1",
        players={pid: PlayerState(player_id=pid) for pid in ("p1", "p2", "p3", "p4")},
    )


def _bar_politics(state: GameState, player_id: str) -> GameState:
    """PAX Representative Government „Against" bars initiative 3 for ``player_id``."""
    from src.core import active_effects
    from src.core.game_events import Duration

    active_effects.add_effect(
        state, strategy_phase.REP_GOVT_BLOCK_KEY, Duration.GAME, owner=player_id,
        data={"forbidden": [3]},
    )
    return state


def _bar_last_pick_by_disgrace(state: GameState, player_id: str, initiative: int) -> GameState:
    """Public Disgrace bars the pick it just undid (R53 53.7) for ``player_id``."""
    from src.core import active_effects
    from src.core.game_events import Duration

    active_effects.add_effect(
        state, strategy_phase.DISGRACE_KEY, Duration.PHASE, owner=player_id,
        data={"forbidden": [initiative]},
    )
    return state


def test_forbidden_card_is_pickable_when_it_is_the_only_unchosen(
    registry: StaticDataRegistry,
) -> None:
    """Representative Government (Absol; ``assets/data/agendas/absol.json:461``): "cannot choose
    the Politics strategy card unless it is the only unchosen strategy card" (R51 51.10,
    R_strategy_phase/rules-reference/1-1.2). The last card goes to the player it bars, so the
    strategy phase never loses its final pick (fuzz PAX seed 4, finding 3).
    """
    state = _four_player_strategy_state()
    state.players["p1"].strategy_cards = [5]
    state.players["p2"].strategy_cards = [1, 2]
    state.players["p3"].strategy_cards = [4, 6]
    state.players["p4"].strategy_cards = [7, 8]
    _bar_politics(state, "p1")

    assert strategy_phase.forbidden_picks(state, "p1") == {3}
    assert strategy_phase.legal_picks(state, registry, "p1") == [3]  # the only unchosen card
    assert strategy_phase.can_pick(state, registry, "p1", 3)

    picked = strategy_phase.pick_strategy_card(state, registry, "p1", 3)
    assert picked.players["p1"].strategy_cards == [3, 5]


def test_forbidden_card_is_refused_while_another_unchosen_card_is_free(
    registry: StaticDataRegistry,
) -> None:
    """The "only unchosen" exception is exactly that: with initiative 8 still free next to the
    barred Politics, card 3 stays refused and 8 is the legal pick."""
    state = _four_player_strategy_state()
    state.players["p1"].strategy_cards = [5]
    state.players["p2"].strategy_cards = [1, 2]
    state.players["p3"].strategy_cards = [4, 6]
    state.players["p4"].strategy_cards = [7]
    _bar_politics(state, "p1")

    assert strategy_phase.legal_picks(state, registry, "p1") == [8]
    assert not strategy_phase.can_pick(state, registry, "p1", 3)
    with pytest.raises(ValueError, match="only unchosen strategy card"):
        strategy_phase.pick_strategy_card(state, registry, "p1", 3)

    picked = strategy_phase.pick_strategy_card(state, registry, "p1", 8)
    assert picked.players["p1"].strategy_cards == [5, 8]


def test_disgraced_card_stays_pickable_when_the_other_unchosen_card_is_barred(
    registry: StaticDataRegistry,
) -> None:
    """Public Disgrace ("That player must choose a different strategy card instead, if able",
    C_action_cards 397, R53 53.7) together with the law: with two unchosen cards the player is
    NOT able to choose a different one (the other is Politics, barred), so the ban lifts and the
    last pick exists - the phase cannot dead-end on two barred cards (T-0272).
    """
    state = _four_player_strategy_state()
    state.players["p1"].strategy_cards = [5]
    state.players["p2"].strategy_cards = [1, 2]
    state.players["p3"].strategy_cards = [4, 6]
    state.players["p4"].strategy_cards = [7]
    _bar_politics(state, "p1")
    _bar_last_pick_by_disgrace(state, "p1", 8)

    # Politics is barred (it is not the only unchosen card); the disgraced card is all that is left.
    assert strategy_phase.legal_picks(state, registry, "p1") == [8]
    with pytest.raises(ValueError, match="only unchosen strategy card"):
        strategy_phase.pick_strategy_card(state, registry, "p1", 3)

    picked = strategy_phase.pick_strategy_card(state, registry, "p1", 8)
    assert picked.players["p1"].strategy_cards == [5, 8]
    assert strategy_phase.forbidden_picks(picked, "p1") == {3}  # the disgrace ban was used up


# =========================================================================================
# Step 2: trade goods on unchosen cards land with the last pick (T-0323, R13)
# =========================================================================================


def _n_player_state(n: int) -> GameState:
    """``n`` players seated p1..pn, speaker p1, nobody has picked yet."""
    ids = [f"p{i}" for i in range(1, n + 1)]
    return GameState(
        seating_order=ids,
        speaker_id="p1",
        active_player_id="p1",
        players={pid: PlayerState(player_id=pid) for pid in ids},
    )


def _pick_all(state: GameState, registry: StaticDataRegistry) -> GameState:
    """Everybody picks in turn (lowest free initiative) until the phase completes."""
    while (picker := strategy_phase.next_strategy_picker(state)) is not None:
        free = strategy_phase.unchosen_initiatives(state, registry)
        state = strategy_phase.pick_strategy_card(state, registry, picker, free[0])
    return state


def test_step2_tg_land_on_last_pick_six_players(
    registry: StaticDataRegistry,
) -> None:
    """6 players, 1 card each: the moment the last pick lands, the 2 unchosen cards
    hold +1 TG (Step 2, R13) - visible through the whole action phase - and the
    round change adds nothing a second time."""
    state = _pick_all(_n_player_state(6), registry)
    assert strategy_phase.picked_initiatives(state) == {1, 2, 3, 4, 5, 6}
    assert state.strategy_card_tg.get(7, 0) == 1
    assert state.strategy_card_tg.get(8, 0) == 1
    for initiative in range(1, 7):
        assert state.strategy_card_tg.get(initiative, 0) == 0
    # Round change: cards return, pools stay exactly as Step 2 left them.
    closed = strategy_phase.close_round_cards(state, registry)
    assert closed.players["p1"].strategy_cards == []
    assert closed.strategy_card_tg.get(7, 0) == 1
    assert closed.strategy_card_tg.get(8, 0) == 1
    # And the legacy round-end accumulation (status step 8 path) is a no-op too.
    again = strategy_phase.accumulate_unpicked_tg(state, registry)
    assert again.strategy_card_tg.get(7, 0) == 1
    assert again.strategy_card_tg.get(8, 0) == 1


def test_step2_no_tg_when_every_card_chosen_four_players(
    registry: StaticDataRegistry,
) -> None:
    """4 players pick 2 each: all 8 cards are chosen, so Step 2 places nothing."""
    state = _pick_all(_n_player_state(4), registry)
    assert strategy_phase.picked_initiatives(state) == set(range(1, 9))
    assert all(amount == 0 for amount in state.strategy_card_tg.values())
    closed = strategy_phase.close_round_cards(state, registry)
    assert all(amount == 0 for amount in closed.strategy_card_tg.values())


def test_step2_tg_stack_on_manipulate_investments(
    registry: StaticDataRegistry,
) -> None:
    """Manipulate Investments placed its trade goods at the start of the phase;
    Step 2's +1 lands on top of them on the same unchosen card."""
    state = _n_player_state(6)
    strategy_phase.add_trade_goods_to_card(state, 7, 2)  # Manipulate Investments
    state = _pick_all(state, registry)
    assert state.strategy_card_tg[7] == 3  # 2 from Investments + 1 from Step 2
    assert state.strategy_card_tg[8] == 1


def test_step2_tg_undone_with_the_last_pick(
    registry: StaticDataRegistry,
) -> None:
    """Public Disgrace can still undo the last pick: its Step 2 placement goes
    with it, and the re-pick places +1 on the then-unchosen cards (no doubling)."""
    state = _n_player_state(6)
    for initiative in range(1, 6):
        picker = strategy_phase.next_strategy_picker(state)
        assert picker is not None
        state = strategy_phase.pick_strategy_card(state, registry, picker, initiative)
    last_picker = strategy_phase.next_strategy_picker(state)
    assert last_picker == "p6"
    state = strategy_phase.pick_strategy_card(state, registry, "p6", 6)
    assert state.strategy_card_tg.get(7, 0) == 1 and state.strategy_card_tg.get(8, 0) == 1

    strategy_phase.undo_last_pick(state)
    assert state.strategy_card_tg.get(7, 0) == 0
    assert state.strategy_card_tg.get(8, 0) == 0

    state = strategy_phase.pick_strategy_card(state, registry, "p6", 7)
    # Now 6 is the unchosen card alongside 8 - each holds exactly one Step 2 token.
    assert state.strategy_card_tg.get(6, 0) == 1
    assert state.strategy_card_tg.get(8, 0) == 1
    assert state.strategy_card_tg.get(7, 0) == 0


# =========================================================================================
# Round change (``/round/next`` -> ``close_round_cards``): the guarded TG fallback
# for legacy mid-round saves without the Step 2 marker (T-0351)
# =========================================================================================


def test_close_round_cards_legacy_state_without_step2_marker_places_tg_once(
    registry: StaticDataRegistry,
) -> None:
    """A save loaded mid-round (before T-0323) has completed picks but no Step 2
    marker: closing the round through ``close_round_cards`` (what ``/round/next``
    calls via ``phase_flow.announce_next_round``) places +1 TG on the unchosen
    cards 7 and 8 - exactly once - then returns every card to the pool."""
    state = _picked_everything(_state())  # manually assigned picks, no marker
    assert state.last_strategy_pick is None
    assert state.strategy_card_tg.get(7, 0) == 0
    assert state.strategy_card_tg.get(8, 0) == 0

    closed = strategy_phase.close_round_cards(state, registry)
    assert closed.strategy_card_tg[7] == 1
    assert closed.strategy_card_tg[8] == 1
    for initiative in range(1, 7):
        assert closed.strategy_card_tg.get(initiative, 0) == 0
    assert all(p.strategy_cards == [] for p in closed.players.values())

    # Closing again (cards already returned) adds nothing a second time.
    closed_again = strategy_phase.close_round_cards(closed, registry)
    assert closed_again.strategy_card_tg[7] == 1
    assert closed_again.strategy_card_tg[8] == 1


def test_close_round_cards_with_step2_marker_places_no_second_tg(
    registry: StaticDataRegistry,
) -> None:
    """A normal game (real picks, Step 2 already placed with the last pick and
    marked on ``last_strategy_pick``): the round change must not place a second
    portion - the marker guard in ``accumulate_unpicked_tg`` prevents it."""
    state = _pick_all(_n_player_state(6), registry)
    assert state.last_strategy_pick is not None
    assert state.last_strategy_pick.get("step2_tg_round") == state.round_number
    assert state.strategy_card_tg.get(7, 0) == 1
    assert state.strategy_card_tg.get(8, 0) == 1

    closed = strategy_phase.close_round_cards(state, registry)
    assert closed.strategy_card_tg.get(7, 0) == 1
    assert closed.strategy_card_tg.get(8, 0) == 1
    assert all(p.strategy_cards == [] for p in closed.players.values())

"""Faza strategii — wybór kart strategii (Etap E2 planu pełnej rozgrywki).

Czyste funkcje nad ``GameState``: przyjmują stan, zwracają NOWY stan (przez ``clone``),
nie mutując wejścia — spójne z Event Sourcingiem. Reguły spisane w ``docs/RULES.md`` 13
na podstawie danych AsyncTI4 (`strategy_cards/pok.json`) i logiki bota
(`StrategyCardManager.incrementTradeGoods`, `PickStrategyCardButtonHandler`). Zero reguł
z pamięci; numery/nazwy kart pochodzą z rejestru.

Zakres E2 (szkielet): pula kart, wybór (transfer trade goods z karty do gracza),
akumulacja +1 TG na niewybranych kartach w kroku 2 fazy strategii (R13, T-0323:
jak tylko ostatnia karta zostanie wybrana), oznaczenie karty jako zagranej
(exhausted). Rozstrzyganie efektów primary/secondary (Leadership +3 CC itd.) to etap E4.
"""

from __future__ import annotations

import random

from src.core import active_effects, economy, exhaust, law_tokens, rules_hooks, timing, triggers
from src.core.game_events import GameEvent, Moment
from src.core.game_state import GameState
from src.core.messages import UNKNOWN_PLAYER_MESSAGE
from src.core.models import StrategyCardDef
from src.core.registry import StaticDataRegistry

# Klucze efektów kart reakcji wpływających na wybór/zwrot kart strategii (RULES.md 53.7).
DISGRACE_KEY = "action_cards:disgrace"  # Public Disgrace: data["forbidden"] = zakazane inicjatywy
STABILITY_KEY = "action_cards:stability"  # Political Stability: karty strategii nie wracają
# PAX Representative Government "Against" (T-0125): its voters cannot choose Politics unless it
# is the only unchosen card. ``data["forbidden"]`` = initiatives (the PAX hook reads the number
# from the card text); inert in an official game (no such effect is ever created).
REP_GOVT_BLOCK_KEY = "agendas:rep_govt:pax"


def retains_strategy_cards(state: GameState, player_id: str) -> bool:
    """Czy Political Stability sprawia, że karty strategii gracza NIE wracają do puli."""
    return active_effects.has_effect(state, player_id, STABILITY_KEY)


def _barred_initiatives(state: GameState, player_id: str, key: str) -> set[int]:
    """Initiatives barred by ONE source (``data["forbidden"]`` of the effect with that key)."""
    barred: set[int] = set()
    for effect in active_effects.effects_for(state, player_id, key):
        barred.update(int(i) for i in effect.data.get("forbidden", []))
    return barred


def forbidden_picks(state: GameState, player_id: str) -> set[int]:
    """Barred initiatives, both sources merged (Public Disgrace + PAX Representative Government).

    These are the RAW bans without the exceptions their card texts grant - for reading (UI,
    tests, descriptions). What a player may really choose is ``legal_picks`` (the one rule).
    """
    return (
        _barred_initiatives(state, player_id, DISGRACE_KEY)
        | _barred_initiatives(state, player_id, REP_GOVT_BLOCK_KEY)
    )


def unchosen_initiatives(
    state: GameState, registry: StaticDataRegistry, set_alias: str | None = None
) -> list[int]:
    """Strategy cards of the set that nobody has chosen yet (ascending)."""
    taken = picked_initiatives(state)
    return [i for i in available_initiatives(registry, set_alias) if i not in taken]


def legal_picks(
    state: GameState,
    registry: StaticDataRegistry,
    player_id: str,
    *,
    set_alias: str | None = None,
) -> list[int]:
    """The cards this player MAY choose now - the one pick rule for ``core/`` and the bot (R65.4).

    A ban coming from an effect is never unconditional: each card text says when the card may
    still be taken.

    - Representative Government "Against" (Absol; ``assets/data/agendas/absol.json:461``:
      "cannot choose the Politics strategy card unless it is the only unchosen strategy card";
      R51 51.10; R_strategy_phase/rules-reference/1-1.2): the barred card is legal ONLY while it
      is the only unchosen card. With two free cards the ban holds - unlike the earlier rule
      "as long as some other non-barred card is free".
    - Public Disgrace (``assets/data/action_cards/action_cards.json:703``: "That player must
      choose a different strategy card instead, if able"; C_action_cards 397; R53 53.7;
      R_strategy_phase/rules-reference/1): the ban holds while ANOTHER free card the player may
      choose exists. When there is none ("if able" fails - e.g. the other free card is barred by
      the law), the ban lapses, so the phase never loses its last pick.

    With the shipped cards at least one pick always remains: the law bars Politics and exempts it
    when it is the only unchosen card. If every free card were barred (a law barring several
    cards), the list would be empty - a state with no rule, flagged in ticket T-0272.
    """
    free = unchosen_initiatives(state, registry, set_alias)
    barred_by_law = (
        _barred_initiatives(state, player_id, REP_GOVT_BLOCK_KEY) if len(free) > 1 else set()
    )
    barred_by_disgrace = {
        initiative
        for initiative in _barred_initiatives(state, player_id, DISGRACE_KEY)
        if any(other != initiative and other not in barred_by_law for other in free)
    }
    return [
        initiative
        for initiative in free
        if initiative not in barred_by_law and initiative not in barred_by_disgrace
    ]


def can_pick(
    state: GameState,
    registry: StaticDataRegistry,
    player_id: str,
    initiative: int,
    *,
    set_alias: str | None = None,
) -> bool:
    """Whether this player may choose that card now (a shadow of ``legal_picks``)."""
    return initiative in legal_picks(state, registry, player_id, set_alias=set_alias)


def available_initiatives(
    registry: StaticDataRegistry, set_alias: str | None = None
) -> list[int]:
    """Lista numerów inicjatywy kart w aktywnym zestawie (rosnąco).

    ``set_alias=None`` (domyślnie) → zestaw KANONICZNY wg włączonych źródeł
    (RULES.md 14): przy włączonym Thunder's Edge legalne są też te4/te6. Jawny alias
    wymusza konkretny zestaw (kompatybilność/testy).
    """
    return [card.initiative for card in registry.strategy_card_set(set_alias)]


def picked_initiatives(state: GameState) -> set[int]:
    """Zbiór numerów inicjatywy kart już wybranych przez graczy."""
    picked: set[int] = set()
    for player in state.players.values():
        picked.update(player.strategy_cards)
    return picked


def speaker_order(state: GameState) -> list[str]:
    """Kolejność graczy wg SPEAKER ORDER (mówca pierwszy, zegarowo) (RULES.md 24).

    Rotuje ``seating_order`` tak, by zaczynał się od ``speaker_id``. Gdy brak
    seating order (np. gra utworzona ręcznie), awaryjnie używa kolejności po id
    graczy — dalej zaczynając od mówcy, jeśli jest znany.
    """
    order = list(state.seating_order) or sorted(state.players)
    # Zostaw tylko istniejących graczy (seating_order może mieć nieaktualne id).
    order = [pid for pid in order if pid in state.players]
    if not order:
        return []
    speaker = state.speaker_id
    if speaker in order:
        idx = order.index(speaker)
        return order[idx:] + order[:idx]
    return order


def pick_count(state: GameState) -> int:
    """Liczba kart strategii na gracza wg liczby graczy (RULES.md 13).

    Reguła TI4: 2 karty/gracz przy 3–4 graczach, 1 karta/gracz przy 5–8. Liczba
    graczy liczona jako ``len(state.players)``. Czysta funkcja — tylko oblicza,
    nie zmienia stanu.

    ⚠️ ZAŁOŻENIE (gra 2-osobowa) — RULES.md 13: oficjalne TI4 nie definiuje trybu
    2-osobowego, więc przyjmujemy wariant spójny z progiem 3–4 graczy: **2 karty na
    gracza**. Dzięki temu silnik (solo vs 1 bot, hot-seat 1v1) nie wywraca się w
    fazie strategii. Wartość do potwierdzenia przez użytkownika — zmiana tutaj w
    jednym miejscu, jeśli preferowany jest inny wariant (np. 3 karty/gracz).

    Raises:
        ValueError: Gdy liczba graczy jest mniejsza niż 2 lub większa niż 8
            (liczba nieobsługiwana przez regułę); stan pozostaje bez zmian, bo
            funkcja go nie dotyka.
    """
    # R_elimination: gra zaczęta w 5+ graczy, po eliminacjach 4 lub mniej -> dalej 1 karta.
    n = len(state.players) + len(state.eliminated_players)
    if n < 2 or n > 8:
        raise ValueError(f"Invalid number of players: {n} (allowed 2-8).")
    return 2 if n <= 4 else 1


def next_strategy_picker(state: GameState) -> str | None:
    """Następny gracz w speaker order poniżej ``Pick_Count`` (lub None).

    Startuje od mówcy (``speaker_order`` zawsze liczy od mówcy) i zwraca pierwszego
    gracza, który ma mniej niż ``pick_count(state)`` kart. Gdy wszyscy osiągnęli
    ``Pick_Count`` — zwraca None (faza strategii gotowa do przejścia w akcję).

    Druga runda wyboru (3–4 graczy, a także 2 graczy — ⚠️ ZAŁOŻENIE) jest RUNDOWA,
    zgodnie ze źródłem (tirules „Strategy Phase", Step 1): *„After the last player has
    received their first strategy card, each player chooses a second strategy card,
    starting with the speaker and proceeding clockwise."* Czyli NAJPIERW wszyscy biorą
    PIERWSZĄ kartę (w speaker order), a DOPIERO potem wszyscy drugą — a nie jeden gracz
    obie z rzędu. Realizujemy to bez osobnego licznika rund: „bieżąca runda" = najmniejsza
    liczba kart wśród graczy (``floor``), a następny picker to pierwszy w speaker order,
    który ma DOKŁADNIE tyle kart (czyli jeszcze nie wybierał w tej rundzie) i wciąż jest
    poniżej ``Pick_Count``. Dzięki temu kolejność to p1, p2, …, p1, p2, … (RULES.md 13, 24).

    Robustność dla niepełnego setu (<2 lub >8 graczy): ``pick_count`` rzuca wtedy
    ``ValueError``; tutaj ŁAPIEMY go i zwracamy None, by nie psuć wywołań
    wewnętrznych z niepełnym setem (np. setup, gra budowana w God-Mode). Twardy błąd
    liczby graczy pozostaje tam, gdzie to świadoma akcja gracza
    (``pick_strategy_card``/``ensure_strategy_complete``). Przy 5–8 graczach
    (``pick_count == 1``) jest tylko jedna runda, więc wynik jest identyczny jak dawniej
    (pierwszy gracz bez karty).
    """
    try:
        needed = pick_count(state)
    except ValueError:
        return None
    order = speaker_order(state)
    if not order:
        return None
    # Bieżąca runda = najmniejsza liczba kart wśród graczy. Następny wybiera pierwszy
    # w speaker order, który ma jeszcze TYLE kart (nie wybierał w tej rundzie) i wciąż
    # < Pick_Count. Gdy wszyscy osiągnęli Pick_Count → None (faza gotowa do akcji).
    # Checks and Balances: liczą się WYBORY gracza, nie karty, które dostał od innych.
    # Political Stability: gracz z zachowanymi kartami nie wybiera wcale („You do not choose
    # strategy cards during the next strategy phase”) - także przy Checks and Balances.
    def count(pid: str) -> int:
        if pid in state.strategy_kept:
            return needed
        if gives_chosen_cards(state):
            return state.strategy_choices.get(pid, 0)
        return len(state.players[pid].strategy_cards)

    current_round = min(count(pid) for pid in order)
    if current_round >= needed:
        return None
    for pid in order:
        if count(pid) == current_round:
            return pid
    return None


def gives_chosen_cards(state: GameState) -> bool:
    """Checks and Balances („For"): wybraną kartę strategii dostaje inny gracz (RULES.md 51.6)."""
    return any(
        rules_hooks.permits(rules_hooks.POINT_STRATEGY_GIVE_CHOSEN, state, pid)
        for pid in state.players
    )


def card_recipients(state: GameState, player_id: str) -> list[str]:
    """Kto może dostać wybraną kartę: inni gracze z mniej niż ``pick_count`` kartami."""
    needed = pick_count(state)
    return [
        pid for pid in speaker_order(state)
        if pid != player_id and len(state.players[pid].strategy_cards) < needed
    ]


def ensure_strategy_complete(state: GameState) -> None:
    """Waliduje, że wybór kart strategii został w pełni ukończony.

    Każdy gracz w ``speaker_order`` musi osiągnąć ``pick_count(state)`` kart.
    W przeciwnym razie faza strategii nie może przejść w fazę akcji (RULES.md 13,
    29) — wołane przez ``turn_flow.next_phase`` przy przejściu STRATEGY→ACTION.

    Czysta kontrola: NIE zmienia stanu (nie klonuje, nie mutuje), jedynie czyta
    liczbę kart każdego gracza. ``pick_count`` propaguje własny ``ValueError`` przy
    nieobsługiwanej liczbie graczy (<2 lub >8) — tu świadomie nie łapiemy go, bo
    sprawdzenie kompletności dla takiego setu nie ma sensu.

    Spójność kolejności (znalezisko #1 przeglądu): ``speaker_order`` iteruje po
    ``seating_order``, a ``turn_flow.strict_initiative_order`` po ``state.players``.
    Gdy niepuste ``seating_order`` nie pokrywa się ze zbiorem graczy (realna ścieżka:
    God-Mode dodaje gracza bez aktualizacji ``seating_order``), kompletność liczona
    po ``speaker_order`` mogłaby „przejść", a ``strict_initiative_order`` rzuciłoby
    mylący błąd o braku karty. Dlatego TUTAJ — przed sprawdzeniem kompletności —
    twardo walidujemy ``set(seating_order) == set(players)`` i dajemy czytelny
    komunikat. Puste ``seating_order`` jest OK: ``speaker_order`` używa wtedy
    ``sorted(players)`` (spójne ze zbiorem graczy).

    Raises:
        ValueError: Gdy niepuste ``seating_order`` nie pokrywa się z listą graczy
            (znalezisko #1), lub gdy którykolwiek gracz ma mniej kart niż
            ``pick_count`` — komunikat „Wybór kart strategii nie został ukończony."
            (R9.2, R9.3).
    """
    if state.seating_order and set(state.seating_order) != set(state.players):
        raise ValueError(
            "Inconsistent state: seating_order does not match the "
            "players. Use God-Mode to fix it."
        )
    needed = pick_count(state)
    for pid in speaker_order(state):
        if len(state.players[pid].strategy_cards) < needed:
            raise ValueError("Strategy card selection has not been completed.")


def pick_strategy_card(
    state: GameState,
    registry: StaticDataRegistry,
    player_id: str,
    initiative: int,
    *,
    set_alias: str | None = None,
    recipient: str | None = None,
) -> GameState:
    """Gracz wybiera kartę strategii o danym numerze inicjatywy.

    ``recipient`` - Checks and Balances („For"): gracz, który dostaje wybraną kartę (inny,
    bez kompletu kart; gdy nikt taki nie istnieje - karta zostaje u wybierającego).

    Efekty (RULES.md 13):
    - Karta musi należeć do aktywnego zestawu i nie być wcześniej wybrana.
    - Wybór musi odbywać się w kolejności (to tura danego gracza) i poniżej
      limitu ``Pick_Count`` (2 karty/gracz przy 3–4 graczach, 1 przy 5–8).
    - Gracz otrzymuje wszystkie trade goods leżące na karcie; licznik karty → 0.
    - Numer karty trafia do ``player.strategy_cards`` (lista utrzymywana rosnąco,
      ustala inicjatywę tur).

    Kolejność walidacji (wszystkie PRZED ``clone`` — stan wejściowy niezmieniony
    przy błędzie, R5): gracz istnieje → karta w zestawie → karta niewybrana →
    kolejność wyboru → limit ``Pick_Count``. Walidacje „co" (gracz/karta) idą
    przed „kiedy" (kolejność/limit), bo błąd „nie twoja kolej" ma sens dopiero dla
    istniejącego gracza i realnej karty.

    Raises:
        ValueError: Gdy gracz nie istnieje (R5.6), karta spoza zestawu (R5.4),
            karta już wybrana (R5.5), wybór poza kolejnością (R4.5), osiągnięto
            limit ``Pick_Count`` (R3.5) lub kartę zakazuje Public Disgrace / PAX
            Representative Government, a inny legalny wybór istnieje (``legal_picks``;
            R53 53.7, R51 51.10).
    """
    # Protective pause at the start of the strategy phase (RULES.md 54.10; T-0324): the first
    # pick must not close the window before Summit / Manipulate Investments can be played.
    timing.require_no_reaction_pause(state)
    if player_id not in state.players:
        raise ValueError(UNKNOWN_PLAYER_MESSAGE)
    if state.setup is not None:
        raise ValueError("Finish the game setup (secret objectives, tokens, objectives) first.")
    if initiative not in available_initiatives(registry, set_alias):
        raise ValueError(f"Initiative card {initiative} is not in the set.")
    if initiative in picked_initiatives(state):
        raise ValueError(f"Initiative card {initiative} is already taken.")
    # Kolejność (R4.5): wybierać może tylko bieżący picker w speaker order.
    picker = next_strategy_picker(state)
    if player_id != picker:
        raise ValueError(f"Out-of-turn pick: it is now the pick of {picker}.")
    # Limit Pick_Count (R3.5): gracz nie może przekroczyć dozwolonej liczby kart.
    allowed = pick_count(state)
    giving = gives_chosen_cards(state)
    if not giving and len(state.players[player_id].strategy_cards) >= allowed:
        raise ValueError(f"Allowed number of cards exceeded ({allowed}).")
    holder = player_id
    if giving:
        # PAX Checks and Balances (T-0125): a token holder may discard the token to keep the
        # chosen card - the marker was set by the spend route before the pick.
        keeping = law_tokens.keeps_chosen_card(state, player_id)
        eligible = card_recipients(state, player_id)
        if eligible and not keeping:
            if recipient not in eligible:
                raise ValueError(
                    "Checks and Balances: give the chosen strategy card to another player "
                    f"without a full hand of strategy cards ({', '.join(eligible)})."
                )
            holder = recipient
        elif len(state.players[player_id].strategy_cards) >= allowed:
            raise ValueError(f"Allowed number of cards exceeded ({allowed}).")
    elif recipient not in (None, player_id):
        raise ValueError("Strategy cards cannot be given to another player now.")

    # Public Disgrace (RULES.md 53.7) / PAX Representative Government (R51 51.10): the ONE rule
    # lives in ``legal_picks`` - card-text exceptions "only unchosen" and "if able" included. The
    # bot builds its candidates from the same predicate (R65.4 - fuzz PAX seed 4 stalled there).
    if not can_pick(state, registry, player_id, initiative, set_alias=set_alias):
        if initiative in _barred_initiatives(state, player_id, DISGRACE_KEY):
            raise ValueError(
                f"Public Disgrace: you must choose a different strategy card than {initiative}."
            )
        raise ValueError(
            f"Representative Government: you cannot choose strategy card {initiative} "
            "unless it is the only unchosen strategy card."
        )

    new_state = state.clone()
    fired = triggers.fire(
        new_state, GameEvent.STRATEGY_CARD_CHOSEN, Moment.WHEN, subject=player_id,
        ctx={"player": player_id, "initiative": initiative},
    )
    if fired.replaced:  # „instead of”: wybór nie następuje, gracz wybiera ponownie
        return new_state
    if giving:
        law_tokens.take_keep_chosen_card(new_state, player_id)  # the token was spent for this pick
    # The previous choice is final now that another player chooses: its trade goods are gained.
    collect_pick_trade_goods(new_state)
    player = new_state.players[holder]
    new_state.strategy_choices[player_id] = new_state.strategy_choices.get(player_id, 0) + 1
    # Lista kart utrzymywana rosnąco (R5.1) — ustala poprawną inicjatywę tur.
    player.strategy_cards = sorted([*player.strategy_cards, initiative])
    # PAX 84.1d: an exhausted card may be picked; it keeps its initiative value and stays
    # exhausted for its holder (no strategic action with it this round - T-0189).
    exhaust.take_pool_strategy_card(new_state, holder, initiative)
    # The trade goods stay on the card until the choice is final (``collect_pick_trade_goods``).
    new_state.last_strategy_pick = {
        "round": new_state.round_number, "picker": player_id, "holder": holder,
        "initiative": initiative,
    }
    active_effects.remove_by_key(new_state, DISGRACE_KEY, owner=player_id)  # zakaz spełniony
    # Przekaż turę wyboru następnemu graczowi w speaker order. Gdy wszyscy już
    # wybrali (picker = None), faza jest gotowa do przejścia w akcję, ale aktywny
    # NIE staje się None — wskazuje MÓWCĘ, który ogłosi tranzycję przez /phase/next
    # (RULES.md 24, 31.4; zasada "zawsze czyjaś tura").
    picker_next = next_strategy_picker(new_state)
    if picker_next is None:
        # Krok 2 fazy strategii (R13; R_strategy_phase Step 2, T-0323): the pick that
        # completes the phase has landed, so the speaker places 1 TG from the supply on
        # each unchosen card NOW - the action-phase row already shows the real pools,
        # and nothing is added again at the round change. The placement is marked on
        # the pick (round + cards) so the legacy ``accumulate_unpicked_tg`` round-end
        # path cannot place a second time, and ``undo_last_pick`` can take it back.
        placed = _place_unpicked_tg(new_state, registry, set_alias)
        new_state.last_strategy_pick = {
            **new_state.last_strategy_pick,
            "step2_tg_round": new_state.round_number,
            "step2_tg_cards": placed,
        }
    new_state.active_player_id = picker_next or new_state.speaker_id
    triggers.fire(
        new_state, GameEvent.STRATEGY_CARD_CHOSEN, Moment.AFTER, subject=player_id,
        ctx={"player": player_id, "initiative": initiative},
    )
    return new_state


def collect_pick_trade_goods(state: GameState) -> None:
    """The latest regular choice became final (the next player chooses, or the strategy phase
    ends): its picker gains the trade goods on the card (MUTATES).

    C_action_cards (Public Disgrace): "Trade goods on a strategy card are gained by the player who
    ends up with that strategy card", so they are collected only once the choice can no longer be
    replaced - a choice undone by Public Disgrace never gains them. The PICKER gains them under
    Checks and Balances (C_agendas); none are gained from the supply (F_nomad artuno 2).
    """
    pick = state.last_strategy_pick
    if pick is None or pick.get("collected"):
        return
    initiative, picker = int(pick["initiative"]), str(pick["picker"])
    holder = state.players.get(str(pick["holder"]))
    state.last_strategy_pick = {**pick, "collected": True}
    if holder is None or initiative not in holder.strategy_cards or picker not in state.players:
        return
    amount = state.strategy_card_tg.get(initiative, 0)
    state.strategy_card_tg[initiative] = 0
    if amount:
        economy.gain_trade_goods(
            state, picker, amount, cause="strategy_card", from_supply=False
        )


def undo_last_pick(state: GameState) -> None:
    """Takes back the latest regular pick (Public Disgrace; MUTATES): the card is free again and
    the same player picks again. The trade goods were never collected (still on the card -
    ``collect_pick_trade_goods``), so whoever ends up with the card gains them.
    """
    pick = state.last_strategy_pick
    if pick is None:
        raise ValueError("There is no strategy card choice to undo.")
    picker, holder = str(pick["picker"]), str(pick["holder"])
    initiative = int(pick["initiative"])
    cards = state.players[holder].strategy_cards
    if initiative not in cards:
        raise ValueError("That strategy card choice can no longer be undone.")
    if pick.get("collected"):
        raise ValueError("That strategy card choice is already final.")
    # Undoing the pick that completed the phase also undoes its Step 2 placement
    # (T-0323): the re-pick re-places the trade goods on the then-unchosen cards.
    for placed_initiative in pick.get("step2_tg_cards", []):
        placed_initiative = int(placed_initiative)
        state.strategy_card_tg[placed_initiative] = max(
            0, state.strategy_card_tg.get(placed_initiative, 0) - 1
        )
    state.players[holder].strategy_cards = [i for i in cards if i != initiative]
    exhaust.return_strategy_card_to_pool(state, holder, initiative)
    state.strategy_choices[picker] = max(0, state.strategy_choices.get(picker, 0) - 1)
    state.last_strategy_pick = None
    state.active_player_id = picker


def play_strategy_card(
    state: GameState, player_id: str, initiative: int
) -> GameState:
    """Oznacza kartę strategii gracza jako ZAGRANĄ (exhausted/odwróconą).

    Nie rozstrzyga efektów primary (to etap E4) — jedynie zmienia stan karty, by
    panel pokazał ją jako zużytą. Idempotentne (ponowne zagranie nie duplikuje).

    Raises:
        ValueError: Gdy gracz nie posiada tej karty.
    """
    if player_id not in state.players:
        raise ValueError(UNKNOWN_PLAYER_MESSAGE)
    player = state.players[player_id]
    if initiative not in player.strategy_cards:
        raise ValueError(f"Player does not hold the initiative card {initiative}.")

    new_state = state.clone()
    exhaust.exhaust_strategy_card(new_state, player_id, initiative)
    return new_state


def accumulate_unpicked_tg(
    state: GameState, registry: StaticDataRegistry, *, set_alias: str | None = None
) -> GameState:
    """Dokłada +1 trade good na każdej NIEWYBRANEJ karcie zestawu (koniec fazy).

    Port reguły ``StrategyCardManager.incrementTradeGoods``: dla każdego numeru karty
    spoza zbioru wybranych licznik TG rośnie o 1. Od T-0323 normalnie robi to Krok 2
    w ``pick_strategy_card`` (ostatni wybór); ta funkcja zostaje jako zabezpieczenie
    dla stanów społych bez ``pick_strategy_card`` (ręczne/God-Mode, krok 8 statusu) —
    gdy Krok 2 już położył TG w tej rundzie (znacznik na ``last_strategy_pick``),
    jest no-opem, by runda nie dostała drugiej porcji.

    PAX 84.2b (T-0189): an unchosen card that is exhausted gets no trade good (its marker is set
    only in a PAX game - an official card is never in that state).

    Guard (R7.5): akumulacja ma sens dopiero po zakończeniu fazy strategii.
    Sprawdzenie na WEJŚCIU, przed ``clone`` — liczniki TG pozostają bez zmian przy
    błędzie.

    Wariant guardu (znalezisko #2/#3 przeglądu): wołamy ``ensure_strategy_complete``
    zamiast wnioskować z ``next_strategy_picker(state) is not None``. Poprzedni guard
    był dziurawy dla liczby graczy spoza 2–8: ``next_strategy_picker`` ŁAPIE
    ``ValueError`` z ``pick_count`` i zwraca ``None``, więc dla 1 gracza guard
    „czy jest picker" fałszywie uznawał fazę za zakończoną i ``/round/next``
    przepuszczało akumulację zamiast ją odrzucić. ``ensure_strategy_complete`` woła
    ``pick_count`` BEZPOŚREDNIO, więc:
    - dla <2/>8 graczy propaguje „Nieprawidłowa liczba graczy…" (akumulacja
      ODRZUCONA — nieobsługiwany set nie może być „zakończoną fazą");
    - dla niekompletnego wyboru rzuca „Wybór kart strategii nie został ukończony." —
      owijamy to w dotychczasowy komunikat akumulacji, by zachować kontrakt.

    Raises:
        ValueError: Gdy faza strategii nie została zakończona (niekompletny wybór) —
            komunikat „Nie można akumulować: faza strategii niezakończona." (R7.5);
            albo gdy liczba graczy jest spoza 2–8 (propagacja z ``pick_count``).
    """
    try:
        ensure_strategy_complete(state)
    except ValueError as exc:
        # Niekompletny wybór → zachowujemy komunikat akumulacji (kontrakt R7.5).
        # Pozostałe błędy (zła liczba graczy, rozjazd seating_order) propagujemy
        # z oryginalnym, sensownym komunikatem.
        if "has not been completed" in str(exc):
            raise ValueError(
                "Cannot accumulate: strategy phase not completed."
            ) from exc
        raise
    new_state = state.clone()
    pick = new_state.last_strategy_pick
    if pick is not None and pick.get("step2_tg_round") == new_state.round_number:
        # Step 2 already placed the trade goods when the last pick landed (T-0323);
        # the round-end callers (status step 8 / ``/round/next``) must not add a second.
        return new_state
    _place_unpicked_tg(new_state, registry, set_alias)
    return new_state


def _place_unpicked_tg(
    state: GameState, registry: StaticDataRegistry, set_alias: str | None = None
) -> list[int]:
    """Places +1 TG from the supply on each unchosen card of the set (MUTATES).

    The one placement behind Step 2 (``pick_strategy_card`` when the last pick lands,
    R13) and the ``accumulate_unpicked_tg`` fallback for states whose picks were not
    made through ``pick_strategy_card``. Returns the initiatives that received a token.
    A card kept through Political Stability is held, hence chosen - never unchosen.

    PAX 84.2b: an unchosen card that is exhausted gets no trade good.
    """
    picked = picked_initiatives(state)
    placed: list[int] = []
    for initiative in available_initiatives(registry, set_alias):
        if initiative in picked:
            continue
        if exhaust.pool_strategy_card_exhausted(state, initiative):
            continue  # PAX 84.2b: no trade good on an exhausted unchosen card
        state.strategy_card_tg[initiative] = state.strategy_card_tg.get(initiative, 0) + 1
        placed.append(initiative)
    return placed


def add_trade_goods_to_card(state: GameState, initiative: int, amount: int) -> None:
    """Kładzie ``amount`` trade goods z zasobów ogólnych na karcie strategii (mutuje ``state``).

    Punkt centralny dla efektów „place trade goods on a strategy card” (Manipulate Investments):
    TG nie pochodzą z puli gracza. Wybierający kartę dostanie je jak każde TG z karty
    (``pick_strategy_card``).

    Raises:
        ValueError: Ujemna ilość.
    """
    if amount < 0:
        raise ValueError("The number of trade goods cannot be negative.")
    state.strategy_card_tg[initiative] = state.strategy_card_tg.get(initiative, 0) + amount


def set_speaker(state: GameState, player_id: str | None) -> None:
    """Przekazuje żeton mówcy — JEDYNE miejsce zmiany ``GameState.speaker_id`` (RULES.md 43.1a).

    Hook „gdy zmienia się mówca" (np. zdolności reagujące na przejęcie żetonu) dopisujemy tu.
    Mutuje ``state`` (KLON roboczy wołającego); nie zmienia kolejności miejsc ani aktywnego
    gracza — to robi wołający.
    """
    if player_id is not None and player_id not in state.players:
        raise ValueError(UNKNOWN_PLAYER_MESSAGE)
    if player_id is not None and rules_hooks.forbidden(
        rules_hooks.POINT_CANNOT_TAKE_SPEAKER, state, player_id
    ):
        # PAX Political Censure / Term Limits (T-0125): the player cannot take the token, so a
        # gift of it simply does not happen (the card text says "may not", not "discard").
        return
    state.speaker_id = player_id
    if player_id is not None:
        triggers.fire(
            state,
            GameEvent.SPEAKER_CHANGED,
            Moment.AFTER,
            subject=player_id,
            ctx={"player": player_id},
        )


def draw_speaker(seating_order: list[str], rng: random.Random) -> str | None:
    """Draws the starting speaker from the seats (R_speaker/rules-reference/5).

    Setup gives the token to a RANDOM player; the draw uses the game's setup RNG, so a seeded
    ``/game/new`` reproduces the same speaker. ``None`` for an empty table.
    """
    return rng.choice(seating_order) if seating_order else None


def reset_strategy_cards(state: GameState) -> GameState:
    """Zwraca wszystkie karty strategii do puli (czyści wybory graczy).

    Używane na starcie nowej fazy strategii: karty wracają do puli, ``strategy_cards``
    i ``exhausted_strategy_cards`` graczy są czyszczone. Trade goods na kartach
    (``strategy_card_tg``) NIE są czyszczone — akumulują się między rundami.

    PAX 81.6a (T-0189): an exhausted card in the common play area is NOT readied here. Readying
    is status step 6 only (``status_phase.finalize_status``); a round that skips the status phase
    leaves the marker on the card, exactly as the Absol FAQ has it.
    """
    new_state = state.clone()
    new_state.strategy_choices = {}
    new_state.strategy_kept = []
    for player_id, player in new_state.players.items():
        # Political Stability (RULES.md 53.7): karty zostają u gracza (jest "gotowy"), a w
        # następnej fazie strategii nie wybiera - ``next_strategy_picker`` go pomija.
        if retains_strategy_cards(new_state, player_id):
            if player.strategy_cards:
                new_state.strategy_kept.append(player_id)
        else:
            player.strategy_cards = []
        exhaust.ready_all_strategy_cards(new_state, player_id)
    # Nowa faza strategii zaczyna wybierać mówca (speaker) — RULES.md 24.
    # Fallback na mówcę przy niepełnym secie (picker = None), by nie zostawić
    # None w toczącej się partii (RULES.md 31.4).
    new_state.active_player_id = (
        next_strategy_picker(new_state) or new_state.speaker_id
    )
    return new_state


def close_round_cards(state: GameState, registry: StaticDataRegistry) -> GameState:
    """Koniec rundy: zabezpieczenie TG z Kroku 2, potem zwrot kart do puli (T-0351).

    Trade goods na niewybranych kartach położył Krok 2 fazy strategii, gdy ostatni
    wybór wpadł (T-0323, R13) — znacznik na ``last_strategy_pick`` sprawia, że wołane
    tu ``accumulate_unpicked_tg`` jest no-opem i niewybrane karty nie dostają drugiej
    porcji. Save załadowany w środku rundy (przed T-0323) nie ma tego znacznika, więc
    ta sama chroniona ścieżka dokłada +1 TG jak krok 8 fazy statusu — także przez
    ``/round/next`` (``phase_flow.announce_next_round``).

    Gdy nikt już nie trzyma kart poza zachowanymi Political Stability (zwrócono je
    w kroku 8 fazy statusu — RULES.md 41, gdzie TG już położono), nic nie robi.
    Karty zachowane Political Stability zostają u gracza jak dawniej
    (``reset_strategy_cards`` je pomija).
    """
    if not any(
        player.strategy_cards and not retains_strategy_cards(state, player_id)
        for player_id, player in state.players.items()
    ):
        return state.clone()
    return reset_strategy_cards(accumulate_unpicked_tg(state, registry))


def ensure_card_fields_complete(cards: list[StrategyCardDef]) -> None:
    """Sprawdza komplet pól per-karta wymaganych do opisu puli (R6.4).

    Reguła spójności danych rejestru — klasa reguły inicjalizacji fazy strategii,
    dlatego żyje w ``core/`` obok ``validate_strategy_card_set`` (a nie w routerze):
    tej samej kontroli potrzebuje zarówno ``api/``, jak i przyszłe ``ai/`` przy
    budowaniu puli kart. Przeniesione z ``api/routers/strategy.py`` (znalezisko #4
    przeglądu semantycznego).

    Dla każdej karty wymagamy: nazwy, tekstu primary, tekstu secondary oraz koloru
    (``initiative`` jest zwalidowana osobno w ``validate_strategy_card_set``). Gdy
    któregokolwiek pola brakuje w danych rejestru → ``ValueError("Karta {id}: brak
    pola {pole}.")``. Zero wartości kodowanych w module — wyłącznie odczyt z danych
    karty.

    Raises:
        ValueError: Gdy karta nie ma kompletu pól (nazwa/primary/secondary/kolor).
    """
    for card in cards:
        if not card.name:
            raise ValueError(f"Card {card.id}: missing name field.")
        if not card.primary_texts:
            raise ValueError(f"Card {card.id}: missing primary text field.")
        if not card.secondary_texts:
            raise ValueError(f"Card {card.id}: missing secondary text field.")
        if not card.colour_hex_code:
            raise ValueError(f"Card {card.id}: missing color field.")


def validate_strategy_card_set(
    registry: StaticDataRegistry, *, set_alias: str | None = None
) -> list[StrategyCardDef]:
    """Zwraca 8 kart zestawu lub ``ValueError``, gdy łamany komplet/unikalność/pola.

    Guard spójności danych rejestru — reguła inicjalizacji fazy strategii
    (Requirement 6.1, 6.2, 6.4), dlatego żyje w ``core/``, a nie w routerze: woła go
    zarówno ``api/``, jak i przyszłe ``ai/``. Dane kart pochodzą WYŁĄCZNIE z
    ``StaticDataRegistry.strategy_card_set`` — zero hardkodowania.

    Sprawdza niezmienniki zestawu podstawowego TI4:
    - dokładnie 8 kart,
    - każdy ``Initiative`` mieści się w zakresie 1..8,
    - brak duplikatów ``Initiative``,
    - komplet pól per karta (nazwa/primary/secondary/kolor) — przez
      ``ensure_card_fields_complete`` (R6.4, przeniesione z routera — znalezisko #4).

    Returns:
        Lista ``StrategyCardDef`` (ta sama, co z rejestru — posortowana po
        ``initiative``), gdy zestaw jest spójny.

    Raises:
        ValueError: Gdy komplet (dokładnie 8), unikalność ``Initiative`` 1–8 lub
            komplet pól karty jest złamany; komunikat
            „Niespójny zestaw kart: {szczegół}." albo „Karta {id}: brak pola {pole}.".
    """
    cards = registry.strategy_card_set(set_alias)

    if len(cards) != 8:
        raise ValueError(
            f"Inconsistent card set: expected 8 cards, got {len(cards)}."
        )

    initiatives = [card.initiative for card in cards]

    out_of_range = sorted({i for i in initiatives if i < 1 or i > 8})
    if out_of_range:
        raise ValueError(
            "Inconsistent card set: initiative outside range 1-8: "
            f"{out_of_range}."
        )

    duplicates = sorted({i for i in initiatives if initiatives.count(i) > 1})
    if duplicates:
        raise ValueError(
            f"Inconsistent card set: duplicate initiatives: {duplicates}."
        )

    # Komplet pól każdej karty (R6.4) — ostatnia kontrola po sprawdzeniu kompletu
    # i unikalności inicjatyw.
    ensure_card_fields_complete(cards)

    return cards

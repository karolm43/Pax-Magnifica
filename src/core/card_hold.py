"""Hold-play: zagrana karta akcji czeka stały czas na ewentualne Sabotage (RULES.md 53.6, 54.11).

Gdy ktoś zagrywa kartę akcji (ACTION albo reakcję), a inny gracz MÓGŁBY odpowiedzieć Sabotage, efekt
karty nie wykonuje się od razu: karta wychodzi z ręki na stół (``GameState.held_play``), reszta gry
stoi, a uprawnieni mogą zagrać Sabotage (przeciągnięciem) albo spasować. Efekt wykonuje się po
upływie stałego czasu okna (ustawienie hosta, ``reaction_window``), albo karta jest anulowana. Pasy
nie skracają okna; silnik sam pasuje za graczy bez zagrywalnego Sabotage (54.11).

**Filtr jawny (43.4 pkt 5).** O tym, czy okno w ogóle się otworzy, decydują WYŁĄCZNIE informacje
jawne: czy w grze jest talia kart akcji, czy nie wszystkie Sabotage leżą na stosie odrzuconych i
czy ktoś inny ma w ręce choć jedną kartę akcji (liczba kart w ręce jest jawna). Treść ręki NIGDY nie
steruje zachowaniem - gracz bez Sabotage dostaje okno tak samo jak z Sabotage (i pasuje).

Moduł jest CZYSTY: czas (``now``, s epoch) podaje wołający (router z zegara serwera); funkcje
operują na klonie stanu, błąd = ``ValueError`` i zero zmian.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from src.core import (
    action_budget,
    bot_seat,
    card_draw,
    reaction_prefs,
    reaction_window,
    rules_hooks,
)
from src.core.game_state import GameState, HeldCounter, HeldPlay
from src.core.messages import UNKNOWN_PLAYER_MESSAGE
from src.core.registry import StaticDataRegistry

SABOTAGE_IDS: tuple[str, ...] = ("sabo1", "sabo2", "sabo3", "sabo4")
# Najdłuższe zatrzymanie zegara na czas zagrywania Sabotage (porzucone zagranie nie blokuje gry).
FREEZE_MAX_SECONDS = 60.0


def is_sabotage(card_id: str) -> bool:
    """Czy to karta Sabotage (nie wywołuje okna hold i nie może być anulowana)."""
    return card_id in SABOTAGE_IDS


def require_no_hold(state: GameState) -> None:
    """Brama: gdy karta czeka w ``held_play``, żadna inna akcja gracza nie jest legalna.

    Raises:
        ValueError: Trwa okno hold-play.
    """
    if state.held_play is not None:
        raise ValueError(
            "A played card is waiting for a possible Sabotage - wait until the window closes."
        )


def sabotage_possible(state: GameState) -> bool:
    """Filtr jawny: czy Sabotage może jeszcze paść (jest talia i nie wszystkie odrzucone)."""
    decks = state.decks
    if not decks.action_card_deck and not decks.action_card_discard:
        return False  # brak talii kart akcji (np. stan złożony ręcznie) - nic do czekania
    discarded = sum(1 for card in decks.action_card_discard if is_sabotage(card))
    return discarded < len(SABOTAGE_IDS)


def _seating(state: GameState) -> list[str]:
    order = [pid for pid in state.seating_order if pid in state.players]
    return order + [pid for pid in sorted(state.players) if pid not in order]


def cancellers(state: GameState, player_id: str, card_id: str) -> list[str]:
    """Inni gracze, którzy mogą anulować kartę BEZ karty w ręce (jawne; Instinct Training).

    Hook PERMIT ``action_cards.canceller`` (RULES.md 62.9) - także przeciw Sabotage (F_xxcha).
    """
    ctx = {"player": player_id, "card": card_id}
    return [
        pid for pid in _seating(state)
        if pid != player_id
        and rules_hooks.permits(rules_hooks.POINT_ACTION_CARD_CANCELLER, state, pid, ctx)
    ]


def cannot_be_canceled(state: GameState, player_id: str, card_id: str) -> bool:
    """Whether a "cannot be canceled" ability protects the played card (Black Market Dealings).

    The central "cannot" arbiter decides (``rules_hooks.cannot_verdict``, R_abilities 6, 6.1):
    an enabling verdict is absolute - no Sabotage, Watcher or Instinct Training may cancel it.
    """
    ctx = {"player": player_id, "card": card_id}
    return rules_hooks.cannot_verdict(rules_hooks.POINT_ACTION_CARD_RESOLVES, state, ctx) is True


def sabotage_immune(state: GameState, player_id: str, card_id: str) -> bool:
    """Whether "Sabotage" cannot cancel ``player_id``'s action card (Nip and Tuck - PERMIT
    ``action_cards.sabotage_immune``, RULES.md 62.27); other cancels still work (F_bastion
    nip-and-tuck/1)."""
    return player_id in state.players and rules_hooks.permits(
        rules_hooks.POINT_ACTION_CARD_SABOTAGE_IMMUNE, state, player_id,
        {"player": player_id, "card": card_id},
    )


def eligible_players(state: GameState, player_id: str, card_id: str) -> list[str]:
    """Inni gracze z >=1 kartą akcji w ręce (kolejność przy stole), gdy okno hold ma sens, oraz
    gracze anulujący bez karty (:func:`cancellers`).

    Pusta lista = karta wykonuje się natychmiast (brak talii, wszystkie Sabotage odrzucone, nikt
    inny nie ma kart akcji i nikt nie anuluje bez karty). Sabotage czeka tylko na anulujących.
    """
    if cannot_be_canceled(state, player_id, card_id):
        return []  # nothing can cancel it - the card resolves at once (R_abilities 6)
    free = cancellers(state, player_id, card_id)
    if is_sabotage(card_id) or not sabotage_possible(state):
        return free
    if sabotage_immune(state, player_id, card_id):
        return free  # only cancels that are not "Sabotage" (Instinct Training, Watcher)
    # T-0353/3: eligibility reads the PUBLIC hand count only. A reserved (queued) card makes
    # its owner unplayable through ``action_cards.playability``, but filtering them out here
    # would let the table infer the reservation from whether the window opens.
    return [
        pid
        for pid in _seating(state)
        if pid != player_id
        and (state.players[pid].private.action_cards or pid in free)
    ]


def begin(
    state: GameState,
    registry: StaticDataRegistry,
    player_id: str,
    card_id: str,
    params: Mapping[str, Any],
    eligible: list[str],
    *,
    now: float,
    is_action: bool,
    window: Mapping[str, Any] | None = None,
    queued_pause_key: str | None = None,
) -> GameState:
    """Kładzie kartę na stole: wyjmuje ją z ręki i otwiera ``held_play`` (nowy stan).

    Legalność zagrania i walidację parametrów robi wołający (``action_cards``); tu tylko mechanika.
    Okno trwa stały czas (``reaction_window``); silnik od razu pasuje za uprawnionych bez
    zagrywalnego Sabotage, za botów i za graczy z „Skip all reactions” (54.11, lista prywatna).

    Raises:
        ValueError: Okno już trwa albo karty nie ma w ręce.
    """
    require_no_hold(state)
    if not eligible:
        raise ValueError("Nobody can respond - the card should resolve immediately.")
    new_state = state.clone()
    card_draw.take_from_hand_to_table(new_state, player_id, card_id)
    # An action card on the table is a notable move: "unless something changes" pre-passes of
    # the other players lapse BEFORE the Sabotage window decides their auto-pass (RULES.md 54.13).
    reaction_prefs.note_change(new_state, player_id, "played an action card")
    new_state.held_play = HeldPlay(
        player_id=player_id,
        card_id=card_id,
        params=dict(params),
        opened_at=float(now),
        eligible=list(eligible),
        is_action=is_action,
        window=dict(window) if window is not None else None,
        seconds=float(reaction_window.window_seconds(new_state)),
        involved=_involved(new_state, player_id, params, eligible),
        queued_pause_key=queued_pause_key,
    )
    _auto_pass(new_state, registry)
    # „Quick windows” (54.12): wszyscy spasowali już przy otwarciu - karta rozstrzyga się od razu.
    return reaction_window.settle_quick(new_state, registry)


def _involved(
    state: GameState, player_id: str, params: Mapping[str, Any], eligible: list[str]
) -> list[str]:
    """Komu zagrana karta „dotyczy” (cel w parametrach, system z jego jednostkami; 54.12)."""
    return reaction_prefs.involved_players(
        state, eligible, subject=player_id, ctx=params, category=reaction_prefs.SABOTAGE
    )


def _auto_pass(state: GameState, registry: StaticDataRegistry) -> None:
    """Auto-pas silnika w oknie Sabotage (54.11-54.12; MUTUJE ``state.held_play``)."""
    held = state.held_play
    assert held is not None
    held.passed = reaction_window.auto_passers(
        state, registry, held.eligible, category=reaction_prefs.SABOTAGE, involved=held.involved
    )
    # Bluff auto-pass (54.13): auto-passes land at random private moments, not at 0.0 s.
    reaction_window.schedule_auto_passes(state, held, held.passed, hold_key(held))
    reaction_prefs.window_opened(state, held.eligible)


def hold_key(held: HeldPlay) -> str:
    """Klucz okna Sabotage (bluff auto-pass i „Quick windows”)."""
    return f"{held.player_id}|{held.card_id}|{held.opened_at}"


def begin_counter(
    state: GameState,
    registry: StaticDataRegistry,
    player_id: str,
    card_id: str,
    params: Mapping[str, Any],
    eligible: list[str],
    *,
    now: float,
    window: Mapping[str, Any] | None = None,
) -> GameState:
    """Sabotage na czekającą kartę czeka samo na anulujących bez karty (nowy stan; F_xxcha).

    Karta Sabotage wychodzi z ręki na stół (``HeldPlay.counter``), okno startuje od nowa dla
    ``eligible`` (anulujący). Po upływie czasu Sabotage anuluje czekającą kartę (:func:`resolve`).

    Raises:
        ValueError: Brak czekającej karty, Sabotage już czeka albo nikt nie może anulować.
    """
    held = _held(state)
    if held.counter is not None:
        raise ValueError("A Sabotage is already waiting for a response.")
    if not eligible:
        raise ValueError("Nobody can respond - the card should resolve immediately.")
    new_state = state.clone()
    card_draw.take_from_hand_to_table(new_state, player_id, card_id)
    current = new_state.held_play
    assert current is not None
    current.counter = HeldCounter(
        player_id=player_id, card_id=card_id, params=dict(params),
        window=dict(window) if window is not None else None,
        held_eligible=list(current.eligible), held_passed=list(current.passed),
    )
    current.opened_at = float(now)
    current.frozen_at = None
    current.frozen_by = None
    current.seconds = float(reaction_window.window_seconds(new_state))
    current.eligible = list(eligible)
    current.passed = []
    # T-0338: the counter window is a NEW window (new ``hold_key`` via the reset
    # ``opened_at``) - drop the original window's bluff schedule and early-close
    # moment so ``settle_quick`` for the counter never reads a stale moment from
    # the pre-counter key. The restored window re-schedules on cancel (below).
    current.auto_pass_at = {}
    current.closes_after = None
    current.extended_by = []
    current.involved = _involved(new_state, player_id, params, list(eligible))
    _auto_pass(new_state, registry)
    return reaction_window.settle_quick(new_state, registry)


def target_of(held: HeldPlay) -> tuple[str, str]:
    """``(gracz, karta)``, które teraz można anulować: czekające Sabotage albo sama karta."""
    if held.counter is not None:
        return held.counter.player_id, held.counter.card_id
    return held.player_id, held.card_id


def cancel_by_component(state: GameState) -> None:
    """Anulowanie komponentem (Instinct Training) - MUTUJE ``state`` (F_xxcha, RULES.md 62.9).

    Czeka Sabotage: idzie na odrzucone bez efektu, wraca okno anulowanej karty (kolejna Sabotage
    nadal możliwa). Inaczej czekająca karta idzie na odrzucone bez kosztów, a karta ACTION oddaje
    akcję tury (gracz musi wykonać inną akcję albo spasować - tak samo jak przy Sabotage).

    Raises:
        ValueError: Brak okna.
    """
    held = _held(state)
    counter = held.counter
    if counter is not None:
        held.counter = None
        held.eligible = list(counter.held_eligible)
        held.passed = list(counter.held_passed)
        # T-0338: the restored passes keep their bluff moment under the NEW hold key
        # (``hold_key`` reads the counter window's ``opened_at``) - clear the counter
        # window's schedule and early-close moment first, so no stale moment from
        # the counter (or pre-counter) key survives the cancel. Scheduling lands the
        # eventual close at a deterministic bluff moment (seed/key/player only),
        # never at 0.0 s.
        # Attempt 2 (provenance): schedule only the restored ENGINE auto-passes -
        # re-derived as in the settings router (autonomous bot seats answering
        # through the engine, plus the engine's auto-passers for the restored
        # window, re-derived with the bound registry and this hold's own involved
        # list). A pass a person clicked in the original window gets no moment,
        # so an all-manual restored window keeps its instant-close semantics
        # (RULES.md 54.13). Without a bound registry only the bot-seat provenance
        # is available - the safe side (no moment is invented for a manual pass).
        held.auto_pass_at = {}
        held.closes_after = None
        engine = {pid for pid in held.passed if bot_seat.autonomous(state.players.get(pid))}
        registry = rules_hooks.bound_registry()
        if registry is not None:
            restored_involved = _involved(state, held.player_id, held.params, held.eligible)
            # As in the settings router: re-derive with ``passed`` temporarily
            # cleared - playability otherwise reports every recorded passer as
            # "nothing playable" (already answered), misclassifying manual
            # passes as engine auto-passes.
            saved_passed = held.passed
            held.passed = []
            try:
                engine.update(
                    reaction_window.auto_passers(
                        state,
                        registry,
                        held.eligible,
                        category=reaction_prefs.SABOTAGE,
                        involved=restored_involved,
                    )
                )
            finally:
                held.passed = saved_passed
        reaction_window.schedule_auto_passes(
            state, held, [pid for pid in held.passed if pid in engine], hold_key(held)
        )
        card_draw.return_table_card_to_hand(state, counter.player_id, counter.card_id)
        card_draw.discard_specific_action_cards(state, counter.player_id, [counter.card_id])
        return
    is_action, player_id = held.is_action, held.player_id
    cancel_in_place(state)
    if is_action:
        action_budget.unregister_action(state, player_id)


def _held(state: GameState) -> HeldPlay:
    if state.held_play is None:
        raise ValueError("There is no card waiting for a response.")
    return state.held_play


def expired(held: HeldPlay, now: float) -> bool:
    """Czy minął stały czas okna (z „More time”).

    Zatrzymane okno (:func:`freeze`) nie upływa, dopóki nie minie ``FREEZE_MAX_SECONDS`` -
    wtedy zwalnia się samo, żeby porzucone zagranie nie zablokowało gry.
    """
    if held.frozen_at is not None:
        return now - held.frozen_at >= FREEZE_MAX_SECONDS
    return reaction_window.expired(held, now)


def freeze(state: GameState, actor_id: str, now: float) -> GameState:
    """Zatrzymuje zegar okna, gdy uprawniony gracz zagrywa Sabotage (nowy stan).

    Nie sprawdza zawartości ręki (43.4) - wystarczy być uprawnionym (także po pasie). Już
    zatrzymane okno zostaje bez zmian (pierwszy zatrzymujący go wznawia).

    Raises:
        ValueError: Brak okna albo gracz nie może odpowiedzieć na tę kartę.
    """
    held = _held(state)
    if not may_cancel(held, actor_id):
        raise ValueError("You cannot respond to this card.")
    if held.frozen_at is not None:
        return state
    new_state = state.clone()
    assert new_state.held_play is not None
    new_state.held_play.frozen_at = float(now)
    new_state.held_play.frozen_by = actor_id
    return new_state


def unfreeze(state: GameState, actor_id: str, now: float) -> GameState:
    """Wznawia zegar: pozostały czas jest taki jak w chwili zatrzymania (nowy stan).

    Bez okna, bez zatrzymania albo cudze zatrzymanie = bez zmian (cicho, bo klient wznawia
    też po tym, jak zagranie Sabotage samo zamknęło zatrzymanie).
    """
    held = state.held_play
    if held is None or held.frozen_at is None or held.frozen_by != actor_id:
        return state
    new_state = state.clone()
    assert new_state.held_play is not None
    window = new_state.held_play
    assert window.frozen_at is not None
    window.opened_at += max(0.0, min(float(now), window.frozen_at + FREEZE_MAX_SECONDS)
                            - window.frozen_at)
    window.frozen_at = None
    window.frozen_by = None
    return new_state


def can_respond(held: HeldPlay, player_id: str) -> bool:
    """Czy gracz może jeszcze zagrać Sabotage (uprawniony i nie spasował)."""
    return player_id in held.eligible and player_id not in held.passed


def may_cancel(held: HeldPlay, player_id: str) -> bool:
    """Whether the player may still cancel with Sabotage: eligible, even after passing in this
    window (user decision 2026-11-30 - a pass only says "I am not holding the window")."""
    return player_id in held.eligible


def pass_hold(state: GameState, registry: StaticDataRegistry, actor_id: str) -> GameState:
    """Pas uprawnionego gracza (nowy stan). Okno trwa dalej do końca czasu (54.11).

    Raises:
        ValueError: Brak okna, gracz nieuprawniony (np. zagrywający) albo już spasował.
    """
    held = _held(state)
    if actor_id == held.player_id:
        raise ValueError("You cannot pass for the other players.")
    if actor_id not in held.eligible:
        raise ValueError("You cannot respond to this card.")
    if actor_id in held.passed:
        raise ValueError("You have already passed.")
    new_state = state.clone()
    assert new_state.held_play is not None
    # Bluff auto-pass (54.13, T-0338): mirror of ``reaction_pause.pass_pause`` - an
    # autonomous bot seat's pass is engine-generated, so schedule it at the
    # deterministic bluff moment for (seed, hold key, player) BEFORE the quick
    # settle. A person's own manual pass schedules nothing and resolves at once.
    if bot_seat.autonomous(
        new_state.players.get(actor_id)
    ) and reaction_window.bluffing(new_state):
        reaction_window.schedule_auto_passes(
            new_state, new_state.held_play, [actor_id], hold_key(new_state.held_play)
        )
    new_state.held_play.passed = [*held.passed, actor_id]
    return reaction_window.settle_quick(new_state, registry)


def ask_for_time(state: GameState, actor_id: str) -> GameState:
    """„More time” w oknie Sabotage (nowy stan; RULES.md 54.11).

    Raises:
        ValueError: Brak okna, gracz nieuprawniony albo już prosił.
    """
    _held(state)
    new_state = state.clone()
    assert new_state.held_play is not None
    reaction_window.ask_for_time(new_state.held_play, actor_id)
    return new_state


def try_release(
    state: GameState,
    registry: StaticDataRegistry,
    actor_id: str,
    *,
    now: float,
    key: str | None = None,
) -> tuple[GameState, bool]:
    """Non-raising release attempt, mirroring ``reaction_pause.try_release`` (T-0485).

    Returns ``(state, False)`` unchanged while the window has not expired yet (the
    client's countdown/bluff probe asks early by design), or when ``key`` names a
    stale window - no held play at all, or a different window than the one open -
    so an automatic retry after another client already closed the window is a
    harmless no-op. Returns ``(new_state, True)`` once the window has expired.

    Raises:
        ValueError: No held play and no ``key`` given (releasing nothing stays an
            error), or an unknown actor on the live window.
    """
    held = state.held_play
    if held is None:
        if key is not None:
            return state, False
        raise ValueError("There is no card waiting for a response.")
    if key is not None and key != hold_key(held):
        return state, False
    if actor_id not in state.players:
        raise ValueError(UNKNOWN_PLAYER_MESSAGE)
    if not expired(held, now):
        return state, False
    result = resolve(state, registry)
    reaction_window.record_timeout(result, held)  # AFK: eligible who never reacted (54.12)
    return result, True


def release(
    state: GameState,
    registry: StaticDataRegistry,
    actor_id: str,
    *,
    now: float,
    key: str | None = None,
) -> GameState:
    """Zwolnienie okna: wykonuje efekt karty, gdy minął stały czas okna.

    Raises:
        ValueError: Brak okna (także dla przestarzałego klucza okna), nieznany gracz,
            niezgodny klucz okna albo okno jeszcze trwa.
    """
    if key is not None:  # say WHICH stale case this is, not a blanket "still open"
        held = state.held_play
        if held is None:
            raise ValueError("There is no card waiting for a response.")
        if key != hold_key(held):
            raise ValueError("The window key does not match the open window.")
    result, released = try_release(state, registry, actor_id, now=now, key=key)
    if not released:
        raise ValueError("The response window is still open.")
    return result


def _drop_queued_pause_key(state: GameState, held: HeldPlay) -> None:
    """Forget a queued play's pause window key after the hold resolves (MUTATES; T-0353/5).

    ``queued_plays.resolve_next`` remembered the key while the card waited in the hold, so no
    pause could open mid-hold; now that the effect has landed, dropping it lets ``sync`` open
    the post-resolution pause. Only holds born from a queued play carry the marker.
    """
    key = held.queued_pause_key
    if isinstance(key, str) and key:
        state.reaction_pause_seen = [k for k in state.reaction_pause_seen if k != key]
        # Attempt 4/fix 4: remember WHICH window was just released so the drain opens its
        # post-effect pause before resolving entries from newer windows.
        state.released_hold_window_key = key


def resolve(state: GameState, registry: StaticDataRegistry) -> GameState:
    """Wykonuje zapisany efekt karty (z zapisanymi ``params``) i odrzuca ją. Nowy stan."""
    from src.core import action_cards  # lokalnie: action_cards importuje ten moduł

    held = _held(state)
    new_state = state.clone()
    counter = held.counter
    if counter is not None:
        # Nikt nie anulował Sabotage: wykonuje się ono (anuluje czekającą kartę) zwykłą ścieżką.
        assert new_state.held_play is not None
        new_state.held_play.counter = None
        card_draw.return_table_card_to_hand(new_state, counter.player_id, counter.card_id)
        action_cards.run_reaction(
            new_state, registry, counter.player_id, counter.card_id, counter.params,
            counter.window or {},
        )
        _drop_queued_pause_key(new_state, held)
        return new_state
    new_state.held_play = None
    # Karta wraca na chwilę do ręki: efekt i odrzucenie przebiegają jak przy zagraniu natychmiast.
    card_draw.return_table_card_to_hand(new_state, held.player_id, held.card_id)
    action_cards.execute_played(new_state, registry, held)
    _drop_queued_pause_key(new_state, held)
    return new_state


HELD_BLOCK_MESSAGE = (
    "A played card is waiting for a possible Sabotage - wait until the window closes."
)


def resolve_expired_or_block(
    state: GameState, registry: StaticDataRegistry, now: float
) -> GameState:
    """The hold-play gate before a player action that is not an action-card route (RULES.md 53.6).

    No window: the state unchanged. Window expired (fixed length, 54.11): its card resolves and
    the new state is returned. Window still open: the action is refused.

    Raises:
        ValueError: A played card is still waiting for a possible Sabotage (HTTP 422).
    """
    held = state.held_play
    if held is None:
        return state
    if not expired(held, now):
        raise ValueError(HELD_BLOCK_MESSAGE)
    return resolve(state, registry)


def cancel_in_place(state: GameState) -> None:
    """Anuluje czekającą kartę (Sabotage): idzie na odrzucone, efekt się nie wykonuje (mutuje).

    Akcję tury oddaje wołający (``action_budget.unregister_action``), gdy to karta ACTION.

    Raises:
        ValueError: Brak okna.
    """
    held = _held(state)
    state.held_play = None
    card_draw.return_table_card_to_hand(state, held.player_id, held.card_id)
    card_draw.discard_specific_action_cards(state, held.player_id, [held.card_id])
    # Attempt 4/fix 1 (director): a cancellation is a resolution by the canceller, so the
    # window's pause reopens after it - same drop as a released hold (Sabotage path at the
    # held-Sabotage resolve, Instinct Training via ``cancel_by_component``).
    _drop_queued_pause_key(state, held)

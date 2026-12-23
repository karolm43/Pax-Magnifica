"""Akcja strategiczna: primary (wieloetapowe) + okno secondary kart strategii (E8-T3, E8-T5).

Rozstrzyga PRIMARY karty aktywnego gracza i otwiera OKNO CZASOWE ``STRATEGY_SECONDARY``
dla pozostałych graczy (kolejka od gracza po aktywnym, zgodnie z zegarem — RULES.md 30.1).
Każdy respondent okna wykonuje secondary („follow", z ewentualnym ``payload`` wyborów) albo
pasuje; po zamknięciu okna karta jest wyczerpana (uproszczenie: wyczerpujemy przy zagraniu,
bo w trakcie okna i tak nikt nie może jej użyć ponownie — patrz RULES.md 30.5).

Model (RULES.md 30.5, ``docs/archive/PROJEKT_KARTY_STRATEGII.md``):

* **Primary jest krokowe.** Karta ze zdefiniowanymi ``primary_steps`` ustawia
  ``state.pending_strategy`` (krok + szkic wyborów). Aktywny gracz przesyła kolejne kroki
  (``submit_primary_step``); efekt primary stosuje się atomowo po OSTATNIM kroku, potem
  otwiera się okno secondary. Karta bez kroków stosuje primary od razu.
* **Secondary ma KOSZT** (``secondary_costs_token``): follow wydaje 1 żeton ze strategy pool
  (wraca do rezerwy), chyba że karta go nie wymaga (Leadership) albo gracz został wskazany
  przez aktywnego jako „free" (Trade) — wtedy secondary jest DARMOWE i OBOWIĄZKOWE.
* Spasowany gracz MOŻE robić secondary (R_action_phase) — kolejka nie pomija pasujących.
* Serwer jest autorytetem: primary tylko od ``owner_id``, secondary tylko od bieżącego
  respondenta okna. Funkcje są CZYSTE (``state -> state``, operują na klonie).

Definicje kart: pakiet ``core/strategy_cards`` (jedna karta = jeden moduł z ``SPEC``).
Karty bez wpisu mają domyślne zachowanie „brak efektu / bez kosztu".
"""

from __future__ import annotations

from typing import Any

from src.core import (
    ability_notes,
    action_budget,
    command_tokens,
    exhaust,
    rules_hooks,
    timing,
    triggers,
)
from src.core.game_events import GameEvent, Moment
from src.core.game_state import (
    GameState,
    PendingOffer,
    Phase,
    QueuedSecondary,
    StrategyResolution,
    TimingWindow,
    WindowType,
)
from src.core.hex_grid import HexGrid
from src.core.messages import UNKNOWN_PLAYER_MESSAGE
from src.core.registry import StaticDataRegistry
from src.core.strategy_cards import CARDS, CardSpec, leadership, trade
from src.core.strategy_cards.base import CardContext, Draft

# Numery inicjatywy (z danych: zestaw ``te``); zgodność z rejestrem pilnują testy.
_LEADERSHIP_INITIATIVE = leadership.INITIATIVE
_TRADE_INITIATIVE = trade.INITIATIVE

# Klucz kontekstu okna: player_id graczy z DARMOWYM, obowiązkowym secondary (CSV).
_FREE_KEY = "free"
# Window context key: player_id who MUST resolve the secondary - Strategize (user decision
# 2026-11-28, RULES.md 53.4): no pass, unless the token it costs cannot be paid at all.
MUST_RESOLVE_KEY = "must_resolve"
# Klucz kontekstu okna: respondent, który „follow" i czeka na koniec produkcji z karty
# (Warfare TE); kolejka stoi, dopóki produkcja się nie zakończy.
_AWAIT_PRODUCTION_KEY = "await_production"
# Internal FACTION_ABILITY_USED ability fired once a STRATEGY_SECONDARY window closes (the ctx
# carries the closed window's context). The PAX Galactic Crisis Pact uses it to offer the top
# voter the primary only AFTER the free secondary is over (T-0124).
SECONDARY_CLOSED = "strategy:secondary:closed"


def _spec(initiative: int) -> CardSpec:
    return CARDS.get(initiative, CardSpec())


# Klucz kontekstu okna: secondary otwarte bohaterem Winnu (Mathis Mathinus), nie akcją
# strategiczną gracza - Acquiescence nie działa (F_winnu/mathis-mathinus-imperial-seal/3).
HERO_KEY = "hero"

# Perfect Synthesis (bohater Naaz-Rokha, RULES.md 62.15): kolejne karty łańcucha secondary
# („5,3”) i żeton „z rezerwy zamiast z puli strategicznej”.
CHAIN_KEY = "then"
TOKEN_FROM_KEY = "token_from"
FROM_REINFORCEMENTS = "reinforcements"
# Pule arkusza, z których gracz bierze żeton, gdy rezerwa jest pusta (F_naaz_rokha hesh 5).
SHEET_POOLS: tuple[str, ...] = ("tactical", "fleet", "strategic")

NO_COST_KEY = "no_cost"  # gracze, którzy dostali darmowe (nieobowiązkowe) secondary w oknie
# Źródło darmowego secondary: "p1=abilities:master_of_trade;p2=promissory_notes:acq".
NO_COST_WHY_KEY = "no_cost_why"


def first_primary_step(initiative: int) -> str | None:
    """Pierwszy krok primary karty (``None`` = karta bez kroków, primary od razu)."""
    steps = _spec(initiative).primary_steps
    return steps[0] if steps else None


def secondary_without_token(state: GameState, player_id: str, initiative: int) -> bool:
    """Czy gracz rozstrzyga secondary BEZ żetonu (hook albo wpis ``no_cost`` okna) — RULES.md 62.6.

    W przeciwieństwie do „free” (Trade primary) takie secondary zostaje NIEOBOWIĄZKOWE.
    """
    window = state.pending_window
    if window is not None and window.window_type is WindowType.STRATEGY_SECONDARY:
        listed = {p for p in str(window.context.get(NO_COST_KEY, "")).split(",") if p}
        if player_id in listed:
            return True
    return rules_hooks.permits(
        rules_hooks.POINT_STRATEGY_SECONDARY_FREE, state, player_id,
        {"initiative": initiative, "owner": state.active_player_id},
    )


def _no_cost_source(state: GameState, player_id: str, initiative: int) -> str:
    """Komponent (``"<kategoria>:<id>"``), który zwalnia gracza z żetonu — do opisu w UI."""
    ctx = {"initiative": initiative, "owner": state.active_player_id}
    for hook in rules_hooks.hooks_at(
        rules_hooks.POINT_STRATEGY_SECONDARY_FREE, state, player_id
    ):
        if hook.kind is rules_hooks.HookKind.PERMIT and hook.fn(state, player_id, ctx):
            return hook.covers or ""
    return ""


def _encode_why(why: dict[str, str]) -> str:
    return ";".join(f"{pid}={src}" for pid, src in why.items() if src)


def _decode_why(raw: object) -> dict[str, str]:
    pairs = (item.split("=", 1) for item in str(raw or "").split(";") if "=" in item)
    return {pid: src for pid, src in pairs}


def _no_cost_context(state: GameState, queue: list[str], initiative: int) -> dict[str, str]:
    """Wpisy ``no_cost`` (+ źródło ``no_cost_why``) kontekstu okna — tylko gdy ktoś
    rozstrzyga secondary bez żetonu. Źródło pozwala UI napisać, CZEMU follow jest darmowy."""
    listed = [p for p in queue if secondary_without_token(state, p, initiative)]
    if not listed:
        return {}
    why = {p: _no_cost_source(state, p, initiative) for p in listed}
    return {NO_COST_KEY: ",".join(listed), NO_COST_WHY_KEY: _encode_why(why)}


def grant_no_cost(state: GameState, player_id: str, source: str = "") -> None:
    """Dopisuje gracza do darmowych secondary bieżącego okna (MUTUJE; Acquiescence).

    ``source`` (``"<kategoria>:<id>"``) trafia do ``no_cost_why`` — opis w oknie follow.
    """
    window = state.pending_window
    if window is None or window.window_type is not WindowType.STRATEGY_SECONDARY:
        raise ValueError("No strategy card secondary is being resolved right now.")
    listed = [p for p in str(window.context.get(NO_COST_KEY, "")).split(",") if p]
    if player_id not in listed:
        listed.append(player_id)
    why = _decode_why(window.context.get(NO_COST_WHY_KEY))
    if source:
        why[player_id] = source
    window.context = {
        **window.context,
        NO_COST_KEY: ",".join(listed),
        NO_COST_WHY_KEY: _encode_why(why),
    }


def _free_players(context: dict[str, str | int]) -> set[str]:
    """Gracze z darmowym, obowiązkowym secondary (z kontekstu okna)."""
    raw = str(context.get(_FREE_KEY, ""))
    return {p for p in raw.split(",") if p}


_WHEN_FIRED = "_when_fired"  # szkic: „when” karty już rozstrzygnięte przy starcie kroków
# Draft key: ids of offers pending BEFORE the first primary step was submitted (T-0509).
# ``_finish_primary`` defers the secondary only behind offers published by THIS card's steps -
# an offer that was already waiting when the steps opened keeps its place and does not defer
# the secondary. Recorded at the first submission, not in ``_begin_steps``: an empty draft is
# how ``declared_strategic_action`` (reactions_stop) recognises an announced, not-yet-started
# strategic action, and a baseline there would hide that window (and its pause).
_STEP_OFFER_BASELINE = "_step_offer_baseline"
# Deferred-secondary context key: ids of primary-step offers still pending behind the REACTION
# window the secondary is parked behind. A payment reaction can open during the step before a
# step offer (e.g. Imperial's Mecatol VP fires Custodian's Favour with ``open_window=False``):
# when the payment window closes, the step offers open their own REACTION window before the
# secondary (T-0765) and the key is popped.
_DEFERRED_STEP_OFFERS_KEY = "deferred_step_offers"


def _begin_steps(
    state: GameState, ctx: CardContext, owner_id: str, initiative: int, **resolution: Any
) -> None:
    """Otwiera kroki primary (MUTUJE ``state``); ``spec.on_begin`` działa przed pierwszym wyborem.

    Karta z ``on_begin`` (Trade) rozstrzyga najpierw „when” i efekt startowy - okno reakcji po nim
    (np. „after … replenishes”) musi zostać zamknięte, zanim właściciel poda wybór (kroki wołają
    ``submit_primary_step``).
    """
    spec = _spec(initiative)
    pending = StrategyResolution(
        initiative=initiative, owner_id=owner_id, step=spec.primary_steps[0], **resolution
    )
    state.pending_strategy = pending
    if spec.on_begin is None:
        return
    triggers.fire(
        state, GameEvent.STRATEGIC_ACTION, Moment.WHEN, subject=owner_id,
        ctx={"player": owner_id, "initiative": initiative, "ability": "primary"},
    )
    pending.draft[_WHEN_FIRED] = True
    spec.on_begin(state, ctx, owner_id, pending.draft)


def _open_offers_window_for(state: GameState, offers: list[PendingOffer]) -> None:
    """Opens the REACTION window for offers published without one (MUTATES ``state``).

    Reuses :func:`triggers.open_offers_window` (the after-primary path) with a FireResult
    carrying exactly ``offers``; the window's event/moment come from the first offer.
    """
    if not offers:
        return
    first = offers[0]
    triggers.open_offers_window(
        state,
        triggers.FireResult(offers=list(offers)),
        GameEvent(first.event),
        Moment(first.moment),
    )


def _finish_primary(
    state: GameState,
    ctx: CardContext,
    owner_id: str,
    initiative: int,
    draft: Draft,
    *,
    open_secondary: bool = True,
    secondary_players: list[str] | None = None,
) -> GameState:
    """Stosuje efekt primary (na klonie ``state``) i otwiera okno secondary.

    ``state`` MUSI być już klonem (mutowany w miejscu). Gdy NIE MA kogo pytać (gra solo /
    pozostali poza stołem), okna nie otwieramy — puste okno zostawałoby ustawione i
    blokowało End turn na stałe. ``open_secondary=False`` (Overrule): wykonujemy samo primary,
    bez okna secondary dla pozostałych graczy.
    """
    spec = _spec(initiative)
    # Offers published during the primary STEPS (before this call - e.g. Custodian's Favour,
    # fired by Imperial's last step with ``open_window=False``) resolve BEFORE the secondary
    # window opens, so a token they grant can be spent on the secondary in the same strategic
    # action (custodia-vigilia/8). Only THIS step sequence's offers defer (T-0509): offers
    # already pending when the steps began (the baseline recorded in the draft at the first
    # step submission) are not step offers. Without a recorded baseline (a card without steps,
    # an older save) every pending offer counts, as before. Offers this call itself publishes
    # keep the existing paths.
    baseline = draft.pop(_STEP_OFFER_BASELINE, None)
    if baseline is None:
        step_offers = list(state.pending_offers)
    else:
        baseline_ids = {str(offer_id) for offer_id in baseline}
        step_offers = [offer for offer in state.pending_offers if offer.id not in baseline_ids]
    action_ctx = {"player": owner_id, "initiative": initiative, "ability": "primary"}
    if not draft.pop(_WHEN_FIRED, False):
        triggers.fire(
            state, GameEvent.STRATEGIC_ACTION, Moment.WHEN, subject=owner_id, ctx=action_ctx
        )
    if spec.primary is not None:
        spec.primary(state, ctx, owner_id, draft)
    # Oferty „after primary” (Peace Accords) nie otwierają własnego okna: czekają w oknie
    # secondary, a bez secondary dostają okno REACTION (RULES.md 62.9).
    after = triggers.fire(
        state, GameEvent.STRATEGIC_ACTION, Moment.AFTER, subject=owner_id, ctx=action_ctx,
        open_window=False,
    )
    state.pending_strategy = None
    # Trade step over: Trade-only table flags (free secondary / wash) must not lock a table.
    from src.core import transaction_table  # local: transaction_table pulls transaction hooks

    transaction_table.clear_trade_flags(state)
    if state.strategy_restore_active is not None:
        # A primary resolved outside the action phase (PAX Galactic Crisis Pact Warfare,
        # RULES.md 51.9, T-0718): the previous active player (the agenda speaker) is back.
        state.active_player_id = state.strategy_restore_active
        state.strategy_restore_active = None
    still_pending = {offer.id for offer in state.pending_offers}
    step_offers = [offer for offer in step_offers if offer.id in still_pending]
    after_offers = [offer for offer in after.offers if offer.id in still_pending]
    if not open_secondary:
        _open_offers_window_for(state, step_offers + after_offers)
        return state

    queue = timing.build_response_queue(state, owner_id)
    chosen_free = set(draft.get("free_players", []))
    if secondary_players is not None:
        # Bohater Winnu: secondary dla wskazanych bohaterem ORAZ dla wskazanych primary Trade
        # (ci MUSZĄ je rozstrzygnąć — F_winnu/mathis-mathinus-imperial-seal/2).
        queue = [p for p in queue if p in secondary_players or p in chosen_free]
    if not queue:
        _open_offers_window_for(state, step_offers + after_offers)
        return state
    free = [p for p in queue if p in chosen_free]
    secondary_context = {
        "initiative": initiative,
        _FREE_KEY: ",".join(free),
        # Czy follow kosztuje żeton (UI pokazuje koszt / blokuje Follow bez żetonu).
        "cost": 1 if spec.secondary_costs_token else 0,
        # Kto rozstrzyga secondary bez żetonu (Masters of Trade) - UI nie żąda żetonu.
        **_no_cost_context(state, queue, initiative),
        **({HERO_KEY: 1} if secondary_players is not None else {}),
    }
    if state.pending_window is not None:
        # The primary's effects left a REACTION window open - e.g. paying with a planet fired
        # "when a planet is exhausted" and PAX Nano-Forge offered to ready it. Resolving that
        # "when" reaction is part of resolving the payment (R54 54.2/54.7), so the secondary
        # waits behind it through the same deferred-secondary stack the step-offers path
        # below uses (``park_deferred_secondary``, T-0509): closing the reaction restores it.
        deferred_context = dict(secondary_context)
        if step_offers:
            deferred_context[_DEFERRED_STEP_OFFERS_KEY] = ",".join(
                offer.id for offer in step_offers
            )
        deferred = TimingWindow(
            window_type=WindowType.STRATEGY_SECONDARY,
            queue=list(queue),
            cursor=0,
            responded=[],
            context=deferred_context,
        )
        timing.park_deferred_secondary(state, deferred)
        return state
    # Defer only when primary-step offers are still waiting (no window is open here: a
    # payment-triggered reaction window took the branch above).
    defer = bool(step_offers)
    opened = timing.open_window(
        state,
        WindowType.STRATEGY_SECONDARY,
        queue,
        context=secondary_context,
    )
    if not defer:
        return _auto_resolve_free(opened, ctx)
    # Primary-step offers resolve first (custodia-vigilia/8): park the secondary window behind
    # their REACTION window through the timing API (``park_deferred_secondary``, T-0509 - the
    # suspended slot, marked so the window invariant accepts exactly this stack). The generic
    # reaction close (``triggers._settle_queue`` -> ``timing.set_pending_window(state, None)``)
    # restores it, and only then is the queue reached, so a token granted by the offer can pay
    # for the secondary. ``_auto_resolve_free`` must NOT run yet: it would skip a respondent
    # who cannot pay before the offer resolves.
    secondary_window = opened.pending_window
    assert secondary_window is not None
    timing.set_pending_window(opened, None)
    _open_offers_window_for(opened, step_offers)
    if opened.pending_window is None or opened.pending_window is secondary_window:
        timing.set_pending_window(opened, secondary_window)
        return _auto_resolve_free(opened, ctx)
    timing.park_deferred_secondary(opened, secondary_window)
    return opened


def queue_order(state: GameState) -> tuple[int, list[str]] | None:
    """Who may queue a secondary decision now (RULES.md 30.13): ``(initiative, players)``.

    While the primary is being resolved: everyone who will be asked (the clockwise queue, limited
    by Mathis Mathinus). While the secondary window is open: everyone after the current
    responder (the current responder answers directly). ``None`` = nothing to queue for.
    """
    pending = state.pending_strategy
    if pending is not None:
        if pending.no_secondary:
            return None
        order = timing.build_response_queue(state, pending.owner_id)
        if pending.secondary_players is not None:
            order = [p for p in order if p in pending.secondary_players]
        return pending.initiative, order
    window = state.pending_window
    if window is not None and window.window_type is WindowType.STRATEGY_SECONDARY:
        return int(window.context.get("initiative", 0)), list(window.queue[window.cursor + 1:])
    return None


def queue_secondary(
    state: GameState,
    player_id: str,
    *,
    execute: bool,
    payload: dict[str, Any] | None = None,
) -> GameState:
    """Queues a Follow / Don't follow decision ahead of the player's turn (new state; 30.13).

    A queued "Don't follow" passes as soon as the window reaches the player in the legal
    clockwise order. A queued "Follow" only announces the intent: on the player's turn the
    secondary window opens normally and nothing is resolved for them (user decision
    2026-11-30). Only decisions without extra input are queued; queueing again replaces the
    previous decision.

    Raises:
        ValueError: Nothing to queue for, the player is not waiting for this secondary, or the
            decision carries choices.
    """
    if payload:
        raise ValueError("Make your choices in the secondary window on your turn.")
    order = queue_order(state)
    if order is None:
        raise ValueError("No strategy card secondary is coming up to queue for.")
    initiative, players = order
    if player_id not in players:
        raise ValueError(f"{player_id} is not waiting for this secondary ability.")
    new_state = state.clone()
    new_state.secondary_queue = {
        **new_state.secondary_queue,
        player_id: QueuedSecondary(initiative=initiative, execute=bool(execute)),
    }
    return new_state


def cancel_queued_secondary(state: GameState, player_id: str) -> GameState:
    """Withdraws a queued secondary decision (new state; nothing queued = no change)."""
    if player_id not in state.secondary_queue:
        return state
    new_state = state.clone()
    new_state.secondary_queue = {
        p: q for p, q in new_state.secondary_queue.items() if p != player_id
    }
    return new_state


def _take_queued(state: GameState, player_id: str, initiative: int) -> QueuedSecondary | None:
    """Pops the player's queued decision for this card (MUTATES ``state``)."""
    queued = state.secondary_queue.get(player_id)
    if queued is None:
        return None
    state.secondary_queue = {p: q for p, q in state.secondary_queue.items() if p != player_id}
    return queued if queued.initiative == initiative else None


# Reason code recorded when a respondent is skipped because the secondary's token cannot be
# paid from public information (RULES.md 30.1a).
SKIP_NO_TOKEN_REASON = "no_strategy_token"


def _record_secondary_skip(
    state: GameState, player_id: str, initiative: int, reason: str
) -> None:
    """Records a cannot-pay skip for the Activity feed (MUTATES ``state``).

    The entry rides ``ability_notes`` like the T-0268 lapsed notes and the T-0333 grouped
    pass record (same seq/cap bookkeeping, read once by ``core.activity`` in the
    committing state diff). It carries only public facts (the player's empty strategy
    pool is public board state) - never anything from a hand.
    """
    ability_notes.note(
        state, player_id, f"strategy:{initiative}", f"cannot_pay:{reason}",
        extra={
            "secondary_skipped": True,
            "initiative": str(initiative),
            "reason": reason,
        },
    )


def _acquiescence_maybe(state: GameState, player_id: str) -> bool:
    """Whether a private Acquiescence Ω grant COULD still land for this secondary (RULES.md
    30.1a privacy rule): while Winnu performs the strategic action and the note sits in some
    non-Winnu player's hand, no token-less non-Winnu respondent is skipped - asking or
    skipping must not reveal who holds the hidden note.

    Delegated to the Acquiescence window provider (``hooks/factions/winnu``), which is live
    exactly in that situation (Winnu active, not a hero window, note in a non-Winnu private
    hand) - the answer never depends on WHICH player holds the note. A note in Winnu's own
    hand or any play area is outside the provider, so the skip proceeds.
    """
    del player_id  # the blanket rule: the maybe-state protects every non-Winnu respondent
    from src.core.hooks.factions.winnu import acquiescence_window

    return bool(acquiescence_window(state))


def _token_unpayable(state: GameState, player_id: str) -> str | None:
    """Why the current respondent cannot pay this secondary's token - or ``None`` when they
    must be asked (RULES.md 30.1a). Evaluated when the queue REACHES the respondent, never
    at window open; only the TOKEN side is checked, from public information.

    Never skipped: a card that costs no token (Leadership), Trade-chosen free players,
    Strategize (``must_resolve``), Perfect Synthesis windows, the Galactic Crisis Pact
    window, and anyone who can pay another way - the strategy pool, Scepter of Emelpar,
    Jae Mir Kan, or a ``no_cost`` grant already in the window (all via the central
    :func:`_can_pay_secondary`). Resource shortfalls never skip.
    """
    window = state.pending_window
    if window is None or window.window_type is not WindowType.STRATEGY_SECONDARY:
        return None
    if window.context.get(_AWAIT_PRODUCTION_KEY):
        return None  # the respondent already answered; the queue waits on their production
    initiative = int(window.context.get("initiative", 0))
    if not _spec(initiative).secondary_costs_token:
        return None
    if player_id in _free_players(window.context):
        return None
    if str(window.context.get(MUST_RESOLVE_KEY, "")) == player_id:
        return None
    if window.context.get(TOKEN_FROM_KEY) == FROM_REINFORCEMENTS or window.context.get(CHAIN_KEY):
        return None  # Perfect Synthesis windows are never skipped
    if window.context.get("agenda") == "crisis":
        return None  # Galactic Crisis Pact: free secondary for the whole table
    if window.context.get(HERO_KEY):
        # Mathis Mathinus' window is not a strategic action (see ``HERO_KEY``): the players
        # the hero chose are asked and pay (or are refused) exactly as before
        # (F_winnu/mathis-mathinus-imperial-seal/1, 1.1).
        return None
    if _can_pay_secondary(state, player_id, initiative):
        return None
    if _acquiescence_maybe(state, player_id):
        return None
    return SKIP_NO_TOKEN_REASON


def _skip_unpayable_at_head(state: GameState) -> GameState:
    """Skips every token-unpayable respondent at the head of the queue (RULES.md 30.1a),
    recording each skip in the Activity feed, until a payable respondent is reached.

    A queued "Don't follow" keeps its current behaviour here too (RULES.md 30.1a): it is
    applied as a plain pass - popped and advanced, with NO cannot-pay note - exactly as
    ``_auto_resolve_free`` applies it, unless the player is free/must-resolve (passing is
    then forbidden and the player is left to answer normally)."""
    current = state
    while True:
        window = current.pending_window
        if window is None or window.window_type is not WindowType.STRATEGY_SECONDARY:
            return current
        responder = window.current_responder
        if responder is None:
            return current
        initiative = int(window.context.get("initiative", 0))
        queued = current.secondary_queue.get(responder)
        if queued is not None and queued.initiative == initiative and not queued.execute:
            if responder in _free_players(window.context) or str(
                window.context.get(MUST_RESOLVE_KEY, "")
            ) == responder:
                return current  # passing is not allowed - the player is asked normally
            current = current.clone()
            _take_queued(current, responder, initiative)
            current = _advance_window(current, responder)
            continue
        reason = _token_unpayable(current, responder)
        if reason is None:
            return current
        current = current.clone()
        _take_queued(current, responder, initiative)  # a queued "Follow" is consumed by the skip
        _record_secondary_skip(current, responder, initiative, reason)
        current = _advance_window(current, responder)


def resume_deferred_secondary(state: GameState) -> None:
    """Resumes a just-restored deferred ``STRATEGY_SECONDARY`` window (MUTATES ``state``).

    Called by ``timing`` when ``set_pending_window(None)`` / ``close_window`` brings a secondary
    parked behind a REACTION window back. If primary-step offers were still waiting behind that
    reaction, their REACTION window opens first and the secondary parks behind it again (the
    step offers resolve before the secondary, custodia-vigilia/8); otherwise the queue head gets
    the cannot-pay skip (RULES.md 30.1a) now that the reaction has had its chance to grant a
    token (T-0765).
    """
    window = state.pending_window
    if window is None or window.window_type is not WindowType.STRATEGY_SECONDARY:
        return
    context = dict(window.context)
    raw = context.pop(_DEFERRED_STEP_OFFERS_KEY, None)
    if raw is not None:
        window.context = context
    if raw:
        ids = {item for item in str(raw).split(",") if item}
        offers = [offer for offer in state.pending_offers if offer.id in ids]
        if offers:
            timing.park_deferred_secondary(state, window)
            _open_offers_window_for(state, offers)
            if state.pending_window is None:
                timing.restore_deferred_secondary(state)
            return
    skipped = _skip_unpayable_at_head(state)
    if skipped is not state:
        state.adopt(skipped)


def _auto_resolve_free(state: GameState, ctx: CardContext) -> GameState:
    """Rozstrzyga AUTOMATYCZNIE secondary graczy „free" (Trade), gdy przychodzi ich kolej.

    Wskazany gracz MUSI wykonać secondary (R_trade) i nie ma w nim żadnego wyboru (uzupełnienie
    commodities), więc nie pytamy go oknem - efekt stosujemy w jego kolejce (kolejność od
    lewej aktywnego zostaje zachowana). Zatrzymuje się na pierwszym nie-„free" respondencie.
    """
    current = state
    while True:
        window = current.pending_window
        if window is None or window.window_type is not WindowType.STRATEGY_SECONDARY:
            return current
        responder = window.current_responder
        if responder is None:
            return current
        initiative = int(window.context.get("initiative", 0))
        if responder in current.secondary_queue and not window.context.get(_AWAIT_PRODUCTION_KEY):
            # Queued decision (RULES.md 30.13), reached in the legal order. Only "Don't follow"
            # is applied; "Follow" opens the window normally for the player.
            current = current.clone()
            queued = _take_queued(current, responder, initiative)
            if queued is None:
                continue
            if not queued.execute and responder not in _free_players(window.context):
                try:
                    return resolve_secondary(
                        current, ctx.registry, responder, execute=False, grid=ctx.grid
                    )
                except ValueError:
                    return current  # passing is not allowed - the player is asked normally
        # Cannot-pay skip (RULES.md 30.1a): evaluated only now, when the queue reaches the
        # respondent. A queued "Don't follow" was handled above and keeps its behaviour; a
        # queued "Follow" (taken above) or no queued decision is skipped the same way when
        # the token cannot be paid from public information.
        reason = _token_unpayable(current, responder)
        if reason is not None:
            current = current.clone()
            _take_queued(current, responder, initiative)
            _record_secondary_skip(current, responder, initiative, reason)
            current = _advance_window(current, responder)
            continue
        if responder not in _free_players(window.context):
            return current
        spec = _spec(initiative)
        current = current.clone()
        if spec.secondary is not None:
            spec.secondary(current, ctx, responder, {})
        current = _advance_window(current, responder)


def play_strategy_card(
    state: GameState,
    registry: StaticDataRegistry,
    player_id: str,
    initiative: int,
    *,
    grid: HexGrid | None = None,
) -> GameState:
    """Akcja strategiczna: start rozstrzygania PRIMARY (RULES.md 30.1, 30.3, 30.5).

    Walidacja (silnik-sędzia): gracz istnieje i posiada kartę; faza ACTION; to jego tura;
    nie spasował; nie wykonał innej akcji w tej turze; karta nie jest wyczerpana; nie trwa
    okno ani wieloetapowe primary. Następnie karta jest oznaczana jako zagrana, a akcja
    tury jako wykonana. Karta z krokami ustawia ``pending_strategy`` (czeka na wybory);
    karta bez kroków stosuje primary od razu i otwiera okno secondary.

    Raises:
        ValueError: Gdy któryś warunek legalności nie jest spełniony.
    """
    # Pauza ochronna (54.10): deklaracja zeruje ślady okien reakcji (``register_action``),
    # więc nie wolno jej złożyć, dopóki trwa pauza (T-0399; wzorzec: ``submit_primary_step``).
    timing.require_no_reaction_pause(state)
    if player_id not in state.players:
        raise ValueError(UNKNOWN_PLAYER_MESSAGE)
    player = state.players[player_id]
    if initiative not in player.strategy_cards:
        raise ValueError(f"Player does not hold the initiative card {initiative}.")
    # SĘDZIA tury (RULES.md 30.3, R_action_phase): akcja strategiczna to JEDNA z akcji tury.
    if state.phase is not Phase.ACTION:
        raise ValueError("A strategic action can only be performed during the action phase.")
    if state.active_player_id != player_id:
        raise ValueError(f"It is not {player_id}'s turn (active: {state.active_player_id}).")
    if action_budget.blocked_by_pass(state, player_id):
        raise ValueError("You have passed - you cannot perform a strategic action.")
    action_budget.require_free_action(state, player_id)
    if initiative in player.exhausted_strategy_cards:
        raise ValueError(f"Strategy card {initiative} was already played this round.")
    if (
        state.pending_window is not None
        or state.pending_strategy is not None
        or state.held_play is not None
    ):
        raise ValueError(
            "Another timing window is already open - resolve it before the strategic action."
        )

    new_state = state.clone()
    # An action-phase primary never switches the active player.
    new_state.strategy_restore_active = None
    # Oznacz kartę jako zagraną (idempotentnie) + akcja strategiczna = akcja tury
    # (RULES.md 31.7: End turn przestaje być zablokowany „brakiem akcji").
    exhaust.exhaust_strategy_card(new_state, player_id, initiative)
    action_budget.register_action(new_state, player_id, strategic=True)
    new_state.secondary_queue = {}  # a new strategic action: old queued decisions are stale
    # "At the start of your strategic actions" (Planesplitter, RULES.md 62.30): before the
    # declared-action window (Coup d'Etat - F_firmament x-planesplitter 4) and any secondary.
    triggers.fire(
        new_state, GameEvent.STRATEGIC_ACTION, Moment.START, subject=player_id,
        ctx={"player": player_id, "initiative": initiative, "ability": "primary"},
    )

    spec = _spec(initiative)
    if spec.primary_steps:
        _begin_steps(new_state, CardContext(registry, grid), player_id, initiative)
        return new_state
    return _finish_primary(new_state, CardContext(registry, grid), player_id, initiative, {})


def submit_primary_step(
    state: GameState,
    registry: StaticDataRegistry,
    player_id: str,
    payload: dict[str, Any],
    *,
    grid: HexGrid | None = None,
) -> GameState:
    """Przesyła wybór dla bieżącego kroku primary (tylko właściciel karty).

    Waliduje payload (dispatch karty), dopisuje go do szkicu i przechodzi do kolejnego
    kroku (liniowo wg ``primary_steps`` albo wg ``next_step`` karty); po ostatnim kroku
    stosuje primary i otwiera okno secondary.

    Raises:
        ValueError: Brak rozstrzygania primary, to nie właściciel, albo zły payload.
    """
    timing.require_no_reaction_pause(state)  # pauza ochronna (RULES.md 54.10)
    timing.require_no_limit_window(state)  # nadwyżka puli floty / pojemności najpierw (42.1)
    pending = state.pending_strategy
    if pending is None:
        raise ValueError("No strategy card primary is awaiting a choice.")
    if player_id != pending.owner_id:
        raise ValueError(
            f"Only {pending.owner_id} can resolve this primary ability, not {player_id}."
        )
    spec = _spec(pending.initiative)
    if spec.on_step is None:
        raise ValueError("This card has no interactive primary steps.")
    if spec.on_begin is not None and state.pending_window is not None:
        raise ValueError("Resolve the open abilities of this primary first.")

    ctx = CardContext(registry, grid)
    new_state = state.clone()
    assert new_state.pending_strategy is not None  # zachowane przez clone
    current = new_state.pending_strategy
    if _STEP_OFFER_BASELINE not in current.draft:
        # Offers pending before the first step runs are not this step sequence's offers
        # (T-0509): ``_finish_primary`` defers the secondary only behind later ones.
        current.draft[_STEP_OFFER_BASELINE] = [offer.id for offer in new_state.pending_offers]
    spec.on_step(new_state, ctx, player_id, current.step, current.draft, payload)

    if spec.next_step is not None:
        following = spec.next_step(current.step, current.draft)
    else:
        index = spec.primary_steps.index(current.step)
        following = spec.primary_steps[index + 1] if index + 1 < len(spec.primary_steps) else None
    if following is not None:
        current.step = following
        return new_state
    return _finish_primary(
        new_state,
        ctx,
        player_id,
        current.initiative,
        current.draft,
        open_secondary=not current.no_secondary,
        secondary_players=current.secondary_players,
    )


def begin_hero_primary(
    state: GameState,
    registry: StaticDataRegistry,
    player_id: str,
    initiative: int,
    secondary_players: list[str],
    *,
    grid: HexGrid | None = None,
) -> None:
    """Mathis Mathinus: PRIMARY dowolnej karty, potem secondary tylko dla wskazanych graczy.

    Mutuje ``state`` (klon roboczy). Karta strategii nie jest wyczerpywana (gracz jej nie ma).
    Wskazani płacą żeton jak zwykle (F_winnu). Karta z krokami ustawia ``pending_strategy``
    i kończy się w ``submit_primary_step``.
    """
    # The hero's primary replaces the current timing window (the secondary window it was
    # played from is closed before the primary starts).
    timing.clear_windows(state)
    state.strategy_restore_active = None
    spec = _spec(initiative)
    if spec.primary_steps:
        _begin_steps(
            state, CardContext(registry, grid), player_id, initiative,
            secondary_players=list(secondary_players),
        )
        return
    _finish_primary(
        state, CardContext(registry, grid), player_id, initiative, {}, open_secondary=False
    )
    queue = [
        p for p in timing.build_response_queue(state, player_id) if p in secondary_players
    ]
    if not queue:
        return
    opened = timing.open_window(
        state,
        WindowType.STRATEGY_SECONDARY,
        queue,
        context={
            "initiative": initiative,
            _FREE_KEY: "",
            "cost": 1 if spec.secondary_costs_token else 0,
            **_no_cost_context(state, queue, initiative),
            HERO_KEY: 1,
        },
    )
    timing.set_pending_window(state, opened.pending_window)
def begin_overrule_primary(
    state: GameState,
    registry: StaticDataRegistry,
    player_id: str,
    initiative: int,
    *,
    grid: HexGrid | None = None,
) -> None:
    """Overrule: gracz wykonuje PRIMARY karty ``initiative`` jako część akcji z karty akcji.

    Mutuje ``state`` (klon roboczy wołającego). NIE wyczerpuje karty strategii, NIE liczy
    akcji tury (akcją jest zagranie karty akcji) i NIE otwiera okna secondary. Karta z krokami
    ustawia ``pending_strategy`` z ``no_secondary`` (gracz dalej używa ``submit_primary_step``);
    karta bez kroków stosuje primary od razu.

    When ``player_id`` is not the active player (PAX Galactic Crisis Pact in the agenda or in an
    Executive Order agenda, RULES.md 51.9): the player resolving the primary is the active player
    for it, including Warfare's tactical action, and the previous active player is restored when
    the primary finishes (``_finish_primary``). The saved player lives in
    ``strategy_restore_active`` so it survives save/load (T-0718). Official Overrule's player is
    already active, so it is unchanged.
    """
    if player_id != state.active_player_id:
        state.strategy_restore_active = state.active_player_id
        state.active_player_id = player_id
    else:
        state.strategy_restore_active = None
    spec = _spec(initiative)
    if spec.primary_steps:
        _begin_steps(
            state, CardContext(registry, grid), player_id, initiative, no_secondary=True
        )
        return
    _finish_primary(
        state, CardContext(registry, grid), player_id, initiative, {}, open_secondary=False
    )


def begin_borrowed_primary(
    state: GameState,
    registry: StaticDataRegistry,
    player_id: str,
    initiative: int,
    *,
    card_owner: str,
    grid: HexGrid | None = None,
) -> None:
    """Enervate (PAX plot): perform ``card_owner``'s READY strategy card as a strategic action.

    The playing player resolves the primary (steps via ``submit_primary_step`` as usual), the
    borrowed card is exhausted, and then each OTHER player may resolve its secondary ability -
    the normal ``STRATEGY_SECONDARY`` window of ``_finish_primary``. A card without steps
    resolves immediately and opens the secondary at once.

    Raises:
        ValueError: The owner does not have that card or it is already exhausted.
    """
    owner = state.players.get(card_owner)
    if (
        owner is None
        or initiative not in owner.strategy_cards
        or initiative in owner.exhausted_strategy_cards
    ):
        raise ValueError("Choose a READY strategy card of the puppeted player.")
    if player_id not in state.players or player_id == card_owner:
        raise ValueError("The plot's controller performs the strategic action.")
    exhaust.exhaust_strategy_card(state, card_owner, initiative)
    state.strategy_restore_active = None
    spec = _spec(initiative)
    ctx = CardContext(registry, grid)
    if spec.primary_steps:
        _begin_steps(state, ctx, player_id, initiative)
    else:
        _finish_primary(state, ctx, player_id, initiative, {})


def begin_strategize_secondary(
    state: GameState,
    player_id: str,
    initiative: int,
    *,
    then: list[int] | None = None,
    from_reinforcements: bool = False,
    must_resolve: bool = False,
) -> None:
    """Strategize: gracz wykonuje SECONDARY karty ``initiative`` (jego własna odpowiedź).

    Mutuje ``state`` (klon roboczy). Otwiera okno ``STRATEGY_SECONDARY`` z kolejką z jednym
    respondentem - zagrywającym; dalej idzie zwykły ``resolve_secondary`` (koszt żetonu
    ze strategy pool poza Leadership, payload wyborów, produkcja Warfare).

    ``then`` = kolejne karty łańcucha (Perfect Synthesis: wybrane z góry, każda po zamknięciu
    poprzedniego okna); ``from_reinforcements`` = żeton z rezerwy zamiast z puli strategicznej.
    ``must_resolve`` = the player cannot pass (Strategize action card, ``MUST_RESOLVE_KEY``).
    """
    spec = _spec(initiative)
    context: dict[str, str | int] = {
        "initiative": initiative,
        _FREE_KEY: "",
        "cost": 1 if spec.secondary_costs_token else 0,
    }
    if then:
        context[CHAIN_KEY] = ",".join(str(i) for i in then)
    if from_reinforcements:
        context[TOKEN_FROM_KEY] = FROM_REINFORCEMENTS
    if must_resolve:
        context[MUST_RESOLVE_KEY] = player_id
    opened = timing.open_window(state, WindowType.STRATEGY_SECONDARY, [player_id], context=context)
    timing.set_pending_window(state, opened.pending_window)
def secondary_payment_options(state: GameState, player_id: str) -> list[dict[str, Any]]:
    """How ``player_id`` can pay the command token of the OPEN secondary (one fragment per way).

    Each item is a payload fragment :func:`resolve_secondary` understands: ``{}`` = the plain
    spend (strategy pool, a reinforcement token under Perfect Synthesis, or no token at all),
    ``{"scepter": True}`` = the Scepter of Emelpar, ``{"token_alt": key}`` = a registered
    alternative (Jae Mir Kan, RULES.md 62.23; the system choice stays the caller's), and
    ``{"token_pool": pool}`` = one command-sheet pool under Perfect Synthesis with empty
    reinforcements (RULES.md 62.15). Empty list = no way to pay: a "follow" must not be
    offered, and a player who cannot pass is allowed to pass instead (never a dead end).
    """
    window = state.pending_window
    if window is None or window.window_type is not WindowType.STRATEGY_SECONDARY:
        return []
    if player_id not in state.players:
        return []
    initiative = int(window.context.get("initiative", 0))
    if not _spec(initiative).secondary_costs_token:
        return [{}]
    if player_id in _free_players(window.context):
        return [{}]
    if secondary_without_token(state, player_id, initiative):
        return [{}]
    options: list[dict[str, Any]] = []
    if window.context.get(TOKEN_FROM_KEY) == FROM_REINFORCEMENTS:
        if command_tokens.reinforcements(state, player_id) >= 1:
            options.append({})
        else:  # a token from a chosen pool of the command sheet (62.15)
            options.extend(
                {"token_pool": pool}
                for pool in SHEET_POOLS
                if command_tokens.pool_count(state, player_id, pool) > 0
            )
    else:
        sources = command_tokens.strategy_token_sources(state, player_id)
        if command_tokens.SOURCE_POOL in sources:
            options.append({})
        if command_tokens.SOURCE_SCEPTER in sources:
            options.append({"scepter": True})
    options.extend(
        {"token_alt": str(row["key"])}
        for row in command_tokens.secondary_token_alternatives(state, player_id)
    )
    return options


def _can_pay_secondary(state: GameState, player_id: str, initiative: int) -> bool:
    """Whether the player can pay the command token of the open secondary in any way (strategy
    pool, Scepter of Emelpar, an alternative such as Jae Mir Kan, Perfect Synthesis' sheet
    fallback) - or it costs none. Delegates to :func:`secondary_payment_options` (the window's
    initiative is authoritative; ``initiative`` is kept for the existing callers)."""
    if state.pending_window is None:
        return not _spec(initiative).secondary_costs_token
    return bool(secondary_payment_options(state, player_id))


def _resolvable(
    state: GameState, registry: StaticDataRegistry, player_id: str, initiative: int,
    grid: HexGrid | None,
) -> bool:
    """Whether "follow" can achieve anything: the card's own ``follow_blocked`` reason
    (Leadership, RULES.md 30.7) is absent and a Technology tree has a researchable entry."""
    spec = _spec(initiative)
    if spec.options is None:
        return True
    options = spec.options(state, CardContext(registry, grid), player_id, None, {})
    if options.get("follow_blocked"):
        return False
    tree = options.get("tree")
    return not isinstance(tree, list) or any(r.get("status") == "available" for r in tree)


def secondary_pass_forbidden(
    state: GameState,
    player_id: str,
    registry: StaticDataRegistry | None = None,
    grid: HexGrid | None = None,
) -> bool:
    """Whether ``player_id`` may NOT pass the open secondary window: chosen as "free" (Trade)
    or playing Strategize (``MUST_RESOLVE_KEY``, user decision 2026-11-28). A Strategize
    secondary that cannot be resolved can still be passed (no dead end): its token cannot be
    paid, or - with ``registry`` - the card says "follow" achieves nothing."""
    window = state.pending_window
    if window is None or window.window_type is not WindowType.STRATEGY_SECONDARY:
        return False
    if player_id in _free_players(window.context):
        return True
    if window.context.get(MUST_RESOLVE_KEY) != player_id:
        return False
    initiative = int(window.context.get("initiative", 0))
    if not _can_pay_secondary(state, player_id, initiative):
        return False
    return registry is None or _resolvable(state, registry, player_id, initiative, grid)


def _spend_reinforcement_token(state: GameState, player_id: str, pool: object) -> None:
    """Żeton „z rezerwy zamiast z puli strategicznej” (Perfect Synthesis): wydany żeton wraca do
    rezerwy - liczniki bez zmian, bez zdarzenia „wydano żeton z puli strategicznej” (Alliance
    Muaat nie daje TG - F_naaz_rokha hesh 6). Pusta rezerwa: żeton z wybranej puli arkusza (5)."""
    if state.players[player_id].cc_reinf >= 1:
        return
    if pool not in SHEET_POOLS:
        raise ValueError(
            "You have no command token in your reinforcements - choose a pool on your command "
            "sheet to spend a token from."
        )
    command_tokens.spend_to_reinforcements(state, player_id, str(pool))


def resolve_secondary(
    state: GameState,
    registry: StaticDataRegistry,
    player_id: str,
    *,
    execute: bool,
    payload: dict[str, Any] | None = None,
    grid: HexGrid | None = None,
) -> GameState:
    """Rozstrzyga odpowiedź bieżącego respondenta w oknie secondary (RULES.md 30.1, 30.5).

    ``execute=True`` („follow") → opłata żetonem ze strategy pool (jeśli karta tego wymaga
    i gracz nie jest „free"), potem efekt secondary z wyborami z ``payload`` (planety do
    wydania, rozkład żetonów...). ``execute=False`` → PAS. Gracz „free" NIE może spasować
    (secondary Trade jest dla niego obowiązkowe). Kolejka okna przesuwa się o jeden; po
    dopełnieniu okno zamyka się automatycznie.

    Raises:
        ValueError: Brak okna secondary, zły respondent, brak żetonu w strategy pool, zły
            payload albo próba pasu przez gracza z obowiązkowym secondary. Stan bez zmian.
    """
    window = state.pending_window
    if window is None or window.window_type is not WindowType.STRATEGY_SECONDARY:
        raise ValueError("No open strategy card secondary window.")
    expected = window.current_responder
    if expected is not None and player_id != expected:
        raise ValueError(
            f"It is now {expected}'s turn to respond, not {player_id} (out-of-order response)."
        )

    if window.context.get(_AWAIT_PRODUCTION_KEY):
        raise ValueError("Finish the production first (use 'Finish production').")
    initiative = int(window.context.get("initiative", 0))
    spec = _spec(initiative)
    is_free = player_id in _free_players(window.context)
    no_cost = secondary_without_token(state, player_id, initiative)

    new_state = state.clone()
    if execute:
        alternative = (payload or {}).get("token_alt")
        if spec.secondary_costs_token and not is_free and not no_cost and alternative:
            # Jae Mir Kan (RULES.md 62.23): the active player's token from the board instead.
            command_tokens.spend_secondary_alternative(
                new_state, player_id, alternative, (payload or {}).get("token_alt_system")
            )
        elif (
            spec.secondary_costs_token and not is_free and not no_cost
            and window.context.get(TOKEN_FROM_KEY) == FROM_REINFORCEMENTS
        ):
            _spend_reinforcement_token(new_state, player_id, (payload or {}).get("token_pool"))
        elif spec.secondary_costs_token and not is_free and not no_cost:
            # Scepter of Emelpar (C_relics): gracz MOŻE wyczerpać relikt i wydać żeton z rezerwy.
            scepter = bool((payload or {}).get("scepter"))
            # STRATEGY_TOKEN_SPENT emituje sam ``spend_strategy_token`` (punkt centralny).
            command_tokens.spend_strategy_token(
                new_state,
                player_id,
                source=command_tokens.SOURCE_SCEPTER if scepter else command_tokens.SOURCE_POOL,
            )
        secondary_ctx = {"player": player_id, "initiative": initiative, "ability": "secondary"}
        triggers.fire(
            new_state, GameEvent.STRATEGIC_ACTION, Moment.WHEN, subject=player_id, ctx=secondary_ctx
        )
        if spec.secondary is not None:
            spec.secondary(new_state, CardContext(registry, grid), player_id, payload or {})
        triggers.fire(
            new_state,
            GameEvent.STRATEGIC_ACTION,
            Moment.AFTER,
            subject=player_id,
            ctx=secondary_ctx,
        )
    elif is_free:
        raise ValueError("The active player chose you - you must resolve this secondary ability.")
    elif secondary_pass_forbidden(state, player_id, registry, grid):
        raise ValueError(
            "Strategize: you must resolve this secondary ability - passing is not allowed."
        )

    grant = new_state.production_grant
    if execute and grant is not None and grant.standalone and grant.player_id == player_id:
        # Secondary otworzyło produkcję (Warfare TE): kolejka czeka na jej zakończenie.
        assert new_state.pending_window is not None
        new_state.pending_window.context = {
            **new_state.pending_window.context,
            _AWAIT_PRODUCTION_KEY: player_id,
        }
        return new_state

    return _auto_resolve_free(_advance_window(new_state, player_id), CardContext(registry, grid))


def _advance_window(state: GameState, player_id: str) -> GameState:
    """Przesuwa kolejkę okna secondary (waliduje respondenta) i zamyka je po dopełnieniu.

    Łańcuch Perfect Synthesis (``CHAIN_KEY``): po zamknięciu okna otwiera się secondary następnej
    karty dla tego samego gracza."""
    window = state.pending_window
    context = dict(window.context) if window is not None else {}
    new_state = timing.respond_current(state, player_id)
    if timing.is_window_complete(new_state):
        new_state = timing.close_window(new_state)
        new_state.secondary_queue = {}  # nothing left to queue for this card (RULES.md 30.13)
        # Notify the cards that waited for the whole secondary window (PAX Galactic Crisis
        # Pact): the window is closed, no responder is pending any more.
        triggers.fire(
            new_state,
            GameEvent.FACTION_ABILITY_USED,
            Moment.AFTER,
            subject=player_id,
            ctx={"ability": SECONDARY_CLOSED, "player": player_id, **context},
        )
        chain = [int(i) for i in str(context.get(CHAIN_KEY, "")).split(",") if i]
        if chain and new_state.pending_window is None:
            begin_strategize_secondary(
                new_state, player_id, chain[0], then=chain[1:],
                from_reinforcements=context.get(TOKEN_FROM_KEY) == FROM_REINFORCEMENTS,
            )
    return new_state


def after_standalone_production(state: GameState) -> GameState:
    """Wznawia kartę strategii po zakończeniu produkcji standalone (grant zniknął).

    Wołane z warstwy API po ``production.skip_grant`` („Finish production"). Jeśli trwała
    produkcja z primary (Construction, krok ``production``) - przechodzi do kroku
    ``resume_step`` ze szkicu. Jeśli trwała produkcja z secondary (Warfare TE) - kończy
    odpowiedź respondenta i przesuwa kolejkę okna. W innych przypadkach nic nie robi.
    """
    grant = state.production_grant
    if grant is not None and grant.standalone:
        return state  # produkcja wciąż trwa
    pending = state.pending_strategy
    if pending is not None and pending.step == "production":
        new_state = state.clone()
        assert new_state.pending_strategy is not None
        resumed = new_state.pending_strategy
        resumed.step = str(resumed.draft.pop("resume_step", resumed.step))
        return new_state
    window = state.pending_window
    if (
        window is not None
        and window.window_type is WindowType.STRATEGY_SECONDARY
        and window.context.get(_AWAIT_PRODUCTION_KEY)
    ):
        responder = str(window.context[_AWAIT_PRODUCTION_KEY])
        new_state = state.clone()
        assert new_state.pending_window is not None
        context = dict(new_state.pending_window.context)
        context.pop(_AWAIT_PRODUCTION_KEY, None)
        new_state.pending_window.context = context
        # The queue reaches the next respondent now (30.1a): cannot-pay skips apply.
        return _skip_unpayable_at_head(_advance_window(new_state, responder))
    return state


def resume_after_limit_window(state: GameState) -> GameState:
    """Po zamknięciu okna limitu (FLEET_POOL / CAPACITY) wznawia secondary czekające na produkcję.

    Okno limitu otwiera się NAD oknem secondary (``suspended_window``, RULES.md 42.1), więc
    „Finish production” w trakcie usuwania nadwyżki nie widzi okna secondary. Po powrocie okna
    secondary z ``await_production`` i bez grantu respondent kończy odpowiedź (inaczej gra staje).
    """
    window = state.pending_window
    if window is None or window.window_type is not WindowType.STRATEGY_SECONDARY:
        return state
    return after_standalone_production(state)


def step_options(
    state: GameState,
    registry: StaticDataRegistry,
    player_id: str,
    grid: HexGrid | None = None,
) -> dict[str, Any] | None:
    """Dozwolone wybory dla UI gracza, który TERAZ musi odpowiedzieć (lub None).

    Zwraca opis bieżącego monitu: ``kind`` = ``primary`` (właściciel karty, krok z
    ``pending_strategy``) albo ``secondary`` (bieżący respondent okna), ``initiative``,
    ``step`` oraz ``options`` z modułu karty. Dane prywatne (np. podgląd agendy) karta
    zwraca wyłącznie dla ``player_id`` właściciela monitu — nigdy dla innych graczy.
    """
    ctx = CardContext(registry, grid)
    pending = state.pending_strategy
    if pending is not None and pending.owner_id == player_id:
        spec = _spec(pending.initiative)
        options = (
            spec.options(state, ctx, player_id, pending.step, pending.draft)
            if spec.options is not None
            else {}
        )
        return {
            "kind": "primary",
            "initiative": pending.initiative,
            "step": pending.step,
            # The step-offer baseline is bookkeeping of ``_finish_primary``, not a choice.
            "draft": {k: v for k, v in pending.draft.items() if k != _STEP_OFFER_BASELINE},
            "options": options,
        }
    window = state.pending_window
    if (
        window is not None
        and window.window_type is WindowType.STRATEGY_SECONDARY
        and window.current_responder == player_id
    ):
        initiative = int(window.context.get("initiative", 0))
        spec = _spec(initiative)
        options = spec.options(state, ctx, player_id, None, {}) if spec.options is not None else {}
        return {
            "kind": "secondary",
            "initiative": initiative,
            "step": None,
            "draft": {},
            "options": options,
            # Strategize (user decision 2026-11-28): "Don't follow" is not allowed.
            "pass_forbidden": secondary_pass_forbidden(state, player_id, registry, grid),
            # Other ways to pay the token (Jae Mir Kan - RULES.md 62.23).
            "token_alternatives": (
                command_tokens.secondary_token_alternatives(state, player_id)
                if spec.secondary_costs_token else []
            ),
        }
    return None


def queue_options(
    state: GameState,
    registry: StaticDataRegistry,
    player_id: str,
    grid: HexGrid | None = None,
) -> dict[str, Any] | None:
    """The secondary choices a player may queue now (RULES.md 30.13), or ``None``.

    Same shape as the ``secondary`` prompt of :func:`step_options` plus ``queued`` (the player's
    own queued decision or ``None``) and ``ahead`` (players answering before them). Options are
    computed on the current state; the decision is validated again when it is applied.
    """
    order = queue_order(state)
    if order is None:
        return None
    initiative, players = order
    if player_id not in players:
        return None
    spec = _spec(initiative)
    ctx = CardContext(registry, grid)
    options = spec.options(state, ctx, player_id, None, {}) if spec.options is not None else {}
    queued = state.secondary_queue.get(player_id)
    window = state.pending_window
    ahead: list[str] = []
    if state.pending_strategy is not None:
        ahead = players[: players.index(player_id)]
    elif window is not None and window.current_responder is not None:
        ahead = [window.current_responder, *players[: players.index(player_id)]]
    return {
        "kind": "secondary",
        "initiative": initiative,
        "step": None,
        "draft": {},
        "options": options,
        "queued": (
            {"execute": queued.execute, "payload": dict(queued.payload)}
            if queued is not None and queued.initiative == initiative
            else None
        ),
        "ahead": ahead,
        "cost": 1 if spec.secondary_costs_token else 0,
    }

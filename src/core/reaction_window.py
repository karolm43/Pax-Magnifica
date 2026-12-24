"""Reaction windows: engine auto-pass and the one close moment (RULES.md 54.11).

Shared by the protective pause (``core/reaction_pause.py``, 54.10) and the Sabotage window
(``core/card_hold.py``, 53.6). Nothing here may show that a player has, or lacks, a card:

* **Solo** (fewer than two human seats): no time limit. The window waits for the person and ends
  once everybody has passed.
* **Network**: every window draws ONE secret moment at which it closes (``closes_after``), from the
  engine's seed and the window key - never from hands, players or passes. Only ``seconds``, the
  longest possible time, is public; clients probe ``release`` and the server decides.
* **Auto-pass.** The engine knows the hands and passes for the players who cannot or do not want
  to react (``passed``, private). In network play such a pass never shortens the window: only the
  players' own clicks (``answered``, private) do, when every eligible person has clicked.
* **"More time"**: every eligible player, card or not, may once extend a network window by
  ``WAIT_EXTENSION_SECONDS``.

The module is pure: the caller passes ``now``; functions return a new state or mutate the clone
they are given (said in the docstrings).
"""

from __future__ import annotations

import hashlib
import secrets
from collections.abc import Iterable
from typing import Any, Protocol

from src.core import bot_seat, reaction_prefs
from src.core.components import ComponentCategory
from src.core.game_state import ControlType, GameState, WindowResult
from src.core.messages import UNKNOWN_PLAYER_MESSAGE
from src.core.registry import StaticDataRegistry

WAIT_EXTENSION_SECONDS = 10
# Network windows (user decision 2026-12-23): the shortest and the longest time a window may last.
MIN_SECONDS = 4.0
MAX_SECONDS = 20.0
COMBAT_MIN_SECONDS = 3.0
COMBAT_MAX_SECONDS = 10.0
# A network window that reopens after a play resolved in it (54.17, T-0906): the draw
# starts at 6 s instead of the floor above, same skew and maximum. Depends only on the
# public fact that the window reopened, never on hands or waiting plays.
REOPENED_MIN_SECONDS = 6.0


class TimedWindow(Protocol):
    """Wspólny kształt ``ReactionPause`` i ``HeldPlay`` (pola czasu i pasów)."""

    opened_at: float
    seconds: float
    eligible: list[str]
    passed: list[str]
    answered: list[str]
    extended_by: list[str]
    involved: list[str]
    closes_after: float | None


def unlimited(state: GameState) -> bool:
    """Fewer than two human seats: windows have no time limit (nobody's time to protect)."""
    return bot_seat.human_seat_count(state) < 2


def close_moment(state: GameState, key: str, *, reopened: bool = False) -> float:
    """When (s after opening) the network window ``key`` closes: secret, skewed early.

    Drawn from the seed, the window key and the public move counter only, so the hands cannot
    influence it and Undo or a replay gives the same window. No dice counter is used.
    ``reopened`` (54.17, T-0906) raises only the floor to ``REOPENED_MIN_SECONDS`` - the same
    public ``u`` with the same skew and maximum, so a reopened window lasts the same whether
    or not a play is waiting in it.
    """
    digest = hashlib.sha256(
        f"{state.rng_seed}|{key}|{state.situation_seq}".encode()
    ).digest()
    fraction = int.from_bytes(digest[:8], "big") / 2**64
    floor = REOPENED_MIN_SECONDS if reopened else None
    if state.active_combat is not None:
        low = floor if floor is not None else COMBAT_MIN_SECONDS
        moment = low + (COMBAT_MAX_SECONDS - low) * fraction**2.5
    else:
        low = floor if floor is not None else MIN_SECONDS
        moment = low + (MAX_SECONDS - low) * fraction**3
    return round(float(moment), 2)


def start_clock(
    state: GameState, window: TimedWindow, key: str, *, reopened: bool = False
) -> None:
    """Sets the times of a window that has just opened (MUTATES ``state`` and ``window``)."""
    window.seconds = COMBAT_MAX_SECONDS if state.active_combat is not None else MAX_SECONDS
    window.closes_after = None
    if unlimited(state):
        return
    if state.rng_seed == 0:
        state.rng_seed = secrets.randbelow(2**31 - 1) + 1  # lazy seed, as ``dice.next_rng``
    window.closes_after = close_moment(state, key, reopened=reopened)


def ends_at(state: GameState, window: TimedWindow) -> float | None:
    """Server time at which the window ends by itself; ``None`` = it waits for a person."""
    if unlimited(state):
        if all_passed(window):
            return float(window.opened_at)
        if any(pid not in window.passed for pid in _people(state, window)):
            return None
        # Only bots are still to answer: the longest time is a safety net against a stall.
        return window.opened_at + float(window.seconds)
    # ``None`` in network play: a window of an older save, or a projected view.
    limit = window.seconds if window.closes_after is None else window.closes_after
    return window.opened_at + float(limit)


def expired(state: GameState, window: TimedWindow, now: float) -> bool:
    """Has the window's time run out?"""
    end = ends_at(state, window)
    return end is not None and now >= end


def _people(state: GameState, window: TimedWindow) -> list[str]:
    """Eligible human seats."""
    return [
        pid
        for pid in window.eligible
        if pid in state.players and state.players[pid].control_type is ControlType.HUMAN
    ]


def has_playable_reaction(
    state: GameState,
    registry: StaticDataRegistry,
    player_id: str,
    skip_moments: frozenset[str] = frozenset(),
) -> bool:
    """Czy gracz może TERAZ zareagować (prywatne - tylko dla silnika): karta reakcji z ręki,
    notka-reakcja z ręki albo komponent frakcji z oknem użycia (Quash, Instinct Training -
    RULES.md 62.9).

    ``skip_moments``: momenty, na które gracz z góry spasował („No whens” / „No afters”, 54.12) -
    karta pasująca WYŁĄCZNIE do okien z tymi momentami się nie liczy.
    """
    # lokalnie: moduły kart i komponentów importują moduły okien
    from src.core import action_cards, promissory_play, reaction_cards

    prefs = state.players[player_id].private.reaction_prefs

    def card_counts(card_id: str) -> bool:
        if not skip_moments:
            return True
        windows = reaction_cards.matching_windows(state, registry, player_id, card_id)
        return any(w.moment.value not in skip_moments for w in windows)

    def note_counts(template: str) -> bool:
        if not skip_moments:
            return True
        moments = promissory_play.reaction_moments(registry, template)
        return any(m not in skip_moments for m in moments)

    # Wyciszone karty (54.12) nie liczą się jako „ma kartę” - auto-pas jak bez karty.
    if any(
        entry["reaction"] and entry["playable"]
        and not reaction_prefs.is_card_muted(
            prefs, card_name(registry, ComponentCategory.ACTION_CARD, entry["card_id"])
        )
        and card_counts(entry["card_id"])
        for entry in action_cards.playability(state, registry, player_id)
    ):
        return True
    # ⚠️ ZAŁOŻENIE (54.12 d): komponent frakcji z oknem użycia liczy się mimo połowicznej
    # deklaracji (moment komponentu nie jest tu znany) - gracz zostanie zapytany.
    if window_component_users(state, registry, [player_id], respect_mutes=True):
        return True
    return any(
        row["reaction"] and row["playable"]
        and not reaction_prefs.is_card_muted(
            prefs, card_name(registry, ComponentCategory.PROMISSORY_NOTE, row["template"])
        )
        and note_counts(row["template"])
        for row in promissory_play.playability(state, registry, player_id)
    )


def card_name(registry: StaticDataRegistry, category: ComponentCategory, card_id: str) -> str:
    """Nazwa karty z assetów (klucz wyciszenia - wszystkie kopie, np. ``sabo1``..``sabo4``)."""
    card = registry.catalog.get(category, card_id)
    return (card.name if card is not None else None) or card_id


def window_component_users(
    state: GameState,
    registry: StaticDataRegistry,
    player_ids: Iterable[str],
    *,
    respect_mutes: bool = False,
) -> list[str]:
    """Gracze z komponentem frakcji, którego mogą użyć TERAZ w chwilowym oknie (jawne: zdolność,
    technologia, żetony; bez okien trwających całą fazę - ``standing``).

    ``respect_mutes``: pomija komponenty/agentów wyciszonych przez gracza (54.12). Wyciszenia są
    PRYWATNE, więc tylko auto-pas silnika ich używa - lista uprawnionych (jawna) zostaje pełna.
    """
    from src.core import faction_components  # lokalnie: importuje moduły okien

    ids = list(player_ids)
    users = {
        row["player_id"]
        for row in faction_components.available_now(state, registry, ids)
        if not row["standing"]
        and not (
            respect_mutes
            and reaction_prefs.is_component_muted(
                state,
                row["player_id"],
                faction_components.effect_key(row["kind"], row["component_id"]),
            )
        )
    }
    return [pid for pid in ids if pid in users]


def skips_automatically(
    state: GameState,
    player_id: str,
    category: str | None = None,
    involved: Iterable[str] | None = None,
) -> bool:
    """Passive bot (no reaction AI yet), „Skip all reactions”, pas w kategorii okna albo okno,
    które gracza nie dotyczy przy „only when it concerns me” (RULES.md 54.11-54.12).

    An autonomous bot seat is NOT passed here: it answers its reaction windows itself
    (RULES.md 65.9). A seat with nothing playable is still passed at once by ``auto_passers``.
    """
    player = state.players.get(player_id)
    if player is None:
        return True
    if bot_seat.engine_decides(player) or player.private.auto_pass_reactions:
        return True
    if reaction_prefs.declares_pass(state, player_id, category):
        return True
    return involved is not None and reaction_prefs.skips_uninvolved(state, player_id, involved)


def _waiting_owner_exempt(
    state: GameState, player_id: str, category: str | None, window_key: str | None
) -> bool:
    """A human owner of a waiting play for ``window_key`` is asked again when it reopens (54.17).

    Exempt from the engine's auto-pass (no other card, "only when involved", ...) except by
    their OWN declared pass in this category or "Skip all reactions" - either means Keep.
    Bots keep today's behaviour (an autonomous bot answers, a passive one is passed).
    Whether somebody is exempt is private like every auto-pass reason.
    """
    if window_key is None:
        return False
    player = state.players.get(player_id)
    if player is None or player.control_type is not ControlType.HUMAN:
        return False
    if player.private.auto_pass_reactions or reaction_prefs.declares_pass(
        state, player_id, category
    ):
        return False
    return any(
        q.player_id == player_id and q.window_key == window_key for q in state.queued_plays
    )


def auto_passers(
    state: GameState,
    registry: StaticDataRegistry,
    eligible: Iterable[str],
    *,
    category: str | None = None,
    involved: Iterable[str] | None = None,
    window_key: str | None = None,
) -> list[str]:
    """Uprawnieni, za których silnik pasuje od razu (stan z JUŻ otwartym oknem).

    Kolejność jak w ``eligible``. Wynik zależy od treści rąk, dlatego trafia wyłącznie do
    prywatnej listy pasów - na zewnątrz okno wygląda identycznie (:func:`close_moment`).
    ``window_key`` (a reopening protective pause, 54.17/T-0906): a human owner of a play
    still waiting for that window is not auto-passed - see :func:`_waiting_owner_exempt`.
    """
    concerned = list(involved) if involved is not None else None
    return [
        pid
        for pid in eligible
        if not _waiting_owner_exempt(state, pid, category, window_key)
        and (
            skips_automatically(state, pid, category, concerned)
            or not has_playable_reaction(
                state, registry, pid, reaction_prefs.skipped_moments(state, pid, category)
            )
        )
    ]


def all_passed(window: TimedWindow) -> bool:
    """Czy wszyscy uprawnieni spasowali (ręcznie albo auto-pasem)."""
    return set(window.eligible) <= set(window.passed)


def only_passive_bots(state: GameState, eligible: Iterable[str]) -> bool:
    """No eligible person and no autonomous bot: nobody left who could answer (public only)."""
    return not any(
        (pid in state.players and state.players[pid].control_type is ControlType.HUMAN)
        or bot_seat.autonomous(state.players.get(pid))
        for pid in eligible
    )


def _shorten_to_floor(window: TimedWindow) -> None:
    """Bring the close to the shortest time any window lasts (MUTATES)."""
    limit = window.seconds if window.closes_after is None else window.closes_after
    window.closes_after = min(float(limit), COMBAT_MIN_SECONDS)


def settles_now(state: GameState, window: TimedWindow) -> bool:
    """Should the window close at once, before its time (MUTATES ``window``)?

    Solo: everybody has passed. Network: every eligible person clicked Pass themselves; an engine
    pass does not count, because an early close would then say something about the hands. When an
    autonomous bot is asked too, its own answer is not awaited either (the delay would tell that
    it held a card): the clicks only bring the close forward to the shortest time any window lasts.
    With no eligible person at all, passive bots never react (public), so their window closes at
    once; an autonomous bot among them keeps only the floor.
    """
    if unlimited(state):
        return all_passed(window)
    people = _people(state, window)
    if not people:
        if only_passive_bots(state, window.eligible):
            return True
        _shorten_to_floor(window)
        return False
    if not set(people) <= set(window.answered):
        return False
    if not any(bot_seat.autonomous(state.players.get(pid)) for pid in window.eligible):
        return True
    _shorten_to_floor(window)
    return False


def restore_close_moment(
    state: GameState, window: TimedWindow, key: str, *, reopened: bool
) -> None:
    """Bring back the window's own secret close moment after a take back (54.11/54.17, T-0906).

    ``_shorten_to_floor`` may have pulled the close to the 3 s floor while everybody had
    answered (an autonomous bot still asked). When a take back makes a person undecided
    again, that floor no longer applies: the moment is the window's own draw - the same
    ``close_moment`` inputs (seed, key, public ``situation_seq``) - plus every "More time"
    extension already granted. MUTATES ``window``; a no-op without a clock or when the
    restored moment is not later than the current one.
    """
    if unlimited(state) or window.closes_after is None:
        return
    restored = close_moment(state, key, reopened=reopened) + WAIT_EXTENSION_SECONDS * len(
        window.extended_by
    )
    if restored > float(window.closes_after):
        window.closes_after = restored


def answer(window: TimedWindow, player_id: str) -> None:
    """Records the player's OWN pass (MUTATES), also when the engine had already passed for them."""
    if player_id not in window.passed:
        window.passed = [*window.passed, player_id]
    if player_id not in window.answered:
        window.answered = [*window.answered, player_id]


def note_pause_played(state: GameState, player_id: str) -> None:
    """Marks ``player_id`` as having played a card while the reaction pause is open (T-0333).

    Called by the central card-play entry points (`action_cards.play_action_card`,
    `promissory_play.play`, `faction_components._use_in_window`) on their successful result
    state. The mark lives only on the pause object, so a play in an earlier window never
    affects a later one, and nothing is published while the window is open (the pause
    projection redacts it like ``passed``). At the settled close, ``record_pause_passed``
    excludes marked players whether their pass was recorded before or after the play.
    Queued plays do NOT mark here (T-0353): queueing is indistinguishable from a pass, and
    only the actual resolution names the play.
    """
    pause = state.reaction_pause
    if pause is None or player_id not in pause.eligible:
        return
    if player_id not in pause.played:
        pause.played = [*pause.played, player_id]


def record_pause_passed(
    state: GameState,
    *,
    label: str,
    eligible: Iterable[str],
    played: Iterable[str] = (),
) -> None:
    """Records a settled reaction-pause close for the Activity feed (T-0333; MUTATES ``state``).

    Called exactly once per pause, at the moment its close sites drop the pause (answered by
    everybody, expiry/release, or the window passing in ``reaction_pause.sync``). The entry
    rides ``ability_notes`` like the T-0268 lapsed notes:
    public from the close on, sequenced so ``core.activity`` reads it once, in the closing
    commit. It names every eligible player who did not play in ``pause.label``'s window -
    ``eligible`` minus ``played`` (marked by :func:`note_pause_played`): their play already
    has its own feed entry.

    Membership never depends on ``passed`` (T-0346): a timeout and a window passing count as
    a pass for every eligible non-player, exactly like a manual pass or an engine auto-pass.
    Reading membership off the private ``passed`` list would omit precisely the players who
    held a playable card and never answered - publishing that would leak hand contents. The
    private ``passed`` list is untouched.

    Published order is the pause's ``eligible`` (seating) order, NEVER ``passed`` order:
    ``passed`` lists engine auto-passers first (written at window open) and manual passes
    appended later, so its order encodes how each pass arose — publishing it would let an
    observer infer who held a playable reaction (T-0333 attempt 3).
    """
    played_set = set(played)
    passers = [pid for pid in eligible if pid not in played_set]
    if not passers:
        return
    state.ability_note_seq += 1
    entry: dict[str, Any] = {
        "seq": str(state.ability_note_seq),
        "player": passers[0],
        "component": "reactions:passed",
        "detail": label,
        "reactions_passed": True,
        "label": label,
        "passed": passers,
    }
    # Cap mirrors ``ability_notes._KEEP`` (30): duplicated here rather than importing the
    # private constant — the notes list shape is the shared seq-watermark mechanism anyway.
    state.ability_notes = [*state.ability_notes[-29:], entry]


def record_window_result(
    state: GameState,
    *,
    kind: str,
    label: str | None = None,
    card_id: str | None = None,
    played_by: Iterable[str] = (),
    cancelled: bool | None = None,
    window_key: str | None = None,
) -> None:
    """Writes the public outcome of a closed reaction window (T-0886; MUTATES).

    The ONE writer for every close site (pause sync/answer/release, the
    settled close here, Sabotage resolve/cancel): one close, one ``seq``
    step. ``played_by`` names only public plays of that window - direct
    plays and, later in the closing commit, queued plays that actually
    resolved (``queued_plays`` amends); a queued play returned unplayed is
    never named (54.17). A window that opened and settled inside the same
    step (``reaction_pause.sync``'s ``settles_now`` branch) records NO
    result - nobody ever saw it.
    """
    players = [pid for pid in played_by if pid in state.players]
    state.window_result_seq += 1
    state.window_result = WindowResult(
        seq=state.window_result_seq,
        kind=kind,
        window_key=window_key,
        label=label,
        card_id=card_id,
        played_by=players,
        cancelled=cancelled,
    )


def ask_for_time(state: GameState, window: TimedWindow, player_id: str) -> None:
    """"More time": extends the window by ``WAIT_EXTENSION_SECONDS`` (MUTATES a window on a clone).

    Raises:
        ValueError: The window has no time limit, or the player is not eligible or already asked.
    """
    if unlimited(state):
        raise ValueError("This window has no time limit.")
    if player_id not in window.eligible:
        raise ValueError(f"{player_id} is not asked to react in this window.")
    if player_id in window.extended_by:
        raise ValueError("You already asked for more time in this window.")
    window.extended_by = [*window.extended_by, player_id]
    window.seconds = float(window.seconds) + WAIT_EXTENSION_SECONDS
    if window.closes_after is not None:
        window.closes_after = float(window.closes_after) + WAIT_EXTENSION_SECONDS


def set_auto_pass(state: GameState, player_id: str, enabled: bool) -> GameState:
    """Gracz włącza/wyłącza „Skip all reactions” (nowy stan).

    Włączenie w trakcie okna pasuje od razu w trwających oknach; wyłączenie nie cofa pasu.

    Raises:
        ValueError: Nieznany gracz.
    """
    if player_id not in state.players:
        raise ValueError(UNKNOWN_PLAYER_MESSAGE)
    new_state = state.clone()
    new_state.players[player_id].private.auto_pass_reactions = bool(enabled)
    pass_open_windows(new_state, player_id)
    return new_state


def pass_open_windows(
    state: GameState, player_id: str, registry: StaticDataRegistry | None = None
) -> None:
    """Po zmianie preferencji: pasuje za gracza w trwających oknach, które teraz pomija (MUTUJE).

    Odwołanie nie cofa pasu (54.11). Z ``registry`` uwzględnia też deklaracje połowiczne
    („No whens”, gdy gracz ma tylko karty „when” = pas). Zamknięcie okien robi
    :func:`settle_answered` (potrzebuje rejestru do rozstrzygnięcia karty).
    """
    pause = state.reaction_pause
    if pause is not None and player_id in pause.eligible and player_id not in pause.passed:
        category = reaction_prefs.category_of_event(pause.event)
        skip = reaction_prefs.skipped_moments(state, player_id, category)
        if skips_automatically(state, player_id, category, pause.involved) or (
            registry is not None
            and bool(skip)
            and not has_playable_reaction(state, registry, player_id, skip)
        ):
            pause.passed = [*pause.passed, player_id]
    held = state.held_play
    if held is not None and player_id in held.eligible and player_id not in held.passed:
        if skips_automatically(state, player_id, reaction_prefs.SABOTAGE, held.involved):
            held.passed = [*held.passed, player_id]


def settle_answered(
    state: GameState, registry: StaticDataRegistry, *, record_hold: bool = True
) -> GameState:
    """Closes the open windows that need not wait any longer (new state): :func:`settles_now`.

    A pause simply goes away; a waiting card (Sabotage window) resolves at once.
    """
    from src.core import card_hold  # local: card_hold imports this module

    result = state.clone()
    pause = result.reaction_pause
    if pause is not None and settles_now(result, pause):
        record_pause_passed(
            result, label=pause.label, eligible=pause.eligible, played=pause.played,
        )
        record_window_result(
            result, kind="pause", label=pause.label,
            played_by=pause.played, window_key=pause.key,
        )
        result.reaction_pause = None
    held = result.held_play
    if held is not None and settles_now(result, held):
        result = card_hold.resolve(result, registry, record_result=record_hold)
    return result

"""Undo gracza (RULES.md 44.7): cofnięcie WŁASNEGO ostatniego kroku, nie tylko przez hosta.

Host ma pełne Undo/Redo historii (God-Mode). Gracz cofa wyłącznie swój ostatni krok, po jednym,
i tylko dopóki cofnięcie niczego nie zdradza ani nie odbiera innym:

* krok wykonało żądanie TEGO gracza (``author`` migawki; bot / host / operacja techniczna = nie);
* od tamtej chwili nie działał nikt inny (każdy cudzy krok zamyka drogę wstecz);
* krok jest odwracalny jak przy hold-rewind (``hold_rewind.is_irreversible_step``): bez rzutu
  kośćmi, dobrania / tasowania talii, dobrania karty do ręki, zmiany fazy lub rundy, zagrania karty
  akcji, okna hold-play;
* tura nie przeszła na innego gracza (koniec tury, pas, wybór karty strategii...);
* krok nie zmienił stanu innego gracza (transakcja, przejęcie jego planety, zniszczenie jego
  jednostek...) - tego gracz nie cofa sam;
* krok nie otworzył pauzy ochronnej ani nie trafił w trwającą (inni mogą właśnie reagować).

Solo (``bot_seat.person_seat_count(state) < 2`` — a covered seat still counts as a person,
RULES 65.10; user decision 2026-12-23): one Undo returns to
the state before the player's own last step and takes back the bot moves and the end of the turn
that came after it. The first dice roll, draw, played card, phase change or still-open pause on
the way stops it - the anti-cheat stops of hold-rewind do not loosen. In network play only the
player's own steps count, as before, but a protective window that opened and closed without a
play no longer blocks (``hold_rewind.empty_closed_pause_steps``): inside such a window only
pause bookkeeping (pass / wait / release) is crossed - anyone's, including the player's own
pass - with every anti-cheat check kept, and Undo never restores a state with an open pause.

Cofnięcie = nowa migawka będąca kopią stanu sprzed kroku (``replace_state(branch_from=...)``),
z zegarem szachowym z teraźniejszości (czas rzeczywisty minął). Migawki cofnięcia
(``UNDO_LABEL_PREFIX``) są przezroczyste: kolejne Undo sięga do kroku przed nimi, więc gracz może
cofać się krok po kroku przez całą swoją serię odwracalnych kroków w tej turze.
Steps of older games labelled ``reaction-settings:presence`` ("I'm back" bookkeeping, removed
2026-12-23) are transparent too, whoever wrote them: they recorded no game step, so another
player's click does not close the way back.

Moduł jest CZYSTY: dostaje łańcuch ``(seq, label, author, stan)`` od najstarszej do bieżącej.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from src.core import bot_seat, hold_rewind, settle_labels
from src.core.game_state import GameState
from src.core.messages import UNKNOWN_PLAYER_MESSAGE

UNDO_LABEL_PREFIX = "player-undo"
# Bookkeeping snapshots of older games (removed with the AFK machinery, 54.12 e): skipped when
# reading a chain that still contains them, so an old history undoes correctly.
_LEGACY_PRESENCE_LABEL = "reaction-settings:presence"
CHAIN_LIMIT = 24  # ile migawek czytamy (seria cofnięć + krok do cofnięcia z zapasem)
SOLO_CHAIN_LIMIT = 64  # solo: sięgamy wstecz przez tury botów do własnego ostatniego kroku
# Steps a solo Undo may never cross: a god-mode patch, a history replace or an earlier
# hold-rewind is never a bot's ordinary move.
_HARD_BLOCKED_PREFIXES = (
    "initial",
    "game:new",
    "setup",
    "god-mode",
    "replace",
    "hold-rewind",
)
# Steps the player never undoes as their own last step. Derived from the hard list on purpose:
# deliberate additions are the pause's own bookkeeping (pass / release commits are nobody's game
# move) and chess-clock commits. NOT blocked, deliberately:
# * ``clock:`` as an intervening solo step - a clock-only commit changes no game state and the
#   restored clock comes from the present anyway, so Undo may cross it (the hard list above);
# * ``reaction-settings:`` (auto-pass toggles, reaction prefs) - the player's own settings step
#   stays undoable as before, and a bot's settings step may be crossed solo; the legacy
#   ``reaction-settings:presence`` snapshot is skipped separately, whoever wrote it;
# * ``reaction-wait`` ("more time") - needs no entry: it only exists inside a window, where it is
#   skipped (closed empty, below) or the window itself blocks (still open, or a play in it).
_BLOCKED_PREFIXES = (*_HARD_BLOCKED_PREFIXES, "reaction-pause", "clock:")
# Real pause bookkeeping labels (pass commits also carry queued plays, see settle_labels):
# skipped inside a window that closed empty, whoever wrote them - the player's own included.
_PAUSE_BOOKKEEPING_PREFIXES = ("reaction-pause:pass:", "reaction-pause:release", "reaction-wait")


def _is_pause_bookkeeping(label: str) -> bool:
    return label.startswith(_PAUSE_BOOKKEEPING_PREFIXES)


@dataclass(frozen=True)
class Step:
    """Migawka historii z autorem kroku, który do niej doprowadził."""

    seq: int
    label: str
    author: str | None
    state: GameState


@dataclass(frozen=True)
class UndoTarget:
    """Wynik oceny: do której migawki wolno się cofnąć (``seq``) albo dlaczego nie."""

    seq: int | None
    label: str | None = None  # etykieta cofanego kroku
    undone_seq: int | None = None  # numer cofanego kroku (opis z feedu Activity)
    reason: str | None = None
    bot_moves: int = 0  # solo: bot steps taken back together with the player's own step


def undo_allowed(state: GameState, player_id: str, is_host_seat: bool) -> str | None:
    """Per-game undo policy (R44.7): refusal reason for ``player_id``, or ``None`` if allowed.

    The single central point for the policy: ``everyone`` allows every seat, ``host`` only the
    host's own seat, ``off`` nobody. The host's full-history undo (``/undo``) is not governed
    here. ``player_id`` is part of the decision's context (and future policies); today only
    ``is_host_seat`` distinguishes players.
    """
    if state.undo_policy == "off":
        return "Undo is turned off in this game"
    if state.undo_policy == "host" and not is_host_seat:
        return "Undo is limited to the host in this game"
    return None


def batch_tag(label: str) -> str | None:
    """Flight-plan tag of a move snapshot (``tactical:move:<from>:b<n>``), else ``None``."""
    parts = label.split(":")
    if parts[:2] != ["tactical", "move"] or len(parts) < 4 or not parts[3].startswith("b"):
        return None
    return parts[3]


def _others_changed(prev: GameState, nxt: GameState, player_id: str) -> bool:
    ids = (set(prev.players) | set(nxt.players)) - {player_id}
    for pid in ids:
        before, after = prev.players.get(pid), nxt.players.get(pid)
        if before is None or after is None or before.model_dump() != after.model_dump():
            return True
    return False


def step_block_reason(
    prev: GameState,
    step: Step,
    player_id: str,
    *,
    solo: bool = False,
    pause_transparent: bool = False,
) -> str | None:
    """Dlaczego gracz NIE może cofnąć kroku ``prev -> step`` (``None`` = może).

    ``solo`` (one human seat): the turn passing and other (bot) players being affected no longer
    block - there is nobody else's game to protect; the anti-cheat stops stay.
    ``pause_transparent``: the step belongs to a protective window that closed without a play in
    this chain (``hold_rewind.empty_closed_pause_steps``), so the pause aspect does not block.
    """
    nxt = step.state
    if step.label.startswith(_BLOCKED_PREFIXES):
        return "The last change was not one of your moves"
    if step.author != player_id:
        return "Another player has acted since"
    reason = hold_rewind.is_irreversible_step(prev, nxt)
    if reason is not None and not (pause_transparent and reason == hold_rewind.PAUSE_REASON):
        return reason
    if not solo:
        if prev.active_player_id != nxt.active_player_id:
            return "The turn has passed to another player"
        if _others_changed(prev, nxt, player_id):
            return "It affected another player"
    if not pause_transparent and (
        nxt.reaction_pause is not None or prev.reaction_pause != nxt.reaction_pause
    ):
        return "Other players may be reacting to it"
    return None


def _is_bot_seat(state: GameState, player_id: str | None) -> bool:
    player = state.players.get(player_id) if player_id is not None else None
    return bot_seat.is_bot_seat(player)


def _own_step(step: Step, player_id: str) -> bool:
    """Did ``player_id`` make this step AS THE PERSON (RULES 65.10)?

    Judged by the state AT that step: the covering bot's steps carry the person's author but
    the step's own state shows the seat covered (a BOT), so they are never the person's own.
    """
    if step.author != player_id:
        return False
    return not bot_seat.covered(step.state.players.get(player_id))


def _solo_crossing_reason(prev: GameState, step: Step) -> str | None:
    """Why a solo Undo may NOT cross this intervening step (``None`` = it may).

    Crossable: ordinary bot moves and system/settle steps (author ``None``) that are clean under
    ``hold_rewind.is_irreversible_step``. Hard-blocked labels (god-mode, replace, hold-rewind,
    setup) never cross; a step by anyone who was not a bot seat AT THAT STEP is another
    player's step (a human step of p2 before p2's cover never becomes a bot step).
    """
    if step.label.startswith(_HARD_BLOCKED_PREFIXES):
        return "The last change was not one of your moves"
    if step.author is not None and not _is_bot_seat(step.state, step.author):
        return "Another player has acted since"
    return hold_rewind.is_irreversible_step(prev, step.state)


def undo_target(
    chain: Sequence[Step], player_id: str, *, history_truncated: bool = False
) -> UndoTarget:
    """Ocena Undo gracza: migawka sprzed jego ostatniego (nie-cofnięciowego) kroku albo powód.

    Migawki cofnięć (``UNDO_LABEL_PREFIX``) tego gracza są przezroczyste - liczy się krok przed
    nimi. Cofnięcie cudzego Undo nie wchodzi w grę (autor inny = cudzy krok). Steps of a
    protective window that closed without a play are transparent in both modes — but only the
    pause clause is lifted: every crossed step still goes through
    ``hold_rewind.is_irreversible_step`` (dice, draws, reveals, phase change, plays), and in
    network play only pause bookkeeping (pass / wait / release, anyone's) is skipped.
    Solo, bot moves and the end of the turn after the player's step are taken back with it
    (counted in ``bot_moves``, public from the Activity feed). ``history_truncated`` says the
    reader only loaded the newest steps, so running out of chain means "too far back", not
    "nothing of yours".
    """
    if not chain:
        return UndoTarget(None, reason="There is no history")
    current = chain[-1].state
    if player_id not in current.players:
        return UndoTarget(None, reason=UNKNOWN_PLAYER_MESSAGE)
    if current.held_play is not None:
        return UndoTarget(None, reason="A played card is waiting for a response")
    if current.reaction_pause is not None:
        return UndoTarget(None, reason="Other players may be reacting")
    solo = bot_seat.person_seat_count(current) < 2
    segment_cache: dict[int, bool] = {}

    def segment_empty_at(snapshot_index: int) -> bool:
        """Whether the pause segment holding this snapshot closed empty (lazy, cached)."""
        if chain[snapshot_index].state.reaction_pause is None:
            return False
        first, last, closed = hold_rewind.pause_segment_bounds(
            lambda i: chain[i].state, snapshot_index, len(chain)
        )
        if not closed:
            return False
        if first not in segment_cache:
            segment_cache[first] = not hold_rewind.pause_segment_played(
                lambda i: chain[i].state, first, last
            )
        return segment_cache[first]

    bot_moves = 0
    index = len(chain) - 1
    anchor: int | None = None
    while index > 0:
        step = chain[index]
        if step.label == _LEGACY_PRESENCE_LABEL:
            index -= 1
            continue
        if step.label.startswith(UNDO_LABEL_PREFIX):
            if step.author != player_id:
                return UndoTarget(None, reason="Another player has acted since")
            index -= 1
            continue
        if step.label.startswith(
            (settle_labels.SEAT_COVERED_PREFIX, settle_labels.SEAT_RETURNED_PREFIX)
        ):
            # Connection bookkeeping (65.10): another seat's cover/return blocks nobody. My
            # OWN return is a wall — the steps before it were played by a bot, not by me.
            if step.label == settle_labels.seat_returned_label(player_id):
                return UndoTarget(None, reason=settle_labels.SEAT_RETURN_WALL_REASON)
            index -= 1
            continue
        if segment_empty_at(index - 1):
            # Inside a window that closed without a play. Only the pause clause lifts:
            # every anti-cheat stop of this step still blocks (a settle can resume a combat
            # or auto-advance the phase inside the closing commit).
            reason = hold_rewind.is_irreversible_step(chain[index - 1].state, step.state)
            if reason is not None and reason != hold_rewind.PAUSE_REASON:
                return UndoTarget(None, reason=reason)
            if _own_step(step, player_id):
                if not _is_pause_bookkeeping(step.label):
                    anchor = index  # own real step inside the window: the anchor
                    break
                # Own pass / "more time" / release in a window that closed EMPTY is skipped
                # like the others' (decision, attempt 3): alone against bots you close every
                # window with Pass, and a timer release is written by whichever browser polled
                # first. The anti-cheat check above already ran for this step, and the
                # target-state guard below keeps Undo from ever restoring an open pause.
                index -= 1
                continue
            if step.label.startswith(_HARD_BLOCKED_PREFIXES):
                return UndoTarget(None, reason="The last change was not one of your moves")
            if not solo:
                if not _is_pause_bookkeeping(step.label):
                    return UndoTarget(None, reason="Another player has acted since")
                index -= 1
                continue
            if step.author is not None and not _is_bot_seat(step.state, step.author):
                return UndoTarget(None, reason="Another player has acted since")
            if _is_bot_seat(step.state, step.author) and not _is_pause_bookkeeping(step.label):
                bot_moves += 1
            index -= 1
            continue
        if _own_step(step, player_id):
            anchor = index
            break
        if step.author == player_id:
            # My own covering bot made this step (author = me, state at the step = covered).
            if not solo:
                return UndoTarget(None, reason="A bot is playing your seat")
        elif not solo:
            return UndoTarget(None, reason="Another player has acted since")
        reason = _solo_crossing_reason(chain[index - 1].state, step)
        if reason is not None:
            return UndoTarget(None, reason=reason)
        if _is_bot_seat(step.state, step.author):
            bot_moves += 1
        index -= 1
    if anchor is None:
        reason = (
            "Your last step is too far back to undo"
            if history_truncated
            else "Nothing of yours to undo"
        )
        return UndoTarget(None, reason=reason)
    index = anchor
    # A flight plan (RULES.md 32.4) is one declaration committed as several leg snapshots
    # sharing a batch tag - undo it as a whole: step back to the snapshot before its first leg.
    tag = batch_tag(chain[index].label)
    first = index
    while (
        tag is not None
        and first > 1
        and batch_tag(chain[first - 1].label) == tag
        and chain[first - 1].author == chain[index].author
    ):
        first -= 1
    step, prev = chain[index], chain[first - 1]
    pause_transparent = segment_empty_at(first - 1) or segment_empty_at(first)
    reason = step_block_reason(
        prev.state, step, player_id, solo=solo, pause_transparent=pause_transparent
    )
    if reason is not None:
        return UndoTarget(None, label=step.label, undone_seq=step.seq, reason=reason)
    if prev.state.reaction_pause is not None:
        # Never restore a state with an open pause: rewinding into a live window would
        # resurrect it (its close already happened and may have been answered).
        return UndoTarget(
            None, label=step.label, undone_seq=step.seq,
            reason="Other players may be reacting",
        )
    return UndoTarget(prev.seq, label=step.label, undone_seq=step.seq, bot_moves=bot_moves)


def undo(
    chain: Sequence[Step], player_id: str, *, history_truncated: bool = False
) -> tuple[GameState, int, str]:
    """Stan po cofnięciu, migawka ``branch_from`` i etykieta zatwierdzenia.

    Raises:
        ValueError: Cofnięcie niedozwolone (powód w komunikacie).
    """
    target = undo_target(chain, player_id, history_truncated=history_truncated)
    if target.seq is None:
        raise ValueError(f"You cannot undo: {target.reason}.")
    restored = None
    for index in range(len(chain) - 1, -1, -1):  # backwards: lazy chains stay cheap
        if chain[index].seq == target.seq:
            restored = chain[index].state.clone()
            break
    assert restored is not None  # the target came from this chain
    restored.clock = chain[-1].state.clock.model_copy(deep=True)
    # RULES 65.10: the cover belongs to the connection, not the history — rewinding across a
    # cover (or a return) must neither bring it back nor remove it.
    bot_seat.preserve_covers(restored, chain[-1].state)
    label = f"{UNDO_LABEL_PREFIX}:{player_id}:{target.label}"
    return restored, target.seq, label

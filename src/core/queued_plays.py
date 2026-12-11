"""Plays submitted during a protective pause resolve after it, in the rules' order (RULES.md 54.17).

During a protective reaction pause (``core/reaction_pause.py``) every matching play - action
card, promissory note, faction component used in the window - is validated exactly as today and
then QUEUED privately instead of resolving at once (the card stays in the owner's hand, reserved,
so it cannot be used elsewhere meanwhile). When the pause ends, :func:`drain` (called by
``step_settle._apply_rules``) resolves queued plays through the normal play path - action cards
still go through the Sabotage hold (``core/card_hold.py``) - dropping each window's key from
``reaction_pause_seen`` so ``sync`` can re-open its pause. Draining stops as soon as a pause or
hold actually stands open (everyone reacts before the next resolution); when ``sync`` opens
nothing (quick-close/no eligible), the next play resolves in the same settle so no queued play
is ever bypassed by the step its pause protected. Ordering (``R_abilities.md``): oldest window
first, then all WHEN plays before all AFTER plays, then ``triggers.resolution_order`` within
one moment, interleaved one per player per pass (per-player ordinals tracked on the state; see
:func:`_advance_chain`). At most one pending queued play per player (user decision 2026-12-11):
a second play in the same pause is refused - the card stays in hand and its owner gets a
private notice.

A queued play that is no longer legal when its turn comes returns to hand with a private notice;
when the window itself is gone, the rest of that window's queue returns the same way. Plays
outside a protective pause are unchanged.
"""

from __future__ import annotations

from typing import Any

from src.core.game_events import GameEvent, Moment
from src.core.game_state import GameState, PrePassNotice, QueuedPlay
from src.core.registry import StaticDataRegistry

ACTION_CARD = "action_card"
PROMISSORY = "promissory"
COMPONENT = "component"

# Moment priority inside one pause (R_abilities: "when" before "after"). START/BEFORE share a
# tier: in the grouped combat round-start pause they are one window whose members differ only
# by the point they answer, so phase order decides among them.
_MOMENT_RANK = {"when": 0, "before": 1, "start": 1, "after": 2, "end": 2}
_NOTICES_KEPT = 4  # mirrors ``reaction_prefs`` (the panel shows the last few)


def pending_for(state: GameState, player_id: str) -> QueuedPlay | None:
    """The player's pending queued play, if any (at most one, RULES.md 54.17)."""
    return next((q for q in state.queued_plays if q.player_id == player_id), None)


def reserved_ids(state: GameState, player_id: str, kind: str) -> set[str]:
    """Ids of ``player_id``'s cards/notes/components reserved by a pending queued play.

    Reserved items are excluded from playability, hand-limit discards, transactions and the
    Sabotage Hold candidates until the queued play resolves or returns to hand.
    """
    return {q.item_id for q in state.queued_plays if q.player_id == player_id and q.kind == kind}


def add_notice(state: GameState, player_id: str, reason: str) -> None:
    """A private notice for the player (the ``ReactionPrefs.notices`` channel; MUTATES)."""
    player = state.players.get(player_id)
    if player is None:
        return
    prefs = player.private.reaction_prefs
    notice = PrePassNotice(category="all", actor=player_id, reason=reason)
    prefs.notices = [*prefs.notices, notice][-_NOTICES_KEPT:]


def _point(value: str, enum: type[Any]) -> Any:
    return next((member for member in enum if member.value == value), None)


def target_pause_key(state: GameState, event: GameEvent, moment: Moment) -> str | None:
    """The open pause's key when a play at ``(event, moment)`` targets one of its windows.

    ``None`` = no protective pause is open, or the play answers a different window (it resolves
    as today). The pause's window group comes from ``reaction_pause.PAUSE_POINTS`` - the merged
    agenda pause covers WHEN and AFTER, the grouped combat round start its three points.
    """
    pause = state.reaction_pause
    if pause is None:
        return None
    from src.core import reaction_pause  # local: reaction_pause pulls the window stack

    pause_point = (_point(pause.event, GameEvent), _point(pause.moment, Moment))
    if pause_point[0] is None or pause_point[1] is None:
        return None
    group = reaction_pause.PAUSE_POINTS.get(pause_point, (pause_point,))
    return pause.key if (event, moment) in group else None


def _advance_chain(state: GameState) -> None:
    """Move the interleave chain to the oldest pending window; reset the pass counts (MUTATES).

    Chain rules (RULES.md 54.17, R_abilities ``:69-74``): the chain is the queue of ONE window
    (the oldest pending ``window_key``). Pass counts keep how many plays each player has already
    RESOLVED in this chain. When that window's entries have all left (resolved or returned) the
    next-oldest window becomes the chain and the counts reset; when the queue empties they reset
    too. Window age therefore drains strictly: a newer window's entries never interleave with an
    older window's.
    """
    if not state.queued_plays:
        state.queued_play_passes = {}
        state.queued_play_chain = ""
        return
    oldest = min(state.queued_plays, key=lambda q: q.seq).window_key
    if state.queued_play_chain != oldest:
        state.queued_play_chain = oldest
        state.queued_play_passes = {}


def enqueue_or_notice(
    state: GameState,
    player_id: str,
    kind: str,
    item_id: str,
    params: dict[str, Any],
    window_key: str,
    event: str,
    moment: str,
) -> tuple[GameState, bool]:
    """Queue a validated play (new state), or refuse it under the one-per-player rule (54.17).

    Returns ``(state, queued)``; when the player already has a pending queued play the returned
    state is unchanged except for a private notice (the card stays in hand, nothing resolves).

    The entry's ``ordinal`` is the player's resolved-count in the current chain: 0 for their
    first queued play of the chain, higher for a play queued in a later pause after an earlier
    one of theirs resolved - so it sorts behind the other players' still-pending first plays
    (the R_abilities interleave). Entries for a NEWER window than the chain start at 0 of their
    own future chain.
    """
    new_state = state.clone()
    if pending_for(new_state, player_id) is not None:
        add_notice(
            new_state,
            player_id,
            f"Your play of {item_id} was not queued - you already have a play queued in this "
            "pause. It stays in your hand; play it in a later pause.",
        )
        return new_state, False
    _advance_chain(new_state)
    if not new_state.queued_play_chain:
        new_state.queued_play_chain = window_key
    ordinal = (
        new_state.queued_play_passes.get(player_id, 0)
        if window_key == new_state.queued_play_chain
        else 0
    )
    new_state.queued_play_seq += 1
    new_state.queued_plays = [
        *new_state.queued_plays,
        QueuedPlay(
            player_id=player_id,
            kind=kind,
            item_id=item_id,
            params=dict(params),
            window_key=window_key,
            event=event,
            moment=moment,
            seq=new_state.queued_play_seq,
            ordinal=ordinal,
        ),
    ]
    return new_state, True


def ordered(state: GameState) -> list[QueuedPlay]:
    """The queue in resolution order (RULES.md 54.17): oldest window first, then the moment
    groups (WHEN before AFTER), then the R_abilities interleave within one moment: one play per
    player per pass in ``resolution_order`` (``ordinal`` 0 for everyone, then 1, ...)."""
    from src.core import triggers  # local: triggers pulls the hook stack

    order = {pid: index for index, pid in enumerate(triggers.resolution_order(state))}
    first_seq: dict[str, int] = {}
    for queued in state.queued_plays:
        first_seq[queued.window_key] = min(first_seq.get(queued.window_key, queued.seq), queued.seq)
    age = {key: index for index, key in enumerate(sorted(first_seq, key=lambda k: first_seq[k]))}
    return sorted(
        state.queued_plays,
        key=lambda q: (
            age[q.window_key],
            _MOMENT_RANK.get(q.moment, 1),
            q.ordinal,
            order.get(q.player_id, len(order)),
            q.seq,
        ),
    )


def _window_live(state: GameState, window_key: str) -> bool:
    """Is a protective-pause window with this key open right now (its providers still emit it)?"""
    from src.core import reaction_pause  # local: reaction_pause pulls the window stack

    return any(
        reaction_pause.window_key(state, w) == window_key
        for w in reaction_pause._key_windows(state)
    )


def _return_entry(state: GameState, entry: QueuedPlay, reason: str) -> None:
    """Drop a queued play with a private notice (MUTATES).

    The notice says "returned to your hand" only when the card/note is actually still there:
    an explicit chosen discard (``card_draw.discard_chosen_action_cards`` - a player's own
    cost choice, never silently filtered) or an elimination can have removed it meanwhile,
    and the notice must stay truthful in that case too.
    """
    state.queued_plays = [q for q in state.queued_plays if q.seq != entry.seq]
    player = state.players.get(entry.player_id)
    if entry.kind == COMPONENT:
        # A faction component is never in a hand - never claim it "returned" there.
        text = (
            f"Your queued play of {entry.item_id} did not resolve - {reason}. "
            "The component is available again."
        )
    else:
        still_in_hand = player is not None and (
            entry.item_id in player.private.action_cards
            if entry.kind == ACTION_CARD
            else entry.item_id in player.private.promissory_notes
        )
        if still_in_hand:
            text = f"Your queued play of {entry.item_id} returned to your hand - {reason}."
        else:
            text = f"Your queued play of {entry.item_id} did not resolve - {reason}."
    add_notice(state, entry.player_id, text)


def _resolve_entry(
    state: GameState, entry: QueuedPlay, registry: StaticDataRegistry, now: float
) -> GameState:
    """Resolve one queued play through its normal play path (local imports: cycles)."""
    if entry.kind == ACTION_CARD:
        from src.core import action_cards

        resolved, _implemented = action_cards.play_action_card(
            state, registry, entry.player_id, entry.item_id, dict(entry.params), now=now
        )
        return resolved
    if entry.kind == PROMISSORY:
        from src.core import promissory_play

        resolved, _implemented = promissory_play.play(
            state, registry, entry.player_id, entry.item_id, dict(entry.params)
        )
        return resolved
    if entry.kind == COMPONENT:
        from src.core import faction_components

        parsed = faction_components.parse(entry.item_id)
        if parsed is None:
            raise ValueError(f"Unknown queued component: {entry.item_id}")
        kind, component = parsed
        resolved, _implemented = faction_components.play(
            state, registry, entry.player_id, kind, component, dict(entry.params)
        )
        return resolved
    raise ValueError(f"Unknown queued play kind: {entry.kind}")


def resolve_next(state: GameState, registry: StaticDataRegistry, now: float) -> GameState:
    """Resolve the next queued play in rule order, then let ``sync`` re-pause the window.

    Called by ``step_settle._apply_rules`` before ``reaction_pause.sync``: acts only when no
    protective pause and no Sabotage hold is open. One resolution per call - after it, ``sync``
    opens a fresh pause (the window key was dropped from ``reaction_pause_seen``) so everyone
    can react to the new state before the next queued play resolves. A play that is no longer
    legal returns to hand with a notice; when its window is gone, the rest of that window's
    queue returns too. Returns ``state`` unchanged when there is nothing to do.
    """
    if state.reaction_pause is not None or state.held_play is not None or not state.queued_plays:
        return state
    work = state.clone()
    _advance_chain(work)
    entry = ordered(work)[0]
    chain_key = work.queued_play_chain
    work.queued_plays = [q for q in work.queued_plays if q.seq != entry.seq]
    # The window becomes pausable again: sync opens a fresh pause for it, and moment-window
    # providers gated on ``window_live`` (Trade Agreement) emit it again for the re-check below.
    work.reaction_pause_seen = [k for k in work.reaction_pause_seen if k != entry.window_key]
    try:
        resolved = _resolve_entry(work, entry, registry, now)
    except ValueError:
        _return_entry(work, entry, "it is no longer legal")
        if not _window_live(work, entry.window_key):
            for rest in [q for q in work.queued_plays if q.window_key == entry.window_key]:
                _return_entry(work, rest, "its window has closed")
        _advance_chain(work)
        return work
    if entry.window_key == chain_key:
        # A resolved play counts as this player's pass in the interleave (54.17); a play queued
        # by them in a later pause gets the next ordinal and sorts behind pending first plays.
        resolved.queued_play_passes = {
            **resolved.queued_play_passes,
            entry.player_id: resolved.queued_play_passes.get(entry.player_id, 0) + 1,
        }
    if resolved.held_play is None and any(
        q.window_key == entry.window_key for q in resolved.queued_plays
    ) and not _window_live(resolved, entry.window_key):
        for rest in [q for q in resolved.queued_plays if q.window_key == entry.window_key]:
            _return_entry(resolved, rest, "its window has closed")
    _advance_chain(resolved)
    return resolved


def drain(state: GameState, registry: StaticDataRegistry, now: float) -> GameState:
    """Resolve queued plays until the queue is empty OR a pause/hold actually stands open.

    Called by ``step_settle._apply_rules`` in place of one ``resolve_next`` + ``sync``. After
    each resolution ``reaction_pause.sync`` runs: when it opens a protective pause that STAYS
    open, draining stops (everyone else reacts to the new state first - §54.17), and when the
    resolution opened a Sabotage hold, draining stops too. But when ``sync`` opens no pause -
    it quick-closed at once (all auto-passed, bluff 0) or nobody is eligible - the NEXT queued
    play resolves in the same settle instead of stranding behind the very step the pause was
    protecting (e.g. a combat AFB roll running while Skilled Retreat is still queued).

    Termination: every iteration removes at least one entry from the queue before resolving it
    (resolved, returned as illegal, or returned with its window), and resolutions never add
    entries (no pause is open while they run), so the queue strictly shrinks. A final
    unconditional ``sync`` preserves the old settle behaviour when there is nothing to drain.
    """
    from src.core import reaction_pause  # local: reaction_pause pulls the window stack

    work = state.clone()
    while work.queued_plays and work.reaction_pause is None and work.held_play is None:
        before = len(work.queued_plays)
        work = resolve_next(work, registry, now)
        reaction_pause.sync(work, registry, now)
        if len(work.queued_plays) >= before:
            break  # no progress (defensive; resolve_next always removes its entry)
    if work.reaction_pause is None:
        reaction_pause.sync(work, registry, now)
    return work

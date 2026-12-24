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
from src.core.game_state import GameState, PrePassNotice, QueuedPlay, WindowReopen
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


def queue_outcome(
    before: GameState, after: GameState, player_id: str, kind: str, item_id: str
) -> bool:
    """Did this commit QUEUE the play, rather than resolve it? (T-0353/1, attempt 4/fix 2)

    True ONLY when a new queue entry appeared in ``after``. Refusals raise in the core
    (attempt 3: HTTP 422, no commit), so there is no refused-commit shape to detect - and
    a play that resolved today (standing/out-of-group component use, a resolved card) is
    never mislabelled as a queue, even when the player already had a play pending.
    Routers commit a queued play under the player's pass label (attempt 2/blocker 1).
    """
    before_seqs = {q.seq for q in before.queued_plays}
    return any(q.seq not in before_seqs for q in after.queued_plays)


QUEUED_REASON = "Queued - it resolves after the current pause (RULES.md 54.17)."
# Reason shown for a card that would queue when the player already answered the pause
# (attempt 5/nit 5): private to that player, so the hand offers no drag that would 422.
ANSWERED_REASON = "You already answered this window."
# Reason shown on every OTHER card/note/component of a player who already has a queued play
# (attempt 3/blocker 2): the UI must not let them drag a second one. Private to that player.
PENDING_REASON = (
    "You already have a play queued in this pause - it resolves after the current pause "
    "(RULES.md 54.17)."
)


def reserved_ids(state: GameState, player_id: str, kind: str) -> set[str]:
    """Ids of ``player_id``'s cards/notes/components reserved by a pending queued play.

    Reserved items are excluded from playability, hand-limit discards and transactions until
    the queued play resolves or returns to hand. They stay in every PUBLIC pool (Sabotage
    eligibility, random steal/discard): filtering them there would leak the reservation (T-0353).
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


def pause_points(state: GameState) -> tuple[tuple[GameEvent, Moment], ...] | None:
    """The open pause's window group (``PAUSE_POINTS`` expanded), or ``None`` without a pause.

    Shared by ``target_pause_key`` (action cards/notes) and the faction-component scope
    check - one lookup for "which windows does this pause cover" (T-0353 attempt 2).
    The merged agenda pause covers WHEN and AFTER, the grouped combat round start its three.
    """
    pause = state.reaction_pause
    if pause is None:
        return None
    from src.core import reaction_pause  # local: reaction_pause pulls the window stack

    event = _point(pause.event, GameEvent)
    moment = _point(pause.moment, Moment)
    if event is None or moment is None:
        return None
    pause_point: tuple[GameEvent, Moment] = (event, moment)
    group: tuple[tuple[GameEvent, Moment], ...] = reaction_pause.PAUSE_POINTS.get(
        pause_point, (pause_point,)
    )
    return group


def target_pause_key(state: GameState, event: GameEvent, moment: Moment) -> str | None:
    """The open pause's key when a play at ``(event, moment)`` targets one of its windows.

    ``None`` = no protective pause is open, or the play answers a different window (it resolves
    as today).
    """
    pause = state.reaction_pause
    if pause is None:
        return None
    group = pause_points(state)
    return pause.key if group is not None and (event, moment) in group else None


def mark_answered(state: GameState, player_id: str) -> GameState:
    """Count ``player_id`` as having ANSWERED the open pause (T-0353 attempt 2, blocker 1).

    A queued play must be externally indistinguishable from that player's pass: the queue
    commit carries the pass label and the player joins ``pause.passed`` through the SAME
    helper a manual pass uses (attempt 4/fix 3 - `reaction_pause.answer_pause`, so the
    close logic cannot drift and never settles an open Sabotage hold). No second answer
    follows in the same window - a later pass or play raises ``ValueError`` (422, no
    commit; attempt 3). MUTATES ``state`` (callers pass the enqueue clone).
    """
    pause = state.reaction_pause
    if pause is None or player_id not in pause.eligible:
        return state
    from src.core import reaction_pause  # local: reaction_pause pulls the window stack

    reaction_pause.answer_pause(state, player_id)
    # T-0906 attempt 2: remember that THIS answer came from queueing (the pause may have
    # closed above - then there is nothing to record). A take back undoes only a
    # queue-made answer; a real Pass stays a decline (54.17).
    open_pause = state.reaction_pause
    if (
        open_pause is not None
        and open_pause.key == pause.key
        and player_id in open_pause.answered
        and player_id not in open_pause.queued_answered
    ):
        open_pause.queued_answered = [*open_pause.queued_answered, player_id]
    return state


def take_back(state: GameState, player_id: str) -> GameState:
    """Take back the player's still-waiting queued play (new state; RULES.md 54.17, T-0906).

    Allowed while the play is in the queue - in its pause, in a reopened pause, or during
    the Sabotage hold of somebody else's earlier play. The entry is gone at once, so the
    card/note/component is free again (a hand card never left the hand).

    Only the answer that QUEUEING made is undone (T-0906 attempt 2): when the pause of its
    window is open and the owner's ``answered`` mark in it came from queueing
    (``pause.queued_answered``), the owner leaves ``passed``/``answered`` there - that mark
    is not a decline, so they may play another card in the same window, and the window's
    own secret close moment is restored if ``_shorten_to_floor`` had pulled it to the 3 s
    floor. A REAL Pass, a declared pass or "Skip all reactions" in the open window is NOT
    undone: the owner may still take the card back, but may not play another one there
    until another play resolved (R_abilities:72-73 - a real Pass stays a Pass).

    Raises:
        ValueError: The player has no play waiting (in particular when their play already
            went on the table - its own Sabotage hold removed the queue entry).

    Privacy (54.17): nothing public changes - no Activity entry, no ``situation_seq`` move,
    no history step; the only trace is a private notice to the owner. The router applies
    :func:`without_play` to every stored snapshot, so no way back in history revives the play.
    """
    return without_play(state, require_waiting(state, player_id))


def require_waiting(state: GameState, player_id: str) -> QueuedPlay:
    """The player's waiting play, or ``ValueError`` when there is none to take back."""
    entry = pending_for(state, player_id)
    if entry is None:
        raise ValueError(f"{player_id} has no queued play waiting to take back.")
    return entry


def without_play(state: GameState, entry: QueuedPlay) -> GameState:
    """``state`` as if ``entry`` had been taken back in it (see :func:`take_back`).

    Pure and per snapshot: a state that does not hold exactly this play is returned as the
    SAME object. The whole entry is compared, not its ``seq``: after an Undo the numbering
    goes on from the restored state, so an older step may hold another play under it.
    """
    if entry not in state.queued_plays:
        return state
    player_id = entry.player_id
    new_state = state.clone()
    _return_entry(new_state, entry, "you took it back")
    pause = new_state.reaction_pause
    if pause is not None and pause.key == entry.window_key:
        if player_id in pause.queued_answered:
            pause.queued_answered = [pid for pid in pause.queued_answered if pid != player_id]
            pause.passed = [pid for pid in pause.passed if pid != player_id]
            pause.answered = [pid for pid in pause.answered if pid != player_id]
            from src.core import reaction_window  # local: window stack

            reaction_window.restore_close_moment(
                new_state, pause, pause.key, reopened=pause.reopened
            )
            # An engine pass the owner declared (Skip all / pass declaration) stands on its
            # own: re-apply it to the now-unanswered owner (engine pass only, no answer).
            reaction_window.pass_open_windows(new_state, player_id)
    _advance_chain(new_state)
    return new_state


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
    *,
    from_yard: bool = False,
) -> tuple[GameState, bool]:
    """Queue a validated play (new state), or refuse it with ``ValueError`` (54.17, attempt 3).

    Refusals raise (HTTP 422, NO commit - the message reaches the submitting player only):
    a second queued play in the same pause (the one-per-player rule, notice text as the
    message), a play from a seat not eligible in the open pause, and a play from a seat that
    already answered (passed) in this pause - R_abilities: a player who declined may come
    back only after another player resolved, and nothing resolves inside a protective pause,
    so there is no legal come-back within the same window. Mirrors ``pass_pause`` messages.

    Returns ``(state, True)`` on success (kept from the notice-returning shape).

    The entry's ``ordinal`` is the player's resolved-count in the current chain: 0 for their
    first queued play of the chain, higher for a play queued in a later pause after an earlier
    one of theirs resolved - so it sorts behind the other players' still-pending first plays
    (the R_abilities interleave). Entries for a NEWER window than the chain start at 0 of their
    own future chain.
    """
    if pending_for(state, player_id) is not None:
        raise ValueError(
            f"Your play of {item_id} was not queued - you already have a play queued in this "
            "pause. It stays in your hand; play it in a later pause."
        )
    pause = state.reaction_pause
    if pause is not None and pause.key == window_key:
        if player_id not in pause.eligible:
            raise ValueError(f"{player_id} is not asked to react in this window.")
        if player_id in pause.passed:
            raise ValueError(f"{player_id} has already passed.")
    new_state = state.clone()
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
            from_yard=from_yard,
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
    elif entry.from_yard:
        # T-0353/2: a Salvage Yard play is only borrowed at resolution, so a returned one
        # never left the yard - say so instead of claiming the card is back in hand. (The
        # card may sit on a yard its owner lost meanwhile - check the pile, not control.)
        from src.core import card_draw  # local: card_draw imports this module

        if player is not None and entry.item_id in state.legendary_cards.get(
            card_draw.SALVAGE_YARD_PLANET, []
        ):
            text = (
                f"Your queued play of {entry.item_id} did not resolve - {reason}. "
                "The card stays in the Salvage Yard."
            )
        else:
            text = f"Your queued play of {entry.item_id} did not resolve - {reason}."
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

        # T-0353/5 + attempt 2: the yard flag and the pause key travel as typed kwargs
        # (server-side entry fields), never inside client-supplied params.
        resolved, _implemented = action_cards.play_action_card(
            state, registry, entry.player_id, entry.item_id, dict(entry.params), now=now,
            queued_from_yard=entry.from_yard, queued_pause_key=entry.window_key,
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


def _remember_window(state: GameState, window_key: str) -> None:
    """Put a pause window key back into ``reaction_pause_seen`` (MUTATES; T-0353/4a,5).

    While the key is remembered, ``reaction_pause.sync`` will not open a (second) pause for
    the window - used when a queued play returns unused, and while its resolution waits in
    the Sabotage hold.
    """
    if window_key and window_key not in state.reaction_pause_seen:
        from src.core import reaction_pause  # local: reaction_pause pulls the window stack

        state.reaction_pause_seen = [*state.reaction_pause_seen, window_key][
            -reaction_pause._SEEN_LIMIT:
        ]


def _append_ability_note(state: GameState, entry: dict[str, Any]) -> None:
    """Append one sequenced ability-note (MUTATES state; the shared feed-note shape).

    Mirrors ``reaction_window.record_pause_passed``: seq from ``ability_note_seq``, list
    capped at the last 30 notes. One helper for every note this module records.
    """
    state.ability_note_seq += 1
    state.ability_notes = [
        *state.ability_notes[-29:],
        {"seq": str(state.ability_note_seq), **entry},
    ]


def _note_resolved(state: GameState, entry: QueuedPlay) -> None:
    """Record an ACTUAL resolution of a queued play for the Activity feed (MUTATES; T-0353/1).

    The resolving settle must name the play (a ``queued_played`` fact, ``core/activity``);
    a returned play gets no note, so it stays invisible as a play - and visible as a pass.
    """
    _append_ability_note(
        state,
        {
            "player": entry.player_id,
            "component": entry.item_id,
            "detail": "queued_play_resolved",
            "queued_resolved": True,
            "kind": entry.kind,
        },
    )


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
        # T-0353/4a: the play returned - restore the key so sync does not open a second
        # pause for a window whose play never landed.
        _remember_window(work, entry.window_key)
        _advance_chain(work)
        return work
    _note_resolved(resolved, entry)
    # T-0886: the play just resolved publicly, so the just-closed pause's result
    # names its player (a play returned unplayed above never reaches this). The
    # result is amended in the same commit, before any client sees it.
    result = resolved.window_result
    if (
        result is not None
        and result.kind == "pause"
        # Every pause-kind result carries its window key (``record_window_result``
        # callers pass ``pause.key``); sabotage results have none but another kind.
        and result.window_key == entry.window_key
        and entry.player_id in resolved.players
        and entry.player_id not in result.played_by
    ):
        resolved.window_result = result.model_copy(
            update={"played_by": [*result.played_by, entry.player_id]}
        )
    if resolved.held_play is not None:
        # T-0353/5: the resolution waits in the Sabotage hold - no new pause may open until
        # the hold releases and the effect lands (``card_hold.resolve`` drops the key again,
        # via the ``queued_pause_key`` field on the held play).
        _remember_window(resolved, entry.window_key)
    else:
        # T-0906: the effect landed - the pause ``sync`` is about to open for this window
        # is a REOPENING after this public play (6 s floor + payload stamp, 54.11/54.17).
        resolved.pending_window_reopen = WindowReopen(
            key=entry.window_key,
            player_id=entry.player_id,
            card_id=entry.item_id,
            kind=entry.kind,
        )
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
    it closed at once (solo, all auto-passed) or nobody is eligible - the NEXT queued
    play resolves in the same settle instead of stranding behind the very step the pause was
    protecting (e.g. a combat AFB roll running while Skilled Retreat is still queued).

    Termination: every iteration removes at least one entry from the queue before resolving it
    (resolved, returned as illegal, or returned with its window), and resolutions never add
    entries (no pause is open while they run), so the queue strictly shrinks. A final
    unconditional ``sync`` preserves the old settle behaviour when there is nothing to drain.
    """
    from src.core import reaction_pause  # local: reaction_pause pulls the window stack

    if not state.queued_plays:
        # T-0353/8: nothing to drain - the plain settle sync, no clone (the caller owns
        # ``state``; ``step_settle`` already cloned it). Attempt 5/nit 4: consume any
        # released-hold key here too, so it never lingers into a later settle.
        # Attempt 6 (reviewer nit): same guard as the non-empty path - never open a pause
        # while a Sabotage hold stands open (e.g. a counter release leaving a hold set).
        state.released_hold_window_key = ""
        if state.held_play is None:
            reaction_pause.sync(state, registry, now)
        return state
    work = state.clone()
    # Attempt 4/fix 4: a Sabotage hold that just released dropped ITS window key
    # (``released_hold_window_key``, set by ``card_hold``) - the post-effect sync is
    # decided from that key, not from the next queued entry's window: entries from newer
    # windows wait for the held window's post-effect pause. Consume the key either way.
    released_key = work.released_hold_window_key
    work.released_hold_window_key = ""
    if (
        released_key
        and work.held_play is None
        and work.reaction_pause is None
        and released_key not in work.reaction_pause_seen
        and _window_live(work, released_key)
    ):
        reaction_pause.sync(work, registry, now)
    while work.queued_plays and work.reaction_pause is None and work.held_play is None:
        before = len(work.queued_plays)
        work = resolve_next(work, registry, now)
        if work.held_play is None:
            # T-0353/5: never open a new pause while a Sabotage hold stands open.
            reaction_pause.sync(work, registry, now)
        if len(work.queued_plays) >= before:
            break  # no progress (defensive; resolve_next always removes its entry)
    if work.reaction_pause is None and work.held_play is None:
        reaction_pause.sync(work, registry, now)
    return work

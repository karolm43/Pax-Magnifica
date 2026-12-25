"""PAX agenda mechanics shared by the Absol agendas (R67 §67.8, T-0122).

Three rules the official agenda phase never needed:

- **M1 top voter** - "the player who cast the most votes for <outcome>" (and "the other
  player who cast the most votes", i.e. the same question minus the elected player). A tie is
  decided by the **speaker** (R67 67.7, user decision 2026-12-05); nobody voting for an
  outcome means there is no top voter. The questions are declared by the card that reads them
  (``declare_top_voter``), so an official game is never asked anything and a card that does not
  use the count stays quiet. The speaker's order is stored per outcome in
  ``AgendaPhaseState.top_voter_order``; the tally itself stays ``agenda_phase.totals``.
- **M5 notes in vote order** - give one promissory note from the giver's hand to each receiver
  in a fixed order, the giver choosing the note for each receiver ("if able": a receiver with
  no note to get, or an empty hand, is skipped). The transfer goes through the central
  ``promissory_notes.transfer``; the choice is an ordinary mandatory offer, so the bot sees it.
- **vote order** - the voters of one outcome from most to least votes, ties in voting order
  (the card text only orders "most to least"; R67 67.7 settles ties for "the most votes" by the
  speaker, which the declared queries ask for).

The module is pure bookkeeping: mutations go through ``active_effects``,
``promissory_notes`` and ``triggers`` (the ONE place each of those lives).
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from typing import Any

from src.core import active_effects, objectives, promissory_notes, triggers, variants
from src.core.components import ComponentCategory
from src.core.game_events import Duration, GameEvent, Moment
from src.core.game_state import GameState

# Outcome selector of a query that asks for the player elected by this agenda.
ELECTED = "elected"
# Outcome selector of a query that asks for whoever voted most for the outcome being resolved,
# whatever that outcome is (an elected law, objective or technology; T-0123).
RESOLVED = "resolved"
# Event ability / effect key of the speaker's tie decision and of the note queue.
TOP_VOTER_ABILITY = "agendas:top_voter"
GIVE_NOTE_ABILITY = "agendas:give_note"
GIVE_NOTES_KEY = "agendas:give_notes"


@dataclass(frozen=True)
class TopVoterQuery:
    """One "most votes" read of a card: which outcome, and whether the elected player is out.

    ``applies`` narrows the query to the case the card actually uses (e.g. Swords to Plowshares
    reads "For" only for a For outcome); without it the query counts for every outcome.
    """

    outcome: str
    exclude_elected: bool = False
    applies: Callable[[GameState, str], bool] | None = None


# (variant, card id) -> queries. Variant-gated declarations never fire in an official game.
_QUERIES: dict[tuple[str | None, str], tuple[TopVoterQuery, ...]] = {}


def declare_top_voter(
    card: str,
    queries: Iterable[TopVoterQuery],
    *,
    variant: str | None = None,
) -> None:
    """Declare the "most votes" reads of ``card`` (register next to its PAX hooks)."""
    _QUERIES[(variant, card)] = tuple(queries)


def declared_queries(card: str | None, registry: Any = None) -> tuple[TopVoterQuery, ...]:
    """Queries in play for the card being resolved (only the version the registry put in play).

    ``registry=None`` (pure tests without a bound registry) reads the official declaration.
    """
    if card is None:
        return ()
    if registry is None:
        return _QUERIES.get((None, card), ())
    for (variant, entry), queries in _QUERIES.items():
        key = f"agendas:{card}"
        if entry == card and variants.entry_active(registry, key, variant):
            return queries
    return ()


def card_variant_active(registry: Any, card: str, variant: str) -> bool:
    """Is the ``variant`` (fan source) text of agenda ``card`` the one in play in this game?

    The ONE gate read of the PAX law modules that are not hook registrations (``law_tokens``).
    """
    return variants.entry_active(registry, f"agendas:{card}", variant)


def _counts(state: GameState) -> dict[str, int]:
    agenda = state.agenda
    if agenda is None:
        return {}
    return {pid: vote.votes for pid, vote in agenda.votes.items()}


def query_key(outcome: str, exclude: Iterable[str] = ()) -> str:
    """Storage key of the speaker's order for one (outcome, excluded players) question."""
    excluded = sorted(set(exclude))
    return outcome if not excluded else f"{outcome}|{','.join(excluded)}"


def voters_ranked(
    state: GameState, outcome: str, exclude: Iterable[str] = ()
) -> list[str]:
    """Voters for ``outcome`` from most to least votes; ties in the speaker/voting order.

    The speaker's order (``agenda.top_voter_order``) only breaks ties - the vote counts always
    win. Players in ``exclude`` are dropped (the "other" half of "the other top voter").
    """
    agenda = state.agenda
    if agenda is None:
        return []
    excluded = set(exclude)
    order_index = {pid: i for i, pid in enumerate(agenda.vote_order)}
    stored = agenda.top_voter_order.get(query_key(outcome, excluded), [])
    stored_index = {pid: i for i, pid in enumerate(stored)}
    voters = [
        pid
        for pid, vote in agenda.votes.items()
        if vote.outcome == outcome and pid not in excluded
    ]
    if not voters:
        # PAX Committee Formation: its owner chose the elected player without a vote and "is
        # considered to have cast the most votes for the resolved outcome" (T-0125). PAX
        # Confusing Legal Text ranks its declared player above that holder; with nothing deemed
        # yet, the speaker is the holder (8.14c) and stays right after the declared player. When
        # the card's own record names the declared player, the speaker is the previous holder.
        deemed = agenda.deemed_top_voter.get(outcome)
        forced = declared_role(state, outcome)
        previous: list[str] = []
        if deemed in state.players and deemed != forced and deemed not in excluded:
            previous = [deemed]
        elif forced is not None:
            speaker = _speaker_for_skipped_outcome(state, outcome)
            if speaker is not None and speaker not in excluded:
                previous = [speaker]
        return _with_declared_role(state, outcome, excluded, previous)
    ranked = sorted(
        voters,
        key=lambda pid: (
            -agenda.votes[pid].votes,
            stored_index.get(pid, len(stored_index) + order_index.get(pid, 0)),
        ),
    )
    return _with_declared_role(state, outcome, excluded, ranked)


# --- Confusing Legal Text (PAX): the declared top voter ranks first ---------------------------
# PAX text (user decision 2026-12-08): "You may choose to be treated as the player who cast the
# most votes for that outcome, if able. The player who previously had the most votes is treated as
# having the most votes after you."
# C_action_cards (Confusing Legal Text): "treated as" changes the role and the rank for the rest
# of that agenda, no votes move, and it overrides the rule that the proponent is the player who
# cast the most votes. The rank lives HERE - the one "most votes" read (``voters_ranked``) - so
# every agenda that rewards "the proponent" sees the change.
ROLE_EFFECT = "action_cards:confusing_role"
# The card's one role: the player who cast the most votes for the resolved outcome (the proponent
# of R67 67.5). A player who voted for another outcome or did not vote may still hold it.
PROPONENT = "proponent"


def roles(state: GameState, player_id: str) -> dict[str, str]:
    """The role PAX Confusing Legal Text may make ``player_id`` hold: ``{PROPONENT: outcome}``.

    The new text names one role only. "If able" means that outcome has a top voter: a voter, the
    deemed top voter (Committee Formation), or - when nobody voted for it - the speaker (8.14c).
    Ties are settled by the speaker (``top_voter_order``); no votes move either way.
    """
    agenda = state.agenda
    if agenda is None or player_id not in state.players:
        return {}
    outcome = agenda.pending_outcome
    if outcome is None or outcome not in agenda.outcomes:
        return {}
    if top_voter(state, outcome) is None:
        return {}
    return {PROPONENT: outcome}


def declare_role(state: GameState, player_id: str, role: str, outcome: str) -> None:
    """Make ``player_id`` the top voter (``role``) of ``outcome`` for the rest of the agenda.

    The effect lives until the agenda phase ends, so riders and every later "most votes" read of
    the same agenda see the rank; ``agenda_number`` keeps it out of the phase's next agenda.
    """
    agenda = state.agenda
    number = agenda.agenda_number if agenda is not None else 0
    active_effects.add_effect(
        state, ROLE_EFFECT, Duration.PHASE, owner=player_id,
        data={"role": role, "outcome": outcome, "agenda": number},
    )


def declared_role(state: GameState, outcome: str) -> str | None:
    """The player PAX Confusing Legal Text treats as ``outcome``'s top voter (else ``None``)."""
    agenda = state.agenda
    if agenda is None:
        return None
    for effect in state.active_effects:
        if effect.key != ROLE_EFFECT or effect.data.get("outcome") != outcome:
            continue
        if effect.data.get("agenda") != agenda.agenda_number:
            continue
        owner = str(effect.owner)
        if owner in state.players:
            return owner
    return None


def _with_declared_role(
    state: GameState, outcome: str, excluded: set[str], ranked: list[str]
) -> list[str]:
    """The declared top voter first, the player who previously had the most votes second."""
    forced = declared_role(state, outcome)
    if forced is None or forced in excluded:
        return ranked
    return [forced, *[pid for pid in ranked if pid != forced]]


def top_voter(
    state: GameState, outcome: str, exclude: Iterable[str] = ()
) -> str | None:
    """The player who cast the most votes for ``outcome`` (``None`` when nobody voted).

    PAX Absol 8.18b (T-0189): "if resolving the outcome requires a player that has cast votes for
    a different outcome to take an action and no player has cast votes for that different
    outcome, the speaker performs that action instead." A plain "most votes for <outcome>" read
    of a resolved agenda therefore names the speaker when nobody voted for that outcome. The
    same holds for the outcome waiting in the count window (8.14c), so PAX Confusing Legal Text
    can rank its player above the speaker. An "other top voter" read (``exclude`` given) still
    has no answer then - there is no such other voter - and an official game is unchanged.
    """
    ranked = voters_ranked(state, outcome, exclude)
    if ranked:
        return ranked[0]
    if exclude:
        return None
    return _speaker_for_skipped_outcome(state, outcome)


def _speaker_for_skipped_outcome(state: GameState, outcome: str) -> str | None:
    """The 8.14c/8.18b fallback: the speaker is the top voter of an outcome nobody voted for.

    PAX only. It answers both after the agenda resolved (8.18b) and while its outcome waits to be
    resolved (the count window, 8.14c), so PAX Confusing Legal Text knows who "previously had the
    most votes" before it swaps the rank.
    """
    agenda = state.agenda
    if agenda is None or outcome not in agenda.outcomes:
        return None
    if agenda.resolved_outcome is None and agenda.pending_outcome != outcome:
        return None
    from src.core import agenda_phase, exhaust  # local: agenda_phase imports this module

    if not exhaust.pax_rules_active(state):
        return None
    speaker = agenda_phase.agenda_speaker(state)
    return speaker if speaker in state.players else None


def elected_exclusion(state: GameState, outcome: str) -> tuple[str, ...]:
    """Players excluded by "the OTHER player who cast the most votes".

    For an elected player that is the player; for an elected planet it is the planet's owner
    (the card reads "other" against the player the outcome rewards).
    """
    if outcome in state.players:
        return (outcome,)
    owner = objectives.planet_owners(state).get(outcome)
    return (owner,) if owner in state.players else ()


def other_top_voter_for(state: GameState, outcome: str) -> str | None:
    """``top_voter`` minus the elected player / the elected planet's owner."""
    return top_voter(state, outcome, exclude=elected_exclusion(state, outcome))


def _target_outcome(state: GameState, outcome: str, selected: str) -> str | None:
    """Resolve the selector: ``ELECTED`` = the elected player, ``RESOLVED`` = the outcome."""
    if outcome == RESOLVED:
        return selected or None
    if outcome != ELECTED:
        return outcome
    return selected if selected in state.players else None


def _query_label(
    state: GameState, registry: Any, query: TopVoterQuery, target: str, best: int
) -> str:
    """The speaker's question: which of the tied players cast the most votes for ``target``.

    The official wording is kept byte for byte; only the PAX-only ``RESOLVED`` selector (an
    elected law / objective / technology) names a component instead of "the elected player".
    """
    votes = f" ({best} vote{'s' if best != 1 else ''} each)?"
    if query.outcome == RESOLVED:
        name = _component_name(registry, target)
        return f"Speaker: who cast the most votes for {name}{votes}"
    if query.outcome == ELECTED and target in state.players:
        return f"Speaker: who cast the most votes for the elected player{votes}"
    if query.outcome == ELECTED:
        return f"Speaker: who cast the most votes for the elected planet{votes}"
    return f"Speaker: who cast the most votes for {target}{votes}"


def _component_name(registry: Any, component_id: str) -> str:
    """Display name of the elected component (agenda / objective / technology), else its id."""
    catalog = getattr(registry, "catalog", None)
    if catalog is not None:
        for category in (
            ComponentCategory.AGENDA,
            ComponentCategory.PUBLIC_OBJECTIVE,
            ComponentCategory.SECRET_OBJECTIVE,
            ComponentCategory.TECHNOLOGY,
        ):
            component = catalog.get(category, component_id)
            name = getattr(component, "name", None) if component is not None else None
            if name:
                return str(name)
    return component_id


def tie_questions(
    state: GameState, card: str | None, registry: Any, outcome: str
) -> list[dict[str, Any]]:
    """The speaker's tie decisions the card needs before its effect runs.

    One question per declared query whose top (after the query's exclusion) is shared by two or
    more voters. The speaker's earlier answer for the same question stands while it is still one
    of the tied players.
    """
    agenda = state.agenda
    if agenda is None:
        return []
    questions: list[dict[str, Any]] = []
    counts = _counts(state)
    for query in declared_queries(card, registry):
        if query.applies is not None and not query.applies(state, outcome):
            continue
        target = _target_outcome(state, query.outcome, outcome)
        if target is None:
            continue
        exclude = elected_exclusion(state, target) if query.exclude_elected else ()
        ranked = voters_ranked(state, target, exclude)
        if not ranked:
            continue
        # The declared top voter may be ahead with no votes of their own; the tie to settle is
        # among the player(s) who actually cast the most votes for the outcome.
        best = max((counts.get(pid, 0) for pid in ranked), default=0)
        if best <= 0:
            continue  # nobody voted for the outcome: there is no tie to settle
        leaders = [pid for pid in ranked if counts.get(pid, 0) == best]
        if len(leaders) < 2:
            continue
        key = query_key(target, exclude)
        stored = agenda.top_voter_order.get(key) or []
        chosen: str | None = stored[0] if stored else None
        if chosen in leaders:
            continue  # the speaker already settled this tie
        if len(questions) and any(q["key"] == key for q in questions):
            continue
        questions.append(
            {
                "key": key,
                "outcome": target,
                "exclude": list(exclude),
                "leaders": leaders,
                "votes": best,
                "label": _query_label(state, registry, query, target, best),
            }
        )
    return questions


def ask_top_voter(
    state: GameState, registry: Any, card: str | None, speaker: str | None
) -> bool:
    """Fire the speaker's tie decision for ``card`` (MUTATES); ``True`` = a decision is pending."""
    if speaker is None or state.agenda is None:
        return False
    questions = tie_questions(state, card, registry, state.agenda.pending_outcome or "")
    if not questions:
        return False
    triggers.fire(
        state,
        GameEvent.FACTION_ABILITY_USED,
        Moment.AFTER,
        subject=speaker,
        ctx={
            "ability": TOP_VOTER_ABILITY,
            "speaker": speaker,
            "card": card or "",
            "questions": questions,
        },
    )
    return True


def top_voter_pending(state: GameState) -> bool:
    """Is the speaker's "most votes" decision still open?"""
    return any(
        isinstance(offer.ctx, Mapping) and offer.ctx.get("ability") == TOP_VOTER_ABILITY
        for offer in state.pending_offers
    )


# --- M5: promissory notes in vote order --------------------------------------------------------


def note_choice(state: GameState, registry: Any, giver: str, receiver: str) -> list[dict[str, Any]]:
    """Form input "Promissory note to give": the notes ``receiver`` may get (``[]`` = none)."""
    from src.core import offer_inputs as oi
    from src.core import promissory_play

    hand = promissory_notes.giveable(state, giver, receiver)
    options = []
    for note in hand:
        try:
            name = promissory_play.note_text(state, registry, note)[0]
        except ValueError:  # pragma: no cover - data always names a note in a hand
            name = note
        options.append(oi.option(note, name))
    if not options:
        return []
    return [oi.choice("note", "Promissory note to give", options)]


def no_note_inputs() -> list[dict[str, Any]]:
    """Unanswerable form: drops a stale mandatory note offer when no receiver can get a note."""
    from src.core import offer_inputs as oi

    return [oi.choice("note", "Promissory note to give", [])]


def next_receiver(
    state: GameState, giver: str, queue: Iterable[str]
) -> tuple[str | None, list[str]]:
    """First receiver in ``queue`` (card order) that can get a giveable note right now.

    Returns ``(receiver, remaining)`` with ``remaining`` starting at that receiver (receivers
    before it skipped for good); ``(None, [])`` when nobody left can get a note (T-0915).
    """
    rest = [str(pid) for pid in queue]
    if giver not in state.players:
        return None, []
    while rest:
        receiver = rest[0]
        if (
            receiver != giver
            and receiver in state.players
            and promissory_notes.giveable(state, giver, receiver)
        ):
            return receiver, rest
        rest.pop(0)
    return None, []


def queue_notes(
    state: GameState, card: str, giver: str, receivers: Iterable[str]
) -> None:
    """Give one note from ``giver`` to each receiver, in the given (vote) order, "if able".

    Who still gets a note is decided when it is their turn, against the hand as it is then
    (T-0915): a receiver is skipped only when no note can be given to them. The giver picks
    every note through a mandatory offer (MUTATES ``state``); all offers are created at once
    (at most one per note in hand), so the giver can answer them in any order and each answer
    takes the first receiver in card order that can still get a note. The queue is an active
    effect so the offers can be answered after the outcome effect returns.
    """
    if state.agenda is None or giver not in state.players:
        return
    queue = [pid for pid in receivers if pid in state.players and pid != giver]
    if not any(promissory_notes.giveable(state, giver, r) for r in queue):
        return
    effect = active_effects.add_effect(
        state,
        GIVE_NOTES_KEY,
        Duration.PHASE,
        owner=giver,
        data={"card": card, "giver": giver, "queue": queue},
    )
    fires = min(len(state.players[giver].private.promissory_notes), len(queue))
    for _ in range(fires):
        triggers.fire(
            state,
            GameEvent.FACTION_ABILITY_USED,
            Moment.AFTER,
            subject=giver,
            ctx={"ability": GIVE_NOTE_ABILITY, "giver": giver, "card": card, "effect": effect.id},
        )

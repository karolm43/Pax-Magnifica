"""Greedy: one-step lookahead over the legal candidates (RULES.md 65.2-65.3, 65.6).

This is the reference "thinking" algorithm and the template for later ones. It is deliberately
short. The shape of every algorithm behind ``compute.decide`` is the same:

1. READ THE OBSERVATION. ``request.observation`` is everything this seat may see (65.2): the
   strict projection plus its own prompts. Hidden opponent cards are sampled with
   ``simulate.determinize`` - the algorithm never receives the true state.
2. KNOW THE CANDIDATES. ``request.legal`` is the generator's move list, best-safe-first: index
   0 is always the safe default (pass / end step / decline, 65.4). A candidate is one ``Action``.
3. READ THE PARAMETERS. ``engine_config.json`` -> ``bot.algorithm_params.greedy`` holds the
   weights and the two loop sizes; the arena passes ``label=greedy:key=value`` overrides in
   ``request.params``. Only single keys are overridden, and no number lives in this file.
4. RESPECT THE BUDGET. ``context.budget`` is an iteration limit and/or a soft deadline. Each
   candidate costs one iteration; when it is spent we return the best order so far (anytime) -
   no fallback flag, just an order built from the candidates that were actually evaluated.
5. SIMULATE ONE MOVE on a private copy with the same engine the server commits, then evaluate
   with ``evaluate.evaluate`` (own value minus the best rival). A pure one-step value sees
   nothing of a multi-step action, so a short own continuation plays the rest of the action
   first (see ``lookahead``). With several determinized samples the candidate's value is their
   MEAN (not their maximum), so a lucky sample cannot carry it.
6. RETURN THE ORDER. ``DecisionResult.order`` = candidate indices, best first. Ties keep the
   generator's order, so the safe default stays in front and the bot never loops on free moves.
7. EXPLORE MODE. ``explore`` (probability 0..1, default 0) moves one random-kind accepted,
   non-ending candidate to the front of the order after scoring: the bot as an app tester reaches
   components the evaluation cannot see (RULES.md 65.8). With ``explore`` 0 or absent the order and
   the RNG draws are unchanged.
8. NOVELTY MODE. ``novelty`` (probability 0..1, default 0) runs before explore when the caller
   passes ``params["seen"]``: among accepted, non-ending candidates whose signature
   (``signature.action_signature``) is not in ``seen``, the rarest kind is picked (ties by kind
   name), then one candidate of it with the seeded RNG, and moved to the front with probability
   ``novelty``. When novelty moved something, explore does not draw. With ``novelty`` 0 or absent
   there is no extra RNG draw and the order is unchanged.

The file is meant to be copied: change ``lookahead`` / ``evaluate`` and keep the rest.

FIRST THING TO IMPROVE IN A COPY: with a small budget (or a long candidate list) the GENERATOR'S
order decides which candidates are looked at first, and the tail may stay untried. A stronger
algorithm orders or prunes the candidates (a cheap pre-score) BEFORE spending the budget; the
loop below keeps the generator's order only so the safe default is always first.
"""

from __future__ import annotations

import logging
from collections.abc import Sequence
from random import Random
from typing import Any

from src.core import agenda_phase, agenda_tally, exhaust, oceans, planet_stats
from src.core.actor import ActorError
from src.core.game_state import AgendaStep, GameState
from src.engine import evaluate, simulate
from src.engine.actions import (
    Action,
    AgendaAbstain,
    AgendaConfirm,
    AgendaDecide,
    AgendaDiscard,
    AgendaVote,
)
from src.engine.compute import (
    DecisionContext,
    DecisionRequest,
    DecisionResult,
    register_algorithm,
)
from src.engine.legal import legal_actions
from src.engine.observation import Observation, observe
from src.engine.signature import action_signature

log = logging.getLogger(__name__)

NAME = "greedy"
"""Algorithm name in ``request.algorithm`` / ``--bots`` / ``engine_config.json``."""

_ENDING = frozenset({"tactical_end", "turn_pass", "turn_end"})
"""Candidates that end the whole action or turn - the continuation avoids them while it can."""

_SKIP_STEP = frozenset({"tactical_next", "invasion_next", "production_skip"})
"""Candidates that leave the current step undone; the continuation prefers the ones that act."""

_NO_OPEN_VOTE = frozenset({AgendaStep.REVEAL, AgendaStep.RESOLVED, AgendaStep.COMPLETE})
"""Agenda steps with no vote left to play out (none revealed yet, or its outcome has landed)."""

_MAX_AGENDA_STEPS = 40
"""Steps ``_resolve_agendas`` plays before it gives up on an agenda."""


@register_algorithm(NAME)
def greedy(request: DecisionRequest, context: DecisionContext) -> DecisionResult:
    """Order ``request.legal`` by the value of its short continuation; best first."""
    settings = {
        **context.engine.registry.engine_config.bot.algorithm_params.get(NAME, {}),
        **request.params,
    }
    weights = evaluate.weights_from(settings)
    samples = max(1, int(settings.get("samples", 1)))
    continuation = max(0, int(settings.get("continuation", 0)))
    explore = min(1.0, max(0.0, float(settings.get("explore", 0.0))))
    novelty = min(1.0, max(0.0, float(settings.get("novelty", 0.0))))
    draw_share = float(settings.get("combat_draw_share", evaluate.DEFAULT_COMBAT_DRAW_SHARE))
    earlier_agenda_share = float(
        settings.get("agenda_earlier_spend_share", evaluate.DEFAULT_AGENDA_EARLIER_SPEND_SHARE)
    )
    odds_cache: dict[tuple[Any, ...], Any] = {}
    """One decision's ``system_odds`` reuse, keyed by exact zone content (never global)."""
    raw_seen = request.params.get("seen")
    seen: frozenset[str] | None = (
        frozenset(str(item) for item in raw_seen) if raw_seen is not None else None
    )
    player_id = request.observation.player_id

    table = simulate.Table(
        state=simulate.determinize(request.observation, context.engine, context.rng),
        grid=context.engine.grid,
        registry=context.engine.registry,
        now=request.observation.now,
    )
    unresolved: list[str] = []
    completed: list[dict[int, float]] = []
    partial: dict[int, float] | None = None
    iterations = 0
    stopped = False
    for sample in range(samples):
        if sample:  # another fair sample of the hidden cards, a fresh evaluation
            table.state = simulate.determinize(request.observation, context.engine, context.rng)
        current: dict[int, float] = {}
        for index, action in enumerate(request.legal):
            if context.budget.expired:
                stopped = True
                break
            current[index] = lookahead(
                table,
                action,
                player_id,
                weights,
                continuation,
                context.rng,
                odds_cache,
                draw_share,
                earlier_agenda_share,
                unresolved,
            )
            iterations += 1
            if not context.budget.spend():
                stopped = True
                break  # budget spent: the order below is the best result so far
        if len(current) == len(request.legal):
            completed.append(current)
        elif partial is None:
            partial = current  # a sample cut short by the budget
        if stopped:
            break
    # A candidate's value is the MEAN over the complete samples it was accepted in: a lucky
    # sample (the best hidden cards and dice) must not lift it above a solid one. If not even
    # one sample finished, the best order so far is the one partial sample gave us.
    samples_used = completed or ([partial] if partial is not None else [])
    scores, rejected, untried = aggregate(samples_used, len(request.legal))
    order = _order(scores, rejected, untried)
    moved = False
    if novelty > 0.0 and seen is not None and context.rng.random() < novelty:
        order, moved = _novelty_first(
            request.legal, scores, order, seen, request.observation, context.rng
        )
    if explore > 0.0 and not moved and context.rng.random() < explore:
        order = _explore_first(request.legal, scores, order, context.rng)
    error: str | None = None
    if unresolved:
        # The order stands (those candidates are valued as they are), but a play-out that stops
        # is a bug to see, not to swallow: the arena counts ``error``, the live server logs it.
        error = f"{len(unresolved)} unresolved agenda play-out(s), first: {unresolved[0]}"
        log.warning("Bot %s: %s", player_id, error)
    return DecisionResult(
        order=order,
        algorithm=NAME,
        state_seq=request.state_seq,
        iterations=iterations,
        error=error,
    )


def lookahead(
    table: simulate.Table,
    action: Action,
    player_id: str,
    weights: dict[str, float],
    continuation: int,
    rng: Random,
    odds_cache: dict[tuple[Any, ...], Any] | None = None,
    draw_share: float = evaluate.DEFAULT_COMBAT_DRAW_SHARE,
    earlier_agenda_share: float = evaluate.DEFAULT_AGENDA_EARLIER_SPEND_SHARE,
    unresolved: list[str] | None = None,
    record: list[Action] | None = None,
) -> float:
    """Value after ``action`` and a short continuation of the same action; ``-inf`` = rejected.

    A single move rarely changes the position (activation -> movement -> invasion -> production
    is one action, and the planet is gained only at the end). After the candidate we play our own
    seat's moves until the action ends or ``continuation`` moves are used: keep the generator's
    default/ending candidates out, and among the acting ones take a seeded random pick - a tiny
    playout, not a second search. The evaluation then sees the finished action. An agenda left
    open by the candidate (or opened by it, Executive Order as an action) is played out with
    safe defaults (see ``_resolve_agendas``); if that resolution cannot complete, the state is
    valued as it stands - an unresolved agenda is not a rejected candidate (``-inf`` stays
    for moves core refuses) - and one line about it is added to ``unresolved``.
    """
    copy = simulate.Table(
        state=table.state.clone(), grid=table.grid, registry=table.registry, now=table.now
    )
    agenda = table.state.agenda
    agenda_number_before = agenda.agenda_number if agenda is not None else None
    last_agenda = agenda_phase.agendas_this_phase(table.state) if agenda is not None else None
    executive_before = agenda_phase.is_executive(table.state) if agenda is not None else False
    votes_before = _votes_with_owners(table.state) if agenda is not None else {}
    try:
        copy.apply(action)
    except (ValueError, ActorError):
        return float("-inf")  # the rules rejected this candidate: sort it last
    if record is not None:
        record.append(action)  # planner keeps this accepted sequence as its plan (R65 65.11)
    for _ in range(continuation):
        if not _in_own_action(copy.state, player_id):
            break
        candidates = legal_actions(observe(copy.state, copy.context(), player_id), copy.context())
        if not candidates:
            break
        picked = _continuation_pick(candidates, rng)
        try:
            copy.apply(picked)
        except (ValueError, ActorError):
            break  # a playout move the rules refuse ends the continuation here
        if record is not None:
            record.append(picked)
    if agenda_number_before is None and copy.state.agenda is not None:
        # The candidate itself opened this agenda (Executive Order played as an
        # action): snapshot it now so the play-out below still resolves and
        # prices the vote it started.
        agenda_number_before = copy.state.agenda.agenda_number
        last_agenda = agenda_phase.agendas_this_phase(copy.state)
        executive_before = agenda_phase.is_executive(copy.state)
        votes_before = _votes_with_owners(copy.state)
    adjustments: dict[str, float] = {}
    if agenda_number_before is not None:
        resolved, adjustments = _resolve_agendas(
            copy,
            weights,
            earlier_agenda_share,
            number_before=agenda_number_before,
            last_agenda=last_agenda if last_agenda is not None else agenda_number_before,
            votes_before=votes_before,
            executive=executive_before,
        )
        if not resolved and unresolved is not None:
            stuck = copy.state.agenda
            unresolved.append(
                f"{action.kind} stops at agenda step {stuck.step.value if stuck else 'none'}"
            )

    return _adjusted_evaluate(copy, player_id, weights, odds_cache, draw_share, adjustments)


def _adjusted_evaluate(
    copy: simulate.Table,
    player_id: str,
    weights: dict[str, float],
    odds_cache: dict[tuple[Any, ...], Any] | None = None,
    draw_share: float = evaluate.DEFAULT_COMBAT_DRAW_SHARE,
    adjustments: dict[str, float] | None = None,
) -> float:
    """Own minus best rival, with every still-open fight priced by ``core``'s odds.

    Without a contested zone or an agenda adjustment this is exactly
    ``evaluate.evaluate``; the per-player values are only rebuilt when a fight or an
    earlier-agenda spend exists, so the common case pays one contested-zone scan and
    no Monte Carlo.
    """
    adjustments = adjustments or {}
    losses = evaluate.open_combat_losses(
        copy.state, copy.context(), weights, draw_share, odds_cache
    )
    if not losses and not adjustments:
        return evaluate.evaluate(copy.state, copy.context(), player_id, weights)
    ctx = copy.context()
    own = (
        evaluate.value(copy.state, ctx, player_id, weights)
        - losses.get(player_id, 0.0)
        + adjustments.get(player_id, 0.0)
    )
    rivals = [
        evaluate.value(copy.state, ctx, other, weights, count_home_threat=False)
        - losses.get(other, 0.0)
        + adjustments.get(other, 0.0)
        for other in copy.state.players
        if other != player_id
    ]
    return own - max(rivals) if rivals else own


def _planet_owner(state: GameState, planet_id: str, fallback: str) -> str:
    """Who owns ``planet_id`` for charge purposes (systems first, then ocean holders)."""
    for system in state.systems.values():
        owner = system.planet_owners.get(planet_id)
        if owner is not None:
            return owner
    for pid, player in state.players.items():
        if planet_id in player.ocean_cards:
            return pid
    return fallback


def _votes_with_owners(state: GameState) -> dict[str, list[tuple[str, str]]]:
    """Applied votes with each planet's owner attributed AT THE MOMENT of the vote.

    The owner is read from the state as it stands when the snapshot is taken (before
    the candidate, or right after the candidate opened the agenda), never guessed
    later from exhaustion changes an agenda effect may have made.
    """
    agenda = state.agenda
    if agenda is None:
        return {}
    return {
        pid: [(planet, _planet_owner(state, planet, pid)) for planet in vote.planets]
        for pid, vote in agenda.votes.items()
    }


def _cheapest_required_vote(copy: simulate.Table, voter: str) -> Action | None:
    """The cheapest vote a forced voter may cast: the smallest planet, else one trade good.

    Outcome and spendable planets come from the seat's own legal candidates; the generator lists
    singles largest first and capped, so the smallest planet is read from all of them together.
    """
    ctx = copy.context()
    votes = [
        candidate
        for candidate in legal_actions(observe(copy.state, ctx, voter), ctx)
        if isinstance(candidate, AgendaVote)
    ]
    if not votes:
        return None
    influence = {
        planet: planet_stats.influence_of(copy.state, ctx.registry, planet)
        for vote in votes
        for planet in vote.planets
    }
    planets = sorted((p for p in influence if influence[p] > 0), key=lambda p: (influence[p], p))
    trade_goods = 0 if planets else min(1, max(vote.trade_goods for vote in votes))
    return votes[0].model_copy(
        update={"planets": planets[:1], "trade_goods": trade_goods, "use_predictive": False}
    )


def _agenda_step(copy: simulate.Table) -> Action | None:
    """The next safe default (65.4) of the open agenda; ``None`` = nobody has a move.

    Who acts comes from ``core`` alone: the seat of an offer core waits for (an ``agenda.*``
    decision or the speaker's "most votes" question), ``agenda_phase.current_voter`` for the vote
    and ``agenda_phase.agenda_speaker`` for the rest (the Executive Order player outside the
    agenda phase).
    """
    state = copy.state
    agenda = state.agenda
    assert agenda is not None
    for offer in state.pending_offers:
        if (
            offer.event.startswith("agenda.")
            or offer.ctx.get("ability") == agenda_tally.TOP_VOTER_ABILITY
        ):
            ctx = copy.context()
            return next(iter(legal_actions(observe(state, ctx, offer.player_id), ctx)), None)
    speaker = agenda_phase.agenda_speaker(state)
    if speaker is None:
        return None
    if agenda.step is AgendaStep.TIEBREAK:
        return AgendaDecide(player_id=speaker, outcome=(agenda.tied or agenda.outcomes or [""])[0])
    if agenda.step is AgendaStep.COUNTED:
        return AgendaConfirm(player_id=speaker)
    if agenda.unresolvable:
        return AgendaDiscard(player_id=speaker)
    voter = agenda_phase.current_voter(state)
    if voter is None:
        return None
    if agenda_phase.required_outcomes(state, voter):
        return _cheapest_required_vote(copy, voter)
    return AgendaAbstain(player_id=voter)


def _resolve_agendas(
    copy: simulate.Table,
    weights: dict[str, float],
    earlier_agenda_share: float,
    *,
    number_before: int,
    last_agenda: int,
    votes_before: dict[str, list[tuple[str, str]]],
    executive: bool = False,
) -> tuple[bool, dict[str, float]]:
    """Play out the open agenda with safe defaults (``_agenda_step``) and price its votes.

    Nobody reacts inside the simulation, so every window a step opens passes before the next one
    (``simulate.pass_open_windows``). Returns ``(resolved, adjustments)``: planets taken from the
    APPLIED votes (never guessed from exhaustion changes, which an agenda effect could undo; only
    vote planets are ever un-exhausted, never one the effect itself exhausted) spent on the last
    agenda of the phase are un-exhausted for the evaluation - they cost nothing further - while
    planets spent on an earlier agenda keep only ``earlier_agenda_share`` of their exhausted
    charge (they ready at the phase end and only lose their later votes, R51), credited back per
    owner. An Executive Order agenda never readies its planets, so its spends keep the full
    exhausted charge.
    """
    spends: dict[tuple[int, str], set[str]] = {}
    seen_votes: set[tuple[int, str]] = set()

    def record_votes(number: int, votes: dict[str, list[tuple[str, str]]]) -> None:
        for pid, planets in votes.items():
            if (number, pid) in seen_votes:
                continue
            seen_votes.add((number, pid))
            for planet_id, owner in planets:
                spends.setdefault((number, owner), set()).add(planet_id)

    record_votes(number_before, votes_before)
    resolved = False
    for _ in range(_MAX_AGENDA_STEPS):
        agenda = copy.state.agenda
        if agenda is None:
            resolved = True  # an Executive Order agenda ended by resolving
            break
        # Before anything else moves: the next step may land an outcome that changes who owns a
        # planet just spent (the candidate's own vote included).
        record_votes(agenda.agenda_number, _votes_with_owners(copy.state))
        if agenda.step in _NO_OPEN_VOTE or agenda.agenda_number > number_before:
            resolved = True  # the effect has landed; the next agenda is not priced here
            break
        try:
            if simulate.pass_open_windows(copy):
                continue  # closing a window may itself have moved the agenda on
            action = _agenda_step(copy)
            if action is None:
                break
            copy.apply(action)
        except (ValueError, ActorError):
            break  # a refusal stops the play-out; ``lookahead`` reports it

    adjustments: dict[str, float] = {}
    exhausted_share = max(0.0, -float(weights.get("exhausted_planets", 0.0)))
    for (number, owner), spent_planets in spends.items():
        player = copy.state.players.get(owner)
        if player is None:
            continue
        if number >= last_agenda and not executive:
            # Last agenda of the phase: planets ready again at the phase end, so
            # the spend costs nothing further. An Executive Order agenda is NOT
            # followed by a readying - its spends stay exhausted in full.
            # announce=False: a simulated readying must not fire COMPONENT_READIED -
            # Checks and Balances would ready 3 more planets in the priced copy (T-0903).
            exhaust.ready_planets(copy.state, owner, spent_planets, announce=False)
        elif number < last_agenda and earlier_agenda_share < 1.0 and exhausted_share > 0.0:
            credit = 0.0
            for planet_id in spent_planets:
                if planet_id in oceans.OCEAN_CARDS:
                    continue  # no charge (see exhausted_planets_value), so no credit
                stats = planet_stats.planet_stats(copy.state, copy.context().registry, planet_id)
                if stats is not None:
                    credit += max(stats.resources, stats.influence)
            adjustments[owner] = (
                adjustments.get(owner, 0.0)
                + (1.0 - earlier_agenda_share) * exhausted_share * credit
            )
    return resolved, adjustments


def _in_own_action(state: GameState, player_id: str) -> bool:
    """Whether the player is inside a multi-step action of their own (so it is worth playing on)."""
    return state.active_player_id == player_id and (
        state.tactical_step is not None
        or state.pending_strategy is not None
        or state.invasion is not None
        or state.active_combat is not None
        or state.exploration is not None
    )


def _continuation_pick(candidates: list[Action], rng: Random) -> Action:
    """A seeded pick among the candidates that act, else the first way to advance the step."""
    acting = [
        action
        for action in candidates
        if action.kind not in _ENDING and action.kind not in _SKIP_STEP
    ]
    if not acting:
        acting = [action for action in candidates if action.kind not in _ENDING] or candidates
    return rng.choice(acting)


def aggregate(
    samples: list[dict[int, float]], count: int
) -> tuple[dict[int, float], list[int], list[int]]:
    """``(mean value, rejected, untried)`` from the samples that are compared.

    A candidate rejected in one sample but accepted in another keeps the mean of its ACCEPTED
    values; rejected in every compared sample = last. ``untried`` = the budget never reached it.
    """
    totals: dict[int, float] = {}
    counts: dict[int, int] = {}
    seen: set[int] = set()
    for sample in samples:
        for index, value in sample.items():
            seen.add(index)
            if value == float("-inf"):
                continue
            totals[index] = totals.get(index, 0.0) + value
            counts[index] = counts.get(index, 0) + 1
    scores = {index: totals[index] / counts[index] for index in totals}
    rejected = sorted(seen - scores.keys())
    untried = [index for index in range(count) if index not in seen]
    return scores, rejected, untried


def _order(
    scores: dict[int, float], rejected: list[int], untried: list[int]
) -> tuple[int, ...]:
    """Candidate indices: best mean first, ties in generator order, untried, then rejected."""
    best_first = sorted(scores, key=lambda index: (-scores[index], index))
    return tuple([*best_first, *untried, *rejected])


def _novelty_first(
    legal: Sequence[Action],
    scores: dict[int, float],
    order: tuple[int, ...],
    seen: frozenset[str],
    observation: Observation,
    rng: Random,
) -> tuple[tuple[int, ...], bool]:
    """Move one accepted, non-ending candidate whose signature is unseen to the front.

    The rarest kind among the unseen pool wins (ties by kind name, deterministic); one
    candidate of that kind is picked with the seeded RNG. Returns the order unchanged and
    ``False`` when every accepted non-ending candidate was seen.
    """
    pool = [
        index
        for index in sorted(scores)
        if legal[index].kind not in _ENDING
        and action_signature(legal[index], observation) not in seen
    ]
    if not pool:
        return order, False
    by_kind: dict[str, list[int]] = {}
    for index in pool:
        by_kind.setdefault(legal[index].kind, []).append(index)
    rarest = min(by_kind, key=lambda kind: (len(by_kind[kind]), kind))
    chosen = rng.choice(by_kind[rarest])
    return (chosen, *(index for index in order if index != chosen)), True


def _explore_first(
    legal: Sequence[Action],
    scores: dict[int, float],
    order: tuple[int, ...],
    rng: Random,
) -> tuple[int, ...]:
    """Move one random-kind accepted, non-ending candidate to the front (explore mode)."""
    accepted = sorted(scores)
    pool = [index for index in accepted if legal[index].kind not in _ENDING] or accepted
    if not pool:
        return order
    by_kind: dict[str, list[int]] = {}
    for index in pool:
        by_kind.setdefault(legal[index].kind, []).append(index)
    chosen = rng.choice(by_kind[rng.choice(sorted(by_kind))])
    return (chosen, *(index for index in order if index != chosen))


__all__ = ["NAME", "aggregate", "greedy", "lookahead"]

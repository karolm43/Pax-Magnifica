"""Binding deals — deal terms performed together with a transaction table (RULES.md 47.7).

Rule (``docs/rules_tirules/R_deals.md``): a deal is binding only when its terms can be resolved
immediately; then the players must adhere to it. "Only the terms of the deal that a player can
immediately perform, even without the deal taking place, are binding." Everything else (a promise
about the future, about dice, about an action card's result) is non-binding table talk — the
engine does not record it (chat, RULES.md 47.6).

So the engine models ONLY binding terms: each side of a transaction table may carry
``deal_terms`` (``{"kind": ..., ...}`` dicts) — things that side commits to do right now. They are
validated by a DRY RUN on a clone of the current state (= "performable even without the deal")
when placed, and performed for real, atomically with the exchange, when both sides are Ready.

Term kinds are registered by hooks (``register_term``) — the core knows only ``promissory``
(play a note already in hand, R_deals notes 3.1). Faction asymmetry (Slumberstate Computing's
sleeper permission) lives in its faction module. Known NON-binding kinds are rejected with the
ruling as the reason (``NON_BINDING``). Functions are PURE (``state -> state`` on a clone).
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from typing import Any

from src.core import promissory_play, rules_hooks
from src.core.game_state import GameState

# ``apply(state, registry, giver, partner, term) -> new state`` — pure; ValueError = not possible.
TermFn = Callable[[GameState, Any, str, str, Mapping[str, Any]], GameState]

PROMISSORY = "promissory"

_KINDS: dict[str, TermFn] = {}

# ``offers(state, registry, giver, partner) -> [offer]`` — what ``giver`` could commit right now
# (UI deal-term editor). An offer: ``{"kind", "label", "term": {...}}`` plus, for a term that
# names a planet, ``"pick": "planet"`` and ``"targets": [planet ids]`` (picked on the map; the UI
# puts the chosen id under ``term["planet"]``) and optionally ``"ref": [kind, id]`` (description).
OfferFn = Callable[[GameState, Any, str, str], list[dict[str, Any]]]

_OFFERS: dict[str, OfferFn] = {}

# Deal terms that can never be binding (R_deals 3.1 / 4 and the faction rulings quoting it).
NON_BINDING: dict[str, str] = {
    "action_card": (
        "The results of playing an action card are not instantaneous and cannot be guaranteed - "
        "they cannot be part of a binding deal."
    ),
    "pillage_waiver": (
        "Pillage is decided only after the transaction is resolved - a deal not to use it is "
        "non-binding."
    ),
    "vote": (
        "Voting deals are never binding - agree on your votes out loud."
    ),
    "passage": (
        "A deal cannot allow ships to move through a system that contains another player's ships."
    ),
    "future": (
        "Terms that cannot be resolved immediately (later votes, Space Cannon before ships move, "
        "anything after dice are rolled) are non-binding - agree on them in chat."
    ),
}


def register_term(kind: str) -> Callable[[TermFn], TermFn]:
    """Registers a binding deal term kind (hook modules; one function = dry run + execution)."""

    def decorate(fn: TermFn) -> TermFn:
        _KINDS[kind] = fn
        return fn

    return decorate


def register_term_offers(kind: str) -> Callable[[OfferFn], OfferFn]:
    """Registers the offer provider of a binding term kind (what the editor lists)."""

    def decorate(fn: OfferFn) -> OfferFn:
        _OFFERS[kind] = fn
        return fn

    return decorate


def term_offers(state: GameState, giver: str, partner: str) -> list[dict[str, Any]]:
    """Binding deal terms ``giver`` could commit to ``partner`` right now (UI editor, 47.7).

    Each provider returns only offers that pass the dry run, so the editor never lists a term the
    table would refuse. No registry bound = no offers.
    """
    rules_hooks.ensure_loaded()
    registry = rules_hooks.bound_registry()
    if registry is None or giver not in state.players or partner not in state.players:
        return []
    offers: list[dict[str, Any]] = []
    for kind in sorted(_OFFERS):
        offers.extend(_OFFERS[kind](state, registry, giver, partner))
    return offers


def term_kinds() -> list[str]:
    """Registered (binding) term kinds."""
    rules_hooks.ensure_loaded()
    return sorted(_KINDS)


def _registry() -> Any:
    registry = rules_hooks.bound_registry()
    if registry is None:
        raise ValueError("Static data registry is not bound.")
    return registry


def _apply_one(
    state: GameState, giver: str, partner: str, term: Mapping[str, Any]
) -> GameState:
    kind = str(term.get("kind") or "")
    if kind in NON_BINDING:
        raise ValueError(NON_BINDING[kind])
    rules_hooks.ensure_loaded()
    fn = _KINDS.get(kind)
    if fn is None:
        raise ValueError(f"Unknown deal term: {kind or '(none)'}.")
    return fn(state, _registry(), giver, partner, term)


def perform(
    state: GameState, giver: str, partner: str, terms: Sequence[Mapping[str, Any]]
) -> GameState:
    """``giver`` performs their ``terms`` for ``partner`` in order (pure; ValueError = abort)."""
    for term in terms:
        state = _apply_one(state, giver, partner, term)
    return state


def validate(
    state: GameState,
    giver: str,
    partner: str,
    terms: Sequence[Mapping[str, Any]],
    given_note: str | None = None,
) -> None:
    """Dry run: every term must be performable RIGHT NOW (binding, R_deals 3 / notes 1).

    ``given_note`` = the promissory note ``giver`` puts on the same table - it cannot be both
    given away and played.
    """
    for term in terms:
        if term.get("kind") == PROMISSORY and given_note and term.get("note") == given_note:
            raise ValueError("You cannot both give away and play the same promissory note.")
    perform(state, giver, partner, terms)


@register_term(PROMISSORY)
def _play_note(
    state: GameState, registry: Any, giver: str, _partner: str, term: Mapping[str, Any]
) -> GameState:
    """The giver plays a promissory note ALREADY in their hand, with the agreed targets.

    R_deals notes 3.1 (binding: the resolver already has it and can resolve it immediately) and
    2.1 (non-binding: before the note has been transacted - it is not in the hand yet).
    """
    note = str(term.get("note") or "")
    if note not in state.players[giver].private.promissory_notes:
        raise ValueError(
            "A deal about a promissory note you do not hold yet is non-binding - "
            "only a note already in your hand can be played as part of a deal."
        )
    params = term.get("params")
    new_state, _implemented = promissory_play.play(
        state, registry, giver, note, dict(params) if isinstance(params, Mapping) else {}
    )
    return new_state


@register_term_offers(PROMISSORY)
def _note_offers(
    state: GameState, registry: Any, giver: str, partner: str
) -> list[dict[str, Any]]:
    """Notes in the giver's hand that can be played right now without further choices."""
    offers: list[dict[str, Any]] = []
    for note in sorted(set(state.players[giver].private.promissory_notes)):
        term = {"kind": PROMISSORY, "note": note}
        try:
            perform(state, giver, partner, [term])
        except ValueError:
            continue  # blocked now, or the note needs targets the deal cannot fix in advance
        try:
            template, _owner = promissory_play.resolve(state, registry, note)
            name = promissory_play.note_def(registry, template).name or note
        except ValueError:
            name = note
        offers.append({
            "kind": PROMISSORY, "label": f"Play {name} now", "term": term,
            "ref": ["promissory", note],
        })
    return offers

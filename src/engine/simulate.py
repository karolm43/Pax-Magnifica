"""Bot simulation (RULES.md 65.2, 65.3): a private table and a fair determinized state.

``Table`` plays a game forward through the same ``apply_and_settle`` the server commits
(65.1). It carries no statistics: the arena (T-0010) and algorithms here both use it.

``determinize`` turns an ``Observation`` into a full, playable ``GameState`` consistent with it:
every hidden deck placeholder and every foreign hand card is drawn from the cards the observer
has NOT seen. It reads only the observation (never the true state), so two true states that
differ only in hidden cards and deck order determinize identically for one seed.

Hands, decks and the seed are filled BEFORE offers are settled: declining a redacted foreign
offer may resume an engine flow (close a window, continue a step, draw or roll), which must
happen on the fully filled, seeded state - never on the projection (a placeholder could move or
the dice would use seed 0).

Assumption for playability: a foreign offer arrives with its hidden context redacted (empty
``ctx``/``label``), so its form cannot be rebuilt and answering it could raise inside
``core/offers``. The determinized state resolves every such offer with the safe default
(decline a "may" offer, RULES.md 65.4); a mandatory offer without context is dropped through
``triggers.park_offers`` (nobody can answer it), which leaves the playout waiting instead of
raising. Consequently ``project_strict(determinize(obs), viewer)`` equals the observation when
there are no foreign offers; with them only the settled consequences differ.
"""

from __future__ import annotations

import random
from collections.abc import Callable, Collection, Iterator, Sequence
from dataclasses import dataclass
from typing import Any, get_args, get_origin

from src.core import (
    board_graph,
    cooperative,
    exploration,
    game_setup,
    objectives,
    offers,
    reaction_window,
    rules_hooks,
    state_grid,
    step_settle,
    triggers,
    turn_flow,
)
from src.core.actor import ActorError
from src.core.game_state import ControlType, GameState, PlayerPrivateState
from src.core.hex_grid import HexGrid
from src.core.registry import StaticDataRegistry
from src.core.visibility import HIDDEN_CARD, fill_hidden
from src.engine.actions import (
    Action,
    EngineContext,
    HeldPass,
    HeldRelease,
    ReactionPauseRelease,
    apply_and_settle,
)
from src.engine.actions_social import ReactionPausePass
from src.engine.legal import legal_actions
from src.engine.observation import Observation, observe

Policy = Callable[[str, Sequence[Action]], Sequence[Action]]
"""Try order of one seat: ``policy(player_id, legal) -> actions`` (first accepted one is played)."""

_CLOCK_EPSILON = 0.001
"""Jump a hair past a reaction window's end so ``expired`` is unambiguously true."""

_MAX_WINDOW_STEPS = 32
"""Passes and releases ``pass_open_windows`` plays before it gives up on a chain of windows."""

_NEUTRAL_PAD = ""
"""Marker for counted private lists that are not cards of this state (another player's notes)."""

_CARD_HANDS = ("action_cards", "secret_objectives", "secret_candidates", "promissory_notes")
"""Hands ``fill_hidden`` fills exactly; ``_pad_private`` never pads them (no "" in a hand)."""


@dataclass
class Table:
    """A game being played forward on a private copy (no rules of its own)."""

    state: GameState
    grid: HexGrid
    registry: StaticDataRegistry
    now: float = 0.0

    def context(self) -> EngineContext:
        # Bindings are O(1) ContextVar sets outside the legal/apply loops; binding per call
        # keeps the table's own registry/grid visible even if two tables share one task
        # (T-0833). The provider yields a COPY (T-0028: hooks may sync anomalies on it).
        rules_hooks.bind_registry(self.registry)
        board_graph.bind_grid_provider(lambda: self.grid.copy())
        return EngineContext(registry=self.registry, grid=self.grid, now=self.now)

    def iter_seats(self) -> Iterator[tuple[str, list[Action]]]:
        """Yields seats with candidates one at a time, in seating order (lazy on purpose).

        Building one seat's observation and candidates is the main cost of a playout, so the
        caller must be able to stop after the first seat it uses instead of computing them all.
        """
        ctx = self.context()
        for pid in self._seat_order():
            legal = legal_actions(observe(self.state, ctx, pid), ctx)
            if legal:
                yield pid, legal

    def seats_to_move(self) -> list[tuple[str, list[Action]]]:
        """Players who have a candidate right now, in seating order, with their candidates."""
        return list(self.iter_seats())

    def apply(self, action: Action) -> GameState:
        """Plays one full move (action + settlement), exactly like a server commit.

        The map follows the state after every step, like ``AppContext.current_grid`` does for
        the server (T-0028): a gravity rift from a Dimensional Tear, a flipped Wormhole Nexus
        or a replaced tile would otherwise make the arena and the playouts move on a stale map
        (the ``last_move.anomalies`` the replay draws came from a different grid than the
        server's). ``sync_layers`` mutates only the copy this table owns.
        """
        self.state = apply_and_settle(self.state, self.context(), action)
        self.grid = state_grid.sync_layers(self.grid.copy(), self.state, self.registry)
        return self.state

    def advance_clock(self) -> bool:
        """Closes a reaction window (reaction pause / hold-play) by moving just past its end.

        Only those two windows are timers; anything else waits for a player. The real end comes
        from ``reaction_window.ends_at``, never a hardcoded duration. ``False`` = no window to
        close: none is open, it waits for a player, or the clock already passed it.
        """
        ends = [
            end
            for window in (self.state.reaction_pause, self.state.held_play)
            if window is not None
            and (end := reaction_window.ends_at(self.state, window)) is not None
        ]
        if not ends:
            return False
        end = max(ends)
        if self.now > end:
            return False
        self.now = end + _CLOCK_EPSILON
        # Time passing is a commit of its own: the server lapses unanswered boost requests in
        # the middleware before the next action (RULES.md 54.15), so after this jump the state
        # must not keep an offer nobody can answer any more (arena seed 1: the bot was offered
        # accept/decline for a request that had already lapsed).
        lapsed = cooperative.expire(self.state, self.now)
        if lapsed is not self.state:
            self.state = step_settle.settle_step(
                lapsed, self.registry, self.now, "boost:expire", before=self.state
            )
        return True

    @property
    def finished(self) -> bool:
        return self.state.winner_id is not None

    def _seat_order(self) -> list[str]:
        return _seat_order(self.state)


def pass_open_windows(table: Table) -> bool:
    """Let every open reaction window pass on a simulated table: nobody reacts there.

    A protective pause or a Sabotage hold blocks every later step. A window with an end of its
    own is closed by the table's clock and core's release. Without one it waits for a person
    (``reaction_window.unlimited``: fewer than two human seats), so that person passes. Both go
    through ``Table.apply``, so core resolves a held card and settles exactly like a server
    commit; only this table's state and clock move. Closing one window may open the next: they
    all pass, up to ``_MAX_WINDOW_STEPS``. Returns whether a window was open.
    """
    was_open = False
    for _ in range(_MAX_WINDOW_STEPS):
        state = table.state
        # The hold first: core refuses to pass a pause while a played card waits.
        window = state.held_play or state.reaction_pause
        if window is None:
            break
        was_open = True
        held = state.held_play is not None
        if reaction_window.ends_at(state, window) is None:
            person = next(
                pid
                for pid in window.eligible
                if pid not in window.passed
                and pid in state.players  # an eliminated player stays listed in an open window
                and state.players[pid].control_type is ControlType.HUMAN
            )
            table.apply(
                HeldPass(player_id=person) if held else ReactionPausePass(player_id=person)
            )
            continue
        table.advance_clock()
        seat = table._seat_order()[0]
        table.apply(HeldRelease(player_id=seat) if held else ReactionPauseRelease(player_id=seat))
    return was_open


def _seat_order(state: GameState) -> list[str]:
    seats = [pid for pid in state.seating_order if pid in state.players]
    return seats or sorted(state.players)


def playout(
    table: Table,
    policy: Policy,
    *,
    max_steps: int,
    stop: Callable[[GameState], bool] | None = None,
) -> int:
    """Lets the first seat with a legal move play, repeating; returns the number of moves played.

    ``policy`` gives the try order of a seat; an action rejected by the rules falls through to
    the next one. When nobody can move, a reaction window is advanced; otherwise the playout
    stops (stall, ``max_steps`` or ``stop``).
    """
    steps = 0
    for _ in range(max_steps):
        if table.finished:
            break
        if stop is not None and stop(table.state):
            break
        if _play_one(table, policy):
            steps += 1
            continue
        if table.advance_clock():
            continue
        break
    return steps


def _play_one(table: Table, policy: Policy) -> bool:
    for pid, legal in table.iter_seats():  # lazy: seats after the accepted move are not computed
        for action in policy(pid, legal):
            try:
                table.apply(action)
            except (ValueError, ActorError):
                continue
            return True
    return False


# --- Determinization --------------------------------------------------------------------------


def determinize(observation: Observation, ctx: EngineContext, rng: random.Random) -> GameState:
    """A full playable state consistent with ``observation`` (RULES.md 65.2).

    Hidden deck placeholders and foreign hands are filled from the cards the observer has not
    seen: the game's setup pools (built by the same ``core`` functions that seed the decks)
    minus every card in a real location (hands, decks, discards, play areas, laws, attachments,
    purged, revealed/scored objectives, peeks). Ids that only appear as loose strings (chronicle,
    logs, labels) are used only as a last resort, so a card shown and shuffled back never makes
    the deal short. Counts of every hand and deck stay the same, every unique card appears at
    most once, and ``rng_seed`` becomes a non-zero number drawn from ``rng``. The input state is
    never mutated.

    The cards and the seed are filled first; then redacted foreign offers are settled (the safe
    default, RULES.md 65.4), so a resumed flow draws/rolls on a real, seeded state. Without
    foreign offers ``project_strict`` of the result equals the observation; with them only the
    settled consequences differ. See the module docstring.
    """
    view = observation.view
    registry = ctx.registry
    viewer = observation.player_id

    pools = _pools(view, registry)
    hard, soft = _located_ids(view, registry, pools)
    seen = _visible_strings(view)
    loose = {
        kind: (seen.intersection(cards) - hard[kind] - soft[kind])
        for kind, cards in pools.items()
    }
    placed: dict[str, set[str]] = {kind: set() for kind in pools}

    hands = _draw_hands(view, viewer, pools, hard, soft, loose, placed, rng)
    decks = _draw_decks(view, viewer, pools, hard, soft, loose, placed, rng)
    # Fill FIRST: settling a redacted offer can resume a flow (close a window, continue a step,
    # draw or roll). On the projection that would move a placeholder and roll with seed 0; on
    # the filled state it is an ordinary, deterministic consequence.
    state = fill_hidden(
        view, hands=hands, decks=decks, rng_seed=rng.randint(1, 2**31 - 1)
    )
    _pad_bookkeeping(state, view, viewer)
    state, dropped = _settle_redacted_offers(state, ctx, viewer)
    if dropped:
        dropped_ids = set(dropped)
        triggers.park_offers(
            state, [offer for offer in state.pending_offers if offer.id in dropped_ids]
        )
    if (
        state.agenda is not None
        and state.agenda.pending_riders
        and turn_flow.agenda_decisions_reason(state) is None
    ):
        # Declining/parking a foreign offer can close the agenda's last open decision; riders
        # wait for that and settle on the filled, seeded state (R51, R_agenda_phase 58).
        state = step_settle.settle_step(state, ctx.registry, ctx.now, "determinize")
    return state


def _pools(state: GameState, registry: StaticDataRegistry) -> dict[str, list[str]]:
    """Full setup pools per category, built by the same ``core`` functions the setup uses."""
    pools = {
        "action": objectives.deck_card_ids(registry, "action_card", state),
        "secret": objectives.deck_card_ids(registry, "secret_objective", state),
        "agenda": objectives.deck_card_ids(registry, "agenda", state),
        "relic": objectives.deck_card_ids(registry, "relic", state),
        "stage1": objectives.deck_card_ids(registry, "public_stage_1_objective", state),
        "stage2": objectives.deck_card_ids(registry, "public_stage_2_objective", state),
        "promissory": _dealt_promissory_notes(state, registry),
    }
    for deck in state.decks.exploration_deck:
        pools[f"explore:{deck}"] = exploration.deck_card_ids(registry, deck, state)
    return pools


def _dealt_promissory_notes(
    state: GameState, registry: StaticDataRegistry
) -> list[str]:
    """The union of notes ``game_setup.deal_promissory_notes`` gave the seats of THIS game."""
    notes: list[str] = []
    for player in state.players.values():
        if player.color is not None:
            notes.extend(game_setup.common_promissory_note_ids(registry, player.color))
        faction = registry.factions.get(player.faction) if player.faction else None
        if faction is not None:
            notes.extend(note for note in faction.promissory_notes if note not in notes)
    return list(dict.fromkeys(notes))


def _located_ids(
    state: GameState, registry: StaticDataRegistry, pools: dict[str, list[str]]
) -> tuple[dict[str, set[str]], dict[str, set[str]]]:
    """Card ids in real locations: ``hard`` (that category's zone) and ``soft`` (elsewhere).

    ``soft`` covers mixed piles (purged, the common play area) whose category cannot be told
    from the id alone; such an id must not be dealt again in a normal game, but it is a weaker
    "seen" than a card lying in its own deck/hand/discard.
    """
    hard: dict[str, set[str]] = {kind: set() for kind in pools}
    soft: dict[str, set[str]] = {kind: set() for kind in pools}
    explore_kinds = [kind for kind in pools if kind.startswith("explore:")]

    def put(kind: str, values: Collection[Any], *, soft_location: bool = False) -> None:
        target = soft if soft_location else hard
        if kind in target:
            target[kind].update(value for value in values if isinstance(value, str))

    def put_explore(values: Collection[Any]) -> None:
        for kind in explore_kinds:  # ids are unique across exploration decks
            put(kind, values)

    for player in state.players.values():
        private = player.private
        put("action", private.action_cards)
        put("action", player.skimmed_action_cards)
        put("secret", private.secret_objectives)
        put("secret", private.secret_candidates)
        put("secret", player.scored_secrets)
        for revealed in private.revealed_secrets.values():
            put("secret", revealed)
        put("promissory", private.promissory_notes)
        put("promissory", player.promissory_notes_in_play)
        put("relic", player.relics)
        put_explore(player.relic_fragments)
        put_explore(player.frontier_cards)
        put("agenda", private.agenda_peek)
        put("agenda", private.agenda_peek_bottom)
    decks = state.decks
    put("action", decks.action_card_deck)
    put("action", decks.action_card_discard)
    put("secret", decks.secret_objective_deck)
    put("agenda", decks.agenda_deck)
    put("agenda", decks.agenda_discard)
    put("agenda", decks.agenda_laws)
    put("relic", decks.relic_deck)
    put("relic", decks.relic_discard)
    for pile in decks.exploration_deck.values():
        put_explore(pile)
    for pile in decks.exploration_discard.values():
        put_explore(pile)
    for pile in state.planet_attachments.values():
        put_explore(pile)
    for pile in state.legendary_cards.values():
        put("action", pile)
    for pile in state.salvage_yard_borrowed.values():
        put("action", pile)
    if state.held_play is not None:
        put("action", [state.held_play.card_id])
    agenda = state.agenda
    if agenda is not None:
        put("agenda", [agenda.agenda_id, agenda.covert_card, agenda.resolving, agenda.revote_law])
        put("agenda", [rider.card for rider in agenda.pending_riders])
        put("agenda", [agenda.executive])
        put("agenda", [row.get("agenda", "") for row in agenda.history], soft_location=True)
    exploration_state = state.exploration
    if exploration_state is not None and exploration_state.current is not None:
        current = exploration_state.current
        put_explore([current.card_id, *current.candidates])
    for kind in pools:
        put(kind, decks.purged, soft_location=True)
        put(kind, decks.common_play_area, soft_location=True)
    revealed = state.objectives.revealed
    for objective in revealed:
        stage = objectives.objective_stage(registry, objective)
        put(f"stage{stage}" if stage is not None else "stage1", [objective])
    scored = state.objectives.scored
    for objective in scored:
        stage = objectives.objective_stage(registry, objective)
        put(f"stage{stage}" if stage is not None else "stage1", [objective])
    put("secret", state.objectives.plot_scored)
    return hard, soft


def _visible_strings(state: GameState) -> set[str]:
    """Every string in the projected state (values and dict keys): loose "seen" candidates."""
    found: set[str] = set()

    def walk(value: Any) -> None:
        if isinstance(value, str):
            found.add(value)
        elif isinstance(value, dict):
            for key, item in value.items():
                if isinstance(key, str):
                    found.add(key)
                walk(item)
        elif isinstance(value, (list, tuple)):
            for item in value:
                walk(item)

    walk(state.model_dump(mode="json"))
    return found


def _draw(
    kind: str,
    cards: Collection[str],
    count: int,
    hard: set[str],
    soft: set[str],
    loose: set[str],
    placed: set[str],
    rng: random.Random,
) -> list[str]:
    """Draws ``count`` ids: real locations first, then loose strings, then soft locations."""
    if count <= 0:
        return []
    chosen: list[str] = []
    universe = set(cards)
    for allowed in (
        universe - hard - soft - loose,
        universe - hard - soft,  # ids seen only as loose strings are the last real choice
        universe - hard,  # mixed piles (purged / common area) may be drawn only to avoid a stall
    ):
        missing = count - len(chosen)
        if missing <= 0:
            break
        pool = [card for card in cards if card in allowed and card not in placed]
        pool = [card for card in pool if card not in chosen]
        rng.shuffle(pool)
        chosen.extend(pool[:missing])
    if len(chosen) < count:
        raise ValueError(
            f"Not enough unseen {kind} cards to rebuild the hidden state "
            f"({len(chosen)} of {count})."
        )
    placed.update(chosen)
    return chosen


def _draw_hands(
    view: GameState,
    viewer: str,
    pools: dict[str, list[str]],
    hard: dict[str, set[str]],
    soft: dict[str, set[str]],
    loose: dict[str, set[str]],
    placed: dict[str, set[str]],
    rng: random.Random,
) -> dict[str, dict[str, list[str]]]:
    """Drawn cards for every foreign hand (``fill_hidden`` puts them back)."""
    hands: dict[str, dict[str, list[str]]] = {}
    for pid in _seat_order(view):
        counts = view.players[pid].hidden_card_counts
        if pid == viewer or not counts:
            continue  # the viewer's own hand is visible; no counts = not a projection
        hands[pid] = {
            "action_cards": _draw(
                "action cards",
                pools["action"],
                counts.get("action_cards", 0),
                hard["action"],
                soft["action"],
                loose["action"],
                placed["action"],
                rng,
            ),
            "secret_objectives": _draw(
                "secret objectives",
                pools["secret"],
                counts.get("secret_objectives", 0),
                hard["secret"],
                soft["secret"],
                loose["secret"],
                placed["secret"],
                rng,
            ),
            "secret_candidates": _draw(
                "secret objectives",
                pools["secret"],
                counts.get("secret_candidates", 0),
                hard["secret"],
                soft["secret"],
                loose["secret"],
                placed["secret"],
                rng,
            ),
            "promissory_notes": _draw(
                "promissory notes",
                pools["promissory"],
                counts.get("promissory_notes", 0),
                hard["promissory"],
                soft["promissory"],
                loose["promissory"],
                placed["promissory"],
                rng,
            ),
        }
    return hands


def _pad_bookkeeping(state: GameState, view: GameState, viewer: str) -> None:
    """Keeps the observable sizes of FOREIGN private lists that are not card hands."""
    for pid, player in state.players.items():
        if pid == viewer or pid not in view.players:
            continue
        counts = view.players[pid].hidden_card_counts
        if counts:
            _pad_private(player.private, counts)


def _pad_private(private: PlayerPrivateState, counts: dict[str, int]) -> None:
    """Pads the remaining counted private lists so the projection's counts stay equal.

    Card hands are filled by ``fill_hidden`` and are NEVER padded here - an empty marker must
    not reach a hand. Only the bookkeeping lists (agenda peeks, muted cards, revealed secrets,
    plot seats) keep their observable length; their contents are the other player's knowledge,
    not cards of this state. A dict field is padded with a value of its OWN type
    (``revealed_secrets`` maps to a list of objectives, ``plot_identities`` to a plot id).
    """
    for name, info in PlayerPrivateState.model_fields.items():
        if info.default_factory not in (list, dict) or name == "claimable_objectives":
            continue
        if name in _CARD_HANDS:
            continue
        want = counts.get(name, 0)
        value: Any = getattr(private, name)
        if isinstance(value, dict):
            while len(value) < want:
                value[f"unknown{len(value)}"] = _pad_value(info.annotation)
            while len(value) > want:
                value.popitem()
            continue
        while len(value) < want:
            value.append(_NEUTRAL_PAD)
        del value[want:]


def _pad_value(annotation: Any) -> Any:
    """Placeholder for one entry of a ``dict``-valued private field, typed like its value.

    ``revealed_secrets`` (``dict[str, list[str]]``) must keep a LIST per entry - a ``""`` there
    made core read a string where it iterates objectives (T-0028). Every other value type takes
    the neutral string marker.
    """
    args = get_args(annotation)
    value_type = args[1] if len(args) > 1 else str
    return [] if get_origin(value_type) is list else _NEUTRAL_PAD


def _draw_decks(
    view: GameState,
    viewer: str,
    pools: dict[str, list[str]],
    hard: dict[str, set[str]],
    soft: dict[str, set[str]],
    loose: dict[str, set[str]],
    placed: dict[str, set[str]],
    rng: random.Random,
) -> dict[str, list[str]]:
    """Drawn cards per deck, in placeholder order (``fill_hidden`` puts them back)."""
    decks: dict[str, list[str]] = {}
    for field, kind, label in (
        ("action_card_deck", "action", "action cards"),
        ("secret_objective_deck", "secret", "secret objectives"),
        ("relic_deck", "relic", "relics"),
    ):
        count = _hidden_count(getattr(view.decks, field))
        if count:
            decks[field] = _draw(
                label, pools[kind], count, hard[kind], soft[kind], loose[kind], placed[kind], rng
            )
    for field, kind, label in (
        ("stage1_deck", "stage1", "stage 1 objectives"),
        ("stage2_deck", "stage2", "stage 2 objectives"),
    ):
        count = _hidden_count(getattr(view.objectives, field))
        if count:
            decks[field] = _draw(
                label, pools[kind], count, hard[kind], soft[kind], loose[kind], placed[kind], rng
            )
    agenda = _draw_agenda(view, viewer, pools, hard, soft, loose, placed, rng)
    if agenda:
        decks["agenda_deck"] = agenda
    for trait, cards in view.decks.exploration_deck.items():
        count = _hidden_count(cards)
        if count:
            kind = f"explore:{trait}"
            decks[f"exploration_deck:{trait}"] = _draw(
                f"{trait} exploration",
                pools[kind],
                count,
                hard[kind],
                soft[kind],
                loose[kind],
                placed[kind],
                rng,
            )
    return decks


def _hidden_count(cards: Sequence[str]) -> int:
    return sum(1 for card in cards if card == HIDDEN_CARD)


def _draw_agenda(
    view: GameState,
    viewer: str,
    pools: dict[str, list[str]],
    hard: dict[str, set[str]],
    soft: dict[str, set[str]],
    loose: dict[str, set[str]],
    placed: dict[str, set[str]],
    rng: random.Random,
) -> list[str]:
    """Cards for the agenda placeholders: the viewer's own peeks stay on top/bottom."""
    count = _hidden_count(view.decks.agenda_deck)
    if count == 0:
        return []
    player = view.players.get(viewer)
    peek: list[str] = []
    bottom: list[str] = []
    if player is not None:
        peek = [card for card in player.private.agenda_peek if card != HIDDEN_CARD]
        bottom = [card for card in player.private.agenda_peek_bottom if card != HIDDEN_CARD]
    peek = peek[:count]
    bottom = bottom[: max(0, count - len(peek))]
    placed["agenda"].update(peek)
    placed["agenda"].update(bottom)
    missing = count - len(peek) - len(bottom)
    drawn = _draw(
        "agenda cards",
        pools["agenda"],
        missing,
        hard["agenda"],
        soft["agenda"],
        loose["agenda"],
        placed["agenda"],
        rng,
    )
    return [*peek, *drawn, *bottom]


def _settle_redacted_offers(
    state: GameState, ctx: EngineContext, viewer: str
) -> tuple[GameState, list[str]]:
    """Settles foreign offers whose hidden context was redacted (see the module docstring).

    Returns the new state and the ids that must be dropped (a mandatory offer nobody can answer,
    or an offer whose own form cannot even be rebuilt from the redacted context - ``KeyError``
    from a hook reading it counts as unanswerable, like ``ValueError``).
    """
    dropped: list[str] = []
    for offer in list(state.pending_offers):
        if offer.player_id == viewer or offer.ctx or offer.label:
            continue
        try:
            offers.offer_view(state, ctx.registry, offer)
        except (KeyError, ValueError):
            dropped.append(offer.id)
            continue
        if offer.mandatory:
            dropped.append(offer.id)
            continue
        try:
            state = offers.decline(state, ctx.grid, ctx.registry, offer.player_id, offer.id)
        except (KeyError, ValueError, ActorError):
            dropped.append(offer.id)
    return state, dropped


__all__ = ["Policy", "Table", "determinize", "pass_open_windows", "playout"]

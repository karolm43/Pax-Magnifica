"""One point for "my units would be destroyed" (RULES.md 43.1a, 52, 57).

X-89 Bacterial Weapon PAX, clause 2: "When 1 or more of your ground forces on a planet would be
destroyed, you may exhaust this card; half of those ground forces, rounded up, are not destroyed."
Metali Void Shielding PAX: "When 1 of your non-fighter ships would be destroyed due to any hit or
effect, you may purge this card to cancel that ship's destruction." The SAME event and the SAME
pause serve both: ``kind="ground"`` (a planet zone, ``survivors`` = half rounded up) and
``kind="ship"`` (the space area, ``survivors`` = 1 - the ship the owner purged the card to keep).
Every site that destroys units asks here BEFORE the units leave the board:

* ``destroy`` - one planned removal (one event for the whole effect, because the card says "1 or
  more"). It batches the losses of every type, asks once and only then removes, so
  ``unit_ops.remove_units`` and its side effects (capture, objectives, ``UNIT_DESTROYED``,
  ``settle_planet``) see the real, reduced count. The owner picks WHICH units survive through the
  offer's form, so the removal is a PAUSE: ``GameState.pending_destruction`` holds the plan and
  the containing operation returns. ``resume`` applies the plan (minus the owner's picks) and
  hands the operation back to its continuation.
* ``ask`` - the site's hits are still waiting for the owner's assignment (combat's Assign Hits
  step, BOMBARDMENT, SPACE CANNON DEFENSE). The owner keeps assigning the rest, so the site keeps
  its own state (``combat.pending_hits``, ``invasion.bombard_pending`` / ``defense_pending``) and
  only the waiting hits shrink. These sites are already paused by their assignment step.

Both fire ``GameEvent.UNITS_WOULD_BE_DESTROYED`` at ``Moment.WHEN``: an optional REPLACE hook is
the "half are not destroyed" card's only code (X-89 is today's only one). ``unit_ops.remove_units``
stays the single low-level removal and knows nothing about it; ``UnitCause.REMOVED`` paths
(capacity, DMZ, exploration) never enter here - the card says "destroyed".

Two knobs a multi-step effect needs:

* ``exact`` - the effect names the very units to destroy (PAX Direct Hit: the ground force that
  used SUSTAIN DAMAGE). The plan takes those states, so a decline destroys that one unit and a
  survivor keeps it.

* ``ships=True`` - the zone is the SPACE AREA and the units are non-fighter ships (combat hits,
  Direct Hit, SPACE CANNON, action cards). The SAME pause record is used; the event's context
  says ``kind="ship"``, so each card's hook can tell the two apart (X-89 is ground-only, Metali
  Void Shielding is ship-only) and the offer's form names ships. ``settle`` is irrelevant in
  space (nothing there controls a planet).

* ``destroyed_by`` - the site destroys the units FOR another player (PAX Direct Hit outside
  combat): the removal keeps that player in ``GameState.destroyed_by`` so kill objectives still
  see the card's player, even when the removal is deferred.

* ``settle=False`` - the caller settles planet control itself, once, after its whole effect (the
  agenda "destroy every ground force / every unit" sites). ``remove_units`` then does not settle
  after each removal, and a pause's ``resume`` removes the same way, so a coexisting player's
  structure is never exposed between two removals of one effect (R_pds/4, R_space_dock/4).
* ``queue=True`` - a pause of the SAME ``effect`` already waits for another owner (several X-89
  owners, e.g. the Ixthian Artifact neighbour losses). The destruction is queued behind that
  pause (``resume["_chain"]``) and asked after it is answered, one owner after another. Every call
  of the effect passes the same ``effect`` key (source component + window) - a missing or
  different key raises ``ValueError`` exactly like an unrelated pause, so one effect can never
  chain onto another's answer. ``_drain`` queues its next item the same way: a continuation that
  opens a new pause of the effect keeps the rest of the queue behind it.

Functions MUTATE the passed state (the caller works on a clone); ``destroy`` returns ``True`` when
the removal is deferred, so the caller stops and lets ``resume`` finish it.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping, Sequence
from typing import TYPE_CHECKING, Any

from src.core import active_effects, triggers, unit_ops, unit_states
from src.core.game_events import Duration, GameEvent, Moment
from src.core.game_state import (
    GameState,
    PendingDestruction,
    PendingDestructionUnit,
    PendingOffer,
)

if TYPE_CHECKING:  # avoid import cycles at module load (battle / offers import this module)
    from src.core.hex_grid import HexGrid
    from src.core.registry import StaticDataRegistry

# Where the would-be losses are waiting for the owner (``ask``) or a planned removal (``destroy``).
SITE_COMBAT = "combat"
SITE_BOMBARD = "bombard"
SITE_DEFENSE = "defense"
SITE_DESTROY = "destroy"

# ``PendingOffer.ctx`` marker: this offer is the point's question, so the site waits for it.
MARK = "would_destroy"

# What the point asks about (``ctx["kind"]``): ground forces on a planet (half survive, X-89) or
# non-fighter ships in the space area (one ship survives, Metali Void Shielding).
GROUND = "ground"
SHIP = "ship"

# Activity trace (``core/activity``): ground forces this point kept from being destroyed.
PREVENTED = "units.destruction_prevented:trace"

# How an operation goes on after a deferred removal: ``resume["tag"]`` -> the module's function.
# Registered by the site that plans a ``destroy`` (parts b/c/d); a tag without a handler only
# applies the removals (the operation had nothing left to do).
Continuation = Callable[[GameState, "HexGrid", "StaticDataRegistry", Mapping[str, Any]], GameState]
_CONTINUATIONS: dict[str, Continuation] = {}


def register_continuation(tag: str) -> Callable[[Continuation], Continuation]:
    """Registers how a paused ``destroy`` continues after its removals (MUTATES the map)."""

    def decorate(fn: Continuation) -> Continuation:
        _CONTINUATIONS[tag] = fn
        return fn

    return decorate


def destroyed_after_sustain(hits: int, units: Iterable[Any], cancels: int) -> int:
    """How many ground forces the pending hits REALLY destroy once SUSTAIN DAMAGE is used.

    One reader for every destruction site (combat, BOMBARDMENT, SPACE CANNON DEFENSE): ``hits`` =
    what the owner must cover, ``units`` = the unit groups that may take them (a ``CombatUnit``
    carries ``.sustainable`` = undamaged units with SUSTAIN DAMAGE), ``cancels`` = hits one use
    cancels (``battle.sustain_cancels``; Non-Euclidean Shielding: 2). The card asks for the losses
    "would be destroyed", so a hit a unit can cancel never opens the offer.
    """
    usable = sum(max(0, int(getattr(unit, "sustainable", 0) or 0)) for unit in units)
    return max(0, int(hits) - usable * max(0, int(cancels)))


def ask(
    state: GameState,
    *,
    player_id: str,
    position: str,
    planet: str,
    destroyed: int,
    site: str,
    hits: int | None = None,
    losses: Sequence[Mapping[str, Any]] | None = None,
    key: str | None = None,
    kind: str = GROUND,
) -> None:
    """Emits the point: "``destroyed`` units would be destroyed" for ``player_id``.

    ``survivors`` = how many of them a card may keep: "half, rounded up" for ground forces
    (X-89), exactly 1 for a non-fighter ship (Metali Void Shielding - "cancel that ship's
    destruction"). ``kind`` tells the cards what the point is about. ``hits`` = the hits the
    owner still has to assign (the hits-based sites). ``losses`` = the planned per-type losses the
    owner picks survivors from (``destroy``). The event fires even when nobody owns such a card
    (a cheap call), so every site is wired the same way.
    """
    if destroyed <= 0:
        return
    survivors = 1 if kind == SHIP else -(-int(destroyed) // 2)
    triggers.fire(
        state,
        GameEvent.UNITS_WOULD_BE_DESTROYED,
        Moment.WHEN,
        subject=player_id,
        ctx={
            "player": player_id,
            "position": position,
            "planet": planet,
            "zone": planet,
            "kind": kind,
            "destroyed": int(destroyed),
            "survivors": survivors,
            "site": site,
            "hits": hits,
            "losses": [dict(loss) for loss in losses or ()],
            "key": key,
            MARK: True,
        },
    )


# ``PendingDestruction.resume`` keys the framework itself adds (site data lives beside them):
# ``_settle`` = the effect settles planet control itself after ALL its removals (the agenda
# "destroy every ground force / every unit" sites), so ``resume`` must remove with
# ``unit_ops.remove_units(settle=False)`` too; ``_effect`` = the effect a queued destruction
# belongs to (source component + window), so ``queue=True`` can only join a pause of the SAME
# effect; ``_chain`` = destructions queued behind this pause, asked one at a time after it is
# answered (several X-89 owners in one effect).
SETTLE_KEY = "_settle"
EFFECT_KEY = "_effect"
CHAIN_KEY = "_chain"
# ``_destroyed_by`` = the player the removal is attributed to (PAX Direct Hit: the card's player
# destroys another player's unit), applied around the removals only.
DESTROYED_BY_KEY = "_destroyed_by"
# What ``resume`` hands the continuation: the owner's survivor picks and the units that really
# left the board (``{base_type: four state counts}``). A site records the truth this way even when
# a survivor changes the count, without re-reading the board.
SURVIVORS_KEY = "_survivors"
REMOVED_KEY = "_removed"
# The continuation runs AFTER the pause's removals (a site that keeps a per-owner queue uses this
# marker, not ``_removed``: a fully cancelled removal leaves nothing there, T-0242).
RESUMED_KEY = "_resumed"


def wait_effect(paused: PendingDestruction) -> str:
    """The effect key a waiting pause belongs to ("" = a standalone pause nobody can join)."""
    return str(paused.resume.get(EFFECT_KEY) or "")


def destroy(
    state: GameState,
    position: str,
    zone: str,
    player_id: str,
    losses: Mapping[str, int],
    *,
    resume: Mapping[str, Any] | None = None,
    settle: bool = True,
    planet_removed: bool = False,
    queue: bool = False,
    effect: str | None = None,
    exact: Mapping[str, unit_states.States] | None = None,
    ships: bool = False,
    destroyed_by: str | None = None,
) -> bool:
    """Destroys ``losses`` (base type -> count) units in ``zone``, asking the point first.

    ``ships=True`` = the units are non-fighter ships in the SPACE AREA (``zone`` is ``"space"``):
    the same event and pause, but the offer keeps exactly 1 ship (Metali Void Shielding). The
    caller passes the whole destroyed plan; a card whose hook only covers ships ignores a plan of
    fighters and removes it at once.

    The whole effect is ONE plan and ONE event. When nobody prevents it the removals run at once
    (identical to a loop over ``unit_ops.remove_units(..., DESTROYED)`); when a card offers to
    keep half, nothing is removed yet: the plan goes to ``state.pending_destruction`` and the
    caller must stop. ``resume["tag"]`` names the operation's continuation
    (``register_continuation``).

    ``settle`` = the caller settles planet control itself, once, after its whole effect (the
    agenda sites): the removals - here and in ``resume`` after a pause - then go through
    ``unit_ops.remove_units(settle=False)``, so no coexisting player's structure is exposed
    between two removals of the same effect (R_pds/4, R_space_dock/4).

    ``planet_removed`` = the SAME effect takes the planet out of the game (Stellar Converter):
    the point is not asked, because no survivor could stay on a planet that leaves play. It is
    site metadata, not card code.

    ``queue`` = a pause already waits for another owner (several X-89 owners in one effect). The
    destruction is then queued behind that pause and asked after it is answered, one owner after
    another. Only a pause of the SAME effect may be joined: ``effect`` names it (the source
    component plus the window, e.g. ``"agenda:artifact:losses"``) and a missing or different key
    raises exactly like an unrelated pause. A site that can be re-entered by its own continuation
    never passes ``queue``: that continuation already asks the next owner.

    ``effect`` = the effect this destruction belongs to; every call of one multi-step effect passes
    the same key (also the plain calls, so a pause they open can be joined). ``None`` is a
    standalone destruction that can never be joined.

    ``exact`` = the very units the effect names (PAX Direct Hit: the ground force that used
    SUSTAIN DAMAGE), base type -> the four state groups. The plan takes those instead of an
    ordinary ``unit_states.pick``, so declining destroys that one unit and a survivor keeps it.

    Returns:
        ``True`` when the removal is deferred (an offer waits), ``False`` when it is done.

    Raises:
        ValueError: Another destruction is already waiting for its owner's answer and this call is
            not a queued member of that same effect (``queue`` without the matching ``effect``).
            One pause record at a time.
    """
    system = state.systems.get(position)
    if system is None or not losses:
        return False
    if state.pending_destruction is not None:
        waiting = state.pending_destruction
        if not queue or not effect or wait_effect(waiting) != effect:
            raise ValueError("Another destruction is already waiting for its owner's answer.")
        _queue_behind(
            waiting, player_id, position, zone, losses, resume, settle, planet_removed, exact,
            effect, ships, destroyed_by,
        )
        return True
    plan = _plan(system, zone, player_id, losses, exact)
    total = sum(_count(entry) for entry in plan)
    if total <= 0:
        return False
    if planet_removed:
        _remove_reported(
            state, position, zone, player_id, plan, (), settle=settle, destroyed_by=destroyed_by
        )
        return False
    asked = _ask_for_plan(state, position, zone, player_id, plan, total, ships)
    if asked is None:
        _remove_reported(
            state, position, zone, player_id, plan, (), settle=settle, destroyed_by=destroyed_by
        )
        return False
    state.pending_destruction = PendingDestruction(
        player=player_id,
        position=position,
        planet=zone,
        losses=[PendingDestructionUnit(**entry) for entry in plan],
        survivors=[],
        resume=_record_resume(resume, settle, effect, destroyed_by),
        offer_id=asked,
    )
    return True


def _record_resume(
    resume: Mapping[str, Any] | None,
    settle: bool,
    effect: str | None = None,
    destroyed_by: str | None = None,
) -> dict[str, Any]:
    """The pause's continuation data, with the framework's own keys added."""
    data: dict[str, Any] = dict(resume or {})
    if not settle:
        data[SETTLE_KEY] = False
    if effect:
        data[EFFECT_KEY] = effect
    if destroyed_by:
        data[DESTROYED_BY_KEY] = destroyed_by
    return data


def _queue_behind(
    paused: PendingDestruction,
    player_id: str,
    position: str,
    zone: str,
    losses: Mapping[str, int],
    resume: Mapping[str, Any] | None,
    settle: bool,
    planet_removed: bool,
    exact: Mapping[str, unit_states.States] | None = None,
    effect: str | None = None,
    ships: bool = False,
    destroyed_by: str | None = None,
) -> None:
    """Adds one destruction to the pause's queue (MUTATES the waiting record)."""
    chain = [dict(item) for item in paused.resume.get(CHAIN_KEY) or ()]
    chain.append(
        {
            "player": player_id,
            "position": position,
            "zone": zone,
            "losses": dict(losses),
            "resume": dict(resume or {}),
            "settle": bool(settle),
            "planet_removed": bool(planet_removed),
            "effect": effect,
            "exact": {base: _states_dict(states) for base, states in (exact or {}).items()},
            "ships": bool(ships),
            "destroyed_by": destroyed_by,
        }
    )
    paused.resume[CHAIN_KEY] = chain


def _states_dict(states: unit_states.States) -> dict[str, int]:
    """A ``unit_states.States`` as a plain dict (the queue lives in ``resume``, saved as JSON)."""
    return {
        "plain": states.plain, "damaged": states.damaged,
        "galvanized": states.galvanized, "both": states.both,
    }


def _ask_for_plan(
    state: GameState,
    position: str,
    zone: str,
    player_id: str,
    plan: Sequence[Mapping[str, Any]],
    total: int,
    ships: bool = False,
) -> str | None:
    """Fires the point for a planned removal; the new offer's id (``None`` = nobody asked)."""
    known = {offer.id for offer in state.pending_offers}
    ask(
        state, player_id=player_id, position=position, planet=zone,
        destroyed=total, site=SITE_DESTROY, losses=plan,
        kind=SHIP if ships else GROUND,
    )
    return next(
        (
            offer.id
            for offer in state.pending_offers
            if offer.id not in known
            and offer.player_id == player_id
            and offer.ctx.get(MARK)
        ),
        None,
    )


def resume(
    state: GameState, grid: HexGrid, registry: StaticDataRegistry
) -> GameState:
    """Finishes a paused ``destroy`` (new state): the removals, then the operation's continuation.

    Called after every offer answer (``offers._resume``). While the point's own offer still
    waits, nothing happens. A record whose offer is gone is applied - the owner declined, or it
    lapsed - so the pause can never hold the units forever. After the continuation, the
    destructions queued behind this pause are asked one at a time (``destroy(queue=True)``).
    """
    paused = state.pending_destruction
    if paused is None:
        return state
    if paused.offer_id and any(o.id == paused.offer_id for o in state.pending_offers):
        return state
    work = state.clone()
    record = work.pending_destruction
    work.pending_destruction = None
    if record is None:  # pragma: no cover - the clone carries the same record
        return work
    removed = _remove_reported(
        work, record.position, record.planet, record.player,
        [loss.model_dump() for loss in record.losses], record.survivors,
        settle=bool(record.resume.get(SETTLE_KEY, True)),
        destroyed_by=record.resume.get(DESTROYED_BY_KEY),
    )
    data = {
        **dict(record.resume),
        SURVIVORS_KEY: list(record.survivors),
        REMOVED_KEY: {base: _states_dict(states) for base, states in removed.items()},
        RESUMED_KEY: True,
    }
    tag = str(record.resume.get("tag") or "")
    continuation = _CONTINUATIONS.get(tag)
    finished = continuation(work, grid, registry, data) if continuation else work
    done = _drain(finished, grid, registry, record.resume)
    # The effect's own note is written by the continuation; the generic one only without it.
    triggers.settle_resumed_use(state, done, record.resume.get(triggers.OWED_NOTE))
    return done


def _drain(
    state: GameState, grid: HexGrid, registry: StaticDataRegistry, resume: Mapping[str, Any]
) -> GameState:
    """Asks the destructions queued behind a pause, one at a time (new state).

    Each queued item is a full ``destroy`` with its own continuation tag, so several X-89 owners
    in one effect are asked one after another. An item that opens its own pause keeps the rest of
    the queue behind that pause. When the item's removal runs at once (nobody can answer), its
    continuation still runs - it has the rest of its own effect to finish, and its resume says
    the queued removal is done.
    """
    chain = [dict(item) for item in resume.get(CHAIN_KEY) or ()]
    while chain:
        item = chain.pop(0)
        item_resume: dict[str, Any] = {
            **dict(item.get("resume") or {}),
            CHAIN_KEY: [dict(rest) for rest in chain],
        }
        if destroy(
            state,
            str(item.get("position") or ""),
            str(item.get("zone") or ""),
            str(item.get("player") or ""),
            item.get("losses") or {},
            resume=item_resume,
            settle=bool(item.get("settle", True)),
            planet_removed=bool(item.get("planet_removed")),
            # A continuation of the previous item may have opened a pause of the SAME effect: the
            # rest of the queue chains behind it (a foreign pause still raises, finding 5).
            queue=True,
            effect=str(item.get("effect") or "") or None,
            exact=_states_from(item.get("exact")),
            ships=bool(item.get("ships")),
            destroyed_by=str(item.get("destroyed_by") or "") or None,
        ):
            return state
        tag = str(item_resume.get("tag") or "")
        continuation = _CONTINUATIONS.get(tag)
        if continuation is not None:
            state = continuation(state, grid, registry, item_resume)
        if state.pending_destruction is not None:
            _queue_rest(state.pending_destruction, chain)
            return state
    return state


def _queue_rest(paused: PendingDestruction, chain: list[dict[str, Any]]) -> None:
    """Keeps the rest of a queue behind a pause a continuation just opened (MUTATES)."""
    if not chain:
        return
    behind = [dict(item) for item in paused.resume.get(CHAIN_KEY) or ()]
    paused.resume[CHAIN_KEY] = [*chain, *behind]


def settle(state: GameState, registry: StaticDataRegistry) -> GameState:
    """Applies a paused ``destroy`` whose offer vanished WITHOUT an answer (new state).

    The owner can be eliminated while the offer waits (or a God-Mode phase skip drops every
    offer). No answer would ever call ``resume``, so the planned units must not stay on the
    board forever: after every step (``core/step_settle``, once elimination dropped the offers)
    the whole plan - minus the owner's picks, should they have answered first - is applied and
    the operation's continuation runs. While the point's own offer still waits nothing happens.
    """
    paused = state.pending_destruction
    if paused is None:
        return state
    if paused.offer_id and any(o.id == paused.offer_id for o in state.pending_offers):
        return state
    from src.core.state_grid import grid_from_state  # local: avoids an import cycle

    return resume(state, grid_from_state(state, registry), registry)


def prevent(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    """The owner keeps ``ctx["survivors"]`` ground forces from being destroyed (MUTATES).

    The card's hook exhausts its source and calls this. For a planned removal the owner's picks
    (``ctx["params"]``) go onto the pause, where ``resume`` applies them; for the hits-based sites
    the hits waiting for the owner shrink at once, and the owner assigns the rest - so the owner
    still picks the survivors there, as in combat today. The visible effect becomes one Activity
    fact (``PREVENTED``).
    """
    survivors = int(ctx.get("survivors") or 0)
    site = str(ctx.get("site") or "")
    kind = str(ctx.get("kind") or GROUND)
    if survivors <= 0:
        return
    units: dict[str, int] = {}
    paused = state.pending_destruction
    if site == SITE_DESTROY:
        picks = _picks(ctx)
        if len(picks) != survivors:
            raise ValueError(f"Choose exactly {survivors} units that survive.")
        if paused is None:
            return
        if kind == SHIP and any(
            not _is_ship_pick(pick, paused.losses) for pick in picks
        ):
            raise ValueError("Choose 1 of your non-fighter ships that survives.")
        paused.survivors = picks
        for loss in paused.losses:
            kept = _kept(loss.model_dump(), picks).total
            if kept:
                units[loss.base_type] = units.get(loss.base_type, 0) + kept
    else:
        _reduce_hits(state, site, ctx, survivors)
    active_effects.add_effect(
        state, PREVENTED, Duration.TURN, owner=player_id,
        data={
            "player": player_id,
            "position": str(ctx.get("position") or ""),
            # A ship rescue has no planet: the feed names the system (T-0242 review). The zone is
            # ``"space"`` and must not be shown as a planet id.
            "planet": "" if kind == SHIP else str(ctx.get("planet") or ""),
            "count": survivors,
            "units": units,
            "kind": kind,
            "silent": True,
        },
    )


def _is_ship_pick(pick: str, losses: Sequence[PendingDestructionUnit]) -> bool:
    """Is ``pick`` a non-fighter ship the pause could keep? (``"destroyer#1"``)."""
    from src.core.unit_catalog import is_space_unit  # local: a leaf import, no cycle

    base_type = pick.partition("#")[0]
    return (
        base_type != "fighter"
        and is_space_unit(base_type)
        and any(loss.base_type == base_type for loss in losses)
    )


def _reduce_hits(state: GameState, site: str, ctx: Mapping[str, Any], survivors: int) -> None:
    """Cuts the hits waiting at the site by ``survivors`` (MUTATES; the owner assigns the rest)."""
    hits = int(ctx.get("hits") or 0)
    player_id = str(ctx.get("player") or "")
    left = max(0, hits - survivors)
    if site == SITE_COMBAT:
        combat = state.active_combat
        if combat is None or player_id not in combat.pending_hits:
            return
        combat.pending_hits[player_id] = left
        combat.card_hits[player_id] = min(combat.card_hits.get(player_id, 0), left)
        return
    invasion = state.invasion
    if invasion is None:
        return
    if site == SITE_BOMBARD:
        key = str(ctx.get("key") or "")
        if key in invasion.bombard_pending:
            if left > 0:
                invasion.bombard_pending[key] = left
            else:
                # No hit is left: the bombardment is resolved like a roll without hits, so
                # ``invasion.advance`` may go on (the one reader of the pending map).
                del invasion.bombard_pending[key]
    elif site == SITE_DEFENSE:
        planet = str(ctx.get("planet") or "")
        if planet in invasion.defense_pending:
            if left > 0:
                invasion.defense_pending[planet] = left
            else:
                # No hit is left: the planet is resolved - the step would otherwise offer the
                # Space Cannon Defense on it again (``_defense_open`` skips resolved planets).
                del invasion.defense_pending[planet]
                invasion.defense_resolved.append(planet)


def holds(
    state: GameState, site: str, *, key: str | None = None, planet: str | None = None
) -> PendingOffer | None:
    """The point's offer still waiting for ``site`` (``None`` when it is answered).

    A hits-based site refuses its own assignment call while its offer waits - the owner must
    answer before the hits are assigned, or the card would save nothing.
    """
    for offer in state.pending_offers:
        ctx = offer.ctx
        if not ctx.get(MARK) or ctx.get("site") != site:
            continue
        if key is not None and ctx.get("key") != key:
            continue
        if planet is not None and ctx.get("planet") != planet:
            continue
        return offer
    return None


def survivors_form(
    state: GameState,
    registry: StaticDataRegistry,
    player_id: str,
    ctx: Mapping[str, Any],
) -> list[dict[str, Any]]:
    """The offer's form for a planned removal: the units that SURVIVE.

    Ground forces (X-89): one option per ground force that would be destroyed (its type, damage
    and galvanization), exactly ceil(losses / 2) survivors. Ships (Metali Void Shielding): one
    option per NON-FIGHTER ship that would be destroyed, exactly 1 survivor - the ship the owner
    keeps ("cancel that ship's destruction"). A hits-based site has no form: its own assignment
    step is where the owner picks (as in combat today).
    """
    from src.core import offer_inputs as oi  # local: the point may run during trigger loading

    if str(ctx.get("site") or "") != SITE_DESTROY:
        return []
    from src.core.unit_catalog import is_space_unit  # local: a leaf import, no cycle

    ships = str(ctx.get("kind") or GROUND) == SHIP
    losses = [loss for loss in ctx.get("losses") or () if isinstance(loss, Mapping)]
    options: list[dict[str, Any]] = []
    for loss in losses:
        base_type = str(loss.get("base_type") or "")
        if ships and (base_type == "fighter" or not is_space_unit(base_type)):
            continue
        for index, damaged, galvanized in _units(loss):
            options.append(
                oi.option(
                    f"{base_type}#{index}",
                    _unit_label(
                        state, registry, player_id, base_type,
                        damaged=damaged, galvanized=galvanized,
                    ),
                    meta={
                        **oi.unit_at(
                            state, player_id, base_type,
                            position=str(ctx.get("position") or ""),
                            planet=str(ctx.get("planet") or ""),
                        ),
                        "damaged": damaged,
                        "galvanized": galvanized,
                        "count": 1,
                    },
                )
            )
    if ships:
        if not options:
            return []  # no non-fighter ship in the plan: the card cannot save anything
        return [
            oi.multi(
                "survivors", "Ship that is not destroyed",
                options, 1, 1,
                hint="The card cancels one ship's destruction - choose which.",
            )
        ]
    if len(options) != sum(_count(loss) for loss in losses):
        return []  # inconsistent plan: ask nothing rather than an impossible form
    survivors = -(-len(options) // 2)
    return [
        oi.multi(
            "survivors", "Ground forces that are not destroyed",
            options, survivors, survivors,
            hint="The card keeps half of them, rounded up - choose which.",
        )
    ]


def _unit_name(
    state: GameState, registry: StaticDataRegistry, player_id: str, base_type: str
) -> str:
    """The owner's variant name (a Corsair, not the generic "Cruiser" under its card)."""
    from src.core.combat import player_variant  # local: combat imports this module's kin

    player = state.players.get(player_id)
    unit = player_variant(registry, player, base_type)
    return str(getattr(unit, "name", "") or base_type)


def _unit_label(
    state: GameState, registry: StaticDataRegistry, player_id: str, base_type: str, *,
    damaged: bool, galvanized: bool,
) -> str:
    """The option's text: the unit and the state it is in (the plan knows both exactly)."""
    flags = ", ".join(
        part for part, flag in (("galvanized", galvanized), ("damaged", damaged)) if flag
    )
    name = _unit_name(state, registry, player_id, base_type)
    return f"{name} ({flags})" if flags else name


# --------------------------------------------------------------------------------- the plan


def _plan(
    system: Any,
    zone: str,
    player_id: str,
    losses: Mapping[str, int],
    exact: Mapping[str, unit_states.States] | None = None,
) -> list[dict[str, Any]]:
    """Per-type losses with the exact units ``unit_ops.remove_units`` would take today.

    ``exact`` names the very units an effect points at (PAX Direct Hit); those are taken first
    and the rest of the count comes from the ordinary pick.
    """
    plan: list[dict[str, Any]] = []
    for base_type, count in sorted(losses.items()):
        if count <= 0:
            continue
        available = unit_states.read(system, zone, player_id, base_type)
        named = (exact or {}).get(base_type)
        taken = _named_pick(available, count, named) if named is not None else (
            unit_states.pick(available, count)
        )
        if taken.total <= 0:
            continue
        plan.append(
            {
                "base_type": base_type,
                "plain": taken.plain,
                "damaged": taken.damaged,
                "galvanized": taken.galvanized,
                "both": taken.both,
            }
        )
    return plan


def _named_pick(
    available: unit_states.States, count: int, named: unit_states.States
) -> unit_states.States:
    """``count`` units, the ``named`` ones first (gone ones: the rest is an ordinary pick).

    The named states are CAPPED to the requested count: a site may pass an ``exact`` state with
    more units than its ``losses`` entry (T-0240 review), and an effect must never destroy more
    than it asked for.
    """
    limit = max(0, min(count, available.total))
    first = unit_states.overlap(available, named)
    if first.total > limit:
        first = unit_states.pick(first, limit)
    missing = limit - first.total
    if missing <= 0:
        return first
    return first + unit_states.pick(available - first, missing)


def _states_from(raw: Any) -> dict[str, unit_states.States]:
    """A queued ``exact`` map read back from ``resume`` (JSON round-trips give plain dicts)."""
    if not isinstance(raw, Mapping):
        return {}
    return {
        str(base): unit_states.States(**{key: int(states.get(key) or 0) for key in (
            "plain", "damaged", "galvanized", "both"
        )})
        for base, states in raw.items()
        if isinstance(states, Mapping)
    }


def _count(loss: Mapping[str, Any]) -> int:
    """Units in a loss entry (the four state groups together)."""
    return sum(
        max(0, int(loss.get(key) or 0)) for key in ("plain", "damaged", "galvanized", "both")
    )


def _split(loss: Mapping[str, Any]) -> dict[str, int]:
    """A loss entry -> the four interchangeable groups (``unit_states.States`` arguments)."""
    return {
        key: max(0, int(loss.get(key) or 0))
        for key in ("plain", "damaged", "galvanized", "both")
    }


def _units(loss: Mapping[str, Any]) -> list[tuple[int, bool, bool]]:
    """``(index, damaged, galvanized)`` of every unit in the loss, in a stable order."""
    parts = _split(loss)
    units: list[tuple[int, bool, bool]] = []
    for key, damaged, galvanized in (
        ("plain", False, False),
        ("damaged", True, False),
        ("galvanized", False, True),
        ("both", True, True),
    ):
        units.extend(
            (len(units) + offset, damaged, galvanized) for offset in range(parts[key])
        )
    return units


def _picks(ctx: Mapping[str, Any]) -> list[str]:
    """The owner's survivor picks from the answer (``ctx["params"]``); a bare value is fine."""
    params = ctx.get("params") or {}
    value = params.get("survivors") if isinstance(params, Mapping) else None
    if isinstance(value, str):
        return [value]
    if not isinstance(value, list):
        return []
    return [str(item) for item in value]


def _kept(loss: Mapping[str, Any], picks: Sequence[str]) -> unit_states.States:
    """The part of a loss the owner keeps (a subset of the plan, by pick value)."""
    base_type = str(loss.get("base_type") or "")
    wanted = set(picks)
    parts = {"plain": 0, "damaged": 0, "galvanized": 0, "both": 0}
    for index, damaged, galvanized in _units(loss):
        if f"{base_type}#{index}" not in wanted:
            continue
        key = (
            "both" if damaged and galvanized
            else "damaged" if damaged
            else "galvanized" if galvanized
            else "plain"
        )
        parts[key] += 1
    return unit_states.States(**parts)


def _remove_reported(
    state: GameState,
    position: str,
    zone: str,
    player_id: str,
    losses: Sequence[Mapping[str, Any]],
    picks: Sequence[str],
    *,
    settle: bool = True,
    destroyed_by: str | None = None,
) -> dict[str, unit_states.States]:
    """``_remove`` with the removal attributed to ``destroyed_by`` (MUTATES; returns what left).

    ``destroyed_by`` is set only around the removals, so ``unit_ops``' kill objectives name the
    effect's player (PAX Direct Hit) and the rest of the state is untouched.
    """
    if not destroyed_by:
        return _remove(state, position, zone, player_id, losses, picks, settle=settle)
    previous = state.destroyed_by
    state.destroyed_by = destroyed_by
    try:
        return _remove(state, position, zone, player_id, losses, picks, settle=settle)
    finally:
        state.destroyed_by = previous


def _remove(
    state: GameState,
    position: str,
    zone: str,
    player_id: str,
    losses: Sequence[Mapping[str, Any]],
    picks: Sequence[str],
    *,
    settle: bool = True,
) -> dict[str, unit_states.States]:
    """Performs the planned removals (minus ``picks`` that survive); ``unit_ops`` does the rest.

    ``settle`` is passed through: False for an effect that settles planet control itself once,
    after its whole effect (``destroy(settle=False)``). Returns the units that really left, by
    type and state group, so a continuation can record the real losses.
    """
    removed: dict[str, unit_states.States] = {}
    system = state.systems.get(position)
    if system is None:
        return removed
    for loss in losses:
        base_type = str(loss.get("base_type") or "")
        planned = unit_states.States(**_split(loss))
        kept = _kept(loss, picks)
        gone = planned - kept
        # The board may have changed while the offer waited: take the planned state groups that
        # are still there, then the same number from the closest remaining states. The count is
        # what the effect asked for, so units are not left behind just because their state moved.
        available = unit_states.read(system, zone, player_id, base_type)
        gone = unit_states.overlap(available, gone)
        missing = planned.total - kept.total - gone.total
        if missing > 0:
            gone = gone + unit_states.pick(available - gone, missing)
        if not gone.valid or gone.total <= 0:
            continue
        unit_ops.remove_units(
            state, system, zone, player_id, base_type, gone.total,
            unit_ops.UnitCause.DESTROYED, picked=gone, settle=settle,
        )
        removed[base_type] = removed.get(base_type, unit_states.States()) + gone
    return removed

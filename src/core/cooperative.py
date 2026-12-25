"""Cooperative ("pull") effects and atomic binding deals - RULES.md 54.15. Pure functions.

Two kinds of out-of-turn effects:

* **Push** (hostile / interrupting): Sabotage, Direct Hit, Cabal's agent... Unchanged: they open
  the timed reaction window with the engine's (bluff) auto-pass (RULES.md 54.11-54.13).
* **Pull** (cooperative): an agent / ability whose "you may" helps ANOTHER player ("that player
  may...", "increase the move value of 1 of that player's ships"). Faction modules register them
  (:func:`register_pull`, :func:`register_pull_component`) with a beneficiary function. When such
  a hook fires on someone else's event the engine does NOT ask the owner - no offer, no window. It
  records a :class:`BoostOffer` the beneficiary may request (``state.boosts``) instead.

The owner decides how the effect is offered (private ``ReactionPrefs.boosts``):

* ``ask`` (default) - the beneficiary requests it, optionally with a payment, and the owner
  accepts or declines (a normal offer to the owner, timed like a reaction window);
* ``standing`` - a request paying at least ``price`` (free for ``free_for``) is accepted at once:
  the offer goes to the requester, who picks the details (e.g. which ship) or cancels;
* ``self`` - only for the owner's own events, never listed for others.

A deal is binding because it resolves immediately (R_deals): accepting runs the payment (a normal
transaction, ``transaction.resolve_transaction`` - neighbours, one per turn) and the effect on ONE
state in ONE step (:func:`accept`). Declined, withdrawn or expired = nothing is transferred.

"Watch / Hold" (:func:`set_watch`): until the end of this combat / turn the owner is offered their
pull effects unprompted, exactly as before this split.

Registration options (:class:`PullSpec`, RULES.md 54.15 e):

* ``mutual`` - the effect also serves the owner (Suffi An's draw, Carth's own commodities, an
  ``ACTION:`` the owner plays on their own units): the owner keeps the normal offer / prompt AND
  the beneficiaries may request it. ``ACTION:`` components are requestable only during the
  owner's turn and use the owner's action (RULES.md 31.8) when the deal is accepted;
* ``target`` / ``target_of`` - the input whose option names the player the effect is used on: a
  deal shows only the requester's options and is accepted only for the requester;
* ``owner_picks`` - the owner chooses the details even under a standing offer (their hand, their
  planets, their capture choice): the accepted request goes to the owner, not the requester.

CONVENTION (every faction module, user decision 2026-11-27): a component that helps, targets or
can be sold to another player ("that player may", "another player", "any player", ACTION used on
someone else) is checked against ``docs/archive/faction_components_checklist.md`` and registered
here with :func:`register_pull` / :func:`register_pull_component` in the same block that
implements it.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from src.core import (
    asks,
    bot_seat,
    offer_inputs,
    reaction_prefs,
    rules_hooks,
    settle_labels,
    variants,
)
from src.core.game_events import GameEvent, Moment, event_point
from src.core.game_state import (
    BoostOffer,
    BoostSetting,
    GameState,
    PassDeclaration,
    PendingOffer,
    Phase,
)
from src.core.messages import UNKNOWN_PLAYER_MESSAGE

if TYPE_CHECKING:
    from src.core.hex_grid import HexGrid
    from src.core.registry import StaticDataRegistry
    from src.core.rules_hooks import Hook

ASK = "ask"
STANDING = "standing"
SELF = "self"
MODES: tuple[str, ...] = (ASK, STANDING, SELF)
WATCH_DURATIONS: tuple[str, ...] = (reaction_prefs.UNTIL_COMBAT, reaction_prefs.UNTIL_TURN)
# Network play: how long the owner may think about a request (user decision 2026-12-23).
ANSWER_SECONDS = 20.0
MAX_PRICE = 20
# ⚠️ ASSUMPTION (54.15 c): a bot owner with ``ask`` accepts any request paying at least this much.
BOT_MIN_PAYMENT = 1
# Context key of a deal offer (``PendingOffer.ctx``).
DEAL = "__deal"
# ``PendingOffer.hook_seq`` of a deal for a window-use component (no event hook behind it).
COMPONENT_HOOK = -1
# Id prefix of a turn-end preview (54.15 f): ``"te:<owner>:<hook seq>"``.
TURN_END_PREFIX = "te:"
# Steps that do not move the game on: boosts recorded before them stay available.
# The seat-covered/seat-returned labels (core/settle_labels) are connection bookkeeping, not
# game moves, so a hand-over switch must not prune boosts recorded before it either.
_KEEP_LABELS = (
    "boost:", "offer:", "reaction-settings", "reaction-pause", "reaction-wait", "transaction",
    "chat", "promise:", "proposal:", "player-undo",
    settle_labels.SEAT_COVERED_PREFIX, settle_labels.SEAT_RETURNED_PREFIX,
)
# The bot engine labels a step ``bot:<action kind>`` (``engine.actions.step_label``): the same
# moves as the HTTP labels above keep boosts too (engine and server must settle identically).
_KEEP_BOT_KINDS = ("bot:offer_accept", "bot:offer_decline", "bot:reaction_pause_release")

BeneficiaryFn = Callable[[GameState, str, Mapping[str, Any]], list[str]]
ComponentBeneficiaryFn = Callable[[GameState, str], list[str]]
# ``(state, owner, option value) -> player the option uses the effect on`` (None = nobody).
TargetFn = Callable[[GameState, str, str], "str | None"]


def option_is_player(_state: GameState, _owner: str, value: str) -> str | None:
    """Default ``target_of``: the option's value is the player id."""
    return value or None


@dataclass(frozen=True)
class PullSpec:
    """How a cooperative effect is offered (module docstring, RULES.md 54.15 e)."""

    beneficiaries: Callable[..., list[str]]
    mutual: bool = False
    target: str | None = None
    target_of: TargetFn = option_is_player
    owner_picks: bool = False


_PULL_HOOKS: dict[str, PullSpec] = {}
_PULL_COMPONENTS: dict[str, PullSpec] = {}
# PAX versions of the same registrations: (źródło modułu, klucz) -> spec (R67.8).
_VARIANT_PULL_HOOKS: dict[tuple[str, str], PullSpec] = {}
_VARIANT_PULL_COMPONENTS: dict[tuple[str, str], PullSpec] = {}


def _bound(registry: StaticDataRegistry | None) -> StaticDataRegistry | None:
    """Explicit registry, or the hooks' bound one for call sites that have none."""
    return registry if registry is not None else rules_hooks.bound_registry()


def _active_spec(
    official: Mapping[str, PullSpec],
    by_variant: Mapping[tuple[str, str], PullSpec],
    registry: StaticDataRegistry | None,
    key: str,
) -> PullSpec | None:
    """Registration in play for ``key`` (the PAX one when its source replaced the component)."""
    if registry is not None:
        current = registry.variant_replaced.get(key)
        if current is not None:
            found = by_variant.get((current, key))
            if found is not None:
                return found
            if not variants.official_active(registry, key):
                return None
    return official.get(key)


def spec_for(
    covers: str,
    *,
    component: bool | None = None,
    registry: StaticDataRegistry | None = None,
) -> PullSpec | None:
    """The registration of a cooperative effect (``None`` = not cooperative).

    ``component``: ``True`` = the window-use / ``ACTION:`` registration, ``False`` = the event
    hook one, ``None`` = either. One key may have both (Deepgloom Executable: the Scheming
    allowance is a hook, lending Stall Tactics a window use).

    ``registry``: the game's static data - a PAX game gates the official registration off; omitted
    falls back to the hooks' bound registry (call sites without one).
    """
    reg = _bound(registry)
    if component is None or component is False:
        spec = _active_spec(_PULL_HOOKS, _VARIANT_PULL_HOOKS, reg, covers)
        if spec is not None:
            return spec
    if component is None or component is True:
        return _active_spec(_PULL_COMPONENTS, _VARIANT_PULL_COMPONENTS, reg, covers)
    return None


# --- Registration (faction modules) ------------------------------------------------------------


def that_player(_state: GameState, _owner: str, ctx: Mapping[str, Any]) -> list[str]:
    """Default beneficiary: the player of the event (``ctx["player"]``)."""
    player = ctx.get("player")
    return [player] if isinstance(player, str) and player else []


def combatants(state: GameState, _owner: str, _ctx: Mapping[str, Any]) -> list[str]:
    """Both sides of the active combat ("choose 1 ship / ground force in the active system")."""
    combat = state.active_combat
    return [] if combat is None else [combat.attacker, combat.defender]


def register_pull(
    covers: str,
    beneficiaries: BeneficiaryFn = that_player,
    *,
    mutual: bool = False,
    target: str | None = None,
    target_of: TargetFn = option_is_player,
    owner_picks: bool = False,
    variant: str | None = None,
) -> None:
    """Marks the optional event hooks covering ``covers`` as cooperative (RULES.md 54.15).

    ``variant`` = źródło modułu wariantu: the registration counts only when that source
    replaced the component (``variants.entry_active``, R67.8).
    """
    spec = PullSpec(beneficiaries, mutual, target, target_of, owner_picks)
    if variant is None:
        _PULL_HOOKS[covers] = spec
    else:
        _VARIANT_PULL_HOOKS[(variant, covers)] = spec


def register_pull_component(
    kind: str,
    component: str,
    beneficiaries: ComponentBeneficiaryFn,
    *,
    mutual: bool = False,
    target: str | None = None,
    target_of: TargetFn = option_is_player,
    owner_picks: bool = False,
    variant: str | None = None,
) -> None:
    """Marks a window-use or ``ACTION:`` component as cooperative (RULES.md 54.15).

    ``variant`` as in :func:`register_pull`.
    """
    from src.core import faction_components  # local: imports the window modules

    spec = PullSpec(beneficiaries, mutual, target, target_of, owner_picks)
    key = faction_components.effect_key(kind, component)
    if variant is None:
        _PULL_COMPONENTS[key] = spec
    else:
        _VARIANT_PULL_COMPONENTS[(variant, key)] = spec


def _component_targets(
    state: GameState,
    owner: str,
    key: str,
    registry: StaticDataRegistry | None = None,
) -> list[str]:
    spec = spec_for(key, component=True, registry=registry)
    if spec is None:
        return []
    return [p for p in dict.fromkeys(spec.beneficiaries(state, owner)) if p in state.players]


def is_pull(covers: str | None, registry: StaticDataRegistry | None = None) -> bool:
    """Is the component cooperative (pull)? Loads the hook packages first.

    ``registry`` omitted = the hooks' bound registry (call sites without one).
    """
    if not covers:
        return False
    rules_hooks.effect_for(covers)
    return spec_for(covers, registry=registry) is not None


# --- Owner settings ----------------------------------------------------------------------------


def setting(state: GameState, owner: str, covers: str) -> BoostSetting:
    """The owner's terms for ``covers`` (default ``ask``)."""
    player = state.players.get(owner)
    if player is None:
        return BoostSetting()
    return player.private.reaction_prefs.boosts.get(covers) or BoostSetting()


def watching(state: GameState, owner: str) -> bool:
    """Is the owner watching (54.15 d): pull effects are offered to them unprompted.

    A passive bot never watches; an autonomous bot seat sets its own preferences (RULES.md 65.9).
    """
    player = state.players.get(owner)
    if player is None or bot_seat.engine_decides(player):
        return False
    watch = player.private.reaction_prefs.watch
    return watch is not None and reaction_prefs.is_live(state, watch)


def configure(
    state: GameState,
    player_id: str,
    covers: str,
    *,
    mode: str,
    price: int = 0,
    free_for: Iterable[str] = (),
) -> GameState:
    """Owner sets how a cooperative effect is offered (new state).

    Raises:
        ValueError: Unknown player / not a cooperative effect / bad mode or price.
    """
    if player_id not in state.players:
        raise ValueError(UNKNOWN_PLAYER_MESSAGE)
    if not is_pull(covers):
        raise ValueError(f"{covers} is not a cooperative effect.")
    if mode not in MODES:
        raise ValueError(f"Unknown mode: {mode}")
    if not 0 <= int(price) <= MAX_PRICE:
        raise ValueError(f"The price must be between 0 and {MAX_PRICE}.")
    allies = [p for p in dict.fromkeys(free_for) if p in state.players and p != player_id]
    new_state = state.clone()
    prefs = new_state.players[player_id].private.reaction_prefs
    prefs.boosts = {
        **prefs.boosts,
        covers: BoostSetting(mode=mode, price=int(price), free_for=allies),
    }
    return new_state


def set_watch(state: GameState, player_id: str, until: str | None) -> GameState:
    """"Watch / Hold" on (``combat`` / ``turn``) or off (``None``) - new state.

    Raises:
        ValueError: Unknown player or duration.
    """
    if player_id not in state.players:
        raise ValueError(UNKNOWN_PLAYER_MESSAGE)
    if until is not None and until not in WATCH_DURATIONS:
        raise ValueError(f"Unknown watch duration: {until}")
    new_state = state.clone()
    prefs = new_state.players[player_id].private.reaction_prefs
    prefs.watch = (
        None if until is None
        else PassDeclaration(until=until, stamp=reaction_prefs.stamp(new_state, until))
    )
    return new_state


def prune_watch(state: GameState) -> None:
    """Drops lapsed "Watch" declarations (MUTATES; after every step)."""
    for player in state.players.values():
        watch = player.private.reaction_prefs.watch
        if watch is not None and not reaction_prefs.is_live(state, watch):
            player.private.reaction_prefs.watch = None


# --- Interception (triggers.fire) ---------------------------------------------------------------


def _beneficiaries_of(
    state: GameState, owner: str, covers: str, ctx: Mapping[str, Any]
) -> list[str]:
    spec = spec_for(covers, component=False)
    if spec is None:
        return []
    return [p for p in dict.fromkeys(spec.beneficiaries(state, owner, ctx)) if p in state.players]


def _intercept_decision(
    state: GameState,
    owner: str,
    hook: Hook,
    event: GameEvent,
    moment: Moment,
    ctx: dict[str, Any],
) -> tuple[bool, list[str], PullSpec | None]:
    """``intercept``'s decision WITHOUT recording: (suppress the offer?, beneficiaries, spec)."""
    del event, moment
    covers = hook.covers or ""
    spec = spec_for(covers, component=False)
    if spec is None:
        return False, [], None
    targets = _beneficiaries_of(state, owner, covers, ctx)
    if spec.mutual:
        targets = [p for p in targets if p != owner]
        if not targets:
            return False, targets, None  # no interception at all (spec None = do not record)
    elif not targets or owner in targets or watching(state, owner):
        return False, targets, None
    return not spec.mutual, targets, spec


def would_intercept(
    state: GameState,
    owner: str,
    hook: Hook,
    event: GameEvent,
    moment: Moment,
    ctx: dict[str, Any],
) -> bool:
    """Dry-run of ``intercept`` (no recording): would firing suppress the owner's offer?"""
    return _intercept_decision(state, owner, hook, event, moment, ctx)[0]


def intercept(
    state: GameState,
    owner: str,
    hook: Hook,
    event: GameEvent,
    moment: Moment,
    ctx: dict[str, Any],
) -> bool:
    """A pull hook fired on another player's event: record a boost instead of an offer (MUTATES).

    Returns ``True`` when the caller must NOT create an offer. The owner's own use (they are a
    beneficiary) and "Watch" keep the normal offer. A ``mutual`` effect records the boost AND
    keeps the owner's offer (returns ``False``).
    """
    suppress, targets, spec = _intercept_decision(state, owner, hook, event, moment, ctx)
    if spec is None:
        return False
    covers = hook.covers or ""
    if setting(state, owner, covers).mode != SELF:
        from src.core import active_effects  # local: import cycle via triggers

        state.boosts = [*state.boosts, BoostOffer(
            id=active_effects.next_id(state, "bo"),
            owner=owner,
            covers=covers,
            beneficiaries=targets,
            hook_seq=hook.seq,
            hook_id=hook.hook_id or None,
            event=event.value,
            moment=moment.value,
            ctx=ctx,
            label=hook.label,
        )]
    return not spec.mutual


def component_for_others(
    state: GameState,
    owner: str,
    key: str,
    registry: StaticDataRegistry | None = None,
) -> bool:
    """A pull window-use component that right now helps only others and the owner is not watching:
    the engine does not prompt the owner nor keep reaction windows open for it (54.15). A
    ``mutual`` component is always offered to its owner too."""
    spec = spec_for(key, component=True, registry=registry)
    if spec is None or spec.mutual:
        return False
    targets = _component_targets(state, owner, key, registry)
    return bool(targets) and owner not in targets and not watching(state, owner)


def prune(before: GameState | None, after: GameState, label: str) -> None:
    """Boosts recorded before a step that moved the game on are gone (MUTATES ``after``)."""
    if before is None or label.startswith(_KEEP_LABELS) or label in _KEEP_BOT_KINDS:
        return
    old = {b.id for b in before.boosts}
    if old:
        after.boosts = [b for b in after.boosts if b.id not in old]


# --- Availability --------------------------------------------------------------------------------


def _component_key(key: str) -> tuple[str, str]:
    from src.core import faction_components

    category, _, component = key.partition(":")
    for kind in faction_components.KINDS:
        if faction_components.effect_key(kind, "x").split(":")[0] == category:
            return kind, component
    raise ValueError(f"Unknown component: {key}")


def _hook_live(state: GameState, boost: BoostOffer) -> bool:
    hook = rules_hooks.hook_by_id_or_seq(boost.hook_id, boost.hook_seq)
    if hook is None or hook.source not in rules_hooks.owned_sources(state, boost.owner):
        return False
    return hook.condition is None or bool(hook.condition(state, boost.owner, boost.ctx))


def _owner_components(
    state: GameState, registry: StaticDataRegistry, owner: str
) -> list[tuple[str, str]]:
    """The owner's faction components plus their cooperative ``ACTION:`` technologies (a
    technology is a faction component only with a window use - Wormhole Generator is not)."""
    from src.core import faction_components

    rows = faction_components.owned(state, registry, owner)
    player = state.players.get(owner)
    rows += [
        (faction_components.TECHNOLOGY, tech) for tech in (player.technologies if player else [])
        if spec_for(
            faction_components.effect_key(faction_components.TECHNOLOGY, tech),
            component=True,
            registry=registry,
        ) is not None
        and (faction_components.TECHNOLOGY, tech) not in rows
    ]
    return rows


def _action_tech(state: GameState, registry: StaticDataRegistry, owner: str, kind: str,
                 component: str) -> bool:
    """A cooperative ``ACTION:`` technology played through the component action itself."""
    from src.core import faction_components

    return kind == faction_components.TECHNOLOGY and (kind, component) not in (
        faction_components.owned(state, registry, owner)
    )


def _tech_live(state: GameState, registry: StaticDataRegistry, owner: str, tech: str) -> bool:
    from src.core import component_action

    player = state.players.get(owner)
    if player is None or tech not in player.technologies or tech in player.exhausted_technologies:
        return False
    try:
        component_action.play_component_action(
            state, owner, tech, fire_after=False, run_effect=False
        )
    except ValueError:
        return False
    inputs_fn = rules_hooks.inputs_for(f"technologies:{tech}")
    return offer_inputs.has_legal_answer(
        inputs_fn(state, registry, owner) if inputs_fn is not None else []
    )


def _component_live(
    state: GameState, registry: StaticDataRegistry, owner: str, key: str
) -> bool:
    from src.core import faction_components

    kind, component = _component_key(key)
    if _action_tech(state, registry, owner, kind, component):
        return _tech_live(state, registry, owner, component)
    # ``ACTION:`` components: only while the owner could play them now (their turn, RULES.md 31.8).
    return any(
        row["mode"] in ("window", "action") and row["playable"]
        and row["kind"] == kind and row["component_id"] == component
        for row in faction_components.playability(state, registry, owner)
    )


def _deal_terms(offer: PendingOffer) -> tuple[PullSpec | None, str, str]:
    deal = _deal(offer) or {}
    source = str(deal.get("source") or "")
    return spec_for(source, component=offer.hook_seq == COMPONENT_HOOK), str(
        deal.get("owner")
    ), str(deal.get("requester"))


def _for_requester(
    state: GameState, spec: PullSpec, owner: str, requester: str, inputs: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    """The ``target`` choice keeps only the options using the effect on the requester."""
    if spec.target is None:
        return inputs
    shaped: list[dict[str, Any]] = []
    for item in inputs:
        if item.get("key") != spec.target or item.get("kind") != "choice":
            shaped.append(item)
            continue
        options = [
            o for o in item.get("options", [])
            if spec.target_of(state, owner, str(o.get("value"))) == requester
        ]
        new = {**item, "options": options}
        values = [o["value"] for o in options]
        # An existing "Auto" (combat / spending only) survives only if still legal - never added.
        if "auto" in item and item["auto"] not in values:
            new.pop("auto", None)
        shaped.append(new)
    return shaped


def deal_inputs(
    state: GameState, offer: PendingOffer, inputs: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    """The effect's form for a deal offer: options limited to the requester (``target``)."""
    spec, owner, requester = _deal_terms(offer)
    if spec is None:
        return inputs
    return _for_requester(state, spec, owner, requester, inputs)


def _deal_params(
    state: GameState,
    spec: PullSpec | None,
    owner: str,
    requester: str,
    inputs: list[dict[str, Any]],
    params: Mapping[str, Any] | None,
) -> dict[str, Any]:
    """The answer checked against the requester-limited form (a deal is only for the requester).

    Raises:
        ValueError: An option outside the deal / a ``target`` multi-choice without the requester.
    """
    raw = dict(params or {})
    if spec is None or spec.target is None:
        return raw
    cleaned = {**raw, **offer_inputs.validate_params(
        _for_requester(state, spec, owner, requester, inputs), raw
    )}
    item = next((i for i in inputs if i.get("key") == spec.target), None)
    if item is not None and item.get("kind") == "multi":
        chosen = [str(v) for v in cleaned.get(spec.target) or []]
        if not any(spec.target_of(state, owner, v) == requester for v in chosen):
            raise ValueError("This deal is for the requesting player: include them.")
    return cleaned


def _deal(offer: PendingOffer) -> dict[str, Any] | None:
    deal = offer.ctx.get(DEAL)
    return deal if isinstance(deal, dict) else None


def is_deal(offer: PendingOffer) -> bool:
    """Is the offer a requested cooperative effect (a deal)?"""
    return _deal(offer) is not None


def deals(state: GameState) -> list[tuple[PendingOffer, dict[str, Any]]]:
    """Every open deal offer with its terms."""
    return [(o, d) for o in state.pending_offers if (d := _deal(o)) is not None]


def payable(state: GameState, grid: HexGrid, payer: str, owner: str) -> bool:
    """Can ``payer`` pay ``owner`` now - a transaction is legal between them (R_deals)."""
    from src.core import transaction

    return transaction.components_allowed(state, grid, payer, owner)


def _row(
    state: GameState,
    registry: StaticDataRegistry,
    grid: HexGrid,
    requester: str,
    boost_id: str,
    owner: str,
    covers: str,
) -> dict[str, Any] | None:
    from src.core.component_text import describe_component

    terms = setting(state, owner, covers)
    if terms.mode == SELF:
        return None
    name, text, kind = describe_component(registry, covers)
    pending = next(
        (o.id for o, d in deals(state) if d.get("boost") == boost_id
         and d.get("requester") == requester),
        None,
    )
    return {
        "id": boost_id,
        "owner": owner,
        "source": covers,
        "name": name or covers,
        "text": text,
        "kind": kind,
        "mode": terms.mode,
        "price": terms.price if terms.mode == STANDING else None,
        "free": terms.mode == STANDING and requester in terms.free_for,
        "payable": payable(state, grid, requester, owner),
        "pending": pending,
    }


def _turn_end_ctx(state: GameState, requester: str) -> dict[str, Any] | None:
    """The ``TURN END`` context of the requester's own turn, once it may end (54.15 f).

    Only while ``requester`` is the active player of the action phase, on their own turn (not
    Puppets on a String's extra action), and has no action left - what remains of the turn is
    its end. A pass exhausts the actions exactly like the last action does (T-0863: the pass
    turn gets the end-of-turn window too), and with Fleet Logistics the preview waits for the
    second action.
    """
    from src.core import action_budget

    player = state.players.get(requester)
    if (
        state.phase is not Phase.ACTION
        or state.active_player_id != requester
        or player is None
        or action_budget.actions_left(state, requester) > 0
        or action_budget.outside_turn(state, requester)
    ):
        return None
    return {
        "player": requester, "position": state.turn_active_system or "",
        "event": GameEvent.TURN.value, "moment": Moment.END.value, "subject": requester,
    }


def _turn_end_previews(state: GameState, requester: str) -> list[BoostOffer]:
    """Other players' cooperative "at the end of a player's turn" effects ``requester`` could get
    at the end of THIS turn (Garv and Gunn, Field Marshal Mercer): listed during the turn, so the
    deal is struck before the turn passes (RULES.md 54.15 f). Not stored - rebuilt on every read.
    """
    ctx = _turn_end_ctx(state, requester)
    if ctx is None:
        return []
    point = event_point(GameEvent.TURN, Moment.END)
    previews: list[BoostOffer] = []
    for owner in state.players:
        if owner == requester:
            continue
        for hook in rules_hooks.hooks_at(point, state, owner):
            covers = hook.covers or ""
            spec = spec_for(covers, component=False)
            if spec is None or not hook.optional:
                continue
            if not all(str(ctx.get(key)) == value for key, value in hook.where):
                continue
            targets = _beneficiaries_of(state, owner, covers, ctx)
            if requester not in targets or (owner in targets and not spec.mutual):
                continue
            previews.append(BoostOffer(
                # Ephemeral id (rebuilt on every read): the stable hook id, not its seq (T-0486).
                id=f"{TURN_END_PREFIX}{owner}:{hook.hook_id or hook.seq}", owner=owner,
                covers=covers,
                beneficiaries=[requester], hook_seq=hook.seq,
                hook_id=hook.hook_id or None, event=GameEvent.TURN.value,
                moment=Moment.END.value, ctx=ctx, label=hook.label,
            ))
    return previews


def _boost(state: GameState, requester: str, boost_id: str) -> BoostOffer | None:
    """A recorded boost or a turn-end preview of ``requester`` (``None`` = a component)."""
    stored = next((b for b in state.boosts if b.id == boost_id), None)
    if stored is not None or not boost_id.startswith(TURN_END_PREFIX):
        return stored
    return next((b for b in _turn_end_previews(state, requester) if b.id == boost_id), None)


def available(
    state: GameState, registry: StaticDataRegistry, grid: HexGrid, requester: str
) -> list[dict[str, Any]]:
    """Cooperative effects ``requester`` may request right now (UI "Available boosts")."""
    from src.core import faction_components

    rows: list[dict[str, Any]] = []
    for boost in [*state.boosts, *_turn_end_previews(state, requester)]:
        if requester in boost.beneficiaries and _hook_live(state, boost):
            row = _row(state, registry, grid, requester, boost.id, boost.owner, boost.covers)
            if row is not None:
                rows.append(row)
    for owner in state.players:
        if owner == requester:
            continue
        for kind, component in _owner_components(state, registry, owner):
            key = faction_components.effect_key(kind, component)
            spec = spec_for(key, component=True, registry=registry)
            if spec is None:
                continue
            targets = _component_targets(state, owner, key, registry)
            if requester not in targets or (owner in targets and not spec.mutual):
                continue
            if not _component_live(state, registry, owner, key):
                continue
            row = _row(state, registry, grid, requester, f"w:{owner}:{key}", owner, key)
            if row is not None:
                rows.append(row)
    return rows


def _owned_unit_and_tech_keys(
    state: GameState, registry: StaticDataRegistry, player_id: str
) -> list[str]:
    """The player's cooperative technologies and faction units, whatever the board shows.

    ``_owner_components`` lists only window-use / ``ACTION:`` ones that could be played (a unit on
    the board): a hook-based pull (Aetherstream, Dynamo, Icarus Drive) or a unit not yet built
    (Watcher) would otherwise be missing from the owner's settings panel, so its terms could not
    be set before the moment comes.
    """
    from src.core import faction_components

    player = state.players.get(player_id)
    if player is None:
        return []
    keys = [
        key for tech in player.technologies
        if is_pull(
            key := faction_components.effect_key(faction_components.TECHNOLOGY, tech),
            registry,
        )
    ]
    units = sorted(
        source.component_id for source in rules_hooks.owned_sources(state, player_id)
        if source.kind == rules_hooks.SOURCE_UNIT
    )
    keys += [
        key for unit in units
        if is_pull(
            key := faction_components.effect_key(faction_components.UNIT, unit), registry
        )
    ]
    return keys


def owned(state: GameState, registry: StaticDataRegistry, player_id: str) -> list[dict[str, Any]]:
    """The player's cooperative effects with their terms (owner's settings panel)."""
    from src.core import faction_components, leaders
    from src.core.component_text import describe_component

    player = state.players.get(player_id)
    if player is None:
        return []
    keys = [f"leaders:{lid}" for lid in leaders.leaders_of(registry, player)]
    keys += [
        faction_components.effect_key(kind, component)
        for kind, component in _owner_components(state, registry, player_id)
    ]
    keys += _owned_unit_and_tech_keys(state, registry, player_id)
    rows: list[dict[str, Any]] = []
    for key in dict.fromkeys(keys):
        if not is_pull(key, registry):
            continue
        name, text, kind = describe_component(registry, key)
        terms = setting(state, player_id, key)
        rows.append({
            "source": key, "name": name or key, "text": text, "kind": kind,
            "mode": terms.mode, "price": terms.price, "freeFor": list(terms.free_for),
        })
    return rows


# --- Requests and deals ---------------------------------------------------------------------


def _find(
    state: GameState, registry: StaticDataRegistry, grid: HexGrid, requester: str, boost_id: str
) -> dict[str, Any]:
    rows = available(state, registry, grid, requester)
    row = next((r for r in rows if r["id"] == boost_id), None)
    if row is None:
        raise ValueError("That boost is no longer available.")
    return row


def _check_payment(
    state: GameState,
    grid: HexGrid,
    payer: str,
    owner: str,
    trade_goods: int,
    commodities: int,
    debt_tokens: int = 0,
) -> None:
    if trade_goods < 0 or commodities < 0 or debt_tokens < 0:
        raise ValueError("A payment cannot be negative.")
    if debt_tokens > MAX_PRICE:
        raise ValueError(f"At most {MAX_PRICE} debt tokens.")
    # Debt tokens are table memory, not components: no neighbours, turn or phase (RULES.md 47.3).
    if trade_goods + commodities == 0:
        return
    player = state.players[payer]
    if player.trade_goods < trade_goods:
        raise ValueError(f"You have only {player.trade_goods} trade goods.")
    if player.commodities < commodities:
        raise ValueError(f"You have only {player.commodities} commodities.")
    if not payable(state, grid, payer, owner):
        raise ValueError(
            "A paid deal is a transaction: you can't transact with that player now "
            "(neighbours, one transaction per turn)."
        )


def _set_aside_own_copies(state: GameState, requester: str, source: str) -> GameState:
    """The requester's own offers of the SAME effect - their copy of the owner's agent through a
    proxy (Ssruu, RULES.md 62.22) - are declined when they request the owner's (54.15 g).

    Asking for the owner's agent means not using one's own copy on this event: the copy would
    otherwise keep the REACTION window on the requester (the owner could not answer the deal) and
    could be taken for the requested deal - exhausting Ssruu instead of the owner's agent.
    """
    from src.core import triggers  # local: triggers imports this module

    for offer in [o for o in state.pending_offers if o.player_id == requester]:
        hook = rules_hooks.hook_by_id_or_seq(offer.hook_id, offer.hook_seq)
        if offer.mandatory or _deal(offer) is not None or hook is None or hook.covers != source:
            continue
        state = triggers.set_aside_offer(state, requester, offer.id)
    return state


def request(
    state: GameState,
    registry: StaticDataRegistry,
    grid: HexGrid,
    requester: str,
    boost_id: str,
    *,
    trade_goods: int = 0,
    commodities: int = 0,
    debt_tokens: int = 0,
    now: float,
) -> GameState:
    """``requester`` asks for a boost, offering a payment (new state).

    The payment is trade goods / commodities (a transaction) and/or the requester's debt tokens
    (always possible - RULES.md 47.3, 54.15 f; each one counts as 1 towards a standing price).

    A standing offer the payment covers (or free for the requester) and a bot owner who accepts
    give the offer to the REQUESTER (pick the details or cancel) - unless the effect is
    ``owner_picks`` (then the accepted offer goes to the owner). Otherwise the owner gets the
    offer and decides. In both cases a REACTION window opens when nothing else is open.

    Raises:
        ValueError: Not available / already requested / payment not possible / bot declined.
    """
    row = _find(state, registry, grid, requester, boost_id)
    if row["pending"] is not None:
        raise ValueError("You already asked for this boost.")
    owner = str(row["owner"])
    _check_payment(state, grid, requester, owner, trade_goods, commodities, debt_tokens)
    paid = trade_goods + commodities + debt_tokens
    terms = setting(state, owner, row["source"])
    accepted = terms.mode == STANDING and (requester in terms.free_for or paid >= terms.price)
    boost = _boost(state, requester, boost_id)
    owner_player = state.players[owner]
    if not accepted and bot_seat.engine_decides(owner_player):
        # ⚠️ ASSUMPTION (54.15 c): a passive bot owner accepts any payment of at least
        # ``BOT_MIN_PAYMENT``; an autonomous bot seat answers the offer itself (RULES.md 65.9).
        if paid < BOT_MIN_PAYMENT:
            raise ValueError(f"{row['name']}: the owner declines - offer a payment.")
        accepted = True
    spec = spec_for(str(row["source"]), component=boost is None, registry=registry)
    decider = requester if accepted and not (spec is not None and spec.owner_picks) else owner
    new_state = _set_aside_own_copies(state.clone(), requester, str(row["source"]))
    from src.core import active_effects

    deal = {
        "boost": boost_id, "requester": requester, "owner": owner, "source": row["source"],
        "trade_goods": int(trade_goods), "commodities": int(commodities),
        "debt_tokens": int(debt_tokens), "accepted": accepted, "at": float(now),
    }
    offer = PendingOffer(
        id=active_effects.next_id(new_state, "of"),
        player_id=decider,
        event=boost.event if boost is not None else "boost",
        moment=boost.moment if boost is not None else "request",
        hook_seq=boost.hook_seq if boost is not None else COMPONENT_HOOK,
        hook_id=boost.hook_id if boost is not None else None,
        label=str(row["name"]),
        ctx={**(boost.ctx if boost is not None else {}), "decider": decider, DEAL: deal},
        owner_id=None if decider == owner else owner,
    )
    from src.core import triggers  # local: triggers imports this module

    triggers.add_offer(new_state, offer)
    # Round-scoped request record (RULES.md 65.9): limits only what the bot generator offers.
    asks.record(
        new_state, requester, asks.BOOST_REQUEST, target=owner, subject=boost_id
    )
    return new_state


def _pay(
    state: GameState, grid: HexGrid, payer: str, owner: str, trade_goods: int, commodities: int
) -> GameState:
    """The payment as a normal transaction (RULES.md 47, R_deals): new state or the same one."""
    from src.core import transaction

    if trade_goods + commodities == 0:
        return state
    side = transaction.TransactionSide(trade_goods=trade_goods, commodities=commodities)
    empty = transaction.TransactionSide()
    active = state.active_player_id
    if state.phase is Phase.AGENDA or payer == active:
        return transaction.resolve_transaction(state, grid, owner, side, empty, payer)
    if owner == active:
        return transaction.resolve_transaction(state, grid, payer, empty, side, owner)
    raise ValueError("A paid deal is a transaction: one side must be the active player.")


def _pay_debt(
    state: GameState, payer: str, owner: str, deal: Mapping[str, Any]
) -> GameState:
    """The deal's debt tokens: the payer's tokens go to the owner (RULES.md 47.3, 54.15 f)."""
    from src.core import debt

    count = int(deal.get("debt_tokens", 0) or 0)
    return debt.give_debt_tokens(state, payer, owner, count) if count > 0 else state


def accept(
    state: GameState,
    registry: StaticDataRegistry,
    grid: HexGrid,
    actor_id: str,
    offer_id: str,
    params: dict[str, Any] | None = None,
) -> GameState:
    """Accepts a deal: payment AND effect in one step (new state; binding - R_deals).

    Any failure (the effect is no longer possible, the payment is not) raises and changes nothing.

    Raises:
        ValueError: Unknown offer / not the decider / effect or payment not possible.
    """
    from src.core import triggers

    offer = next((o for o in state.pending_offers if o.id == offer_id), None)
    deal = _deal(offer) if offer is not None else None
    if offer is None or deal is None:
        raise ValueError(f"Unknown deal: {offer_id}")
    if offer.player_id != actor_id:
        raise ValueError(f"The deal {offer_id} is decided by {offer.player_id}.")
    owner, requester = str(deal["owner"]), str(deal["requester"])
    source = str(deal["source"])
    spec = spec_for(
        source, component=offer.hook_seq == COMPONENT_HOOK, registry=registry
    )
    tg, comm = int(deal["trade_goods"]), int(deal["commodities"])
    if offer.hook_seq == COMPONENT_HOOK:
        result = _accept_component(
            state, registry, grid, actor_id, offer_id, spec, owner, requester, source, tg, comm,
            params, int(deal.get("debt_tokens", 0)),
        )
    else:
        base = {k: v for k, v in offer.ctx.items() if k not in (DEAL, "decider")}
        probe = BoostOffer(id="", owner=owner, covers=source, hook_seq=offer.hook_seq,
                           hook_id=offer.hook_id,
                           event=offer.event, moment=offer.moment, ctx=base)
        if not _hook_live(state, probe):
            raise ValueError("That effect can no longer be used.")
        hook = rules_hooks.hook_by_id_or_seq(offer.hook_id, offer.hook_seq)
        inputs = (
            hook.inputs(state, registry, owner, offer.ctx)
            if hook is not None and hook.inputs is not None else []
        )
        cleaned = _deal_params(state, spec, owner, requester, inputs, params)
        paid = _pay_debt(_pay(state, grid, requester, owner, tg, comm), requester, owner, deal)
        result = triggers.accept_offer(paid, actor_id, offer_id, cleaned, inputs_player=owner)
    result.boosts = [b for b in result.boosts if b.id != deal["boost"]]
    return result


def _accept_component(
    state: GameState,
    registry: StaticDataRegistry,
    grid: HexGrid,
    actor_id: str,
    offer_id: str,
    spec: PullSpec | None,
    owner: str,
    requester: str,
    source: str,
    trade_goods: int,
    commodities: int,
    params: Mapping[str, Any] | None,
    debt_tokens: int = 0,
) -> GameState:
    """A requested window-use / ``ACTION:`` component: payment + the owner's use, one step.

    An ``ACTION:`` component is the owner's component action (RULES.md 31.8): the deal's REACTION
    window closes first (a component action needs no open window) and the owner's action is used.
    """
    from src.core import component_action, faction_components, queued_plays, triggers

    kind, component = _component_key(source)
    tech = _action_tech(state, registry, owner, kind, component)
    action = tech or faction_components.is_action(registry, kind, component)
    work = state.clone()
    triggers.take_offer(work, actor_id, offer_id)
    if action:
        triggers.advance_window(work, actor_id)
    if not _component_live(work, registry, owner, source):
        raise ValueError("That effect can no longer be used.")
    inputs_fn = rules_hooks.inputs_for(source)
    inputs = inputs_fn(work, registry, owner) if inputs_fn is not None else []
    cleaned = _deal_params(work, spec, owner, requester, inputs, params)
    paid = _pay_debt(
        _pay(work, grid, requester, owner, trade_goods, commodities), requester, owner,
        {"debt_tokens": debt_tokens},
    )
    if tech:  # an ``ACTION:`` technology = the owner's component action (RULES.md 31.8)
        before = paid.model_dump_json()
        noted = paid.ability_note_seq
        result = component_action.play_component_action(paid, owner, component, params=cleaned)
        triggers.note_visible_use(
            result, owner, source, before=before, noted=noted
        )
        reaction_prefs.note_change(result, owner, f"used {source}")
    else:
        before = paid.model_dump_json()
        noted = paid.ability_note_seq
        result, _ = faction_components.play(paid, registry, owner, kind, component, cleaned)
        # faction_components.play may only QUEUE the window use; the resolution writes the
        # play's own note then (queued_plays), so queueing must not leave a use note.
        queued = queued_plays.queue_outcome(
            paid, result, owner, queued_plays.COMPONENT,
            faction_components.component_id(kind, component),
        )
        if not queued:
            triggers.note_visible_use(
                result, owner, source, before=before, noted=noted
            )
    if not action:
        triggers.advance_window(result, actor_id)
    return result


def decline(state: GameState, actor_id: str, offer_id: str) -> GameState:
    """The owner declines a request, or the requester cancels / withdraws it (new state)."""
    from src.core import triggers

    offer = next((o for o in state.pending_offers if o.id == offer_id), None)
    deal = _deal(offer) if offer is not None else None
    if offer is None or deal is None:
        raise ValueError(f"Unknown deal: {offer_id}")
    if actor_id not in (offer.player_id, deal["requester"]):
        raise ValueError(f"{actor_id} is not part of this deal.")
    if actor_id == offer.player_id:
        return triggers.decline_offer(state, actor_id, offer_id)
    new_state = state.clone()  # the requester withdraws a request waiting for the owner
    triggers.take_offer(new_state, offer.player_id, offer_id)
    triggers.advance_window(new_state, offer.player_id)
    return new_state


def expire(state: GameState, now: float) -> GameState:
    """Requests the owner did not answer within ``ANSWER_SECONDS`` lapse (no payment).

    With fewer than two human seats a request waits without a limit (RULES.md 54.15).

    A lapsed request is withdrawn WITHOUT resolving it: an offer that is not the window's current
    responder is removed quietly (its turn may come later, or one declining offer advances the
    queue - declining an out-of-order offer would raise). One offer is current, so it takes the
    ordinary decline path and advances the window; the rest are dropped as set aside.
    """
    from src.core import reaction_window, triggers

    if reaction_window.unlimited(state):
        return state
    result = state
    for offer, deal in deals(state):
        if deal.get("accepted") or now - float(deal.get("at", now)) < ANSWER_SECONDS:
            continue
        result = triggers.set_aside_offer(result, offer.player_id, offer.id)
    return result


def deal_view(offer: PendingOffer) -> dict[str, Any] | None:
    """The deal's terms for the offer card (who asks, what they pay, already accepted?)."""
    deal = _deal(offer)
    if deal is None:
        return None
    return {
        "requester": deal["requester"], "owner": deal["owner"],
        "tradeGoods": int(deal["trade_goods"]), "commodities": int(deal["commodities"]),
        "debtTokens": int(deal.get("debt_tokens", 0)),
        "accepted": bool(deal.get("accepted")), "at": float(deal.get("at", 0.0)),
    }

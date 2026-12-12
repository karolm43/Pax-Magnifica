"""PAX clauses of the Firmament plot cards (R67 §67.8 point 7, R62 62.30, T-0115).

In a PAX game the five plots are replaced in place (``genericcards:<id>`` in
``registry.variant_replaced``), so every official plot hook is off (``tests/test_pax_gate_plots``)
and each clause comes back here for the replacement source (``variant="black_spectrum"``).
Clauses whose text is unchanged call the official function; only the difference is new code.
Seethe has its own ticket (T-0112).

Texts: the Black Spectrum plot cards from ``registry.catalog`` (``genericcards``, source
``black_spectrum``).

Decisions recorded in the ticket's ``## Decisions for review``:
* Assail's "treat your flagship as if it had the text ability of a puppeted flagship" reuses the
  central borrowed-ability registry (``rules_hooks.register_unit_source_provider``, the Valefar
  Assimilator Z pattern): an effect of that turn names the puppeted flagship's unit id, so its
  ``SOURCE_UNIT`` hooks run for the Obsidian. A puppeted flagship without a text ability gives
  nothing (F_firmament Assail 3).
* "When this card is revealed" resolves once per puppeted player (R62 62.30). Enervate queues
  the puppeted players and resolves one borrowed strategic action per window: the next one
  starts when the previous secondary window closes (``strategic_action.SECONDARY_CLOSED``), so
  two primaries are never open at once. With several puppeted players left, the Obsidian chooses
  who acts next before each borrowed primary (F_firmament Enervate 4, user 2026-12-12); with one
  left there is no choice to ask.
* The puppeted player's ships destroyed by Assail are taken from systems in map order (no form
  for another player's unit removal in a plot decision).
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, cast

from src.core import (
    ability_notes,
    active_effects,
    board_reinforcements,
    capacity,
    capture,
    destruction,
    payment,
    relics,
    rules_hooks,
    strategic_action,
    technology,
    triggers,
    unit_immunity,
    unit_states,
    variants,
)
from src.core import offer_inputs as oi
from src.core.game_events import Duration, GameEvent, Moment
from src.core.game_state import ActiveEffect, GameState
from src.core.hooks.factions import firmament as fm
from src.core.registry import StaticDataRegistry
from src.core.rules_hooks import SOURCE_FACTION, HookKind, HookSource, on_event, register
from src.core.unit_catalog import is_space_unit

PAX = variants.BLACK_SPECTRUM
OBSIDIAN = fm.OBSIDIAN

# Ability events of the reveal decisions (the Obsidian's own, like Seethe's).
ASSAIL_REVEAL = "pax_assail_reveal"
ASSAIL_PICK = "pax_assail_pick"  # the puppeted player's "which ships" decision
ASSAIL_COPY = f"genericcards:{fm.ASSAIL}:flagship"  # the copied flagship text (that turn)
ENERVATE_REVEAL = "pax_enervate_reveal"
ENERVATE_ORDER = "pax_enervate_order"  # the Obsidian picks which puppeted player acts next
ENERVATE_QUEUE = f"genericcards:{fm.ENERVATE}:queue"  # puppets still waiting for their action
SIPHON_REVEAL = "pax_siphon_reveal"
EXTRACT_REVEAL = fm.EXTRACT_REVEAL  # already fired by The Blade's Orchestra

_EXTRACT_COST = 4  # "you may spend 4 resources to gain that technology"
_FIGHTER = "fighter"


def _src() -> HookSource:
    return HookSource(SOURCE_FACTION, OBSIDIAN)


def _registry() -> StaticDataRegistry:
    registry = rules_hooks.bound_registry()
    if registry is None:
        raise ValueError("The static data registry is not bound.")
    return cast(StaticDataRegistry, registry)


def _params(ctx: Mapping[str, Any]) -> Mapping[str, Any]:
    params = ctx.get("params")
    return params if isinstance(params, Mapping) else {}


def _is_target(_state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    return ctx.get("target") == player_id


def _entered(_state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    return ctx.get("player") == player_id and bool(ctx.get("previous"))


def _fire(state: GameState, player_id: str, ability: str, puppet: str) -> None:
    triggers.fire(
        state, GameEvent.FACTION_ABILITY_USED, Moment.AFTER, subject=player_id,
        ctx={"player": player_id, "ability": ability, "target": player_id, "puppet": puppet},
    )


def _player_name(state: GameState, player_id: str) -> str:
    player = state.players.get(player_id)
    color = player.color if player is not None else None
    return str(color).title() if color else player_id


def _plot_immune(
    state: GameState, player_id: str, owner: str, base_type: str
) -> bool:
    """Does the unit ``owner`` holds refuse this plot?

    A plot counts as a faction ability, so every plot clause that would touch one specific unit
    asks the same central immunity (``unit_immunity.OPPONENT_FACTION_ABILITY``): the Tyrant's
    Lament and the Plenary Orbital never lose anything to a plot.
    """
    return unit_immunity.immune_to_faction_ability(state, owner, base_type, player_id)


def _unit_label(state: GameState, registry: StaticDataRegistry, player_id: str, base_type: str
                ) -> str:
    from src.core.combat import resolve_unit_variant  # local: avoids an import cycle

    player = state.players[player_id]
    unit = resolve_unit_variant(
        registry, player.faction, player.technologies, base_type,
        player.breakthrough_unlocked, player.breakthrough_flipped,
    )
    return unit.name if unit is not None else base_type


# ===================================================================================== Assail


def assail_ship_types(
    state: GameState, puppet: str, source_player: str
) -> list[str]:
    """Non-fighter ship types the puppeted player has on the board and Assail may touch.

    A plot counts as a faction ability (``unit_immunity.OPPONENT_FACTION_ABILITY``), so a relic
    unit immune to it - the Tyrant's Lament - is not a candidate (C_relics "Tyrant's Lament",
    user decision 2026-12-07).
    """
    found: dict[str, int] = {}
    for system in state.systems.values():
        for base_type, count in system.space_units.get(puppet, {}).items():
            if count <= 0 or base_type == _FIGHTER or not is_space_unit(base_type):
                continue
            if _plot_immune(state, source_player, puppet, base_type):
                continue
            found[base_type] = found.get(base_type, 0) + count
    return sorted(found)


def _assail_inputs(
    state: GameState, registry: StaticDataRegistry, decider: str, ctx: Mapping[str, Any]
) -> list[dict[str, Any]]:
    puppet = str(ctx.get("puppet"))
    return [oi.choice(
        "ship_type",
        f"Assail: a ship type of {_player_name(state, puppet)} - half of them are destroyed",
        [
            oi.option(base_type, _unit_label(state, registry, puppet, base_type))
            for base_type in assail_ship_types(state, puppet, decider)
        ],
        always=True,
    )]


@on_event(
    GameEvent.FACTION_ABILITY_USED, Moment.AFTER, _src(),
    where={"ability": ASSAIL_REVEAL}, covers=f"genericcards:{fm.ASSAIL}",
    condition=_is_target, decide=True, inputs=_assail_inputs, variant=PAX, label="Assail",
)
def assail_reveal(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    """Assail: the puppeted player destroys half (rounded up) of one non-fighter ship type.

    Which copies die is the PUPPETED player's choice (the card says so); the decision is an
    offer to that player (damaged/galvanized copies and the system matter). No real choice
    (all copies identical in one system) = destroyed at once.
    """
    puppet = str(ctx.get("puppet"))
    base_type = str(_params(ctx).get("ship_type") or "")
    if base_type not in assail_ship_types(state, puppet, player_id):
        raise ValueError("Choose a non-fighter ship type the puppeted player has on the board.")
    total = sum(
        system.space_units.get(puppet, {}).get(base_type, 0)
        for system in state.systems.values()
    )
    to_destroy = (total + 1) // 2
    if to_destroy <= 0:
        return
    options = _assail_ship_options(state, _registry(), puppet, base_type)
    if len({_assail_ship_state(value) for value, _label in options}) <= 1:
        chosen = [value for value, _label in options[:to_destroy]]
        if _assail_destroy(
            state, puppet, [],
            resume={
                "player": player_id, "base_type": base_type, "count": to_destroy,
                "plan": _assail_plan(state, puppet, chosen), "index": 0,
            },
        ):
            return
        _assail_finish(state, player_id, puppet, base_type, to_destroy)
        return
    key = f"action_cards:{ASSAIL_PICK}"
    effect = active_effects.add_effect(
        state, key, Duration.TURN, owner=player_id,
        data={"puppet": puppet, "base_type": base_type, "to_destroy": to_destroy},
    )
    result = triggers.fire(
        state, GameEvent.FACTION_ABILITY_USED, Moment.AFTER, subject=player_id,
        ctx={"player": player_id, "ability": ASSAIL_PICK, "target": player_id,
             "puppet": puppet},
    )
    if not result.offers:
        active_effects.remove_effect(state, effect.id)


def _assail_effect(state: GameState, owner_id: str) -> Any:
    key = f"action_cards:{ASSAIL_PICK}"
    return next(
        (e for e in state.active_effects if e.key == key and e.owner == owner_id), None
    )


def _assail_ship_options(
    state: GameState, registry: StaticDataRegistry, puppet: str, base_type: str
) -> list[tuple[str, str]]:
    """One option per ship on the board: ``(value, label)``.

    Value ``<system>|<type>[*][!]#<n>`` (``*`` galvanized, ``!`` damaged); the class of a ship
    (system + state) is what the puppeted player actually chooses between.
    """
    name = _unit_label(state, _registry(), puppet, base_type)
    options: list[tuple[str, str]] = []
    for position, system in sorted(state.systems.items()):
        states = unit_states.read(system, "space", puppet, base_type)
        kinds = (
            [(False, True)] * states.damaged
            + [(False, False)] * states.plain
            + [(True, True)] * states.both
            + [(True, False)] * states.galvanized
        )
        for index, (galvanized, hurt) in enumerate(kinds):
            marks = [w for w, on in (("galvanized", galvanized), ("damaged", hurt)) if on]
            token = "*" if galvanized else ""
            token += "!" if hurt else ""
            suffix = f" ({', '.join(marks)})" if marks else ""
            options.append(
                (f"{position}|{base_type}{token}#{index}", f"{name} in system {position}{suffix}")
            )
    return options


def _assail_ship_state(value: str) -> tuple[str, bool, bool]:
    """The (system, galvanized, damaged) class of a ship option."""
    position, _, token = value.partition("|")
    token = token.split("#")[0]
    return position, "*" in token, token.endswith("!")


_ASSAIL_TAG = "firmament:assail"


def _assail_plan(state: GameState, puppet: str, picked: list[str]) -> list[dict[str, Any]]:
    """One entry per system: ships to destroy, with each picked STATE (damaged/galvanized)."""
    groups: dict[str, list[tuple[str, Any]]] = {}
    for value in picked:
        position, _, token = value.partition("|")
        token = token.split("#")[0]
        base_type = token.rstrip("!*")
        system = state.systems.get(position)
        if system is None:
            raise ValueError("That ship is no longer on the board.")
        one = unit_states.exact(
            unit_states.read(system, "space", puppet, base_type),
            galvanized="*" in token, damaged=token.endswith("!"),
        )
        groups.setdefault(position, []).append((base_type, one))
    plan: list[dict[str, Any]] = []
    for position, entries in groups.items():
        losses: dict[str, int] = {}
        exact: dict[str, Any] = {}
        for base_type, one in entries:
            losses[base_type] = losses.get(base_type, 0) + 1
            exact[base_type] = exact.get(base_type, unit_states.States()) + one
        plan.append({
            "position": position,
            "losses": losses,
            "exact": {
                bt: {"plain": st.plain, "damaged": st.damaged,
                     "galvanized": st.galvanized, "both": st.both}
                for bt, st in exact.items()
            },
        })
    return plan


def _assail_destroy(
    state: GameState, puppet: str, picked: list[str], *, resume: Mapping[str, Any] | None = None
) -> bool:
    """Destroys the named ships, one system at a time, through the one destruction point.

    Returns ``True`` when a ship's destruction is deferred (Metali Void Shielding, T-0242); the
    continuation re-enters with the next system.
    """
    plan = (
        [dict(item) for item in resume.get("plan") or ()]
        if resume is not None else _assail_plan(state, puppet, picked)
    )
    start = int(resume.get("index") or 0) if resume is not None else 0
    for index in range(start, len(plan)):
        item = plan[index]
        exact = {
            bt: unit_states.States(**raw) for bt, raw in (item.get("exact") or {}).items()
        }
        step = {
            "tag": _ASSAIL_TAG,
            "player": str(resume.get("player") or "") if resume is not None else "",
            "puppet": puppet,
            "base_type": str(resume.get("base_type") or "") if resume is not None else "",
            "count": int(resume.get("count") or 0) if resume is not None else 0,
            "plan": plan,
            "index": index,
        }
        if destruction.destroy(
            state, str(item.get("position") or ""), "space", puppet,
            dict(item.get("losses") or {}), exact=exact, ships=True, resume=step,
        ):
            return True
    return False


@destruction.register_continuation(_ASSAIL_TAG)
def _assail_continuation(
    state: GameState, _grid: Any, _registry: StaticDataRegistry, resume: Mapping[str, Any]
) -> GameState:
    """Continues Assail's destruction after a Shielding answer and finishes its tail."""
    if _assail_destroy(
        state, str(resume.get("puppet") or ""), [], resume={**resume, "index": int(
            resume.get("index") or 0
        ) + 1},
    ):
        return state
    _assail_finish(
        state, str(resume.get("player") or ""), str(resume.get("puppet") or ""),
        str(resume.get("base_type") or ""), int(resume.get("count") or 0),
    )
    return state


def _assail_finish(
    state: GameState, player_id: str, puppet: str, base_type: str, count: int
) -> None:
    effect = _assail_effect(state, player_id)
    if effect is not None:
        active_effects.remove_effect(state, effect.id)
    _assail_note(state, player_id, puppet, base_type, count)


def _assail_decider(_state: GameState, _owner: str, ctx: Mapping[str, Any]) -> str:
    return str(ctx["puppet"])


def _assail_pick_inputs(
    state: GameState, registry: StaticDataRegistry, decider: str, ctx: Mapping[str, Any]
) -> list[dict[str, Any]]:
    owner = str(ctx.get("player") or "")
    effect = _assail_effect(state, owner)
    if effect is None:
        return []
    puppet = str(effect.data.get("puppet"))
    base_type = str(effect.data.get("base_type"))
    options = _assail_ship_options(state, registry, puppet, base_type)
    remaining = min(int(effect.data.get("to_destroy", 0)), len(options))
    name = _unit_label(state, registry, puppet, base_type)
    return [oi.multi(
        "ships",
        f"Assail: {remaining} {name}(s) of {_player_name(state, puppet)} to destroy",
        [oi.option(value, label) for value, label in options],
        remaining,
        remaining,
        f"{_player_name(state, puppet)} chooses which ships are destroyed.",
    )]


@on_event(
    GameEvent.FACTION_ABILITY_USED, Moment.AFTER, _src(),
    where={"ability": ASSAIL_PICK}, covers=f"genericcards:{fm.ASSAIL}",
    decide=True, decider=_assail_decider, inputs=_assail_pick_inputs, variant=PAX,
    label="Assail: ships to destroy",
)
def _assail_pick(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    """The puppeted player's answer: the ships that are destroyed."""
    effect = _assail_effect(state, player_id)
    if effect is None:
        raise ValueError("Assail is not waiting for ships.")
    puppet = str(effect.data.get("puppet"))
    base_type = str(effect.data.get("base_type"))
    options = {
        value
        for value, _label in _assail_ship_options(
            state, _registry(), puppet, base_type
        )
    }
    picked = (ctx.get("params") or {}).get("ships", [])
    if not isinstance(picked, list) or any(str(v) not in options for v in picked):
        raise ValueError("Choose ships of the puppeted player shown in the form.")
    if len(set(map(str, picked))) != len(picked):
        raise ValueError("Choose each ship once.")
    wanted = min(int(effect.data.get("to_destroy", 0)), len(options))
    if len(picked) != wanted:
        raise ValueError(f"Choose exactly {wanted} ship(s).")
    if _assail_destroy(
        state, puppet, [],
        resume={
            "player": player_id, "base_type": base_type, "count": len(picked),
            "plan": _assail_plan(state, puppet, [str(v) for v in picked]), "index": 0,
        },
    ):
        return
    _assail_finish(state, player_id, puppet, base_type, len(picked))


def _assail_note(
    state: GameState, player_id: str, puppet: str, base_type: str, count: int
) -> None:
    ability_notes.note(
        state, player_id, f"abilities:{fm.MARIONETTES}",
        f"Assail: {_player_name(state, puppet)} destroys {count} "
        f"{_unit_label(state, _registry(), puppet, base_type)}",
    )


@on_event(
    GameEvent.FACTION_IN_PLAY, Moment.AFTER, _src(),
    covers=f"genericcards:{fm.ASSAIL}", condition=_entered, variant=PAX, label="Assail",
)
def assail_reveal_trigger(state: GameState, player_id: str, _ctx: Mapping[str, Any]) -> None:
    """The Blade's Orchestra revealed Assail: each puppeted player resolves its reveal clause."""
    for puppet in fm.puppeted(state, player_id, fm.ASSAIL):
        if assail_ship_types(state, puppet, player_id):
            _fire(state, player_id, ASSAIL_REVEAL, puppet)


# "Apply +1 to the results of each of your combat and unit ability rolls against the puppeted
# player" is the official hook: register it for the PAX version.
register(
    rules_hooks.POINT_ROLL_VS_PLAYER, _src(), HookKind.MODIFY,
    covers=f"genericcards:{fm.ASSAIL}", variant=PAX,
)(fm.assail)


# --- "treat your flagship as if it had the text ability of a puppeted flagship" ---------------


def assail_flagship_variant(
    state: GameState, registry: StaticDataRegistry, puppet: str
) -> Any:
    """The puppeted player's CURRENT flagship variant (``None`` without one).

    Variant-aware like the Valefar Assimilator Z copy: the puppeted player's technologies and
    flipped breakthrough decide the flagship (RULES.md 61.3).
    """
    from src.core.combat import resolve_unit_variant  # local: avoids an import cycle

    player = state.players.get(puppet)
    if player is None:
        return None
    return resolve_unit_variant(
        registry, player.faction, player.technologies, "flagship",
        player.breakthrough_unlocked, player.breakthrough_flipped,
    )


def _assail_copy_ready(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    """The Obsidian's turn start, with a puppet flagship to copy and no copy made this turn."""
    registry = rules_hooks.bound_registry()
    if (
        ctx.get("player") != player_id
        or registry is None
        or active_effects.has_effect(state, player_id, ASSAIL_COPY)
    ):
        return False
    return oi.has_legal_answer(_assail_copy_inputs(state, registry, player_id, ctx))


def _assail_copy_inputs(
    state: GameState, registry: StaticDataRegistry, decider: str, _ctx: Mapping[str, Any]
) -> list[dict[str, Any]]:
    """One option per puppeted player whose flagship prints a text ability.

    A flagship without an ability is not offered: there is nothing to copy, so the form would
    only have a do-nothing answer (F_firmament Assail 3).
    """
    options: list[dict[str, Any]] = []
    for puppet in fm.puppeted(state, decider, fm.ASSAIL):
        unit = assail_flagship_variant(state, registry, puppet)
        if unit is None or not unit.ability:
            continue
        options.append(oi.option(puppet, f"{_player_name(state, puppet)} - {unit.name}"))
    return [oi.choice(
        "puppet",
        "Assail: 1 of the puppeted players' flagship whose text ability your flagship copies",
        options, always=True,
    )]


@on_event(
    GameEvent.TURN, Moment.START, _src(), optional=True, condition=_assail_copy_ready,
    inputs=_assail_copy_inputs, covers=f"genericcards:{fm.ASSAIL}", variant=PAX,
    label="Assail: copy a puppeted flagship",
)
def assail_copy(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    """Assail: At the start of your turn, you may treat your flagship as if it had the text
    ability of 1 of the puppeted players' flagship until the end of that turn.

    F_firmament Assail 3: the copied ability reads its "you" as the Obsidian, and a puppeted
    flagship without an ability gives nothing (it is never an option). The ability itself is the
    borrowed unit text (``assail_copied_flagship``), never an ``if faction`` branch.
    """
    puppet = str(_params(ctx).get("puppet") or "")
    unit = assail_flagship_variant(state, _registry(), puppet)
    if puppet not in fm.puppeted(state, player_id, fm.ASSAIL) or unit is None or not unit.ability:
        raise ValueError("Choose a puppeted player whose flagship has a text ability.")
    active_effects.add_effect(
        state, ASSAIL_COPY, Duration.TURN, owner=player_id,
        data={"puppet": puppet, "unit": unit.id, "silent": True},
    )
    ability_notes.note(
        state, player_id, f"abilities:{fm.MARIONETTES}",
        f"Assail: copies {_player_name(state, puppet)}'s flagship text ability",
    )


@rules_hooks.register_unit_source_provider
def assail_copied_flagship(state: GameState, player_id: str) -> list[str]:
    """Assail: the chosen puppeted flagship's hooks act for the Obsidian's flagship this turn.

    The central borrowed-ability registry (``rules_hooks.register_unit_source_provider``, the
    Valefar Assimilator Z pattern) adds that unit's ``SOURCE_UNIT`` hooks to the Obsidian; each
    hook reads its "you" as the Obsidian and finds the Obsidian's own flagship on the board.
    """
    return [
        str(effect.data.get("unit") or "")
        for effect in active_effects.effects_for(state, player_id, ASSAIL_COPY)
        if effect.data.get("unit")
    ]


# =================================================================================== Enervate


def enervate_cards(state: GameState, puppet: str) -> list[int]:
    """The puppeted player's READY strategy cards."""
    player = state.players.get(puppet)
    if player is None:
        return []
    return [
        initiative
        for initiative in player.strategy_cards
        if initiative not in player.exhausted_strategy_cards
    ]


def _enervate_inputs(
    state: GameState, registry: StaticDataRegistry, _decider: str, ctx: Mapping[str, Any]
) -> list[dict[str, Any]]:
    puppet = str(ctx.get("puppet"))
    return [oi.choice(
        "initiative",
        f"Enervate: {_player_name(state, puppet)}'s readied strategy card",
        [
            oi.option(
                initiative,
                registry_strategy_name(registry, initiative),
                ref=("strategy", initiative),
            )
            for initiative in enervate_cards(state, puppet)
        ],
        always=True,
    )]


def registry_strategy_name(registry: StaticDataRegistry, initiative: int) -> str:
    """Strategy card name from the registry (data, never a table in this module)."""
    from src.core.hooks import card_labels

    return card_labels.strategy_card_name(registry, initiative)


@on_event(
    GameEvent.FACTION_ABILITY_USED, Moment.AFTER, _src(),
    where={"ability": ENERVATE_REVEAL}, covers=f"genericcards:{fm.ENERVATE}",
    condition=_is_target, decide=True, inputs=_enervate_inputs, variant=PAX, label="Enervate",
)
def enervate_reveal(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    """Enervate: perform the puppeted player's readied strategy card; exhaust it; secondaries."""
    puppet = str(ctx.get("puppet"))
    initiative = _params(ctx).get("initiative")
    if isinstance(initiative, bool) or not isinstance(initiative, int):
        raise ValueError("Choose a readied strategy card ('initiative').")
    if initiative not in enervate_cards(state, puppet):
        raise ValueError("Choose a READY strategy card of the puppeted player.")
    effect = _enervate_queue(state, player_id)
    if effect is not None:
        # The next delivered SECONDARY_CLOSED of this card continues with the next puppet.
        active_effects.amend(state, effect.id, data={"initiative": initiative})
    ability_notes.note(
        state, player_id, f"abilities:{fm.MARIONETTES}",
        f"Enervate: performs {_player_name(state, puppet)}'s "
        f"{registry_strategy_name(_registry(), initiative)}",
    )
    strategic_action.begin_borrowed_primary(
        state, _registry(), player_id, initiative, card_owner=puppet,
    )
    if state.pending_strategy is None and state.pending_window is None:
        # Safety net only: this needs an EMPTY response queue, i.e. a table with no other player
        # to resolve the secondary. A revealed plot always has at least one puppeted player, who
        # is always in that queue, so the branch cannot run in a real Enervate reveal; it would
        # also be safe there (the borrowed primary is fully applied before the next one starts).
        _enervate_advance(state, player_id)


def _enervate_queue(state: GameState, player_id: str) -> ActiveEffect | None:
    """The Enervate queue effect of that player (``None`` = no reveal in progress)."""
    effects = active_effects.effects_for(state, player_id, ENERVATE_QUEUE)
    return effects[0] if effects else None


def _enervate_candidates(state: GameState, player_id: str) -> list[str]:
    """Queued puppeted players who still have a readied strategy card to perform."""
    effect = _enervate_queue(state, player_id)
    if effect is None:
        return []
    return [
        puppet
        for puppet in (str(p) for p in effect.data.get("puppets") or [])
        if enervate_cards(state, puppet)
    ]


def _enervate_order_ready(state: GameState, player_id: str, _ctx: Mapping[str, Any]) -> bool:
    """At least two puppeted players are left: the Obsidian really has a choice to make."""
    return len(_enervate_candidates(state, player_id)) >= 2


def _enervate_order_inputs(
    state: GameState, _registry: StaticDataRegistry, decider: str, _ctx: Mapping[str, Any]
) -> list[dict[str, Any]]:
    """One option per remaining puppeted player (the player decider picks who acts next)."""
    return [oi.choice(
        "puppet",
        "Enervate: which puppeted player performs a strategic action next",
        [
            oi.option(puppet, _player_name(state, puppet))
            for puppet in _enervate_candidates(state, decider)
        ],
        always=True,
    )]


@on_event(
    GameEvent.FACTION_ABILITY_USED, Moment.AFTER, _src(),
    where={"ability": ENERVATE_ORDER}, covers=f"genericcards:{fm.ENERVATE}",
    condition=_enervate_order_ready, decide=True, inputs=_enervate_order_inputs,
    variant=PAX, label="Enervate: who acts next",
)
def enervate_order(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    """Enervate: the Obsidian chooses the next puppeted player (F_firmament Enervate 4).

    The choice is recorded in the feed, the chosen player leaves the queue, and their borrowed
    strategic action starts (``ENERVATE_REVEAL`` asks which readied card to perform).
    """
    effect = _enervate_queue(state, player_id)
    if effect is None:
        raise ValueError("Enervate is not choosing a puppeted player.")
    chosen = str(_params(ctx).get("puppet") or "")
    if chosen not in _enervate_candidates(state, player_id):
        raise ValueError("Choose a puppeted player still waiting to perform a strategic action.")
    puppets = [str(puppet) for puppet in effect.data.get("puppets") or []]
    active_effects.amend(
        state, effect.id,
        data={"puppets": [puppet for puppet in puppets if puppet != chosen], "initiative": 0},
    )
    ability_notes.note(
        state, player_id, f"abilities:{fm.MARIONETTES}",
        f"Enervate: chooses {_player_name(state, chosen)} to act next",
    )
    _fire(state, player_id, ENERVATE_REVEAL, chosen)


def _enervate_advance(state: GameState, player_id: str) -> None:
    """Starts the next queued puppeted player's borrowed strategic action (MUTATES).

    One borrowed primary at a time: this runs at the reveal and again when a borrowed card's
    secondary window closes (``strategic_action.SECONDARY_CLOSED``). With several puppeted
    players left the Obsidian chooses who goes next (``ENERVATE_ORDER``); with exactly one left
    there is no choice, so its action starts at once.
    """
    effect = _enervate_queue(state, player_id)
    if effect is None:
        return
    candidates = _enervate_candidates(state, player_id)
    if not candidates:
        active_effects.remove_effect(state, effect.id)
        return
    if len(candidates) > 1:
        _fire(state, player_id, ENERVATE_ORDER, "")
        return
    puppet = candidates[0]
    puppets = [str(p) for p in effect.data.get("puppets") or []]
    active_effects.amend(
        state, effect.id,
        data={"puppets": [p for p in puppets if p != puppet], "initiative": 0},
    )
    _fire(state, player_id, ENERVATE_REVEAL, puppet)


@on_event(
    GameEvent.FACTION_IN_PLAY, Moment.AFTER, _src(),
    covers=f"genericcards:{fm.ENERVATE}", condition=_entered, variant=PAX, label="Enervate",
)
def enervate_reveal_trigger(state: GameState, player_id: str, _ctx: Mapping[str, Any]) -> None:
    """The reveal resolves once per puppeted player (F_firmament Plot cards 4, Marionettes)."""
    puppets = [
        puppet for puppet in fm.puppeted(state, player_id, fm.ENERVATE)
        if enervate_cards(state, puppet)
    ]
    if not puppets:
        return
    active_effects.add_effect(
        state, ENERVATE_QUEUE, Duration.TURN, owner=player_id,
        data={"puppets": puppets, "initiative": 0, "silent": True},
    )
    _enervate_advance(state, player_id)


def _enervate_close_ready(
    state: GameState, player_id: str, ctx: Mapping[str, Any]
) -> bool:
    """The secondary window of THIS borrowed card just closed."""
    effect = _enervate_queue(state, player_id)
    return effect is not None and int(effect.data.get("initiative") or 0) == int(
        ctx.get("initiative") or 0
    )


@on_event(
    GameEvent.FACTION_ABILITY_USED, Moment.AFTER, _src(),
    where={"ability": strategic_action.SECONDARY_CLOSED},
    condition=_enervate_close_ready, covers=f"genericcards:{fm.ENERVATE}", variant=PAX,
    label="Enervate: next puppeted player",
)
def enervate_next(state: GameState, player_id: str, _ctx: Mapping[str, Any]) -> None:
    """That borrowed strategic action is over: the next puppeted player performs theirs."""
    _enervate_advance(state, player_id)


# "perform the secondary without a token; Leadership: the primary instead" - official hooks.
register(
    rules_hooks.POINT_STRATEGY_SECONDARY_FREE, _src(), HookKind.PERMIT,
    covers=f"genericcards:{fm.ENERVATE}", variant=PAX,
)(fm.enervate_free)
register(
    rules_hooks.POINT_STRATEGY_SECONDARY_AS_PRIMARY, _src(), HookKind.PERMIT,
    covers=f"genericcards:{fm.ENERVATE}", variant=PAX,
)(fm.enervate_leadership)


# ===================================================================================== Siphon


def siphon_relics(state: GameState, player_id: str, puppet: str) -> list[str]:
    """The puppeted player's relic cards Siphon may take.

    A relic unit card is one fixed piece and its unit refuses the plot (a plot counts as a
    faction ability), so neither the Plenary Orbital nor the Tyrant's Lament is offered - the
    refusal itself lives in ``relics.take_refused`` (the same guard ``relics.transfer`` uses).
    """
    registry = _registry()
    return [
        relic for relic in state.players[puppet].relics
        if not relics.take_refused(state, registry, puppet, player_id, relic)
    ]


def _siphon_inputs(
    state: GameState, registry: StaticDataRegistry, decider: str, ctx: Mapping[str, Any]
) -> list[dict[str, Any]]:
    puppet = str(ctx.get("puppet"))
    return [oi.choice(
        "relic",
        f"Siphon: take 1 of {_player_name(state, puppet)}'s relics",
        [
            oi.option(relic, relics.relic_label(relic))
            for relic in siphon_relics(state, decider, puppet)
        ],
        always=True,
    )]


@on_event(
    GameEvent.FACTION_ABILITY_USED, Moment.AFTER, _src(),
    where={"ability": SIPHON_REVEAL}, covers=f"genericcards:{fm.SIPHON}",
    condition=_is_target, decide=True, inputs=_siphon_inputs, variant=PAX, label="Siphon",
)
def siphon_reveal(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    """Siphon: take 1 of the puppeted player's relics."""
    puppet = str(ctx.get("puppet"))
    relic = str(_params(ctx).get("relic") or "")
    if relic not in siphon_relics(state, player_id, puppet):
        raise ValueError("Choose a relic the puppeted player has that this plot may take.")
    relics.transfer(state, puppet, player_id, relic, registry=_registry())


@on_event(
    GameEvent.FACTION_IN_PLAY, Moment.AFTER, _src(),
    covers=f"genericcards:{fm.SIPHON}", condition=_entered, variant=PAX, label="Siphon",
)
def siphon_reveal_trigger(state: GameState, player_id: str, _ctx: Mapping[str, Any]) -> None:
    for puppet in fm.puppeted(state, player_id, fm.SIPHON):
        if siphon_relics(state, player_id, puppet):
            _fire(state, player_id, SIPHON_REVEAL, puppet)


# "When the puppeted player gains commodities, you gain an equal number of trade goods" - the
# official hook with the same condition, registered for the PAX version.
def _siphon_ready(
    state: GameState, player_id: str, ctx: Mapping[str, Any]
) -> bool:
    return str(ctx.get("player")) in fm.puppeted(state, player_id, fm.SIPHON)


on_event(
    GameEvent.COMMODITIES_GAINED, Moment.AFTER, _src(),
    condition=_siphon_ready, covers=f"genericcards:{fm.SIPHON}", variant=PAX, label="Siphon",
)(fm.siphon)


# ==================================================================================== Extract


def extract_pax_options(
    state: GameState, player_id: str, puppet: str
) -> list[str]:
    """Non-unit-upgrade, non-faction technologies of the puppeted player to name.

    The card lets the Obsidian name a technology it already owns ("gain that technology, if
    able" - only the gain is conditional), so ownership is NOT a filter here; the effect skips
    the gain when it cannot happen.
    """
    registry = _registry()
    options: list[str] = []
    for tech_id in state.players[puppet].technologies:
        tech = registry.technologies.get(tech_id)
        if tech is None or tech.faction or not tech.types:
            continue
        if technology.is_unit_upgrade(registry, tech_id):
            continue  # "non-unit upgrade": the Obsidian names a technology with a colour
        options.append(tech_id)
    return options


def _extract_inputs(
    state: GameState, registry: StaticDataRegistry, player_id: str, ctx: Mapping[str, Any]
) -> list[dict[str, Any]]:
    puppet = str(ctx.get("puppet"))
    return [oi.choice(
        "technology",
        f"Extract: a technology of {_player_name(state, puppet)} to return and gain",
        [
            oi.option(
                tech_id,
                registry.technologies[tech_id].name
                if tech_id in registry.technologies else tech_id,
            )
            for tech_id in extract_pax_options(state, player_id, puppet)
        ],
        always=True,
    )]


@on_event(
    GameEvent.FACTION_IN_PLAY, Moment.AFTER, _src(),
    covers=f"genericcards:{fm.EXTRACT}", condition=_entered, variant=PAX, label="Extract",
)
def extract_reveal_trigger(state: GameState, player_id: str, _ctx: Mapping[str, Any]) -> None:
    """The Blade's Orchestra fires Extract only while the OFFICIAL predicate is met.

    The PAX card may name a technology the Obsidian already owns, so the orchestra can skip a
    puppeted player whose only technologies the Obsidian owns. Fire the reveal for exactly those
    puppets (the ones the official predicate misses).
    """
    for puppet in fm.puppeted(state, player_id, fm.EXTRACT):
        if fm.extract_options(state, player_id, puppet):
            continue  # the official orchestra fired it
        if extract_pax_options(state, player_id, puppet):
            _fire(state, player_id, EXTRACT_REVEAL, puppet)


@on_event(
    GameEvent.FACTION_ABILITY_USED, Moment.AFTER, _src(),
    where={"ability": EXTRACT_REVEAL}, covers=f"genericcards:{fm.EXTRACT}",
    condition=_is_target, decide=True, inputs=_extract_inputs, variant=PAX, label="Extract",
)
def extract_reveal_pax(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    """Extract: the puppet returns 1 technology to its deck, then the Obsidian gains it, if able."""
    puppet = str(ctx.get("puppet"))
    tech_id = str(_params(ctx).get("technology") or "")
    if tech_id not in extract_pax_options(state, player_id, puppet):
        raise ValueError(
            "Choose a non-unit-upgrade, non-faction technology the puppeted player owns."
        )
    technology.return_technology(state, puppet, tech_id)
    player = state.players[player_id]
    if tech_id in player.technologies or tech_id in player.purged_technologies:
        # "Then, gain that technology, if able" - an owned/purged card cannot be gained.
        return
    technology.grant_technology(state, player_id, tech_id)


def _extract_gain_ready(
    state: GameState, player_id: str, ctx: Mapping[str, Any]
) -> bool:
    registry = _registry()
    tech_id = str(ctx.get("technology") or "")
    owner = str(ctx.get("player") or "")
    tech = registry.technologies.get(tech_id)
    player = state.players.get(player_id)
    return (
        player is not None
        and owner in fm.puppeted(state, player_id, fm.EXTRACT)
        and tech is not None
        and not tech.faction
        and tech_id not in player.technologies
        and tech_id not in player.purged_technologies
        and payment.can_pay(state, registry, player_id, "resources", _EXTRACT_COST)
    )


on_event(
    GameEvent.TECHNOLOGY_GAINED, Moment.AFTER, _src(),
    optional=True, condition=_extract_gain_ready, inputs=fm.extract_gain_inputs,
    covers=f"genericcards:{fm.EXTRACT}", variant=PAX, label="Extract: gain that technology",
)(fm.extract_gain)


# ===================================================================================== Seethe
# "When this card is revealed, capture each unit on a non-home planet controlled by the puppeted
# player. / Once per combat in which you are the defender, after 1 of the puppeted player's
# non-structure units is destroyed, you may capture that unit. / At the start of the status phase,
# you may return 1 or more captured units of the puppeted player. Then, for each returned unit,
# place 1 unit of that type from your reinforcements in a system that contains your units and no
# other players' units." The official Seethe hooks are off under PAX (the plot is replaced).

_SPACE = "space"
SEETHE_COMBAT = "genericcards:seethe:combat"


@on_event(
    GameEvent.FACTION_ABILITY_USED, Moment.AFTER, _src(),
    where={"ability": fm.SEETHE_REVEAL}, condition=_is_target,
    covers=f"genericcards:{fm.SEETHE}", decide=True, inputs=fm.seethe_inputs,
    variant=PAX, label="Seethe: capture the planet's units",
)
def seethe_reveal_pax(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    """Seethe PAX: capture every capturable unit on the puppeted player's non-home planet.

    Structures are not capturable and stay (R_capture: only non-fighter ships/mechs go on the
    sheet, fighters/infantry become tokens); a unit the capturer cannot take (blockade) stays and
    the Obsidian's OWN units are never captured (F_firmament Seethe 2). Every other player's
    units on the planet are captured (the official Seethe assumption, R62 495).
    """
    planet = str(_params(ctx).get("planet") or "")
    puppet = str(ctx.get("puppet"))
    if planet not in fm.seethe_planets(state, puppet):
        raise ValueError("Choose a non-home planet the puppeted player controls.")
    position = fm._planet_position(state, planet)  # noqa: SLF001
    assert position is not None
    system = state.systems[position]
    present = [
        (owner, base_type, count)
        for owner, units in sorted(system.planet_units.get(planet, {}).items())
        if owner != player_id  # never the Obsidian's own units
        for base_type, count in sorted(units.items())
        if count > 0
    ]
    for owner, base_type, count in present:
        if not capture.capturable(base_type):
            continue
        taken = capture.from_board(
            state, player_id, owner, position, planet, base_type, count,
        )
        capture.note_capture(
            state, player_id, f"genericcards:{fm.SEETHE}", owner, base_type, taken,
            position=position,
        )
    ability_notes.note(
        state, player_id, f"abilities:{fm.MARIONETTES}",
        f"Seethe: captures the units on {fm._planet_name(planet)}",  # noqa: SLF001
        position=position, planet=planet,
    )


@register(
    rules_hooks.POINT_CAPTURE_DESTROYED, _src(), HookKind.PERMIT,
    covers=f"genericcards:{fm.SEETHE}", variant=PAX,
)
def seethe_capture(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    """Seethe PAX: once per combat, the defending Obsidian captures a destroyed puppet unit.

    A relic unit is not a candidate: the plot counts as a faction ability and the Tyrant's Lament
    (the only relic ship) refuses it, so a destroyed Tyrant stays destroyed - it is never captured
    and can never be placed back by the status clause (user decision 2026-12-07).
    """
    combat = state.active_combat
    if combat is None or combat.defender != player_id:
        return False
    if str(ctx.get("position") or "") != combat.position:
        return False
    owner = str(ctx.get("player") or "")
    if owner not in fm.puppeted(state, player_id, fm.SEETHE):
        return False
    base_type = str(ctx.get("base_type") or "")
    if not capture.capturable(base_type):
        return False
    if _plot_immune(state, player_id, owner, base_type):
        return False
    return not active_effects.has_effect(state, player_id, SEETHE_COMBAT)


@on_event(
    GameEvent.UNIT_DESTROYED, Moment.AFTER, _src(),
    condition=lambda _state, player_id, ctx: (
        ctx.get("captured_with") == f"genericcards:{fm.SEETHE}"
        and ctx.get("captured_by") == player_id
    ),
    covers=f"genericcards:{fm.SEETHE}", label="Seethe: once per combat", variant=PAX,
)
def seethe_capture_used(
    state: GameState, player_id: str, _ctx: Mapping[str, Any]
) -> None:
    """The once-per-combat marker is set only after a capture really happened (review fix)."""
    active_effects.add_effect(state, SEETHE_COMBAT, Duration.COMBAT, owner=player_id)


# --- The status-phase return and replacement ------------------------------------------------


def seethe_captured(state: GameState, player_id: str) -> dict[str, dict[str, int]]:
    """``{puppet: {base_type: count}}`` the Obsidian holds of its puppeted players' units."""
    player = state.players.get(player_id)
    if player is None:
        return {}
    return {
        puppet: dict(units)
        for puppet, units in player.captured_units.items()
        if puppet in fm.puppeted(state, player_id, fm.SEETHE) and units
    }


def _has_any_unit(system_units: Mapping[str, Mapping[str, int]], owner: str) -> bool:
    return any(count > 0 for count in system_units.get(owner, {}).values())


def seethe_zones(
    state: GameState, registry: StaticDataRegistry, player_id: str
) -> list[tuple[str, str]]:
    """Destination zones: ``(value "<position>|<zone>", label)`` in systems that hold the
    Obsidian's units and no other player's units."""
    found: list[tuple[str, str]] = []
    for position, system in sorted(state.systems.items()):
        if any(
            owner != player_id and any(count > 0 for count in units.values())
            for owner, units in system.space_units.items()
        ):
            continue
        if any(
            owner != player_id and any(count > 0 for count in units.values())
            for by_player in system.planet_units.values()
            for owner, units in by_player.items()
        ):
            continue
        mine = _has_any_unit(system.space_units, player_id) or any(
            _has_any_unit(by_player, player_id) for by_player in system.planet_units.values()
        )
        if not mine:
            continue
        label = f"system {position}"
        found.append((f"{position}|{_SPACE}", f"{label} (space)"))
        for planet, owner in sorted(system.planet_owners.items()):
            if owner != player_id:
                continue
            found.append(
                (f"{position}|{planet}", registry.planets[planet].name
                 if planet in registry.planets else planet)
            )
    return found


_SHIPS = "ships"
_GROUND = "ground"


def _seethe_kind(base_type: str) -> str:
    """``ships`` for a space unit, ``ground`` for a ground force (the ONE zone predicate)."""
    return _SHIPS if capture.space_zone_fits(base_type, _SPACE) else _GROUND


def _seethe_types(state: GameState, player_id: str, kind: str) -> list[str]:
    """The captured types of one kind, in a stable order."""
    return sorted({
        base_type
        for units in seethe_captured(state, player_id).values()
        for base_type, count in units.items()
        if count > 0 and _seethe_kind(base_type) == kind
    })


def _seethe_sources(
    state: GameState, player_id: str, base_type: str
) -> list[dict[str, Any]]:
    """Captured pieces of ONE type that can be returned (the pool must be able to place them)."""
    if not board_reinforcements.can_place(state, player_id, base_type):
        return []  # never offer what cannot be placed (empty pool, no board source)
    return [
        oi.option(f"{puppet}|{base_type}", f"{base_type} ({puppet})",
                  meta={"count": int(units.get(base_type, 0))})
        for puppet, units in sorted(seethe_captured(state, player_id).items())
        if int(units.get(base_type, 0)) > 0
    ]


def _seethe_return_options(state: GameState, player_id: str, kind: str) -> list[dict[str, Any]]:
    return [
        option
        for base_type in _seethe_types(state, player_id, kind)
        for option in _seethe_sources(state, player_id, base_type)
    ]


def _seethe_space_ground_fits(
    state: GameState, registry: StaticDataRegistry, player_id: str, position: str,
    base_type: str,
) -> bool:
    """Can a ground force of ``base_type`` stand in this space area?

    A ground force belongs on a planet (RULES.md 26), so the space destination the PAX Seethe
    ruling allows needs a ship with room: the player's own ships there and free capacity for one
    more ground force (tirules R_capacity.md#Rules Reference: the ships' capacity in a system
    limits the fighters and ground forces in its space area).
    """
    report = capacity.capacity_report(state, registry, position, player_id)
    if report.general <= 0:
        return False  # no ship with capacity in the space area
    cargo = dict(report.cargo)
    cargo[base_type] = cargo.get(base_type, 0) + 1
    return report.excess_for(cargo) == 0


def _seethe_targets(
    state: GameState, registry: StaticDataRegistry, player_id: str,
    zones: list[tuple[str, str]], kind: str, base_type: str = "",
) -> list[dict[str, Any]]:
    """Legal destinations for ONE captured piece.

    A ship goes only to space; a ground force goes to a planet the Obsidian controls in that
    system, or to its space area when the Obsidian's ships there have the capacity for THIS type
    (F_firmament Seethe 6, user decision 2026-12-07). The target list is built per captured type,
    so the form never pairs a mech with a space area that only fits infantry.
    """
    options: list[dict[str, Any]] = []
    for value, label in zones:
        position, _, zone = value.partition("|")
        if kind == _SHIPS:
            if zone == _SPACE:
                options.append(oi.option(value, label))
        elif zone != _SPACE or _seethe_space_ground_fits(
            state, registry, player_id, position, base_type
        ):
            options.append(oi.option(value, label))
    return options


def _seethe_take_options(
    state: GameState, registry: StaticDataRegistry, player_id: str, base_type: str
) -> list[dict[str, Any]]:
    """Units of ``base_type`` the Obsidian must take from the board (reinforcements empty)."""
    if not board_reinforcements.needs_board_source(state, player_id, base_type):
        return []
    return [
        oi.option(f"{puppet}|{base_type}|{source}", f"{base_type} from {label}")
        for puppet, units in sorted(seethe_captured(state, player_id).items())
        if int(units.get(base_type, 0)) > 0
        for source, label in board_reinforcements.source_options(
            state, registry, player_id, base_type
        )
    ]


def _seethe_field_types(key: str, state: GameState, player_id: str) -> list[str]:
    """Types a pair field stands for: all ships in one field, one type per ground field."""
    if key == _SHIPS:
        return _seethe_types(state, player_id, _SHIPS)
    return [key.partition(":")[2]] if key.startswith(f"{_GROUND}:") else []


def seethe_status_inputs(
    state: GameState, registry: StaticDataRegistry, player_id: str, _ctx: Mapping[str, Any]
) -> list[dict[str, Any]]:
    """Which captured units return and where each replacement unit is placed.

    One pair field per returnable type (all ships together; each ground type on its own, because
    the space area that fits a mech need not fit an infantry). Every pair the form can express is
    legal: a ship only in space, a ground force on a planet the Obsidian controls or in a space
    area with room for its own type. The first field requires one pair; the rest stay optional
    (the card allows mixing).
    """
    zones = seethe_zones(state, registry, player_id)
    fields: list[tuple[str, str, list[dict[str, Any]], list[dict[str, Any]], int, str]] = []
    ships = _seethe_return_options(state, player_id, _SHIPS)
    ship_targets = _seethe_targets(state, registry, player_id, zones, _SHIPS)
    if ships and ship_targets:
        total = sum(int((option.get("meta") or {}).get("count", 0)) for option in ships)
        fields.append((_SHIPS, "Captured ships to return and replace", ships, ship_targets,
                       total, "System"))
    for base_type in _seethe_types(state, player_id, _GROUND):
        sources = _seethe_sources(state, player_id, base_type)
        targets = _seethe_targets(state, registry, player_id, zones, _GROUND, base_type)
        if not sources or not targets:
            continue
        total = sum(int((option.get("meta") or {}).get("count", 0)) for option in sources)
        fields.append((f"{_GROUND}:{base_type}", f"Captured {base_type} to return and replace",
                       sources, targets, total, "Planet or space area"))
    if not fields:
        return []
    inputs: list[dict[str, Any]] = []
    for index, (key, label, sources, targets, total, target_label) in enumerate(fields):
        inputs.append(oi.pairs(
            key, label, sources, targets, 1 if index == 0 else 0, total,
            source_label="Captured unit", target_label=target_label,
            distinct_targets=False,
        ))
        takes = [
            option
            for base_type in _seethe_field_types(key, state, player_id)
            for option in _seethe_take_options(state, registry, player_id, base_type)
        ]
        if takes:
            inputs.append(oi.pairs(
                f"take_{key}", "Empty reinforcements - take these units from the board",
                takes, targets, 0, len(takes),
                source_label="Unit on the board", target_label=target_label,
                distinct_targets=False,
            ))
    return inputs


def _seethe_status_ready(state: GameState, player_id: str, _ctx: Mapping[str, Any]) -> bool:
    registry = rules_hooks.bound_registry()
    if registry is None:
        return False
    return bool(seethe_status_inputs(state, registry, player_id, {}))


def _take_source(
    takes: list[str], base_type: str, target: str, used: set[int]
) -> str | None:
    for index, value in enumerate(takes):
        if index in used:
            continue
        source, destination = oi.split_pair(value)
        parts = source.split("|")
        if len(parts) == 4 and parts[1] == base_type and destination == target:
            used.add(index)
            return f"{parts[2]}|{parts[3]}"
    return None


@on_event(
    GameEvent.PHASE, Moment.START, _src(), where={"phase": "status"},
    condition=_seethe_status_ready, covers=f"genericcards:{fm.SEETHE}",
    optional=True, inputs=seethe_status_inputs, variant=PAX,
    label="Seethe: return captured units",
)
def seethe_status_pax(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    """Seethe PAX: return captured units; each returns a unit of the same type from your pieces.

    Optional (F_firmament Seethe 5): the Obsidian may keep every captured unit, so this hook is
    an offer to decline rather than a decision the engine enforces.
    """
    params = _params(ctx)
    registry = _registry()
    captured = seethe_captured(state, player_id)
    zone_values = {value for value, _label in seethe_zones(state, registry, player_id)}
    returns = [
        str(value)
        for key, values in params.items()
        if (key == _SHIPS or key.startswith(f"{_GROUND}:")) and isinstance(values, list)
        for value in values
    ]
    if not returns:
        raise ValueError("Choose at least one captured unit to return.")
    used: dict[str, set[int]] = {}
    placed = 0
    first_position = ""
    first_planet = None
    for value in returns:
        source, target = oi.split_pair(value)
        puppet, _, base_type = source.partition("|")
        position, _, zone = target.partition("|")
        if puppet not in captured or base_type not in captured[puppet]:
            raise ValueError("Choose a captured unit of a puppeted player.")
        if target not in zone_values:
            raise ValueError("Place the unit in a legal system.")
        if not capture.space_zone_fits(base_type, zone) and not (
            zone == _SPACE
            and _seethe_space_ground_fits(state, registry, player_id, position, base_type)
        ):
            raise ValueError(
                "Place the unit in a legal system (ships in space, ground forces on a planet "
                "you control or in a space area with room for them)."
            )
        capture.return_unit(state, player_id, puppet, base_type, 1)
        source_on_board = None
        if board_reinforcements.needs_board_source(state, player_id, base_type):
            kind = _seethe_kind(base_type)
            take_key = f"take_{_SHIPS}" if kind == _SHIPS else f"take_{_GROUND}:{base_type}"
            takes = [str(item) for item in (params.get(take_key) or [])]
            source_on_board = _take_source(
                takes, base_type, target, used.setdefault(take_key, set())
            )
            if source_on_board is None:
                raise ValueError(
                    "No such unit in your reinforcements - choose one on the board "
                    "(a system without your command token)."
                )
        system = state.systems[position]
        board_reinforcements.place_unit(
            state, system, zone, player_id, base_type, source=source_on_board,
        )
        placed += 1
        if not first_position:
            first_position = position
            first_planet = None if zone == _SPACE else zone
    ability_notes.note(
        state, player_id, f"abilities:{fm.MARIONETTES}",
        f"Seethe: returns {placed} captured unit(s) and places {placed} from reinforcements",
        position=first_position, planet=first_planet, units={},
    )

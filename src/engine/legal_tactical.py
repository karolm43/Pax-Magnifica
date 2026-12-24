"""Legalne ruchy B5: akcja taktyczna, walka, Space Cannon, inwazja, eksploracja, karty akcji.

Ta sama umowa co ``legal``: kandydaci z obserwacji gracza (ścisła projekcja), PIERWSZY =
bezpieczny ruch domyślny (koniec kroku / pas / odmowa), dalsze = warianty, z których bot losowy
wybiera. Generator nie zna reguł: korzysta z enumeratorów ``core/`` (``legal_move_sources``,
``combat_planets``, ``offense_targets``, ``retreat_destinations``, ``playability``…), a ostateczną
legalność sprawdza Sędzia (odrzucony kandydat => runner próbuje kolejnego).

Warianty są celowo PROSTE (⚠️ ZAŁOŻENIE projektowe, RULES.md 65.3): ruch całej floty ze źródła
z ładunkiem do pełnej pojemności albo bez, produkcja jednej pozycji naraz, lądowanie wszystkich
sił na jedną planetę, bombardowanie wszystkiego w jedną planetę, straty od Sustain Damage i
najsłabszych jednostek. Zdolności „may” w trakcie tych kroków (Gravity Drive, Plasma Scoring,
AFB extra) bot pomija.
"""

from __future__ import annotations

import math
from collections import deque
from collections.abc import Callable, Iterable, Sequence
from typing import Any

from src.core import (
    action_cards,
    battle,
    board_reinforcements,
    bot_seat,
    capacity,
    custodians,
    economy,
    exploration,
    extra_dice,
    galvanize,
    invasion,
    ion_storm,
    movement,
    movement_route,
    neutral,
    offer_inputs,
    payment,
    planet_stats,
    production,
    retreat,
    rules_hooks,
    space_cannon,
    spend_scope,
    tactical,
)
from src.core.battle_units import CombatUnit
from src.core.combat import breakthrough_flags, cost_variant_for
from src.core.game_state import (
    CombatStep,
    GameState,
    InvasionPhase,
    TacticalStep,
    WindowType,
)
from src.core.hex_grid import HexGrid
from src.core.registry import StaticDataRegistry
from src.core.unit_catalog import is_space_unit
from src.engine import actions as act
from src.engine import actions_tactical as tac
from src.engine.actions import Action, EngineContext
from src.engine.observation import Observation

_CARGO = ("infantry", "mech", "fighter")
_MAX_CARD_VARIANTS = 4  # options tried per choice input
_MAX_VARIANTS = 16  # answers per form (card play / offer)
_MAX_MOVE_VARIANTS = 10  # variants per movement source (besides the whole fleet)
_MAX_PRODUCTION_VARIANTS = 24  # production orders per decision step
_MAX_COMMODITY_PRODUCTION_VARIANTS = 3  # orders payable only with commodities, beside the others
_MAX_BOMBARD_SPLITS = 2  # split bombardment candidates (two targets)
_MAX_CANDIDATES_INVASION = 12  # Custodians payment variants


# --- Straty: wspólny plan dla walki, Space Cannon, bombardowania i obrony ----------------------


LossPlan = tuple[dict[str, int], dict[str, int], dict[str, int]]
"""``(sustain, destroy, destroy_damaged)`` - unit counts per base type."""


def _unit_capacity(
    registry: StaticDataRegistry,
    faction: str | None,
    technologies: Sequence[str],
    base_type: str,
    *,
    state: GameState | None = None,
    player_id: str = "",
) -> int:
    """Capacity of one ship of the player (``movement.ship_capacity``: RULES 32.3 T1)."""
    owner = state.players.get(player_id) if state is not None and player_id else None
    return movement.ship_capacity(
        registry, faction, list(technologies), base_type,
        *breakthrough_flags(owner),
        state=state, player_id=player_id,
    )


def _unit_cost(
    registry: StaticDataRegistry, faction: str | None, technologies: Sequence[str],
    base_type: str,
) -> float:
    """Printed cost of the player's unit variant (0 when the data has none)."""
    # Q-1: HEAD cost via combat.cost_variant_for (no breakthrough flags).
    unit = cost_variant_for(registry, faction, list(technologies), base_type)
    return float(unit.cost) if unit is not None and unit.cost is not None else 0.0


def loss_plans(
    units: Iterable[battle.CombatUnit],
    required: int,
    cancels: int,
    targets: set[str] | None = None,
    target_count: int | None = None,
    *,
    registry: StaticDataRegistry | None = None,
    faction: str | None = None,
    technologies: Sequence[str] = (),
    state: GameState | None = None,
    player_id: str = "",
) -> list[LossPlan]:
    """The one hit-assignment planner (combat, Space Cannon, bombardment, planet defense).

    The first two plans are unchanged: Sustain Damage first, then without it (hit shields -
    Quantum Manipulator, RULES.md 62.21 - always cancel first, are never destroyed). The
    weakest units die first (the highest hit threshold). With ``registry`` two more plans use
    the same totals and directed-hit handling with a different victim order: the cheapest
    units first (``faction`` + ``technologies`` pick the player's variants) and "protect
    capacity ships" (ships that provide transport capacity die last). ``targets`` +
    ``target_count`` = directed hits (RULES.md 62.10: Impulse Core, Devotion, Anti-Fighter
    Barrage): that many hits go to those types ONLY ("if able"), the rest to anyone.
    """
    pool = list(units)
    wanted = targets or set()

    def weakest(unit: CombatUnit) -> tuple[Any, ...]:
        return (unit.base_type not in wanted, -unit.hits_on, unit.base_type)

    def cheapest(unit: CombatUnit) -> tuple[Any, ...]:
        cost = _unit_cost(registry, faction, technologies, unit.base_type) if registry else 0.0
        return (unit.base_type not in wanted, cost, -unit.hits_on, unit.base_type)

    def capacity_last(unit: CombatUnit) -> tuple[Any, ...]:
        room = (
            _unit_capacity(
                registry, faction, technologies, unit.base_type,
                state=state, player_id=player_id,
            )
            if registry
            else 0
        )
        return (unit.base_type not in wanted, room > 0, room, -unit.hits_on, unit.base_type)

    plans: list[LossPlan] = []
    for use_sustain in (True, False):
        plan = _loss_plan(pool, required, cancels, wanted, target_count, use_sustain, weakest)
        if plan is not None and plan not in plans:
            plans.append(plan)
    for order in (cheapest, capacity_last):
        plan = _loss_plan(pool, required, cancels, wanted, target_count, True, order)
        if plan is not None and plan not in plans:
            plans.append(plan)
    return plans


def _loss_plan(
    units: list[battle.CombatUnit],
    required: int,
    cancels: int,
    wanted: set[str],
    target_count: int | None,
    use_sustain: bool,
    order: Callable[[CombatUnit], tuple[Any, ...]],
) -> LossPlan | None:
    """One coverage plan, or ``None`` when the pool cannot cover every required hit.

    An incomplete plan is never legal (``battle.plan_losses`` demands an exact coverage total),
    so it is not offered as a candidate at all - the runner would only have to reject it.
    """
    sustain: dict[str, int] = {}
    destroy: dict[str, int] = {}
    destroy_damaged: dict[str, int] = {}
    left = required
    # Sustain Damage granted by a component (Metali Void Shielding, C_relics/metali-void-shielding):
    # one ship of the whole assignment may use it, and the planner must respect that same cap
    # (``battle.plan_losses``: at most 1 granted use per assignment).
    granted_left = 1

    def cancel_with_sustain(group: list[battle.CombatUnit], stop_at: int) -> None:
        nonlocal left, granted_left
        for unit in group:
            if left <= stop_at:
                return
            # ``sustainable`` already counts printed Sustain Damage, the champion's and the
            # granted one - no second predicate may be introduced here (T-0266).
            room = unit.sustainable - sustain.get(unit.base_type, 0)
            if not unit.sustain:
                # The champion's own use is not a granted one; the granted use is shared by the
                # assignment (core rejects a second one).
                room = min(room, (1 if unit.champion_sustain else 0) + granted_left)
            if room > 0 and cancels > 0:
                uses = min(room, -(-(left - stop_at) // cancels))
                sustain[unit.base_type] = sustain.get(unit.base_type, 0) + uses
                left -= uses * cancels
                if not unit.sustain:
                    granted_left -= max(0, uses - (1 if unit.champion_sustain else 0))

    def destroy_units(group: list[battle.CombatUnit], stop_at: int) -> None:
        nonlocal left
        for unit in group:
            if left <= stop_at:
                return
            if unit.shield:
                continue
            bt = unit.base_type
            damaged = unit.damaged + sustain.get(bt, 0)
            take = min(unit.count - damaged - destroy.get(bt, 0), left - stop_at)
            if take > 0:
                destroy[bt] = destroy.get(bt, 0) + take
                left -= take
            take = min(damaged - destroy_damaged.get(bt, 0), left - stop_at)
            if take > 0:
                destroy_damaged[bt] = destroy_damaged.get(bt, 0) + take
                left -= take

    # 1. Hit shields cancel hits without being assigned to anything.
    cancel_with_sustain([u for u in units if u.shield], 0)
    weakest = sorted(units, key=order)
    # 2. Directed hits: only the required types, up to the directed count (shields count too).
    if wanted:
        directed = min(left, max(0, (target_count if target_count is not None else left)
                                 - (required - left)))
        group = [u for u in weakest if u.base_type in wanted]
        stop_at = left - directed
        if use_sustain:
            cancel_with_sustain(group, stop_at)
        destroy_units(group, stop_at)
    # 3. The rest: anyone, Sustain Damage first when allowed.
    if use_sustain:
        cancel_with_sustain(weakest, 0)
    destroy_units(weakest, 0)
    if left > 0:
        return None
    return sustain, destroy, destroy_damaged


# --- Faza akcji: aktywacje i karty akcji -----------------------------------------------------


def action_phase_extras(obs: Observation, ctx: EngineContext) -> list[Action]:
    """Dodatkowe akcje tury (po strategicznej / pasie): aktywacje systemów i karty akcji."""
    s = obs.view
    pid = obs.player_id
    player = s.players[pid]
    result: list[Action] = []
    if player.tactical_cc > 0:
        result.extend(
            tac.TacticalActivate(player_id=pid, position=p) for p in _targets(s, ctx, pid)
        )
    result.extend(action_card_plays(obs, ctx))
    return result


def _targets(s: GameState, ctx: EngineContext, pid: str) -> list[str]:
    """Systemy warte aktywacji: dokąd dolecą własne statki albo gdzie gracz już ma jednostki."""
    positions = sorted(ctx.grid.positions)
    # A hop count on the PLAIN map graph is a lower bound of a legal route only while the
    # player's movement graph has no extra edges (Lost Star Chart, Quantum Entanglement, ...).
    skip = _hop_skip_allowed(s, pid)
    hops = _map_distances(ctx.grid, _ship_systems(s, positions, pid)) if skip else {}
    result: list[str] = []
    # One probe for every target (T-0017): a copy of the view that differs ONLY in
    # ``active_system`` (the other fields are the same objects), so the hook lists of the view
    # answer for it too. Reusing it keeps one allocation instead of one per system.
    probe: GameState | None = None
    for position in positions:
        system = s.systems.get(position)
        if system is not None and pid in system.command_tokens:
            continue
        if ctx.grid.is_impassable(position):
            continue
        own = system is not None and (
            any(n > 0 for n in system.space_units.get(pid, {}).values())
            or any(
                any(n > 0 for n in by_player.get(pid, {}).values())
                for by_player in system.planet_units.values()
            )
        )
        if own:
            result.append(position)
            continue
        if skip and hops.get(position) is None:
            continue  # no ship of the player's is connected to it at all
        if probe is None:
            probe = s.model_copy(update={"active_system": position})
            rules_hooks.share_hooks(probe, s)
        else:
            probe.active_system = position
        if skip:
            # Nothing of the player's stands there, so a ship must arrive: a system farther than
            # the best move range cannot be reached. The range is read from the SAME probe
            # ``legal_move_sources`` gets - a move-value hook may well read ``active_system``.
            distance = hops[position]
            if distance > movement.max_move_range(probe, ctx.grid, ctx.registry, pid):
                continue
        if movement.legal_move_sources(probe, ctx.grid, ctx.registry, pid):
            result.append(position)
    return result


def _ship_systems(s: GameState, positions: Sequence[str], pid: str) -> list[str]:
    """Systems where the player has at least one ship (sources a move can start from)."""
    found: list[str] = []
    for position in positions:
        system = s.systems.get(position)
        if system is None:
            continue
        if any(n > 0 for n in system.space_units.get(pid, {}).values()):
            found.append(position)
    return found


def _hop_skip_allowed(s: GameState, pid: str) -> bool:
    """Whether a plain-map hop count may be compared with a move range (T-0017).

    Sound only while the player's movement graph has no edges beyond map adjacency: every hook
    that adds one (Lost Star Chart, Spatial Conduit Cylinder, Quantum Entanglement, Memoria)
    turns the skip off for this player (``movement.has_extra_adjacency``).
    """
    return not movement.has_extra_adjacency(s, pid)


def _map_distances(grid: HexGrid, sources: Sequence[str]) -> dict[str, int]:
    """Hop distance from the nearest ``sources`` system over the plain map adjacency."""
    distance = dict.fromkeys(sources, 0)
    queue: deque[str] = deque(sources)
    while queue:
        position = queue.popleft()
        step = distance[position] + 1
        for neighbor in grid.neighbors(position):
            if neighbor in distance:
                continue
            distance[neighbor] = step
            queue.append(neighbor)
    return distance


def action_card_plays(obs: Observation, ctx: EngineContext) -> list[Action]:
    """Zagrywalne TERAZ karty akcji z oknem ACTION, z silnikowym efektem (warianty wyborów)."""
    return _card_plays(obs, ctx, reaction=False)


def reaction_card_plays(obs: Observation, ctx: EngineContext) -> list[Action]:
    """REACTION cards playable RIGHT NOW (an open matching window, Sabotage in the hold-play
    window) with the engine effect - ``action_cards.playability`` decides, variants as for ACTION
    cards."""
    return _card_plays(obs, ctx, reaction=True)


def _card_plays(obs: Observation, ctx: EngineContext, *, reaction: bool) -> list[Action]:
    s = obs.view
    pid = obs.player_id
    try:
        rows = action_cards.playability(s, ctx.registry, pid)
    except ValueError:
        return []
    result: list[Action] = []
    for row in rows:
        if not row["playable"] or bool(row["reaction"]) is not reaction or not row["implemented"]:
            continue
        card_id = str(row["card_id"])
        try:
            _implemented, inputs = action_cards.card_inputs(s, ctx.registry, pid, card_id)
        except ValueError:
            continue
        result.extend(
            tac.ActionCardPlay(player_id=pid, card_id=card_id, params=params)
            for params in param_variants(inputs)
        )
    return result


def _plain_multi_picks(
    spec: dict[str, Any],
    options: list[Any],
    minimum: int,
    params: dict[str, Any],
    limit: int,
) -> list[list[Any]]:
    """Single-option picks (spread up to ``limit``) and the first ``max`` options of a plain multi.

    ``baseMax`` is the strict limit until the answer opts in to spending commodities as trade
    goods (``offer_inputs._maximum``). Exact-count fields (``min == max``) add nothing beyond
    the minimal answer; a single pick is only legal when ``minimum <= 1 <= maximum``.
    """
    maximum = (
        int(spec["baseMax"])
        if "baseMax" in spec and not spend_scope.chosen(params)
        else int(spec.get("max", len(options)) or 0)
    )
    picks: list[list[Any]] = []
    if minimum <= 1 <= maximum:
        picks.extend([value] for value in _spread(options, limit))
    if maximum > minimum:
        picks.append(options[:maximum])
    return picks


def param_variants(
    inputs: list[dict[str, Any]], limit: int = _MAX_CARD_VARIANTS
) -> list[dict[str, Any]]:
    """Several valid form answers, the minimal one first (none that leaves its cost unpaid, so
    the list can be empty): each choice input varied on its own
    (up to ``limit`` options spread over its list), the rest minimal
    (``offer_inputs.minimal_params``: one branch of an "A or B" group, dependent fields only
    when they apply), dependent choices varied on top of those answers, number maxima, one
    all-last-options answer, then plain multi-select picks
    (including multis a choice answer makes applicable). A ``merge=True`` choice spreads its
    object value into the parameters, exactly like the UI (``useActionCard.ts``) - without it
    cards such as Reactor Meltdown get no ``planet``/``owner`` and are always rejected."""
    base = offer_inputs.minimal_params(inputs)
    variants: list[dict[str, Any]] = []
    raw_variants: list[dict[str, Any]] = []  # also unpaid ones: a dependent field may cost less

    def add(fixed: dict[str, Any]) -> None:
        if len(variants) >= _MAX_VARIANTS:
            return
        raw = offer_inputs.minimal_params(inputs, fixed)
        if not offer_inputs.covers_payments(inputs, raw):  # this seat cannot pay for it (T-0913)
            if raw not in raw_variants and len(raw_variants) < _MAX_VARIANTS:
                raw_variants.append(raw)
            return
        variant = _merged_params(inputs, raw)
        if variant not in variants:
            variants.append(variant)
            raw_variants.append(raw)

    add({})
    # "Assign exactly N hits" number forms: ONE legal distribution over their unit banks
    # (T-0227). The fields are not independent - a unit that used Sustain Damage cannot then
    # be destroyed as undamaged - so neither the all-minimum answer nor a single field at its
    # maximum can cover the total in general.
    allocation = _hit_allocation(inputs)
    if allocation:
        add(allocation)
    # Capped multi-selects (Tactical Bombardment): the first options may all belong to one
    # owner whose share of the hits is already used up (T-0227).
    for spec in inputs:
        if spec.get("kind") != "multi" or spec.get("key") not in base:
            continue
        key = str(spec["key"])
        if spec.get("capGroups"):
            for answer in _capped_selections(spec):
                add({key: answer})

    choices = [
        s for s in inputs
        if s.get("kind") == "choice" and s.get("options") and s.get("key") in base
    ]
    # EVERY choice input varies (one at a time, the rest minimal): up to ``limit`` options spread
    # over the whole list, first and last included - not just the first input's first options.
    for spec in choices:
        key = str(spec["key"])
        for value in _spread([o["value"] for o in spec["options"]], limit):
            add({key: value})
    # Number inputs: also their maximum (the minimal answer only ever tries the minimum).
    for spec in inputs:
        if (
            spec.get("kind") == "number"
            and spec.get("key") in base
            and not spec.get("sum")
            and offer_inputs.condition_met(spec, base)
        ):
            # A ``sum_group`` field is coupled to the others: raising one alone re-distributes
            # nothing and can break a rule the form cannot express (Manipulate Investments must
            # place on at least 3 different strategy cards - an all-on-5 answer was rejected by
            # the arena's random bot).
            top = spec.get("max")
            if top is not None and top != base[spec["key"]]:
                add({str(spec["key"]): top})
    # ``pairs`` fields ("take X, put it in Y"): every legal answer up to ``max`` (respecting
    # distinctness). The minimal answer moves nothing, so without these the bot never moves an
    # ingress token.
    for spec in inputs:
        if spec.get("kind") != "pairs" or spec.get("key") not in base:
            continue
        key = str(spec["key"])
        for answer in _pair_variants(spec, limit):
            add({key: answer})
    if len(choices) > 1:  # one combined answer: the last option of every choice
        add({str(s["key"]): s["options"][-1]["value"] for s in choices})
    # Dependent choices (``when`` fields absent from the minimal answer: The Acropolis'
    # per-kind fields, Fractal Gate's ship/destination fields): vary each on top of every
    # variant produced so far, in input order, so a second-level field sees the variants
    # its controller produced. Only variants whose answer satisfies the field's ``when``
    # are varied, and an ``exclusive`` ("A or B") branch is varied on a patch WITHOUT its
    # sibling branches: ``minimal_params`` honours a single fixed branch, but fixing both
    # branches (variant + this key) would emit an answer core rejects (T-0862 attempt 3,
    # Brilliance).
    for spec in inputs:
        if spec.get("kind") != "choice" or not spec.get("options"):
            continue
        key = str(spec["key"])
        if key in base:
            continue
        group = spec.get("exclusive")
        siblings = (
            {str(i["key"]) for i in inputs if i.get("exclusive") == group} if group else set()
        )
        values = [o["value"] for o in spec["options"]]
        for variant in list(raw_variants):
            if not offer_inputs.condition_met(spec, variant):
                continue
            for value in _spread(values, limit):
                fixed = {**_picks(variant), key: value}
                if siblings:
                    fixed = {k: v for k, v in fixed.items() if k == key or k not in siblings}
                add(fixed)
    # Plain multi-selects (N'orr Supremacy's prerequisite skips, Discretionary Spending) come
    # LAST so the variants above keep their exact prefix/order and the 16 cap. A mandatory
    # offer that only resolves with a pick was never answerable (T-0829): try each spread
    # single option, then the first ``max``. A multi hidden behind a ``when`` choice (absent
    # from the minimal answer) is varied on top of that variant's choice answer.
    prior = list(raw_variants)
    for spec in inputs:
        if spec.get("kind") != "multi" or spec.get("capGroups"):
            continue
        key = str(spec["key"])
        options = [o["value"] for o in spec.get("options") or []]
        minimum = int(spec.get("min", 0) or 0)
        if key in base:
            for pick in _plain_multi_picks(spec, options, minimum, base, limit):
                add({key: pick})
        else:
            for variant in prior:
                if key not in variant:
                    continue
                for pick in _plain_multi_picks(
                    spec, options, minimum, variant, limit
                ):
                    add({**_picks(variant), key: pick})
    return variants


def _picks(variant: dict[str, Any]) -> dict[str, Any]:
    """A variant's answers without its commodities toggle: another pick, another payment."""
    return {k: v for k, v in variant.items() if k != spend_scope.FLAG}


def _pair_variants(spec: dict[str, Any], limit: int) -> list[list[str]]:
    """Legal answers of a ``pairs`` field, minimal first (all sizes up to ``max``, capped).

    Each answer is a list of ``"<source>><target>"``. Sources are distinct per the field's flags
    up to their capacity (``meta.count`` - a stack may be used several times); targets are
    distinct per the flags. The value space is tiny (a card moves a handful of things).
    """
    source_options = spec.get("sources") or []
    sources = [str(o["value"]) for o in source_options]
    capacities = [offer_inputs.source_capacity(o) for o in source_options]
    targets = [str(o["value"]) for o in spec.get("targets") or []]
    minimum = int(spec.get("min", 0) or 0)
    maximum = int(spec.get("max", 0) or 0)
    distinct_sources = bool(spec.get("distinctSources", True))
    distinct_targets = bool(spec.get("distinctTargets", True))
    if not sources or not targets:
        return [[]] if minimum == 0 else []
    top = maximum
    if distinct_sources:
        top = min(top, sum(capacities))
    if distinct_targets:
        top = min(top, len(targets))
    answers: list[list[str]] = []
    for size in range(minimum, top + 1):
        answers.extend(_pair_sets_of_size(
            sources, capacities, targets, size, distinct_sources, distinct_targets, limit
        ))
    return answers


def _pair_sets_of_size(
    sources: list[str],
    capacities: list[int],
    targets: list[str],
    size: int,
    distinct_sources: bool,
    distinct_targets: bool,
    limit: int,
) -> list[list[str]]:
    """Pair sets of exactly ``size``; each set is generated once (pair order = index order)."""
    result: list[list[str]] = []
    width = len(targets)
    count = len(sources) * width
    used_sources = [0] * len(sources)
    used_targets: set[int] = set()

    def walk(start: int, pairs: list[str]) -> None:
        if len(result) >= limit:
            return
        if len(pairs) == size:
            result.append(list(pairs))
            return
        for index in range(start, count):
            source_index, target_index = divmod(index, width)
            if distinct_sources and used_sources[source_index] >= capacities[source_index]:
                continue
            if distinct_targets and target_index in used_targets:
                continue
            pairs.append(f"{sources[source_index]}{offer_inputs.MOVE_SEP}{targets[target_index]}")
            used_sources[source_index] += 1
            used_targets.add(target_index)
            walk(index, pairs)
            used_sources[source_index] -= 1
            used_targets.discard(target_index)
            pairs.pop()

    walk(0, [])
    return result


def _spread(values: list[Any], limit: int) -> list[Any]:
    """At most ``limit`` values spread evenly over ``values`` (first and last always in)."""
    if len(values) <= limit:
        return values
    if limit <= 1:
        return values[:1]
    last = len(values) - 1
    indices = sorted({round(i * last / (limit - 1)) for i in range(limit)})
    return [values[i] for i in indices]


def _hit_allocation(inputs: list[dict[str, Any]]) -> dict[str, Any] | None:
    """One legal "assign exactly N hits" answer from the form's ``hits`` metadata (T-0227).

    Number fields of such a form are ONE decision, not independent maxima: a unit that used
    Sustain Damage can no longer be destroyed as undamaged, and one sustain use cancels
    ``weight`` hits. Each field names its unit bank (``offer_inputs.hit_number``), so walk the
    banks and pick, per bank, one ``(sustain, destroy, destroy_damaged)`` split whose weighted
    total adds up to the exact hit total. Banks with a higher ``priority`` are served first
    (Impulse Core: non-fighter ships while they can take the hits). ``None`` = not a loss form
    or no exact answer is possible.
    """
    specs = [spec for spec in inputs if isinstance(spec.get("hits"), dict)]
    if not specs:
        return None
    total = int(specs[0]["hits"].get("total") or 0)
    if total <= 0:
        return None
    banks: dict[str, dict[str, Any]] = {}
    for spec in specs:
        info = spec["hits"]
        bank = banks.setdefault(
            str(info.get("unit") or spec.get("key")),
            {
                "count": int(info.get("count") or 0),
                "damaged": int(info.get("damaged") or 0),
                "weight": int(info.get("weight") or 1),
                "priority": int(info.get("priority") or 0),
                "fields": {},
            },
        )
        bank["fields"][str(info.get("part"))] = (
            str(spec["key"]), int(spec.get("max") or 0),
        )
    ordered = sorted(banks.values(), key=lambda bank: -int(bank["priority"]))
    choices = [_hit_bank_options(bank) for bank in ordered]
    suffix = [0] * (len(choices) + 1)
    for index in range(len(choices) - 1, -1, -1):
        suffix[index] = suffix[index + 1] + choices[index][0][0]
    answer: dict[str, Any] = {}

    def walk(index: int, left: int) -> bool:
        if left < 0 or left > suffix[index]:
            return False
        if index == len(ordered):
            return left == 0
        fields = ordered[index]["fields"]
        for hits, sustain, destroy, destroyed_damaged in choices[index]:
            if hits > left:
                continue
            for part, value in (
                ("sustain", sustain),
                ("destroy", destroy),
                ("destroy_damaged", destroyed_damaged),
            ):
                field = fields.get(part)
                if field is not None:
                    answer[field[0]] = value
            if walk(index + 1, left - hits):
                return True
        return False

    return answer if walk(0, total) else None


def _hit_bank_options(bank: dict[str, Any]) -> list[tuple[int, int, int, int]]:
    """``(hits, sustain, destroy, destroy_damaged)`` splits of one unit bank, best first.

    The coupling is ``battle.plan_losses``': at most ``count - damaged - sustain`` undamaged
    units may be destroyed, and a destroyed-damaged unit may come from the already damaged ones
    plus the ones just sustained. One sustain use cancels ``weight`` hits. Sustain-heavy splits
    come first (fewer units lost for the same number of hits).
    """
    fields = bank["fields"]
    max_sustain = int((fields.get("sustain") or ("", 0))[1])
    max_destroy = int((fields.get("destroy") or ("", 0))[1])
    max_damaged = int((fields.get("destroy_damaged") or ("", 0))[1])
    count = int(bank["count"])
    damaged = int(bank["damaged"])
    weight = max(1, int(bank["weight"]))
    options: set[tuple[int, int, int, int]] = set()
    for sustain in range(max_sustain + 1):
        room = max(0, count - damaged - sustain)
        for destroy in range(min(max_destroy, room) + 1):
            for destroyed_damaged in range(min(max_damaged, damaged + sustain) + 1):
                options.add((
                    sustain * weight + destroy + destroyed_damaged,
                    sustain, destroy, destroyed_damaged,
                ))
    return sorted(options, key=lambda row: (-row[0], -row[1], row[2] + row[3]))


def _capped_selections(spec: dict[str, Any]) -> list[list[Any]]:
    """Legal pick sets of a ``multi`` whose options carry a per-group cap (T-0227).

    ``capGroups`` maps an option value to its group (Tactical Bombardment: its owner),
    ``capLimits`` the group's maximum. The first ``min`` options may all belong to one group
    whose cap is smaller, so a plain "first N" answer is rejected (the owners' shares of the
    hits are fixed).
    """
    groups = spec.get("capGroups") or {}
    if not groups:
        return []
    options = [option["value"] for option in spec.get("options") or []]
    limits = {str(key): int(value) for key, value in (spec.get("capLimits") or {}).items()}
    minimum = int(spec.get("min", 0) or 0)
    maximum = int(spec.get("max", len(options)) or 0)

    def take(order: Sequence[Any]) -> list[Any]:
        picked: list[Any] = []
        used: dict[str, int] = {}
        for value in order:
            if len(picked) >= maximum:
                break
            group = str(groups.get(value, ""))
            if group and used.get(group, 0) >= limits.get(group, 0):
                continue
            picked.append(value)
            if group:
                used[group] = used.get(group, 0) + 1
        return picked

    answers: list[list[Any]] = []
    for order in (options, list(reversed(options))):
        picked = take(order)
        if len(picked) >= minimum and picked not in answers:
            answers.append(picked)
    return answers


def _merged_params(
    inputs: list[dict[str, Any]], params: dict[str, Any]
) -> dict[str, Any]:
    """``merge=True``: the chosen object value becomes top-level parameters (UI semantics)."""
    result = dict(params)
    for item in inputs:
        if not item.get("merge") or item.get("kind") != "choice":
            continue
        key = str(item.get("key"))
        if key not in result:
            continue
        value = result.pop(key)
        if isinstance(value, dict):
            result.update(value)
    return result


# --- Kroki akcji taktycznej ------------------------------------------------------------------


def tactical_step(obs: Observation, ctx: EngineContext) -> list[Action]:
    """Aktywny gracz w trakcie akcji taktycznej (bez trwającej walki / inwazji / eksploracji)."""
    s = obs.view
    pid = obs.player_id
    step = s.tactical_step
    end = act.TacticalEnd(player_id=pid)
    nxt = tac.TacticalNext(player_id=pid)
    if step is TacticalStep.MOVEMENT:
        # Ending the action is refused while two players' ships share the active system
        # (the space combat is mandatory) - then the safe default is the next step.
        head: list[Action] = [nxt] if battle.space_combat_required(s) else [end, nxt]
        return [*head, *_moves(s, ctx, pid)]
    if step is TacticalStep.SPACE_COMBAT and battle.space_combat_required(s):
        return [tac.BattleStart(player_id=pid)]
    if step is TacticalStep.INVASION and s.invasion is None:
        # The invasion of this activation was already resolved: only the next step is left.
        return [nxt] if s.invasion_resolved else [nxt, tac.InvasionBegin(player_id=pid)]
    if step is TacticalStep.PRODUCTION:
        return [nxt, *production_orders(s, ctx, pid)]
    return [nxt, end]


def _moves(s: GameState, ctx: EngineContext, pid: str) -> list[Action]:
    """Whole fleet with and without cargo first, then the meaningful partial moves.

    Opcjonalne pola ``POST /tactical/move`` (RULES.md 32, 62.2) dostają po jednym wariancie:
    premia +1 do ruchu (Gravity Drive / Tempesta / Imperator) i jawna trasa. Domyślnie bot gra
    jak dotąd (bez premii, najkrótsza legalna trasa).
    """
    result: list[Action] = []
    sources = movement.legal_move_sources(s, ctx.grid, ctx.registry, pid)
    for source, movable in sorted(sources.items()):
        system = s.systems[source]
        ships = {bt: system.space_units[pid][bt] for bt in movable if system.space_units[pid][bt]}
        if not ships:
            continue
        result.append(tac.TacticalMove(player_id=pid, from_position=source, ships=ships))
        cargo = _cargo(s, ctx, pid, source, ships)
        if cargo:
            result.append(
                tac.TacticalMove(player_id=pid, from_position=source, ships=ships, cargo=cargo)
            )
            galvanized = _galvanized_cargo(system, pid, cargo)
            if galvanized:
                result.append(
                    tac.TacticalMove(
                        player_id=pid, from_position=source, ships=ships, cargo=galvanized
                    )
                )
        result.extend(_move_variants(s, ctx, pid, source, ships, cargo))
        result.extend(_bonus_moves(s, ctx, pid, source, ships, cargo))
    return result


def _galvanized_cargo(
    system: Any, pid: str, cargo: tuple[tac.CargoItem, ...]
) -> tuple[tac.CargoItem, ...]:
    """Ten sam ładunek z zaznaczonymi jednostkami galvanized (wybór właściciela, 62.27)."""
    items: list[tac.CargoItem] = []
    changed = False
    for item in cargo:
        tokens = galvanize.count(system, item.from_zone, pid, item.base_type)
        if tokens > 0:
            items.append(
                item.model_copy(update={"galvanized": min(tokens, item.count)})
            )
            changed = True
        else:
            items.append(item)
    return tuple(items) if changed else ()


def _bonus_moves(
    s: GameState,
    ctx: EngineContext,
    pid: str,
    source: str,
    ships: dict[str, int],
    cargo: tuple[tac.CargoItem, ...],
) -> list[Action]:
    """Wariant z premią +1 do ruchu i wariant z jawną trasą (pola opcjonalne trasy).

    Only variants ``movement.can_move`` accepts for this exact group are offered: the +1 must
    really bring the fleet in range, and the explicit route must fit the fleet's move value
    (gravity-rift bonuses included). An unvalidated explicit route was a generator default the
    random arena bot kept getting rejected for (route 4 > moveValue 2).
    """
    result: list[Action] = []
    bonus_flags = (
        (movement_route.BONUS_GRAVITY_DRIVE, "gravity_drive", "boost"),
        (movement_route.BONUS_TEMPESTA, "tempesta", "tempesta"),
        (movement_route.BONUS_IMPERATOR, "imperator", "imperator"),
    )
    bonuses = movement_route.available_bonuses(s, ctx.grid, ctx.registry, source, pid)
    for name, field, check in bonus_flags:
        if name not in bonuses:
            continue
        if not _group_can_move(s, ctx, pid, source, ships, cargo, **{check: True}):
            continue
        result.append(
            tac.TacticalMove(
                player_id=pid, from_position=source, ships=dict(ships), cargo=cargo,
                gravity_drive=field == "gravity_drive",
                tempesta=field == "tempesta",
                imperator=field == "imperator",
            )
        )
    route = movement.route_through(s, ctx.grid, source, [], pid)
    if (
        route
        and len(route) > 1
        and _group_can_move(s, ctx, pid, source, ships, cargo, route=route)
    ):
        result.append(
            tac.TacticalMove(
                player_id=pid, from_position=source, ships=dict(ships), cargo=cargo,
                route=tuple(route),
            )
        )
    return result


def _move_variants(
    s: GameState,
    ctx: EngineContext,
    pid: str,
    source: str,
    ships: dict[str, int],
    full_cargo: tuple[tac.CargoItem, ...],
) -> list[Action]:
    """One ship / the whole type alone, the fleet without its last carrier, cargo variants.

    Only moves ``movement.can_move`` accepts with exactly this group (and this cargo) are
    offered: a partial group may be illegal (a route the whole fleet can take with a bonus)
    and a cargo choice may not fit the reduced capacity.
    """
    player = s.players[pid]
    faction = player.faction
    technologies = list(player.technologies)
    variants: list[tuple[dict[str, int], tuple[tac.CargoItem, ...]]] = []
    for base_type in sorted(ships):
        one = {base_type: 1}
        variants.append((one, _cargo(s, ctx, pid, source, one)))
        if ships[base_type] > 1:
            whole = {base_type: ships[base_type]}
            variants.append((whole, _cargo(s, ctx, pid, source, whole)))
    # The fleet without its last capacity ship, when units would stay behind: drop the carrier
    # with the smallest capacity (the "last" one to load).
    carriers = sorted(
        (bt for bt in ships if _unit_capacity(
            ctx.registry, faction, technologies, bt, state=s, player_id=pid) > 0),
        key=lambda bt: (_unit_capacity(
            ctx.registry, faction, technologies, bt, state=s, player_id=pid), bt),
    )
    if carriers:
        carrier = carriers[0]
        reduced = {bt: count for bt, count in ships.items() if bt != carrier}
        reduced[carrier] = ships[carrier] - 1
        reduced = {bt: count for bt, count in reduced.items() if count > 0}
        if reduced:
            limited = _cargo(s, ctx, pid, source, reduced)
            if _cargo_size(full_cargo) > _cargo_size(limited):
                variants.append((reduced, limited))
    # Cargo choices with the whole fleet: fighters only, ground forces only, leave one ground
    # force on each planet.
    cargo_start = len(variants)
    for mode in ("fighter", "ground", "leave_one"):
        chosen = _cargo(s, ctx, pid, source, ships, mode=mode)
        if chosen and chosen != full_cargo:
            variants.append((dict(ships), chosen))
    # The reserved cargo choices are checked FIRST; the partial moves only until the list
    # is full, so no check is spent on a move that would be thrown away. With five or more
    # ship types the cargo choices stood last and were cut off before they were ever checked.
    def checked_moves(
        groups: list[tuple[dict[str, int], tuple[tac.CargoItem, ...]]],
        *,
        limit: int,
        seen: list[Action],
    ) -> list[Action]:
        found: list[Action] = []
        for group, cargo in groups:
            if len(found) >= limit:
                break
            if not _can_move_group(s, ctx, pid, source, group, cargo):
                continue
            action = tac.TacticalMove(
                player_id=pid, from_position=source, ships=dict(group), cargo=cargo
            )
            if action not in seen and action not in found:
                found.append(action)
        return found

    reserved = checked_moves(variants[cargo_start:], limit=_MAX_MOVE_VARIANTS, seen=[])
    room = max(0, _MAX_MOVE_VARIANTS - len(reserved))
    kept = checked_moves(variants[:cargo_start], limit=room, seen=reserved)
    return [*kept, *reserved]


def _cargo_size(cargo: tuple[tac.CargoItem, ...]) -> int:
    return sum(item.count for item in cargo)


def _can_move_group(
    s: GameState,
    ctx: EngineContext,
    pid: str,
    source: str,
    ships: dict[str, int],
    cargo: tuple[tac.CargoItem, ...],
) -> bool:
    """Does ``movement.can_move`` accept every ship of this exact group (and its cargo)?"""
    return _group_can_move(s, ctx, pid, source, ships, cargo)


def _group_can_move(
    s: GameState,
    ctx: EngineContext,
    pid: str,
    source: str,
    ships: dict[str, int],
    cargo: tuple[tac.CargoItem, ...],
    **options: Any,
) -> bool:
    """``can_move`` for every ship type of the group, with the variant's own options.

    ``options`` are ``can_move`` extras (``boost``/``tempesta``/``imperator``/``route``): the
    generator validates a variant with the same rule the core will apply.
    """
    return all(
        movement.can_move(
            s, ctx.grid, ctx.registry, source, base_type, pid,
            companions=list(ships), transporting=bool(cargo), **options,
        )[0]
        for base_type in ships
    )


def _cargo(
    s: GameState,
    ctx: EngineContext,
    pid: str,
    source: str,
    ships: dict[str, int],
    *,
    mode: str = "full",
) -> tuple[tac.CargoItem, ...]:
    """Cargo up to the group's capacity: units of the source system (space, then its planets).

    ``mode``: ``full`` (anything up to capacity), ``fighter`` (fighters only), ``ground``
    (ground forces only) and ``leave_one`` (full, but one ground force stays on each planet).
    Units that move as ships are not picked up as cargo (``movement.move_fleet`` subtracts
    them from the source space area).
    """
    player = s.players[pid]
    faction = player.faction
    technologies = list(player.technologies)
    room = sum(
        count * _unit_capacity(
            ctx.registry, faction, technologies, base_type, state=s, player_id=pid)
        for base_type, count in ships.items()
    )
    if room <= 0:
        return ()
    system = s.systems[source]
    zones: list[tuple[str, dict[str, int]]] = [("space", system.space_units.get(pid, {}))]
    zones += [
        (planet, units.get(pid, {})) for planet, units in sorted(system.planet_units.items())
    ]
    items: list[tac.CargoItem] = []
    for zone, units in zones:
        for base_type in _CARGO:
            if zone != "space" and base_type == "fighter":
                continue
            if mode == "fighter" and base_type != "fighter":
                continue
            if mode == "ground" and base_type == "fighter":
                continue
            available = units.get(base_type, 0)
            if zone == "space":
                available -= ships.get(base_type, 0)
            if mode == "leave_one" and zone != "space":
                available -= 1
            used = max(
                1, movement.cargo_capacity_used(
                    ctx.registry, faction, technologies, base_type,
                    *breakthrough_flags(player),
                )
            )
            take = min(max(0, available), room // used)
            if take <= 0:
                continue
            items.append(tac.CargoItem(base_type=base_type, count=take, from_zone=zone))
            room -= take * used
    return tuple(items)


def production_orders(s: GameState, ctx: EngineContext, pid: str) -> list[Action]:
    """Single items first (as before), then larger bundles within the PRODUCTION limit/budget."""
    position = production.production_system(s)
    if position is None:
        return []
    limit = production.remaining_production(s, ctx.grid, ctx.registry, pid)
    if limit <= 0:
        return []
    ground = production.allowed_ground_zones(s, ctx.registry, pid, position)
    budget = production.available_budget(s, ctx.registry, pid)
    units = [
        unit
        for unit in tactical.production_help(s, ctx.registry, pid).units
        if unit.base_type not in production.STRUCTURES
    ]
    if not units:
        return []
    orders: list[tuple[tac.ProduceItem, ...]] = []
    for unit in units:
        for zone in _zones_for(unit.base_type, ground):
            orders.append(
                (
                    tac.ProduceItem(
                        base_type=unit.base_type,
                        count=max(1, int(unit.units_per_cost or 1)),
                        zone=zone,
                    ),
                )
            )
    for unit in units:
        for zone in _zones_for(unit.base_type, ground):
            count = _max_units(unit, limit, budget)
            if count > 1:
                orders.append(
                    (tac.ProduceItem(base_type=unit.base_type, count=count, zone=zone),)
                )
    for base_type in ("fighter", "infantry"):
        filler = next((row for row in units if row.base_type == base_type), None)
        zones = _zones_for(base_type, ground)
        if filler is None or not zones:
            continue
        count = _max_units(filler, limit, budget)
        if count > 1:
            orders.append(
                (tac.ProduceItem(base_type=base_type, count=count, zone=zones[0]),)
            )
    bundles = _mixed_bundles(units, ground, limit, budget)
    orders.extend(bundles)
    # Empty reinforcement pool (R_component_limitations): an order that needs units already on
    # the board gets their sources attached here, so ``production.produce`` can take them; an
    # order without enough board sources is not a legal answer at all (T-0040 Sling Relay).
    prepared: list[tuple[tac.ProduceItem, ...]] = []
    for order in orders:
        attached = _with_board_sources(s, pid, order)
        if attached is not None:
            prepared.append(attached)
    orders = prepared
    # Validate FIRST, limit later: with several ground zones / capacity ships the mixed bundles
    # at the end of the list used to be cut off before they were ever tried.
    allowed: list[tuple[tac.ProduceItem, ...]] = []
    for order in orders:
        if order in allowed or not _production_allowed(s, ctx, pid, order):
            continue
        allowed.append(order)
    result = _production_actions(s, ctx, pid, allowed, bundles, commodities=False)
    grant = production.active_grant(s, pid)
    if economy.lendable_commodities(s, pid) > 0:
        # Orders affordable only when commodities count as trade goods are offered beside
        # the ordinary ones (or alone, when commodities are the only payment) - a few at
        # most: the first orders that need the opt-in, plus the explicit-spend variant the
        # HTTP route carries the flag on. ``lendable_commodities`` is the ONE permission
        # check (lender + commodities held, and not a passive bot seat - RULES.md 62.25/65.9).
        opted = [
            order
            for order in orders
            if order not in allowed
            and _production_allowed(s, ctx, pid, order, commodities=True)
        ]
        if opted:
            extra = _production_actions(s, ctx, pid, opted, bundles, commodities=True)
            spend_variants = [
                action
                for action in extra
                if isinstance(action, tac.TacticalProduce)
                and (action.spend_planets or action.spend_trade_goods)
            ]
            kept = extra[: _MAX_COMMODITY_PRODUCTION_VARIANTS - 1]
            for action in spend_variants:
                if action not in kept and len(kept) < _MAX_COMMODITY_PRODUCTION_VARIANTS:
                    kept.append(action)
            result = [*result, *(action for action in kept if action not in result)]
    if not result and grant is not None and grant.mandatory:
        # A mandatory grant must always have an answer: the player cannot skip it, so if
        # no ordinary order is affordable the commodities opt-in is offered anyway (the
        # one payment rule, RULES.md 43.1a; fuzz PAX mixed seed 16). This stays even where
        # ``lendable_commodities`` is 0 (a passive seat never opts in voluntarily) - the
        # grant itself is not voluntary, so leaving it without an answer would stall the
        # game. (Sling Relay's own input check, ``producible_ships``, runs without the
        # opt-in; it only decides which systems may be offered, not this answer.) The
        # answer carries the flag, and ``actions_tactical._produce`` resolves the payment
        # inside that same ``spend_scope``.
        opted = [
            order
            for order in orders
            if order not in allowed
            and _production_allowed(s, ctx, pid, order, commodities=True)
        ]
        result = _production_actions(s, ctx, pid, opted, bundles, commodities=True)
    return result


def _production_actions(
    s: GameState,
    ctx: EngineContext,
    pid: str,
    allowed: list[tuple[tac.ProduceItem, ...]],
    bundles: list[tuple[tac.ProduceItem, ...]],
    *,
    commodities: bool,
) -> list[Action]:
    """Production answers for the validated orders; ``commodities`` = the payment's opt-in."""
    result: list[Action] = []
    for order in _capped_orders(allowed, bundles):
        action = tac.TacticalProduce(
            player_id=pid, orders=order, commodities_as_trade_goods=commodities
        )
        if action not in result:
            result.append(action)
    if allowed:
        # Jawna płatność (``spend`` w ``/tactical/produce``): jeden wariant dla pierwszej pozycji.
        order = allowed[0]
        spend = _explicit_spend(s, ctx, pid, order, commodities=commodities)
        if spend is not None:
            planets, trade_goods = spend
            action = tac.TacticalProduce(
                player_id=pid, orders=order, spend_planets=planets,
                spend_trade_goods=trade_goods,
                commodities_as_trade_goods=commodities,
            )
            if action not in result:
                result.append(action)
    return result


def _capped_orders(
    orders: list[tuple[tac.ProduceItem, ...]],
    bundles: list[tuple[tac.ProduceItem, ...]],
) -> list[tuple[tac.ProduceItem, ...]]:
    """At most ``_MAX_PRODUCTION_VARIANTS`` validated orders, keeping one mixed bundle per
    capacity ship when it is legal (the older singles give up their slots first)."""
    if len(orders) <= _MAX_PRODUCTION_VARIANTS:
        return orders
    reserved = [order for order in orders if order in bundles][:_MAX_PRODUCTION_VARIANTS]
    room = max(0, _MAX_PRODUCTION_VARIANTS - len(reserved))
    return [*[order for order in orders if order not in reserved][:room], *reserved]


def _explicit_spend(
    s: GameState, ctx: EngineContext, pid: str, order: tuple[tac.ProduceItem, ...],
    *, commodities: bool = False,
) -> tuple[tuple[str, ...], int] | None:
    """Najtańsza jawna płatność za ``order``: centralny wybór najmniejszej straty
    (``payment.pick_payment``, T-0910); ``None`` = brak.

    ``commodities`` resolves the payment with the ``commodities as trade goods`` opt-in, so a
    commodity covers the part no planet does (RULES.md 62.25, one ``spend_scope``).
    """
    cost = production.order_cost(
        s,
        ctx.registry,
        pid,
        [
            production.ProductionOrder(base_type=o.base_type, count=o.count, zone=o.zone)
            for o in order
        ],
    )
    needed = math.ceil(cost)
    if needed <= 0:
        return None
    values = payment.ready_planet_values(s, ctx.registry, pid, "resources")
    worth = max(1, payment.trade_good_value(s, pid))
    with spend_scope.commodities_as_trade_goods(pid, commodities):
        # The central least-loss pick (T-0910) against the scope-aware TG supply.
        planets, trade_goods = payment.pick_payment(
            values, needed, economy.spendable_trade_goods(s, pid), worth
        )
        try:
            really = payment.validate_payment(
                s, ctx.registry, pid, "resources", planets, trade_goods
            )
        except ValueError:
            return None
    if really < needed:
        return None
    return tuple(planets), trade_goods


def _zones_for(base_type: str, ground: list[str]) -> list[str]:
    """Zones a produced unit may land in: space for ships, every allowed ground zone otherwise."""
    if is_space_unit(base_type):
        return ["space"]
    return [zone for zone in ground if zone != "space"] or list(ground)


def _max_units(unit: tactical.ProducibleUnit, limit: int, budget: int) -> int:
    """How many units of ``unit`` fit the remaining PRODUCTION limit and the budget."""
    per_order = float(unit.cost or 0)
    if per_order <= 0:
        return max(0, limit)
    affordable = int(budget // per_order) * max(1, int(unit.units_per_cost or 1))
    return max(0, min(limit, affordable))


def _mixed_bundles(
    units: list[tactical.ProducibleUnit],
    ground: list[str],
    limit: int,
    budget: int,
) -> list[tuple[tac.ProduceItem, ...]]:
    """One carrier/ship with capacity, filled with fighters and infantry (one per capacity ship)."""
    fighter = next((row for row in units if row.base_type == "fighter"), None)
    infantry = next((row for row in units if row.base_type == "infantry"), None)
    ground_zone = (_zones_for("infantry", ground) or [""])[0]
    if fighter is None or infantry is None or not ground_zone:
        return []
    bundles: list[tuple[tac.ProduceItem, ...]] = []
    for ship in units:
        if not is_space_unit(ship.base_type) or ship.capacity <= 0:
            continue
        room = min(int(ship.capacity), max(0, limit - 1))
        fighters = min(room // 2, max(0, _max_units(fighter, room, budget)))
        troops = min(room - fighters, max(0, _max_units(infantry, room, budget)))
        bundle = [
            tac.ProduceItem(base_type=ship.base_type, count=1, zone="space"),
            tac.ProduceItem(base_type="fighter", count=fighters, zone="space"),
            tac.ProduceItem(base_type="infantry", count=troops, zone=ground_zone),
        ]
        bundles.append(tuple(item for item in bundle if item.count > 0))
    return bundles


def _with_board_sources(
    s: GameState, pid: str, order: tuple[tac.ProduceItem, ...]
) -> tuple[tac.ProduceItem, ...] | None:
    """Attach the board units an order needs when the reinforcement pool is short.

    R_component_limitations / R_reinforcements: a player with none of a unit type left in their
    reinforcements may take one of theirs from a system without their command token. ``None`` =
    not enough legal sources, so ``production.produce`` would refuse the order.
    """
    result: list[tac.ProduceItem] = []
    for item in order:
        left = production.reinforcements_left(s, pid, item.base_type)
        need = 0 if left is None else max(0, item.count - left)
        if need == 0:
            result.append(item)
            continue
        sources = board_reinforcements.board_sources(s, pid, item.base_type)[:need]
        if len(sources) < need:
            return None
        result.append(item.model_copy(update={"sources": tuple(sources)}))
    return tuple(result)


def _production_allowed(
    s: GameState, ctx: EngineContext, pid: str, orders: tuple[tac.ProduceItem, ...],
    *, commodities: bool = False,
) -> bool:
    """Would ``production.produce`` accept these orders (limit, zones, budget, reinforcements)?

    ``commodities`` validates the budget with the ``commodities as trade goods`` opt-in, the
    same ``spend_scope`` the payment endpoint resolves (RULES.md 62.25).
    """
    wanted: dict[str, int] = {}
    for item in orders:
        wanted[item.base_type] = wanted.get(item.base_type, 0) + item.count
    for base_type, count in wanted.items():
        left = production.reinforcements_left(s, pid, base_type)
        need = 0 if left is None else max(0, count - left)
        given = sum(len(item.sources) for item in orders if item.base_type == base_type)
        if given < need:
            return False
    try:
        with spend_scope.commodities_as_trade_goods(pid, commodities):
            production.validate_production(
                s,
                ctx.grid,
                ctx.registry,
                pid,
                [
                    production.ProductionOrder(
                        base_type=item.base_type, count=item.count, zone=item.zone
                    )
                    for item in orders
                ],
            )
    except ValueError:
        return False
    return True


def _retreat_cargoes(
    s: GameState, ctx: EngineContext, pid: str, position: str
) -> list[tuple[tac.RetreatCargoItem, ...]]:
    """The engine's default retreat load first, then loads filled by other priorities
    (fighters first from space, planet ground forces first). The filling arithmetic is
    ``core.retreat.cargo_by_priority``; the engine only names the priority. Which load
    ``core`` accepts is checked per destination by :func:`_retreat_valid`."""

    def as_items(pickups: Any) -> tuple[tac.RetreatCargoItem, ...]:
        return tuple(
            tac.RetreatCargoItem(
                base_type=item.base_type,
                count=item.count,
                from_zone=item.from_zone,
                galvanized=item.galvanized,
            )
            for item in pickups
        )

    result = [as_items(retreat.default_cargo(s, ctx.registry, position, pid))]
    for priority, planet_first in (
        (("fighter", "infantry", "mech"), False),
        (("mech", "infantry", "fighter"), True),
    ):
        alternative = as_items(
            retreat.cargo_by_priority(
                s, ctx.registry, position, pid, priority, planet_first=planet_first
            )
        )
        if alternative and alternative not in result:
            result.append(alternative)
    return result


def _retreat_valid(
    s: GameState,
    ctx: EngineContext,
    pid: str,
    position: str,
    destination: str,
    cargo: tuple[tac.RetreatCargoItem, ...],
    token_pool: str | None,
    destinations: list[str],
) -> bool:
    """Would ``core`` refuse this retreat for its destination, cargo or pool? Only those
    refusals (``RetreatRefusedError`` from ``require_choices`` / the read-only
    ``validate_retreat``, which reuses the caller's ``destinations`` instead of searching
    again) filter a candidate. A plain ``ValueError`` from a hook while computing the
    answers is not a refusal and propagates."""
    pickups = [
        movement.CargoPickup(
            base_type=item.base_type, count=item.count, from_zone=item.from_zone,
            galvanized=item.galvanized,
        )
        for item in cargo
    ]
    try:
        retreat.require_choices(s, ctx.registry, position, pid, destination, pickups, token_pool)
        retreat.validate_retreat(
            s, ctx.grid, ctx.registry, position, pid, destination,
            cargo=pickups, token_pool=token_pool, destinations=destinations,
        )
    except retreat.RetreatRefusedError:
        return False
    return True


# --- Walka -----------------------------------------------------------------------------------


def combat(obs: Observation, ctx: EngineContext) -> list[Action]:
    """Prowadzenie walki bez trafień do pokrycia: rzuty atakującego, odwrót, zamknięcie."""
    s = obs.view
    pid = obs.player_id
    fight = s.active_combat
    assert fight is not None
    if fight.step is CombatStep.RETREAT:
        if pid not in fight.retreating:
            return []
        # The route demands the cargo/pool choice when it is real (``require_choices``); send
        # the engine's default load explicitly instead of ``cargo=None``. Every token pool is
        # offered when there is a choice, plus one more cargo load - each checked read-only
        # through ``core`` (``_retreat_valid``). Where the destination goes through an Ion
        # Storm wormhole that needs the player's choice, both ``ion_storm_token`` values are
        # offered (``False`` first: the token is not flipped). The first candidate stays the
        # previous default: first destination, default load, first pool.
        cargoes = _retreat_cargoes(s, ctx, pid, fight.position)
        result: list[Action] = []
        destinations = retreat.retreat_destinations(
            s, ctx.grid, fight.position, pid,
            retreat.movable_ships(s, ctx.registry, fight.position, pid),
        )
        for destination in destinations:
            pools = retreat.token_pool_choices(s, destination, pid)
            pool_options: list[str | None] = (
                [str(pool) for pool in pools] if len(pools) > 1 else [None]
            )
            storm_options: list[bool | None] = (
                [False, True]
                if ion_storm.choice_needed(
                    s, ctx.grid, ctx.registry, fight.position, destination
                )
                is not None
                else [None]
            )

            def offer(
                cargo: tuple[tac.RetreatCargoItem, ...],
                pool: str | None,
                destination: str = destination,
                storm_options: list[bool | None] = storm_options,
            ) -> bool:
                # Checked once per (cargo, pool): the validation never looks at the storm choice.
                if not _retreat_valid(
                    s, ctx, pid, fight.position, destination, cargo, pool, destinations
                ):
                    return False
                for storm in storm_options:
                    action = tac.BattleRetreat(
                        player_id=pid, destination=destination, cargo=cargo, token_pool=pool,
                        ion_storm_token=storm,
                    )
                    if action not in result:
                        result.append(action)
                return True

            offer(cargoes[0], pool_options[0])
            # One more cargo choice beside the default (the first alternative core accepts).
            for alternative in cargoes[1:]:
                if offer(alternative, pool_options[0]):
                    break
            for pool in pool_options[1:]:
                offer(cargoes[0], pool)
        return result
    sides = (fight.attacker, fight.defender)
    if pid not in sides:
        return []
    if fight.step is CombatStep.AFB:
        # AFB rolls for both sides at once: either side's bot may fire it, but not while ANY seat
        # with an extra-dice choice of its own has not stored that pick (RULES.md 62.11). Firing
        # early would resolve that seat's dice on the AUTO fallback and skip its choice; once every
        # such seat has picked, both sides get ``BattleAfb`` (T-0190).
        if any(_seat_with_afb_choice(s, ctx, seat) for seat in sides):
            return []
        return [tac.BattleAfb(player_id=pid)]
    if fight.step is CombatStep.ROLL:
        # Each side rolls its own dice (the defender's bot too); the other side clicks theirs.
        if pid in fight.side_rolls:
            return []
        return [tac.BattleRoll(player_id=pid)]
    if fight.step is CombatStep.DONE:
        return [tac.BattleClose(player_id=pid)] if pid == fight.attacker else []
    return []  # TRIGGERS (oferty), ASSIGN / ANNOUNCE (okna)


def _seat_with_afb_choice(s: GameState, ctx: EngineContext, pid: str) -> bool:
    """The seat has an extra AFB dice choice of its own left to make (a person or a bot seat).

    A passive bot never chooses extra dice, so its side can fire at once (RULES.md 65.9);
    an autonomous seat must be asked first, exactly like a person. A seat that already stored
    its pick (``ActiveCombat.afb_picks``) is NOT still choosing. Neither is a seat that has an
    extra-dice source but no AFB unit to assign it to: ``battle.set_afb_picks`` and the
    ``afb_extra_dice`` generator both need an AFB group, so there is no choice to make (fuzz
    mixed seed 9: a source on a fleet without AFB units).
    """
    player = s.players.get(pid)
    if player is None or bot_seat.engine_decides(player):
        return False
    combat = s.active_combat
    if combat is not None and pid in combat.afb_picks:
        return False
    if not battle.afb_extra_sources(s, pid):
        return False
    return any(
        unit.afb_hits_on for unit in battle.side_units(s, ctx.grid, ctx.registry, pid)
    )


def retreat_window(obs: Observation) -> list[Action]:
    pid = obs.player_id
    return [
        tac.BattleAnnounceRetreat(player_id=pid, announce=False),
        tac.BattleAnnounceRetreat(player_id=pid, announce=True),
    ]


def capacity_window(obs: Observation, ctx: EngineContext) -> list[Action]:
    window = obs.view.pending_window
    assert window is not None
    position = str(window.context.get("position", ""))
    report = capacity.capacity_report(obs.view, ctx.registry, position, obs.player_id)
    removals = capacity.removal_options(report) or [capacity.auto_removal(report)]
    return [
        tac.CapacityResolve(player_id=obs.player_id, remove=remove) for remove in removals
    ]


def space_cannon_window(obs: Observation, ctx: EngineContext) -> list[Action]:
    """Okno Space Cannon Offense: cel przypisuje straty, bieżący strzelec strzela albo pasuje.

    Neutral units have no owner: the SPEAKER assigns their losses (R_neutral_units notes/10.1),
    so the assign candidates go to ``neutral.decision_maker``, not to the target's id - asking
    only ``pending.target`` left the window with nobody able to move (T-0028, fuzz agenda seed 4).
    """
    s = obs.view
    pid = obs.player_id
    if space_cannon.assignment_paused(s):
        # T-0558: the assignment is paused at the destruction point - the owner's answer to
        # that offer (enumerated with the offers) is the only legal decision in this window;
        # fire/pass would be refused by core (422).
        return []
    pending = space_cannon.pending_hits(s)
    if pending is not None:
        if neutral.decision_maker(s, pending.target) != pid:
            return []
        target = pending.target
        units = space_cannon.combat_view(s, target, ctx.registry).values()
        required = space_cannon.required_hits(s, target, ctx.registry)
        faction, technologies, _bt, _flipped = neutral.variant_key(s, ctx.registry, target)
        return [
            tac.SpaceCannonAssign(
                player_id=pid, target=target, sustain=a, destroy=b, destroy_damaged=c
            )
            for a, b, c in loss_plans(
                units, required, battle.sustain_cancels(s, target),
                registry=ctx.registry,
                faction=faction,
                technologies=technologies,
                state=s, player_id=target,
            )
        ]
    window = s.pending_window
    if window is None or window.current_responder != pid:
        return []
    fire: list[Action] = []
    sources = extra_dice.sources(s, pid, rules_hooks.POINT_SPACE_CANNON_EXTRA_DICE)
    shooters = space_cannon.offense_shooters(s, ctx.grid, ctx.registry, pid)
    for target in space_cannon.offense_targets(s, pid):
        fire.append(tac.SpaceCannonFire(player_id=pid, target=target))
        if sources and shooters:
            fire.append(
                tac.SpaceCannonFire(
                    player_id=pid, target=target, plasma_unit=shooters[0].key
                )
            )
            fire.append(
                tac.SpaceCannonFire(
                    player_id=pid, target=target,
                    extra_picks={sources[0].key: "auto"},
                )
            )
    return [tac.SpaceCannonPass(player_id=pid), *fire]


# --- Inwazja ---------------------------------------------------------------------------------


def invasion_step(obs: Observation, ctx: EngineContext) -> list[Action]:
    s = obs.view
    pid = obs.player_id
    inv = s.invasion
    assert inv is not None
    nxt = tac.InvasionNext(player_id=pid)
    # Trafienia czekające na obrońców planet (bombardowanie) albo atakującego (obrona).
    for key in sorted(inv.bombard_pending):
        if inv.bombard_pending[key] <= 0:
            continue
        defender = invasion.bombard_defender(inv, key)
        # Neutral ground forces have no owner to decide: the SPEAKER assigns their hits
        # (R_neutral_units notes/10.1). The loss plan is built for the neutral units, the action
        # for the speaker (fuzz siege seed 1913).
        if defender == pid or neutral.decision_maker(s, defender) == pid:
            planet = invasion.split_bombard_key(key)[0]  # "planeta@gracz" przy koegzystencji
            return _planet_losses(
                s, ctx, pid, planet, tac.InvasionBombardAssign, bombard=True, owner=defender
            )
    if inv.phase is InvasionPhase.SPACE_CANNON_DEFENSE:
        for planet in sorted(inv.defense_pending):
            if inv.defense_pending[planet] > 0:
                if pid != inv.attacker:
                    return []
                return _planet_losses(s, ctx, pid, planet, tac.InvasionDefenseAssign, bombard=False)
        for planet in invasion.undefended_open(s, ctx.registry):
            owners = {sh.player_id for sh in invasion.defense_shooters(s, ctx.registry, planet)}
            if pid in owners:
                fire = [tac.InvasionDefenseFire(player_id=pid, planet=planet)]
                sources = extra_dice.sources(s, pid, rules_hooks.POINT_SPACE_CANNON_EXTRA_DICE)
                shooters = [
                    sh for sh in invasion.defense_shooters(s, ctx.registry, planet)
                    if sh.player_id == pid
                ]
                if sources and shooters:
                    fire.append(
                        tac.InvasionDefenseFire(
                            player_id=pid, planet=planet, plasma_unit=shooters[0].key
                        )
                    )
                    fire.append(
                        tac.InvasionDefenseFire(
                            player_id=pid, planet=planet,
                            extra_dice={sources[0].key: "auto"},
                        )
                    )
                return [tac.InvasionDefensePass(player_id=pid, planet=planet), *fire]
            if owners:
                return []  # czekamy na obrońcę tej planety
    if pid != inv.attacker or inv.bombard_pending:
        return []
    if inv.phase is InvasionPhase.BOMBARDMENT:
        return [nxt, *_bombards(s, ctx, pid)]
    if inv.phase is InvasionPhase.COMMIT:
        return [nxt, *_commits(s, ctx, pid)]
    if inv.phase is InvasionPhase.GROUND_COMBAT:
        planets = invasion.combat_planets(s, ctx.registry)
        if planets:
            return [tac.BattleStart(player_id=pid, planet=p) for p in planets]
    return [nxt]


def _planet_losses(
    s: GameState,
    ctx: EngineContext,
    pid: str,
    planet: str,
    cls: type[tac.InvasionBombardAssign] | type[tac.InvasionDefenseAssign],
    *,
    bombard: bool,
    owner: str | None = None,
) -> list[Action]:
    inv = s.invasion
    assert inv is not None
    units_owner = owner or pid
    units = battle.combat_units(
        s, ctx.grid, ctx.registry, kind="ground", position=inv.position, planet=planet,
        player_id=units_owner,
    )
    required = (
        invasion.required_bombard_hits(s, ctx.grid, ctx.registry, planet, units_owner)
        if bombard
        else invasion.required_defense_hits(s, ctx.grid, ctx.registry, planet)
    )
    player = s.players.get(units_owner)
    target = units_owner if units_owner != pid else None
    plans = list(
        loss_plans(
            units, required, battle.sustain_cancels(s, units_owner),
            registry=ctx.registry,
            faction=player.faction if player is not None else None,
            technologies=list(player.technologies) if player is not None else [],
            state=s, player_id=units_owner,
        )
    )
    if cls is tac.InvasionBombardAssign:
        return [
            tac.InvasionBombardAssign(
                player_id=pid, target=target, planet=planet, sustain=a, destroy=b,
                destroy_damaged=c,
            )
            for a, b, c in plans
        ]
    return [
        tac.InvasionDefenseAssign(
            player_id=pid, planet=planet, sustain=a, destroy=b, destroy_damaged=c
        )
        for a, b, c in plans
    ]


def _bombards(s: GameState, ctx: EngineContext, pid: str) -> list[Action]:
    """All bombarding units on one planet per assignment, one variant per defender.

    Coexistence (several players' ground forces on one planet) needs the target player in every
    assignment (``invasion.BombardAssignment.target``, R_coexistence 11): one candidate per
    defender. A single defender needs no choice (``None``).
    """
    groups = invasion.bombard_groups(s, ctx.registry, ctx.grid)
    if not groups:
        return []
    infos = {info.planet: info for info in invasion.planet_infos(s, ctx.registry)}
    combos: list[tuple[str, str | None]] = []
    for planet in invasion.bombard_targets(s, ctx.registry):
        defenders = list(infos[planet].defenders) if planet in infos else []
        if len(defenders) > 1:
            combos.extend((planet, defender) for defender in defenders)
        else:
            combos.append((planet, None))
    if not combos:
        return []
    sources = extra_dice.sources(s, pid, rules_hooks.POINT_BOMBARDMENT_EXTRA_DICE)
    result: list[Action] = []

    def assignment_key(combo: tuple[str, str | None]) -> str:
        """Key of a first assignment (``typ|planeta[|gracz]``) - cap for Plasma Scoring."""
        planet, target = combo
        base = f"{groups[0].base_type}|{planet}"
        return f"{base}|{target}" if target else base

    for combo in combos:
        planet, target = combo
        assignments = tuple((g.base_type, planet, g.count, target) for g in groups)
        result.append(tac.InvasionBombard(player_id=pid, assignments=assignments))
        if sources:
            # Opcjonalne dodatkowe kości (Plasma Scoring i podobne) - trasa przyjmuje oba pola.
            result.append(
                tac.InvasionBombard(
                    player_id=pid, assignments=assignments, plasma_unit=assignment_key(combo)
                )
            )
            result.append(
                tac.InvasionBombard(
                    player_id=pid, assignments=assignments,
                    extra_dice={sources[0].key: "auto"},
                )
            )
    if len(groups) > 1 and len(combos) > 1:
        # Split over two targets: every bombarding unit is still used ("all or nothing").
        first = combos[0]
        second = next((combo for combo in combos[1:] if combo[0] != first[0]), None)
        if second is not None:
            ordered = sorted(groups, key=lambda g: g.base_type)
            for index in range(1, len(ordered)):
                halves = [
                    first if position < index else second for position in range(len(ordered))
                ]
                assignments = tuple(
                    (g.base_type, half[0], g.count, half[1])
                    for g, half in zip(ordered, halves, strict=True)
                )
                result.append(tac.InvasionBombard(player_id=pid, assignments=assignments))
                if len(result) >= len(combos) + _MAX_BOMBARD_SPLITS:
                    break
    return result


def _commits(s: GameState, ctx: EngineContext, pid: str) -> list[Action]:
    inv = s.invasion
    assert inv is not None
    system = s.systems.get(inv.position)
    if system is None:
        return []
    in_space = system.space_units.get(pid, {})
    forces = {bt: n for bt, n in in_space.items() if bt in ("infantry", "mech") and n > 0}
    planets = _landing_planets(s, ctx, pid, inv.position)
    result: list[Action] = []
    if forces and planets:
        result.extend(
            tac.InvasionCommit(player_id=pid, commits={planet: dict(forces)})
            for planet in planets
        )
        # All but one ground force of each type (one more planet keeps it at home).
        if sum(forces.values()) > 1:
            fewer = {bt: n - 1 for bt, n in forces.items() if n - 1 > 0}
            if fewer:
                result.extend(
                    tac.InvasionCommit(player_id=pid, commits={planet: dict(fewer)})
                    for planet in planets
                )
        # An even split over two or more planets.
        if len(planets) > 1:
            result.append(tac.InvasionCommit(player_id=pid, commits=_even_commit(forces, planets)))
    if invasion.custodians_block_reason(s, ctx.registry) is None:
        result.extend(_custodians_commits(s, ctx, pid))
    return result


def _landing_planets(s: GameState, ctx: EngineContext, pid: str, position: str) -> list[str]:
    """Planets of the active system ground forces may land on (no station, DMZ, Custodians)."""
    sealed = custodians.landing_blocked(s, ctx.registry, position)
    return [
        planet
        for planet in invasion.system_planets(s, ctx.registry, position)
        if planet not in sealed
        and not planet_stats.is_space_station(ctx.registry, planet)
        and not planet_stats.is_demilitarized(s, planet)
    ]


def _even_commit(forces: dict[str, int], planets: list[str]) -> dict[str, dict[str, int]]:
    """Deal every base type round-robin over the planets (deterministic)."""
    commits: dict[str, dict[str, int]] = {}
    for base_type in sorted(forces):
        count = forces[base_type]
        for index in range(count):
            planet = planets[index % len(planets)]
            by_type = commits.setdefault(planet, {})
            by_type[base_type] = by_type.get(base_type, 0) + 1
    return {planet: by_type for planet, by_type in commits.items() if by_type}


def _custodians_commits(s: GameState, ctx: EngineContext, pid: str) -> list[Action]:
    """Custodians toll variants (T-0910 attempts 2-3): at cost 0 (Blood Ties) the only
    variant is ``((), 0)`` - never a trade good for nothing, also with no ready planet.
    Otherwise "planets only" (``pick_planets``) and one genuinely different variant with at
    least 1 trade good - over the trade-goods counts that can matter (bounded by
    ``ceil(cost / worth)``), ``pick_planets`` for the rest, smallest loss first, then fewest
    trade goods. With no ready planet the trade-goods-only payment is offered on its own."""
    cost = custodians.removal_cost(s, pid)
    if cost <= 0:
        return [
            tac.InvasionCustodians(player_id=pid, planets=(), trade_goods=0),
        ]
    values = custodians.influence_options(s, ctx.registry, pid)
    variants = []
    planets_only = payment.pick_planets(values, cost)
    if sum(values[p] for p in planets_only) >= cost:
        variants.append((tuple(planets_only), 0))
    worth = max(1, payment.trade_good_value(s, pid))
    trade_goods = s.players[pid].trade_goods
    best_tg: tuple[tuple[int, int, int, tuple[str, ...]], tuple[str, ...], int] | None = None
    for goods in range(1, min(trade_goods, -(-cost // worth)) + 1):
        picked = payment.pick_planets(values, max(0, cost - goods * worth))
        paid = sum(values[p] for p in picked) + goods * worth
        if paid < cost:
            continue
        key = (paid - cost, goods, len(picked), tuple(picked))
        if best_tg is None or key < best_tg[0]:
            best_tg = (key, tuple(picked), goods)
    if best_tg is not None:
        variants.append((best_tg[1], best_tg[2]))
    return [
        tac.InvasionCustodians(player_id=pid, planets=planets_paid, trade_goods=goods)
        for planets_paid, goods in variants[:_MAX_CANDIDATES_INVASION]
    ]


# --- Eksploracja -----------------------------------------------------------------------------


def exploration_step(obs: Observation, ctx: EngineContext) -> list[Action]:
    s = obs.view
    pid = obs.player_id
    ex = s.exploration
    assert ex is not None
    if ex.player_id != pid:
        return []
    if ex.current is not None and ex.current.candidates:
        return [
            tac.ExplorationChoose(player_id=pid, card=card) for card in ex.current.candidates
        ]
    if ex.current is not None:
        result: list[Action] = []
        for option in exploration.options_for(s, ctx.registry):
            if not option.enabled:
                continue
            if option.params:
                result.extend(
                    tac.ExplorationResolve(player_id=pid, option=option.id, param=p)
                    for p, _label in option.params
                )
            else:
                result.append(tac.ExplorationResolve(player_id=pid, option=option.id))
        return result
    if not ex.queue:
        return [tac.ExplorationFinish(player_id=pid)]
    draws: list[Action] = []
    for planet in ex.queue:
        traits = exploration.planet_traits(ctx.registry, planet, s)
        decks: list[str | None] = [None] if len(traits) == 1 else list(traits)
        extras = [False, True] if exploration.extra_draw_allowed(s, pid, planet) else [False]
        draws.extend(
            tac.ExplorationDraw(player_id=pid, planet=planet, deck=d, extra=e)
            for d in decks for e in extras
        )
    return draws


# Okna obsługiwane przez ten moduł (``legal._window``).
WINDOW_HANDLERS = {
    WindowType.SPACE_CANNON,
    WindowType.COMBAT_RETREAT,
    WindowType.CAPACITY,
}

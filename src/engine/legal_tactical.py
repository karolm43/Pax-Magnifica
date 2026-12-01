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

from collections.abc import Iterable
from typing import Any

from src.core import (
    action_cards,
    battle,
    capacity,
    exploration,
    invasion,
    movement,
    offer_inputs,
    production,
    retreat,
    space_cannon,
    tactical,
)
from src.core.game_state import (
    CombatStep,
    ControlType,
    GameState,
    InvasionPhase,
    TacticalStep,
    WindowType,
)
from src.core.unit_catalog import is_space_unit
from src.engine import actions as act
from src.engine import actions_tactical as tac
from src.engine.actions import Action, EngineContext
from src.engine.observation import Observation

_CARGO = ("infantry", "mech", "fighter")
_MAX_CARD_VARIANTS = 4  # options tried per choice input
_MAX_VARIANTS = 16  # answers per form (card play / offer)


# --- Straty: wspólny plan dla walki, Space Cannon, bombardowania i obrony ----------------------


LossPlan = tuple[dict[str, int], dict[str, int], dict[str, int]]
"""``(sustain, destroy, destroy_damaged)`` - unit counts per base type."""


def loss_plans(
    units: Iterable[battle.CombatUnit],
    required: int,
    cancels: int,
    targets: set[str] | None = None,
    target_count: int | None = None,
) -> list[LossPlan]:
    """The one hit-assignment planner (combat, Space Cannon, bombardment, planet defense).

    Two variants: Sustain Damage first, then without it (hit shields - Quantum Manipulator,
    RULES.md 62.21 - always cancel first, are never destroyed). The weakest units die first (the
    highest hit threshold). ``targets`` + ``target_count`` = directed hits (RULES.md 62.10: Impulse
    Core, Devotion, Anti-Fighter Barrage): that many hits go to those types ONLY ("if able"),
    the rest to anyone."""
    pool = list(units)
    wanted = targets or set()
    plans: list[LossPlan] = []
    for use_sustain in (True, False):
        plan = _loss_plan(pool, required, cancels, wanted, target_count, use_sustain)
        if plan not in plans:
            plans.append(plan)
    return plans


def _loss_plan(
    units: list[battle.CombatUnit],
    required: int,
    cancels: int,
    wanted: set[str],
    target_count: int | None,
    use_sustain: bool,
) -> LossPlan:
    sustain: dict[str, int] = {}
    destroy: dict[str, int] = {}
    destroy_damaged: dict[str, int] = {}
    left = required

    def cancel_with_sustain(group: list[battle.CombatUnit], stop_at: int) -> None:
        nonlocal left
        for unit in group:
            if left <= stop_at:
                return
            can = unit.sustain or unit.champion_sustain
            room = unit.sustainable - sustain.get(unit.base_type, 0)
            if can and room > 0 and cancels > 0:
                uses = min(room, -(-(left - stop_at) // cancels))
                sustain[unit.base_type] = sustain.get(unit.base_type, 0) + uses
                left -= uses * cancels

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
    weakest = sorted(units, key=lambda u: (u.base_type not in wanted, -u.hits_on, u.base_type))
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
    result: list[str] = []
    for position in sorted(ctx.grid.positions):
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
        probe = s.model_copy(update={"active_system": position})
        if movement.legal_move_sources(probe, ctx.grid, ctx.registry, pid):
            result.append(position)
    return result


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


def param_variants(
    inputs: list[dict[str, Any]], limit: int = _MAX_CARD_VARIANTS
) -> list[dict[str, Any]]:
    """Several valid form answers, the minimal one first: each choice input varied on its own
    (up to ``limit`` options spread over its list), the rest minimal
    (``offer_inputs.minimal_params``: one branch of an "A or B" group, dependent fields only
    when they apply), number maxima, one all-last-options answer. A ``merge=True`` choice
    spreads its object value into the parameters, exactly like the UI (``useActionCard.ts``) -
    without it cards such as Reactor Meltdown get no ``planet``/``owner`` and are always
    rejected."""
    base = offer_inputs.minimal_params(inputs)
    variants: list[dict[str, Any]] = [_merged_params(inputs, base)]

    def add(fixed: dict[str, Any]) -> None:
        if len(variants) >= _MAX_VARIANTS:
            return
        variant = _merged_params(inputs, offer_inputs.minimal_params(inputs, fixed))
        if variant not in variants:
            variants.append(variant)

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
        if spec.get("kind") == "number" and spec.get("key") in base:
            top = spec.get("max")
            if top is not None and top != base[spec["key"]]:
                add({str(spec["key"]): top})
    if len(choices) > 1:  # one combined answer: the last option of every choice
        add({str(s["key"]): s["options"][-1]["value"] for s in choices})
    return variants


def _spread(values: list[Any], limit: int) -> list[Any]:
    """At most ``limit`` values spread evenly over ``values`` (first and last always in)."""
    if len(values) <= limit:
        return values
    if limit <= 1:
        return values[:1]
    last = len(values) - 1
    indices = sorted({round(i * last / (limit - 1)) for i in range(limit)})
    return [values[i] for i in indices]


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
        return [nxt, tac.InvasionBegin(player_id=pid)]
    if step is TacticalStep.PRODUCTION:
        return [nxt, *production_orders(s, ctx, pid)]
    return [nxt, end]


def _moves(s: GameState, ctx: EngineContext, pid: str) -> list[Action]:
    result: list[Action] = []
    sources = movement.legal_move_sources(s, ctx.grid, ctx.registry, pid)
    for source, movable in sorted(sources.items()):
        system = s.systems[source]
        ships = {bt: system.space_units[pid][bt] for bt in movable}
        result.append(tac.TacticalMove(player_id=pid, from_position=source, ships=ships))
        cargo = _cargo(s, ctx, pid, source, ships)
        if cargo:
            result.append(
                tac.TacticalMove(player_id=pid, from_position=source, ships=ships, cargo=cargo)
            )
    return result


def _cargo(
    s: GameState, ctx: EngineContext, pid: str, source: str, ships: dict[str, int]
) -> tuple[tac.CargoItem, ...]:
    """Ładunek do pełnej pojemności: siły z przestrzeni i z własnych planet systemu źródłowego."""
    room = 0
    for bt, n in ships.items():
        unit = invasion.unit_variant(s, ctx.registry, pid, bt)
        room += n * int((unit.capacity_value if unit is not None else 0) or 0)
    if room <= 0:
        return ()
    system = s.systems[source]
    zones: list[tuple[str, dict[str, int]]] = [("space", system.space_units.get(pid, {}))]
    zones += [(planet, units.get(pid, {})) for planet, units in sorted(system.planet_units.items())]
    items: list[tac.CargoItem] = []
    for zone, units in zones:
        for bt in _CARGO:
            if zone != "space" and bt == "fighter":
                continue
            take = min(units.get(bt, 0), room)
            if take > 0:
                items.append(tac.CargoItem(base_type=bt, count=take, from_zone=zone))
                room -= take
    return tuple(items)


def production_orders(s: GameState, ctx: EngineContext, pid: str) -> list[Action]:
    position = production.production_system(s)
    if position is None or production.remaining_production(s, ctx.grid, ctx.registry, pid) <= 0:
        return []
    ground = production.allowed_ground_zones(s, ctx.registry, pid, position)
    result: list[Action] = []
    for unit in tactical.production_help(s, ctx.registry, pid).units:
        if unit.base_type in production.STRUCTURES:
            continue
        zone = "space" if is_space_unit(unit.base_type) else (ground[0] if ground else None)
        if zone is None:
            continue
        item = tac.ProduceItem(
            base_type=unit.base_type, count=max(1, int(unit.units_per_cost or 1)), zone=zone
        )
        result.append(tac.TacticalProduce(player_id=pid, orders=(item,)))
    return result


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
        # The route demands the cargo/pool choice when it is real (``require_choices``); send the
        # engine's default load explicitly instead of ``cargo=None``.
        cargo = tuple(
            tac.RetreatCargoItem(
                base_type=item.base_type, count=item.count, from_zone=item.from_zone
            )
            for item in retreat.default_cargo(s, ctx.registry, fight.position, pid)
        )
        result: list[Action] = []
        for destination in retreat.retreat_destinations(
            s, ctx.grid, fight.position, pid
        ):
            pools = retreat.token_pool_choices(s, destination, pid)
            result.append(
                tac.BattleRetreat(
                    player_id=pid, destination=destination, cargo=cargo,
                    token_pool=pools[0] if len(pools) > 1 else None,
                )
            )
        return result
    sides = (fight.attacker, fight.defender)
    if pid not in sides:
        return []
    if fight.step is CombatStep.AFB:
        # AFB rolls for both sides at once: either side's bot may fire it, but not while a human
        # opponent still has an extra-dice choice to make (RULES.md 62.11).
        if any(_human_with_afb_choice(s, other) for other in sides if other != pid):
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


def _human_with_afb_choice(s: GameState, pid: str) -> bool:
    player = s.players.get(pid)
    if player is None or player.control_type is ControlType.BOT:
        return False
    return bool(battle.afb_extra_sources(s, pid))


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
    return [tac.CapacityResolve(player_id=obs.player_id, remove=capacity.auto_removal(report))]


def space_cannon_window(obs: Observation, ctx: EngineContext) -> list[Action]:
    """Okno Space Cannon Offense: cel przypisuje straty, bieżący strzelec strzela albo pasuje."""
    s = obs.view
    pid = obs.player_id
    pending = space_cannon.pending_hits(s)
    if pending is not None:
        if pending.target != pid:
            return []
        units = space_cannon.combat_view(s, pid, ctx.registry).values()
        required = space_cannon.required_hits(s, pid, ctx.registry)
        return [
            tac.SpaceCannonAssign(player_id=pid, sustain=a, destroy=b, destroy_damaged=c)
            for a, b, c in loss_plans(units, required, battle.sustain_cancels(s, pid))
        ]
    window = s.pending_window
    if window is None or window.current_responder != pid:
        return []
    fire = [
        tac.SpaceCannonFire(player_id=pid, target=t)
        for t in space_cannon.offense_targets(s, pid)
    ]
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
        if inv.bombard_pending[key] > 0 and invasion.bombard_defender(inv, key) == pid:
            planet = invasion.split_bombard_key(key)[0]  # „planeta@gracz” przy koegzystencji
            return _planet_losses(s, ctx, pid, planet, tac.InvasionBombardAssign, bombard=True)
    if inv.phase is InvasionPhase.SPACE_CANNON_DEFENSE:
        for planet in sorted(inv.defense_pending):
            if inv.defense_pending[planet] > 0:
                if pid != inv.attacker:
                    return []
                return _planet_losses(s, ctx, pid, planet, tac.InvasionDefenseAssign, bombard=False)
        for planet in invasion.undefended_open(s, ctx.registry):
            owners = {sh.player_id for sh in invasion.defense_shooters(s, ctx.registry, planet)}
            if pid in owners:
                return [
                    tac.InvasionDefensePass(player_id=pid, planet=planet),
                    tac.InvasionDefenseFire(player_id=pid, planet=planet),
                ]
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
) -> list[Action]:
    inv = s.invasion
    assert inv is not None
    units = battle.combat_units(
        s, ctx.grid, ctx.registry, kind="ground", position=inv.position, planet=planet,
        player_id=pid,
    )
    required = (
        invasion.required_bombard_hits(s, ctx.grid, ctx.registry, planet, pid)
        if bombard
        else invasion.required_defense_hits(s, ctx.grid, ctx.registry, planet)
    )
    return [
        cls(player_id=pid, planet=planet, sustain=a, destroy=b, destroy_damaged=c)
        for a, b, c in loss_plans(units, required, battle.sustain_cancels(s, pid))
    ]


def _bombards(s: GameState, ctx: EngineContext, pid: str) -> list[Action]:
    groups = invasion.bombard_groups(s, ctx.registry)
    if not groups:
        return []
    return [
        tac.InvasionBombard(
            player_id=pid, assignments=tuple((g.base_type, planet, g.count) for g in groups)
        )
        for planet in invasion.bombard_targets(s, ctx.registry)
    ]


def _commits(s: GameState, ctx: EngineContext, pid: str) -> list[Action]:
    inv = s.invasion
    assert inv is not None
    system = s.systems.get(inv.position)
    if system is None:
        return []
    in_space = system.space_units.get(pid, {})
    forces = {bt: n for bt, n in in_space.items() if bt in ("infantry", "mech") and n > 0}
    result: list[Action] = []
    if forces:
        result.extend(
            tac.InvasionCommit(player_id=pid, commits={planet: dict(forces)})
            for planet in invasion.system_planets(s, ctx.registry, inv.position)
        )
    if invasion.custodians_block_reason(s, ctx.registry) is None:
        player = s.players[pid]
        ready = [
            planet
            for sys in s.systems.values()
            for planet, owner in sys.planet_owners.items()
            if owner == pid and planet not in player.exhausted_planets
        ]
        result.append(
            tac.InvasionCustodians(player_id=pid, planets=tuple(sorted(ready)), trade_goods=0)
        )
    return result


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

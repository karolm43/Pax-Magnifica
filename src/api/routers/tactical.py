"""Router akcji taktycznej (Etap E3): aktywacja systemu + maszyna kroków.

Cienka warstwa HTTP: woła czyste funkcje z ``core.tactical`` (przepływ kroków) oraz
``core.board_edit`` (God-Mode żetony dowodzenia), commituje i rozsyła stan + mapę.
Aplikacja PROWADZI kroki akcji taktycznej, ale NIE waliduje reguł TI4 — gracze grają
fizycznie i wprowadzają wynik (decyzja projektowa; patrz docs/RULES.md 19).
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request

from src.api.actor import ActorId, HostOnly, is_host_seat
from src.api.commits import commit_map, commit_state, commit_steps
from src.api.context import AppContext, get_ctx
from src.api.schemas import (
    ActivateSystemRequest,
    CapturePlanetRequest,
    CombatHelpResponse,
    CombatSideHelp,
    CombatUnitHelp,
    CommandTokenRequest,
    ComponentActionRequest,
    MapView,
    MoveBatchRequest,
    MoveRangeResponse,
    MoveRouteCargo,
    MoveRouteResponse,
    MoveRouteShip,
    MoveShipsRequest,
    ProduceRequest,
    ProducibleUnitHelp,
    ProductionHelpResponse,
    StateEnvelope,
    SystemOddsResponse,
    TacticalStepRequest,
    ZoneOddsView,
)
from src.api.web_data import entity_key_map
from src.core import actor as actor_rules
from src.core import (
    board_edit,
    combat,
    combat_odds,
    component_action,
    movement,
    movement_batch,
    movement_route,
    player_undo,
    production,
    reaction_prefs,
    spend_scope,
    tactical,
    unit_states,
)
from src.core.combat import PlayerCombat
from src.core.game_state import TacticalStep
from src.core.unit_catalog import ASYNC_ID_BY_BASE_TYPE

router = APIRouter()

# Etykieta migawki ruchu statków — po niej „Undo last move” rozpoznaje, co wolno cofnąć.
MOVE_LABEL_PREFIX = "tactical:move:"
# Etykieta migawki aktywacji systemu — bez żadnego ruchu „Undo last move” cofa samą aktywację.
ACTIVATE_LABEL_PREFIX = "tactical:activate:"
# Tag of the snapshots of one flight plan (``/tactical/move-batch``): one Undo reverts them all.
BATCH_TAG_PREFIX = "b"


def _leg_of(request: MoveShipsRequest) -> movement_batch.MoveLeg:
    """``MoveShipsRequest`` -> one leg of a flight plan (ships + cargo as core types).

    Ships come from the single stack ``base_type``/``count`` (backward compatibility) AND the
    ``ships`` list (full fleet from the UI); cargo keeps its source zone and position.
    """
    ships: dict[str, int] = {}
    galvanized: dict[str, int] = {}
    if request.base_type is not None and request.count > 0:
        ships[request.base_type] = request.count
    for item in request.ships:
        if item.count > 0:
            ships[item.base_type] = ships.get(item.base_type, 0) + item.count
            if item.galvanized is not None:
                galvanized[item.base_type] = galvanized.get(item.base_type, 0) + item.galvanized
    cargo = [
        movement.CargoPickup(
            base_type=item.base_type,
            count=item.count,
            from_zone=item.from_zone,
            from_position=item.from_position,
            galvanized=item.galvanized,
        )
        for item in request.cargo
        if item.count > 0
    ]
    return movement_batch.MoveLeg(
        from_pos=request.from_position,
        ships=ships,
        cargo=cargo,
        gravity_drive=request.gravity_drive,
        tempesta=request.tempesta,
        imperator=request.imperator,
        route=request.route,
        ion_storm_token=request.ion_storm_token,
        galvanized=galvanized,
    )


@router.post("/tactical/move", response_model=StateEnvelope)
async def post_tactical_move(
    actor: ActorId,
    request: MoveShipsRequest, ctx: AppContext = Depends(get_ctx)
) -> StateEnvelope:
    """Ruch statków do aktywnego systemu z WALIDACJĄ reguł (RULES.md 32).

    W odróżnieniu od God-Mode ``/units/move`` (bez reguł) — tu egzekwujemy R1–R6
    (zasięg z UnitDef, przejezdność anomalii, brak przejścia przez obce statki,
    start nie z własnym CC). Nielegalny ruch → 422.
    """
    actor_rules.check(
        ctx.service.current_state(), actor, request.faction, None, "Move ships"
    )
    player_id = board_edit.resolve_player_id(request.faction, ctx.service.current_state())
    leg = _leg_of(request)
    try:
        new_state = movement.move_fleet(
            ctx.service.current_state(),
            ctx.current_grid,
            ctx.registry,
            leg.from_pos,
            leg.ships,
            leg.cargo,
            player_id,
            gravity_drive=leg.gravity_drive,
            tempesta=leg.tempesta,
            imperator=leg.imperator,
            route=leg.route,
            ion_storm_token=leg.ion_storm_token,
            galvanized=leg.galvanized,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return await commit_state(
        ctx, new_state, f"{MOVE_LABEL_PREFIX}{request.from_position}"
    )


@router.post("/tactical/move-batch", response_model=StateEnvelope)
async def post_tactical_move_batch(
    actor: ActorId,
    request: MoveBatchRequest, ctx: AppContext = Depends(get_ctx)
) -> StateEnvelope:
    """Whole flight plan of the Move Ships step (RULES.md 32.4): all legs or nothing.

    Every leg is validated like ``/tactical/move``; one illegal leg -> 422 naming the leg and
    nothing moves. Each leg is committed as its own snapshot ``tactical:move:<from>:<tag>``
    (Activity feed + flight replay per leg), and ``/tactical/undo-move`` reverts all snapshots
    sharing the tag at once. Limits (fleet pool, capacity) are settled on the final state only:
    the ships arrive simultaneously. One broadcast after the last leg.
    """
    state = ctx.service.current_state()
    actor_rules.check(state, actor, request.faction, None, "Move ships")
    player_id = board_edit.resolve_player_id(request.faction, state)
    for leg_request in request.legs:
        if board_edit.resolve_player_id(leg_request.faction, state) != player_id:
            raise HTTPException(
                status_code=422, detail="Every leg of a flight plan must move the same player."
            )
    try:
        result = movement_batch.move_batch(
            state, ctx.current_grid, ctx.registry, player_id,
            [_leg_of(leg) for leg in request.legs],
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    tag = f"{BATCH_TAG_PREFIX}{ctx.service.current_seq() or 0}"
    last_index = len(result.legs) - 1
    # One transaction for the whole flight plan (commit_steps): every leg is its own snapshot
    # (Activity feed + flight replay per leg), but a failing settlement on the final leg leaves
    # history untouched. Limits are settled on the FINAL leg only (H10): intermediate legs raw.
    return await commit_steps(
        ctx,
        [
            (leg_state, f"{MOVE_LABEL_PREFIX}{leg.from_pos}:{tag}")
            for leg, leg_state in zip(result.legs, result.states, strict=True)
        ],
        settle=[index == last_index for index in range(last_index + 1)],
    )


@router.post("/tactical/undo-move", response_model=StateEnvelope)
async def post_tactical_undo_move(
    actor: ActorId, fastapi_request: Request, ctx: AppContext = Depends(get_ctx)
) -> StateEnvelope:
    """„Undo last move” w kroku ruchu — dla AKTYWNEGO gracza, nie tylko hosta.

    W odróżnieniu od ogólnego ``/undo`` (God-Mode, host) cofa WYŁĄCZNIE ostatnią migawkę,
    jeśli jest to ruch statków (``tactical:move:*``) albo — gdy jeszcze nic się nie ruszyło —
    sama aktywacja systemu (``tactical:activate:*``: żeton wraca do puli, gracz może wybrać inną
    akcję; decyzja użytkownika 2026-11-23). Gracz nie cofnie cudzej akcji ani innego kroku;
    aktywacji nie cofnie, gdy trwa otwarte okno (reakcje innych graczy). Inna zmiana → 422.
    """
    state = ctx.service.current_state()
    actor_rules.require(state, actor, [state.active_player_id], "Undo move")
    # Per-game undo policy (R44.7): "off" refuses everyone, "host" only the host's own seat.
    refusal = player_undo.undo_allowed(
        state,
        str(state.active_player_id),
        is_host_seat(
            fastapi_request,
            host_seat=ctx.seats.host_seat,
            player_id=str(state.active_player_id),
        ),
    )
    if refusal is not None:
        raise HTTPException(status_code=422, detail=f"You cannot undo: {refusal}.")
    # "I'm back" presence snapshots (any player's request) are not game steps: look past them.
    steps = ctx.service.recent_steps(player_undo.CHAIN_LIMIT)
    presence_on_top = 0
    while (
        presence_on_top < len(steps) - 1
        and steps[-1 - presence_on_top][1] == reaction_prefs.PRESENCE_LABEL
    ):
        presence_on_top += 1
    label = steps[-1 - presence_on_top][1] if steps else ""
    undo_activation = (
        label.startswith(ACTIVATE_LABEL_PREFIX)
        and state.pending_window is None
        and state.held_play is None
    )
    if not label.startswith(MOVE_LABEL_PREFIX) and not undo_activation:
        raise HTTPException(
            status_code=422,
            detail="Nothing to undo - the last change was not a ship move or a system activation.",
        )
    tag = player_undo.batch_tag(label)
    for _ in range(presence_on_top):
        ctx.service.undo()
    envelope = ctx.service.undo()
    # A flight plan is one declaration (RULES.md 32.4): its legs are undone together.
    while tag is not None and player_undo.batch_tag(ctx.service.current_label() or "") == tag:
        envelope = ctx.service.undo()
    # Presence is a real-time fact (like the clock): keep what was recorded after the move.
    restored = ctx.service.current_state().clone()
    if reaction_prefs.carry_presence(restored, state):
        envelope = ctx.service.replace_state(restored, label=reaction_prefs.PRESENCE_LABEL)
    await ctx.service.broadcast()
    await ctx.broadcast_map()
    return envelope


@router.post("/tactical/produce", response_model=StateEnvelope)
async def post_tactical_produce(
    actor: ActorId,
    request: ProduceRequest, ctx: AppContext = Depends(get_ctx)
) -> StateEnvelope:
    """Produkcja w aktywnym systemie (RULES.md 33.2-33.3): walidacja + płatność + postawienie.

    Limit PRODUCTION (wspólny dla całej akcji), blokada statków, strefy umieszczenia, rezerwa
    i koszt. Płatność: ``spend`` (planety do wyczerpania + TG) albo, gdy pominięte,
    automatyczna. W odróżnieniu od God-Mode edit-units egzekwuje reguły.
    """
    actor_rules.check(
        ctx.service.current_state(), actor, request.faction, None, "Produce"
    )
    state = ctx.service.current_state()
    player_id = board_edit.resolve_player_id(request.faction, state)
    orders = [
        production.ProductionOrder(
            base_type=o.base_type, count=o.count, zone=o.zone, sources=tuple(o.sources)
        )
        for o in request.orders
    ]
    spend = (
        production.Spend(
            planets=tuple(request.spend.planets),
            trade_goods=request.spend.trade_goods,
        )
        if request.spend is not None
        else None
    )
    try:
        with spend_scope.commodities_as_trade_goods(
            player_id,
            request.spend is not None and request.spend.commodities_as_trade_goods,
        ):
            new_state = production.produce(
                state, ctx.current_grid, ctx.registry, player_id, orders, spend,
                exhaust_aida=request.exhaust_aida, captured=request.captured,
                commander_trade_good=request.commander_trade_good,
                exhaust_sarween=request.exhaust_sarween,
                adjacent=[
                    production.AdjacentPlacement(
                        position=item.position, base_type=item.base_type,
                        count=item.count, zone=item.zone,
                    )
                    for item in request.adjacent
                ],
            )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return await commit_state(
        ctx, new_state, f"tactical:produce:{state.active_system}"
    )


@router.post("/tactical/activate", response_model=StateEnvelope)
async def post_activate_system(
    actor: ActorId,
    request: ActivateSystemRequest, ctx: AppContext = Depends(get_ctx)
) -> StateEnvelope:
    """Aktywuje system przez aktywnego gracza (kładzie CC, ustawia aktywny system)."""
    actor_rules.check(
        ctx.service.current_state(), actor, None, actor_rules.turn_player, "Activate system"
    )
    try:
        new_state = tactical.activate_system(
            ctx.service.current_state(), ctx.current_grid, request.position
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return await commit_state(ctx, new_state, f"tactical:activate:{request.position}")


@router.post("/tactical/component-action", response_model=StateEnvelope)
async def post_component_action(
    actor: ActorId,
    request: ComponentActionRequest, ctx: AppContext = Depends(get_ctx)
) -> StateEnvelope:
    """Akcja komponentu — trzeci typ akcji fazy akcji (RULES.md 31.8).

    Rejestruje, że aktywny gracz wykonał akcję komponentu w tej turze
    (``took_action_this_turn``), tak jak akcja strategiczna/taktyczna — dzięki temu
    ``End turn`` się odblokowuje. NIE wykonuje efektu konkretnego komponentu (szkielet);
    ``component_id`` jest tylko adnotacją „co zagrano". Walidacja (faza/tura/okno/jedna
    akcja) siedzi w ``core.component_action`` — ``ValueError`` → HTTP 422.
    """
    actor_rules.check(
        ctx.service.current_state(),
        actor,
        request.player_id,
        actor_rules.turn_player,
        "Component action",
    )
    try:
        new_state = component_action.play_component_action(
            ctx.service.current_state(), request.player_id, request.component_id,
            params=request.params,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    label = f"component-action:{request.component_id or 'other'}"
    return await commit_state(ctx, new_state, label)


@router.post("/tactical/step/next", response_model=StateEnvelope)
async def post_next_step(actor: ActorId, ctx: AppContext = Depends(get_ctx)) -> StateEnvelope:
    """Przechodzi do następnego kroku akcji taktycznej (po produkcji — kończy akcję).

    Wejście w krok SPACE_CANNON otwiera okno Space Cannon Offense (RULES.md 38) dla graczy
    mających strzelców i cel; opuszczenie kroku przy otwartym oknie → 422.
    """
    actor_rules.check(
        ctx.service.current_state(), actor, None, actor_rules.turn_player, "Next tactical step"
    )
    try:
        state = ctx.service.current_state()
        # registry → silnik sprawdza limit pojemności przed przejściem (RULES.md 39.6); gdy
        # jest nadwyżka, krok ZOSTAJE i otwiera się okno CAPACITY (wtedy bez Space Cannon).
        # Puste kroki (brak strzelców, walki, lądowania, producentów) są pomijane od razu.
        new_state, label = tactical.advance_guided(state, ctx.current_grid, ctx.registry)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    # RULES.md 19.1: the entered step's window (space combat / invasion) opens right away.
    return await commit_state(ctx, new_state, label)


@router.post("/tactical/step/set", dependencies=[HostOnly], response_model=StateEnvelope)
async def post_set_step(
    request: TacticalStepRequest, ctx: AppContext = Depends(get_ctx)
) -> StateEnvelope:
    """Skok do wskazanego kroku akcji taktycznej (np. pominięcie walki)."""
    try:
        step = TacticalStep(request.step)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail="That step is not known.") from exc
    return await commit_state(
        ctx, tactical.set_step(ctx.service.current_state(), step), "tactical:set-step"
    )


@router.post("/tactical/end", response_model=StateEnvelope)
async def post_end_tactical(actor: ActorId, ctx: AppContext = Depends(get_ctx)) -> StateEnvelope:
    """Kończy bieżącą akcję taktyczną (walidowane: nie podczas walki / okien / inwazji)."""
    actor_rules.check(
        ctx.service.current_state(), actor, None, actor_rules.turn_player, "End tactical action"
    )
    return await commit_state(
        ctx,
        tactical.end_action(ctx.service.current_state(), ctx.registry),
        "tactical:end",
    )


@router.post("/system/{position}/command-token", dependencies=[HostOnly], response_model=MapView)
async def post_place_command_token(
    position: str, request: CommandTokenRequest, ctx: AppContext = Depends(get_ctx)
) -> MapView:
    """God-Mode: kładzie żeton dowodzenia gracza w przestrzeni systemu."""
    new_state = board_edit.place_command_token(
        ctx.service.current_state(), ctx.current_grid, position, request.faction
    )
    return await commit_map(ctx, new_state, f"cc:add:{position}")


@router.delete("/system/{position}/command-token", dependencies=[HostOnly], response_model=MapView)
async def delete_command_token(
    position: str, request: CommandTokenRequest, ctx: AppContext = Depends(get_ctx)
) -> MapView:
    """God-Mode: zdejmuje żeton dowodzenia gracza z przestrzeni systemu."""
    new_state = board_edit.remove_command_token(
        ctx.service.current_state(), ctx.current_grid, position, request.faction
    )
    return await commit_map(ctx, new_state, f"cc:remove:{position}")


def _to_side(side: PlayerCombat, keys: dict[str, str]) -> CombatSideHelp:
    """Mapuje ``PlayerCombat`` z core na DTO strony walki (klucz tożsamości + asyncId)."""
    return CombatSideHelp(
        faction=keys.get(side.player_id, side.player_id),
        player_id=side.player_id,
        units=[
            CombatUnitHelp(
                base_type=u.base_type,
                async_id=ASYNC_ID_BY_BASE_TYPE.get(u.base_type, u.base_type),
                unit_id=u.unit_id,
                name=u.name,
                count=u.count,
                combat_hits_on=u.combat_hits_on,
                combat_die_count=u.combat_die_count,
                expected_hits=u.expected_hits,
            )
            for u in side.units
        ],
        total_dice=side.total_dice,
        expected_hits=side.expected_hits,
    )


@router.get(
    "/tactical/combat/{position}",
    response_model=CombatHelpResponse,
    response_model_by_alias=True,
)
async def get_combat_help(
    position: str,
    planet: str | None = None,
    ctx: AppContext = Depends(get_ctx),
) -> CombatHelpResponse:
    """Asystent walki: uczestnicy + pomoce liczbowe (ile kości, trafia na X+, expected).

    ``planet`` ustawione → walka NAZIEMNA na planecie; brak → walka KOSMICZNA w
    przestrzeni. Aplikacja NIE rozstrzyga walki (zero rzutów) — to tylko podpowiedź.
    Gdy walczących <2, ``sides`` jest puste (brak walki).
    """
    state = ctx.service.current_state()
    keys = entity_key_map(state)
    if planet is not None:
        sides = combat.ground_combat_participants(
            ctx.registry, state, position, planet, grid=ctx.current_grid
        )
        kind = "ground"
    else:
        sides = combat.space_combat_participants(
            ctx.registry, state, position, grid=ctx.current_grid
        )
        kind = "space"
    return CombatHelpResponse(
        position=position,
        planet=planet,
        kind=kind,
        sides=[_to_side(s, keys) for s in sides],
    )


@router.get(
    "/tactical/odds/{position}",
    response_model=SystemOddsResponse,
    response_model_by_alias=True,
)
async def get_system_odds(
    position: str, ctx: AppContext = Depends(get_ctx)
) -> SystemOddsResponse:
    """Win-probability estimate for each two-sided zone of the system (read-only, seeded)."""
    state = ctx.service.current_state()
    keys = entity_key_map(state)
    return SystemOddsResponse(
        position=position,
        zones=[
            ZoneOddsView(
                zone=z.zone, kind=z.kind,
                attacker=keys.get(z.attacker, z.attacker),
                defender=keys.get(z.defender, z.defender),
                attacker_win=z.attacker_win, defender_win=z.defender_win, draw=z.draw,
            )
            for z in combat_odds.system_odds(state, ctx.current_grid, ctx.registry, position)
        ],
    )


@router.post("/tactical/system/{position}/capture", response_model=MapView)
async def post_capture_planet(
    actor: ActorId,
    position: str, request: CapturePlanetRequest, ctx: AppContext = Depends(get_ctx)
) -> MapView:
    """Przejęcie kontroli planety po inwazji (nadpisuje poprzedniego właściciela)."""
    actor_rules.check(
        ctx.service.current_state(), actor, request.faction, None, "Capture planet"
    )
    new_state = tactical.capture_planet(
        ctx.service.current_state(),
        ctx.current_grid,
        position,
        request.planet,
        request.faction,
    )
    return await commit_map(ctx, new_state, f"capture:{position}:{request.planet}")


@router.get(
    "/tactical/move-range",
    response_model=MoveRangeResponse,
    response_model_by_alias=True,
)
async def get_move_range(
    faction: str,
    gravity_drive: bool = False,
    tempesta: bool = False,
    imperator: bool = False,
    ctx: AppContext = Depends(get_ctx),
) -> MoveRangeResponse:
    """Podgląd zasięgu ruchu: legalne systemy źródłowe do aktywnego (RULES.md 32).

    ``faction`` to klucz tożsamości gracza (jak w tileUnitData). Zwraca mapę
    {pozycja -> ruszalne base_type} przez ``movement.legal_move_sources`` (cienki
    wrapper, zero mutacji). Służy podświetleniu zasięgu/ścieżki na mapie.
    """
    state = ctx.service.current_state()
    player_id = board_edit.resolve_player_id(faction, state)
    sources = movement.legal_move_sources(
        state, ctx.current_grid, ctx.registry, player_id,
        gravity_drive=gravity_drive, tempesta=tempesta, imperator=imperator,
    )
    return MoveRangeResponse(active=state.active_system, sources=sources)


@router.get(
    "/tactical/move-route",
    response_model=MoveRouteResponse,
    response_model_by_alias=True,
)
async def get_move_route(
    faction: str,
    from_position: str,
    via: str = "",
    ctx: AppContext = Depends(get_ctx),
) -> MoveRouteResponse:
    """Podgląd trasy ruchu ze ``from_position`` do aktywnego systemu (RULES.md 32.1, 32.3).

    ``via`` = waypointy rozdzielone przecinkami (trasa przechodzi przez nie po kolei, jak w
    nawigacji). Zwraca trasę, alternatywy, możliwe waypointy, statki ze źródła (czy dolecą i
    ile uniosą) oraz ładunek leżący po drodze. Zero mutacji stanu.
    """
    state = ctx.service.current_state()
    player_id = board_edit.resolve_player_id(faction, state)
    waypoints = [v for v in via.split(",") if v]
    report = movement_route.route_report(
        state,
        ctx.current_grid,
        ctx.registry,
        from_position,
        waypoints,
        player_id,
    )
    return MoveRouteResponse(
        active=report.active,
        route=report.route,
        reason=report.reason,
        alternatives=report.alternatives,
        waypoints=report.waypoints,
        ships=[
            MoveRouteShip(
                baseType=s.base_type,
                count=s.count,
                galvanized=unit_states.read(
                    state.systems.get(from_position), "space", player_id, s.base_type
                ).all_galvanized,
                capacity=s.capacity,
                reachable=s.reachable,
                alone=s.alone,
                withShips=s.with_ships,
                bonusOptions=s.bonus_options,
                bonusMax=s.bonus_max,
                reason=s.reason,
                movesSeparately=s.moves_separately,
            )
            for s in report.ships
        ],
        riftNodes=report.rift_nodes,
        riftRolls=report.rift_rolls,
        bonuses=report.bonuses,
        ionStormChoice=report.ion_storm_choice,
        cargo=[
            MoveRouteCargo(
                position=c.position,
                zone=c.zone,
                baseType=c.base_type,
                count=c.count,
                galvanized=unit_states.read(
                    state.systems.get(c.position), c.zone, player_id, c.base_type
                ).all_galvanized,
                capacityUsed=c.capacity_used,
            )
            for c in report.cargo
        ],
    )


@router.get(
    "/tactical/production",
    response_model=ProductionHelpResponse,
    response_model_by_alias=True,
)
async def get_production_help(
    faction: str, ctx: AppContext = Depends(get_ctx)
) -> ProductionHelpResponse:
    """Pomoc liczbowa produkcji: dostępne zasoby gracza + koszt jego jednostek.

    ``faction`` to klucz z tileUnitData (frakcja lub player_id). Zero walidacji limitów —
    tylko podpowiedź (gracz stawia jednostki God-Mode).
    """
    state = ctx.service.current_state()
    player_id = board_edit.resolve_player_id(faction, state)
    help_ = tactical.production_help(state, ctx.registry, player_id)
    limit = production.production_limit(
        state, ctx.current_grid, ctx.registry, player_id
    )
    return ProductionHelpResponse(
        player_id=help_.player_id,
        available_resources=help_.available_resources,
        production_limit=limit,
        units=[
            ProducibleUnitHelp(
                base_type=u.base_type,
                async_id=u.async_id,
                unit_id=u.unit_id,
                name=u.name,
                cost=u.cost,
                units_per_cost=u.units_per_cost,
                placement=u.placement,
            )
            for u in help_.units
        ],
    )

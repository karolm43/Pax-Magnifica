"""Router Space Cannon Offense (RULES.md 38): panel, strzał, pas, przypisanie strat.

Cienka warstwa nad ``core.space_cannon``: odczyt stanu → core → commit → broadcast →
mapowanie błędów domenowych (``ValueError``) na HTTP 422. Okno otwiera wejście w krok
SPACE_CANNON (``POST /tactical/step/next``) — tu tylko obsługa samego okna.
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException

from src.api.actor import ActorId
from src.api.commits import commit_state
from src.api.context import AppContext, get_ctx
from src.api.schemas import (
    ExtraDieView,
    SpaceCannonAssignRequest,
    SpaceCannonFireRequest,
    SpaceCannonLogEntry,
    SpaceCannonLossItem,
    SpaceCannonPanelResponse,
    SpaceCannonPassRequest,
    SpaceCannonPendingHelp,
    SpaceCannonRollHelp,
    SpaceCannonShipHelp,
    SpaceCannonShooterHelp,
    SpaceCannonSideHelp,
    StateEnvelope,
    galvanized_of,
)
from src.api.web_data import entity_key_map
from src.core import actor as actor_rules
from src.core import battle, board_edit, extra_dice, neutral, rules_hooks, space_cannon
from src.core.combat import resolve_unit_variant
from src.core.game_state import GameState
from src.core.neutral import NEUTRAL_PLAYER_ID
from src.core.unit_catalog import ASYNC_ID_BY_BASE_TYPE

router = APIRouter()


def _roll_help(raw: dict[str, Any]) -> SpaceCannonRollHelp:
    base_type = str(raw.get("baseType", ""))
    return SpaceCannonRollHelp(
        base_type=base_type,
        async_id=ASYNC_ID_BY_BASE_TYPE.get(base_type, base_type),
        name=str(raw.get("name", base_type)),
        hits_on=int(raw.get("hitsOn", 0)),
        position=str(raw.get("position", "")),
        zone=str(raw.get("zone", "space")),
        dice=[int(d) for d in raw.get("dice", [])],
        hits=int(raw.get("hits", 0)),
        modifier=int(raw.get("modifier", 0)),
        extra_dice=int(raw.get("extraDice", 0)),
    )


def _ship_names(
    ctx: AppContext, state: GameState, player_id: str, ships: dict[str, int]
) -> list[SpaceCannonShipHelp]:
    """``player_id``'s ships with their VARIANT name (e.g. "Carrier II") - the loss list."""
    combat = space_cannon.combat_view(state, player_id, ctx.registry)
    faction, techs, breakthrough, flipped = neutral.variant_key(state, ctx.registry, player_id)
    result: list[SpaceCannonShipHelp] = []
    for base_type, count in ships.items():
        unit_view = combat.get(base_type)
        unit = resolve_unit_variant(
            ctx.registry, faction, techs, base_type, breakthrough, flipped
        )
        result.append(
            SpaceCannonShipHelp(
                base_type=base_type,
                async_id=ASYNC_ID_BY_BASE_TYPE.get(base_type, base_type),
                name=unit.name if unit is not None else base_type,
                count=count,
                damaged=unit_view.damaged if unit_view is not None else 0,
                galvanized=unit_view.galvanized if unit_view is not None else 0,
                galvanized_damaged=(
                    unit_view.galvanized_damaged if unit_view is not None else 0
                ),
                sustain=unit_view is not None and unit_view.sustainable > 0,
            )
        )
    return result


def _build_panel(ctx: AppContext, state: GameState) -> SpaceCannonPanelResponse:
    keys = entity_key_map(state)

    def key(player_id: str) -> str:
        return keys.get(player_id, player_id)

    is_open = space_cannon.is_open(state)
    window = state.pending_window if is_open else None
    # Kolejka tylko z TRWAJĄCEGO okna — po zamknięciu panel pokazuje wynik z dziennika.
    queue = list(window.queue) if window is not None else []

    sides: list[SpaceCannonSideHelp] = []
    for player_id in queue:
        shooters = space_cannon.offense_shooters(
            state, ctx.current_grid, ctx.registry, player_id
        )
        sides.append(
            SpaceCannonSideHelp(
                faction=key(player_id),
                player_id=player_id,
                shooters=[
                    SpaceCannonShooterHelp(
                        base_type=s.base_type,
                        async_id=ASYNC_ID_BY_BASE_TYPE.get(s.base_type, s.base_type),
                        name=s.name,
                        count=s.count,
                        hits_on=s.hits_on,
                        dice_per_unit=s.dice_per_unit,
                        total_dice=s.total_dice,
                        expected_hits=s.expected_hits,
                        position=s.position,
                        zone=s.zone,
                        deep=s.deep,
                        remote=s.remote,
                        key=s.key,
                        plasma_dice=space_cannon.plasma_extra_dice(state, s),
                    )
                    for s in shooters
                ],
                extra_dice=[
                    ExtraDieView(key=e.key, name=e.name, dice=e.dice)
                    for e in extra_dice.sources(
                        state, player_id, rules_hooks.POINT_SPACE_CANNON_EXTRA_DICE
                    )
                ],
                total_dice=sum(s.total_dice for s in shooters),
                expected_hits=round(sum(s.expected_hits for s in shooters), 2),
                targets=[
                    key(t) for t in space_cannon.offense_targets(state, player_id)
                ],
                gls_exhaust_available=space_cannon.gls_exhaust_available(
                    state, ctx.registry, player_id
                ),
            )
        )

    pending_core = space_cannon.pending_hits(state)
    pending: SpaceCannonPendingHelp | None = None
    ships: list[SpaceCannonShipHelp] = []
    if pending_core is not None:
        target_ships = space_cannon.offense_ships(state, pending_core.target)
        pending = SpaceCannonPendingHelp(
            roller=key(pending_core.roller),
            target=key(pending_core.target),
            hits=pending_core.hits,
            required=space_cannon.required_hits(state, pending_core.target, ctx.registry),
            rolls=[_roll_help(r) for r in pending_core.rolls],
            cancels=battle.sustain_cancels(state, pending_core.target),
        )
        ships = _ship_names(ctx, state, pending_core.target, target_ships)

    log = [
        SpaceCannonLogEntry(
            roller=key(str(e["roller"])),
            target=key(str(e["target"])) if e.get("target") else "",
            hits=int(e.get("hits", 0)),
            passed=bool(e.get("passed", False)),
            rolls=[_roll_help(r) for r in e.get("rolls", [])],
            destroyed={str(k): int(v) for k, v in dict(e.get("destroyed", {})).items()},
        )
        for e in space_cannon.read_log(state)
    ]

    return SpaceCannonPanelResponse(
        position=state.active_system,
        is_open=is_open,
        resolved=(not is_open and len(log) > 0),
        paused=space_cannon.assignment_paused(state),
        queue=[key(p) for p in queue],
        responded=[key(p) for p in window.responded] if window is not None else [],
        current=(
            key(window.current_responder)
            if window is not None and window.current_responder is not None
            else None
        ),
        sides=sides,
        pending=pending,
        target_ships=ships,
        log=log,
    )


@router.get(
    "/tactical/space-cannon",
    response_model=SpaceCannonPanelResponse,
    response_model_by_alias=True,
)
async def get_space_cannon(ctx: AppContext = Depends(get_ctx)) -> SpaceCannonPanelResponse:
    """Stan panelu Space Cannon Offense: kolejka, strzelcy, trafienia do przypisania, dziennik."""
    return _build_panel(ctx, ctx.service.current_state())


@router.post("/tactical/space-cannon/fire", response_model=StateEnvelope)
async def post_space_cannon_fire(
    actor: ActorId,
    request: SpaceCannonFireRequest, ctx: AppContext = Depends(get_ctx)
) -> StateEnvelope:
    """Bieżący gracz strzela Space Cannon (rzut kośćmi po stronie silnika)."""
    actor_rules.check(
        ctx.service.current_state(), actor, request.faction, None, "Space Cannon fire"
    )
    state = ctx.service.current_state()
    try:
        player_id = board_edit.resolve_player_id(request.faction, state)
        target_id = (
            board_edit.resolve_player_id(request.target, state)
            if request.target is not None
            else None
        )
        new_state = space_cannon.fire_offense(
            state, ctx.current_grid, ctx.registry, player_id, target_id,
            exhaust_gls=request.exhaust_gls,
            plasma_unit=request.plasma_unit,
            extra_picks=request.extra_dice,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return await commit_state(ctx, new_state, f"space-cannon:fire:{player_id}")


@router.post("/tactical/space-cannon/pass", response_model=StateEnvelope)
async def post_space_cannon_pass(
    actor: ActorId,
    request: SpaceCannonPassRequest, ctx: AppContext = Depends(get_ctx)
) -> StateEnvelope:
    """Bieżący gracz rezygnuje ze strzału."""
    actor_rules.check(
        ctx.service.current_state(), actor, request.faction, None, "Space Cannon pass"
    )
    state = ctx.service.current_state()
    try:
        player_id = board_edit.resolve_player_id(request.faction, state)
        new_state = space_cannon.pass_offense(state, player_id)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return await commit_state(ctx, new_state, f"space-cannon:pass:{player_id}")


@router.post("/tactical/space-cannon/assign", response_model=StateEnvelope)
async def post_space_cannon_assign(
    actor: ActorId,
    request: SpaceCannonAssignRequest, ctx: AppContext = Depends(get_ctx)
) -> StateEnvelope:
    """The targeted player destroys their own ships for the Space Cannon hits.

    Neutral ships have no owner: the SPEAKER sends this request (``faction`` = ``neutral`` or
    their own faction) and decides which neutral ships are hit (R_neutral_units notes/10.1).
    """
    state = ctx.service.current_state()
    pending = space_cannon.pending_hits(state)
    claimed = board_edit.resolve_player_id(request.faction, state)
    # Neutral ships have no owner: the SPEAKER decides which of them are hit outside combat
    # (R_neutral_units notes/10.1). The client names the hit group ("neutral") or its own faction.
    speaker_decides = pending is not None and pending.target == NEUTRAL_PLAYER_ID
    if speaker_decides:
        owner, decider = NEUTRAL_PLAYER_ID, actor
        actor_rules.require(
            state, actor, [neutral.decision_maker(state, NEUTRAL_PLAYER_ID)],
            "Assign neutral Space Cannon hits",
        )
        # Trusted mode (no actor): any real player group is accepted (the speaker's own
        # faction is the documented form), but a string resolving to no player is still bogus.
        allowed_groups = (
            {NEUTRAL_PLAYER_ID, *state.players} if actor is None
            else {NEUTRAL_PLAYER_ID, actor}
        )
        if claimed not in allowed_groups:
            raise HTTPException(
                status_code=422,
                detail=(
                    f"Unknown Space Cannon hit group {request.faction!r}: "
                    f"the speaker answers for {NEUTRAL_PLAYER_ID!r}"
                ),
            )
    else:
        owner, decider = claimed, claimed
        actor_rules.check(state, actor, request.faction, None, "Assign Space Cannon hits")

    def items(raw: list[SpaceCannonLossItem]) -> dict[str, int]:
        result: dict[str, int] = {}
        for item in raw:
            result[item.base_type] = result.get(item.base_type, 0) + item.count
        return result

    try:
        new_state = space_cannon.assign_hits(
            state,
            owner,
            items(request.losses),
            sustain=items(request.sustain),
            destroy_damaged=items(request.destroy_damaged),
            galvanized=battle.GalvanizedLosses(
                galvanized_of(request.sustain), galvanized_of(request.losses),
                galvanized_of(request.destroy_damaged),
            ),
            registry=ctx.registry,
            decider=decider,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return await commit_state(ctx, new_state, f"space-cannon:assign:{owner}")

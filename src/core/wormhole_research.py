"""Wormhole Research (agenda, "For") - deferred destruction of ships in alpha/beta systems.

C_agendas (Wormhole Research): the research offers and the Anti-Intellectual Revolution destruction
come FIRST; the doomed ships may be picked for Anti-Intellectual Revolution, and capacity is
resolved before Wormhole Research destroys ships (so e.g. fighters removed for lack of capacity are
not captured by The Terror Between). The destruction therefore waits as an active effect until the
speaker continues past the agenda (``agenda_phase.continue_agenda`` -> ``settle``), which is only
possible once every player decision is resolved.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from src.core import active_effects, board_graph, capacity, destruction, unit_ops
from src.core.game_events import Duration
from src.core.game_state import GameState
from src.core.registry import StaticDataRegistry
from src.core.unit_catalog import is_space_unit
from src.core.unit_ops import UnitCause

EFFECT_KEY = "agendas:wormhole_research:destroy"
_ALPHA_BETA = {"ALPHA", "BETA"}
_GROUND_FORCES = ("infantry", "mech")


def doomed_positions(state: GameState, registry: StaticDataRegistry) -> list[str]:
    """Systems containing an alpha or beta wormhole (a delta+alpha nexus counts - C_agendas)."""
    return [
        pos for pos in state.systems
        if board_graph.wormholes_at(state, registry, pos) & _ALPHA_BETA
    ]


def schedule(state: GameState) -> None:
    """Marks the destruction as owed (idempotent)."""
    if not any(e.key == EFFECT_KEY for e in state.active_effects):
        active_effects.add_effect(state, EFFECT_KEY, Duration.PHASE)


def is_scheduled(state: GameState) -> bool:
    return any(e.key == EFFECT_KEY for e in state.active_effects)


_DESTRUCTION_TAG = "agenda:wormhole_research:destroy"


def settle(
    state: GameState, registry: StaticDataRegistry, *, player_id: str = ""
) -> GameState:
    """Resolves capacity, then destroys the ships (MUTATES a clone; returns the new state).

    A capacity excess with a real choice opens the CAPACITY window and the destruction waits for
    the next call (the speaker continues again once the window is closed). A ship whose owner may
    purge Metali Void Shielding pauses; the continuation finishes the remaining ships and then the
    agenda (``agenda_phase.continue_after_wormhole``, T-0242).
    """
    if not is_scheduled(state):
        return state
    work = state
    positions = doomed_positions(work, registry)
    for position in positions:
        work = capacity.open_capacity_check(work, registry, position)
        if work.pending_window is not None:
            return work
    if work is state:
        work = state.clone()
    active_effects.remove_by_key(work, EFFECT_KEY)
    plan: list[dict[str, Any]] = []
    for position in positions:
        system = work.systems[position]
        doomed: list[tuple[str, str, int, UnitCause]] = []
        for player, units in system.space_units.items():
            for base_type, count in units.items():
                if count <= 0:
                    continue
                # Ships are destroyed; ground forces in space are removed without "destroyed"
                # (lack of capacity). Structures (Saar Floating Factory) are not ships and stay.
                if is_space_unit(base_type):
                    doomed.append((player, base_type, count, UnitCause.DESTROYED))
                elif base_type in _GROUND_FORCES:
                    doomed.append((player, base_type, count, UnitCause.REMOVED))
        # Flagships last: the ships are destroyed together, so a flagship that captures
        # destroyed units (The Terror Between) is still there when the others go.
        doomed.sort(key=lambda d: d[1] == "flagship")
        plan += [
            {"position": position, "player": player, "base_type": base_type, "count": count,
             "cause": str(cause)}
            for player, base_type, count, cause in doomed
        ]
    _destroy_plan(work, registry, plan, 0, player_id, finish=False)
    return work


def _destroy_plan(
    state: GameState,
    registry: StaticDataRegistry,
    plan: list[dict[str, Any]],
    index: int,
    player_id: str,
    *,
    finish: bool,
) -> bool:
    """Destroys the planned table entries; ships go through the point (T-0242).

    Returns ``True`` when a ship's destruction is deferred; the continuation re-enters after it.
    """
    for spot in range(index, len(plan)):
        entry = plan[spot]
        count = int(entry.get("count") or 0)
        if count <= 0:
            continue
        position = str(entry.get("position") or "")
        player = str(entry.get("player") or "")
        base_type = str(entry.get("base_type") or "")
        system = state.systems.get(position)
        if system is None:
            continue
        if entry.get("cause") == str(UnitCause.DESTROYED) and is_space_unit(base_type):
            if destruction.destroy(
                state, position, "space", player, {base_type: count}, ships=True,
                resume={
                    "tag": _DESTRUCTION_TAG, "player": player_id,
                    "plan": [dict(item) for item in plan], "index": spot,
                },
            ):
                return True
        else:
            unit_ops.remove_units(
                state, system, "space", player, base_type, count, UnitCause(entry["cause"])
            )
    if finish and player_id:
        from src.core import agenda_phase  # local: agenda_phase imports this module

        finished = agenda_phase.continue_after_wormhole(state, registry, player_id)
        if finished is not state:
            state.adopt(finished)
    return False


@destruction.register_continuation(_DESTRUCTION_TAG)
def _continuation(
    state: GameState, _grid: Any, registry: StaticDataRegistry, resume: Mapping[str, Any]
) -> GameState:
    plan = [dict(item) for item in resume.get("plan") or ()]
    _destroy_plan(
        state, registry, plan, int(resume.get("index") or 0) + 1,
        str(resume.get("player") or ""), finish=True,
    )
    return state

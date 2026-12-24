"""Prescore (R65 65.11): a cheap simulation-free order of the candidates for ``planner``.
Details: R65 65.11."""

from __future__ import annotations

from typing import Any

from src.core import agenda_phase, custodians, objectives, planet_stats, system_planets
from src.core.combat import resolve_unit_variant
from src.engine.action_base import EngineContext
from src.engine.actions import Action
from src.engine.observation import Observation


def order(
    legal: tuple[Action, ...] | list[Action], observation: Observation, ctx: EngineContext
) -> list[int]:
    """Candidate indices, best first: index 0, then kinds interleaved (module docstring)."""
    if not legal:
        return []
    view = observation.view
    player_id = observation.player_id
    sensory = _Scorer(view, ctx, player_id)
    by_kind: dict[str, list[int]] = {}
    for index, action in enumerate(legal):
        by_kind.setdefault(action.kind, []).append(index)
    for indices in by_kind.values():
        indices.sort(key=lambda index: (-sensory.score(legal[index]), index))
    result = [0]
    placed = {0}
    kind_order = list(by_kind)
    progress = {kind: 0 for kind in kind_order}
    while len(result) < len(legal):
        advanced = False
        for kind in kind_order:
            indices = by_kind[kind]
            while progress[kind] < len(indices) and indices[progress[kind]] in placed:
                progress[kind] += 1
            if progress[kind] < len(indices):
                index = indices[progress[kind]]
                progress[kind] += 1
                placed.add(index)
                result.append(index)
                advanced = True
        if not advanced:  # pragma: no cover - every index sits in exactly one kind list
            break
    return result


class _Scorer:
    """Per-decision intra-kind scores (cached board facts; never raises)."""

    def __init__(self, view: Any, ctx: EngineContext, player_id: str) -> None:
        self.view = view
        self.ctx = ctx
        self.player_id = player_id
        self._system_values: dict[str, float] = {}
        self._scoreable: frozenset[str] | None = None
        self._agenda_totals: dict[str, float] | None = None
        self._required: frozenset[str] | None = None

    def score(self, action: Action) -> float:
        try:
            return self._score(action)
        except Exception:  # noqa: BLE001 - a prescore miss only reorders tries, never fails
            return 0.0

    def _score(self, action: Action) -> float:
        kind = action.kind
        score = 0.0
        objective_id = getattr(action, "objective_id", None)
        if isinstance(objective_id, str) and objective_id:
            if objective_id in self.scoreable():
                score += 100.0
                player = self.view.players.get(self.player_id)
                if player is not None and player.victory_points + 1 >= self.view.vps_to_win:
                    score += 1000.0
            elif kind in ("status_score", "objective_claim"):
                score += 10.0
        if kind == "agenda_vote":
            score += self._vote_score(action)
        payload = getattr(action, "payload", None)
        if isinstance(payload, dict) and payload:
            score += self._payload_score(action, payload)
        score += self._position_score(action)
        planet = getattr(action, "planet", None)
        if isinstance(planet, str) and planet:
            score += self._planet_value(planet)
        commits = getattr(action, "commits", None)
        if isinstance(commits, dict) and commits:
            landed = sum(sum(units.values()) for units in commits.values())
            score += landed * 5.0 + sum(self._planet_value(p) for p in commits) * 0.5
        orders = getattr(action, "orders", None)
        if orders:
            score += self._production_score(action, orders)
        if kind == "battle_announce_retreat" and getattr(action, "announce", False):
            score += 5.0
        if kind == "tactical_move":
            cargo = getattr(action, "cargo", ()) or ()
            score += sum(item.count for item in cargo) * 2.0
            score += sum((getattr(action, "ships", None) or {}).values()) * 0.5
        initiative = getattr(action, "initiative", None)
        if isinstance(initiative, int):
            score -= initiative * 0.1
        return score

    def _payload_score(self, action: Action, payload: dict[str, Any]) -> float:
        score = 0.0
        if payload.get("tech"):
            score += 25.0  # a research step that takes a technology
        planets = payload.get("planets") or []
        if isinstance(planets, (list, tuple)):
            # Spending/readying planets: more value moved ranks first inside the kind. The
            # simulation still prices the spend, so ranking a spend first only gets it tried.
            score += sum(self._planet_value(str(p)) for p in planets) * 0.2
        trade_goods = payload.get("trade_goods")
        if isinstance(trade_goods, (int, float)):
            score += float(trade_goods) * 0.2
        if action.kind == "strategy_secondary" and getattr(action, "execute", False):
            score += 10.0
        return score

    def _vote_score(self, action: Action) -> float:
        outcome = str(getattr(action, "outcome", ""))
        planets = getattr(action, "planets", None) or []
        my_total = sum(self._influence(str(p)) for p in planets) + float(
            getattr(action, "trade_goods", 0) or 0
        )
        totals = self.agenda_totals()
        best_other = max((total for name, total in totals.items() if name != outcome), default=0.0)
        score = 0.0
        if outcome == self.player_id:
            score += 20.0
        if outcome in self.required():
            score += 40.0
        if my_total > best_other:
            # A vote that wins: the smaller the winning spend, the better the try.
            score += 15.0 - min(my_total - best_other - 1.0, 10.0) * 0.5
        else:
            score += my_total * 0.1
        return score

    def _production_score(self, action: Action, orders: Any) -> float:
        player = self.view.players.get(self.player_id)
        if player is None:
            return 0.0
        total = 0.0
        for item in orders:
            unit = resolve_unit_variant(
                self.ctx.registry,
                player.faction,
                list(player.technologies),
                str(getattr(item, "base_type", "")),
            )
            cost = float(unit.cost) if unit is not None and unit.cost is not None else 0.0
            total += float(getattr(item, "count", 0) or 0) * cost
        return total

    def _position_score(self, action: Action) -> float:
        positions: list[str] = []
        for field in ("position", "destination"):
            value = getattr(action, field, None)
            if isinstance(value, str) and value:
                positions.append(value)
        route = getattr(action, "route", None)
        if route:
            positions.append(str(route[-1]))
        if action.kind == "tactical_move":
            # A move always lands in the activated system (the generator's route is implicit).
            if isinstance(self.view.active_system, str) and self.view.active_system:
                positions.append(self.view.active_system)
            elif isinstance(getattr(action, "from_position", None), str):
                positions.append(str(action.from_position))
        return sum(self.system_value(position) for position in dict.fromkeys(positions))

    def system_value(self, position: str) -> float:
        """What taking this system is worth cheaply: planet value not yet ours, minus defence."""
        if position in self._system_values:
            return self._system_values[position]
        value = 0.0
        system = self.view.systems.get(position)
        owners = system.planet_owners if system is not None else {}
        for planet in system_planets.planets_of_system(
            self.view, self.ctx.registry, position, self.ctx.grid
        ):
            owner = owners.get(planet)
            if owner == self.player_id:
                continue
            worth = self._planet_value(planet) + 1.0
            if owner is None:
                value += worth
            else:
                defenders = 0
                if system is not None:
                    defenders = sum(system.planet_units.get(planet, {}).get(owner, {}).values())
                value += worth - defenders * 2.0
        if system is not None:
            enemy_ships = sum(
                count
                for owner, units in system.space_units.items()
                if owner != self.player_id
                for count in units.values()
            )
            value -= enemy_ships * 3.0
        if value > 0.0 and custodians.is_mecatol_position(self.view, position):
            value += 20.0  # Mecatol Rex: the planet (and its point) every seat wants
        if value > 0.0 and self._ground_in_reach(position):
            value += 4.0  # a planet our ground forces can actually reach and land on
        self._system_values[position] = value
        return value

    def _ground_in_reach(self, position: str) -> bool:
        """Own ground forces (in space as cargo or on planets) in this or a neighbouring system."""
        try:
            positions = [position, *self.ctx.grid.neighbors(position)]
        except Exception:  # noqa: BLE001 - a prescore miss only reorders tries
            positions = [position]
        for near in positions:
            system = self.view.systems.get(near)
            if system is None:
                continue
            for base_type, count in system.space_units.get(self.player_id, {}).items():
                if count > 0 and base_type in ("infantry", "mech"):
                    return True
            for units in system.planet_units.values():
                for base_type, count in units.get(self.player_id, {}).items():
                    if count > 0 and base_type in ("infantry", "mech"):
                        return True
        return False

    def _planet_value(self, planet_id: str) -> float:
        stats = planet_stats.planet_stats(self.view, self.ctx.registry, planet_id)
        return float(stats.resources + stats.influence) if stats is not None else 0.0

    def _influence(self, planet_id: str) -> float:
        return float(planet_stats.influence_of(self.view, self.ctx.registry, planet_id))

    def scoreable(self) -> frozenset[str]:
        if self._scoreable is None:
            try:
                self._scoreable = frozenset(
                    objectives.scoreable_public_objectives(
                        self.view, self.ctx.registry, self.ctx.grid, self.player_id
                    )
                )
            except Exception:  # noqa: BLE001 - prescore scores 0 without the fact
                self._scoreable = frozenset()
        return self._scoreable

    def required(self) -> frozenset[str]:
        if self._required is None:
            try:
                self._required = frozenset(
                    agenda_phase.required_outcomes(self.view, self.player_id)
                )
            except Exception:  # noqa: BLE001
                self._required = frozenset()
        return self._required

    def agenda_totals(self) -> dict[str, float]:
        if self._agenda_totals is None:
            totals: dict[str, float] = {}
            agenda = getattr(self.view, "agenda", None)
            if agenda is not None:
                for outcome, vote in (getattr(agenda, "votes", None) or {}).items():
                    totals[str(outcome)] = sum(
                        self._influence(str(p)) for p in (getattr(vote, "planets", None) or [])
                    ) + float(getattr(vote, "trade_goods", 0) or 0)
            self._agenda_totals = totals
        return self._agenda_totals

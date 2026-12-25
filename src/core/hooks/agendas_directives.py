"""Efekty WYNIKU agend (RULES.md 51.6): dyrektywy oraz jednorazowe skutki praw („Against", „gains").

Teksty kart: ``assets/data/agendas/{base,pok}.json`` (talia ``agendas_pok``), rulingi:
``docs/rules_tirules/C_agendas.md``. Hooki biegną w ``AGENDA_OUTCOME_RESOLVED``/DURING (po zapisie
prawa / odrzuceniu karty, PRZED riderami). Trwałe skutki praw - ``agendas_laws.py``.
"""

from __future__ import annotations

import math
import re
from collections.abc import Mapping
from typing import Any

from src.core import (
    agenda_phase,
    board_graph,
    board_reinforcements,
    card_draw,
    command_tokens,
    control,
    custodians,
    destruction,
    economy,
    entropic_scar,
    exhaust,
    objectives,
    planet_stats,
    relics,
    research_offer,
    rules_hooks,
    secret_objectives,
    strategic_action,
    strategy_phase,
    technology,
    timing,
    unit_ops,
    wormhole_research,
)
from src.core import offer_inputs as oi
from src.core.dice import DIE_SIDES, next_rng, record_table_roll
from src.core.game_events import Duration, GameEvent, Moment
from src.core.game_state import GameState, TimingWindow, WindowType
from src.core.hex_grid import HexGrid
from src.core.hooks.action_card_inputs import Input, _choice, _number, _option, _planet_label
from src.core.hooks.agendas_common import (
    add_counts,
    bound_registry,
    chosen_units,
    controller_last,
    covers,
    destroy_choice_input,
    destroy_ground,
    destroy_units,
    effect_source,
    elected,
    finish,
    ground_counts,
    int_map,
    is_elected,
    lose_points,
    most_and_fewest,
    on_outcome,
    paused_group,
    schedule,
    ships_of,
    unit_instances,
)
from src.core.hooks.card_helpers import (
    controlled,
    place_from_reinforcements,
    system_of_planet,
    system_of_planet_or_none,
)
from src.core.offer_inputs import multi
from src.core.registry import StaticDataRegistry
from src.core.rules_hooks import on_event
from src.core.ship_roles import ground_types
from src.core.unit_catalog import is_space_unit
from src.core.unit_ops import UnitCause

# --- Stałe z tekstów kart ------------------------------------------------------------------
_ARMS_KEEP = {"dreadnought": 2, "cruiser": 4}  # Arms Reduction: „all but 2 … all but 4"
_ARTICLES_TG = 3  # Articles of War „Against": 3 trade goods
_CLANDESTINE_FOR = 2  # Clandestine Operations „For": 2 żetony z arkusza
_EQUALITY_TG = 5  # Economic Equality „For": 5 trade goods
_ARTIFACT_HIT = 6  # Ixthian Artifact: 6-10 = technologie, 1-5 = katastrofa
_ARTIFACT_TECHS = 2  # „may research 2 technologies"
_ARTIFACT_LOSSES = 3  # „destroys 3 of their own units in each of those systems"
_STANDARD_POOLS = {"tactical": 3, "fleet": 3, "strategic": 2}  # Armed Forces Standardization
_UNCONVENTIONAL_DRAW = 2  # Unconventional Measures „For": 2 action cards
_WARRANT_SECRETS = 2  # Search Warrant: „draws 2 secret objectives"
_ALPHA_BETA = {"ALPHA", "BETA"}


def _registry() -> StaticDataRegistry:
    return bound_registry()


def _params(ctx: Mapping[str, Any]) -> Mapping[str, Any]:
    params = ctx.get("params")
    return params if isinstance(params, Mapping) else {}


def _voted(state: GameState, outcome: str) -> list[str]:
    return agenda_phase.voters_for(state, outcome)


def _home_planets(state: GameState, registry: StaticDataRegistry, player_id: str) -> list[str]:
    """Planety systemu domowego gracza, które gracz kontroluje (C_agendas: nie cudzych domów)."""
    positions = board_graph.home_positions_by_player(state, registry).get(player_id, [])
    owned = set(controlled(state, player_id))
    found: list[str] = []
    for position in positions:
        system = state.systems.get(position)
        if system is not None:
            found += [p for p in system.planet_owners if p in owned]
    return found


def _discard_hand(state: GameState, player_id: str) -> None:
    hand = state.players[player_id].private.action_cards
    if hand:
        card_draw.discard_action_cards(state, player_id, len(hand))


def _draw_revealed(state: GameState, card: str, player_id: str, count: int) -> None:
    """Dobiera ``count`` tajnych celów do ręki; nadmiar gracz oddaje PO obejrzeniu (C_agendas)."""
    for _ in range(count):
        secret_objectives.draw_to_hand(state, player_id)
    if secret_objectives.excess(state, player_id) > 0:
        schedule(state, card, "return", player_id, scope=Duration.PHASE)


def _return_inputs(
    state: GameState, registry: StaticDataRegistry, player_id: str, _ctx: Mapping[str, Any]
) -> list[Input]:
    count = secret_objectives.excess(state, player_id)
    hand = state.players[player_id].private.secret_objectives
    options = [
        _option(o, getattr(objectives.objective_def(registry, o), "name", o)) for o in hand
    ]
    return [multi("objectives", f"Over the secret objective limit - return {count} to the deck",
                  options, count, count)]


def _return_excess(card: str) -> Any:
    def apply(state: GameState, pid: str, ctx: Mapping[str, Any]) -> None:
        finish(state, card, "return", pid)
        count = secret_objectives.excess(state, pid)
        picks = [str(o) for o in _params(ctx).get("objectives", [])][:count]
        hand = state.players[pid].private.secret_objectives
        if len(picks) < count:
            picks += [o for o in reversed(hand) if o not in picks][: count - len(picks)]
        for objective in picks:
            secret_objectives.discard_unscored(state, pid, objective)

    return apply


for _card, _name in (("secret", "Archived Secret"), ("warrant", "Search Warrant")):
    on_event(GameEvent.AGENDA_OUTCOME_RESOLVED, Moment.AFTER, effect_source(_card, "return"),
             where={"agenda": _card}, covers=covers(_card), decide=True, inputs=_return_inputs,
             label=f"{_name}: return secret objectives over the limit")(_return_excess(_card))


# =========================================================================================
# Dyrektywy
# =========================================================================================

# Covert Legislation: ukrytą agendę dobiera i rozstrzyga ``agenda_phase`` (``covert_card``).
rules_hooks.declare_core_rule(covers("covert"))


# Judicial Abolishment - Discard the elected law from play.
@on_outcome("abolishment", once=True, label="Judicial Abolishment")
def _abolishment(state: GameState, _pid: str, ctx: Mapping[str, Any]) -> None:
    law = elected(ctx)
    if law in state.decks.agenda_laws:
        agenda_phase.remove_law(state, law)


# Arms Reduction - For: destroy all but 2 dreadnoughts and all but 4 cruisers.
def _arms_excess(state: GameState, player_id: str, base_type: str) -> list[tuple[str, str, str]]:
    return unit_instances(
        state, player_id, base_types=(base_type,), zone_filter=lambda z: z == "space"
    )


def _arms_inputs(
    state: GameState, registry: StaticDataRegistry, player_id: str, _ctx: Mapping[str, Any]
) -> list[Input]:
    inputs: list[Input] = []
    for base_type, keep in _ARMS_KEEP.items():
        units = _arms_excess(state, player_id, base_type)
        inputs += destroy_choice_input(
            state, registry, units, len(units) - keep, player_id, key=base_type,
            label=f"{base_type.capitalize()}s to destroy (keep {keep})",
        )
    return inputs


@on_outcome("arms_reduction", outcome="for", decide=True, inputs=_arms_inputs,
            label="Arms Reduction")
def _arms_for(state: GameState, pid: str, ctx: Mapping[str, Any]) -> None:
    for base_type, keep in _ARMS_KEEP.items():
        units = _arms_excess(state, pid, base_type)
        excess = len(units) - keep
        if excess > 0:
            destroy_units(state, pid, chosen_units(_params(ctx), units, excess, key=base_type))


# Arms Reduction - Against: start of the next strategy phase: exhaust tech-specialty planets.
@on_outcome("arms_reduction", outcome="against", label="Arms Reduction")
def _arms_against(state: GameState, pid: str, _ctx: Mapping[str, Any]) -> None:
    schedule(state, "arms_reduction", "against", pid)


@on_event(GameEvent.PHASE, Moment.START, effect_source("arms_reduction", "against"),
          where={"phase": "strategy"}, covers=covers("arms_reduction"), label="Arms Reduction")
def _arms_against_apply(state: GameState, pid: str, _ctx: Mapping[str, Any]) -> None:
    registry = _registry()
    planets = [
        p for p in controlled(state, pid)
        if (d := registry.planets.get(p)) is not None and d.tech_specialties
    ]
    exhausted = state.players[pid].exhausted_planets
    exhaust.exhaust_planets(state, pid, [p for p in planets if p not in exhausted])
    finish(state, "arms_reduction", "against", pid)


# Ixthian Artifact - speaker rolls: 6-10 each player may research 2 techs; 1-5 Mecatol disaster.
_ARTIFACT_CARD = "artifact"  # the agenda id in the assets


def artifact_hit_threshold(registry: StaticDataRegistry | None = None) -> int:
    """Die result from which Ixthian Artifact's good outcome starts, read from the CARD TEXT.

    The official card says "If the result is 6-10", the Absol (PAX) text "7-10" - a number from
    ``assets/data``, never a code constant (T-0123). Falls back to the official 6 only when the
    card's text states no "result is N-10" range.
    """
    reg = registry if registry is not None else bound_registry()
    definition = agenda_phase.agenda_def(reg, _ARTIFACT_CARD)
    if definition is None:  # pragma: no cover - data always holds the card
        return _ARTIFACT_HIT
    text = " ".join(
        [definition.target or "", *(str(value) for value in (definition.texts or {}).values())]
    ).lower()
    match = re.search(r"result is (\d+)\s*-\s*10", text)
    return int(match.group(1)) if match else _ARTIFACT_HIT


def _artifact_roll(state: GameState, speaker: str, hits_on: int) -> int:
    value = next_rng(state).randint(1, DIE_SIDES)
    record_table_roll(
        state, speaker, "agenda", "Ixthian Artifact", [value], hits_on=hits_on,
        summary=(
            f"{hits_on}-10: research 2 technologies; "
            f"1-{hits_on - 1}: destruction around Mecatol Rex"
        ),
    )
    return value


def artifact_outcome(
    state: GameState, speaker: str, hits_on: int, *, resume: Mapping[str, Any] | None = None
) -> None:
    """The "For" effect of Ixthian Artifact: roll, then research or the Mecatol disaster.

    ``hits_on`` = the good outcome's threshold from the card text
    (:func:`artifact_hit_threshold`), so the official (6) and the Absol (7) versions share one
    implementation (T-0123 review). The disaster asks X-89 for every owner's ground forces on a
    planet; a pause stores the remaining groups in ``resume`` and the continuation re-enters
    here without rolling again (T-0239).
    """
    if resume is None:
        if _artifact_roll(state, speaker, hits_on) >= hits_on:
            for player in strategy_phase.speaker_order(state):
                schedule(state, "artifact", "research", player, scope=Duration.PHASE)
            return
        _artifact_disaster_run(state, {"tag": _ARTIFACT_TAG})
        return
    _artifact_disaster_run(state, resume)


_ARTIFACT_TAG = "agenda_artifact_disaster"


def _artifact_disaster_run(state: GameState, resume: Mapping[str, Any]) -> bool:
    """Destroys every unit in the Mecatol Rex system, ground forces through the X-89 point."""
    plan = dict(resume)
    mecatol = str(plan.get("mecatol") or "")
    if not mecatol:
        mecatol = next(
            (pos for pos in state.systems if custodians.is_mecatol_position(state, pos)), ""
        )
        if not mecatol:
            return False
        plan["mecatol"] = mecatol
    queue = plan.get("queue")
    if queue is None:
        queue = []
        for player in list(state.players):
            ground = ground_types(state, player)
            groups: dict[tuple[str, str], dict[str, int]] = {}
            direct: dict[tuple[str, str, str], int] = {}
            for position, zone, base_type in unit_instances(state, player, positions=[mecatol]):
                if zone != "space" and base_type in ground:
                    counts = groups.setdefault((position, zone), {})
                    counts[base_type] = counts.get(base_type, 0) + 1
                else:
                    key = (position, zone, base_type)
                    direct[key] = direct.get(key, 0) + 1
            for (position, zone, base_type), count in sorted(direct.items()):
                system = state.systems.get(position)
                if system is None:
                    continue
                if zone == "space" and is_space_unit(base_type):
                    ships = groups.setdefault((position, zone), {})
                    ships[base_type] = ships.get(base_type, 0) + count
                    continue
                unit_ops.remove_units(
                    state, system, zone, player, base_type, count, UnitCause.DESTROYED
                )
            queue += [
                {
                    "player": player, "position": position, "zone": zone, "counts": counts,
                    "ships": zone == "space",
                }
                for (position, zone), counts in sorted(groups.items())
            ]
    todo = [dict(entry) for entry in queue]
    if plan.get("paused") and todo:
        todo.pop(0)  # the paused owner's removal was applied before this continuation
    while todo:
        entry = todo[0]
        step = {
            "tag": _ARTIFACT_TAG,
            "mecatol": mecatol,
            "queue": [dict(item) for item in todo],
            "paused": True,
        }
        if entry.get("ships"):
            if destruction.destroy(
                state,
                str(entry.get("position") or ""),
                "space",
                str(entry.get("player") or ""),
                int_map(entry.get("counts")),
                ships=True,
                resume=step,
            ):
                return True
        elif destroy_ground(
            state,
            str(entry.get("position") or ""),
            str(entry.get("zone") or ""),
            str(entry.get("player") or ""),
            int_map(entry.get("counts")),
            resume=step,
        ):
            return True
        todo.pop(0)
    # 1-5: each player with units next to Mecatol destroys 3 of their own units.
    for player in strategy_phase.speaker_order(state):
        hit = [
            pos for pos in sorted(board_graph.adjacent_positions(mecatol))
            if unit_instances(state, player, positions=[pos])
        ]
        if hit:
            schedule(state, "artifact", "losses", player, scope=Duration.PHASE, positions=hit)
    return False


@destruction.register_continuation(_ARTIFACT_TAG)
def _continue_artifact_disaster(
    state: GameState, _grid: HexGrid, _registry: StaticDataRegistry, resume: Mapping[str, Any]
) -> GameState:
    """Finishes the Ixthian Artifact disaster after an X-89 owner's answer (T-0239)."""
    _artifact_disaster_run(state, resume)
    return state


def _researchable(state: GameState, registry: StaticDataRegistry, player_id: str) -> list[str]:
    result: list[str] = []
    for tech in technology.researchable_techs(state, registry, player_id):
        try:
            technology.plan_research(state, registry, player_id, tech.id, [])
        except ValueError:
            continue
        result.append(tech.id)
    return result


def _research_inputs_n(count: int) -> Any:
    def inputs(
        state: GameState, registry: StaticDataRegistry, player_id: str, _ctx: Mapping[str, Any]
    ) -> list[Input]:
        if technology.research_replaced(state, player_id):
            return [
                research_offer.replaced_researches_input(
                    state, registry, player_id, minimum=0, maximum=count
                )
            ]
        # Druga technologia może korzystać z pierwszej jako prerekwizytu (C_agendas).
        names = {t.id: t.name for t in technology.researchable_techs(state, registry, player_id)}
        candidates = list(_researchable(state, registry, player_id))
        skips = [
            _option(v, label) for v, label in technology.skip_choices(state, registry, player_id)
        ]
        if count > 1 or skips:
            candidates += [t for t in names if t not in candidates]
        options = [_option(t, names.get(t, t)) for t in candidates]
        found = [multi("techs", f"Technologies to research (up to {count})", options, 0, count)]
        if skips:
            found.append(multi(
                "skips", "Exhaust to ignore prerequisites (optional)", skips, 0, len(skips),
                hint="A planet with a technology specialty ignores 1 prerequisite of its color.",
            ))
        return found

    return inputs


def research_chosen(
    state: GameState,
    player_id: str,
    techs: list[str],
    skips: list[str] | None = None,
    *,
    replaced_count: int | None = None,
) -> None:
    """Badanie wybranych technologii bez kosztu (kolejność dowolna: pierwsza bywa prerekwizytem).

    ``skips`` - planety ze specjalnością / AI Development Algorithm, które gracz zgodził się
    wyczerpać (C_agendas); każda technologia bierze najmniejszy potrzebny podzbiór.
    ``replaced_count`` - how many researches Propagation replaces (no technology pick; one set
    of research events per research)."""
    if technology.research_replaced(state, player_id):
        count = len(techs) if replaced_count is None else replaced_count
        technology.apply_replaced_researches(state, player_id, count)
        return
    registry = _registry()
    pending = list(techs)
    left = list(skips or [])
    while pending:
        progressed = False
        for tech in list(pending):
            plan = technology.plan_with_skips(state, registry, player_id, tech, left)
            if plan is None:
                continue
            technology.apply_research(state, player_id, plan)
            used = set(plan.exhaust_planets)
            if plan.exhaust_aida:
                used.add(technology.AIDA_SKIP)
            left = [s for s in left if s not in used]
            pending.remove(tech)
            progressed = True
        if not progressed:
            raise ValueError(f"You cannot research: {', '.join(pending)} (prerequisites).")


@on_outcome("artifact", outcome="for", once=True, label="Ixthian Artifact")
def _artifact(state: GameState, pid: str, _ctx: Mapping[str, Any]) -> None:
    artifact_outcome(state, pid, artifact_hit_threshold())


def _artifact_research_inputs(
    state: GameState, registry: StaticDataRegistry, player_id: str, ctx: Mapping[str, Any]
) -> list[Input]:
    inputs: list[Input] = _research_inputs_n(_ARTIFACT_TECHS)(state, registry, player_id, ctx)
    return inputs


@on_event(GameEvent.AGENDA_OUTCOME_RESOLVED, Moment.AFTER, effect_source("artifact", "research"),
          where={"agenda": "artifact"},
          covers=covers("artifact"), optional=True, inputs=_artifact_research_inputs,
          label="Ixthian Artifact: research 2 technologies")
def _artifact_research(state: GameState, pid: str, ctx: Mapping[str, Any]) -> None:
    finish(state, "artifact", "research", pid)
    params = _params(ctx)
    techs = [str(t) for t in params.get("techs", [])]
    skips = [str(x) for x in params.get("skips", [])]
    if technology.research_replaced(state, pid):
        count = research_offer.researches_from_params(params, legacy_key="techs")
        research_chosen(state, pid, [], skips, replaced_count=count)
    elif techs:
        research_chosen(state, pid, techs, skips)


def _losses(state: GameState, player_id: str) -> list[str]:
    from src.core import active_effects

    for effect in active_effects.effects_for(state, player_id, "agendas:artifact:losses"):
        if effect.owner == player_id:
            return [str(p) for p in effect.data.get("positions", [])]
    return []


def _artifact_losses_inputs(
    state: GameState, registry: StaticDataRegistry, player_id: str, _ctx: Mapping[str, Any]
) -> list[Input]:
    inputs: list[Input] = []
    for position in _losses(state, player_id):
        units = unit_instances(state, player_id, positions=[position])
        inputs += destroy_choice_input(
            state, registry, units, _ARTIFACT_LOSSES, player_id, key=f"units_{position}",
            label=f"Destroy {_ARTIFACT_LOSSES} units in system {state.systems[position].system_id}",
        )
    return inputs


@on_event(GameEvent.AGENDA_OUTCOME_RESOLVED, Moment.AFTER, effect_source("artifact", "losses"),
          where={"agenda": "artifact"},
          covers=covers("artifact"), decide=True, inputs=_artifact_losses_inputs,
          label="Ixthian Artifact: destroy units next to Mecatol Rex")
def _artifact_losses(state: GameState, pid: str, ctx: Mapping[str, Any]) -> None:
    positions = _losses(state, pid)
    finish(state, "artifact", "losses", pid)
    picks: list[tuple[str, str, str]] = []
    for position in positions:  # „all units are destroyed simultaneously"
        units = unit_instances(state, pid, positions=[position])
        picks += chosen_units(_params(ctx), units, _ARTIFACT_LOSSES, key=f"units_{position}")
    _artifact_losses_run(state, {"player": pid, "picks": [[*pick] for pick in picks]})


_ARTIFACT_LOSSES_TAG = "agenda_artifact_losses"
_ARTIFACT_LOSSES_EFFECT = "agenda:artifact:losses"


def _artifact_losses_run(state: GameState, resume: Mapping[str, Any]) -> bool:
    """Destroys the units next to Mecatol Rex; a planet's ground forces ask X-89 first."""
    plan = dict(resume)
    player = str(plan.get("player") or "")
    groups = plan.get("groups")
    if groups is None:
        ground = ground_types(state, player)
        grouped: dict[tuple[str, str], dict[str, int]] = {}
        direct: dict[tuple[str, str, str], int] = {}
        for position, zone, base_type in (
            (str(p), str(z), str(b)) for p, z, b in plan.get("picks") or []
        ):
            if (zone != "space" and base_type in ground) or (
                zone == "space" and is_space_unit(base_type)
            ):
                counts = grouped.setdefault((position, zone), {})
                counts[base_type] = counts.get(base_type, 0) + 1
            else:
                key = (position, zone, base_type)
                direct[key] = direct.get(key, 0) + 1
        for (position, zone, base_type), count in sorted(direct.items()):
            system = state.systems.get(position)
            if system is not None:
                unit_ops.remove_units(
                    state, system, zone, player, base_type, count, UnitCause.DESTROYED
                )
        groups = [
            {
                "position": position, "zone": zone, "counts": counts,
                "ships": zone == "space",
            }
            for (position, zone), counts in sorted(grouped.items())
        ]
    index = int(plan.get("index") or 0)
    if plan.get("paused"):
        index += 1  # the paused planet's removal was applied before this continuation
    todo = [dict(entry) for entry in groups]
    for spot in range(index, len(todo)):
        entry = todo[spot]
        step = {
            "tag": _ARTIFACT_LOSSES_TAG,
            "player": player,
            "groups": [dict(item) for item in todo],
            "index": spot,
            "paused": True,
        }
        if entry.get("ships"):
            if destruction.destroy(
                state,
                str(entry.get("position") or ""),
                "space",
                player,
                int_map(entry.get("counts")),
                ships=True,
                resume=step,
                queue=True,
                effect=_ARTIFACT_LOSSES_EFFECT,
            ):
                return True
        elif destroy_ground(
            state,
            str(entry.get("position") or ""),
            str(entry.get("zone") or ""),
            player,
            int_map(entry.get("counts")),
            resume=step,
            queue=True,
            effect=_ARTIFACT_LOSSES_EFFECT,
        ):
            return True
    return False


@destruction.register_continuation(_ARTIFACT_LOSSES_TAG)
def _continue_artifact_losses(
    state: GameState, _grid: HexGrid, _registry: StaticDataRegistry, resume: Mapping[str, Any]
) -> GameState:
    """Finishes the neighbor losses after an X-89 owner's answer (T-0239)."""
    _artifact_losses_run(state, resume)
    return state


# Clandestine Operations - For: remove 2 tokens from the command sheet (any pools; C_agendas).
def _sheet_inputs(count: int) -> Any:
    def inputs(
        state: GameState, _registry: StaticDataRegistry, player_id: str, _ctx: Mapping[str, Any]
    ) -> list[Input]:
        pools = {p: command_tokens.pool_count(state, player_id, p) for p in command_tokens.POOLS}
        need = min(count, sum(pools.values()))
        if need == 0 or sum(1 for n in pools.values() if n > 0) <= 1:
            return []  # brak realnego wyboru
        return [
            _number(pool, f"Tokens to remove from the {pool} pool", 0, min(n, need),
                    f"Remove {need} tokens in total.")
            for pool, n in pools.items()
        ]

    return inputs


def _remove_from_sheet(
    state: GameState, player_id: str, count: int, params: Mapping[str, Any]
) -> None:
    pools = {p: command_tokens.pool_count(state, player_id, p) for p in command_tokens.POOLS}
    need = min(count, sum(pools.values()))
    chosen = {p: int(params.get(p, 0) or 0) for p in command_tokens.POOLS}
    if sum(chosen.values()) != need:
        if any(chosen.values()):
            raise ValueError(f"Remove exactly {need} command tokens.")
        chosen = {}
        left = need
        for pool, have in pools.items():  # bez wyboru: jedyna pula z żetonami
            take = min(have, left)
            if take:
                chosen[pool] = take
                left -= take
    for pool, amount in chosen.items():
        if amount > 0:
            command_tokens.spend_to_reinforcements(state, player_id, pool, amount)


@on_outcome("cladenstine", outcome="for", decide=True, inputs=_sheet_inputs(_CLANDESTINE_FOR),
            label="Clandestine Operations")
def _clandestine_for(state: GameState, pid: str, ctx: Mapping[str, Any]) -> None:
    _remove_from_sheet(state, pid, _CLANDESTINE_FOR, _params(ctx))


@on_outcome("cladenstine", outcome="against", label="Clandestine Operations")
def _clandestine_against(state: GameState, pid: str, _ctx: Mapping[str, Any]) -> None:
    command_tokens.remove_fleet_tokens(state, pid, 1, "Clandestine Operations")


# New Constitution - For: discard all laws; next strategy phase exhaust home planets.
@on_outcome("constitution", outcome="for", once=True, label="New Constitution")
def _constitution(state: GameState, _pid: str, _ctx: Mapping[str, Any]) -> None:
    for law in list(state.decks.agenda_laws):
        agenda_phase.remove_law(state, law)
    for player in state.players:
        schedule(state, "constitution", "for", player)


@on_event(GameEvent.PHASE, Moment.START, effect_source("constitution", "for"),
          where={"phase": "strategy"}, covers=covers("constitution"), label="New Constitution")
def _constitution_apply(state: GameState, pid: str, _ctx: Mapping[str, Any]) -> None:
    planets = _home_planets(state, _registry(), pid)
    exhaust.exhaust_planets(
        state, pid, [p for p in planets if p not in state.players[pid].exhausted_planets]
    )
    finish(state, "constitution", "for", pid)


# Galactic Crisis Pact - each player may perform the elected secondary without a token.
@on_outcome("crisis", once=True, label="Galactic Crisis Pact")
def _crisis(state: GameState, _pid: str, ctx: Mapping[str, Any]) -> None:
    initiative = int(elected(ctx) or 0)
    queue = strategy_phase.speaker_order(state)  # C_agendas: w kolejności od mówcy
    if not initiative or not queue or state.pending_window is not None:
        return
    timing.set_pending_window(state, TimingWindow(
        window_type=WindowType.STRATEGY_SECONDARY,
        queue=queue,
        context={
            "initiative": initiative,
            "free": "",
            "cost": 0,
            strategic_action.NO_COST_KEY: ",".join(queue),
            strategic_action.NO_COST_WHY_KEY: ";".join(f"{p}=agendas:crisis" for p in queue),
            "agenda": "crisis",
        },
    ))


# Compensated Disarmament - destroy each ground force on the planet; controller gains 1 TG each.
_DISARMAMENT_TAG = "agenda_disarmament"


@on_outcome("disarmament", once=True, label="Compensated Disarmament")
def _disarmament(state: GameState, _pid: str, ctx: Mapping[str, Any]) -> None:
    _disarmament_run(state, {"planet": elected(ctx)})


def _disarmament_run(state: GameState, resume: Mapping[str, Any]) -> bool:
    """Each owner's ground forces ask X-89 in turn; control and the trade goods follow the board."""
    planet = str(resume.get("planet") or "")
    system = system_of_planet_or_none(state, planet)
    if system is None:
        # Custodia Vigilia is electable by "elect planet" agendas but is in no system and cannot
        # hold units; with no ground forces there the whole effect is a no-op (F_keleres
        # custodia-vigilia 2-3, C_agendas compensated-disarmament 3).
        return False
    plan = dict(resume)
    owner = str(plan.get("owner") or system.planet_owners.get(planet) or "")
    plan["owner"] = owner
    destroyed = int_map(plan.get("destroyed"))
    done = [str(pid) for pid in plan.get("done") or []]
    paused = str(plan.get("paused") or "")
    if paused:
        add_counts(destroyed, paused_group(state, plan) or {})
        done.append(paused)
    # Hel-Titans (Titans of Ul) are structures that are also ground forces (F_ul, C_agendas).
    for player in controller_last(system, planet, owner):
        if player in done:
            continue
        ground = ground_counts(state, system, planet, player)
        if not ground:
            done.append(player)
            continue
        step = {
            "tag": _DISARMAMENT_TAG,
            "planet": planet,
            "owner": owner,
            "position": system.position,
            "zone": planet,
            "destroyed": destroyed,
            "done": done,
            "paused": player,
            "before": ground,
        }
        if destroy_ground(state, system.position, planet, player, ground, resume=step,
                          settle=False):
            return True
        add_counts(destroyed, ground)
        done.append(player)
    # One atomic effect: settle control once, after EVERY ground force is gone (settling mid-way
    # would destroy exposed structures, R_pds/4, R_space_dock/4).
    control.settle_planet(state, system.position, planet)
    total = sum(destroyed.values())
    if owner in state.players and total:
        economy.gain_trade_goods(state, owner, total, cause="agenda")
    return False


@destruction.register_continuation(_DISARMAMENT_TAG)
def _continue_disarmament(
    state: GameState, _grid: HexGrid, _registry: StaticDataRegistry, resume: Mapping[str, Any]
) -> GameState:
    """Finishes Compensated Disarmament after an X-89 owner's answer (T-0239)."""
    _disarmament_run(state, resume)
    return state


# Economic Equality - For: return all TG, gain 5. Against: return all TG.
def _return_trade_goods(state: GameState, player_id: str) -> None:
    """All TG go back to the supply. A forced card return, NOT the player's spend: a pending
    Pillage decision does not block it (F_mentak pillage 11 covers spending, ``taken=True``)."""
    have = state.players[player_id].trade_goods
    if have:
        economy.spend_trade_goods(state, player_id, have, taken=True)


@on_outcome("economic_equality", label="Economic Equality")
def _equality(state: GameState, pid: str, ctx: Mapping[str, Any]) -> None:
    _return_trade_goods(state, pid)
    if ctx.get("outcome") == "for":
        economy.gain_trade_goods(state, pid, _EQUALITY_TG, cause="agenda")


# Public Execution - discard all action cards; pass the speaker token left; no voting this phase.
@on_outcome("execution", once=True, label="Public Execution")
def _execution(state: GameState, _pid: str, ctx: Mapping[str, Any]) -> None:
    target = elected(ctx)
    if target not in state.players:
        return
    _discard_hand(state, target)
    if state.speaker_id == target:
        order = strategy_phase.speaker_order(state)
        if len(order) > 1:
            strategy_phase.set_speaker(state, order[1])  # gracz po lewej = następny zegarowo
    agenda_phase.block_voter_for_phase(state, target)


# Research Grant Reallocation - gain any technology; remove 1 fleet token per prerequisite.
def _grant_inputs(
    state: GameState, registry: StaticDataRegistry, player_id: str, _ctx: Mapping[str, Any]
) -> list[Input]:
    # Pełne okno drzewa technologii (opisy, kolory, prerekwizyty) zamiast listy nazw.
    return [research_offer.gain_input(
        state, registry, player_id, label="Gain any 1 technology", token_pool="fleet",
        hint="For each prerequisite on it, remove 1 token from your fleet pool "
             "(all of them if you have fewer).",
    )]


@on_outcome("grant_reallocation", decide=True, condition=is_elected, inputs=_grant_inputs,
            label="Research Grant Reallocation")
def _grant(state: GameState, pid: str, ctx: Mapping[str, Any]) -> None:
    registry = _registry()
    tech_id = research_offer.chosen_tech(_params(ctx))
    definition = technology.tech_pool(state, registry, pid).get(tech_id or "")
    if tech_id is None or definition is None:
        raise ValueError("Choose a technology to gain.")
    if tech_id in state.players[pid].technologies:
        raise ValueError("You already own that technology.")
    technology.grant_technology(state, pid, tech_id)
    # Za każdy prerekwizyt żeton z fleet pool; przy braku - wszystkie (C_agendas).
    cost = min(sum(technology.prerequisites(definition).values()),
               command_tokens.fleet_pool_count(state, pid))
    command_tokens.remove_fleet_tokens(state, pid, cost, "Research Grant Reallocation")


# Incentive Program - For: reveal a stage I objective; Against: a stage II objective.
@on_outcome("incentive", once=True, label="Incentive Program")
def _incentive(state: GameState, _pid: str, ctx: Mapping[str, Any]) -> None:
    objectives.reveal_from_stage(state, 1 if ctx.get("outcome") == "for" else 2)


# Minister of Antiquities - the elected player gains 1 relic.
@on_outcome("minister_antiquities", condition=is_elected, label="Minister of Antiquities")
def _antiquities(state: GameState, pid: str, _ctx: Mapping[str, Any]) -> None:
    relics.draw_relic(state, _registry(), pid, source="agenda")


# Miscount Disclosed - vote on the elected law as if it were just revealed.
@on_outcome("miscount", once=True, label="Miscount Disclosed")
def _miscount(state: GameState, _pid: str, ctx: Mapping[str, Any]) -> None:
    agenda_phase.schedule_revote(state, elected(ctx))


# Mutiny - For: voters "For" gain 1 VP; Against: voters "For" lose 1 VP (kolejność od mówcy).
@on_outcome("mutiny", once=True, label="Mutiny")
def _mutiny(state: GameState, _pid: str, ctx: Mapping[str, Any]) -> None:
    voters = set(_voted(state, "for"))
    for player in strategy_phase.speaker_order(state):
        if player not in voters:
            continue
        if ctx.get("outcome") == "for":
            objectives.award_points(state, player, 1, source="agendas:mutiny")
        else:
            lose_points(state, player, 1, source="agendas:mutiny")


# Swords to Plowshares - For: destroy half of infantry per planet (round up), gain TG;
# Against: place 1 infantry on each planet you control.
_PLOWSHARES_TAG = "agenda_plowshares"


@on_outcome("plowshares", once=True, label="Swords to Plowshares")
def _plowshares(state: GameState, _pid: str, ctx: Mapping[str, Any]) -> None:
    _plowshares_run(state, {"outcome": str(ctx.get("outcome") or "")})


def _plowshares_run(state: GameState, resume: Mapping[str, Any]) -> bool:
    """Each player's killed infantry asks X-89; the trade goods follow the real losses.

    The planet list of each player is read when that player is reached, so a control change
    caused by an earlier removal is seen (the card reads the board as it resolves).
    """
    plan = dict(resume)
    outcome = str(plan.get("outcome") or "")
    players = [str(pid) for pid in plan.get("players") or ()]
    if not players:
        players = [pid for pid in strategy_phase.speaker_order(state) if pid in state.players]
    gained = int_map(plan.get("gained"))
    failed = {str(pid) for pid in plan.get("failed") or []}
    index = int(plan.get("player_index") or 0)
    todo = [[str(pid), str(planet)] for pid, planet in plan.get("todo") or []]
    if plan.get("paused"):
        todo = todo[1:]  # the paused planet's removal was applied before this continuation
        if outcome == "for":
            player = str(plan.get("paused") or "")
            gained[player] = gained.get(player, 0) + sum(
                (paused_group(state, plan) or {}).values()
            )
    while True:
        if not todo:
            while index < len(players):
                player = players[index]
                index += 1
                todo = [[player, planet] for planet in controlled(state, player)]
                if todo:
                    break
            if not todo:
                break
        player, planet = todo[0]
        system = system_of_planet_or_none(state, planet)
        if system is None or player in failed:
            todo.pop(0)
            continue
        if outcome == "for":
            infantry = unit_ops.count_in_zone(system, planet, player, "infantry")
            kill = math.ceil(infantry / 2)
            if not kill:
                todo.pop(0)
                continue
            step = {
                "tag": _PLOWSHARES_TAG,
                "outcome": outcome,
                "players": players,
                "player_index": index,
                "todo": [list(item) for item in todo],
                "position": system.position,
                "zone": planet,
                "before": {"infantry": infantry},
                "gained": gained,
                "paused": player,
                "failed": sorted(failed),
            }
            if destroy_ground(state, system.position, planet, player, {"infantry": kill},
                              resume=step):
                return True
            gained[player] = gained.get(player, 0) + kill
        elif not planet_stats.is_demilitarized(state, planet):  # DMZ: bez stawiania jednostek
            try:
                place_from_reinforcements(state, system, planet, player, "infantry", 1)
            except ValueError:
                failed.add(player)  # rezerwa pusta for that player
        todo.pop(0)
    for player in players:
        count = gained.get(player, 0)
        if count:
            economy.gain_trade_goods(state, player, count, cause="agenda")
    return False


@destruction.register_continuation(_PLOWSHARES_TAG)
def _continue_plowshares(
    state: GameState, _grid: HexGrid, _registry: StaticDataRegistry, resume: Mapping[str, Any]
) -> GameState:
    """Finishes Swords to Plowshares after an X-89 owner's answer (T-0239)."""
    _plowshares_run(state, resume)
    return state


# Rearmament Agreement - For: 1 mech on a home planet; Against: replace each mech with infantry.
# C_agendas: brak mecha w rezerwie => gracz MOŻE zdjąć mecha z systemu bez swojego żetonu
# (postawiony nieuszkodzony; R_component_limitations - zdolność nie może do tego zmusić).
_NO_SOURCE = "none"


def _rearm_inputs(
    state: GameState, registry: StaticDataRegistry, player_id: str, _ctx: Mapping[str, Any]
) -> list[Input]:
    """Home planet for the mech (map). Reinforcements empty: FIRST where the mech comes from
    (a mech clicked on the map, or "Do not place" - the ability cannot force the removal); the
    home planet is asked only when a mech is actually taken (``when``)."""
    planets = _home_planets(state, registry, player_id)
    options = [_option(p, _planet_label(state, registry, p), ref=("planet", p)) for p in planets]
    planet = _choice("planet", "Home planet for the mech", options)
    if planets and board_reinforcements.needs_board_source(state, player_id, "mech"):
        sources = board_reinforcements.map_source_options(state, registry, player_id, "mech")
        if sources:
            planet["when"] = oi.when_not_in("source", _NO_SOURCE)
            return [
                oi.choice(
                    "source", "No mech in your reinforcements - take one from the board?",
                    [_option(_NO_SOURCE, "Do not place a mech"), *sources],
                    "Click your mech on the map (systems without your command token).",
                ),
                planet,
            ]
    return [planet]


def _rearm_can_place(state: GameState, player_id: str, _ctx: Mapping[str, Any]) -> bool:
    """The "For" outcome only asks a player who can actually put a mech down (T-0268).

    No controlled planet in the home system: no mech, and the outcome still resolves
    (C_agendas rearmament 1). A ban on game effects placing that player's mechs - Eidolon Maximum,
    any other "cannot" - makes every answer impossible, and "cannot" is absolute (R_abilities
    rules-reference/6; a persistent ability beats a one-time one, 6.1). The supply is the other
    half: ``board_reinforcements.can_place`` also allows a mech taken off the board when the
    reinforcements are empty (R_component_limitations), so only a truly impossible placement
    drops the offer. Re-read when the offer would resolve, so a later effect can still take it
    away (``triggers._mandatory_lapse_reason``).
    """
    registry = _registry()
    return bool(_home_planets(state, registry, player_id)) and board_reinforcements.can_place(
        state, player_id, "mech"
    )


@on_outcome("rearmament", outcome="for", decide=True, inputs=_rearm_inputs,
            condition=_rearm_can_place, label="Rearmament Agreement")
def _rearm_for(state: GameState, pid: str, ctx: Mapping[str, Any]) -> None:
    params = _params(ctx)
    homes = _home_planets(state, _registry(), pid)
    if not homes:
        return  # no planet in the home system (C_agendas rearmament 1)
    source = str(params.get("source") or _NO_SOURCE)
    if board_reinforcements.needs_board_source(state, pid, "mech") and source == _NO_SOURCE:
        return  # rezerwa pusta, a gracz nie zdejmuje mecha z planszy
    planet = str(params.get("planet") or "")
    if planet not in homes:
        raise ValueError("Choose a planet you control in your home system ('planet').")
    board_reinforcements.place_unit(
        state, system_of_planet(state, planet), planet, pid, "mech",
        source=None if source == _NO_SOURCE else source,
    )


@on_outcome("rearmament", outcome="against", label="Rearmament Agreement")
def _rearm_against(state: GameState, pid: str, _ctx: Mapping[str, Any]) -> None:
    for position, zone, _base in unit_instances(state, pid, base_types=("mech",)):
        system = state.systems[position]
        unit_ops.remove_units(state, system, zone, pid, "mech", 1, UnitCause.REMOVED)
        try:
            place_from_reinforcements(state, system, zone, pid, "infantry", 1)
        except ValueError:
            continue


# Colonial Redistribution - destroy each unit on the planet; its controller picks a player with
# the fewest VP, who places 1 infantry there.
def _redistribution_inputs(
    state: GameState, registry: StaticDataRegistry, _player_id: str, _ctx: Mapping[str, Any]
) -> list[Input]:
    _most, fewest = most_and_fewest(state)
    from src.core.hooks.action_card_inputs import _player_label

    options = [_option(p, _player_label(state, registry, p)) for p in fewest]
    return [_choice("player", "Player with the fewest victory points to place 1 infantry", options)]


@on_outcome("redistribution", once=True, label="Colonial Redistribution")
def _redistribution(state: GameState, _pid: str, ctx: Mapping[str, Any]) -> None:
    _redistribution_run(state, {"planet": elected(ctx)})


_REDISTRIBUTION_TAG = "agenda_redistribution"


def _redistribution_run(state: GameState, resume: Mapping[str, Any]) -> bool:
    """Destroys every unit on the planet; ground forces ask X-89, the controller follows."""
    planet = str(resume.get("planet") or "")
    system = system_of_planet_or_none(state, planet)
    if system is None:
        # Custodia Vigilia qualifies as an elected non-home planet but is in no system: no units
        # to destroy and units cannot be placed there (F_keleres custodia-vigilia 2-3), so the
        # whole effect is a no-op.
        return False
    plan = dict(resume)
    owner = str(plan.get("owner") or system.planet_owners.get(planet) or "")
    plan["owner"] = owner
    done = [str(pid) for pid in plan.get("done") or []]
    paused = str(plan.get("paused") or "")
    if paused:
        done.append(paused)
    for player in controller_last(system, planet, owner):
        if player in done:
            continue
        units = {
            str(base_type): int(count)
            for base_type, count in (system.planet_units.get(planet, {}).get(player) or {}).items()
            if count > 0
        }
        if not units:
            done.append(player)
            continue
        ground = {
            bt: n for bt, n in units.items() if bt in ground_types(state, player)
        }
        for base_type, count in sorted(units.items()):
            if base_type in ground:
                continue  # ground forces answer the X-89 point below
            unit_ops.remove_units(
                state, system, planet, player, base_type, count, UnitCause.DESTROYED
            )
        if ground:
            step = {
                "tag": _REDISTRIBUTION_TAG,
                "planet": planet,
                "owner": owner,
                "position": system.position,
                "zone": planet,
                "done": done,
                "paused": player,
                "before": ground,
            }
            if destroy_ground(state, system.position, planet, player, ground, resume=step):
                return True
        done.append(player)
    controller = system.planet_owners.get(planet)
    # Demilitarized Zone: na planecie nie wolno stawiać jednostek - nikt nie stawia piechoty,
    # kontrola zostaje u dotychczasowego gracza (C_agendas).
    if controller in state.players and not planet_stats.is_demilitarized(state, planet):
        schedule(state, "redistribution", "choose", controller, scope=Duration.PHASE,
                 planet=planet)
    return False


@destruction.register_continuation(_REDISTRIBUTION_TAG)
def _continue_redistribution(
    state: GameState, _grid: HexGrid, _registry: StaticDataRegistry, resume: Mapping[str, Any]
) -> GameState:
    """Finishes Colonial Redistribution after an X-89 owner's answer (T-0239)."""
    _redistribution_run(state, resume)
    return state


@on_event(GameEvent.AGENDA_OUTCOME_RESOLVED, Moment.AFTER,
          effect_source("redistribution", "choose"), where={"agenda": "redistribution"},
          covers=covers("redistribution"),
          decide=True, inputs=_redistribution_inputs,
          label="Colonial Redistribution: choose who places 1 infantry")
def _redistribution_place(state: GameState, pid: str, ctx: Mapping[str, Any]) -> None:
    from src.core import active_effects, triggers

    effects = active_effects.effects_for(state, pid, "agendas:redistribution:choose")
    planet = str(effects[0].data.get("planet")) if effects else ""
    finish(state, "redistribution", "choose", pid)
    chosen = str(_params(ctx).get("player") or "")
    if not planet or chosen not in state.players:
        return
    # Karta: „that player MAY place 1 infantry” - decyduje wybrany gracz (oferta, RULES.md 56).
    schedule(state, "redistribution", "place", chosen, scope=Duration.PHASE, planet=planet)
    triggers.fire(
        state, GameEvent.FACTION_ABILITY_USED, Moment.AFTER, subject=chosen,
        ctx={"player": chosen, "ability": _REDISTRIBUTION_PLACE, "planet": planet},
    )


_REDISTRIBUTION_PLACE = "agendas:redistribution:place"


@on_event(GameEvent.FACTION_ABILITY_USED, Moment.AFTER, effect_source("redistribution", "place"),
          where={"ability": _REDISTRIBUTION_PLACE},
          condition=lambda s, p, c: p == c.get("player"), optional=True,
          covers=covers("redistribution"), label="Colonial Redistribution: place 1 infantry")
def _redistribution_infantry(state: GameState, pid: str, ctx: Mapping[str, Any]) -> None:
    finish(state, "redistribution", "place", pid)
    planet = str(ctx.get("planet") or "")
    system = system_of_planet(state, planet)
    try:
        place_from_reinforcements(state, system, planet, pid, "infantry", 1)
    except ValueError:
        return
    control.recompute_from_units(state, system.position, planet)


# Archived Secret - the elected player draws 1 secret objective (nadmiar oddawany po obejrzeniu).
@on_outcome("secret", condition=is_elected, label="Archived Secret")
def _archived_secret(state: GameState, pid: str, _ctx: Mapping[str, Any]) -> None:
    _draw_revealed(state, "secret", pid, 1)


# Seed of an Empire - For: most VP gains 1; Against: fewest VP gains 1 (remis: wszyscy, od mówcy).
@on_outcome("seed_empire", once=True, label="Seed of an Empire")
def _seed(state: GameState, _pid: str, ctx: Mapping[str, Any]) -> None:
    most, fewest = most_and_fewest(state)
    for player in most if ctx.get("outcome") == "for" else fewest:
        objectives.award_points(state, player, 1, source="agendas:seed_empire")


# Armed Forces Standardization - 3 tactic / 3 fleet / 2 strategy from reinforcements.
@on_outcome("standardization", condition=is_elected, label="Armed Forces Standardization")
def _standardization(state: GameState, pid: str, _ctx: Mapping[str, Any]) -> None:
    # Other players' tokens in the fleet pool count towards its 3 (Mahact, C_agendas
    # armed-forces-standardization 1): ⚠️ ASSUMPTION "Auto" = they stay, extra ones (> 3) go back
    # to their owners; the holder may then swap them for own tokens (STANDARDIZE_FOREIGN).
    foreign = command_tokens.foreign_fleet_tokens(state, pid)
    for owner in sorted(foreign)[_STANDARD_POOLS["fleet"]:]:
        command_tokens.return_foreign_fleet_token(state, pid, owner)
    kept = len(command_tokens.foreign_fleet_tokens(state, pid))
    current = {p: command_tokens.pool_count(state, pid, p) for p in command_tokens.POOLS}
    available = sum(current.values()) + command_tokens.reinforcements(state, pid)
    target: dict[str, int] = {}
    for pool in command_tokens.POOLS:  # ⚠️ za mało żetonów: pule wypełniane po kolei
        wanted = _STANDARD_POOLS.get(pool, 0) - (kept if pool == "fleet" else 0)
        take = min(wanted, available)
        target[pool] = take
        available -= take
    delta = sum(target.values()) - sum(current.values())
    if delta > 0:
        command_tokens.take_from_reinforcements(state, pid, delta)
    elif delta < 0:
        command_tokens.return_to_reinforcements(state, pid, -delta)
    command_tokens.set_pools(state, pid, target)
    if kept:
        from src.core import triggers  # local: triggers imports the hooks

        triggers.fire(state, GameEvent.FACTION_ABILITY_USED, Moment.AFTER, subject=pid,
                      ctx={"player": pid, "ability": STANDARDIZE_FOREIGN, "target": pid})


# ``FACTION_ABILITY_USED`` ability: the holder of other players' fleet tokens chooses which of
# them leave (Armed Forces Standardization, RULES.md 62.23) - decision in the holder's module.
STANDARDIZE_FOREIGN = "agendas:standardization:foreign_fleet_tokens"


# Unconventional Measures - For: voters "For" draw 2 AC; Against: voters "For" discard all AC.
@on_outcome("unconventional", once=True, label="Unconventional Measures")
def _unconventional(state: GameState, _pid: str, ctx: Mapping[str, Any]) -> None:
    for player in _voted(state, "for"):
        if ctx.get("outcome") == "for":
            card_draw.draw_action_cards(state, player, _UNCONVENTIONAL_DRAW)
        else:
            _discard_hand(state, player)


# Wormhole Research - For: ships in a wormhole system may research 1 tech; then destroy all ships
# in alpha/beta systems. Against: voters "Against" remove 1 token from the command sheet.
def _wormhole_systems(state: GameState, types: set[str] | None = None) -> list[str]:
    registry = _registry()
    return [
        pos for pos in state.systems
        if (found := board_graph.wormholes_at(state, registry, pos))
        and (types is None or found & types)
    ]


def _has_ships_in(state: GameState, player_id: str, positions: list[str]) -> bool:
    return any(ships_of(state.systems[p], player_id) for p in positions)


def _wr_can_research(state: GameState, pid: str, _ctx: Mapping[str, Any]) -> bool:
    return _has_ships_in(state, pid, _wormhole_systems(state))


def _wr_allowed(state: GameState, registry: StaticDataRegistry, pid: str) -> list[str]:
    """Technologies the card offers: the player's own pool (the official text has no cap)."""
    return sorted(technology.tech_pool(state, registry, pid))


def _wr_inputs(
    state: GameState, registry: StaticDataRegistry, player_id: str, _ctx: Mapping[str, Any]
) -> list[Input]:
    # To samo okno badania co karta Technology (darmowe: koszt 0, skipy specjalnościami).
    return [
        research_offer.research_input(
            state, registry, player_id, 0, allowed=_wr_allowed(state, registry, player_id)
        )
    ]


@on_outcome("wormhole_research", outcome="for", optional=True, condition=_wr_can_research,
            inputs=_wr_inputs, label="Wormhole Research: research 1 technology")
def _wr_research(state: GameState, pid: str, ctx: Mapping[str, Any]) -> None:
    if research_offer.declined(state, pid, _params(ctx)):
        return  # rezygnacja („may”) - bez zużycia zniżek badania
    registry = _registry()
    # The answer runs through the ONE research gate with the card's own list (T-0196).
    research_offer.resolve(
        state, registry, pid, {"params": _params(ctx)},
        allowed=_wr_allowed(state, registry, pid),
    )


@on_outcome("wormhole_research", outcome="for", once=True, moment=Moment.AFTER,
            label="Wormhole Research")
def _wr_destroy(state: GameState, _pid: str, _ctx: Mapping[str, Any]) -> None:
    # Deferred: research + Anti-Intellectual Revolution + capacity resolve first (C_agendas);
    # ``agenda_phase.continue_agenda`` -> ``wormhole_research.settle`` destroys the ships.
    wormhole_research.schedule(state)


@on_outcome("wormhole_research", outcome="against", decide=True, inputs=_sheet_inputs(1),
            condition=lambda s, p, c: p in agenda_phase.voters_for(s, "against"),
            label="Wormhole Research")
def _wr_against(state: GameState, pid: str, ctx: Mapping[str, Any]) -> None:
    _remove_from_sheet(state, pid, 1, _params(ctx))


# =========================================================================================
# Jednorazowe skutki praw (przy rozstrzygnięciu)
# =========================================================================================


# Articles of War - Against: each player that voted "For" gains 3 TG.
@on_outcome("articles_war", outcome="against", once=True, label="Articles of War")
def _articles_against(state: GameState, _pid: str, _ctx: Mapping[str, Any]) -> None:
    for player in _voted(state, "for"):
        economy.gain_trade_goods(state, player, _ARTICLES_TG, cause="agenda")


# Political Censure - the elected player gains this card and 1 VP (ponowny wybór: Miscount).
_CENSURE = "agendas:censure"


@on_outcome("censure", once=True, label="Political Censure")
def _censure(state: GameState, _pid: str, ctx: Mapping[str, Any]) -> None:
    target, previous = elected(ctx), str(ctx.get("previous") or "")
    if previous == target or target not in state.players:
        return
    if previous in state.players:
        lose_points(state, previous, 1, source=_CENSURE)  # poprzedni traci kartę (i punkt)
    objectives.award_points(state, target, 1, source=_CENSURE)


# Classified Document Leaks - the elected secret objective becomes a public objective.
@on_outcome("classified", once=True, label="Classified Document Leaks")
def _classified(state: GameState, _pid: str, ctx: Mapping[str, Any]) -> None:
    objectives.make_secret_public(state, elected(ctx))


# Conventions of War - Against: each player that voted "Against" discards all action cards.
@on_outcome("conventions", outcome="against", once=True, label="Conventions of War")
def _conventions_against(state: GameState, _pid: str, _ctx: Mapping[str, Any]) -> None:
    for player in _voted(state, "against"):
        _discard_hand(state, player)


# Homeland Defense Act - Against: each player destroys 1 of their PDS units.
def _pds_inputs(
    state: GameState, registry: StaticDataRegistry, player_id: str, _ctx: Mapping[str, Any]
) -> list[Input]:
    return destroy_choice_input(
        state, registry, unit_instances(state, player_id, base_types=("pds",)), 1, player_id,
        label="PDS to destroy",
    )


@on_outcome("defense_act", outcome="against", decide=True, inputs=_pds_inputs,
            label="Homeland Defense Act")
def _defense_against(state: GameState, pid: str, ctx: Mapping[str, Any]) -> None:
    units = unit_instances(state, pid, base_types=("pds",))
    if units:
        destroy_units(state, pid, chosen_units(_params(ctx), units, 1))


# Nexus Sovereignty - Against: place a gamma wormhole token in the Mecatol Rex system.
@on_outcome("nexus", outcome="against", once=True, label="Nexus Sovereignty")
def _nexus_against(state: GameState, _pid: str, _ctx: Mapping[str, Any]) -> None:
    for position, system in state.systems.items():
        if not custodians.is_mecatol_position(state, position):
            continue
        if not entropic_scar.accepts_wormhole_token(state, position):
            continue  # R_entropic_scars: żeton wormhole w bliźnie wraca do puli
        if "GAMMA" not in system.wormhole_tokens:
            system.wormhole_tokens.append("GAMMA")


# Fleet Regulations - For: ⚠️ nadmiar ponad 4 w fleet pool wraca do rezerwy;
# Against: each player places 1 token from reinforcements in their fleet pool.
@on_outcome("regulations", label="Fleet Regulations")
def _regulations(state: GameState, pid: str, ctx: Mapping[str, Any]) -> None:
    if ctx.get("outcome") == "for":
        from src.core.hooks.agendas_laws import FLEET_REGULATIONS_CAP

        excess = command_tokens.fleet_pool_count(state, pid) - FLEET_REGULATIONS_CAP
        command_tokens.remove_fleet_tokens(state, pid, excess, "Fleet Regulations")
    elif command_tokens.reinforcements(state, pid) > 0:
        command_tokens.gain_from_reinforcements(state, pid, {"fleet": 1})


# Representative Government - Against: next strategy phase, voters "Against" exhaust cultural
# planets.
@on_outcome("rep_govt", outcome="against", once=True, label="Representative Government")
def _rep_against(state: GameState, _pid: str, _ctx: Mapping[str, Any]) -> None:
    for player in _voted(state, "against"):
        schedule(state, "rep_govt", "against", player)


@on_event(GameEvent.PHASE, Moment.START, effect_source("rep_govt", "against"),
          where={"phase": "strategy"}, covers=covers("rep_govt"),
          label="Representative Government")
def _rep_against_apply(state: GameState, pid: str, _ctx: Mapping[str, Any]) -> None:
    from src.core.hooks.card_helpers import with_trait

    planets = with_trait(state, _registry(), pid, "cultural")
    exhaust.exhaust_planets(
        state, pid, [p for p in planets if p not in state.players[pid].exhausted_planets]
    )
    finish(state, "rep_govt", "against", pid)


# Anti-Intellectual Revolution - Against: next strategy phase each player exhausts 1 planet per
# technology they own (planety wybiera gracz; tylko kontrolowane - C_agendas).
@on_outcome("revolution", outcome="against", label="Anti-Intellectual Revolution")
def _revolution_against(state: GameState, pid: str, _ctx: Mapping[str, Any]) -> None:
    schedule(state, "revolution", "against", pid)


def _revolution_targets(state: GameState, player_id: str) -> tuple[list[str], int]:
    ready = [p for p in controlled(state, player_id)
             if p not in state.players[player_id].exhausted_planets]
    # Owned cards: a Valefar copy is not owned, the assimilator itself counts (C_agendas
    # antiintellectual-revolution 2, RULES.md 62.24).
    return ready, min(len(technology.owned_cards(state, player_id)), len(ready))


def _revolution_inputs(
    state: GameState, registry: StaticDataRegistry, player_id: str, _ctx: Mapping[str, Any]
) -> list[Input]:
    ready, count = _revolution_targets(state, player_id)
    if count == 0 or count >= len(ready):
        return []
    options = [_option(p, _planet_label(state, registry, p)) for p in ready]
    return [multi("planets", f"Planets to exhaust ({count})", options, count, count)]


@on_event(GameEvent.PHASE, Moment.START, effect_source("revolution", "against"),
          where={"phase": "strategy"}, covers=covers("revolution"), decide=True,
          inputs=_revolution_inputs, label="Anti-Intellectual Revolution")
def _revolution_apply(state: GameState, pid: str, ctx: Mapping[str, Any]) -> None:
    ready, count = _revolution_targets(state, pid)
    picks = [str(p) for p in _params(ctx).get("planets", [])] or ready[:count]
    exhaust.exhaust_planets(state, pid, [p for p in picks if p in ready][:count])
    finish(state, "revolution", "against", pid)


# Executive Sanctions - Against: each player discards 1 random action card.
@on_outcome("sanctions", outcome="against", label="Executive Sanctions")
def _sanctions_against(state: GameState, pid: str, _ctx: Mapping[str, Any]) -> None:
    hand = state.players[pid].private.action_cards
    if hand:
        card = hand[next_rng(state).randrange(len(hand))]
        card_draw.discard_specific_action_cards(state, pid, [card])


# Publicize Weapon Schematics - Against: each player that owns a war sun technology discards
# all of their action cards.
@on_outcome("schematics", outcome="against", label="Publicize Weapon Schematics")
def _schematics_against(state: GameState, pid: str, _ctx: Mapping[str, Any]) -> None:
    from src.core.hooks.agendas_laws import owns_war_sun_tech

    if owns_war_sun_tech(state, _registry(), pid):
        _discard_hand(state, pid)


# Shared Research - Against: each player places a command token in their home system, if able.
@on_outcome("shared_research", outcome="against", label="Shared Research")
def _shared_against(state: GameState, pid: str, _ctx: Mapping[str, Any]) -> None:
    for position in board_graph.home_positions_by_player(state, _registry()).get(pid, [])[:1]:
        system = state.systems.get(position)
        if system is None:
            continue
        try:
            command_tokens.place_on_board_from_reinforcements(state, system, pid)
        except ValueError:
            return


# Enforced Travel Ban - Against: destroy each PDS in or adjacent to a system with a wormhole.
@on_outcome("travel_ban", outcome="against", once=True, label="Enforced Travel Ban")
def _travel_ban_against(state: GameState, _pid: str, _ctx: Mapping[str, Any]) -> None:
    wormholes = set(_wormhole_systems(state))
    hit = set(wormholes)
    for position in wormholes:
        hit |= board_graph.adjacent_positions(position)
    for player in list(state.players):
        destroy_units(state, player, unit_instances(
            state, player, positions=sorted(p for p in hit if p in state.systems),
            base_types=("pds",),
        ))


# Search Warrant - the elected player draws 2 secret objectives (prawo: jawne cele - laws).
# C_agendas: dobrane karty są odkryte, zanim gracz wybierze, które oddać ponad limit.
@on_outcome("warrant", condition=lambda s, p, c: p == c.get("outcome")
            and c.get("previous") != p, label="Search Warrant")
def _warrant(state: GameState, pid: str, _ctx: Mapping[str, Any]) -> None:
    _draw_revealed(state, "warrant", pid, _WARRANT_SECRETS)


# Wormhole Reconstruction - Against: each player places a token in each wormhole system that
# contains 1 or more of their ships.
@on_outcome("wormhole_recon", outcome="against", label="Wormhole Reconstruction")
def _recon_against(state: GameState, pid: str, _ctx: Mapping[str, Any]) -> None:
    for position in _wormhole_systems(state):
        system = state.systems[position]
        if not ships_of(system, pid) or pid in system.command_tokens:
            continue
        try:
            command_tokens.place_on_board_from_reinforcements(state, system, pid)
        except ValueError:
            return

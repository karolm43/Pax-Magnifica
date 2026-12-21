"""Zdolności legendarnych planet (RULES.md 60): karty zdolności w strefie gracza.

Źródłem hooka jest karta zdolności legendarnej gracza, który kontroluje planetę
(``SOURCE_PLANET``). Zdolności „you may” to oferty w oknie decyzji (RULES.md 56) - gracz zawsze
decyduje sam, a legalne opcje liczy silnik. Wyczerpanie dotyczy karty zdolności, nie karty
planety (``exhaust.exhaust_legendary``). Teksty w docstringach to dosłowne cytaty z
``assets/planets``; przypadki brzegowe: ``docs/rules_tirules/R_legendary_planets.md`` i
``C_legendary_planets.md``.

Niezrealizowane (⚠ patrz RULES.md 60.6): granie kart akcji leżących na Dok 'N Pic's Salvage Yard
(Garbozia) oraz STAR FORGE Muaat (The Nucleus - wspólna funkcja z ``factions/muaat``).
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import Any

from src.core import (
    active_effects,
    board_graph,
    card_draw,
    command_tokens,
    control,
    economy,
    exhaust,
    expeditions,
    exploration,
    legendary_planets,
    objectives,
    payment,
    secret_objectives,
    technology,
    turn_flow,
    unit_ops,
)
from src.core import offer_inputs as oi
from src.core.agenda_phase import TARROCK_RETURN_KEY
from src.core.combat import resolve_unit_variant
from src.core.components import ComponentCategory
from src.core.fleet_pool import unit_name
from src.core.game_events import Duration, GameEvent, Moment
from src.core.game_state import GameState, SystemState
from src.core.hex_grid import HexGrid
from src.core.hooks import agendas_directives as _directives
from src.core.hooks import card_labels
from src.core.hooks import card_targets_economy as targets
from src.core.hooks.card_helpers import controlled, require_reinforcements, system_of_planet
from src.core.neutral import NEUTRAL_PLAYER_ID
from src.core.planet_abilities import blocker as planet_blocker
from src.core.planet_stats import is_legendary, is_space_station
from src.core.production import reinforcements_left
from src.core.registry import StaticDataRegistry
from src.core.rules_hooks import (
    POINT_MOVEMENT_MOVE_VALUE,
    SOURCE_EFFECT,
    SOURCE_PLANET,
    HookKind,
    HookSource,
    bound_registry,
    on_event,
    register,
    register_effect,
    register_effect_inputs,
)
from src.core.state_grid import grid_from_state
from src.core.system_planets import planets_of_system
from src.core.unit_catalog import is_space_unit

Params = Mapping[str, Any]
Inputs = list[dict[str, Any]]
EffectFn = Callable[[GameState, StaticDataRegistry, str, str, Params], None]
InputsFn = Callable[[GameState, StaticDataRegistry, str, str], Inputs]

_FIGHTERS_MAX = 2  # „up to 2 fighters” (Flight Academy)
_INFANTRY_MAX = 2  # „up to 2 infantry” (The Atrament)
_MALLICE_TRADE_GOODS = 2  # „gain 2 trade goods” (Exterrix Headquarters)
_FAVOUR_COMMAND_TOKENS = 2  # „Gain 2 command tokens” (Custodian's Favour)
_TEMPESTA_EFFECT = "planets:tempesta"  # efekt na czas akcji taktycznej (+1 do ruchu)

_PASS = (GameEvent.PLAYER_PASSED, Moment.WHEN)  # „when you pass”
_TURN_END = (GameEvent.TURN, Moment.END)  # „at the end of your turn”


def _src(planet_id: str) -> HookSource:
    return HookSource(SOURCE_PLANET, planet_id)


def _planet_label(registry: StaticDataRegistry, planet_id: str) -> str:
    planet = registry.planets.get(planet_id)
    return (planet.legendary_ability_name if planet is not None else None) or planet_id


def _register_timed(
    planet_ids: tuple[str, ...],
    when: tuple[GameEvent, Moment],
    effect: EffectFn,
    inputs: InputsFn | None = None,
    *,
    text: str,
    extra: Callable[[GameState, StaticDataRegistry, str, str], bool] | None = None,
    variant: str | None = None,
) -> None:
    """Rejestruje zdolność „exhaust this card at <moment>”: oferta dla właściciela karty.

    Oferta pojawia się tylko, gdy karta jest gotowa, a gracz ma legalną odpowiedź na każdy wybór.
    Efekt sprawdza gotowość jeszcze raz (stan mógł się zmienić do przyjęcia oferty) i wyczerpuje
    kartę zdolności. ``variant`` = źródło wariantu komponentu, który podmieniał go w grze
    (planety DS są NOWYMI komponentami PAX - bramka ``variants.entry_active`` wymaga wersji
    ze źródła ``uncharted_space``, rejestracja oficjalna byłaby nieaktywna).
    """
    event, moment = when
    for planet_id in planet_ids:
        _register_one(planet_id, event, moment, effect, inputs, text, extra, variant)


def _register_one(
    planet_id: str,
    event: GameEvent,
    moment: Moment,
    effect: EffectFn,
    inputs: InputsFn | None,
    text: str,
    extra: Callable[[GameState, StaticDataRegistry, str, str], bool] | None,
    variant: str | None = None,
) -> None:
    def condition(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
        registry = bound_registry()
        if registry is None or ctx.get("player") != player_id:
            return False
        if not legendary_planets.is_ready(state, player_id, planet_id):
            return False
        if extra is not None and not extra(state, registry, player_id, planet_id):
            return False
        return inputs is None or oi.has_legal_answer(inputs(state, registry, player_id, planet_id))

    def offer_inputs(
        state: GameState, registry: Any, decider: str, _ctx: Mapping[str, Any]
    ) -> Inputs:
        return inputs(state, registry, decider, planet_id) if inputs is not None else []

    def run(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
        registry = bound_registry()
        if registry is None or not legendary_planets.is_ready(state, player_id, planet_id):
            raise ValueError(f"{planet_id}: the legendary planet ability card is not ready.")
        effect(state, registry, player_id, planet_id, ctx.get("params", {}))
        exhaust.exhaust_legendary(state, player_id, planet_id)

    run.__doc__ = text
    on_event(
        event,
        moment,
        _src(planet_id),
        optional=True,
        condition=condition,
        covers=f"planets:{planet_id}",
        label=f"{planet_id}: " + text.split(":", 1)[0],
        inputs=offer_inputs if inputs is not None else None,
        variant=variant,
    )(run)


# --- Exterrix Headquarters (Mallice) ----------------------------------------------------------


def _mallice_inputs(state: GameState, registry: StaticDataRegistry, pid: str, _p: str) -> Inputs:
    del registry
    options = [oi.option("trade_goods", f"Gain {_MALLICE_TRADE_GOODS} trade goods")]
    if state.players[pid].commodities > 0:
        options.append(oi.option("convert", "Convert all of your commodities to trade goods"))
    return [oi.choice("mode", "Exterrix Headquarters", options)]


def _mallice(
    state: GameState, _registry: StaticDataRegistry, pid: str, _planet: str, params: Params
) -> None:
    if params.get("mode") == "convert":
        economy.convert_commodities_to_trade_goods(state, pid, state.players[pid].commodities)
    else:
        economy.gain_trade_goods(state, pid, _MALLICE_TRADE_GOODS)


_register_timed(
    ("mallice", "lockedmallice"), _TURN_END, _mallice, _mallice_inputs,
    text=(
        "Exterrix Headquarters: You may exhaust this card at the end of your turn to gain 2 trade "
        "goods or convert all of your commodities to trade goods."
    ),
)


# --- Flight Academies (Illusion, Mirage, Phantasm) --------------------------------------------


def _fleet_positions(state: GameState, pid: str) -> list[str]:
    """Systemy z co najmniej jednym statkiem gracza."""
    return [
        position
        for position, system in state.systems.items()
        if any(count > 0 for count in system.space_units.get(pid, {}).values())
    ]


def _academy_inputs(state: GameState, registry: StaticDataRegistry, pid: str, _p: str) -> Inputs:
    positions = _fleet_positions(state, pid)
    left = reinforcements_left(state, pid, "fighter")
    maximum = _FIGHTERS_MAX if left is None else min(_FIGHTERS_MAX, left)
    return [
        oi.choice(
            "position", "System with your ships",
            [
                oi.option(pos, card_labels.describe_system(state, registry, pos))
                for pos in positions
            ],
        ),
        oi.number("count", "Fighters to place (up to 2)", 1 if maximum else 0, maximum),
    ]


def _academy(
    state: GameState, _registry: StaticDataRegistry, pid: str, _planet: str, params: Params
) -> None:
    position = str(params.get("position", ""))
    count = int(params.get("count", 0))
    if position not in _fleet_positions(state, pid):
        raise ValueError("Choose a system that contains 1 or more of your ships ('position').")
    if not 1 <= count <= _FIGHTERS_MAX:
        raise ValueError("Place 1 or 2 fighters ('count').")
    require_reinforcements(state, pid, "fighter", count)
    unit_ops.place_units(state, state.systems[position], "space", pid, "fighter", count)


_register_timed(
    ("illusion", "mirage", "phantasm"), _TURN_END, _academy, _academy_inputs,
    text=(
        "Flight Academy: You may exhaust this card at the end of your turn to place up to 2 "
        "fighters from your reinforcements in any system that contains 1 or more of your ships."
    ),
)


# --- Imperial Arms Vault (Hope's End) ---------------------------------------------------------


def _unit_planets(state: GameState, pid: str) -> list[str]:
    """Planety gracza, na których wolno stawiać jednostki (Custodia Vigilia nie przyjmuje ich)."""
    return [p for p in controlled(state, pid) if p != legendary_planets.CUSTODIAN_FAVOUR_PLANET]


def _mech_sources(state: GameState, pid: str) -> list[tuple[str, str]]:
    """Mechy gracza w systemach BEZ jego żetonu dowodzenia: ``(pozycja, planeta)``."""
    found: list[tuple[str, str]] = []
    for position, system in state.systems.items():
        if pid in system.command_tokens:
            continue
        for zone, by_player in system.planet_units.items():
            if by_player.get(pid, {}).get("mech", 0) > 0:
                found.append((position, zone))
    return found


def _vault_inputs(state: GameState, registry: StaticDataRegistry, pid: str, _p: str) -> Inputs:
    empty = reinforcements_left(state, pid, "mech") == 0
    sources = _mech_sources(state, pid)
    options: list[dict[str, Any]] = []
    if state.decks.action_card_deck or state.decks.action_card_discard:
        options.append(oi.option("card", "Draw 1 action card"))
    if not empty or sources:
        options.extend(
            oi.option(f"mech:{planet}", "Place 1 mech on " + card_labels.describe_planet(
                state, registry, planet
            ), ref=("planet", planet))
            for planet in _unit_planets(state, pid)
        )
    inputs = [oi.choice("choice", "Imperial Arms Vault", options)]
    if empty:
        # Rezerwa mechów pusta: mech schodzi z planszy (C_legendary_planets / R_legendary_planets).
        from_options = [oi.option("", "Not needed (drawing an action card)")] + [
            oi.option(
                f"{position}|{zone}",
                "Move the mech from " + card_labels.describe_planet(state, registry, zone),
                meta={"position": position, "planet": zone},
                ref=("planet", zone),
            )
            for position, zone in sources
        ]
        inputs.append(oi.choice("from", "Mech to take from the board", from_options))
    return inputs


def _vault(
    state: GameState, _registry: StaticDataRegistry, pid: str, _planet: str, params: Params
) -> None:
    choice = str(params.get("choice", ""))
    if choice == "card":
        card_draw.draw_action_card(state, pid)
        return
    planet = choice.removeprefix("mech:")
    if not choice.startswith("mech:") or planet not in _unit_planets(state, pid):
        raise ValueError("Choose a planet you control for the mech ('choice').")
    if reinforcements_left(state, pid, "mech") == 0:
        taken = str(params.get("from", ""))
        position, _, zone = taken.partition("|")
        if (position, zone) not in _mech_sources(state, pid):
            raise ValueError("Choose a mech on the board to move ('from').")
        unit_ops.remove_units(state, state.systems[position], zone, pid, "mech", 1)
    unit_ops.place_units(state, system_of_planet(state, planet), planet, pid, "mech", 1)


_register_timed(
    ("hopesend",), _TURN_END, _vault, _vault_inputs,
    text=(
        "Imperial Arms Vault: You may exhaust this card at the end of your turn to place 1 mech "
        "from your reinforcements on any planet you control or draw 1 action card."
    ),
)


# --- The Atrament (Primor) --------------------------------------------------------------------


def _atrament_inputs(state: GameState, registry: StaticDataRegistry, pid: str, _p: str) -> Inputs:
    return [
        oi.choice(
            "planet", "Planet for the infantry",
            [
                oi.option(p, card_labels.describe_planet(state, registry, p))
                for p in _unit_planets(state, pid)
            ],
        ),
        oi.number("count", "Infantry to place (up to 2)", 1, _INFANTRY_MAX),
    ]


def _atrament(
    state: GameState, _registry: StaticDataRegistry, pid: str, _planet: str, params: Params
) -> None:
    planet = str(params.get("planet", ""))
    count = int(params.get("count", 0))
    if planet not in _unit_planets(state, pid) or not 1 <= count <= _INFANTRY_MAX:
        raise ValueError("Choose 1 planet you control and place 1 or 2 infantry on it.")
    unit_ops.place_units(state, system_of_planet(state, planet), planet, pid, "infantry", count)


_register_timed(
    ("primor",), _TURN_END, _atrament, _atrament_inputs,
    text=(
        "The Atrament: You may exhaust this card at the end of your turn to place up to 2 "
        "infantry from your reinforcements on any planet you control."
    ),
)


# --- The Acropolis (Emelpar) ------------------------------------------------------------------


def _acropolis_targets(
    state: GameState, registry: StaticDataRegistry, own_planet: str
) -> list[tuple[str, str, str]]:
    """Wyczerpane komponenty (nie karty strategii) wszystkich graczy: ``(rodzaj, właściciel, id)``.

    Bez samej karty The Acropolis. Karta zdolności legendarnej innej planety jest komponentem
    (R_legendary_planets zabrania tylko odświeżania jej efektami „ready a planet").
    """
    found: list[tuple[str, str, str]] = []
    for owner, player in state.players.items():
        found += [("planet", owner, p) for p in player.exhausted_planets]
        found += [
            ("tech", owner, t)
            for t in player.exhausted_technologies
            # A costly card (PAX Hyper Metabolism) is offered only when the owner can pay it.
            if payment.can_ready_tech(state, registry, owner, t)
        ]
        found += [("relic", owner, r) for r in player.exhausted_relics]
        found += [("legendary", owner, p) for p in player.exhausted_legendaries if p != own_planet]
        found += [
            ("leader", owner, leader)
            for leader, leader_state in player.leader_states.items()
            if leader_state == "exhausted"
        ]
        if player.breakthrough_exhausted:
            found.append(("breakthrough", owner, "breakthrough"))
    return found


def _acropolis_label(
    state: GameState, registry: StaticDataRegistry, kind: str, owner: str, ident: str
) -> str:
    who = card_labels.describe_player(state, registry, owner)
    if kind == "planet" or kind == "legendary":
        name = card_labels.planet_name(registry, ident)
        what = f"legendary ability {name}" if kind == "legendary" else f"planet {name}"
    elif kind == "tech":
        tech = registry.technologies.get(ident)
        what = f"technology {tech.name if tech else ident}"
    elif kind == "relic":
        what = f"relic {ident}"
    elif kind == "leader":
        leader = registry.leaders.get(ident)
        what = f"leader {leader.name if leader else ident}"
    else:
        what = "breakthrough"
    return f"Ready {what} ({who})"


_ACROPOLIS_KIND_LABELS = {
    "planet": "Planet",
    "tech": "Technology",
    "relic": "Relic",
    "legendary": "Legendary ability",
    "leader": "Leader",
    "breakthrough": "Breakthrough",
}
# One single-kind field per kind, keyed by the kind itself (T-0862), so a planet pick
# is a map pick and techs/relics/leaders stay chips/trees.
# Option ``ref`` kinds for the map/tree classification (frontend ``optionKinds``); a
# breakthrough has no map/tree target, so it stays a plain chip.
_ACROPOLIS_REFS = {
    "planet": "planet",
    "tech": "tech",
    "relic": "relic",
    "legendary": "planet",
    "leader": "leader",
}


def _acropolis_inputs(
    state: GameState, registry: StaticDataRegistry, _pid: str, planet: str
) -> Inputs:
    targets = _acropolis_targets(state, registry, planet)
    kinds = [kind for kind in _ACROPOLIS_KIND_LABELS if any(t[0] == kind for t in targets)]
    # A single available kind needs no ``kind`` picker: its field shows at once (T-0862
    # attempt 2). With several kinds, ``kind`` gates each kind's own field via ``when``.
    multi_kind = len(kinds) > 1
    inputs: Inputs = []
    if multi_kind:
        inputs.append(
            oi.choice(
                "kind", "Component to ready",
                [oi.option(kind, _ACROPOLIS_KIND_LABELS[kind]) for kind in kinds],
            )
        )
    for kind in kinds:
        ref_kind = _ACROPOLIS_REFS.get(kind)
        inputs.append(
            oi.choice(
                kind,
                f"{_ACROPOLIS_KIND_LABELS[kind]} to ready",
                [
                    oi.option(
                        f"{k}|{owner}|{ident}",
                        _acropolis_label(state, registry, k, owner, ident),
                        ref=(ref_kind, ident) if ref_kind else None,
                    )
                    for k, owner, ident in targets
                    if k == kind
                ],
                when=oi.when_in("kind", kind) if multi_kind else None,
            )
        )
    # A costly technology (PAX Hyper Metabolism) shows its payment only when chosen.
    blocks: dict[tuple[str, int], list[str]] = {}
    for kind, owner, ident in targets:
        if kind != "tech":
            continue
        cost = exhaust.ready_cost(state, owner, ident)
        if cost:
            blocks.setdefault((owner, cost), []).append(ident)
    for (owner, _cost), idents in sorted(blocks.items()):
        values = [f"tech|{owner}|{ident}" for ident in idents]
        inputs += payment.ready_payment_inputs(
            state, registry, owner, idents,
            when=oi.when_in("tech", *values),
        )
    return inputs


def _acropolis(
    state: GameState, registry: StaticDataRegistry, _pid: str, planet: str, params: Params
) -> None:
    # Old saves answered one combined ``target`` (``kind|owner|ident``); the split form
    # (T-0862) answers ``kind`` + the kind's own field (``planet``/``tech``/...), each
    # value still in the combined format. Both resolve to the same triple.
    raw = str(params.get("target", ""))
    field_key = "target" if raw else "kind"
    if not raw:
        for kind_key in _ACROPOLIS_KIND_LABELS:
            if params.get(kind_key):
                raw = str(params[kind_key])
                field_key = kind_key
                break
    kind, _, rest = raw.partition("|")
    owner, _, ident = rest.partition("|")
    if (kind, owner, ident) not in _acropolis_targets(state, registry, planet):
        raise ValueError(
            f"Choose an exhausted component that is not a strategy card ('{field_key}')."
        )
    if kind == "planet":
        exhaust.ready_planets(state, owner, [ident])
    elif kind == "tech":
        cost = payment.pay_ready_cost(state, registry, owner, params, ident)
        exhaust.ready_technology(state, owner, ident, paid=cost)
    elif kind == "relic":
        exhaust.ready_relic(state, owner, ident)
    elif kind == "legendary":
        exhaust.ready_legendary(state, owner, ident)
    elif kind == "leader":
        exhaust.ready_leader(state, owner, ident)
    else:
        exhaust.ready_breakthrough(state, owner)


_register_timed(
    ("emelpar",), _TURN_END, _acropolis, _acropolis_inputs,
    text=(
        "The Acropolis: You may exhaust this card at the end of your turn to ready another "
        "component that isn't a strategy card."
    ),
)


# --- Maxis Central Control (Faunus) -----------------------------------------------------------


def _faunus_targets(state: GameState, registry: StaticDataRegistry, pid: str) -> list[str]:
    """Planety bez jednostek i attachmentów, nie domowe, nie legendarne, nie własne."""
    grid = grid_from_state(state, registry)
    homes = targets.home_planet_ids(state, registry)
    result: list[str] = []
    for position in sorted(grid.positions):
        system = state.systems.get(position)
        for planet in planets_of_system(state, registry, position, grid):
            if (
                planet in homes
                or is_legendary(state, registry, planet)
                or (system is not None and system.planet_owners.get(planet) == pid)
                or state.planet_attachments.get(planet)
            ):
                continue
            units = system.planet_units.get(planet, {}) if system is not None else {}
            if any(n > 0 for by_type in units.values() for n in by_type.values()):
                continue
            result.append(planet)
    return result


def _faunus_inputs(state: GameState, registry: StaticDataRegistry, pid: str, _p: str) -> Inputs:
    return [
        oi.choice(
            "planet", "Planet to take control of",
            [
                oi.option(p, card_labels.describe_planet(state, registry, p))
                for p in _faunus_targets(state, registry, pid)
            ],
        )
    ]


def _faunus(
    state: GameState, registry: StaticDataRegistry, pid: str, _planet: str, params: Params
) -> None:
    planet = str(params.get("planet", ""))
    if planet not in _faunus_targets(state, registry, pid):
        raise ValueError(
            "Choose a non-home, non-legendary planet without units or attachments ('planet')."
        )
    grid = grid_from_state(state, registry)
    position = next(
        pos for pos in sorted(grid.positions)
        if planet in planets_of_system(state, registry, pos, grid)
    )
    if position not in state.systems:
        state.systems[position] = SystemState(
            position=position, system_id=grid.system_id_at(position)
        )
    previous = state.systems[position].planet_owners.get(planet)
    control.set_planet_control(state, position, planet, pid, registry)
    # C_legendary_planets: planeta, która nie miała kontrolera, jest eksplorowana.
    if previous is None:
        exploration.start_exploration(state, registry, pid, position, [planet])


_register_timed(
    ("faunus",), _PASS, _faunus, _faunus_inputs,
    text=(
        "Maxis Central Control: You may exhaust this card when you pass to gain control of a "
        "non-home, non-legendary planet that contains no units and has no attachments."
    ),
)


# --- Dok 'N Pic's Salvage Yard (Garbozia) -----------------------------------------------------


def _salvage_inputs(state: GameState, registry: StaticDataRegistry, _pid: str, _p: str) -> Inputs:
    options = []
    for card_id in dict.fromkeys(state.decks.action_card_discard):
        card = registry.catalog.get(ComponentCategory.ACTION_CARD, card_id)
        options.append(oi.option(card_id, (card.name if card is not None else None) or card_id))
    return [oi.choice("card", "Action card from the discard pile", options)]


def _salvage(
    state: GameState, _registry: StaticDataRegistry, _pid: str, planet: str, params: Params
) -> None:
    card_id = str(params.get("card", ""))
    if card_id not in state.decks.action_card_discard:
        raise ValueError("Choose an action card from the discard pile ('card').")
    card_draw.place_on_legendary_card(state, planet, card_id)


_register_timed(
    ("garbozia",), _PASS, _salvage, _salvage_inputs,
    text=(
        "Dok 'N Pic's Salvage Yard: You may exhaust this card when you pass to place 1 action "
        "card from the discard pile faceup on this card."
    ),
)


# --- Aeurex Mechanica (Industrex) -------------------------------------------------------------


def _upgraded_ships(state: GameState, registry: StaticDataRegistry, pid: str) -> list[str]:
    """Typy statków, dla których gracz ma technologię ulepszenia jednostki (wariant ulepszony)."""
    player = state.players[pid]
    owned = {t.lower() for t in player.technologies}
    ships = sorted({u.base_type for u in registry.units.values() if is_space_unit(u.base_type)})
    result: list[str] = []
    for base_type in ships:
        variant = resolve_unit_variant(
            registry, player.faction, player.technologies, base_type, player.breakthrough_unlocked,
        player.breakthrough_flipped,
        )
        required = variant.required_tech_id if variant is not None else None
        if required is not None and required.lower() in owned:
            left = reinforcements_left(state, pid, base_type)
            if left is None or left > 0:
                result.append(base_type)
    return result


def _mechanica_inputs(state: GameState, registry: StaticDataRegistry, pid: str, _p: str) -> Inputs:
    ships = [
        oi.option(base_type, unit_name(state, registry, pid, base_type))
        for base_type in _upgraded_ships(state, registry, pid)
    ]
    positions = _fleet_positions(state, pid)
    return [
        oi.choice("ship", "Ship matching your unit upgrade technology", ships),
        oi.choice(
            "position", "System with your ships",
            [
                oi.option(pos, card_labels.describe_system(state, registry, pos))
                for pos in positions
            ],
        ),
    ]


def _mechanica(
    state: GameState, registry: StaticDataRegistry, pid: str, _planet: str, params: Params
) -> None:
    ship = str(params.get("ship", ""))
    position = str(params.get("position", ""))
    if ship not in _upgraded_ships(state, registry, pid):
        raise ValueError("Choose a ship that matches a unit upgrade technology you own ('ship').")
    if position not in _fleet_positions(state, pid):
        raise ValueError("Choose a system that contains 1 or more of your ships ('position').")
    unit_ops.place_units(state, state.systems[position], "space", pid, ship, 1)


_register_timed(
    ("industrex",), _PASS, _mechanica, _mechanica_inputs,
    text=(
        "Aeurex Mechanica: You may exhaust this card when you pass to place 1 ship that matches "
        "a unit upgrade technology you own from your reinforcements into a system that contains "
        "your ships."
    ),
)


# --- The Galactic Council (Mecatol Rex, Thunder's Edge) ---------------------------------------


def _council_inputs(state: GameState, registry: StaticDataRegistry, pid: str, _p: str) -> Inputs:
    options = []
    for objective_id in state.players[pid].private.secret_objectives:
        definition = objectives.objective_def(registry, objective_id)
        options.append(
            oi.option(objective_id, (definition.name if definition else None) or objective_id)
        )
    return [oi.choice("objective", "Secret objective to discard", options)]


def _council(
    state: GameState, _registry: StaticDataRegistry, pid: str, _planet: str, params: Params
) -> None:
    objective_id = str(params.get("objective", ""))
    if objective_id not in state.players[pid].private.secret_objectives:
        raise ValueError("Choose an unscored secret objective from your hand ('objective').")
    # C_legendary_planets: najpierw odrzucenie (tasowanie do talii), dopiero potem dobranie - może
    # to być ten sam cel.
    secret_objectives.discard_unscored(state, pid, objective_id)
    secret_objectives.draw(state, pid, None)


_register_timed(
    ("mrte",), _TURN_END, _council, _council_inputs,
    text=(
        "The Galactic Council: You may exhaust this card at the end of your turn and discard 1 "
        "secret objective to draw 1 secret objective."
    ),
)


# --- 4X41D "Hyperion" VI / Barren Husk (Ordinian) ---------------------------------------------


def _hyperion_inputs(state: GameState, registry: StaticDataRegistry, pid: str, _p: str) -> Inputs:
    del registry
    if command_tokens.reinforcements(state, pid) > 0:
        names = {"tactical": "Tactic", "fleet": "Fleet", "strategic": "Strategy"}
        options = [oi.option(pool, f"{names[pool]} pool") for pool in command_tokens.POOLS]
    else:
        options = [oi.option("", "No command token in your reinforcements")]
    return [oi.choice("pool", "Pool for the command token", options)]


def _hyperion(
    state: GameState, _registry: StaticDataRegistry, pid: str, _planet: str, params: Params
) -> None:
    pool = str(params.get("pool", ""))
    card_draw.draw_action_card(state, pid)
    if pool:
        command_tokens.gain_from_reinforcements(state, pid, {pool: 1})


_register_timed(
    ("ordinian", "ordinianc4"), _PASS, _hyperion, _hyperion_inputs,
    text=(
        "Hyperion: You may exhaust this card when you pass to draw 1 action card and gain 1 "
        "command token."
    ),
)


# --- A Song Like Marrow (Styx) ----------------------------------------------------------------

_STYX = "styx"


def _styx_gained(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    del state
    return ctx.get("planet") == _STYX and ctx.get("player") == player_id


@on_event(
    GameEvent.PLANET_CONTROL_GAINED,
    Moment.AFTER,
    _src(_STYX),
    condition=_styx_gained,
    covers=f"planets:{_STYX}",
    label="A Song Like Marrow: gain 1 victory point",
)
def styx_gained(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    """A Song Like Marrow: When you gain this card, gain 1 victory point."""
    del ctx
    objectives.award_points(state, player_id, 1, source=f"planets:{_STYX}")


@on_event(
    GameEvent.PLANET_CONTROL_LOST,
    Moment.WHEN,
    _src(_STYX),
    condition=_styx_gained,
    covers=f"planets:{_STYX}",
    label="A Song Like Marrow: lose 1 victory point",
)
def styx_lost(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    """A Song Like Marrow: When you lose this card, lose 1 victory point.

    Hook odpala się WHEN utraty kontroli (karta jest jeszcze u gracza); w ``ctx["player"]`` jest
    gracz tracący planetę.
    """
    del ctx
    objectives.award_points(state, player_id, -1, source=f"planets:{_STYX}")


# --- Custodian's Favour (Custodia Vigilia) ----------------------------------------------------
# Część „While you control Mecatol Rex, it gains SPACE CANNON 5 and PRODUCTION 3” działa w
# ``space_cannon`` i ``production`` (``legendary_planets.mecatol_grants_planet``); tu druga
# klauzula.

_FAVOUR = legendary_planets.CUSTODIAN_FAVOUR_PLANET


def _favour_amount(state: GameState, player_id: str) -> int:
    return min(_FAVOUR_COMMAND_TOKENS, command_tokens.reinforcements(state, player_id))


def _favour_scored_by_other(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    del state
    return ctx.get("player") not in (None, player_id)


def _favour_inputs(
    state: GameState, _registry: Any, decider: str, _ctx: Mapping[str, Any]
) -> Inputs:
    """Pula dla każdego żetonu (tyle, ile gracz ma w rezerwie, najwyżej 2)."""
    return command_tokens.pool_choice_inputs(
        state, decider, _favour_amount(state, decider)
    )


@on_event(
    GameEvent.IMPERIAL_VICTORY_POINT,
    Moment.AFTER,
    _src(_FAVOUR),
    condition=_favour_scored_by_other,
    covers=f"planets:{_FAVOUR}",
    label="Custodian's Favour: gain 2 command tokens",
    inputs=_favour_inputs,
    decide=True,
)
def custodians_favour(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    """Custodian's Favour: Gain 2 command tokens when another player scores a victory point with
    the second clause of the 'Imperial' strategy card.

    Żetony z rezerwy (R_command_tokens: bez rezerwy nie zyskasz); pulę każdego wybiera gracz.
    """
    amount = _favour_amount(state, player_id)
    command_tokens.apply_pool_choice(
        state, player_id, amount, list(ctx.get("params", {}).get("pools", []))
    )


# --- Ionian Fuel Refinery (Tempesta) ----------------------------------------------------------


def _tempesta(
    state: GameState, _registry: StaticDataRegistry, pid: str, _planet: str, _params: Params
) -> None:
    active_effects.add_effect(state, _TEMPESTA_EFFECT, Duration.TACTICAL_ACTION, owner=pid)


_register_timed(
    ("tempesta",), (GameEvent.SYSTEM_ACTIVATED, Moment.AFTER), _tempesta,
    text=(
        "Ionian Fuel Refinery: You may exhaust this card after you activate a system to apply +1 "
        "to the move value of 1 of your ships during this tactical action."
    ),
)


def _tempesta_boost(_state: GameState, _player_id: str, ctx: Mapping[str, Any]) -> int:
    """Ionian Fuel Refinery: +1 do wartości ruchu JEDNEGO statku w tej akcji taktycznej.

    Własny przełącznik gracza (``tempesta`` w kontekście), niezależny od Gravity Drive;
    ``movement.move_fleet`` pilnuje jednego statku flagą ``GameState.tempesta_used``.
    """
    return 1 if ctx.get("tempesta") else 0


register(
    POINT_MOVEMENT_MOVE_VALUE,
    HookSource(SOURCE_EFFECT, _TEMPESTA_EFFECT),
    HookKind.MODIFY,
    covers="planets:tempesta",
)(_tempesta_boost)


# --- The Nucleus (Avernus) --------------------------------------------------------------------

_NUCLEUS = "avernus"


def _war_sun_positions(state: GameState, pid: str) -> list[str]:
    from src.core.hooks.factions import muaat  # lokalnie: moduł frakcji importuje hooki ogólne

    return muaat.war_sun_positions(state, pid)


@planet_blocker(_NUCLEUS)
def _nucleus_blocker(state: GameState, registry: StaticDataRegistry, pid: str) -> str | None:
    del registry
    if not _war_sun_positions(state, pid):  # F_muaat Avernus 3: także inny kontroler Avernus
        return "You need a war sun on the game board to use Star Forge."
    return None


@register_effect_inputs(f"planets:{_NUCLEUS}")
def nucleus_inputs(state: GameState, registry: StaticDataRegistry, pid: str) -> Inputs:
    """System z własnym war sunem i wybór: 2 myśliwce albo 1 niszczyciel (z rezerwy)."""
    from src.core.hooks.factions import muaat

    return muaat.forge_inputs(state, registry, pid)


@register_effect(f"planets:{_NUCLEUS}")
def nucleus(
    state: GameState, registry: StaticDataRegistry, player_id: str, params: Params
) -> None:
    """The Nucleus: ACTION: Exhaust this card to use the Embers of Muaat's STAR FORGE faction
    ability without spending a command token.

    Ten sam skutek co Star Forge (``muaat.resolve_star_forge``): mech Ember Colossus działa
    (F_muaat Avernus 2), Magmus nie - nie wydano żetonu (1). Inny kontroler Avernus tylko z war
    sunem na planszy (3).
    """
    del registry
    from src.core.hooks.factions import muaat

    muaat.resolve_star_forge(state, player_id, params, source=f"planets:{_NUCLEUS}")
    exhaust.exhaust_legendary(state, player_id, _NUCLEUS)


# --- Jupiter Brain (Thunder's Edge) -----------------------------------------------------------

_THUNDERS_EDGE = "thundersedge"


def _thunders_edge_gained(_state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    return ctx.get("planet") == _THUNDERS_EDGE and ctx.get("player") == player_id


@on_event(
    GameEvent.PLANET_CONTROL_GAINED,
    Moment.AFTER,
    _src(_THUNDERS_EDGE),
    condition=_thunders_edge_gained,
    covers=f"planets:{_THUNDERS_EDGE}",
    label="Jupiter Brain: gain your breakthrough",
)
def jupiter_brain_gained(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    """Jupiter Brain: Gain your breakthrough when you gain this card if you do not already have
    it.

    Jak każde zdobycie przełomu: odblokowanie i rzut na The Fracture (``expeditions``).
    """
    del ctx
    registry = bound_registry()
    if registry is not None:
        expeditions.gain_breakthrough(
            state, registry, grid_from_state(state, registry), player_id
        )


def _jupiter(
    state: GameState, _registry: StaticDataRegistry, pid: str, _planet: str, _params: Params
) -> None:
    window = state.turn_end_window
    if window is None or window.ended_player != pid:
        raise ValueError("You can perform the extra action only right after your own turn.")
    turn_flow.begin_bonus_action(state, pid)


_register_timed(
    (_THUNDERS_EDGE,), _TURN_END, _jupiter,
    text=(
        "Jupiter Brain: You may exhaust this card at the end of your turn to perform another "
        "action."
    ),
)


# --- Discordant Stars legendaries (PAX only, R60 60.7) ------------------------------------------
# Card texts quoted verbatim from ``assets/planets/<id>.json`` (``legendaryAbilityText``);
# the planets enter the registry only with the PAX content set (source ``uncharted_space``),
# so no offer can appear in an official game. Timing is end of turn (R60 60.2).
# The hooks register for the fan source itself: a DS planet is a NEW component of the PAX
# set, and the variant gate (``variants.entry_active``) keeps an official (variant=None)
# registration inactive for it in a PAX game.

_DS_VARIANT = "uncharted_space"


# --- Imperial Salvage Yard (Silence) ------------------------------------------------------------

_SILENCE = "silence"
_SILENCE_SHIP = "cruiser"  # „place 1 cruiser” (assets/planets/silence.json)


def _silence_inputs(state: GameState, registry: StaticDataRegistry, pid: str, _p: str) -> Inputs:
    return [
        oi.choice(
            "position", "System with your ships",
            [
                oi.option(pos, card_labels.describe_system(state, registry, pos))
                for pos in _fleet_positions(state, pid)
            ],
        )
    ]


def _silence(
    state: GameState, _registry: StaticDataRegistry, pid: str, _planet: str, params: Params
) -> None:
    """Imperial Salvage Yard: place 1 cruiser from reinforcements in a system with 1+ own ships.

    A placement, not production (R60 60.7 user decision): normal reinforcement limits apply.
    """
    position = str(params.get("position", ""))
    if position not in _fleet_positions(state, pid):
        raise ValueError("Choose a system that contains 1 or more of your ships ('position').")
    require_reinforcements(state, pid, _SILENCE_SHIP, 1)
    unit_ops.place_units(state, state.systems[position], "space", pid, _SILENCE_SHIP, 1)


def _silence_has_cruiser(
    state: GameState, _registry: StaticDataRegistry, pid: str, _planet: str
) -> bool:
    """No cruiser in reinforcements: there is nothing to place, so no offer (R60 60.7)."""
    left = reinforcements_left(state, pid, _SILENCE_SHIP)
    return left is None or left > 0


_register_timed(
    (_SILENCE,), _TURN_END, _silence, _silence_inputs,
    text=(
        "Imperial Salvage Yard: You may exhaust this card at the end of your turn to place 1 "
        "cruiser from your reinforcements in any system that contains 1 or more of your ships."
    ),
    extra=_silence_has_cruiser,
    variant=_DS_VARIANT,
)


# --- Bi-Phasic Generators (Echo) ----------------------------------------------------------------

_ECHO = "echo"


def _echo_targets(state: GameState, registry: StaticDataRegistry) -> list[str]:
    """Board systems that may take a frontier token (R60 60.7): real systems (no hyperlanes,
    no purged tiles) without a planet and without a frontier token already.

    "Without a planet" follows the one frontier rule of setup
    (``game_setup.place_frontier_tokens``): a space station is not a planet, and a planet
    destroyed by the Stellar Converter no longer counts (``planets_of_system``).
    """
    grid = board_graph.bound_grid()
    found: list[str] = []
    for position in board_graph.board_positions(state):
        if position in state.purged_systems:
            continue
        definition = registry.systems.get(board_graph.system_id_at(state, position))
        if definition is None or (definition.name or "").strip().lower() == "hyperlane":
            continue
        system = state.systems.get(position)
        if system is not None and system.frontier_token:
            continue
        source = None if position in state.systems else grid
        planets = planets_of_system(state, registry, position, source)
        if any(not is_space_station(registry, planet) for planet in planets):
            continue
        found.append(position)
    return found


def _echo_inputs(state: GameState, registry: StaticDataRegistry, pid: str, _p: str) -> Inputs:
    del pid
    return [
        oi.choice(
            "position", "System without a planet for the frontier token",
            [
                oi.option(pos, card_labels.describe_system(state, registry, pos))
                for pos in _echo_targets(state, registry)
            ],
        )
    ]


def _echo(
    state: GameState, registry: StaticDataRegistry, _pid: str, _planet: str, params: Params
) -> None:
    """Bi-Phasic Generators: place 1 frontier token in a planetless system without one.

    Any system on the board qualifies, not necessarily near the player (R60 60.7).
    Only 1 frontier token can be in a system at any time (asset note).
    """
    position = str(params.get("position", ""))
    if position not in _echo_targets(state, registry):
        raise ValueError(
            "Choose a system that does not contain a planet and has no frontier token "
            "('position')."
        )
    # HOOK-CANDIDATE: frontier tokens have no single-place setter yet except setup
    # (``game_setup.place_frontier_tokens``, all systems, cloning) - the direct flag set
    # follows the Multiverse Shift precedent (``hooks/factions/empyrean``).
    board_graph.ensure_system(state, position).frontier_token = True


_register_timed(
    (_ECHO,), _TURN_END, _echo, _echo_inputs,
    text=(
        "Bi-Phasic Generators: You may exhaust this card at the end of your turn to place 1 "
        "frontier token in a system that does not contain a planet."
    ),
    variant=_DS_VARIANT,
)


# --- Fractal Gate (Domna) -----------------------------------------------------------------------

_DOMNA = "domna"


def _domna_grid(state: GameState, registry: StaticDataRegistry) -> HexGrid:
    """The board graph for adjacency: the bound game grid, else the one rebuilt from state
    (which syncs token/unit wormholes and The Fracture portals - ``state_grid``)."""
    return board_graph.bound_grid() or grid_from_state(state, registry)


def _domna_destination_ok(
    state: GameState, grid: HexGrid, pid: str, destination: str
) -> bool:
    """Whether the destination system is a legal Fractal Gate target for ``pid``.

    Purged systems are gone; a destination with no state entry must still be a position of
    this board; the destination holds no other PLAYER's ships (neutral Guardian ships do not
    count - there is no neutral player, ``core/neutral``).
    """
    if destination in state.purged_systems:
        return False
    dest_system = state.systems.get(destination)
    if dest_system is None:
        return destination in grid.positions  # not a system of this board
    return not any(
        other != pid
        and other != NEUTRAL_PLAYER_ID
        and any(n > 0 and is_space_unit(bt) for bt, n in by_type.items())
        for other, by_type in dest_system.space_units.items()
    )


def _domna_moves(
    state: GameState, registry: StaticDataRegistry, pid: str
) -> list[tuple[str, str, str]]:
    """Legal Fractal Gate moves: ``(source position, ship type, destination position)``.

    Only the one ship moves - units it transports stay (R60 60.7). "Adjacent" is the central
    adjacency/wormhole layer for the player (R2: map graph + wormholes + portals, plus the
    player's own adjacency hooks), checked SYMMETRICALLY - the player's extra/cut adjacency is
    read from both ends, never raw hex adjacency. The destination holds no other PLAYER's
    ships: neutral (Guardian) ships do not count - there is no neutral player
    (``core/neutral``; the coexistence precedent, ``coexistence.players_on``). "Place"
    ignores anomaly restrictions (asset note), so no traversability layer applies.

    The candidates come from ONE pass of ``neighbors_for_player`` over the board: the forward
    neighbours of each source plus the reverse direction (positions whose player neighbours
    include the source, for a player adjacency hook read from the other end). Only that small
    candidate set is confirmed with ``are_adjacent_for_player`` (T-0603: the old full scan
    ran O(sources x board positions) hook lookups).
    """
    grid = _domna_grid(state, registry)
    positions = board_graph.board_positions(state)
    neighbor_sets = {
        position: board_graph.neighbors_for_player(state, grid, pid, position)
        for position in positions
    }
    reverse: dict[str, set[str]] = {}
    for position, neighbors in neighbor_sets.items():
        for neighbor in neighbors:
            reverse.setdefault(neighbor, set()).add(position)
    moves: list[tuple[str, str, str]] = []
    for source in sorted(state.systems):
        ships = {
            base_type: count
            for base_type, count in state.systems[source].space_units.get(pid, {}).items()
            if count > 0 and is_space_unit(base_type)
        }
        if not ships:
            continue
        candidates = (
            neighbor_sets.get(source, set()) | reverse.get(source, set())
        ) - {source}
        destinations = [
            destination
            for destination in positions
            if destination in candidates
            and _domna_destination_ok(state, grid, pid, destination)
            and board_graph.are_adjacent_for_player(state, grid, pid, source, destination)
        ]
        for base_type in sorted(ships):
            for destination in destinations:
                moves.append((source, base_type, destination))
    return moves


def _domna_ship_key(source: str) -> str:
    return f"ship_{source}"


def _domna_dest_key(source: str, base_type: str) -> str:
    return f"dest_{source}_{base_type}"


def _domna_inputs(state: GameState, registry: StaticDataRegistry, pid: str, _p: str) -> Inputs:
    """Split fields (T-0862): source system (map) -> ship (chips) -> destination system
    (map). Each step is a dependent field (``when=``) holding only the choices that are
    legal after the previous answer, so every answer the form can produce is a legal move
    by construction. The old combined ``move`` value (``"<source>|<ship>|<destination>"``)
    is still accepted by the effect (``_domna``) for old saves/effect calls."""
    moves = _domna_moves(state, registry, pid)
    positions = sorted({source for source, _, _ in moves} | {dest for _, _, dest in moves})
    labels = {
        position: card_labels.describe_system(state, registry, position)
        for position in positions
    }
    by_source: dict[str, dict[str, list[str]]] = {}
    for source, base_type, destination in moves:
        by_source.setdefault(source, {}).setdefault(base_type, []).append(destination)
    inputs: Inputs = [
        oi.choice(
            "source", "System with the ship to move",
            [
                oi.option(source, labels[source], meta={"position": source})
                for source in sorted(by_source)
            ],
        )
    ]
    for source in sorted(by_source):
        ship_key = _domna_ship_key(source)
        inputs.append(
            oi.choice(
                ship_key, "Ship to move",
                [
                    oi.option(
                        base_type,
                        f"Move 1 {unit_name(state, registry, pid, base_type)}",
                    )
                    for base_type in sorted(by_source[source])
                ],
                when=oi.when_in("source", source),
            )
        )
        for base_type in sorted(by_source[source]):
            inputs.append(
                oi.choice(
                    _domna_dest_key(source, base_type), "Adjacent system",
                    [
                        oi.option(
                            destination, labels[destination],
                            meta={"position": destination},
                        )
                        for destination in sorted(set(by_source[source][base_type]))
                    ],
                    when=oi.when_in(ship_key, base_type),
                )
            )
    return inputs


def _domna(
    state: GameState, registry: StaticDataRegistry, pid: str, _planet: str, params: Params
) -> None:
    """Fractal Gate: remove 1 of your ships and place that unit in an adjacent system
    without another player's ships (R60 60.7)."""
    combined = str(params.get("move", ""))
    if combined:
        source, _, rest = combined.partition("|")
        base_type, _, destination = rest.partition("|")
    else:
        # Split form (T-0862): source + that source's ship field + that pair's destination.
        source = str(params.get("source", ""))
        base_type = str(params.get(_domna_ship_key(source), ""))
        destination = str(params.get(_domna_dest_key(source, base_type), ""))
    grid = _domna_grid(state, registry)
    source_system = state.systems.get(source)
    legal = (
        source_system is not None
        and source_system.space_units.get(pid, {}).get(base_type, 0) > 0
        and is_space_unit(base_type)
        and destination != source
        and destination in board_graph.board_positions(state)
        and _domna_destination_ok(state, grid, pid, destination)
        and board_graph.are_adjacent_for_player(state, grid, pid, source, destination)
    )
    if not legal:
        raise ValueError(
            "Choose 1 of your ships and an adjacent system that does not contain another "
            "player's ships ('source')."
        )
    unit_ops.transfer_units(
        state, state.systems[source], "space",
        board_graph.ensure_system(state, destination), "space",
        pid, base_type, 1, unit_ops.UnitCause.MOVED,
    )


_register_timed(
    (_DOMNA,), _TURN_END, _domna, _domna_inputs,
    text=(
        "Fractal Gate: You may exhaust this card at the end of your turn to remove 1 of your "
        "ships from the game board and place that unit in an adjacent system that does not "
        "contain another player’s ships."
    ),
    variant=_DS_VARIANT,
)


# --- Mystic Library (Prism) ---------------------------------------------------------------------

_PRISM = "prism"


def _prism_pairs(
    state: GameState, registry: StaticDataRegistry, pid: str
) -> dict[str, list[str]]:
    """``{owned technology: legal gains}``: non-faction, non-unit-upgrade on both sides and the
    same number of prerequisites (R60 60.7 user decision; prerequisites need not be met).

    The gains come from the player's technology pool (``technology.tech_pool``, which already
    excludes purged technologies and the generic upgrade a faction technology replaces);
    owned, faction and unit-upgrade technologies never appear. Valefar Assimilator tokens and
    the technologies they copy are skipped on the purge side, as in Radical Advancement.
    """
    player = state.players[pid]
    owned = set(player.technologies)
    skip = {*technology.ASSIMILATORS, *player.assimilated.values()}
    gains_by_count: dict[int, list[str]] = {}
    for tech in technology.tech_pool(state, registry, pid).values():
        if (
            tech.id in owned
            or tech.faction
            or technology.is_unit_upgrade(registry, tech.id)
            or technology.is_superseded_technology(tech.id)
        ):
            continue
        count = sum(technology.prerequisites(tech).values())
        gains_by_count.setdefault(count, []).append(tech.id)
    pairs: dict[str, list[str]] = {}
    for old_id in player.technologies:
        if old_id in skip:
            continue
        old = registry.technologies.get(old_id)
        if old is None or old.faction or technology.is_unit_upgrade(registry, old_id):
            continue
        gains = gains_by_count.get(sum(technology.prerequisites(old).values()), [])
        if gains:
            pairs[old_id] = sorted(gains)
    return pairs


def _prism_tech_option(registry: StaticDataRegistry, tech_id: str) -> dict[str, Any]:
    tech = registry.technologies.get(tech_id)
    return oi.option(tech_id, (tech.name if tech is not None else None) or tech_id,
                     ref=("tech", tech_id))


def _prism_inputs(state: GameState, registry: StaticDataRegistry, pid: str, _p: str) -> Inputs:
    """Purge first, then the gain that matches it (the Radical Advancement dependent-field
    pattern): each ``gained_<purged>`` field applies only when that technology is picked, and
    both fields are technology choices, so the UI picks them in the technology tree."""
    pairs = _prism_pairs(state, registry, pid)
    fields: Inputs = [
        oi.choice(
            "purged", "Technology to purge",
            [_prism_tech_option(registry, tech_id) for tech_id in pairs],
            always=True,
        )
    ]
    fields += [
        oi.choice(
            f"gained_{old_id}", "Technology to gain",
            [_prism_tech_option(registry, tech_id) for tech_id in gains],
            always=True, when=oi.when_in("purged", old_id),
        )
        for old_id, gains in pairs.items()
    ]
    return fields


def _prism(
    state: GameState, registry: StaticDataRegistry, pid: str, _planet: str, params: Params
) -> None:
    """Mystic Library: purge a non-faction, non-unit upgrade technology you own and gain a
    technology with the same number of prerequisites (any colour, prerequisites ignored)."""
    purged = str(params.get("purged", ""))
    gained = str(params.get(f"gained_{purged}", ""))
    if gained not in _prism_pairs(state, registry, pid).get(purged, []):
        raise ValueError(
            "Purge a non-faction, non-unit upgrade technology you own and gain a technology "
            "with the same number of prerequisites ('purged')."
        )
    technology.purge_technology(state, pid, purged)
    technology.grant_technology(state, pid, gained)


_register_timed(
    (_PRISM,), _TURN_END, _prism, _prism_inputs,
    text=(
        "Mystic Library: You may exhaust this card at the end of your turn and purge a "
        "non-faction, non-unit upgrade technology you own to gain 1 technology with the same "
        "number of prerequisites."
    ),
    variant=_DS_VARIANT,
)


# --- Council Black Site (Tarrock) ----------------------------------------------------------------

_TARROCK = "tarrock"


def _tarrock_outcome_label(
    state: GameState, registry: StaticDataRegistry, outcome: str
) -> str:
    """Offer label of one agenda outcome: For/Against, the elected player, planet or other."""
    if outcome in ("for", "against"):
        return outcome.capitalize()
    if outcome in state.players:
        return card_labels.describe_player(state, registry, outcome)
    planet = registry.planets.get(outcome)
    return planet.name if planet is not None else outcome


def _tarrock_condition(state: GameState, player_id: str, _ctx: Mapping[str, Any]) -> bool:
    """Tarrock controller, card ready, and the revealed agenda has outcomes to predict."""
    registry = bound_registry()
    if registry is None or not legendary_planets.is_ready(state, player_id, _TARROCK):
        return False
    agenda = state.agenda
    return (
        agenda is not None
        and not agenda.unresolvable
        and bool(agenda.outcomes)
        and player_id not in agenda.tarrock_predictions
    )


def _tarrock_inputs(
    state: GameState, registry: StaticDataRegistry, _decider: str, _ctx: Mapping[str, Any]
) -> Inputs:
    agenda = state.agenda
    outcomes = list(agenda.outcomes) if agenda is not None else []
    return [
        oi.choice(
            "outcome", "Predicted outcome",
            [
                oi.option(
                    outcome, _tarrock_outcome_label(state, registry, outcome),
                    ref=(
                        None if outcome in state.players
                        else ("planet", outcome) if outcome in registry.planets
                        else None
                    ),
                )
                for outcome in outcomes
            ],
        )
    ]


@on_event(
    GameEvent.AGENDA_REVEALED,
    Moment.AFTER,
    _src(_TARROCK),
    optional=True,
    condition=_tarrock_condition,
    covers=f"planets:{_TARROCK}",
    label="Council Black Site: predict the outcome of the agenda",
    inputs=_tarrock_inputs,
    variant=_DS_VARIANT,
)
def tarrock(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    """Council Black Site: After an agenda is revealed, you may exhaust this card to predict
    aloud an outcome of that agenda. If your prediction is correct, draw 1 secret objective.

    The prediction is stored on the agenda state (``tarrock_predictions``, public in the
    Activity feed); ``agenda_phase._resolve`` pays it out when the outcome matches, and a
    discarded agenda draws nothing (R60 60.7 user decisions).
    """
    registry = bound_registry()
    if registry is None or not legendary_planets.is_ready(state, player_id, _TARROCK):
        raise ValueError(f"{_TARROCK}: the legendary planet ability card is not ready.")
    agenda = state.agenda
    outcome = str((ctx.get("params") or {}).get("outcome", ""))
    if agenda is None or outcome not in agenda.outcomes:
        raise ValueError("Predict one of the possible outcomes of this agenda ('outcome').")
    agenda.tarrock_predictions[player_id] = outcome
    exhaust.exhaust_legendary(state, player_id, _TARROCK)


# Tarrock over-the-limit return (R_objective_cards:48): the payout in ``agenda_phase._resolve``
# draws with ``draw_to_hand`` and schedules the marker effect; this mandatory offer on the
# AFTER pass is the shared Search Warrant return (``hooks.agendas_directives``: the player
# chooses which unscored secret objective - a hand one or the drawn one - returns to the
# shuffled deck).
on_event(
    GameEvent.AGENDA_OUTCOME_RESOLVED,
    Moment.AFTER,
    HookSource(SOURCE_EFFECT, TARROCK_RETURN_KEY),
    covers=f"planets:{_TARROCK}",
    decide=True,
    inputs=_directives._return_inputs,  # noqa: SLF001 (shared over-the-limit form)
    label="Council Black Site: return a secret objective over the limit",
    variant=_DS_VARIANT,
)(_directives._return_excess(_TARROCK))  # noqa: SLF001 (shared over-the-limit step)

"""Efekty „ACTION:” reliktów (RULES.md 59).

Zakres: Codex, Dynamis Core, Book of Latvinia, Circlet of the Void, Nano-Forge,
Stellar Converter, The Silver Flame.

Relikt z akcją jest zagrywany jako akcja komponentu (``core/relic_cards.py``) i - w odróżnieniu od
karty akcji - zostaje przed graczem: wyczerpuje się albo jest purge'owany przez własny efekt.
Legalne cele liczy silnik (te same listy widzi formularz i walidacja); gracz decyduje sam.
Teksty w docstringach to dosłowne cytaty z ``assets/data/relics``; przypadki brzegowe:
``docs/rules_tirules/C_relics.md``. Zmiany stanu tylko przez punkty centralne (RULES.md 43.1a).
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping
from typing import Any

from src.core import (
    ability_notes,
    board_graph,
    card_draw,
    control,
    custodians,
    destruction,
    economy,
    exhaust,
    exploration,
    exploration_frontier,
    faction_tokens,
    fracture,
    leaders,
    objectives,
    payment,
    relic_actions,
    relics,
    spend_forms,
    strategy_phase,
    technology,
    tile_swap,
    triggers,
    unit_ops,
    variants,
)
from src.core import offer_inputs as oi
from src.core.components import ComponentCategory
from src.core.dice import DIE_SIDES, next_rng, record_table_roll
from src.core.fleet_pool import unit_name
from src.core.game_events import GameEvent, Moment
from src.core.game_state import GameState, SystemState
from src.core.hooks import card_labels
from src.core.hooks import card_targets_economy as targets
from src.core.hooks.card_helpers import controlled
from src.core.invasion_common import GROUND_FORCES
from src.core.legendary_planets import MECATOL_PLANETS
from src.core.planet_stats import is_legendary, is_space_station, planet_stats
from src.core.registry import StaticDataRegistry
from src.core.relic_actions import blocker
from src.core.rules_hooks import (
    POINT_TRANSACTION_TRADABLE_RELICS,
    SOURCE_RELIC,
    HookKind,
    HookSource,
    on_event,
    register,
    register_effect,
    register_effect_inputs,
)
from src.core.state_grid import grid_from_state
from src.core.strategy_cards.common import (
    STRUCTURE_LIMIT_PER_PLANET,
    place_structure,
    placeable_structures,
    structure_problem,
)
from src.core.system_planets import board_planets
from src.core.unit_ops import UnitCause

_CODEX_MAX = 3  # „up to 3 action cards”
_SILVER_FLAME_WIN = 10  # „if the result is a 10” (0 na d10 = 10)
_CODEX_SOURCE = variants.required_entry_source("absol_codex")
_DYNAMIS_SOURCE = variants.required_entry_source("absol_dynamiscore")
_JR_SOURCE = variants.required_entry_source("absol_jr")
_TEARS_SOURCE = variants.required_entry_source("absol_prophetstears")
_TEARS_MAX = 2  # The Prophet's Tears PAX ACTION: "Research 2 technologies"
_DYNAMIS_MAX = 10  # "max 10 trade goods"


def _text(params: Mapping[str, Any], key: str, message: str) -> str:
    value = params.get(key)
    if not isinstance(value, str):
        raise ValueError(message)
    return value


def _src(relic_id: str) -> HookSource:
    return HookSource(SOURCE_RELIC, relic_id)


def _system_with_planet(
    state: GameState, registry: StaticDataRegistry, planet: str
) -> SystemState:
    """System, w którym leży planeta (także niczyja i bez jednostek); ``ValueError`` bez niej."""
    for position, on_board in board_planets(state, registry):
        if on_board == planet:
            return board_graph.ensure_system(state, position)
    raise ValueError(f"Planet {planet} is not on the board.")


def _ready_blocker(state: GameState, player_id: str, relic_id: str, name: str) -> str | None:
    """Wspólny warunek reliktów „Exhaust this card”: relikt jest gotowy."""
    if not relics.is_ready(state, player_id, relic_id):
        return f"{name} is exhausted."
    return None


# --- The Codex -------------------------------------------------------------------------------


@register_effect_inputs("relics:codex")
def codex_inputs(
    state: GameState, registry: StaticDataRegistry, player_id: str
) -> list[dict[str, Any]]:
    """Karty akcji ze stosu odrzuconych (jawny stos; kopie tej samej karty liczone osobno).

    Pusta talia: stos odrzuconych jest już (ruling) nową talią - nie ma czego brać.
    """
    del player_id
    discard = state.decks.action_card_discard if state.decks.action_card_deck else []
    totals = Counter(discard)
    seen: Counter[str] = Counter()
    options = []
    for card_id in discard:
        seen[card_id] += 1
        card = registry.catalog.get(ComponentCategory.ACTION_CARD, card_id)
        name = (card.name if card is not None else None) or card_id
        label = f"{name} (copy {seen[card_id]})" if totals[card_id] > 1 else name
        options.append(oi.option(card_id, label, option_id=f"{card_id}#{seen[card_id]}"))
    return [
        oi.multi(
            "cards", "Action cards to take from the discard pile", options,
            0, min(_CODEX_MAX, len(options)), "Up to 3 cards; the pile is public.",
        )
    ]


@register_effect("relics:codex")
def codex(
    state: GameState, registry: StaticDataRegistry, player_id: str, params: Mapping[str, Any]
) -> None:
    """The Codex: ACTION: Purge this card to take up to 3 action cards of your choice from the
    action card discard pile.
    """
    wanted = list(params.get("cards", []))
    card_draw.reshuffle_action_deck_if_empty(state)  # C_relics: pusty stos tasuje się od razu
    available = Counter(state.decks.action_card_discard)
    for card_id, count in Counter(wanted).items():
        if count > available[card_id]:
            card = registry.catalog.get(ComponentCategory.ACTION_CARD, card_id)
            raise ValueError(
                f"{(card.name if card is not None else None) or card_id} is not in the action "
                f"card discard pile (or you selected more copies than the pile holds)."
            )
    if len(wanted) > _CODEX_MAX:
        raise ValueError(f"Take at most {_CODEX_MAX} action cards.")
    for card_id in wanted:
        card_draw.take_from_discard(state, player_id, card_id)
    relics.purge_relic(state, player_id, "codex")


# PAX The Codex keeps the official ACTION and adds the end-of-turn exchange. The official effect
# is off under PAX text (no ``inherit_official``), so both registrations repeat for the Absol
# source (R67.8).
register_effect("relics:codex", variant=_CODEX_SOURCE)(codex)
register_effect_inputs("relics:codex", variant=_CODEX_SOURCE)(codex_inputs)


def _action_card_name(registry: StaticDataRegistry, card_id: str) -> str:
    card = registry.catalog.get(ComponentCategory.ACTION_CARD, card_id)
    name = getattr(card, "name", None) if card is not None else None
    return str(name) if name else card_id


def _codex_end_can_use(state: GameState, player_id: str) -> bool:
    return (
        relics.is_ready(state, player_id, "codex")
        and bool(state.players[player_id].private.action_cards)
        and bool(state.decks.action_card_deck or state.decks.action_card_discard)
    )


def codex_end_inputs(
    state: GameState, registry: StaticDataRegistry, decider: str, _ctx: Mapping[str, Any]
) -> list[dict[str, Any]]:
    """Up to 3 action cards from the owner's hand to discard and redraw."""
    hand = list(state.players[decider].private.action_cards)
    seen: set[str] = set()
    options = []
    for card_id in hand:
        if card_id in seen:
            continue
        seen.add(card_id)
        options.append(oi.option(card_id, _action_card_name(registry, card_id)))
    return [
        oi.multi(
            "cards", "Action cards to discard (and draw as many)", options, 0,
            min(_CODEX_MAX, len(options)), "Up to 3 action cards from your hand.",
        )
    ]


@on_event(
    GameEvent.TURN,
    Moment.END,
    _src("codex"),
    optional=True,
    condition=lambda s, pid, ctx: (
        ctx.get("player") == pid and _codex_end_can_use(s, pid)
    ),
    covers="relics:codex",
    label="The Codex: exhaust to discard up to 3 action cards and draw as many",
    inputs=codex_end_inputs,
    variant=_CODEX_SOURCE,
)
def codex_end_of_turn(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    """The Codex (PAX): at the end of your turn, exhaust to swap up to 3 action cards."""
    if not relics.is_ready(state, player_id, "codex"):
        raise ValueError("The Codex is exhausted.")
    cards = list(ctx.get("params", {}).get("cards", []))
    if len(cards) > _CODEX_MAX:
        raise ValueError(f"Discard at most {_CODEX_MAX} action cards.")
    exhaust.exhaust_relic(state, player_id, "codex")
    if not cards:
        return
    card_draw.discard_chosen_action_cards(state, player_id, cards)
    card_draw.draw_action_cards(state, player_id, len(cards))


# --- Dynamis Core ----------------------------------------------------------------------------


@register_effect("relics:dynamiscore")
def dynamis_core(
    state: GameState, registry: StaticDataRegistry, player_id: str, params: Mapping[str, Any]
) -> None:
    """Dynamis Core: ACTION: Gain trade goods equal to your commodity value, then purge this
    card.

    The commodity value is read BEFORE the purge (including the card's +2); after the purge any
    excess commodities return to the supply (``on_lost``, C_relics).
    """
    del registry, params
    economy.gain_trade_goods(state, player_id, economy.commodity_value(state, player_id))
    relics.purge_relic(state, player_id, "dynamiscore")


@register_effect("relics:dynamiscore", variant=_DYNAMIS_SOURCE)
def dynamis_core_pax(
    state: GameState, registry: StaticDataRegistry, player_id: str, params: Mapping[str, Any]
) -> None:
    """Dynamis Core (PAX): ACTION: purge to gain TG equal to DOUBLE the PRINTED commodity value
    (max 10).

    "Printed" = the faction sheet base, without the card's own +2 or any other modifier; the
    amount is read from the card text (docs/PAX_COVERAGE.md), not hardcoded per faction.
    """
    del registry, params
    printed = state.players[player_id].commodity_value
    amount = min(_DYNAMIS_MAX, 2 * printed)
    economy.gain_trade_goods(state, player_id, amount)
    relics.purge_relic(state, player_id, "dynamiscore")


# --- Book of Latvinia ------------------------------------------------------------------------


def _all_specialties(state: GameState, registry: StaticDataRegistry, player_id: str) -> bool:
    """Czy gracz kontroluje planety ze WSZYSTKIMI czterema typami specjalności technologii."""
    found: set[str] = set()
    for planet in controlled(state, player_id):
        stats = planet_stats(state, registry, planet)
        if stats is not None:
            found.update(s.upper() for s in stats.tech_specialties)
    return set(technology.COLORS) <= found


@register_effect("relics:bookoflatvinia")
def book_of_latvinia(
    state: GameState, registry: StaticDataRegistry, player_id: str, params: Mapping[str, Any]
) -> None:
    """Book of Latvinia: ACTION: Purge this card; if you control planets that have all 4 types of
    technology specialties, gain 1 victory point. Otherwise, gain the speaker token.

    Obowiązkowe: przy wszystkich czterech typach gracz MUSI wziąć punkt (nie może wybrać mówcy).
    """
    del params
    relics.purge_relic(state, player_id, "bookoflatvinia")
    if _all_specialties(state, registry, player_id):
        objectives.award_points(state, player_id, 1, source="relics:bookoflatvinia")
    else:
        strategy_phase.set_speaker(state, player_id)


# --- Circlet of the Void ---------------------------------------------------------------------


def _circlet_positions(state: GameState, player_id: str) -> list[str]:
    """Systemy z żetonem frontier bez statków INNYCH graczy (jednostki neutralne nie liczą się)."""
    result: list[str] = []
    for position, system in state.systems.items():
        if not system.frontier_token:
            continue
        foreign = any(
            owner != player_id and owner in state.players and any(n > 0 for n in units.values())
            for owner, units in system.space_units.items()
        )
        if not foreign:
            result.append(position)
    return result


@blocker("circletofthevoid")
def _circlet_blocker(state: GameState, registry: StaticDataRegistry, player_id: str) -> str | None:
    del registry
    return _ready_blocker(state, player_id, "circletofthevoid", "Circlet of the Void")


@register_effect_inputs("relics:circletofthevoid")
def circlet_inputs(
    state: GameState, registry: StaticDataRegistry, player_id: str
) -> list[dict[str, Any]]:
    """Frontier w systemie bez cudzych statków."""
    return [
        oi.choice(
            "position", "Frontier token to explore",
            [
                oi.option(pos, card_labels.describe_system(state, registry, pos))
                for pos in _circlet_positions(state, player_id)
            ],
        )
    ]


@register_effect("relics:circletofthevoid")
def circlet_of_the_void(
    state: GameState, registry: StaticDataRegistry, player_id: str, params: Mapping[str, Any]
) -> None:
    """Circlet of the Void: ACTION: Exhaust this card to explore a frontier token in a system that
    does not contain any other players' ships.
    """
    position = _text(params, "position", "Choose a system with a frontier token.")
    if position not in _circlet_positions(state, player_id):
        raise ValueError("Choose a frontier token in a system without other players' ships.")
    exhaust.exhaust_relic(state, player_id, "circletofthevoid")
    exploration_frontier.start_frontier(state, registry, player_id, position)


# --- Nano-Forge ------------------------------------------------------------------------------


def nanoforge_planets(state: GameState, registry: StaticDataRegistry, player_id: str) -> list[str]:
    """Own non-legendary, non-home planets a card can be attached to."""
    homes = targets.home_planet_ids(state, registry)
    return [
        planet
        for planet in controlled(state, player_id)
        if planet not in homes
        and not is_space_station(registry, planet)  # R_space_stations notes/10
        and not is_legendary(state, registry, planet)
    ]


@register_effect_inputs("relics:nanoforge")
def nanoforge_inputs(
    state: GameState, registry: StaticDataRegistry, player_id: str
) -> list[dict[str, Any]]:
    """Planeta, do której przyczepiasz kartę (+2/+2 i legenda)."""
    return [
        oi.choice(
            "planet", "Planet to attach Nano-Forge to",
            [
                oi.option(
                    planet,
                    card_labels.describe_planet(
                        state, registry, planet, effect="+2 resources, +2 influence, legendary"
                    ),
                )
                for planet in nanoforge_planets(state, registry, player_id)
            ],
        )
    ]


@register_effect("relics:nanoforge")
def nano_forge(
    state: GameState, registry: StaticDataRegistry, player_id: str, params: Mapping[str, Any]
) -> None:
    """Nano-Forge: ACTION: Attach this card to a non-legendary, non-home planet you control, its
    resource and influence values are increased by 2 and it is a legendary planet. This action
    cannot be performed once attached.

    Karta schodzi z reliktów gracza i zostaje przy planecie (``planet_attachments``) niezależnie
    od zmiany kontroli; wartości i legendarność liczy ``planet_stats`` z attachmentu ``nanoforge``.
    """
    planet = _text(params, "planet", "Choose 1 non-legendary, non-home planet you control.")
    if planet not in nanoforge_planets(state, registry, player_id):
        raise ValueError("Choose 1 non-legendary, non-home planet you control ('planet').")
    relics.detach(state, player_id, "nanoforge")
    exploration.attach_to_planet(state, planet, "nanoforge")


# --- Stellar Converter -----------------------------------------------------------------------


def _converter_planets(
    state: GameState, registry: StaticDataRegistry, player_id: str
) -> list[tuple[str, str]]:
    """Planety do zniszczenia jako ``(planeta, pozycja systemu)``.

    Non-home, nielegendarne, nie Mecatol Rex, w systemie SĄSIEDNIM do systemu z jednostką gracza
    z BOMBARDMENT (jednostka i planeta nie mogą być w tym samym systemie), nie własne planety.
    """
    sources = {s.position for s in targets.bombardment_systems(state, registry, player_id)}
    if not sources:
        return []
    # Adjacency over the WHOLE board: ``grid_from_state`` only knows systems with a state entry,
    # so an untouched system (no units, no tokens) would never be adjacent. The bound map grid
    # covers every tile; the state grid adds state-only links (wormhole tokens, Fracture portals).
    # R_adjacency: a unit is not adjacent to the system it is in, so a source never reaches its
    # own system (unless ANOTHER source is adjacent to it).
    state_grid = grid_from_state(state, registry)
    near: set[str] = set()
    for src in sources:
        reach = set(board_graph.adjacent_positions(src))
        if src in state_grid.positions:
            reach |= state_grid.neighbors(src)
        near |= reach - {src}
    homes = targets.home_planet_ids(state, registry)
    result: list[tuple[str, str]] = []
    # Cała plansza: planeta bez jednostek (system bez wpisu w stanie) też jest celem.
    for position, planet in board_planets(state, registry):
        # "other than Mecatol Rex": by planet id - a Mecatol system without a state entry is not
        # recognised by ``custodians.is_mecatol_position``.
        if (
            planet in MECATOL_PLANETS
            or custodians.is_mecatol_position(state, position)
            or position not in near
        ):
            continue
        system = state.systems.get(position)
        owner = system.planet_owners.get(planet) if system is not None else None
        if planet in homes or is_legendary(state, registry, planet) or owner == player_id:
            continue
        result.append((planet, position))
    return result


@register_effect_inputs("relics:stellarconverter")
def stellar_converter_inputs(
    state: GameState, registry: StaticDataRegistry, player_id: str
) -> list[dict[str, Any]]:
    """Planety do zniszczenia (z kontrolerem w opisie)."""
    options = []
    for planet, _position in _converter_planets(state, registry, player_id):
        system = _system_with_planet(state, registry, planet)
        owner = system.planet_owners.get(planet)
        effect = (
            f"destroyed (controlled by {card_labels.describe_player(state, registry, owner)})"
            if owner in state.players
            else "destroyed"
        )
        options.append(
            oi.option(planet, card_labels.describe_planet(state, registry, planet, effect=effect))
        )
    return [oi.choice("planet", "Planet to destroy", options)]


@register_effect("relics:stellarconverter")
def stellar_converter(
    state: GameState, registry: StaticDataRegistry, player_id: str, params: Mapping[str, Any]
) -> None:
    """Stellar Converter: ACTION: Choose 1 non-home, non-legendary planet other than Mecatol Rex in
    a system that is adjacent to 1 or more of your units that have BOMBARDMENT, destroy all units on
    that planet and purge its attachments and its planet card. Then, place the destroyed planet
    token on that planet and purge this card.

    Zniszczone jednostki giną (UNIT_DESTROYED), planeta traci kontrolera i wychodzi z gry
    (``SystemState.destroyed_planets``): system bez innych planet liczy się jako bez planet.
    """
    planet = _text(params, "planet", "Choose 1 planet to destroy.")
    if planet not in {p for p, _pos in _converter_planets(state, registry, player_id)}:
        raise ValueError(
            "Choose a non-home, non-legendary planet (not Mecatol Rex) in a system adjacent to "
            "your unit with BOMBARDMENT ('planet')."
        )
    destroy_planet(state, registry, planet)
    relics.purge_relic(state, player_id, "stellarconverter")


def destroy_planet(state: GameState, registry: StaticDataRegistry, planet: str) -> None:
    """The Stellar Converter destruction step: every unit on the planet is destroyed, the planet
    loses its controller and leaves the game with its attachments and legendary ability card.

    The legendary ability card is not a separate object (``core/legendary_planets``): it exists
    with the planet's controller, so losing control while the planet leaves the game purges it.

    X-89's "half are not destroyed" does not apply here: this one effect removes the planet, so
    no survivor could stay. ``destruction.destroy`` is told so via ``planet_removed`` (site
    metadata) and never opens the offer. Every unit goes through ``unit_ops.remove_units``
    (ground forces through the point) before ``clear_planet`` cleans the empty entries.
    """
    system = _system_with_planet(state, registry, planet)
    for owner, units in list(system.planet_units.get(planet, {}).items()):
        ground = {
            base_type: count
            for base_type, count in units.items()
            if count > 0 and base_type in GROUND_FORCES
        }
        if ground:
            destruction.destroy(
                state, system.position, planet, owner, ground, planet_removed=True
            )
        for base_type, count in list(units.items()):
            if count > 0 and base_type not in GROUND_FORCES:
                unit_ops.remove_units(
                    state, system, planet, owner, base_type, count, UnitCause.DESTROYED
                )
    unit_ops.clear_planet(system, planet)
    control.set_planet_control(state, system.position, planet, None, registry)
    exploration.purge_planet_attachments(state, planet)
    faction_tokens.clear_zone(state, system.position, planet)  # sleeper wraca (RULES.md 61.6)
    system.destroyed_planets = [*system.destroyed_planets, planet]


# --- The Silver Flame ------------------------------------------------------------------------


@register(
    POINT_TRANSACTION_TRADABLE_RELICS, HookSource(SOURCE_RELIC, "thesilverflame"), HookKind.FORBID,
    covers="relics:thesilverflame",
)
def silver_flame_tradable(state: GameState, player_id: str, _ctx: Mapping[str, Any]) -> set[str]:
    """„The Silver Flame may be exchanged as part of a transaction” - bez Black Market Dealings."""
    return {"thesilverflame"} if "thesilverflame" in state.players[player_id].relics else set()


@register_effect("relics:thesilverflame")
def the_silver_flame(
    state: GameState, registry: StaticDataRegistry, player_id: str, params: Mapping[str, Any]
) -> None:
    """The Silver Flame: ACTION: Roll 1 die and purge this card; if the result is a 10, gain 1
    victory point. Otherwise, purge your home system and all units in it; you cannot score public
    objectives. Put The Fracture into play if it is not already.

    Rzut jest fizyczną kością w UI (``record_table_roll``); wynik liczy silnik (0 na d10 = 10).
    „Purge home system": jednostki znikają, planety wychodzą z gry i tracą kontrolera, więc gracz
    nie spełnia warunku celów publicznych (kontrola wszystkich planet domowych).
    """
    del params
    player = state.players[player_id]
    result = next_rng(state).randint(1, DIE_SIDES)
    won = result == _SILVER_FLAME_WIN
    record_table_roll(
        state, player_id, "relic", "The Silver Flame", [result], hit_values=[_SILVER_FLAME_WIN],
        summary=(
            "A 10! The Silver Flame grants 1 victory point."
            if won
            else "The Silver Flame consumes your home system."
        ),
    )
    ability_notes.note(
        state, player_id, "relics:thesilverflame", f"rolled {result}",
        position=player.home_position,
    )
    relics.purge_relic(state, player_id, "thesilverflame")
    if won:
        objectives.award_points(state, player_id, 1, source="relics:thesilverflame")
    home = None if won else player.home_position
    if home is not None and home in state.systems:
        # R_purge 1: the home system tile itself leaves the game, with all units in it.
        tile_swap.purge_tile(state, registry, home)
    grid = grid_from_state(state, registry)
    fracture.put_into_play(state, registry, grid, player_id)


# --- JR-XS455-O ------------------------------------------------------------------------------

_TITAN = "titanprototype"
_TITAN_COST = 3  # „spend 3 resources”
_DECLINE = "none"
_PLACEMENT = "placement"

# "JR-XS455-O is an agent" (C_relics jrxs455o 1): Ssruu may copy it (1.2, RULES.md 62.22).
relic_actions.declare_agent_relic(_TITAN)


@blocker(_TITAN)
def _titan_blocker(state: GameState, registry: StaticDataRegistry, player_id: str) -> str | None:
    proxy = relic_actions.relic_proxy(state, player_id, _TITAN)
    if proxy is not None:  # another player's JR-XS455-O copied: the proxy must be ready
        if not leaders.is_ready(state, registry, player_id, proxy):
            leader = registry.leaders.get(proxy)
            return f"{leader.name if leader is not None else proxy} is exhausted."
        return None
    return _ready_blocker(state, player_id, _TITAN, "JR-XS455-O")


@register_effect_inputs("relics:titanprototype")
def titan_prototype_inputs(
    state: GameState, registry: StaticDataRegistry, player_id: str
) -> list[dict[str, Any]]:
    """Player, then ONLY that player's answer (structure on their planet - map - or decline) and,
    unless they decline, their payment of 3 resources (``when``: one field set per player).

    ⚠ ZAŁOŻENIE (decyzja użytkownika 2026-11-28, RULES.md 59): decyzję wskazanego gracza podaje
    formularz; silnik waliduje, że płatność i planeta należą do wskazanego gracza.
    """
    del player_id
    players = [
        oi.option(pid, card_labels.describe_player(state, registry, pid)) for pid in state.players
    ]
    inputs = [oi.choice("player", "Player who is offered the structure", players)]
    for pid in state.players:
        placements = [oi.option(_DECLINE, "Decline - that player gains 1 trade good")]
        for planet, structures in placeable_structures(state, pid).items():
            for structure in structures:
                placements.append(oi.option(
                    f"{pid}|{planet}|{structure}",
                    f"{unit_name(state, registry, pid, structure)} on "
                    f"{card_labels.planet_name(registry, planet)}",
                    meta=oi.unit_at(state, pid, structure, planet=planet),
                ))
        answer = f"{_PLACEMENT}_{pid}"
        inputs.append(oi.choice(answer, "Their answer", placements,
                                when=oi.when_in("player", pid)))
        ready = payment.ready_planet_values(state, registry, pid, "resources")
        planets = [
            oi.option(planet, f"{card_labels.planet_name(registry, planet)} ({value})")
            for planet, value in ready.items()
        ]
        paid = oi.multi(f"planets_{pid}", "Planets they exhaust (3 resources)", planets, 0,
                        len(planets), when=oi.when_not_in(answer, _DECLINE))
        inputs.append(oi.as_payment(
            paid, ready, "resources", _TITAN_COST, f"trade_goods_{pid}",
            trade_good_value=payment.trade_good_value(state, pid),
            payer=pid, payer_key="player",
        ))
        inputs.append(oi.number(f"trade_goods_{pid}", "Trade goods they spend", 0,
                                economy.spendable_trade_goods(state, pid),
                                when=oi.when_not_in(answer, _DECLINE)))
    return inputs


def _titan_answer(params: Mapping[str, Any], target: str) -> tuple[Any, dict[str, Any]]:
    """The chosen player's answer and payment: per-player keys of the form
    (``placement_<pid>``, ``planets_<pid>``, ``trade_goods_<pid>``) or the plain keys."""
    key = f"{_PLACEMENT}_{target}"
    if key in params:
        return params[key], {
            "planets": params.get(f"planets_{target}", []),
            "trade_goods": params.get(f"trade_goods_{target}", 0),
        }
    return params.get(_PLACEMENT), {
        "planets": params.get("planets", []), "trade_goods": params.get("trade_goods", 0),
    }


@register_effect("relics:titanprototype")
def jr_xs455_o(
    state: GameState, registry: StaticDataRegistry, player_id: str, params: Mapping[str, Any]
) -> None:
    """JR-XS455-O: ACTION: Exhaust this agent and choose a player, that player may spend 3
    resources to place a structure on a planet they control. If they do not, they gain 1 trade
    good.

    Agent: wyczerpanie to wyczerpanie reliktu (odświeża się w statusie, C_relics). Wskazany gracz
    (także sam właściciel) płaci 3 zasoby i stawia strukturę ALBO odmawia i bierze 1 TG.
    """
    target = _text(params, "player", "Choose a player.")
    if target not in state.players:
        raise ValueError("Choose a player at the table ('player').")
    raw_placement, paid_with = _titan_answer(params, target)
    if not isinstance(raw_placement, str) or not raw_placement:
        raise ValueError("Choose their answer.")
    placement = raw_placement
    with spend_forms.payer_scope(player_id, target, params):
        _exhaust_titan(state, player_id)
        if placement == _DECLINE:
            economy.gain_trade_goods(state, target, 1)
            return
        owner, planet, structure = placement.split("|")
        if owner != target or structure not in STRUCTURE_LIMIT_PER_PLANET:
            raise ValueError("The structure must be placed by the chosen player ('placement').")
        planets, trade_goods = payment.parse_payment(paid_with)
        paid = payment.validate_payment(state, registry, target, "resources", planets, trade_goods)
        if paid < _TITAN_COST:
            raise ValueError(f"Spend at least {_TITAN_COST} resources (chosen: {paid}).")
        place_structure(state, target, planet, structure)
        payment.apply_payment(state, target, planets, trade_goods)


def _exhaust_titan(state: GameState, player_id: str) -> None:
    """Exhaust JR-XS455-O: the relic, or the agent that copied it (Ssruu)."""
    # Another player's JR-XS455-O copied by Ssruu exhausts Ssruu, not the relic (C_relics
    # jrxs455o 1.2, RULES.md 62.22).
    proxy = relic_actions.relic_proxy(state, player_id, _TITAN)
    extra: dict[str, Any] = {}
    if proxy is not None:
        exhaust.exhaust_leader(state, player_id, proxy)
        extra["proxy"] = f"leaders:{proxy}"
    else:
        exhaust.exhaust_relic(state, player_id, _TITAN)
    # "JR-XS455-O is an agent" (C_relics): its exhaustion is an agent becoming exhausted
    # (Temporal Command Suite may ready it - jrxs455o 1.1, RULES.md 62.21).
    triggers.fire(
        state, GameEvent.COMPONENT_EXHAUSTED, Moment.AFTER, subject=player_id,
        ctx={"player": player_id, "component": f"relics:{_TITAN}", "agent": True, **extra},
    )


# --- JR-XS455-O (PAX: choose a planet, its controller answers) -------------------------------

_PAX_DECLINE = "decline"


def _pax_planet_owner(state: GameState, planet: str) -> str | None:
    return objectives.planet_owners(state).get(planet)


def _pax_structure_count(state: GameState, planet: str) -> int:
    """Structures on ``planet`` (all owners): PDS / space docks.

    The Plenary Orbital counts too (C_relics "JR-XS455-O": it is a structure and a space
    dock), even though it is not in ``STRUCTURE_LIMIT_PER_PLANET`` - it enters play only
    through its own DEPLOY.
    """
    kinds = set(STRUCTURE_LIMIT_PER_PLANET) | {"plenaryorbital"}
    total = 0
    for system in state.systems.values():
        units = system.planet_units.get(planet, {})
        for by_type in units.values():
            total += sum(int(by_type.get(kind, 0)) for kind in kinds)
    return total


def _pax_jr_planets(state: GameState) -> list[str]:
    return sorted(
        planet
        for planet, owner in objectives.planet_owners(state).items()
        if owner in state.players
    )


def _pax_jr_structures(
    state: GameState, registry: StaticDataRegistry, planet: str, controller: str
) -> list[str]:
    return [
        kind for kind in STRUCTURE_LIMIT_PER_PLANET
        if structure_problem(state, controller, planet, kind) is None
    ]


def _pax_jr_can_do(
    state: GameState, registry: StaticDataRegistry, planet: str, controller: str
) -> bool:
    """A planet is offered only when the controller can place a structure or has one to count."""
    return bool(_pax_jr_structures(state, registry, planet, controller)) or (
        _pax_structure_count(state, planet) > 0
    )


@blocker(_TITAN, variant=_JR_SOURCE)
def _titan_blocker_pax(
    state: GameState, registry: StaticDataRegistry, player_id: str
) -> str | None:
    """JR-XS455-O (PAX): the same readiness check (relic or its Ssruu proxy)."""
    return _titan_blocker(state, registry, player_id)


relic_actions.declare_agent_relic(_TITAN, variant=_JR_SOURCE)


@register_effect_inputs("relics:titanprototype", variant=_JR_SOURCE)
def titan_prototype_pax_inputs(
    state: GameState, registry: StaticDataRegistry, player_id: str
) -> list[dict[str, Any]]:
    """Planet, then its controller's answer (place a legal structure or decline).

    ⚠ ZAŁOŻENIE (mirrors the official relic, RULES.md 59): the controller's decision is provided
    in the form (local mode / table agreement); the engine validates the structure and planet.
    """
    del player_id
    planets = []
    answers = []
    for planet in _pax_jr_planets(state):
        controller = _pax_planet_owner(state, planet)
        if controller is None or not _pax_jr_can_do(state, registry, planet, controller):
            continue
        planets.append(
            oi.option(
                planet,
                f"{card_labels.planet_name(registry, planet)} "
                f"({card_labels.describe_player(state, registry, controller)})",
            )
        )
        options = [
            oi.option(
                _PAX_DECLINE,
                "Decline - gain 1 trade good per structure "
                f"({_pax_structure_count(state, planet)})",
            )
        ]
        for kind in _pax_jr_structures(state, registry, planet, controller):
            options.append(
                oi.option(
                    f"{kind}", f"Place {unit_name(state, registry, controller, kind)}"
                )
            )
        answers.append(
            oi.choice(
                f"answer_{planet}", "Their answer", options,
                when=oi.when_in("planet", planet),
            )
        )
    return [oi.choice("planet", "Planet", planets), *answers]


@register_effect("relics:titanprototype", variant=_JR_SOURCE)
def jr_xs455_o_pax(
    state: GameState, registry: StaticDataRegistry, player_id: str, params: Mapping[str, Any]
) -> None:
    """JR-XS455-O (PAX): ACTION: exhaust this agent and choose a planet; its controller may place
    a structure on it. If they do not, they gain 1 TG for each structure on that planet.
    """
    planet = _text(params, "planet", "Choose a planet.")
    controller = _pax_planet_owner(state, planet)
    if (
        controller is None
        or planet not in _pax_jr_planets(state)
        or not _pax_jr_can_do(state, registry, planet, controller)
    ):
        raise ValueError("Choose a planet where the controller can place or gain something.")
    answer = _text(params, f"answer_{planet}", "Choose that player's answer.")
    if answer != _PAX_DECLINE and answer not in STRUCTURE_LIMIT_PER_PLANET:
        raise ValueError("Choose a legal structure for that planet or decline.")
    _exhaust_titan(state, player_id)
    if answer == _PAX_DECLINE:
        tgs = _pax_structure_count(state, planet)
        if tgs:
            economy.gain_trade_goods(state, controller, tgs)
        return
    if answer not in _pax_jr_structures(state, registry, planet, controller):
        raise ValueError("That structure cannot be placed on the planet.")
    place_structure(state, controller, planet, answer)


# --- The Prophet's Tears (PAX: ACTION: research 2 technologies, then purge) -------------------


def _tears_skip_values(
    state: GameState, registry: StaticDataRegistry, player_id: str
) -> list[str]:
    """The central skip list for these researches (``technology.skip_choices``).

    Ready planet specialties, AI Development Algorithm and a returned infantry (Brother Omar).
    No relic skip: the card is purged before the research, so its own "ignore 1 prerequisite"
    is gone (C_relics "The Prophet's Tears", Absol FAQ).
    """
    return [value for value, _label in technology.skip_choices(state, registry, player_id)]


def _tears_techs(
    state: GameState, registry: StaticDataRegistry, player_id: str
) -> list[Any]:
    """Technologies the ACTION can research now - a normal research, prerequisites checked.

    ``technology.plan_with_skips`` is the central reader: it accepts a technology only when the
    player meets its prerequisites (optionally with a ready specialty planet, AIDA or a returned
    infantry).
    """
    owned = set(state.players[player_id].technologies)
    skips = _tears_skip_values(state, registry, player_id)
    return [
        tech
        for tech in technology.tech_pool(state, registry, player_id).values()
        if tech.id not in owned
        and technology.plan_with_skips(state, registry, player_id, tech.id, skips) is not None
    ]


def _tears_plans(
    state: GameState,
    registry: StaticDataRegistry,
    player_id: str,
    chosen: list[str],
) -> list[technology.ResearchPlan]:
    """Validate both researches together on a clone, purging first (the Absol FAQ order).

    Two researches in one ability may compete for the same ready planet; planning them one after
    another on a clone proves the pair is legal before the real state is touched.
    """
    sim = state.clone()
    relics.purge_relic(sim, player_id, "prophetstears")
    plans: list[technology.ResearchPlan] = []
    for tech_id in chosen:
        plan = technology.plan_with_skips(
            sim, registry, player_id, tech_id,
            _tears_skip_values(sim, registry, player_id),
        )
        if plan is None:
            tech = registry.technologies.get(tech_id)
            name = tech.name if tech is not None else tech_id
            raise ValueError(f"Prerequisites not met for {name}.")
        technology.apply_research(sim, player_id, plan, force=True)
        plans.append(plan)
    return plans


def _tears_after_first(
    state: GameState, registry: StaticDataRegistry, player_id: str, tech_id: str
) -> GameState | None:
    """The state after researching ``tech_id`` first (card purged, evolving clone); None if it
    cannot be researched at all."""
    sim = state.clone()
    relics.purge_relic(sim, player_id, "prophetstears")
    plan = technology.plan_with_skips(
        sim, registry, player_id, tech_id, _tears_skip_values(sim, registry, player_id)
    )
    if plan is None:
        return None
    technology.apply_research(sim, player_id, plan, force=True)
    return sim


_TEARS_PAIR_SEP = "+"  # option value: the pair in the order applied, e.g. "td+pi"


def _tears_pairs(
    state: GameState, registry: StaticDataRegistry, player_id: str
) -> list[tuple[str, str]]:
    """Every unordered PAIR of technologies the ACTION can research, offered in a legal order.

    The form offers whole pairs, never single technologies: two researches may compete for the
    same ready planet, and ORDER matters - the first technology may itself satisfy the second
    one's prerequisite (Transit Diodes, a yellow technology, pays for Predictive Intelligence).
    Both orders of each unordered pair are tried and the pair is offered in the order that
    resolves, so no pick can 422.
    """
    candidates = [tech.id for tech in _tears_techs(state, registry, player_id)]
    after: dict[str, GameState | None] = {}

    def sim(tech_id: str) -> GameState | None:
        if tech_id not in after:
            after[tech_id] = _tears_after_first(state, registry, player_id, tech_id)
        return after[tech_id]

    def resolves_after(first: str, second: str) -> bool:
        state_after = sim(first)
        if state_after is None:
            return False
        skips = _tears_skip_values(state_after, registry, player_id)
        return technology.plan_with_skips(
            state_after, registry, player_id, second, skips
        ) is not None

    pairs: list[tuple[str, str]] = []
    for index, first in enumerate(candidates):
        for second in candidates[index + 1:]:
            if resolves_after(first, second):
                pairs.append((first, second))
            elif resolves_after(second, first):
                pairs.append((second, first))
    return pairs


def _tears_pair_label(
    registry: StaticDataRegistry, first: str, second: str
) -> str:
    names = []
    for tech_id in (first, second):
        tech = registry.technologies.get(tech_id)
        names.append(tech.name if tech is not None else tech_id)
    return " + ".join(names)


@register_effect_inputs("relics:prophetstears", variant=_TEARS_SOURCE)
def prophetstears_pax_inputs(
    state: GameState, registry: StaticDataRegistry, player_id: str
) -> list[dict[str, Any]]:
    """Whole PAIRS of technologies to research (normal research: prerequisites apply)."""
    pairs = _tears_pairs(state, registry, player_id)
    if not pairs:
        return []  # "Research 2 technologies": no legal answer, so no offer
    return [
        oi.choice(
            "technologies", "Technologies to research",
            [
                oi.option(
                    f"{first}{_TEARS_PAIR_SEP}{second}",
                    _tears_pair_label(registry, first, second),
                )
                for first, second in pairs
            ],
            hint="Research both technologies; faction abilities cannot prevent it.",
        )
    ]


def _tears_chosen(params: Mapping[str, Any]) -> list[str]:
    """The pair as the API may send it: a ``"td+pi"`` string or a two-item list."""
    raw = params.get("technologies", [])
    if isinstance(raw, str):
        return [tech_id for tech_id in raw.split(_TEARS_PAIR_SEP) if tech_id]
    return list(raw)


@register_effect("relics:prophetstears", variant=_TEARS_SOURCE)
def prophetstears_pax(
    state: GameState, registry: StaticDataRegistry, player_id: str, params: Mapping[str, Any]
) -> None:
    """The Prophet's Tears (PAX): ACTION: research 2 technologies, then purge this card.

    The Absol FAQ purges the card BEFORE the research, so its "ignore 1 prerequisite or draw 1
    action card" clause does not apply to these two: both are normal researches through the
    central technology point (prerequisites checked, ``TECHNOLOGY_RESEARCH`` triggers fire).
    The card also overrides a faction ability that would replace research (Propagation,
    C_relics "The Prophet's Tears" [C]), hence ``force=True``. ``technologies`` accepts the
    form's ``"td+pi"`` string and a two-item list (tests, bots).
    """
    chosen = _tears_chosen(params)
    if len(chosen) != _TEARS_MAX:
        raise ValueError(f"Research exactly {_TEARS_MAX} technologies.")
    if len(set(chosen)) != len(chosen):
        raise ValueError("Choose 2 different technologies.")
    allowed = {tech.id for tech in _tears_techs(state, registry, player_id)}
    if any(tech_id not in allowed for tech_id in chosen):
        raise ValueError("Choose technologies you do not own and can research ('technologies').")
    plans = _tears_plans(state, registry, player_id, chosen)
    relics.purge_relic(state, player_id, "prophetstears")
    for plan in plans:
        technology.apply_research(state, player_id, plan, force=True)


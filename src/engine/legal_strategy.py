"""Warianty wyborów karty strategii: kroki primary i secondary (RULES.md 30, 65.4, 65.8).

Kandydaci z tego modułu trafiają do ``legal.legal_actions`` jako ``StrategyPrimaryStep`` /
``StrategySecondary``. PIERWSZY payload każdej listy jest tym samym bezpiecznym wyborem
domyślnym, który generator oferował wcześniej (R65.4: bez wydatków, bez badań, mówca
pierwszy, agendy na górę, aktywacja systemu domowego) - dalsze to warianty, z których wybiera
algorytm losowy albo przyszły algorytm.

Formaty payloadów pochodzą WYŁĄCZNIE z ``core/strategy_cards/*._on_step`` / ``_secondary``
(``parse_payment``, ``parse_pools``, ``check_distribution``, ``ready_planets_by_choice`` …), a
listy opcji z ``_options`` (prompt obserwacji). Moduł nie zna reguł: składa payloady z danych
``core/`` i przycina je do ``_MAX_CANDIDATES`` (deterministycznie, w stałej kolejności).
"""

from __future__ import annotations

from typing import Any

from src.core import fleet_pool, movement, strategic_action
from src.core import technology as technology_rules
from src.core.game_state import GameState
from src.core.planet_stats import influence_of, resources_of
from src.core.registry import StaticDataRegistry
from src.core.strategy_cards import (
    construction,
    diplomacy,
    imperial,
    leadership,
    politics,
    technology,
    trade,
    warfare,
)
from src.core.strategy_cards.base import CardContext
from src.engine.actions import EngineContext
from src.engine.legal_tactical import _spread
from src.engine.observation import Observation

POOLS: tuple[str, ...] = ("tactical", "fleet", "strategic")
_MAX_CANDIDATES = 60  # kandydaci na jeden krok decyzji (R65.8: listy ograniczone)
_MAX_TOKEN_COUNTS = 8  # Leadership: ile kolejnych liczb kupowanych żetonów oferować
_MAX_SECOND_PAIRS = 12  # Technology: par „darmowa + druga za 6" w jednym oknie
_MAX_RESEARCH_PER_SIDE = 4  # Technology: ile technologii w parze (rozrzut po drzewie)
_MAX_TOKEN_SYSTEMS = 3  # secondary: ile systemów jednej alternatywy żetonu oferować


# --- Pomocnicze -------------------------------------------------------------------------------


def _unique(variants: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Bez duplikatów, w kolejności wejścia (pierwszy = domyślny)."""
    result: list[dict[str, Any]] = []
    for variant in variants:
        if variant not in result:
            result.append(variant)
    return result


def _bounded(variants: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """``_unique`` + obcięcie do ``_MAX_CANDIDATES`` (zawsze z domyślnym na początku)."""
    return _unique(variants)[:_MAX_CANDIDATES]


def _even_split(total: int, fleet_min: int = 0) -> dict[str, int]:
    """Podział ``total`` żetonów po równo; pula floty nie schodzi poniżej ``fleet_min``."""
    total = max(0, total)
    quarter, rest = divmod(total, 3)
    split = {
        "tactical": quarter + (1 if rest > 0 else 0),
        "fleet": quarter + (1 if rest > 1 else 0),
        "strategic": quarter,
    }
    need = min(max(0, fleet_min), total)
    missing = need - split["fleet"]
    for donor in sorted(("tactical", "strategic"), key=lambda p: (-split[p], p)):
        if missing <= 0:
            break
        take = min(missing, split[donor])
        split[donor] -= take
        missing -= take
    split["fleet"] = total - split["tactical"] - split["strategic"]
    return split


def _all_in(pool: str, total: int, fleet_min: int = 0) -> dict[str, int]:
    """Wszystkie żetony w jednej puli (pula floty zatrzymuje ``fleet_min`` dla statków)."""
    total = max(0, total)
    if pool == "fleet":
        return {"tactical": 0, "fleet": total, "strategic": 0}
    fleet = min(max(0, fleet_min), total)
    rest = total - fleet
    return {
        "tactical": rest if pool == "tactical" else 0,
        "fleet": fleet,
        "strategic": rest if pool == "strategic" else 0,
    }


def _pool_distributions(gain: int) -> list[dict[str, Any]]:
    """Rozkład ZDOBYTYCH żetonów: wszystko do każdej puli plus podział równy (R65.4)."""
    gain = max(0, gain)
    variants: list[dict[str, Any]] = [
        {"tactical": gain, "fleet": 0, "strategic": 0},
        {"tactical": 0, "fleet": gain, "strategic": 0},
        {"tactical": 0, "fleet": 0, "strategic": gain},
        _even_split(gain),
    ]
    return _unique(variants)


# --- Leadership: płatność wpływem -------------------------------------------------------------


def _least_waste(values: dict[str, int], need: int) -> list[str]:
    """Planety płacące ``need`` wpływu z najmniejszą nadwyżką (deterministycznie)."""
    if need <= 0:
        return []
    order = sorted(values, key=lambda planet: (-values[planet], planet))
    chosen: list[str] = []
    paid = 0
    for planet in order:
        if paid >= need:
            break
        chosen.append(planet)
        paid += values[planet]
    for planet in sorted(chosen, key=lambda p: (-values[p], p)):
        if paid - values[planet] >= need and planet in chosen:
            chosen.remove(planet)
            paid -= values[planet]
    return chosen


def _influence_payment(
    values: dict[str, int], trade_goods: int, worth: int, need: int
) -> tuple[dict[str, Any], int] | None:
    """Płatność wpływem za ``need`` (planety, potem TG) albo ``None``, gdy nie stać."""
    planets = _least_waste(values, need)
    paid = sum(values[planet] for planet in planets)
    goods = 0
    if paid < need:
        goods = -(-(need - paid) // max(1, worth))
        if goods > trade_goods:
            return None
        paid += goods * max(1, worth)
    return {"planets": planets, "trade_goods": goods}, paid


def _leadership_inputs(options: dict[str, Any]) -> tuple[dict[str, int], int, int, int, int]:
    """``(planety, TG, wartość TG, wpływ na żeton, rezerwa)`` z opcji kroku."""
    values = {
        str(planet): int(value)
        for planet, value in (options.get("planets") or {}).items()
        if int(value) > 0
    }
    trade_goods = max(0, int(options.get("trade_goods", 0) or 0))
    worth = max(1, int(options.get("trade_good_value", 1) or 1))
    per_token = max(1, int(options.get("per_token", leadership.INFLUENCE_PER_TOKEN) or 1))
    reinforcements = max(0, int(options.get("reinforcements", 0) or 0))
    return values, trade_goods, worth, per_token, reinforcements


def leadership_payments(options: dict[str, Any]) -> list[dict[str, Any]]:
    """Krok ``spend_influence``: 0, 1, 2, … kupionych żetonów, aż starczy wpływu."""
    values, trade_goods, worth, per_token, reinforcements = _leadership_inputs(options)
    limit = min(reinforcements, _MAX_TOKEN_COUNTS)
    variants: list[dict[str, Any]] = []
    for tokens in range(limit + 1):
        payment = _influence_payment(values, trade_goods, worth, tokens * per_token)
        if payment is None:
            break
        variants.append(payment[0])
    return _bounded(variants) or [{"planets": [], "trade_goods": 0}]


def leadership_secondary(options: dict[str, Any]) -> list[dict[str, Any]]:
    """Secondary Leadership: płatność wpływem + rozkład zdobytych żetonów w jednym payloadzie."""
    values, trade_goods, worth, per_token, reinforcements = _leadership_inputs(options)
    base = max(0, int(options.get("base_gain", 0) or 0))
    limit = min(reinforcements, _MAX_TOKEN_COUNTS)
    variants: list[dict[str, Any]] = []
    for tokens in range(limit + 1):
        payment = _influence_payment(values, trade_goods, worth, tokens * per_token)
        if payment is None:
            break
        payload, paid = payment
        gain = min(base + paid // per_token, reinforcements)
        for pools in _pool_distributions(gain):
            variants.append({**payload, **pools})
    return _bounded(variants) or [{"tactical": 0, "fleet": 0, "strategic": 0}]


# --- Diplomacy / Politics / Trade / Construction ---------------------------------------------


def ready_planet_payloads(
    s: GameState, ctx: EngineContext, options: dict[str, Any]
) -> list[dict[str, Any]]:
    """Odnów 0 planet, najbardziej wartościowe po zasobach albo po wpływie (limit karty)."""
    exhausted = [str(planet) for planet in options.get("exhausted", []) or []]
    limit = max(0, int(options.get("limit", 0) or 0))
    variants: list[dict[str, Any]] = [{"planets": []}]
    if limit and exhausted:
        by_resources = sorted(
            exhausted, key=lambda planet: (-resources_of(s, ctx.registry, planet), planet)
        )[:limit]
        by_influence = sorted(
            exhausted, key=lambda planet: (-influence_of(s, ctx.registry, planet), planet)
        )[:limit]
        for planets in (by_resources, by_influence):
            variants.append({"planets": planets})
    return _unique(variants)


def agenda_order_payloads(cards: list[str]) -> list[dict[str, Any]]:
    """Każda góra obu podejrzanych agend, każda karta na spodzie, obie na spodzie."""
    if not cards:
        return [{"top": [], "bottom": []}]
    reversed_cards = list(reversed(cards))
    variants: list[dict[str, Any]] = [
        {"top": list(cards), "bottom": []},
        {"top": reversed_cards, "bottom": []},
        {"top": [], "bottom": list(cards)},
        {"top": [], "bottom": reversed_cards},
    ]
    for index, card in enumerate(cards):
        rest = [other for position, other in enumerate(cards) if position != index]
        variants.append({"top": rest, "bottom": [card]})
    return _unique(variants)


def free_player_payloads(players: list[str]) -> list[dict[str, Any]]:
    """Trade: nikogo, pojedynczo każdego innego gracza, wszyscy."""
    variants: list[dict[str, Any]] = [{"players": []}]
    variants.extend({"players": [str(planet)]} for planet in players)
    if len(players) > 1:
        variants.append({"players": [str(planet) for planet in players]})
    return _bounded(variants)


def placement_payloads(options: dict[str, Any]) -> list[dict[str, Any]]:
    """Każda planeta × każda dozwolona struktura (ze źródłem, gdy rezerwa jest pusta)."""
    placeable: dict[str, list[str]] = options.get("placeable") or {}
    sources: dict[str, list[str]] = options.get("board_sources") or {}
    variants: list[dict[str, Any]] = []
    for planet, structures in placeable.items():
        for structure in structures:
            from_board = [source for source in sources.get(structure, []) if source != planet]
            if from_board:
                variants.extend(
                    {"planet": planet, "structure": structure, "source": source}
                    for source in from_board
                )
            else:
                variants.append({"planet": planet, "structure": structure})
    return _bounded(variants)


# --- Warfare ----------------------------------------------------------------------------------


def _ships_needed_at_once(s: GameState, pid: str) -> int:
    """Największa flota gracza w jednym systemie = minimalna pula floty bez strat (R65.8)."""
    return max(fleet_pool.ships_by_system(s, pid).values(), default=0)


def warfare_redistributions(
    s: GameState, pid: str, options: dict[str, Any]
) -> list[dict[str, Any]]:
    """Bez zmian (domyślnie), po jednym żetonie do każdej puli, wszystkie „wolne" do każdej."""
    total = max(0, int(options.get("total", 0) or 0))
    current = {pool: max(0, int(options.get(pool, 0) or 0)) for pool in POOLS}
    minimum = min(_ships_needed_at_once(s, pid), total)
    variants: list[dict[str, Any]] = [{}]
    for pool in POOLS:
        donors = [other for other in POOLS if other != pool and current[other] > 0]
        if not donors:
            continue
        donor = sorted(donors, key=lambda other: (-current[other], other))[0]
        moved = dict(current)
        moved[donor] -= 1
        moved[pool] += 1
        variants.append(moved)
    variants.extend(_all_in(pool, total, minimum) for pool in POOLS)
    variants.append(_even_split(total, minimum))
    return _bounded([variant for variant in variants if not variant or sum(
        int(variant.get(pool, 0)) for pool in POOLS
    ) == total])


def _activation_worth(s: GameState, ctx: EngineContext, pid: str, position: str) -> bool:
    """System ma własny żeton, własne jednostki albo dolecą tam statki gracza."""
    system = s.systems.get(position)
    if system is not None:
        if pid in system.command_tokens:
            return True
        if any(count > 0 for count in system.space_units.get(pid, {}).values()):
            return True
        if any(
            any(count > 0 for count in units.get(pid, {}).values())
            for units in system.planet_units.values()
        ):
            return True
    probe = s.model_copy(update={"active_system": position})
    return bool(movement.legal_move_sources(probe, ctx.grid, ctx.registry, pid))


def activation_payloads(
    s: GameState, ctx: EngineContext, pid: str, options: dict[str, Any]
) -> list[dict[str, Any]]:
    """Aktywacja: system domowy najpierw (domyślnie, jak dziś), potem systemy „coś warte"."""
    systems = [str(position) for position in options.get("systems", []) or []]
    if not systems:
        return [{"system": None}]
    home = warfare.home_position(s, CardContext(ctx.registry, ctx.grid), pid)
    ordered: list[str] = []
    if home is not None and home in systems:
        ordered.append(home)
    ordered.extend(
        position
        for position in systems
        if position not in ordered and _activation_worth(s, ctx, pid, position)
    )
    if not ordered:
        ordered = systems[:1]
    return [{"system": position} for position in ordered[:_MAX_CANDIDATES]]


# --- Technology / Imperial --------------------------------------------------------------------


def _research_payment(
    view: dict[str, Any], cost: int, reserved: tuple[str, ...] | set[str] = ()
) -> dict[str, Any] | None:
    """Payment of ``cost`` resources: ready planets (most valuable first, never a planet used
    as a skip) and the rest in trade goods; ``None`` when the view cannot afford it."""
    if cost <= 0:
        return {}
    skip = set(reserved)
    values = {
        str(planet): int(value)
        for planet, value in (view.get("planets") or {}).items()
        if str(planet) not in skip
    }
    planets: list[str] = []
    paid = 0
    for planet, value in sorted(values.items(), key=lambda kv: (-kv[1], kv[0])):
        if paid >= cost:
            break
        if value > 0:
            planets.append(planet)
            paid += value
    trade_goods = 0
    if paid < cost:
        worth = max(1, int(view.get("trade_good_value", 1) or 1))
        trade_goods = -(-(cost - paid) // worth)
        if trade_goods > int(view.get("trade_goods", 0) or 0):
            return None
    return {"planets": planets, "trade_goods": trade_goods}


def _compound_payment(
    view: dict[str, Any], row: dict[str, Any], reserved: tuple[str, ...] | set[str]
) -> dict[str, Any] | None:
    """Specialist Compounds: a ready planet pays with its (matching) technology specialty.

    The planet must not be exhausted by a prerequisite skip of the same research
    (``technology.validate_specialty_payment``) and the technology needs a colour.
    """
    if int(view.get("cost", 0) or 0) <= 0 or row.get("unitUpgrade"):
        return None
    color = row.get("color")
    if not color:
        return None
    for planet, colors in sorted((view.get("compound_planets") or {}).items()):
        if planet in set(reserved):
            continue
        if str(color) in {str(value) for value in colors}:
            return {"compound_planet": planet}
    return None


def _skip_candidates(view: dict[str, Any], row: dict[str, Any], *, relics_first: bool) -> list[str]:
    """Every skip the research window offers, cheapest first (``technology.plan_research``
    validates the actual subset - the engine only orders them).

    Order: ready planets with a technology specialty (lowest resource value first), then the
    relic ignores, AI Development Algorithm, granted ignores, returned infantry and returned
    captured units. ``relics_first`` puts the free sources before the planets - the second
    variant, which leaves the planets ready. Only planets whose specialty can cover a missing
    colour are candidates at all (``core`` would reject the others as "would ignore nothing").
    """
    missing = {str(color) for color, count in (row.get("missing") or {}).items() if int(count) > 0}
    values = view.get("planets") or {}
    planets = sorted(
        (
            str(planet)
            for planet, sets in (view.get("specialty_options") or {}).items()
            if any({str(color) for color in colors} & missing for colors in sets)
        ),
        key=lambda planet: (int(values.get(planet, 0) or 0), planet),
    )
    free = [f"relic:{relic}" for relic in view.get("relic_skips") or []]
    if view.get("aida"):
        free.append(technology_rules.AIDA_SKIP)
    free.extend(str(entry["value"]) for entry in view.get("grant_skips") or [])
    free.extend(str(entry["value"]) for entry in view.get("infantry_skips") or [])
    free.extend(str(entry["value"]) for entry in row.get("capturedSkips") or [])
    return [*free, *planets] if relics_first else [*planets, *free]


def _research_plan(
    registry: StaticDataRegistry | None,
    s: GameState | None,
    player_id: str | None,
    tech_id: str,
    skips: list[str],
) -> technology_rules.ResearchPlan | None:
    """The cheapest plan ``core`` accepts for these skips (``plan_with_skips``), or ``None``."""
    if registry is None or s is None or player_id is None or not skips:
        return None
    try:
        return technology_rules.plan_with_skips(s, registry, player_id, tech_id, skips)
    except ValueError:  # a projection that hides something the plan needs
        return None


def _research_variants(
    view: dict[str, Any],
    *,
    registry: StaticDataRegistry | None,
    s: GameState | None,
    player_id: str | None,
    compound: bool,
) -> list[dict[str, Any]]:
    """Research payloads of one window: every researchable technology, with the cheapest
    prerequisite skips core accepts for the ``skippable`` ones (at most two sets per technology).

    A planet exhausted for a specialty skip is never used to pay the cost in the same payload.
    """
    cost = int(view.get("cost", 0) or 0)
    variants: list[dict[str, Any]] = []
    for row in view.get("tree") or []:
        tech_id = str(row.get("id"))
        status = row.get("status")
        if status == "available":
            payment = _research_payment(view, cost)
            if payment is not None:
                variants.append({"tech": tech_id, **payment})
                continue
            # Resources are short: Specialist Compounds may still pay (RULES.md 62.3).
            specialty = _compound_payment(view, row, ()) if compound else None
            if specialty is not None:
                variants.append({"tech": tech_id, **specialty})
            continue
        if status != "skippable":
            continue
        for relics_first in (False, True):
            plan = _research_plan(
                registry, s, player_id, tech_id,
                _skip_candidates(view, row, relics_first=relics_first),
            )
            if plan is None:
                continue
            payment = _research_payment(view, cost, plan.reserved_planets)
            skips = list(plan.exhaust_planets)
            if payment is not None:
                variants.append({"tech": tech_id, "skips": skips, **payment})
                continue
            specialty = _compound_payment(view, row, plan.reserved_planets) if compound else None
            if specialty is not None:
                variants.append({"tech": tech_id, "skips": skips, **specialty})
    return _unique(variants)[:_MAX_CANDIDATES]


def research_payloads(
    options: dict[str, Any],
    *,
    registry: StaticDataRegistry | None = None,
    s: GameState | None = None,
    player_id: str | None = None,
    compound: bool = True,
) -> list[dict[str, Any]]:
    """Research variants of one window ``research_view``.

    With ``registry``/``s``/``player_id`` every ``skippable`` technology gets its cheapest
    prerequisite skips (``technology.plan_with_skips``): ready specialty planets from the lowest
    value, relics and other free sources. Without them only ``available`` technologies are
    offered (a bare options dict carries no state to validate a skip plan against).
    """
    return _research_variants(
        options, registry=registry, s=s, player_id=player_id, compound=compound
    )


def _planets_used(payload: dict[str, Any]) -> set[str]:
    """Planets a research payload exhausts (skips, payment and Specialist Compounds)."""
    used = {str(planet) for planet in payload.get("skips") or []}
    used.update(str(planet) for planet in payload.get("planets") or [])
    compound = payload.get("compound_planet")
    if compound:
        used.add(str(compound))
    return used


def technology_payloads(
    s: GameState, ctx: EngineContext, pid: str, options: dict[str, Any]
) -> list[dict[str, Any]]:
    """Krok badania: rezygnacja, każda technologia za darmo, pary z drugą za 6 zasobów."""
    def payloads(view: dict[str, Any]) -> list[dict[str, Any]]:
        return research_payloads(view, registry=ctx.registry, s=s, player_id=pid)

    free = payloads(options)
    variants: list[dict[str, Any]] = [{"tech": None}, *free]
    second_options = options.get("second")
    if isinstance(second_options, dict) and free:
        second = payloads(second_options)
        pairs = 0
        for free_payload in _spread(free, 3):
            for second_payload in _spread(second, _MAX_RESEARCH_PER_SIDE):
                if pairs >= _MAX_SECOND_PAIRS:
                    break
                if second_payload["tech"] == free_payload["tech"]:
                    continue
                # The paid research happens in the same window: no planet may pay twice.
                if _planets_used(free_payload) & _planets_used(second_payload):
                    continue
                variants.append({**free_payload, "second": second_payload})
                pairs += 1
    return _bounded(variants)


def secret_return_payloads(options: dict[str, Any]) -> list[dict[str, Any]]:
    """Imperial: przy nadmiarze tajnych celów każdy możliwy zwrot (także świeżo dobrany)."""
    if not options.get("over_limit") or options.get("mecatol"):
        return []
    returns = ["drawn", *sorted(str(o) for o in options.get("unscored", []) or [])]
    return [{"return": objective} for objective in returns]


def imperial_payloads(options: dict[str, Any]) -> list[dict[str, Any]]:
    """Krok Imperial: domyślnie bez punktowania, potem każdy zdobywalny cel publiczny i każdy
    możliwy zwrot tajnego celu (przy nadmiarze)."""
    returns: list[str | None] = [
        str(payload["return"]) for payload in secret_return_payloads(options)
    ] or [None]
    default: dict[str, Any] = {"objective": None}
    if returns[0] is not None:
        default["return"] = returns[0]
    variants: list[dict[str, Any]] = [default]
    for objective in options.get("objectives", []) or []:
        for value in returns:
            payload: dict[str, Any] = {"objective": str(objective)}
            if value is not None:
                payload["return"] = value
            variants.append(payload)
    for value in returns[1:]:
        variants.append({"objective": None, "return": value})
    return _bounded(variants)


def status_redistributions(
    tactical: int, fleet: int, strategic: int, gained: int, fleet_min: int
) -> list[dict[str, Any]]:
    """Status: bez zmian z nowymi żetonami w taktyce (domyślnie), potem główne podziały arkusza.

    Suma każdego wariantu = dotychczasowe pule + zdobyte żetony; pula floty nie schodzi poniżej
    ``fleet_min`` (statki na planszy - ``fleet_pool.ships_by_system``, R65.8).
    """
    total = max(0, tactical) + max(0, fleet) + max(0, strategic) + max(0, gained)
    minimum = min(max(0, fleet_min), total)
    variants: list[dict[str, Any]] = [
        {"tactical": tactical + gained, "fleet": fleet, "strategic": strategic},
        {"tactical": tactical, "fleet": fleet + gained, "strategic": strategic},
        {"tactical": tactical, "fleet": fleet, "strategic": strategic + gained},
    ]
    variants.extend(_all_in(pool, total, minimum) for pool in POOLS)
    variants.append(_even_split(total, minimum))
    return _bounded([variant for variant in variants if sum(variant.values()) == total])


# --- Wejścia z ``legal`` ----------------------------------------------------------------------


def step_payloads(
    s: GameState, ctx: EngineContext, pid: str, step: str, options: dict[str, Any]
) -> list[dict[str, Any]]:
    """Payloady kroku primary (formaty z ``core/strategy_cards/*._on_step``)."""
    if step == "spend_influence":  # Leadership
        return leadership_payments(options)
    if step == "distribute":
        return _pool_distributions(int(options.get("gain", 0) or 0))
    if step == "choose_system":  # Diplomacy
        systems = [str(position) for position in options.get("systems", []) or []]
        if not systems:
            return [{"system": None}]
        return [{"system": position} for position in [systems[0], *sorted(systems[1:])]]
    if step == "ready_planets":
        return ready_planet_payloads(s, ctx, options)
    if step == "choose_speaker":  # Politics
        return [{"player": str(player)} for player in options.get("players", []) or []]
    if step == "agenda_order":
        return agenda_order_payloads([str(card) for card in options.get("cards", []) or []])
    if step == "choose_free_players":  # Trade
        return free_player_payloads([str(player) for player in options.get("players", []) or []])
    if step == "choose_option":  # Construction: struktura albo PRODUCTION doku
        docks = options.get("docks") or []
        return [{"option": "structure"}] + ([{"option": "production"}] if docks else [])
    if step == "choose_dock":  # Construction: dok, którego PRODUCTION użyć
        return [{"planet": dock["planet"]} for dock in options.get("docks", [])]
    if step in ("place_structure", "place_structure_2"):
        return [*placement_payloads(options), {"planet": None}]
    if step in ("redistribute_before", "redistribute_after"):  # Warfare
        return warfare_redistributions(s, pid, options)
    if step == "activate_system":
        return activation_payloads(s, ctx, pid, options)
    if step in ("research", "research_paid"):  # Technology: „can research" - wolno zrezygnować
        return technology_payloads(s, ctx, pid, options)
    if step == "score_and_draw":  # Imperial
        return imperial_payloads(options)
    return []


def token_alternative_payloads(obs: Observation) -> list[dict[str, Any]]:
    """Decorations paying the secondary's token another way (``token_alternatives``).

    Jae Mir Kan (RULES.md 62.23) and every other core alternative: ``token_alt`` names the
    ability and ``token_alt_system`` the system whose token it takes (no system = core's
    "Auto", the first one). The rest of the payload (the card's own choice) stays.
    """
    prompt = obs.strategy_prompt or {}
    result: list[dict[str, Any]] = []
    for row in prompt.get("token_alternatives") or []:
        key = str(row.get("key") or "")
        if not key:
            continue
        result.append({"token_alt": key})
        systems = _spread([str(system) for system in row.get("systems") or []], _MAX_TOKEN_SYSTEMS)
        for system in systems:
            result.append({"token_alt": key, "token_alt_system": system})
    return result


def secondary_payloads(obs: Observation, ctx: EngineContext, pid: str) -> list[dict[str, Any]]:
    """Payloady ``execute=True`` okna secondary karty ([] = tylko pas)."""
    prompt = obs.strategy_prompt or {}
    options = prompt.get("options") or {}
    initiative = int(prompt.get("initiative", 0) or 0)
    if initiative == leadership.INITIATIVE:
        base = leadership_secondary(options)
    elif initiative == diplomacy.INITIATIVE:
        base = ready_planet_payloads(obs.view, ctx, options)
    elif initiative == construction.INITIATIVE:
        base = placement_payloads(options)
    elif initiative == technology.INITIATIVE:
        base = (
            research_payloads(
                options, registry=ctx.registry, s=obs.view, player_id=pid, compound=False
            )
            if "tree" in options else [{}]
        )
    elif initiative == imperial.INITIATIVE:
        returns = secret_return_payloads(options)
        base = returns or [{}]
    else:
        base = [{}]
    # How the token can be paid comes from ``core`` alone (``secondary_payment_options``):
    # the plain spend, the Scepter, a Perfect Synthesis sheet pool, or an alternative.
    # No way to pay = no "follow" at all (the pass in ``legal`` stays the only answer).
    payments = strategic_action.secondary_payment_options(obs.view, pid)
    if not payments:
        return []
    plain = [payment for payment in payments if "token_alt" not in payment]
    alt_keys = {str(payment["token_alt"]) for payment in payments if "token_alt" in payment}
    # The system choice of an alternative comes from the prompt (``step_options``), which
    # lists the same alternatives ``core`` just returned - no fallback needed.
    alternatives = [
        alt for alt in token_alternative_payloads(obs) if alt.get("token_alt") in alt_keys
    ]
    # Every card choice also with each way to pay the token; one slot is left for the pass.
    return _bounded(
        [
            *({**payload, **payment} for payment in plain for payload in base),
            *({**payload, **alt} for alt in alternatives for payload in base),
        ]
    )[:_MAX_CANDIDATES - 1]


# Karta → numer inicjatywy, dla czytelności dispatchu w testach i w ``legal``.
INITIATIVES = {
    "leadership": leadership.INITIATIVE,
    "diplomacy": diplomacy.INITIATIVE,
    "politics": politics.INITIATIVE,
    "construction": construction.INITIATIVE,
    "trade": trade.INITIATIVE,
    "warfare": warfare.INITIATIVE,
    "technology": technology.INITIATIVE,
    "imperial": imperial.INITIATIVE,
}

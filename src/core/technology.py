"""Badanie technologii (RULES.md 49, R_technology) — czyste funkcje nad ``GameState``.

Reguły (tirules R_technology, C_technology):
- Badać można technologię z SWOJEJ talii technologii: generyczną albo frakcyjną własnej
  frakcji. Frakcja z frakcyjnym ulepszeniem jednostki nie może badać jego wersji generycznej.
- Prerekwizyty: za każdy symbol koloru trzeba POSIADAĆ jedną technologię tego koloru.
  Ulepszenia jednostek nie mają koloru i nie spełniają prerekwizytów.
- Specjalność technologiczna planety: wyczerpanie GOTOWEJ, własnej planety ze specjalnością
  ignoruje symbole pasujących kolorów - po jednym na KAŻDĄ specjalność planety (R_planets 4.1,
  R_technology 12.1: two specialties -> both prerequisites at once).
- AI Development Algorithm (``aida``, tekst z assetów): przy badaniu ulepszenia jednostki można
  wyczerpać kartę, by zignorować dowolny 1 prerekwizyt. ⚠️ Pierwszy „hook" technologii -
  docelowo przeniesiony do ``core/rules_hooks.py`` (E7).
- „Gain" technologii (bez badania) ignoruje prerekwizyty - ``gain_technology``.

Talia generyczna = technologie bez frakcji z talii typu ``technology`` w assetach, z JEDNĄ
wersją każdej karty: przy kilku wersjach (np. X-89 base / Ω / ΩΩ) wygrywa źródło o najwyższym
priorytecie (Codexy to oficjalne erraty — RULES.md 14). Zero list technologii w kodzie.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from typing import Any

from src.core import command_tokens, exhaust, rules_hooks, triggers
from src.core.components import ComponentCategory, DeckDef
from src.core.game_events import GameEvent, Moment
from src.core.game_state import GameState
from src.core.messages import UNKNOWN_PLAYER_MESSAGE
from src.core.models import TechnologyDef
from src.core.planet_stats import planet_stats
from src.core.registry import StaticDataRegistry
from src.core.sources import source_rank
from src.core.unit_catalog import is_space_dock

# Litera prerekwizytu w ``requirements`` → kolor technologii (konwencja danych AsyncTI4,
# sprawdzana testem względem kolorów technologii generycznych).
PREREQ_COLOR: dict[str, str] = {
    "G": "BIOTIC",
    "Y": "CYBERNETIC",
    "B": "PROPULSION",
    "R": "WARFARE",
}
COLORS: tuple[str, ...] = ("BIOTIC", "CYBERNETIC", "PROPULSION", "WARFARE")
UNIT_UPGRADE = "UNITUPGRADE"
# Technologia z możliwością zignorowania prerekwizytu ulepszenia jednostki (patrz moduł).
AIDA = "aida"
# Wartość w liście ``skips`` oznaczająca użycie AI Development Algorithm.
AIDA_SKIP = "aida"
_TECH_DECK_TYPE = "technology"


def _base_name(name: str) -> str:
    """Nazwa karty bez znaczników erraty („X-89 Bacterial Weapon ΩΩ" → „X-89 Bacterial Weapon")."""
    return name.replace("Ω", "").strip()


_SUPERSEDED_PREFIX = "technologies:"


def superseded_technology_ids() -> frozenset[str]:
    """Ids of technologies replaced by a newer printing (``declare_superseded``).

    THE central filter data (T-0508): the declarations live with the hooks that
    own the winning version (e.g. ``hooks/technologies_combat``); nothing here
    hardcodes an id. A superseded original never enters a game - not through
    the pool, research, a gain, setup, an assimilation or a replacement -
    because every entry point below consults this set. God-Mode
    (``core/board_edit``) bypasses validation by design and is out of scope.
    HOOK-CANDIDATE: ``faction_setup.resolve_starting_tech`` builds a starting
    hand straight from faction data; no faction data lists a superseded id
    today (guarded by test), so it needs no second filter yet.
    """
    return frozenset(
        key.removeprefix(_SUPERSEDED_PREFIX)
        for key in rules_hooks.superseded_components()
        if key.startswith(_SUPERSEDED_PREFIX)
    )


def is_superseded_technology(tech_id: str) -> bool:
    """Czy ``tech_id`` to wersja zastąpiona errata (nigdy nie wchodzi do gry)."""
    return tech_id in superseded_technology_ids()


def generic_pool(registry: StaticDataRegistry) -> dict[str, TechnologyDef]:
    """Technologie generyczne (bez frakcji) z talii technologii, po jednej wersji karty."""
    superseded = superseded_technology_ids()
    deck_ids: set[str] = set()
    for deck in registry.catalog.all(ComponentCategory.DECK).values():
        if isinstance(deck, DeckDef) and deck.deck_type == _TECH_DECK_TYPE:
            deck_ids.update(deck.card_ids)
    best: dict[str, TechnologyDef] = {}
    for tech_id in sorted(deck_ids):
        if tech_id in superseded:
            continue  # replaced by errata: the deck in assets may still list it
        tech = registry.technologies.get(tech_id)
        if tech is None or tech.faction:
            continue
        key = _base_name(tech.name)
        current = best.get(key)
        if current is None or source_rank(tech.source) < source_rank(current.source):
            best[key] = tech
    return {t.id: t for t in best.values()}


def faction_techs(
    state: GameState, registry: StaticDataRegistry, player_id: str
) -> dict[str, TechnologyDef]:
    """Technologie frakcyjne gracza (lista frakcji z rejestru, z podmianami TE)."""
    player = state.players[player_id]
    faction = registry.factions.get(player.faction or "")
    if faction is None:
        return {}
    superseded = superseded_technology_ids()
    return {
        t: registry.technologies[t]
        for t in faction.faction_tech
        if t in registry.technologies and t not in superseded
    }


def tech_pool(
    state: GameState, registry: StaticDataRegistry, player_id: str
) -> dict[str, TechnologyDef]:
    """Talia technologii gracza (generyczne + frakcyjne), bez generycznych ulepszeń
    zastąpionych frakcyjnymi - kolejność: generyczne, potem frakcyjne."""
    own = faction_techs(state, registry, player_id)
    replaced = {t.base_upgrade for t in own.values() if t.base_upgrade}
    pool = {k: v for k, v in generic_pool(registry).items() if k not in replaced}
    pool.update(own)
    player = state.players.get(player_id)
    for purged in player.purged_technologies if player is not None else ():
        pool.pop(purged, None)  # purged for the rest of the game (F_mahact vaults 2)
    return pool


def prerequisites(tech: TechnologyDef) -> Counter[str]:
    """Wymagane kolory (kolor → liczba symboli) z pola ``requirements``."""
    return Counter(
        PREREQ_COLOR[ch] for ch in (tech.requirements or "") if ch in PREREQ_COLOR
    )


def prerequisite_multiplier(
    state: GameState, player_id: str, tech_id: str | None = None
) -> int:
    """How many times every PRINTED prerequisite applies to the player (at least 1).

    Hook MODIFY ``technology.prerequisite_multiplier`` (ctx: ``technology``); the PAX Absol
    Anti-Intellectual Revolution doubles every technology's prerequisites while its "For" is in
    play (R51 §51.11). The printed card value is never changed: only the requirement check.
    """
    extra = rules_hooks.modify(
        rules_hooks.POINT_TECHNOLOGY_PREREQUISITE_MULTIPLIER,
        state,
        player_id,
        0,
        {"technology": tech_id or ""},
    )
    return max(1, 1 + int(extra))


def required_prerequisites(
    state: GameState, player_id: str, tech: TechnologyDef
) -> Counter[str]:
    """The technology's prerequisites as they apply NOW (printed × the multiplier)."""
    factor = prerequisite_multiplier(state, player_id, tech.id)
    if factor == 1:
        return prerequisites(tech)
    return Counter({color: count * factor for color, count in prerequisites(tech).items()})


def tech_color(tech: TechnologyDef) -> str | None:
    """Kolor technologii (BIOTIC/…) albo None dla ulepszeń jednostek / bez koloru."""
    return next((t for t in tech.types if t in COLORS), None)


def owned_colors(state: GameState, registry: StaticDataRegistry, player_id: str) -> Counter[str]:
    """Ile technologii każdego koloru gracz posiada (ulepszenia jednostek się nie liczą)."""
    counts: Counter[str] = Counter()
    for tech_id in state.players[player_id].technologies:
        tech = registry.technologies.get(tech_id)
        color = tech_color(tech) if tech is not None else None
        if color is not None:
            counts[color] += 1
    return counts


def synergy(
    state: GameState, registry: StaticDataRegistry, player_id: str
) -> tuple[str, ...] | None:
    """Kolory synergii (R_synergy): para z ODBLOKOWANEGO przełomu frakcji albo wszystkie cztery.

    Hook PERMIT ``technology.synergy_all`` (The Quantumcore: „SYNERGY for all technology types")
    daje synergię dla wszystkich czterech kolorów, niezależnie od przełomu.

    Przełom zablokowany (``breakthrough_unlocked`` = False) nie daje synergii. Przełom bez
    pary kolorów (np. Nekro: ``NONE``) też nie. Synergia działa także, gdy przełom jest
    wyczerpany (nota R_breakthroughs: „the synergy ability always remains in effect").
    """
    if rules_hooks.permits(rules_hooks.POINT_TECHNOLOGY_SYNERGY_ALL, state, player_id):
        return tuple(COLORS)
    player = state.players[player_id]
    if not player.breakthrough_unlocked:
        return None
    breakthrough = registry.breakthrough_for_faction(player.faction)
    if breakthrough is None:
        return None
    colors = [c for c in breakthrough.synergy if c in COLORS]
    if len(colors) != 2 or colors[0] == colors[1]:
        return None
    return colors[0], colors[1]


def missing_prerequisites(
    state: GameState, registry: StaticDataRegistry, player_id: str, tech: TechnologyDef
) -> Counter[str]:
    """Brakujące symbole prerekwizytów (przed użyciem specjalności planet).

    Z synergią (R_synergy) każda posiadana technologia jednego z dwóch kolorów pary może liczyć
    się jako dowolny kolor pary (każda osobno, ale tylko jako jeden kolor naraz) - nadwyżka
    jednego koloru pary pokrywa niedobór drugiego.
    """
    have = owned_colors(state, registry, player_id) + virtual_prerequisites(state, player_id)
    need = required_prerequisites(state, player_id, tech)
    missing = Counter({c: n - have[c] for c, n in need.items() if n > have[c]})
    pair = synergy(state, registry, player_id)
    if pair is not None:
        # Nadwyżka każdego koloru synergii pokrywa niedobory pozostałych kolorów synergii.
        spare = {c: max(0, have[c] - need[c]) for c in pair}
        for short in pair:
            for donor in pair:
                if donor == short or missing[short] <= 0:
                    continue
                moved = min(spare[donor], missing[short])
                missing[short] -= moved
                spare[donor] -= moved
        missing = Counter({c: n for c, n in missing.items() if n > 0})
    return missing


def virtual_prerequisites(state: GameState, player_id: str) -> Counter[str]:
    """Symbole prerekwizytów z kart, które je „spełniają” (Brother Omar: 1 zielony, RULES 62.10)."""
    point = rules_hooks.POINT_TECHNOLOGY_VIRTUAL_PREREQUISITES
    if not rules_hooks.hooks_at(point, state, player_id):
        return Counter()
    found: Counter[str] = Counter()
    for color in COLORS:
        extra = rules_hooks.modify(point, state, player_id, 0, {"color": color})
        if extra > 0:
            found[color] += extra
    return found


INFANTRY_SKIP_PREFIX = "infantry:"  # ``infantry:<pozycja>|<strefa>`` - zwrot piechoty (Omar)


def infantry_skip_allowed(state: GameState, player_id: str, tech_id: str) -> bool:
    """Czy zwrot 1 piechoty zignoruje prerekwizyty ``tech_id`` (``technology.infantry_skip``)."""
    return rules_hooks.permits(
        rules_hooks.POINT_TECHNOLOGY_INFANTRY_SKIP, state, player_id, {"technology": tech_id}
    )


def infantry_locations(state: GameState, player_id: str) -> list[tuple[str, str]]:
    """Miejsca z piechotą gracza na planszy ``(pozycja, strefa)`` (strefa = planeta/``space``)."""
    found: list[tuple[str, str]] = []
    for position, system in sorted(state.systems.items()):
        if system.space_units.get(player_id, {}).get("infantry", 0) > 0:
            found.append((position, "space"))
        for planet, by_player in sorted(system.planet_units.items()):
            if by_player.get(player_id, {}).get("infantry", 0) > 0:
                found.append((position, planet))
    return found


def _infantry_skip_ready(state: GameState, player_id: str, tech: TechnologyDef) -> bool:
    return infantry_skip_allowed(state, player_id, tech.id) and bool(
        infantry_locations(state, player_id)
    )


CAPTURED_SKIP_PREFIX = "captured:"  # ``captured:<właściciel | token>`` - Riftmeld (RULES.md 62.17)


def is_unit_upgrade(registry: StaticDataRegistry, technology_id: str) -> bool:
    """Is ``technology_id`` a unit upgrade card (``UNITUPGRADE`` in ``types``)?

    THE check for a "non-unit upgrade" clause (PAX Extract, ``C_technology``): a unit upgrade has
    no colour, so an effect that names a technology with a colour skips it.
    """
    tech = registry.technologies.get(technology_id)
    return tech is not None and UNIT_UPGRADE in tech.types


def upgraded_base_type(tech: TechnologyDef) -> str | None:
    """Typ bazowy jednostki, którą ulepsza ``tech`` (jednostka z danych z ``requiredTechId``)."""
    if UNIT_UPGRADE not in tech.types:
        return None
    registry = rules_hooks.bound_registry()
    if registry is None:
        return None
    for unit in registry.units.values():
        if unit.required_tech_id == tech.id:
            return str(unit.base_type)
    return None


def captured_skip_options(
    state: GameState, player_id: str, tech: TechnologyDef
) -> dict[str, int]:
    """``{właściciel | "token": sztuki}`` przechwyconych jednostek typu ulepszanej jednostki, które
    gracz może zwrócić, by zignorować prerekwizyty (Riftmeld; hook ``technology.captured_skip``)."""
    from src.core import capture  # lokalnie: capture -> production -> ... (bez cyklu)

    base_type = upgraded_base_type(tech)
    if base_type is None or not rules_hooks.permits(
        rules_hooks.POINT_TECHNOLOGY_CAPTURED_SKIP, state, player_id, {"technology": tech.id}
    ):
        return {}
    return capture.held(state, player_id, base_type)


def _specialty_options(color: str, pair: tuple[str, ...] | None) -> tuple[str, ...]:
    """Kolory, którymi JEDNA specjalność może pominąć symbol: własny (+ para synergii)."""
    if pair is None or color not in pair:
        return (color,)
    return (color, *(c for c in pair if c != color))


def specialty_skip_options(
    state: GameState, registry: StaticDataRegistry, player_id: str
) -> dict[str, list[tuple[str, ...]]]:
    """Gotowe planety gracza ze specjalnością → JEDNA opcja kolorów na każdą specjalność.

    Długość listy = ile symboli planeta może pominąć przy JEDNYM wyczerpaniu. Planeta z dwiema
    specjalnościami pomija oba pasujące symbole naraz (R_planets 4.1, R_technology 12.1), także
    gdy obie mają ten sam kolor (Tiamat: CYBERNETIC ×2). Z synergią każda specjalność z osobna
    może liczyć się jako dowolny kolor pary (R_synergy notes/2, 4-5 - „only one color at a time").
    """
    player = state.players[player_id]
    # Hook PERMIT (Psychoarchaeology): specjalności działają także na wyczerpanych planetach.
    exhausted = (
        set()
        if rules_hooks.permits(rules_hooks.POINT_TECHNOLOGY_SPECIALTY_FREE, state, player_id)
        else set(player.exhausted_planets)
    )
    pair = synergy(state, registry, player_id)
    result: dict[str, list[tuple[str, ...]]] = {}
    for system in state.systems.values():
        for planet_id, owner in system.planet_owners.items():
            if owner != player_id or planet_id in exhausted:
                continue
            stats = planet_stats(state, registry, planet_id)
            if stats is not None and stats.tech_specialties:
                result[planet_id] = [
                    _specialty_options(s.upper(), pair) for s in stats.tech_specialties
                ]
    return result


def specialty_planets(
    state: GameState, registry: StaticDataRegistry, player_id: str
) -> dict[str, list[str]]:
    """Gotowe planety gracza ze specjalnością → kolory do wyświetlenia (np. ``BIOTIC``).

    Lista jest BEZ POWTÓRZEŃ - to podpowiedź dla UI i podstawa płatności specjalnością
    (``specialty_payment_planets``), nie liczba symboli. Do pokrywania prerekwizytów służy
    ``specialty_skip_options``.
    """
    options = specialty_skip_options(state, registry, player_id)
    result: dict[str, list[str]] = {}
    for planet_id, sets in options.items():
        colors: list[str] = []
        for choices in sets:
            colors.extend(choices)
        result[planet_id] = list(dict.fromkeys(colors))
    return result


def _covered_by(options: list[tuple[str, ...]], missing: Counter[str]) -> Counter[str]:
    """Ile brakujących symboli pokryje JEDNO wyczerpanie planety o tych ``options``.

    Każda specjalność pokrywa najwyżej jeden brakujący symbol (kolejność: własny kolor, potem
    para synergii); specjalność bez brakującego koloru przepada - „either or both" (R_planets 4.1).
    """
    covered: Counter[str] = Counter()
    for choices in options:
        for color in choices:
            if missing[color] - covered[color] > 0:
                covered[color] += 1
                break
    return covered


def breakthrough_view(
    state: GameState, registry: StaticDataRegistry, player_id: str
) -> dict[str, Any] | None:
    """Przełom frakcji gracza dla UI: nazwa, para synergii i czy działa (None = brak przełomu)."""
    player = state.players[player_id]
    breakthrough = registry.breakthrough_for_faction(player.faction)
    if breakthrough is None:
        return None
    pair = [c for c in breakthrough.synergy if c in COLORS]
    return {
        "id": breakthrough.id,
        "name": breakthrough.name,
        "synergy": pair,
        "unlocked": player.breakthrough_unlocked,
        "exhausted": player.breakthrough_exhausted,
        "active": synergy(state, registry, player_id) is not None,
    }


def _remaining_after_skips(
    state: GameState,
    player_id: str,
    tech: TechnologyDef,
    missing: Counter[str],
    planets: dict[str, list[tuple[str, ...]]],
) -> int:
    """Ile symboli prerekwizytów zostanie po zachłannym użyciu skipów (planety + AIDA)."""
    if _infantry_skip_ready(state, player_id, tech):
        return 0  # zwrot piechoty ignoruje wszystkie prerekwizyty (Brother Omar)
    if captured_skip_options(state, player_id, tech):
        return 0  # zwrot przechwyconej jednostki ignoruje wszystkie prerekwizyty (Riftmeld)
    registry = rules_hooks.bound_registry()
    if registry is not None and any(
        _can_afford(state, registry, player_id, cost)
        for cost in paid_ignore_cards(state, player_id).values()
    ):
        return 0  # Inheritance Systems: wyczerpanie + osobna zapłata ignoruje wszystko
    left = Counter(missing)
    for options in planets.values():
        left -= _covered_by(options, left)
    remaining = sum(n for n in left.values() if n > 0)
    if UNIT_UPGRADE in tech.types and aida_ready(state, player_id):
        remaining -= 1
    # Reliktowe „ignore 1 prerequisite" (Prophet's Tears): każdy gotowy relikt pokrywa 1 symbol.
    remaining -= len(ignore_prerequisite_relics(state, player_id))
    remaining -= len(granted_ignores(state, player_id))
    return remaining - free_prerequisite_ignores(state, player_id, tech)


def _after_free_ignores(
    state: GameState,
    player_id: str,
    tech: TechnologyDef,
    missing: Counter[str],
    planets: dict[str, list[tuple[str, ...]]],
) -> Counter[str]:
    """Brakujące symbole po darmowym ignorowaniu (Analytical) - dla UI drzewa.

    Ignorowane są najpierw symbole, których NIE pokryją gotowe planety ze specjalnością, żeby
    reszta dała się dobrać skipami w oknie badania (silnik i tak liczy ignorowanie po skipach).
    """
    free = free_prerequisite_ignores(state, player_id, tech)
    left = Counter({c: n for c, n in missing.items() if n > 0})
    if free <= 0:
        return left
    uncovered = Counter(left)
    for options in planets.values():
        uncovered -= _covered_by(options, uncovered)
    for color in [c for c in uncovered if uncovered[c] > 0]:
        if free <= 0:
            break
        take = min(free, left[color], uncovered[color])
        left[color] -= take
        free -= take
    for color in list(left):
        if free <= 0:
            break
        take = min(free, left[color])
        left[color] -= take
        free -= take
    return Counter({c: n for c, n in left.items() if n > 0})


def free_prerequisite_ignores(state: GameState, player_id: str, tech: TechnologyDef) -> int:
    """Ile brakujących symboli badanie ``tech`` ignoruje bez kosztu (Analytical, RULES.md 62.3).

    Hook MODIFY ``technology.free_prerequisite_ignores`` (ctx: ``unit_upgrade``). Stosowane po
    skipach (planety, AIDA, relikty) - nic nie kosztuje, więc gracz zawsze na tym zyskuje.
    """
    unit_upgrade = "true" if UNIT_UPGRADE in tech.types else "false"
    return max(
        0,
        rules_hooks.modify(
            rules_hooks.POINT_TECHNOLOGY_FREE_IGNORES, state, player_id, 0,
            {"unit_upgrade": unit_upgrade, "technology": tech.id},
        ),
    )


def researchable_techs(
    state: GameState,
    registry: StaticDataRegistry,
    player_id: str,
    *,
    without: str | None = None,
) -> list[TechnologyDef]:
    """Technologie z talii gracza, które może zbadać TERAZ (bezpośrednio albo po skipach).

    To samo kryterium co statusy ``available`` / ``skippable`` w :func:`tree_view`. Z ``without``
    liczy tak, jakby gracz NIE posiadał technologii ``without`` (Divert Funding: zwrócona
    technologia nie spełnia prerekwizytów, C_action_cards). Nie mutuje ``state``.
    """
    sim = state
    if without is not None:
        player = state.players[player_id]
        trimmed = player.model_copy(
            update={"technologies": [t for t in player.technologies if t != without]}
        )
        sim = state.model_copy(update={"players": {**state.players, player_id: trimmed}})
    owned = set(sim.players[player_id].technologies)
    planets = specialty_skip_options(sim, registry, player_id)
    result: list[TechnologyDef] = []
    for tech in tech_pool(sim, registry, player_id).values():
        if tech.id in owned or is_unresearchable(tech):
            continue
        missing = missing_prerequisites(sim, registry, player_id, tech)
        if not missing or _remaining_after_skips(sim, player_id, tech, missing, planets) <= 0:
            result.append(tech)
    return result


def aida_ready(state: GameState, player_id: str) -> bool:
    """Czy gracz może wyczerpać AI Development Algorithm (posiada i nie jest wyczerpana)."""
    player = state.players[player_id]
    return AIDA in player.technologies and AIDA not in player.exhausted_technologies


RELIC_SKIP_PREFIX = "relic:"  # skip z reliktu: ``relic:<id>`` (np. ``relic:prophetstears``)


def ignore_prerequisite_relics(state: GameState, player_id: str) -> list[str]:
    """Gotowe relikty gracza, które pozwalają zignorować 1 prerekwizyt przy badaniu.

    Hook FORBID punktu ``technology.ignore_prerequisite`` (zbiór id reliktów).
    """
    return sorted(
        rules_hooks.forbidden(rules_hooks.POINT_TECHNOLOGY_IGNORE_PREREQUISITE, state, player_id)
    )


# An "ignore 1 prerequisite" another player's component granted for ONE research (Doctor Carrina,
# RULES.md 62.26): effect ``RESEARCH_GRANT`` on the researcher, ``data.source`` = component key.
RESEARCH_GRANT = "technology:research_grant"
GRANT_SKIP_PREFIX = "grant:"  # skip ``grant:<component key>``


def granted_ignores(state: GameState, player_id: str) -> list[str]:
    """Component keys that let this research ignore 1 prerequisite."""
    return sorted({
        str(e.data.get("source")) for e in state.active_effects
        if e.key == RESEARCH_GRANT and e.owner == player_id
    })


def consume_research_grants(state: GameState, player_id: str) -> None:
    """The research ends (done or given up): unused grants are gone (MUTATES ``state``)."""
    from src.core import active_effects  # local: avoids an import cycle

    active_effects.remove_by_key(state, RESEARCH_GRANT, owner=player_id)


PAID_SKIP_PREFIX = "paid:"  # ``paid:<karta>|<planeta,planeta>|<tg>`` (Inheritance Systems)


def paid_ignore_cards(state: GameState, player_id: str) -> dict[str, int]:
    """``{karta: koszt}`` gotowych kart gracza, które za wyczerpanie i OSOBNĄ zapłatę ignorują
    wszystkie prerekwizyty (FORBID ``technology.paid_ignore_all``, wartości ``"<karta>:<koszt>"``).
    """
    player = state.players[player_id]
    found: dict[str, int] = {}
    for value in rules_hooks.forbidden(
        rules_hooks.POINT_TECHNOLOGY_PAID_IGNORE_ALL, state, player_id
    ):
        card, _, cost = str(value).partition(":")
        if card in player.technologies and card not in player.exhausted_technologies:
            found[card] = int(cost or 0)
    return dict(sorted(found.items()))


def _can_afford(state: GameState, registry: StaticDataRegistry, player_id: str, cost: int) -> bool:
    from src.core import economy, payment  # lokalnie: payment -> relic_planets -> ... (bez cyklu)

    values = payment.ready_planet_values(state, registry, player_id, "resources")
    total = sum(values.values()) + economy.affordable_trade_goods(
        state, player_id
    ) * payment.trade_good_value(state, player_id)
    return total >= cost


def parse_paid_skip(skip: str) -> tuple[str, list[str], int]:
    """``paid:<karta>|<planety>|<tg>`` -> ``(karta, planety, tg)``.

    Raises:
        ValueError: Zły format skipu.
    """
    card, _, rest = skip[len(PAID_SKIP_PREFIX):].partition("|")
    planets_raw, _, tg_raw = rest.partition("|")
    if not card or (tg_raw and not tg_raw.isdigit()):
        raise ValueError("Paid prerequisite skip must be 'paid:<card>|<planets>|<trade goods>'.")
    planets = [p for p in planets_raw.split(",") if p]
    return card, planets, int(tg_raw or 0)


@dataclass(frozen=True)
class ResearchPlan:
    """Zweryfikowane badanie: co gracz dostaje i co wyczerpuje."""

    tech_id: str
    exhaust_planets: tuple[str, ...]
    exhaust_aida: bool
    exhaust_relics: tuple[str, ...] = ()
    # Ile symboli zignorowano bez kosztu (Analytical) - notatka w feedzie przy badaniu.
    free_ignores: int = 0
    # Piechota zwracana do rezerwy za zignorowanie prerekwizytów ``(pozycja, strefa)`` (Omar).
    return_infantry: tuple[str, str] | None = None
    # Karta wyczerpana za zignorowanie wszystkich prerekwizytów i jej OSOBNA zapłata
    # ``(karta, planety, tg)`` (Inheritance Systems, RULES.md 62.12).
    paid_ignore: tuple[str, tuple[str, ...], int] | None = None
    # Przechwycona jednostka zwracana za zignorowanie prerekwizytów ``(typ, właściciel)``
    # (Riftmeld, RULES.md 62.17).
    return_captured: tuple[str, str] | None = None
    # Granted "ignore 1 prerequisite" the player chose to use (Doctor Carrina).
    grants: tuple[str, ...] = ()
    # Relic skips whose "ignore 1 prerequisite" is passive and never exhausts the relic
    # (PERMIT hook ``technology.ignore_prerequisite_passive``; PAX The Prophet's Tears).
    passive_relics: tuple[str, ...] = ()

    @property
    def reserved_planets(self) -> tuple[str, ...]:
        """Planety zużyte przez plan (specjalność, osobna zapłata) - nie płacą kosztu badania."""
        paid = self.paid_ignore[1] if self.paid_ignore is not None else ()
        return (*self.exhaust_planets, *paid)


def plan_research(
    state: GameState,
    registry: StaticDataRegistry,
    player_id: str,
    tech_id: str,
    skips: list[str],
) -> ResearchPlan:
    """Sprawdza legalność badania i wylicza, co trzeba wyczerpać (bez mutacji stanu).

    ``skips`` = planety ze specjalnością do wyczerpania (każda ignoruje 1 symbol swojego
    koloru) i opcjonalnie ``"aida"`` (dowolny 1 symbol, tylko dla ulepszeń jednostek).
    Zbędny skip (niczego nie pokrywa) jest błędem - gracz nie wyczerpuje planet na darmo.

    Raises:
        ValueError: Technologia spoza talii gracza / już posiadana, zły skip albo
            niespełnione prerekwizyty.
    """
    player = state.players.get(player_id)
    if player is None:
        raise ValueError(UNKNOWN_PLAYER_MESSAGE)
    pool = tech_pool(state, registry, player_id)
    tech = pool.get(tech_id)
    if tech is None:
        if tech_id in registry.technologies:
            raise ValueError("This technology is not in your technology deck.")
        raise ValueError(f"Unknown technology: {tech_id}")
    if tech_id in player.technologies and not research_replaced(state, player_id):
        raise ValueError(f"You already own {tech.name}.")
    if is_unresearchable(tech):
        raise ValueError(f"{tech.name} cannot be researched.")
    if len(set(skips)) != len(skips):
        raise ValueError("The same skip was selected twice.")

    missing = missing_prerequisites(state, registry, player_id, tech)
    planets = specialty_skip_options(state, registry, player_id)
    used_planets: list[str] = []
    used_relics: list[str] = []
    passive_relics: list[str] = []
    use_aida = False
    return_infantry: tuple[str, str] | None = None
    paid_ignore: tuple[str, tuple[str, ...], int] | None = None
    return_captured: tuple[str, str] | None = None
    used_grants: list[str] = []
    # Granted ignores apply LAST: they may ignore a symbol the player already has.
    skips = sorted(skips, key=lambda s: s.startswith(GRANT_SKIP_PREFIX))
    for skip in skips:
        if skip.startswith(GRANT_SKIP_PREFIX):
            source = skip[len(GRANT_SKIP_PREFIX):]
            if source not in granted_ignores(state, player_id):
                raise ValueError("Nobody lets you ignore a prerequisite with that card.")
            if not prerequisites(tech):
                raise ValueError(f"{tech.name} has no prerequisite to ignore.")
            color = max(missing, key=lambda c: missing[c], default=None)
            if color is not None and missing[color] > 0:
                missing[color] -= 1  # a fulfilled one may be ignored too (F_deepwrought)
            used_grants.append(source)
            continue
        if skip.startswith(CAPTURED_SKIP_PREFIX):
            owner = skip[len(CAPTURED_SKIP_PREFIX):]
            options = captured_skip_options(state, player_id, tech)
            if options.get(owner, 0) <= 0:
                raise ValueError("You have no such captured unit to return for this upgrade.")
            if return_captured is not None or not +missing:
                raise ValueError("Returning a captured unit would ignore nothing.")
            missing = Counter()
            return_captured = (str(upgraded_base_type(tech)), owner)
            continue
        if skip.startswith(PAID_SKIP_PREFIX):
            paid_ignore = _plan_paid_ignore(state, registry, player_id, skip, paid_ignore, missing)
            missing = Counter()
            continue
        if skip.startswith(INFANTRY_SKIP_PREFIX):
            position, _, zone = skip[len(INFANTRY_SKIP_PREFIX):].partition("|")
            if not infantry_skip_allowed(state, player_id, tech_id):
                raise ValueError(
                    "Returning infantry ignores prerequisites only of a technology another "
                    "player owns."
                )
            if (position, zone) not in infantry_locations(state, player_id):
                raise ValueError("You have no infantry there.")
            if return_infantry is not None or not +missing:
                raise ValueError("Returning infantry would ignore nothing.")
            missing = Counter()
            return_infantry = (position, zone)
            continue
        if skip.startswith(RELIC_SKIP_PREFIX):
            relic_id = skip[len(RELIC_SKIP_PREFIX):]
            if relic_id not in ignore_prerequisite_relics(state, player_id):
                raise ValueError("That relic cannot ignore a prerequisite right now.")
            color = max(missing, key=lambda c: missing[c], default=None)
            if color is None or missing[color] <= 0:
                raise ValueError("The relic would ignore nothing.")
            missing[color] -= 1
            if rules_hooks.permits(
                rules_hooks.POINT_TECHNOLOGY_IGNORE_PREREQUISITE_PASSIVE,
                state, player_id, {"relic": relic_id},
            ):
                passive_relics.append(relic_id)
            else:
                used_relics.append(relic_id)
            continue
        if skip == AIDA_SKIP:
            if UNIT_UPGRADE not in tech.types:
                raise ValueError("AI Development Algorithm only helps with unit upgrades.")
            if not aida_ready(state, player_id):
                raise ValueError("You cannot exhaust AI Development Algorithm.")
            color = max(missing, key=lambda c: missing[c], default=None)
            if color is None or missing[color] <= 0:
                raise ValueError("AI Development Algorithm would ignore nothing.")
            missing[color] -= 1
            use_aida = True
            continue
        if skip not in planets:
            raise ValueError(
                f"{skip} is not a ready planet of yours with a technology specialty."
            )
        covered = _covered_by(planets[skip], missing)
        if not +covered:
            raise ValueError(
                f"{skip}'s technology specialty does not match a missing prerequisite."
            )
        missing -= covered
        used_planets.append(skip)
    left = {c: n for c, n in missing.items() if n > 0}
    ignored = 0
    for _ in range(free_prerequisite_ignores(state, player_id, tech)):
        color = max(left, key=lambda c: left[c], default=None)
        if color is None:
            break
        left[color] -= 1
        ignored += 1
        if left[color] <= 0:
            del left[color]
    if left:
        text = ", ".join(f"{n}× {c.lower()}" for c, n in left.items())
        raise ValueError(f"Prerequisites not met for {tech.name}: missing {text}.")
    if paid_ignore is not None and set(paid_ignore[1]) & set(used_planets):
        raise ValueError("A planet exhausted for its technology specialty cannot also pay.")
    return ResearchPlan(
        tech_id, tuple(used_planets), use_aida, tuple(used_relics), free_ignores=ignored,
        return_infantry=return_infantry, paid_ignore=paid_ignore, return_captured=return_captured,
        grants=tuple(used_grants), passive_relics=tuple(passive_relics),
    )


def _plan_paid_ignore(
    state: GameState,
    registry: StaticDataRegistry,
    player_id: str,
    skip: str,
    current: tuple[str, tuple[str, ...], int] | None,
    missing: Counter[str],
) -> tuple[str, tuple[str, ...], int]:
    """Walidacja skipu ``paid:`` (Inheritance Systems): karta gotowa, zapłata pokrywa koszt."""
    from src.core import payment  # lokalnie: payment -> relic_planets -> ... (bez cyklu)

    card, planets, trade_goods = parse_paid_skip(skip)
    cards = paid_ignore_cards(state, player_id)
    if card not in cards:
        raise ValueError("That card cannot ignore prerequisites right now.")
    if current is not None or not +missing:
        raise ValueError("Ignoring all prerequisites would ignore nothing.")
    paid = payment.validate_payment(state, registry, player_id, "resources", planets, trade_goods)
    if paid < cards[card]:
        raise ValueError(f"Spend {cards[card]} resources to ignore the prerequisites "
                         f"(you chose {paid}).")
    return card, tuple(planets), trade_goods


def grant_technology(
    state: GameState, player_id: str, tech_id: str, *, replacement: bool = False
) -> None:
    """Dodaje technologię graczowi — JEDYNE miejsce zmiany ``PlayerState.technologies``.

    RULES.md 43.1a: badanie i „gain" przechodzą tędy, więc hook „gdy zdobywasz technologię"
    (np. dodatkowa technologia, zwrot kosztu) dopisujemy tu raz. Idempotentne (nie dubluje).
    Mutuje przekazany ``state`` (KLON roboczy wołającego); legalność sprawdza wołający.
    """
    player = state.players.get(player_id)
    if player is None:
        raise ValueError(UNKNOWN_PLAYER_MESSAGE)
    if tech_id in player.purged_technologies:
        raise ValueError("That technology was purged - it cannot be gained again.")
    if is_superseded_technology(tech_id):
        raise ValueError(
            "That technology was replaced by a newer printing and is not in the game."
        )
    if tech_id not in player.technologies:
        tech_ctx: dict[str, Any] = {"player": player_id, "technology": tech_id}
        if replacement:
            # A card swapped in for another (Genetic Memory): "after you gain" abilities such as
            # Nekro Acidos do not apply (F_jol_nar rin-the-masters-legacy-genetic-memory 4).
            tech_ctx["replacement"] = True
        triggers.fire(
            state,
            GameEvent.TECHNOLOGY_GAINED,
            Moment.WHEN,
            subject=player_id,
            ctx=tech_ctx,
        )
        player.technologies = [*player.technologies, tech_id]
        triggers.fire(
            state,
            GameEvent.TECHNOLOGY_GAINED,
            Moment.AFTER,
            subject=player_id,
            ctx=tech_ctx,
        )


def return_technology(state: GameState, player_id: str, tech_id: str) -> None:
    """Zwraca technologię do talii gracza (Divert Funding) - JEDYNE miejsce jej utraty.

    Karta wraca do talii, więc zniknie też z wyczerpanych: ponowne zdobycie daje ją gotową
    (C_action_cards, Divert Funding: „gain it readied"). Mutuje KLON roboczy wołającego.

    Raises:
        ValueError: Nieznany gracz albo gracz nie posiada tej technologii.
    """
    player = state.players.get(player_id)
    if player is None:
        raise ValueError(UNKNOWN_PLAYER_MESSAGE)
    if tech_id not in player.technologies:
        raise ValueError(f"You do not own the technology {tech_id}.")
    player.technologies = [t for t in player.technologies if t != tech_id]
    exhaust.ready_technology(state, player_id, tech_id)


def replace_technology(state: GameState, player_id: str, old: str, new: str) -> None:
    """Swaps an owned technology for one from the deck (Radical Advancement, RULES.md 62.26).

    Neither researching nor gaining: no ``TECHNOLOGY_GAINED`` (F_deepwrought radical 3). The old
    card returns to the deck, the new one enters play ready (MUTATES ``state``).

    Raises:
        ValueError: The old card is not owned, or the new one is owned / purged.
    """
    player = state.players.get(player_id)
    if player is None:
        raise ValueError(UNKNOWN_PLAYER_MESSAGE)
    if new in player.technologies or new in player.purged_technologies:
        raise ValueError("That technology is not in your technology deck.")
    if is_superseded_technology(new):
        raise ValueError(
            "That technology was replaced by a newer printing and is not in the game."
        )
    return_technology(state, player_id, old)
    player.technologies = [*player.technologies, new]


def flip_technology(state: GameState, player_id: str, old: str, new: str) -> None:
    """Flips a double-sided technology card (Planesplitter / Neural Parasite, RULES.md 62.30):
    the same card, other side - neither gained nor researched (no ``TECHNOLOGY_GAINED``); the
    exhausted state stays with the card. MUTATES ``state``; nothing when ``old`` is not owned."""
    player = state.players[player_id]
    if old not in player.technologies:
        return
    if is_superseded_technology(new):
        raise ValueError(
            "That technology was replaced by a newer printing and is not in the game."
        )
    player.technologies = [new if t == old else t for t in player.technologies]
    exhaust.flip_exhausted_technology(state, player_id, old, new)


def is_unresearchable(tech: TechnologyDef) -> bool:
    """The card text forbids researching it ("This technology cannot be researched." - only
    "gain" effects give it, F_firmament x-neural-parasite 1, x-planesplitter 5)."""
    return "cannot be researched" in (tech.text or "").lower()


def purge_from_deck(state: GameState, player_id: str, tech_id: str) -> None:
    """Purges a card still in the deck (Wave Function Collapse): never gained again."""
    player = state.players[player_id]
    if tech_id not in player.purged_technologies:
        player.purged_technologies = [*player.purged_technologies, tech_id]


def purge_technology(state: GameState, player_id: str, tech_id: str) -> None:
    """Purges an owned technology (Vaults of the Heir, RULES.md 62.23) - out of the game for good.

    The card leaves the play area (exhausted ones too - F_mahact vaults 1.1) and joins
    ``purged_technologies``, so it is never gained again (2). Purging a unit upgrade that the
    unit needs to exist (War Sun) removes those units from the board (4).

    Raises:
        ValueError: Unknown player or the player does not own the technology.
    """
    player = state.players.get(player_id)
    if player is None:
        raise ValueError(UNKNOWN_PLAYER_MESSAGE)
    if tech_id not in player.technologies:
        raise ValueError(f"You do not own the technology {tech_id}.")
    player.technologies = [t for t in player.technologies if t != tech_id]
    exhaust.ready_technology(state, player_id, tech_id)
    if tech_id not in player.purged_technologies:
        player.purged_technologies = [*player.purged_technologies, tech_id]
    registry = rules_hooks.bound_registry()
    if registry is None:
        return
    from src.core import unit_ops  # local: unit_ops -> triggers -> hooks -> technology
    from src.core.unit_ops import UnitCause

    needs_tech = {
        unit.base_type for unit in registry.units.values()
        if unit.base_type == "warsun" and unit.required_tech_id == tech_id
    }
    for base_type in sorted(needs_tech):
        for system in state.systems.values():
            count = system.space_units.get(player_id, {}).get(base_type, 0)
            if count > 0:
                unit_ops.remove_units(
                    state, system, "space", player_id, base_type, count, UnitCause.REMOVED
                )


# Valefar Assimilator tokens (RULES.md 62.24): assimilator tech ids that copy another card.
ASSIMILATORS: tuple[str, ...] = ("vax", "vay")


def add_setup_technologies(state: GameState, player_id: str, tech_ids: list[str]) -> None:
    """Technologies a faction begins the game with, added during setup WITHOUT
    ``TECHNOLOGY_GAINED`` (setup is not a gain - the Nekro's Valefar Assimilators, RULES.md
    62.24). Idempotent."""
    player = state.players[player_id]
    superseded = [t for t in tech_ids if is_superseded_technology(t)]
    if superseded:
        raise ValueError(
            "That technology was replaced by a newer printing and is not in the game: "
            + ", ".join(superseded)
        )
    missing = [t for t in tech_ids if t not in player.technologies]
    player.technologies = [*player.technologies, *missing]


def assimilate(state: GameState, player_id: str, token: str, tech_id: str) -> None:
    """Places a Valefar Assimilator ``token`` (``vax``/``vay``) on ``tech_id`` (RULES.md 62.24).

    The copied id joins ``technologies`` (the assimilator "gains that technology's text" - unit
    variants, hook sources, objectives read it from there) WITHOUT ``TECHNOLOGY_GAINED``: placing
    a token is not gaining a technology (F_nekro nekro-acidos 2). A token already copying another
    card moves (the previous copy is lost first - valefar-assimilator 1). The copy takes the
    assimilator's exhausted state (2). Legality (owner, faction technology) is checked by the
    caller. Mutates the caller's working clone.

    Raises:
        ValueError: Unknown player, token not owned, or the card already carries a token.
    """
    player = state.players.get(player_id)
    if player is None:
        raise ValueError(UNKNOWN_PLAYER_MESSAGE)
    if token not in player.technologies:
        raise ValueError("You do not own that Valefar Assimilator.")
    if is_superseded_technology(tech_id):
        raise ValueError(
            "That technology was replaced by a newer printing and is not in the game."
        )
    if tech_id in player.assimilated.values() or tech_id in player.technologies:
        raise ValueError("That technology already has an assimilator token.")
    if token in player.assimilated:
        release_assimilated(state, player_id, token, settle=False)
    player.assimilated = {**player.assimilated, token: tech_id}
    player.technologies = [*player.technologies, tech_id]
    registry = rules_hooks.bound_registry()
    if registry is not None:
        settle_card_infantry(state, registry, player_id)
    if token in player.exhausted_technologies:
        exhaust.exhaust_technology(state, player_id, token)


def release_assimilated(
    state: GameState, player_id: str, token: str, *, settle: bool = True
) -> str | None:
    """Removes the Valefar Assimilator ``token`` from its copied card (RULES.md 62.24).

    The copied id leaves ``technologies`` and the exhausted list (the assimilator keeps its own
    state - valefar-assimilator 2). Losing a war sun upgrade without the generic one removes the
    player's war suns from the board (11.2, R_technology); space docks that stop floating (a lost
    Floating Factory II) land on planets (11.1); units on a lost infantry upgrade card fall back
    to the card still in effect or return to reinforcements (11.5) - ``settle=False`` when the
    token moves to another card (``assimilate`` settles after the new copy). Returns the
    released tech id.
    """
    player = state.players.get(player_id)
    if player is None or token not in player.assimilated:
        return None
    copied = player.assimilated[token]
    player.assimilated = {k: v for k, v in player.assimilated.items() if k != token}
    player.technologies = [t for t in player.technologies if t != copied]
    exhaust.forget_technology(state, player_id, copied)
    registry = rules_hooks.bound_registry()
    if registry is not None:
        _remove_war_suns_without_upgrade(state, registry, player_id, copied)
    land_stranded_docks(state, player_id)
    if settle and registry is not None:
        settle_card_infantry(state, registry, player_id)
    return copied


_DOCK = "spacedock"


def _dock_planets(state: GameState, player_id: str, position: str) -> list[str]:
    """Planets the player controls in the system that hold no space dock of theirs (one space
    dock per planet)."""
    from src.core import rules_hooks

    reg = rules_hooks.bound_registry()
    system = state.systems[position]
    return sorted(
        planet for planet, owner in system.planet_owners.items()
        if owner == player_id
        and not any(
            count > 0 and (is_space_dock(bt, reg) if reg is not None else bt == "spacedock")
            for bt, count in system.planet_units.get(planet, {}).get(player_id, {}).items()
        )
    )


def _stranded_docks(state: GameState, player_id: str) -> dict[str, int]:
    """``{position: count}`` of the player's space docks in a space area that no longer float."""
    from src.core import floating_structures  # local: floating_structures -> ship_roles -> combat

    if player_id not in state.players or floating_structures.floats(state, player_id, _DOCK):
        return {}
    return {
        pos: n for pos, system in sorted(state.systems.items())
        if (n := system.space_units.get(player_id, {}).get(_DOCK, 0)) > 0
    }


def stranded_structure_choices(
    state: GameState, player_id: str
) -> dict[str, tuple[int, list[str]]]:
    """Systems where landing the player's stranded space docks is a real choice: ``{position:
    (docks, eligible planets)}`` - more eligible planets than docks (valefar-assimilator 11.1)."""
    found: dict[str, tuple[int, list[str]]] = {}
    for position, count in _stranded_docks(state, player_id).items():
        planets = _dock_planets(state, player_id, position)
        if len(planets) > count:
            found[position] = (count, planets)
    return found


def land_docks(state: GameState, player_id: str, position: str, planets: list[str]) -> None:
    """Places the stranded docks of ``position`` on ``planets`` (one each), the rest return to
    reinforcements (MUTATES). Raises ``ValueError`` for an illegal planet."""
    from src.core import unit_ops  # local: unit_ops -> triggers -> hooks -> technology

    count = _stranded_docks(state, player_id).get(position, 0)
    legal = _dock_planets(state, player_id, position)
    if len(set(planets)) != len(planets) or any(p not in legal for p in planets):
        raise ValueError("Choose planets you control in that system without your space dock.")
    if len(planets) != min(count, len(legal)):
        raise ValueError(f"Choose {min(count, len(legal))} planet(s) for your space docks.")
    system = state.systems[position]
    for planet in planets:
        unit_ops.transfer_units(state, system, "space", system, planet, player_id, _DOCK, 1)
    rest = count - len(planets)
    if rest > 0:
        unit_ops.remove_units(state, system, "space", player_id, _DOCK, rest,
                              unit_ops.UnitCause.REMOVED)


def land_stranded_docks(state: GameState, player_id: str) -> None:
    """Space docks that stopped floating (a lost copied Floating Factory II) land on a planet the
    player controls in that system, else return to reinforcements (F_nekro valefar-assimilator
    11.1). Only where nothing is to decide - more eligible planets than docks is the player's
    choice (``stranded_structure_choices``). MUTATES."""
    for position, count in _stranded_docks(state, player_id).items():
        planets = _dock_planets(state, player_id, position)
        if len(planets) <= count:
            land_docks(state, player_id, position, planets)


def settle_card_infantry(
    state: GameState, registry: StaticDataRegistry, player_id: str
) -> None:
    """Units waiting on an infantry upgrade card stay on the card now in effect (a faction one
    before the generic one); with no infantry upgrade left they return to reinforcements
    (F_nekro valefar-assimilator 6.2, 11.5). MUTATES."""
    from src.core.combat import resolve_unit_variant  # local: combat imports rules_hooks

    player = state.players.get(player_id)
    if player is None or player.infantry_ii_on_card <= 0:
        return
    unit = resolve_unit_variant(
        registry, player.faction, player.technologies, "infantry",
        player.breakthrough_unlocked, player.breakthrough_flipped,
    )
    if unit is None or not unit.required_tech_id:
        player.infantry_ii_on_card = 0


def _remove_war_suns_without_upgrade(
    state: GameState, registry: StaticDataRegistry, player_id: str, tech_id: str
) -> None:
    """War suns need their upgrade to exist (R_technology): losing the only war sun upgrade
    removes every war sun of the player from the board."""
    from src.core import unit_ops  # local: unit_ops -> triggers -> hooks -> technology
    from src.core.combat import resolve_unit_variant
    from src.core.unit_ops import UnitCause

    player = state.players[player_id]
    lost = {
        unit.base_type for unit in registry.units.values()
        if unit.base_type == "warsun" and unit.required_tech_id == tech_id
    }
    for base_type in sorted(lost):
        kept = resolve_unit_variant(
            registry, player.faction, player.technologies, base_type,
            player.breakthrough_unlocked, player.breakthrough_flipped,
        )
        if kept is not None and kept.required_tech_id is not None:
            continue  # another war sun upgrade (generic) keeps them on the board
        for system in state.systems.values():
            count = system.space_units.get(player_id, {}).get(base_type, 0)
            if count > 0:
                unit_ops.remove_units(
                    state, system, "space", player_id, base_type, count, UnitCause.REMOVED
                )


def owned_cards(state: GameState, player_id: str) -> list[str]:
    """Technology cards the player OWNS: ``technologies`` without Valefar copies (the assimilator
    card counts itself, whatever it copies - C_agendas antiintellectual-revolution 2)."""
    player = state.players[player_id]
    copies = set(player.assimilated.values())
    return [t for t in player.technologies if t not in copies]


def _unit_upgrade_flag(tech_id: str) -> str:
    """``"true"`` dla ulepszenia jednostki (technologia bez koloru) - filtr ``where`` hooków."""
    registry = rules_hooks.bound_registry()
    tech = registry.technologies.get(tech_id) if registry is not None else None
    return "true" if tech is not None and not tech.types else "false"


def plan_with_skips(
    state: GameState,
    registry: StaticDataRegistry,
    player_id: str,
    tech_id: str,
    skips: list[str],
) -> ResearchPlan | None:
    """Plan badania z NAJMNIEJSZYM podzbiorem skipów, które gracz zgodził się wyczerpać.

    Dla badań poza oknem karty Technology (agendy, Technology Rider - C_agendas,
    C_action_cards): gracz wskazuje planety ze specjalnością / AI Development Algorithm raz,
    a silnik przypisuje je do technologii. ``None`` - nie da się zbadać nawet ze wszystkimi.
    """
    from itertools import combinations

    tech = registry.technologies.get(tech_id)
    # Więcej skipów niż symboli prerekwizytów nic nie da (zbędny skip = błąd planu).
    most = min(
        len(skips),
        sum(required_prerequisites(state, player_id, tech).values())
        if tech is not None else 0,
    )
    for size in range(most + 1):
        for subset in combinations(skips, size):
            try:
                return plan_research(state, registry, player_id, tech_id, list(subset))
            except ValueError:
                continue
    return None


def skip_choices(
    state: GameState, registry: StaticDataRegistry, player_id: str
) -> list[tuple[str, str]]:
    """``(wartość, opis)`` skipów gracza: gotowe planety ze specjalnością i AIDA (jeśli gotowe)."""
    found: list[tuple[str, str]] = []
    for planet, colors in specialty_planets(state, registry, player_id).items():
        info = registry.planets.get(planet)
        name = info.name if info is not None and info.name else planet
        found.append((planet, f"{name} ({'/'.join(c.lower() for c in colors)})"))
    if aida_ready(state, player_id):
        found.append((AIDA_SKIP, "AI Development Algorithm (unit upgrades)"))
    if rules_hooks.hooks_at(rules_hooks.POINT_TECHNOLOGY_INFANTRY_SKIP, state, player_id):
        for position, zone in infantry_locations(state, player_id):
            info = registry.planets.get(zone)
            where = info.name if info is not None and info.name else f"space ({position})"
            found.append((
                f"{INFANTRY_SKIP_PREFIX}{position}|{zone}",
                f"Return 1 infantry from {where} (a technology another player owns)",
            ))
    return found


def _captured_skip_view(
    state: GameState, player_id: str, tech: TechnologyDef
) -> list[dict[str, Any]]:
    """Opcje Riftmeld dla UI: chip jednostki pierwotnego właściciela (żeton: przechwytujący)."""
    base_type = upgraded_base_type(tech)
    out: list[dict[str, Any]] = []
    for owner, count in captured_skip_options(state, player_id, tech).items():
        who = state.players.get(owner if owner in state.players else player_id)
        out.append({
            "value": f"{CAPTURED_SKIP_PREFIX}{owner}",
            "unit": base_type,
            "count": count,
            "player": owner,
            "faction": who.faction if who is not None else None,
            "color": who.color if who is not None else None,
        })
    return out


def apply_research(
    state: GameState, player_id: str, plan: ResearchPlan | None, *, force: bool = False
) -> None:
    """Dodaje technologię i wyczerpuje planety/AIDA z planu (mutuje KLON stanu).

    ``plan=None`` is a research replaced by another effect (Propagation): no technology,
    prerequisites or skips — only the same events in the same order and the replacement.

    ``force=True``: this research HAPPENS even if a faction ability would replace it. Only a
    card that says so (The Prophet's Tears ACTION: "Faction abilities cannot prevent you from
    researching these technologies", C_relics [C]) passes it; every other research keeps the
    Propagation replacement. A forced research of a player whose research is normally replaced
    never triggers an "after a player researches" ability (``F_nekro.md`` 40): no
    ``TECHNOLOGY_RESEARCH``/AFTER and no ``last_research`` trace; the "when" ability
    (``F_nekro.md`` 38) still fires.
    """
    if plan is None and not research_replaced(state, player_id):
        raise ValueError("Choose a technology to research.")
    if plan is None and force:
        raise ValueError("A forced research needs a technology.")
    research_ctx: dict[str, Any] = {"player": player_id}
    if plan is not None:
        research_ctx["technology"] = plan.tech_id
        research_ctx["unit_upgrade"] = _unit_upgrade_flag(plan.tech_id)
        if plan.passive_relics:
            # One research = one use: a passive relic skip consumes the relic's passive for
            # this research (the draw offer reads this plan fact, never the exhausted state).
            research_ctx["passive_relics"] = list(plan.passive_relics)
    granted_by = {
        str(e.data.get("source")): str(e.data.get("by")) for e in state.active_effects
        if e.key == RESEARCH_GRANT and e.owner == player_id
    }
    consume_research_grants(state, player_id)
    if plan is not None and plan.grants:
        research_ctx["granted_by"] = {s: granted_by.get(s) for s in plan.grants}
    triggers.fire(
        state,
        GameEvent.TECHNOLOGY_RESEARCH,
        Moment.WHEN,
        subject=player_id,
        ctx=research_ctx,
    )
    replaced = research_replaced(state, player_id)
    if replaced and not force:
        # Propagation (RULES.md 62.24): "Gain 3 command tokens instead" - no technology, nothing
        # spent on prerequisites, no "after research" triggers (F_nekro propagation 3).
        replaced_ctx: dict[str, Any] = {
            "player": player_id, "ability": RESEARCH_REPLACED, "target": player_id,
        }
        if plan is not None:
            replaced_ctx["technology"] = plan.tech_id
        triggers.fire(
            state, GameEvent.FACTION_ABILITY_USED, Moment.AFTER, subject=player_id,
            ctx=replaced_ctx,
        )
        return
    assert plan is not None  # a plan-less research is only the replaced branch above
    grant_technology(state, player_id, plan.tech_id)
    if plan.free_ignores:
        from src.core import ability_notes  # lokalnie: unika cyklu importów

        tech = rules_hooks.bound_registry().technologies.get(plan.tech_id)
        name = tech.name if tech is not None else plan.tech_id
        ability_notes.note_point(
            state, player_id, rules_hooks.POINT_TECHNOLOGY_FREE_IGNORES,
            f"ignored {plan.free_ignores} prerequisite(s) of {name}",
        )
    # Psychoarchaeology: użycie specjalności nie wyczerpuje planet (hook PERMIT).
    if not rules_hooks.permits(rules_hooks.POINT_TECHNOLOGY_SPECIALTY_FREE, state, player_id):
        exhaust.exhaust_planets(state, player_id, plan.exhaust_planets)
    if plan.exhaust_aida:
        exhaust.exhaust_technology(state, player_id, AIDA)
    if plan.return_infantry is not None:
        from src.core import ability_notes, unit_ops  # lokalnie: unika cyklu importów

        position, zone = plan.return_infantry
        unit_ops.remove_units(state, state.systems[position], zone, player_id, "infantry", 1)
        ability_notes.note_point(
            state, player_id, rules_hooks.POINT_TECHNOLOGY_INFANTRY_SKIP,
            "returned 1 infantry to ignore prerequisites",
        )
    if plan.return_captured is not None:
        from src.core import ability_notes, capture  # lokalnie: unika cyklu importów

        base_type, owner = plan.return_captured
        capture.spend_captured(state, player_id, base_type, owner)
        ability_notes.note_point(
            state, player_id, rules_hooks.POINT_TECHNOLOGY_CAPTURED_SKIP,
            f"returned 1 captured {base_type} to ignore all prerequisites",
        )
    # Plan.exhaust_relics is the central exhaustion point for relic skips; a passive relic skip
    # (ResearchPlan.passive_relics, PERMIT technology.ignore_prerequisite_passive) is the explicit
    # hook-point exception and is deliberately absent from this loop.
    for relic_id in plan.exhaust_relics:
        exhaust.exhaust_relic(state, player_id, relic_id)
    if plan.paid_ignore is not None:
        from src.core import ability_notes, payment  # lokalnie: unika cyklu importów

        card, planets, trade_goods = plan.paid_ignore
        exhaust.exhaust_technology(state, player_id, card)
        payment.apply_payment(state, player_id, list(planets), trade_goods)
        ability_notes.note(state, player_id, f"technologies:{card}",
                           "ignored all prerequisites")
    # Ślad dla okien „after <gracz> researches a technology" (Research Agreement, RULES.md 62.3);
    # zeruje go ``action_budget.clear_reaction_traces`` przy następnej akcji. A forced research of
    # a player whose research is normally replaced skips it: F_nekro.md 40 - "after a player
    # researches" never triggers for the Nekro player.
    if not replaced:
        state.last_research = [
            *state.last_research, {"player": player_id, "technology": plan.tech_id}
        ]
        triggers.fire(
            state,
            GameEvent.TECHNOLOGY_RESEARCH,
            Moment.AFTER,
            subject=player_id,
            ctx=research_ctx,
        )


# ``FACTION_ABILITY_USED`` ability of a research replaced by another effect (Propagation).
RESEARCH_REPLACED = "technology:research_replaced"


def research_replaced(state: GameState, player_id: str) -> bool:
    """Czy badanie gracza zastępuje inny efekt (Propagation: hook PERMIT - RULES.md 62.24)."""
    return rules_hooks.permits(rules_hooks.POINT_TECHNOLOGY_RESEARCH_REPLACED, state, player_id)


def enabled_replacement_grant(
    state: GameState, registry: StaticDataRegistry, player_id: str
) -> tuple[str, int] | None:
    """Name of the PERMIT hook replacing this player's research and the command tokens it
    really gives (the hook's own count, capped by reinforcements - never a second number).

    ``None`` when no replacement is active.
    """
    if not research_replaced(state, player_id):
        return None
    name = ""
    for hook in rules_hooks.hooks_at(
        rules_hooks.POINT_TECHNOLOGY_RESEARCH_REPLACED, state, player_id
    ):
        if hook.kind is not rules_hooks.HookKind.PERMIT or hook.covers is None:
            continue
        if not hook.fn(state, player_id, {}):
            continue
        category, _, component_id = hook.covers.partition(":")
        ability = registry.abilities.get(component_id) if category == "abilities" else None
        if ability is not None:
            name = ability.name or component_id
            break
    if not name:
        return None
    tokens = max(
        0,
        rules_hooks.modify(
            rules_hooks.POINT_TECHNOLOGY_RESEARCH_REPLACED_TOKENS,
            state,
            player_id,
            0,
        ),
    )
    return name, tokens


def replaced_research_tokens(
    state: GameState, registry: StaticDataRegistry, player_id: str, *, prior: int = 0
) -> int:
    """Command tokens the next replaced research really gains after ``prior`` of them.

    Each research gains the replacement's count capped by the reinforcements left when it is
    resolved, so for example 5 tokens in reinforcements give 3 for the first research and 2 for
    the second (0 when nothing is left)."""
    found = enabled_replacement_grant(state, registry, player_id)
    if found is None:
        return 0
    per = found[1]
    left = max(0, command_tokens.reinforcements(state, player_id) - per * max(0, prior))
    return min(per, left)


def apply_replaced_researches(state: GameState, player_id: str, count: int) -> None:
    """Resolve ``count`` researches that another effect replaces (Propagation): one set of
    events per research, no technology, prerequisites or skips."""
    if isinstance(count, bool) or not isinstance(count, int) or count < 0:
        raise ValueError("The number of researches must be a non-negative whole number.")
    if not research_replaced(state, player_id):
        raise ValueError("This player's research is not replaced.")
    for _ in range(count):
        apply_research(state, player_id, None)


def replaced_research_info(
    state: GameState, registry: StaticDataRegistry, player_id: str
) -> dict[str, Any] | None:
    """The ``replaced`` research view fact: the replacing ability and the tokens it really
    gains (the hook's count, R_command_tokens)."""
    found = enabled_replacement_grant(state, registry, player_id)
    if found is None:
        return None
    name, tokens = found
    return {"name": name, "tokens": tokens}


def research_with_cost(
    state: GameState,
    registry: StaticDataRegistry,
    player_id: str,
    tech_id: str | None,
    skips: list[str],
    *,
    cost: int,
    planets: list[str] | tuple[str, ...] = (),
    trade_goods: int = 0,
    trade_goods_only: bool = False,
    discounts: tuple[str, ...] | list[str] = (),
    compound_planet: str | None = None,
    consume_discount_when_free: bool = False,
) -> str | None:
    """THE paid research path: the Technology card and component research offers.

    Validates the technology, prerequisites and skips unless ``research_replaced``; pays the
    cost (the compound planet may pay instead of resources when not replaced); then
    ``apply_research`` fires the same events in the same order. A replaced research needs no
    technology: a payload still naming one is read as the new answer (never fails).

    ``consume_discount_when_free`` keeps the pre-central behaviour of a component research at
    cost 0: it still spends a waiting research discount (``pay_research``); the Technology card
    skipped payment at cost 0 and leaves the discount for a later paid research.

    Returns the researched technology id, or ``None`` when the research was replaced.

    Raises:
        ValueError: Missing technology or prerequisites (not replaced), bad payment.
    """
    replaced = research_replaced(state, player_id)
    plan: ResearchPlan | None = None
    if replaced:
        if tech_id is not None and not isinstance(tech_id, str):
            raise ValueError("Choose a technology to research.")
    else:
        if not isinstance(tech_id, str) or not tech_id:
            raise ValueError("Choose a technology to research.")
        plan = plan_research(state, registry, player_id, tech_id, skips)
    compound = compound_planet if isinstance(compound_planet, str) and compound_planet else None
    # A replaced research has no technology (plan is None), so Specialist Compounds cannot match
    # a colour and an old payload's compound_planet uses the normal resource payment instead.
    if cost > 0 and compound is not None and plan is not None:
        validate_specialty_payment(state, registry, player_id, plan, compound)
        exhaust.exhaust_planets(state, player_id, (compound,))
    elif cost > 0 or consume_discount_when_free:
        # Centralna zapłata (zniżka Doctor Sucaban, ślad dla okien po zapłacie - RULES.md 62.3).
        pay_research(
            state, registry, player_id, cost, list(planets), trade_goods,
            skip_planets=plan.reserved_planets if plan is not None else (),
            trade_goods_only=trade_goods_only,
            discounts=discounts,
        )
    apply_research(state, player_id, plan)
    return None if plan is None else plan.tech_id


def research(
    state: GameState,
    registry: StaticDataRegistry,
    player_id: str,
    tech_id: str | None,
    skips: list[str] | None = None,
) -> GameState:
    """Czyste badanie technologii: walidacja + nowy stan (bez kosztu zasobów - to karta)."""
    new_state = state.clone()
    research_with_cost(
        new_state, registry, player_id, tech_id, list(skips or []),
        cost=0, planets=[], trade_goods=0,
    )
    return new_state


def gain_technology(state: GameState, registry: StaticDataRegistry, player_id: str,
                    tech_id: str) -> GameState:
    """„Gain" technologii: z talii gracza, IGNORUJĄC prerekwizyty (R_technology)."""
    if tech_id not in tech_pool(state, registry, player_id):
        raise ValueError("This technology is not in your technology deck.")
    if tech_id in state.players[player_id].technologies:
        raise ValueError("You already own this technology.")
    new_state = state.clone()
    grant_technology(new_state, player_id, tech_id)
    return new_state


def tree_view(
    state: GameState, registry: StaticDataRegistry, player_id: str
) -> list[dict[str, Any]]:
    """Talia technologii gracza jako dane dla drzewa w UI (kolumny = kolory + ulepszenia).

    Status kafla: ``owned`` / ``exhausted`` (posiadana i wyczerpana) / ``available`` (spełnia
    prerekwizyty bez skipów) / ``skippable`` (brakuje symboli, które pokryją gotowe planety ze
    specjalnością lub AIDA) / ``locked``. ``missing`` = brakujące kolory przed skipami.
    """
    player = state.players[player_id]
    planets = specialty_skip_options(state, registry, player_id)
    rows: list[dict[str, Any]] = []
    for tech in tech_pool(state, registry, player_id).values():
        missing = missing_prerequisites(state, registry, player_id, tech)
        if tech.id in player.technologies:
            status = "exhausted" if tech.id in player.exhausted_technologies else "owned"
        elif is_unresearchable(tech):
            status = "locked"  # only "gain" effects give it (RULES.md 62.30)
        elif not missing:
            status = "available"
        elif not (shown := _after_free_ignores(state, player_id, tech, missing, planets)):
            status = "available"  # darmowe ignorowanie pokrywa wszystko (Analytical)
            missing = shown
        else:
            # Jedno wyczerpanie planety pokrywa po jednym symbolu na każdą jej specjalność.
            remaining = _remaining_after_skips(state, player_id, tech, missing, planets)
            status = "skippable" if remaining <= 0 else "locked"
            missing = shown
        rows.append(
            {
                "id": tech.id,
                "name": tech.name,
                "color": tech_color(tech),
                "unitUpgrade": UNIT_UPGRADE in tech.types,
                "faction": tech.faction,
                "baseUpgrade": tech.base_upgrade,
                "prerequisites": [
                    PREREQ_COLOR[ch] for ch in (tech.requirements or "") if ch in PREREQ_COLOR
                ],
                "missing": dict(missing),
                "status": status,
                # Brother Omar: zwrot piechoty ignoruje prerekwizyty tej technologii (RULES 62.10).
                "infantrySkip": status == "skippable" and _infantry_skip_ready(
                    state, player_id, tech
                ),
                # Riftmeld: przechwycone jednostki do zwrotu (skip ``captured:<właściciel>``).
                "capturedSkips": _captured_skip_view(state, player_id, tech)
                if status == "skippable" else [],
            }
        )
    return rows


# ------------------------------------------------- koszt badania: zniżki i płatność planetą

# Efekt zniżki kosztu NASTĘPNEGO płatnego badania gracza (data: ``amount``); Doctor Sucaban.
RESEARCH_DISCOUNT = "technology:research_discount"


def research_discount(state: GameState, player_id: str) -> int:
    """Suma zniżek kosztu najbliższego płatnego badania gracza (efekty ``RESEARCH_DISCOUNT``)."""
    return sum(
        int(e.data.get("amount", 0)) for e in state.active_effects
        if e.key == RESEARCH_DISCOUNT and e.owner == player_id
    )


def consume_research_discount(state: GameState, player_id: str) -> None:
    """Zniżka zużyta przy zapłacie badania (MUTUJE klon)."""
    from src.core import active_effects  # lokalnie: unika cyklu importów

    active_effects.remove_by_key(state, RESEARCH_DISCOUNT, owner=player_id)


def specialty_payment_planets(
    state: GameState, registry: StaticDataRegistry, player_id: str
) -> dict[str, list[str]]:
    """Gotowe planety, którymi wolno ZAPŁACIĆ za badanie z karty Technology (Specialist Compounds).

    Hook PERMIT ``technology.specialty_pays``; kolory = specjalności planety rozszerzone o parę
    synergii gracza (F_jol_nar specialized-compounds/1: planeta z żółtą specjalnością płaci za
    zieloną technologię i odwrotnie). Pusty słownik, gdy gracz nie ma tej zdolności.
    """
    if not rules_hooks.permits(rules_hooks.POINT_TECHNOLOGY_SPECIALTY_PAYS, state, player_id):
        return {}
    pair = synergy(state, registry, player_id) or ()
    exhausted = set(state.players[player_id].exhausted_planets)
    result: dict[str, list[str]] = {}
    for system in state.systems.values():
        for planet_id, owner in system.planet_owners.items():
            if owner != player_id or planet_id in exhausted:
                continue
            stats = planet_stats(state, registry, planet_id)
            if stats is not None and stats.tech_specialties:
                colors = [s.upper() for s in stats.tech_specialties]
                if any(c in pair for c in colors):
                    colors += [c for c in pair if c not in colors]
                result[planet_id] = colors
    return result


def validate_specialty_payment(
    state: GameState,
    registry: StaticDataRegistry,
    player_id: str,
    plan: ResearchPlan,
    planet_id: str,
) -> None:
    """Sprawdza płatność planetą ze specjalnością (Specialist Compounds, RULES.md 62.3).

    Raises:
        ValueError: Brak zdolności, ulepszenie jednostki, zły kolor albo planeta użyta jako skip.
    """
    planets = specialty_payment_planets(state, registry, player_id)
    if planet_id not in planets:
        raise ValueError("That planet cannot pay for this research with its technology specialty.")
    tech = registry.technologies.get(plan.tech_id)
    if tech is None or UNIT_UPGRADE in tech.types:
        raise ValueError("A technology specialty cannot pay for a unit upgrade.")
    if tech_color(tech) not in planets[planet_id]:
        raise ValueError("The planet's technology specialty must match the technology's color.")
    if planet_id in plan.reserved_planets:
        raise ValueError("The same planet cannot both ignore a prerequisite and pay.")


# ``FACTION_ABILITY_USED`` ability: a holder's -1 resource discount was used (``target``).
DISCOUNT_USED = "technology:cost_discount_used"


def cost_discounts(state: GameState, player_id: str) -> list[str]:
    """Players whose "-1 resource" research discount ``player_id`` may use (Aello)."""
    return sorted(
        rules_hooks.forbidden(rules_hooks.POINT_TECHNOLOGY_COST_DISCOUNTS, state, player_id)
    )


def _apply_cost_discounts(
    state: GameState, player_id: str, cost: int, discounts: tuple[str, ...] | list[str]
) -> None:
    """Validates the chosen discounts and tells each holder (MUTATES ``state``)."""
    from src.core import triggers  # local: triggers imports hooks that import this module

    available = cost_discounts(state, player_id)
    if len(set(discounts)) != len(discounts) or any(d not in available for d in discounts):
        raise ValueError("That research discount is not available to you.")
    if len(discounts) > cost:
        raise ValueError("The discounts cannot reduce the cost below 0.")
    for holder in discounts:
        triggers.fire(
            state, GameEvent.FACTION_ABILITY_USED, Moment.AFTER, subject=player_id,
            ctx={"player": player_id, "ability": DISCOUNT_USED, "target": holder},
            open_window=False,  # resolved inside a research step that opens its own window
        )


def pay_research(
    state: GameState,
    registry: StaticDataRegistry,
    player_id: str,
    cost: int,
    planets: list[str],
    trade_goods: int,
    *,
    skip_planets: tuple[str, ...] = (),
    trade_goods_only: bool = False,
    discounts: tuple[str, ...] | list[str] = (),
) -> int:
    """JEDYNE miejsce zapłaty zasobami za badanie (RULES.md 43.1a; karta Technology, Reveal
    Prototype, Enigmatic Device, Focused Research). MUTUJE klon. Zwraca koszt po zniżkach.

    ``trade_goods_only`` (Focused Research: „Spend 4 trade goods”): płaci się wyłącznie TG, w
    kwocie kosztu po zniżce. TG wydane jak zasoby to wydawanie zasobów (R_trade_goods: „spend a
    trade good as if it were one resource”) - decyzja użytkownika 2026-11-12.

    Odejmuje zniżkę (Doctor Sucaban przed zapłatą), płaci i zostawia ślad
    ``GameState.last_research_payment`` - okno „when a player spends resources to research” dla
    zdolności użytych zaraz po zapłacie (zwrot, RULES.md 62.3).

    Raises:
        ValueError: Planeta skipu płaci jednocześnie albo za mało zasobów.
    """
    from src.core import (
        payment,  # lokalnie: payment -> relic_planets -> ... (bez cyklu)
        spend_scope,  # lokalnie: spend_scope jest liściem importów
    )

    cost = max(0, cost - research_discount(state, player_id))
    consume_research_discount(state, player_id)
    if discounts:
        _apply_cost_discounts(state, player_id, cost, discounts)
        cost -= len(discounts)
    if cost <= 0:
        return 0
    if trade_goods_only:
        planets, trade_goods = [], cost
    overlap = set(planets) & set(skip_planets)
    if overlap:
        raise ValueError(
            "A planet exhausted for its technology specialty cannot also pay resources: "
            + ", ".join(sorted(overlap))
        )
    with spend_scope.research():
        # The ONE research payment: a card that keys off "spend resources to research"
        # (PAX Yin Spinner: commodities as resources) reads the purpose here (R67.8, T-0114).
        paid = payment.validate_payment(
            state, registry, player_id, "resources", planets, trade_goods
        )
        if paid < cost:
            raise ValueError(f"Spend at least {cost} resources (you chose {paid}).")
        before = state.players[player_id].commodities
        # What one trade good counted for here: a piece of the cost when only trade goods pay.
        worth = 1 if trade_goods_only else payment.trade_good_value(state, player_id)
        payment.apply_payment(state, player_id, planets, trade_goods)
    state.last_research_payment = {
        "player": player_id, "cost": cost, "planets": list(planets),
        "trade_goods": trade_goods, "trade_good_value": worth, "reduced": False,
        # The part of ``trade_goods`` paid with commodities (RULES.md 62.25).
        "commodities": max(0, before - state.players[player_id].commodities),
    }
    return cost

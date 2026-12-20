"""Walidacja produkcji jednostek w akcji taktycznej (Etap E8-T6).

Egzekwuje LIMIT produkcji (suma wartości PRODUCTION jednostek gracza w aktywnym
systemie), BUDŻET (koszt ≤ dostępne zasoby — SPRAWDZENIE bez realnego wydawania,
opcja „b") oraz BLOKADĘ statków (nie produkuj statków w systemie z obcymi statkami).
Reguły: RULES.md 33.2 (źródło LRR R_production / R_producing_units). Funkcje CZYSTE.

``produce`` (RULES.md 33.3) domyka krok: waliduje całość (limit WSPÓLNY dla akcji, blokada,
strefy umieszczenia, rezerwa), REALNIE płaci (wyczerpuje planety, zdejmuje TG) i stawia
jednostki. God-Mode (edit-units) nadal omija (wentyl bez reguł).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace

from src.core import (
    ability_notes,
    active_effects,
    board_graph,
    capture,
    coexistence,
    control,
    economy,
    entropic_scar,
    exhaust,
    legendary_planets,
    payment,
    planet_stats,
    relic_planets,
    rules_hooks,
    ship_roles,
    technology,
    timing,
    triggers,
    unit_abilities,
    unit_ops,
)
from src.core.combat import resolve_unit_variant
from src.core.game_events import Duration, GameEvent, Moment
from src.core.game_state import GameState, ProductionGrant, TacticalStep
from src.core.hex_grid import HexGrid
from src.core.messages import UNKNOWN_PLAYER_MESSAGE
from src.core.payment import apply_payment, flex_spend, trade_good_value
from src.core.planet_stats import influence_of, resources_of
from src.core.registry import StaticDataRegistry
from src.core.unit_catalog import (
    ASYNC_ID_BY_BASE_TYPE,
    PLACEMENT_BY_BASE_TYPE,
    UNIT_CAP_BY_ASYNC_ID,
    is_space_dock,
    is_space_unit,
    is_structure,
)
from src.core.unit_ops import UnitCause

# Jednostki produkowane podwójnie (2 sztuki za koszt) — RULES.md 22/33.2.
_DUAL: frozenset[str] = frozenset({"fighter", "infantry"})
_SYSTEM_PRODUCER = "system"  # producent-system (Magmus Reactor), nie jednostka
# Card-grant production ("produce", not "use PRODUCTION") keeps its placements under a prefixed
# zone in ``production_placed``: a grant does not consume the PRODUCTION limit (R46:31), so
# ``used_by_type`` / ``produced_anywhere`` skip it, while a fresh unit still does not add
# PRODUCTION in the same action (``producers``) and Auto-Factories still counts the ships.
_GRANT_ZONE_PREFIX = "grant:"


def _is_grant_zone(zone: str) -> bool:
    """Is this ``production_placed`` / ``production_adjacent`` key a card-grant placement?"""
    return zone.startswith(_GRANT_ZONE_PREFIX)


@dataclass(frozen=True)
class ProductionOrder:
    """Pojedyncza pozycja zamówienia produkcji: typ jednostki + liczba SZTUK."""

    base_type: str
    count: int
    # Strefa docelowa: "space" albo id planety. None = domyślnie (statek → przestrzeń).
    zone: str | None = None
    # Pusta rezerwa (R_component_limitations): skąd zdjąć jednostki tego typu - źródła
    # ``"<pozycja>|<strefa>"`` z ``core.board_reinforcements`` (wybiera gracz).
    sources: tuple[str, ...] = ()


@dataclass(frozen=True)
class Spend:
    """Czym płacimy za produkcję: wyczerpywane planety + trade goods (R_producing_units)."""

    planets: tuple[str, ...] = ()
    trade_goods: int = 0


@dataclass(frozen=True)
class AdjacentPlacement:
    """One produced unit placed in a system ADJACENT to the producing one (PAX Integrated Economy).

    ``zone`` = ``"space"`` for a ship, a planet the player controls in ``position`` for a ground
    force. The unit is still paid for and counts against the production limit like any other.
    """

    position: str
    base_type: str
    count: int
    zone: str | None = None


@dataclass(frozen=True)
class Producer:
    """Jednostka(i) z PRODUCTION w aktywnym systemie: gdzie stoją i ile dają łącznie.

    Każdy producent to OSOBNA zdolność PRODUCTION (R_production): wartości się sumują do
    limitu, ale mogą mieć własne ograniczenia (``forbids``) — np. dok Arborec nie produkuje
    piechoty, a piechota Arborec (PRODUCTION 1 za sztukę) to osobne źródło. Dlatego nie
    wolno traktować ich jak „jednej produkcji × N".
    """

    zone: str  # "space" albo id planety
    base_type: str
    count: int
    value: int  # łączna wartość PRODUCTION tej grupy (wartość jednostki × liczba)
    per_unit: int = 0  # wartość PRODUCTION jednej sztuki (value = per_unit × count)
    # Typy jednostek, których TA zdolność PRODUCTION nie może produkować (hook frakcji).
    forbids: tuple[str, ...] = ()
    # Komponent dający tę zdolność, gdy producent nie jest jednostką ani planetą (Magmus Reactor:
    # ``HookSource`` technologii) - UI pokazuje wtedy jego ikonę i nazwę zamiast sprite'a.
    source: rules_hooks.HookSource | None = None


# Struktury nie są "produkowane" przez PRODUCTION (to Construction) — poza zamówieniami.
STRUCTURES = capture.STRUCTURES
# Typy statków (producent w koegzystencji ich nie produkuje - R_coexistence 9).
SHIP_TYPES = tuple(sorted(bt for bt in PLACEMENT_BY_BASE_TYPE if is_space_unit(bt)))

def forbidden_types(state: GameState, player_id: str, producer_type: str) -> tuple[str, ...]:
    """Typy jednostek, których producent danego typu nie może produkować (hooki FORBID).

    Np. Arborec: wartość PRODUCTION doków nie służy do piechoty (``core/hooks/factions/arborec``).
    """
    banned = rules_hooks.forbidden(
        rules_hooks.POINT_PRODUCTION_FORBIDS,
        state,
        player_id,
        {"producer_type": producer_type},
    )
    return tuple(sorted(banned))


def fits_producers(producers: list[Producer], counts: dict[str, int]) -> bool:
    """Czy da się rozdzielić ``counts`` (typ → sztuki) między producentów (warunek Halla).

    Każda sztuka zajmuje 1 z wartości PRODUCTION producenta, który może ją wyprodukować
    (nie jest w jego ``forbids``). Dla każdego podzbioru typów suma sztuk nie może
    przekraczać łącznej wartości producentów dopuszczających choć jeden typ z podzbioru.
    Typów jest kilka, więc pełne wyliczenie podzbiorów jest tanie.
    """
    types = [t for t, n in counts.items() if n > 0]
    for mask in range(1, 1 << len(types)):
        chosen = [types[i] for i in range(len(types)) if mask >> i & 1]
        need = sum(counts[t] for t in chosen)
        have = sum(p.value for p in producers if any(t not in p.forbids for t in chosen))
        if need > have:
            return False
    return True


def _check_idle_producer_zones(
    state: GameState,
    registry: StaticDataRegistry,
    player_id: str,
    position: str,
    orders: list[ProductionOrder],
    cumulative: dict[str, int],
) -> None:
    """Siły naziemne na planecie producenta, który ich sam nie może wyprodukować (dok Arborec +
    piechota Letani), tylko gdy ten producent produkuje w tej akcji co najmniej 1 jednostkę
    (F_arborec Mitosis/1, RULES.md 33).

    Na każdą taką planetę przypisujemy 1 sztukę typu, który tamtejszy producent dopuszcza, i
    sprawdzamy warunek Halla dla reszty. Producent w przestrzeni pozwala na każdą planetę gracza.

    Raises:
        ValueError: Producent na tej planecie nic by nie wyprodukował.
    """
    prods = producers(state, registry, player_id, position)
    if any(p.zone == "space" for p in prods):
        return
    placed = {
        zone: dict(by_type)
        for zone, by_type in state.production_placed.items()
        if not _is_grant_zone(zone)
    }
    for o in orders:
        if o.zone not in (None, "space") and not is_space_unit(o.base_type):
            by_type = placed.setdefault(o.zone, {})
            by_type[o.base_type] = by_type.get(o.base_type, 0) + o.count
    pool = list(prods)
    rest = dict(cumulative)
    for zone, by_type in sorted(placed.items()):
        ground = [t for t, n in by_type.items() if n > 0 and not is_space_unit(t)]
        here = [p for p in pool if p.zone == zone]
        if zone == "space" or not ground or not here:
            continue
        if any(t not in p.forbids for p in here for t in ground):
            continue  # producent na tej planecie sam robi te jednostki
        for unit_type, count in sorted(rest.items()):
            host = next((p for p in here if unit_type not in p.forbids and p.value > 0), None)
            if count <= 0 or host is None:
                continue
            trial_pool = [replace(p, value=p.value - 1) if p is host else p for p in pool]
            trial_rest = {**rest, unit_type: count - 1}
            if fits_producers(trial_pool, trial_rest):
                pool, rest = trial_pool, trial_rest
                break
        else:
            raise ValueError(
                f"Units cannot be placed on {zone}: the unit with PRODUCTION there must also "
                "produce at least 1 unit (e.g. an Arborec space dock with Letani Warrior infantry)."
            )


# Znacznik: TG z „when your units use PRODUCTION” (Tungstantus) już wzięty w tym kroku produkcji.
COMMANDER_TG_USED = "production:commander_trade_good"


def commander_trade_good_problem(state: GameState, player_id: str) -> str | None:
    """Czy gracz może teraz wziąć 1 TG przy użyciu PRODUCTION (``None`` = może) - Tungstantus.

    Granty kart (Sling Relay, Freelancers…) „produce” bez PRODUCTION - nie (F_ul tungstantus 2);
    raz na krok produkcji (wszystkie jednostki używają PRODUCTION jednocześnie)."""
    if not rules_hooks.permits(rules_hooks.POINT_PRODUCTION_GAIN_TRADE_GOOD, state, player_id):
        return "You have no ability that gives a trade good when your units use PRODUCTION."
    if active_grant(state, player_id) is not None:
        return "This production does not use the PRODUCTION ability."
    if active_effects.has_effect(state, player_id, COMMANDER_TG_USED):
        return "You already gained a trade good for this use of PRODUCTION."
    return None


def active_grant(state: GameState, player_id: str) -> ProductionGrant | None:
    """Jednorazowa produkcja z efektu karty (Freelancers) dla gracza w aktywnym systemie.

    Granty ``standalone`` (karty strategii) NIE są tu zwracane - mają zwykłe reguły produkcji.
    """
    grant = state.production_grant
    if (
        grant is not None
        and not grant.standalone
        and grant.player_id == player_id
        and (grant.free or grant.position == state.active_system)
    ):
        return grant
    return None


def standalone_grant(state: GameState) -> ProductionGrant | None:
    """Trwająca produkcja z karty strategii (poza akcją taktyczną) lub None."""
    grant = state.production_grant
    return grant if grant is not None and grant.standalone else None


def _detached_grant(state: GameState) -> ProductionGrant | None:
    """Grant działający poza aktywnym systemem: ``standalone`` (karty strategii) albo ``free``."""
    grant = state.production_grant
    return grant if grant is not None and (grant.standalone or grant.free) else None


def production_system(state: GameState) -> str | None:
    """System, w którym toczy się produkcja: pozycja granta poza akcją albo aktywny."""
    grant = _detached_grant(state)
    return grant.position if grant is not None else state.active_system


def production_player(state: GameState) -> str | None:
    """Gracz, który teraz produkuje: właściciel granta poza akcją albo aktywny gracz."""
    grant = _detached_grant(state)
    return grant.player_id if grant is not None else state.active_player_id


def pay_value(
    state: GameState, registry: StaticDataRegistry, planet_id: str, player_id: str
) -> int:
    """Ile planeta wnosi do płatności za produkcję.

    Zwykle jej zasoby; przy ``ProductionGrant.influence_as_resources`` (Freelancers) wpływ
    liczy się jak zasoby — planetę wyczerpuje się na zasoby ALBO wpływ, nie oba (nota
    Freelancers), więc wartość to większa z dwóch.
    """
    if relic_planets.is_pseudo(planet_id):  # The Triad: resources and influence are equal
        if not relic_planets.spendable(registry, relic_planets.relic_of(planet_id)):
            return 0  # The Syncretone votes only; it is never a payment
        return relic_planets.values(state, registry, player_id).get(planet_id, 0)
    resources = resources_of(state, registry, planet_id)
    grant = active_grant(state, player_id)
    if (grant is not None and grant.influence_as_resources) or flex_spend(
        state, player_id
    ):  # Freelancers / Archon's Gift (RULES.md 62.9): zasoby ALBO wpływ, nie oba
        return max(resources, influence_of(state, registry, planet_id))
    return resources


def _unit_production_value(
    state: GameState,
    registry: StaticDataRegistry,
    faction_id: str | None,
    technologies: list[str],
    base_type: str,
    planet_id: str | None,
) -> int:
    """Wartość PRODUCTION jednej jednostki gracza (wariant wg technologii).

    Obsługuje wartość liczbową (np. Saar dok = 5) oraz modyfikator względny
    (string ``"+N"`` = zasoby planety + N — bazowy dok). Gdy modyfikator względny,
    a jednostka nie stoi na planecie, N liczymy od 0 (brak zasobów planety).
    """
    unit = resolve_unit_variant(registry, faction_id, technologies, base_type)
    if unit is None or unit.production_value is None:
        return 0
    pv = unit.production_value
    if isinstance(pv, int):
        return pv
    # String: modyfikator względem zasobów planety, np. "+2".
    text = str(pv).strip()
    try:
        modifier = int(text.replace("+", "")) if text else 0
    except ValueError:
        return 0
    base = resources_of(state, registry, planet_id) if planet_id is not None else 0
    return base + modifier


def production_limit(
    state: GameState,
    grid: HexGrid | None,
    registry: StaticDataRegistry,
    player_id: str,
) -> int:
    """Suma wartości PRODUCTION jednostek gracza w AKTYWNYM systemie (RULES.md 33.2).

    Cienki wrapper na ``system_production_value`` dla aktywnego systemu (``active_system``).
    Zwraca 0, gdy brak aktywnego systemu. ``grid`` (mapa) nie jest częścią limitu produkcji -
    efekty kart nie dostają siatki, więc mogą podać ``None`` (RULES.md 53).
    """
    active = production_system(state)
    if active is None:
        return 0
    total = system_production_value(state, grid, registry, player_id, active)
    if total <= 0:
        return total  # brak producentów: premia do SUMY nie tworzy produkcji z niczego
    # Hook MODIFY na sumie PRODUCTION (War Machine: „+4 to the total PRODUCTION value").
    return max(
        0, rules_hooks.modify(rules_hooks.POINT_PRODUCTION_TOTAL_VALUE, state, player_id, total)
    )


def system_production_value(
    state: GameState,
    grid: HexGrid | None,
    registry: StaticDataRegistry,
    player_id: str,
    position: str,
) -> int:
    """Suma wartości PRODUCTION jednostek gracza w DANYM systemie (RULES.md 33.2).

    Liczy jednostki produkujące w przestrzeni (statki z PRODUCTION) oraz struktury na
    planetach (doki). Modyfikator względny doku ("+N") rozwiązywany względem planety,
    na której stoi. Gdy system/jednostek brak — 0. Używane też do wskaźnika produkcji
    na kafelku mapy (web-data ``tileUnitData[pos].production``). ``grid`` jest nieużywane
    (mapa nie jest częścią limitu) - przyjmowane dla czytelności wywołań.
    """
    return sum(p.value for p in producers(state, registry, player_id, position))


def _hooked_production_value(
    state: GameState, player_id: str, base_type: str, zone: str, value: int
) -> int:
    """Wartość PRODUCTION jednostki po hookach MODIFY (tylko jednostki, które produkują)."""
    if value <= 0 or rules_hooks.unit_abilities_lost(state, player_id, base_type):
        return 0 if value > 0 else value  # Articles of War: a mech loses PRODUCTION (51.6)
    if unit_abilities.zone_lost(state, player_id, base_type, zone):
        return 0  # Miniaturization: a structure in a space area (RULES.md 62.29)
    return max(
        0,
        rules_hooks.modify(
            rules_hooks.POINT_PRODUCTION_VALUE, state, player_id, value,
            {"base_type": base_type, "zone": zone},
        ),
    )


def producers(
    state: GameState,
    registry: StaticDataRegistry,
    player_id: str,
    position: str,
    *,
    ignore_scar: bool = False,
) -> list[Producer]:
    """Jednostki gracza z PRODUCTION > 0 w danym systemie (R_production).

    ``ignore_scar``: jednostka w bliźnie entropicznej nadal MA PRODUCTION, choć nie może go użyć
    (F_arborec dirzuga-rophal/6) - tylko dla warunków „units that have PRODUCTION”.

    Przestrzeń: statki z PRODUCTION (np. warianty flagowca/war suna). Planety: struktury
    (doki) — modyfikator względny ("+N") liczony od zasobów planety, na której stoją.
    """
    system = state.systems.get(position)
    if system is None or unit_abilities.lost(state, player_id, position):
        # Quietus (RULES.md 62.28): no PRODUCTION at all - also the PRODUCTION an effect uses
        # or grants (planets, Magmus Reactor - R_abilities notes/12, 12.1).
        return []
    player = state.players.get(player_id)
    faction_id = player.faction if player is not None else None
    technologies = player.technologies if player is not None else []

    # Jednostki wyprodukowane w TEJ akcji nie dokładają PRODUCTION (producent = stan sprzed
    # kroku), więc odejmujemy je od liczby sztuk w strefie.
    fresh = state.production_placed if position == production_system(state) else {}

    def fresh_count(zone: str, base_type: str) -> int:
        return fresh.get(zone, {}).get(base_type, 0) + fresh.get(
            f"{_GRANT_ZONE_PREFIX}{zone}", {}
        ).get(base_type, 0)

    result: list[Producer] = []
    # Entropic Scar (RULES.md 1.5): jednostki w bliźnie nie mają PRODUCTION - także tekst doku II
    # definiujący X przestaje działać (R_entropic_scars 2.2). Zdolności planet/systemu (Aerie
    # Hololattice, Magmus Reactor, Custodian's Favour) to zdolności tekstowe - zostają.
    scar = not ignore_scar and entropic_scar.unit_abilities_blocked(state, position, registry)
    for base_type, total in ({} if scar else system.space_units.get(player_id, {})).items():
        count = total - fresh_count("space", base_type)
        pv = _hooked_production_value(
            state, player_id, base_type, "space",
            _unit_production_value(state, registry, faction_id, technologies, base_type, None),
        )
        if pv > 0 and count > 0:
            result.append(
                Producer(
                    "space", base_type, count, pv * count, pv,
                    forbidden_types(state, player_id, base_type),
                )
            )
    for planet_id, by_player in system.planet_units.items():
        for base_type, total in ({} if scar else by_player.get(player_id, {})).items():
            count = total - fresh_count(planet_id, base_type)
            pv = _hooked_production_value(
                state, player_id, base_type, planet_id,
                _unit_production_value(
                    state, registry, faction_id, technologies, base_type, planet_id
                ),
            )
            if pv > 0 and count > 0:
                forbids = forbidden_types(state, player_id, base_type)
                if coexistence.is_coexisting(state, position, planet_id, player_id):
                    # Coexisting units are blockaded: ground forces only (R_coexistence 8-9).
                    forbids = tuple(sorted({*forbids, *SHIP_TYPES}))
                result.append(
                    Producer(planet_id, base_type, count, pv * count, pv, forbids)
                )
    # Planeta produkująca „jak jednostka” (Aerie Hololattice): osobna zdolność PRODUCTION planety
    # gracza; siły naziemne stawia się na niej samej (F_argent).
    for planet_id, owner in sorted(system.planet_owners.items()):
        if owner != player_id:
            continue
        value = rules_hooks.modify(
            rules_hooks.POINT_PRODUCTION_PLANET_VALUE, state, player_id, 0,
            {"planet": planet_id, "position": position},
        )
        if value > 0:
            result.append(
                Producer(
                    planet_id, planet_id, 1, value, value,
                    forbidden_types(state, player_id, planet_id),
                )
            )
    # System produkujący „jak jednostka” gracza (Magmus Reactor: supernowa z jego jednostką =
    # PRODUCTION 5) - producent w PRZESTRZENI systemu (RULES.md 62.13).
    # Każdy hook MODIFY to osobna zdolność PRODUCTION z własnym źródłem (ikona/nazwa w oknie).
    system_ctx = {"position": position}
    for hook in rules_hooks.hooks_at(rules_hooks.POINT_PRODUCTION_SYSTEM_VALUE, state, player_id):
        if hook.kind is not rules_hooks.HookKind.MODIFY:
            continue
        system_value = int(hook.fn(state, player_id, system_ctx))
        if system_value > 0:
            result.append(
                Producer(
                    "space", _SYSTEM_PRODUCER, 1, system_value, system_value,
                    forbidden_types(state, player_id, _SYSTEM_PRODUCER), hook.source,
                )
            )
    # Custodian's Favour (Custodia Vigilia): kontrolowany Mecatol Rex sam ma PRODUCTION - osobna
    # zdolność (planeta, nie jednostka), więc jest oddzielnym producentem z własną wartością.
    mecatol = legendary_planets.mecatol_grants_planet(state, player_id, position)
    favour = legendary_planets.favour_production(registry)
    if mecatol is not None and favour > 0:
        result.append(
            Producer(
                mecatol, mecatol, 1, favour, favour, forbidden_types(state, player_id, mecatol)
            )
        )
    grant = standalone_grant(state)
    if (
        grant is not None
        and grant.zone is not None
        and grant.player_id == player_id
        and grant.position == position
    ):
        # Construction: do produkcji wolno użyć JEDNEGO doku - tylko producent z tej planety.
        result = [p for p in result if p.zone == grant.zone]
    if (
        grant is not None
        and grant.producer_types
        and grant.player_id == player_id
        and grant.position == position
    ):
        # Construction: tylko doki („1 of your space docks”) - nie Hel-Titan na tej samej planecie.
        result = [p for p in result if p.base_type in grant.producer_types]
    if (
        grant is not None
        and grant.single_unit
        and grant.player_id == player_id
        and grant.position == position
    ):
        result = [replace(p, count=1, value=p.per_unit) for p in result[:1]]
    return result


def used_by_type(state: GameState) -> dict[str, int]:
    """Ile sztuk każdego typu wyprodukowano w tej akcji (suma po strefach, także sąsiednich).

    Card-grant units ("produce", not "use PRODUCTION") do not consume the PRODUCTION limit
    (R46:31), so their prefixed placements are skipped here.
    """
    totals: dict[str, int] = {}
    for zone, by_type in state.production_placed.items():
        if _is_grant_zone(zone):
            continue
        for base_type, n in by_type.items():
            totals[base_type] = totals.get(base_type, 0) + n
    for by_zone in state.production_adjacent.values():
        for by_type in by_zone.values():
            for base_type, n in by_type.items():
                totals[base_type] = totals.get(base_type, 0) + n
    return totals


def remaining_production(
    state: GameState,
    grid: HexGrid | None,
    registry: StaticDataRegistry,
    player_id: str,
) -> int:
    """Ile jednostek można jeszcze wyprodukować w tej akcji (limit − już wyprodukowane)."""
    grant = active_grant(state, player_id)
    if grant is not None:
        return grant.units  # Freelancers itp.: własny limit, niezależny od wartości PRODUCTION
    return max(0, production_limit(state, grid, registry, player_id) - state.production_used)


def producible_ships(
    state: GameState,
    registry: StaticDataRegistry,
    player_id: str,
    grant: ProductionGrant,
    *,
    grid: HexGrid | None = None,
) -> list[str]:
    """Ship types that ``grant`` can REALLY produce in its system right now (READ-ONLY).

    Empty list = the grant has no legal unit, so a mandatory grant ("produce 1 ship", Sling
    Relay) would have no answer and the card must not be offered (T-0014, no dead end). Every
    candidate is checked by ``validate_production`` - the ONE place of the grant limits, the
    blockade and the cost/budget rules - and the reinforcement rule by
    ``board_reinforcements.can_place`` (a unit taken from the board counts too). Nothing is
    copied here on purpose: this is the same path ``produce`` validates with.

    ``grant`` is installed on a shallow copy of ``state`` (``validate_production`` never
    mutates), so the caller's state stays untouched. ``grid`` is not part of production; card
    effects pass ``board_graph.bound_grid()`` and may pass ``None``.
    """
    from src.core import board_reinforcements  # lokalnie: moduł woła production

    trial = state.model_copy(update={"production_grant": grant})
    ships: list[str] = []
    for base_type in SHIP_TYPES:
        if not board_reinforcements.can_place(state, player_id, base_type):
            continue
        try:
            validate_production(
                trial, grid, registry, player_id, [ProductionOrder(base_type, 1)]
            )
        except ValueError:
            continue
        ships.append(base_type)
    return ships


def is_blockaded(state: GameState, player_id: str, position: str) -> bool:
    """Czy w systemie stoją OBCE statki (R_producing_units: wtedy statków nie produkujemy)."""
    system = state.systems.get(position)
    if system is None:
        return False
    return any(
        owner != player_id and any(c > 0 for c in by_type.values())
        for owner, by_type in system.space_units.items()
    ) or any(
        other != player_id and ship_roles.has_planet_ships(state, other, position)
        for other in state.players
    )


def allowed_ground_zones(
    state: GameState,
    registry: StaticDataRegistry,
    player_id: str,
    position: str,
) -> list[str]:
    """Gdzie wolno postawić wyprodukowane SIŁY NAZIEMNE (R_production).

    Planety, na których stoi jednostka z PRODUCTION (dok). Jeśli produkuje jednostka w
    przestrzeni — dodatkowo każda planeta gracza w systemie albo sama przestrzeń.
    """
    if active_grant(state, player_id) is not None:
        # Efekt „produce w tym systemie" (Freelancers): bez doków — siły naziemne na planety
        # gracza w systemie albo do przestrzeni (jak przy produkcji statkiem).
        system = state.systems.get(position)
        owned = (
            [p for p, owner in system.planet_owners.items() if owner == player_id]
            if system is not None
            else []
        )
        grant = state.production_grant
        if grant is not None and grant.free and grant.zone is not None:
            owned = [p for p in owned if p == grant.zone]  # Integrated Economy: ta planeta
        # C_exploration_cards (Freelancers): planeta czekająca w kolejce eksploracji jest jeszcze
        # niezdobyta (gracz zdobywa i eksploruje planety po kolei) - nie stawiamy tam sił.
        # Planeta, której karta właśnie leży odkryta, też jest dopiero w trakcie zdobywania.
        ex = state.exploration
        waiting = [*ex.queue, *([ex.current.planet] if ex.current else [])] if ex else []
        owned = [p for p in owned if p not in waiting]
        return [p for p in [*owned, "space"] if _accepts_units(state, registry, p)]
    prods = producers(state, registry, player_id, position)
    zones: list[str] = []
    for p in prods:
        if p.zone != "space" and p.zone not in zones:
            zones.append(p.zone)
    # R_space_stations: a station is not a planet - no ground forces there (filtered below).
    if any(p.zone == "space" for p in prods):
        system = state.systems.get(position)
        if system is not None:
            for planet_id, owner in system.planet_owners.items():
                if owner == player_id and planet_id not in zones:
                    zones.append(planet_id)
        zones.append("space")
    return [z for z in zones if _accepts_units(state, registry, z)]


def _accepts_units(state: GameState, registry: StaticDataRegistry, zone: str) -> bool:
    """One central check for every produced ground-force zone.

    A space station is not a planet, and the OFFICIAL Demilitarized Zone text applies to every
    content set: "Attach: Units cannot be committed to, produced on, or placed on this planet."
    (``assets/data/explores/explores.json:71``; ruling
    ``docs/rules_tirules/C_exploration_cards.md#Demilitarized Zone``). The PAX card keeps the same
    restriction, so this check is not PAX-only.
    """
    return not planet_stats.is_space_station(registry, zone) and not (
        planet_stats.is_demilitarized(state, zone)
    )


def deployed_count(state: GameState, player_id: str, base_type: str) -> int:
    """Ile jednostek danego typu gracz ma na planszy (przestrzeń + planety, wszystkie systemy)."""
    total = 0
    for system in state.systems.values():
        total += system.space_units.get(player_id, {}).get(base_type, 0)
        for by_player in system.planet_units.values():
            total += by_player.get(player_id, {}).get(base_type, 0)
    return total


def reinforcements_left(
    state: GameState, player_id: str, base_type: str
) -> int | None:
    """Ile sztuk zostało w rezerwie; ``None`` = bez limitu (żetony fighter/infantry).

    R_component_limitations: myśliwce i siły naziemne mają żetony zastępcze, reszta jest
    ograniczona plastikiem (limity z ``UNIT_CAP_BY_ASYNC_ID``).
    """
    if base_type in _DUAL:
        return None
    cap = UNIT_CAP_BY_ASYNC_ID.get(ASYNC_ID_BY_BASE_TYPE.get(base_type, ""))
    if cap is None:
        return None
    # R_reinforcements: przechwycone jednostki nie są w niczyjej rezerwie (RULES.md 61.5).
    captured = capture.captured_from(state, player_id, base_type)
    # Ships on Homesick Phantom's card are not in the reinforcements (RULES.md 62.28).
    owner = state.players.get(player_id)
    on_card = owner.hero_ships.get(base_type, 0) if owner is not None else 0
    return max(0, cap - deployed_count(state, player_id, base_type) - captured - on_card)


def ready_planets(
    state: GameState, registry: StaticDataRegistry, player_id: str
) -> list[tuple[str, str]]:
    """Planety gracza gotowe do wydania (id, pozycja systemu) — kontrolowane, nie wyczerpane."""
    # One enumeration of spendable planets (RULES.md 43.1a): payment.ready_planet_values also
    # covers off-board planets (Custodia Vigilia), ocean cards and relic pseudo-planets (Triad).
    ready = payment.ready_planet_values(state, registry, player_id, "resources")
    position_of = {
        planet_id: position
        for position, system in state.systems.items()
        for planet_id in system.planet_owners
    }
    return [(planet_id, position_of.get(planet_id, "")) for planet_id in ready]


def available_budget(
    state: GameState, registry: StaticDataRegistry, player_id: str
) -> int:
    """Player's available budget: resources of READY planets + trade goods (RULES.md 33.2).

    CHECK only (option "b"): nothing is spent here. The ready planets come from
    ``payment.ready_planet_values`` (controlled, unexhausted; off-board planets, ocean cards
    and relic pseudo-planets included) and the trade goods from ``PlayerState.trade_goods``.
    """
    if state.players.get(player_id) is None:
        return 0
    ready = payment.ready_planet_values(state, registry, player_id, "resources")
    resources = sum(pay_value(state, registry, planet_id, player_id) for planet_id in ready)
    return resources + economy.spendable_trade_goods(state, player_id) * trade_good_value(
        state, player_id
    )


def dual_production(state: GameState, player_id: str) -> bool:
    """Czy gracz produkuje 2 myśliwce/piechoty za jeden koszt (prawo Regulated Conscription: nie).

    Hook MODIFY ``production.units_per_cost`` (delta od 2; RULES.md 51.6).
    """
    return int(rules_hooks.modify(
        rules_hooks.POINT_PRODUCTION_UNITS_PER_COST, state, player_id, 2
    )) >= 2


def _order_cost(
    registry: StaticDataRegistry,
    faction_id: str | None,
    technologies: list[str],
    order: ProductionOrder,
    *,
    dual: bool = True,
) -> float:
    """Koszt pozycji zamówienia: koszt jednostki × liczba PAR (dual = 2 za koszt).

    ``dual=False`` (Regulated Conscription, RULES.md 51.6): 1 myśliwiec/piechota za koszt.
    """
    unit = resolve_unit_variant(registry, faction_id, technologies, order.base_type)
    cost = unit.cost if unit is not None and unit.cost is not None else 0.0
    if order.base_type in _DUAL and not dual:
        return cost * 2 * order.count
    if order.base_type in _DUAL:
        # Dane AsyncTI4 trzymają koszt PER SZTUKA (piechota/myśliwiec = 0.5); karta mówi
        # „1 za dwie". Para = 2 × koszt sztuki; N sztuk = ceil(N/2) par (1 sztuka też pełna para).
        pairs = (order.count + 1) // 2
        return cost * 2 * pairs
    return cost * order.count


def _total_cost(
    registry: StaticDataRegistry,
    faction_id: str | None,
    technologies: list[str],
    orders: list[ProductionOrder],
    *,
    dual: bool = True,
) -> float:
    """Koszt całego zamówienia; sztuki tego samego typu (np. piechota na dwóch planetach)
    łączą się w pary, bo para fighter/infantry to jeden koszt niezależnie od strefy."""
    merged: dict[str, int] = {}
    for o in orders:
        if o.count > 0:
            merged[o.base_type] = merged.get(o.base_type, 0) + o.count
    return sum(
        _order_cost(registry, faction_id, technologies, ProductionOrder(bt, n), dual=dual)
        for bt, n in merged.items()
    )


_CARGO_TYPES = ("fighter", "infantry", "mech")  # myśliwce i siły naziemne (R_capacity)


def has_free_cargo(state: GameState, player_id: str) -> bool:
    """Czy ładunek produkowanych statków omija limit PRODUCTION (hook ``production.free_cargo``)."""
    return rules_hooks.permits(rules_hooks.POINT_PRODUCTION_FREE_CARGO, state, player_id)


def free_cargo_units(
    state: GameState,
    registry: StaticDataRegistry,
    player_id: str,
    orders: list[ProductionOrder],
) -> int:
    """Ile sztuk zamówienia NIE liczy się do limitu PRODUCTION (Bellum Gloriosum, RULES.md 62.4).

    ``min(łączna capacity produkowanych statków, liczba myśliwców i sił naziemnych)``; bez hooka 0.
    """
    if not has_free_cargo(state, player_id):
        return 0
    player = state.players.get(player_id)
    if player is None:
        return 0
    capacity = 0
    cargo = 0
    for o in orders:
        if o.count <= 0:
            continue
        if o.base_type in _CARGO_TYPES:
            cargo += o.count
            continue
        unit = resolve_unit_variant(
            registry, player.faction, player.technologies, o.base_type,
            player.breakthrough_unlocked, player.breakthrough_flipped,
        )
        if unit is not None and is_space_unit(o.base_type) and unit.capacity_value:
            capacity += int(unit.capacity_value) * o.count
    return min(capacity, cargo)


_SMALL = ("fighter", "infantry")


def produced_anywhere(state: GameState, types: tuple[str, ...]) -> int:
    """Units of ``types`` this PRODUCTION use placed already - adjacent systems included.

    Card-grant units are skipped: a grant does not use PRODUCTION and does not consume its
    allowances (R46:31).
    """
    total = 0
    for zone, by_type in state.production_placed.items():
        if _is_grant_zone(zone):
            continue
        total += sum(n for bt, n in by_type.items() if bt in types)
    for by_zone in state.production_adjacent.values():
        for by_type in by_zone.values():
            total += sum(n for bt, n in by_type.items() if bt in types)
    return total


def free_small_units(
    state: GameState, player_id: str, orders: list[ProductionOrder]
) -> int:
    """Ile myśliwców/piechoty zamówienia nie liczy się do limitu PRODUCTION (That Which Molds
    Flesh: „Up to 2 of those units”, RULES.md 62.17). Liczone narastająco w kroku produkcji:
    sztuki, które już skorzystały w tej akcji, zmniejszają pulę."""
    allowance = int(rules_hooks.modify(
        rules_hooks.POINT_PRODUCTION_FREE_SMALL_UNITS, state, player_id, 0
    ))
    if allowance <= 0:
        return 0
    before = produced_anywhere(state, _SMALL)
    now = sum(o.count for o in orders if o.base_type in _SMALL and o.count > 0)
    return min(allowance, before + now) - min(allowance, before)


def free_small_left(state: GameState, player_id: str) -> int:
    """Ile myśliwców/piechoty w tym kroku jeszcze nie liczy się do limitu (widok produkcji)."""
    allowance = int(rules_hooks.modify(
        rules_hooks.POINT_PRODUCTION_FREE_SMALL_UNITS, state, player_id, 0
    ))
    before = produced_anywhere(state, _SMALL)
    return max(0, allowance - before)


def captured_view(state: GameState, player_id: str) -> list[dict[str, object]]:
    """Przechwycone jednostki do Amalgamation (widok produkcji): typ, właściciel, sztuki."""
    if not captured_free_allowed(state, player_id):
        return []
    player = state.players[player_id]
    rows: list[dict[str, object]] = []
    for owner, units in sorted(player.captured_units.items()):
        who = state.players.get(owner)
        for base_type, count in sorted(units.items()):
            rows.append({
                "baseType": base_type, "owner": owner, "count": count,
                "faction": who.faction if who is not None else None,
                "color": who.color if who is not None else None,
            })
    for base_type, count in sorted(player.captured_tokens.items()):
        rows.append({
            "baseType": base_type, "owner": capture.TOKEN, "count": count,
            "faction": player.faction, "color": player.color,
        })
    return rows


CapturedSpend = Mapping[str, Mapping[str, int]]  # {typ: {właściciel | "token": sztuki}}


def captured_free_allowed(state: GameState, player_id: str) -> bool:
    """Czy gracz produkuje, zwracając przechwycone jednostki (Amalgamation, RULES.md 62.17)."""
    return rules_hooks.permits(rules_hooks.POINT_PRODUCTION_CAPTURED_FREE, state, player_id)


def _captured_counts(captured: CapturedSpend | None) -> dict[str, int]:
    counts = {bt: sum(int(n) for n in owners.values()) for bt, owners in (captured or {}).items()}
    return {bt: n for bt, n in counts.items() if n > 0}


def validate_captured(
    state: GameState, player_id: str, orders: list[ProductionOrder], captured: CapturedSpend | None
) -> None:
    """Zwracane przechwycone jednostki: hook pozwala, typ jest w zamówieniu, sztuki są na arkuszu.

    Raises:
        ValueError: Przy złamaniu którejkolwiek zasady.
    """
    counts = _captured_counts(captured)
    if not counts:
        return
    if not captured_free_allowed(state, player_id):
        raise ValueError("You cannot produce units by returning captured units.")
    ordered: dict[str, int] = {}
    for o in orders:
        ordered[o.base_type] = ordered.get(o.base_type, 0) + max(o.count, 0)
    for base_type, owners in (captured or {}).items():
        if counts.get(base_type, 0) > ordered.get(base_type, 0):
            raise ValueError(f"Return at most 1 captured unit per produced {base_type}.")
        held = capture.held(state, player_id, base_type)
        for owner, count in owners.items():
            if int(count) < 0 or int(count) > held.get(owner, 0):
                raise ValueError(f"You have not captured that many {base_type} units.")


def _validate_war_sun_owned(
    state: GameState, registry: StaticDataRegistry, player_id: str, orders: list[ProductionOrder],
    captured: CapturedSpend | None,
) -> None:
    """C_units/war-sun/1: a war sun can be produced only with the War Sun unit upgrade (or
    Muaat's Prototype War Sun). Also F_vuilraith Amalgamation 7 (war sun from a captured one)."""
    if _captured_counts(captured).get("warsun", 0) <= 0 and not any(
        o.base_type == "warsun" for o in orders
    ):
        return
    player = state.players[player_id]
    unit = resolve_unit_variant(registry, player.faction, player.technologies, "warsun")
    if unit is None or unit.id == "nowarsun":
        raise ValueError("You cannot produce a war sun without owning the war sun unit upgrade.")


def paid_orders(
    orders: list[ProductionOrder], captured: CapturedSpend | None
) -> list[ProductionOrder]:
    """Zamówienie, za które gracz PŁACI: bez sztuk wyprodukowanych za przechwycone jednostki
    (F_vuilraith Amalgamation 3-4: koszt jednostek bez zmian, zmienia się tylko wydatek)."""
    free = _captured_counts(captured)
    out: list[ProductionOrder] = []
    for o in orders:
        take = min(free.get(o.base_type, 0), o.count)
        free[o.base_type] = free.get(o.base_type, 0) - take
        if o.count - take > 0:
            out.append(replace(o, count=o.count - take))
    return out


def return_captured(state: GameState, player_id: str, captured: CapturedSpend | None) -> None:
    """Zwraca przechwycone jednostki wydane na produkcję (MUTUJE klon). Własne wracają do rezerwy
    gracza, więc można je od razu wyprodukować (F_vuilraith Amalgamation 2)."""
    for base_type, owners in sorted((captured or {}).items()):
        for owner, count in sorted(owners.items()):
            if int(count) > 0:
                capture.return_unit(state, player_id, owner, base_type, int(count))


def validate_production(
    state: GameState,
    grid: HexGrid | None,
    registry: StaticDataRegistry,
    player_id: str,
    orders: list[ProductionOrder],
    *,
    exhaust_aida: bool = False,
    exhaust_sarween: bool = False,
    captured: CapturedSpend | None = None,
) -> None:
    """Twardo waliduje zamówienie produkcji (RULES.md 33.2) — nie mutuje stanu.

    Sprawdza: aktywny system; LIMIT (łączna liczba sztuk ≤ suma PRODUCTION); BLOKADĘ
    statków (obce statki w aktywnym systemie → statków nie produkujemy); BUDŻET
    (łączny koszt ≤ gotowe planety + TG — sprawdzenie, bez wydawania).
    ``grid`` (mapa) nie jest częścią limitu produkcji — efekty kart mogą podać ``None``.

    Raises:
        ValueError: Przy złamaniu którejkolwiek reguły.
    """
    active = production_system(state)
    if active is None:
        raise ValueError("No active system - production is only allowed during a tactical action.")
    orders = [o for o in orders if o.count > 0]
    if not orders:
        return
    for o in orders:
        producible = any(
            u.cost is not None for u in registry.units.values() if u.base_type == o.base_type
        )
        if (
            o.base_type in STRUCTURES
            or is_space_dock(o.base_type, registry)
            or not producible
        ):
            raise ValueError(f"Unit {o.base_type} cannot be produced.")

    # Granty „wolne” (Sling Relay, Integrated Economy) mają własne ograniczenia typu i kosztu.
    free_grant = active_grant(state, player_id)
    if free_grant is not None and free_grant.free:
        if free_grant.ships_only and any(not is_space_unit(o.base_type) for o in orders):
            raise ValueError(f"{free_grant.source or "This ability"} produces ships only.")
        allowed = set(free_grant.allowed_types)
        if allowed and any(o.base_type not in allowed for o in orders):
            raise ValueError(
                f"{free_grant.source or "This ability"} can produce only: "
                f"{", ".join(sorted(allowed))}."
            )
        for base_type, most in sorted(free_grant.type_limits.items()):
            if sum(o.count for o in orders if o.base_type == base_type) > most:
                raise ValueError(
                    f"{free_grant.source or "This ability"} can produce at most {most} "
                    f"{base_type}."
                )
        if free_grant.max_unit_cost is not None:
            player = state.players[player_id]
            for o in orders:
                unit = resolve_unit_variant(registry, player.faction, player.technologies,
                                            o.base_type)
                unit_cost = unit.cost if unit is not None and unit.cost is not None else 0.0
                if unit_cost > free_grant.max_unit_cost:
                    raise ValueError(
                        f"{free_grant.source or "This ability"} produces only units that cost "
                        f"{free_grant.max_unit_cost:g} or less."
                    )
        if free_grant.max_cost is not None:
            # The limit counts each unit's printed cost: effects that let a player produce for
            # less (Navarch Feng, AI Development Algorithm, Amalgamation) do not change that cost
            # (C_technology integrated-economy 6, F_vuilraith amalgamation 3.1).
            cost = printed_order_cost(state, registry, player_id, orders)
            if cost > free_grant.max_cost:
                raise ValueError(
                    f"The combined cost {cost:g} exceeds the limit of {free_grant.max_cost:g}."
                )

    # LIMIT: łączna liczba sztuk ≤ suma PRODUCTION w aktywnym systemie (bez ładunku z
    # Bellum Gloriosum - RULES.md 62.4).
    total_units = (
        sum(o.count for o in orders)
        - free_cargo_units(state, registry, player_id, orders)
        - free_small_units(state, player_id, orders)
    )
    limit = remaining_production(state, grid, registry, player_id)
    if total_units > limit:
        raise ValueError(
            f"Production limit exceeded: {total_units} units > PRODUCTION {limit} left."
        )

    # Osobne zdolności PRODUCTION: niektóre nie mogą produkować każdego typu (np. dok
    # Arborec nie produkuje piechoty). Liczymy łącznie z tym, co już powstało w tej akcji.
    cumulative = used_by_type(state)
    for o in orders:
        cumulative[o.base_type] = cumulative.get(o.base_type, 0) + o.count
    # Ładunek Bellum Gloriosum nie zajmuje PRODUCTION żadnego producenta.
    free = free_cargo_units(state, registry, player_id, orders) + free_small_units(
        state, player_id, orders
    )
    for cargo_type in _CARGO_TYPES:
        take = min(free, cumulative.get(cargo_type, 0))
        if take:
            cumulative[cargo_type] -= take
            free -= take
    if active_grant(state, player_id) is None and not fits_producers(
        producers(state, registry, player_id, active), cumulative
    ):
        raise ValueError(
            "Production limit exceeded for these unit types: part of the PRODUCTION cannot "
            "produce them (e.g. Arborec space docks cannot produce infantry)."
        )

    if active_grant(state, player_id) is None:
        _check_idle_producer_zones(state, registry, player_id, active, orders, cumulative)

    # BLOKADA statków: obce statki w aktywnym systemie → statków nie produkujemy.
    if is_blockaded(state, player_id, active):
        for o in orders:
            if is_space_unit(o.base_type):
                raise ValueError(
                    "Cannot produce ships in a system containing enemy ships "
                    f"(blockade): {o.base_type}."
                )

    # BUDŻET: łączny koszt ≤ dostępne zasoby (sprawdzenie, bez wydawania). Sztuki za przechwycone
    # jednostki (Amalgamation) nie kosztują zasobów.
    validate_captured(state, player_id, orders, captured)
    _validate_war_sun_owned(state, registry, player_id, orders, captured)
    total_cost = order_cost(
        state, registry, player_id, paid_orders(orders, captured),
        exhaust_aida=exhaust_aida, exhaust_sarween=exhaust_sarween,
    )
    budget = available_budget(state, registry, player_id)
    if total_cost > budget:
        raise ValueError(
            f"Not enough resources: cost {total_cost:g} > available {budget} "
            "(ready planets + trade goods)."
        )


AIDA = "aida"
SARWEEN = "st"
INTEGRATED = "ie"


def has_units_at(state: GameState, player_id: str, position: str) -> bool:
    """Does the system contain any unit of the player (space area or any planet)?"""
    system = state.systems.get(position)
    if system is None:
        return False
    if any(n > 0 for n in system.space_units.get(player_id, {}).values()):
        return True
    return any(
        any(n > 0 for n in by_player.get(player_id, {}).values())
        for by_player in system.planet_units.values()
    )


def adjacent_placed(state: GameState) -> int:
    """Units earlier produce calls of this PRODUCTION use already sent next door (PAX IE).

    The allowance is per PRODUCTION use, not per call: ``production_adjacent`` collects every
    adjacent placement of the use and is cleared when the use ends. The production window starts
    each order with ``allowance - adjacent_placed`` free slots, so a second order never offers a
    line the engine would refuse (T-0231). One sum, shared with ``validate_adjacent``.
    """
    return sum(
        count
        for by_zone in state.production_adjacent.values()
        for by_type in by_zone.values()
        for count in by_type.values()
    )


def integrated_economy_destinations(
    state: GameState,
    grid: HexGrid | None,
    registry: StaticDataRegistry,
    player_id: str,
) -> list[dict[str, object]]:
    """Systems a produced unit may be placed in now (PAX Integrated Economy), for the window.

    Systems adjacent to the producing home system that contain the player's units. ``planets`` =
    the planets the player controls there, where a produced ground force may go. Empty when the
    allowance is 0 (no card, no structures, a free card grant, a NON-HOME production) or there is
    no production.
    """
    allowance = integrated_economy_allowance(state, registry, player_id)
    active = production_system(state)
    if allowance <= 0 or active is None or grid is None:
        return []
    found: list[dict[str, object]] = []
    for dest in sorted(board_graph.neighbors_for_player(state, grid, player_id, active)):
        system = state.systems.get(dest)
        if system is None or not has_units_at(state, player_id, dest):
            continue
        found.append({
            "position": dest,
            "planets": [
                planet
                for planet, owner in sorted(system.planet_owners.items())
                if owner == player_id and _accepts_units(state, registry, planet)
            ],
        })
    return found


def ship_placement_allowed(
    state: GameState,
    registry: StaticDataRegistry,
    player_id: str,
    position: str,
    base_type: str,
) -> bool:
    """May a produced SHIP be placed in ``position``? The production rules of that system decide.

    ``producible_ships`` is THE production-rules check (blockade, grant limits, reinforcements) and
    is the same call PAX Sling Relay uses before offering an adjacent placement. The unit is already
    paid for, so the trial grant has zero cost; a trial that only lacks a BOARD SOURCE (the real
    order names its sources) does not block the placement - the main order's validation takes the
    unit from the board.
    """
    grant = ProductionGrant(
        player_id=player_id, position=position, units=1, free=True, ships_only=True,
        source="Integrated Economy", cost_override=0.0,
    )
    if base_type in producible_ships(state, registry, player_id, grant):
        return True
    return not is_blockaded(state, player_id, position)


def validate_adjacent(
    state: GameState,
    grid: HexGrid | None,
    registry: StaticDataRegistry,
    player_id: str,
    orders: list[ProductionOrder],
    adjacent: Sequence[AdjacentPlacement],
) -> None:
    """Checks the fresh placement of the PAX Integrated Economy (R67 §67.8, C_technology).

    Only a PRODUCTION use in the player's home system may do it (the card's own condition; a
    PAX dock treated as home counts, ``production_in_home_system``). At most
    floor(structures / 2) of the produced units - the whole production use, earlier produce
    calls included - go into systems adjacent to the producing one that contain the player's
    units; a ship into space (not into a blockaded system), a ground force onto a planet the
    player controls there (⚠️ ASSUMPTION: the card names only the system).

    Raises:
        ValueError: Wrong count, type, destination or zone.
    """
    items = [item for item in adjacent if item.count > 0]
    if not items:
        return
    allowed = integrated_economy_allowance(state, registry, player_id)
    if allowed <= 0:
        raise ValueError(
            "No effect lets you place produced units in an adjacent system (Integrated Economy "
            "works only when your PRODUCTION use is in your home system)."
        )
    active = production_system(state)
    ordered: dict[str, int] = {}
    for o in orders:
        ordered[o.base_type] = ordered.get(o.base_type, 0) + max(o.count, 0)
    near = (
        board_graph.neighbors_for_player(state, grid, player_id, active)
        if active is not None and grid is not None else set()
    )
    taken: dict[str, int] = {}
    # The allowance is per PRODUCTION USE, not per call: units an earlier call placed in an
    # adjacent system still count against it (``production_adjacent`` - ``adjacent_placed``).
    total = adjacent_placed(state)
    for item in items:
        total += item.count
        if total > allowed:
            raise ValueError(
                f"Integrated Economy: place at most {allowed} produced unit(s) in adjacent "
                "systems (1 for every 2 of your structures on the board)."
            )
        taken[item.base_type] = taken.get(item.base_type, 0) + item.count
        if taken[item.base_type] > ordered.get(item.base_type, 0):
            raise ValueError(
                f"Place only {item.base_type} units you produce here in an adjacent system."
            )
        if item.position == active or item.position not in near:
            raise ValueError(
                f"{item.position} is not a system adjacent to the producing one."
            )
        if not has_units_at(state, player_id, item.position):
            raise ValueError(f"{item.position} does not contain your units.")
        system = state.systems[item.position]
        if is_space_unit(item.base_type):
            if item.zone not in (None, "space"):
                raise ValueError(f"Ship {item.base_type} can only be placed in space.")
            if not ship_placement_allowed(
                state, registry, player_id, item.position, item.base_type
            ):
                raise ValueError(
                    f"Cannot place {item.base_type} in {item.position}: another player has ships "
                    "there (blockade)."
                )
            continue
        planet = str(item.zone or "")
        if (
            not planet
            or system.planet_owners.get(planet) != player_id
            or not _accepts_units(state, registry, planet)
        ):
            if planet and planet_stats.is_demilitarized(state, planet):
                raise ValueError(
                    f"Cannot place {item.base_type} on {planet} in {item.position}: a planet "
                    "with the Demilitarized Zone cannot receive units."
                )
            raise ValueError(
                f"Cannot place {item.base_type} on {planet or 'nothing'} in {item.position}: "
                "choose a planet you control there."
            )


def pax_technology(registry: StaticDataRegistry, alias: str) -> bool:
    """Is the PAX version of the generic technology ``alias`` in play (its own text active)?"""
    key = f"technologies:{alias}"
    source = registry.variant_replaced.get(key)
    return source is not None and rules_hooks.variant_registered(key, source)


def sarween_pax(registry: StaticDataRegistry) -> bool:
    """Is the PAX Sarween Tools version in play (its second clause exists only there)?"""
    return pax_technology(registry, SARWEEN)


def integrated_economy_pax(registry: StaticDataRegistry) -> bool:
    """Is the PAX Integrated Economy in play (its fresh-placement clause exists only there)?"""
    return pax_technology(registry, INTEGRATED)


def player_structures(
    state: GameState, registry: StaticDataRegistry, player_id: str
) -> int:
    """How many of the player's structures stand on the game board (space and planets, all systems).

    Data structures only: a ground force that a card makes "also a structure" (PAX Letani Behemoth)
    keeps that role for capturing and destruction, not for this count (``ship_roles`` note).
    """
    base_types = sorted({unit.base_type for unit in registry.units.values()})
    return sum(
        deployed_count(state, player_id, base_type)
        for base_type in base_types
        if is_structure(base_type, registry)
    )


def production_in_home_system(
    state: GameState,
    registry: StaticDataRegistry,
    player_id: str,
    position: str | None = None,
) -> bool:
    """Is the PRODUCTION use in ``position`` (default: the producing system) in the home system?

    The true home always counts, whatever unit produces there. Outside it, only a space dock
    whose own PAX text treats it as home counts (R67.7): Space Dock II, Dimensional Tear II and
    4X41C "Helios" V2 treat the dock and its planet, Floating Factory II the dock and the
    owner's planets in its system. A position alone never makes a whole treated system home, so
    a planet dock asks about its own planet. ONE condition for every reader (Integrated
    Economy's fresh placement and its ACTION's command token - user decision 2026-12-08).
    """
    where = position if position is not None else production_system(state)
    if where is None:
        return False
    if board_graph.is_home_for_player(state, registry, player_id, position=where):
        return True
    for producer in producers(state, registry, player_id, where):
        if not is_space_dock(producer.base_type, registry):
            continue
        if producer.zone == "space":
            if board_graph.is_home_for_player(
                state, registry, player_id, position=where, base_type="spacedock"
            ):
                return True
        elif board_graph.is_home_for_player(
            state, registry, player_id, position=where, planet=producer.zone
        ):
            return True
    return False


def integrated_economy_allowance(
    state: GameState, registry: StaticDataRegistry, player_id: str
) -> int:
    """How many produced units may go to an adjacent system now: floor(structures / 2) (PAX
    Integrated Economy).

    0 in an official game, when the player does not own the card, outside the player's turn,
    during a free card grant ("produce", not "use PRODUCTION"), or when the PRODUCTION use is
    NOT in the player's home system: the card says "During your turn, when you use PRODUCTION
    abilities in your home system". A PAX space dock treated as home counts as home
    (``production_in_home_system``). The clause is passive and stays active while the card is
    exhausted.
    """
    if not integrated_economy_pax(registry):
        return 0
    player = state.players.get(player_id)
    if player is None or INTEGRATED not in player.technologies:
        return 0
    if state.active_player_id != player_id:
        return 0  # "During your turn" (PAX 1.1, P6)
    if active_grant(state, player_id) is not None:
        return 0
    if not production_in_home_system(state, registry, player_id):
        return 0
    return player_structures(state, registry, player_id) // 2


def aida_discount(state: GameState, registry: StaticDataRegistry, player_id: str) -> int:
    """Ile kosztu zdejmie AI Development Algorithm: liczba posiadanych ulepszeń jednostek."""
    player = state.players.get(player_id)
    if player is None:
        return 0
    return sum(
        1
        for tech_id in player.technologies
        if (tech := registry.technologies.get(tech_id)) is not None and "UNITUPGRADE" in tech.types
    )


def aida_ready(state: GameState, player_id: str) -> bool:
    """Czy gracz może wyczerpać AI Development Algorithm (posiada i nie jest wyczerpana)."""
    return player_id in state.players and technology.aida_ready(state, player_id)


def sarween_ready(state: GameState, player_id: str) -> bool:
    """The PAX Sarween Tools is owned and ready (its second clause exhausts it)."""
    player = state.players.get(player_id)
    return (
        player is not None
        and SARWEEN in player.technologies
        and SARWEEN not in player.exhausted_technologies
    )


def sarween_home_docks(
    state: GameState, registry: StaticDataRegistry, player_id: str
) -> int:
    """How many of the player's space docks stand in their home system(s).

    An OFFICIAL game counts exactly the planet docks in the true home systems (the card's own
    rule before PAX). In a PAX game, during the owner's turn, the Space Dock II family also counts
    its treated dock: the dock's own planet, or Floating Factory II's planets in its system, and
    the dock itself when it floats (R67.7).
    """
    homes = set(
        board_graph.home_positions_by_player(state, registry).get(player_id, [])
    )
    pax_turn = sarween_pax(registry) and state.active_player_id == player_id
    total = 0
    for position, system in state.systems.items():
        for planet, by_player in system.planet_units.items():
            counts = by_player.get(player_id, {})
            docks = sum(count for bt, count in counts.items() if is_space_dock(bt, registry))
            if docks <= 0:
                continue
            if position in homes or (
                pax_turn
                and board_graph.is_home_for_player(
                    state, registry, player_id, position=position, planet=planet
                )
            ):
                total += docks
        space_counts = system.space_units.get(player_id, {})
        space_docks = sum(
            count for bt, count in space_counts.items() if is_space_dock(bt, registry)
        )
        if space_docks > 0 and pax_turn and board_graph.is_home_for_player(
            state, registry, player_id, position=position, base_type="spacedock"
        ):
            total += space_docks
    return total


def sarween_home_production(
    state: GameState, registry: StaticDataRegistry, player_id: str
) -> bool:
    """Is a space dock in the player's home system using PRODUCTION right now?

    The PAX second clause triggers only on a home-system space dock's own PRODUCTION, never on a
    free card grant (Sling Relay, Integrated Economy). A PAX Space Dock II family dock counts by
    its own text (R67.7), including a floating dock in space.
    """
    grant = state.production_grant
    if grant is not None and not grant.standalone:
        return False
    if grant is None and state.active_system is None:
        return False
    position = production_system(state)
    if position is None:
        return False
    for producer in producers(state, registry, player_id, position):
        if not is_space_dock(producer.base_type, registry):
            continue
        if producer.zone == "space":
            if board_graph.is_home_for_player(
                state, registry, player_id, position=position, base_type="spacedock"
            ):
                return True
        elif board_graph.is_home_for_player(
            state, registry, player_id, position=position, planet=producer.zone
        ):
            return True
    return False


def sarween_can_exhaust(
    state: GameState, registry: StaticDataRegistry, player_id: str
) -> bool:
    """Can the player exhaust the PAX Sarween Tools for its second clause now?"""
    return (
        sarween_pax(registry)
        and sarween_ready(state, player_id)
        and sarween_home_production(state, registry, player_id)
        and sarween_home_docks(state, registry, player_id) > 0
    )


def sarween_discount(
    state: GameState, registry: StaticDataRegistry, player_id: str
) -> int:
    """PAX second-clause discount (0 in an official game or when not eligible)."""
    if not sarween_pax(registry):
        return 0
    return sarween_home_docks(state, registry, player_id)


def cost_reduction(state: GameState, player_id: str) -> float:
    """Zniżka łącznego kosztu do podglądu kosztu w UI: hooki (np. Sarween Tools) + grant karty.

    ``ProductionGrant.cost_delta`` is the card's own flat discount ("reduce the combined cost of
    the produced units by 4", The Forgotten); the window must show the same total the server
    charges in ``order_cost``.
    """
    total = -float(
        rules_hooks.modify(rules_hooks.POINT_PRODUCTION_COST, state, player_id, 0.0)
    )
    grant = active_grant(state, player_id)
    if grant is not None:
        total += max(0.0, -grant.cost_delta)
    return total


def cost_reduction_sources(
    state: GameState, registry: StaticDataRegistry, player_id: str
) -> list[tuple[str, float]]:
    """Rozbicie ``cost_reduction`` na źródła ``(nazwa z assetów, zniżka)`` - podpis w UI.

    Hooki MODIFY punktu kosztu produkcji, które TERAZ coś zdejmują (zniżka > 0), plus the
    card grant's own discount (its ``source`` is the label).
    """
    from src.core.component_text import describe_component

    out: list[tuple[str, float]] = []
    for hook in rules_hooks.hooks_at(rules_hooks.POINT_PRODUCTION_COST, state, player_id):
        if hook.kind is not rules_hooks.HookKind.MODIFY:
            continue
        cut = -float(hook.fn(state, player_id, {}))
        if cut > 0:
            name = describe_component(registry, hook.covers)[0] or hook.source.component_id
            out.append((name, cut))
    grant = active_grant(state, player_id)
    if grant is not None and grant.cost_delta < 0:
        out.append((grant.source or "Card", -grant.cost_delta))
    return out


def free_type_sources(
    state: GameState, registry: StaticDataRegistry, player_id: str
) -> list[tuple[str, str]]:
    """``(base type, component name from the assets)`` the player produces without spending
    resources (Navarch Feng: the flagship, RULES.md 62.21) - the production window's caption."""
    from src.core.component_text import describe_component

    out: list[tuple[str, str]] = []
    for hook in rules_hooks.hooks_at(rules_hooks.POINT_PRODUCTION_FREE_TYPES, state, player_id):
        if hook.kind is not rules_hooks.HookKind.FORBID:
            continue
        name = describe_component(registry, hook.covers)[0] or hook.source.component_id
        out.extend((str(bt), name) for bt in sorted(hook.fn(state, player_id, {})))
    return out


def commander_trade_good_name(
    state: GameState, registry: StaticDataRegistry, player_id: str
) -> str | None:
    """Nazwa (z assetów) komponentu, który TERAZ daje 1 TG przy użyciu PRODUCTION (Tungstantus),
    albo ``None`` - podpis przełącznika w oknie produkcji."""
    if commander_trade_good_problem(state, player_id) is not None:
        return None
    from src.core.component_text import describe_component

    for hook in rules_hooks.hooks_at(
        rules_hooks.POINT_PRODUCTION_GAIN_TRADE_GOOD, state, player_id
    ):
        return describe_component(registry, hook.covers)[0] or hook.source.component_id
    return None


def printed_order_cost(
    state: GameState, registry: StaticDataRegistry, player_id: str, orders: list[ProductionOrder]
) -> float:
    """The order's total at the units' printed costs (a fighter/infantry pair = one cost), with
    no "produce for less" effect applied - the cost a combined-cost limit compares against
    (Integrated Economy: C_technology integrated-economy 6)."""
    player = state.players.get(player_id)
    return _total_cost(
        registry,
        player.faction if player is not None else None,
        player.technologies if player is not None else [],
        orders,
        dual=dual_production(state, player_id),
    )


def order_cost(
    state: GameState,
    registry: StaticDataRegistry,
    player_id: str,
    orders: list[ProductionOrder],
    *,
    exhaust_aida: bool = False,
    exhaust_sarween: bool = False,
) -> float:
    """Łączny koszt zamówienia (para fighter/infantry = jeden koszt).

    ``exhaust_aida=True`` - gracz ŚWIADOMIE wyczerpuje AI Development Algorithm: łączny koszt
    spada o liczbę jego ulepszeń jednostek (RULES.md 57). ``exhaust_sarween=True`` - the PAX
    Sarween Tools second clause: -1 for each of the player's docks on a planet in a home system,
    only when a home-system dock is using PRODUCTION.
    """
    player = state.players.get(player_id)
    faction_id = player.faction if player is not None else None
    technologies = player.technologies if player is not None else []
    # Units produced without spending resources (Navarch Feng: the flagship, RULES.md 62.21):
    # their cost stays in the data, it is only left out of this order's total.
    free = rules_hooks.forbidden(rules_hooks.POINT_PRODUCTION_FREE_TYPES, state, player_id)
    if free:
        orders = [o for o in orders if o.base_type not in free]
    base_cost = _total_cost(
        registry, faction_id, technologies, orders, dual=dual_production(state, player_id)
    )
    grant = state.production_grant
    if (
        grant is not None
        and grant.player_id == player_id
        and grant.cost_override is not None
    ):
        # "Produce 1 unit ... with the reduced cost of 1" (PAX Dirzuga Rophal): the total is the
        # granted cost, paid normally - not a discount on the printed cost.
        base_cost = grant.cost_override
    if grant is not None and grant.player_id == player_id and grant.cost_multiplier != 1.0:
        # "the cost of that ship is doubled" (PAX Sling Relay, T-0111): the printed total is
        # multiplied, and the doubled cost is paid like any other.
        base_cost *= grant.cost_multiplier
    if grant is not None and grant.player_id == player_id and grant.cost_delta:
        # A flat discount or surcharge on the whole order ("its cost reduced by 1", PAX
        # Freelancers, T-0120); never below zero.
        base_cost = max(0.0, base_cost + grant.cost_delta)
    if exhaust_aida:
        if not aida_ready(state, player_id):
            raise ValueError("AI Development Algorithm is not ready.")
        base_cost = max(0.0, base_cost - aida_discount(state, registry, player_id))
    if exhaust_sarween:
        if not sarween_pax(registry):
            raise ValueError(
                "Sarween Tools has no exhaust clause in the official game."
            )
        if not sarween_can_exhaust(state, registry, player_id):
            raise ValueError(
                "Sarween Tools cannot be exhausted: it is not ready or no space dock in your "
                "home system is using PRODUCTION."
            )
        base_cost = max(0.0, base_cost - sarween_discount(state, registry, player_id))
    if rules_hooks.permits(rules_hooks.POINT_PRODUCTION_FREE, state, player_id):
        return 0.0  # Harrugh Gefhara: koszt 0, limity PRODUCTION zostają (F_hacan)
    return max(
        0.0,
        rules_hooks.modify(rules_hooks.POINT_PRODUCTION_COST, state, player_id, base_cost),
    )


def auto_pay(
    state: GameState, registry: StaticDataRegistry, player_id: str, cost: float
) -> Spend:
    """Wybiera czym zapłacić z minimalną nadwyżką: najpierw planety, TG tylko na resztę.

    Zachłannie: planety od największych zasobów do pokrycia kosztu, potem zdejmuje
    zbędne (od najmniejszych), jeśli suma nadal wystarcza. Brakującą część dopłaca TG.
    Gdy zasobów brak — zwraca wszystko, co jest (walidacja odrzuci niedobór).
    """
    need = int(-(-cost // 1))  # ceil bez importu math
    if need <= 0:
        return Spend()
    player = state.players.get(player_id)
    tg = economy.spendable_trade_goods(state, player_id) if player is not None else 0
    ready = [pid for pid, _ in ready_planets(state, registry, player_id)]
    ranked = sorted(
        ((pid, pay_value(state, registry, pid, player_id)) for pid in ready),
        key=lambda item: (-item[1], item[0]),
    )
    chosen: list[tuple[str, int]] = []
    total = 0
    for pid, res in ranked:
        if total >= need:
            break
        if res <= 0:
            continue
        chosen.append((pid, res))
        total += res
    for item in sorted(chosen, key=lambda i: i[1]):
        if total - item[1] >= need:
            chosen.remove(item)
            total -= item[1]
    missing = max(0, need - total)
    worth = trade_good_value(state, player_id)
    return Spend(tuple(pid for pid, _ in chosen), min(tg, -(-missing // worth)))


def _validate_spend(
    state: GameState,
    registry: StaticDataRegistry,
    player_id: str,
    spend: Spend,
    cost: float,
) -> None:
    """Sprawdza, że płatność jest legalna i pokrywa koszt (nadwyżka przepada)."""
    player = state.players.get(player_id)
    if player is None:
        raise ValueError(UNKNOWN_PLAYER_MESSAGE)
    if len(set(spend.planets)) != len(spend.planets):
        raise ValueError("The same planet was selected to pay twice.")
    ready = {pid for pid, _ in ready_planets(state, registry, player_id)}
    for pid in spend.planets:
        if pid not in ready:
            raise ValueError(f"Planet {pid} is not controlled or is already exhausted.")
    spendable = economy.spendable_trade_goods(state, player_id)
    if spend.trade_goods < 0 or spend.trade_goods > spendable:
        raise ValueError(f"Not enough trade goods: {spend.trade_goods} > {spendable}.")
    paid = (
        sum(pay_value(state, registry, pid, player_id) for pid in spend.planets)
        + spend.trade_goods * trade_good_value(state, player_id)
    )
    if paid < cost:
        raise ValueError(f"Payment too low: {paid} spent < cost {cost:g}.")


def produce(
    state: GameState,
    grid: HexGrid,
    registry: StaticDataRegistry,
    player_id: str,
    orders: list[ProductionOrder],
    spend: Spend | None = None,
    *,
    exhaust_aida: bool = False,
    captured: CapturedSpend | None = None,
    commander_trade_good: bool = False,
    exhaust_sarween: bool = False,
    adjacent: Sequence[AdjacentPlacement] = (),
) -> GameState:
    """Wykonuje produkcję w aktywnym systemie: walidacja → płatność → postawienie jednostek.

    ``commander_trade_good`` - gracz bierze 1 TG „when your units use PRODUCTION” (Tungstantus,
    PERMIT ``production.gain_trade_good``) PRZED zapłatą, więc może go wydać na te jednostki.
    ``adjacent`` - PAX Integrated Economy: up to floor(structures/2) of the produced units are
    placed in systems ADJACENT to the producing one that contain the player's units.

    Reguły (RULES.md 33.2–33.3, R_production / R_producing_units / R_component_limitations):
    limit PRODUCTION wspólny dla akcji; blokada statków; siły naziemne tylko na planetach z
    producentem (lub planetach gracza/przestrzeni, gdy produkuje jednostka w przestrzeni);
    rezerwa (poza fighter/infantry); koszt płacony zasobami gotowych planet (wyczerpywane)
    i TG, nadwyżka przepada. ``spend=None`` → automatyczna płatność (``auto_pay``).

    Raises:
        ValueError: Przy złamaniu którejkolwiek reguły (stan wejściowy bez zmian).
    """
    timing.require_no_limit_window(state)  # nadwyżka puli floty najpierw (RULES.md 42.1)
    # Produkcja z grantu (karta, technologia, agenda) ma własne okno — może trwać w oknie
    # secondary karty strategii albo poza akcją. Zwykła produkcja należy do kroku PRODUCTION
    # akcji taktycznej i wymaga, by stół na gracza czekał (RULES.md 29.2, 33.2).
    if state.production_grant is None:
        timing.require_no_open_window(state)
        timing.require_tactical_step(state, TacticalStep.PRODUCTION, what="Production")
    timing.require_no_reaction_pause(state)  # pauza ochronna (RULES.md 54.10)
    active = production_system(state)
    orders = [o for o in orders if o.count > 0]
    if commander_trade_good and active is not None and orders:
        reason = commander_trade_good_problem(state, player_id)
        if reason is not None:
            raise ValueError(reason)
        state = state.clone()
        # F_ul tungstantus 1.1: TG zdobyty od razu (zdarzenie TG) - można nim zapłacić; bez
        # jednostek nic (1.2).
        economy.gain_trade_goods(state, player_id, 1)
        # RULES.md 34 (visibility): the TG is often spent in the same action, so the plain TG
        # delta would hide it - an explicit Activity note with a notice.
        ability_notes.note_point(
            state, player_id, rules_hooks.POINT_PRODUCTION_GAIN_TRADE_GOOD, "+1 trade good"
        )
        active_effects.add_effect(state, COMMANDER_TG_USED, Duration.TURN, owner=player_id)
    validate_production(
        state, grid, registry, player_id, orders, exhaust_aida=exhaust_aida,
        exhaust_sarween=exhaust_sarween, captured=captured,
    )
    validate_adjacent(state, grid, registry, player_id, orders, adjacent)
    if active is None or not orders:
        return state.clone()
    if _captured_counts(captured):
        # Amalgamation: zwrot PRZED sprawdzeniem rezerwy - własna jednostka wraca do rezerwy.
        state = state.clone()
        return_captured(state, player_id, captured)

    zones = allowed_ground_zones(state, registry, player_id, active)
    wanted: dict[str, int] = {}
    placed: list[tuple[ProductionOrder, str]] = []
    for o in orders:
        if is_space_unit(o.base_type):
            if o.zone not in (None, "space"):
                raise ValueError(f"Ship {o.base_type} can only be placed in space.")
            zone = "space"
        else:
            if o.zone is None:
                raise ValueError(f"Ground force {o.base_type} requires a planet.")
            if o.zone not in zones:
                if o.zone is not None and planet_stats.is_demilitarized(state, o.zone):
                    raise ValueError(
                        f"Cannot place {o.base_type} on {o.zone}: a planet with the "
                        "Demilitarized Zone cannot receive units."
                    )
                raise ValueError(
                    f"Cannot place {o.base_type} on {o.zone}: needs a planet with your "
                    "producing unit (or your planet / space when a ship produces)."
                )
            zone = o.zone
        wanted[o.base_type] = wanted.get(o.base_type, 0) + o.count
        placed.append((o, zone))
    adjacent_items = [item for item in adjacent if item.count > 0]
    # PAX Integrated Economy: some of the produced units go to an adjacent system. They still
    # count for the limit, the budget and the reinforcements (validated on the full orders above);
    # only the physical placement is split.
    here = placed
    if adjacent_items:
        adjacent_left: dict[str, int] = {}
        for item in adjacent_items:
            adjacent_left[item.base_type] = (
                adjacent_left.get(item.base_type, 0) + item.count
            )
        here = []
        for o, zone in placed:
            take = min(adjacent_left.get(o.base_type, 0), o.count)
            adjacent_left[o.base_type] = adjacent_left.get(o.base_type, 0) - take
            if o.count - take > 0:
                here.append((replace(o, count=o.count - take), zone))
    board_takes: list[tuple[str, str]] = []  # (typ, źródło) - zdjęte z planszy przed postawieniem
    for base_type, count in wanted.items():
        left = reinforcements_left(state, player_id, base_type)
        if left is not None and count > left:
            # R_component_limitations: brakujące sztuki gracz może zdjąć z systemów bez swojego
            # żetonu (``core.board_reinforcements``) - tylko wskazane przez niego źródła.
            sources = [src for o in orders if o.base_type == base_type for src in o.sources]
            if len(sources) < count - left:
                raise ValueError(
                    f"Not enough {base_type} in reinforcements: {count} > {left} left "
                    "(choose units on the board to take, from systems without your command token)."
                )
            board_takes += [(base_type, src) for src in sources[: count - left]]

    cost = order_cost(
        state, registry, player_id, paid_orders(orders, captured),
        exhaust_aida=exhaust_aida, exhaust_sarween=exhaust_sarween,
    )
    pay = spend if spend is not None else auto_pay(state, registry, player_id, cost)
    _validate_spend(state, registry, player_id, pay, cost)

    new_state = state.clone()
    placed_zones: dict[str, dict[str, int]] = {}
    for o, zone in here:
        by_type = placed_zones.setdefault(zone, {})
        by_type[o.base_type] = by_type.get(o.base_type, 0) + o.count
    adjacent_zones: dict[str, dict[str, dict[str, int]]] = {}
    for item in adjacent_items:
        zone = "space" if is_space_unit(item.base_type) else str(item.zone)
        by_type = adjacent_zones.setdefault(item.position, {}).setdefault(zone, {})
        by_type[item.base_type] = by_type.get(item.base_type, 0) + item.count
    # ``zones`` = placements in the producing system; ``adjacent_zones`` = PAX Integrated Economy
    # adjacent placements (position -> zone -> type -> count) - UNITS_PRODUCED hooks read both.
    produced_ctx = {"player": player_id, "position": active, "units": dict(wanted),
                    "zones": placed_zones, "adjacent_zones": adjacent_zones}
    outside = standalone_grant(state)
    if outside is not None:  # which units produced (Agency Supply Network, RULES.md 62.25)
        produced_ctx["producers"] = [
            f"{p.zone}|{p.base_type}" for p in producers(state, registry, player_id, active)
        ]
    # Granty z kart (Sling Relay, Integrated Economy, Freelancers) mówią „produce", a nie „use
    # PRODUCTION": nie odpalają zdarzenia PRODUCTION_USED (Self-Assembly, Sarween itd.).
    free_grant = active_grant(state, player_id)
    uses_production = free_grant is None
    if uses_production:
        triggers.fire(
            new_state,
            GameEvent.PRODUCTION_USED,
            Moment.WHEN,
            subject=player_id,
            ctx=produced_ctx,
        )
    triggers.fire(
        new_state,
        GameEvent.UNITS_PRODUCED,
        Moment.WHEN,
        subject=player_id,
        ctx=produced_ctx,
    )
    from src.core import board_reinforcements  # lokalnie: moduł woła production

    for base_type, source in board_takes:
        board_reinforcements.take_from_board(new_state, player_id, base_type, source)
    system = new_state.systems[active]
    for o, zone in here:
        unit_ops.place_units(
            new_state, system, zone, player_id, o.base_type, o.count, UnitCause.PLACED
        )
        # Siły naziemne/struktura na planecie mogą nadać kontrolę (RULES.md 23).
        if zone != "space":
            control.recompute_from_units(new_state, active, zone)
    for item in adjacent_items:
        # PAX Integrated Economy: the unit appears in the adjacent system (space or a controlled
        # planet there), not in the producing one.
        dest_zone = "space" if is_space_unit(item.base_type) else str(item.zone)
        unit_ops.place_units(
            new_state, new_state.systems[item.position], dest_zone, player_id,
            item.base_type, item.count, UnitCause.PLACED,
        )
        if dest_zone != "space":
            control.recompute_from_units(new_state, item.position, dest_zone)
    apply_payment(new_state, player_id, list(pay.planets), pay.trade_goods)
    if exhaust_aida:
        exhaust.exhaust_technology(new_state, player_id, AIDA)
    if exhaust_sarween:
        exhaust.exhaust_technology(new_state, player_id, SARWEEN)
    if active_grant(state, player_id) is not None:
        # Jednorazowa produkcja z karty nie zużywa limitu PRODUCTION kroku — tylko znika
        # (albo przechodzi do kolejnego systemu z kolejki).
        new_state.production_grant = next_grant(state.production_grant)
        _grant_finished(new_state)
    else:
        new_state.production_used = (
            state.production_used
            + sum(o.count for o in orders)
            - free_cargo_units(state, registry, player_id, orders)
            - free_small_units(state, player_id, orders)
        )
    placement_prefix = "" if uses_production else _GRANT_ZONE_PREFIX
    placed_now = {zone: dict(by_type) for zone, by_type in state.production_placed.items()}
    for o, zone in here:
        by_type = placed_now.setdefault(f"{placement_prefix}{zone}", {})
        by_type[o.base_type] = by_type.get(o.base_type, 0) + o.count
    new_state.production_placed = placed_now
    adjacent_now = {
        position: {zone: dict(by_type) for zone, by_type in by_zone.items()}
        for position, by_zone in state.production_adjacent.items()
    }
    for item in adjacent_items:
        zone = "space" if is_space_unit(item.base_type) else str(item.zone)
        by_type = adjacent_now.setdefault(item.position, {}).setdefault(zone, {})
        by_type[item.base_type] = by_type.get(item.base_type, 0) + item.count
    new_state.production_adjacent = adjacent_now
    triggers.fire(
        new_state,
        GameEvent.UNITS_PRODUCED,
        Moment.AFTER,
        subject=player_id,
        ctx=produced_ctx,
    )
    if uses_production:
        triggers.fire(
            new_state,
            GameEvent.PRODUCTION_USED,
            Moment.AFTER,
            subject=player_id,
            ctx=produced_ctx,
        )
    if free_grant is not None and free_grant.free:
        # Sling Relay / Integrated Economy działają poza krokiem PRODUCTION akcji taktycznej, więc
        # nikt nie sprawdzi limitów „przy wyjściu z kroku": capacity i fleet pool liczymy od razu
        # (okno usuwania nadwyżki otwiera się natychmiast po produkcji).
        from src.core import capacity, fleet_pool

        new_state = capacity.open_capacity_check(new_state, registry, active)
        new_state = fleet_pool.open_fleet_pool_check(new_state, active)
    if (
        state.production_grant is not None
        and state.production_grant.source
        and new_state.production_grant is None
    ):
        # The card-granted window is over (PAX Discretionary Spending / Pax Magnifica, and a
        # free grant that carries its own follow-up, e.g. The Forgotten's give-away).
        rules_hooks.run_persistent(
            rules_hooks.POINT_PRODUCTION_FINISHED,
            new_state,
            player_id,
            {"source": state.production_grant.source, "produced": True},
        )
    return new_state


def skip_grant(state: GameState) -> GameState:
    """Rezygnacja z jednorazowej produkcji z karty (Freelancers: „you MAY produce")."""
    if state.production_grant is None:
        raise ValueError("There is no card-granted production to skip.")
    if state.production_grant.mandatory:
        raise ValueError(
            f"{state.production_grant.source or 'This card'} cannot be used without producing "
            "a unit - produce one."
        )
    new_state = state.clone()
    restore = state.production_grant.restore_used
    source = state.production_grant.source
    new_state.production_grant = next_grant(state.production_grant)
    if restore is not None and new_state.production_grant is None:
        new_state.production_used = restore  # the interrupted production resumes (ASN, 62.25)
    _grant_finished(new_state)
    if source and new_state.production_grant is None:
        # "Finish production" on a card-granted window (PAX Discretionary Spending / Pax
        # Magnifica) or a free grant with its own follow-up (The Forgotten's give-away).
        from src.core import rules_hooks

        rules_hooks.run_persistent(
            rules_hooks.POINT_PRODUCTION_FINISHED,
            new_state,
            state.production_grant.player_id if state.production_grant else "",
            {"source": source, "produced": False},
        )
    return new_state


def _grant_finished(state: GameState) -> None:
    """Grant z karty eksploracji (Freelancers) się skończył: eksploracja planety dobiega końca."""
    if state.production_grant is None and state.exploration is not None:
        from src.core import exploration  # lokalnie: exploration importuje ten moduł

        exploration.after_grant(state)


def foreign_grant_reason(state: GameState, player_id: str) -> str | None:
    """Powód wstrzymania gracza, gdy INNY gracz produkuje z grantu w tej akcji (np. Dirzuga
    Rophal: „The unit is produced before ships move” - F_arborec). ``None`` = można działać."""
    grant = state.production_grant
    if grant is None or grant.player_id == player_id or grant.standalone:
        return None
    who = grant.source or "Another player's production"
    return f"{who}: wait until {grant.player_id} finishes producing."


def next_grant(grant: ProductionGrant | None) -> ProductionGrant | None:
    """Grant dla następnego systemu z ``queue`` (``None``, gdy kolejka pusta)."""
    if grant is None or not grant.queue:
        return None
    return grant.model_copy(update={"position": grant.queue[0], "queue": list(grant.queue[1:])})

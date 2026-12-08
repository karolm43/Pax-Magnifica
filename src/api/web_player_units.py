"""web-data: planety i jednostki gracza (kontrola, rozstawione i posiadane jednostki, ekonomia).

Wydzielone z ``web_data.py``.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from src.core import relic_planets
from src.core.combat import resolve_unit_variant
from src.core.game_state import GameState
from src.core.planet_stats import planet_stats
from src.core.registry import StaticDataRegistry
from src.core.unit_catalog import (
    ASYNC_ID_BY_BASE_TYPE,
    UNIT_CAP_BY_ASYNC_ID,
)


def _controlled_planets_from_systems(player_id: str, state: GameState) -> list[str]:
    """Lista planet kontrolowanych przez gracza wg ``planet_owners`` w systemach.

    Opcja A (jedno źródło prawdy): kontrola planety mieszka w systemie
    (``SystemState.planet_owners``), a lista planet gracza jest z niego WYLICZANA.
    Dzięki temu panel gracza (``playerData.planets``/ekonomia) i mapa pokazują to
    samo — koniec desyncu z Bug 3. Sortujemy dla stabilności dokumentu.
    """
    owned = [
        planet_id
        for system in state.systems.values()
        for planet_id, owner in system.planet_owners.items()
        if owner == player_id
    ]
    owned += [p for p, owner in state.offboard_planets.items() if owner == player_id]
    player = state.players.get(player_id)
    owned += list(player.ocean_cards) if player is not None else []  # ocean cards (62.26)
    return sorted(owned)


def _deployed_counts_by_player(state: GameState) -> dict[str, dict[str, int]]:
    """Liczy jednostki na planszy per gracz i ``asyncId`` (przestrzeń + planety).

    Zwraca ``{player_id: {asyncId: liczba}}``. Używane do ``unitCounts.deployedCount``
    (ile sztuk danego typu stoi na mapie — reszta to rezerwa).
    """
    result: dict[str, dict[str, int]] = {}

    def add(player_id: str, base_type: str, count: int) -> None:
        async_id = ASYNC_ID_BY_BASE_TYPE.get(base_type)
        if async_id is None or count <= 0:
            return
        bucket = result.setdefault(player_id, {})
        bucket[async_id] = bucket.get(async_id, 0) + count

    for system in state.systems.values():
        for player_id, by_type in system.space_units.items():
            for base_type, count in by_type.items():
                add(player_id, base_type, count)
        for by_player in system.planet_units.values():
            for player_id, by_type in by_player.items():
                for base_type, count in by_type.items():
                    add(player_id, base_type, count)
    return result


def _units_owned_for_faction(
    faction_id: str | None,
    technologies: list[str],
    registry: StaticDataRegistry,
    breakthrough_unlocked: bool = False,
    breakthrough_flipped: bool = False,
) -> list[str]:
    """Lista ID jednostek posiadanych przez gracza (baza/ulepszenie, generyczne/frakcyjne).

    Reguły (zgodne z AsyncTI4, nie z pamięci — potwierdzone na danych żywej gry,
    patrz docs/RULES.md 10):
    - Dla każdego ``asyncId`` wybieramy DOKŁADNIE JEDNĄ jednostkę. Posiadanie dwóch
      jednostek o tym samym asyncId (np. bazowa + frakcyjna) psuło ``lookupUnit``.
    - Wariant ULEPSZONY (``upgrades_from_unit_id``) wygrywa z bazowym TYLKO gdy gracz
      zbadał jego wymaganą technologię (``required_tech_id``). W przeciwnym razie
      gracz ma wariant bazowy (Bug 11: dawniej upgrade był zawsze pomijany, więc
      panel i mapa pokazywały statystyki bazowe nawet po zbadaniu technologii).
    - Jednostki za technologią (np. War Sun, ``required_tech_id="ws"``) nie są
      posiadane, dopóki gracz jej nie zbada — chyba że frakcja ma wariant wrodzony
      bez wymaganej technologii (np. Muaat ``muaat_warsun``).
    - Wariant frakcyjny gracza = jednostka z listy ``FactionDef.units`` ALBO z pasującym
      polem ``faction``. Lista ``units`` frakcji jest AUTORYTATYWNA: Keleres dzieli
      ``keleres_flagship``/``keleres_mech`` między 3 warianty, ale pole ``faction``
      jednostki wskazuje tylko jeden z nich — bez listy ``units`` dwa warianty gubiły
      swój flagship/mech (RULES.md 10).
    - Pomija placeholdery (``nowarsun``) i niestandardowe asyncId (cavalry itd.).
    """
    standard_async = set(ASYNC_ID_BY_BASE_TYPE.values())
    owned: set[str] = set()
    for base_type in ASYNC_ID_BY_BASE_TYPE:
        # The ONE variant resolver (``core/combat``): same pick as the real fight, including
        # Nekro-assimilated upgrades and the breakthrough units (audit 2026-12-01, section 4).
        unit = resolve_unit_variant(
            registry, faction_id, technologies, base_type, breakthrough_unlocked,
            breakthrough_flipped,
        )
        if unit is None or unit.id == "nowarsun":
            continue  # no unit, or the stat-less placeholder of a War Sun not yet researched
        if unit.async_id is None or unit.async_id not in standard_async:
            continue  # cavalry / odd asyncIds
        owned.add(unit.id)
    return sorted(owned)


def _unit_counts(deployed: dict[str, int]) -> dict[str, dict[str, int]]:
    """Buduje ``unitCounts`` = ``{asyncId: {unitCap, deployedCount}}`` dla gracza.

    ``unitCap`` z limitów supply (``UNIT_CAP_BY_ASYNC_ID``, źródło: AsyncTI4),
    ``deployedCount`` z liczby jednostek na planszy. Panel rezerwy pokazuje
    ``unitCap - deployedCount``.
    """
    return {
        async_id: {"unitCap": cap, "deployedCount": deployed.get(async_id, 0)}
        for async_id, cap in UNIT_CAP_BY_ASYNC_ID.items()
    }


class _Economy:
    """Rozbicie ekonomii planet gracza (reguła AsyncTI4, RULES.md 7).

    Dwie warstwy: bieżące (``resources``/``influence``/optimal/flex) i łączne
    (``tot*``). Planety kontrolowane trafiają do obu (jak dotąd); pseudo-planeta
    reliktu WYCZERPANA tylko do ``tot*`` - tak jak wyczerpana planeta w modelu
    "gotowe vs łączne".
    """

    __slots__ = (
        "resources", "influence", "opt_res", "opt_inf", "flex",
        "tot_resources", "tot_influence", "tot_opt_res", "tot_opt_inf", "tot_flex",
    )

    def __init__(self) -> None:
        self.resources = 0
        self.influence = 0
        self.opt_res = 0
        self.opt_inf = 0
        self.flex = 0
        self.tot_resources = 0
        self.tot_influence = 0
        self.tot_opt_res = 0
        self.tot_opt_inf = 0
        self.tot_flex = 0

    def add(self, resources: int, influence: int) -> None:
        """Dolicza kartę planety (też GOTOWĄ pseudo-planetę) do sum bieżących i łącznych."""
        self.add_ready(resources, influence)
        self.add_total(resources, influence)

    def add_ready(self, resources: int, influence: int) -> None:
        """Dolicza KARTĘ GOTOWĄ: bieżące sumy + optimal/flex."""
        self.resources += resources
        self.influence += influence
        self.opt_res += _optimal(resources, influence)
        self.opt_inf += _optimal(influence, resources)
        self.flex += _flex(resources, influence)

    def add_total(self, resources: int, influence: int) -> None:
        """Dolicza do sum ŁĄCZNYCH (także wyczerpane pseudo-planety): ``tot*``."""
        self.tot_resources += resources
        self.tot_influence += influence
        self.tot_opt_res += _optimal(resources, influence)
        self.tot_opt_inf += _optimal(influence, resources)
        self.tot_flex += _flex(resources, influence)


def _optimal(value: int, other: int) -> int:
    """``getOptimal*``: wartość, gdy jest większa od drugiej; inaczej 0."""
    return value if value > other else 0


def _flex(resources: int, influence: int) -> int:
    """``flex``: wartość, gdy zasoby i wpływ równe; inaczej 0."""
    return resources if resources == influence else 0


def _pseudo_planets(
    state: GameState, registry: StaticDataRegistry, player_id: str
) -> list[dict[str, Any]]:
    """Pseudo-planety reliktów gracza dla panelu: ``{id, relic, name, resources, influence,
    exhausted, spendable}``.

    Osobna lista od ``planets``: planeta dla płatności/głosowania (The Triad), ale NIE dla
    innych efektów (bez kontroli, celów, jednostek) - patrz ``relic_planets`` i R59.
    Głosujące-only relikty (Syncretone, ``spendable=False``) dostają 0 zasobów; ich wartość
    to tylko wpływ/liczba głosów.
    """
    from src.core.hooks.card_labels import relic_name  # lokalnie: hooki ładują się leniwie

    player = state.players.get(player_id)
    if player is None:
        return []
    exhausted = set(player.exhausted_relics)
    rows: list[dict[str, Any]] = []
    for pseudo, value in sorted(relic_planets.values(state, registry, player_id).items()):
        relic = relic_planets.relic_of(pseudo)
        can_spend = relic_planets.spendable(registry, relic)
        rows.append(
            {
                "id": pseudo,
                "relic": relic,
                "name": relic_name(registry, relic),
                "resources": value if can_spend else 0,
                "influence": value,
                "exhausted": relic in exhausted,
                "spendable": can_spend,
            }
        )
    return rows


def _planet_economy(
    controlled_planets: list[str],
    registry: StaticDataRegistry,
    state: GameState,
    player_id: str,
    pseudo_ready: Mapping[str, tuple[int, int]] | None = None,
    pseudo_total: Mapping[str, tuple[int, int]] | None = None,
) -> _Economy:
    """Liczy ekonomię planet gracza: bieżące (gotowe) + łączne + optimal/flex.

    Gotowość: planeta w ``exhausted_planets`` gracza wchodzi tylko do ``tot*``;
    pozostałe do bieżących i łącznych - to samo, co etykieta UI "available / total".
    ``pseudo_ready``/``pseudo_total`` to ``relic:<id>`` -> (resources, influence): gotowe
    pseudo-planety reliktów wchodzą do obu warstw, wyczerpane tylko do ``tot*``.

    Reguła per karta (źródło: AsyncTI4 ``Planet.getOptimal*``, RULES.md 7):
    - optimalResources = resources, gdy resources > influence, inaczej 0;
    - optimalInfluence = influence, gdy influence > resources, inaczej 0;
    - flex = wartość, gdy resources == influence, inaczej 0.
    """
    econ = _Economy()
    player = state.players.get(player_id)
    exhausted = set(player.exhausted_planets) if player is not None else set()
    for planet_id in controlled_planets:
        stats = planet_stats(state, registry, planet_id)
        if stats is None:
            continue
        if planet_id in exhausted:
            econ.add_total(stats.resources, stats.influence)
        else:
            econ.add(stats.resources, stats.influence)
    for resources, influence in (pseudo_total or {}).values():
        econ.add_total(resources, influence)
    for resources, influence in (pseudo_ready or {}).values():
        econ.add_ready(resources, influence)  # a ready pseudo-planet is also current
    return econ

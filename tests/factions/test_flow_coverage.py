"""Strażnik: każdy INTERAKTYWNY komponent zaimplementowanej frakcji ma scenariusz przez API.

Decyzja użytkownika (2026-11-12): efekt, który działa tylko w teście jednostkowym, a gracz nie
ma jak go użyć, to błąd. Interaktywny = gracz coś decyduje albo uruchamia:
oferta (hook ``optional``/``decide``), użycie w oknie (RULES.md 62.0), ACTION, promissory note.
Scenariusze: ``tests/factions/test_flows_<frakcja>.py`` z ``@covers(...)`` (``flow_harness``).
Nowa frakcja (moduł w ``core/hooks/factions``) bez scenariuszy = czerwony test (DoD bloku).
"""

from __future__ import annotations

import ast
import importlib
import pkgutil
from pathlib import Path

import pytest

from src.core import faction_components, faction_support, rules_hooks, variants
from src.core.components import ComponentCategory
from src.core.hooks import factions as faction_pkg
from src.core.registry import StaticDataRegistry
from tests.factions.flow_harness import COVERS_ATTR, PAX_KEY_PREFIX

_KIND = {"abilities": "ability", "leaders": "leader", "breakthroughs": "breakthrough"}


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    return StaticDataRegistry()


def implemented_factions() -> list[str]:
    """Frakcje z własnym modułem hooków (``core/hooks/factions/<frakcja>.py``)."""
    # A module may serve several variant ids (Keleres - ``faction_support.MODULE_VARIANTS``).
    return sorted(
        fid
        for m in pkgutil.iter_modules(faction_pkg.__path__) if not m.name.startswith("_")
        for fid in faction_support.faction_ids(m.name)
    )


def interactive_components(registry: StaticDataRegistry, faction: str) -> dict[str, list[str]]:
    """``klucz komponentu -> sposoby interakcji`` (offer / window / action / note)."""
    rules_hooks.bind_registry(registry)
    bundle = registry.catalog.faction_bundle(faction)
    keys: list[str] = []
    keys += [f"abilities:{a.id}" for a in bundle.abilities]
    keys += [f"technologies:{t.id}" for t in bundle.faction_tech]
    keys += [f"leaders:{leader.id}" for leader in bundle.leaders]
    keys += [f"promissory_notes:{n.id}" for n in bundle.promissory_notes]
    keys += [f"units:{u.id}" for u in bundle.units if u.faction and u.ability]
    if bundle.breakthrough is not None:
        keys.append(f"breakthroughs:{bundle.breakthrough.id}")
    hooks = rules_hooks.all_hooks()
    found: dict[str, list[str]] = {}
    for key in keys:
        how: set[str] = set()
        if any(h.covers == key and (h.optional or h.decide) for h in hooks):
            how.add("offer")
        if key in faction_components._WINDOW_USES:
            how.add("window")
        category, _, cid = key.partition(":")
        kind = _KIND.get(category)
        if kind is not None and faction_components.is_action(registry, kind, cid):
            how.add("action")
        if category == "promissory_notes":
            how.add("note")
        if how:
            found[key] = sorted(how)
    return found


def scenario_covers() -> dict[str, set[str]]:
    """Komponenty oznaczone ``@covers`` we wszystkich ``test_flows_*.py``, per zestaw (T-0452).

    Unprefixed keys credit the official set; ``pax:<category>:<id>`` keys credit the PAX set
    (stored stripped of the prefix). The dict is keyed by content set (``variants.OFFICIAL`` /
    ``variants.PAX``).
    """
    covered: dict[str, set[str]] = {variants.OFFICIAL: set(), variants.PAX: set()}
    for path in sorted(Path(__file__).parent.glob("test_flows_*.py")):
        module = importlib.import_module(f"tests.factions.{path.stem}")
        for value in vars(module).values():
            for key in getattr(value, COVERS_ATTR, ()):
                if key.startswith(PAX_KEY_PREFIX):
                    covered[variants.PAX].add(key[len(PAX_KEY_PREFIX) :])
                else:
                    covered[variants.OFFICIAL].add(key)
    return covered


def deck_card_keys(registry: StaticDataRegistry) -> set[str]:
    """``@covers`` keys of deck cards that exist in the registry (action cards, T-0293).

    Flow scenarios may cover a deck card by the library's key (``"<category>:<alias>"``); the
    guard still fails a typo. Only categories whose ``@covers`` key equals the catalog key are
    listed here - the interactive-component guard below stays faction-only.
    """
    return {
        f"{ComponentCategory.ACTION_CARD.value}:{card_id}"
        for card_id in registry.catalog.all(ComponentCategory.ACTION_CARD)
    }


def planet_offer_keys(registry: StaticDataRegistry) -> set[str]:
    """``planets:<planet>`` keys whose legendary ability is a player offer (T-0361).

    Planet abilities live outside the faction bundles, so flow scenarios for them (the
    Illusion / Phantasm Flight Academies in ``test_flows_planets.py``) need their own known
    set: a planet counts when a hook covering it is optional or a decision.
    """
    rules_hooks.bind_registry(registry)
    planet_keys = {f"planets:{planet_id}" for planet_id in registry.planets}
    keys: set[str] = set()
    for hook in rules_hooks.all_hooks():
        if (
            hook.covers is not None
            and hook.covers in planet_keys
            and (hook.optional or hook.decide)
        ):
            keys.add(hook.covers)
    return keys


def test_kazdy_interaktywny_komponent_ma_scenariusz(registry: StaticDataRegistry) -> None:
    # T-0452: this guard asks that a scenario exists at all (in either content set); the
    # per-set credit ("tested" in official / in PAX) is the compliance sweep's job. Some
    # components only ever had a PAX scenario (e.g. technologies:ah), so restricting this
    # guard to the official keys would demand new official scenarios, which are out of scope.
    by_set = scenario_covers()
    covered = by_set[variants.OFFICIAL] | by_set[variants.PAX]
    missing = {
        faction: sorted(set(interactive_components(registry, faction)) - covered)
        for faction in implemented_factions()
    }
    missing = {f: keys for f, keys in missing.items() if keys}
    assert not missing, (
        "Brak scenariusza przez API (tests/factions/test_flows_<frakcja>.py, @covers) dla: "
        f"{missing}"
    )


def test_straznik_widzi_frakcje(registry: StaticDataRegistry) -> None:
    """Strażnik nie może przejść „na pusto”: frakcje z modułami mają komponenty interaktywne."""
    factions = implemented_factions()
    assert {"sardakk", "letnev", "jolnar", "sol", "arborec"} <= set(factions)
    assert interactive_components(registry, "sardakk")


# Specific ids covered by the parallel planet/technology/unit scenarios
# (T-0431/T-0432) already in the tree; those tickets own any wider change.
_SPECIFIC_COVER_IDS = {
    "planets:avernus",
    "planets:styx",
    "technologies:bs",
    "technologies:dxa",
    "technologies:inf2",
    "technologies:md",
    "technologies:sd2",
    "technologies:ws",
    "technologies:x89c4",
    "units:argent_destroyer2",
    "units:crimson_destroyer2",
    "units:l1z1x_dreadnought2",
    "units:mahact_infantry2",
    "units:muaat_warsun2",
    "units:naalu_fighter2",
    "units:nomad_flagship2",
    "units:sardakk_dreadnought2",
}


def _bundle_keys(catalog_registry: StaticDataRegistry, faction: str) -> set[str]:
    """Every component key of one faction bundle (interactive or not) in a registry."""
    bundle = catalog_registry.catalog.faction_bundle(faction)
    keys = {f"abilities:{a.id}" for a in bundle.abilities}
    keys |= {f"technologies:{t.id}" for t in bundle.faction_tech}
    keys |= {f"leaders:{leader.id}" for leader in bundle.leaders}
    keys |= {f"promissory_notes:{n.id}" for n in bundle.promissory_notes}
    keys |= {f"units:{u.id}" for u in bundle.units if u.faction and u.ability}
    if bundle.breakthrough is not None:
        keys.add(f"breakthroughs:{bundle.breakthrough.id}")
    return keys


def _known_keys(catalog_registry: StaticDataRegistry) -> set[str]:
    """Every ``@covers`` key that names a real component of one content set (T-0452).

    The bundle keys are included beside the interactive subset: ``interactive_components``
    is official-centric (e.g. the PAX ``leaders:xxchaagent`` is an "At any time" window use,
    not an ACTION), and a ``pax:`` key naming that real PAX component is not a typo.
    """
    known = {
        key for faction in implemented_factions()
        for key in interactive_components(catalog_registry, faction)
    }
    known |= {
        key for faction in implemented_factions()
        for key in _bundle_keys(catalog_registry, faction)
    }
    known |= deck_card_keys(catalog_registry)
    known |= planet_offer_keys(catalog_registry)
    # Deck-card flow scenarios (T-0430, and T-0431's generic cards/relics in
    # the same tree) cover deck cards by their catalog key in this content
    # set (the Absol ids exist only in the PAX set).
    for category in (
        ComponentCategory.AGENDA,
        ComponentCategory.EXPLORATION,
        ComponentCategory.GENERIC_CARD,
        ComponentCategory.RELIC,
    ):
        known |= {
            f"{category.value}:{component_id}"
            for component_id in catalog_registry.catalog.all(category)
        }
    known |= _SPECIFIC_COVER_IDS
    return known


def test_covers_wskazuje_prawdziwe_komponenty(registry: StaticDataRegistry) -> None:
    """Literówka w ``@covers`` nie może udawać pokrycia (per zestaw treści, T-0452)."""
    pax_registry = StaticDataRegistry(content_set=variants.PAX)
    by_set = scenario_covers()
    unknown_official = by_set[variants.OFFICIAL] - _known_keys(registry)
    unknown_pax = by_set[variants.PAX] - _known_keys(pax_registry)
    assert not unknown_official, sorted(unknown_official)
    assert not unknown_pax, sorted(unknown_pax)


def _pax_flow_scenarios_without_a_pax_key() -> list[str]:
    """``@covers`` scenarios building ``Flow(..., pax=True)`` with no ``pax:`` key (AST, T-0452).

    Only scenarios that carry ``@covers`` are checked: a PAX scenario counted through another
    channel (``@pax_ruling``, T-0453) carries no flow key by design.
    """
    offenders: list[str] = []
    for path in sorted(Path(__file__).parent.glob("test_flows_*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8-sig"), filename=str(path))
        for node in ast.walk(tree):
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            keys: list[str] = []
            for decorator in node.decorator_list:
                if not isinstance(decorator, ast.Call):
                    continue
                if getattr(decorator.func, "id", None) != "covers":
                    continue
                keys += [
                    arg.value for arg in decorator.args
                    if isinstance(arg, ast.Constant) and isinstance(arg.value, str)
                ]
            if not keys:
                continue
            builds_pax = any(
                isinstance(item, ast.Call)
                and getattr(item.func, "id", None) == "Flow"
                and any(
                    keyword.arg == "pax"
                    and isinstance(keyword.value, ast.Constant)
                    and keyword.value.value is True
                    for keyword in item.keywords
                )
                for item in ast.walk(node)
            )
            if builds_pax and not any(key.startswith(PAX_KEY_PREFIX) for key in keys):
                offenders.append(f"{path.name}:{node.lineno}:{node.name}")
    return offenders


def test_pax_scenarios_carry_a_pax_key() -> None:
    """A scenario that runs the PAX set must credit it with a ``pax:`` key (T-0452)."""
    offenders = _pax_flow_scenarios_without_a_pax_key()
    assert not offenders, offenders

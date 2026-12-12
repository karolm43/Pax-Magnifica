"""Rulings and card clauses as a test contract (user decision 2026-11-16).

Every ruling point in ``docs/rules_tirules/F_<faction>.md`` and every sentence (clause) of a
faction component's asset text gets a stable ID. A test that checks a given ruling or clause is
marked with ``@ruling("<ID>", ...)``. The guard ``tests/test_ruling_coverage.py`` requires that
EVERY ID of an audited faction has a test or an explicit status in ``tests/rulings_status.json``.

ID format:

- ruling: ``F_xxcha/quash/1.1`` - file, section (heading slug without the type parenthesis,
  ``Ω`` = ``omega``), point number (sub-point after the dot);
- card clause: ``abilities:quash#2``, ``leaders:xxchacommander#unlock`` - component key as in
  ``rules_hooks.covered_components``, sentence number from 1 (sentences are split on ``.``, ``;``
  and newline; an ability's timing window is the start of sentence 1).

General contract (user decision 2026-11-17): the same rules apply to rulings of generic cards
and components (``C_<type>.md``) and general rules (``R_<topic>.md``), IDs ``C_agendas/<card>/1``,
``R_movement/notes/2`` (the "Related Topics" section is links - skipped). In card files
(``CARD_FILES``) only sections of cards with a registered hook are required (an unimplemented
card = a future requirement: the guard turns red once the card gets a hook), plus sections that
cannot be matched to any card. Audit debt: ``tests/rulings_debt.json`` (may only shrink).

Preview a checklist: ``uv run python -m tests.rulings xxcha`` or ``... tests.rulings C_relics``
(``--help`` for usage).
"""

from __future__ import annotations

import io
import re
import sys
import unicodedata
from collections.abc import Callable
from pathlib import Path
from typing import Any

RULINGS_DIR = Path(__file__).resolve().parent.parent / "docs" / "rules_tirules"
RULING_ATTR = "__rulings__"

# Faction hook module -> rulings file, when the names differ.
_RULINGS_FILE = {
    "jolnar": "F_jol_nar", "l1z1x": "F_lizix", "sardakk": "F_norr", "naaz": "F_naaz_rokha",
    "cabal": "F_vuilraith", "titans": "F_ul", "ghost": "F_creuss", "crimson": "F_rebellion",
    "ralnel": "F_ral_nel",
    "keleresa": "F_keleres", "keleresm": "F_keleres", "keleresx": "F_keleres",
}

_BULLET = re.compile(r"^(?P<indent>\s*)- (?P<text>.+)$")
_SPLIT = re.compile(r"(?<=[.;!?])\s+|\n+")


def ruling(*ids: str) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    """Marks a test: it checks these rulings / card clauses (IDs as in the module docstring)."""

    def decorate(fn: Callable[..., Any]) -> Callable[..., Any]:
        setattr(fn, RULING_ATTR, tuple(getattr(fn, RULING_ATTR, ())) + ids)
        return fn

    return decorate


def rulings_file(faction: str) -> Path:
    return RULINGS_DIR / f"{_RULINGS_FILE.get(faction, f'F_{faction}')}.md"


def _slug(heading: str) -> str:
    text = re.sub(r"\([^)]*\)\s*$", "", heading.replace("Ω", " omega "))
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def parse_rulings(path: Path) -> dict[str, str]:
    """``{ID: text}`` of every point in a rulings file (in file order)."""
    found: dict[str, str] = {}
    prefix = path.stem
    section = ""
    seen_sections: dict[str, int] = {}
    counters: list[int] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("## "):
            section = _slug(line[3:])
            seen_sections[section] = seen_sections.get(section, 0) + 1
            if seen_sections[section] > 1:
                section = f"{section}-{seen_sections[section]}"
            counters = []
            continue
        match = _BULLET.match(line)
        if match is None or not section:
            continue
        depth = len(match["indent"].expandtabs(4)) // 4
        counters = counters[: depth + 1]
        while len(counters) <= depth:
            counters.append(0)
        counters[depth] += 1
        number = ".".join(str(n) for n in counters)
        found[f"{prefix}/{section}/{number}"] = match["text"].strip()
    return found


def clauses(text: str) -> list[str]:
    return [part.strip() for part in _SPLIT.split(text) if part.strip()]


def component_texts(registry: Any, faction: str) -> dict[str, str]:
    """``{component key: full text}`` of a faction's components (as in ``completeness``)."""
    bundle = registry.catalog.faction_bundle(faction)
    texts: dict[str, str] = {}
    for ability in bundle.abilities:
        parts = [ability.window or "", ability.window_effect or "", ability.permanent_effect or ""]
        body = ""
        if parts[0]:
            body = f"{parts[0]}: {parts[1]}".strip()
        body = " ".join(p for p in (body, parts[2]) if p)
        texts[f"abilities:{ability.id}"] = body
    for tech in bundle.faction_tech:
        texts[f"technologies:{tech.id}"] = tech.text or ""
    for leader in bundle.leaders:
        window = leader.ability_window or ""
        texts[f"leaders:{leader.id}"] = f"{window} {leader.ability_text or ''}".strip()
    for note in bundle.promissory_notes:
        texts[f"promissory_notes:{note.id}"] = (note.texts or {}).get("text", "")
    for unit in bundle.units:
        if unit.faction and unit.ability:
            texts[f"units:{unit.id}"] = unit.ability
    if bundle.breakthrough is not None:
        texts[f"breakthroughs:{bundle.breakthrough.id}"] = bundle.breakthrough.text or ""
    return texts


def component_clauses(registry: Any, faction: str) -> dict[str, str]:
    """``{clause ID: clause}``; leaders with an unlock condition also get ``#unlock``."""
    found: dict[str, str] = {}
    for key, text in component_texts(registry, faction).items():
        for index, part in enumerate(clauses(text), start=1):
            found[f"{key}#{index}"] = part
    for leader in registry.catalog.faction_bundle(faction).leaders:
        condition = leader.unlock_condition or ""
        if condition and condition != "Always Unlocked":
            found[f"leaders:{leader.id}#unlock"] = condition
    return found


def faction_contract(registry: Any, faction: str) -> dict[str, str]:
    """Full list of IDs a faction must cover: rulings + card clauses."""
    contract = parse_rulings(rulings_file(faction)) if rulings_file(faction).exists() else {}
    contract.update(component_clauses(registry, faction))
    return contract


# ============================================================== general contract (C_ and R_)

SKIPPED_SECTIONS = frozenset({"related-topics"})

# Card files: file -> component categories its sections belong to (heading = card name).
CARD_FILES: dict[str, tuple[str, ...]] = {
    "C_action_cards": ("action_cards",),
    "C_agendas": ("agendas",),
    "C_relics": ("relics",),
    "C_technology": ("technologies",),
    "C_promissory_notes": ("promissory_notes",),
    "C_events": ("galactic_events",),
    "C_exploration_cards": ("explores",),
    "C_legendary_planets": ("planets",),
}


def general_files() -> list[str]:
    """General-contract files: every ``C_*`` and ``R_*`` in ``docs/rules_tirules``."""
    return sorted(p.stem for p in RULINGS_DIR.glob("[CR]_*.md"))


def general_rulings(stem: str) -> dict[str, str]:
    """Punkty pliku ``C_``/``R_`` bez sekcji z linkami."""
    return {
        key: text
        for key, text in parse_rulings(RULINGS_DIR / f"{stem}.md").items()
        if key.split("/")[1] not in SKIPPED_SECTIONS
    }


def name_key(name: str) -> str:
    """Key matching a card name to a section heading (no punctuation, ``Ω`` = omega)."""
    text = unicodedata.normalize("NFKD", name.replace("Ω", " omega ")).encode("ascii", "ignore")
    return re.sub(r"[^a-z0-9]", "", text.decode().lower())


def _category_names(registry: Any, category: str) -> dict[str, str]:
    from src.core.components import ComponentCategory

    if category == "technologies":
        return {t.id: t.name for t in registry.technologies.values()}
    if category == "planets":
        # Planets are not catalog components (``registry.planets`` is their table) and a
        # legendary section heading is ``<ability name> <planet name>``
        # (``the-atrament-primor``), so the matchable name combines both (T-0358).
        return {
            planet_id: (
                f"{planet.legendary_ability_name} {planet.name}"
                if planet.legendary_ability_name
                else (planet.name or "")
            )
            for planet_id, planet in registry.planets.items()
        }
    return {k: v.name or "" for k, v in registry.catalog.all(ComponentCategory(category)).items()}


def section_components(registry: Any, stem: str) -> dict[str, list[str]]:
    """``{section: [component keys]}`` of a card file (empty list = matches no card)."""
    from src.core.component_loader import category_excluded
    from src.core.components import ComponentCategory

    exclusions = getattr(registry, "exclusions", ())
    if all(
        category_excluded(ComponentCategory(category), exclusions)
        for category in CARD_FILES[stem]
    ):
        # The whole category is excluded from the game (``assets/excluded_components.json``,
        # T-0260): its sections match no card because the cards are knowingly out of play, so
        # they are NOT "unmatched" - nothing of this file becomes a new requirement. The IDs
        # stay known (``general_rulings``), so existing ``@ruling`` tests and statuses stay valid.
        return {}
    by_key: dict[str, list[str]] = {}
    for category in CARD_FILES[stem]:
        for component_id, name in _category_names(registry, category).items():
            if name:
                by_key.setdefault(name_key(name), []).append(f"{category}:{component_id}")
    sections = dict.fromkeys(key.split("/")[1] for key in general_rulings(stem))

    def keys_of(section: str) -> list[str]:
        key = section.replace("-", "")
        # Codex cards (Ω) are named without "Ω" in the assets - section "hack-election-omega".
        while key not in by_key and key.endswith("omega"):
            key = key[: -len("omega")]
        return sorted(by_key.get(key, []))

    return {s: keys_of(s) for s in sections}


def general_contract(registry: Any, stem: str, covered: frozenset[str]) -> dict[str, str]:
    """IDs required NOW in a ``C_``/``R_`` file (cards with a hook + unmatched sections)."""
    rulings = general_rulings(stem)
    if stem not in CARD_FILES:
        return rulings
    sections = section_components(registry, stem)
    required = {s for s, keys in sections.items() if not keys or any(k in covered for k in keys)}
    return {key: text for key, text in rulings.items() if key.split("/")[1] in required}


_USAGE = """\
usage: uv run python -m tests.rulings <faction | C_<type> | R_<topic>>

Prints the ruling/clause checklist (ID<TAB>text) a faction or a C_/R_ file must cover.
  <faction>   faction id from the assets, e.g. xxcha, keleresm
  C_<type>    card rulings file, e.g. C_relics
  R_<topic>   general rules file, e.g. R_movement
"""


def main(argv: list[str]) -> int:
    """CLI entry point: print one checklist, or usage / valid names on bad input."""
    from src.core import rules_hooks
    from src.core.registry import StaticDataRegistry

    if isinstance(sys.stdout, io.TextIOWrapper):
        sys.stdout.reconfigure(encoding="utf-8")
    if len(argv) != 1 or argv[0] in ("-h", "--help"):
        print(_USAGE, end="")
        return 0 if argv[:1] in (["-h"], ["--help"]) else 2
    name = argv[0]
    registry = StaticDataRegistry()
    rules_hooks.bind_registry(registry)
    if name[:2] in ("C_", "R_"):
        if name not in general_files():
            valid = " ".join(general_files())
            print(f"unknown rules file: {name}\nvalid: {valid}", file=sys.stderr)
            return 2
        items = general_contract(registry, name, rules_hooks.covered_components())
    else:
        if name not in registry.factions:
            valid = " ".join(sorted(registry.factions))
            print(f"unknown faction: {name}\nvalid: {valid}", file=sys.stderr)
            return 2
        items = faction_contract(registry, name)
    for key, text in items.items():
        print(f"{key}\t{text}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))

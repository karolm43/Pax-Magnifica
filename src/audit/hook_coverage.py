"""Hook coverage report (H3, RULES.md 43.2 item 2): what is done, what is pending, in what order.

Generates ``docs/POKRYCIE_HOOKOW.md`` (short summary) and details in
``docs/pokrycie_hookow/*.md`` (run: ``uv run python -m src.audit.hook_coverage --write``).
The report is GENERATED, not hand-written - do not edit the output files.

Data:
* ``rules_hooks`` - registered hooks and the components they implement (``covers``);
* catalog + registry - components that need hooks (action cards, agendas, relics, promissory
  notes, exploration, events, technologies, faction abilities, leaders, breakthroughs);
* ``timing_spec`` - trigger kind (when/after/instead/action...) of components with a window.

NOTE: assigning a component to a rules AREA (movement, combat, economy...) and the estimated hook
TYPE (FORBID/PERMIT/MODIFY/REPLACE/TRIGGER) are keyword HEURISTICS over the component's English
text. They are for prioritisation (which hook point serves the most components) and review, not
for implementation decisions - the text is always read from the assets and tirules2.
"""

from __future__ import annotations

import argparse
import re
import sys
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from src.core import rules_hooks
from src.core.components import ComponentCategory, ComponentRef
from src.core.models import FactionDef
from src.core.registry import StaticDataRegistry
from src.core.timing_spec import TriggerKind, classify_trigger
from src.core.variants import official_deck_ids

DOC_PATH = Path(__file__).resolve().parent.parent.parent / "docs" / "POKRYCIE_HOOKOW.md"
SNIPPET = 140  # text snippet length in detail tables

# Rules area -> keyword pattern (heuristic, see the module docstring).
AREAS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "movement (movement.*)",
        re.compile(r"\bmov(e|es|ed|ement)\b|gravity|wormhole|adjacent", re.I),
    ),
    (
        "combat (combat.*, space_cannon, bombardment)",
        re.compile(
            r"combat|\broll|\bhits?\b|sustain damage|destroy|bombardment|space cannon|"
            r"anti-fighter|retreat",
            re.I,
        ),
    ),
    ("production (production.*)", re.compile(r"produc|space dock|reinforcements", re.I)),
    (
        "economy and payments (economy, payment)",
        re.compile(r"trade goods?|commodit|\bspend|\bresources?\b|\binfluence\b", re.I),
    ),
    (
        "command tokens (command_tokens)",
        re.compile(r"command tokens?|fleet pool|strategy pool|tactical pool", re.I),
    ),
    (
        "technology (technology)",
        re.compile(r"technolog|research|prerequisite|unit upgrade", re.I),
    ),
    ("cards (card_draw, promissory)", re.compile(r"action cards?|\bdraw|discard|promissory", re.I)),
    (
        "planets and exploration (control, exploration)",
        re.compile(r"\bplanets?\b|explor|relic|frontier|attach|\bcontrol", re.I),
    ),
    (
        "agenda and voting (agenda_phase)",
        re.compile(r"agenda|\bvot(e|es|ing)\b|\bspeaker", re.I),
    ),
    ("objectives and points (objectives)", re.compile(r"victory points?|objective|\bscore", re.I)),
    (
        "status and readying (status_phase)",
        re.compile(r"status phase|\bready\b|refresh|exhaust", re.I),
    ),
    ("strategy cards and initiative", re.compile(r"strategy card|initiative", re.I)),
)

# Estimated hook TYPE (RULES.md 43.1 item 4) by keywords; the first match wins.
KINDS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("REPLACE (instead of)", re.compile(r"\binstead\b", re.I)),
    ("FORBID (prohibition)", re.compile(r"cannot|can't|may not|must not|is not able|unable", re.I)),
    (
        "MODIFY (number/roll)",
        re.compile(r"[+-]\s?\d|\badditional\b|\bextra\b|\breroll|\bre-roll|\bmore\b|\bfewer", re.I),
    ),
    ("PERMIT (permission)", re.compile(r"\bmay\b|\bcan\b|\bable\b", re.I)),
)

_CATALOG_CATEGORIES = (
    ComponentCategory.ACTION_CARD,
    ComponentCategory.AGENDA,
    ComponentCategory.RELIC,
    ComponentCategory.PROMISSORY_NOTE,
    ComponentCategory.EXPLORATION,
    ComponentCategory.GALACTIC_EVENT,
)


@dataclass(frozen=True)
class Row:
    """A component that may or may not need a hook."""

    category: ComponentCategory
    component_id: str
    name: str
    source: str
    body: str
    faction: str | None
    trigger: TriggerKind | None
    covered: bool

    @property
    def text(self) -> str:
        return f"{self.name} {self.body}"

    @property
    def key(self) -> str:
        return f"{self.category.value}:{self.component_id}"


def collect_rows(registry: StaticDataRegistry) -> list[Row]:
    """Collects components of every category subject to hooks."""
    covered = rules_hooks.covered_components()
    rows: list[Row] = []

    def add(
        category: ComponentCategory,
        cid: str,
        name: str | None,
        source: str,
        body: str,
        faction: str | None,
        trigger: TriggerKind | None,
    ) -> None:
        key = f"{category.value}:{cid}"
        rows.append(
            Row(category, cid, name or cid, source, " ".join(body.split()), faction, trigger,
                key in covered)
        )

    # Base agendas removed in PoK (13 cards) are not in the active deck - skipped.
    active_agendas = set(official_deck_ids(registry, "agenda"))
    for category in _CATALOG_CATEGORIES:
        for cid, component in registry.catalog.all(category).items():
            if category is ComponentCategory.AGENDA and cid not in active_agendas:
                continue
            spec = registry.catalog.timing_spec(ComponentRef(category, cid))
            add(
                category, cid, component.name, component.source,
                " ".join(component.texts.values()),
                getattr(component, "faction", None),
                spec.trigger if spec is not None else None,
            )
    for tid, tech in registry.technologies.items():
        add(ComponentCategory.TECHNOLOGY, tid, tech.name, tech.source, tech.text or "",
            tech.faction, None)
    for aid, ability in registry.abilities.items():
        body = f"{ability.permanent_effect or ''} {ability.window_effect or ''}"
        window = ability.window
        add(ComponentCategory.ABILITY, aid, ability.name, ability.source, body, ability.faction,
            classify_trigger(window) if window else None)
    # A leader replaced by a newer version (``homebrewReplacesID``, e.g. Codex ``xxchahero`` ->
    # TE ``xxchahero-te``) is not in the game - it does not count towards coverage (RULES.md 62.9).
    replaced = {leader.replaces_id for leader in registry.leaders.values() if leader.replaces_id}
    for lid, leader in registry.leaders.items():
        if lid in replaced:
            continue
        window = leader.ability_window
        add(ComponentCategory.LEADER, lid, leader.name, leader.source,
            f"[{leader.type}] {leader.ability_text or ''}", leader.faction,
            classify_trigger(window) if window else None)
    for bid, breakthrough in registry.breakthroughs.items():
        add(ComponentCategory.BREAKTHROUGH, bid, breakthrough.name, breakthrough.source,
            breakthrough.text or "", breakthrough.faction, None)
    for uid, unit in registry.units.items():
        if unit.faction and unit.ability:
            add(ComponentCategory.UNIT, uid, unit.name, unit.source, unit.ability,
                unit.faction, None)
    for pid, planet in registry.planets.items():
        if planet.legendary_ability_name:
            add(ComponentCategory.PLANET, pid, planet.legendary_ability_name, planet.source,
                planet.legendary_ability_text or "", None, None)
    return rows


def areas_of(text: str) -> list[str]:
    """Rules areas indicated by keywords in the text (several or none)."""
    return [name for name, pattern in AREAS if pattern.search(text)]


def kind_of(row: Row) -> str:
    """Estimated hook type: the window trigger (when/after/...) or keywords in the text."""
    if row.trigger in (TriggerKind.WHEN, TriggerKind.AFTER, TriggerKind.BEFORE):
        return "TRIGGER (reaction window)"
    if row.trigger is TriggerKind.INSTEAD:
        return "REPLACE (instead of)"
    for name, pattern in KINDS:
        if pattern.search(row.body):
            return name
    return "—"


def _cell(text: str) -> str:
    return text.replace("|", "/").replace("\n", " ")


def _snippet(text: str) -> str:
    text = " ".join(text.split())
    return _cell(text if len(text) <= SNIPPET else text[: SNIPPET - 1] + "…")


def _hook_description(fn_doc: str | None) -> str:
    if not fn_doc:
        return "—"
    return _cell(fn_doc.strip().splitlines()[0])


def _faction_families(registry: StaticDataRegistry) -> dict[str, list[FactionDef]]:
    families: dict[str, list[FactionDef]] = {}
    for faction in registry.factions.values():
        if faction.is_playable:
            families.setdefault(registry.faction_family(faction), []).append(faction)
    return families


def _section_hooks() -> list[str]:
    hooks = rules_hooks.all_hooks()
    lines = [
        "## 1. Registered hooks", "",
        f"Total: **{len(hooks)}**. Description = first line of the hook function's docstring.", "",
        "| Hook point | Kind | Source | Component | What it does |",
        "|---|---|---|---|---|",
    ]
    for hook in sorted(hooks, key=lambda h: (h.point, h.kind.value, h.source.component_id)):
        lines.append(
            f"| `{hook.point}` | {hook.kind.name} | {hook.source.kind}:{hook.source.component_id} "
            f"| {hook.covers or '—'} | {_hook_description(hook.fn.__doc__)} |"
        )
    lines += ["", "Available hook points (`POINT_*` constants in `core/rules_hooks.py`):", ""]
    for name, value in sorted(vars(rules_hooks).items()):
        if name.startswith("POINT_"):
            lines.append(f"- `{value}`")
    return lines + [""]


def _section_categories(rows: list[Row]) -> list[str]:
    lines = ["## 2. Coverage per category", "",
             "| Category | Components | With hook | % |", "|---|---:|---:|---:|"]
    by_category: dict[ComponentCategory, list[Row]] = {}
    for row in rows:
        by_category.setdefault(row.category, []).append(row)
    for category in ComponentCategory:
        group = by_category.get(category)
        if group:
            done = sum(1 for r in group if r.covered)
            lines.append(
                f"| {category.value} | {len(group)} | {done} | {100 * done / len(group):.1f} |"
            )
    return lines + [""]


def _section_triggers(rows: list[Row]) -> list[str]:
    lines = ["## 3. Trigger kind (components with a timing window)", "",
             "| Trigger | Components |", "|---|---:|"]
    triggers = Counter(r.trigger.value for r in rows if r.trigger is not None)
    for name, count in sorted(triggers.items(), key=lambda kv: (-kv[1], kv[0])):
        lines.append(f"| {name} | {count} |")
    return lines + [""]


def _section_areas(rows: list[Row]) -> list[str]:
    need: Counter[str] = Counter()
    need_open: Counter[str] = Counter()
    for row in rows:
        for area in areas_of(row.text):
            need[area] += 1
            if not row.covered:
                need_open[area] += 1
    lines = ["## 4. Demand per rules area and hook type (priorities)", "",
             "The more components touch an area, the more it pays off to complete its hook "
             "points.", "",
             "| Area | Components | Without hook |", "|---|---:|---:|"]
    for area, count in sorted(need.items(), key=lambda kv: (-kv[1], kv[0])):
        lines.append(f"| {area} | {count} | {need_open[area]} |")
    kinds = Counter(kind_of(r) for r in rows)
    lines += ["", "Estimated hook type (RULES.md 43.1 item 4):", "",
              "| Type | Components |", "|---|---:|"]
    for name, count in sorted(kinds.items(), key=lambda kv: (-kv[1], kv[0])):
        lines.append(f"| {name} | {count} |")
    return lines + [""]


def _section_unmatched(rows: list[Row]) -> list[str]:
    unmatched = [r for r in rows if not areas_of(r.text)]
    lines = [f"## 5. Special cases: no area match ({len(unmatched)})", "",
             "These components matched no keyword - they need manual review "
             "(often unique mechanics or overly generic texts).", "",
             "| Category | Id | Name | Source | Trigger | Text |", "|---|---|---|---|---|---|"]
    for r in sorted(unmatched, key=lambda x: (x.category.value, x.component_id)):
        trigger = r.trigger.value if r.trigger else "—"
        lines.append(
            f"| {r.category.value} | `{r.component_id}` | {_cell(r.name)} | {r.source} | "
            f"{trigger} | {_snippet(r.body)} |"
        )
    return lines + [""]


def _section_action_queue(rows: list[Row]) -> list[str]:
    """Queue: action cards with an ACTION window that have no effect yet (goal: complete set)."""
    queue = [
        r for r in rows
        if r.category is ComponentCategory.ACTION_CARD
        and r.trigger is TriggerKind.ACTION
        and not r.covered
    ]
    lines = [
        f"## 6. ACTION card queue (to do) ({len(queue)})", "",
        "Cards played as a component action that the engine only plays manually "
        "(discarded without effect). "
        "Once an effect is added, the card drops off this list.", "",
        "| Id | Name | Source | Type (est.) | Areas | Text |", "|---|---|---|---|---|---|",
    ]
    for r in sorted(queue, key=lambda x: x.component_id):
        areas = ", ".join(a.split(" (")[0] for a in areas_of(r.text)) or "—"
        lines.append(
            f"| `{r.component_id}` | {_cell(r.name)} | {r.source} | {kind_of(r)} | {areas} | "
            f"{_snippet(r.body)} |"
        )
    return lines + [""]


def _section_factions(registry: StaticDataRegistry, rows: list[Row]) -> list[str]:
    lines = ["## 7. Factions (faction components and coverage)", "",
             "Abilities, faction technologies, leaders, breakthrough and promissory notes assigned "
             "to the faction. Keleres (3 variants) counted as one family.", "",
             "| Faction | Abilities | Tech | Leaders | Breakthrough | PN | Units | "
             "With hook / total | Rules areas |",
             "|---|---:|---:|---:|---:|---:|---:|---:|---|"]
    for family, variants in sorted(_faction_families(registry).items()):
        ids = {f.id for f in variants} | {family}
        mine = [r for r in rows if r.faction is not None and r.faction.lower() in ids]
        by = Counter(r.category for r in mine)
        areas = sorted({a.split(" (")[0] for r in mine for a in areas_of(r.text)})
        done = sum(1 for r in mine if r.covered)
        name = variants[0].name
        lines.append(
            f"| {_cell(name)} (`{family}`) | {by[ComponentCategory.ABILITY]} | "
            f"{by[ComponentCategory.TECHNOLOGY]} | {by[ComponentCategory.LEADER]} | "
            f"{by[ComponentCategory.BREAKTHROUGH]} | {by[ComponentCategory.PROMISSORY_NOTE]} | "
            f"{by[ComponentCategory.UNIT]} | {done} / {len(mine)} | {', '.join(areas) or '—'} |"
        )
    return lines + [""]


def _category_table(group: list[Row]) -> list[str]:
    """Detail table of one component category."""
    lines = ["| Id | Name | Faction | Trigger | Type | Areas | Hook | Text |",
             "|---|---|---|---|---|---|:---:|---|"]
    for r in sorted(group, key=lambda x: x.component_id):
        areas = ", ".join(a.split(" (")[0] for a in areas_of(r.text)) or "—"
        lines.append(
            f"| `{r.component_id}` | {_cell(r.name)} | {r.faction or '—'} | "
            f"{r.trigger.value if r.trigger else '—'} | {kind_of(r)} | {areas} | "
            f"{'✔' if r.covered else '—'} | {_snippet(r.body)} |"
        )
    return lines


def _rows_by_category(rows: list[Row]) -> dict[ComponentCategory, list[Row]]:
    by_category: dict[ComponentCategory, list[Row]] = {}
    for row in rows:
        by_category.setdefault(row.category, []).append(row)
    return by_category


def _section_details(rows: list[Row]) -> list[str]:
    lines = ["## 8. Detailed component list", "",
             "Each category collapsed; the \"Type\" column is a heuristic estimate.", ""]
    by_category = _rows_by_category(rows)
    for category in ComponentCategory:
        group = by_category.get(category)
        if not group:
            continue
        lines += [f"<details><summary>{category.value} ({len(group)})</summary>", "",
                  *_category_table(group), "", "</details>", ""]
    return lines


_HEADER = [
    "# Hook coverage (generated - do not edit by hand)", "",
    "Generated by: `uv run python -m src.audit.hook_coverage --write`. Rules: `RULES.md` 43.",
    "Rules areas and hook type are a keyword HEURISTIC "
    "(prioritisation, not a decision).", "",
]


def render_markdown(registry: StaticDataRegistry) -> str:
    """Builds the FULL report as one Markdown document (``--print``; deterministic)."""
    rows = collect_rows(registry)
    lines: list[str] = list(_HEADER)
    for section in (
        _section_hooks(),
        _section_categories(rows),
        _section_triggers(rows),
        _section_areas(rows),
        _section_unmatched(rows),
        _section_action_queue(rows),
        _section_factions(registry, rows),
        _section_details(rows),
    ):
        lines += section
    return "\n".join(lines)


def render_files(registry: StaticDataRegistry) -> dict[str, str]:
    """Report split into files (saves context): name relative to ``docs/`` -> content.

    ``POKRYCIE_HOOKOW.md`` is the short summary (sections 2, 3, 4, 6, 7 + index);
    heavy sections (hook list, special cases, per-category tables) go to
    ``docs/pokrycie_hookow/``.
    """
    rows = collect_rows(registry)
    by_category = _rows_by_category(rows)
    files: dict[str, str] = {}
    toc = [
        "## Detail files (read selectively, only when needed)", "",
        "- [`pokrycie_hookow/hooki.md`](pokrycie_hookow/hooki.md) - section 1: registered "
        "hooks and hook points.",
        "- [`pokrycie_hookow/przypadki_szczegolne.md`](pokrycie_hookow/przypadki_szczegolne.md)"
        " - section 5: components with no area match.",
    ]
    for category in ComponentCategory:
        group = by_category.get(category)
        if not group:
            continue
        name = f"pokrycie_hookow/szczegoly_{category.value}.md"
        done = sum(1 for r in group if r.covered)
        toc.append(
            f"- [`{name}`]({name}) - section 8: {category.value} ({done} / {len(group)} with hook)."
        )
        files[name] = "\n".join([
            f"# Hook coverage: {category.value} ({len(group)})", "",
            "Generated - do not edit. Summary: [`../POKRYCIE_HOOKOW.md`]"
            "(../POKRYCIE_HOOKOW.md). The \"Type\" column is a heuristic estimate.", "",
            *_category_table(group), "",
        ])
    files["pokrycie_hookow/hooki.md"] = "\n".join([
        "# Hook coverage: registered hooks", "",
        "Generated - do not edit. Summary: [`../POKRYCIE_HOOKOW.md`](../POKRYCIE_HOOKOW.md).",
        "", *_section_hooks(),
    ])
    files["pokrycie_hookow/przypadki_szczegolne.md"] = "\n".join([
        "# Hook coverage: special cases", "",
        "Generated - do not edit. Summary: [`../POKRYCIE_HOOKOW.md`](../POKRYCIE_HOOKOW.md).",
        "", *_section_unmatched(rows),
    ])
    hooks_total = len(rules_hooks.all_hooks())
    summary = list(_HEADER)
    summary += [
        f"Registered hooks: **{hooks_total}** (list: `pokrycie_hookow/hooki.md`).", "",
    ]
    for section in (
        _section_categories(rows),
        _section_triggers(rows),
        _section_areas(rows),
        _section_action_queue(rows),
        _section_factions(registry, rows),
        toc + [""],
    ):
        summary += section
    files["POKRYCIE_HOOKOW.md"] = "\n".join(summary)
    return files


def write_files(files: dict[str, str]) -> list[Path]:
    """Writes the report files to ``docs/``; removes stale ``pokrycie_hookow/*.md``."""
    docs = DOC_PATH.parent
    parts_dir = docs / "pokrycie_hookow"
    parts_dir.mkdir(parents=True, exist_ok=True)
    for old in parts_dir.glob("*.md"):
        if f"pokrycie_hookow/{old.name}" not in files:
            old.unlink()
    written: list[Path] = []
    for name, text in sorted(files.items()):
        path = docs / name
        path.write_text(text, encoding="utf-8", newline="\n")
        written.append(path)
    return written


def main(argv: list[str] | None = None) -> int:
    """CLI: print the full report, or write it split into files (``--write``)."""
    parser = argparse.ArgumentParser(description="Hook coverage report (H3).")
    parser.add_argument(
        "--write", action="store_true",
        help="write to docs/POKRYCIE_HOOKOW.md + docs/pokrycie_hookow/*.md",
    )
    args = parser.parse_args(argv)
    registry = StaticDataRegistry()
    if args.write:
        for path in write_files(render_files(registry)):
            print(f"Wrote {path}")
    else:
        print(render_markdown(registry))
    return 0


if __name__ == "__main__":
    sys.exit(main())

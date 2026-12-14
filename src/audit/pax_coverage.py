# ruff: noqa: E501  (generated report: long table rows are intentional)
"""PAX 1.0 coverage report (R67.8): which PAX cards work, which are text only.

Generates ``docs/PAX_COVERAGE.md`` (run: ``uv run python -m src.audit.pax_coverage --write``).
The report is GENERATED, not hand-written - do not edit the output file.

For every PAX entry of ``assets/config/pax.json`` the report shows its stage (P3-P7, plan
chapter 10), source, official counterpart, change class and automation status:

* ``coded`` - a PAX hook/effect/inputs/ability is registered (``rules_hooks``), or the card is
  numbers-only and its amount is read from the card text of the content set (``core/card_amounts``);
* ``inherits-official`` - ``inherit_official`` set, no delta yet (R67.8, T-0077);
* ``text-only`` - nothing coded, the card is manual tracking;
* ``official`` - a card of a PAX deck kept from the official set (choice O).

The change class is a HEURISTIC text diff of the official entry against the PAX entry (digits
masked, so "3 trade goods" -> "4 trade goods" is "numbers only"), the same approximate split
as the plan (chapter 1). It is for prioritisation, not for implementation decisions.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from difflib import SequenceMatcher
from pathlib import Path

from src import config
from src.core import rules_hooks, variants
from src.core.components import CATEGORY_SPECS, ComponentCategory
from src.core.registry import StaticDataRegistry
from src.core.sources import source_rank

DOC_PATH = Path(__file__).resolve().parent.parent.parent / "docs" / "PAX_COVERAGE.md"

# Layout from the manifest to asset files (per-category directory + JSON id field).
_CATEGORIES: tuple[ComponentCategory, ...] = (
    ComponentCategory.PUBLIC_OBJECTIVE,
    ComponentCategory.SECRET_OBJECTIVE,
    ComponentCategory.TECHNOLOGY,
    ComponentCategory.UNIT,
    ComponentCategory.LEADER,
    ComponentCategory.BREAKTHROUGH,
    ComponentCategory.PROMISSORY_NOTE,
    ComponentCategory.GENERIC_CARD,
    ComponentCategory.ACTION_CARD,
    ComponentCategory.EXPLORATION,
    ComponentCategory.RELIC,
    ComponentCategory.AGENDA,
)

_DATA_DIRS: Mapping[ComponentCategory, Path] = {
    ComponentCategory.PUBLIC_OBJECTIVE: config.PUBLIC_OBJECTIVES_DATA_DIR,
    ComponentCategory.SECRET_OBJECTIVE: config.SECRET_OBJECTIVES_DATA_DIR,
    ComponentCategory.TECHNOLOGY: config.TECHNOLOGIES_DATA_DIR,
    ComponentCategory.UNIT: config.UNITS_DATA_DIR,
    ComponentCategory.LEADER: config.LEADERS_DATA_DIR,
    ComponentCategory.BREAKTHROUGH: config.BREAKTHROUGHS_DATA_DIR,
    ComponentCategory.PROMISSORY_NOTE: config.PROMISSORY_NOTES_DATA_DIR,
    ComponentCategory.GENERIC_CARD: config.GENERIC_CARDS_DATA_DIR,
    ComponentCategory.ACTION_CARD: config.ACTION_CARDS_DATA_DIR,
    ComponentCategory.EXPLORATION: config.EXPLORES_DATA_DIR,
    ComponentCategory.RELIC: config.RELICS_DATA_DIR,
    ComponentCategory.AGENDA: config.AGENDAS_DATA_DIR,
}

# Text fields per category (catalog categories declare them in CATEGORY_SPECS).
_TEXT_FIELDS: Mapping[ComponentCategory, tuple[str, ...]] = {
    **{
        category: CATEGORY_SPECS[category].text_fields
        for category in _CATEGORIES
        if category in CATEGORY_SPECS
    },
    ComponentCategory.TECHNOLOGY: ("text",),
    ComponentCategory.UNIT: ("ability",),
    ComponentCategory.LEADER: ("abilityText",),
    ComponentCategory.BREAKTHROUGH: ("text",),
}

_ID_FIELDS: Mapping[ComponentCategory, str] = {
    **{
        category: CATEGORY_SPECS[category].id_field
        for category in _CATEGORIES
        if category in CATEGORY_SPECS
    },
    ComponentCategory.TECHNOLOGY: "alias",
    ComponentCategory.UNIT: "id",
    ComponentCategory.LEADER: "id",
    ComponentCategory.BREAKTHROUGH: "alias",
}

# Coding stage and order inside it (plan chapter 10: P3 objectives ... P7 agendas).
_STAGES: Mapping[ComponentCategory, str] = {
    ComponentCategory.PUBLIC_OBJECTIVE: "P3",
    ComponentCategory.SECRET_OBJECTIVE: "P3",
    ComponentCategory.TECHNOLOGY: "P4",
    ComponentCategory.UNIT: "P4",
    ComponentCategory.LEADER: "P5",
    ComponentCategory.BREAKTHROUGH: "P5",
    ComponentCategory.PROMISSORY_NOTE: "P5",
    ComponentCategory.GENERIC_CARD: "P5",
    ComponentCategory.ACTION_CARD: "P6",
    ComponentCategory.EXPLORATION: "P6",
    ComponentCategory.RELIC: "P6",
    ComponentCategory.AGENDA: "P7",
}

_STAGE_TITLES: Mapping[str, str] = {
    "P3": "P3 - Objectives",
    "P4": "P4 - Technologies and mechs",
    "P5": "P5 - Leaders, breakthroughs, notes and plot cards",
    "P6": "P6 - Action cards, exploration and relics",
    "P7": "P7 - Absol agendas and Political Secret",
}

_CATEGORY_ORDER: tuple[ComponentCategory, ...] = _CATEGORIES

# Change classes (plan chapter 1 table; the split is approximate).
CLASS_NUMBERS = "numbers only"
CLASS_ADDITION = "official text + addition"
CLASS_PARTIAL = "partly changed"
CLASS_MOSTLY_NEW = "mostly new"
CLASS_NO_OFFICIAL = "no official counterpart"
CLASS_IDENTICAL = "identical reprint"
CLASS_OFFICIAL = "—"

# Text-diff thresholds (tuned to the plan's approximate split; see the module docstring).
_ADD_COVERAGE = 0.75
_ADD_OVERLAP = 0.9
_PARTIAL_COVERAGE = 0.6

_DIGITS = re.compile(r"\d+")
_WORDS = re.compile(r"[a-z#]+")
_COPY_SUFFIX = re.compile(r"\s*\(\d+\)$")
_UNIT_UPGRADE_FIELD = "requiredTechId"
_MECH_BASE_TYPE = "mech"


@dataclass(frozen=True)
class PaxRow:
    """One unique PAX card of the report (copies share a row)."""

    stage: str
    category: ComponentCategory
    name: str
    ids: tuple[str, ...]
    copies: int
    source: str
    official_id: str | None
    change_class: str
    component_keys: tuple[str, ...]


# --- Raw data (the report compares ASSET entries, not the parsed models) -----------------------


def _entry_id(category: ComponentCategory, entry: Mapping[str, object]) -> str | None:
    value = entry.get(_ID_FIELDS[category])
    return value if isinstance(value, str) and value else None


def _preference(
    entry: Mapping[str, object], enabled: frozenset[str]
) -> tuple[int, int, str]:
    """Official enabled sources first, then source priority (mirrors the loader)."""
    source = entry.get("source")
    text = source if isinstance(source, str) else ""
    return (0 if text in enabled else 1, source_rank(text), text)


def _load_entries(
    data_dir: Path, enabled: frozenset[str]
) -> dict[ComponentCategory, dict[str, Mapping[str, object]]]:
    """Raw asset entries per category: ``id -> entry`` (best source wins on a collision)."""
    tables: dict[ComponentCategory, dict[str, Mapping[str, object]]] = {}
    for category in _CATEGORIES:
        by_id: dict[str, Mapping[str, object]] = {}
        directory = data_dir / _DATA_DIRS[category].name
        for path in sorted(directory.glob("*.json")):
            raw = json.loads(path.read_text(encoding="utf-8"))
            entries: Iterable[object] = raw if isinstance(raw, list) else [raw]
            for entry in entries:
                if not isinstance(entry, dict):
                    continue
                entry_id = _entry_id(category, entry)
                if entry_id is None:
                    continue
                previous = by_id.get(entry_id)
                if previous is None or _preference(
                    entry, enabled
                ) < _preference(previous, enabled):
                    by_id[entry_id] = entry
        tables[category] = by_id
    return tables


def _target(
    manifest: variants.PaxManifest,
    category: ComponentCategory,
    entry_id: str,
    entry: Mapping[str, object],
) -> str | None:
    """Official component id an entry replaces (manifest override or ``homebrewReplacesID``)."""
    override = manifest.replaces.get(category, {}).get(entry_id)
    if override is not None:
        return override
    value = entry.get(variants.REPLACES_FIELD)
    return value if isinstance(value, str) and value else None


def _status_key(
    manifest: variants.PaxManifest,
    category: ComponentCategory,
    entry_id: str,
    entry: Mapping[str, object],
) -> str:
    """Component key whose registrations decide the status."""
    return f"{category.value}:{_target(manifest, category, entry_id, entry) or entry_id}"


# --- Change class (heuristic text diff) --------------------------------------------------------


def _text(category: ComponentCategory, entry: Mapping[str, object]) -> str:
    return " ".join(str(entry.get(field) or "") for field in _TEXT_FIELDS[category])


def _normalize(text: str) -> str:
    return " ".join(text.split())


def _masked(text: str) -> str:
    return _DIGITS.sub("#", _normalize(text))


def _coverage(official: str, pax: str) -> float:
    """Share of the official text (characters) found in the PAX text, order-aware."""
    if not official:
        return 1.0
    matcher = SequenceMatcher(None, official, pax, autojunk=False)
    matched = sum(block.size for block in matcher.get_matching_blocks())
    return matched / len(official)


def _words(text: str) -> list[str]:
    return _WORDS.findall(text.lower())


def _word_overlap(official: str, pax: str) -> float:
    if not official:
        return 1.0
    left = Counter(_words(official))
    right = Counter(_words(pax))
    hit = sum(min(count, right[word]) for word, count in left.items())
    return hit / len(_words(official))


def _is_subsequence(official: str, pax: str) -> bool:
    stream = iter(_words(pax))
    return all(word in stream for word in _words(official))


def classify_text(official: Mapping[str, object], pax: Mapping[str, object],
                  category: ComponentCategory) -> str:
    """Change class of a PAX entry against its official counterpart (approximate)."""
    raw_official = _normalize(_text(category, official))
    raw_pax = _normalize(_text(category, pax))
    masked_official = _masked(raw_official)
    masked_pax = _masked(raw_pax)
    if masked_official == masked_pax:
        return CLASS_IDENTICAL if raw_official == raw_pax else CLASS_NUMBERS
    if len(masked_pax) > len(masked_official) and (
        _is_subsequence(masked_official, masked_pax)
        or (
            _coverage(masked_official, masked_pax) >= _ADD_COVERAGE
            and _word_overlap(masked_official, masked_pax) >= _ADD_OVERLAP
        )
    ):
        return CLASS_ADDITION
    if _coverage(masked_official, masked_pax) >= _PARTIAL_COVERAGE:
        return CLASS_PARTIAL
    return CLASS_MOSTLY_NEW


# --- Rows --------------------------------------------------------------------------------------


def _group_name(entry: Mapping[str, object], fallback: str) -> str:
    name = entry.get("name")
    text = _normalize(name) if isinstance(name, str) and name else fallback
    return _COPY_SUFFIX.sub("", text).lower()


def _unit_ids_for_tech(
    table: Mapping[str, Mapping[str, object]],
    chosen: Mapping[str, str],
    tech_id: str,
    official_tech_id: str | None,
) -> tuple[str, ...]:
    """The unit-upgrade entry driven by this technology (counted under the tech, P4)."""
    found: list[str] = []
    for unit_id in chosen:
        entry = table.get(unit_id)
        if entry is None:
            continue
        required = entry.get(_UNIT_UPGRADE_FIELD)
        if required in (tech_id, official_tech_id):
            found.append(unit_id)
    return tuple(sorted(found))


def collect_rows(
    registry: StaticDataRegistry, data_dir: Path = config.DATA_DIR
) -> list[PaxRow]:
    """All report rows (one per unique PAX card) from the manifest and the assets."""
    manifest = variants.pax_manifest()
    if manifest is None:
        return []
    enabled = frozenset(config.load_enabled_sources())
    tables = _load_entries(data_dir, enabled)
    # PAX-only units that a relic card brings into play (Plenary Orbital, Tyrant's Lament): the
    # unit id is covered by its relic's row, not by an extra card row (the plan counts cards).
    relic_units: dict[str, str] = {}
    units = manifest.cards.get(ComponentCategory.UNIT, {})
    for entry_id in units:
        entry = tables[ComponentCategory.UNIT].get(entry_id)
        if entry is None or entry.get("baseType") == _MECH_BASE_TYPE:
            continue
        if entry.get("homebrewReplacesID") or entry_id in manifest.replaces.get(
            ComponentCategory.UNIT, {}
        ):
            continue  # a unit upgrade (handled under its technology)
        name = str(entry.get("name") or "")
        if name:
            relic_units[name] = entry_id
    # PAX-only technologies that a relic prints and grants (Quantumcore): same rule.
    relic_names = {
        str(tables[ComponentCategory.RELIC].get(i, {}).get("name") or "")
        for i in manifest.cards.get(ComponentCategory.RELIC, {})
    }
    relic_techs: dict[str, str] = {}
    for entry_id in manifest.cards.get(ComponentCategory.TECHNOLOGY, {}):
        entry = tables[ComponentCategory.TECHNOLOGY].get(entry_id)
        if entry is None or entry.get("homebrewReplacesID"):
            continue
        name = str(entry.get("name") or "")
        if any(name and relic.endswith(name) for relic in relic_names):
            relic_techs[name] = entry_id
    rows: list[PaxRow] = []
    for category, chosen in manifest.cards.items():
        # Map tiles and their planets (R67 67.15) are registry content, not cards:
        # they have no stage or automation status here (tests/test_pax_ds_tiles.py
        # covers that they load).
        table = tables.get(category)
        if table is None:
            continue
        groups: dict[str, list[str]] = {}
        for entry_id in chosen:
            entry = table.get(entry_id)
            if entry is None:
                continue
            # A unit upgrade is counted under its technology (plan: 46 techs incl. 11 upgrades);
            # a relic's own unit is covered by the relic row below.
            if category is ComponentCategory.UNIT and entry.get("baseType") != _MECH_BASE_TYPE:
                continue
            if category is ComponentCategory.TECHNOLOGY and entry_id in relic_techs.values():
                continue  # covered by the relic row below
            groups.setdefault(_group_name(entry, entry_id), []).append(entry_id)
        for group in groups.values():
            entry = table[group[0]]
            official_id = _target(manifest, category, group[0], entry)
            official = table.get(official_id) if official_id else None
            change = (
                classify_text(official, entry, category)
                if official is not None
                else CLASS_NO_OFFICIAL
            )
            ids = tuple(group)
            keys = tuple(
                _status_key(manifest, category, i, table[i])
                for i in ids
                if i in table
            )
            if category is ComponentCategory.RELIC:
                unit_id = relic_units.get(_COPY_SUFFIX.sub("", str(entry.get("name") or "")))
                if unit_id is not None:
                    ids += (unit_id,)
                    keys += (_status_key(
                        manifest, ComponentCategory.UNIT, unit_id,
                        tables[ComponentCategory.UNIT][unit_id],
                    ),)
                tech_name = str(entry.get("name") or "")
                for name, tech_id in relic_techs.items():
                    if tech_name.endswith(name):
                        ids += (tech_id,)
                        keys += (_status_key(
                            manifest, ComponentCategory.TECHNOLOGY, tech_id,
                            tables[ComponentCategory.TECHNOLOGY][tech_id],
                        ),)
            if category is ComponentCategory.TECHNOLOGY:
                ids += _unit_ids_for_tech(
                    tables[ComponentCategory.UNIT],
                    manifest.cards.get(ComponentCategory.UNIT, {}),
                    group[0],
                    official_id,
                )
                keys = tuple(
                    _status_key(manifest, category, i, table[i])
                    for i in ids
                    if i in table
                )
            rows.append(
                PaxRow(
                    stage=_stage_of(category, official_id),
                    category=category,
                    name=_COPY_SUFFIX.sub("", str(entry.get("name") or group[0])),
                    ids=ids,
                    copies=len(group),
                    source=chosen[group[0]],
                    official_id=official_id,
                    change_class=change,
                    component_keys=keys,
                )
            )
    rows.extend(_official_relic_rows(manifest, tables))
    rows.sort(
        key=lambda row: (
            row.stage,
            _CATEGORY_ORDER.index(row.category),
            row.name.lower(),
        )
    )
    return rows


def _stage_of(category: ComponentCategory, official_id: str | None) -> str:
    """Political Secret is a promissory note but belongs to P7 (plan chapter 10)."""
    if category is ComponentCategory.PROMISSORY_NOTE and official_id == "<color>_ps":
        return "P7"
    return _STAGES[category]


def _official_relic_rows(
    manifest: variants.PaxManifest,
    tables: Mapping[ComponentCategory, Mapping[str, Mapping[str, object]]],
) -> list[PaxRow]:
    """Relic deck cards kept from the official set (choice O: no PAX entry, no change)."""
    deck = manifest.decks.get("relic", ())
    chosen = manifest.cards.get(ComponentCategory.RELIC, {})
    table = tables[ComponentCategory.RELIC]
    replaced = {
        target
        for entry_id in chosen
        if (target := _target(manifest, ComponentCategory.RELIC, entry_id, table[entry_id]))
    }
    rows: list[PaxRow] = []
    for relic_id in deck:
        if relic_id in chosen or relic_id in replaced:
            continue
        entry = table.get(relic_id)
        if entry is None:
            continue
        rows.append(
            PaxRow(
                stage=_STAGES[ComponentCategory.RELIC],
                category=ComponentCategory.RELIC,
                name=str(entry.get("name") or relic_id),
                ids=(relic_id,),
                copies=1,
                source=variants.OFFICIAL,
                official_id=relic_id,
                change_class=CLASS_OFFICIAL,
                component_keys=(f"{ComponentCategory.RELIC.value}:{relic_id}",),
            )
        )
    return rows


def row_status(registry: StaticDataRegistry, row: PaxRow) -> str:
    """Partial > coded > inherits-official > text-only; official row is ``official``.

    ``partial`` wins over ``coded``: one not-automated clause means the card is not done
    (T-0110 follow-up).
    """
    if row.source == variants.OFFICIAL:
        return variants.PAX_STATUS_OFFICIAL
    statuses = {
        variants.pax_component_status(registry, key) for key in row.component_keys
    }
    for status in (
        variants.PAX_STATUS_PARTIAL,
        variants.PAX_STATUS_CODED,
        variants.PAX_STATUS_INHERITS_OFFICIAL,
        variants.PAX_STATUS_TEXT_ONLY,
    ):
        if status in statuses:
            return status
    return variants.PAX_STATUS_TEXT_ONLY


# --- Markdown ----------------------------------------------------------------------------------


def _cell(text: str) -> str:
    return text.replace("|", "/").replace("\n", " ")


def _ids_cell(row: PaxRow) -> str:
    return ", ".join(f"`{entry_id}`" for entry_id in row.ids)


def _status_counts(rows: list[PaxRow], registry: StaticDataRegistry) -> Counter[str]:
    return Counter(row_status(registry, row) for row in rows)


def _class_counts(rows: list[PaxRow]) -> Counter[str]:
    return Counter(row.change_class for row in rows)


def _numbers_only(rows: list[PaxRow]) -> list[PaxRow]:
    return [row for row in rows if row.change_class == CLASS_NUMBERS]


def _section_summary(rows: list[PaxRow], registry: StaticDataRegistry) -> list[str]:
    classes = _class_counts(rows)
    statuses = _status_counts(rows, registry)
    total = len(rows)
    lines = [
        "## Summary",
        "",
        f"Unique cards: **{total}** (copies of one card share a row; `Copies` column).",
        "",
        "| Status | Cards |",
        "|---|---:|",
    ]
    for status in (
        variants.PAX_STATUS_PARTIAL,
        variants.PAX_STATUS_CODED,
        variants.PAX_STATUS_INHERITS_OFFICIAL,
        variants.PAX_STATUS_TEXT_ONLY,
        variants.PAX_STATUS_OFFICIAL,
    ):
        lines.append(f"| `{status}` | {statuses[status]} |")
    lines += ["", "| Change class | Cards |", "|---|---:|"]
    for change_class in (
        CLASS_NUMBERS,
        CLASS_ADDITION,
        CLASS_PARTIAL,
        CLASS_MOSTLY_NEW,
        CLASS_NO_OFFICIAL,
        CLASS_IDENTICAL,
        CLASS_OFFICIAL,
    ):
        lines.append(f"| {change_class} | {classes[change_class]} |")
    return lines + [""]


def _section_numbers_only(rows: list[PaxRow]) -> list[str]:
    numbers = _numbers_only(rows)
    lines = [
        f"## Numbers-only cards (P1 input) ({len(numbers)})",
        "",
        "The text is identical once digits are masked. The plan (chapter 1) counts 12: the",
        "11 public objectives below plus **E-Res Siphons** (`bsp_ers`, technology). No unit",
        "is in this class - a unit's card text is not identical after masking.",
        "",
        "| Category | Id | Name | Official id | Source |",
        "|---|---|---|---|---|",
    ]
    for row in numbers:
        lines.append(
            f"| {row.category.value} | {_ids_cell(row)} | {_cell(row.name)} | "
            f"`{row.official_id}` | {row.source} |"
        )
    return lines + [""]


def _section_stage(
    stage: str, rows: list[PaxRow], registry: StaticDataRegistry
) -> list[str]:
    lines = [f"## {_STAGE_TITLES[stage]} ({len(rows)})", ""]
    for category in _CATEGORY_ORDER:
        group = [row for row in rows if row.category is category]
        if not group:
            continue
        lines += [
            f"### {category.value} ({len(group)})",
            "",
            "| Id | Name | Source | Official id | Change class | Status | Copies |",
            "|---|---|---|---|---|---|---:|",
        ]
        for row in group:
            official_cell = f"`{row.official_id}`" if row.official_id else "—"
            lines.append(
                f"| {_ids_cell(row)} | {_cell(row.name)} | {row.source} | "
                f"{official_cell} | "
                f"{row.change_class} | `{row_status(registry, row)}` | {row.copies} |"
            )
        lines.append("")
    return lines


_HEADER = [
    "# PAX 1.0 coverage (generated - do not edit by hand)",
    "",
    "Generated by: `uv run python -m src.audit.pax_coverage --write`.",
    "Sources: `assets/config/pax.json` (chosen cards), `assets/data` (official vs PAX entries),",
    "`core/rules_hooks` (which card has code). Rules: `docs/rules/R67.md` 67.8.",
    "",
    "One row per unique PAX card, sorted by coding stage P3-P7 (plan chapter 10). Copies of one",
    "card (Direct Hit, Emergency Session, exploration copies, Shard of the Throne) share a row.",
    "A unit upgrade is counted under its technology (the plan counts 46 technologies including",
    "11 upgrades); the resolved unit id is listed next to the technology id.",
    "",
    "**Change class** is a heuristic text diff of the official entry against the PAX entry with",
    "digits masked, the same approximate split as the plan (chapter 1 table): `numbers only`",
    "means the text is identical once digits are masked. It is for prioritisation, not for",
    "implementation decisions. Relics are classified by the same diff; the plan's table does not",
    "split them (they are 'mixed' there).",
    "",
    "**Status**: `coded` = a PAX hook/effect/inputs/ability is registered",
    "(`rules_hooks.variant_delta_registered`, T-0077); `partial` = some clauses automated but",
    "the card declared a clause not automated yet (`rules_hooks.declare_partial`, T-0110);",
    "`inherits-official` = `inherit_official`",
    "is set but no delta exists yet; `text-only` = nothing coded (manual tracking); `official` =",
    "a card of a PAX deck kept from the official set (choice O). A numbers-only card whose number",
    "is read from the card text of the content set (`core/card_amounts`) counts as `coded` - the",
    "effect is in `core` and the data supplies the amount, so no per-card hook is needed.",
    "",
]


def render_markdown(registry: StaticDataRegistry) -> str:
    """Builds the full report as one Markdown document (deterministic)."""
    rows = collect_rows(registry)
    lines: list[str] = list(_HEADER)
    lines += _section_summary(rows, registry)
    lines += _section_numbers_only(rows)
    for stage in _STAGE_TITLES:
        group = [row for row in rows if row.stage == stage]
        if group:
            lines += _section_stage(stage, group, registry)
    return "\n".join(lines)


def write_report(text: str, path: Path = DOC_PATH) -> Path:
    """Writes the report file with LF line endings; returns the path."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")
    return path


def main(argv: list[str] | None = None) -> int:
    """CLI: print the report, or write ``docs/PAX_COVERAGE.md`` (``--write``)."""
    parser = argparse.ArgumentParser(description="PAX 1.0 coverage report (R67.8).")
    parser.add_argument(
        "--write", action="store_true", help="write to docs/PAX_COVERAGE.md"
    )
    args = parser.parse_args(argv)
    registry = StaticDataRegistry(content_set=variants.PAX)
    rules_hooks.bind_registry(registry)
    text = render_markdown(registry)
    if args.write:
        print(f"Wrote {write_report(text)}")
    else:
        print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())

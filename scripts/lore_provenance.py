"""Read-only lore provenance report for the three card lore maps (T-0686).

Classifies every entry of ``cardLore.ts``, ``paxLore.ts`` and ``dsCardLore.ts`` as:

- ``official`` - the text matches published flavour of an official source;
- ``variant`` - the text matches published flavour of a non-official source;
- ``ours`` - the text matches no published flavour. When the component id (or alias)
  does carry published flavour but the text differs, the row is flagged
  ``edited_published: true``.

Every row also records the component's asset ``source`` and its class
(``official`` / ``variant`` / ``unknown``). Official sources come from
``src/core/sources.py`` (``SOURCE_PRIORITY``); no source name is hardcoded here.

Published flavour lives in ``assets/data/**/*.json`` items under ``flavorText`` or
``flavourText``; component sources are read from ``assets/data/**/*.json`` and
``assets/systems/**/*.json`` (systems and their tile aliases). Text is normalised
(lowercase, ``[a-z0-9]`` only) before comparison, so markdown asterisks, quotes and
punctuation do not count.

Run: ``uv run python scripts/lore_provenance.py`` (the script never writes a file).
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import OrderedDict
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import TypedDict

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.core.sources import SOURCE_PRIORITY  # noqa: E402

LORE_DIR: Path = ROOT / "frontend" / "src" / "entities" / "lore"
ASSETS_DIR: Path = ROOT / "assets"
LORE_FILES: tuple[str, ...] = ("cardLore", "paxLore", "dsCardLore")

UNKNOWN = "unknown"
PROVENANCES: tuple[str, ...] = ("official", "variant", "ours")
COMPONENT_CLASSES: tuple[str, ...] = ("official", "variant", "unknown")

_MAP_HEAD = re.compile(r"^const (\w+): LoreMap = \{")
_ENTRY = re.compile(r'^\s*"([^"]+)":\s*("(?:[^"\\]|\\.)*"),(?:\s*//\s*(.*))?$')
_NON_ALNUM = re.compile(r"[^a-z0-9]+")


class LoreRow(TypedDict):
    """One lore entry row of the report."""

    file: str
    kind: str
    id: str
    name_comment: str
    provenance: str
    component_source: str
    component_class: str
    edited_published: bool


@dataclass(frozen=True)
class LoreEntry:
    """One parsed entry line of a lore map."""

    kind: str
    id: str
    text: str
    name_comment: str


def normalize_text(text: str) -> str:
    """Comparison key: lowercase, keep ``[a-z0-9]`` only."""
    return _NON_ALNUM.sub("", text.lower())


def parse_lore(text: str) -> dict[str, list[LoreEntry]]:
    """Parses one lore TS file into ``{kind: [LoreEntry, ...]}`` (map order kept).

    Every declared ``const <kind>: LoreMap = { ... }`` block is present, also when empty.
    """
    maps: OrderedDict[str, list[LoreEntry]] = OrderedDict()
    kind: str | None = None
    for line in text.splitlines():
        head = _MAP_HEAD.match(line)
        if head:
            kind = head.group(1)
            maps.setdefault(kind, [])
            continue
        if line.startswith("};"):
            kind = None
            continue
        if kind is None:
            continue
        match = _ENTRY.match(line)
        if match is None:
            continue
        decoded = json.loads(match.group(2))
        if not isinstance(decoded, str):
            continue
        maps[kind].append(
            LoreEntry(
                kind=kind,
                id=match.group(1),
                text=decoded,
                name_comment=(match.group(3) or "").strip(),
            )
        )
    return dict(maps)


def _item_keys(item: dict[str, object]) -> tuple[str, ...]:
    """Asset lookup keys of an item: ``id``, ``alias`` and every string in ``aliases``."""
    keys: list[str] = []
    for field in ("id", "alias"):
        value = item.get(field)
        if isinstance(value, str) and value:
            keys.append(value)
    aliases = item.get("aliases")
    if isinstance(aliases, list):
        keys.extend(alias for alias in aliases if isinstance(alias, str) and alias)
    return tuple(keys)


def _iter_asset_items(assets_dir: Path) -> list[tuple[dict[str, object], str]]:
    """All asset item dicts of ``assets/data/**`` and ``assets/systems/**`` with source."""
    paths = sorted(assets_dir.glob("data/**/*.json")) + sorted(
        assets_dir.glob("systems/**/*.json")
    )
    out: list[tuple[dict[str, object], str]] = []
    for path in paths:
        try:
            raw = json.loads(path.read_text(encoding="utf-8-sig"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError):
            continue
        items = raw if isinstance(raw, list) else [raw]
        for item in items:
            if not isinstance(item, dict):
                continue
            source = item.get("source")
            src = source if isinstance(source, str) else ""
            out.append((item, src))
    return out


@lru_cache(maxsize=8)
def _scan_assets(
    assets_dir: Path,
) -> tuple[dict[str, str], dict[str, str], dict[str, frozenset[str]]]:
    """Cached asset scan: ``(published_index, component_sources, by_id_flavour)``."""
    flavour_index: dict[str, str] = {}
    sources: dict[str, str] = {}
    by_id: dict[str, list[str]] = {}
    for item, source in _iter_asset_items(assets_dir):
        keys = _item_keys(item)
        for key in keys:
            if source:
                sources.setdefault(key, source)
        raw_flavour = item.get("flavorText") or item.get("flavourText")
        if not isinstance(raw_flavour, str):
            continue
        normalised = normalize_text(raw_flavour)
        if not normalised:
            continue
        cls = "official" if source in SOURCE_PRIORITY else "variant"
        previous = flavour_index.get(normalised)
        if previous is None or (cls == "official" and previous != "official"):
            flavour_index[normalised] = cls
        for key in keys:
            bucket = by_id.setdefault(key, [])
            if normalised not in bucket:
                bucket.append(normalised)
    by_id_frozen = {key: frozenset(values) for key, values in by_id.items()}
    return flavour_index, sources, by_id_frozen


def published_index(assets_dir: Path = ASSETS_DIR) -> dict[str, str]:
    """Normalised published flavour text -> ``"official"`` or ``"variant"``."""
    return dict(_scan_assets(assets_dir)[0])


def component_sources(assets_dir: Path = ASSETS_DIR) -> dict[str, str]:
    """Asset key (``id`` / ``alias`` / ``aliases``) -> its component source."""
    return dict(_scan_assets(assets_dir)[1])


def _resolve_lore_path(file: str | Path, lore_dir: Path) -> Path:
    if isinstance(file, Path):
        return file
    candidate = Path(file)
    if len(candidate.parts) > 1 or candidate.exists():
        return candidate
    name = file if file.endswith(".ts") else f"{file}.ts"
    return lore_dir / name


def _component_class(source: str) -> str:
    if source == UNKNOWN:
        return UNKNOWN
    return "official" if source in SOURCE_PRIORITY else "variant"


def classify(
    file: str | Path,
    *,
    assets_dir: Path = ASSETS_DIR,
    lore_dir: Path = LORE_DIR,
) -> list[LoreRow]:
    """Rows for one lore file: provenance, edited flag and component source/class."""
    path = _resolve_lore_path(file, lore_dir)
    maps = parse_lore(path.read_text(encoding="utf-8-sig"))
    flavour_index, sources, by_id = _scan_assets(assets_dir)
    file_label = path.stem
    rows: list[LoreRow] = []
    for kind, entries in maps.items():
        for entry in entries:
            normalised = normalize_text(entry.text)
            provenance = flavour_index.get(normalised, "ours") if normalised else "ours"
            component_source = sources.get(entry.id, UNKNOWN)
            published_for_id = by_id.get(entry.id)
            edited = (
                provenance == "ours"
                and published_for_id is not None
                and normalised not in published_for_id
            )
            rows.append(
                LoreRow(
                    file=file_label,
                    kind=kind,
                    id=entry.id,
                    name_comment=entry.name_comment,
                    provenance=provenance,
                    component_source=component_source,
                    component_class=_component_class(component_source),
                    edited_published=edited,
                )
            )
    return rows


def _parse_file_kinds(file: Path) -> list[str]:
    """Kinds declared in a lore file, in file order (including empty maps)."""
    return list(parse_lore(file.read_text(encoding="utf-8-sig")).keys())


def _print_table(rows: list[LoreRow], files: list[str]) -> None:
    """Prints the ``file x kind x provenance`` count table."""
    lines = [
        f"{'file':<12} {'kind':<17} {'official':>8} {'variant':>8} {'ours':>8} {'total':>8}"
    ]
    for file in files:
        kinds = _parse_file_kinds(_resolve_lore_path(file, LORE_DIR))
        for row in rows:
            if row["file"] == file and row["kind"] not in kinds:
                kinds.append(row["kind"])
        for kind in kinds:
            group = [
                row for row in rows if row["file"] == file and row["kind"] == kind
            ]
            counts = {
                provenance: sum(1 for row in group if row["provenance"] == provenance)
                for provenance in PROVENANCES
            }
            lines.append(
                f"{file:<12} {kind:<17} {counts['official']:>8} {counts['variant']:>8}"
                f" {counts['ours']:>8} {len(group):>8}"
            )
    print("\n".join(lines))


def main(argv: list[str] | None = None) -> None:
    """CLI: filters, JSON or id list, or the default count table."""
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Lore provenance report (read-only).")
    parser.add_argument("--file", choices=LORE_FILES)
    parser.add_argument("--kind")
    parser.add_argument("--provenance", choices=PROVENANCES)
    parser.add_argument("--component-class", choices=COMPONENT_CLASSES)
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--ids", action="store_true")
    args = parser.parse_args(argv)

    files = [args.file] if args.file else list(LORE_FILES)
    rows: list[LoreRow] = []
    for file in files:
        rows.extend(classify(file))
    if args.kind:
        rows = [row for row in rows if row["kind"] == args.kind]
    if args.provenance:
        rows = [row for row in rows if row["provenance"] == args.provenance]
    if args.component_class:
        rows = [row for row in rows if row["component_class"] == args.component_class]

    if args.ids:
        for row in rows:
            print(row["id"])
        return
    if args.json:
        print(json.dumps(rows, ensure_ascii=False, indent=2))
        return
    _print_table(rows, files)


if __name__ == "__main__":
    main()

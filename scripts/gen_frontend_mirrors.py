"""Generator for the 15 non-action-card mirrors in ``frontend/src/entities/data/``.

Each mirror holds only the entries of the sources enabled in
``assets/enabled_sources.json`` (read through ``config.load_enabled_sources()``),
selected with the same rules the engine uses (``core.component_loader.select_entries``:
source filter, fan-file rule of R37.3, user exclusions, id conflicts) - the T-0320
pattern of ``scripts/gen_frontend_action_cards.py``. Disabled homebrew content stays
in ``assets/`` but never reaches the frontend, so no disabled card (or placeholder
text of a disabled source) can show up in the UI. PAX ``bsp_*`` content keeps coming
through ``/variant-data`` and is not part of these mirrors. To add a source later,
enable it in ``assets/enabled_sources.json`` and re-run this script.

Emitted fields are exactly the fields of the frontend type in
``frontend/src/entities/data/types.ts`` (parsed from that file, in type order).
A field the asset entry does not provide (frontend-only data such as a breakthrough
``displayName``, a leader ``tfName`` or a strategy-card ``imageURL``) is kept from
the current mirror for that id, exactly as it stands there, so regenerating never
loses it. Asset-sourced strings are rendered the way ``scripts/sync_card_texts.py``
writes them (markdown escapes ``\\_`` become ``_``), and an asset ``imageURL`` is
written in the frontend-local form the previous mirrors used (root-relative hover
image path; strategy cards as ``/strat_cards/<imageFileName>.png``), so no external
URL reaches a mirror. Engine-only asset fields (``notes`` and friends) stay in
``assets/``.

Run: ``uv run python scripts/gen_frontend_mirrors.py``.
Guard: ``tests/test_frontend_mirrors_sync.py``.
"""

from __future__ import annotations

import json
import re
import sys
from collections.abc import Collection, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src import config  # noqa: E402
from src.core.component_loader import (  # noqa: E402
    iter_entries_with_origin,
    load_exclusions,
    select_entries,
)
from src.core.components import ComponentCategory  # noqa: E402
from src.core.sources import SOURCE_PRIORITY, known_source_ids  # noqa: E402

DATA_DIR = ROOT / "frontend" / "src" / "entities" / "data"
TYPES_PATH = DATA_DIR / "types.ts"


@dataclass(frozen=True)
class MirrorSpec:
    """One frontend mirror: file, exported const/type, asset directory and id field."""

    file_name: str
    const_name: str
    type_name: str
    directory: Path
    category: ComponentCategory
    id_field: str


MIRRORS: tuple[MirrorSpec, ...] = (
    MirrorSpec("abilities.ts", "abilities", "Ability", config.ABILITIES_DATA_DIR,
               ComponentCategory.ABILITY, "id"),
    MirrorSpec("agendas.ts", "agendas", "Agenda", config.AGENDAS_DATA_DIR,
               ComponentCategory.AGENDA, "alias"),
    MirrorSpec("attachments.ts", "attachments", "AttachmentData", config.ATTACHMENTS_DATA_DIR,
               ComponentCategory.ATTACHMENT, "id"),
    MirrorSpec("breakthroughs.ts", "breakthroughs", "Breakthrough", config.BREAKTHROUGHS_DATA_DIR,
               ComponentCategory.BREAKTHROUGH, "alias"),
    MirrorSpec("explorations.ts", "explorations", "Exploration", config.EXPLORES_DATA_DIR,
               ComponentCategory.EXPLORATION, "id"),
    MirrorSpec("leaders.ts", "leaders", "LeaderData", config.LEADERS_DATA_DIR,
               ComponentCategory.LEADER, "id"),
    MirrorSpec("planets.ts", "planets", "Planet", config.PLANETS_DIR,
               ComponentCategory.PLANET, "id"),
    MirrorSpec("promissoryNotes.ts", "promissoryNotes", "PromissoryNote",
               config.PROMISSORY_NOTES_DATA_DIR, ComponentCategory.PROMISSORY_NOTE, "alias"),
    MirrorSpec("publicObjectives.ts", "publicObjectives", "PublicObjective",
               config.PUBLIC_OBJECTIVES_DATA_DIR, ComponentCategory.PUBLIC_OBJECTIVE, "alias"),
    MirrorSpec("relics.ts", "relics", "Relic", config.RELICS_DATA_DIR,
               ComponentCategory.RELIC, "alias"),
    MirrorSpec("secretObjectives.ts", "secretObjectives", "SecretObjective",
               config.SECRET_OBJECTIVES_DATA_DIR, ComponentCategory.SECRET_OBJECTIVE, "alias"),
    MirrorSpec("strategyCards.ts", "strategyCards", "StrategyCardDefinition",
               config.STRATEGY_CARDS_DIR, ComponentCategory.STRATEGY_CARD, "id"),
    MirrorSpec("tech.ts", "techs", "Tech", config.TECHNOLOGIES_DATA_DIR,
               ComponentCategory.TECHNOLOGY, "alias"),
    MirrorSpec("tokens.ts", "tokens", "Token", config.TOKENS_DATA_DIR,
               ComponentCategory.TOKEN, "id"),
    MirrorSpec("units.ts", "units", "Unit", config.UNITS_DATA_DIR,
               ComponentCategory.UNIT, "id"),
)


@dataclass(frozen=True)
class TypeField:
    """One top-level field of a frontend type: name, optionality, nullability."""

    name: str
    optional: bool
    allows_null: bool


def _type_block(types_text: str, type_name: str, depth: int = 0) -> str:
    """Body of ``type <name> = { ... };`` (following simple ``= OtherType;`` aliases)."""
    match = re.search(
        rf"(?:export\s+)?type\s+{re.escape(type_name)}\s*=\s*(\{{|\w+)", types_text
    )
    if match is None:
        raise ValueError(f"type {type_name} not found in types.ts")
    token = match.group(1)
    if token != "{":
        if depth > 4:
            raise ValueError(f"type alias chain too deep at {type_name}")
        return _type_block(types_text, token, depth + 1)
    start = match.end()
    brace_depth = 1
    index = start
    while index < len(types_text) and brace_depth:
        if types_text[index] == "{":
            brace_depth += 1
        elif types_text[index] == "}":
            brace_depth -= 1
        index += 1
    return types_text[start:index]


def type_fields(type_name: str, types_text: str | None = None) -> tuple[TypeField, ...]:
    """Top-level fields of a ``types.ts`` type, in declaration order."""
    text = _type_block(types_text or TYPES_PATH.read_text(encoding="utf-8"), type_name)
    fields: list[TypeField] = []
    lines = text.splitlines()
    for position, line in enumerate(lines):
        match = re.match(r"^  (\w+)(\?)?:", line)
        if match is None:
            continue
        segment = line
        following = position
        while ";" not in segment and following + 1 < len(lines):
            following += 1
            segment += "\n" + lines[following]
        fields.append(
            TypeField(match.group(1), match.group(2) == "?", "null" in segment.split(":", 1)[1])
        )
    return tuple(fields)


class _LiteralParser:
    """Minimal parser for the JS object literals the mirrors are written in.

    Handles the subset the previous generator emitted: double-quoted strings with
    escapes, numbers, ``true``/``false``/``null``, arrays and nested objects with
    identifier or string keys (trailing commas allowed).
    """

    def __init__(self, text: str, pos: int = 0) -> None:
        self.text = text
        self.pos = pos

    def _skip_ws(self) -> None:
        while self.pos < len(self.text) and self.text[self.pos] in " \t\r\n":
            self.pos += 1

    def parse(self) -> Any:
        """Parse one literal value starting at the current position."""
        self._skip_ws()
        char = self.text[self.pos]
        if char in "\"'":
            return self._parse_string()
        if char == "[":
            return self._parse_array()
        if char == "{":
            return self._parse_object()
        for literal, value in (("true", True), ("false", False), ("null", None)):
            if self.text.startswith(literal, self.pos):
                self.pos += len(literal)
                return value
        match = re.match(r"-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?", self.text[self.pos :])
        if match is None:
            raise ValueError(f"cannot parse TS literal at {self.text[self.pos : self.pos + 40]!r}")
        self.pos += match.end()
        token = match.group(0)
        return float(token) if any(c in token for c in ".eE") else int(token)

    def _parse_string(self) -> str:
        quote = self.text[self.pos]
        start = self.pos
        self.pos += 1
        while self.pos < len(self.text):
            char = self.text[self.pos]
            if char == "\\":
                self.pos += 2
                continue
            self.pos += 1
            if char == quote:
                break
        token = self.text[start : self.pos]
        if quote == '"':
            return str(json.loads(token))
        inner = token[1:-1]
        return (
            inner.replace("\\'", "'")
            .replace('\\"', '"')
            .replace("\\n", "\n")
            .replace("\\t", "\t")
            .replace("\\\\", "\\")
        )

    def _parse_array(self) -> list[Any]:
        self.pos += 1  # consume '['
        items: list[Any] = []
        while True:
            self._skip_ws()
            if self.text[self.pos] == "]":
                self.pos += 1
                return items
            items.append(self.parse())
            self._skip_ws()
            if self.text[self.pos] == ",":
                self.pos += 1

    def _parse_object(self) -> dict[str, Any]:
        self.pos += 1  # consume '{'
        result: dict[str, Any] = {}
        while True:
            self._skip_ws()
            if self.text[self.pos] == "}":
                self.pos += 1
                return result
            if self.text[self.pos] in "\"'":
                key = self._parse_string()
            else:
                match = re.match(r"\w+", self.text[self.pos :])
                assert match is not None
                key = match.group(0)
                self.pos += match.end()
            self._skip_ws()
            assert self.text[self.pos] == ":"
            self.pos += 1
            result[key] = self.parse()
            self._skip_ws()
            if self.text[self.pos] == ",":
                self.pos += 1


_ENTRY_RE = re.compile(r"(?ms)^  \{\n(.*?)^  \},")
_ID_RE = re.compile(r'^    (?:id|alias):\s*"((?:[^"\\]|\\.)*)"', re.MULTILINE)


def _preserved_values(mirror_path: Path, fields: Collection[str]) -> dict[str, dict[str, Any]]:
    """Id -> frontend-only field values from the current mirror (the preservation source)."""
    if not mirror_path.is_file():
        return {}
    text = mirror_path.read_text(encoding="utf-8-sig")
    preserved: dict[str, dict[str, Any]] = {}
    for block in _ENTRY_RE.findall(text):
        id_match = _ID_RE.search(block)
        if id_match is None:
            continue
        entry_id = str(json.loads(f'"{id_match.group(1)}"'))
        values: dict[str, Any] = {}
        for field in fields:
            field_match = re.search(rf"^    {re.escape(field)}:", block, re.MULTILINE)
            if field_match is not None:
                values[field] = _LiteralParser(block, field_match.end()).parse()
        preserved[entry_id] = values
    return preserved


def _selected_entries(spec: MirrorSpec, enabled: Collection[str]) -> dict[str, dict[str, Any]]:
    """Id -> raw asset entry, selected exactly as the engine selects them."""
    fan_sources = known_source_ids() - set(SOURCE_PRIORITY)
    selection = select_entries(
        iter_entries_with_origin(spec.directory),
        list(enabled),
        spec.id_field,
        fan_sources,
        category=spec.category,
        exclusions=load_exclusions(),
    )
    return {entry_id: dict(candidate.entry) for entry_id, candidate in selection.selected.items()}


def _clean_asset_value(value: Any) -> Any:
    """Render markdown-escaped underscores as plain ``_`` (the sync_card_texts convention)."""
    if isinstance(value, str):
        return value.replace("\\_", "_")
    if isinstance(value, list):
        return [_clean_asset_value(item) for item in value]
    if isinstance(value, dict):
        return {key: _clean_asset_value(item) for key, item in value.items()}
    return value


def _local_image_url(value: Any, spec: MirrorSpec, entry: Mapping[str, Any]) -> Any:
    """Frontend-local form of an asset ``imageURL`` (mirrors carry no external URLs).

    Strategy cards are served from ``/strat_cards/<imageFileName>.png``; CDN hover
    images keep only their below-resources path (``/hover_images/...``, no query).
    Anything else is left untouched, so the locality guard reports it loudly.
    """
    if not isinstance(value, str) or not value.startswith(("http://", "https://")):
        return value
    if spec.type_name == "StrategyCardDefinition":
        file_name = entry.get("imageFileName")
        if isinstance(file_name, str) and file_name:
            return f"/strat_cards/{file_name}.png"
    parts = [part for part in urlsplit(value).path.split("/") if part]
    if "hover_images" in parts:
        return "/" + "/".join(parts[parts.index("hover_images") :])
    return value


def _field_value(
    spec: MirrorSpec, field: TypeField, entry: Mapping[str, Any], preserved: Mapping[str, Any]
) -> tuple[bool, Any]:
    """(emit?, value): asset value wins; frontend-only values come from the old mirror."""
    if entry.get(field.name) is not None:
        value = entry[field.name]
        if field.name == "imageURL":
            value = _local_image_url(value, spec, entry)
        return True, _clean_asset_value(value)
    if field.name in preserved:
        return True, preserved[field.name]
    if not field.optional and field.allows_null:
        return True, None
    return False, None


def render(spec: MirrorSpec, enabled: Collection[str] | None = None) -> str:
    """Build one mirror's TS content (entries in asset encounter order).

    Encounter order (sorted files, in-file order) is load-bearing: frontend lookup
    helpers pick the first generic match by async id, so e.g. the generic war sun
    must precede ``nowarsun`` as it did in the previous mirrors.
    """
    sources = list(enabled) if enabled is not None else config.load_enabled_sources()
    fields = type_fields(spec.type_name)
    preserved_by_id = _preserved_values(DATA_DIR / spec.file_name, [f.name for f in fields])
    entries = _selected_entries(spec, sources)
    lines = [
        "// Auto-generated by scripts/gen_frontend_mirrors.py - do not edit; "
        "enable a source in assets/enabled_sources.json and re-run",
        "",
        f'import {{ {spec.type_name} }} from "./types";',
        "",
        f"export const {spec.const_name}: {spec.type_name}[] = [",
    ]
    for entry_id, entry in entries.items():
        preserved = preserved_by_id.get(entry_id, {})
        lines.append("  {")
        for field in fields:
            emit, value = _field_value(spec, field, entry, preserved)
            if emit:
                lines.append(f"    {field.name}: {json.dumps(value, ensure_ascii=False)},")
        lines.append("  },")
    lines.append("];")
    return "\n".join(lines) + "\n"


def render_all(enabled: Collection[str] | None = None) -> dict[str, str]:
    """All 15 mirrors as ``file name -> TS content``."""
    return {spec.file_name: render(spec, enabled) for spec in MIRRORS}


def main() -> None:
    for file_name, text in render_all().items():
        (DATA_DIR / file_name).write_text(text, encoding="utf-8", newline="\n")
        print(f"Wrote {(DATA_DIR / file_name).relative_to(ROOT)}")


if __name__ == "__main__":
    main()

"""Generator for the 15 non-action-card mirrors in ``frontend/src/entities/data/``,
plus the systems mirror (``systems.ts``, T-0698) with its own scope rule.

The 15 mirrors hold only the entries of the sources enabled in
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

The systems mirror (``TileData``) is generated from ``assets/systems/`` (one JSON
object per file, fields mapping 1:1 onto ``TileData``; asset fields absent from the
frontend type, e.g. ``isFracture``, are not emitted). Its scope (T-0698 director
decision) is deliberately wider than enabled-only: an asset system is emitted when
its ``source`` is enabled **or** its id is already present in the current mirror
(the PAX/DS Codex and drafts may read those disabled-source tiles, so nothing
currently shown is trimmed), plus ``silver_flame``. Ids with no asset file (the
former ``as01``..``as05``) are dropped. ``flavourText`` is frontend-only lore and
is preserved from the current mirror by id. Entries are emitted in sorted asset
file name order, stably.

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


# The trailing comma is optional: the pre-T-0698 ``systems.ts`` omitted it on its last entry.
_ENTRY_RE = re.compile(r"(?ms)^  \{\n(.*?)^  \},?")
# Keys may be bare (the generated mirrors) or double-quoted (the pre-T-0698
# hand-kept ``systems.ts``), so the preservation source parses both forms.
_ID_RE = re.compile(r'^    "?(?:id|alias)"?\s*:\s*"((?:[^"\\]|\\.)*)"', re.MULTILINE)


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
            field_match = re.search(rf'^    "?{re.escape(field)}"?\s*:', block, re.MULTILINE)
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


SYSTEMS_FILE_NAME = "systems.ts"
SYSTEMS_TYPE_NAME = "TileData"
# T-0698: emitted even though it was missing from the hand-kept mirror (its
# source ``thunders_edge`` is enabled today, so this also guards that case).
SYSTEMS_ALWAYS_INCLUDED = frozenset({"silver_flame"})
# Only used for the ``imageURL`` locality rule (same helper as the other mirrors).
SYSTEMS_SPEC = MirrorSpec(SYSTEMS_FILE_NAME, "systems", SYSTEMS_TYPE_NAME,
                          config.SYSTEMS_DIR, ComponentCategory.SYSTEM, "id")


def render_systems(enabled: Collection[str] | None = None) -> str:
    """Build ``systems.ts`` from ``assets/systems/`` (T-0698; see module docstring).

    Scope: source enabled, or id already in the current mirror, or
    ``SYSTEMS_ALWAYS_INCLUDED``. Fields are exactly the ``TileData`` fields of
    ``types.ts`` in type order; an asset field present in the entry (even when
    ``null``) wins, ``flavourText`` alone comes from the current mirror by id, and
    engine-only asset fields outside the type are not emitted. Entries follow the
    sorted asset file names (file stem == id), stably.
    """
    enabled_sources = set(enabled) if enabled is not None else set(config.load_enabled_sources())
    fields = type_fields(SYSTEMS_TYPE_NAME)
    # The kept disabled-source ids come from the current mirror, so a missing or
    # emptied ``systems.ts`` would silently shrink the mirror to enabled-only
    # (T-0698 review): refuse loudly instead of regenerating a trimmed mirror.
    mirror_path = DATA_DIR / SYSTEMS_FILE_NAME
    if not mirror_path.is_file():
        raise ValueError(
            f"systems mirror {mirror_path} is missing; refusing to regenerate "
            "systems.ts from enabled sources only, which would drop the kept "
            "disabled-source tiles (T-0698). Restore the file first."
        )
    preserved_by_id = _preserved_values(mirror_path, ("flavourText",))
    if not preserved_by_id:
        raise ValueError(
            f"systems mirror {mirror_path} parses to zero entries; refusing to "
            "regenerate systems.ts from enabled sources only, which would drop "
            "the kept disabled-source tiles (T-0698). Restore the file first."
        )
    lines = [
        "// Auto-generated by scripts/gen_frontend_mirrors.py - do not edit; "
        "regenerate with `uv run python scripts/gen_frontend_mirrors.py` (T-0698)",
        "",
        f'import {{ {SYSTEMS_TYPE_NAME} }} from "./types";',
        "",
        f"export const systems: {SYSTEMS_TYPE_NAME}[] = [",
    ]
    seen: set[str] = set()
    for path in sorted(config.SYSTEMS_DIR.glob("*.json")):
        entry = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(entry, dict):
            raise ValueError(f"system asset {path.name} is not a JSON object")
        entry_id = entry.get("id")
        if not isinstance(entry_id, str) or not entry_id:
            raise ValueError(f"system asset {path.name} has no string id")
        if entry_id in seen:
            raise ValueError(f"duplicate system id {entry_id!r} in assets/systems/")
        seen.add(entry_id)
        if (
            entry.get("source") not in enabled_sources
            and entry_id not in preserved_by_id
            and entry_id not in SYSTEMS_ALWAYS_INCLUDED
        ):
            continue
        preserved = preserved_by_id.get(entry_id, {})
        lines.append("  {")
        for field in fields:
            if field.name == "flavourText":
                if field.name in preserved:
                    value = preserved[field.name]
                    lines.append(f"    {field.name}: {json.dumps(value, ensure_ascii=False)},")
            elif field.name in entry:
                value = entry[field.name]
                if field.name == "imageURL":
                    value = _local_image_url(value, SYSTEMS_SPEC, entry)
                value = _clean_asset_value(value)
                lines.append(f"    {field.name}: {json.dumps(value, ensure_ascii=False)},")
        lines.append("  },")
    lines.append("];")
    return "\n".join(lines) + "\n"


def render_all(enabled: Collection[str] | None = None) -> dict[str, str]:
    """All mirrors (the 15 specs plus ``systems.ts``) as ``file name -> TS content``."""
    rendered = {spec.file_name: render(spec, enabled) for spec in MIRRORS}
    rendered[SYSTEMS_FILE_NAME] = render_systems(enabled)
    return rendered


def main() -> None:
    for file_name, text in render_all().items():
        (DATA_DIR / file_name).write_text(text, encoding="utf-8", newline="\n")
        print(f"Wrote {(DATA_DIR / file_name).relative_to(ROOT)}")


if __name__ == "__main__":
    main()

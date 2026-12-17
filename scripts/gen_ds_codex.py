"""Generator for the read-only Discordant Stars Codex mirror ``dsCodex.ts`` (T-0676).

The Faction Codex shows the 34 Discordant Stars factions (display only, PAX on, T-0677)
from one generated data file. ``ds`` is NOT an enabled game source
(``assets/enabled_sources.json``) and must stay that way: nothing in the lobby, the game
or the engine reads this mirror.

What goes in:

- ``factions`` - the 34 DS factions reshaped to the ``FactionInfo`` contract of
  ``/bot/factions`` plus the optional ``startingTechText`` override (Edyn, stored as
  data in ``assets/config/ds_codex.json``), with ``starting_units`` parsed by the same
  ``core.faction_setup.parse_starting_fleet`` the backend uses;
- ``abilities``, ``technologies``, ``units``, ``leaders``, ``promissoryNotes``,
  ``breakthroughs``, ``planets``, ``tokens``, ``attachments`` - typed records keyed by
  id, holding only DS components referenced by the 34 factions (plus every DS token and
  attachment, and the DS home planets);
- Blue Reverie DS reworks: a ``blue_reverie`` entry replaces a DS entry only when its
  ``homebrewReplacesID`` is an id present in the DS data. The original id is kept (the
  faction still points at it) and the reworked text is stored under it; official
  components that Blue Reverie also replaces are never touched.

Emitted component fields are exactly the frontend types of
``frontend/src/entities/data/types.ts`` (via ``scripts/gen_frontend_mirrors.py``
helpers), with markdown-escaped underscores cleaned and image URLs rewritten to their
frontend-local ``/hover_images/...`` path.

Run: ``uv run python scripts/gen_ds_codex.py``.
Guard: ``tests/test_ds_codex_mirror.py``.
"""

from __future__ import annotations

import json
import sys
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from scripts.gen_frontend_mirrors import (  # noqa: E402
    DATA_DIR,
    MirrorSpec,
    _clean_asset_value,
    _local_image_url,
    type_fields,
)
from src import config  # noqa: E402
from src.core.component_loader import iter_entries_with_origin  # noqa: E402
from src.core.components import ComponentCategory  # noqa: E402
from src.core.faction_setup import parse_starting_fleet  # noqa: E402

DS_SOURCE = "ds"
BLUE_REVERIE_SOURCE = "blue_reverie"
CONFIG_PATH = config.ASSETS_DIR / "config" / "ds_codex.json"
OUTPUT_PATH = DATA_DIR / "dsCodex.ts"
LEADER_EMOJI_DIR = config.ASSETS_DIR / "emojis" / "leaders" / "ds"

PLANET_HOME_SOURCES = frozenset({DS_SOURCE, "eronous"})


@dataclass(frozen=True)
class Section:
    """One exported record map: export name, TS value type and asset directory."""

    export_name: str
    type_name: str
    directory: Path
    file_name: str
    id_field: str
    category: ComponentCategory

    @property
    def mirror_spec(self) -> MirrorSpec:
        return MirrorSpec(
            OUTPUT_PATH.name,
            self.export_name,
            self.type_name,
            self.directory,
            self.category,
            self.id_field,
        )


SECTIONS: tuple[Section, ...] = (
    Section("abilities", "Ability", config.ABILITIES_DATA_DIR, "ds.json", "id",
            ComponentCategory.ABILITY),
    Section("technologies", "Tech", config.TECHNOLOGIES_DATA_DIR, "ds.json", "alias",
            ComponentCategory.TECHNOLOGY),
    Section("units", "Unit", config.UNITS_DATA_DIR, "ds.json", "id",
            ComponentCategory.UNIT),
    Section("leaders", "LeaderData", config.LEADERS_DATA_DIR, "ds.json", "id",
            ComponentCategory.LEADER),
    Section("promissoryNotes", "PromissoryNote", config.PROMISSORY_NOTES_DATA_DIR, "ds.json",
            "alias", ComponentCategory.PROMISSORY_NOTE),
    Section("breakthroughs", "Breakthrough", config.BREAKTHROUGHS_DATA_DIR,
            "ds_breakthroughs.json", "alias", ComponentCategory.BREAKTHROUGH),
    Section("planets", "Planet", config.PLANETS_DIR, "", "id", ComponentCategory.PLANET),
    Section("tokens", "Token", config.TOKENS_DATA_DIR, "ds.json", "id",
            ComponentCategory.TOKEN),
    Section("attachments", "AttachmentData", config.ATTACHMENTS_DATA_DIR, "ds.json", "id",
            ComponentCategory.ATTACHMENT),
)


def _load_json_entries(directory: Path, file_name: str, source: str) -> list[dict[str, Any]]:
    """Entries of one ``directory/file_name`` whose ``source`` equals ``source``."""
    entries: list[dict[str, Any]] = []
    for origin, raw in iter_entries_with_origin(directory):
        if origin.file.name != file_name or raw.get("source") != source:
            continue
        entries.append(dict(raw))
    return entries


def _load_config() -> Mapping[str, Any]:
    """Display config from ``assets/config/ds_codex.json``."""
    raw = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    if not isinstance(raw, Mapping):
        raise ValueError(f"{CONFIG_PATH}: expected a JSON object")
    return raw


def _load_overrides(raw: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    """Per-faction display overrides from ``assets/config/ds_codex.json``."""
    overrides = raw.get("overrides", {})
    if not isinstance(overrides, Mapping):
        raise ValueError(f"{CONFIG_PATH}: 'overrides' must be an object")
    result: dict[str, dict[str, Any]] = {}
    for faction_id, value in overrides.items():
        if not isinstance(value, Mapping):
            raise ValueError(f"{CONFIG_PATH}: override {faction_id!r} must be an object")
        result[str(faction_id)] = dict(value)
    return result


def _faction_name_prefix(raw: Mapping[str, Any]) -> str:
    """The faction-name prefix from the config rule (user decision 2026-12-17)."""
    prefix = raw.get("factionNamePrefix")
    if not isinstance(prefix, str) or not prefix:
        raise ValueError(f"{CONFIG_PATH}: 'factionNamePrefix' must be a non-empty string")
    return prefix


def _apply_blue_reverie(
    entries: list[dict[str, Any]], directory: Path, id_field: str
) -> list[dict[str, Any]]:
    """Replace DS entries with Blue Reverie reworks, keeping the original id.

    Only entries whose ``homebrewReplacesID`` exists in the DS entries are applied:
    official components Blue Reverie also reworks never enter this DS mirror.
    """
    replacements: dict[str, dict[str, Any]] = {}
    for entry in _load_json_entries(directory, "blue_reverie.json", BLUE_REVERIE_SOURCE):
        target = entry.get("homebrewReplacesID")
        if isinstance(target, str) and target:
            replacements[target] = entry
    result: list[dict[str, Any]] = []
    for entry in entries:
        entry_id = entry.get(id_field)
        replacement = replacements.get(entry_id) if isinstance(entry_id, str) else None
        if replacement is None:
            result.append(entry)
            continue
        reworked = dict(replacement)
        reworked[id_field] = entry_id
        reworked.pop("homebrewReplacesID", None)
        result.append(reworked)
    return result


def _clean_url(value: Any, section: Section, entry: Mapping[str, Any]) -> Any:
    if isinstance(value, str) and value.startswith(("http://", "https://")):
        local = _local_image_url(value, section.mirror_spec, entry)
        if isinstance(local, str) and local.startswith(("http://", "https://")):
            path = urlsplit(local).path
            if "hover_images" in path.split("/"):
                return path
        return local
    return value


def _emit_entry(section: Section, entry: Mapping[str, Any]) -> dict[str, Any]:
    """One component record restricted to the frontend type's fields, in type order."""
    emitted: dict[str, Any] = {}
    for field in type_fields(section.type_name):
        value = entry.get(field.name)
        if value is None:
            if not field.optional and field.allows_null:
                emitted[field.name] = None
            continue
        if field.name == "imageURL":
            value = _clean_url(value, section, entry)
        emitted[field.name] = _clean_asset_value(value)
    return emitted


def _leader_image_index() -> dict[str, str]:
    """Case-folded leader-id stem -> logical asset path of its DS emoji portrait."""
    index: dict[str, str] = {}
    if LEADER_EMOJI_DIR.is_dir():
        for path in sorted(LEADER_EMOJI_DIR.glob("*.png")):
            index[path.stem.casefold()] = f"/emojis/leaders/ds/{path.name}"
    return index


def _leader_image_path(
    leader_id: str,
    faction: str,
    role: str,
    index: Mapping[str, str],
) -> str | None:
    """DS leader portrait, matched deterministically by faction + role.

    Filenames are CamelCase of `<faction><role>` (e.g. ``AugersAgent.png``,
    ``LiZhoAgent.png``); Ghemina's two heroes use ``HeroLady``/``HeroLord``,
    which matches the leader id suffix (``gheminaherolady``/``gheminaherolord``).
    """
    stem = leader_id.casefold()
    role_prefix = f"{faction}{role}".casefold()
    if not faction or not stem.startswith(role_prefix):
        return None
    return index.get(stem)


def _attach_leader_images(entries: list[dict[str, Any]], id_field: str) -> None:
    """Set ``imagePath`` on every leader whose DS emoji portrait exists on disk."""
    index = _leader_image_index()
    for entry in entries:
        leader_id = str(entry.get(id_field) or "")
        faction = str(entry.get("faction") or "")
        role = str(entry.get("type") or "")
        image_path = _leader_image_path(leader_id, faction, role, index)
        if image_path is not None:
            entry["imagePath"] = image_path


def _breakthroughs(raw: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    section = next(s for s in SECTIONS if s.export_name == "breakthroughs")
    return {
        str(entry[section.id_field]): _emit_entry(section, entry)
        for entry in raw
    }


def _build_factions(
    raw_factions: list[dict[str, Any]],
    breakthroughs: Mapping[str, Mapping[str, Any]],
    overrides: Mapping[str, Mapping[str, Any]],
    name_prefix: str,
) -> dict[str, dict[str, Any]]:
    breakthrough_by_faction = {
        str(entry["faction"]): alias for alias, entry in breakthroughs.items()
    }
    result: dict[str, dict[str, Any]] = {}
    for raw in raw_factions:
        faction_id = str(raw["alias"])
        faction_name = str(raw.get("factionName") or "")
        if not faction_name.startswith(name_prefix):
            faction_name = f"{name_prefix}{faction_name}"
        starting_fleet = raw.get("startingFleet")
        starting_units: list[dict[str, Any]] = []
        if isinstance(starting_fleet, str) and starting_fleet:
            for fleet_entry in parse_starting_fleet(
                starting_fleet, [str(planet) for planet in raw.get("homePlanets") or []]
            ):
                starting_units.append(
                    {
                        "base_type": fleet_entry.base_type,
                        "count": fleet_entry.count,
                        "placement": str(fleet_entry.placement),
                    }
                )
        record: dict[str, Any] = {
            "id": faction_id,
            "name": faction_name,
            "source": raw.get("source"),
            "home_system": raw.get("homeSystem"),
            "home_planets": list(raw.get("homePlanets") or []),
            "starting_fleet": starting_fleet,
            "preferred_colours": list(raw.get("preferred_colours") or []),
            "starting_tech_options": list(raw.get("startingTechOptions") or []),
            "starting_tech_amount": int(raw.get("startingTechAmount") or 0),
            "starting_tech": list(raw.get("startingTech") or []),
            "abilities": list(raw.get("abilities") or []),
            "faction_tech": list(raw.get("factionTech") or []),
            "leaders": list(raw.get("leaders") or []),
            "units": list(raw.get("units") or []),
            "promissory_notes": list(raw.get("promissoryNotes") or []),
            "commodities": int(raw.get("commodities") or 0),
            "complexity": raw.get("complexity"),
            "quotes": [],
            "information": None,
            "breakthrough": breakthrough_by_faction.get(faction_id),
            "starting_units": starting_units,
            "implemented": False,
        }
        override = overrides.get(faction_id)
        if override:
            if "startingTechText" in override:
                record["startingTechText"] = override["startingTechText"]
            if "startingTechAmount" in override:
                record["starting_tech_amount"] = int(override["startingTechAmount"])
            if "startingTechOptions" in override:
                record["starting_tech_options"] = list(override["startingTechOptions"])
            if "startingTech" in override:
                record["starting_tech"] = list(override["startingTech"])
        result[faction_id] = record
    return result


def _section_entries(
    section: Section, raw_factions: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    """DS entries of a section: sourced from the DS file, Blue Reverie reworks applied."""
    if section.export_name == "planets":
        home_planets = {
            str(planet)
            for faction in raw_factions
            for planet in faction.get("homePlanets") or []
        }
        entries: list[dict[str, Any]] = []
        for _origin, raw in iter_entries_with_origin(section.directory):
            source = raw.get("source")
            entry_id = raw.get("id")
            if source == DS_SOURCE or (
                source in PLANET_HOME_SOURCES and entry_id in home_planets
            ):
                entries.append(dict(raw))
        return entries
    entries = _load_json_entries(section.directory, section.file_name, DS_SOURCE)
    return _apply_blue_reverie(entries, section.directory, section.id_field)


def _referenced_ids(raw_factions: list[dict[str, Any]], raw_field: str) -> set[str]:
    return {
        str(item)
        for faction in raw_factions
        for item in faction.get(raw_field) or []
    }


def build_codex() -> dict[str, dict[str, dict[str, Any]]]:
    """Every section as ``export name -> id -> record``."""
    raw_factions = _load_json_entries(
        config.FACTIONS_DATA_DIR, "ds.json", DS_SOURCE
    )
    config_data = _load_config()
    overrides = _load_overrides(config_data)
    name_prefix = _faction_name_prefix(config_data)
    breakthroughs = _breakthroughs(_section_entries(
        next(s for s in SECTIONS if s.export_name == "breakthroughs"), raw_factions
    ))

    filters: dict[str, set[str]] = {
        "abilities": _referenced_ids(raw_factions, "abilities"),
        "technologies": (
            _referenced_ids(raw_factions, "factionTech")
            | _referenced_ids(raw_factions, "startingTech")
            | _referenced_ids(raw_factions, "startingTechOptions")
        ),
        "leaders": _referenced_ids(raw_factions, "leaders"),
        "promissoryNotes": _referenced_ids(raw_factions, "promissoryNotes"),
    }

    result: dict[str, dict[str, dict[str, Any]]] = {
        "factions": _build_factions(
            raw_factions, breakthroughs, overrides, name_prefix
        ),
        "breakthroughs": breakthroughs,
    }
    for section in SECTIONS:
        entries = _section_entries(section, raw_factions)
        if section.export_name in filters:
            allowed = filters[section.export_name]
            entries = [
                entry for entry in entries if str(entry[section.id_field]) in allowed
            ]
        if section.export_name == "breakthroughs":
            continue
        if section.export_name == "leaders":
            _attach_leader_images(entries, section.id_field)
        result[section.export_name] = {
            str(entry[section.id_field]): _emit_entry(section, entry)
            for entry in entries
        }
    # Keep the section order stable for rendering.
    return {name: result[name] for name in ("factions", *[s.export_name for s in SECTIONS])}


FACTION_TYPE_BLOCK = """export type DsFactionInfo = {
  id: string;
  name: string;
  source: string;
  home_system: string | null;
  home_planets: string[];
  starting_fleet: string | null;
  preferred_colours: string[];
  starting_tech_options: string[];
  starting_tech_amount: number;
  starting_tech: string[];
  abilities: string[];
  faction_tech: string[];
  leaders: string[];
  units: string[];
  promissory_notes: string[];
  commodities: number;
  complexity: string | null;
  quotes: string[];
  information: string | null;
  breakthrough: string | null;
  starting_units: { base_type: string; count: number; placement: string }[];
  implemented: boolean;
  /** Blue Reverie starting-tech sentence (Edyn override, assets/config/ds_codex.json). */
  startingTechText?: string;
};"""

SECTION_TYPES: dict[str, str] = {
    "factions": "DsFactionInfo",
    **{section.export_name: section.type_name for section in SECTIONS},
}

HEADER = """// Auto-generated by scripts/gen_ds_codex.py - do not edit.
// Regenerate: uv run python scripts/gen_ds_codex.py
// Read-only Discordant Stars Faction Codex data (display only). DS is not an enabled
// game source: nothing in the lobby, game or engine reads this mirror.

import type {
  Ability,
  AttachmentData,
  Breakthrough,
  LeaderData,
  Planet,
  PromissoryNote,
  Tech,
  Token,
  Unit,
} from "./types";"""


def render(codex: Mapping[str, Mapping[str, Mapping[str, Any]]] | None = None) -> str:
    """TS content of ``frontend/src/entities/data/dsCodex.ts``."""
    data = build_codex() if codex is None else codex
    lines: list[str] = [HEADER, "", FACTION_TYPE_BLOCK, ""]
    for section_name, records in data.items():
        ts_type = SECTION_TYPES[section_name]
        lines.append(f"export const {section_name}: Record<string, {ts_type}> = {{")
        for key, record in records.items():
            lines.append(f"  {json.dumps(key, ensure_ascii=False)}: {{")
            for field_name, value in record.items():
                lines.append(
                    f"    {field_name}: {json.dumps(value, ensure_ascii=False)},"
                )
            lines.append("  },")
        lines.append("};")
        lines.append("")
    return "\n".join(lines).rstrip("\n") + "\n"


def main() -> None:
    OUTPUT_PATH.write_text(render(), encoding="utf-8", newline="\n")
    print(f"Wrote {OUTPUT_PATH.relative_to(ROOT)}")


if __name__ == "__main__":
    main()

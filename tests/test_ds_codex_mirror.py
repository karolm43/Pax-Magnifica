"""Guard for the generated Discordant Stars Codex mirror (T-0676).

``frontend/src/entities/data/dsCodex.ts`` must equal
``scripts/gen_ds_codex.py`` output; it holds all 34 DS factions and the DS components
they reference, with Blue Reverie DS reworks applied and the Edyn starting-tech
override from ``assets/config/ds_codex.json``. DS stays a disabled source.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path
from types import ModuleType
from typing import Any, cast

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "frontend" / "src" / "entities" / "data"
MIRROR_PATH = DATA_DIR / "dsCodex.ts"
CONFIG_PATH = ROOT / "assets" / "config" / "ds_codex.json"
DS_FACTIONS_PATH = ROOT / "assets" / "data" / "factions" / "ds.json"
ENABLED_SOURCES_PATH = ROOT / "assets" / "enabled_sources.json"

GENERIC_BASE_UNITS = frozenset(
    {
        "fighter",
        "destroyer",
        "cruiser",
        "carrier",
        "dreadnought",
        "infantry",
        "pds",
        "spacedock",
    }
)

EDYN_TECH_TEXT = "Choose any 2 technologies that have different colors and no prerequisites."

# Blue Reverie replacement targets that are OFFICIAL components: they must not be
# reworked or even appear as keys in the DS mirror.
OFFICIAL_BLUE_REVERIE_TARGETS = frozenset(
    {
        "yinhero",
        "yssarilagent",
        "dxa",
        "gd",
        "gls",
        "sar",
        "bio",
        "pm",
        "scc",
        "executiveorder",
        "is",
        "l4",
        "lgf",
        "<color>_sftt",
    }
)

# (category, original id, extra fields to compare with the Blue Reverie entry)
BLUE_REVERIE_REWORKS: tuple[tuple[str, str, tuple[str, ...]], ...] = (
    ("abilities", "radiance", ("name", "window", "windowEffect")),
    ("abilities", "desperados", ("name", "window", "windowEffect")),
    ("abilities", "plausible_deniability", ("name", "window", "windowEffect")),
    ("abilities", "stealth_insertion", ("name", "permanentEffect")),
    ("units", "tnelis_mech", ("name", "ability")),
    ("leaders", "edynagent", ("name", "abilityWindow", "abilityText")),
    ("leaders", "gheminacommander", ("name", "abilityWindow", "abilityText", "title")),
)

_BLUE_REVERIE_FILES = {
    "abilities": ROOT / "assets" / "data" / "abilities" / "blue_reverie.json",
    "units": ROOT / "assets" / "data" / "units" / "blue_reverie.json",
    "leaders": ROOT / "assets" / "data" / "leaders" / "blue_reverie.json",
}


def _load_generator() -> ModuleType:
    spec = importlib.util.spec_from_file_location(
        "gen_ds_codex", ROOT / "scripts" / "gen_ds_codex.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module  # dataclasses look the owning module up by name
    spec.loader.exec_module(module)
    return module


GENERATOR = _load_generator()


def _codex() -> dict[str, dict[str, dict[str, Any]]]:
    raw: Any = GENERATOR.build_codex()
    return cast(dict[str, dict[str, dict[str, Any]]], raw)


def _raw_factions() -> list[dict[str, Any]]:
    raw: Any = json.loads(DS_FACTIONS_PATH.read_text(encoding="utf-8"))
    return cast(list[dict[str, Any]], raw)


def _blue_reverie_entry(category: str, target: str) -> dict[str, Any]:
    entries = json.loads(_BLUE_REVERIE_FILES[category].read_text(encoding="utf-8"))
    for entry in entries:
        if entry.get("homebrewReplacesID") == target:
            return cast(dict[str, Any], entry)
    raise AssertionError(f"no Blue Reverie replacement for {category}:{target}")


def test_mirror_matches_generator() -> None:
    generated: str = GENERATOR.render()
    current = MIRROR_PATH.read_text(encoding="utf-8")
    assert current == generated, (
        "Run: uv run python scripts/gen_ds_codex.py (dsCodex.ts is stale)"
    )


def test_mirror_has_34_ds_factions() -> None:
    raw_factions = _raw_factions()
    codex = _codex()
    assert len(raw_factions) == 34
    assert set(codex["factions"]) == {str(f["alias"]) for f in raw_factions}
    assert len(codex["factions"]) == 34
    for faction_id, faction in codex["factions"].items():
        raw = next(f for f in raw_factions if f["alias"] == faction_id)
        assert faction["id"] == faction_id
        assert faction["source"] == "ds"
        assert faction["name"].endswith(raw["factionName"])
        assert faction["home_system"] == raw["homeSystem"]
        assert faction["home_planets"] == raw["homePlanets"]
        assert faction["starting_units"], f"{faction_id}: no starting_units parsed"
        assert isinstance(faction["breakthrough"], str)
        assert faction["implemented"] is False


def test_faction_names_have_the_config_prefix() -> None:
    config = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    assert any("factionNamePrefix" in line for line in config["_doc"])
    prefix = config["factionNamePrefix"]
    assert prefix == "The "
    raw_names = {str(f["alias"]): str(f["factionName"]) for f in _raw_factions()}
    for faction_id, faction in _codex()["factions"].items():
        name = str(faction["name"])
        base = raw_names[faction_id]
        expected = base if base.startswith(prefix) else f"{prefix}{base}"
        assert name == expected, f"{faction_id}: {name!r} != {expected!r}"
        assert name.startswith("The "), f"{faction_id}: missing The prefix"
        assert "The The " not in name, f"{faction_id}: doubled The prefix"


def test_every_faction_reference_resolves_in_the_mirror() -> None:
    codex = _codex()
    for faction_id, faction in codex["factions"].items():
        for ability_id in faction["abilities"]:
            assert ability_id in codex["abilities"], f"{faction_id}: ability {ability_id}"
        for tech_id in faction["faction_tech"]:
            assert tech_id in codex["technologies"], f"{faction_id}: tech {tech_id}"
        for unit_id in faction["units"]:
            if unit_id in GENERIC_BASE_UNITS:
                continue
            assert unit_id in codex["units"], f"{faction_id}: unit {unit_id}"
        for leader_id in faction["leaders"]:
            assert leader_id in codex["leaders"], f"{faction_id}: leader {leader_id}"
        for note_id in faction["promissory_notes"]:
            assert note_id in codex["promissoryNotes"], f"{faction_id}: note {note_id}"
        for planet_id in faction["home_planets"]:
            assert planet_id in codex["planets"], f"{faction_id}: planet {planet_id}"
        breakthrough_id = faction["breakthrough"]
        assert breakthrough_id in codex["breakthroughs"], f"{faction_id}: breakthrough"
        assert codex["breakthroughs"][breakthrough_id]["faction"] == faction_id


def test_blue_reverie_reworked_ds_components_carry_the_reworked_text() -> None:
    codex = _codex()
    for category, target, fields in BLUE_REVERIE_REWORKS:
        record = codex[category][target]
        replacement = _blue_reverie_entry(category, target)
        assert record["source"] == "blue_reverie", f"{category}:{target} source"
        assert "homebrewReplacesID" not in record, f"{category}:{target} still rework-marked"
        for field in fields:
            assert record[field] == replacement[field], (
                f"{category}:{target}.{field} is not the Blue Reverie text"
            )


def test_no_official_blue_reverie_component_leaks_into_the_mirror() -> None:
    codex = _codex()
    all_keys = {key for records in codex.values() for key in records}
    leaked = sorted(all_keys & OFFICIAL_BLUE_REVERIE_TARGETS)
    assert leaked == [], f"official components in the DS mirror: {leaked}"
    assert not [key for key in all_keys if key.endswith("_br")]
    text = MIRROR_PATH.read_text(encoding="utf-8")
    assert "yinhero" not in text
    assert "yssarilagent" not in text
    reworked = {
        key
        for records in codex.values()
        for key, record in records.items()
        if record.get("source") == "blue_reverie"
    }
    assert reworked == {target for _category, target, _fields in BLUE_REVERIE_REWORKS}


def test_ds_leaders_map_to_existing_emoji_portraits() -> None:
    codex = _codex()
    leaders = codex["leaders"]
    mapped = {
        leader_id: str(record["imagePath"])
        for leader_id, record in leaders.items()
        if record.get("imagePath")
    }
    assert mapped, "no DS leader portraits mapped"
    unmatched = sorted(set(leaders) - set(mapped))
    assert unmatched == [], f"unmatched DS leaders: {unmatched}"
    for leader_id, image_path in mapped.items():
        assert image_path.startswith("/emojis/leaders/ds/"), (leader_id, image_path)
        assert (ROOT / "assets" / image_path.lstrip("/")).is_file(), (
            f"{leader_id}: {image_path} missing on disk"
        )
        assert Path(image_path).stem.casefold() == leader_id.casefold(), (
            f"{leader_id}: unexpected portrait {image_path}"
        )
    # Ghemina has two heroes; each maps to its own file.
    assert mapped["gheminaherolady"].endswith("/GheminaHeroLady.png")
    assert mapped["gheminaherolord"].endswith("/GheminaHeroLord.png")


def test_edyn_uses_the_blue_reverie_starting_tech_override() -> None:
    config = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    assert any("not an enabled game source" in line for line in config["_doc"])
    assert any("Blue Reverie" in line for line in config["_doc"])
    assert config["overrides"]["edyn"]["startingTechText"] == EDYN_TECH_TEXT

    edyn = _codex()["factions"]["edyn"]
    assert edyn["startingTechText"] == EDYN_TECH_TEXT
    assert edyn["starting_tech_amount"] == 2
    assert edyn["starting_tech_options"] == []
    assert EDYN_TECH_TEXT in MIRROR_PATH.read_text(encoding="utf-8")


def test_ds_is_still_not_an_enabled_source() -> None:
    enabled = json.loads(ENABLED_SOURCES_PATH.read_text(encoding="utf-8"))
    assert "ds" not in enabled
    assert "blue_reverie" not in enabled


def test_mirror_has_no_external_urls() -> None:
    text = MIRROR_PATH.read_text(encoding="utf-8")
    assert "http://" not in text
    assert "https://" not in text

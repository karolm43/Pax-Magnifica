"""The 15 non-action-card frontend mirrors hold only enabled-source entries (T-0405).

Each ``frontend/src/entities/data/*.ts`` mirror (``actionCards.ts`` has its own guard,
T-0320) must equal ``scripts/gen_frontend_mirrors.py`` output, selected with the
engine's own ``select_entries`` from the sources enabled in
``assets/enabled_sources.json``, and every ``source:`` value in it must be enabled.

The systems mirror (``systems.ts``, T-0698) is the exception to the enabled-only
rule: it also keeps ids already in the mirror, so its guard asserts instead that
every emitted id has an asset file, every enabled-source asset is emitted, and the
kept disabled-source tiles are still there (pinned floor - the generator derives
that set from the mirror itself, so this guard is the independent anchor).
"""

from __future__ import annotations

import importlib.util
import json
import re
import sys
from pathlib import Path
from types import ModuleType

import pytest

from src import config

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "frontend" / "src" / "entities" / "data"
_SOURCE_RE = re.compile(r'^\s+source:\s+"([^"]+)",$', re.MULTILINE)

_MIRROR_FILES = (
    "abilities.ts",
    "agendas.ts",
    "attachments.ts",
    "breakthroughs.ts",
    "explorations.ts",
    "leaders.ts",
    "planets.ts",
    "promissoryNotes.ts",
    "publicObjectives.ts",
    "relics.ts",
    "secretObjectives.ts",
    "strategyCards.ts",
    "tech.ts",
    "tokens.ts",
    "units.ts",
)


def _load_generator() -> ModuleType:
    spec = importlib.util.spec_from_file_location(
        "gen_frontend_mirrors", ROOT / "scripts" / "gen_frontend_mirrors.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module  # dataclasses look the owning module up by name
    spec.loader.exec_module(module)
    return module


GENERATOR = _load_generator()


@pytest.mark.parametrize("file_name", _MIRROR_FILES)
def test_mirror_matches_generator(file_name: str) -> None:
    spec = next(s for s in GENERATOR.MIRRORS if s.file_name == file_name)
    generated = GENERATOR.render(spec)
    current = (DATA_DIR / file_name).read_text(encoding="utf-8")
    assert current == generated, (
        f"Run: uv run python scripts/gen_frontend_mirrors.py ({file_name} is stale)"
    )


@pytest.mark.parametrize("file_name", _MIRROR_FILES)
def test_mirror_has_only_enabled_sources(file_name: str) -> None:
    enabled = set(config.load_enabled_sources())
    sources = set(_SOURCE_RE.findall((DATA_DIR / file_name).read_text(encoding="utf-8")))
    assert sources, f"no source: values found in {file_name}"
    assert sources <= enabled, (
        f"disabled sources in {file_name}: {sorted(sources - enabled)}; "
        "Run: uv run python scripts/gen_frontend_mirrors.py"
    )


_SYSTEMS_ID_RE = re.compile(r'^\s+id:\s+"([^"]+)",$', re.MULTILINE)
_SYSTEMS_NAME_RE = re.compile(r'^\s+name:\s+"([^"]*)",$', re.MULTILINE)


def _system_asset_ids_by_source() -> dict[str, str]:
    """Asset system id -> source, read from ``assets/systems/*.json``."""
    assets: dict[str, str] = {}
    for path in sorted(config.SYSTEMS_DIR.glob("*.json")):
        entry = json.loads(path.read_text(encoding="utf-8"))
        assets[str(entry["id"])] = str(entry.get("source", ""))
    return assets


def test_systems_mirror_matches_generator() -> None:
    generated = GENERATOR.render_systems()
    current = (DATA_DIR / "systems.ts").read_text(encoding="utf-8")
    assert current == generated, (
        "Run: uv run python scripts/gen_frontend_mirrors.py (systems.ts is stale)"
    )


def test_systems_mirror_covers_assets() -> None:
    text = (DATA_DIR / "systems.ts").read_text(encoding="utf-8")
    emitted = _SYSTEMS_ID_RE.findall(text)
    assert emitted, "no system ids found in systems.ts"
    assert len(emitted) == len(set(emitted)), "duplicate system ids in systems.ts"
    assets = _system_asset_ids_by_source()
    assert set(emitted) <= set(assets), (
        f"systems.ts ids without an asset file: {sorted(set(emitted) - set(assets))}; "
        "Run: uv run python scripts/gen_frontend_mirrors.py"
    )
    enabled = set(config.load_enabled_sources())
    enabled_assets = {asset_id for asset_id, source in assets.items() if source in enabled}
    assert enabled_assets <= set(emitted), (
        f"enabled-source systems missing from systems.ts: "
        f"{sorted(enabled_assets - set(emitted))}; "
        "Run: uv run python scripts/gen_frontend_mirrors.py"
    )
    assert "silver_flame" in emitted
    assert not {"as01", "as02", "as03", "as04", "as05"} & set(emitted)
    # Pinned at T-0698 generation: 231 enabled-source assets + 396 kept
    # disabled-source tiles = 627. Lowering either pin must be a deliberate
    # edit here (with its own ticket), never a silent side effect of
    # regenerating from a trimmed/missing mirror (T-0698 review).
    disabled_kept = [asset_id for asset_id in emitted if assets[asset_id] not in enabled]
    assert len(emitted) >= 627, (
        f"systems.ts shrank to {len(emitted)} entries (pinned floor 627); "
        "kept disabled-source tiles were dropped - do not regenerate from a "
        "trimmed mirror, restore the dropped ids (T-0698)"
    )
    assert len(disabled_kept) >= 396, (
        f"systems.ts keeps only {len(disabled_kept)} disabled-source tiles "
        "(pinned floor 396); kept tiles were dropped (T-0698)"
    )


def test_systems_generator_refuses_missing_or_empty_mirror(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(GENERATOR, "DATA_DIR", tmp_path)
    with pytest.raises(ValueError, match="missing"):
        GENERATOR.render_systems()
    (tmp_path / "systems.ts").write_text("", encoding="utf-8")
    with pytest.raises(ValueError, match="zero entries"):
        GENERATOR.render_systems()


def test_systems_tile_110_name() -> None:
    text = (DATA_DIR / "systems.ts").read_text(encoding="utf-8")
    block = re.search(r'(?ms)^  \{\n.*?^\s+id: "110",\n(.*?)^  \},', text)
    assert block is not None, "tile 110 not found in systems.ts"
    name_match = _SYSTEMS_NAME_RE.search(block.group(1))
    assert name_match is not None, "tile 110 has no name in systems.ts"
    assert "Luthien VI" in name_match.group(1)

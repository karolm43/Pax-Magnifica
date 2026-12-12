"""The 15 non-action-card frontend mirrors hold only enabled-source entries (T-0405).

Each ``frontend/src/entities/data/*.ts`` mirror (``actionCards.ts`` has its own guard,
T-0320) must equal ``scripts/gen_frontend_mirrors.py`` output, selected with the
engine's own ``select_entries`` from the sources enabled in
``assets/enabled_sources.json``, and every ``source:`` value in it must be enabled.
"""

from __future__ import annotations

import importlib.util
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

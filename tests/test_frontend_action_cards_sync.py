"""The frontend action-card mirror is generated from the enabled sources only (T-0320).

``frontend/src/entities/data/actionCards.ts`` must equal
``scripts/gen_frontend_action_cards.py`` output, and every ``source:`` value in it
must be enabled in ``assets/enabled_sources.json``.
"""

from __future__ import annotations

import importlib.util
import re
from pathlib import Path
from types import ModuleType

from src import config

ROOT = Path(__file__).resolve().parent.parent
MIRROR = ROOT / "frontend" / "src" / "entities" / "data" / "actionCards.ts"
_SOURCE_RE = re.compile(r'^\s+source:\s+"([^"]+)",$', re.MULTILINE)


def _load_generator() -> ModuleType:
    spec = importlib.util.spec_from_file_location(
        "gen_frontend_action_cards", ROOT / "scripts" / "gen_frontend_action_cards.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_mirror_matches_generator() -> None:
    generated = _load_generator().render()
    current = MIRROR.read_text(encoding="utf-8")
    assert current == generated, "Run: uv run python scripts/gen_frontend_action_cards.py"


def test_mirror_has_only_enabled_sources() -> None:
    enabled = set(config.load_enabled_sources())
    sources = set(_SOURCE_RE.findall(MIRROR.read_text(encoding="utf-8")))
    assert sources, "no source: values found in the mirror"
    assert sources <= enabled, (
        f"disabled sources in the mirror: {sorted(sources - enabled)}; "
        "Run: uv run python scripts/gen_frontend_action_cards.py"
    )

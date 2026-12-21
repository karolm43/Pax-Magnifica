"""Generated frontend contract files match the backend vocabularies (T-0822).

``frontend/src/entities/data/activity.gen.ts`` is generated from the closed
``Literal`` vocabularies in ``src/core/activity.py`` by
``scripts/gen_frontend_contracts.py``. A vocabulary change that is not regenerated
fails this guard before the frontend can drift.
"""

from __future__ import annotations

import dataclasses
import importlib.util
import sys
from pathlib import Path
from types import ModuleType
from typing import Literal, get_args

from src.core.activity import ActivityFactType

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "frontend" / "src" / "entities" / "data"
_REGENERATE = "Run: uv run python scripts/gen_frontend_contracts.py"


def _load_generator() -> ModuleType:
    spec = importlib.util.spec_from_file_location(
        "gen_frontend_contracts", ROOT / "scripts" / "gen_frontend_contracts.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module  # dataclasses look the owning module up by name
    spec.loader.exec_module(module)
    return module


GENERATOR = _load_generator()


ACTIVITY_CONTRACT = next(
    c for c in GENERATOR.CONTRACTS if c.file_name == "activity.gen.ts"
)
ACTIVITY_GEN = DATA_DIR / "activity.gen.ts"


def test_activity_gen_matches_generator() -> None:
    generated = GENERATOR.render_module(ACTIVITY_CONTRACT)
    current = ACTIVITY_GEN.read_text(encoding="utf-8")
    assert current == generated, f"activity.gen.ts is stale; {_REGENERATE}"


def test_adding_a_fact_member_changes_rendered_output() -> None:
    contract = ACTIVITY_CONTRACT
    fake_fact_type = Literal.__getitem__((*get_args(ActivityFactType), "fake_fact_member"))
    fake_literals = tuple(
        GENERATOR.LiteralContract(
            literal.name,
            fake_fact_type if literal.name == "ActivityFactType" else literal.literal,
        )
        for literal in contract.literals
    )
    rendered = GENERATOR.render_module(
        dataclasses.replace(contract, literals=fake_literals)
    )
    baseline = GENERATOR.render_module(contract)
    assert rendered != baseline
    assert '"fake_fact_member"' in rendered

"""Frontend card texts mirror the engine assets (T-0089).

The popups render ``frontend/src/entities/data`` while the engine enforces
``assets/``. ``scripts/sync_card_texts.py --check`` lists every entry whose text
drifted or still carries an AsyncTI4 ``[Note ...]`` remark; this test runs the
same logic in process.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path
from typing import Any, cast

from src.core.registry import StaticDataRegistry

ROOT = Path(__file__).resolve().parent.parent


def _sync() -> Any:
    spec = importlib.util.spec_from_file_location(
        "sync_card_texts", ROOT / "scripts" / "sync_card_texts.py"
    )
    assert spec is not None and spec.loader is not None
    module = cast(Any, importlib.util.module_from_spec(spec))
    spec.loader.exec_module(module)
    return module


def _mutate(module: Any, spec: Any, key: str, field: str, value: str) -> str:
    """Return the file text with one entry's field replaced by ``value``."""
    text: str = (module.DATA / spec.ts_file).read_text(encoding="utf-8")
    for start, stop in module._blocks(text):
        body = text[start:stop]
        spans = module._fields(body)
        if module._value(body, spans, spec.key) == key:
            new_body: str = module._set_field(body, spans, field, value)
            return text[:start] + new_body + text[stop:]
    raise AssertionError(f"{spec.ts_file}: {key} not found")


def test_frontend_card_texts_match_assets() -> None:
    assert _sync().diffs(StaticDataRegistry()) == []


def test_check_reports_an_injected_note() -> None:
    module = _sync()
    spec = next(spec for spec in module.SPECS if spec.ts_file == "actionCards.ts")
    text = _mutate(module, spec, "sabo1", "text", "Cancel that action card. [Note: injected]")
    assert "actionCards.ts: sabo1 [Note]" in module.field_diffs(spec, text)


def test_check_reports_changed_text() -> None:
    module = _sync()
    spec = next(spec for spec in module.SPECS if spec.ts_file == "relics.ts")
    text = _mutate(module, spec, "codex", "text", "Not the asset text.")
    assert "relics.ts: codex.text" in module.field_diffs(spec, text)


def test_no_note_remarks_remain_in_the_data_files() -> None:
    for path in (ROOT / "frontend" / "src" / "entities" / "data").glob("*.ts"):
        assert "[Note" not in path.read_text(encoding="utf-8"), path.name


def test_nekro_codex_names_render_without_markdown_escapes() -> None:
    # The Nekro "codex" placeholder techs (nekroc4r/nekroc4y) are excluded components
    # (T-0260) and correctly absent from the trimmed mirrors; the same placeholder
    # family survives in the Nekro agent's TF title, whose asset text is
    # markdown-escaped - the mirror must carry it cleaned (T-0405 attempt 3).
    leaders = (ROOT / "frontend" / "src" / "entities" / "data" / "leaders.ts").read_text(
        encoding="utf-8"
    )
    assert '"_ERROR_ERROR_ERROR_ERROR_"' in leaders
    assert "\\_ERROR" not in leaders
    tech = (ROOT / "frontend" / "src" / "entities" / "data" / "tech.ts").read_text(encoding="utf-8")
    assert "\\_ERROR" not in tech
    assert "\\_NULL" not in tech

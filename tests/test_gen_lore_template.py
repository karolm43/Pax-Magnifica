"""T-0082: the PAX mode of ``scripts/gen_lore_template.py`` (paxLore.ts + the lore audit).

The script writes both generated files; the tests pin that its output is deterministic, that a
written text is never overwritten, and that the committed files are exactly what it renders.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path
from typing import Any, cast

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "gen_lore_template.py"


def _load() -> Any:
    """Loads the generator script as a module (``scripts/`` is not a package)."""
    spec = importlib.util.spec_from_file_location("gen_lore_template", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module  # dataclasses resolve their annotations through sys.modules
    spec.loader.exec_module(module)
    return module


gen = _load()

# A PAX-only card of each kind the manifest adds (T-0075: 4 Absol relics, 7 new Absol agendas,
# the Quantumcore technology and the two relic units).
NEW_PAX_SLOTS = {
    "relic": ("absol_luxarchtreatise", "absol_plenaryorbital", "absol_syncretone",
              "absol_tyrantslament"),
    "agenda": ("absol_affirmation", "absol_emergency1", "absol_emergency2", "absol_emergency3",
               "absol_emergency4", "absol_hyperlane", "absol_limits", "absol_pax", "absol_sites",
               "absol_spending"),
    "unit": ("plenaryorbital", "tyrantslament"),
    "technology": ("absol_techquantumcore",),
}


def _pax_lore() -> dict[str, dict[str, str]]:
    maps, _ = gen.parse_lore(gen.render_pax_lore())
    return cast("dict[str, dict[str, str]]", maps)


def _card_lore() -> dict[str, dict[str, str]]:
    maps, _ = gen.parse_lore(gen.OUT.read_text(encoding="utf-8"))
    return cast("dict[str, dict[str, str]]", maps)


def test_generated_files_are_in_sync() -> None:
    """``paxLore.ts`` and the audit are generated: hand edits must go through the script."""
    assert gen.PAX_OUT.read_text(encoding="utf-8") == gen.render_pax_lore()
    assert gen.PAX_AUDIT_OUT.read_text(encoding="utf-8") == gen.render_pax_audit()


def test_render_is_idempotent() -> None:
    text = gen.render_pax_lore()
    maps, comments = gen.parse_lore(text)
    assert gen.render_pax_lore(maps, comments) == text
    assert gen.render_pax_audit() == gen.render_pax_audit()


def test_written_text_is_never_overwritten() -> None:
    written = {
        "relic": {"absol_luxarchtreatise": json.dumps("A written relic text.")},
        # An entry the generator does not compute: a PAX text for an in-place errata (T-0083).
        "agenda": {"conscription": json.dumps("A written agenda text.")},
    }
    maps, _ = gen.parse_lore(gen.render_pax_lore(written, {}))
    assert json.loads(maps["relic"]["absol_luxarchtreatise"]) == "A written relic text."
    assert json.loads(maps["agenda"]["conscription"]) == "A written agenda text."
    # ... and a second render keeps them as well (idempotent with written texts).
    assert gen.render_pax_lore(maps, {}) == gen.render_pax_lore(maps, {})


def test_every_new_pax_card_has_a_slot() -> None:
    """New PAX cards own a `paxLore` key; the text inside is the writer's business."""
    maps = _pax_lore()
    for kind, ids in NEW_PAX_SLOTS.items():
        for card_id in ids:
            assert card_id in maps[kind], f"{kind}:{card_id} needs a paxLore slot"


def test_black_spectrum_flavour_is_prefilled_when_it_differs() -> None:
    """BSP reprints may carry another flavour text; the audit needs it under the game id."""
    maps = _pax_lore()
    card_lore = _card_lore()
    prefilled = {
        kind: {card_id: json.loads(literal) for card_id, literal in group.items()
               if json.loads(literal)}
        for kind, group in maps.items()
    }
    assert prefilled["exploration"], "the PAX exploration copies carry prefilled flavour"
    for kind, group in prefilled.items():
        for card_id, text in group.items():
            assert text != json.loads(card_lore.get(kind, {}).get(card_id, '""')), (
                f"{kind}:{card_id} prefilled the same text the official game shows"
            )


def test_audit_lists_every_pax_card() -> None:
    audit = gen.render_pax_audit()
    rows = [line for line in audit.splitlines() if line.startswith("| `")]
    assert len(rows) == len(gen.pax_cards())
    assert "**PAX cards with no lore at all:" in audit

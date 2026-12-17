"""PAX coverage report (T-0078): deterministic split, the 12 numbers-only cards, coded status.

Acceptance criteria of T-0078: the report is generated from the manifest and the assets, a PAX
card with a registered hook counts as ``coded``, the numbers-only class lists exactly the 12
cards the plan names, and the web-data payload carries ``pax_status`` only in a PAX game.
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import replace
from pathlib import Path

import pytest

from src.api import pax_status
from src.audit import pax_coverage
from src.core import card_amounts, objective_progress, rules_hooks, variants
from src.core.components import ComponentCategory
from src.core.registry import StaticDataRegistry
from src.core.rules_hooks import SOURCE_FACTION, HookKind, HookSource

NUMBERS_ONLY = {
    "bsp_amass_wealth",
    "bsp_ancient_monuments",
    "bsp_centralize_trade",
    "bsp_galvanize",
    "bsp_golden_age",
    "bsp_lead",
    "bsp_manipulate_law",
    "bsp_monument",
    "bsp_sway_council",
    "bsp_trade_routes",
    "bsp_vast_reserves",
    "bsp_ers",
}


@pytest.fixture
def pax() -> Iterator[StaticDataRegistry]:
    """A PAX registry bound to the hooks (the report reads the bound registry)."""
    registry = StaticDataRegistry(content_set=variants.PAX)
    rules_hooks.bind_registry(registry)
    yield registry
    rules_hooks.bind_registry(StaticDataRegistry())


def _rows(registry: StaticDataRegistry) -> list[pax_coverage.PaxRow]:
    return pax_coverage.collect_rows(registry)


# --- The report -------------------------------------------------------------------------------


def test_report_is_deterministic(pax: StaticDataRegistry) -> None:
    assert pax_coverage.render_markdown(pax) == pax_coverage.render_markdown(pax)


def test_report_written_file_matches_rendered_text(
    pax: StaticDataRegistry, tmp_path: Path
) -> None:
    text = pax_coverage.render_markdown(pax)
    path = pax_coverage.write_report(text, tmp_path / "PAX_COVERAGE.md")
    assert path.read_text(encoding="utf-8") == text


def test_report_covers_every_manifest_id(pax: StaticDataRegistry) -> None:
    manifest = variants.pax_manifest()
    assert manifest is not None
    covered = {entry_id for row in _rows(pax) for entry_id in row.ids}
    # Map tiles and their planets (R67 67.15) are not cards: the report covers the
    # card categories only (their loading is covered by tests/test_pax_ds_tiles.py).
    missing = [
        entry_id
        for category, by_id in manifest.cards.items()
        if category in pax_coverage._CATEGORIES  # noqa: SLF001
        for entry_id in by_id
        if entry_id not in covered
    ]
    assert missing == []


def test_report_has_the_plan_card_counts(pax: StaticDataRegistry) -> None:
    rows = _rows(pax)
    # The ten BSP Alliance reminders are not cards (R67.6); T-0650 adds the 7 PAX 1.1
    # structure/secret objectives, T-0652 the two PAX 1.1 action cards and T-0653 the new
    # PAX 1.1 Light/Wave Deflector (224) + 28 relics.
    assert sum(1 for row in rows if row.category is not ComponentCategory.RELIC) == 224
    assert sum(1 for row in rows if row.category is ComponentCategory.RELIC) == 28
    assert len(rows) == 252


def test_report_lists_exactly_the_12_numbers_only_cards(pax: StaticDataRegistry) -> None:
    rows = _rows(pax)
    numbers = [row for row in rows if row.change_class == pax_coverage.CLASS_NUMBERS]
    ids = {entry_id for row in numbers for entry_id in row.ids}
    assert ids == NUMBERS_ONLY
    assert len(ids) == 12
    # The plan counts 12 numbers-only Black Spectrum cards: 11 public objectives + E-Res.
    categories = {row.category for row in numbers}
    assert categories == {
        ComponentCategory.PUBLIC_OBJECTIVE,
        ComponentCategory.TECHNOLOGY,
    }
    text = pax_coverage.render_markdown(pax)
    section = text.split("## Numbers-only cards", 1)[1].split("## P3", 1)[0]
    for entry_id in NUMBERS_ONLY:
        assert f"`{entry_id}`" in section


def test_text_amount_objectives_are_exactly_the_numbers_only_audit(
    pax: StaticDataRegistry,
) -> None:
    """T-0092: one list in code; the audit derives the other, so a new erratum fails loudly."""
    numbers = [
        row for row in _rows(pax) if row.change_class == pax_coverage.CLASS_NUMBERS
    ]
    audited = {
        row.official_id
        for row in numbers
        if row.category is ComponentCategory.PUBLIC_OBJECTIVE and row.official_id
    }
    assert audited == set(card_amounts.TEXT_AMOUNT_OBJECTIVES)


def test_report_names_the_political_secret_in_p7(pax: StaticDataRegistry) -> None:
    rows = _rows(pax)
    secret = [
        row
        for row in rows
        if "absol_<color>_ps" in row.ids
    ]
    assert len(secret) == 1 and secret[0].stage == "P7"


# --- Status -----------------------------------------------------------------------------------


def test_a_card_with_a_fake_pax_hook_counts_as_coded(
    pax: StaticDataRegistry, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Every PAX public objective is coded after T-0108 and every replaced secret after T-0109;
    # delete one declaration to reproduce the interim text-only state.
    key = "secret_objectives:btv"
    monkeypatch.delitem(
        objective_progress._VARIANT_OBJECTIVES,  # noqa: SLF001
        ("black_spectrum", key),
    )
    assert variants.pax_component_status(pax, key) == variants.PAX_STATUS_TEXT_ONLY
    with rules_hooks.temporary_hooks():
        rules_hooks.register(
            "test.pax_coverage.point",
            HookSource(SOURCE_FACTION, "test"),
            HookKind.PERMIT,
            covers=key,
            variant="black_spectrum",
        )(lambda _state, _player, _ctx: True)
        assert variants.pax_component_status(pax, key) == variants.PAX_STATUS_CODED
        row = next(row for row in _rows(pax) if "bsp_btv" in row.ids)
        assert pax_coverage.row_status(pax, row) == variants.PAX_STATUS_CODED
    assert variants.pax_component_status(pax, key) == variants.PAX_STATUS_TEXT_ONLY


def test_a_partial_declaration_wins_over_coded(pax: StaticDataRegistry) -> None:
    """T-0110 follow-up: a card with one not-automated clause is ``partial``, never ``coded``."""
    key = "technologies:amd"
    assert variants.pax_component_status(pax, key) == variants.PAX_STATUS_CODED
    with rules_hooks.temporary_hooks():
        rules_hooks.declare_partial(
            key, "test clause", variant=variants.BLACK_SPECTRUM
        )
        assert (
            variants.pax_component_status(pax, key) == variants.PAX_STATUS_PARTIAL
        )
        row = next(row for row in _rows(pax) if "bsp_amd" in row.ids)
        assert pax_coverage.row_status(pax, row) == variants.PAX_STATUS_PARTIAL
    assert variants.pax_component_status(pax, key) == variants.PAX_STATUS_CODED


def test_a_partial_declaration_is_scoped_to_its_source(pax: StaticDataRegistry) -> None:
    key = "technologies:amd"
    with rules_hooks.temporary_hooks():
        rules_hooks.declare_partial(key, "official clause", variant=None)
        assert variants.pax_component_status(pax, key) == variants.PAX_STATUS_CODED
        rules_hooks.declare_partial(key, "pax clause", variant=variants.BLACK_SPECTRUM)
        assert variants.pax_component_status(pax, key) == variants.PAX_STATUS_PARTIAL


def test_gls_is_coded_once_the_planetary_shield_clause_is_automated(
    pax: StaticDataRegistry,
) -> None:
    """T-0206: the PLANETARY SHIELD SUSTAIN DAMAGE clause has its engine route now, so the card
    leaves ``partial`` and the reason is gone."""
    key = "technologies:gls"
    assert variants.pax_component_status(pax, key) == variants.PAX_STATUS_CODED
    assert rules_hooks.partial_reason(key, variants.BLACK_SPECTRUM) is None
    row = next(row for row in _rows(pax) if "bsp_gls" in row.ids)
    assert pax_coverage.row_status(pax, row) == variants.PAX_STATUS_CODED


def test_a_numbers_only_card_read_from_data_counts_as_coded(
    pax: StaticDataRegistry,
) -> None:
    """T-0092: the 11 spend/control objectives read their amount from the card text."""
    keys = ["public_objectives:amass_wealth", "public_objectives:centralize_trade"]
    for key in keys:
        assert variants.pax_component_status(pax, key) == variants.PAX_STATUS_CODED
    assert variants.pax_component_status(pax, "technologies:ers") == variants.PAX_STATUS_CODED


def test_inherit_flag_without_a_delta_is_inherits_official(
    pax: StaticDataRegistry, monkeypatch: pytest.MonkeyPatch
) -> None:
    key = "secret_objectives:btv"
    monkeypatch.delitem(
        objective_progress._VARIANT_OBJECTIVES,  # noqa: SLF001
        ("black_spectrum", key),
    )
    monkeypatch.setattr(
        pax,
        "variant_plan",
        replace(pax.variant_plan, inherit_official=frozenset({key})),
    )
    assert (
        variants.pax_component_status(pax, key)
        == variants.PAX_STATUS_INHERITS_OFFICIAL
    )


def test_official_relics_of_the_pax_deck_are_marked_official(
    pax: StaticDataRegistry,
) -> None:
    rows = _rows(pax)
    official = [row for row in rows if row.source == variants.OFFICIAL]
    # 7 relics of the PAX deck have no PAX entry; T-0241/T-0242 turned three of them (The Silver
    # Flame, Metali Void Armaments, Metali Void Shielding) into errata, so the counted relic rows
    # stay at 28 (T-0246 added The Forgotten from the Sigma source).
    assert len(official) == 4
    assert all(row.change_class == pax_coverage.CLASS_OFFICIAL for row in official)
    assert all(
        pax_coverage.row_status(pax, row) == variants.PAX_STATUS_OFFICIAL
        for row in official
    )


# --- web-data payload -------------------------------------------------------------------------


def _statuses(payload: dict[str, object]) -> list[object]:
    entries = payload["entries"]
    assert isinstance(entries, dict)
    return [
        entry["pax_status"]
        for by_id in entries.values()
        if isinstance(by_id, dict)
        for entry in by_id.values()
        if isinstance(entry, dict)
    ]


def test_variant_payload_carries_pax_status_in_a_pax_game(
    pax: StaticDataRegistry,
) -> None:
    payload = pax_status.annotate_variant_payload(pax)
    statuses = _statuses(payload)
    assert statuses
    assert set(statuses) <= {
        variants.PAX_STATUS_CODED,
        variants.PAX_STATUS_PARTIAL,
        variants.PAX_STATUS_INHERITS_OFFICIAL,
        variants.PAX_STATUS_TEXT_ONLY,
    }
    entries = payload["entries"]
    assert isinstance(entries, dict)
    public = entries["public_objectives"]
    assert isinstance(public, dict)
    assert public["amass_wealth"]["pax_status"] == variants.PAX_STATUS_CODED
    assert public["become_legend"]["pax_status"] == variants.PAX_STATUS_CODED
    techs = entries["technologies"]
    assert isinstance(techs, dict)
    assert techs["gls"]["pax_status"] == variants.PAX_STATUS_CODED
    secret = entries["secret_objectives"]
    assert isinstance(secret, dict)
    assert secret["btv"]["pax_status"] == variants.PAX_STATUS_CODED


def test_an_official_game_has_no_pax_status_field() -> None:
    registry = StaticDataRegistry()
    payload = pax_status.annotate_variant_payload(registry)
    assert payload["entries"] == {}
    assert _statuses(payload) == []


def test_every_pax_entry_of_the_payload_gets_a_status(pax: StaticDataRegistry) -> None:
    payload = pax_status.annotate_variant_payload(pax)
    entries = payload["entries"]
    assert isinstance(entries, dict)
    for by_id in entries.values():
        assert isinstance(by_id, dict)
        for component_id, entry in by_id.items():
            assert isinstance(entry, dict)
            assert "pax_status" in entry, component_id

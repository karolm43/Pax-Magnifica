"""T-0686: read-only lore provenance report for cardLore / paxLore / dsCardLore.

Synthetic case pins the classifier (official match, variant match, edited published,
ours, escaped quote and newline, alias lookup, unknown component). Two real-repo pins
keep ``cardLore`` ``winnuagent`` official and ``dsCardLore`` leaders our own text.
"""

from __future__ import annotations

import json
from pathlib import Path

from scripts.lore_provenance import (
    LORE_FILES,
    LoreRow,
    classify,
    component_sources,
    main,
    parse_lore,
    published_index,
)
from src.core.sources import SOURCE_PRIORITY

# Two synthetic kinds + an empty map: every map block is parsed, comments kept.
SYNTHETIC_TS = r'''export type LoreMap = Record<string, string>;

/** Leaders. */
const leader: LoreMap = {
  "off1": "*Hello, world!*", // Official card
  "edited1": "Changed text", // Edited published
  "ours1": "We wrote this.", // Ours
};

/** Action cards. */
const actionCard: LoreMap = {
  "var1": "Variant flavour", // Variant card
  "esc1": "She said \"hello\"\nThen left.", // Escaped
  "ghost1": "No asset item", // Ghost
};

/** Technologies. */
const technology: LoreMap = {};
'''


def _synthetic_assets(tmp_path: Path) -> tuple[Path, str]:
    """Writes a minimal asset tree and returns ``(assets_dir, official_source)``."""
    official = SOURCE_PRIORITY[0]
    assets = tmp_path / "assets"
    data = assets / "data" / "synthetic"
    data.mkdir(parents=True)
    items = [
        {"id": "off1", "source": official, "flavorText": "hello world"},
        {"alias": "edited1", "source": official, "flavourText": "Original published text"},
        {"id": "ours1", "source": official},  # source present, no published flavour
        {"id": "var1", "source": "synthetic_variant", "flavorText": "*Variant flavour*"},
        {
            "id": "esc1",
            "source": official,
            "flavorText": 'She said "hello"\nThen left.',
        },
    ]
    (data / "cards.json").write_text(
        json.dumps(items, ensure_ascii=False), encoding="utf-8"
    )
    return assets, official


def test_synthetic_classification(tmp_path: Path) -> None:
    assets, official = _synthetic_assets(tmp_path)
    ts = tmp_path / "sampleLore.ts"
    ts.write_text(SYNTHETIC_TS, encoding="utf-8")

    rows = classify(ts, assets_dir=assets)
    by_id = {row["id"]: row for row in rows}
    assert set(by_id) == {
        "off1",
        "edited1",
        "ours1",
        "var1",
        "esc1",
        "ghost1",
    }
    assert "off1" in [row["id"] for row in rows if row["kind"] == "leader"]
    assert all(row["file"] == "sampleLore" for row in rows)

    off = by_id["off1"]
    assert off["provenance"] == "official"
    assert off["name_comment"] == "Official card"
    assert off["component_source"] == official
    assert off["component_class"] == "official"
    assert off["edited_published"] is False

    variant = by_id["var1"]
    assert variant["provenance"] == "variant"
    assert variant["component_source"] == "synthetic_variant"
    assert variant["component_class"] == "variant"
    assert variant["edited_published"] is False

    edited = by_id["edited1"]
    assert edited["provenance"] == "ours"
    assert edited["edited_published"] is True
    assert edited["component_source"] == official  # matched through alias
    assert edited["component_class"] == "official"

    ours = by_id["ours1"]
    assert ours["provenance"] == "ours"
    assert ours["edited_published"] is False

    escaped = by_id["esc1"]
    assert escaped["provenance"] == "official"  # \" and \n decoded before match
    assert escaped["component_class"] == "official"

    ghost = by_id["ghost1"]
    assert ghost["provenance"] == "ours"
    assert ghost["component_source"] == "unknown"
    assert ghost["component_class"] == "unknown"
    assert ghost["edited_published"] is False


def test_synthetic_indexes_and_empty_map(tmp_path: Path) -> None:
    assets, official = _synthetic_assets(tmp_path)
    index = published_index(assets)
    assert index["helloworld"] == "official"
    assert index["variantflavour"] == "variant"
    sources = component_sources(assets)
    assert sources["off1"] == official
    assert sources["edited1"] == official  # alias key
    assert sources["var1"] == "synthetic_variant"

    maps = parse_lore(SYNTHETIC_TS)
    assert list(maps) == ["leader", "actionCard", "technology"]
    assert maps["technology"] == []
    escaped = next(entry for entry in maps["actionCard"] if entry.id == "esc1")
    assert escaped.text == 'She said "hello"\nThen left.'


def _card_lore_rows() -> list[LoreRow]:
    return classify("cardLore")


def test_real_card_lore_winnuagent_is_official() -> None:
    rows = _card_lore_rows()
    winnu = next(
        row for row in rows if row["kind"] == "leader" and row["id"] == "winnuagent"
    )
    assert winnu["provenance"] == "official"
    assert winnu["component_class"] == "official"
    assert winnu["component_source"] in SOURCE_PRIORITY
    assert winnu["edited_published"] is False


def test_real_ds_card_lore_leaders_are_ours() -> None:
    rows = classify("dsCardLore")
    leaders = [row for row in rows if row["kind"] == "leader"]
    assert leaders
    assert any(row["provenance"] == "ours" for row in leaders)
    assert all(row["component_class"] == "variant" for row in leaders)


def test_cli_filters_json_and_table(capsys: object) -> None:
    main(["--file", "cardLore", "--kind", "leader", "--provenance", "official", "--json"])
    out = capsys.readouterr().out  # type: ignore[attr-defined]
    payload = json.loads(out)
    assert payload
    assert all(
        row["file"] == "cardLore"
        and row["kind"] == "leader"
        and row["provenance"] == "official"
        for row in payload
    )
    assert any(row["id"] == "winnuagent" for row in payload)

    main(["--file", "cardLore", "--kind", "leader", "--provenance", "official", "--ids"])
    ids_out = capsys.readouterr().out  # type: ignore[attr-defined]
    assert "winnuagent" in ids_out.splitlines()

    assert len(LORE_FILES) == 3
    main([])
    table = capsys.readouterr().out  # type: ignore[attr-defined]
    assert "cardLore" in table and "paxLore" in table and "dsCardLore" in table
    assert "planet" in table and "official" in table

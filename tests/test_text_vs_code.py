"""Review packets of ``src.audit.text_vs_code`` (T-0284).

The packets are the material of the overnight text-vs-code review (T-0285): per component
the card text, the registered code, the inline mentions, the test names and the rulings. The
tests here pin the four promises the ticket makes: a registered function's source reaches its
entry, components are grouped by faction / generic type with no duplicate, a group splits at
a size limit without losing a component, and the PAX text differs from the official one where
the catalog differs.
"""

from __future__ import annotations

import copy
import json
import re
from pathlib import Path

import pytest

from src.audit import text_vs_code
from src.core import variants
from src.core.components import ComponentBase, ComponentCatalog, ComponentCategory
from src.core.registry import StaticDataRegistry

ROOT = Path(__file__).resolve().parents[1]
MITOSIS = "abilities:mitosis"


# ------------------------------------------------------------------------------------ fixtures


def _tiny_registry() -> StaticDataRegistry:
    """A registry with one faction (Arborec) and its own components only."""
    real = StaticDataRegistry()
    bundle = real.catalog.faction_bundle("arborec")
    tiny = copy.copy(real)
    tiny.factions = {"arborec": real.factions["arborec"]}
    tiny.abilities = {ability.id: ability for ability in bundle.abilities}
    tiny.technologies = {tech.id: tech for tech in bundle.faction_tech}
    tiny.leaders = {leader.id: leader for leader in bundle.leaders}
    tiny.units = {unit.id: unit for unit in bundle.units}
    tiny.breakthroughs = (
        {bundle.breakthrough.id: bundle.breakthrough} if bundle.breakthrough else {}
    )
    tiny.planets = {}
    keys = {
        *(f"abilities:{ability.id}" for ability in bundle.abilities),
        *(f"technologies:{tech.id}" for tech in bundle.faction_tech),
        *(f"leaders:{leader.id}" for leader in bundle.leaders),
        *(f"units:{unit.id}" for unit in bundle.units),
        *(f"promissory_notes:{note.id}" for note in bundle.promissory_notes),
        *(
            [f"breakthroughs:{bundle.breakthrough.id}"]
            if bundle.breakthrough is not None
            else []
        ),
    }
    tables: dict[ComponentCategory, dict[str, ComponentBase]] = {}
    for category in ComponentCategory:
        kept = {
            component_id: component
            for component_id, component in real.catalog.all(category).items()
            if f"{category.value}:{component_id}" in keys
        }
        if kept:
            tables[category] = kept
    tiny.catalog = ComponentCatalog(tables)
    return tiny


@pytest.fixture(scope="module")
def tiny() -> text_vs_code.Packets:
    return text_vs_code.collect("official", _tiny_registry())


@pytest.fixture(scope="module")
def official() -> text_vs_code.Packets:
    return text_vs_code.collect("official")


@pytest.fixture(scope="module")
def pax() -> text_vs_code.Packets:
    return text_vs_code.collect(variants.PAX)


def _entry(packets: text_vs_code.Packets, key: str) -> text_vs_code.Entry:
    found = [entry for entry in packets.entries if entry.key == key]
    assert found, f"{key} has no packet entry (components with no code: {key in packets.no_code})"
    return found[0]


# -------------------------------------------------------------------------------------- code


def test_registered_effect_source_appears_in_entry(tiny: text_vs_code.Packets) -> None:
    entry = _entry(tiny, MITOSIS)
    assert entry.text, "the card text must come from the catalog"
    assert entry.code, "a registered hook must contribute its source"
    assert any(
        block.file == "src/core/hooks/factions/arborec.py" and "def mitosis(" in block.source
        for block in entry.code
    ), [block.file for block in entry.code]


def test_code_block_lines_point_at_its_source(tiny: text_vs_code.Packets) -> None:
    entry = _entry(tiny, MITOSIS)
    for block in entry.code:
        lines = (ROOT / block.file).read_text(encoding="utf-8-sig").splitlines()
        assert lines[block.start_line - 1].strip(), f"{block.file}:{block.start_line} is empty"


# ---------------------------------------------------------------------------------- grouping


def test_grouping_by_faction_and_type(official: text_vs_code.Packets) -> None:
    groups = official.groups()
    assert MITOSIS in {entry.key for entry in groups["arborec"]}
    assert all(entry.group == "arborec" for entry in groups["arborec"])
    assert all(entry.group == "action_cards" for entry in groups["action_cards"])
    assert all("," not in group for group in groups)


def test_every_component_with_code_is_in_exactly_one_packet(
    official: text_vs_code.Packets,
) -> None:
    keys = [entry.key for entries in official.groups().values() for entry in entries]
    assert len(keys) == len(set(keys)) == len(official.entries)
    assert not set(official.no_code) & set(keys)


def test_entry_carries_tests_and_rulings(tiny: text_vs_code.Packets) -> None:
    entry = _entry(tiny, MITOSIS)
    assert any(ref.startswith("tests/") for ref in entry.tests), entry.tests
    assert "docs/rules_tirules/F_arborec.md" in entry.rulings
    assert "Mitosis" in entry.rulings


# -------------------------------------------------------------------------------------- split


def _fake(key: str) -> text_vs_code.Entry:
    return text_vs_code.Entry(
        key=key,
        name=key.partition(":")[2],
        group="arborec",
        text="Place 1 infantry on a planet you control. " * 10,
        code=(),
        inline=(),
        tests=(),
        rulings="",
    )


def test_size_split_keeps_every_entry_once(official: text_vs_code.Packets) -> None:
    entries = [_fake(f"abilities:test_{index}") for index in range(6)]
    files = text_vs_code.render_group(official, "arborec", entries, limit=3000)
    assert len(files) > 1, "the group must split at the size limit"
    assert [name for name, _ in files] == [
        "arborec.md",
        *(f"arborec_{index}.md" for index in range(2, len(files) + 1)),
    ]
    found: list[str] = []
    for _name, text in files:
        assert text_vs_code.REVIEW_INSTRUCTIONS[0] in text, "every packet carries the instructions"
        keys = re.findall(r"^### `([^`]+)`", text, re.MULTILINE)
        found.extend(keys)
        if len(keys) > 1:
            assert len(text) <= 3000, "a multi-entry packet must stay under the limit"
    assert sorted(found) == sorted(entry.key for entry in entries)


# ------------------------------------------------------------------------------- content sets


def test_pax_text_differs_where_the_catalog_differs(
    official: text_vs_code.Packets, pax: text_vs_code.Packets
) -> None:
    official_text = {entry.key: entry.text for entry in official.entries}
    pax_text = {entry.key: entry.text for entry in pax.entries}
    changed = sorted(
        key
        for key in official_text
        if key in pax_text and official_text[key] != pax_text[key]
    )
    assert changed, "the PAX overlay changes no text - both packets cannot come from one catalog"
    key = changed[0]
    assert official_text[key] and pax_text[key]


def test_review_instructions_match_t0285_verbatim() -> None:
    ticket = (ROOT / "docs/tickets/T-0285-text-vs-code-overnight-review.md").read_text(
        encoding="utf-8"
    )
    lines = ticket.splitlines()
    start = next(
        index for index, line in enumerate(lines) if line.startswith("- Review instructions")
    )
    quoted: list[str] = []
    for line in lines[start:]:
        stripped = line.strip()
        if stripped.startswith(">"):
            quoted.append(stripped.removeprefix(">").strip())
        elif quoted:
            break
    assert tuple(quoted) == text_vs_code.REVIEW_INSTRUCTIONS


# ---------------------------------------------------------------------------------------- v2 mode


def _row(key: str, verdict: str) -> str:
    return f"| `{key}` | {verdict} | clause | code | note |"


def _write_results(root: Path, label: str, rows: list[str], name: str = "main.md") -> None:
    directory = root / label
    directory.mkdir(parents=True, exist_ok=True)
    (directory / name).write_text(
        "# results\n\n| key | verdict | text clause | code (file:line) | note |\n"
        "| --- | --- | --- | --- | --- |\n" + "\n".join(rows) + "\n",
        encoding="utf-8",
    )


def _v2_entry(key: str, text: str, group: str = "arborec") -> text_vs_code.Entry:
    return text_vs_code.Entry(
        key=key,
        name=key.partition(":")[2],
        group=group,
        text=text,
        code=(),
        inline=(),
        tests=(),
        rulings="",
    )


def _empty_index() -> text_vs_code._CoreIndex:
    return text_vs_code._CoreIndex({}, {}, {}, {})


def test_v2_selection_picks_unclear_and_conflict_and_skips_match(tmp_path: Path) -> None:
    _write_results(
        tmp_path,
        "official",
        [
            _row("abilities:foo", "unclear"),
            _row("abilities:bar", "match"),
            _row("abilities:baz", "match"),
            _row("abilities:qux", "match"),
        ],
    )
    _write_results(
        tmp_path,
        "pax",
        [
            _row("abilities:foo", "match"),
            _row("abilities:bar", "match"),
            _row("abilities:baz", "mismatch"),
            _row("abilities:qux", "mismatch"),
        ],
    )
    # A rulings-only duplicate must not resurrect a decided key (appendix or its _2 shard).
    _write_results(tmp_path, "official", [_row("abilities:bar", "unclear")], "main_rulings.md")
    _write_results(tmp_path, "official", [_row("abilities:bar", "unclear")], "main_rulings_2.md")
    verdicts = text_vs_code.parse_v1_results(tmp_path)
    assert verdicts["official"]["abilities:bar"] == "match"
    texts = {
        "official": {
            "abilities:foo": "Same.",
            "abilities:bar": "Same.",
            "abilities:baz": "Same.",
            "abilities:qux": "Official wording.",
        },
        "pax": {
            "abilities:foo": "Same.",
            "abilities:bar": "Same.",
            "abilities:baz": "Same.",
            "abilities:qux": "Changed wording.",
        },
    }
    selected = text_vs_code.select_v2_keys(verdicts, texts)
    assert selected == {
        "abilities:baz": ("conflict",),
        "abilities:foo": ("unclear", "conflict"),
    }


def test_v2_read_keys_file(tmp_path: Path) -> None:
    path = tmp_path / "keys.txt"
    path.write_text(
        "# follow-up\n`abilities:foo`, abilities:bar\n\nabilities:foo\n", encoding="utf-8"
    )
    assert text_vs_code.read_keys_file(path) == ("abilities:foo", "abilities:bar")


def test_v2_enclosing_blocks_quote_the_full_objective_logic_call() -> None:
    blocks = text_vs_code._enclosing_blocks(
        "become_legend", text_vs_code._inline_hits("become_legend")
    )
    assert any(
        '"become_legend": ObjectiveLogic(' in block.source
        and "threshold=_TEXT_AMOUNT_THRESHOLD" in block.source
        and "_pax_legendary_or_anomaly" in block.source
        for block in blocks
    ), [block.source[:80] for block in blocks]
    assert any('"become_legend": 4' in block.source for block in blocks)
    assert any("def _official_threshold" in block.source for block in blocks)


def test_v2_flip_unit_sibling_and_set_membership_function() -> None:
    hits = text_vs_code._inline_hits("absol_naaz_mech_space")
    assert "naaz_mech_space" in text_vs_code._sibling_ids("absol_naaz_mech_space", hits)
    blocks = text_vs_code._enclosing_blocks("absol_naaz_mech_space", hits)
    assert any(
        "FLIP_SIDE_UNIT_IDS" in block.source and "frozenset" in block.source for block in blocks
    )
    assert any("unit.id in FLIP_SIDE_UNIT_IDS" in block.source for block in blocks)


def test_v2_helper_following_depth_two_not_three(tmp_path: Path) -> None:
    core = tmp_path / "core"
    core.mkdir()
    (core / "a.py").write_text(
        "from .b import helper_b\n\n\n"
        "def root_fn(x):\n    return lvl1(x) + helper_b(x)\n\n\n"
        "def lvl1(x):\n    return lvl2(x)\n\n\n"
        "def lvl2(x):\n    return lvl3(x)\n\n\n"
        "def lvl3(x):\n    return x\n",
        encoding="utf-8",
    )
    (core / "b.py").write_text("def helper_b(x):\n    return x + 1\n", encoding="utf-8")
    index = text_vs_code.build_core_index(core)
    root_key = next(key for key in index.defs if key[1] == "root_fn")
    root = index.defs[root_key]
    expanded = text_vs_code._expand_helpers([root], 2, index)
    joined = "\n".join(block.source for block in expanded)
    assert "def lvl1" in joined
    assert "def helper_b" in joined
    assert "def lvl2" in joined
    assert "def lvl3" not in joined
    assert text_vs_code._expand_helpers([root], 0, index) == ()


def test_v2_identical_component_once_changed_component_both_texts() -> None:
    official = text_vs_code.Packets(
        content="official",
        entries=(
            _v2_entry("abilities:foo", "Same."),
            _v2_entry("abilities:bar", "Official bar."),
        ),
        no_code=(),
    )
    pax = text_vs_code.Packets(
        content=variants.PAX,
        entries=(
            _v2_entry("abilities:foo", "Same."),
            _v2_entry("abilities:bar", "Pax bar."),
        ),
        no_code=(),
    )
    verdicts = {
        "official": {"abilities:foo": "unclear", "abilities:bar": "unclear"},
        "pax": {"abilities:foo": "unclear", "abilities:bar": "unclear"},
    }
    items = text_vs_code.collect_v2_items(
        {"official": official, "pax": pax}, verdicts, index=_empty_index()
    )
    by_key = {item.key: item for item in items}
    assert by_key["abilities:foo"].texts == (("official", "Same."),)
    assert "also in PAX" in by_key["abilities:foo"].note
    assert by_key["abilities:bar"].texts == (
        ("official", "Official bar."),
        ("pax", "Pax bar."),
    )
    assert by_key["abilities:bar"].content_dir == "pax"


def test_v2_block_never_split_and_header_counts_its_file() -> None:
    entries = tuple(
        _v2_entry(f"abilities:test_{i}", "Place 1 infantry on a planet you control. " * 10)
        for i in range(6)
    )
    packets = text_vs_code.Packets(content="official", entries=entries, no_code=())
    verdicts = {"official": {entry.key: "unclear" for entry in entries}}
    items = text_vs_code.collect_v2_items(
        {"official": packets}, verdicts, index=_empty_index()
    )
    files = text_vs_code.render_v2_group("official", "arborec", items, limit=3000, depth=3)
    assert len(files) > 1, "the group must split at the size limit"
    # No block is split: every rendered entry appears whole, exactly once, in one file.
    for block_text in (text_vs_code._render_v2_entry(item) for item in items):
        assert sum(block_text.strip() in text for _, text in files) == 1
    found: list[str] = []
    for name, text in files:
        assert "Encoding: UTF-8" in text, name
        assert "helpers followed to depth 3" in text, name
        assert "need:" in text, name
        keys = re.findall(r"^### `([^`]+)`", text, re.MULTILINE)
        found.extend(keys)
        header_count = int(re.search(r"\((\d+) components in this file\)", text).group(1))  # type: ignore[union-attr]
        assert header_count == len(keys), name
    assert sorted(found) == sorted(entry.key for entry in entries)


def test_v2_write_packets_index_and_keys_filter(tmp_path: Path) -> None:
    _write_results(tmp_path / "results", "official", [_row("abilities:foo", "unclear")])
    packets = text_vs_code.Packets(
        content="official", entries=(_v2_entry("abilities:foo", "Same."),), no_code=()
    )
    out_dir = tmp_path / "out"
    index = text_vs_code.write_packets_v2(
        out_dir,
        contents=("official",),
        results_dir=tmp_path / "results",
        packets_by_content={"official": packets},
    )
    assert index["selected"] == 1
    assert index["reasons"] == {"unclear": 1}
    on_disk = json.loads((out_dir / "index.json").read_text(encoding="utf-8"))
    assert on_disk["selected"] == 1
    written = (out_dir / "official" / "arborec.md").read_text(encoding="utf-8")
    assert "Encoding: UTF-8" in written
    assert written.count("### `abilities:foo`") == 1

    filtered = text_vs_code.write_packets_v2(
        tmp_path / "out2",
        contents=("official",),
        only_keys=("abilities:foo", "abilities:missing"),
        results_dir=tmp_path / "results",
        packets_by_content={"official": packets},
    )
    assert filtered["selected"] == 1
    assert filtered["reasons"] == {"keys": 1}
    assert filtered["missing_keys"] == ["abilities:missing"]


def test_v2_full_key_registration_line_is_collected() -> None:
    # ``declare_superseded("technologies:md_base", ...)`` spells the full key; the bare id
    # ``md_base`` occurs in no literal, so v1's bare-id search (and its packets) miss it.
    hits = text_vs_code._inline_hits("technologies:md_base")
    assert any(hit.file == "src/core/hooks/technologies_combat.py" for hit in hits)
    blocks = text_vs_code._enclosing_blocks("md_base", hits)
    expected = 'declare_superseded("technologies:md_base", "technologies:md_c1")'
    assert any(expected in block.source for block in blocks)

    # The builder merges full-key hits even when the entry itself carries none.
    packet = text_vs_code.Packets(
        content="official",
        entries=(_v2_entry("technologies:md_base", "Magen Defense Grid."),),
        no_code=(),
    )
    items = text_vs_code.collect_v2_items(
        {"official": packet},
        {"official": {"technologies:md_base": "unclear"}},
        index=_empty_index(),
    )
    assert len(items) == 1
    assert any(expected in block.source for block in items[0].blocks)

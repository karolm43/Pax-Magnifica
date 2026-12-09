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

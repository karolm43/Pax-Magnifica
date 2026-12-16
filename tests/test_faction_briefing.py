"""Faction briefings: parser, source-tag resolution, endpoint and source guard."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from src import config
from src.api.app import create_app
from src.core.event_store import EventStore
from src.core.faction_briefing import (
    FactionBriefing,
    load_briefing,
    parse_briefing,
    resolve_source,
)
from src.core.registry import StaticDataRegistry
from tests.setup_helpers import ApiClientFactory

SAMPLE = """\
---
faction: ghost
---
# The Ghosts of Creuss
> Wormhole travellers who bend the map.

## How you play
- Aim for the wormhole systems early.
- Keep one ship on the Creuss Gate.
- Trade with whoever controls the centre.

## Your edge
- *Quantum Entanglement* makes distant systems neighbours.
- *Slipstream* lets your ships move through wormholes.

## Rules to remember
- Slipstream ignores the travel ban [F_creuss#Slipstream]
- The Creuss Gate starts with a frontier token [F_creuss#Creuss Gate]
- Creuss IFF places wormhole tokens [F_creuss#Creuss IFF (Promissory Note)]

## Watch out
- Opponents can use your wormholes too.
- A closed gate blocks your movement [F_creuss#Creuss Gate]
"""

REPO_ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture
def client(api_client: ApiClientFactory, registry: StaticDataRegistry) -> TestClient:
    app = create_app(registry=registry, store=EventStore(":memory:"))
    return api_client(app)


def _resolve_faction_token(token: str, registry: StaticDataRegistry) -> set[str]:
    """Resolves an id or short name (case-insensitive) to the matching faction ids."""
    if token in registry.factions:
        return {token}
    folded = token.casefold()
    return {
        faction_id
        for faction_id, faction_def in registry.factions.items()
        if faction_def.short_name and faction_def.short_name.casefold() == folded
    }


def _assert_valid_briefing_text(
    text: str, registry: StaticDataRegistry, file_stem: str | None = None
) -> FactionBriefing:
    """Runs the source guard over one briefing document (parse + tags resolve)."""
    briefing = parse_briefing(text)
    resolved = _resolve_faction_token(briefing.faction, registry)
    if not resolved:
        raise ValueError(f"unknown faction in briefing frontmatter: {briefing.faction!r}")
    if file_stem is not None:
        stem_resolved = _resolve_faction_token(file_stem, registry)
        if stem_resolved != resolved:
            raise ValueError(
                f"briefing file name {file_stem!r} does not match "
                f"frontmatter faction {briefing.faction!r}"
            )
    rules_dirs = (config.RULES_DIR, config.RULES_PAX_DIR)
    for section in briefing.sections:
        for item in section.items:
            if section.key == "rules_to_remember" and item.source_file is None:
                raise ValueError(f"untagged Rules to remember bullet: {item.text!r}")
            if item.source_file is None:
                continue
            if item.source_heading is None:
                raise ValueError(f"source tag without heading: {item.source_file!r}")
            if not resolve_source(rules_dirs, item.source_file, item.source_heading):
                raise ValueError(
                    f"unresolved source tag [{item.source_file}#{item.source_heading}]"
                )
    return briefing


# --- Parser ---------------------------------------------------------------


def test_parse_briefing_sections_order_counts_and_tags() -> None:
    briefing = parse_briefing(SAMPLE)
    assert briefing.faction == "ghost"
    assert briefing.title == "The Ghosts of Creuss"
    assert briefing.tagline == "Wormhole travellers who bend the map."
    assert [s.key for s in briefing.sections] == [
        "how_you_play",
        "your_edge",
        "rules_to_remember",
        "watch_out",
    ]
    assert [s.heading for s in briefing.sections] == [
        "How you play",
        "Your edge",
        "Rules to remember",
        "Watch out",
    ]
    assert [len(s.items) for s in briefing.sections] == [3, 2, 3, 2]
    # Inline italics stay in the item text.
    assert briefing.sections[1].items[0].text.startswith("*Quantum Entanglement*")
    # Rules to remember: tag split off the text.
    first_rule = briefing.sections[2].items[0]
    assert first_rule.text == "Slipstream ignores the travel ban"
    assert first_rule.source_file == "F_creuss"
    assert first_rule.source_heading == "Slipstream"
    # Watch out: optional tag.
    watch = briefing.sections[3].items
    assert watch[0].source_file is None
    assert watch[0].source_heading is None
    assert watch[1].text == "A closed gate blocks your movement"
    assert watch[1].source_file == "F_creuss"
    assert watch[1].source_heading == "Creuss Gate"


def test_parse_briefing_bad_tag_raises_with_line() -> None:
    bad = SAMPLE.replace("ignores the travel ban [F_creuss#Slipstream]", "ignores the travel ban")
    with pytest.raises(ValueError, match=r"line \d+: .*source tag"):
        parse_briefing(bad)
    bad_period = SAMPLE.replace(
        "[F_creuss#Slipstream]", "[F_creuss#Slipstream]."
    )
    with pytest.raises(ValueError, match=r"line \d+: .*source tag"):
        parse_briefing(bad_period)
    malformed = SAMPLE.replace("[F_creuss#Slipstream]", "[F_creuss]")
    with pytest.raises(ValueError, match=r"line \d+: .*source tag"):
        parse_briefing(malformed)


def test_parse_briefing_missing_section_raises() -> None:
    missing = SAMPLE.split("## Watch out")[0]
    with pytest.raises(ValueError, match=r"line \d+: missing section '## Watch out'"):
        parse_briefing(missing)


def test_parse_briefing_rejects_out_of_order_and_missing_italics() -> None:
    # Move Watch out before Rules to remember.
    head, watch = SAMPLE.split("## Watch out", 1)
    rules_start = head.index("## Rules to remember")
    reordered = (
        head[:rules_start] + "## Watch out" + watch + "\n" + head[rules_start:]
    )
    with pytest.raises(ValueError, match=r"line \d+: expected section"):
        parse_briefing(reordered)
    no_italics = SAMPLE.replace("*Quantum Entanglement*", "Quantum Entanglement")
    with pytest.raises(ValueError, match=r"line \d+: .*italics"):
        parse_briefing(no_italics)


# --- Source resolution and loading ---------------------------------------


def test_resolve_source_matches_headings_with_shared_normaliser() -> None:
    rules_dirs = (config.RULES_DIR, config.RULES_PAX_DIR)
    assert resolve_source(rules_dirs, "F_creuss", "Slipstream") is True
    # F_hacan.md writes the section heading with an en dash: "Auto–Factories (Breakthrough)".
    assert resolve_source(rules_dirs, "F_hacan", "Auto-Factories (Breakthrough)") is True
    assert resolve_source(rules_dirs, "F_creuss", "No Such Ruling") is False
    assert resolve_source(rules_dirs, "F_missing", "Slipstream") is False
    assert resolve_source(rules_dirs, "../F_creuss", "Slipstream") is False


def test_load_briefing_fallback_and_missing(tmp_path: Path) -> None:
    (tmp_path / "ghost.md").write_text(SAMPLE, encoding="utf-8")
    loaded = load_briefing(tmp_path, "ghost", "Ghosts")
    assert loaded is not None
    assert loaded.faction == "ghost"
    assert load_briefing(tmp_path, "arborec", "Arborec") is None

    # A Keleres variant (keleresm) falls back to short_name lower -> keleres.md.
    keleres = SAMPLE.replace("faction: ghost", "faction: keleres").replace(
        "# The Ghosts of Creuss", "# The Council Keleres"
    )
    (tmp_path / "keleres.md").write_text(keleres, encoding="utf-8")
    fallback = load_briefing(tmp_path, "keleresm", "Keleres")
    assert fallback is not None
    assert fallback.faction == "keleres"


def test_load_briefing_rejects_mismatched_file_name(tmp_path: Path) -> None:
    # ghost frontmatter saved as hacan.md must fail the guard.
    (tmp_path / "hacan.md").write_text(SAMPLE, encoding="utf-8")
    with pytest.raises(
        ValueError,
        match=r"hacan\.md: frontmatter faction ghost does not match hacan",
    ):
        load_briefing(tmp_path, "hacan", "Hacan")


# --- Endpoint -------------------------------------------------------------


def test_get_faction_briefing_returns_structured(
    client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(config, "BRIEFING_DIR", tmp_path)
    (tmp_path / "ghost.md").write_text(SAMPLE, encoding="utf-8")
    resp = client.get("/factions/ghost/briefing")
    assert resp.status_code == 200, resp.text
    body: dict[str, Any] = resp.json()
    assert body["faction"] == "ghost"
    assert body["title"] == "The Ghosts of Creuss"
    assert [s["key"] for s in body["sections"]] == [
        "how_you_play",
        "your_edge",
        "rules_to_remember",
        "watch_out",
    ]
    first_rule = body["sections"][2]["items"][0]
    assert first_rule["text"] == "Slipstream ignores the travel ban"
    assert first_rule["source_file"] == "F_creuss"
    assert first_rule["source_heading"] == "Slipstream"


def test_get_faction_briefing_404_for_missing_or_unknown(
    client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(config, "BRIEFING_DIR", tmp_path)
    missing = client.get("/factions/ghost/briefing")
    assert missing.status_code == 404
    assert missing.json()["detail"] == "No briefing for that faction yet."
    unknown = client.get("/factions/not_a_faction/briefing")
    assert unknown.status_code == 404
    assert unknown.json()["detail"] == "No briefing for that faction yet."


def test_get_faction_briefing_keleres_variant_falls_back(
    client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(config, "BRIEFING_DIR", tmp_path)
    keleres = SAMPLE.replace("faction: ghost", "faction: keleres").replace(
        "# The Ghosts of Creuss", "# The Council Keleres"
    )
    (tmp_path / "keleres.md").write_text(keleres, encoding="utf-8")
    resp = client.get("/factions/keleresm/briefing")
    assert resp.status_code == 200, resp.text
    assert resp.json()["faction"] == "keleres"


def test_get_faction_briefing_malformed_file_returns_422(
    client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(config, "BRIEFING_DIR", tmp_path)
    malformed = SAMPLE.split("## Watch out")[0]
    (tmp_path / "ghost.md").write_text(malformed, encoding="utf-8")
    resp = client.get("/factions/ghost/briefing")
    assert resp.status_code == 422, resp.text
    assert re.search(
        r"line \d+: missing section '## Watch out'", resp.json()["detail"]
    )


def test_get_faction_briefing_mismatched_file_returns_422(
    client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(config, "BRIEFING_DIR", tmp_path)
    (tmp_path / "hacan.md").write_text(SAMPLE, encoding="utf-8")
    resp = client.get("/factions/hacan/briefing")
    assert resp.status_code == 422, resp.text
    assert "hacan.md: frontmatter faction ghost does not match hacan" in resp.json()["detail"]


# --- Source guard (runs over the real docs/briefing folder) ---------------


def test_guard_every_real_briefing_parses_and_resolves(
    registry: StaticDataRegistry,
) -> None:
    directory = REPO_ROOT / "docs" / "briefing"
    paths = [
        path for path in sorted(directory.glob("*.md")) if path.name != "README.md"
    ]
    for path in paths:
        _assert_valid_briefing_text(
            path.read_text(encoding="utf-8"), registry, file_stem=path.stem
        )


def test_guard_rejects_wrong_file_name(registry: StaticDataRegistry) -> None:
    with pytest.raises(ValueError, match=r"file name .* does not match frontmatter"):
        _assert_valid_briefing_text(SAMPLE, registry, file_stem="hacan")


def test_guard_rejects_wrong_heading_tag(registry: StaticDataRegistry) -> None:
    bad = SAMPLE.replace("[F_creuss#Slipstream]", "[F_creuss#Not A Ruling]")
    with pytest.raises(ValueError, match="unresolved source tag \\[F_creuss#Not A Ruling\\]"):
        _assert_valid_briefing_text(bad, registry)


def test_guard_rejects_unknown_faction_in_frontmatter(
    registry: StaticDataRegistry,
) -> None:
    bad = SAMPLE.replace("faction: ghost", "faction: not_a_faction")
    with pytest.raises(ValueError, match="unknown faction"):
        _assert_valid_briefing_text(bad, registry)

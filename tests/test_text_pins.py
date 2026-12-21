"""Tests for component text pins (T-0827)."""

from __future__ import annotations

import json
import subprocess
from functools import cache
from pathlib import Path
from typing import Any

import pytest

from src.audit import text_pins
from src.audit.text_pins import (
    catalog_components,
    check,
    component_hash,
    load_pins,
    pin_component,
    section_for,
)
from src.core import variants
from src.core.components import (
    ActionCardDef,
    AgendaDef,
    CategorySpec,
    ComponentCatalog,
    ComponentCategory,
)
from src.core.registry import StaticDataRegistry


class _StubRegistry:
    """A registry-shaped stub around a hand-built catalog."""

    def __init__(self, content_set: str, catalog: ComponentCatalog) -> None:
        self.content_set = content_set
        self.catalog = catalog


def _card(card_id: str, text: str, window: str = "Action") -> ActionCardDef:
    return ActionCardDef(id=card_id, source="base", texts={"text": text}, window=window)


def _catalog(cards: dict[str, ActionCardDef]) -> ComponentCatalog:
    return ComponentCatalog({ComponentCategory.ACTION_CARD: dict(cards)})


def _registry(cards: dict[str, ActionCardDef]) -> _StubRegistry:
    return _StubRegistry(variants.OFFICIAL, _catalog(cards))


def _pins(
    cards: dict[str, ActionCardDef], *, verified: str | None = "baseline-2026-12-20"
) -> dict[str, Any]:
    section: dict[str, Any] = {
        f"action_cards:{card_id}": {
            "hash": component_hash(card),
            "verified": verified,
            "by": "baseline" if verified is not None else None,
        }
        for card_id, card in cards.items()
    }
    return {"_doc": "test", "official": section, "pax": {}}


def test_hash_is_stable_across_key_order_and_whitespace() -> None:
    first = ActionCardDef(
        id="x",
        source="base",
        texts={"text1": "Choose  1 player.\nExhaust a planet.", "text2": "Then draw."},
        window="Action",
    )
    second = ActionCardDef(
        id="x",
        source="base",
        texts={"text2": " Then  draw. ", "text1": "Choose 1 player. Exhaust a planet."},
        window="  Action ",
    )
    assert component_hash(first) == component_hash(second)
    changed = ActionCardDef(
        id="x",
        source="base",
        texts={"text1": "Choose 1 player. Exhaust a planet.", "text2": "Then draw 2."},
        window="Action",
    )
    assert component_hash(first) != component_hash(changed)


def test_changed_text_flips_exactly_that_key_to_text_changed() -> None:
    cards = {"a": _card("a", "First text."), "b": _card("b", "Second text.")}
    pins = _pins(cards)
    assert check(_registry(cards), pins) == []

    edited = dict(cards)
    edited["a"] = _card("a", "Changed text.")
    issues = check(_registry(edited), pins)
    assert [(issue.key, issue.kind) for issue in issues] == [
        ("action_cards:a", "text_changed")
    ]


def test_removed_component_yields_stale_pin() -> None:
    cards = {"a": _card("a", "First text."), "b": _card("b", "Second text.")}
    pins = _pins(cards)
    remaining = {"a": cards["a"]}
    issues = check(_registry(remaining), pins)
    assert [(issue.key, issue.kind) for issue in issues] == [
        ("action_cards:b", "stale_pin")
    ]


def test_missing_pin_and_null_verified_are_unverified() -> None:
    cards = {"a": _card("a", "First text.")}
    pins = _pins(cards, verified=None)
    issues = check(_registry(cards), pins)
    assert [(issue.key, issue.kind) for issue in issues] == [
        ("action_cards:a", "unverified")
    ]
    assert check(_registry(cards), {"_doc": "test", "official": {}, "pax": {}}) == [
        text_pins.PinIssue("action_cards:a", "unverified", "no pin")
    ]


def test_pin_clears_the_issue() -> None:
    cards = {"a": _card("a", "First text.")}
    pins = _pins(cards, verified=None)
    registry = _registry(cards)
    assert [(i.key, i.kind) for i in check(registry, pins)] == [
        ("action_cards:a", "unverified")
    ]

    updated = pin_component(
        pins, "action_cards:a", "T-0827", "2026-12-21", {variants.OFFICIAL: registry}
    )
    assert updated == ["official"]
    assert check(registry, pins) == []
    assert pins["official"]["action_cards:a"] == {
        "hash": component_hash(cards["a"]),
        "verified": "2026-12-21",
        "by": "T-0827",
    }


def test_pin_clears_text_changed_and_ignores_unknown_keys() -> None:
    cards = {"a": _card("a", "First text.")}
    pins = _pins(cards)
    edited = {"a": _card("a", "Changed text.")}
    registry = _registry(edited)
    assert [i.kind for i in check(registry, pins)] == ["text_changed"]

    assert (
        pin_component(
            pins, "action_cards:a", "user", "2026-12-21", {variants.OFFICIAL: registry}
        )
        == ["official"]
    )
    assert check(registry, pins) == []
    assert (
        pin_component(
            pins, "action_cards:missing", "user", "2026-12-21", {variants.OFFICIAL: registry}
        )
        == []
    )


def test_agenda_target_changes_hash() -> None:
    def agenda(target: str) -> AgendaDef:
        return AgendaDef(
            id="absol_covert",
            source="absol",
            texts={"text1": "Same agenda text."},
            target=target,
            raw={"alias": "absol_covert", "target": target},
        )

    assert component_hash(agenda("Elect Player")) != component_hash(agenda("Elect Planet"))


def test_seed_pins_pins_every_component_and_marks_changed_unverified() -> None:
    cards = {"a": _card("a", "First text."), "b": _card("b", "Second text.")}
    registries: dict[str, text_pins.CatalogRegistry] = {variants.OFFICIAL: _registry(cards)}
    pins = text_pins.seed_pins(
        registries, {variants.OFFICIAL: frozenset({"action_cards:a"})}
    )
    assert isinstance(pins["_doc"], str)
    assert pins["official"]["action_cards:a"] == {
        "hash": component_hash(cards["a"]),
        "verified": None,
        "by": None,
    }
    assert pins["official"]["action_cards:b"] == {
        "hash": component_hash(cards["b"]),
        "verified": text_pins.BASELINE_LABEL,
        "by": "baseline",
    }
    assert "pax" not in pins


def _action_spec(directory: Path) -> CategorySpec:
    return CategorySpec(
        ComponentCategory.ACTION_CARD, directory, ActionCardDef, "alias", ("text",), "window"
    )


def _write_asset(path: Path, payload: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload), encoding="utf-8")


def test_changed_component_keys_detects_only_changed_text(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    directory = tmp_path / "assets" / "data" / "action_cards"
    relative = "assets/data/action_cards/test.json"
    old_entries = [
        {
            "alias": "test_changed",
            "name": "Changed",
            "window": "Action",
            "text": "Old text.",
            "source": "base",
        },
        {
            "alias": "test_same",
            "name": "Same",
            "window": "Action",
            "text": "Same text.",
            "source": "base",
        },
    ]
    new_entries = [
        {**old_entries[0], "text": "New text."},
        old_entries[1],
    ]
    _write_asset(tmp_path / relative, new_entries)
    monkeypatch.setattr(text_pins, "ROOT", tmp_path)
    monkeypatch.setattr(
        text_pins, "CATEGORY_SPECS", {ComponentCategory.ACTION_CARD: _action_spec(directory)}
    )

    calls: list[list[str]] = []

    def fake_git(args: list[str]) -> str | None:
        calls.append(args)
        if args[0] == "diff":
            return f"{relative}\n"
        if args[0] == "show":
            return json.dumps(old_entries)
        return None

    monkeypatch.setattr(text_pins, "_git_output", fake_git)
    changed = text_pins.changed_component_keys(
        {variants.OFFICIAL: _live_registry(variants.OFFICIAL)}
    )
    assert changed == {variants.OFFICIAL: frozenset({"action_cards:test_changed"})}
    assert calls[0] == ["diff", "--name-only", "80eb709f", "--", "assets/"]
    assert ["show", f"80eb709f:{relative}"] in calls


def test_changed_component_keys_maps_replacement_to_target_key(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    directory = tmp_path / "assets" / "data" / "action_cards"
    relative = "assets/data/action_cards/black_spectrum.json"
    old_entry = {
        "alias": "bsp_tactical_bombardment",
        "name": "Tactical Bombardment",
        "window": "Action",
        "text": "Old text.",
        "source": "black_spectrum",
    }
    new_entry = {**old_entry, "text": "New text."}
    # Dict-shaped asset file: treated as one entry.
    _write_asset(tmp_path / relative, new_entry)
    monkeypatch.setattr(text_pins, "ROOT", tmp_path)
    monkeypatch.setattr(
        text_pins, "CATEGORY_SPECS", {ComponentCategory.ACTION_CARD: _action_spec(directory)}
    )

    calls: list[list[str]] = []

    def fake_git(args: list[str]) -> str | None:
        calls.append(args)
        if args[0] == "diff":
            return f"{relative}\n"
        if args[0] == "show":
            return json.dumps([old_entry])
        return None

    monkeypatch.setattr(text_pins, "_git_output", fake_git)
    registries = {
        variants.OFFICIAL: _live_registry(variants.OFFICIAL),
        variants.PAX: _live_registry(variants.PAX),
    }
    changed = text_pins.changed_component_keys(registries)
    assert changed[variants.OFFICIAL] == frozenset()
    assert changed[variants.PAX] == frozenset({"action_cards:tactical"})
    assert calls[0] == ["diff", "--name-only", "80eb709f", "--", "assets/"]


def test_changed_component_keys_reports_git_failure(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def failing(args: list[str]) -> str | None:
        return None

    monkeypatch.setattr(text_pins, "_git_output", failing)

    with pytest.raises(RuntimeError, match="git diff"):
        text_pins.changed_component_keys(
            {variants.OFFICIAL: _live_registry(variants.OFFICIAL)}
        )


def test_git_output_returns_none_when_git_cannot_run(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def boom(*args: object, **kwargs: object) -> object:
        raise OSError("git not found")

    monkeypatch.setattr(subprocess, "run", boom)
    assert text_pins._git_output(["status"]) is None


@cache
def _live_registry(content_set: str) -> StaticDataRegistry:
    if content_set == variants.OFFICIAL:
        return StaticDataRegistry()
    return StaticDataRegistry(content_set=content_set)


def test_committed_pins_cover_every_catalog_component_of_both_content_sets() -> None:
    pins = load_pins()
    assert isinstance(pins.get("_doc"), str)
    for content_set in variants.CONTENT_SETS:
        section = pins.get(section_for(content_set))
        assert isinstance(section, dict)
        registry = _live_registry(content_set)
        missing = set(catalog_components(registry)) - set(section)
        assert missing == set()
        kinds = {issue.kind for issue in check(registry, pins)}
        assert kinds <= {"unverified"}


def test_packet_renders_one_component() -> None:
    registries = {
        variants.OFFICIAL: _live_registry(variants.OFFICIAL),
        variants.PAX: _live_registry(variants.PAX),
    }
    packet = text_pins.build_packet("action_cards:sabo1", registries)
    assert packet is not None
    assert "### `action_cards:sabo1`" in packet
    assert "**Text**" in packet
    assert "# Text pin packet - `action_cards:sabo1` - pax-1.1" in packet
    assert text_pins.build_packet("action_cards:no_such_card", registries) is None


def test_seed_refuses_to_overwrite_existing_pins(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    pins_path = tmp_path / "text_pins.json"
    pins_path.write_text(
        json.dumps(
            {
                "_doc": "test",
                "official": {
                    "action_cards:a": {
                        "hash": "h",
                        "verified": "2026-12-21",
                        "by": "T-0001",
                    }
                },
                "pax": {},
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(text_pins, "PINS_PATH", pins_path)
    assert text_pins.main(["--seed"]) == 2
    out = capsys.readouterr().out
    assert "refusing to overwrite" in out
    assert "1 non-baseline verification(s) would be discarded" in out


def test_check_missing_pins_file_exits_2(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(text_pins, "PINS_PATH", tmp_path / "missing.json")
    assert text_pins.main(["--check"]) == 2
    assert "pins file not found" in capsys.readouterr().out


def test_seed_reseeds_baseline_only_file_without_force(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    pins_path = tmp_path / "text_pins.json"
    cards = {"a": _card("a", "First text.")}
    registry = _registry(cards)
    pins_path.write_text(
        json.dumps(
            {
                "_doc": "old",
                "official": {
                    "action_cards:a": {
                        "hash": "old",
                        "verified": text_pins.BASELINE_LABEL,
                        "by": "baseline",
                    }
                },
                "pax": {},
            }
        ),
        encoding="utf-8",
    )

    def fake_registries() -> dict[str, text_pins.CatalogRegistry]:
        return {variants.OFFICIAL: registry}

    def fake_changed(
        registries: dict[str, StaticDataRegistry],
    ) -> dict[str, frozenset[str]]:
        return {variants.OFFICIAL: frozenset()}

    monkeypatch.setattr(text_pins, "PINS_PATH", pins_path)
    monkeypatch.setattr(text_pins, "_registries", fake_registries)
    monkeypatch.setattr(text_pins, "changed_component_keys", fake_changed)
    assert text_pins.main(["--seed"]) == 0
    data = json.loads(pins_path.read_text(encoding="utf-8"))
    assert data["official"]["action_cards:a"] == {
        "hash": component_hash(cards["a"]),
        "verified": text_pins.BASELINE_LABEL,
        "by": "baseline",
    }


def test_cli_rejects_bad_by_and_force_without_seed() -> None:
    with pytest.raises(SystemExit):
        text_pins.main(["--pin", "action_cards:a", "--by", "bogus"])
    with pytest.raises(SystemExit):
        text_pins.main(["--check", "--force"])

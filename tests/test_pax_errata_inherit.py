"""PAX errata inheritance (T-0077): official effect + delta, no PAX behaviour without the flag.

A test-only component (a technology id that is not in the game data) exercises the three
routing cases of ``pax.json.inherit_official``:

1. PAX with the flag - the official hook/effect runs first, the PAX delta second;
2. PAX without the flag - only the PAX version runs (behaviour before T-0077);
3. the official game - only the official version runs, the delta never does.
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from src.core import rules_hooks, variants
from src.core.components import ComponentCategory
from src.core.game_state import GameState, PlayerState
from src.core.registry import StaticDataRegistry
from src.core.rules_hooks import SOURCE_TECHNOLOGY, HookKind, HookSource

POINT = "test.pax_inherit.point"
TECH = "test_pax_inherit_tech"
KEY = f"technologies:{TECH}"
VARIANT = "black_spectrum"


@pytest.fixture(scope="module")
def official() -> StaticDataRegistry:
    return StaticDataRegistry()


@pytest.fixture(scope="module")
def pax() -> StaticDataRegistry:
    return StaticDataRegistry(content_set=variants.PAX)


@pytest.fixture
def bound(official: StaticDataRegistry) -> Iterator[None]:
    """Restores the official registry as the hooks' data source after a test."""
    yield
    rules_hooks.bind_registry(official)


def _state() -> GameState:
    return GameState(players={"p1": PlayerState(player_id="p1", technologies=[TECH])})


def _use(
    monkeypatch: pytest.MonkeyPatch, registry: StaticDataRegistry, *, inherit: bool
) -> None:
    """Makes the fake component a PAX errata on the official component, with/without the flag."""
    monkeypatch.setitem(registry.variant_replaced, KEY, VARIANT)
    monkeypatch.setattr(
        registry,
        "variant_plan",
        replace(
            registry.variant_plan,
            inherit_official=frozenset({KEY}) if inherit else frozenset(),
        ),
    )
    rules_hooks.bind_registry(registry)


def _hook(log: list[str], tag: str, variant: str | None) -> rules_hooks.HookFn:
    def fn(_state: GameState, _player: str, _ctx: Any) -> int:
        log.append(tag)
        return 1 if tag == "official" else -1

    return rules_hooks.register(
        POINT,
        HookSource(SOURCE_TECHNOLOGY, TECH),
        HookKind.MODIFY,
        covers=KEY,
        variant=variant,
    )(fn)


# --- Hooks ------------------------------------------------------------------------------------


def test_pax_flag_keeps_the_official_hook_and_adds_the_delta(
    monkeypatch: pytest.MonkeyPatch, pax: StaticDataRegistry, bound: None
) -> None:
    log: list[str] = []
    with rules_hooks.temporary_hooks():
        _hook(log, "official", None)
        _hook(log, "delta", VARIANT)
        _use(monkeypatch, pax, inherit=True)
        hooks = rules_hooks.hooks_at(POINT, _state(), "p1")
        # Official version first, the delta second (R67.8).
        assert [hook.variant for hook in hooks] == [None, VARIANT]
        assert rules_hooks.modify(POINT, _state(), "p1", 10) == 10  # +1 -1
    assert log == ["official", "delta"]


def test_pax_without_the_flag_runs_only_the_pax_hook(
    monkeypatch: pytest.MonkeyPatch, pax: StaticDataRegistry, bound: None
) -> None:
    log: list[str] = []
    with rules_hooks.temporary_hooks():
        _hook(log, "official", None)
        _hook(log, "delta", VARIANT)
        _use(monkeypatch, pax, inherit=False)
        hooks = rules_hooks.hooks_at(POINT, _state(), "p1")
        assert [hook.variant for hook in hooks] == [VARIANT]
        assert rules_hooks.modify(POINT, _state(), "p1", 10) == 9  # only the delta
    assert log == ["delta"]


def test_official_game_never_runs_the_delta(
    official: StaticDataRegistry, bound: None
) -> None:
    log: list[str] = []
    with rules_hooks.temporary_hooks():
        _hook(log, "official", None)
        _hook(log, "delta", VARIANT)
        rules_hooks.bind_registry(official)
        hooks = rules_hooks.hooks_at(POINT, _state(), "p1")
        assert [hook.variant for hook in hooks] == [None]
        assert rules_hooks.modify(POINT, _state(), "p1", 10) == 11  # only the official hook
    assert log == ["official"]


# --- Effects and inputs -----------------------------------------------------------------------


def _effect(log: list[str], tag: str) -> rules_hooks.EffectFn:
    def fn(_state: GameState, _registry: Any, _player: str, _params: Any) -> None:
        log.append(tag)

    return fn


def test_pax_flag_runs_the_official_effect_then_the_delta(
    monkeypatch: pytest.MonkeyPatch, pax: StaticDataRegistry, bound: None
) -> None:
    log: list[str] = []
    monkeypatch.setitem(rules_hooks._EFFECTS, KEY, _effect(log, "official"))
    monkeypatch.setitem(rules_hooks._VARIANT_EFFECTS, (VARIANT, KEY), _effect(log, "delta"))
    _use(monkeypatch, pax, inherit=True)
    effect = rules_hooks.effect_for(KEY)
    assert effect is not None
    effect(GameState(), pax, "p1", {})
    assert log == ["official", "delta"]


def test_pax_without_the_flag_keeps_the_variant_effect_only(
    monkeypatch: pytest.MonkeyPatch, pax: StaticDataRegistry, bound: None
) -> None:
    log: list[str] = []
    monkeypatch.setitem(rules_hooks._EFFECTS, KEY, _effect(log, "official"))
    monkeypatch.setitem(rules_hooks._VARIANT_EFFECTS, (VARIANT, KEY), _effect(log, "delta"))
    _use(monkeypatch, pax, inherit=False)
    effect = rules_hooks.effect_for(KEY)
    assert effect is not None
    effect(GameState(), pax, "p1", {})
    assert log == ["delta"]


def test_official_game_keeps_the_official_effect_only(
    monkeypatch: pytest.MonkeyPatch, official: StaticDataRegistry, bound: None
) -> None:
    log: list[str] = []
    monkeypatch.setitem(rules_hooks._EFFECTS, KEY, _effect(log, "official"))
    monkeypatch.setitem(rules_hooks._VARIANT_EFFECTS, (VARIANT, KEY), _effect(log, "delta"))
    rules_hooks.bind_registry(official)
    effect = rules_hooks.effect_for(KEY)
    assert effect is not None
    effect(GameState(), official, "p1", {})
    assert log == ["official"]


def test_inheriting_inputs_are_official_then_delta_with_the_delta_winning(
    monkeypatch: pytest.MonkeyPatch, pax: StaticDataRegistry, bound: None
) -> None:
    def official_inputs(_state: GameState, _registry: Any, _player: str) -> list[dict[str, Any]]:
        return [{"key": "planet", "kind": "choice"}, {"key": "amount", "kind": "number"}]

    def delta_inputs(_state: GameState, _registry: Any, _player: str) -> list[dict[str, Any]]:
        return [{"key": "planet", "kind": "multi"}, {"key": "extra", "kind": "choice"}]

    monkeypatch.setitem(rules_hooks._INPUTS, KEY, official_inputs)
    monkeypatch.setitem(rules_hooks._VARIANT_INPUTS, (VARIANT, KEY), delta_inputs)
    _use(monkeypatch, pax, inherit=True)
    inputs = rules_hooks.inputs_for(KEY)
    assert inputs is not None
    merged = inputs(GameState(), pax, "p1")
    assert [entry["key"] for entry in merged] == ["amount", "planet", "extra"]
    assert merged[1] == {"key": "planet", "kind": "multi"}  # the delta replaces the field


# --- Ability (technology used outside an action) ----------------------------------------------


def _ability(log: list[str], tag: str) -> rules_hooks.EffectFn:
    def fn(_state: GameState, _registry: Any, _player: str, _params: Any) -> None:
        log.append(tag)

    return fn


def _inputs(*entries: dict[str, Any]) -> rules_hooks.InputsFn:
    def fn(_state: GameState, _registry: Any, _player: str) -> list[dict[str, Any]]:
        return [dict(entry) for entry in entries]

    return fn


def test_inheriting_ability_runs_official_then_delta_and_merges_forms(
    monkeypatch: pytest.MonkeyPatch, pax: StaticDataRegistry, bound: None
) -> None:
    log: list[str] = []
    monkeypatch.setitem(rules_hooks._ABILITIES, TECH, _ability(log, "official"))
    monkeypatch.setitem(
        rules_hooks._ABILITY_INPUTS, TECH, _inputs({"key": "planet"}, {"key": "amount"})
    )
    monkeypatch.setitem(
        rules_hooks._VARIANT_ABILITIES, (VARIANT, TECH), _ability(log, "delta")
    )
    monkeypatch.setitem(
        rules_hooks._VARIANT_ABILITY_INPUTS,
        (VARIANT, TECH),
        _inputs({"key": "planet", "kind": "multi"}, {"key": "extra"}),
    )
    _use(monkeypatch, pax, inherit=True)
    found = rules_hooks.ability_for(TECH)
    assert found is not None
    ability, inputs = found
    ability(GameState(), pax, "p1", {})
    assert log == ["official", "delta"]
    assert inputs is not None
    merged = inputs(GameState(), pax, "p1")
    assert [entry["key"] for entry in merged] == ["amount", "planet", "extra"]
    assert merged[1] == {"key": "planet", "kind": "multi"}


def test_ability_delta_inputs_without_a_delta_ability_still_reach_the_form(
    monkeypatch: pytest.MonkeyPatch, pax: StaticDataRegistry, bound: None
) -> None:
    log: list[str] = []
    monkeypatch.setitem(rules_hooks._ABILITIES, TECH, _ability(log, "official"))
    monkeypatch.setitem(rules_hooks._ABILITY_INPUTS, TECH, _inputs({"key": "planet"}))
    monkeypatch.setitem(
        rules_hooks._VARIANT_ABILITY_INPUTS, (VARIANT, TECH), _inputs({"key": "extra"})
    )
    _use(monkeypatch, pax, inherit=True)
    found = rules_hooks.ability_for(TECH)
    assert found is not None
    ability, inputs = found
    ability(GameState(), pax, "p1", {})
    assert log == ["official"]
    assert inputs is not None
    assert [entry["key"] for entry in inputs(GameState(), pax, "p1")] == ["planet", "extra"]


def test_official_game_ability_ignores_variant_forms(
    monkeypatch: pytest.MonkeyPatch, official: StaticDataRegistry, bound: None
) -> None:
    log: list[str] = []
    monkeypatch.setitem(rules_hooks._ABILITIES, TECH, _ability(log, "official"))
    monkeypatch.setitem(rules_hooks._ABILITY_INPUTS, TECH, _inputs({"key": "planet"}))
    monkeypatch.setitem(
        rules_hooks._VARIANT_ABILITIES, (VARIANT, TECH), _ability(log, "delta")
    )
    monkeypatch.setitem(
        rules_hooks._VARIANT_ABILITY_INPUTS, (VARIANT, TECH), _inputs({"key": "extra"})
    )
    rules_hooks.bind_registry(official)
    found = rules_hooks.ability_for(TECH)
    assert found is not None
    ability, inputs = found
    ability(GameState(), official, "p1", {})
    assert log == ["official"]
    assert inputs is not None
    assert inputs(GameState(), official, "p1") == [{"key": "planet"}]


# --- The flag needs a delta (R67.8) -----------------------------------------------------------


def test_every_inherited_card_registers_a_delta(pax: StaticDataRegistry, bound: None) -> None:
    rules_hooks.bind_registry(pax)
    for key in sorted(pax.variant_plan.inherit_official):
        assert rules_hooks.variant_delta_registered(key), key


def test_the_inherit_guard_ignores_a_card_without_a_delta(
    monkeypatch: pytest.MonkeyPatch, pax: StaticDataRegistry, bound: None
) -> None:
    _use(monkeypatch, pax, inherit=True)
    assert not rules_hooks.variant_delta_registered(KEY)
    monkeypatch.setitem(rules_hooks._VARIANT_EFFECTS, (VARIANT, KEY), _effect([], "x"))
    assert rules_hooks.variant_delta_registered(KEY)


# --- Manifest ---------------------------------------------------------------------------------


def _raw(inherit: object = None) -> dict[str, object]:
    raw: dict[str, object] = {
        "version": "1.0",
        "shard_copies": {"default": 1, "min": 1, "max": 1},
        "cards": {"action_cards": {"bsp_fake": "black_spectrum"}},
        "replaces": {"action_cards": {"bsp_fake": "fake_official"}},
    }
    if inherit is not None:
        raw["inherit_official"] = inherit
    return raw


def test_manifest_inherit_official_maps_an_entry_to_its_official_key(tmp_path: Path) -> None:
    manifest = variants.parse_pax(
        _raw({"action_cards": ["bsp_fake"]})
    )
    assert manifest.inherit_official[ComponentCategory.ACTION_CARD] == frozenset({"bsp_fake"})
    plan = variants.pax_plan(manifest, data_dir=tmp_path)
    assert plan.inherit_official == frozenset({"action_cards:fake_official"})


def test_only_the_source_that_wins_the_overlay_keeps_the_official_effect(
    tmp_path: Path,
) -> None:
    def plan_for(flagged: list[str]) -> variants.VariantLoadPlan:
        raw = {
            "version": "1.0",
            "shard_copies": {"default": 1, "min": 1, "max": 1},
            "cards": {
                "action_cards": {
                    "absol_fake": "absol",
                    "bsp_fake": "black_spectrum",
                }
            },
            "replaces": {
                "action_cards": {
                    "absol_fake": "fake_official",
                    "bsp_fake": "fake_official",
                }
            },
            "inherit_official": {"action_cards": flagged},
        }
        return variants.pax_plan(variants.parse_pax(raw), data_dir=tmp_path)

    # ``source_order`` sorts sources, so Absol wins this target over Black Spectrum.
    assert plan_for(["absol_fake"]).inherit_official == frozenset(
        {"action_cards:fake_official"}
    )
    assert plan_for(["bsp_fake"]).inherit_official == frozenset()
    assert plan_for(["absol_fake", "bsp_fake"]).inherit_official == frozenset(
        {"action_cards:fake_official"}
    )


def test_inherit_official_defaults_to_off() -> None:
    manifest = variants.parse_pax(_raw())
    assert manifest.inherit_official == {}
    real = variants.pax_manifest()
    # Three inherit_official cards today: Covert Legislation keeps the official hidden draw and
    # adds the PAX Emergency Session clause (T-0191); Metali Void Armaments keeps its official
    # ANTI-FIGHTER BARRAGE and adds the round-start barrage (T-0241); Metali Void Shielding keeps
    # its official SUSTAIN DAMAGE grant and adds the purge clause (T-0242).
    assert real is not None
    assert real.inherit_official == {
        ComponentCategory.AGENDA: frozenset({"absol_covert"}),
        ComponentCategory.RELIC: frozenset(
            {"bsp_metalivoidarmaments", "bsp_metalivoidshielding"}
        ),
    }
    assert StaticDataRegistry().variant_plan.inherit_official == frozenset()


def test_inherit_official_refuses_a_card_outside_the_pax_list() -> None:
    with pytest.raises(variants.VariantConfigError, match="outside cards.action_cards"):
        variants.parse_pax(_raw({"action_cards": ["not_in_pax"]}))


def test_inherit_official_requires_a_list_of_ids_per_category() -> None:
    with pytest.raises(variants.VariantConfigError, match="list of card ids"):
        variants.parse_pax(_raw({"action_cards": "bsp_fake"}))
    with pytest.raises(variants.VariantConfigError, match="does not apply to decks"):
        variants.parse_pax(_raw({"decks": ["bsp_fake"]}))

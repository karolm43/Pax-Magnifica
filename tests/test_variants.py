"""Content sets (``assets/config/pax.json``, ``core/variants.py``).

The overlay machinery reused from the removed variant modules: in-place errata (official id,
new content), new components under their own ids, explicit PAX decks, and the exact card list
filter. The official set must stay byte-for-byte the plain catalog.
"""

from __future__ import annotations

from collections.abc import Iterator
from typing import cast

import pytest
from fastapi.testclient import TestClient

from src.api.app import create_app
from src.core import fracture, rules_hooks, variants
from src.core.components import ComponentCategory
from src.core.event_store import EventStore
from src.core.game_state import GameState
from src.core.registry import StaticDataRegistry
from src.core.rules_hooks import SOURCE_RELIC, SOURCE_TECHNOLOGY, Hook, HookKind, HookSource


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    return StaticDataRegistry()


@pytest.fixture(scope="module")
def pax() -> StaticDataRegistry:
    return StaticDataRegistry(content_set=variants.PAX)


@pytest.fixture
def bound(registry: StaticDataRegistry) -> Iterator[None]:
    """Restores the official registry as the hooks' data source after a test."""
    yield
    rules_hooks.bind_registry(registry)


# --- Manifest ---------------------------------------------------------------------------------


def test_manifest_carries_the_pax_card_list() -> None:
    manifest = variants.pax_manifest()
    assert manifest is not None
    assert manifest.version == "1.1"
    copies = manifest.shard_copies
    assert (copies.min, copies.default, copies.max) == (1, 3, 3)
    assert "bsp_st" in manifest.cards[ComponentCategory.TECHNOLOGY]
    assert manifest.cards[ComponentCategory.TECHNOLOGY]["bsp_st"] == "black_spectrum"
    assert manifest.replaces[ComponentCategory.ACTION_CARD]["bsp_bribery"] == "bribery"
    assert len(manifest.decks["agenda"]) == 60
    assert len(manifest.decks["relic"]) == 28
    assert manifest.repeat_relic == "shard"
    assert manifest.badges == {
        "absol": "PAX",
        "black_spectrum": "PAX",
        "sigma": "PAX",
        "uncharted_space": "PAX",
    }


SHARD_OK = {"default": 3, "min": 1, "max": 3}


@pytest.mark.parametrize(
    ("raw", "message"),
    [
        ({}, "version"),
        ({"version": "1.0", "shard_copies": SHARD_OK, "cards": {"nope": {}}},
         "unknown category"),
        ({"version": "1.0", "shard_copies": SHARD_OK, "decks": {"tech": []}},
         "unknown deck type"),
        ({"version": "1.0", "shard_copies": SHARD_OK, "decks": {"relic": "x"}},
         "list of ids"),
        ({"version": "1.0", "cards": [], "shard_copies": {"default": 4, "min": 1, "max": 3}},
         "shard_copies"),
        ({"version": "1.0", "cards": {}, "shard_copies": SHARD_OK,
          "decks": {"relic": []}}, "repeat_relic"),
    ],
)
def test_manifest_validation(raw: object, message: str) -> None:
    with pytest.raises(variants.VariantConfigError, match=message):
        manifest = variants.parse_pax(raw)
        variants.pax_plan(manifest)


# --- Overlay (pure) ---------------------------------------------------------------------------


def _plan(*modules: dict[str, object]) -> variants.VariantLoadPlan:
    del modules
    return variants.VariantLoadPlan()


def test_overlay_keeps_official_id_and_remaps_references() -> None:
    plan = variants.VariantLoadPlan(
        replacements={ComponentCategory.UNIT: frozenset({"fan"})},
        adds={ComponentCategory.UNIT: frozenset({"fan"})},
        id_map={"fan_inf2": "inf2"},
    )
    entries = [
        (0, {"id": "infantry2", "source": "base", "cost": 1, "imageURL": "old.png"}),
        (1, {"id": "fan_infantry2", "source": "fan", "homebrewReplacesID": "infantry2",
             "cost": 0.5, "requiredTechId": "fan_inf2"}),
        (2, {"id": "fan_new", "source": "fan", "requiredTechId": "fan_inf2"}),
        (3, {"id": "other", "source": "elsewhere"}),
    ]
    replaced: dict[str, str] = {}
    emitted: dict[str, object] = {}
    out = dict(
        (origin, entry)
        for origin, entry in plan.overlay(
            ComponentCategory.UNIT, entries, {"base"}, replaced, emitted  # type: ignore[arg-type]
        )
    )
    assert out[0]["id"] == "infantry2" and out[0]["source"] == "base"
    assert out[0]["cost"] == 0.5 and out[0]["requiredTechId"] == "inf2"
    assert "imageURL" not in out[0]  # obrazek pokazywałby stary tekst
    assert out[0][variants.VARIANT_ID_FIELD] == "fan_infantry2"
    assert out[2]["requiredTechId"] == "inf2"  # nowy komponent też przemapowany
    assert 1 not in out and 3 in out
    assert replaced == {"units:infantry2": "fan"}
    assert set(emitted) == {"units:infantry2", "units:fan_new"}


def test_earlier_source_wins_when_two_patch_the_same_component() -> None:
    plan = variants.VariantLoadPlan(
        replacements={ComponentCategory.RELIC: frozenset({"a", "b"})},
        source_order=("b", "a"),
    )
    entries = [
        (0, {"alias": "codex", "source": "base", "text": "official"}),
        (1, {"alias": "a_codex", "source": "a", "homebrewReplacesID": "codex", "text": "A"}),
        (2, {"alias": "b_codex", "source": "b", "homebrewReplacesID": "codex", "text": "B"}),
    ]
    out = [e for _, e in plan.overlay(ComponentCategory.RELIC, entries, {"base"})]
    assert [e["text"] for e in out] == ["B"]


def test_selected_list_filters_out_unlisted_entries() -> None:
    plan = variants.VariantLoadPlan(
        adds={ComponentCategory.TECHNOLOGY: frozenset({"fan"})},
        replacements={ComponentCategory.TECHNOLOGY: frozenset({"fan"})},
        selected={ComponentCategory.TECHNOLOGY: frozenset({"fan_wanted", "fan_patch"})},
    )
    entries = [
        (0, {"alias": "st", "source": "base", "text": "official"}),
        (1, {"alias": "fan_patch", "source": "fan", "homebrewReplacesID": "st", "text": "new"}),
        (2, {"alias": "fan_unwanted", "source": "fan", "text": "no"}),
        (3, {"alias": "fan_wanted", "source": "fan", "text": "yes"}),
    ]
    out = {
        entry["alias"]: entry
        for _, entry in plan.overlay(ComponentCategory.TECHNOLOGY, entries, {"base"})
    }
    assert set(out) == {"st", "fan_wanted"}
    assert out["st"]["text"] == "new"


def test_explicit_replacement_target_for_data_without_homebrew_id() -> None:
    plan = variants.VariantLoadPlan(
        replacements={ComponentCategory.ACTION_CARD: frozenset({"fan"})},
        replaces={ComponentCategory.ACTION_CARD: {"fan_bribery": "bribery"}},
    )
    entries = [
        (0, {"alias": "bribery", "source": "base", "text": "official"}),
        (1, {"alias": "fan_bribery", "source": "fan", "text": "fan"}),
    ]
    replaced: dict[str, str] = {}
    out = [
        e for _, e in plan.overlay(
            ComponentCategory.ACTION_CARD, entries, {"base"}, replaced
        )
    ]
    assert len(out) == 1 and out[0]["alias"] == "bribery" and out[0]["text"] == "fan"
    assert replaced == {"action_cards:bribery": "fan"}


def test_empty_plan_is_the_official_set() -> None:
    plan = _plan()
    assert not plan.sources_for(ComponentCategory.TECHNOLOGY)
    assert not plan.deck_cards


# --- Registry with a content set ----------------------------------------------------------------


def test_official_registry_has_no_pax_data(registry: StaticDataRegistry) -> None:
    assert registry.content_set == variants.OFFICIAL
    assert registry.variant_replaced == {} and registry.variant_entries == {}
    fan = variants.variant_sources()
    for category in (
        ComponentCategory.AGENDA,
        ComponentCategory.RELIC,
        ComponentCategory.ACTION_CARD,
        ComponentCategory.TECHNOLOGY,
    ):
        assert not [
            c for c in registry.catalog.all(category).values() if c.source in fan
        ]


def test_pax_registry_overlays_the_card_list(pax: StaticDataRegistry) -> None:
    assert pax.content_set == variants.PAX
    # Technology: the official id keeps the Black Spectrum text.
    assert pax.technologies["st"].text != StaticDataRegistry().technologies["st"].text
    assert pax.variant_replaced["technologies:st"] == "black_spectrum"
    # A namesake Absol agenda is errata in place; an Absol-only agenda keeps its own id;
    # an unselected BSP agenda does not enter.
    assert pax.catalog.get(ComponentCategory.AGENDA, "conscription") is not None
    assert pax.variant_replaced["agendas:conscription"] == "absol"
    assert pax.catalog.get(ComponentCategory.AGENDA, "absol_emergency1") is not None
    assert pax.catalog.get(ComponentCategory.AGENDA, "bsp_total_war") is None
    # Discordant Stars options and Special Session stay out of PAX.
    assert pax.catalog.get(ComponentCategory.TECHNOLOGY, "bsp_dsceldsd") is None
    assert pax.catalog.get(ComponentCategory.ACTION_CARD, "bsp_special_session") is None
    # The whole card list resolves: explicit decks exist and reference loaded cards.
    variants.check_decks(pax)
    state = GameState()
    assert len(variants.game_deck_ids(pax, "agenda")) == 60
    assert len(variants.game_deck_ids(pax, "relic", state.decks.pax_shard_copies)) == 30


# --- UI payload ---------------------------------------------------------------------------------


def test_ui_payload_keeps_the_relic_deck_slots(pax: StaticDataRegistry) -> None:
    """T-0208: the Components library counts the Shard copies from the deck slots.

    The PAX relic deck holds ONE explicit Shard plus ``repeat_relic`` copies; the payload
    must carry every slot (the frontend shows "xN"), while the game deck stays 30 cards
    (T-0246 added The Forgotten).
    """
    decks = cast(dict[str, list[str]], variants.ui_payload(pax)["decks"])
    relic = decks["relic"]
    assert len(relic) == 30
    assert relic.count("shard") == 3
    assert len(set(relic)) == 28  # every slot is a real card, repeats only Shard
    assert "sigma_forgotten" in relic  # T-0246: the Sigma relic is a PAX deck card


def test_ui_payload_shard_copies_are_individual_tiles(pax: StaticDataRegistry) -> None:
    """T-0243: display-only copy ids, one per Shard slot (the game deck keeps ``shard``)."""
    payload = variants.ui_payload(pax)
    copies = cast(dict[str, list[str]], payload["relic_copies"])
    assert copies == {
        "shard": [
            "absol_shardofthethrone1",
            "absol_shardofthethrone2",
            "absol_shardofthethrone3",
        ]
    }


def test_ui_payload_shard_copies_follow_the_game_setting(pax: StaticDataRegistry) -> None:
    """A game created with one Shard advertises one copy id, not the manifest default."""
    payload = variants.ui_payload(pax, shard_copies=1)
    decks = cast(dict[str, list[str]], payload["decks"])
    assert decks["relic"].count("shard") == 1
    assert payload["relic_copies"] == {"shard": ["absol_shardofthethrone1"]}


def test_variant_data_route_uses_the_games_shard_copies() -> None:
    """The game-scoped route sizes the relic deck/copy slots from the game's setting."""
    client = TestClient(
        create_app(registry=StaticDataRegistry(), store=EventStore(":memory:"))
    )
    players = [
        {"faction_id": "sol"},
        {"faction_id": "hacan"},
        {"faction_id": "xxcha"},
    ]
    response = client.post(
        "/game/new",
        json={"players": players, "pax": True, "pax_shard_copies": 1},
    )
    assert response.status_code == 200, response.text

    payload = client.get("/api/public/game/g/variant-data").json()
    decks = cast(dict[str, list[str]], payload["decks"])
    assert decks["relic"].count("shard") == 1
    assert payload["relic_copies"] == {"shard": ["absol_shardofthethrone1"]}


def test_ui_payload_official_has_no_variant_decks(registry: StaticDataRegistry) -> None:
    """An official game advertises no variant deck, so the library is unchanged."""
    payload = variants.ui_payload(registry)
    assert payload["decks"] == {}
    assert "relic_copies" not in payload


# --- Rule parameters (setup Fracture) ---------------------------------------------------------


def test_rule_values_default_without_overrides(registry: StaticDataRegistry) -> None:
    assert fracture.roll_success(registry) == frozenset({1, 10})
    custom = StaticDataRegistry(content_set=variants.PAX)
    custom.variant_rules[fracture.RULE_ROLL_SUCCESS] = [1, 2, 10]
    custom.variant_rules[fracture.RULE_NEUTRAL_SETUP] = {"fracture1": {"space": {"cruiser": 1}}}
    assert fracture.roll_success(custom) == frozenset({1, 2, 10})
    assert fracture.neutral_setup(custom) == {"fracture1": {"space": {"cruiser": 1}}}


# --- Mechanika: hooki wersji komponentu -------------------------------------------------------


def _hook(source: HookSource, covers: str | None, variant: str | None) -> Hook:
    return Hook(
        "point", source, HookKind.MODIFY, lambda *_: 0, 0, covers, variant=variant
    )


def test_hook_routing_follows_component_version(
    registry: StaticDataRegistry, pax: StaticDataRegistry, bound: None
) -> None:
    official = _hook(HookSource(SOURCE_TECHNOLOGY, "st"), None, None)
    fan = _hook(HookSource(SOURCE_TECHNOLOGY, "st"), None, "black_spectrum")
    other = _hook(HookSource(SOURCE_RELIC, "neuraloop"), "relics:neuraloop", None)
    rules_hooks.bind_registry(registry)
    assert rules_hooks.variant_active(official) and not rules_hooks.variant_active(fan)
    rules_hooks.bind_registry(pax)
    assert not rules_hooks.variant_active(official) and rules_hooks.variant_active(fan)
    assert rules_hooks.variant_active(other)  # komponent bez erraty - oficjalny hook działa


def test_effects_route_to_variant_version(
    pax: StaticDataRegistry, bound: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    key = "technologies:st"
    official, fan = object(), object()
    monkeypatch.setitem(rules_hooks._EFFECTS, key, official)
    rules_hooks.bind_registry(pax)
    assert rules_hooks.effect_for(key) is None  # brak hooka wariantu = ręczna ewidencja
    monkeypatch.setitem(rules_hooks._VARIANT_EFFECTS, ("black_spectrum", key), fan)
    assert rules_hooks.effect_for(key) is fan


def test_legacy_module_selection_maps_to_pax_or_official() -> None:
    assert variants.resolve_new_game(None) == ([], "standard")
    assert variants.resolve_new_game(["absol_agendas"]) == ([variants.PAX], "standard")
    with pytest.raises(variants.VariantConfigError, match="Unknown content set"):
        variants.validate_content_set("bsp_cards")

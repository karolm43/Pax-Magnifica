"""PAX 1.0 content set: the manifest, the game registry, decks and the API contract.

Acceptance criteria of T-0075: the official game is unchanged, every id of ``pax.json``
resolves, PAX has its own relic deck with 1-3 Shard copies, the Absol Political Secret wins,
one card of every category shows its chosen version, and legacy variant saves are refused.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from src.api.app import create_app
from src.api.schemas.setup import NewGameRequest
from src.core import rules_hooks, variants
from src.core.components import CATEGORY_SPECS, ComponentCategory
from src.core.exploration import deck_card_ids as explore_deck_ids
from src.core.game_state import GameState
from src.core.objectives import deck_card_ids
from src.core.registry import StaticDataRegistry
from src.core.save_migrations import load_state

DATA_DIR = Path("assets/data")
SNAPSHOT = Path(__file__).with_name("pax_official_decks.json")
LEGACY_TABLES = {
    ComponentCategory.TECHNOLOGY: "technologies",
    ComponentCategory.UNIT: "units",
    ComponentCategory.LEADER: "leaders",
    ComponentCategory.BREAKTHROUGH: "breakthroughs",
    # Map content (R67 67.15): the DS tiles and their planets live in the registry
    # tables, not in the component catalog (assets/systems, assets/planets).
    ComponentCategory.PLANET: "planets",
    ComponentCategory.SYSTEM: "systems",
}
DECK_TYPES = (
    "agenda",
    "action_card",
    "relic",
    "secret_objective",
    "public_stage_1_objective",
    "public_stage_2_objective",
)


def _pax() -> StaticDataRegistry:
    return StaticDataRegistry(content_set=variants.PAX)


def _raw_entry(category: ComponentCategory, entry_id: str, source: str) -> dict[str, object]:
    """The raw asset entry of a PAX card (its own id and source)."""
    # Catalog cards live in assets/data/<category>/; map tiles and planets (R67 67.15)
    # live in assets/<category>/ instead.
    directories = (DATA_DIR / category.value, Path("assets") / category.value)
    for directory in directories:
        for path in sorted(directory.glob("*.json")):
            raw = json.loads(path.read_text(encoding="utf-8"))
            for entry in raw if isinstance(raw, list) else [raw]:
                if not isinstance(entry, dict):
                    continue
                own = entry.get("alias") or entry.get("id")
                if own == entry_id and entry.get("source") == source:
                    return entry
    raise AssertionError(f"Missing asset entry {category.value}/{entry_id} ({source}).")


def _table(registry: StaticDataRegistry, category: ComponentCategory) -> Mapping[str, Any]:
    legacy = LEGACY_TABLES.get(category)
    if legacy is not None:
        return getattr(registry, legacy)  # type: ignore[no-any-return]
    return registry.catalog.all(category)


# --- The official game is unchanged ------------------------------------------------------------


def test_official_set_has_no_pax_data() -> None:
    registry = StaticDataRegistry()
    assert registry.content_set == variants.OFFICIAL
    assert registry.variant_replaced == {} and registry.variant_entries == {}
    fan = {"absol", "black_spectrum", "sigma"}
    for category in CATEGORY_SPECS:
        assert not [c for c in registry.catalog.all(category).values() if c.source in fan]
    for name in LEGACY_TABLES.values():
        assert not [c for c in getattr(registry, name).values() if c.source in fan]


def test_official_decks_match_the_pre_change_snapshot() -> None:
    registry = StaticDataRegistry()
    state = GameState()
    snapshot = json.loads(SNAPSHOT.read_text(encoding="utf-8"))
    for deck_type in DECK_TYPES:
        assert deck_card_ids(registry, deck_type, state) == snapshot[deck_type], deck_type
    for trait in ("cultural", "hazardous", "industrial", "frontier"):
        assert explore_deck_ids(registry, trait, state) == snapshot[f"explore:{trait}"], trait


# --- PAX: every manifest id resolves -----------------------------------------------------------


def test_every_pax_id_resolves_to_a_loaded_component() -> None:
    manifest = variants.pax_manifest()
    assert manifest is not None
    registry = _pax()
    plan = registry.variant_plan
    for category, cards in manifest.cards.items():
        table = _table(registry, category)
        for entry_id, source in cards.items():
            raw = _raw_entry(category, entry_id, source)
            target = plan.target(category, raw)
            if target is None:
                assert entry_id in table, f"{category.value}:{entry_id} missing"
            else:
                assert target in table, f"{category.value}:{entry_id} -> {target} missing"
                assert registry.variant_replaced[f"{category.value}:{target}"] == source
    # Explicit decks reference loaded cards.
    variants.check_decks(registry)


def test_one_card_of_every_category_shows_the_chosen_version() -> None:
    pax = _pax()
    official = StaticDataRegistry()
    # Legacy categories (registry dicts).
    assert "home systems" in (pax.technologies["st"].text or "")
    assert pax.technologies["st"].text != official.technologies["st"].text
    assert "5 more" in (pax.units["spacedock2"].ability or "")
    assert pax.leaders["yinhero"].ability_text != official.leaders["yinhero"].ability_text
    assert pax.breakthroughs["obsidianbt"].name == "The Reaping"
    # Catalog categories.
    note = pax.catalog.get(ComponentCategory.PROMISSORY_NOTE, "<color>_ps")
    assert note is not None and note.name == "Political Secret"
    relic = pax.catalog.get(ComponentCategory.RELIC, "shard")
    assert relic is not None and "2 additional votes" in (relic.texts.get("text") or "")
    action = pax.catalog.get(ComponentCategory.ACTION_CARD, "bribery")
    assert action is not None and "add 2 additional votes" in (action.texts.get("text") or "")
    explore = pax.catalog.get(ComponentCategory.EXPLORATION, "frln1")
    assert explore is not None and "cost reduced by 1" in (explore.texts.get("text") or "")
    public = pax.catalog.get(ComponentCategory.PUBLIC_OBJECTIVE, "become_legend")
    assert public is not None and "5 non-home systems" in (public.texts.get("text") or "")
    secret = pax.catalog.get(ComponentCategory.SECRET_OBJECTIVE, "ans")
    assert secret is not None and "technology specialty" in (secret.texts.get("text") or "")
    generic = pax.catalog.get(ComponentCategory.GENERIC_CARD, "seethe")
    assert generic is not None and "puppeted player" in (generic.texts.get("text") or "")
    # Agenda: namesakes are in-place errata (official id), the 7 new ones keep Absol ids.
    assert pax.catalog.get(ComponentCategory.AGENDA, "conscription") is not None
    assert pax.variant_replaced["agendas:conscription"] == "absol"
    assert pax.catalog.get(ComponentCategory.AGENDA, "absol_emergency1") is not None


# --- Shard of the Throne copies ----------------------------------------------------------------


def test_relic_deck_size_follows_shard_copies() -> None:
    pax = _pax()
    manifest = variants.pax_manifest()
    assert manifest is not None and manifest.repeat_relic is not None
    repeat = manifest.repeat_relic
    for copies, size in ((1, 28), (2, 29), (3, 30)):
        state = GameState()
        state.decks.content_set = variants.PAX
        state.decks.pax_shard_copies = copies
        ids = deck_card_ids(pax, "relic", state)
        assert len(ids) == size
        assert ids.count(repeat) == copies


def test_shard_copies_1_and_3_through_the_api() -> None:
    app = create_app(registry=StaticDataRegistry())
    client = TestClient(app)
    players = [{"faction_id": "sol"}, {"faction_id": "hacan"}, {"faction_id": "xxcha"}]
    for copies, size in ((1, 28), (3, 30)):
        response = client.post(
            "/game/new",
            json={"players": players, "pax": True, "pax_shard_copies": copies},
        )
        assert response.status_code == 200, response.text
        ctx = app.state.ctx
        state = ctx.service.current_state()
        assert state.decks.content_set == variants.PAX
        assert state.decks.pax_shard_copies == copies
        assert ctx.registry.content_set == variants.PAX
        manifest = variants.pax_manifest()
        assert manifest is not None and manifest.repeat_relic is not None
        ids = deck_card_ids(ctx.registry, "relic", state)
        assert len(ids) == size and ids.count(manifest.repeat_relic) == copies


@pytest.mark.parametrize("copies", [0, 4])
def test_invalid_shard_copies_are_rejected_by_the_api(copies: int) -> None:
    app = create_app(registry=StaticDataRegistry())
    client = TestClient(app)
    response = client.post(
        "/game/new",
        json={
            "players": [{"faction_id": "sol"}, {"faction_id": "hacan"}],
            "pax": True,
            "pax_shard_copies": copies,
        },
    )
    assert response.status_code == 422


# --- API: one switch, no module list -----------------------------------------------------------


def test_pax_switch_creates_pax_content() -> None:
    app = create_app(registry=StaticDataRegistry())
    client = TestClient(app)
    players = [{"faction_id": "sol"}, {"faction_id": "hacan"}, {"faction_id": "xxcha"}]
    response = client.post("/game/new", json={"players": players, "pax": True})
    assert response.status_code == 200, response.text
    state = app.state.ctx.service.current_state()
    assert state.decks.content_set == variants.PAX
    assert app.state.ctx.registry.content_set == variants.PAX
    assert "home systems" in (app.state.ctx.registry.technologies["st"].text or "")


def test_official_switch_keeps_the_official_content() -> None:
    app = create_app(registry=StaticDataRegistry())
    client = TestClient(app)
    players = [{"faction_id": "sol"}, {"faction_id": "hacan"}, {"faction_id": "xxcha"}]
    response = client.post("/game/new", json={"players": players})
    assert response.status_code == 200, response.text
    state = app.state.ctx.service.current_state()
    assert state.decks.content_set == "official"
    assert state.decks.pax_shard_copies is None  # no PAX-only value in an official game
    assert app.state.ctx.registry.variant_replaced == {}


def test_variant_data_badges_only_in_pax() -> None:
    app = create_app(registry=StaticDataRegistry())
    client = TestClient(app)
    official = client.get("/api/public/game/test/variant-data").json()
    assert official["badges"] == {} and official["variants"] == []
    assert official["entries"] == {}
    response = client.post(
        "/game/new",
        json={
            "players": [{"faction_id": "sol"}, {"faction_id": "hacan"}],
            "pax": True,
        },
    )
    assert response.status_code == 200, response.text
    pax = client.get("/api/public/game/test/variant-data").json()
    assert pax["badges"] == {
        "absol": "PAX",
        "black_spectrum": "PAX",
        "sigma": "PAX",
        "uncharted_space": "PAX",
    }
    assert pax["variants"] == [variants.PAX]
    assert pax["entries"]


def test_variant_data_by_content_set_without_a_pax_game() -> None:
    """T-0181: PAX texts reach the UI while no PAX game exists (the game in memory is official)."""
    app = create_app(registry=StaticDataRegistry())
    client = TestClient(app)
    # The default game is official: the content-set route must not need a PAX game.
    response = client.get(f"/api/public/variant-data/{variants.PAX}")
    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["variants"] == [variants.PAX]
    assert payload["badges"] == {
        "absol": "PAX",
        "black_spectrum": "PAX",
        "sigma": "PAX",
        "uncharted_space": "PAX",
    }
    assert payload["entries"]
    statuses = {
        entry["pax_status"]
        for by_id in payload["entries"].values()
        for entry in by_id.values()
    }
    assert statuses
    assert statuses <= {
        variants.PAX_STATUS_CODED,
        variants.PAX_STATUS_PARTIAL,
        variants.PAX_STATUS_INHERITS_OFFICIAL,
        variants.PAX_STATUS_TEXT_ONLY,
    }

    # The official set has no variant entries at all.
    official = client.get("/api/public/variant-data/official")
    assert official.status_code == 200
    assert official.json() == {"variants": [], "badges": {}, "entries": {}, "decks": {}}

    # The game-scoped route still answers for the game's own (official) content set.
    scoped = client.get("/api/public/game/test/variant-data").json()
    assert scoped["variants"] == [] and scoped["entries"] == {}

    # A PAX game gets exactly the payload the game-less route served.
    created = client.post(
        "/game/new", json={"players": [{"faction_id": "sol"}, {"faction_id": "hacan"}], "pax": True}
    )
    assert created.status_code == 200, created.text
    assert client.get("/api/public/game/test/variant-data").json() == payload


def test_variant_data_by_content_set_keeps_the_game_registry() -> None:
    """The game-less route must not rebind the current game's registry (T-0181)."""
    app = create_app(registry=StaticDataRegistry())
    client = TestClient(app)
    created = client.post(
        "/game/new", json={"players": [{"faction_id": "sol"}, {"faction_id": "hacan"}]}
    )
    assert created.status_code == 200, created.text
    game_registry = app.state.ctx.registry
    assert game_registry.content_set == variants.OFFICIAL
    assert rules_hooks.bound_registry() is game_registry

    assert client.get(f"/api/public/variant-data/{variants.PAX}").status_code == 200

    # Building/serving the PAX payload leaves the bound registry of the running game alone.
    assert rules_hooks.bound_registry() is game_registry
    assert app.state.ctx.registry.content_set == variants.OFFICIAL
    scoped = client.get("/api/public/game/test/variant-data").json()
    assert scoped["variants"] == [] and scoped["entries"] == {}


def test_variant_data_unknown_content_set_is_rejected() -> None:
    app = create_app(registry=StaticDataRegistry())
    client = TestClient(app)
    response = client.get("/api/public/variant-data/pax-9.9")
    assert response.status_code == 422


# --- Manifest values are the single source -----------------------------------------------------


def test_content_set_id_is_derived_from_the_version() -> None:
    manifest = variants.pax_manifest()
    assert manifest is not None
    assert manifest.content_set == variants.content_set_id(manifest.version) == variants.PAX
    assert variants.validate_content_set(variants.PAX) == variants.PAX
    with pytest.raises(variants.VariantConfigError, match="Unknown content set"):
        variants.validate_content_set("pax-9.9")


def test_manifest_is_the_shard_copy_source() -> None:
    manifest = variants.pax_manifest()
    assert manifest is not None
    copies = manifest.shard_copies
    assert (copies.min, copies.default, copies.max) == (1, 3, 3)
    assert NewGameRequest().pax_shard_copies is None  # None = manifest default
    assert variants.validate_shard_copies(None) == copies.default
    for value in (copies.min - 1, copies.max + 1):
        with pytest.raises(variants.VariantConfigError, match="Shard of the Throne copies"):
            variants.validate_shard_copies(value)


def test_removed_variants_input_is_rejected() -> None:
    app = create_app(registry=StaticDataRegistry())
    client = TestClient(app)
    response = client.post(
        "/game/new",
        json={
            "players": [{"faction_id": "sol"}, {"faction_id": "hacan"}],
            "variants": ["bsp_cards"],
        },
    )
    assert response.status_code == 422


# --- Legacy saves ------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "decks",
    [
        {"variants": ["bsp_cards"]},
        {"agenda_variant": "absol"},
    ],
)
def test_legacy_variant_save_is_refused(decks: dict[str, object]) -> None:
    raw = GameState().model_dump(mode="json")
    raw["decks"].update(decks)
    with pytest.raises(ValueError, match="removed game variant"):
        load_state(json.dumps(raw), None)

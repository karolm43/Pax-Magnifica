"""API przeglądarki Zasad: `?content_set=` wybiera zrzut albo rulingi PAX (T-0188).

Temat PAX jest czytany dopiero w grze PAX 1.0; gra oficjalna dostaje zrzut bez zmian.
"""

from __future__ import annotations

from typing import cast

import pytest
from fastapi.testclient import TestClient

from src import config
from src.api.app import create_app
from src.core.event_store import EventStore
from src.core.registry import StaticDataRegistry
from tests.setup_helpers import ApiClientFactory


@pytest.fixture
def client(api_client: ApiClientFactory, registry: StaticDataRegistry) -> TestClient:
    """Klient testowy z osobnym magazynem w pamięci na każdy test."""
    app = create_app(registry=registry, store=EventStore(":memory:"))
    return api_client(app)


def _topic(client: TestClient, slug: str, **params: str) -> dict[str, object]:
    response = client.get(f"/rules/{slug}", params=params)
    assert response.status_code == 200, response.text
    body: dict[str, object] = response.json()
    return body


# --- Index ---------------------------------------------------------------


def test_index_without_content_set_is_the_dump(client: TestClient) -> None:
    slugs = {
        entry["slug"]
        for group in client.get("/rules").json()["groups"]
        for entry in group["entries"]
    }

    assert "C_relics" in slugs
    assert "R_absol_rules" not in slugs


def test_index_in_a_pax_game_lists_pax_only_topics(client: TestClient) -> None:
    response = client.get("/rules", params={"content_set": "pax-1.0"})
    assert response.status_code == 200, response.text

    slugs = {entry["slug"] for group in response.json()["groups"] for entry in group["entries"]}
    assert "R_absol_rules" in slugs


# --- Topic ---------------------------------------------------------------


def test_topic_without_content_set_is_the_dump(client: TestClient) -> None:
    body = _topic(client, "C_relics")

    assert body["markdown"] == (config.RULES_DIR / "C_relics.md").read_text(encoding="utf-8")
    assert body["pax_headings"] == []
    assert body["title"] == "Relics"


def test_topic_in_a_pax_game_merges_the_pax_rulings(client: TestClient) -> None:
    body = _topic(client, "C_relics", content_set="pax-1.0")
    markdown = str(body["markdown"])

    assert "## Luxarch Treatise" in markdown
    assert "## Dominus Orb" in markdown
    assert "src:" not in markdown
    assert "[A]" not in markdown

    marks = {
        str(mark["heading"]): mark
        for mark in cast(list[dict[str, object]], body["pax_headings"])
    }
    assert marks["Dominus Orb"]["category"] == "relics"
    assert marks["Dominus Orb"]["id"] == "absol_dominusorb"
    # A card PAX did not change keeps the dump's own section, unmarked (2026-12-07).
    assert "Book of Latvinia" not in marks
    assert "they will not research any technologies" in markdown


def test_topic_in_a_pax_game_leaves_an_unrelated_topic_alone(client: TestClient) -> None:
    """A topic with no PAX file is the dump file, even in a PAX game."""
    body = _topic(client, "R_movement", content_set="pax-1.0")

    assert body["markdown"] == (config.RULES_DIR / "R_movement.md").read_text(encoding="utf-8")
    assert body["pax_headings"] == []


def test_pax_only_topic_needs_a_pax_game(client: TestClient) -> None:
    assert client.get("/rules/R_absol_rules").status_code == 404
    body = _topic(client, "R_absol_rules", content_set="pax-1.0")
    assert "## 8 Agenda Phase" in str(body["markdown"])


def test_pax_corpus_notes_are_not_topics(client: TestClient) -> None:
    """`README.md` / `SOURCE_*.md` are notes of the corpus, never served as a topic."""
    for slug in ("README", "SOURCE_absol_faq"):
        response = client.get(f"/rules/{slug}", params={"content_set": "pax-1.0"})
        assert response.status_code == 404, slug


def test_official_content_set_is_explicit(client: TestClient) -> None:
    body = _topic(client, "C_relics", content_set="official")

    assert body["pax_headings"] == []


def test_unknown_content_set_is_rejected(client: TestClient) -> None:
    assert client.get("/rules", params={"content_set": "dune-2.0"}).status_code == 422
    assert (
        client.get("/rules/C_relics", params={"content_set": "dune-2.0"}).status_code == 422
    )


def test_unknown_topic_is_still_404_in_a_pax_game(client: TestClient) -> None:
    response = client.get("/rules/not_a_topic", params={"content_set": "pax-1.0"})

    assert response.status_code == 404

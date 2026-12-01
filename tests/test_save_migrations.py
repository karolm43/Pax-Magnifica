"""Migracje zapisu partii (RULES.md 44.4): stare migawki czytają się w nowym modelu.

``GameState`` ma ``extra="forbid"``, więc usunięcie pola w modelu psuje każdy starszy zapis
(``auto_scored: Extra inputs are not permitted`` na realnym pliku ``saves/``). Migawka niesie
teraz wersję schematu, a odczyt przechodzi przez ``save_migrations.migrate`` przed walidacją.
"""

from __future__ import annotations

import json

import pytest

from src.core import save_migrations
from src.core.event_store import EventStore
from src.core.game_state import GameState, PlayerState


def _state() -> GameState:
    return GameState(players={"p1": PlayerState(player_id="p1")})


def _legacy_payload() -> dict[str, object]:
    """Migawka z polami, których dzisiejszy model już nie zna (poziom 1 i zagnieżdżony)."""
    raw: dict[str, object] = json.loads(_state().model_dump_json())
    raw["auto_scored"] = {"p1": ["secret"]}  # pole usunięte z modelu
    players = raw["players"]
    assert isinstance(players, dict)
    player = players["p1"]
    assert isinstance(player, dict)
    player["legacy_flag"] = True  # pole usunięte z PlayerState
    return raw


def test_legacy_snapshot_drops_removed_fields() -> None:
    loaded = save_migrations.load_state(json.dumps(_legacy_payload()), None)
    assert loaded.players["p1"].player_id == "p1"


def test_current_snapshot_is_not_rewritten() -> None:
    raw: dict[str, object] = json.loads(_state().model_dump_json())
    migrated = save_migrations.migrate(raw, save_migrations.CURRENT_SAVE_VERSION)
    assert migrated == raw


def test_missing_version_counts_as_the_oldest_schema() -> None:
    migrated = save_migrations.migrate(_legacy_payload(), None)
    assert "auto_scored" not in migrated


def test_a_newer_save_is_refused_with_a_clear_message() -> None:
    with pytest.raises(ValueError, match="Update the application"):
        save_migrations.migrate({}, save_migrations.CURRENT_SAVE_VERSION + 1)


def test_event_store_reads_a_legacy_row_and_keeps_later_rows_versioned() -> None:
    store = EventStore()
    seq = store.commit(_state(), label="state")
    # Symulacja starego pliku: migawka bez wersji i z usuniętym polem (jak w saves/*.db).
    store._conn.execute(  # noqa: SLF001 — test celowo sięga do pliku zapisu
        "UPDATE snapshots SET state_json = ?, schema_version = NULL WHERE seq = ?",
        (json.dumps(_legacy_payload()), seq),
    )
    store._conn.commit()

    loaded = store.current()
    assert loaded is not None and loaded.players["p1"].player_id == "p1"
    loaded_chain = [state.players["p1"].player_id for _seq, _label, state in store.recent_chain(5)]
    assert loaded_chain == ["p1"]

    newer = store.commit(_state(), label="after-migration")
    row = store._conn.execute(
        "SELECT schema_version FROM snapshots WHERE seq = ?", (newer,)
    ).fetchone()
    assert row is not None
    assert row["schema_version"] == save_migrations.CURRENT_SAVE_VERSION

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


def _pax_shard_payload() -> dict[str, object]:
    """A version-1 PAX save: Shard copies in a hand, the deck and the discard."""
    state = GameState(
        players={
            "p1": PlayerState(player_id="p1", relics=["shard"]),
            "p2": PlayerState(player_id="p2"),
        }
    )
    state.decks.content_set = "pax-1.1"
    state.decks.pax_shard_copies = 3
    state.decks.relic_deck = ["codex", "shard"]
    state.decks.relic_discard = ["shard"]
    state.decks.relic_deck_seeded = True
    raw: dict[str, object] = json.loads(state.model_dump_json())
    # The version-1 snapshot knew neither new field.
    players = raw["players"]
    decks = raw["decks"]
    assert isinstance(players, dict) and isinstance(decks, dict)
    for player in players.values():
        assert isinstance(player, dict)
        player.pop("relic_copies")
    decks.pop("relic_copy_queue")
    return raw


def test_migration_numbers_shard_copies_in_hand_then_deck_order() -> None:
    migrated = save_migrations.migrate(_pax_shard_payload(), 1)
    players = migrated["players"]
    assert isinstance(players, dict)
    # The hand is numbered first; the deck takes the next number (the discard and the
    # out-of-play copy keep theirs out of circulation, so the deck cannot reuse them).
    assert players["p1"]["relic_copies"] == {"shard": [1]}
    assert "relic_copies" not in players["p2"]
    assert migrated["decks"]["relic_copy_queue"] == {"shard": [2]}
    loaded = GameState.model_validate(migrated)
    assert loaded.players["p1"].relic_copies == {"shard": [1]}
    assert loaded.decks.relic_copy_queue == {"shard": [2]}


def test_migration_counts_a_discard_and_an_out_of_play_copy() -> None:
    """A hand holding the only two remaining copies still counts: the other one is in the
    discard (or out of play), so the hand copy gets its number."""
    for place in ("discard", "placed"):
        state = GameState(
            players={
                "p1": PlayerState(
                    player_id="p1",
                    relics=["shard"],
                    placed_relics=["shard"] if place == "placed" else [],
                )
            }
        )
        state.decks.content_set = "pax-1.1"
        state.decks.pax_shard_copies = 2
        state.decks.relic_deck = ["codex"]
        if place == "discard":
            state.decks.relic_discard = ["shard"]
        state.decks.relic_deck_seeded = True
        raw: dict[str, object] = json.loads(state.model_dump_json())
        players = raw["players"]
        decks = raw["decks"]
        assert isinstance(players, dict) and isinstance(decks, dict)
        for player in players.values():
            assert isinstance(player, dict)
            player.pop("relic_copies")
        decks.pop("relic_copy_queue")

        migrated = save_migrations.migrate(raw, 1)
        assert migrated["players"]["p1"]["relic_copies"] == {"shard": [1]}, place
        assert "relic_copy_queue" not in migrated["decks"], place


def test_migration_settles_legacy_afb_raid_entries_and_keeps_the_choice() -> None:
    """A schema-2 save mid-AFB: its ``raid_formation`` entry has no fighter snapshot and no
    ``settled`` flag, but the old code had already settled it at roll time. The 2->3 step marks
    it settled (never settled again: no double damage, no second offer) while a still-pending
    choice stays pending and answerable."""
    raw: dict[str, object] = json.loads(_state().model_dump_json())
    raw["active_combat"] = {
        "kind": "space",
        "position": "000",
        "attacker": "p1",
        "defender": "p2",
        "step": "ASSIGN",
        "effects": [
            {"kind": "raid_formation", "player": "p1", "target": "p2",
             "count": 2, "pending": True},
            {"kind": "raid_formation", "player": "p2", "target": "p1",
             "fighters": 2, "count": 1},
            {"kind": "something_else", "player": "p2"},
        ],
    }
    migrated = save_migrations.migrate(raw, 2)
    combat = migrated["active_combat"]
    assert isinstance(combat, dict)
    effects = combat["effects"]
    assert isinstance(effects, list)
    raid, current, other = effects
    assert raid["settled"] is True
    assert raid["pending"] is True  # the legacy choice remains answerable
    assert "fighters" not in raid  # no snapshot is invented
    assert "settled" not in current  # current-shape entry (has the snapshot): left alone
    assert current["fighters"] == 2
    assert "settled" not in other  # other effect entries are untouched
    loaded = GameState.model_validate(migrated)
    assert loaded.active_combat is not None
    assert loaded.active_combat.effects[0]["settled"] is True


def test_migration_leaves_an_official_save_without_copy_numbers() -> None:
    state = _state()
    state.decks.relic_deck = ["codex", "shard"]
    state.decks.relic_deck_seeded = True
    raw: dict[str, object] = json.loads(state.model_dump_json())
    players = raw["players"]
    decks = raw["decks"]
    assert isinstance(players, dict) and isinstance(decks, dict)
    for player in players.values():
        assert isinstance(player, dict)
        player.pop("relic_copies")
    decks.pop("relic_copy_queue")
    migrated = save_migrations.migrate(raw, 1)
    assert "relic_copies" not in migrated["players"]["p1"]
    assert "relic_copy_queue" not in migrated["decks"]


def test_pax_1_0_save_is_rejected_with_clear_error() -> None:
    """A save from PAX 1.0 fails to load with the readable unsupported-version error (T-0646)."""
    raw: dict[str, object] = json.loads(_state().model_dump_json())
    decks = raw["decks"]
    assert isinstance(decks, dict)
    decks["content_set"] = "pax-1.0"
    with pytest.raises(ValueError) as exc_info:
        save_migrations.load_state(json.dumps(raw), save_migrations.CURRENT_SAVE_VERSION)
    message = str(exc_info.value)
    assert "This save uses PAX 1.0" in message
    assert "no longer supports (PAX 1.1)" in message
    assert "Start a new game." in message

"""Testy GameState i EventStore — serializacja, Undo/Redo, God-Mode."""

from __future__ import annotations

from typing import Any, cast

import pytest

from src.core import variants
from src.core.event_store import EventStore
from src.core.game_state import (
    ActiveEffect,
    AskRecord,
    GameState,
    Phase,
    PlayerState,
    SetupState,
    SystemState,
)

# --- GameState -----------------------------------------------------------


def test_gamestate_defaults() -> None:
    state = GameState()
    assert state.round_number == 1
    assert state.phase == Phase.STRATEGY
    assert state.players == {}


def test_fresh_gamestate_reaction_window_default_is_10_seconds() -> None:
    assert GameState().reaction_window_seconds == 10


def test_gamestate_json_roundtrip() -> None:
    state = GameState(
        round_number=3,
        phase=Phase.ACTION,
        active_player_id="p1",
        players={"p1": PlayerState(player_id="p1", victory_points=4, trade_goods=2)},
        systems={
            "000": SystemState(
                position="000",
                system_id="18",
                planet_owners={"mr": "p1"},
            )
        },
        # The round-scoped request record (RULES.md 65.9) survives the round trip too.
        asks=[AskRecord(actor="p1", kind="table_open", round=3, target="p2", subject="p2")],
    )
    restored = GameState.model_validate_json(state.model_dump_json())
    assert restored == state
    assert restored.players["p1"].victory_points == 4
    assert restored.asks[0].kind == "table_open"


def _sustain_record(**overrides: Any) -> dict[str, Any]:
    record: dict[str, Any] = {
        "player": "p1",
        "base_type": "dreadnought",
        "by": "p2",
        "position": "000",
        "count": 1,
    }
    record.update(overrides)
    return record


def test_sustain_trace_rejects_empty_record() -> None:
    with pytest.raises(ValueError, match="missing required key 'player'"):
        GameState.model_validate({"sustain_trace": [{}]})


def test_sustain_trace_rejects_record_without_player() -> None:
    record = _sustain_record()
    del record["player"]
    with pytest.raises(ValueError, match="missing required key 'player'"):
        GameState.model_validate({"sustain_trace": [record]})


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("player", 1),
        ("base_type", None),
        ("by", []),
        ("position", 0),
        ("count", 0),
        ("count", -1),
        ("count", "1"),
        ("count", True),
    ],
)
def test_sustain_trace_rejects_bad_field_values(key: str, value: Any) -> None:
    with pytest.raises(ValueError, match=key):
        GameState.model_validate({"sustain_trace": [_sustain_record(**{key: value})]})


def test_sustain_trace_accepts_battle_sustain_records() -> None:
    from src.core.battle import sustain_records

    records = sustain_records(
        {"player": "p1", "base_type": "dreadnought", "by": "p2", "position": "000"},
        2,
        None,
    )
    assert GameState.model_validate({"sustain_trace": records}).sustain_trace == records


def test_sustain_trace_json_roundtrip_is_unchanged() -> None:
    trace = [_sustain_record(zone="space"), _sustain_record(count=2, galvanized=True)]
    state = GameState(sustain_trace=trace)
    restored = GameState.model_validate_json(state.model_dump_json())
    assert restored == state
    assert restored.sustain_trace == trace


def test_gamestate_clone_is_independent() -> None:
    state = GameState(players={"p1": PlayerState(player_id="p1", victory_points=1)})
    clone = state.clone()
    clone.players["p1"].victory_points = 99
    assert state.players["p1"].victory_points == 1  # oryginał nienaruszony


# --- Save-load content-set guard (T-0774) ---------------------------------


def _pax_shard_manifest() -> variants.ShardCopies:
    manifest = variants.pax_manifest()
    assert manifest is not None
    return manifest.shard_copies


def _bad_content_set_payloads() -> list[dict[str, Any]]:
    allowed = _pax_shard_manifest()
    return [
        {"decks": {"content_set": variants.OFFICIAL, "pax_shard_copies": 2}},
        {"decks": {"content_set": variants.PAX, "pax_shard_copies": allowed.min - 1}},
        {"decks": {"content_set": variants.PAX, "pax_shard_copies": allowed.max + 1}},
    ]


@pytest.mark.parametrize(
    "payload",
    _bad_content_set_payloads(),
    ids=["official-with-shard-copies", "pax-below-min", "pax-above-max"],
)
def test_gamestate_validate_rejects_bad_content_set_payload(payload: dict[str, Any]) -> None:
    with pytest.raises(ValueError):
        GameState.model_validate(payload)


def test_gamestate_validate_accepts_valid_pax_payload() -> None:
    allowed = _pax_shard_manifest()
    state = GameState.model_validate(
        {"decks": {"content_set": variants.PAX, "pax_shard_copies": allowed.default}}
    )
    assert state.decks.content_set == variants.PAX
    assert state.decks.pax_shard_copies == allowed.default


# --- EventStore ----------------------------------------------------------


def _state_with_vp(vp: int) -> GameState:
    return GameState(players={"p1": PlayerState(player_id="p1", victory_points=vp)})


def test_commit_and_current() -> None:
    store = EventStore()
    store.commit(_state_with_vp(0), label="start")
    current = store.current()
    assert current is not None
    assert current.players["p1"].victory_points == 0
    store.close()


def test_amend_current_rewrites_in_place() -> None:
    """T-0500: amend_current rewrites only the current snapshot - same seq/label/created_at."""
    store = EventStore()
    store.commit(_state_with_vp(0), "start")
    store.commit(_state_with_vp(5), "scored")
    rows_before = store.activity_rows()
    history_before = store.history()

    assert store.amend_current(_state_with_vp(7)) is True

    assert store.history() == history_before  # no history step
    assert store.activity_rows() == rows_before  # same seq, label and created_at
    current = store.current()
    assert current is not None
    assert current.players["p1"].victory_points == 7
    restored = store.undo()  # earlier snapshot untouched
    assert restored is not None
    assert restored.players["p1"].victory_points == 0
    store.close()


def test_amend_current_without_snapshot_returns_false() -> None:
    store = EventStore()
    assert store.amend_current(_state_with_vp(1)) is False
    assert store.current() is None
    store.close()


def test_amend_current_rolls_back_on_failure() -> None:
    store = EventStore()
    store.commit(_state_with_vp(3), "start")
    broken = cast(Any, object())  # model_dump_json() raises inside amend_current
    with pytest.raises(AttributeError):
        store.amend_current(broken)
    current = store.current()
    assert current is not None
    assert current.players["p1"].victory_points == 3  # snapshot left as it was
    assert store.history() == [(1, "start", True)]
    store.close()


def test_undo_restores_previous() -> None:
    store = EventStore()
    store.commit(_state_with_vp(0), "start")
    store.commit(_state_with_vp(5), "scored")
    assert store.current().players["p1"].victory_points == 5  # type: ignore[union-attr]

    restored = store.undo()
    assert restored is not None
    assert restored.players["p1"].victory_points == 0
    store.close()


def test_redo_reapplies() -> None:
    store = EventStore()
    store.commit(_state_with_vp(0), "start")
    store.commit(_state_with_vp(5), "scored")
    store.undo()
    redone = store.redo()
    assert redone is not None
    assert redone.players["p1"].victory_points == 5
    store.close()


def test_commit_after_undo_truncates_redo() -> None:
    """God-Mode: po cofnięciu nowa zmiana obcina gałąź redo."""
    store = EventStore()
    store.commit(_state_with_vp(0), "start")
    store.commit(_state_with_vp(5), "scored")
    store.undo()  # wracamy do vp=0
    store.commit(_state_with_vp(3), "manual-fix")  # nowa gałąź
    assert store.current().players["p1"].victory_points == 3  # type: ignore[union-attr]
    assert not store.can_redo()  # stara gałąź (vp=5) obcięta
    store.close()


def test_undo_redo_flags() -> None:
    store = EventStore()
    assert not store.can_undo()
    assert not store.can_redo()
    store.commit(_state_with_vp(0), "s0")
    assert not store.can_undo()
    store.commit(_state_with_vp(1), "s1")
    assert store.can_undo()
    assert not store.can_redo()
    store.undo()
    assert store.can_redo()
    store.close()


def test_undo_at_start_returns_none() -> None:
    store = EventStore()
    store.commit(_state_with_vp(0), "start")
    assert store.undo() is None  # brak wcześniejszej migawki
    store.close()


def _assert_no_shared_containers(state: GameState, donor: GameState) -> None:
    assert state.players is not donor.players
    assert state.players["p1"] is not donor.players["p1"]
    assert state.setup is not None
    assert donor.setup is not None
    assert state.setup is not donor.setup
    assert state.setup.home_placed is not donor.setup.home_placed
    assert state.systems is not donor.systems
    assert state.systems["000"] is not donor.systems["000"]
    assert state.active_effects is not donor.active_effects
    assert state.active_effects[0] is not donor.active_effects[0]


def test_adopt_does_not_alias_mutable_containers() -> None:
    """Audit 4: ``adopt`` used to share dicts with ``other`` (``n.players is s3.players``)."""
    donor = GameState(
        players={"p1": PlayerState(player_id="p1", color="red")},
        setup=SetupState(home_placed={"p1"}),
        systems={"000": SystemState(position="000", system_id="18")},
        active_effects=[ActiveEffect(id="e1", key="k", scope="round")],
    )
    target = GameState()
    target.adopt(donor)
    _assert_no_shared_containers(target, donor)
    donor.players["p1"].trade_goods = 9
    assert target.players["p1"].trade_goods == 0
    assert donor.setup is not None
    donor.setup.home_placed.add("p2")
    assert target.setup is not None
    assert target.setup.home_placed == {"p1"}
    _assert_no_shared_containers(donor.clone(), donor)

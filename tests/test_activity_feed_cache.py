"""T-0773: the Activity feed parses only newly added history rows.

The feed is cached incrementally by ``seq``; Undo/Goto only moves ``current_seq``
(``is_current`` is recomputed on each read), and a commit after Undo truncates the
history tail so the cache must rebuild instead of serving stale rows.
"""

from __future__ import annotations

import json
import threading
from typing import Any

import pytest

from src.api.connection_manager import ConnectionManager
from src.api.state_service import StateService
from src.core import activity
from src.core.event_store import EventStore
from src.core.game_state import GameState


def _activity_json(seq: int) -> str:
    return json.dumps({"kind": "tactical", "action": "tactical.activate", "subject": str(seq)})


def _new_service() -> tuple[EventStore, StateService]:
    store = EventStore(":memory:")
    return store, StateService(store, ConnectionManager())


def _spy_parse(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    original = activity.Activity.model_validate_json
    parsed: list[str] = []

    def spy(raw: str, *args: Any, **kwargs: Any) -> Any:
        parsed.append(raw)
        return original(raw, *args, **kwargs)

    monkeypatch.setattr(activity.Activity, "model_validate_json", staticmethod(spy))
    return parsed


def test_one_new_commit_parses_only_the_new_row(monkeypatch: pytest.MonkeyPatch) -> None:
    parsed = _spy_parse(monkeypatch)
    store, service = _new_service()
    for seq in range(1, 6):
        store.commit(
            GameState(round_number=seq),
            label=f"step:{seq}",
            activity_json=_activity_json(seq),
        )

    warm = service.activity_feed()
    assert len(warm) == 6  # initial snapshot + five commits
    assert len(parsed) == 5

    parsed.clear()
    store.commit(
        GameState(round_number=6),
        label="step:6",
        activity_json=_activity_json(6),
    )
    feed = service.activity_feed()
    assert len(feed) == 7
    assert parsed == [_activity_json(6)]
    assert [entry[2] for entry in feed] == [False] * 6 + [True]


def test_undo_then_commit_matches_uncached_feed() -> None:
    store, service = _new_service()
    for seq in (1, 2, 3):
        store.commit(
            GameState(round_number=seq),
            label=f"step:{seq}",
            activity_json=_activity_json(seq),
        )
    assert [entry[0] for entry in service.activity_feed()] == [1, 2, 3, 4]

    # Undo only moves the pointer: rows stay, and is_current follows current_seq.
    service.undo()
    after_undo = service.activity_feed()
    assert [entry[0] for entry in after_undo] == [1, 2, 3, 4]
    assert [entry[2] for entry in after_undo] == [False, False, True, False]

    # A commit after Undo truncates seq 4 and appends a new snapshot: cache must rebuild.
    store.commit(
        GameState(round_number=10),
        label="step:after-undo",
        activity_json=_activity_json(10),
    )
    feed = service.activity_feed()
    assert [entry[0] for entry in feed] == [1, 2, 3, 5]
    assert [entry[1] for entry in feed] == ["initial", "step:1", "step:2", "step:after-undo"]
    assert [entry[2] for entry in feed] == [False, False, False, True]

    uncached = StateService(store, ConnectionManager()).activity_feed()
    assert feed == uncached


def test_swap_store_with_same_seq_count_serves_new_game_feed() -> None:
    store_a, service = _new_service()
    store_a.commit(GameState(round_number=1), label="old", activity_json=_activity_json(1))
    assert [entry[1] for entry in service.activity_feed()] == ["initial", "old"]

    store_b = EventStore(":memory:")
    store_b.commit(GameState(round_number=1), label="new-1", activity_json=_activity_json(101))
    store_b.commit(GameState(round_number=2), label="new-2", activity_json=_activity_json(102))
    service.swap_store(store_b)

    feed = service.activity_feed()
    assert [entry[1] for entry in feed] == ["new-1", "new-2"]
    assert [entry[4].subject if entry[4] else None for entry in feed] == ["101", "102"]


def test_in_flight_read_during_store_swap_does_not_poison_new_game(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    original = activity.Activity.model_validate_json
    entered = threading.Event()
    release = threading.Event()

    def blocking_spy(raw: str, *args: Any, **kwargs: Any) -> Any:
        entered.set()
        release.wait(timeout=5)
        return original(raw, *args, **kwargs)

    monkeypatch.setattr(activity.Activity, "model_validate_json", staticmethod(blocking_spy))
    store_a, service = _new_service()
    store_a.commit(
        GameState(round_number=1), label="old-game", activity_json=_activity_json(1)
    )
    store_b = EventStore(":memory:")
    store_b.commit(GameState(round_number=1), label="new-1", activity_json=_activity_json(101))
    store_b.commit(GameState(round_number=2), label="new-2", activity_json=_activity_json(102))

    result: list[list[tuple[Any, ...]]] = []

    def read_feed() -> None:
        result.append(service.activity_feed())

    reader = threading.Thread(target=read_feed)
    reader.start()
    assert entered.wait(timeout=5)
    service.swap_store(store_b)
    release.set()
    reader.join(timeout=5)
    assert not reader.is_alive()
    assert len(result) == 1

    fresh = service.activity_feed()
    assert [entry[1] for entry in fresh] == ["new-1", "new-2"]
    assert [entry[4].subject if entry[4] else None for entry in fresh] == ["101", "102"]

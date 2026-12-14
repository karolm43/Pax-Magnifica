"""Czat i szepty — RULES.md 47.6 (``core/chat.py``, ``api/routers/chat.py``).

Decyzja użytkownika 2026-11-17: czat przy stole z szeptem; treść szeptu widzą tylko nadawca
i adresat, pozostali widzą, ŻE ktoś do kogoś szepcze.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from src.api.app import create_app
from src.core import chat
from src.core.event_store import EventStore
from src.core.game_state import GameState, Phase, PlayerState
from src.core.registry import StaticDataRegistry
from tests.setup_helpers import ApiClientFactory

PLAYERS = ["p1", "p2", "p3"]


def test_post_publiczna_i_szept() -> None:
    log = chat.post(chat.ChatLog(), PLAYERS, "p1", "  hello  ", now=10.0)
    log = chat.post(log, PLAYERS, "p1", "secret deal", now=11.0, to="p2")
    assert [m.seq for m in log.messages] == [1, 2]
    assert log.messages[0].text == "hello" and log.messages[0].to is None
    seen_by = {p: chat.visible(log, p, sees_everything=False) for p in PLAYERS}
    # Publiczna - wszyscy z treścią.
    assert all(v[0]["text"] == "hello" for v in seen_by.values())
    # Szept: treść u nadawcy i adresata, u trzeciego tylko fakt szeptu.
    assert seen_by["p1"][1]["text"] == seen_by["p2"][1]["text"] == "secret deal"
    third = seen_by["p3"][1]
    assert (third["whisper"], third["sender"], third["to"], third["text"]) == (
        True, "p1", "p2", None
    )
    assert chat.visible(log, None, sees_everything=True)[1]["text"] == "secret deal"


def test_post_walidacja() -> None:
    with pytest.raises(ValueError, match="empty"):
        chat.post(chat.ChatLog(), PLAYERS, "p1", "   ", now=0)
    with pytest.raises(ValueError, match="too long"):
        chat.post(chat.ChatLog(), PLAYERS, "p1", "x" * (chat.MAX_LENGTH + 1), now=0)
    with pytest.raises(ValueError, match="yourself"):
        chat.post(chat.ChatLog(), PLAYERS, "p1", "hi", now=0, to="p1")
    with pytest.raises(ValueError, match="That player is not in this game"):
        chat.post(chat.ChatLog(), PLAYERS, "p9", "hi", now=0)


def test_dziennik_przycina_i_przezywa_json() -> None:
    log = chat.ChatLog()
    for i in range(chat.MAX_MESSAGES + 5):
        log = chat.post(log, PLAYERS, "p1", f"m{i}", now=float(i), to="p2" if i % 2 else None)
    assert len(log.messages) == chat.MAX_MESSAGES
    assert log.messages[-1].seq == chat.MAX_MESSAGES + 5
    assert chat.ChatLog.from_json(log.to_json()) == log
    assert chat.ChatLog.from_json("not json") == chat.ChatLog()


@pytest.fixture
def client(api_client: ApiClientFactory) -> TestClient:
    state = GameState(
        phase=Phase.ACTION,
        active_player_id="p1",
        seating_order=PLAYERS,
        players={p: PlayerState(player_id=p, color=c) for p, c in zip(
            PLAYERS, ("red", "blue", "green"), strict=True
        )},
    )
    app = create_app(
        registry=StaticDataRegistry(), store=EventStore(":memory:"), initial_state=state,
        now=lambda: 123.0,
    )
    return api_client(app)


def test_endpoint_szept_i_undo_nie_kasuje(client: TestClient) -> None:
    body = {"player_id": "p1", "text": "psst", "to": "p3"}
    assert client.post("/chat/send", json=body).status_code == 200
    assert client.post("/chat/send", json={"player_id": "p2", "text": "hi all"}).status_code == 200
    seen = client.get("/chat?player=p2").json()["messages"]
    assert [(m["sender"], m["to"], m["text"]) for m in seen] == [
        ("p1", "p3", None), ("p2", None, "hi all")
    ]
    assert client.get("/chat?player=p3").json()["messages"][0]["text"] == "psst"
    assert seen[0]["at"] == 123.0
    # Aktor musi być nadawcą; pusta wiadomość -> 422.
    spoof = client.post(
        "/chat/send", json={"player_id": "p1", "text": "x"}, headers={"X-Actor-Id": "p2"}
    )
    assert spoof.status_code in (403, 422)
    assert client.post("/chat/send", json={"player_id": "p1", "text": " "}).status_code == 422
    # Czat nie jest stanem gry: zmiana stanu i Undo nie ruszają dziennika.
    client.post("/turn/pass")
    client.post("/undo")
    assert len(client.get("/chat?player=p2").json()["messages"]) == 2


def test_komunikat_frakcji_to_publiczna_wiadomosc_z_flaga() -> None:
    """``voice``: kwestia z pola gracza — publiczna, przeżywa JSON, nie bywa szeptem."""
    log = chat.post(chat.ChatLog(), PLAYERS, "p1", "For the Federation!", now=5.0, voice=True)
    log = chat.post(log, PLAYERS, "p2", "plain", now=6.0)
    assert [m.voice for m in log.messages] == [True, False]
    view = chat.visible(log, "p3", sees_everything=False)
    assert [(m["text"], m["voice"]) for m in view] == [
        ("For the Federation!", True),
        ("plain", False),
    ]
    assert chat.ChatLog.from_json(log.to_json()).messages == log.messages
    with pytest.raises(ValueError, match="cannot be a whisper"):
        chat.post(log, PLAYERS, "p1", "psst", now=7.0, to="p2", voice=True)


def test_chatlog_high_water_survives_clear_and_json() -> None:
    """T-0513: clearing a log never rewinds its seq (a poller's ``after`` must not go back)."""
    log = chat.post(chat.ChatLog(), PLAYERS, "p1", "one", now=1.0)
    log = chat.post(log, PLAYERS, "p2", "two", now=2.0)
    cleared = log.cleared()
    assert cleared.messages == ()
    assert cleared.last_seq == 2
    assert chat.ChatLog.from_json(cleared.to_json()) == cleared
    reloaded = chat.ChatLog.from_json(cleared.to_json())
    assert chat.post(reloaded, PLAYERS, "p1", "three", now=3.0).messages[-1].seq == 3


def test_chatlog_system_entry_roundtrips_and_legacy_list_loads() -> None:
    """T-0513: lobby system lines (``code``/``params``, no sender/text) live on ``ChatLog``."""
    log = chat.append_entry(chat.ChatLog(), sender="Ania", text="hi", at=1.0)
    log = chat.append_entry(
        log,
        sender=None,
        text=None,
        at=2.0,
        kind="system",
        code="member_joined",
        params={"name": "Bartek"},
    )
    assert [(m.kind, m.sender, m.text, m.code) for m in log.messages] == [
        ("chat", "Ania", "hi", None),
        ("system", None, None, "member_joined"),
    ]
    assert log.messages[1].params == {"name": "Bartek"}
    assert chat.ChatLog.from_json(log.to_json()) == log
    # Legacy bare-list game format (pre-envelope) still loads as chat entries.
    legacy = chat.ChatLog.from_json('[{"seq": 4, "sender": "p1", "text": "old", "at": 1.5}]')
    assert [(m.seq, m.kind, m.text) for m in legacy.messages] == [(4, "chat", "old")]
    assert legacy.last_seq == 4


def test_chatlog_parse_flags_corruption() -> None:
    """T-0513/T-0512: ``parse`` reports damage (for the lobby 409 guard) and never raises."""
    assert chat.ChatLog.parse("{not json") == (chat.ChatLog(), True)
    log, corrupted = chat.ChatLog.parse('{"seq": 1, "messages": [{"kind": "chat"}]}')
    assert corrupted is True
    assert log.messages == ()
    clean, corrupted = chat.ChatLog.parse('{"seq": 2, "messages": []}')
    assert corrupted is False
    assert clean.last_seq == 2


def test_chatlog_parse_envelope_strictness() -> None:
    """T-0513 attempt 2: the lobby (envelope) store flags a kind-less entry, a
    non-string ``kind`` and a bare-list container as corrupted (T-0512), while
    the legacy bare-list GAME chat still loads clean with ``kind="chat"``."""
    kindless = '{"seq": 1, "messages": [{"seq": 1, "sender": "Ania", "text": "hi", "at": 1.0}]}'
    log, corrupted = chat.ChatLog.parse(kindless, require_envelope=True)
    assert corrupted is True
    assert log.messages == ()

    bad_kind = (
        '{"seq": 1, "messages": [{"seq": 1, "kind": 42, "sender": "Ania",'
        ' "text": "hi", "at": 1.0}]}'
    )
    log, corrupted = chat.ChatLog.parse(bad_kind, require_envelope=True)
    assert corrupted is True
    assert log.messages == ()

    bare_list = '[{"seq": 1, "sender": "p1", "text": "hi", "at": 1.0}]'
    log, corrupted = chat.ChatLog.parse(bare_list, require_envelope=True)
    assert corrupted is True
    assert log.messages == ()

    # Same payloads on the tolerant (game chat) path.
    log, corrupted = chat.ChatLog.parse(bare_list)
    assert corrupted is False
    assert [(m.kind, m.sender, m.text) for m in log.messages] == [("chat", "p1", "hi")]
    log, corrupted = chat.ChatLog.parse(kindless)
    assert corrupted is False
    assert [m.kind for m in log.messages] == ["chat"]

    # A proper envelope entry is clean on the strict path too.
    enveloped = (
        '{"seq": 1, "messages": [{"seq": 1, "kind": "chat", "sender": "Ania",'
        ' "text": "hi", "at": 1.0}]}'
    )
    log, corrupted = chat.ChatLog.parse(enveloped, require_envelope=True)
    assert corrupted is False
    assert [m.kind for m in log.messages] == ["chat"]


def test_chatmessage_hashable_despite_params() -> None:
    """T-0513 attempt 2: frozen ``ChatMessage``/``ChatLog`` stay hashable even
    with (list-valued) ``params``; equality still distinguishes params."""
    log = chat.append_entry(
        chat.ChatLog(),
        sender=None,
        text=None,
        at=1.0,
        kind="system",
        code="faction_pool_changed",
        params={"name": "Ania", "factionPool": ["sol", "arborec"]},
    )
    message = log.messages[-1]
    assert isinstance(hash(message), int)
    assert isinstance(hash(log), int)
    other = chat.append_entry(
        chat.ChatLog(),
        sender=None,
        text=None,
        at=1.0,
        kind="system",
        code="faction_pool_changed",
        params={"name": "Bartek", "factionPool": ["sol", "arborec"]},
    ).messages[-1]
    assert message != other


def test_visible_never_emits_system_or_none_sender() -> None:
    """T-0513 attempt 2: the in-game ``visible()`` projection skips system and
    sender-less entries, so the chat router's ``sender: str`` view always fits."""
    from src.api.routers.chat import ChatMessageView

    log = chat.post(chat.ChatLog(), PLAYERS, "p1", "hello", now=1.0)
    log = chat.append_entry(
        log, sender=None, text=None, at=2.0, kind="system", code="member_joined",
        params={"name": "Ania"},
    )
    log = chat.append_entry(log, sender=None, text="ghost", at=3.0)
    view = chat.visible(log, "p2", sees_everything=False)
    assert [(m["seq"], m["sender"], m["text"]) for m in view] == [(1, "p1", "hello")]
    assert all(isinstance(m["sender"], str) for m in view)
    # The router view model accepts every emitted row (it rejects sender=None).
    assert [ChatMessageView(**m).sender for m in view] == ["p1"]

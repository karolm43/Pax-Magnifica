"""Czat przy stole i szepty (whisper) — RULES.md 47.6 (decyzja użytkownika 2026-11-17).

Czat NIE jest stanem gry: żyje obok ``GameState`` (Undo/Redo go nie cofa, zapis partii trzyma go
w metadanych). R_deals: gracze negocjują i zawierają umowy w dowolnej chwili, także z nie-sąsiadami
— czat to miejsce tych rozmów.

* Wiadomość publiczna (``to is None``) — treść widzą wszyscy.
* Szept (``to = player_id``) — treść widzą TYLKO nadawca i adresat; pozostali widzą sam fakt
  „X szepcze do Y” (decyzja użytkownika: „gracze widzą, że whisperujesz”).
* Komunikat frakcji (``voice``) — gotowa kwestia klikana z pola gracza (tekst wpisuje użytkownik
  w ``factionVoiceLines.ts``). To zwykła publiczna wiadomość z flagą dla UI (bąbelek, kursywa);
  niczego nie zmienia w regułach i nigdy nie bywa szeptem.

Funkcje CZYSTE; czas wstrzykiwany (``now``), nigdy ``time.time()`` w ``core/``.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from typing import Any

from src.core.messages import UNKNOWN_PLAYER_MESSAGE

MAX_LENGTH = 500
"""Najdłuższa wiadomość (znaki) — czat ma być krótki i nieinwazyjny."""

MAX_MESSAGES = 500
"""Ile ostatnich wiadomości trzyma dziennik (starsze odpadają)."""


PROPOSAL = "proposal"
"""``ChatMessage.kind`` of a proposal (RULES.md 47.9): ``params`` = its number and content."""


@dataclass(frozen=True)
class ChatMessage:
    """Jedna wiadomość: numer, nadawca, adresat szeptu (``None`` = do wszystkich), treść, czas."""

    seq: int
    sender: str | None
    text: str | None
    at: float
    to: str | None = None
    voice: bool = False
    kind: str = "chat"
    """Entry flavour (T-0513): ``"chat"`` for a player line, ``"system"`` for a
    lobby settings/lifecycle line. The in-game chat only ever writes ``"chat"``."""
    code: str | None = None
    """Stable machine code of a system entry (e.g. ``member_joined``); ``None`` for chat."""
    params: dict[str, Any] = field(default_factory=dict, hash=False)
    """Machine params of a system entry (e.g. ``{"name": "Ania"}``); empty for chat.
    Excluded from the hash (T-0513 attempt 2): a dict (and list-valued params)
    is unhashable, and the frozen dataclasses must stay hashable."""


@dataclass(frozen=True)
class ChatLog:
    """Dziennik czatu partii (niezmienny; ``post`` zwraca nowy)."""

    messages: tuple[ChatMessage, ...] = field(default_factory=tuple)
    high_water: int = 0
    """Highest seq ever issued (T-0513): survives trimming and ``cleared()`` so a
    polling client's ``after`` cursor never goes backwards on a store swap."""

    @property
    def last_seq(self) -> int:
        return max(self.high_water, self.messages[-1].seq if self.messages else 0)

    def cleared(self) -> ChatLog:
        """Drop every message but keep the seq high-water mark (lobby reset / game start)."""
        return ChatLog((), self.last_seq)

    def to_json(self) -> str:
        return json.dumps(
            {"seq": self.last_seq, "messages": [asdict(m) for m in self.messages]}
        )

    @classmethod
    def from_json(cls, raw: str | None) -> ChatLog:
        log, _corrupted = cls.parse(raw)
        return log

    @classmethod
    def parse(
        cls, raw: str | None, *, require_envelope: bool = False
    ) -> tuple[ChatLog, bool]:
        """Parse a stored log; ``(log, corrupted)`` and never raises (T-0513/T-0512).

        ``require_envelope`` (the lobby store, T-0513 attempt 2) restores the
        full T-0512 lobby criteria: only the ``{"seq", "messages"}`` envelope is
        a clean container (a bare list is corrupted there) and every entry must
        carry a string ``kind``. Without it (the in-game chat) the legacy
        bare-list format still loads and a kind-less entry defaults to
        ``"chat"`` — that store never wrote a ``kind``. Anything else present
        but unreadable (bad JSON, wrong container types, an entry without an
        int ``seq`` / numeric ``at`` or with mistyped optional fields) is
        ``corrupted``; valid entries of a partly damaged log are kept.
        """
        if not raw:
            return cls(), False
        try:
            data = json.loads(raw)
        except (TypeError, ValueError):
            return cls(), True
        corrupted = False
        high = 0
        raw_messages: object
        if isinstance(data, dict):
            raw_messages = data.get("messages", [])
            seq_top = data.get("seq")
            if isinstance(seq_top, int) and not isinstance(seq_top, bool):
                high = seq_top
            else:
                corrupted = True
        elif isinstance(data, list) and not require_envelope:
            raw_messages = data
        else:
            return cls(), True
        if not isinstance(raw_messages, list):
            return cls(), True
        messages: list[ChatMessage] = []
        for entry in raw_messages:
            message = _entry_from(entry, require_kind=require_envelope)
            if message is None:
                corrupted = True
            else:
                messages.append(message)
        if messages:
            high = max(high, messages[-1].seq)
        return cls(tuple(messages), high), corrupted


def _entry_from(entry: object, *, require_kind: bool) -> ChatMessage | None:
    """One stored entry → ``ChatMessage``; ``None`` when its core fields are mistyped
    (``require_kind``: a missing/non-string ``kind`` is mistyped — lobby store only)."""
    if not isinstance(entry, dict):
        return None
    seq = entry.get("seq")
    at = entry.get("at")
    if isinstance(seq, bool) or not isinstance(seq, int):
        return None
    if isinstance(at, bool) or not isinstance(at, (int, float)):
        return None
    sender = entry.get("sender")
    if sender is not None and not isinstance(sender, str):
        return None
    text = entry.get("text")
    if text is not None and not isinstance(text, str):
        return None
    to = entry.get("to")
    if to is not None and not isinstance(to, str):
        return None
    if require_kind:
        kind = entry.get("kind")
        if not isinstance(kind, str):
            return None
    else:
        kind = entry.get("kind", "chat")
        if not isinstance(kind, str):
            return None
    code = entry.get("code")
    if code is not None and not isinstance(code, str):
        return None
    params = entry.get("params", {})
    if not isinstance(params, dict):
        return None
    voice = entry.get("voice", False)
    if not isinstance(voice, bool):
        return None
    return ChatMessage(
        seq=seq,
        sender=sender,
        text=text,
        at=float(at),
        to=to,
        voice=voice,
        kind=kind,
        code=code,
        params=dict(params),
    )


def post(
    log: ChatLog,
    players: set[str] | list[str],
    sender: str,
    text: str,
    now: float,
    to: str | None = None,
    voice: bool = False,
) -> ChatLog:
    """Dopisuje wiadomość ``sender`` (szept, gdy ``to``); zwraca nowy dziennik.

    Raises:
        ValueError: Nieznany nadawca/adresat, szept do siebie, pusta albo za długa treść.
    """
    known = set(players)
    if sender not in known:
        raise ValueError(UNKNOWN_PLAYER_MESSAGE)
    if to is not None:
        if to not in known:
            raise ValueError(UNKNOWN_PLAYER_MESSAGE)
        if to == sender:
            raise ValueError("You cannot whisper to yourself.")
    if voice and to is not None:
        raise ValueError("A faction voice line is public and cannot be a whisper.")
    body = text.strip()
    if not body:
        raise ValueError("The message is empty.")
    if len(body) > MAX_LENGTH:
        raise ValueError(f"The message is too long (max {MAX_LENGTH} characters).")
    seq = log.last_seq + 1
    message = ChatMessage(seq=seq, sender=sender, text=body, at=now, to=to, voice=voice)
    return ChatLog((*log.messages, message)[-MAX_MESSAGES:], seq)


def append_entry(
    log: ChatLog,
    *,
    sender: str | None,
    text: str | None,
    at: float,
    kind: str = "chat",
    code: str | None = None,
    params: dict[str, Any] | None = None,
    to: str | None = None,
    limit: int = MAX_MESSAGES,
) -> ChatLog:
    """Append one entry without the in-game player/whisper validation (T-0513).

    The lobby log lives on the same ``ChatLog``: its senders are display names
    (not seated players) and its system lines carry ``sender``/``text`` of
    ``None`` plus a stable ``code`` + ``params``. Text bounds for player lines
    are enforced by the lobby endpoint before it calls this. The new seq comes
    from the log's high-water mark and the log is trimmed to ``limit`` entries.
    """
    seq = log.last_seq + 1
    message = ChatMessage(
        seq=seq,
        sender=sender,
        text=text,
        at=at,
        to=to,
        kind=kind,
        code=code,
        params=dict(params or {}),
    )
    kept = (*log.messages, message)[-limit:] if limit > 0 else ()
    return ChatLog(kept, seq)


def visible(log: ChatLog, viewer: str | None, *, sees_everything: bool) -> list[dict[str, Any]]:
    """Wiadomości z perspektywy ``viewer``: cudzy szept bez treści (``text = None``).

    ``sees_everything`` (tryb lokalny / host-operator bez miejsca) widzi wszystko.

    In-game projection only (T-0513 attempt 2): system/lobby entries and any
    sender-less entry are skipped, so ``sender`` is always a string here —
    the chat router's view model rejects ``None``. A proposal (47.9) to somebody else that is
    private comes like a whisper: its number only, no content.
    """
    out: list[dict[str, Any]] = []
    for m in log.messages:
        if m.kind not in ("chat", PROPOSAL) or m.sender is None:
            continue
        private = m.to is not None and not sees_everything and viewer not in (m.sender, m.to)
        out.append(
            {
                "seq": m.seq,
                "sender": m.sender,
                "to": m.to,
                "whisper": m.to is not None,
                "text": None if private else m.text,
                "at": m.at,
                "voice": m.voice,
                "kind": m.kind,
                "params": {"id": m.params.get("id")} if private and m.params else m.params,
            }
        )
    return out

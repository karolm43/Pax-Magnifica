"""Miejsca przy stole, lobby i tożsamość klienta (RULES.md 44.2, 44.6) — etapy N1/N3/lobby.

Host = komputer, na którym działa serwer (żądanie z loopbacku, także przez proxy Vite —
patrz ``app.py::_is_local``): zawsze rola host, bez tokenu. Tryb sieciowy (lobby otwarte):
inni gracze dołączają przez ``POST /lobby/join`` (imię → token członka lobby), a host przy
starcie gry przypisuje członków do miejsc (``bind``) — od tej chwili token członka = token
miejsca. Token wędruje w nagłówku ``X-Seat-Token`` albo ``?token=`` (WebSocket).

Tokeny NIE trafiają do ``GameState`` (nigdy nie są rozsyłane); trwałość: JSON w metadanych
pliku partii (``persist`` po każdej zmianie) — linki i dołączeni gracze przeżywają restart.
"""

from __future__ import annotations

import functools
import hmac
import json
import logging
import secrets
import sqlite3
import threading
from collections.abc import Callable, Collection
from contextvars import ContextVar
from dataclasses import dataclass

from src.api import lobby_draft
from src.api.lobby_draft import Draft

log = logging.getLogger(__name__)

SEAT_TOKEN_HEADER = "X-Seat-Token"
TOKEN_QUERY = "token"
MAX_MEMBERS = 8
MAX_SPECTATORS = 16
"""Cap on simultaneous watchers of one running game (T-0471 attempt 2)."""
MAX_NAME = 40
SPECTATOR_GRACE_SECONDS = 120.0
"""A watch slot with no authenticated request for this long expires (T-0512):
the viewer's tab/socket is gone, so the slot frees up for the next watcher.
Presence is the last ``resolve``/lobby touch of the watch token, on the
injected clock (the service clock handed in at construction), never a
wall-clock read inside a rule."""


@dataclass(frozen=True)
class Identity:
    """Kto stoi za żądaniem."""

    network: bool
    player_id: str | None = None
    host: bool = False
    member_id: str | None = None
    bot: bool = False
    """Runner bota (``api/bot_runner``): aktor = nagłówek ``X-Actor-Id`` (miejsce bota)."""
    account_id: int | None = None
    """Account behind the request: the session login, or the account linked to the
    seat/member token (T-0835 severing/presence); ``None`` = neither."""
    login_account_id: int | None = None
    """Account id from the login SESSION COOKIE only (T-0835 attempt 2): a linked
    seat token alone never counts as logged in, even though ``account_id`` is set."""
    admin: bool = False
    """The login account is an admin account (T-0832). Moderation only: at somebody else's
    table an admin is an ordinary player, never the ``host`` (T-0921)."""
    spectator: bool = False
    """Watching a running game without a seat (T-0471): seatless observer identity.

    A spectator still has a ``member_id`` (their watch token), but never a
    ``player_id`` — so every action guard refuses them and web-data gives them
    the strict observer projection, exactly like a seatless lobby member.
    """

    @property
    def sees_everything(self) -> bool:
        """Pełny stan bez projekcji: tryb lokalny albo host-operator bez miejsca."""
        return not self.network or (self.host and self.player_id is None)

    def needs_login_of(self, login_account_id: int | None) -> bool:
        """A seat on which an account sits opens only with the login of that account (R44 44.5b,
        T-0932): its link alone proves nothing, a former host has seen it."""
        return self.player_id is not None and self.account_id not in (None, login_account_id)

    @property
    def view_key(self) -> str:
        """Klucz projekcji (połączenia z tym samym kluczem dostają ten sam widok)."""
        return "*" if self.sees_everything else (self.player_id or "")


LOCAL = Identity(network=False)
BOT = Identity(network=True, bot=True)

current_identity: ContextVar[Identity] = ContextVar("current_identity", default=LOCAL)
"""Tożsamość bieżącego żądania (ustawia middleware); czyta ją m.in. ``StateService.envelope``."""

current_author: ContextVar[str | None] = ContextVar("current_author", default=None)
"""Gracz, którego żądanie zmienia stan (autor kroku historii; Undo gracza, RULES.md 44.7).

Sieć: gracz z tokenu miejsca (host bez miejsca = ``None``); tryb lokalny: nagłówek ``X-Actor-Id``.
Ustawia middleware tożsamości; ``StateService.replace_state`` zapisuje go przy migawce."""


def _new_token() -> str:
    return secrets.token_urlsafe(18)


def _token_matches(given: str, expected: str) -> bool:
    """Compare tokens as bytes; ``hmac.compare_digest`` rejects non-ASCII ``str``."""
    return hmac.compare_digest(
        given.encode("utf-8", "surrogatepass"),
        expected.encode("utf-8", "surrogatepass"),
    )


def clean_name(raw: str) -> str | None:
    """Whitespace-normalised name cut to ``MAX_NAME``; empty → ``None`` (RULES.md 44.5b)."""
    text = " ".join(raw.split())[:MAX_NAME]
    return text or None


@dataclass
class Member:
    """Gracz, który dołączył do lobby (zanim/odkąd ma miejsce przy stole)."""

    member_id: str
    name: str
    token: str
    last_seen_at: float | None = None
    account_id: int | None = None
    """Login account linked at table join (T-0835); persisted with the member."""
    """Last presence touch (spectators only, T-0512); ``None`` = never noted."""


def _saved_account_id(raw: object) -> int | None:
    """The linked login account id of one saved member/spectator row, if any."""
    if not isinstance(raw, dict):
        return None
    value = raw.get("account_id")
    return int(value) if isinstance(value, int) and not isinstance(value, bool) else None


def _spectator_expired(watcher: Member, moment: float) -> bool:
    """One predicate for spectator expiry (T-0871): silent past the grace window."""
    return (
        watcher.last_seen_at is not None
        and moment - watcher.last_seen_at > SPECTATOR_GRACE_SECONDS
    )


def _locked[F: Callable[..., object]](fn: F) -> F:
    """Run a ``SeatRegistry`` method under its re-entrant lock (T-0512).

    The UDP discovery responder reads the registry from its own thread while
    HTTP writers mutate it; every public method takes the same lock, and
    ``build_ad`` holds it (via ``SeatRegistry.lock``) for one consistent
    snapshot. Same-thread re-entry (``leave`` -> ``kick``) is allowed.
    """

    @functools.wraps(fn)
    def wrapper(self: SeatRegistry, *args: object, **kwargs: object) -> object:
        with self._lock:
            return fn(self, *args, **kwargs)

    return wrapper  # type: ignore[return-value]


class SeatRegistry:
    """Tokeny miejsc, lobby i host. Tryb lokalny (lobby zamknięte): tylko ten komputer."""

    def __init__(
        self,
        *,
        network: bool = False,
        public: bool = False,
        host_token: str | None = None,
        saved: str | None = None,
        persist: Callable[[str], None] | None = None,
        now: Callable[[], float],
        game_in_progress: bool = False,
        invalid_account_ids: Callable[[Collection[int]], set[int] | None] | None = None,
        account_table: bool = False,
    ) -> None:
        """``saved`` = JSON z ``to_json`` (wznowienie); jawny ``host_token`` ma pierwszeństwo.

        ``now`` is required (T-0512 attempt 3): presence/expiry always run on
        the caller's injected clock (the service clock), never a fallback.
        ``game_in_progress`` feeds the legacy-save inference in ``load``.
        ``public`` keeps network mode permanently on (T-0831): loopback is never the host.
        ``invalid_account_ids`` (linked ids -> the deleted-or-blocked subset,
        ``None`` = empty accounts DB: check skipped) is resolved once per
        ``load`` BEFORE anything mutates (T-0871 attempt 3): a saved
        member/spectator whose account is gone or blocked is dropped like a
        ``kick`` and the cleaned seats are persisted; a ``sqlite3.Error``
        from the lookup keeps every seat (the next open checks again).
        ``None`` = no check (local play, old saves). Account ids are
        AUTOINCREMENT, so a dropped id can never be reused.
        ``account_table``: a table of the hub, whose host is an account named by
        ``set_host_account`` right after the first ``load`` (``None`` = nobody). On
        a LAN server the host is this computer and that call never comes.
        """
        self._lock = threading.RLock()
        self._now: Callable[[], float] = now
        self._invalid_account_ids = invalid_account_ids
        self._persist = persist
        self.on_change: Callable[[], None] | None = None
        """Wołane po każdym ``_save`` (app ustawia tu ``manager.mark_stale``, RULES.md 44.2)."""
        # Token runnera bota: tylko w pamięci procesu, nigdy nie wysyłany ani zapisywany.
        self.bot_token = _new_token()
        self._explicit_network = network
        self.public = public
        self._explicit_host_token = host_token
        self._account_table = account_table
        self._dead_links: dict[str, str | None] = {}
        """Links that ended -> the link that replaced them, ``None`` = the person was removed.
        Kept across ``load``, or "Load game" would bring a dead link back (R44 44.5b, T-0932)."""
        self._host_unnamed = account_table  # ``set_host_account`` has not been called yet
        self.host_account_id: int | None = None
        """Account that hosts this table; ``None`` = LAN / local host, or nobody. Never saved here:
        the accounts DB knows it, and an older save must not bring a former host back."""
        self.load(saved, game_in_progress=game_in_progress)

    @property
    def lock(self) -> threading.RLock:
        """The registry lock: discovery snapshots hold it while reading (T-0512)."""
        return self._lock


    @_locked
    def load(self, saved: str | None, *, game_in_progress: bool = False) -> None:
        """Wczytuje rejestr z zapisu partii (np. po „Load game").

        A corrupted saved blob (bad JSON, wrong shapes, half-written rows)
        loads as a fresh registry instead of raising (T-0512): the host can
        reset the lobby rather than the server dying on the file.

        ``game_in_progress`` = the loaded game already has players (both load
        paths — startup resume and ``load_state_file`` — pass it from the
        service state); used only to infer a legacy blob's started flag.
        """
        try:
            parsed: object = json.loads(saved) if saved else {}
        except (TypeError, ValueError):
            parsed = {}
        data: dict[str, object] = parsed if isinstance(parsed, dict) else {}
        # Check on open (T-0871 attempt 3): resolve the invalid linked
        # accounts BEFORE load mutates anything — one batch call, only when
        # at least one linked account_id is present.
        invalid: set[int] | None = None
        if self._invalid_account_ids is not None:
            linked = {
                aid
                for key in ("members", "spectators")
                if isinstance(rows := data.get(key), list)
                for row in rows
                if (aid := _saved_account_id(row)) is not None
            }
            if linked:
                try:
                    invalid = self._invalid_account_ids(linked)
                except sqlite3.Error as exc:
                    log.warning(
                        "Account check on load failed (%s); keeping every seat", exc
                    )
                else:
                    if invalid is None:
                        log.info(
                            "Accounts DB has no accounts; skipping the check "
                            "on load and keeping every seat"
                        )
        self.network = self.public or self._explicit_network or bool(data.get("network"))
        stored_host = str(data.get("host_token") or "")
        self.host_token = self._explicit_host_token or stored_host or _new_token()
        seats = data.get("seats")
        self._seat_tokens: dict[str, str] = (
            {str(k): str(v) for k, v in seats.items()} if isinstance(seats, dict) else {}
        )
        ended = data.get("dead_links") or {}
        if isinstance(ended, dict):
            self._dead_links |= {
                str(k): v for k, v in ended.items() if v is None or isinstance(v, str)
            }
        # Saved into this file too, or an even older save would revive one after a restart.
        links_ended = self._dead_links != ended
        saved_links = dict(self._seat_tokens)
        self._seat_tokens = {
            pid: link
            for pid, token in saved_links.items()
            if (link := self._live_link(token)) is not None
        }
        renewed = data.get("renewed_links")
        self.renewed_links: set[str] = (
            {pid for pid in renewed if isinstance(pid, str)} if isinstance(renewed, list) else set()
        )
        """Seats whose new link nobody has used yet (``renew_open_links``)."""
        host_seat = data.get("host_seat")
        self.host_seat: str | None = host_seat if isinstance(host_seat, str) else None
        host_home = data.get("host_home")
        self.host_home: str | None = host_home if isinstance(host_home, str) else None
        lobby_name = data.get("lobby_name")
        self.lobby_name: str | None = (
            lobby_name if isinstance(lobby_name, str) and lobby_name else None
        )
        stored_host_name = data.get("host_name")
        self.host_name: str | None = (
            stored_host_name if isinstance(stored_host_name, str) and stored_host_name else None
        )
        listed = data.get("listed")
        self.listed: bool = listed if isinstance(listed, bool) else True
        # Lobby lifecycle (T-0512 attempt 2): "the game started" is a property
        # of THIS lobby (set by POST /game/new, cleared by open/reset), not of
        # whatever players a warm server happens to hold from a previous game.
        # A legacy blob without the field (attempt 3) infers it HERE, in the
        # one place both load paths share: the loaded game has players
        # (``game_in_progress``, from the service state) or seat bindings
        # exist in the blob itself — a resumed running game must stay locked
        # instead of cementing `false` on the next save.
        started = data.get("game_started")
        if isinstance(started, bool):
            self.game_started: bool = started
        else:
            self.game_started = (
                game_in_progress or bool(self._seat_tokens) or self.host_home is not None
            )
        draft = data.get("draft")
        self._draft: Draft | None = draft if isinstance(draft, dict) else None

        def _dropped(account_id: int | None) -> bool:
            # Check on open (T-0871 attempt 2/3): a linked account resolved as
            # deleted/blocked above loses its entry. Unlinked members (None:
            # local, LAN, old saves) are never touched, and ``invalid=None``
            # (no check, lookup failure, empty accounts DB) keeps everyone.
            return account_id is not None and invalid is not None and account_id in invalid

        dropped_tokens: set[str] = set()
        dropped_any = False
        members = data.get("members")
        self._members: dict[str, Member] = {}
        if isinstance(members, list):
            for raw in members:
                if isinstance(raw, dict) and raw.get("member_id") and raw.get("token"):
                    link = self._live_link(str(raw["token"]))
                    if link is None:  # removed since this file was written
                        dropped_tokens.add(str(raw["token"]))
                        continue
                    m = Member(
                        str(raw["member_id"]),
                        str(raw.get("name") or ""),
                        link,
                        account_id=_saved_account_id(raw),
                    )
                    self._members[m.member_id] = m
        # Links rotated by the code before T-0895. No key = nothing repaired yet, ``False`` = only
        # the host's part is missing. Before the drop: a dropped member takes the new link along.
        self._host_link_open = bool(data) and not data.get("links_follow_members")
        repaired = self._host_link_open and (
            "links_follow_members" not in data and self._repair_guest_links()
        )
        lost = data.get("lost_accounts")
        self._lost_accounts: set[int] = (
            {x for x in lost if isinstance(x, int)} if isinstance(lost, list) else set()
        )
        for m in list(self._members.values()):
            if _dropped(m.account_id):
                if self._host_link_open and m.account_id is not None and m in self._seatless():
                    self._lost_accounts.add(m.account_id)
                del self._members[m.member_id]
                dropped_tokens.add(m.token)
                dropped_any = True
        if dropped_tokens:
            # Same effect as kick(): the dropped members' seat tokens die too.
            self._seat_tokens = {
                pid: tok for pid, tok in self._seat_tokens.items() if tok not in dropped_tokens
            }
            if self._draft is not None:
                self._reseat_draft()
        # Spectators (T-0471) live apart from lobby members, so they can never be
        # seated by the draft reseating or counted as players/bots. Saves from
        # before this field simply have none.
        spectators = data.get("spectators")
        self._spectators: dict[str, Member] = {}
        if isinstance(spectators, list):
            for raw in spectators:
                if isinstance(raw, dict) and raw.get("member_id") and raw.get("token"):
                    # Grace on load (T-0512 attempt 2, the simpler option): the
                    # persisted last_seen is stale by construction (touches are
                    # in-memory), so every loaded spectator gets a fresh grace
                    # window instead of being pruned right after a restart.
                    account_id = _saved_account_id(raw)
                    if _dropped(account_id) or self._live_link(str(raw["token"])) is None:
                        dropped_any = True
                        continue
                    watcher = Member(
                        str(raw["member_id"]),
                        str(raw.get("name") or ""),
                        str(raw["token"]),
                        last_seen_at=self._now(),
                        account_id=account_id,
                    )
                    self._spectators[watcher.member_id] = watcher
        if self._host_link_open and not self._host_unnamed:
            repaired = self._repair_host_link() or repaired
        if not self._host_unnamed:
            repaired = self._seat_host() or repaired  # an older save may seat a former host
        self.renewed_links |= {
            pid for pid in self._without_account() if self._seat_tokens[pid] != saved_links[pid]
        }
        if self.host_token != stored_host or dropped_any or repaired or links_ended:
            self._save()

    def _live_link(self, token: str) -> str | None:
        """The link that works today for a saved one; ``None`` = its person was removed."""
        link: str | None = token
        while link is not None and link in self._dead_links:
            link = self._dead_links[link]
        return link

    def _seatless(self) -> list[Member]:
        held = set(self._seat_tokens.values())
        return [m for m in self._members.values() if m.token not in held]

    def _ownerless(self) -> set[str]:
        """Seats whose link belongs to no member: bots, the LAN host, invitations - and links
        rotated by the old code, which left the member with the old one."""
        held = {m.token for m in self._members.values()}
        return {pid for pid, token in self._seat_tokens.items() if token not in held}

    def _draft_owners(self) -> list[object]:
        owners = self._draft.get("owners") if self._draft is not None else None
        return owners if isinstance(owners, list) else []

    def _repair_guest_links(self) -> bool:
        """A file from before T-0895: ``rotate`` gave the seat a new link and left the member with
        the old one, so neither kick nor block found the seat. ``True`` = changed.

        The draft says who sits where: that guest takes over the seat's link, and the old one,
        possibly leaked, is dead for good.
        """
        if not self.game_started:
            return False
        seatless, ownerless = self._seatless(), self._ownerless()
        changed = False
        for i, who in enumerate(self._draft_owners()):
            member = self._members.get(who) if isinstance(who, str) else None
            if member in seatless and member is not None and f"p{i + 1}" in ownerless:
                member.token = self._seat_tokens[f"p{i + 1}"]
                changed = True
        return changed

    def _repair_host_link(self) -> bool:
        """The rest of the repair, once: it needs to know who the host is. ``True`` = changed.

        The host's member takes over the link of the host's seat; if that account is gone or
        blocked, the link dies. Without a draft nobody knows whose a rotated link is: while a
        member lacks a seat, all links that belong to nobody expire, and that can include an
        invitation nobody has used yet. The host sends new ones.
        """
        lost, self._lost_accounts = self._lost_accounts, set()
        self._host_link_open = False
        before = dict(self._seat_tokens)
        adopted = False
        if self.game_started:
            member, home = self._host_member(), self.host_home
            if home is not None and home in self._ownerless():
                if member is not None and member in self._seatless():
                    member.token = self._seat_tokens[home]
                    adopted = True
                elif self._account_table and lost and self.host_account_id in (None, *lost):
                    # ``None``: the account was deleted, so the database names no host any more.
                    del self._seat_tokens[home]
            if not self._draft_owners() and (lost or self._seatless()):
                for player_id in self._ownerless() - {self.host_home, self.host_seat}:
                    del self._seat_tokens[player_id]
        return adopted or self._seat_tokens != before

    @_locked
    def to_json(self) -> str:
        """Stan rejestru do zapisu w pliku partii."""
        return json.dumps(
            {
                "network": self.network,
                "host_token": self.host_token,
                "seats": self._seat_tokens,
                "host_seat": self.host_seat,
                "members": [vars(m) for m in self._members.values()],
                "spectators": [vars(m) for m in self._spectators.values()],
                "host_home": self.host_home,
                "lobby_name": self.lobby_name,
                "host_name": self.host_name,
                "listed": self.listed,
                "game_started": self.game_started,
                "links_follow_members": not self._host_link_open,
                "lost_accounts": sorted(self._lost_accounts),
                "dead_links": self._dead_links,
                "renewed_links": sorted(self.renewed_links),
                "draft": self._draft,
            }
        )

    def _save(self) -> None:
        if self._persist is not None:
            self._persist(self.to_json())
        if self.on_change is not None:
            self.on_change()

    # --- Odczyt tożsamości -------------------------------------------------------------

    @_locked
    def resolve(
        self, token: str | None, *, local: bool = False, prune: bool = True
    ) -> Identity | None:
        """Token / pochodzenie → tożsamość; ``None`` = obcy bez ważnego tokenu (→ 401/403).

        Tryb lokalny: ten komputer = operator (``LOCAL``), obcy — brak dostępu.
        Tryb sieciowy: ważny token wygrywa (także na tym komputerze — test kilku kart),
        bez tokenu ten komputer = host (z ewentualnym miejscem ``host_seat``).

        ``prune=False`` (attempt 4 item 3): hub/account routes resolving on the
        default table must not prune spectators there — pruning persists seats
        (a store write) and would run on the event loop for those paths. An
        already-expired spectator is still refused (and not refreshed) on those
        paths (T-0871); only the write is deferred to the next pruning request.
        """
        if not self.network:
            return LOCAL if local else None
        if prune:
            self._prune_expired_spectators(self._now())
        if token:
            if _token_matches(token, self.bot_token):
                return BOT
            if _token_matches(token, self.host_token):
                return self._host()
            member = next(
                (m for m in self._members.values() if _token_matches(token, m.token)),
                None,
            )
            member_id = member.member_id if member is not None else None
            linked_account = member.account_id if member is not None else None
            for player_id, seat_token in self._seat_tokens.items():
                if _token_matches(token, seat_token):
                    host = player_id == self.host_seat
                    self.renewed_links.discard(player_id)  # in memory, like the presence below
                    return Identity(
                        network=True,
                        player_id=player_id,
                        host=host,
                        member_id=member_id,
                        account_id=linked_account,
                    )
            if member_id is not None:
                return Identity(network=True, member_id=member_id, account_id=linked_account)
            watcher = next(
                (
                    w
                    for w in self._spectators.values()
                    if _token_matches(token, w.token)
                ),
                None,
            )
            if watcher is not None:
                # An expired watcher is neither accepted nor refreshed (T-0871):
                # with prune=False the hub/account paths must not write, but a
                # stale tab polling them must not keep the slot alive either —
                # the entry stays for the next pruning (game) request to drop.
                moment = self._now()
                if _spectator_expired(watcher, moment):
                    return self._host() if local else None
                # Presence (T-0512): an authenticated request is the viewer's
                # heartbeat. In-memory only — saving here would churn the
                # save file (and mark every socket stale) on each request.
                watcher.last_seen_at = moment
                return Identity(
                    network=True,
                    member_id=watcher.member_id,
                    spectator=True,
                    account_id=watcher.account_id,
                )
        return self._host() if local else None

    def _host(self) -> Identity:
        return Identity(network=True, player_id=self.host_seat, host=True)

    # --- Lobby ------------------------------------------------------------------------

    @_locked
    def set_network(self, enabled: bool) -> None:
        """Otwiera/zamyka lobby (tryb sieciowy). Zamknięte = tylko ten komputer.

        Public mode (T-0831): the network cannot be turned off; closing the lobby is a no-op.
        """
        if self.public and not enabled:
            return
        self.network = enabled
        self._save()

    @_locked
    def set_lobby_info(
        self,
        *,
        name: str | None = None,
        host_name: str | None = None,
        listed: bool | None = None,
    ) -> None:
        """Advertised lobby facts: name, host name, listed (``None`` keeps the stored value)."""
        if name is not None:
            self.lobby_name = clean_name(name)
        if host_name is not None:
            self.host_name = clean_name(host_name)
        if listed is not None:
            self.listed = listed
        self._save()

    @property
    def in_game(self) -> bool:
        """The game is seated: the host has a home seat or a member token is bound to a seat."""
        with self._lock:
            return self.host_home is not None or bool(self._seat_tokens)

    @property
    def shared(self) -> bool:
        """Other people play or watch here. "Solo vs bots" opens a lobby too, but only the host
        sits in it; a public server always counts."""
        with self._lock:
            others = self._members or self._spectators or self._seat_tokens
            return self.public or (self.network and bool(others))

    @_locked
    def members(self) -> list[Member]:
        return list(self._members.values())

    @_locked
    def member_seat(self, member_id: str) -> str | None:
        """Miejsce (``player_id``) przypisane członkowi lobby, jeśli gra już wystartowała."""
        member = self._members.get(member_id)
        if member is None:
            return None
        return next((pid for pid, tok in self._seat_tokens.items() if tok == member.token), None)

    @_locked
    def member_for_account(self, account_id: int) -> Member | None:
        """The lobby member (else spectator) linked to a login account (T-0835)."""
        return next(
            (m for m in self._members.values() if m.account_id == account_id),
            None,
        ) or next(
            (w for w in self._spectators.values() if w.account_id == account_id),
            None,
        )

    def _host_member(self) -> Member | None:
        """The table host's own member entry: the person behind ``"host"`` in the draft."""
        if self.host_account_id is None:
            return None
        return next(
            (m for m in self._members.values() if m.account_id == self.host_account_id), None
        )

    def _seat_host(self) -> bool:
        """In a running game the host's seat is the seat of the host's account (R44 44.5b, T-0932).

        ``resolve`` gives host rights to whoever holds the link of ``host_seat``, so it must never
        stay with a former host or go to the next owner of their seat. ``True`` = changed. A host
        who never joined has no seat here. The test mode of a seated host stays as it is.
        """
        if not self._account_table or not self.in_game:
            return False
        host = self._host_member()
        seat = self.member_seat(host.member_id) if host is not None else None
        if seat is not None and seat == self.host_home:
            return False
        changed = (self.host_seat, self.host_home) != (seat, seat)
        self.host_seat = self.host_home = seat
        return changed

    @_locked
    def set_host_account(self, account_id: int | None) -> None:
        """The account that hosts this table (T-0884): its member IS the draft's ``"host"``.

        A new host who already picked a seat keeps it and the seat of the previous host is
        freed; one without a seat takes it over. ``None`` = the host left without a successor.
        """
        previous = self.host_account_id
        self.host_account_id = account_id
        self._host_unnamed = False
        repaired = self._host_link_open
        if repaired:
            self._repair_host_link()  # only now it is known who the host is
        moved = self._seat_host()
        if previous == account_id:
            if repaired or moved:
                self._save()
            return
        member = self._host_member()
        if self._draft is not None:
            owners: list[str | None] = self._draft["owners"]
            own = member.member_id if member is not None and member.member_id in owners else None
            if "host" in owners and (own is not None or previous is not None):
                old = owners.index("host")
                self._draft["slots"][old]["name"] = ""  # not the previous host's any more
                if own is not None:
                    owners[old] = None
            if own is not None:
                owners[owners.index(own)] = "host"
        self._reseat_draft()
        self._save()

    @_locked
    def kick_account(self, account_id: int) -> bool:
        """Remove an account's member AND spectator with their links for good (T-0835 severing)."""
        linked = [
            m.member_id
            for m in (*self._members.values(), *self._spectators.values())
            if m.account_id == account_id
        ]
        for member_id in linked:
            self.remove(member_id)
        return bool(linked)

    @_locked
    def join(self, name: str, *, account_id: int | None = None) -> Member:
        """Nowy członek lobby. Raises: ``ValueError`` (lobby zamknięte / pełne / złe imię).

        With an ``account_id`` (T-0835), re-joining returns that account's existing
        member — same token — instead of taking a second seat, even from another
        browser or a double click, and even after the game started.
        """
        if account_id is not None:
            existing = next(
                (m for m in self._members.values() if m.account_id == account_id), None
            )
            if existing is not None:
                return existing
        clean = clean_name(name)
        if not self.network:
            raise ValueError("No network game is open on this server.")
        if lobby_draft.milty_preparing(self._draft):
            # T-0599 attempt 2: the prepared Milty lobby opens to guests only
            # after accept (R44 44.5c) — refuse every join until then.
            raise ValueError("The host is still preparing the Milty draft.")
        if not clean:
            raise ValueError("Enter your name.")
        if len(self._members) >= MAX_MEMBERS:
            raise ValueError("The lobby is full.")
        member = Member(
            member_id=f"m{secrets.token_hex(4)}",
            name=clean,
            token=_new_token(),
            account_id=account_id,
        )
        self._members[member.member_id] = member
        self._reseat_draft()
        self._save()
        return member

    def _prune_expired_spectators(self, now: float) -> int:
        """Drop spectators silent for over the grace period (T-0512); caller holds the lock."""
        expired = [
            member_id
            for member_id, watcher in self._spectators.items()
            if _spectator_expired(watcher, now)
        ]
        for member_id in expired:
            del self._spectators[member_id]
        if expired:
            self._save()
        return len(expired)

    @_locked
    def prune_expired_spectators(self, *, now: float | None = None) -> int:
        """Expire gone spectators (T-0512); returns how many slots were freed."""
        return self._prune_expired_spectators(self._now() if now is None else now)

    @_locked
    def touch_spectator(self, member_id: str | None, *, now: float | None = None) -> None:
        """Note a spectator's presence now (T-0512; in-memory, no save churn)."""
        if member_id is None:
            return
        watcher = self._spectators.get(member_id)
        if watcher is not None:
            watcher.last_seen_at = self._now() if now is None else now

    @_locked
    def watch(
        self,
        name: str,
        *,
        token: str | None = None,
        now: float | None = None,
        account_id: int | None = None,
    ) -> Member:
        """A spectator joins a running game to watch (T-0471). Raises: ``ValueError``.

        Spectators are stored apart from lobby members: they never own a draft
        slot, never count toward seats or bots, and get no reseating. Whether a
        game is actually running is the caller's check (``POST /lobby/watch``).

        Re-sending an existing watch ``token`` returns that same spectator
        (a reconnecting client must not pile up duplicates) and links it to
        the account that now sends it; a token of another account counts for
        nothing. Beyond ``MAX_SPECTATORS`` new watchers are refused.
        """
        moment = self._now() if now is None else now
        self._prune_expired_spectators(moment)
        if not self.network:
            raise ValueError("No network game is open on this server.")
        if token:
            existing = next(
                (
                    watcher
                    for watcher in self._spectators.values()
                    if _token_matches(token, watcher.token)
                    and (account_id is None or watcher.account_id in (None, account_id))
                ),
                None,
            )
            if existing is not None:
                existing.last_seen_at = moment
                if account_id is not None and existing.account_id is None:
                    existing.account_id = account_id
                    self._save()
                return existing
        if account_id is not None:
            linked = next(
                (w for w in self._spectators.values() if w.account_id == account_id), None
            )
            if linked is not None:
                linked.last_seen_at = moment
                return linked
        clean = clean_name(name)
        if not clean:
            raise ValueError("Enter your name.")
        if len(self._spectators) >= MAX_SPECTATORS:
            raise ValueError("Too many spectators are already watching this game.")
        watcher = Member(
            member_id=f"s{secrets.token_hex(4)}",
            name=clean,
            token=_new_token(),
            last_seen_at=moment,
            account_id=account_id,
        )
        self._spectators[watcher.member_id] = watcher
        self._save()
        return watcher

    @_locked
    def spectators(self) -> list[Member]:
        return list(self._spectators.values())

    @_locked
    def spectator_count(self) -> int:
        return len(self._spectators)

    @_locked
    def remove(self, member_id: str) -> None:
        """Somebody else ends this membership: the link stays dead in older saves too (T-0932)."""
        gone = self._members.get(member_id) or self._spectators.get(member_id)
        if gone is not None:
            self._dead_links[gone.token] = None
        self.kick(member_id)

    @_locked
    def kick(self, member_id: str) -> None:
        """Usuwa członka lobby (jego token przestaje działać, także jako token miejsca)."""
        member = self._members.pop(member_id, None)
        watcher = self._spectators.pop(member_id, None)
        if member is not None:
            self._seat_tokens = {
                pid: tok for pid, tok in self._seat_tokens.items() if tok != member.token
            }
            self._reseat_draft()
            self._save()
        elif watcher is not None:
            self._save()

    @_locked
    def leave(self, identity: Identity) -> None:
        """Guest leaves the lobby: their seat, draft slot and name are freed (RULES.md 44.5b).

        Raises: ``ValueError`` when the host has to close the lobby instead, or when the
        started game already seated this guest (a closed tab must not lose a seat).
        """
        if identity.spectator and identity.member_id in self._spectators:
            del self._spectators[identity.member_id]
            self._save()
            return
        if identity.host or identity.member_id is None:
            raise ValueError("The host closes the lobby instead.")
        if self.member_seat(identity.member_id) is not None:
            raise ValueError("The game has already started - your seat is kept.")
        self.kick(identity.member_id)

    # --- Wspólny szkic kreatora (lobby na żywo, ``lobby_draft``) ------------------------

    @_locked
    def reset_lobby(self) -> None:
        """Nowe lobby („Play"): bez gości, miejsc i szkicu — stare tokeny gości wygasają."""
        self._members = {}
        self._spectators = {}
        self._seat_tokens = {}
        self.renewed_links = set()
        self.host_seat = None
        self.host_home = None
        self.lobby_name = None
        self.host_name = None
        self.listed = True
        self.game_started = False
        self._draft = None
        self._save()

    @_locked
    def mark_game_started(self) -> None:
        """POST /game/new created the game from this lobby: join/chat/draft lock (T-0512)."""
        self.game_started = True
        self._save()

    @_locked
    def clear_game_started(self) -> None:
        """A fresh lobby lifecycle (``POST /lobby/open``): edits open again (T-0512)."""
        if self.game_started:
            self.game_started = False
            self._save()

    @_locked
    def set_draft(self, raw: Draft) -> None:
        """Host wysyła pełny szkic (start lobby, zmiana liczby graczy). Raises: ``ValueError``."""
        version = int(self._draft.get("version", 0)) if self._draft else 0
        # The stored draft travels along so a PUT cannot change a fixed field (T-0533).
        draft = lobby_draft.new_draft(raw, version, self._draft)
        self._normalize_owners(draft)
        self._draft = draft
        self._save()

    @_locked
    def patch_draft(self, identity: Identity, patch: Draft) -> None:
        """Zmiana szkicu: host — wszystko, gość — swój slot. Raises: ``ValueError``,
        ``DraftPermissionError``."""
        if self._draft is None:
            raise ValueError("The host has not set up the game yet.")
        who = "host" if identity.host else (identity.member_id or "")
        draft = lobby_draft.apply_patch(self._draft, who, identity.host, patch)
        self._normalize_owners(draft)
        self._draft = draft
        self._save()

    @_locked
    def draft_view(self) -> Draft | None:
        """Szkic dla klientów, z imionami właścicieli slotów (``ownerNames``)."""
        if self._draft is None:
            return None
        names = self._member_names()
        owners: list[str | None] = self._draft["owners"]
        return {**self._draft, "ownerNames": [names.get(o) if o else None for o in owners]}

    @_locked
    def bind_from_draft(self) -> None:
        """Start gry z lobby: właściciel slotu ``i`` siada jako gracz ``p{i+1}``."""
        if self._draft is None:
            return
        self._reseat_draft()  # an older save may hold two seats for the host
        owners: list[str | None] = self._draft["owners"]
        self.bind({f"p{i + 1}": who for i, who in enumerate(owners) if who})

    def _member_names(self) -> dict[str, str]:
        return {m.member_id: m.name for m in self._members.values()}

    def _normalize_owners(self, draft: Draft) -> None:
        """One person, one seat: the table host sits as ``"host"``, never as a guest too."""
        names = self._member_names()
        host = self._host_member()
        host_name = names.pop(host.member_id) if host is not None else None
        lobby_draft.normalize_owners(draft, names, host_name)

    def _reseat_draft(self) -> None:
        if self._draft is not None:
            self._normalize_owners(self._draft)
            self._draft["version"] = int(self._draft.get("version", 0)) + 1

    @_locked
    def bind(self, assignments: dict[str, str]) -> None:
        """Przypisuje miejsca: ``{player_id: member_id | "host"}`` (start gry z lobby).

        Członek dostaje miejsce pod SWOIM tokenem (nie musi niczego klikać); ``host`` siada
        jako ten gracz. Raises: ``ValueError`` dla nieznanego członka.

        At a table with accounts the host's own token takes the ``host`` seat, and one account
        gets one seat (``ValueError`` otherwise).
        """
        host = self._host_member()
        holders = [host if w == "host" else self._members.get(w) for w in assignments.values()]
        linked = [m.account_id for m in holders if m is not None and m.account_id is not None]
        if len(linked) != len(set(linked)):
            raise ValueError("One account can only take one seat.")
        for who in assignments.values():  # all of them first: a refusal changes nothing
            if who != "host" and who not in self._members:
                raise ValueError(f"Unknown lobby member: {who}")
        for player_id, who in assignments.items():
            if who == "host":
                self.host_seat = player_id
                self.host_home = player_id  # „moje miejsce" — powrót z trybu testowego
                if host is not None:
                    self._seat_tokens[player_id] = host.token
                continue
            self._seat_tokens[player_id] = self._members[who].token
        self._save()

    # --- Zarządzanie miejscami (host) ---------------------------------------------------

    @_locked
    def seat_tokens(self, player_ids: list[str]) -> dict[str, str]:
        """Tokeny dla podanych graczy (brakujące są tworzone; usunięci gracze tracą token)."""
        before = dict(self._seat_tokens)
        self._seat_tokens = {
            pid: self._seat_tokens.get(pid) or _new_token() for pid in player_ids
        }
        if self._seat_tokens != before:
            self._save()
        return dict(self._seat_tokens)

    @_locked
    def existing_seat_tokens(self, player_ids: list[str]) -> dict[str, str]:
        """Tokeny istniejących miejsc (brakujące = ``""``; NIE tworzy ani nie zapisuje).

        Dla GET ``/network/seats`` — odczyt bez skutków ubocznych (H10). Tworzenie
        tokenów należy do POST ``/network/seats``, ``rotate`` i ``bind``.
        """
        return {pid: self._seat_tokens.get(pid, "") for pid in player_ids}

    @_locked
    def rotate(self, player_id: str) -> str:
        """Nowy token miejsca (stary link przestaje działać — np. wyciekł)."""
        new = self._new_link(player_id)
        self._save()
        return new

    @_locked
    def renew_open_links(self) -> None:
        """A new link for every seat on which no account sits (user decision 2026-12-25, R44
        44.5b): the host who is gone has seen the old ones."""
        for player_id in self._without_account():
            self._new_link(player_id)
            self.renewed_links.add(player_id)
        self._save()

    def _without_account(self) -> list[str]:
        """Seats with a link on which no account sits: the link alone opens them."""
        accounts = {m.token for m in self._members.values() if m.account_id is not None}
        return [pid for pid, token in self._seat_tokens.items() if token not in accounts]

    def _new_link(self, player_id: str) -> str:
        """The member behind the seat moves to the new token too: kick, block and coming back by
        account all find the seat through ``Member.token``."""
        old, new = self._seat_tokens.get(player_id), _new_token()
        if old is not None:
            self._dead_links[old] = new
        for member in self._members.values():
            if member.token == old:
                member.token = new
        self._seat_tokens = {
            pid: new if token == old else token for pid, token in self._seat_tokens.items()
        }
        self._seat_tokens[player_id] = new
        return new

    @_locked
    def set_host_seat(self, player_id: str | None) -> None:
        """Host siada przy stole jako ``player_id`` (``None`` = operator bez miejsca)."""
        self.host_seat = player_id
        self._save()

    @_locked
    def persist_now(self) -> None:
        """Zapisuje rejestr do BIEŻĄCEGO pliku partii (np. po przejściu do nowego pliku)."""
        self._save()

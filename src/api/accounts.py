"""Accounts, invite links and login sessions (T-0832, docs/plans/online-beta.md).

Storage is one SQLite file next to the saves (``saves/accounts.sqlite`` by default —
deliberately NOT ``*.db``, which ``SaveManager`` globs as game saves; the path is
injectable so tests never touch the real saves). Standard library only:
``hashlib.scrypt`` passwords (16-byte random salt, parameters stored with the hash
so they can be raised later), ``secrets`` tokens, ``hmac.compare_digest``. Only
hashes of session and invite tokens are stored; a raw token exists only in the
response that hands it out.

Concurrency rules (review T-0832 attempt 4): scrypt hashing/verification always
runs OUTSIDE the store lock and outside any transaction. Login attempts on one
nick are serialised by an in-process per-nick lock (there is one server process)
held around check locked_until -> verify password -> record the result, so
parallel guesses cannot slip past the threshold and no half-finished attempt row
can exist; different nicks never wait for each other. The lock map keeps only
nicks with an attempt in flight: at most two threads per nick are admitted (one
running and at most one waiting, which waits up to
``THROTTLE_LOCK_WAIT_SECONDS`` and then gets 429; further arrivals get 429 at
once), so a flood on one nick cannot pin the threadpool and a double-submitted
login still completes within the wait. That bound is per nick only; many
different nicks from one address meet ``SourceThrottle``. The final write
transaction re-checks the stored hash, that the account still exists and that it
is not blocked before opening a session. Session resolution is one read-only JOIN
query with no lock and no transaction. The clock is injected (``now``); expiry
and the login throttle run on it, never on a wall-clock read inside the store.

Throttle bound: per-nick failures lock with exponential backoff (5 failures ->
60 s, then 120 s, 240 s, ... capped at ``THROTTLE_MAX_SECONDS`` = 900 s and at
``THROTTLE_WINDOW_SECONDS`` = 1 h from the first lock), and the counter fully
decays after that window, so a stranger cannot lock a nick forever in one
stretch. An exception during verification records nothing; a right password on
a blocked account counts nothing; unblock clears the nick's row. Remaining
limit, documented: a determined stranger can re-lock a nick in each new
window; an admin password reset clears the counter. Expiry pruning keeps the
attempts table bounded to roughly one window of keys.

An account is a login identity, not a seat: seat tokens (``src/api/seats.py``)
stay the in-game layer.
"""

from __future__ import annotations

import argparse
import getpass
import hashlib
import hmac
import secrets
import sqlite3
import sys
import threading
import time
import unicodedata
from collections.abc import Callable, Collection, Iterator
from contextlib import closing, contextmanager
from dataclasses import dataclass
from pathlib import Path

SESSION_COOKIE = "custodian_session"
"""Name of the httpOnly login-session cookie."""

GAME_RECORDS_LIMIT = 100
"""Finished games in one history list; the newest ones."""

DEFAULT_ACCOUNTS_PATH = Path("saves/accounts.sqlite")
"""Default store location (next to the saves, outside the ``*.db`` save glob)."""

SESSION_TTL_SECONDS = 30 * 24 * 3600.0
INVITE_TTL_SECONDS = 7 * 24 * 3600.0
MIN_PASSWORD_LENGTH = 8
MAX_NICK_LENGTH = 32
THROTTLE_THRESHOLD = 5
THROTTLE_BASE_SECONDS = 60.0
THROTTLE_MAX_SECONDS = 900.0
THROTTLE_WINDOW_SECONDS = 3600.0
"""Cap on one continuous lockout stretch per nick, from its first lock."""
THROTTLE_LOCK_WAIT_SECONDS = 2.0
"""Max wait for another attempt already in progress on the same nick (then 429)."""

SOURCE_FAILURE_LIMIT = 30
"""Failed logins and registrations one address may make per window: far above a few friends
behind one router who mistype a password."""
SOURCE_WINDOW_SECONDS = 600.0
MAX_SOURCES = 4096

_SCRYPT_N = 16384
_SCRYPT_R = 8
_SCRYPT_P = 1
_SCRYPT_DKLEN = 32
_SALT_BYTES = 16

_SCHEMA = """
CREATE TABLE IF NOT EXISTS accounts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nick TEXT NOT NULL,
    nick_lower TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    is_admin INTEGER NOT NULL DEFAULT 0,
    blocked INTEGER NOT NULL DEFAULT 0,
    created_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS invites (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    token_hash TEXT NOT NULL UNIQUE,
    created_by INTEGER REFERENCES accounts(id) ON DELETE SET NULL,
    created_at REAL NOT NULL,
    expires_at REAL NOT NULL,
    used_at REAL,
    used_by INTEGER REFERENCES accounts(id) ON DELETE SET NULL,
    revoked_at REAL
);
CREATE TABLE IF NOT EXISTS sessions (
    token_hash TEXT PRIMARY KEY,
    account_id INTEGER NOT NULL REFERENCES accounts(id) ON DELETE CASCADE,
    created_at REAL NOT NULL,
    expires_at REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS sessions_account ON sessions(account_id);
CREATE INDEX IF NOT EXISTS sessions_expires_at ON sessions(expires_at);
CREATE TABLE IF NOT EXISTS login_attempts (
    nick_lower TEXT PRIMARY KEY,
    failures INTEGER NOT NULL DEFAULT 0,
    locked_until REAL NOT NULL DEFAULT 0,
    first_lock_at REAL NOT NULL DEFAULT 0,
    updated_at REAL NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS login_attempts_prune
    ON login_attempts(locked_until, updated_at);
CREATE TABLE IF NOT EXISTS game_tables (
    table_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    creator_account_id INTEGER REFERENCES accounts(id) ON DELETE SET NULL,
    host_account_id INTEGER REFERENCES accounts(id) ON DELETE SET NULL,
    visibility TEXT NOT NULL,
    closing INTEGER NOT NULL DEFAULT 0,
    save_name TEXT,
    created_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS table_invites (
    table_id TEXT NOT NULL REFERENCES game_tables(table_id) ON DELETE CASCADE,
    account_id INTEGER NOT NULL REFERENCES accounts(id) ON DELETE CASCADE,
    created_at REAL NOT NULL,
    PRIMARY KEY (table_id, account_id)
);
CREATE INDEX IF NOT EXISTS table_invites_account ON table_invites(account_id);
CREATE TABLE IF NOT EXISTS game_records (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    table_id TEXT NOT NULL,
    save_name TEXT NOT NULL,
    end_seq INTEGER NOT NULL,
    table_name TEXT NOT NULL,
    visibility TEXT NOT NULL,
    ended_at REAL NOT NULL,
    rounds INTEGER NOT NULL,
    UNIQUE (table_id, save_name)
);
CREATE TABLE IF NOT EXISTS game_record_players (
    record_id INTEGER NOT NULL REFERENCES game_records(id) ON DELETE CASCADE,
    position INTEGER NOT NULL,
    account_id INTEGER REFERENCES accounts(id) ON DELETE SET NULL,
    nick TEXT NOT NULL,
    covered_by_bot INTEGER NOT NULL,
    faction TEXT,
    victory_points INTEGER,
    place INTEGER NOT NULL,
    winner INTEGER NOT NULL,
    PRIMARY KEY (record_id, position)
);
CREATE INDEX IF NOT EXISTS game_record_players_account ON game_record_players(account_id);
"""


class AccountError(ValueError):
    """Base for account failures; routers map ``status_code`` onto HTTP."""

    status_code = 422


class AccountNotFoundError(AccountError):
    status_code = 404


class InvalidCredentialsError(AccountError):
    """Unknown nick or wrong password (one message, no enumeration)."""

    status_code = 401


class TableNotFoundError(AccountError):
    status_code = 404


class BlockedAccountError(AccountError):
    status_code = 403


class ThrottledError(AccountError):
    """Too many failed logins for this nick; retry after the backoff."""

    status_code = 429


@dataclass(frozen=True)
class Account:
    """A login identity. Never carries the password hash."""

    id: int
    nick: str
    is_admin: bool = False
    blocked: bool = False
    created_at: float = 0.0


TABLE_VISIBILITIES = ("public", "private")
# No persisted-state API (attempt 2): the live state is derived from the table's
# own save/registry at read time, and the save is found by directory on reopen.


@dataclass(frozen=True)
class TableMeta:
    """Persisted facts of one lobby table (T-0835); the game itself lives in its save."""

    table_id: str
    name: str
    visibility: str
    created_at: float
    creator_account_id: int | None = None
    host_account_id: int | None = None
    closing: bool = False
    """Durably closing (attempt 3): set before the DELETE/leave/sever answer, so a
    restart skips the table and finishes the cleanup instead of resurrecting it."""
    save_name: str | None = None
    invited_account_ids: tuple[int, ...] = ()

    def visible_to(self, account_id: int, *, is_admin: bool = False) -> bool:
        return (
            is_admin
            or self.visibility == "public"
            or account_id in (self.creator_account_id, self.host_account_id)
            or account_id in self.invited_account_ids
        )


@dataclass(frozen=True)
class GameRecordPlayer:
    """One seat of a finished game (T-0841)."""

    nick: str
    place: int
    account_id: int | None = None
    covered_by_bot: bool = False
    """A bot finished the game for this person (RULES 65.10)."""
    faction: str | None = None
    victory_points: int | None = None
    """``None`` = eliminated before the end."""
    winner: bool = False

    @property
    def name(self) -> str:
        return f"bot (for {self.nick})" if self.covered_by_bot else self.nick


@dataclass(frozen=True)
class GameRecord:
    """One finished game (T-0841). Copies the table's facts: it outlives the table."""

    table_id: str
    save_name: str
    """With ``table_id`` the game's identity: every game of a table has its own save."""
    end_seq: int
    """History step at which the game ended; a new end of the same game has a new one."""
    table_name: str
    visibility: str
    rounds: int
    players: tuple[GameRecordPlayer, ...]
    ended_at: float | None = None
    """``None`` when saving = now."""
    id: int = 0


@dataclass(frozen=True)
class Invite:
    """One invite link by its stored facts (the raw token is never stored)."""

    id: int
    created_at: float
    expires_at: float
    created_by: int | None = None
    used_at: float | None = None
    used_by: int | None = None
    revoked_at: float | None = None

    @property
    def status(self) -> str:
        if self.revoked_at is not None:
            return "revoked"
        if self.used_at is not None:
            return "used"
        return "open"


def _hash_password(password: str) -> str:
    salt = secrets.token_bytes(_SALT_BYTES)
    digest = hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt,
        n=_SCRYPT_N,
        r=_SCRYPT_R,
        p=_SCRYPT_P,
        dklen=_SCRYPT_DKLEN,
        maxmem=64 * 1024 * 1024,
    )
    return f"scrypt${_SCRYPT_N}${_SCRYPT_R}${_SCRYPT_P}${salt.hex()}${digest.hex()}"


def _verify_password(password: str, stored: str) -> bool:
    try:
        scheme, n, r, p, salt_hex, digest_hex = stored.split("$", 5)
        if scheme != "scrypt":
            return False
        expected = bytes.fromhex(digest_hex)
        candidate = hashlib.scrypt(
            password.encode("utf-8"),
            salt=bytes.fromhex(salt_hex),
            n=int(n),
            r=int(r),
            p=int(p),
            dklen=len(expected),
            maxmem=64 * 1024 * 1024,
        )
    except (ValueError, OverflowError):
        return False
    return hmac.compare_digest(candidate, expected)


_DUMMY_HASH: str | None = None


def _dummy_hash() -> str:
    """Lazily built hash verified against for unknown nicks (timing parity)."""
    global _DUMMY_HASH
    if _DUMMY_HASH is None:
        _DUMMY_HASH = _hash_password(secrets.token_urlsafe(18))
    return _DUMMY_HASH


def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def clean_nick(raw: str) -> str:
    """NFKC-normalise, collapse whitespace, cap length. Raises: ``AccountError``."""
    nick = " ".join(unicodedata.normalize("NFKC", raw).split())[:MAX_NICK_LENGTH]
    if not nick:
        raise AccountError("Enter a nick.")
    return nick


def _nick_key(nick: str) -> str:
    return clean_nick(nick).casefold()


def _check_password(password: str) -> None:
    if len(password) < MIN_PASSWORD_LENGTH:
        raise AccountError(f"The password must be at least {MIN_PASSWORD_LENGTH} characters long.")


def _account_from(row: sqlite3.Row) -> Account:
    return Account(
        id=int(row["id"]),
        nick=str(row["nick"]),
        is_admin=bool(row["is_admin"]),
        blocked=bool(row["blocked"]),
        created_at=float(row["created_at"]),
    )


def _invite_from(row: sqlite3.Row) -> Invite:
    return Invite(
        id=int(row["id"]),
        created_at=float(row["created_at"]),
        expires_at=float(row["expires_at"]),
        created_by=int(row["created_by"]) if row["created_by"] is not None else None,
        used_at=float(row["used_at"]) if row["used_at"] is not None else None,
        used_by=int(row["used_by"]) if row["used_by"] is not None else None,
        revoked_at=float(row["revoked_at"]) if row["revoked_at"] is not None else None,
    )


class SourceThrottle:
    """Failed logins and registrations per source address, whatever the nick (T-0884).

    In memory only. An attempt is counted BEFORE the password is checked and given back unless
    it failed, so parallel guesses cannot slip past the limit and a success is free.
    """

    def __init__(self, now: Callable[[], float]) -> None:
        self._now = now
        self._lock = threading.Lock()
        # source -> [window start, attempts], oldest window first
        self._windows: dict[str, list[float]] = {}

    @contextmanager
    def attempt(self, source: str) -> Iterator[None]:
        """Wraps one attempt. Raises ``ThrottledError`` when the source is over its limit."""
        window = self._take(source)
        failed = False
        try:
            yield
        except AccountError as exc:
            failed = not isinstance(exc, ThrottledError)  # refused by the nick limit: no guess
            raise
        finally:
            if not failed:
                with self._lock:
                    window[1] -= 1

    def _take(self, source: str) -> list[float]:
        now = self._now()
        with self._lock:
            while self._windows:
                oldest = next(iter(self._windows))
                if now - self._windows[oldest][0] < SOURCE_WINDOW_SECONDS:
                    break
                del self._windows[oldest]
            window = self._windows.get(source)
            if window is None:
                # shortcut: 4096 addresses at once push out the oldest one early; a limit in
                # front of the server is the answer to an attack of that size.
                if len(self._windows) >= MAX_SOURCES:
                    del self._windows[next(iter(self._windows))]
                window = self._windows[source] = [now, 0]
            if window[1] >= SOURCE_FAILURE_LIMIT:
                raise ThrottledError("Too many failed attempts; try again later.")
            window[1] += 1
            return window


class _NickLockEntry:
    __slots__ = ("lock", "users")

    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.users = 0


class AccountStore:
    """SQLite account store: accounts, invites, sessions, login throttle.

    ``path`` is a file path (its parent directory is created once, here) or
    ``":memory:"``. ``now`` is the injected clock (seconds).
    """

    def __init__(self, path: Path | str, *, now: Callable[[], float]) -> None:
        self._now = now
        self._lock = threading.RLock()
        self._nick_locks_meta = threading.Lock()
        self._nick_locks: dict[str, _NickLockEntry] = {}
        self.sources = SourceThrottle(now)
        self._memory_uri: str | None = None
        self._anchor: sqlite3.Connection | None = None
        self._path: Path | None = None
        if str(path) == ":memory:":
            self._memory_uri = f"file:accounts-{secrets.token_hex(8)}?mode=memory&cache=shared"
            self._anchor = self._connect()
        else:
            self._path = Path(path)
            self._path.parent.mkdir(parents=True, exist_ok=True)
        with closing(self._connect()) as conn:
            conn.executescript(_SCHEMA)
            # Migration (attempt 3): a game_tables table from before the `closing`
            # column existed gains it here; CREATE IF NOT EXISTS alone never adds
            # columns to an existing table.
            columns = {str(r["name"]) for r in conn.execute("PRAGMA table_info(game_tables)")}
            if "closing" not in columns:
                conn.execute(
                    "ALTER TABLE game_tables ADD COLUMN closing INTEGER NOT NULL DEFAULT 0"
                )
            conn.commit()

    def close(self) -> None:
        with self._lock:
            if self._anchor is not None:
                self._anchor.close()
                self._anchor = None

    def _connect(self) -> sqlite3.Connection:
        # ``check_same_thread=False``: writes are serialized by the store lock, and
        # the app lifespan may close the in-memory anchor on another thread.
        if self._memory_uri is not None:
            conn = sqlite3.connect(
                self._memory_uri, uri=True, timeout=30.0, check_same_thread=False
            )
        else:
            assert self._path is not None
            conn = sqlite3.connect(str(self._path), timeout=30.0, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("PRAGMA busy_timeout = 5000")
        return conn

    @contextmanager
    def _tx(self) -> Iterator[sqlite3.Connection]:
        """One immediate write transaction under the store lock; prunes expiry first."""
        with self._lock, closing(self._connect()) as conn:
            conn.execute("BEGIN IMMEDIATE")
            try:
                self._prune(conn, self._now())
                yield conn
            except BaseException:
                conn.rollback()
                raise
            conn.commit()

    def _prune(self, conn: sqlite3.Connection, now: float) -> None:
        """Drop expired sessions and attempt rows stale beyond the throttle window."""
        conn.execute("DELETE FROM sessions WHERE expires_at <= ?", (now,))
        conn.execute(
            "DELETE FROM login_attempts WHERE locked_until <= ? AND updated_at < ?",
            (now, now - THROTTLE_WINDOW_SECONDS),
        )

    def _read_row(self, sql: str, params: tuple[object, ...]) -> sqlite3.Row | None:
        """One read-only query: no lock, no transaction (safe on the event loop's thread)."""
        with closing(self._connect()) as conn:
            fetched: sqlite3.Row | None = conn.execute(sql, params).fetchone()
        return fetched

    # --- Accounts -------------------------------------------------------------------

    def create_admin(self, nick: str, password: str) -> Account:
        """The first admin account (CLI bootstrap, never over HTTP)."""
        clean = clean_nick(nick)
        _check_password(password)
        password_hash = _hash_password(password)  # scrypt outside lock/transaction
        with self._tx() as conn:
            return self._insert_account(conn, clean, password_hash, is_admin=True)

    def _insert_account(
        self, conn: sqlite3.Connection, nick: str, password_hash: str, *, is_admin: bool
    ) -> Account:
        try:
            cursor = conn.execute(
                "INSERT INTO accounts (nick, nick_lower, password_hash, is_admin, blocked,"
                " created_at) VALUES (?, ?, ?, ?, 0, ?)",
                (nick, nick.casefold(), password_hash, 1 if is_admin else 0, self._now()),
            )
        except sqlite3.IntegrityError as exc:
            raise AccountError(f"The nick {nick!r} is already taken.") from exc
        fetched: sqlite3.Row | None = conn.execute(
            "SELECT * FROM accounts WHERE id = ?", (cursor.lastrowid,)
        ).fetchone()
        assert fetched is not None
        return _account_from(fetched)

    def get_account(self, account_id: int) -> Account | None:
        row = self._read_row("SELECT * FROM accounts WHERE id = ?", (account_id,))
        return _account_from(row) if row is not None else None

    def invalid_account_ids(self, account_ids: Collection[int]) -> set[int] | None:
        """Batch check-on-open lookup (T-0871 attempt 3): one connection, one
        SELECT for the given ids. Returns the ids that are deleted (missing)
        or blocked — or ``None`` when the accounts table is completely empty
        (a fresh DB must never wipe every linked seat from old saves)."""
        ids = {int(account_id) for account_id in account_ids}
        if not ids:
            return set()
        placeholders = ",".join("?" * len(ids))
        with closing(self._connect()) as conn:
            rows = conn.execute(
                f"SELECT id, blocked FROM accounts WHERE id IN ({placeholders})",
                tuple(ids),
            ).fetchall()
            if not rows:
                has_any = conn.execute("SELECT EXISTS(SELECT 1 FROM accounts)").fetchone()[0]
                if not has_any:
                    return None
        present = {int(row["id"]) for row in rows}
        blocked = {int(row["id"]) for row in rows if row["blocked"]}
        return (ids - present) | blocked

    def get_by_nick(self, nick: str) -> Account | None:
        row = self._read_row(
            "SELECT * FROM accounts WHERE nick_lower = ?", (_nick_key(nick),)
        )
        return _account_from(row) if row is not None else None

    def list_accounts(self) -> list[Account]:
        with closing(self._connect()) as conn:
            rows = conn.execute("SELECT * FROM accounts ORDER BY id").fetchall()
        return [_account_from(row) for row in rows]

    def register(self, invite_token: str, nick: str, password: str) -> tuple[Account, str]:
        """Consume a single-use invite, create the account and its first session, atomically.

        The invite check, the insert and the session insert run in one immediate
        transaction, so two concurrent registrations on one invite produce exactly
        one account; the loser sees the invite already used. Hashing the password
        happens before the transaction (scrypt outside the lock).
        """
        clean = clean_nick(nick)
        _check_password(password)
        now = self._now()
        # Read-only pre-check: a bogus/used/expired invite costs no scrypt work.
        # The transaction below re-checks authoritatively before consuming it.
        invite = self._read_row(
            "SELECT revoked_at, used_at, expires_at FROM invites WHERE token_hash = ?",
            (_token_hash(invite_token),),
        )
        if invite is None or invite["revoked_at"] is not None or invite["used_at"] is not None:
            raise AccountError("This invite link is no longer valid.")
        if float(invite["expires_at"]) <= now:
            raise AccountError("This invite link has expired.")
        password_hash = _hash_password(password)
        with self._tx() as conn:
            row = conn.execute(
                "SELECT * FROM invites WHERE token_hash = ?", (_token_hash(invite_token),)
            ).fetchone()
            if row is None or row["revoked_at"] is not None or row["used_at"] is not None:
                raise AccountError("This invite link is no longer valid.")
            if float(row["expires_at"]) <= now:
                raise AccountError("This invite link has expired.")
            account = self._insert_account(conn, clean, password_hash, is_admin=False)
            conn.execute(
                "UPDATE invites SET used_at = ?, used_by = ? WHERE id = ?",
                (now, account.id, int(row["id"])),
            )
            conn.execute(
                "DELETE FROM login_attempts WHERE nick_lower = ?", (clean.casefold(),)
            )
            token = self._insert_session(conn, account.id, now)
            return account, token

    # --- Login / throttle -------------------------------------------------------------

    @contextmanager
    def _nick_lock(self, key: str) -> Iterator[None]:
        """Serialise login attempts on one nick without holding the store lock.

        The map holds only nicks with an attempt in flight (the entry is dropped
        when its last caller leaves), so it cannot grow with random nicks. At
        most two callers per nick are admitted (one running, one waiting):
        further arrivals get 429 at once. The waiter waits at most
        ``THROTTLE_LOCK_WAIT_SECONDS`` for the running attempt, then gets 429
        instead of pinning a thread-pool worker for a whole lock duration.
        """
        with self._nick_locks_meta:
            entry = self._nick_locks.get(key)
            if entry is None:
                entry = _NickLockEntry()
                self._nick_locks[key] = entry
            elif entry.users >= 2:
                raise ThrottledError("Too many attempts on this nick; try again later.")
            entry.users += 1
        acquired = False
        try:
            acquired = entry.lock.acquire(timeout=THROTTLE_LOCK_WAIT_SECONDS)
            if not acquired:
                raise ThrottledError("Too many attempts on this nick; try again later.")
            yield
        finally:
            if acquired:
                entry.lock.release()
            with self._nick_locks_meta:
                entry.users -= 1
                if entry.users == 0:
                    del self._nick_locks[key]

    def login(self, nick: str, password: str) -> tuple[Account, str]:
        """Verify credentials and open a session; returns the raw session token.

        Attempts on one nick are serialised by the per-nick lock (one server
        process): check locked_until -> verify password -> record the result.
        scrypt runs with no store lock and no DB transaction held; the final
        transaction re-checks the hash unchanged, account present and not
        blocked, then either clears the counter (success) or records the failure
        and extends the backoff. An exception during verification writes nothing.
        """
        key = _nick_key(nick)
        with self._nick_lock(key):
            now = self._now()
            attempt = self._read_row(
                "SELECT locked_until FROM login_attempts WHERE nick_lower = ?", (key,)
            )
            if attempt is not None and float(attempt["locked_until"]) > now:
                raise ThrottledError("Too many failed attempts; try again later.")
            row = self._read_row(
                "SELECT id, password_hash FROM accounts WHERE nick_lower = ?", (key,)
            )
            stored = str(row["password_hash"]) if row is not None else _dummy_hash()
            verified = _verify_password(password, stored)  # scrypt: no store lock, no tx
            if row is None or not verified:
                with self._tx() as conn:
                    self._record_failure(conn, key, self._now())
                raise InvalidCredentialsError("Invalid nick or password.")
            account_id = int(row["id"])
            with self._tx() as conn:
                now = self._now()
                fresh = conn.execute(
                    "SELECT * FROM accounts WHERE id = ?", (account_id,)
                ).fetchone()
                if fresh is None or not hmac.compare_digest(
                    str(fresh["password_hash"]), stored
                ):
                    raise InvalidCredentialsError("Invalid nick or password.")
                if bool(fresh["blocked"]):
                    raise BlockedAccountError("This account is blocked.")
                conn.execute("DELETE FROM login_attempts WHERE nick_lower = ?", (key,))
                token = self._insert_session(conn, account_id, now)
                return _account_from(fresh), token

    def _record_failure(self, conn: sqlite3.Connection, key: str, now: float) -> None:
        """Count one verified failure and set the backoff once the threshold is hit."""
        row = conn.execute(
            "SELECT failures, first_lock_at FROM login_attempts WHERE nick_lower = ?", (key,)
        ).fetchone()
        failures = int(row["failures"]) if row is not None else 0
        first_lock_at = float(row["first_lock_at"]) if row is not None else 0.0
        if first_lock_at > 0.0 and now - first_lock_at >= THROTTLE_WINDOW_SECONDS:
            failures, first_lock_at = 0, 0.0  # the previous episode is over: full decay
        failures += 1
        locked_until = 0.0
        if failures >= THROTTLE_THRESHOLD:
            if first_lock_at <= 0.0:
                first_lock_at = now
            exponent = min(failures - THROTTLE_THRESHOLD, 10)
            backoff = min(THROTTLE_BASE_SECONDS * 2**exponent, THROTTLE_MAX_SECONDS)
            locked_until = min(now + backoff, first_lock_at + THROTTLE_WINDOW_SECONDS)
        conn.execute(
            "INSERT INTO login_attempts (nick_lower, failures, locked_until, first_lock_at,"
            " updated_at) VALUES (?, ?, ?, ?, ?)"
            " ON CONFLICT(nick_lower) DO UPDATE SET failures = excluded.failures,"
            " locked_until = excluded.locked_until, first_lock_at = excluded.first_lock_at,"
            " updated_at = excluded.updated_at",
            (key, failures, locked_until, first_lock_at, now),
        )

    @staticmethod
    def _insert_session(conn: sqlite3.Connection, account_id: int, now: float) -> str:
        token = secrets.token_urlsafe(32)
        conn.execute(
            "INSERT INTO sessions (token_hash, account_id, created_at, expires_at)"
            " VALUES (?, ?, ?, ?)",
            (_token_hash(token), account_id, now, now + SESSION_TTL_SECONDS),
        )
        return token

    # --- Sessions ---------------------------------------------------------------------

    def resolve_session(self, token: str) -> Account | None:
        """The account behind a session token; expired/blocked/deleted → ``None``.

        One read-only JOIN query: no lock, no write transaction.
        """
        if not token:
            return None
        row = self._read_row(
            "SELECT a.* FROM sessions s JOIN accounts a ON a.id = s.account_id"
            " WHERE s.token_hash = ? AND s.expires_at > ? AND a.blocked = 0",
            (_token_hash(token), self._now()),
        )
        return _account_from(row) if row is not None else None

    def revoke_session(self, token: str) -> None:
        if not token:
            return
        with self._tx() as conn:
            conn.execute("DELETE FROM sessions WHERE token_hash = ?", (_token_hash(token),))

    # --- Invites ----------------------------------------------------------------------

    def create_invite(
        self, *, created_by: int | None = None, ttl_seconds: float = INVITE_TTL_SECONDS
    ) -> tuple[Invite, str]:
        """Create an invite; the raw token is returned once (only its hash is stored)."""
        token = secrets.token_urlsafe(32)
        now = self._now()
        with self._tx() as conn:
            cursor = conn.execute(
                "INSERT INTO invites (token_hash, created_by, created_at, expires_at)"
                " VALUES (?, ?, ?, ?)",
                (_token_hash(token), created_by, now, now + ttl_seconds),
            )
            fetched: sqlite3.Row | None = conn.execute(
                "SELECT * FROM invites WHERE id = ?", (cursor.lastrowid,)
            ).fetchone()
            assert fetched is not None
            return _invite_from(fetched), token

    def list_invites(self) -> list[Invite]:
        with closing(self._connect()) as conn:
            rows = conn.execute("SELECT * FROM invites ORDER BY id").fetchall()
        return [_invite_from(row) for row in rows]

    def revoke_invite(self, invite_id: int) -> Invite:
        now = self._now()
        with self._tx() as conn:
            row = conn.execute("SELECT * FROM invites WHERE id = ?", (invite_id,)).fetchone()
            if row is None:
                raise AccountNotFoundError("No such invite.")
            if row["used_at"] is not None:
                raise AccountError("This invite has already been used.")
            conn.execute("UPDATE invites SET revoked_at = ? WHERE id = ?", (now, invite_id))
            updated: sqlite3.Row | None = conn.execute(
                "SELECT * FROM invites WHERE id = ?", (invite_id,)
            ).fetchone()
            assert updated is not None
            return _invite_from(updated)

    # --- Admin operations -------------------------------------------------------------

    def _require_account(self, conn: sqlite3.Connection, account_id: int) -> sqlite3.Row:
        fetched: sqlite3.Row | None = conn.execute(
            "SELECT * FROM accounts WHERE id = ?", (account_id,)
        ).fetchone()
        if fetched is None:
            raise AccountNotFoundError("No such account.")
        return fetched

    def block_account(self, account_id: int) -> Account:
        """Block an account; its sessions die at once."""
        with self._tx() as conn:
            self._require_account(conn, account_id)
            conn.execute("UPDATE accounts SET blocked = 1 WHERE id = ?", (account_id,))
            conn.execute("DELETE FROM sessions WHERE account_id = ?", (account_id,))
            return _account_from(self._require_account(conn, account_id))

    def unblock_account(self, account_id: int) -> Account:
        """Unblock an account and clear its throttle row (login works at once)."""
        with self._tx() as conn:
            row = self._require_account(conn, account_id)
            conn.execute("UPDATE accounts SET blocked = 0 WHERE id = ?", (account_id,))
            conn.execute(
                "DELETE FROM login_attempts WHERE nick_lower = ?", (str(row["nick_lower"]),)
            )
            return _account_from(self._require_account(conn, account_id))

    def delete_account(self, account_id: int) -> None:
        """Delete an account; sessions and throttle rows die with it."""
        with self._tx() as conn:
            row = self._require_account(conn, account_id)
            conn.execute("DELETE FROM accounts WHERE id = ?", (account_id,))
            conn.execute(
                "DELETE FROM login_attempts WHERE nick_lower = ?", (str(row["nick_lower"]),)
            )

    def reset_password(self, account_id: int, new_password: str) -> Account:
        """Set a new password (admin action for a forgotten one).

        Every existing session is revoked: the owner logs in fresh with the new
        password, and the old password stops working at once. A blocked account
        stays blocked. Hashing happens before the transaction.
        """
        _check_password(new_password)
        password_hash = _hash_password(new_password)  # scrypt outside lock/transaction
        with self._tx() as conn:
            row = self._require_account(conn, account_id)
            conn.execute(
                "UPDATE accounts SET password_hash = ? WHERE id = ?",
                (password_hash, account_id),
            )
            conn.execute("DELETE FROM sessions WHERE account_id = ?", (account_id,))
            conn.execute(
                "DELETE FROM login_attempts WHERE nick_lower = ?", (str(row["nick_lower"]),)
            )
            return _account_from(self._require_account(conn, account_id))

    # --- Tables (T-0835) ----------------------------------------------------------------

    @staticmethod
    def _table_from(conn: sqlite3.Connection, row: sqlite3.Row) -> TableMeta:
        invited = [
            int(r["account_id"])
            for r in conn.execute(
                "SELECT account_id FROM table_invites WHERE table_id = ? ORDER BY account_id",
                (str(row["table_id"]),),
            )
        ]
        return TableMeta(
            table_id=str(row["table_id"]),
            name=str(row["name"]),
            visibility=str(row["visibility"]),
            created_at=float(row["created_at"]),
            creator_account_id=(
                int(row["creator_account_id"]) if row["creator_account_id"] is not None else None
            ),
            host_account_id=(
                int(row["host_account_id"]) if row["host_account_id"] is not None else None
            ),
            closing=bool(row["closing"]),
            save_name=str(row["save_name"]) if row["save_name"] is not None else None,
            invited_account_ids=tuple(invited),
        )

    def _fetch_table(self, conn: sqlite3.Connection, table_id: str) -> TableMeta | None:
        row = conn.execute(
            "SELECT * FROM game_tables WHERE table_id = ?", (table_id,)
        ).fetchone()
        return self._table_from(conn, row) if row is not None else None

    def create_table(
        self,
        table_id: str,
        *,
        name: str,
        creator_account_id: int,
        visibility: str = "public",
        save_name: str | None = None,
    ) -> TableMeta:
        """Persist one table; the creator is its first host and invitee."""
        if visibility not in TABLE_VISIBILITIES:
            raise AccountError(f"Unknown table visibility: {visibility!r}")
        clean = " ".join(name.split())[:64]
        if not clean:
            raise AccountError("Enter a table name.")
        now = self._now()
        with self._tx() as conn:
            if self._fetch_table(conn, table_id) is not None:
                raise AccountError(f"Table {table_id!r} already exists.")
            self._require_account(conn, creator_account_id)
            try:
                conn.execute(
                    "INSERT INTO game_tables (table_id, name, creator_account_id,"
                    " host_account_id, visibility, closing, save_name, created_at)"
                    " VALUES (?, ?, ?, ?, ?, 0, ?, ?)",
                    (table_id, clean, creator_account_id, creator_account_id,
                     visibility, save_name, now),
                )
            except sqlite3.IntegrityError as exc:
                raise AccountError(f"Table {table_id!r} already exists.") from exc
            conn.execute(
                "INSERT OR IGNORE INTO table_invites VALUES (?, ?, ?)",
                (table_id, creator_account_id, now),
            )
            fetched = self._fetch_table(conn, table_id)
            assert fetched is not None
            return fetched

    def get_table(self, table_id: str) -> TableMeta | None:
        with closing(self._connect()) as conn:
            return self._fetch_table(conn, table_id)

    def list_tables(self) -> list[TableMeta]:
        with closing(self._connect()) as conn:
            rows = conn.execute(
                "SELECT * FROM game_tables ORDER BY created_at, table_id"
            ).fetchall()
            return [self._table_from(conn, row) for row in rows]

    def list_tables_visible(self, account_id: int, *, is_admin: bool = False) -> list[TableMeta]:
        return [t for t in self.list_tables() if t.visible_to(account_id, is_admin=is_admin)]

    def invite_to_table(self, table_id: str, account_id: int) -> TableMeta:
        """Invite one account (idempotent); the table and account must exist."""
        now = self._now()
        with self._tx() as conn:
            if self._fetch_table(conn, table_id) is None:
                raise TableNotFoundError("Unknown table.")
            self._require_account(conn, account_id)
            conn.execute(
                "INSERT OR IGNORE INTO table_invites VALUES (?, ?, ?)",
                (table_id, account_id, now),
            )
            fetched = self._fetch_table(conn, table_id)
            assert fetched is not None
            return fetched

    def set_table_host(self, table_id: str, host_account_id: int | None) -> TableMeta:
        with self._tx() as conn:
            if self._fetch_table(conn, table_id) is None:
                raise TableNotFoundError("Unknown table.")
            if host_account_id is not None:
                self._require_account(conn, host_account_id)
                conn.execute(
                    "INSERT OR IGNORE INTO table_invites VALUES (?, ?, ?)",
                    (table_id, host_account_id, self._now()),
                )
            conn.execute(
                "UPDATE game_tables SET host_account_id = ? WHERE table_id = ?",
                (host_account_id, table_id),
            )
            fetched = self._fetch_table(conn, table_id)
            assert fetched is not None
            return fetched

    def mark_table_closing(self, table_id: str) -> bool:
        """Durably mark a table closing (attempt 3 item 1), before any answer that
        starts its teardown — a restart then skips and cleans up the row."""
        with self._tx() as conn:
            cursor = conn.execute(
                "UPDATE game_tables SET closing = 1 WHERE table_id = ?", (table_id,)
            )
            return cursor.rowcount > 0

    def delete_table(self, table_id: str) -> bool:
        """Delete the metadata row (invites cascade); ``False`` when there was none."""
        with self._tx() as conn:
            cursor = conn.execute("DELETE FROM game_tables WHERE table_id = ?", (table_id,))
            return cursor.rowcount > 0

    # --- Finished games (T-0841) --------------------------------------------------------

    def recorded_end(self, table_id: str, save_name: str) -> int | None:
        """``end_seq`` of the record this game already has, else ``None`` (read only)."""
        row = self._read_row(
            "SELECT end_seq FROM game_records WHERE table_id = ? AND save_name = ?",
            (table_id, save_name),
        )
        return None if row is None else int(row["end_seq"])

    def save_game_record(self, record: GameRecord) -> None:
        """Write a finished game; a new end of the same game replaces its result."""
        with self._tx() as conn:
            row = conn.execute(
                "INSERT INTO game_records (table_id, save_name, end_seq, table_name,"
                " visibility, ended_at, rounds) VALUES (?, ?, ?, ?, ?, ?, ?)"
                " ON CONFLICT(table_id, save_name) DO UPDATE SET end_seq = excluded.end_seq,"
                " table_name = excluded.table_name, visibility = excluded.visibility,"
                " ended_at = excluded.ended_at, rounds = excluded.rounds RETURNING id",
                (
                    record.table_id, record.save_name, record.end_seq, record.table_name,
                    record.visibility,
                    self._now() if record.ended_at is None else record.ended_at,
                    record.rounds,
                ),
            ).fetchone()
            record_id = int(row["id"])
            conn.execute("DELETE FROM game_record_players WHERE record_id = ?", (record_id,))
            # The sub-select stores NULL for an account that no longer exists.
            conn.executemany(
                "INSERT INTO game_record_players (record_id, position, account_id, nick,"
                " covered_by_bot, faction, victory_points, place, winner)"
                " VALUES (?, ?, (SELECT id FROM accounts WHERE id = ?), ?, ?, ?, ?, ?, ?)",
                [
                    (
                        record_id, position, p.account_id, p.nick, p.covered_by_bot,
                        p.faction, p.victory_points, p.place, p.winner,
                    )
                    for position, p in enumerate(record.players)
                ],
            )

    def list_game_records(
        self, account_id: int, *, is_admin: bool = False, record_id: int | None = None
    ) -> list[GameRecord]:
        """The newest finished games this account may see (optionally only one id).

        Public tables' games are for everybody; a private table's game only for the accounts
        that played it and the admin.
        """
        with closing(self._connect()) as conn:
            rows = conn.execute(
                "SELECT * FROM game_records r WHERE (? OR r.visibility = 'public' OR EXISTS"
                " (SELECT 1 FROM game_record_players p"
                "  WHERE p.record_id = r.id AND p.account_id = ?))"
                " AND (? IS NULL OR r.id = ?) ORDER BY r.ended_at DESC, r.id DESC LIMIT ?",
                (is_admin, account_id, record_id, record_id, GAME_RECORDS_LIMIT),
            ).fetchall()
            return [self._record_from(conn, row) for row in rows]

    @staticmethod
    def _record_from(conn: sqlite3.Connection, row: sqlite3.Row) -> GameRecord:
        players = conn.execute(
            "SELECT * FROM game_record_players WHERE record_id = ? ORDER BY position",
            (int(row["id"]),),
        )
        return GameRecord(
            id=int(row["id"]),
            table_id=str(row["table_id"]),
            save_name=str(row["save_name"]),
            end_seq=int(row["end_seq"]),
            table_name=str(row["table_name"]),
            visibility=str(row["visibility"]),
            ended_at=float(row["ended_at"]),
            rounds=int(row["rounds"]),
            players=tuple(
                GameRecordPlayer(
                    nick=str(p["nick"]),
                    place=int(p["place"]),
                    account_id=p["account_id"],
                    covered_by_bot=bool(p["covered_by_bot"]),
                    faction=p["faction"],
                    victory_points=p["victory_points"],
                    winner=bool(p["winner"]),
                )
                for p in players
            ),
        )


def main(argv: list[str] | None = None) -> int:
    """Account CLI (host PC only, never over HTTP): ``create-admin <nick>``.

    The default database is ``DEFAULT_ACCOUNTS_PATH`` — the same file the server
    uses when its saves directory is ``saves/``.
    """
    parser = argparse.ArgumentParser(prog="python -m src.api.accounts")
    parser.add_argument("--db", type=Path, default=None, help="accounts database path")
    subparsers = parser.add_subparsers(dest="command", required=True)
    create = subparsers.add_parser("create-admin", help="create the first admin account")
    create.add_argument("nick")
    args = parser.parse_args(argv)
    store = AccountStore(args.db or DEFAULT_ACCOUNTS_PATH, now=time.time)
    try:
        password = getpass.getpass("Password: ")
        if password != getpass.getpass("Confirm password: "):
            print("Passwords do not match.", file=sys.stderr)
            return 2
        try:
            account = store.create_admin(args.nick, password)
        except AccountError as exc:
            print(str(exc), file=sys.stderr)
            return 2
    finally:
        store.close()
    print(f"Admin account '{account.nick}' created.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

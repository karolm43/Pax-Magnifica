"""Account store (T-0832): scrypt hashes, single-use invites, sessions, throttle.

The store always runs on an injected temp DB path and an injected clock — never
the real ``saves/`` and never the wall clock.
"""

from __future__ import annotations

import contextlib
import secrets
import sqlite3
import threading
import time
from pathlib import Path

import pytest

from src.api import accounts as accounts_module
from src.api.accounts import (
    DEFAULT_ACCOUNTS_PATH,
    Account,
    AccountError,
    AccountStore,
    BlockedAccountError,
    InvalidCredentialsError,
    Invite,
    ThrottledError,
)
from src.api.saves import SaveManager
from tests.setup_helpers import Clock

PASSWORD = "correct horse battery"


@pytest.fixture
def clock() -> Clock:
    return Clock()


@pytest.fixture
def store(tmp_path: Path, clock: Clock) -> AccountStore:
    return AccountStore(tmp_path / "accounts.sqlite", now=clock)


@pytest.fixture
def admin(store: AccountStore) -> Account:
    return store.create_admin("Root", PASSWORD)


def _register(store: AccountStore, nick: str = "Alice") -> tuple[Account, str, Invite]:
    invite, invite_token = store.create_invite()
    account, session_token = store.register(invite_token, nick, PASSWORD)
    return account, session_token, invite


def _attempt_rows(db: Path) -> int:
    conn = sqlite3.connect(str(db))
    try:
        row = conn.execute("SELECT COUNT(*) FROM login_attempts").fetchone()
        return int(row[0])
    finally:
        conn.close()


def _attempt_row(db: Path, key: str) -> tuple[int, float, float] | None:
    conn = sqlite3.connect(str(db))
    try:
        row = conn.execute(
            "SELECT failures, locked_until, first_lock_at FROM login_attempts"
            " WHERE nick_lower = ?",
            (key,),
        ).fetchone()
        return (int(row[0]), float(row[1]), float(row[2])) if row is not None else None
    finally:
        conn.close()


def _wait_for_nick_users(store: AccountStore, key: str, expected: int) -> None:
    """Wait until the per-nick lock map reports ``expected`` callers on ``key``."""
    deadline = time.monotonic() + 15.0
    while time.monotonic() < deadline:
        with store._nick_locks_meta:
            entry = store._nick_locks.get(key)
            users = entry.users if entry is not None else 0
        if users == expected:
            return
        time.sleep(0.005)
    raise AssertionError(f"nick lock users for {key!r} never reached {expected}")


def test_password_never_stored_plain_and_params_kept(
    store: AccountStore, tmp_path: Path
) -> None:
    store.create_admin("Root", PASSWORD)
    _account, session_token = store.login("Root", PASSWORD)
    _invite, invite_token = store.create_invite()
    db = tmp_path / "accounts.sqlite"
    conn = sqlite3.connect(str(db))
    try:
        stored_hash = str(conn.execute("SELECT password_hash FROM accounts").fetchone()[0])
        session_hash = str(conn.execute("SELECT token_hash FROM sessions").fetchone()[0])
        invite_hash = str(conn.execute("SELECT token_hash FROM invites").fetchone()[0])
    finally:
        conn.close()
    assert stored_hash.startswith("scrypt$16384$8$1$")
    assert PASSWORD not in stored_hash
    assert session_token not in session_hash and invite_token not in invite_hash
    raw = db.read_bytes()
    assert PASSWORD.encode() not in raw
    assert session_token.encode() not in raw
    assert invite_token.encode() not in raw


def test_accounts_file_is_not_a_game_save(tmp_path: Path, clock: Clock) -> None:
    """Item 1: the store lives outside SaveManager's ``*.db`` glob."""
    assert DEFAULT_ACCOUNTS_PATH.suffix == ".sqlite"
    saves = tmp_path / "saves"
    store = AccountStore(saves / DEFAULT_ACCOUNTS_PATH.name, now=clock)
    store.create_admin("Root", PASSWORD)
    manager = SaveManager(saves)
    assert manager.latest() is None
    assert manager.list() == []
    assert manager.story(DEFAULT_ACCOUNTS_PATH.name) is None
    with pytest.raises(ValueError, match="Invalid save name"):
        manager.path(DEFAULT_ACCOUNTS_PATH.name)


def test_invite_is_single_use(store: AccountStore) -> None:
    _invite, token = store.create_invite()
    account, _session = store.register(token, "Alice", PASSWORD)
    assert account.nick == "Alice"
    with pytest.raises(AccountError, match="no longer valid"):
        store.register(token, "Bob", PASSWORD)
    assert [a.nick for a in store.list_accounts()] == ["Alice"]


def test_invite_expiry_on_injected_clock(store: AccountStore, clock: Clock) -> None:
    _invite, token = store.create_invite(ttl_seconds=60.0)
    clock.advance(61.0)
    with pytest.raises(AccountError, match="expired"):
        store.register(token, "Alice", PASSWORD)


def test_revoked_invite_cannot_register(store: AccountStore) -> None:
    invite, token = store.create_invite()
    revoked = store.revoke_invite(invite.id)
    assert revoked.status == "revoked"
    with pytest.raises(AccountError, match="no longer valid"):
        store.register(token, "Alice", PASSWORD)


def test_nick_unique_case_insensitive(store: AccountStore) -> None:
    _register(store, "Alice")
    _invite, token = store.create_invite()
    with pytest.raises(AccountError, match="already taken"):
        store.register(token, "ALICE", PASSWORD)


def test_nick_nfkc_normalised_for_register_and_login(store: AccountStore) -> None:
    """Item 9: fullwidth input registers and logs in as its NFKC form."""
    account, _session, _invite = _register(store, "Ａｌｉｃｅ")
    assert account.nick == "Alice"
    logged, _token = store.login("ＡＬＩＣＥ", PASSWORD)
    assert logged.nick == "Alice"


def test_wrong_password_and_unknown_nick_look_the_same(store: AccountStore, admin: Account) -> None:
    with pytest.raises(InvalidCredentialsError):
        store.login("Root", "wrong password")
    with pytest.raises(InvalidCredentialsError):
        store.login("Nobody", PASSWORD)


def test_login_throttle_backs_off_on_injected_clock(
    store: AccountStore, clock: Clock, tmp_path: Path
) -> None:
    db = tmp_path / "accounts.sqlite"
    store.create_admin("Root", PASSWORD)
    for _ in range(4):
        with pytest.raises(InvalidCredentialsError):
            store.login("Root", "wrong password")
    account, _token = store.login("Root", PASSWORD)  # below the threshold: still fine
    assert account.nick == "Root"
    assert _attempt_row(db, "root") is None  # success clears the counter
    for _ in range(5):
        with pytest.raises(InvalidCredentialsError):
            store.login("Root", "wrong password")
    with pytest.raises(ThrottledError):
        store.login("Root", PASSWORD)  # even the right password waits out the backoff
    clock.advance(60.0)
    account, _token = store.login("Root", PASSWORD)  # right after expiry: succeeds
    assert account.nick == "Root"
    assert _attempt_row(db, "root") is None


def test_login_lock_grows_exponentially_and_decays_after_the_window(
    store: AccountStore, clock: Clock, tmp_path: Path
) -> None:
    """Requirement 1: 60 s lock, then one more wrong doubles it up to 900 s and
    at most 1 h from the first lock; after the window the counter fully decays."""
    db = tmp_path / "accounts.sqlite"
    store.create_admin("Root", PASSWORD)
    start = clock()
    for _ in range(5):
        with pytest.raises(InvalidCredentialsError):
            store.login("Root", "wrong password")
    assert _attempt_row(db, "root") == (5, start + 60.0, start)
    with pytest.raises(ThrottledError):
        store.login("Root", PASSWORD)  # refused during the lock
    for failures, backoff in [
        (6, 120.0),
        (7, 240.0),
        (8, 480.0),
        (9, 900.0),
        (10, 900.0),
        (11, 900.0),
    ]:
        current = _attempt_row(db, "root")
        assert current is not None
        clock.advance(current[1] - clock())  # exactly when the lock expires
        with pytest.raises(InvalidCredentialsError):
            store.login("Root", "wrong password")  # one more wrong extends the lock
        failures_now, locked_until, first_lock_at = _attempt_row(db, "root") or (0, 0.0, 0.0)
        assert failures_now == failures
        assert first_lock_at == start
        assert locked_until == min(clock() + backoff, start + 3600.0)
    clock.advance(locked_until - clock())  # at the 1 h window cap
    with pytest.raises(InvalidCredentialsError):
        store.login("Root", "wrong password")
    assert _attempt_row(db, "root") == (1, 0.0, 0.0)  # decayed to a fresh count
    for _ in range(3):  # four fresh failures do not lock yet
        with pytest.raises(InvalidCredentialsError):
            store.login("Root", "wrong password")
    account, _token = store.login("Root", PASSWORD)
    assert account.nick == "Root"


def test_throttle_counter_decays_after_the_window(
    store: AccountStore, clock: Clock, tmp_path: Path
) -> None:
    """Item 4: no nick stays locked forever — after the capped window the counter decays."""
    store.create_admin("Root", PASSWORD)
    for _ in range(5):
        with pytest.raises(InvalidCredentialsError):
            store.login("Root", "wrong password")
    with pytest.raises(ThrottledError):
        store.login("Root", PASSWORD)
    clock.advance(3601.0)  # beyond the 1 h window cap
    with pytest.raises(InvalidCredentialsError):
        store.login("Root", "wrong password")
    conn = sqlite3.connect(str(tmp_path / "accounts.sqlite"))
    try:
        failures = int(
            conn.execute(
                "SELECT failures FROM login_attempts WHERE nick_lower = 'root'"
            ).fetchone()[0]
        )
    finally:
        conn.close()
    assert failures == 1  # decayed: the stale counter restarted from zero
    for _ in range(3):  # four fresh failures in total do not lock yet
        with pytest.raises(InvalidCredentialsError):
            store.login("Root", "wrong password")
    account, _token = store.login("Root", PASSWORD)
    assert account.nick == "Root"


def test_many_failures_do_not_overflow_the_backoff(
    store: AccountStore, clock: Clock, tmp_path: Path
) -> None:
    """Requirement 7: the exponent is clamped even with a huge failure count."""
    db = tmp_path / "accounts.sqlite"
    store.create_admin("Root", PASSWORD)
    now = clock()
    conn = sqlite3.connect(str(db))
    try:
        conn.execute(
            "INSERT INTO login_attempts (nick_lower, failures, locked_until,"
            " first_lock_at, updated_at) VALUES ('root', 1000000, 0, ?, ?)",
            (now, now),
        )
        conn.commit()
    finally:
        conn.close()
    with pytest.raises(InvalidCredentialsError):
        store.login("Root", "wrong password")
    failures, locked_until, first_lock_at = _attempt_row(db, "root") or (0, 0.0, 0.0)
    assert failures == 1_000_001
    assert first_lock_at == now
    assert locked_until == now + accounts_module.THROTTLE_MAX_SECONDS
    with pytest.raises(ThrottledError):
        store.login("Root", PASSWORD)
    clock.advance(accounts_module.THROTTLE_MAX_SECONDS)
    assert store.login("Root", PASSWORD)[0].nick == "Root"


def test_stale_attempts_and_sessions_are_pruned(
    store: AccountStore, clock: Clock, tmp_path: Path
) -> None:
    """Item 4: write transactions prune expired sessions and stale attempt rows."""
    _account, token, _invite = _register(store)
    for _ in range(3):
        with pytest.raises(InvalidCredentialsError):
            store.login("Alice", "wrong password")
    db = tmp_path / "accounts.sqlite"
    assert _attempt_rows(db) == 1
    clock.advance(31 * 24 * 3600.0)  # past session TTL and the throttle window
    store.create_invite()  # any write transaction prunes first
    assert _attempt_rows(db) == 0
    assert store.resolve_session(token) is None


def test_delete_and_reregister_clear_throttle_rows(
    store: AccountStore, tmp_path: Path
) -> None:
    """Item 4: deleting (and re-registering) an account clears its attempt rows."""
    account, _session, _invite = _register(store)
    for _ in range(3):
        with pytest.raises(InvalidCredentialsError):
            store.login("Alice", "wrong password")
    db = tmp_path / "accounts.sqlite"
    assert _attempt_rows(db) == 1
    store.delete_account(account.id)
    assert _attempt_rows(db) == 0
    _again, _session2, _invite2 = _register(store, "Alice")
    assert _attempt_rows(db) == 0


def test_session_expiry_on_injected_clock(store: AccountStore, clock: Clock) -> None:
    _account, _session, _invite = _register(store)
    _logged, token = store.login("Alice", PASSWORD)
    assert store.resolve_session(token) is not None
    clock.advance(31 * 24 * 3600.0)
    assert store.resolve_session(token) is None


def test_resolve_session_uses_no_write_transaction(
    store: AccountStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Item 3: resolution is a read-only JOIN — it must not open ``_tx`` at all."""
    _account, _session, _invite = _register(store)
    _logged, token = store.login("Alice", PASSWORD)

    def boom() -> object:
        raise AssertionError("resolve_session must not open a write transaction")

    monkeypatch.setattr(store, "_tx", boom)
    resolved = store.resolve_session(token)
    assert resolved is not None and resolved.nick == "Alice"


def test_scrypt_runs_outside_the_store_lock(
    store: AccountStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Item 2: password verify (login) and hash (register) run lock-free."""
    store.create_admin("Root", PASSWORD)
    lock_free: dict[str, bool] = {}
    real_verify = accounts_module._verify_password
    real_hash = accounts_module._hash_password

    def probe(label: str) -> bool:
        acquired: list[bool] = []

        def grab() -> None:
            got = store._lock.acquire(blocking=False)
            acquired.append(got)
            if got:
                store._lock.release()

        thread = threading.Thread(target=grab)
        thread.start()
        thread.join(timeout=10)
        lock_free[label] = bool(acquired and acquired[0])
        return True

    def verify(password: str, stored: str) -> bool:
        probe("verify")
        return real_verify(password, stored)

    def hash_password(password: str) -> str:
        probe("hash")
        return real_hash(password)

    monkeypatch.setattr(accounts_module, "_verify_password", verify)
    monkeypatch.setattr(accounts_module, "_hash_password", hash_password)
    store.login("Root", PASSWORD)
    _invite, token = store.create_invite()
    store.register(token, "Alice", PASSWORD)
    assert lock_free == {"verify": True, "hash": True}


def test_block_kills_sessions_at_once_and_unblock_restores_login(
    store: AccountStore,
) -> None:
    account, _session, _invite = _register(store)
    _logged, token = store.login("Alice", PASSWORD)
    assert store.resolve_session(token) is not None
    store.block_account(account.id)
    assert store.resolve_session(token) is None
    with pytest.raises(BlockedAccountError):
        store.login("Alice", PASSWORD)
    store.unblock_account(account.id)
    _logged, fresh = store.login("Alice", PASSWORD)
    assert store.resolve_session(fresh) is not None


def test_delete_kills_sessions_and_frees_the_nick(store: AccountStore) -> None:
    account, _session, _invite = _register(store)
    _logged, token = store.login("Alice", PASSWORD)
    store.delete_account(account.id)
    assert store.resolve_session(token) is None
    assert store.get_by_nick("Alice") is None
    again, _session2, _invite2 = _register(store, "Alice")
    assert again.nick == "Alice"


def test_password_reset_revokes_old_sessions_and_old_password(
    store: AccountStore, admin: Account
) -> None:
    account, _session, _invite = _register(store)
    _logged, old_token = store.login("Alice", PASSWORD)
    store.reset_password(account.id, "brand new password")
    assert store.resolve_session(old_token) is None
    with pytest.raises(InvalidCredentialsError):
        store.login("Alice", PASSWORD)
    _logged, new_token = store.login("Alice", "brand new password")
    assert store.resolve_session(new_token) is not None


def test_reset_of_blocked_account_stays_blocked(store: AccountStore) -> None:
    account, _session, _invite = _register(store)
    store.block_account(account.id)
    store.reset_password(account.id, "brand new password")
    with pytest.raises(BlockedAccountError):
        store.login("Alice", "brand new password")


def test_two_concurrent_registrations_on_one_invite_give_one_account(
    store: AccountStore,
) -> None:
    _invite, token = store.create_invite()
    barrier = threading.Barrier(2)
    results: list[str] = []
    lock = threading.Lock()

    def attempt(nick: str) -> None:
        barrier.wait(timeout=10)
        try:
            store.register(token, nick, PASSWORD)
            outcome = "ok"
        except AccountError:
            outcome = "rejected"
        with lock:
            results.append(outcome)

    threads = [threading.Thread(target=attempt, args=(nick,)) for nick in ("Alice", "Bob")]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=30)
    assert sorted(results) == ["ok", "rejected"]
    assert len(store.list_accounts()) == 1


def test_register_rejects_bad_invite_without_hashing(
    store: AccountStore, clock: Clock, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Item 4: bogus/used/expired invites are refused before any scrypt work."""
    calls: list[str] = []
    real_hash = accounts_module._hash_password

    def counting(password: str) -> str:
        calls.append(password)
        return real_hash(password)

    monkeypatch.setattr(accounts_module, "_hash_password", counting)
    with pytest.raises(AccountError, match="no longer valid"):
        store.register("bogus-token", "Alice", PASSWORD)
    _invite, expired = store.create_invite(ttl_seconds=1.0)
    clock.advance(2.0)
    with pytest.raises(AccountError, match="expired"):
        store.register(expired, "Alice", PASSWORD)
    assert calls == []


def test_concurrent_wrong_logins_verify_at_most_threshold(
    store: AccountStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Requirement 5: attempts on one nick serialise — at most THROTTLE_THRESHOLD
    reach password verification, the rest are refused before verifying."""
    store.create_admin("Root", PASSWORD)
    verified: list[str] = []
    verified_lock = threading.Lock()

    def verify(password: str, stored: str) -> bool:
        with verified_lock:
            verified.append(password)
        return password == PASSWORD

    monkeypatch.setattr(accounts_module, "_verify_password", verify)
    outcomes: list[str] = []
    outcomes_lock = threading.Lock()
    barrier = threading.Barrier(10)

    def attempt() -> None:
        barrier.wait(timeout=15)
        try:
            store.login("Root", "wrong password")
            outcome = "ok"
        except ThrottledError:
            outcome = "throttled"
        except InvalidCredentialsError:
            outcome = "invalid"
        with outcomes_lock:
            outcomes.append(outcome)

    threads = [threading.Thread(target=attempt) for _ in range(10)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=30)
    assert 1 <= len(verified) <= accounts_module.THROTTLE_THRESHOLD
    assert outcomes.count("invalid") == len(verified)
    assert outcomes.count("throttled") == 10 - len(verified)
    assert outcomes.count("ok") == 0


def test_five_serial_failures_lock(
    store: AccountStore, clock: Clock, tmp_path: Path
) -> None:
    """Requirement 1: five serial wrong passwords lock for 60 s."""
    db = tmp_path / "accounts.sqlite"
    store.create_admin("Root", PASSWORD)
    for _ in range(4):
        with pytest.raises(InvalidCredentialsError):
            store.login("Root", "wrong password")
    assert _attempt_row(db, "root") == (4, 0.0, 0.0)
    with pytest.raises(InvalidCredentialsError):
        store.login("Root", "wrong password")
    assert _attempt_row(db, "root") == (5, clock() + 60.0, clock())
    with pytest.raises(ThrottledError):
        store.login("Root", PASSWORD)


def test_correct_login_in_same_burst_is_refused_once_locked(
    store: AccountStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Requirement 5: a right password queued behind the 5th failure is refused
    once that failure has landed the lock."""
    store.create_admin("Root", PASSWORD)
    for _ in range(4):
        with pytest.raises(InvalidCredentialsError):
            store.login("Root", "wrong password")
    fifth_started = threading.Event()
    release_fifth = threading.Event()
    real_verify = accounts_module._verify_password

    def verify(password: str, stored: str) -> bool:
        if password == "wrong password":
            fifth_started.set()
            assert release_fifth.wait(timeout=15)
        return real_verify(password, stored)

    monkeypatch.setattr(accounts_module, "_verify_password", verify)
    outcome: list[str] = []
    outcome_lock = threading.Lock()

    def wrong_fifth() -> None:
        try:
            store.login("Root", "wrong password")
            result = "ok"
        except InvalidCredentialsError:
            result = "invalid"
        with outcome_lock:
            outcome.append(result)

    def right_login() -> None:
        try:
            store.login("Root", PASSWORD)
            result = "ok"
        except ThrottledError:
            result = "throttled"
        except AccountError:
            result = "other"
        with outcome_lock:
            outcome.append(result)

    holder = threading.Thread(target=wrong_fifth)
    holder.start()
    assert fifth_started.wait(timeout=15)
    right = threading.Thread(target=right_login)
    right.start()
    release_fifth.set()
    holder.join(timeout=30)
    right.join(timeout=30)
    assert outcome.count("invalid") == 1
    assert outcome.count("throttled") == 1


def test_double_submitted_correct_login_still_works(
    store: AccountStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Item 1: one holder plus one waiter on the same nick is admitted, so a
    double-submitted correct login still completes."""
    store.create_admin("Root", PASSWORD)
    real_verify = accounts_module._verify_password
    holder_started = threading.Event()
    release_holder = threading.Event()
    first = True

    def verify(password: str, stored: str) -> bool:
        nonlocal first
        if first:
            first = False
            holder_started.set()
            assert release_holder.wait(timeout=15)
        return real_verify(password, stored)

    monkeypatch.setattr(accounts_module, "_verify_password", verify)
    results: list[str] = []
    results_lock = threading.Lock()

    def attempt() -> None:
        _account, token = store.login("Root", PASSWORD)
        with results_lock:
            results.append(token)

    holder = threading.Thread(target=attempt)
    holder.start()
    assert holder_started.wait(timeout=15)
    waiter = threading.Thread(target=attempt)
    waiter.start()
    _wait_for_nick_users(store, "root", 2)  # holder running + one waiter admitted
    release_holder.set()
    holder.join(timeout=30)
    waiter.join(timeout=30)
    assert len(results) == 2
    assert results[0] != results[1]
    assert all(store.resolve_session(token) is not None for token in results)
    assert store._nick_locks == {}


def test_verification_exception_leaves_no_count_and_no_lock(
    store: AccountStore, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Requirement 3: a crash during verification writes nothing at all."""
    db = tmp_path / "accounts.sqlite"
    store.create_admin("Root", PASSWORD)
    real_verify = accounts_module._verify_password
    calls = 0

    def verify(password: str, stored: str) -> bool:
        nonlocal calls
        calls += 1
        if calls == 1:
            raise RuntimeError("boom")
        return real_verify(password, stored)

    monkeypatch.setattr(accounts_module, "_verify_password", verify)
    with pytest.raises(RuntimeError, match="boom"):
        store.login("Root", "wrong password")
    assert _attempt_rows(db) == 0
    assert store._nick_locks == {}
    with pytest.raises(InvalidCredentialsError):
        store.login("Root", "wrong password")
    assert _attempt_row(db, "root") == (1, 0.0, 0.0)
    assert store.login("Root", PASSWORD)[0].nick == "Root"


def test_blocked_account_right_password_counts_nothing_and_unblock_clears_row(
    store: AccountStore, tmp_path: Path
) -> None:
    """Requirement 4: a right password on a blocked account is 403 and counts
    nothing; unblock clears the row so login works at once."""
    db = tmp_path / "accounts.sqlite"
    account, _session, _invite = _register(store)
    store.block_account(account.id)
    with pytest.raises(BlockedAccountError):
        store.login("Alice", PASSWORD)
    assert _attempt_rows(db) == 0
    store.unblock_account(account.id)
    assert store.login("Alice", PASSWORD)[0].nick == "Alice"
    # existing failures are left untouched by a blocked right password
    for _ in range(2):
        with pytest.raises(InvalidCredentialsError):
            store.login("Alice", "wrong password")
    assert _attempt_row(db, "alice") == (2, 0.0, 0.0)
    store.block_account(account.id)
    with pytest.raises(BlockedAccountError):
        store.login("Alice", PASSWORD)
    assert _attempt_row(db, "alice") == (2, 0.0, 0.0)
    store.unblock_account(account.id)
    assert _attempt_rows(db) == 0
    # even a fully locked nick logs in at once after unblock
    for _ in range(5):
        with pytest.raises(InvalidCredentialsError):
            store.login("Alice", "wrong password")
    with pytest.raises(ThrottledError):
        store.login("Alice", PASSWORD)
    store.block_account(account.id)
    store.unblock_account(account.id)
    assert _attempt_rows(db) == 0
    assert store.login("Alice", PASSWORD)[0].nick == "Alice"


def test_final_transaction_rechecks_hash_changed_during_verification(
    store: AccountStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Requirement 6: a password reset while scrypt runs invalidates the login."""
    account = store.create_admin("Root", PASSWORD)
    real_verify = accounts_module._verify_password
    changed = False

    def verify(password: str, stored: str) -> bool:
        nonlocal changed
        ok = real_verify(password, stored)
        if not changed:
            changed = True
            store.reset_password(account.id, "brand new password")
        return ok

    monkeypatch.setattr(accounts_module, "_verify_password", verify)
    with pytest.raises(InvalidCredentialsError):
        store.login("Root", PASSWORD)
    assert store.login("Root", "brand new password")[0].nick == "Root"


def test_final_transaction_rechecks_block_during_verification(
    store: AccountStore, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Requirement 6: a block that lands while scrypt runs still gives 403."""
    db = tmp_path / "accounts.sqlite"
    account = store.create_admin("Root", PASSWORD)
    real_verify = accounts_module._verify_password
    changed = False

    def verify(password: str, stored: str) -> bool:
        nonlocal changed
        ok = real_verify(password, stored)
        if not changed:
            changed = True
            store.block_account(account.id)
        return ok

    monkeypatch.setattr(accounts_module, "_verify_password", verify)
    with pytest.raises(BlockedAccountError):
        store.login("Root", PASSWORD)
    assert _attempt_rows(db) == 0
    store.unblock_account(account.id)
    assert store.login("Root", PASSWORD)[0].nick == "Root"


def test_final_transaction_rechecks_deletion_during_verification(
    store: AccountStore, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Requirement 6: a deletion that lands while scrypt runs still gives 401."""
    db = tmp_path / "accounts.sqlite"
    account = store.create_admin("Root", PASSWORD)
    real_verify = accounts_module._verify_password
    changed = False

    def verify(password: str, stored: str) -> bool:
        nonlocal changed
        ok = real_verify(password, stored)
        if not changed:
            changed = True
            store.delete_account(account.id)
        return ok

    monkeypatch.setattr(accounts_module, "_verify_password", verify)
    with pytest.raises(InvalidCredentialsError):
        store.login("Root", PASSWORD)
    assert store.list_accounts() == []
    assert _attempt_rows(db) == 0


def test_attempt_rows_and_lock_map_are_bounded_for_random_nicks(
    store: AccountStore, clock: Clock, tmp_path: Path
) -> None:
    """Requirement 7: random nicks cannot grow the attempts table or lock map."""
    db = tmp_path / "accounts.sqlite"
    for _ in range(12):
        with pytest.raises(InvalidCredentialsError):
            store.login(f"nick-{secrets.token_hex(4)}", "wrong password")
    assert _attempt_rows(db) == 12
    assert store._nick_locks == {}  # entries are dropped once an attempt ends
    clock.advance(accounts_module.THROTTLE_WINDOW_SECONDS + 1.0)
    with pytest.raises(InvalidCredentialsError):
        store.login("another-nick", "wrong password")
    assert _attempt_rows(db) == 1  # stale rows were pruned by the write tx
    assert store._nick_locks == {}


def test_per_nick_lock_bounds_waiters_and_other_nicks_are_unaffected(
    store: AccountStore, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Item 1: with one holder and one waiter on a nick, further attempts get 429
    at once (well before the wait bound) and count nothing; another nick is free."""
    db = tmp_path / "accounts.sqlite"
    store.create_admin("Root", PASSWORD)
    _alice, _session, _invite = _register(store)
    monkeypatch.setattr(accounts_module, "THROTTLE_LOCK_WAIT_SECONDS", 2.0)
    started = threading.Event()
    release = threading.Event()
    real_verify = accounts_module._verify_password

    def verify(password: str, stored: str) -> bool:
        if password == "wrong password":
            started.set()
            assert release.wait(timeout=15)
        return real_verify(password, stored)

    monkeypatch.setattr(accounts_module, "_verify_password", verify)
    outcomes: list[str] = []
    outcomes_lock = threading.Lock()

    def wrong_attempt() -> None:
        try:
            store.login("Root", "wrong password")
            result = "ok"
        except ThrottledError:
            result = "throttled"
        except InvalidCredentialsError:
            result = "invalid"
        with outcomes_lock:
            outcomes.append(result)

    holder = threading.Thread(target=wrong_attempt)
    holder.start()
    assert started.wait(timeout=15)
    waiter = threading.Thread(target=wrong_attempt)
    waiter.start()
    _wait_for_nick_users(store, "root", 2)
    # a different nick does not wait for Root
    alice_started = time.monotonic()
    account, token = store.login("Alice", PASSWORD)
    assert time.monotonic() - alice_started < 5.0
    assert account.nick == "Alice" and store.resolve_session(token) is not None
    assert _attempt_rows(db) == 0
    # extra attempts on the same nick are refused immediately, not after 2 s
    extra_started = time.monotonic()
    with pytest.raises(ThrottledError):
        store.login("Root", "wrong password")
    assert time.monotonic() - extra_started < 0.5
    assert _attempt_rows(db) == 0  # refused waiter counted nothing
    release.set()
    holder.join(timeout=30)
    waiter.join(timeout=30)
    assert outcomes.count("invalid") == 2  # holder + the one admitted waiter
    assert outcomes.count("throttled") == 0
    assert _attempt_row(db, "root") == (2, 0.0, 0.0)
    assert _attempt_rows(db) == 1
    assert store._nick_locks == {}


def test_create_admin_cli(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    answers = iter([PASSWORD, PASSWORD])
    monkeypatch.setattr("src.api.accounts.getpass.getpass", lambda _prompt: next(answers))
    db = tmp_path / "cli" / "accounts.sqlite"
    assert accounts_module.main(["--db", str(db), "create-admin", "Root"]) == 0
    store = AccountStore(db, now=Clock())
    account = store.get_by_nick("root")
    assert account is not None and account.is_admin
    assert store.login("Root", PASSWORD)[0].nick == "Root"


def test_create_admin_cli_uses_the_shared_default_path(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Item 8: no env var — CLI and server share ``DEFAULT_ACCOUNTS_PATH``."""
    answers = iter([PASSWORD, PASSWORD])
    monkeypatch.setattr("src.api.accounts.getpass.getpass", lambda _prompt: next(answers))
    default = tmp_path / "saves" / "accounts.sqlite"
    monkeypatch.setattr(accounts_module, "DEFAULT_ACCOUNTS_PATH", default)
    monkeypatch.setenv("CUSTODIAN_ACCOUNTS_DB", str(tmp_path / "elsewhere.sqlite"))
    assert accounts_module.main(["create-admin", "Root"]) == 0
    assert default.is_file()
    assert not (tmp_path / "elsewhere.sqlite").exists()


def test_create_admin_cli_password_mismatch(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    answers = iter([PASSWORD, "different password"])
    monkeypatch.setattr("src.api.accounts.getpass.getpass", lambda _prompt: next(answers))
    db = tmp_path / "accounts.sqlite"
    assert accounts_module.main(["--db", str(db), "create-admin", "Root"]) == 2
    assert AccountStore(db, now=Clock()).get_by_nick("Root") is None


def test_source_limit_counts_parallel_attempts_and_gives_back_the_harmless_ones(
    clock: Clock,
) -> None:
    """T-0884: the limit holds while the attempts still run; a success or a refusal by the
    nick limit costs nothing, a failure stays counted until the window ends."""
    sources = accounts_module.SourceThrottle(clock)
    with contextlib.ExitStack() as running:
        for _ in range(accounts_module.SOURCE_FAILURE_LIMIT):
            running.enter_context(sources.attempt("a"))
        with pytest.raises(ThrottledError), sources.attempt("a"):
            raise AssertionError("must not get here")
        with sources.attempt("b"):
            pass
    for refusal in (ThrottledError("nick"), RuntimeError("disk")):
        with pytest.raises(type(refusal)), sources.attempt("a"):
            raise refusal
    for _ in range(accounts_module.SOURCE_FAILURE_LIMIT):
        with pytest.raises(InvalidCredentialsError), sources.attempt("a"):
            raise InvalidCredentialsError("wrong")
    clock.advance(accounts_module.SOURCE_WINDOW_SECONDS - 1.0)
    with pytest.raises(ThrottledError), sources.attempt("a"):
        pass
    clock.advance(1.0)
    with sources.attempt("a"):
        pass


def test_source_limit_memory_is_bounded(clock: Clock, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(accounts_module, "MAX_SOURCES", 50)
    sources = accounts_module.SourceThrottle(clock)
    for index in range(500):
        with sources.attempt(f"10.0.{index}"):
            pass
    assert len(sources._windows) == 50  # noqa: SLF001
    clock.advance(accounts_module.SOURCE_WINDOW_SECONDS)
    with sources.attempt("later"):
        pass
    assert list(sources._windows) == ["later"]  # noqa: SLF001

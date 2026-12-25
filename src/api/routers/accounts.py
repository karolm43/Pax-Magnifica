"""Accounts and invite links over HTTP (T-0832).

- Public: ``POST /account/register`` (single-use invite token + nick + password),
  ``POST /account/login``, ``POST /account/logout``, ``GET /account/me``. Register
  and login set the httpOnly session cookie (``Secure`` behind the https tunnel);
  the DB stores only a hash of the session token.
- Admin (``AdminOnly``): invite links, account list, block / unblock, password
  reset, delete. Blocking or deleting an account kills its sessions at once.

An account is a login identity only: it never replaces a seat token in a game.
"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict

from src.api.accounts import (
    SESSION_COOKIE,
    SESSION_TTL_SECONDS,
    Account,
    AccountError,
    AccountStore,
    Invite,
)
from src.api.actor import AccountPublic, AdminOnly, identity_of
from src.api.bundle import visitor_address

router = APIRouter(tags=["accounts"])


class AccountView(BaseModel):
    id: int
    nick: str
    admin: bool = False
    blocked: bool = False


class RegisterRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    invite_token: str
    nick: str
    password: str


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    nick: str
    password: str


class ResetPasswordRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    password: str


class InviteView(BaseModel):
    id: int
    status: str
    created_at: float
    expires_at: float
    created_by: int | None = None
    used_at: float | None = None
    used_by: int | None = None
    revoked_at: float | None = None


class InviteCreated(BaseModel):
    """A fresh invite: the raw token appears only here, never stored or listed."""

    id: int
    token: str
    expires_at: float


class Ok(BaseModel):
    ok: bool = True


def _store(request: Request) -> AccountStore:
    store: AccountStore = request.app.state.accounts
    return store


def _view(account: Account) -> AccountView:
    return AccountView(
        id=account.id, nick=account.nick, admin=account.is_admin, blocked=account.blocked
    )


def _invite_view(invite: Invite) -> InviteView:
    return InviteView(
        id=invite.id,
        status=invite.status,
        created_at=invite.created_at,
        expires_at=invite.expires_at,
        created_by=invite.created_by,
        used_at=invite.used_at,
        used_by=invite.used_by,
        revoked_at=invite.revoked_at,
    )


def _fail(exc: AccountError) -> HTTPException:
    return HTTPException(status_code=exc.status_code, detail=str(exc))


def _is_https(request: Request) -> bool:
    """``Secure`` cookie behind the tunnel: the forwarded proto wins over the socket.

    The LAST ``X-Forwarded-Proto`` entry counts — the one the nearest proxy
    appended, consistent with ``_is_local`` reading the last forwarded-for entry.
    """
    forwarded = (request.headers.get("x-forwarded-proto") or "").split(",")[-1].strip()
    return (forwarded or request.url.scheme) == "https"


def _set_session_cookie(response: Response, request: Request, token: str) -> None:
    response.set_cookie(
        SESSION_COOKIE,
        token,
        max_age=int(SESSION_TTL_SECONDS),
        path="/",
        httponly=True,
        samesite="lax",
        secure=_is_https(request),
    )


def _clear_session_cookie(response: Response, request: Request) -> None:
    response.delete_cookie(
        SESSION_COOKIE, path="/", httponly=True, samesite="lax", secure=_is_https(request)
    )


@router.post(
    "/account/register", dependencies=[AccountPublic], response_model=AccountView, status_code=201
)
def post_register(body: RegisterRequest, request: Request, response: Response) -> AccountView:
    """Register by single-use invite link; logs the new account in."""
    store = _store(request)
    try:
        with store.sources.attempt(visitor_address(request.scope)):
            account, token = store.register(body.invite_token, body.nick, body.password)
    except AccountError as exc:
        raise _fail(exc) from exc
    _set_session_cookie(response, request, token)
    return _view(account)


@router.post("/account/login", dependencies=[AccountPublic], response_model=AccountView)
def post_login(body: LoginRequest, request: Request, response: Response) -> AccountView:
    """Log in with nick + password (throttled per nick and per address after failed attempts)."""
    store = _store(request)
    try:
        with store.sources.attempt(visitor_address(request.scope)):
            account, token = store.login(body.nick, body.password)
    except AccountError as exc:
        raise _fail(exc) from exc
    _set_session_cookie(response, request, token)
    return _view(account)


@router.post("/account/logout", dependencies=[AccountPublic], response_model=Ok)
def post_logout(request: Request, response: Response) -> Ok:
    """Log out: revoke the presented session (if any) and clear the cookie."""
    token = request.cookies.get(SESSION_COOKIE)
    if token:
        _store(request).revoke_session(token)
    _clear_session_cookie(response, request)
    return Ok()


@router.get("/account/me", response_model=AccountView)
def get_account_me(request: Request) -> AccountView:
    """The logged-in account behind the session cookie (401 without one)."""
    identity = identity_of(request)
    # Only the session cookie counts as logged in (T-0835 attempt 2): a seat token
    # linked to this account must not authenticate /account/me on its own.
    login_id = identity.login_account_id
    account = _store(request).get_account(login_id) if login_id else None
    if account is None or account.blocked:
        raise HTTPException(status_code=401, detail="Not logged in.")
    return _view(account)


# --- Admin tools ----------------------------------------------------------------------


@router.post(
    "/admin/invites", dependencies=[AdminOnly], response_model=InviteCreated, status_code=201
)
def post_invite(request: Request) -> InviteCreated:
    """Create a single-use invite link (the raw token is returned only now)."""
    identity = identity_of(request)
    invite, token = _store(request).create_invite(created_by=identity.login_account_id)
    return InviteCreated(id=invite.id, token=token, expires_at=invite.expires_at)


@router.get("/admin/invites", dependencies=[AdminOnly], response_model=list[InviteView])
def get_invites(request: Request) -> list[InviteView]:
    """All invite links by status (raw tokens are never stored, so never listed)."""
    return [_invite_view(invite) for invite in _store(request).list_invites()]


@router.delete("/admin/invites/{invite_id}", dependencies=[AdminOnly], response_model=InviteView)
def delete_invite(invite_id: int, request: Request) -> InviteView:
    """Revoke an unused invite link."""
    try:
        invite = _store(request).revoke_invite(invite_id)
    except AccountError as exc:
        raise _fail(exc) from exc
    return _invite_view(invite)


@router.get("/admin/accounts", dependencies=[AdminOnly], response_model=list[AccountView])
def get_admin_accounts(request: Request) -> list[AccountView]:
    """All accounts (admin tooling; never includes password hashes)."""
    return [_view(account) for account in _store(request).list_accounts()]


def _admin_target(request: Request, account_id: int) -> None:
    """An admin may not block or delete their own account through these tools."""
    if identity_of(request).login_account_id == account_id:
        raise HTTPException(status_code=422, detail="You cannot do that to your own account.")


@router.post(
    "/admin/accounts/{account_id}/block", dependencies=[AdminOnly], response_model=AccountView
)
def post_block(account_id: int, request: Request) -> AccountView:
    """Block an account; its sessions die at once."""
    _admin_target(request, account_id)
    try:
        return _view(_store(request).block_account(account_id))
    except AccountError as exc:
        raise _fail(exc) from exc


@router.post(
    "/admin/accounts/{account_id}/unblock", dependencies=[AdminOnly], response_model=AccountView
)
def post_unblock(account_id: int, request: Request) -> AccountView:
    try:
        return _view(_store(request).unblock_account(account_id))
    except AccountError as exc:
        raise _fail(exc) from exc


@router.post(
    "/admin/accounts/{account_id}/reset-password", dependencies=[AdminOnly], response_model=Ok
)
def post_reset_password(account_id: int, body: ResetPasswordRequest, request: Request) -> Ok:
    """Set a new password for someone who forgot theirs; old sessions are revoked."""
    try:
        _store(request).reset_password(account_id, body.password)
    except AccountError as exc:
        raise _fail(exc) from exc
    return Ok()


@router.delete("/admin/accounts/{account_id}", dependencies=[AdminOnly], response_model=Ok)
def delete_account(account_id: int, request: Request) -> Ok:
    """Delete an account; its sessions die with it."""
    _admin_target(request, account_id)
    try:
        _store(request).delete_account(account_id)
    except AccountError as exc:
        raise _fail(exc) from exc
    return Ok()

"""Tożsamość wykonawcy żądania (RULES.md 44.1a, 44.2) — JEDYNY punkt jej odczytu w ``api/``.

Tożsamość (``seats.Identity``) ustala middleware w ``app.py`` z tokenu miejsca (tryb sieciowy)
i kładzie ją w ``request.state.identity``. Tu zamieniamy ją na:

- ``ActorId`` — aktor akcji: tryb lokalny = nagłówek ``X-Actor-Id`` (brak = tryb zaufany);
  tryb sieciowy = gracz z tokenu (nagłówek ``X-Actor-Id`` jest ignorowany), host bez miejsca
  = operator (tryb zaufany);
- ``HostOnly`` — God-Mode / operator: tryb sieciowy wymaga roli host (inaczej 403);
- ``require_view`` / ``viewer_player`` — czyje prywatne dane wolno pokazać w GET (RULES.md 44.3);
- ``is_host_seat`` — czy dany gracz to miejsce hosta (polityka undo „host only", RULES.md 44.7).

Każdy endpoint zmieniający stan ma DOKŁADNIE jedną z zależności ``ActorId`` / ``HostOnly``
(pilnuje ``tests/test_actor_guard.py``).
"""

from __future__ import annotations

from typing import Annotated

from fastapi import Depends, Header, HTTPException, Request

from src.api.seats import LOCAL, Identity
from src.core.actor import ActorError

ACTOR_HEADER = "X-Actor-Id"


def identity_of(request: Request) -> Identity:
    """Tożsamość żądania ustalona przez middleware (domyślnie tryb lokalny)."""
    identity = getattr(request.state, "identity", None)
    return identity if isinstance(identity, Identity) else LOCAL


def get_actor(
    request: Request,
    x_actor_id: Annotated[str | None, Header(alias=ACTOR_HEADER)] = None,
) -> str | None:
    """Zwraca ``player_id`` wykonawcy albo ``None`` (tryb zaufany)."""
    identity = identity_of(request)
    if identity.network and not identity.bot:
        if identity.player_id is not None:
            return identity.player_id
        if identity.host:
            return None  # host-operator bez miejsca: tryb zaufany
        raise ActorError("You do not have a seat in this game.")
    actor = (x_actor_id or "").strip()
    return actor or None


def require_host(request: Request) -> None:
    """Uprawnienie operatora/hosta (God-Mode, Undo/Redo, edycja, nowa gra, zaproszenia)."""
    identity = identity_of(request)
    if identity.network and not identity.host:
        raise ActorError("Only the host can do this.")


def require_admin(request: Request) -> None:
    """Admin account tools (T-0832): invites, blocking, password resets.

    Local/trusted mode (no network) is the host computer operating its own
    server, so it passes; in network/public mode only an admin login account
    does — a seat token or the loopback origin alone never grants it.
    """
    identity = identity_of(request)
    if identity.network and not identity.admin:
        raise ActorError("Only an admin account can do this.")


def require_moderator(request: Request) -> None:
    """The host, or an admin account at somebody else's table (T-0921): removing a person.

    An admin is an ordinary player there, so this must never guard a route that reads or
    changes the game; how far an admin may go is up to the route. Guarded by
    ``tests/test_actor_guard.py`` to ``/lobby/kick``.
    """
    if not identity_of(request).admin:
        require_host(request)


def account_public() -> None:
    """Marker for the public account routes (register/login/logout, T-0832).

    Does not touch ``GameState``; the routes are reachable without a session
    (the middleware passes them as public). The guard in
    ``tests/test_actor_guard.py`` allows this marker only for ``/account/*``.
    """


def require_view(request: Request, player_id: str | None) -> None:
    """GET z prywatnymi danymi gracza: w sieci tylko własne (host-operator widzi wszystko)."""
    identity = identity_of(request)
    if identity.sees_everything or player_id is None:
        return
    if player_id != identity.player_id:
        raise ActorError(f"You can only see your own private information, not {player_id!r}.")


def is_host_seat(request: Request, *, host_seat: str | None, player_id: str) -> bool:
    """Whether ``player_id`` is the host's own seat (R44.7 undo policy "host").

    ``host_seat`` is the seat registered on the seat registry (``ctx.seats.host_seat``, set when
    the host sits at the table from the lobby); a request whose identity is the host seated as
    this player counts too. In local/trusted mode (no network) the local user operates the
    server, so it is the host — with no registered host seat every local request passes; once a
    host seat is registered, only that seat does. A network host-operator without a seat is
    nobody's seat here — it keeps the full-history ``/undo`` instead.
    """
    identity = identity_of(request)
    if not identity.network and host_seat is None:
        return True
    if identity.host and identity.player_id == player_id:
        return True
    return host_seat == player_id


def viewer_player(request: Request, requested: str | None) -> str | None:
    """Gracz, z którego perspektywy budujemy odpowiedź: w sieci zawsze własny (z tokenu)."""
    identity = identity_of(request)
    if identity.sees_everything:
        return requested
    return identity.player_id


def seatless_viewer(request: Request) -> bool:
    """A network viewer with no seat: a spectator, or a lobby member before seating.

    Such a viewer must never inherit the active player's perspective (the
    local-mode fallback in hand/offers/transactions reads): their private
    views are empty/observer-safe. Local mode and the host operator see
    everything, so they keep the fallback — solo play is unchanged.
    """
    identity = identity_of(request)
    return identity.network and not identity.sees_everything and identity.player_id is None


ActorId = Annotated[str | None, Depends(get_actor)]
"""Parametr routera: aktor żądania (``None`` = tryb zaufany)."""

HostOnly = Depends(require_host)
"""Zależność trasy (``dependencies=[HostOnly]``): akcja operatora/hosta."""

AdminOnly = Depends(require_admin)
"""Zależność trasy (``dependencies=[AdminOnly]``): narzędzie konta admina (T-0832)."""

ModeratorOnly = Depends(require_moderator)
"""Route dependency (``dependencies=[ModeratorOnly]``): the host or an admin account (T-0921)."""

AccountPublic = Depends(account_public)
"""Zależność trasy: publiczna operacja konta bez aktora i bez roli (T-0832)."""


def require_account(request: Request) -> None:
    """Logged-in account required (T-0835 hub/table routes): 401 without a session.

    Only the session cookie counts (``login_account_id``): a seat token linked to
    an account is a game credential, not a login (attempt 2). Guarded by
    ``tests/test_actor_guard.py`` to the ``/tables`` and ``/lobby-hub`` routes;
    those never touch a game's state, so they are classified here instead of
    ``ActorId``/``HostOnly``.
    """
    if identity_of(request).login_account_id is None:
        raise HTTPException(status_code=401, detail="Log in first.")


AccountOnly = Depends(require_account)
"""Zależność trasy: wymaga zalogowania kontem (T-0835)."""


def public_join() -> None:
    """Znacznik trasy publicznej, zmieniającej tylko lobby (dołączenie imieniem, RULES.md 44.6).

    Nie dotyka ``GameState``; dozwolona bez tokenu wyłącznie przy otwartym lobby (middleware).
    Strażnik ``tests/test_actor_guard.py`` przepuszcza ten znacznik tylko dla ``/lobby/join``
    i ``/lobby/watch`` (widz bez miejsca, T-0471).
    """


PublicJoin = Depends(public_join)
"""Zależność trasy: publiczne dołączenie do lobby (bez aktora i bez roli host)."""


def require_lobby_party(request: Request) -> None:
    """Uczestnik lobby: host albo gość, który dołączył (wspólny szkic kreatora, RULES.md 44.5a).

    Nie dotyka ``GameState``. Co dokładnie wolno, sprawdza ``lobby_draft.apply_patch``.
    Strażnik ``tests/test_actor_guard.py`` przepuszcza ten znacznik tylko dla ``/lobby/draft``
    i ``/lobby/leave``.
    """
    identity = identity_of(request)
    # Spectators may only leave (release their watch token); every other lobby
    # party action (draft patch, lobby chat) stays refused.
    if identity.spectator and not request.url.path.endswith("/lobby/leave"):
        raise ActorError("Spectators cannot take part in the lobby.")
    if identity.network and not identity.host and identity.member_id is None:
        raise ActorError("Join the lobby first.")


LobbyParty = Depends(require_lobby_party)
"""Zależność trasy: host lub gość lobby (szkic kreatora na żywo)."""

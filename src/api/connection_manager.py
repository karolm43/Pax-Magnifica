"""Menadżer połączeń WebSocket — rozsyłanie stanu do podłączonych klientów.

Każde połączenie pamięta swoją tożsamość (``seats.Identity``), bo w grze sieciowej dostaje
WŁASNĄ projekcję stanu (RULES.md 44.3): ``broadcast_each`` buduje ładunek raz na klucz widoku
(gracz / operator), nigdy jeden pełny stan dla wszystkich. ``broadcast_json`` wolno używać
wyłącznie dla danych w pełni jawnych (np. mapa). Błędy wysyłki do pojedynczego klienta nie
przerywają rozsyłania — zrywa się tylko wadliwe połączenie.

Tożsamość połączenia JEST WAŻNA TYLKO DO NASTĘPNEJ ZMIANY REJESTRU MIEJSC (RULES.md 44.2):
``SeatRegistry._save`` woła ``mark_stale``, a ``revalidate`` przelicza token każdego klienta
jeszcze raz. Wygasły token (obrót linku, „kick", nowe lobby, wczytanie zapisu) zamyka socket
kodem 4401 (``_close``) — bez tego wyrzucony gracz dostawałby dalej swoją projekcję, a stary
socket po wczytaniu zapisu dostałby rękę ``p2`` NOWEJ partii.
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from dataclasses import dataclass

from starlette.websockets import WebSocket

from src.api.seats import LOCAL, Identity

RELAY_TIMEOUT = 0.25
"""Seconds one presence send may take before it is skipped (RULES.md 44.8: loss is harmless)."""


@dataclass
class _Connection:
    """Połączenie + to, czym da się je zweryfikować ponownie (token miejsca i pochodzenie)."""

    identity: Identity
    token: str | None
    local: bool


class ConnectionManager:
    """Rejestr aktywnych połączeń WebSocket z obsługą broadcastu."""

    def __init__(self) -> None:
        self._connections: dict[WebSocket, _Connection] = {}
        self._resolve: Callable[..., Identity | None] | None = None
        self._stale = False

    def set_resolver(self, resolve: Callable[..., Identity | None]) -> None:
        """Źródło prawdy o tożsamości (``SeatRegistry.resolve``) — potrzebne do rewalidacji."""
        self._resolve = resolve

    def mark_stale(self) -> None:
        """Rejestr miejsc się zmienił: tożsamości połączeń trzeba przeliczyć ponownie."""
        self._stale = True

    async def connect(
        self,
        websocket: WebSocket,
        identity: Identity = LOCAL,
        *,
        token: str | None = None,
        local: bool = False,
    ) -> None:
        """Akceptuje połączenie i zapisuje tożsamość oraz dane do późniejszej weryfikacji."""
        await websocket.accept()
        self._connections[websocket] = _Connection(identity=identity, token=token, local=local)

    def disconnect(self, websocket: WebSocket) -> None:
        """Usuwa połączenie z rejestru (bez zamykania)."""
        self._connections.pop(websocket, None)

    async def close_for_account(self, account_id: int, *, code: int = 4401) -> None:
        """Close every live socket whose identity carries this account (T-0835)."""
        for websocket, connection in list(self._connections.items()):
            if connection.identity.account_id == account_id:
                self.disconnect(websocket)
                try:
                    await _close(websocket, code=code)
                except Exception:  # noqa: BLE001 - one broken socket must not stop the rest
                    pass

    async def close_all(self, *, code: int = 1001) -> None:
        """Closes every live socket with ``code`` and drops it (table close, T-0834).

        A socket stays registered until its close has completed or failed
        (T-0871 attempt 3): if this call is cancelled or times out mid-close,
        a retry still sees — and closes — that socket. A close that raises
        (broken socket, vanished client) drops it exactly once, here.
        """
        for websocket in list(self._connections):
            try:
                await _close(websocket, code=code)
            except Exception:  # noqa: BLE001 - one broken socket must not stop the rest
                pass
            self.disconnect(websocket)

    def player_ids(self) -> frozenset[str]:
        """Player ids with a live socket (spectators and the bot runner excluded).

        The ONE presence source for the disconnect hand-over (RULES 65.10): read fresh at
        every settle, so a socket whose identity a revalidation changed counts for its new
        seat with no extra hook. While the registry is stale (a rotation/kick may be
        waiting), each stored identity is re-resolved through ``_identity_for`` — pure:
        closes nothing and does not clear the stale flag, so a revoked link never counts
        as present even before the next revalidation sweep runs.
        """
        ids: set[str] = set()
        for connection in self._connections.values():
            identity = (
                self._identity_for(connection)
                if self._stale and self._resolve is not None
                else connection.identity
            )
            if (
                identity is not None
                and identity.player_id is not None
                and not identity.spectator
                and not identity.bot
            ):
                ids.add(identity.player_id)
        return frozenset(ids)

    def has_player(self, player_id: str) -> bool:
        """Whether any live connection carries ``player_id`` (a remount still online)."""
        return any(
            connection.identity.player_id == player_id
            for connection in self._connections.values()
        )

    def _identity_for(self, connection: _Connection) -> Identity | None:
        """Przelicza tożsamość; token miejsca MUSI nadal działać (bez fallbacku hosta)."""
        assert self._resolve is not None
        if connection.token is not None:
            return self._resolve(connection.token, local=False)
        return self._resolve(None, local=connection.local)

    async def revalidate(self) -> None:
        """Przelicza tożsamości wszystkich połączeń; wygasłe zamyka kodem 4401.

        Po tym kroku ``broadcast`` nigdy nie wyśle projekcji do klienta, którego token
        przestał obowiązywać (obrót linku, kick, nowe lobby, wczytanie zapisu).
        """
        if self._resolve is None:
            return
        # Phase 1 (no awaits): resolve EVERY connection first — remap changed identities,
        # take dropped ones out of the registry, and only then clear the stale flag. A slow
        # close in phase 2 can therefore never leave a revoked socket carrying its old
        # identity under a cleared flag (player_ids would trust it).
        dropped: list[WebSocket] = []
        for websocket, connection in list(self._connections.items()):
            identity = self._identity_for(connection)
            if identity is None:
                self.disconnect(websocket)
                dropped.append(websocket)
                continue
            if identity != connection.identity:
                self._connections[websocket] = _Connection(
                    identity=identity, token=connection.token, local=connection.local
                )
        self._stale = False
        # Phase 2: close the dropped sockets one by one; a failing close never stops others.
        for websocket in dropped:
            try:
                await _close(websocket, code=4401)
            except Exception:  # noqa: BLE001 - one broken socket must not stop the rest
                pass

    async def revalidate_if_stale(self) -> None:
        """Rewalidacja tylko po zmianie rejestru miejsc (tanie w środku broadcastu)."""
        if self._stale:
            await self.revalidate()

    async def _send(self, payloads: dict[WebSocket, object]) -> None:
        stale: list[WebSocket] = []
        for connection, payload in payloads.items():
            try:
                await connection.send_json(payload)
            except Exception:  # noqa: BLE001 — zrywamy tylko wadliwe połączenie
                stale.append(connection)
        for connection in stale:
            self.disconnect(connection)

    async def broadcast_json(self, payload: object) -> None:
        """Rozsyła TEN SAM ładunek wszystkim — tylko dane w pełni jawne (RULES.md 44.3)."""
        await self.revalidate_if_stale()
        await self._send({c: payload for c in list(self._connections)})

    async def send_to_player(self, player_id: str, payload: object) -> None:
        """Sends ``payload`` to every window of ONE player and to nobody else (T-0906).

        A local game has no seats (``network=False``): its one trusted client is the player.
        """
        await self.revalidate_if_stale()
        await self._send(
            {
                socket: payload
                for socket, connection in list(self._connections.items())
                if connection.identity.player_id == player_id or not connection.identity.network
            }
        )

    async def broadcast_each(self, build: Callable[[Identity], object]) -> None:
        """Rozsyła ładunek zbudowany osobno dla każdego klucza widoku (projekcja per gracz)."""
        await self.revalidate_if_stale()
        cache: dict[str, object] = {}
        payloads: dict[WebSocket, object] = {}
        for connection, state in list(self._connections.items()):
            key = state.identity.view_key
            if key not in cache:
                cache[key] = build(state.identity)
            payloads[connection] = cache[key]
        await self._send(payloads)

    def identity_of(self, websocket: WebSocket) -> Identity | None:
        """The identity this connection has NOW (after ``revalidate``); ``None`` = not connected."""
        connection = self._connections.get(websocket)
        return None if connection is None else connection.identity

    async def relay(self, sender: WebSocket, payload: object) -> None:
        """Sends ``payload`` to every connection except ``sender`` (RULES.md 44.8).

        Unlike ``_send`` the sends run concurrently, so neither the sender's receive loop nor
        the other players wait for a slow client: a send over ``RELAY_TIMEOUT`` is skipped (the
        message is lost, which 44.8 allows) and only an exception drops the connection.
        """
        await self.revalidate_if_stale()
        targets = [socket for socket in list(self._connections) if socket is not sender]
        if not targets:
            return
        delivered = await asyncio.gather(
            *(self._relay_one(target, payload) for target in targets)
        )
        for target, ok in zip(targets, delivered, strict=True):
            if not ok:
                self.disconnect(target)

    async def _relay_one(self, websocket: WebSocket, payload: object) -> bool:
        """``True`` = keep the connection (sent or too slow); ``False`` = broken, drop it."""
        try:
            await asyncio.wait_for(websocket.send_json(payload), RELAY_TIMEOUT)
        except TimeoutError:
            return True
        except Exception:  # noqa: BLE001 — zrywamy tylko wadliwe połączenie (jak ``_send``)
            return False
        return True

    @property
    def connection_count(self) -> int:
        """Liczba aktywnych połączeń."""
        return len(self._connections)

    @property
    def is_stale(self) -> bool:
        """Czy rejestr miejsc czeka na rewalidację (diagnostyka i testy)."""
        return self._stale


async def _close(websocket: WebSocket, *, code: int) -> None:
    """Zamyka socket, ignorując stan „już zamknięty" (np. klient zniknął wcześniej)."""
    try:
        await websocket.close(code=code)
    except RuntimeError:
        pass

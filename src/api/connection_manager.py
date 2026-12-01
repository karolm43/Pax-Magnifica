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

from collections.abc import Callable
from dataclasses import dataclass

from starlette.websockets import WebSocket

from src.api.seats import LOCAL, Identity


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
        self._stale = False
        for websocket, connection in list(self._connections.items()):
            identity = self._identity_for(connection)
            if identity is None:
                self.disconnect(websocket)
                await _close(websocket, code=4401)
                continue
            if identity != connection.identity:
                self._connections[websocket] = _Connection(
                    identity=identity, token=connection.token, local=connection.local
                )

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

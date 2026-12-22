"""Wersjonowanie migawek partii: migracje stanu PRZED walidacją (RULES.md 44.4).

``GameState`` ma ``extra="forbid"``, więc usunięcie albo zmiana nazwy pola w modelu
natychmiast psuje każdy starszy zapis (potwierdzone: ``saves/game-20261129-195716.db``
przestawał się wczytywać z ``auto_scored: Extra inputs are not permitted``).

Każda migawka w ``EventStore`` niesie więc numer schematu (kolumna ``schema_version``;
``NULL`` = zapis sprzed wersjonowania, traktowany jak wersja 0). Przy odczycie:

1. ``migrate`` prowadzi dane krok po kroku od ich wersji do :data:`CURRENT_SAVE_VERSION`,
2. ``GameState.model_validate`` waliduje już przetworzone dane.

Wersja 0→1 to ``prune_unknown``: usunięcie pól, których model już nie zna (rekurencyjnie,
po adnotacjach typów). To bezpieczne naprawa „stary zapis, nowy model": brakujące wymagane
pole nadal jest błędem, a nieznane dane tylko nie trafiają do stanu. Kolejne zmiany modelu
dopisujemy jako :data:`STEPS` (wersja N → N+1), nie zmieniając zachowania 0→1.
"""

from __future__ import annotations

import json
import types
from collections import Counter
from collections.abc import Callable
from typing import Any, Union, get_args, get_origin

from pydantic import BaseModel

from src.core.game_state import GameState

CURRENT_SAVE_VERSION = 4
"""Wersja schematu zapisywana w nowych migawkach."""


def load_state(state_json: str, version: int | None) -> GameState:
    """Parsuje migawkę z jej wersją schematu (``None`` = zapis sprzed wersjonowania).

    Raises:
        ValueError: JSON nie jest obiektem albo zapis pochodzi z nowszej wersji gry.
        pydantic.ValidationError: Dane nie przechodzą walidacji po migracjach.
    """
    raw = json.loads(state_json)
    if not isinstance(raw, dict):
        raise ValueError("A game snapshot must be a JSON object.")
    return GameState.model_validate(migrate(raw, version))


def migrate(raw: dict[str, Any], version: int | None) -> dict[str, Any]:
    """Przeprowadza dane migawki od ``version`` do :data:`CURRENT_SAVE_VERSION`."""
    current = 0 if version is None else int(version)
    if current > CURRENT_SAVE_VERSION:
        raise ValueError(
            f"This save uses schema version {current}; this build reads up to "
            f"{CURRENT_SAVE_VERSION}. Update the application to open it."
        )
    data = raw
    while current < CURRENT_SAVE_VERSION:
        data = STEPS[current](data)
        current += 1
    return data


def prune_unknown(model: type[BaseModel], data: Any) -> Any:
    """Usuwa klucze, których ``model`` nie zna (rekurencyjnie po adnotacjach pól)."""
    if not isinstance(data, dict):
        return data
    fields = model.model_fields
    pruned: dict[str, Any] = {}
    for key, value in data.items():
        field = fields.get(key)
        if field is None:
            continue  # pole usunięte/zmienione w modelu — stary zapis je porzuca
        pruned[key] = _prune_value(field.annotation, value)
    return pruned


def _prune_value(annotation: Any, value: Any) -> Any:
    """Przycina wartość zgodnie z adnotacją (model, lista, słownik, unia z modelami)."""
    if isinstance(annotation, type) and issubclass(annotation, BaseModel):
        return prune_unknown(annotation, value)
    origin = get_origin(annotation)
    if origin is None:
        return value
    args = get_args(annotation)
    if origin in (list, set, tuple) and args and isinstance(value, list):
        return [_prune_value(args[0], item) for item in value]
    if origin is dict and len(args) == 2 and isinstance(value, dict):
        return {key: _prune_value(args[1], item) for key, item in value.items()}
    if origin in (Union, types.UnionType):
        for arg in args:
            if isinstance(arg, type) and issubclass(arg, BaseModel):
                return prune_unknown(arg, value)
        return value
    return value


def number_relic_copies(raw: dict[str, Any]) -> dict[str, Any]:
    """Numbers the copies of a repeated relic in a save written before T-0245.

    The state keeps one id per relic (PAX: every Shard of the Throne is ``shard``), so an old
    snapshot has no way to tell the physical cards apart. Every place that can hold a card
    counts: the hands, the relic deck, the relic discard and the cards out of play
    (Luxarch Treatise). The ordering is the ONE rule of ``core.relics.number_copy_places`` -
    hands by player id, then the deck, the discard and the out-of-play cards - so an old save
    agrees with a game numbered from scratch. A save without copies (the official game) is
    left untouched; a card in the discard/out of play keeps its number out of circulation
    (only the deck needs a queue, since that is the only pile the central draw reads).
    """
    from src.core import relics  # locally: keeps the save layer free of hook imports

    decks = raw.get("decks")
    players = raw.get("players")
    if not isinstance(decks, dict) or not isinstance(players, dict):
        return raw
    hands: dict[str, list[str]] = {}
    placed: list[str] = []
    existing: dict[str, dict[str, list[int]]] = {}
    for player_id, player in players.items():
        if not isinstance(player, dict):
            continue
        hands[str(player_id)] = [
            relic for relic in player.get("relics") or () if isinstance(relic, str)
        ]
        placed.extend(
            card for card in player.get("placed_relics") or () if isinstance(card, str)
        )
        numbers = player.get("relic_copies")
        if isinstance(numbers, dict):
            existing[str(player_id)] = {
                str(relic_id): [int(n) for n in values if isinstance(n, int)]
                for relic_id, values in numbers.items()
                if isinstance(values, list)
            }
    piles = [
        [card for card in decks.get("relic_deck") or () if isinstance(card, str)],
        [card for card in decks.get("relic_discard") or () if isinstance(card, str)],
        placed,
    ]
    counts: Counter[str] = Counter(card for pile in piles for card in pile)
    for relics_in_hand in hands.values():
        counts.update(relics_in_hand)
    if all(count <= 1 for count in counts.values()):
        return raw
    copies, pile_numbers = relics.number_copy_places(
        counts, hands, piles, existing=existing
    )
    for player_id, player_copies in copies.items():
        if player_copies:
            players[player_id]["relic_copies"] = player_copies
    queue: dict[str, list[int]] = {}
    for relic, number in zip(piles[0], pile_numbers[0], strict=True):
        if number:
            queue.setdefault(relic, []).append(number)
    if queue:
        decks["relic_copy_queue"] = queue
    return raw


def settle_legacy_afb_raid(raw: dict[str, Any]) -> dict[str, Any]:
    """Marks pre-T-0506 Raid Formation entries as settled (schema 2 -> 3).

    The old code settled Raid Formation when the AFB dice were produced, so a legacy
    ``raid_formation`` effect entry (no ``fighters`` snapshot, no ``settled`` flag) was
    already resolved in that save: its damage is on the board, or its ship-choice offer is
    still pending. Marking it settled keeps the choice answerable (``pending`` is preserved)
    without ever settling it a second time. Only the legacy shape is touched: an entry that
    already carries the ``fighters`` snapshot is a current-shape entry (same test as
    ``battle._afb_raid``) and is left exactly as saved. ``battle._afb_raid`` also skips
    entries without the snapshot defensively."""
    combat = raw.get("active_combat")
    if not isinstance(combat, dict):
        return raw
    effects = combat.get("effects")
    if not isinstance(effects, list):
        return raw
    for entry in effects:
        if (
            isinstance(entry, dict)
            and entry.get("kind") == "raid_formation"
            and "fighters" not in entry  # only the legacy shape; current entries keep theirs
        ):
            entry["settled"] = True
    return raw


def debt_token_kinds(raw: dict[str, Any]) -> dict[str, Any]:
    """Turns pre-T-0864 debt counts into the ``tg`` kind (schema 3 -> 4, RULES.md 47.3).

    Old snapshots store ``debt_tokens = {holder: {issuer: count}}``; the state now holds
    ``{holder: {issuer: {kind: count}}}`` with kinds ``tg`` and ``commodities``. A bare count is
    the trade-goods promise it always meant, so it becomes ``{"tg": count}``. Already-shaped
    entries are left untouched.
    """
    debts = raw.get("debt_tokens")
    if not isinstance(debts, dict):
        return raw
    for by_issuer in debts.values():
        if not isinstance(by_issuer, dict):
            continue
        for issuer, value in list(by_issuer.items()):
            if isinstance(value, int):
                by_issuer[issuer] = {"tg": value}
    return raw


STEPS: dict[int, Callable[[dict[str, Any]], dict[str, Any]]] = {
    0: lambda raw: prune_unknown(GameState, raw),
    1: number_relic_copies,
    2: settle_legacy_afb_raid,
    3: debt_token_kinds,
}
"""Migracje ``wersja N -> N+1``. Klucz = wersja źródłowa (0 = brak wersji)."""

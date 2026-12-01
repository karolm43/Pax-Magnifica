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
from collections.abc import Callable
from typing import Any, Union, get_args, get_origin

from pydantic import BaseModel

from src.core.game_state import GameState

CURRENT_SAVE_VERSION = 1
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


STEPS: dict[int, Callable[[dict[str, Any]], dict[str, Any]]] = {
    0: lambda raw: prune_unknown(GameState, raw),
}
"""Migracje ``wersja N -> N+1``. Klucz = wersja źródłowa (0 = brak wersji)."""

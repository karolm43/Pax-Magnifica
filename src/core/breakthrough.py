"""Przełom frakcji (breakthrough, Thunder's Edge) — JEDYNE miejsce odblokowania przełomu.

RULES.md 43.1a (punkty centralne) i 50: odblokowanie przełomu (``breakthrough_unlocked``) idzie
przez :func:`unlock_breakthrough` (wyjątek: God-Mode w ``core/board_edit.py``). Hook „gdy
zdobywasz przełom" (np. natychmiastowe skutki przełomu danej frakcji) dopisujemy tu raz.
Zdolności przełomów NIE są kodowane — tylko stan (odblokowany / gotowy).

Źródło reguł: ``docs/rules_tirules/R_breakthroughs.md``.
"""

from __future__ import annotations

from src.core import exhaust, triggers
from src.core.game_events import GameEvent, Moment
from src.core.game_state import GameState
from src.core.messages import UNKNOWN_PLAYER_MESSAGE
from src.core.models import BreakthroughDef
from src.core.registry import StaticDataRegistry


def unlock_breakthrough(
    state: GameState, registry: StaticDataRegistry, player_id: str
) -> BreakthroughDef | None:
    """Odblokowuje przełom frakcji gracza (gotowy). MUTUJE ``state`` (klon wołającego).

    Returns:
        Zdobyty przełom albo ``None``, gdy frakcja nie ma przełomu w danych albo gracz już go ma
        (nic się wtedy nie zmienia — „gain" następuje tylko raz).

    Raises:
        ValueError: Nieznany gracz.
    """
    player = state.players.get(player_id)
    if player is None:
        raise ValueError(UNKNOWN_PLAYER_MESSAGE)
    breakthrough = registry.breakthrough_for_faction(player.faction)
    if breakthrough is None or player.breakthrough_unlocked:
        return None
    player.breakthrough_unlocked = True
    exhaust.ready_breakthrough(state, player_id)
    triggers.fire(
        state, GameEvent.COMPONENT_GAINED, Moment.WHEN, subject=player_id,
        ctx={"player": player_id, "component": f"breakthroughs:{breakthrough.id}"},
    )
    return breakthrough


def add_trade_goods(state: GameState, player_id: str, amount: int) -> None:
    """Trade goods onto the player's breakthrough card (The Sowing / The Reaping, RULES.md
    62.30) - the caller takes them from the player or the supply. MUTATES ``state``."""
    if amount < 0:
        raise ValueError("The amount of trade goods cannot be negative.")
    state.players[player_id].breakthrough_tg += amount


def take_trade_goods(state: GameState, player_id: str) -> int:
    """Removes every trade good from the breakthrough card and returns how many there were."""
    player = state.players[player_id]
    amount, player.breakthrough_tg = player.breakthrough_tg, 0
    return amount


def flip(state: GameState, player_id: str) -> None:
    """Odwraca kartę przełomu (Absolute Synergy: kładzie ją na karcie mecha). MUTUJE ``state``.

    Raises:
        ValueError: Gracz nie ma przełomu albo karta już jest odwrócona.
    """
    player = state.players.get(player_id)
    if player is None or not player.breakthrough_unlocked:
        raise ValueError("You do not have your breakthrough.")
    if player.breakthrough_flipped:
        raise ValueError("Your breakthrough is already flipped.")
    player.breakthrough_flipped = True


def flip_back(state: GameState, player_id: str) -> None:
    """Odwraca kartę przełomu z powrotem do strefy gracza (idempotentne). MUTUJE ``state``."""
    player = state.players.get(player_id)
    if player is not None:
        player.breakthrough_flipped = False

"""Żetony dowodzenia gracza: rezerwa + trzy pule na arkuszu — JEDYNE miejsce ich zmiany.

RULES.md 43.1a (punkty centralne): każda zmiana ``PlayerState.cc_reinf`` (rezerwa) oraz
``tactical_cc`` / ``fleet_cc`` / ``strategic_cc`` (pule na arkuszu dowodzenia) w ``core/``
idzie przez funkcje tego modułu (wyjątek: God-Mode w ``core/board_edit.py``).
Hook zmieniający żetony
(np. „zdobywasz dodatkowy żeton", „aktywacja bez żetonu") dopisujemy tu raz, a nie w każdym
miejscu, które kładzie, zdejmuje albo przenosi żeton.

Źródło reguł: ``docs/rules_tirules/R_command_tokens.md``, ``R_command_sheet.md``,
``R_fleet_pool.md`` (RULES.md 5). Żetony położone NA PLANSZY (``SystemState.command_tokens``)
to osobna sprawa i nie są tu zmieniane — ten moduł liczy wyłącznie to, co jest na arkuszu
i w rezerwie.

Ruchy żetonu, które modelujemy (żeton nigdy nie znika bez śladu):
  * rezerwa -> pula arkusza            (``gain_from_reinforcements``)
  * pula arkusza -> plansza / poza     (``spend_from_pool``; plansza obsługiwana przez wołającego)
  * pula arkusza -> rezerwa            (``spend_to_reinforcements``)
  * rezerwa -> plansza                 (``take_from_reinforcements``)
  * plansza -> rezerwa                 (``return_to_reinforcements``)

Funkcje operują na przekazanym ``state`` (KLON roboczy wołającego) i same go nie klonują.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from src.core import messages
from src.core.game_state import GameState, PlayerState, SystemState
from src.core.messages import UNKNOWN_PLAYER_MESSAGE

POOLS: tuple[str, ...] = ("tactical", "fleet", "strategic")

_POOL_ATTR: dict[str, str] = {
    "tactical": "tactical_cc",
    "fleet": "fleet_cc",
    "strategic": "strategic_cc",
}


def _player(state: GameState, player_id: str) -> PlayerState:
    player = state.players.get(player_id)
    if player is None:
        raise ValueError(UNKNOWN_PLAYER_MESSAGE)
    return player


def _attr(pool: str) -> str:
    attr = _POOL_ATTR.get(pool)
    if attr is None:
        raise ValueError("That command token pool is not known.")
    return attr


def pool_count(state: GameState, player_id: str, pool: str) -> int:
    """Ile żetonów jest w puli ``pool`` na arkuszu gracza."""
    return int(getattr(_player(state, player_id), _attr(pool)))


def sheet_total(state: GameState, player_id: str) -> int:
    """Suma żetonów we wszystkich trzech pulach arkusza (bez rezerwy)."""
    return sum(pool_count(state, player_id, pool) for pool in POOLS)


def reinforcements(state: GameState, player_id: str) -> int:
    """Ile żetonów gracz ma w rezerwie."""
    return _player(state, player_id).cc_reinf


def spend_from_pool(state: GameState, player_id: str, pool: str, amount: int = 1) -> None:
    """Zdejmuje ``amount`` żetonów z puli arkusza (żeton idzie na planszę lub poza grę).

    Raises:
        ValueError: Nieznana pula, ujemna ilość albo za mało żetonów w puli.
    """
    if amount < 0:
        raise ValueError("The number of command tokens cannot be negative.")
    player = _player(state, player_id)
    attr = _attr(pool)
    have = int(getattr(player, attr))
    if amount > have:
        raise ValueError(
            f"You need {amount} command tokens in your {pool} pool. You have only {have}."
        )
    setattr(player, attr, have - amount)


def spend_to_reinforcements(
    state: GameState, player_id: str, pool: str, amount: int = 1
) -> None:
    """Wydaje ``amount`` żetonów z puli arkusza i zwraca je do rezerwy (np. secondary, cele)."""
    spend_from_pool(state, player_id, pool, amount)
    return_to_reinforcements(state, player_id, amount)


def take_from_reinforcements(state: GameState, player_id: str, amount: int = 1) -> None:
    """Zabiera ``amount`` żetonów z rezerwy (żeton idzie na planszę lub do puli)."""
    if amount < 0:
        raise ValueError("The number of command tokens cannot be negative.")
    player = _player(state, player_id)
    if amount > player.cc_reinf:
        raise ValueError("Not enough command tokens in your reinforcements.")
    player.cc_reinf -= amount


def return_to_reinforcements(state: GameState, player_id: str, amount: int = 1) -> None:
    """Oddaje ``amount`` żetonów do rezerwy (np. zdjęte z planszy)."""
    if amount < 0:
        raise ValueError("The number of command tokens cannot be negative.")
    _player(state, player_id).cc_reinf += amount


def remove_from_board(state: GameState, system: SystemState, player_id: str) -> None:
    """Zdejmuje żeton gracza z systemu na planszy i oddaje go do rezerwy.

    Raises:
        ValueError: Gdy gracz nie ma w tym systemie swojego żetonu.
    """
    if player_id not in system.command_tokens:
        where = messages.system_name(state, None, system.position)
        raise ValueError(f"You have no command token in {where}.")
    system.command_tokens.remove(player_id)
    return_to_reinforcements(state, player_id, 1)


def place_token(state: GameState, system: SystemState, player_id: str) -> None:
    """Kładzie żeton gracza w systemie na planszy — JEDYNE miejsce (źródło żetonu: wołający).

    Emituje ``COMMAND_TOKEN_PLACED/AFTER`` (Z'eu Naalu: „After any player's command token is
    placed in a system”, RULES.md 62.16): aktywacja, odwrót, Diplomacy, Signal Jamming, Stymie...
    God-Mode (``board_edit``) omija tę ścieżkę.

    Raises:
        ValueError: Gracz ma już swój żeton w tym systemie (najwyżej jeden - R_command_tokens).
    """
    if player_id in system.command_tokens:
        who = messages.player_name(state, None, player_id)
        where = messages.system_name(state, None, system.position)
        raise ValueError(f"{who} already has a command token in {where}.")
    system.command_tokens.append(player_id)
    from src.core import triggers  # lokalnie: triggers importuje hooki
    from src.core.game_events import GameEvent, Moment

    # W trakcie primary karty strategii (Diplomacy) oferty nie otwierają własnego okna - czekają
    # w oknie secondary, jak oferty „after primary” (inaczej secondary nie miałoby gdzie się
    # otworzyć).
    triggers.fire(
        state, GameEvent.COMMAND_TOKEN_PLACED, Moment.AFTER, subject=player_id,
        ctx={"player": player_id, "position": system.position},
        open_window=state.pending_strategy is None,
    )


def place_on_board_from_pool(
    state: GameState, system: SystemState, player_id: str, pool: str
) -> None:
    """Kładzie w systemie żeton gracza zabrany z PULI ARKUSZA (Stymie Ω przy pustej rezerwie).

    Raises:
        ValueError: Gracz ma już żeton w systemie albo pusta pula (stan bez zmian).
    """
    if player_id in system.command_tokens:
        who = messages.player_name(state, None, player_id)
        where = messages.system_name(state, None, system.position)
        raise ValueError(f"{who} already has a command token in {where}.")
    spend_from_pool(state, player_id, pool)
    place_token(state, system, player_id)


def return_board_token_to_pool(
    state: GameState, system: SystemState, player_id: str, pool: str = "tactical"
) -> None:
    """Zdejmuje żeton gracza z systemu i kładzie go w puli arkusza (np. Counterstroke).

    W odróżnieniu od ``remove_from_board`` żeton NIE trafia do rezerwy, tylko do ``pool``.

    Raises:
        ValueError: Gdy gracz nie ma w tym systemie swojego żetonu albo nieznana pula.
    """
    _attr(pool)
    if player_id not in system.command_tokens:
        where = messages.system_name(state, None, system.position)
        raise ValueError(f"You have no command token in {where}.")
    system.command_tokens.remove(player_id)
    add_to_pool(state, player_id, pool, 1)


def place_on_board_from_reinforcements(
    state: GameState, system: SystemState, player_id: str
) -> bool:
    """Places a command token taken FROM THE PLAYER'S REINFORCEMENTS in a system (e.g. Signal
    Jamming). Returns whether a token was actually placed.

    A player has at most one token per system: when they already have one there, the token is
    placed in their reinforcements instead - nothing moves - and the effect resolves as normal
    (R_command_tokens 20; no ``COMMAND_TOKEN_PLACED``, since nothing is placed in the system).

    Raises:
        ValueError: The player's reinforcements are empty (state unchanged).
    """
    if player_id in system.command_tokens:
        return False
    take_from_reinforcements(state, player_id, 1)
    place_token(state, system, player_id)
    return True


def add_to_pool(state: GameState, player_id: str, pool: str, amount: int = 1) -> None:
    """Dodaje ``amount`` żetonów do puli arkusza (źródło żetonu obsługuje wołający)."""
    if amount < 0:
        raise ValueError("The number of command tokens cannot be negative.")
    player = _player(state, player_id)
    attr = _attr(pool)
    _check_fleet_cap(state, player_id, pool, int(getattr(player, attr)) + amount)
    setattr(player, attr, int(getattr(player, attr)) + amount)


def fleet_token_cap(state: GameState, player_id: str) -> int | None:
    """Maks. liczba żetonów w fleet pool (``None`` = bez limitu; Fleet Regulations - RULES.md 51.6).

    Hook MODIFY ``fleet_pool.token_cap``: baza 0 = brak limitu, dodatnia wartość = limit.
    """
    from src.core import rules_hooks  # lokalnie: rules_hooks -> hooki -> command_tokens

    cap = int(rules_hooks.modify(rules_hooks.POINT_FLEET_POOL_TOKEN_CAP, state, player_id, 0))
    return cap if cap > 0 else None


def foreign_fleet_tokens(state: GameState, player_id: str) -> list[str]:
    """Owners of the other players' tokens in this player's fleet pool (Edict, RULES.md 62.23)."""
    return list(_player(state, player_id).foreign_fleet_tokens)


def fleet_pool_count(state: GameState, player_id: str) -> int:
    """THE size of the fleet pool: own tokens + other players' tokens (Edict, RULES.md 62.23)."""
    player = _player(state, player_id)
    return int(player.fleet_cc) + len(player.foreign_fleet_tokens)


def add_foreign_fleet_token(state: GameState, holder_id: str, owner_id: str) -> None:
    """Puts 1 of ``owner_id``'s tokens (taken by the caller) in ``holder_id``'s fleet pool.

    Fleet Regulations does not stop it (F_mahact edict 3 - the holder then returns a token).

    Raises:
        ValueError: The pool already holds a token of that owner, or owner == holder.
    """
    holder = _player(state, holder_id)
    _player(state, owner_id)
    if owner_id == holder_id:
        raise ValueError("Your own tokens go to your fleet pool as fleet tokens.")
    if owner_id in holder.foreign_fleet_tokens:
        who = messages.player_name(state, None, owner_id)
        raise ValueError(f"The fleet pool already holds a token of {who}.")
    holder.foreign_fleet_tokens = [*holder.foreign_fleet_tokens, owner_id]


def take_foreign_fleet_token(state: GameState, holder_id: str, owner_id: str) -> None:
    """Takes ``owner_id``'s token out of ``holder_id``'s fleet pool (the caller places it).

    Raises:
        ValueError: The pool holds no token of that owner.
    """
    holder = _player(state, holder_id)
    if owner_id not in holder.foreign_fleet_tokens:
        who = messages.player_name(state, None, owner_id)
        raise ValueError(f"Your fleet pool holds no command token of {who}.")
    holder.foreign_fleet_tokens = [p for p in holder.foreign_fleet_tokens if p != owner_id]


def return_foreign_fleet_token(state: GameState, holder_id: str, owner_id: str) -> None:
    """Returns ``owner_id``'s token from the fleet pool to the OWNER's reinforcements.

    An eliminated owner keeps its token in play (R_elimination 10.6) but has no reinforcements
    left, so the token goes to the game box instead.
    """
    take_foreign_fleet_token(state, holder_id, owner_id)
    if owner_id in state.players:
        return_to_reinforcements(state, owner_id, 1)


# Chooser for a fleet pool that holds tokens of SEVERAL owners (own + other players' - Edict):
# ``fn(state, player_id, count, reason) -> True`` when it opened the player's decision (the
# removal then happens when they answer, through ``remove_chosen_fleet_tokens``).
FleetRemovalChooser = Callable[[GameState, str, int, str], bool]
_FLEET_REMOVAL_CHOOSERS: list[FleetRemovalChooser] = []


def register_fleet_removal_chooser(fn: FleetRemovalChooser) -> FleetRemovalChooser:
    """Registers the decision for "which token leaves the fleet pool" (Mahact, RULES.md 62.23)."""
    _FLEET_REMOVAL_CHOOSERS.append(fn)
    return fn


def fleet_removal_has_choice(state: GameState, player_id: str, count: int = 1) -> bool:
    """Removing ``count`` fleet pool tokens is a real choice: the pool holds tokens of at least
    2 owners (own tokens = one owner) and not all of them leave."""
    player = _player(state, player_id)
    owners = len(player.foreign_fleet_tokens) + (1 if player.fleet_cc > 0 else 0)
    return owners >= 2 and 0 < count < fleet_pool_count(state, player_id)


def remove_fleet_tokens(state: GameState, player_id: str, count: int = 1, reason: str = "") -> None:
    """"Remove N tokens from your fleet pool and return them to the reinforcements" - THE point.

    With tokens of several owners in the pool (the Mahact's Edict) the PLAYER picks which ones
    leave (registered chooser - a decision offer; ``reason`` names the effect). Without a choice
    (one owner only, or the whole pool goes) they leave at once; another player's token goes back
    to its OWNER's reinforcements (F_mahact edict 2). MUTATES ``state``.
    """
    count = min(max(0, count), fleet_pool_count(state, player_id))
    if count == 0:
        return
    if fleet_removal_has_choice(state, player_id, count):
        for chooser in _FLEET_REMOVAL_CHOOSERS:
            if chooser(state, player_id, count, reason):
                return
    for _ in range(count):
        remove_fleet_token(state, player_id)


def remove_chosen_fleet_tokens(
    state: GameState, player_id: str, own: int, foreign: list[str]
) -> None:
    """The player's answer: ``own`` own fleet tokens + one token of each owner in ``foreign``.

    Raises:
        ValueError: More own tokens than in the pool, an owner without a token there, repeats.
    """
    player = _player(state, player_id)
    if own < 0 or own > player.fleet_cc:
        raise ValueError(f"Your fleet pool holds only {player.fleet_cc} of your own tokens.")
    if len(set(foreign)) != len(foreign):
        raise ValueError("Each other player has at most 1 token in your fleet pool.")
    for owner in foreign:
        if owner not in player.foreign_fleet_tokens:
            who = messages.player_name(state, None, owner)
            raise ValueError(f"Your fleet pool holds no command token of {who}.")
    if own:
        spend_to_reinforcements(state, player_id, "fleet", own)
    for owner in foreign:
        return_foreign_fleet_token(state, player_id, owner)


def remove_fleet_token(state: GameState, player_id: str) -> str | None:
    """Removes 1 fleet pool token WITHOUT asking (no choice: ``fleet_removal_has_choice`` is
    false, or no chooser applies) - effects go through ``remove_fleet_tokens``.

    Own token when the pool holds one; otherwise another player's token, back to its owner's
    reinforcements (F_mahact edict 2). Returns the owner of the removed token (``None`` = the
    pool was empty, nothing happens).
    """
    player = _player(state, player_id)
    if player.fleet_cc > 0:
        spend_to_reinforcements(state, player_id, "fleet")
        return player_id
    if player.foreign_fleet_tokens:
        owner = sorted(player.foreign_fleet_tokens)[0]
        return_foreign_fleet_token(state, player_id, owner)
        return owner
    return None


def _check_fleet_cap(state: GameState, player_id: str, pool: str, new_value: int) -> None:
    if pool != "fleet":
        return
    cap = fleet_token_cap(state, player_id)
    foreign = len(_player(state, player_id).foreign_fleet_tokens)
    new_value += foreign  # other players' tokens count against the cap (F_mahact edict 3)
    if cap is not None and new_value > cap and new_value > fleet_pool_count(state, player_id):
        raise ValueError(f"Fleet Regulations: you cannot have more than {cap} tokens in your "
                         "fleet pool.")


_POOL_LABELS: dict[str, str] = {
    "tactical": "Tactic",
    "fleet": "Fleet",
    "strategic": "Strategy",
}


def pool_choice_options(amount: int) -> list[dict[str, Any]]:
    """Options for choosing a pool for each of ``amount`` command tokens (one option per token)."""
    from src.core import offer_inputs as oi  # local: keeps the core module import graph flat

    return [
        oi.option(pool, f"{_POOL_LABELS[pool]} pool", f"{pool}#{index}")
        for pool in POOLS
        for index in range(amount)
    ]


def pool_choice_inputs(
    state: GameState,
    player_id: str,
    amount: int,
    *,
    label: str = "Pools for the command tokens",
) -> list[dict[str, Any]]:
    """ONE "pools" multi input for a gain of ``amount`` command tokens from reinforcements.

    The amount is capped by the reinforcements (R_command_tokens); with no token there is no
    decision and the caller gains nothing. Shared by every "gain N command tokens, choose the
    pools" effect (Custodian's Favour, Operation Archon, PAX Darktalon Treilla).
    """
    from src.core import offer_inputs as oi  # local: keeps the core module import graph flat

    del state, player_id
    if amount <= 0:
        return []
    return [oi.multi("pools", label, pool_choice_options(amount), amount, amount)]


def apply_pool_choice(
    state: GameState, player_id: str, amount: int, picks: list[Any]
) -> None:
    """Validate the "pools" answer and move the tokens from the reinforcements to the pools.

    ``amount`` tokens were asked for; a token that can no longer be placed (empty reinforcements,
    the fleet cap) is not gained, like any gain from reinforcements (R_command_tokens 3.1).
    """
    from collections import Counter

    if amount <= 0:
        return
    if len(picks) != amount or any(pick not in POOLS for pick in picks):
        raise ValueError(f"Choose a pool for each of the {amount} command tokens ('pools').")
    gain_from_reinforcements(state, player_id, dict(Counter(picks)))


def _fleet_room(state: GameState, player_id: str) -> int:
    """How many more of the player's own tokens the fleet pool may take (Fleet Regulations)."""
    cap = fleet_token_cap(state, player_id)
    if cap is None:
        return 1 << 62  # no cap in play
    return max(0, cap - fleet_pool_count(state, player_id))


def gain_from_reinforcements(
    state: GameState, player_id: str, pools: dict[str, int]
) -> dict[str, int]:
    """Moves command tokens from the reinforcements into ``pools`` (``{"tactical": n, ...}``).

    Each token leaves the reinforcements only when it is really placed in its pool, so a token
    that cannot be placed is simply not gained (R_command_tokens 3, 3.1): an empty reinforcement
    pool ends the gain, and a fleet pool at the Fleet Regulations cap skips only its fleet token.
    The pools are filled in the order given by ``pools`` (the caller's clause order), so with
    fewer tokens than asked the first pools in that order are served. No token is ever deducted
    twice, and the total (pools + reinforcements) never changes.

    Returns:
        The amounts actually gained, per pool (a pool that could not take its tokens is absent).

    Raises:
        ValueError: Unknown pool or a negative amount (state unchanged).
    """
    for pool in pools:
        _attr(pool)
    for amount in pools.values():
        if amount < 0:
            raise ValueError("The number of command tokens cannot be negative.")
    player = _player(state, player_id)
    gained: dict[str, int] = {}
    for pool, amount in pools.items():
        room = amount
        if pool == "fleet":
            room = min(room, _fleet_room(state, player_id))
        take = min(room, player.cc_reinf)
        if take <= 0:
            continue
        take_from_reinforcements(state, player_id, take)
        add_to_pool(state, player_id, pool, take)
        gained[pool] = take
    return gained


def set_pools(state: GameState, player_id: str, pools: dict[str, int]) -> None:
    """Ustawia rozkład żetonów w pulach arkusza (przerozdzielenie; suma ustalona przez wołającego).

    ``pools`` musi zawierać wszystkie trzy pule i nie może mieć wartości ujemnych.
    """
    if set(pools) != set(POOLS):
        raise ValueError("Specify all command token pools (tactical, fleet, strategic).")
    if min(pools.values()) < 0:
        raise ValueError("Command token pools cannot be negative.")
    player = _player(state, player_id)
    _check_fleet_cap(state, player_id, "fleet", pools["fleet"])
    for pool, amount in pools.items():
        setattr(player, _attr(pool), amount)


# Alternatives to paying a secondary ability's command token (Jae Mir Kan: "remove 1 of the
# active player's command tokens from the board and use it instead", RULES.md 62.23).
# key -> (systems the player may take a token from now - empty = unavailable, spend fn).
SecondaryTargets = Callable[[GameState, str], list[str]]
SecondarySpend = Callable[[GameState, str, str], None]
_SECONDARY_ALTERNATIVES: dict[str, tuple[str, SecondaryTargets, SecondarySpend]] = {}


def register_secondary_alternative(
    key: str, label: str, targets: SecondaryTargets, spend: SecondarySpend
) -> None:
    """Registers a way to pay a secondary's token otherwise (hook modules, at import)."""
    _SECONDARY_ALTERNATIVES[key] = (label, targets, spend)


def secondary_token_alternatives(state: GameState, player_id: str) -> list[dict[str, Any]]:
    """``[{key, label, systems}]`` usable by the player for the current secondary's token."""
    from src.core import rules_hooks  # local: rules_hooks -> hooks -> command_tokens

    rules_hooks.all_hooks()  # loads the hook modules (they register the alternatives)
    found: list[dict[str, Any]] = []
    for key, (label, targets, _spend) in sorted(_SECONDARY_ALTERNATIVES.items()):
        systems = targets(state, player_id)
        if systems:
            found.append({"key": key, "label": label, "systems": systems})
    return found


def spend_secondary_alternative(
    state: GameState, player_id: str, key: object, system: object
) -> None:
    """Pays the secondary's token through alternative ``key`` from ``system`` (MUTATES).

    Raises:
        ValueError: Unknown / unavailable alternative or a system it cannot use.
    """
    entry = _SECONDARY_ALTERNATIVES.get(str(key))
    if entry is None:
        raise ValueError("That way to pay the command token is not known.")
    _label, targets, spend = entry
    systems = targets(state, player_id)
    if not systems:
        raise ValueError("You cannot use that ability to pay the command token now.")
    where = str(system) if system else systems[0]  # "Auto" = the first system (RULES.md 62.23)
    if where not in systems:
        raise ValueError("Choose a system that holds one of the active player's tokens.")
    spend(state, player_id, where)


# Źródło żetonu wydawanego „z puli strategicznej" (parametr ``token_source`` efektów).
SOURCE_POOL = "pool"
SOURCE_SCEPTER = "scepter"


def _scepter_relic(state: GameState, player_id: str) -> str | None:
    """Gotowy relikt pozwalający wydać żeton z rezerwy zamiast z puli (Scepter of Emelpar)."""
    from src.core import rules_hooks  # leniwie: rules_hooks -> hooks -> command_tokens

    ready = rules_hooks.forbidden(
        rules_hooks.POINT_STRATEGY_TOKEN_FROM_REINFORCEMENTS, state, player_id
    )
    return next(iter(sorted(ready)), None)


def strategy_token_sources(state: GameState, player_id: str) -> list[str]:
    """Skąd gracz może teraz wydać żeton „z puli strategicznej": ``pool`` i/lub ``scepter``.

    C_relics (Scepter of Emelpar): relikt działa przy KAŻDYM wydaniu z puli strategicznej
    (secondary, zdolności frakcji, cele); bez żetonu w rezerwie trzeba wydać żeton z arkusza.
    """
    player = state.players.get(player_id)
    if player is None:
        return []
    sources: list[str] = []
    if player.strategic_cc >= 1:
        sources.append(SOURCE_POOL)
    if player.cc_reinf >= 1 and _scepter_relic(state, player_id) is not None:
        sources.append(SOURCE_SCEPTER)
    return sources


def can_spend_strategy_token(state: GameState, player_id: str) -> bool:
    """Czy gracz może wydać 1 żeton z puli strategicznej (wprost albo przez Scepter)."""
    return bool(strategy_token_sources(state, player_id))


def strategy_token_input(state: GameState, player_id: str) -> list[dict[str, object]]:
    """Wejście decyzji „skąd żeton" dla efektów wydających żeton z puli strategicznej.

    Pusta lista, gdy Scepter nie wchodzi w grę (płaci się po prostu z puli). Gdy wchodzi, gracz
    WIDZI wybór (``always``) - wyczerpanie reliktu to jego decyzja (C_relics: „you may").
    """
    from src.core import offer_inputs as oi

    sources = strategy_token_sources(state, player_id)
    if SOURCE_SCEPTER not in sources:
        return []
    relic = _scepter_relic(state, player_id) or "emelpar"
    labels = {
        SOURCE_POOL: "Spend a token from your strategy pool",
        SOURCE_SCEPTER: "Exhaust the Scepter of Emelpar: spend a token from your reinforcements",
    }
    options = [
        oi.option(src, labels[src], ref=("relic", relic) if src == SOURCE_SCEPTER else None)
        for src in sources
    ]
    return [oi.choice("token_source", "Command token", options, always=True)]


def spend_strategy_token(
    state: GameState, player_id: str, *, source: object = SOURCE_POOL
) -> None:
    """Wydaje 1 żeton z puli strategicznej (secondary, cele, zdolności) - JEDYNY punkt takiego
    wydania.

    ``source="scepter"`` (Scepter of Emelpar: „spend a token from your reinforcements instead"):
    silnik wyczerpuje gotowy relikt, żeton schodzi z REZERWY i wydany wraca do rezerwy - liczniki
    się nie zmieniają. Gdy rezerwa jest pusta, gracz musi wydać żeton z arkusza (C_relics).
    Inna wartość (``None``, ``"pool"``) = zwykłe wydanie z puli strategicznej.

    Raises:
        ValueError: Za mało żetonów w puli strategicznej albo w rezerwie / brak gotowego reliktu.
    """
    if source == SOURCE_SCEPTER:
        relic = _scepter_relic(state, player_id)
        if relic is None:
            raise ValueError("You have no ready relic that lets you spend a reserve token.")
        if _player(state, player_id).cc_reinf < 1:
            raise ValueError(
                "You have no command token in your reinforcements - spend one from your "
                "command sheet instead."
            )
        from src.core import exhaust  # leniwie (exhaust nie zależy od tego modułu)

        exhaust.exhaust_relic(state, player_id, relic)
        return  # żeton z rezerwy zostaje wydany i wraca do rezerwy: bez zmiany liczników
    if _player(state, player_id).strategic_cc < 1:
        raise ValueError("You need 1 command token in your strategy pool.")
    spend_to_reinforcements(state, player_id, "strategic")
    # „After you spend a token from your strategy pool” (Magmus, RULES.md 62.13): każdy żeton
    # osobno (C_objectives: Lead From the Front = 3 razy); Scepter (wyżej) nie wydaje z puli.
    from src.core import triggers  # lokalnie: triggers importuje hooki
    from src.core.game_events import GameEvent, Moment

    triggers.fire(
        state, GameEvent.STRATEGY_TOKEN_SPENT, Moment.AFTER, subject=player_id,
        ctx={"player": player_id},
    )

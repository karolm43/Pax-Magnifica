"""Talia reliktów, posiadanie, wyczerpywanie i purge reliktu (RULES.md 50, 59).

Efekty konkretnych reliktów: ``core/relic_cards.py`` (ACTION) i ``core/hooks/relics_*.py``
(pasywne i zdarzeniowe). Tu tylko wspólne operacje na karcie: dobranie z talii, przekazanie
(transakcja / Shard of the Throne), purge i wyjście z gry z haczykami „gdy tracisz tę kartę".

Talia powstaje leniwie z największej talii typu ``relic`` aktywnych źródeł (jak talia agend,
``card_draw.ensure_agenda_deck``); pusta talia tasuje się ze stosu odrzuconych.
"""

from __future__ import annotations

import random
from collections import Counter
from collections.abc import Callable, Mapping
from typing import Any

from src.core import triggers
from src.core.dice import next_rng
from src.core.game_events import GameEvent, Moment
from src.core.game_state import GameState
from src.core.registry import StaticDataRegistry

_RELIC_DECK = "relic"

# A relic that RAISES the secret-objective limit (The Obsidian) lowers it again when it leaves play.
# The central loss path compares the limit before and after the removal and, when it dropped and the
# player is now over it, discards 1 unscored secret objective. A real choice between several cards
# is a mandatory offer, opened as this internal ability; the card is already gone, so its hook uses
# a general-rule source. No card id is named here - any future limit-raising card gets the rule.
SECRET_LIMIT_TRIM = "relics:lost:secret_trim"

# Efekt „gdy tracisz tę kartę” (Shard of the Throne: -1 VP): (stan, gracz tracący) -> None.
LostFn = Callable[[GameState, str], None]
_ON_LOST: dict[str, LostFn] = {}
# PAX versions: (źródło modułu, id reliktu) -> efekt utraty (R67.8).
_VARIANT_ON_LOST: dict[tuple[str, str], LostFn] = {}


def on_lost(
    relic_id: str, *, variant: str | None = None
) -> Callable[[LostFn], LostFn]:
    """Rejestruje efekt utraty reliktu (przekazanie lub purge). Jeden efekt na relikt.

    ``variant`` = źródło modułu wariantu (``variants.entry_active``, R67.8).
    """
    if variant is not None:
        def decorate_variant(fn: LostFn) -> LostFn:
            stored = (variant, relic_id)
            if stored in _VARIANT_ON_LOST:
                raise ValueError(
                    f"Loss effect already registered for {relic_id} ({variant})."
                )
            _VARIANT_ON_LOST[stored] = fn
            return fn

        return decorate_variant

    def decorate(fn: LostFn) -> LostFn:
        if relic_id in _ON_LOST:
            raise ValueError(f"Loss effect already registered for {relic_id}.")
        _ON_LOST[relic_id] = fn
        return fn

    return decorate


def lost_effects_for(
    registry: StaticDataRegistry | None, relic_id: str
) -> list[LostFn]:
    """Efekty utraty reliktu w wersji, która jest w grze (pusto = brak / zastąpiona).

    ``registry`` omitted = the hooks' bound registry (call sites without one). Official first,
    then the variant delta when the component is ``inherit_official``.
    """
    from src.core import relic_actions, rules_hooks, variants  # lokalnie: unika cyklu

    reg = registry if registry is not None else rules_hooks.bound_registry()
    if reg is None:
        entry = _ON_LOST.get(relic_id)
        return [entry] if entry is not None else []
    return variants.active_entries(
        reg, relic_actions.effect_key(relic_id), _ON_LOST.get(relic_id),
        _VARIANT_ON_LOST, relic_id,
    )


def lost_effect_for(
    registry: StaticDataRegistry | None, relic_id: str
) -> LostFn | None:
    """The effective loss effect (``None`` = none / replaced and inert)."""
    entries = lost_effects_for(registry, relic_id)
    return entries[-1] if entries else None


# PAX relic units (R67.8, user decision 2026-12-07): a relic card that places ONE fixed unit and
# the unit leave play together. The card registers the pair here. Purging the card removes the
# unit, and ``transfer`` refuses to move such a card at all (the unit keeps it in play). The
# reverse trip (a destroyed unit purges its card) is the card's own hook.
_VARIANT_UNIT_OF_RELIC: dict[tuple[str, str], str] = {}


def link_unit(relic_id: str, base_type: str, *, variant: str) -> None:
    """Registers the unit ``relic_id`` places (``variant`` = the card version's source)."""
    _VARIANT_UNIT_OF_RELIC[(variant, relic_id)] = base_type


def _required_registry(registry: StaticDataRegistry | None) -> StaticDataRegistry:
    """The game's static data: the argument, else the hooks' bound one (never a guess).

    Raises:
        ValueError: Neither was given, so a relic card cannot be resolved against the catalog.
    """
    from src.core import rules_hooks  # locally: keeps the module import graph acyclic

    reg = registry if registry is not None else rules_hooks.bound_registry()
    if reg is None:
        raise ValueError(
            "The static data registry is not bound: pass the game's registry."
        )
    return reg


def unit_of_relic(registry: StaticDataRegistry, relic_id: str) -> str | None:
    """The unit base type the card in play places, or ``None`` (not a relic unit card)."""
    from src.core import relic_actions, variants  # locally: keeps the import graph acyclic

    entries = variants.active_entries(
        registry, relic_actions.effect_key(relic_id), None,
        _VARIANT_UNIT_OF_RELIC, relic_id,
    )
    return entries[-1] if entries else None


def take_refused(
    state: GameState,
    registry: StaticDataRegistry | None,
    giver_id: str,
    receiver_id: str,
    relic_id: str,
) -> bool:
    """Would passing this card to ``receiver_id`` reach a unit that refuses the effect?

    A relic UNIT card is one fixed piece: its unit ignores another player's faction abilities
    (plots count as one - ``unit_immunity.OPPONENT_FACTION_ABILITY``), so no clause may take the
    card away from its owner (C_relics "Plenary Orbital", "Tyrant's Lament"). :func:`transfer`
    enforces it, and an offer's inputs ask first so the card is never even listed.
    """
    from src.core import unit_immunity  # locally: keeps the import graph acyclic

    base_type = unit_of_relic(_required_registry(registry), relic_id)
    if base_type is None:
        return False
    return unit_immunity.immune_to_faction_ability(
        state, giver_id, base_type, receiver_id
    )


def _remove_linked_unit(
    state: GameState, player_id: str, relic_id: str, registry: StaticDataRegistry | None
) -> None:
    """Takes the card's unit off the board (one fixed piece; mutates ``state``)."""
    base_type = unit_of_relic(_required_registry(registry), relic_id)
    if base_type is None:
        return
    from src.core import unit_ops  # locally: unit_ops imports triggers/activity

    for system in state.systems.values():
        for zone in ("space", *sorted(system.planet_units)):
            count = unit_ops.count_in_zone(system, zone, player_id, base_type)
            if count > 0:
                unit_ops.remove_units(state, system, zone, player_id, base_type, count)


def ensure_relic_deck(
    state: GameState, registry: StaticDataRegistry, rng: random.Random | None = None
) -> None:
    """Leniwie zasiewa talię reliktów (potasowana, seedowalnie). Mutuje ``state``."""
    from src.core.objectives import deck_card_ids  # lokalnie: objectives importuje card_draw

    decks = state.decks
    if decks.relic_deck_seeded:
        return
    # Relikty już leżące u graczy nie wracają do talii (np. stan z God-Mode). Duplicate cards
    # (Shard of the Throne copies) are COUNTED, not collapsed: a player holding one copy only
    # takes ONE copy out of the deck.
    held: Counter[str] = Counter(
        relic for player in state.players.values() for relic in player.relics
    )
    cards = []
    for card in deck_card_ids(registry, _RELIC_DECK, state):
        if held[card] > 0:
            held[card] -= 1
            continue
        cards.append(card)
    (rng or next_rng(state)).shuffle(cards)
    decks.relic_deck = cards
    decks.relic_discard = []
    decks.relic_deck_seeded = True


def _fire_gained(state: GameState, player_id: str, relic: str) -> None:
    """„When you gain this card”: karta jest już źródłem hooka, więc może zareagować na siebie."""
    triggers.fire(
        state, GameEvent.COMPONENT_GAINED, Moment.WHEN, subject=player_id,
        ctx={"player": player_id, "component": f"relics:{relic}"},
    )


def record_reveal(
    state: GameState,
    player_id: str,
    relic: str | None,
    source: str,
    detail: Mapping[str, Any] | None = None,
) -> None:
    """Zapisuje jawne odsłonięcie reliktu dla widowiska u wszystkich graczy (RULES.md 59.8).

    ``source``: ``fragments`` (detail: ``fragments``, ``kind``), ``fracture`` (detail:
    ``planet``), ``explore`` (detail: ``card``) albo ``deck``. ``relic=None`` = talia była pusta.
    Mutuje ``state``.
    """
    state.relic_reveal_seq += 1
    state.relic_reveal = {
        "seq": state.relic_reveal_seq,
        "playerId": player_id,
        "relicId": relic,
        "source": source,
        **dict(detail or {}),
    }


def draw_relic(
    state: GameState,
    registry: StaticDataRegistry,
    player_id: str,
    *,
    source: str = "deck",
    detail: Mapping[str, Any] | None = None,
) -> str | None:
    """Gracz dobiera wierzchni relikt i kładzie go przed sobą. Mutuje ``state`` (klon).

    Każde dobranie (także nieudane przy pustej talii) jest odsłonięciem dla wszystkich
    (``record_reveal``); ``source``/``detail`` opisują, skąd przyszedł relikt.

    Returns:
        Id dobranego reliktu albo ``None``, gdy talia (i stos odrzuconych) jest pusta.
    """
    player = state.players.get(player_id)
    if player is None:
        raise ValueError(f"Unknown player: {player_id}")
    ensure_relic_deck(state, registry)
    decks = state.decks
    if not decks.relic_deck and decks.relic_discard:
        reshuffled = list(decks.relic_discard)
        next_rng(state).shuffle(reshuffled)
        decks.relic_deck = reshuffled
        decks.relic_discard = []
    if not decks.relic_deck:
        record_reveal(state, player_id, None, source, detail)
        return None
    relic = decks.relic_deck.pop(0)
    player.relics = [*player.relics, relic]
    record_reveal(state, player_id, relic, source, detail)
    _fire_gained(state, player_id, relic)
    return relic


def relic_label(relic_id: str) -> str:
    """Nazwa reliktu z katalogu do komunikatów dla gracza (id, gdy katalog niedostępny)."""
    from src.core import rules_hooks  # lokalnie: unika cyklu importów
    from src.core.components import ComponentCategory

    registry = rules_hooks.bound_registry()
    card = registry.catalog.get(ComponentCategory.RELIC, relic_id) if registry else None
    name = getattr(card, "name", None)
    return str(name) if name else relic_id


def _remove(
    state: GameState,
    player_id: str,
    relic_id: str,
    registry: StaticDataRegistry | None = None,
) -> None:
    """Zdejmuje JEDNĄ kopię reliktu ze strefy gracza (także ze stanu wyczerpania) i odpala
    efekt utraty.

    Duplicate cards (Shard of the Throne copies) stay distinct entries in ``PlayerState.relics``:
    losing the card takes exactly ONE copy, the player keeps the rest (R67 §67.4). The loss
    effect fires once per copy taken. When the card RAISED the secret-objective limit, losing it
    trims an over-limit unscored secret objective (``_trim_secret_objectives``).
    """
    player = state.players[player_id]
    if relic_id not in player.relics:
        raise ValueError(f"{player_id} does not have the relic {relic_label(relic_id)}.")
    from src.core import secret_objectives  # locally: keeps the import graph acyclic

    limit_before = secret_objectives.secret_limit(state, player_id)
    index = player.relics.index(relic_id)
    player.relics = [*player.relics[:index], *player.relics[index + 1:]]
    if relic_id in player.exhausted_relics:
        index = player.exhausted_relics.index(relic_id)
        player.exhausted_relics = [
            *player.exhausted_relics[:index], *player.exhausted_relics[index + 1:]
        ]
    for lost in lost_effects_for(registry, relic_id):
        lost(state, player_id)
    if secret_objectives.secret_limit(state, player_id) < limit_before:
        _trim_secret_objectives(state, player_id)


def _trim_secret_objectives(state: GameState, player_id: str) -> None:
    """One trim in the central relic-loss path (C_relics "The Obsidian", Neuraloop).

    Only a loss that LOWERED the secret-objective limit calls it (the caller compares the limit
    around the removal): a player now over the limit discards 1 UNSCORED secret objective.
    Scored objectives are never discarded and no victory point is lost. A single unscored card
    still opens a one-option mandatory offer (the player sees which card leaves); with none to
    discard there is no offer. MUTATES ``state``.
    """
    from src.core import secret_objectives  # locally: keeps the import graph acyclic

    if secret_objectives.excess(state, player_id) <= 0:
        return
    triggers.fire(
        state,
        GameEvent.FACTION_ABILITY_USED,
        Moment.AFTER,
        subject=player_id,
        ctx={"player": player_id, "ability": SECRET_LIMIT_TRIM},
    )


def place_out_of_play(
    state: GameState,
    player_id: str,
    relic_id: str,
    *,
    registry: StaticDataRegistry | None = None,
) -> None:
    """Puts the card OUT of the play area (Luxarch Treatise: placed next to the game board).

    The card leaves ``player.relics`` (so no offer - Neuraloop, Siphon - and no relic effect can
    reach it any more) but is not purged: it waits in ``player.placed_relics`` until
    :func:`purge_relic` takes it out of the game. Loss effects fire as on every other way out of
    the play area (C_relics: "when it leaves play by Siphon or any other effect"). MUTATES.

    Raises:
        ValueError: The player does not have the relic.
    """
    _remove(state, player_id, relic_id, registry)
    player = state.players[player_id]
    player.placed_relics = [*player.placed_relics, relic_id]


def transfer(
    state: GameState,
    giver_id: str,
    receiver_id: str,
    relic_id: str,
    *,
    registry: StaticDataRegistry | None = None,
) -> None:
    """Przenosi relikt ze strefy ``giver_id`` do strefy ``receiver_id`` (mutuje).

    Dawca traci kartę (efekt utraty), odbiorca ją zdobywa (hook „when you gain”). Karta trafia
    do odbiorcy GOTOWA. ``registry`` = the game's static data (omitted = the hooks' bound one).

    A relic UNIT card is never moved: its unit refuses another player's effect, so no clause may
    take the card (``take_refused``). Every caller that moves a relic goes through this guard.

    Raises:
        ValueError: Gracz nie ma tego reliktu / karta należy do jednostki.
    """
    giver = state.players[giver_id]
    if relic_id not in giver.relics:
        raise ValueError(f"{giver_id} does not have the relic {relic_label(relic_id)}.")
    if take_refused(state, registry, giver_id, receiver_id, relic_id):
        raise ValueError(
            f"{relic_label(relic_id)} cannot be taken: its unit is not affected by another "
            "player's faction abilities."
        )
    _remove(state, giver_id, relic_id, registry)
    receiver = state.players[receiver_id]
    receiver.relics = [*receiver.relics, relic_id]
    _fire_gained(state, receiver_id, relic_id)


def purge_relic(
    state: GameState,
    player_id: str,
    relic_id: str,
    *,
    registry: StaticDataRegistry | None = None,
) -> None:
    """Purge reliktu gracza: karta wychodzi z gry na stałe (nie wraca do talii ani stosu).

    A relic UNIT card takes its unit off the board with it (``link_unit``; user decision
    2026-12-07), so every purge path - Neuraloop, Lightrail, The Silver Flame - gets the removal.
    A card already OUT of the play area (``place_out_of_play``: Luxarch Treatise) is purged from
    ``player.placed_relics``; its loss effect already fired when it left.

    Mutuje ``state``. ``registry`` as in :func:`transfer`. Raises:
        ValueError: Gracz nie ma tego reliktu.
    """
    player = state.players.get(player_id)
    if player is None:
        raise ValueError(f"Unknown player: {player_id}")
    if relic_id in player.placed_relics:
        index = player.placed_relics.index(relic_id)
        player.placed_relics = [
            *player.placed_relics[:index], *player.placed_relics[index + 1:]
        ]
    else:
        _remove(state, player_id, relic_id, registry)
    _remove_linked_unit(state, player_id, relic_id, registry)
    state.decks.purged = [*state.decks.purged, relic_id]


def detach(
    state: GameState,
    player_id: str,
    relic_id: str,
    *,
    registry: StaticDataRegistry | None = None,
) -> None:
    """Zdejmuje relikt ze strefy gracza BEZ purge (np. Nano-Forge przyczepiony do planety).

    Karta nie wraca do talii ani nie trafia do purge - wołający kładzie ją gdzie indziej.
    Efekt utraty ("gdy tracisz tę kartę") odpala się jak przy każdym zejściu ze strefy.
    ``registry`` as in :func:`transfer`.
    """
    _remove(state, player_id, relic_id, registry)


def is_ready(state: GameState, player_id: str, relic_id: str) -> bool:
    """Czy gracz ma relikt i nie jest on wyczerpany."""
    player = state.players.get(player_id)
    return (
        player is not None
        and relic_id in player.relics
        and relic_id not in player.exhausted_relics
    )

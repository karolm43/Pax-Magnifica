"""Wyczerpywanie i odświeżanie komponentów gracza — JEDYNE miejsce zmiany tych stanów.

RULES.md 43.1a (punkty centralne): każda zmiana ``exhausted_planets``,
``exhausted_technologies``, ``exhausted_strategy_cards``, ``leader_states`` oraz
``breakthrough_exhausted`` w ``core/`` idzie przez funkcje tego modułu
(wyjątek: God-Mode w ``core/board_edit.py``). Hook wpływający na wyczerpywanie
(np. „odśwież planetę po zdobyciu", „ta zdolność nie wyczerpuje") dopisujemy tu raz.

Źródło reguł: ``docs/rules_tirules/R_exhausted.md``, ``R_readied.md`` (RULES.md 27). Stan „gotowy"
= posiadana planeta/technologia, której nie ma na liście wyczerpanych; odczyt nadal wprost z listy.

Funkcje operują na przekazanym ``state`` (KLON roboczy wołającego) i same go nie klonują.
"""

from __future__ import annotations

from collections.abc import Iterable

from src.core import relic_planets, variants
from src.core.game_state import GameState, PlayerState
from src.core.messages import UNKNOWN_PLAYER_MESSAGE


def _player(state: GameState, player_id: str) -> PlayerState:
    player = state.players.get(player_id)
    if player is None:
        raise ValueError(UNKNOWN_PLAYER_MESSAGE)
    return player


def exhaust_planets(state: GameState, player_id: str, planets: Iterable[str]) -> None:
    """Wyczerpuje planety gracza (kolejność zachowana; już wyczerpana nie dubluje się)."""
    player = _player(state, player_id)
    current = list(player.exhausted_planets)
    newly: list[str] = []
    for planet in planets:
        if relic_planets.is_pseudo(planet):  # relikt działający jak planeta (The Triad)
            exhaust_relic(state, player_id, relic_planets.relic_of(planet))
        elif planet not in current:
            current.append(planet)
            newly.append(planet)
    player.exhausted_planets = current
    if newly:
        from src.core import triggers  # local: triggers imports hooks that import this module
        from src.core.game_events import GameEvent, Moment

        # Timing event "when a planet is exhausted" (Xxekir Grom, RULES.md 54).
        triggers.fire(state, GameEvent.PLANETS_EXHAUSTED, Moment.WHEN, subject=player_id,
                      ctx={"player": player_id, "planets": newly})


def ready_planets(
    state: GameState, player_id: str, planets: Iterable[str], *, announce: bool = True
) -> None:
    """Odświeża wskazane planety (zdejmuje je z listy wyczerpanych).

    ``announce=False``: no ``COMPONENT_READIED`` event - for a simulated readying that must
    not run WHEN hooks (the bot's agenda pricing, T-0903). Pseudo-planets still ready.
    """
    player = _player(state, player_id)
    to_ready = set(planets)
    for planet in to_ready:
        if relic_planets.is_pseudo(planet):
            ready_relic(state, player_id, relic_planets.relic_of(planet))
    newly = [p for p in player.exhausted_planets if p in to_ready]
    player.exhausted_planets = [p for p in player.exhausted_planets if p not in to_ready]
    if newly and announce:
        from src.core import triggers  # local: triggers imports hooks that import this module
        from src.core.game_events import GameEvent, Moment

        # Timing event "when a planet is readied" - the same contract as the agenda ready step
        # (``agenda_phase._ready_all_planets``; PAX Elder Qanoj, T-0117).
        triggers.fire(state, GameEvent.COMPONENT_READIED, Moment.WHEN, subject=player_id,
                      ctx={"player": player_id, "component": "planets",
                           "phase": state.phase.name.lower(), "planets": newly})


def ready_all_planets(state: GameState, player_id: str) -> None:
    """Odświeża wszystkie planety gracza (faza statusu, krok 6)."""
    player = _player(state, player_id)
    player.exhausted_planets = []
    for relic in relic_planets.registered():  # relikty jak planety odświeżają się z planetami
        ready_relic(state, player_id, relic)


def exhaust_strategy_card(state: GameState, player_id: str, initiative: int) -> None:
    """Marks the player's strategy card (initiative) exhausted (idempotent).

    PAX Absol 8.23 (T-0189): exhausting a strategy card first returns its trade goods to the
    supply, then exhausts it. In an official game the counter is untouched.
    """
    player = _player(state, player_id)
    if pax_rules_active(state):
        _return_card_trade_goods(state, initiative)
    _add_exhausted(player, initiative)


def pax_rules_active(state: GameState) -> bool:
    """Are the Absol PAX rule changes in force for this game?

    The rules of T-0189 (8.23, 81.6a, 84.1d, 84.2b, 8.14c, 8.18b) change the whole rule set, not
    one component, so the game's content set is the source of truth (no registry needed).
    """
    return state.decks.content_set == variants.PAX


def _return_card_trade_goods(state: GameState, initiative: int) -> None:
    """The trade goods on a strategy card go back to the supply (PAX 8.23; 0 keeps the dict)."""
    if state.strategy_card_tg.get(initiative, 0):
        state.strategy_card_tg[initiative] = 0


def _add_exhausted(player: PlayerState, initiative: int) -> None:
    if initiative not in player.exhausted_strategy_cards:
        player.exhausted_strategy_cards = [*player.exhausted_strategy_cards, initiative]


def strategy_card_owner(state: GameState, initiative: int) -> str | None:
    """Gracz, który trzyma kartę strategii o numerze inicjatywy, albo ``None`` (karta w puli)."""
    for player_id, player in state.players.items():
        if initiative in player.strategy_cards:
            return player_id
    return None


def exhaust_strategy_card_by_initiative(state: GameState, initiative: int) -> str | None:
    """Wyczerpuje kartę strategii wskazaną numerem inicjatywy (np. „exhaust the Imperial card").

    ``exhaust_strategy_card`` wymaga właściciela; ta funkcja go odnajduje (M2, R67 67.8).
    Zwraca właściciela albo ``None``, gdy karta leży w puli. A PAX agenda may also exhaust a card
    in the common play area (T-0189; 8.23/84.1d). In an official game a pool card can be
    exhausted too (an eliminated player's cards return there whether exhausted or not,
    ``docs/rules_tirules/R_elimination.md``), so this function leaves the pool's marker untouched
    and only the PAX rule writes it.
    """
    owner = strategy_card_owner(state, initiative)
    if owner is not None:
        exhaust_strategy_card(state, owner, initiative)
    elif pax_rules_active(state):
        exhaust_pool_strategy_card(state, initiative)
    return owner


def pool_strategy_card_exhausted(state: GameState, initiative: int) -> bool:
    """Is the strategy card lying in the common play area exhausted (PAX 84.1d)?"""
    return initiative in state.exhausted_pool_strategy_cards


def exhaust_pool_strategy_card(state: GameState, initiative: int) -> None:
    """Exhausts an unchosen strategy card in the common play area (PAX 8.23/84.1d, T-0189)."""
    _return_card_trade_goods(state, initiative)
    if initiative not in state.exhausted_pool_strategy_cards:
        state.exhausted_pool_strategy_cards = [
            *state.exhausted_pool_strategy_cards, initiative
        ]


def take_pool_strategy_card(state: GameState, player_id: str, initiative: int) -> None:
    """A picked exhausted pool card stays exhausted for its new holder (PAX 84.1d, T-0189).

    The picker still gains the trade goods lying on the card (RULES.md 13) - this moves only the
    exhausted marker, it does not run the "return the trade goods" step of 8.23 again.
    """
    if initiative not in state.exhausted_pool_strategy_cards:
        return
    state.exhausted_pool_strategy_cards = [
        i for i in state.exhausted_pool_strategy_cards if i != initiative
    ]
    _add_exhausted(_player(state, player_id), initiative)


def return_strategy_card_to_pool(state: GameState, player_id: str, initiative: int) -> None:
    """A card taken back during the strategy phase keeps its exhausted state in the pool.

    Public Disgrace undoes the pick (``strategy_phase.undo_last_pick``); an already exhausted card
    returns to the common play area with its marker (PAX 84.1d), not ready.
    """
    player = _player(state, player_id)
    if initiative not in player.exhausted_strategy_cards:
        return
    player.exhausted_strategy_cards = [
        i for i in player.exhausted_strategy_cards if i != initiative
    ]
    if initiative not in state.exhausted_pool_strategy_cards:
        state.exhausted_pool_strategy_cards = [
            *state.exhausted_pool_strategy_cards, initiative
        ]


def ready_all_pool_strategy_cards(state: GameState) -> None:
    """Readies the exhausted strategy cards in the common play area (PAX 81.6a, status step 6)."""
    state.exhausted_pool_strategy_cards = []


def ready_strategy_card(state: GameState, player_id: str, initiative: int) -> None:
    """Odświeża jedną kartę strategii (Coup d'Etat: „the strategy card is not exhausted”)."""
    player = _player(state, player_id)
    player.exhausted_strategy_cards = [
        i for i in player.exhausted_strategy_cards if i != initiative
    ]


def ready_all_strategy_cards(state: GameState, player_id: str) -> None:
    """Odświeża wszystkie karty strategii gracza (status krok 6, nowa faza strategii)."""
    _player(state, player_id).exhausted_strategy_cards = []


def _proxy(state: GameState, player_id: str, leader_id: str) -> str:
    from src.core import rules_hooks  # local: the hooks package imports this module

    return rules_hooks.leader_proxy(state, player_id, leader_id)


def exhaust_leader(state: GameState, player_id: str, leader_id: str) -> None:
    """Wyczerpuje lidera (stan ``exhausted``). Legalność (lider gotowy) sprawdza wołający.

    A borrowed leader exhausts its proxy (Ssruu, RULES.md 62.22)."""
    player = _player(state, player_id)
    leader_id = _proxy(state, player_id, leader_id)
    player.leader_states = {**player.leader_states, leader_id: "exhausted"}


def ready_leader(state: GameState, player_id: str, leader_id: str) -> None:
    """Odświeża jednego wyczerpanego lidera (``exhausted`` -> ``unlocked``); inny stan bez zmian.

    A readied leader fires ``COMPONENT_READIED/AFTER`` (``component = leaders:<id>``): "When this
    card readies" (Artuno the Betrayer, RULES.md 62.21).
    """
    player = _player(state, player_id)
    leader_id = _proxy(state, player_id, leader_id)
    if player.leader_states.get(leader_id) == "exhausted":
        player.leader_states = {**player.leader_states, leader_id: "unlocked"}
        _leaders_readied(state, player_id, [leader_id])


def ready_all_leaders(state: GameState, player_id: str) -> None:
    """Odświeża wyczerpanych liderów (``exhausted`` -> ``unlocked``); pozostałe bez zmian."""
    player = _player(state, player_id)
    readied = [lid for lid, st in player.leader_states.items() if st == "exhausted"]
    player.leader_states = {
        leader_id: ("unlocked" if leader_state == "exhausted" else leader_state)
        for leader_id, leader_state in player.leader_states.items()
    }
    _leaders_readied(state, player_id, readied)


def _leaders_readied(state: GameState, player_id: str, leader_ids: list[str]) -> None:
    if not leader_ids:
        return
    from src.core import triggers  # lokalnie: triggers ładuje hooki, które importują ten moduł
    from src.core.game_events import GameEvent, Moment

    for leader_id in leader_ids:
        triggers.fire(
            state, GameEvent.COMPONENT_READIED, Moment.AFTER, subject=player_id,
            ctx={"player": player_id, "component": f"leaders:{leader_id}"},
        )


def exhaust_breakthrough(state: GameState, player_id: str) -> None:
    """Wyczerpuje przełom frakcji (Thunder's Edge)."""
    _player(state, player_id).breakthrough_exhausted = True


def ready_breakthrough(state: GameState, player_id: str) -> None:
    """Odświeża przełom frakcji (Thunder's Edge)."""
    _player(state, player_id).breakthrough_exhausted = False


def assimilated_pair(player: PlayerState, tech_id: str) -> set[str]:
    """The card and its Valefar Assimilator twin (RULES.md 62.24): a copy keeps the
    ASSIMILATOR's exhausted state, so exhausting / readying either card changes both."""
    for token, copied in player.assimilated.items():
        if tech_id in (token, copied):
            return {token, copied}
    return {tech_id}


EXHAUST_KIND_TECHNOLOGY = "technology"
EXHAUST_KIND_LEGENDARY = "legendary"


def _announce_exhausted(
    state: GameState, player_id: str, kind: str, card_id: str, *, announce: bool = True
) -> None:
    """Announces a card that has JUST become exhausted as ``COMPONENT_EXHAUSTED``.

    "When you would exhaust a technology or legendary planet card, you may exhaust this card
    instead" (PAX Maw of Worlds, C_relics) is an offer to the owner raised by this ONE place: the
    card pays its cost first, and accepting the offer swaps the cost (the relic becomes exhausted,
    the card ready again). No caller of this module names the relic (R67.8, ticket T-0199).

    ``announce=False``: the card merely ARRIVES exhausted (a captured planet, ``control``), so
    there was no "would exhaust" and Maw cannot stand in for it.
    """
    if not announce:
        return
    from src.core import triggers  # locally: triggers loads the hooks that import this module
    from src.core.game_events import GameEvent, Moment

    component = (
        f"technologies:{card_id}"
        if kind == EXHAUST_KIND_TECHNOLOGY
        else f"planets:{card_id}"
    )
    triggers.fire(
        state, GameEvent.COMPONENT_EXHAUSTED, Moment.AFTER, subject=player_id,
        ctx={"player": player_id, "component": component, "kind": kind, "card": card_id},
    )


def exhaust_technology(
    state: GameState, player_id: str, tech_id: str, *, announce: bool = True
) -> None:
    """Exhausts the player's technology (already exhausted does not double); Valefar - both cards.

    ``announce`` - see :func:`_announce_exhausted` (the PAX Maw of Worlds offer).
    """
    player = _player(state, player_id)
    newly = tech_id not in player.exhausted_technologies
    for card in sorted(assimilated_pair(player, tech_id)):
        if card not in player.exhausted_technologies:
            player.exhausted_technologies = [*player.exhausted_technologies, card]
    if newly:
        _announce_exhausted(
            state, player_id, EXHAUST_KIND_TECHNOLOGY, tech_id, announce=announce
        )


def ready_cost(state: GameState, player_id: str, tech_id: str) -> int:
    """Influence a game effect must spend to ready ``tech_id`` (0 = free).

    The ONE reader of the MODIFY hook ``technology.ready_cost`` (PAX Hyper Metabolism: 2
    influence during the action phase, T-0111). A card no longer in play (returned to the deck)
    has no cost. An effect that offers a technology to ready must drop an unaffordable card from
    its options and collect the payment through ``payment`` before calling
    ``ready_technology(..., paid=...)``.
    """
    from src.core import rules_hooks  # local: the hooks package imports this module

    player = state.players.get(player_id)
    if player is None or tech_id not in player.technologies:
        return 0
    return int(
        rules_hooks.modify(
            rules_hooks.POINT_TECHNOLOGY_READY_COST, state, player_id, 0,
            {"technology": tech_id},
        )
    )


def ready_technology(
    state: GameState, player_id: str, tech_id: str, *, paid: int = 0
) -> None:
    """Odświeża jedną technologię gracza (np. Bio-Stims); Valefar - obie karty.

    ``paid`` = influence the caller already spent to ready this card; ``ready_cost`` says what
    the card asks for (PAX Hyper Metabolism: 2 influence during the action phase, T-0111). A
    card no longer in play (returned to the deck, ``technology.return_technology``) is not
    readied by an effect - no cost.
    """
    player = _player(state, player_id)
    cost = ready_cost(state, player_id, tech_id)
    if cost > paid:
        raise ValueError(
            f"Readying {tech_id} costs {cost} influence - pay it to ready the card."
        )
    cards = assimilated_pair(player, tech_id)
    player.exhausted_technologies = [t for t in player.exhausted_technologies if t not in cards]


def flip_exhausted_technology(state: GameState, player_id: str, old: str, new: str) -> None:
    """A flipped double-sided card keeps its exhausted state (``technology.flip_technology``)."""
    player = _player(state, player_id)
    player.exhausted_technologies = [
        new if t == old else t for t in player.exhausted_technologies
    ]


def forget_technology(state: GameState, player_id: str, tech_id: str) -> None:
    """Removes ONE card from the exhausted list without touching its Valefar twin (a released
    copy leaves the play area; the assimilator keeps its own state - RULES.md 62.24)."""
    player = _player(state, player_id)
    player.exhausted_technologies = [t for t in player.exhausted_technologies if t != tech_id]


def ready_all_technologies(state: GameState, player_id: str) -> None:
    """Odświeża wszystkie technologie gracza (faza statusu, krok 6)."""
    _player(state, player_id).exhausted_technologies = []


def exhaust_legendary(
    state: GameState, player_id: str, planet_id: str, *, announce: bool = True
) -> None:
    """Exhausts the legendary planet ability card (apart from the planet card itself).

    ``announce`` - see :func:`_announce_exhausted` (the PAX Maw of Worlds offer).
    """
    player = _player(state, player_id)
    if planet_id not in player.exhausted_legendaries:
        player.exhausted_legendaries = [*player.exhausted_legendaries, planet_id]
        _announce_exhausted(
            state, player_id, EXHAUST_KIND_LEGENDARY, planet_id, announce=announce
        )


def ready_substituted(state: GameState, player_id: str, kind: str, card_id: str) -> None:
    """Undoes the exhaustion of a card another component paid for (PAX Maw of Worlds).

    The cost was paid by the substitute relic instead, so the card stays ready; the Valefar twin
    follows the same rule as :func:`exhaust_technology` (both cards carry one state).

    HOOK-CANDIDATE: this readies the card directly and bypasses :func:`ready_cost` on purpose -
    nothing is being readied through an effect (a cost was swapped), so PAX Hyper Metabolism's
    2-influence price does not apply. If another "ready a card" ability ever needs the same
    treatment, it must go through :func:`ready_technology` with its ``paid`` amount instead.

    Raises:
        ValueError: An unknown ``kind`` - only a technology or a legendary card can be paid for.
    """
    player = _player(state, player_id)
    if kind == EXHAUST_KIND_TECHNOLOGY:
        cards = assimilated_pair(player, card_id)
        player.exhausted_technologies = [
            t for t in player.exhausted_technologies if t not in cards
        ]
        return
    if kind == EXHAUST_KIND_LEGENDARY:
        player.exhausted_legendaries = [
            p for p in player.exhausted_legendaries if p != card_id
        ]
        return
    raise ValueError(f"Unknown exhaust kind: {kind}")


def ready_legendary(state: GameState, player_id: str, planet_id: str) -> None:
    """Odświeża jedną kartę zdolności legendarnej (efekty „odśwież planetę" jej NIE ruszają)."""
    player = _player(state, player_id)
    player.exhausted_legendaries = [p for p in player.exhausted_legendaries if p != planet_id]


def ready_all_legendaries(state: GameState, player_id: str) -> None:
    """Odświeża wszystkie karty zdolności legendarnych gracza (faza statusu, krok 6)."""
    _player(state, player_id).exhausted_legendaries = []


def exhaust_relic(state: GameState, player_id: str, relic_id: str) -> None:
    """Wyczerpuje relikt gracza (już wyczerpany nie dubluje się). Legalność sprawdza wołający."""
    player = _player(state, player_id)
    if relic_id not in player.exhausted_relics:
        player.exhausted_relics = [*player.exhausted_relics, relic_id]


def ready_relic(state: GameState, player_id: str, relic_id: str) -> None:
    """Odświeża jeden relikt gracza."""
    player = _player(state, player_id)
    player.exhausted_relics = [r for r in player.exhausted_relics if r != relic_id]


def ready_all_relics(state: GameState, player_id: str) -> None:
    """Odświeża wszystkie relikty gracza (faza statusu, krok 6)."""
    _player(state, player_id).exhausted_relics = []

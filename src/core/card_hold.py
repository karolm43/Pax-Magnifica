"""Hold-play: zagrana karta akcji czeka na ewentualne Sabotage (RULES.md 53.6, 54.11).

Gdy ktoś zagrywa kartę akcji (ACTION albo reakcję), a inny gracz MÓGŁBY odpowiedzieć Sabotage, efekt
karty nie wykonuje się od razu: karta wychodzi z ręki na stół (``GameState.held_play``), reszta gry
stoi, a uprawnieni mogą zagrać Sabotage (przeciągnięciem) albo spasować. Efekt wykonuje się, gdy
okno się skończy (``reaction_window``, 54.11), albo karta jest anulowana. Silnik sam pasuje za
graczy bez zagrywalnego Sabotage.

**Filtr jawny (43.4 pkt 5).** O tym, czy okno w ogóle się otworzy, decydują WYŁĄCZNIE informacje
jawne: czy w grze jest talia kart akcji, czy nie wszystkie Sabotage leżą na stosie odrzuconych i
czy ktoś inny ma w ręce choć jedną kartę akcji (liczba kart w ręce jest jawna). Treść ręki NIGDY nie
steruje zachowaniem - gracz bez Sabotage dostaje okno tak samo jak z Sabotage (i pasuje).

Moduł jest CZYSTY: czas (``now``, s epoch) podaje wołający (router z zegara serwera); funkcje
operują na klonie stanu, błąd = ``ValueError`` i zero zmian.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from src.core import (
    action_budget,
    board_graph,
    card_draw,
    reaction_prefs,
    reaction_window,
    rules_hooks,
    secret_objectives,
)
from src.core.components import ComponentCategory
from src.core.game_state import AnnouncedChoice, GameState, HeldCounter, HeldPlay, WindowFacts
from src.core.messages import UNKNOWN_PLAYER_MESSAGE
from src.core.registry import StaticDataRegistry

SABOTAGE_IDS: tuple[str, ...] = ("sabo1", "sabo2", "sabo3", "sabo4")


def is_sabotage(card_id: str) -> bool:
    """Czy to karta Sabotage (nie wywołuje okna hold i nie może być anulowana)."""
    return card_id in SABOTAGE_IDS


def require_no_hold(state: GameState) -> None:
    """Brama: gdy karta czeka w ``held_play``, żadna inna akcja gracza nie jest legalna.

    Raises:
        ValueError: Trwa okno hold-play.
    """
    if state.held_play is not None:
        raise ValueError(
            "A played card is waiting for a possible Sabotage - wait until the window closes."
        )


def sabotage_possible(state: GameState) -> bool:
    """Filtr jawny: czy Sabotage może jeszcze paść (jest talia i nie wszystkie odrzucone)."""
    decks = state.decks
    if not decks.action_card_deck and not decks.action_card_discard:
        return False  # brak talii kart akcji (np. stan złożony ręcznie) - nic do czekania
    discarded = sum(1 for card in decks.action_card_discard if is_sabotage(card))
    return discarded < len(SABOTAGE_IDS)


def _seating(state: GameState) -> list[str]:
    order = [pid for pid in state.seating_order if pid in state.players]
    return order + [pid for pid in sorted(state.players) if pid not in order]


def cancellers(state: GameState, player_id: str, card_id: str) -> list[str]:
    """Inni gracze, którzy mogą anulować kartę BEZ karty w ręce (jawne; Instinct Training).

    Hook PERMIT ``action_cards.canceller`` (RULES.md 62.9) - także przeciw Sabotage (F_xxcha).
    """
    ctx = {"player": player_id, "card": card_id}
    return [
        pid for pid in _seating(state)
        if pid != player_id
        and rules_hooks.permits(rules_hooks.POINT_ACTION_CARD_CANCELLER, state, pid, ctx)
    ]


def cannot_be_canceled(state: GameState, player_id: str, card_id: str) -> bool:
    """Whether a "cannot be canceled" ability protects the played card (Black Market Dealings).

    The central "cannot" arbiter decides (``rules_hooks.cannot_verdict``, R_abilities 6, 6.1):
    an enabling verdict is absolute - no Sabotage, Watcher or Instinct Training may cancel it.
    """
    ctx = {"player": player_id, "card": card_id}
    return rules_hooks.cannot_verdict(rules_hooks.POINT_ACTION_CARD_RESOLVES, state, ctx) is True


def sabotage_immune(state: GameState, player_id: str, card_id: str) -> bool:
    """Whether "Sabotage" cannot cancel ``player_id``'s action card (Nip and Tuck - PERMIT
    ``action_cards.sabotage_immune``, RULES.md 62.27); other cancels still work (F_bastion
    nip-and-tuck/1)."""
    return player_id in state.players and rules_hooks.permits(
        rules_hooks.POINT_ACTION_CARD_SABOTAGE_IMMUNE, state, player_id,
        {"player": player_id, "card": card_id},
    )


def eligible_players(state: GameState, player_id: str, card_id: str) -> list[str]:
    """Inni gracze z >=1 kartą akcji w ręce (kolejność przy stole), gdy okno hold ma sens, oraz
    gracze anulujący bez karty (:func:`cancellers`).

    Pusta lista = karta wykonuje się natychmiast (brak talii, wszystkie Sabotage odrzucone, nikt
    inny nie ma kart akcji i nikt nie anuluje bez karty). Sabotage czeka tylko na anulujących.
    """
    if cannot_be_canceled(state, player_id, card_id):
        return []  # nothing can cancel it - the card resolves at once (R_abilities 6)
    free = cancellers(state, player_id, card_id)
    if is_sabotage(card_id) or not sabotage_possible(state):
        return free
    if sabotage_immune(state, player_id, card_id):
        return free  # only cancels that are not "Sabotage" (Instinct Training, Watcher)
    # T-0353/3: eligibility reads the PUBLIC hand count only. A reserved (queued) card makes
    # its owner unplayable through ``action_cards.playability``, but filtering them out here
    # would let the table infer the reservation from whether the window opens.
    return [
        pid
        for pid in _seating(state)
        if pid != player_id
        and (state.players[pid].private.action_cards or pid in free)
    ]


def begin(
    state: GameState,
    registry: StaticDataRegistry,
    player_id: str,
    card_id: str,
    params: Mapping[str, Any],
    eligible: list[str],
    *,
    now: float,
    is_action: bool,
    window: Mapping[str, Any] | None = None,
    queued_pause_key: str | None = None,
) -> GameState:
    """Kładzie kartę na stole: wyjmuje ją z ręki i otwiera ``held_play`` (nowy stan).

    Legalność zagrania i walidację parametrów robi wołający (``action_cards``); tu tylko mechanika.
    Silnik od razu pasuje za uprawnionych bez zagrywalnego Sabotage, za pasywne boty i za graczy
    z „Skip all reactions” (54.11, lista prywatna).

    Raises:
        ValueError: Okno już trwa albo karty nie ma w ręce.
    """
    require_no_hold(state)
    if not eligible:
        raise ValueError("Nobody can respond - the card should resolve immediately.")
    new_state = state.clone()
    card_draw.take_from_hand_to_table(new_state, player_id, card_id)
    # An action card on the table is a notable move: "unless something changes" pre-passes of
    # the other players lapse BEFORE the Sabotage window decides their auto-pass (RULES.md 54.13).
    reaction_prefs.note_change(new_state, player_id, "played an action card")
    new_state.held_play = HeldPlay(
        player_id=player_id,
        card_id=card_id,
        params=dict(params),
        opened_at=float(now),
        eligible=list(eligible),
        is_action=is_action,
        window=dict(window) if window is not None else None,
        involved=_involved(new_state, player_id, params, eligible),
        queued_pause_key=queued_pause_key,
        facts=_held_facts(new_state, registry, player_id, card_id, params, window),
    )
    _open(new_state, registry)
    # Solo: nobody can answer - the card resolves at once. The window opened
    # and closed inside this one step (nobody saw it), so it records no result.
    return reaction_window.settle_answered(new_state, registry, record_hold=False)


def _held_facts(
    state: GameState,
    registry: StaticDataRegistry,
    player_id: str,
    card_id: str,
    params: Mapping[str, Any],
    window: Mapping[str, Any] | None,
) -> WindowFacts:
    """Public facts of a Sabotage window (T-0886, T-0901): who played which
    card and every choice they had to announce before Sabotage (R53 53.6,
    ``C_action_cards.md:473-479``) - targeted systems, planets, units,
    players and cards, any other announced choice and the value of a variable
    cost. A reaction card's window facts ride along, rebuilt by the one
    ``window_facts`` builder."""
    facts: WindowFacts | None = None
    if window is not None:
        try:
            from src.core.game_events import GameEvent, Moment
            from src.core.reaction_cards import OpenWindow
            from src.core.reaction_pause import window_facts

            raw_window = OpenWindow(
                GameEvent(str(window.get("event"))),
                Moment(str(window.get("moment"))),
                dict(window.get("ctx") or {}),
            )
            facts = window_facts(state, raw_window, registry)
        except (KeyError, ValueError, TypeError):
            facts = None
    if facts is None:
        facts = WindowFacts()
    # Raw client parameters never become public facts unchecked: a value
    # counts only when the played card offers it in its inputs (``inputs_for``)
    # AND it is one of the values offered there. Announced targets ARE public
    # before Sabotage - but a technology merely to be researched is not
    # announced and never enters: it is never a choice input (``info`` /
    # ``research`` descriptors are skipped whole), while a technology gained
    # or returned by the card is an announced target like any other.
    announced = _announced_choices(state, registry, player_id, card_id, params)
    # The card's own places win over the place of the window it was played in
    # (In The Silence Of Space: any system, not the activated one).
    systems = announced["systems"] or ([facts.system] if facts.system else [])
    planets = announced["planets"] or ([facts.planet] if facts.planet else [])
    # No window fallback for players: the event window's own target is never
    # presented as the played card's target (T-0886).
    players = announced["players"]
    units = announced["units"] or facts.units
    return facts.model_copy(
        update={
            "actor": player_id if player_id in state.players else facts.actor,
            "card": card_id,
            "system": systems[0] if systems else None,
            "planet": planets[0] if planets else None,
            "target": players[0] if players else None,
            "units": units,
            "systems": systems,
            "planets": planets,
            "players": players,
            "cards": announced["cards"],
            "amount": announced["amount"],
            "announced": announced["announced"],
        }
    )


def _card_inputs(
    state: GameState, registry: StaticDataRegistry, player_id: str, card_id: str
) -> list[dict[str, Any]]:
    """The input descriptors the played card offers (empty when it has none)."""
    inputs_fn = rules_hooks.inputs_for(f"action_cards:{card_id}")
    if inputs_fn is None:
        return []
    try:
        return list(inputs_fn(state, registry, player_id))
    except (ValueError, KeyError, TypeError, IndexError, AttributeError):
        return []


# An input offering secret objectives to return (Impersonation, ref kind
# "objective") is never announced before Sabotage: the objective is chosen
# from the hand, and the DRAWN sentinel stands for the card drawn only after
# the window (C_action_cards/sabotage, R53 53.6) - checked inline below. A
# technology is different: gained and returned technologies are announced
# targets, while the researched technology never appears as a choice input
# at all (it is picked in the research window after Sabotage) - so the
# descriptor kind decides, not the ref.


def _announced_choices(
    state: GameState,
    registry: StaticDataRegistry,
    player_id: str,
    card_id: str,
    params: Mapping[str, Any],
) -> dict[str, Any]:
    """Every announced choice of the held card, classified from its inputs.

    One general way (T-0901): walk the descriptors ``inputs_for`` offers; a
    parameter value counts only when it is one of the values offered there
    (a ``merge`` choice: the picked option's whole value). Each validated
    value gets its meaning from the descriptor or its shape: a board position
    is a system, a catalogue planet id a planet, another seated player a
    player, a unit base type a counted unit, a card id a targeted card only
    from the public pile of its own category (attempt 3, ``card_pile``), a
    technology id a technology (gained or returned - the
    researched technology never is a choice input), a relic fragment id a
    fragment; an ``outcome`` input predicts, a strategy-card option names that
    card, ``deck``/``trait`` name a trait, ``dice``/``pools``/``token_pool``
    name their choice. Packed board sources (``"<position>|<zone>"``,
    ``"space:<position>"``) classify token by token. A number counts as the
    variable-cost amount only when it pays: the total of a ``payment`` input
    (exhausted planets' values + its trade-goods field) or a standalone
    trade-goods field; cargo counts as units and any other positive number is
    announced under its own label. ``info``/``research`` inputs announce
    nothing, and an input offering secret objectives to return stays private
    whole. Values with no meaning (decline sentinels, other bare strings) are
    left out on purpose - no raw id or bare number ever becomes a fact.
    """
    from src.core.hooks import card_labels  # local: hooks/__init__ pulls in this module

    result: dict[str, Any] = {
        "systems": [], "planets": [], "players": [], "units": [],
        "cards": [], "amount": None, "announced": [],
    }
    inputs = _card_inputs(state, registry, player_id, card_id)
    if not inputs:
        return result
    positions = board_graph.board_positions(state)
    unit_types = {unit.base_type for unit in registry.units.values()}

    def add(bucket: str, value: str) -> None:
        if value and value not in result[bucket]:
            result[bucket].append(value)

    def add_unit(base_type: str) -> None:
        # Units keep their count (two cruisers are two): the sentence counts them.
        result["units"].append(base_type)

    def announce(kind: str, text: str) -> None:
        entry = AnnouncedChoice(kind=kind, text=text)
        if entry not in result["announced"]:
            result["announced"].append(entry)

    # Decline sentinels and the "just drawn" marker announce nothing: the
    # values are offered only so the form can say "none" / "the drawn card".
    sentinels = frozenset({"", "space", "none", secret_objectives.DRAWN})

    def card_pile(ref_kind: Any, key: str) -> str | None:
        """The public pile an option's value belongs to, from its ref/key (attempt 3).

        Ids collide across categories (action card Crisis and agenda Galactic
        Crisis Pact are both ``crisis``), so a bare id never decides: the
        category the option really refers to does - ``agenda`` ref / ``law``
        key -> laws in play or the agenda being voted on, ``actionCard`` ref /
        ``card`` key -> the action-card discard pile, ``explore`` ref ->
        fragments in a play area or an exploration discard pile. No category
        known = the value is not named as a card at all."""
        if ref_kind == "agenda":
            return "agenda"
        if ref_kind == "actionCard":
            return "action"
        if ref_kind == "explore":
            return "explore"
        if ref_kind is not None:
            return None
        if key == "law":
            return "agenda"
        if key == "card" or key.startswith("card_"):
            return "action"
        return None

    def classify_text(text: str, pile: str | None = None) -> None:
        if text in sentinels:
            return
        if "|" in text or text.startswith("space:"):
            for token in text.replace("|", ":").split(":"):
                classify_text(token)
            return
        if text.endswith("+galvanized") and text[: -len("+galvanized")] in unit_types:
            # Direct Hit galvanized ship: "<type>+galvanized" still names the type.
            add_unit(text[: -len("+galvanized")])
        elif text in positions:
            add("systems", text)
        elif text in registry.planets:
            add("planets", registry.planets[text].name)
        elif text in state.players and text != player_id:
            add("players", text)
        elif text in unit_types:
            add_unit(text)
        elif pile is not None and in_public_place(text, pile):
            # A card id is a public fact only from the public pile of its own
            # category (``card_pile`` above): a law in play or the agenda
            # being voted on, an action card in the discard pile, a fragment
            # in a play area. A card picked from a hidden hand is chosen
            # while resolving, after Sabotage - never named, even when an id
            # from another category happens to lie in public.
            fragment = registry.catalog.get(ComponentCategory.EXPLORATION, text)
            if pile == "explore" and fragment is not None and fragment.name:
                announce("fragment", fragment.name)
            else:
                add("cards", text)
        elif text in registry.technologies:
            # A technology offered as a choice input is gained or returned -
            # an announced target. The researched technology is never a
            # choice input (research/info descriptors never reach here).
            technology_entry(text)
        # Anything else is meaningless without its input (handled by key/ref
        # below) or a sentinel - left out on purpose, never a bare value.

    def in_public_place(text: str, pile: str) -> bool:
        """Whether ``text`` lies in the public pile of its own category (attempt 3):
        an agenda/law in ``agenda_laws`` or the agenda now being voted on, an
        action card in the discard pile, a fragment/exploration card in a
        player's play area or an exploration discard pile. Hands and decks
        are not public places, and other categories' piles never count."""
        decks = state.decks
        if pile == "agenda":
            return text in decks.agenda_laws or (
                state.agenda is not None and state.agenda.agenda_id == text
            )
        if pile == "action":
            return text in decks.action_card_discard
        if pile == "explore":
            return any(text in player.relic_fragments for player in state.players.values()) or any(
                text in pile_cards for pile_cards in decks.exploration_discard.values()
            )
        return False

    def technology_entry(tech_id: str) -> None:
        tech = registry.technologies.get(tech_id)
        if tech is not None and tech.name:
            announce("technology", f"{tech.name} technology")

    def classify(value: Any, pile: str | None = None) -> None:
        if isinstance(value, Mapping):
            for item in value.values():
                classify(item, pile)
        elif isinstance(value, (list, tuple)):
            for item in value:
                classify(item, pile)
        elif isinstance(value, str):
            classify_text(value, pile)
        # ints, booleans, floats and None announce nothing by shape: a number
        # gets its meaning from its input descriptor (see the loop below).

    def matched_options(item: Mapping[str, Any], value: Any) -> list[Mapping[str, Any]]:
        return [o for o in item.get("options", []) if o.get("value") == value]

    def is_payment(item: Mapping[str, Any]) -> bool:
        return "payment" in item

    payment_items = [item for item in inputs if is_payment(item)]
    payment_tg_keys = {
        str(item["payment"].get("tradeGoods", "trade_goods")) for item in payment_items
    }
    payment_total = 0
    has_payment = False
    for item in inputs:
        kind = item.get("kind")
        key = str(item.get("key", ""))
        if kind == "number":
            value = params.get(key)
            if not isinstance(value, int) or isinstance(value, bool):
                continue
            if not int(item.get("min", 0)) <= value <= int(item.get("max", 0)):
                continue
            if key in payment_tg_keys:
                continue  # counted into the payment amount below
            if key == "trade_goods":
                if value > 0:  # a standalone variable trade-goods cost; 0 announces nothing
                    result["amount"] = value
            elif key.startswith("carry_") and key[len("carry_"):] in unit_types:
                for _ in range(value):  # Rescue cargo: counted units, like picked ships
                    add_unit(key[len("carry_"):])
            elif value <= 0:
                continue  # a zero announces nothing
            elif key.startswith("tg_") and key[len("tg_"):].isdigit():
                # Trade goods onto a strategy card (Manipulate Investments).
                name = card_labels.strategy_card_name(registry, int(key[len("tg_"):]))
                announce("number", f"{value} trade goods on {name}")
            else:
                # Hits cancelled, infantry destroyed, tokens to a pool...: the
                # descriptor's own label is the meaning, the value its amount.
                label = str(item.get("label") or key)
                announce("number", f"{label[:1].lower()}{label[1:]}: {value}")
            continue
        if kind not in ("choice", "multi"):
            continue  # info/research: the researched technology is chosen only after the window
        options = item.get("options", [])
        if any(
            ((o.get("meta") or {}).get("ref") or {}).get("kind") == "objective" for o in options
        ):
            continue  # returning a secret objective (incl. the drawn sentinel) stays private
        if item.get("merge"):
            picked = [
                o
                for o in options
                if isinstance(o.get("value"), Mapping)
                and o["value"]
                and all(params.get(k) == v for k, v in o["value"].items())
            ]
            if picked:
                picked_ref = ((picked[0].get("meta") or {}).get("ref") or {}).get("kind")
                classify(picked[0]["value"], card_pile(picked_ref, key))
            continue
        raw = params.get(key)
        if kind == "choice":
            values = [raw]
        elif kind == "multi" and isinstance(raw, list):
            values = raw
        else:
            values = []
        if key == "dice" and kind == "multi":
            valid = [v for v in values if matched_options(item, v)]
            if valid:
                announce("dice", f"rerolling {len(valid)} {'die' if len(valid) == 1 else 'dice'}")
            continue
        if key == "pools" and kind == "multi":
            valid = [v for v in values if matched_options(item, v)]
            for pool in dict.fromkeys(v for v in valid if isinstance(v, str)):
                count = valid.count(pool)
                announce("pool", f"{count} token{'s' if count != 1 else ''} to the {pool} pool")
            continue
        paid_planets: list[Any] = []  # a payment planet listed twice counts once
        for value in values:
            matched = matched_options(item, value)
            if not matched:
                continue
            if kind == "multi" and is_payment(item):
                has_payment = True
                if value in paid_planets:
                    continue
                paid_planets.append(value)
                meta = matched[0].get("meta") or {}
                if isinstance(meta.get("value"), int):
                    payment_total += meta["value"]
                continue  # payment planets are the cost, named by its amount only
            ref_kind = ((matched[0].get("meta") or {}).get("ref") or {}).get("kind")
            if ref_kind == "strategy" and isinstance(value, int) and not isinstance(value, bool):
                announce("strategy", card_labels.strategy_card_name(registry, value))
            elif key == "outcome":
                if isinstance(value, str) and value not in sentinels:
                    text = card_labels.outcome_name(state, registry, value)
                    if text:
                        announce("outcome", text)
            elif key == "deck" and isinstance(value, str) and value not in sentinels:
                announce("trait", f"{value} exploration deck")
            elif key == "trait" and isinstance(value, str) and value not in sentinels:
                announce("trait", f"{value} trait")
            elif (
                key == "token_pool"
                and isinstance(value, str)
                and value not in sentinels
                and value != "auto"  # "Auto" picks a pool itself - nothing is announced
            ):
                announce("pool", f"token from the {value} pool")
            else:
                classify(value, card_pile(ref_kind, key))
        if kind == "multi" and is_payment(item):
            has_payment = True
    if has_payment:
        # Trade goods of EVERY payment input count (each distinct key once), at the value
        # the marker carries (Mirror Computing: 2 resources/influence per trade good).
        tg_values = {
            str(item["payment"].get("tradeGoods", "trade_goods")): max(
                1, int(item["payment"].get("tradeGoodValue", 1) or 1)
            )
            for item in payment_items
        }
        for tg_key in dict.fromkeys(
            str(item["payment"].get("tradeGoods", "trade_goods")) for item in payment_items
        ):
            goods = params.get(tg_key)
            number_item = next(
                (
                    i
                    for i in inputs
                    if str(i.get("key", "")) == tg_key and i.get("kind") == "number"
                ),
                None,
            )
            if (
                isinstance(goods, int)
                and not isinstance(goods, bool)
                and number_item is not None
                and int(number_item.get("min", 0)) <= goods <= int(number_item.get("max", 0))
            ):
                payment_total += goods * tg_values.get(tg_key, 1)
        if payment_total > 0:  # a cost of 0 announces no amount (never "paying 0")
            result["amount"] = payment_total
    return result


def _involved(
    state: GameState, player_id: str, params: Mapping[str, Any], eligible: list[str]
) -> list[str]:
    """Komu zagrana karta „dotyczy” (cel w parametrach, system z jego jednostkami; 54.12)."""
    return reaction_prefs.involved_players(
        state, eligible, subject=player_id, ctx=params, category=reaction_prefs.SABOTAGE
    )


def _open(state: GameState, registry: StaticDataRegistry) -> None:
    """Auto-passes and the clock of a Sabotage window that starts now (54.11; MUTATES)."""
    held = state.held_play
    assert held is not None
    held.passed = reaction_window.auto_passers(
        state, registry, held.eligible, category=reaction_prefs.SABOTAGE, involved=held.involved
    )
    # Not ``hold_key``: it carries the wall clock, and a replayed step must give the same window.
    player_id, card_id = target_of(held)
    reaction_window.start_clock(state, held, f"{state.round_number}|held|{player_id}|{card_id}")


def hold_key(held: HeldPlay) -> str:
    """Klucz okna Sabotage (the client's ``release`` names it)."""
    return f"{held.player_id}|{held.card_id}|{held.opened_at}"


def begin_counter(
    state: GameState,
    registry: StaticDataRegistry,
    player_id: str,
    card_id: str,
    params: Mapping[str, Any],
    eligible: list[str],
    *,
    now: float,
    window: Mapping[str, Any] | None = None,
) -> GameState:
    """Sabotage na czekającą kartę czeka samo na anulujących bez karty (nowy stan; F_xxcha).

    Karta Sabotage wychodzi z ręki na stół (``HeldPlay.counter``), okno startuje od nowa dla
    ``eligible`` (anulujący). Po upływie czasu Sabotage anuluje czekającą kartę (:func:`resolve`).

    Raises:
        ValueError: Brak czekającej karty, Sabotage już czeka albo nikt nie może anulować.
    """
    held = _held(state)
    if held.counter is not None:
        raise ValueError("A Sabotage is already waiting for a response.")
    if not eligible:
        raise ValueError("Nobody can respond - the card should resolve immediately.")
    new_state = state.clone()
    card_draw.take_from_hand_to_table(new_state, player_id, card_id)
    current = new_state.held_play
    assert current is not None
    current.counter = HeldCounter(
        player_id=player_id, card_id=card_id, params=dict(params),
        window=dict(window) if window is not None else None,
        held_eligible=list(current.eligible), held_passed=list(current.passed),
    )
    current.opened_at = float(now)
    current.eligible = list(eligible)
    current.passed = []
    current.answered = []
    current.extended_by = []
    current.involved = _involved(new_state, player_id, params, list(eligible))
    _open(new_state, registry)
    return reaction_window.settle_answered(new_state, registry)


def target_of(held: HeldPlay) -> tuple[str, str]:
    """``(gracz, karta)``, które teraz można anulować: czekające Sabotage albo sama karta."""
    if held.counter is not None:
        return held.counter.player_id, held.counter.card_id
    return held.player_id, held.card_id


def cancel_by_component(state: GameState, canceller: str | None = None) -> None:
    """Anulowanie komponentem (Instinct Training) - MUTUJE ``state`` (F_xxcha, RULES.md 62.9).

    Czeka Sabotage: idzie na odrzucone bez efektu, wraca okno anulowanej karty (kolejna Sabotage
    nadal możliwa). Inaczej czekająca karta idzie na odrzucone bez kosztów, a karta ACTION oddaje
    akcję tury (gracz musi wykonać inną akcję albo spasować - tak samo jak przy Sabotage).

    Raises:
        ValueError: Brak okna.
    """
    held = _held(state)
    counter = held.counter
    if counter is not None:
        held.counter = None
        held.eligible = list(counter.held_eligible)
        held.passed = list(counter.held_passed)
        held.answered = []
        held.extended_by = []
        held.restores += 1  # a new window for the client (its key includes ``restores``)
        # A fresh secret time for the restored window (54.11): the counter window's remaining
        # time could be a fraction of a second. Deterministic from the restored window's own
        # key, like every close moment. The PUBLIC maximum grows by the constant longest time,
        # never by the draw - the banner's "up to Ns" must not reveal it. Solo has no clock.
        if not reaction_window.unlimited(state):
            player_id, card_id = target_of(held)
            fresh_key = f"{state.round_number}|held|{player_id}|{card_id}|restored"
            fresh = reaction_window.close_moment(state, fresh_key)
            public_max = (
                reaction_window.COMBAT_MAX_SECONDS
                if state.active_combat is not None
                else reaction_window.MAX_SECONDS
            )
            held.closes_after = float(held.closes_after or held.seconds) + fresh
            held.seconds = float(held.seconds) + public_max
        card_draw.return_table_card_to_hand(state, counter.player_id, counter.card_id)
        card_draw.discard_specific_action_cards(state, counter.player_id, [counter.card_id])
        return
    is_action, player_id = held.is_action, held.player_id
    cancel_in_place(state, canceller)
    if is_action:
        action_budget.unregister_action(state, player_id)


def _held(state: GameState) -> HeldPlay:
    if state.held_play is None:
        raise ValueError("There is no card waiting for a response.")
    return state.held_play


def can_respond(held: HeldPlay, player_id: str) -> bool:
    """Czy gracz może jeszcze zagrać Sabotage (uprawniony i nie spasował)."""
    return player_id in held.eligible and player_id not in held.passed


def may_cancel(held: HeldPlay, player_id: str) -> bool:
    """Whether the player may still cancel with Sabotage: eligible, even after passing in this
    window (user decision 2026-11-30 - a pass only says "I am not holding the window")."""
    return player_id in held.eligible


def pass_hold(state: GameState, registry: StaticDataRegistry, actor_id: str) -> GameState:
    """An eligible player's own Pass (new state); see ``reaction_pause.pass_pause``.

    Raises:
        ValueError: No window, the player is not eligible (e.g. played the card) or has already
            clicked Pass.
    """
    held = _held(state)
    if actor_id == held.player_id:
        raise ValueError("You cannot pass for the other players.")
    if actor_id not in held.eligible:
        raise ValueError("You cannot respond to this card.")
    if actor_id in held.answered:
        raise ValueError("You have already passed.")
    new_state = state.clone()
    assert new_state.held_play is not None
    reaction_window.answer(new_state.held_play, actor_id)
    return reaction_window.settle_answered(new_state, registry)


def ask_for_time(state: GameState, actor_id: str) -> GameState:
    """„More time” w oknie Sabotage (nowy stan; RULES.md 54.11).

    Raises:
        ValueError: Brak okna, gracz nieuprawniony albo już prosił.
    """
    _held(state)
    new_state = state.clone()
    assert new_state.held_play is not None
    reaction_window.ask_for_time(new_state, new_state.held_play, actor_id)
    return new_state


def try_release(
    state: GameState,
    registry: StaticDataRegistry,
    actor_id: str,
    *,
    now: float,
    key: str | None = None,
) -> tuple[GameState, bool]:
    """Non-raising release attempt, mirroring ``reaction_pause.try_release`` (T-0485).

    Returns ``(state, False)`` unchanged while the window has not expired yet (clients
    ask early by design), or when ``key`` names a
    stale window - no held play at all, or a different window than the one open -
    so an automatic retry after another client already closed the window is a
    harmless no-op. Returns ``(new_state, True)`` once the window has expired.

    Raises:
        ValueError: No held play and no ``key`` given (releasing nothing stays an
            error), or an unknown actor on the live window.
    """
    held = state.held_play
    if held is None:
        if key is not None:
            return state, False
        raise ValueError("There is no card waiting for a response.")
    if key is not None and key != hold_key(held):
        return state, False
    if actor_id not in state.players:
        raise ValueError(UNKNOWN_PLAYER_MESSAGE)
    if not reaction_window.expired(state, held, now):
        return state, False
    return resolve(state, registry), True


def release(
    state: GameState,
    registry: StaticDataRegistry,
    actor_id: str,
    *,
    now: float,
    key: str | None = None,
) -> GameState:
    """Zwolnienie okna: wykonuje efekt karty, gdy minął czas okna.

    Raises:
        ValueError: Brak okna (także dla przestarzałego klucza okna), nieznany gracz,
            niezgodny klucz okna albo okno jeszcze trwa.
    """
    if key is not None:  # say WHICH stale case this is, not a blanket "still open"
        held = state.held_play
        if held is None:
            raise ValueError("There is no card waiting for a response.")
        if key != hold_key(held):
            raise ValueError("The window key does not match the open window.")
    result, released = try_release(state, registry, actor_id, now=now, key=key)
    if not released:
        raise ValueError("The response window is still open.")
    return result


def _drop_queued_pause_key(state: GameState, held: HeldPlay) -> None:
    """Forget a queued play's pause window key after the hold resolves (MUTATES; T-0353/5).

    ``queued_plays.resolve_next`` remembered the key while the card waited in the hold, so no
    pause could open mid-hold; now that the effect has landed, dropping it lets ``sync`` open
    the post-resolution pause. Only holds born from a queued play carry the marker.
    """
    key = held.queued_pause_key
    if isinstance(key, str) and key:
        state.reaction_pause_seen = [k for k in state.reaction_pause_seen if k != key]
        # Attempt 4/fix 4: remember WHICH window was just released so the drain opens its
        # post-effect pause before resolving entries from newer windows.
        state.released_hold_window_key = key
        # T-0906: the post-effect pause is a reopening after this public play (the waiting
        # Sabotage, when one resolved the hold, else the held card itself).
        from src.core.game_state import WindowReopen  # local: this module stacks over game_state
        from src.core.queued_plays import (
            ACTION_CARD,  # local: avoid the import cycle at module load
        )

        source = held.counter or held
        state.pending_window_reopen = WindowReopen(
            key=key,
            player_id=source.player_id,
            card_id=source.card_id,
            kind=ACTION_CARD,
        )


def resolve(
    state: GameState, registry: StaticDataRegistry, *, record_result: bool = True
) -> GameState:
    """Wykonuje zapisany efekt karty (z zapisanymi ``params``) i odrzuca ją. Nowy stan.

    ``record_result=False`` (a hold that opened and settled inside ``begin`` -
    nobody saw it) suppresses the result this function writes. The counter path
    still records on its own: the Sabotage effect writes the result when it
    cancels the waiting card (``cancel_in_place``).
    """
    from src.core import action_cards  # lokalnie: action_cards importuje ten moduł

    held = _held(state)
    new_state = state.clone()
    counter = held.counter
    if counter is not None:
        # Nikt nie anulował Sabotage: wykonuje się ono (anuluje czekającą kartę) zwykłą ścieżką.
        # Its effect cancels in place and records the result (one close = one seq step);
        # the counter is always a Sabotage card (``begin_counter`` sole caller checks
        # ``is_sabotage``), so no fallback result is written here.
        assert new_state.held_play is not None
        new_state.held_play.counter = None
        card_draw.return_table_card_to_hand(new_state, counter.player_id, counter.card_id)
        action_cards.run_reaction(
            new_state, registry, counter.player_id, counter.card_id, counter.params,
            counter.window or {},
        )
        _drop_queued_pause_key(new_state, held)
        return new_state
    new_state.held_play = None
    if record_result:
        reaction_window.record_window_result(
            new_state, kind="sabotage", card_id=held.card_id, cancelled=False
        )
    # Karta wraca na chwilę do ręki: efekt i odrzucenie przebiegają jak przy zagraniu natychmiast.
    card_draw.return_table_card_to_hand(new_state, held.player_id, held.card_id)
    action_cards.execute_played(new_state, registry, held)
    _drop_queued_pause_key(new_state, held)
    return new_state


HELD_BLOCK_MESSAGE = (
    "A played card is waiting for a possible Sabotage - wait until the window closes."
)


def resolve_expired_or_block(
    state: GameState, registry: StaticDataRegistry, now: float
) -> GameState:
    """The hold-play gate before a player action that is not an action-card route (RULES.md 53.6).

    No window: the state unchanged. Window expired (54.11): its card resolves and
    the new state is returned. Window still open: the action is refused.

    Raises:
        ValueError: A played card is still waiting for a possible Sabotage (HTTP 422).
    """
    held = state.held_play
    if held is None:
        return state
    if not reaction_window.expired(state, held, now):
        raise ValueError(HELD_BLOCK_MESSAGE)
    return resolve(state, registry)


def cancel_in_place(state: GameState, canceller: str | None = None) -> None:
    """Anuluje czekającą kartę (Sabotage): idzie na odrzucone, efekt się nie wykonuje (mutuje).

    Akcję tury oddaje wołający (``action_budget.unregister_action``), gdy to karta ACTION.
    ``canceller`` (the Sabotage player, or the player cancelling by a component such as
    Instinct Training - public once played) names who cancelled in the window result.

    Raises:
        ValueError: Brak okna.
    """
    held = _held(state)
    state.held_play = None
    reaction_window.record_window_result(
        state, kind="sabotage", card_id=held.card_id,
        cancelled=True, played_by=[canceller] if canceller else [],
    )
    card_draw.return_table_card_to_hand(state, held.player_id, held.card_id)
    card_draw.discard_specific_action_cards(state, held.player_id, [held.card_id])
    # Attempt 4/fix 1 (director): a cancellation is a resolution by the canceller, so the
    # window's pause reopens after it - same drop as a released hold (Sabotage path at the
    # held-Sabotage resolve, Instinct Training via ``cancel_by_component``).
    _drop_queued_pause_key(state, held)

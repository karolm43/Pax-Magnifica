"""Stół transakcji (RULES.md 47.1b) i umowy kroku 3 Trade (RULES.md 47.4).

Każda para graczy ma najwyżej jeden stół (``GameState.transaction_tables``). Każda strona kładzie
na nim WYŁĄCZNIE własne rzeczy (``TransactionSide``); rzeczy partnera widać dopiero, gdy je
położy. Obie strony dają Ready; każda zmiana zawartości zdejmuje oba Ready. Gdy obie są gotowe:

* zwykły stół — komponenty idą przez ``transaction.resolve_transaction`` (reguły 47.1), żetony
  długu przez ``debt.give_debt_tokens`` (pamięć stołu, bez sąsiedztwa i fazy);
* warunki wiążącej umowy (``deal_terms``, RULES.md 47.7) — ``core.deals`` wykonuje je PRZED
  wymianą, atomowo z nią;
* stół umowy Trade (posiadacz karty położył ``trade_secondary`` w kroku ``choose_free_players``) —
  gracz zostaje wskazany do darmowego secondary, dług przechodzi od razu, a komponenty i „wash”
  czekają w ``GameState.trade_deals`` na uzupełnienie commodities (umowa niewiążąca, R_trade):
  ``open_deal_table`` otwiera wtedy stół wstępnie wypełniony.

Funkcje CZYSTE (``state -> state`` na klonie), poza ``open_deal_table`` (mutuje klon wołającego).
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import fields as dataclass_fields
from dataclasses import replace

from src.core import asks, bot_seat, deals, debt, game_setup, rules_hooks, transaction
from src.core.game_state import GameState, TradeDeal, TransactionTable
from src.core.hex_grid import HexGrid
from src.core.messages import UNKNOWN_PLAYER_MESSAGE
from src.core.registry import StaticDataRegistry
from src.core.transaction import TransactionSide

# Krok primary Trade, w którym posiadacz wskazuje graczy z darmowym secondary (R_trade, krok 3).
TRADE_STEP = "choose_free_players"

# Screen-side edits are a per-field merge: only fields present in the request change.
SIDE_FIELDS: frozenset[str] = frozenset(f.name for f in dataclass_fields(TransactionSide))
# A partner may ask for only these (docs/plans/trades-rework.md:23-25, RULES.md 47.1c).
PARTNER_FIELDS: frozenset[str] = frozenset(
    {"trade_goods", "commodities", "promised_tg", "promised_commodities", "promissory_note"}
)
PARTNER_FIELDS_MESSAGE = (
    "You can only ask the partner for trade goods, commodities, promises or a promissory note."
)
TABLE_CHANGED_MESSAGE = "The table changed - refresh and try again."


def find_table(state: GameState, a: str, b: str) -> TransactionTable | None:
    """Stół pary ``a``-``b`` (kolejność bez znaczenia) albo None."""
    return next(
        (t for t in state.transaction_tables if {t.opener, t.partner} == {a, b}), None
    )


def tables_of(state: GameState, player_id: str) -> list[TransactionTable]:
    """Stoły, przy których siedzi ``player_id``."""
    return [t for t in state.transaction_tables if player_id in (t.opener, t.partner)]


def side_of(table: TransactionTable, player_id: str) -> TransactionSide:
    """To, co ``player_id`` położył na stole."""
    return TransactionSide.from_dict(table.sides.get(player_id, {}))


def other_of(table: TransactionTable, player_id: str) -> str:
    """Druga strona stołu."""
    return table.partner if table.opener == player_id else table.opener


def trade_holder(state: GameState) -> str | None:
    """Posiadacz Trade w kroku wskazywania graczy (R_trade krok 3) — wtedy działa umowa."""
    pending = state.pending_strategy
    if pending is None or pending.step != TRADE_STEP:
        return None
    return pending.owner_id


def deal_players(state: GameState) -> list[str]:
    """Gracze wskazani umową z kroku 3 Trade (zablokowani jako „free” w wyborze posiadacza)."""
    pending = state.pending_strategy
    if pending is None:
        return []
    return [str(p) for p in pending.draft.get("deal_players", [])]


def _flags_allowed(state: GameState, table: TransactionTable) -> bool:
    """Whether Trade-only flags could be valid on this table right now (holder sits here)."""
    holder = trade_holder(state)
    return holder is not None and holder in (table.opener, table.partner)


def _require_pair(state: GameState, player_id: str, partner_id: str) -> None:
    for pid in (player_id, partner_id):
        if pid not in state.players:
            raise ValueError(UNKNOWN_PLAYER_MESSAGE)
    if player_id == partner_id:
        raise ValueError("You cannot sit at a table with yourself.")


def _require_table(state: GameState, player_id: str, partner_id: str) -> TransactionTable:
    _require_pair(state, player_id, partner_id)
    table = find_table(state, player_id, partner_id)
    if table is None:
        raise ValueError("There is no transaction table with this player.")
    return table


def _next_stamp(state: GameState) -> int:
    """A fresh public stamp for a new table: greater than every stamp this game has used."""
    highest = state.table_stamp_seq
    for table in state.transaction_tables:
        highest = max(highest, table.stamp)
    stamp = highest + 1
    state.table_stamp_seq = stamp
    return stamp


def _bump_stamp(state: GameState, table: TransactionTable) -> None:
    """Increment a table's public stamp and remember it for a later close/reopen."""
    table.stamp += 1
    state.table_stamp_seq = max(state.table_stamp_seq, table.stamp)


def _remember_stamps(state: GameState) -> None:
    """Keep the monotonic stamp sequence ahead of tables about to be removed."""
    for table in state.transaction_tables:
        state.table_stamp_seq = max(state.table_stamp_seq, table.stamp)


def clear_trade_flags(state: GameState) -> bool:
    """Clear Trade-only flags on open tables once the Trade step is over (MUTATES).

    ``trade_secondary`` and ``wash`` are valid only while the Trade holder chooses players
    (RULES.md 47.4); a leftover would lock later edits. Any changed table loses both Ready
    flags and gets a fresh stamp so a delayed Ready cannot confirm the cleared table.
    """
    if trade_holder(state) is not None:
        return False
    changed = False
    for table in state.transaction_tables:
        sides = {pid: side_of(table, pid) for pid in (table.opener, table.partner)}
        if not any(s.trade_secondary or s.wash is not None for s in sides.values()):
            continue
        for pid, side in sides.items():
            if side.trade_secondary or side.wash is not None:
                table.sides[pid] = replace(side, trade_secondary=False, wash=None).to_dict()
        table.ready = []
        _bump_stamp(state, table)
        changed = True
    return changed


def open_table(state: GameState, player_id: str, partner_id: str) -> GameState:
    """Każda ze stron może usiąść do stołu (F_hacan: „either player may initiate”).

    Stół już istnieje => stan bez zmian (idempotentne).
    """
    _require_pair(state, player_id, partner_id)
    if find_table(state, player_id, partner_id) is not None:
        return state
    new_state = state.clone()
    stamp = _next_stamp(new_state)
    new_state.transaction_tables.append(
        TransactionTable(opener=player_id, partner=partner_id, stamp=stamp)
    )
    # Round-scoped request record (RULES.md 65.9): limits only what the bot generator offers.
    asks.record(
        new_state, player_id, asks.TABLE_OPEN, target=partner_id, subject=partner_id
    )
    return new_state


def close_table(state: GameState, player_id: str, partner_id: str) -> GameState:
    """Strona wstaje od stołu — nic nie przechodzi."""
    table = _require_table(state, player_id, partner_id)
    new_state = state.clone()
    _remember_stamps(new_state)
    new_state.transaction_tables = [
        t for t in new_state.transaction_tables
        if {t.opener, t.partner} != {table.opener, table.partner}
    ]
    return new_state


def note_catalog(state: GameState, player_id: str) -> list[str]:
    """Notes ``player_id`` could own: common notes of their colour + their faction notes.

    R_promissory_notes: hands stay hidden, so a requester picks from this static catalogue
    (never derived from the hand) and ownership is checked at Ready / execute.
    """
    player = state.players.get(player_id)
    if player is None:
        return []
    registry = rules_hooks.bound_registry()
    if registry is None:
        return []
    assert isinstance(registry, StaticDataRegistry)
    notes: list[str] = []
    if player.color is not None:
        notes.extend(game_setup.common_promissory_note_ids(registry, player.color))
    faction = registry.factions.get(player.faction) if player.faction else None
    if faction is not None:
        notes.extend(n for n in faction.promissory_notes if n not in notes)
    return notes


def _holds_note(state: GameState, player_id: str, note: str | None) -> bool:
    return (
        note is None
        or note in state.players[player_id].private.promissory_notes
    )


def _sent_fields(fields: frozenset[str] | None) -> frozenset[str]:
    """Fields present in the request; ``None`` is an explicit full-side replace."""
    return SIDE_FIELDS if fields is None else frozenset(fields)


def _merge_side(
    current: TransactionSide, side: TransactionSide, fields: frozenset[str]
) -> TransactionSide:
    base = current.to_dict()
    incoming = side.to_dict()
    for name in fields:
        if name in base:
            base[name] = incoming[name]
    return TransactionSide.from_dict(base)


def _validate_place(
    state: GameState,
    grid: HexGrid,
    actor_id: str,
    owner_id: str,
    other_id: str,
    side: TransactionSide,
    current: TransactionSide,
    fields: frozenset[str],
) -> None:
    """Czy ``actor_id`` może ustawić stronę ``owner_id`` na stole z ``other_id``.

    A partner may only edit requests (trade goods, commodities, promises, one catalogue note);
    ownership is checked against the side owner at Ready / execute (the partner's hand stays
    hidden). Own-column edits keep a standing requested missing note (only Ready refuses it).
    """
    if actor_id != owner_id and any(name not in PARTNER_FIELDS for name in fields):
        raise ValueError(PARTNER_FIELDS_MESSAGE)
    transaction.validate_amounts(side)
    if actor_id == owner_id and side.deal_terms:
        # Binding deal (RULES.md 47.7): own-column only, performable right now against the owner.
        deals.validate(state, owner_id, other_id, side.deal_terms, side.promissory_note)
    holder = trade_holder(state)
    # The Trade-only flags are checked only when this request sends that field: a standing flag
    # from before the step ended never locks later edits (RULES.md 47.1c).
    offers_secondary = "trade_secondary" in fields and side.trade_secondary
    offers_wash = "wash" in fields and side.wash is not None
    if offers_secondary and holder != owner_id:
        raise ValueError(
            "Only the Trade holder choosing players for the free secondary can offer it."
        )
    if offers_wash:
        if holder not in (owner_id, other_id):
            raise ValueError("A wash can only be promised to the Trade holder during Trade.")
        if side.wash is not None and side.wash < 0:
            raise ValueError("The wash discount cannot be negative.")
    if (
        actor_id != owner_id
        and "promissory_note" in fields
        and side.promissory_note is not None
        and side.promissory_note not in note_catalog(state, owner_id)
    ):
        raise ValueError("You can only request a promissory note that player could own.")
    if not side.has_components() and not offers_wash:
        return
    if holder in (owner_id, other_id):
        # Umowa Trade: komponenty przejdą PO uzupełnieniu, więc tu tylko osiągalność (47.4);
        # posiadanie sprawdza stół otwarty po uzupełnieniu.
        if not transaction.reachable(state, grid, owner_id, other_id):
            raise ValueError(
                "With a player who is not your neighbor you can only agree on debt tokens."
            )
        return
    if offers_wash:
        raise ValueError("A wash can only be promised to the Trade holder during Trade.")
    if not transaction.components_allowed(state, grid, owner_id, other_id):
        raise ValueError(
            "You cannot make a transaction with this player now - only debt tokens "
            "can go on the table."
        )
    if actor_id == owner_id:
        # Own column: validate ownership now, except a standing requested missing note (the
        # partner's request stands; only Ready is refused until the owner removes it).
        checked = side.components()
        if (
            checked.promissory_note is not None
            and not _holds_note(state, owner_id, checked.promissory_note)
            and current.promissory_note == checked.promissory_note
        ):
            checked = replace(checked, promissory_note=None)
        transaction.validate_side(state, owner_id, other_id, checked, "You")


def set_side(
    state: GameState,
    grid: HexGrid,
    player_id: str,
    partner_id: str,
    side: TransactionSide,
    target_player_id: str | None = None,
    fields: frozenset[str] | None = None,
) -> GameState:
    """Gracz ustawia pole/pola strony stołu (swojej albo partnera); zdejmuje Ready.

    ``fields`` = keys present in the request (pydantic ``fields_set``); only those change, so
    last edit wins per field and a stale window cannot wipe another player's fresh edit.
    ``None`` is an explicit full-side replace.

    Raises:
        ValueError: Brak stołu albo rzecz, której teraz nie wolno położyć.
    """
    table = _require_table(state, player_id, partner_id)
    target = player_id if target_player_id is None else target_player_id
    if target not in (table.opener, table.partner):
        raise ValueError("That player is not sitting at this table.")
    sent = _sent_fields(fields)
    if not sent:
        return state
    current = side_of(table, target)
    merged = _merge_side(current, side, sent)
    _validate_place(
        state, grid, player_id, target, other_of(table, target), merged, current, sent
    )
    new_state = state.clone()
    new_table = find_table(new_state, player_id, partner_id)
    assert new_table is not None
    new_table.sides[target] = merged.to_dict()
    new_table.ready = []
    _bump_stamp(new_state, new_table)
    return new_state


def is_deal(state: GameState, table: TransactionTable) -> bool:
    """Stół umowy Trade: posiadacz w kroku 3 położył darmowe secondary."""
    holder = trade_holder(state)
    return (
        holder in (table.opener, table.partner)
        and holder is not None
        and side_of(table, holder).trade_secondary
    )


def _validate_own_ready(
    state: GameState,
    grid: HexGrid,
    owner_id: str,
    other_id: str,
    side: TransactionSide,
    deal: bool,
) -> None:
    """Validate the Ready clicker's OWN side (only own-side errors may reach the clicker)."""
    if not _holds_note(state, owner_id, side.promissory_note):
        raise ValueError(
            f"You do not hold {side.promissory_note} - remove it to continue."
        )
    checked = replace(side, trade_goods=0, commodities=0) if deal else side
    if checked.has_components():
        transaction.validate_side(state, owner_id, other_id, checked.components(), "You")
    if side.deal_terms:
        deals.validate(state, owner_id, other_id, side.deal_terms, side.promissory_note)


def _other_side_valid(
    state: GameState,
    owner_id: str,
    other_id: str,
    side: TransactionSide,
    deal: bool,
) -> bool:
    """Whether the non-clicker side is still valid; never raises or names an item.

    For a Trade step-3 deal, trade goods and commodities may be promised before replenishing
    (RULES.md 47.4) - they are not demanded at Ready; every other component is.
    """
    try:
        checked = replace(side, trade_goods=0, commodities=0) if deal else side
        if checked.has_components():
            transaction.validate_side(
                state, owner_id, other_id, checked.components(), "The player"
            )
        if side.deal_terms:
            deals.validate(state, owner_id, other_id, side.deal_terms, side.promissory_note)
    except ValueError:
        return False
    return True


def _clean_passive_bot_side(
    state: GameState, owner_id: str, partner_id: str, side: TransactionSide
) -> TransactionSide | None:
    """Drop/clamp a passive bot's unfulfillable items (shared core helper; None when valid)."""
    cleaned, changed = transaction.drop_unheld_components(state, owner_id, partner_id, side)
    return cleaned if changed else None


def set_ready(
    state: GameState,
    grid: HexGrid,
    player_id: str,
    partner_id: str,
    ready: bool,
    stamp: int | None = None,
) -> GameState:
    """Gracz potwierdza (albo cofa) obecny stan stołu; dwa Ready => wymiana.

    The Ready request carries the public table ``stamp`` (a stale stamp is refused without
    setting Ready). A PASSIVE bot partner evaluates the table at once after a person's Ready
    (``transaction.bot_accepts``). An autonomous bot seat answers at the table itself
    (RULES.md 65.9).

    Raises:
        ValueError: Brak stołu, nieaktualny stempel albo błąd WŁASNEJ strony.
    """
    _require_table(state, player_id, partner_id)
    table = find_table(state, player_id, partner_id)
    assert table is not None
    if ready and stamp is not None and stamp != table.stamp:
        raise ValueError(TABLE_CHANGED_MESSAGE)
    new_state = state.clone()
    table = find_table(new_state, player_id, partner_id)
    assert table is not None
    other = other_of(table, player_id)
    if not ready:
        table.ready = [p for p in table.ready if p != player_id]
        return new_state
    deal = is_deal(new_state, table)
    if player_id not in table.ready:
        own = side_of(table, player_id)
        _validate_own_ready(new_state, grid, player_id, other, own, deal)
        table.ready.append(player_id)
    if bot_seat.engine_decides(new_state.players[other]) and other not in table.ready:
        bot_side = side_of(table, other)
        cleaned = _clean_passive_bot_side(new_state, other, player_id, bot_side)
        if cleaned is not None:
            # A passive bot asked for something it does not hold removes/clamps it (counter)
            # instead of stalling; the edit clears both Ready flags (RULES.md 47.1c).
            table.sides[other] = cleaned.to_dict()
            table.ready = []
            _bump_stamp(new_state, table)
            return new_state
        if transaction.bot_accepts(side_of(table, player_id), bot_side):
            table.ready.append(other)
    if {table.opener, table.partner} <= set(table.ready):
        return _execute(new_state, grid, table, player_id)
    return new_state


def _without(state: GameState, table: TransactionTable) -> None:
    _remember_stamps(state)
    state.transaction_tables = [
        t for t in state.transaction_tables
        if {t.opener, t.partner} != {table.opener, table.partner}
    ]


def _give_debts(state: GameState, table: TransactionTable) -> GameState:
    for giver in (table.opener, table.partner):
        holder = other_of(table, giver)
        side = side_of(table, giver)
        tg = side.debt_tokens + side.promised_tg
        if tg > 0:
            state = debt.give_debt_tokens(state, giver, holder, tg, "tg")
        if side.promised_commodities > 0:
            state = debt.give_debt_tokens(
                state, giver, holder, side.promised_commodities, "commodities"
            )
    return state


def _execute(
    state: GameState, grid: HexGrid, table: TransactionTable, actor: str
) -> GameState:
    """Wymiana po dwóch Ready (``state`` = klon; zwraca nowy stan).

    ``actor`` = the player who clicked the final Ready. If the OTHER side is no longer valid,
    nothing executes and no error names its items: that player's Ready is cleared, the
    clicker's stays, and the state is committed (RULES.md 47.1c table procedure).
    """
    sides = {pid: side_of(table, pid) for pid in (table.opener, table.partner)}
    deal = is_deal(state, table)
    if not deal and not _flags_allowed(state, table):
        # A leftover flag from an old save / closed step never executes outside Trade: drop it
        # so the ordinary transaction can complete (RULES.md 47.1c).
        sides = {
            pid: TransactionSide.from_dict(
                {**side.to_dict(), "trade_secondary": False, "wash": None}
            )
            for pid, side in sides.items()
        }
    if all(s.is_empty() for s in sides.values()):
        raise ValueError("The table is empty - put something on it first.")
    other_id = other_of(table, actor)
    if not _other_side_valid(state, other_id, actor, sides[other_id], deal):
        table.ready = [actor]
        return state
    original = state
    working = state
    try:
        for giver, side in sides.items():
            # Binding deal terms first (RULES.md 47.7), against the state at the moment of
            # agreement; a failure on the other side drops their Ready without a named error.
            if side.deal_terms:
                working = deals.perform(
                    working, giver, other_of(table, giver), side.deal_terms
                )
    except ValueError:
        table.ready = [actor]
        return original
    if deal:
        return _execute_deal(working, grid, table)
    if any(s.trade_secondary or s.wash is not None for s in sides.values()):
        raise ValueError("The Trade deal can only be agreed while choosing players for Trade.")
    result = working
    if any(s.has_components() for s in sides.values()):
        # Faza agendy (RULES.md 47.5): stroną „aktywną” jest ten, kto otworzył stół.
        active = (
            table.opener
            if transaction.agenda_window(working)
            or transaction.granted_pair(working, table.opener, table.partner)
            else working.active_player_id
        )
        if active not in sides:
            raise ValueError("Transactions are resolved on the active player's turn.")
        other = other_of(table, active)
        result = transaction.resolve_transaction(
            working, grid, other, sides[active], sides[other], active
        )
    result = _give_debts(result, table)
    if result is working:
        result = working.clone()
    _without(result, table)
    return result


def _execute_deal(state: GameState, grid: HexGrid, table: TransactionTable) -> GameState:
    """Umowa Trade: wskazanie + dług teraz; komponenty i wash czekają na uzupełnienie (47.4)."""
    holder = trade_holder(state)
    assert holder is not None
    player = other_of(table, holder)
    holder_side, player_side = side_of(table, holder), side_of(table, player)
    wash = player_side.wash if player_side.wash is not None else holder_side.wash
    deferred = (
        holder_side.has_components()
        or player_side.has_components()
        or wash is not None
    )
    if deferred and not transaction.reachable(state, grid, holder, player):
        raise ValueError(
            "With a player who is not your neighbor you can only agree on debt tokens."
        )
    result = _give_debts(state, table)
    if result is state:
        result = state.clone()
    pending = result.pending_strategy
    assert pending is not None
    chosen = [str(p) for p in pending.draft.get("deal_players", [])]
    if player not in chosen:
        pending.draft["deal_players"] = [*chosen, player]
    if deferred:
        result.trade_deals[player] = TradeDeal(
            holder=holder,
            holder_side=holder_side.components().to_dict(),
            player_side=player_side.components().to_dict(),
            wash=wash,
        )
    _without(result, table)
    return result


def open_deal_table(state: GameState, player_id: str) -> None:
    """Po uzupełnieniu commodities wskazanego: stół wstępnie wypełniony umową (MUTUJE ``state``).

    Wash −N: wskazany kładzie WSZYSTKIE swoje commodities, posiadacz tyle TG minus N (najwyżej
    tyle, ile ma). Obaj muszą dać Ready — umowa jest niewiążąca (R_trade).
    """
    deal = state.trade_deals.pop(player_id, None)
    if deal is None or deal.holder not in state.players or player_id not in state.players:
        return
    holder_side = TransactionSide.from_dict(deal.holder_side)
    player_side = TransactionSide.from_dict(deal.player_side)
    if deal.wash is not None:
        commodities = state.players[player_id].commodities
        player_side = TransactionSide.from_dict(
            {**player_side.to_dict(), "commodities": commodities}
        )
        holder_side = TransactionSide.from_dict(
            {
                **holder_side.to_dict(),
                "trade_goods": holder_side.trade_goods + max(0, commodities - deal.wash),
            }
        )
    holder_tg = state.players[deal.holder].trade_goods
    if holder_side.trade_goods > holder_tg:
        holder_side = TransactionSide.from_dict(
            {**holder_side.to_dict(), "trade_goods": holder_tg}
        )
    open_filled_table(
        state, deal.holder, player_id, {deal.holder: holder_side, player_id: player_side}
    )


def open_filled_table(
    state: GameState, opener: str, partner: str, sides: Mapping[str, TransactionSide]
) -> None:
    """Opens the pair's table with an agreed deal on it, instead of any open one (MUTATES).

    Used by the Trade deal (47.4) and an agreed proposal (47.9); both players still press Ready.
    """
    stamp = _next_stamp(state)
    state.transaction_tables = [
        t for t in state.transaction_tables if {t.opener, t.partner} != {opener, partner}
    ]
    state.transaction_tables.append(
        TransactionTable(
            opener=opener,
            partner=partner,
            sides={pid: side.to_dict() for pid, side in sides.items()},
            prefilled=True,
            stamp=stamp,
        )
    )

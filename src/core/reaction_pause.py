"""Pauza ochronna w kluczowych oknach reakcji (RULES.md 43.4 pkt 4, 54.10, 54.11).

Okna kart z ręki trwają „do następnej zatwierdzonej akcji” (53.5), więc szybki gracz zamykał je,
zanim inni zdążyli zareagować (Coup d'Etat, ridery, Salvage, Direct Hit). W kilku KLUCZOWYCH
oknach gra czeka: kolejny krok, który okno by zamknął, jest zablokowany, dopóki okno trwa
(``reaction_window``, 54.11; zegar serwera, ``now`` podaje warstwa API). Silnik sam pasuje za
graczy bez pasującej karty; w grze sieciowej jego pasy nie skracają pauzy.

Kluczowe okna (decyzja użytkownika 2026-11-15):
* ogłoszona akcja strategiczna (Coup d'Etat) - blokuje pierwszy wybór primary;
* ujawniona agenda (Veto, Diplomatic Pressure, ridery...) - blokuje pierwszy głos / wstrzymanie;
* wygrana walka (Salvage) - blokuje zamknięcie bitwy;
* użycie Sustain Damage (Direct Hit, Reflective Shielding) - blokuje kolejny krok walki / Space
  Cannon;
* uzupełnienie commodities (Trade Agreement: „when ... replenishes" - zdolność „when” działa
  W CHWILI zdarzenia, R_abilities; okno trwa tylko do końca tej pauzy, ``window_live``);
  uprawnieni: także gracze z notką w ręce (RULES.md 61.2);
* koniec fazy strategii (Gift of Prescience, notka Naalu - decyzja użytkownika 2026-11-22) -
  blokuje przejście do fazy akcji („Next phase”). Uprawnieni: każdy gracz poza właścicielem
  notki, który ma w ręce choć jedną notkę (liczba jest jawna);
* start fazy agendy (Ancient Burial Sites) - blocks the speaker's first agenda reveal
  (user decision 2026-12-10: the reveal used to slip the card);
* strategy cards about to be returned (Political Stability) - blocks the round change of the
  last status step (user decision 2026-12-10: the return used to slip the card);
* "when you cast votes" (``AGENDA_VOTES_CAST/WHEN``: Hacan commander, PAX Political
  Secret, Genetic Recombination; T-0398) - the current voter's cast/abstain waits, one
  pause per voter;
* start of a player's turn (``TURN/START``: Creuss IFF, Military Support, Spy Net,
  Extreme Duress; T-0398) - the first step of the new turn waits;
* after the Jol-Nar player researches a non-faction technology
  (``TECHNOLOGY_RESEARCH/AFTER``: Research Agreement; T-0399) - the next research
  decision waits, so the note holder answers before the research trace clears;
* after ships move into the active system (``SHIPS_MOVED/AFTER``: Sardakk hero,
  Stymie, Rescue; T-0400) - leaving the Movement step waits;
* after a planet's control is gained (``PLANET_CONTROL_GAINED/AFTER``, grouped with
  WHEN: PAX Ragh's Call, Infiltrate, Reparations; T-0400) - ending the tactical
  action (which clears the gain trace) waits;
* at the end of a tactical action (``TACTICAL_ACTION/END``: Malevolency; T-0400) -
  the next step of the game waits (the existing activation/declaration/end-turn
  gates already hold every closing path);
* before hits are assigned outside a combat roll (``HITS_ASSIGNED/BEFORE``:
  Titans agent Tellurian, Maneuvering Jets; T-0400) - normal eligibility decides
  (live relations + window-component users, as at every other point); inside a
  combat the moment is the grouped after-the-roll pause, and the Thundarian's
  catalog moment ``COMBAT_STEP/AFTER`` (``step=roll_dice``) is the same grouped
  moment;
* the steps a die roll closes (user decision 2026-12-10, T-0312): start of a combat round
  (in round 1 of a space combat ONE pause groups the start of combat, the start of the round
  and "before AFB"), after a combat roll (Fire Team; Scramble Frequency after AFB), the end of
  the last combat round (Emergency Repairs), the start of an invasion (Bunker) and after units
  are committed (Parley, Ghost Squad) - the closing step waits while the pause is open;
* before a unit ability roll (``UNIT_ABILITY_USED/WHEN``: Strike Wing Ambuscade; T-0401) -
  the AFB branch shares the grouped round-start pause, the invasion Bombardment branch shares
  the start-of-invasion pause, and Space Cannon Offense/Defense and the in-combat Bombardment
  (Harrow) rolls pause on their own point; the roll waits while the pause is open.

**Filtr jawny (43.4 pkt 5).** Pauza otwiera się tylko, gdy na okno może zareagować karta spoza
stosu odrzuconych (``timing_view.live_relations``) i ktoś, kto mógłby być właściwą stroną okna
(„you” / „another player” z tekstu karty), ma w ręce choć jedną kartę akcji (liczba jest jawna).
Gracz bez pasującej karty dostaje pauzę tak samo jak z kartą - treść ręki nic nie zmienia.

Moduł jest czysty: funkcje mutują przekazany stan (klon wołającego) albo zwracają nowy.
"""

from __future__ import annotations

import json

from src.core import (
    exhaust,
    reaction_cards,
    reaction_prefs,
    reaction_window,
    timing_view,
    variants,
)
from src.core.game_events import GameEvent, Moment
from src.core.game_state import GameState, ReactionPause, WindowFacts
from src.core.hooks import card_labels
from src.core.hooks.reactions_invasion import KIND_AFB, LUCKY_ROLL
from src.core.neutral import decision_maker
from src.core.reaction_cards import ANY, OTHER, SELF, OpenWindow
from src.core.registry import StaticDataRegistry

_SEEN_LIMIT = 32  # tyle ostatnich kluczy okien pamiętamy (to samo okno nie pauzuje dwa razy)

_E, _M = GameEvent, Moment
Point = tuple[GameEvent, Moment]

# Round 1 of a space combat: the start of combat, the start of the round and "before AFB" are
# ONE window for the players (T-0312) - one pause, one canonical key (``window_key`` below);
# every member counts the other members' cards toward the eligible players.
_GROUPED_ROUND_START: tuple[Point, ...] = (
    (_E.COMBAT, _M.START),
    (_E.COMBAT_ROUND, _M.START),
    (_E.COMBAT_ROLL, _M.BEFORE),
)

# Ambuscade's "before a unit ability roll" moment (``UNIT_ABILITY_USED/WHEN``, T-0401). At the
# AFB step it is the same moment as the grouped round start (one pause before the AFB dice);
# at the invasion Bombardment it is the same moment as the start of the invasion. Outside
# those two branches (Space Cannon Offense/Defense, Harrow) it pauses on its own key.
_UNIT_ABILITY_WHEN: Point = (_E.UNIT_ABILITY_USED, _M.WHEN)
_GROUPED_ROUND_START_AMBUSCADE: tuple[Point, ...] = (*_GROUPED_ROUND_START, _UNIT_ABILITY_WHEN)

# After the combat dice are rolled: the roll window and The Thundarian's catalog moment
# (``combat.step/after``, ``step=roll_dice``) are ONE moment (T-0400) - one pause, grouped
# like the round start; in a combat the ``hits_assigned/before`` windows share its key.
_GROUPED_ROLL_AFTER: tuple[Point, ...] = (
    (_E.COMBAT_ROLL, _M.AFTER),
    (_E.COMBAT_STEP, _M.AFTER),
)

# The end of the last round of a won combat: end of the round, end of the combat and "after you
# win" are ONE moment for the players (T-0348 finding 3) - one pause, like the grouped round
# start; ordering inside the pause is the queued-plays rule order (T-0316, WHEN before AFTER).
_GROUPED_DONE: tuple[Point, ...] = (
    (_E.COMBAT_ROUND, _M.END),
    (_E.COMBAT, _M.END),
    (_E.COMBAT_WON, _M.AFTER),
)

# Okno-klucz pauzy -> okna, których karty liczą się do uprawnionych (when i after tej chwili).
PAUSE_POINTS: dict[Point, tuple[Point, ...]] = {
    (_E.STRATEGIC_ACTION, _M.WHEN): ((_E.STRATEGIC_ACTION, _M.WHEN),),
    (_E.AGENDA_REVEALED, _M.AFTER): (
        (_E.AGENDA_REVEALED, _M.WHEN), (_E.AGENDA_REVEALED, _M.AFTER),
    ),
    (_E.COMBAT_WON, _M.AFTER): _GROUPED_DONE,
    (_E.UNIT_SUSTAIN_DAMAGE, _M.AFTER): (
        (_E.UNIT_SUSTAIN_DAMAGE, _M.WHEN), (_E.UNIT_SUSTAIN_DAMAGE, _M.AFTER),
    ),
    (_E.PHASE, _M.END): ((_E.PHASE, _M.END),),
    (_E.COMMODITIES_REPLENISHED, _M.WHEN): ((_E.COMMODITIES_REPLENISHED, _M.WHEN),),
    # Start of a phase (agenda: Ancient Burial Sites; also the strategy-phase start window):
    # the move that starts the phase must wait, so the card is not overtaken by it.
    (_E.PHASE, _M.START): ((_E.PHASE, _M.START),),
    # "When you would return your strategy card(s)" (Political Stability): the status step
    # returns the cards and changes the round in one move, so the pause must come first.
    (_E.STRATEGY_CARDS_RETURNED, _M.WHEN): ((_E.STRATEGY_CARDS_RETURNED, _M.WHEN),),
    # T-0312, RULES.md 54.10: the steps a die roll (or the invasion's first landing/advance)
    # would close before another player could react. Combat steps already gate on the pause
    # (``battle.*``); the invasion gates were added with this ticket.
    (_E.COMBAT, _M.START): _GROUPED_ROUND_START_AMBUSCADE,
    (_E.COMBAT_ROUND, _M.START): _GROUPED_ROUND_START_AMBUSCADE,
    (_E.COMBAT_ROLL, _M.BEFORE): _GROUPED_ROUND_START_AMBUSCADE,
    # T-0401 (row C): Strike Wing Ambuscade before the unit ability roll. The AFB branch
    # shares the grouped round-start key (``window_key``); the invasion Bombardment branch
    # shares the start-of-invasion key; every other branch pauses on its own key.
    _UNIT_ABILITY_WHEN: (
        *_GROUPED_ROUND_START_AMBUSCADE, (_E.INVASION, _M.START),
    ),
    (_E.COMBAT_ROLL, _M.AFTER): _GROUPED_ROLL_AFTER,
    # T-0400 (row C): The Thundarian's catalog moment is this point; no provider emits it -
    # the engine moment is the grouped after-the-roll pause (``nomad.roll_step_window_live``).
    (_E.COMBAT_STEP, _M.AFTER): _GROUPED_ROLL_AFTER,
    # Scramble Frequency after an AFB roll only (``_key_windows`` filters on the context):
    # the same point also carries the Bombardment / Space Cannon branches, which are not
    # pause points of this ticket.
    (_E.UNIT_ABILITY_USED, _M.AFTER): ((_E.UNIT_ABILITY_USED, _M.AFTER),),
    (_E.COMBAT_ROUND, _M.END): _GROUPED_DONE,
    (_E.COMBAT, _M.END): _GROUPED_DONE,
    # T-0401: the Bombardment branch of Ambuscade's moment is this same moment (before the
    # first invasion roll) and shares its key; the other WHEN branches keep their own keys.
    (_E.INVASION, _M.START): ((_E.INVASION, _M.START), _UNIT_ABILITY_WHEN),
    # Space Cannon Offense step start window (Emergency Repairs, C_action_cards
    # emergency-repairs/1; R_tactical_action notes/1): exists during the pending offense window
    # AND on an empty step (no shooter) kept by ``tactical.advance_skipping_empty``. The same
    # point also carries Rout's announce-retreats window (ctx step="announce_retreats"), which
    # has its own combat queue - ``_key_windows`` keeps only the Space Cannon Offense context.
    (_E.COMBAT_STEP, _M.START): ((_E.COMBAT_STEP, _M.START),),
    (_E.UNITS_COMMITTED, _M.AFTER): ((_E.UNITS_COMMITTED, _M.AFTER),),
    # T-0398 (row C): "when you cast votes" - one pause per voter, before that voter's
    # cast/abstain (``agenda_phase.cast_vote``/``abstain`` already gate on any open pause).
    # T-0651: "after another player casts votes" (PAX Hack Election) - the AFTER side of the
    # same per-voter point; the next ballot and the outcome confirmation wait.
    (_E.AGENDA_VOTES_CAST, _M.WHEN): ((_E.AGENDA_VOTES_CAST, _M.WHEN),),
    (_E.AGENDA_VOTES_CAST, _M.AFTER): ((_E.AGENDA_VOTES_CAST, _M.AFTER),),
    # T-0398 (row C): "at the start of your turn" - the new turn's first step waits
    # (tactical activation gates on any open pause via ``timing.require_ready_for_action``).
    # The TURN/END windows at the same boundary (Crisis, Puppets) are not this ticket's points.
    (_E.TURN, _M.START): ((_E.TURN, _M.START),),
    # T-0399 (row C): "After the Jol-Nar player researches a technology that is not a
    # faction technology" (Research Agreement). ``_key_windows`` keeps only those
    # researches (public data, 43.4 pt 5); the next step - Jol-Nar's next research
    # decision above all (F_jol_nar: the Jol-Nar player does not decide the next
    # technology until the holder plays or declines) - waits on the open pause.
    (_E.TECHNOLOGY_RESEARCH, _M.AFTER): ((_E.TECHNOLOGY_RESEARCH, _M.AFTER),),
    # T-0400 (row C): after ships move into the active system (Sardakk hero, Stymie,
    # Rescue) - leaving the Movement step (``tactical.next_step`` / ``end_action``) waits.
    (_E.SHIPS_MOVED, _M.AFTER): ((_E.SHIPS_MOVED, _M.AFTER),),
    # T-0400 (row C): after control of a planet is gained (PAX Ragh's Call; grouped with
    # WHEN for Infiltrate / Reparations) - ending the tactical action clears the trace.
    (_E.PLANET_CONTROL_GAINED, _M.AFTER): (
        (_E.PLANET_CONTROL_GAINED, _M.WHEN), (_E.PLANET_CONTROL_GAINED, _M.AFTER),
    ),
    # T-0400 (row C): at the end of a tactical action (Malevolency) - every closing path
    # (next activation, component/strategic declaration, end/pass turn) already gates.
    (_E.TACTICAL_ACTION, _M.END): ((_E.TACTICAL_ACTION, _M.END),),
    # T-0400 (row C): before hits are assigned (Titans agent, Maneuvering Jets). Inside
    # a combat the windows share the grouped roll-after key (``window_key``); outside a
    # combat the normal eligibility decides (live relations + window users).
    (_E.HITS_ASSIGNED, _M.BEFORE): ((_E.HITS_ASSIGNED, _M.BEFORE),),
}

# English banner labels for the T-0312 points (the older points keep ``timing_view`` labels).
_PAUSE_LABELS: dict[Point, str] = {
    (_E.COMBAT, _M.START): "Start of the combat round",
    (_E.COMBAT_ROUND, _M.START): "Start of the combat round",
    (_E.COMBAT_ROLL, _M.BEFORE): "Start of the combat round",
    (_E.COMBAT_ROLL, _M.AFTER): "After the combat roll",
    (_E.UNIT_ABILITY_USED, _M.AFTER): "After the combat roll",
    (_E.COMBAT_ROUND, _M.END): "End of combat",
    (_E.COMBAT, _M.END): "End of combat",
    (_E.COMBAT_WON, _M.AFTER): "End of combat",
    (_E.INVASION, _M.START): "Start of the invasion",
    (_E.UNITS_COMMITTED, _M.AFTER): "After units are committed",
    (_E.AGENDA_VOTES_CAST, _M.WHEN): "When votes are cast",
    (_E.AGENDA_VOTES_CAST, _M.AFTER): "After votes are cast",
    (_E.TURN, _M.START): "At the start of the turn",
    (_E.TECHNOLOGY_RESEARCH, _M.AFTER): "After a technology is researched",
    (_E.SHIPS_MOVED, _M.AFTER): "After ships move into the system",
    (_E.PLANET_CONTROL_GAINED, _M.AFTER): "After a planet is gained",
    (_E.PLANET_CONTROL_GAINED, _M.WHEN): "After a planet is gained",
    (_E.TACTICAL_ACTION, _M.END): "At the end of the tactical action",
    (_E.HITS_ASSIGNED, _M.BEFORE): "Before hits are assigned",
    (_E.COMBAT_STEP, _M.AFTER): "After the combat roll",
    _UNIT_ABILITY_WHEN: "Before a unit ability roll",
}

# Klucze kontekstu, które NIE rozróżniają okna (kilka statków z Sustain Damage = jedna pauza).
_KEY_IGNORED = ("base_type", "count", "hits_on")

# A strategic action announcement: the banner names the card and its players.
STRATEGY_POINT: Point = (_E.STRATEGIC_ACTION, _M.WHEN)


def _strategy_context(
    state: GameState, window: OpenWindow
) -> tuple[int | None, str | None, str | None, str | None]:
    """``(card initiative, player, ability, card owner)`` for a strategic action; Nones otherwise.

    The window context carries ``player``, ``initiative`` and (for a fired ability, e.g. a
    secondary) ``ability``; the declared/primary window has no ``ability`` key and defaults to
    ``"primary"``. ``player`` is the subject (the owner for a primary, the follower for a
    secondary); the card owner is the holder of the card with that initiative
    (``exhaust.strategy_card_owner`` - the one lookup), so the banner can say a follower
    "follows <owner>'s <card>" instead of naming them as the card's player (T-0484).
    """
    if (window.event, window.moment) != STRATEGY_POINT:
        return None, None, None, None
    raw = window.ctx.get("initiative")
    card = int(raw) if isinstance(raw, int) or (isinstance(raw, str) and raw.isdigit()) else None
    ability = window.ctx.get("ability")
    owner = exhaust.strategy_card_owner(state, card) if card is not None else None
    return card, window.subject, str(ability) if ability else "primary", owner


def _combat_key_data(state: GameState, window: OpenWindow, *, include_kind: bool) -> str:
    """Canonical key data of one combat (T-0348): position, combat round, the two sides and the
    planet - never the per-side ``player``. The planet keeps the ground combats of a
    multi-planet invasion apart (their keys used to collide, so the second planet never
    paused); ``include_kind`` separates the roll/DONE groups, whose members share one kind."""
    combat = state.active_combat
    parts: dict[str, object] = {
        "position": window.ctx.get("position"),
        "round": window.ctx.get("round"),
        "attacker": window.ctx.get("attacker"),
        "defender": window.ctx.get("defender"),
        "planet": window.ctx.get("planet") or (combat.planet if combat is not None else None),
    }
    if include_kind:
        parts["kind"] = window.ctx.get("kind") or (combat.kind if combat is not None else None)
    return json.dumps(parts, sort_keys=True, default=str)


def _fact_player(state: GameState, value: object) -> str | None:
    return value if isinstance(value, str) and value in state.players else None


def _fact_text(value: object) -> str | None:
    return value if isinstance(value, str) and value else None


def _fact_int(value: object) -> int | None:
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def _planet_name(registry: StaticDataRegistry | None, value: object) -> str | None:
    """Catalogue planet name for a planet id, via the one ``card_labels`` lookup
    (raw text passes through without a registry)."""
    text = _fact_text(value)
    if text is None or registry is None:
        return text
    return card_labels.planet_name(registry, text)


def window_facts(
    state: GameState, window: OpenWindow, registry: StaticDataRegistry | None = None
) -> WindowFacts:
    """The public facts of ``window``'s event (T-0886): who, what and where, as data.

    One whitelist builder: only known context keys are read, player ids must
    be seated players and system positions must be on the board, so nothing
    private (hand contents, reserved plays) can ride along. Missing pieces
    are filled from the public combat/invasion state (both sides and their
    pending hits). A point without
    extra facts simply yields mostly-empty facts - the banner keeps its
    label.
    """
    ctx = window.ctx
    actor = _fact_player(state, ctx.get("player")) or _fact_player(state, window.subject)
    attacker = _fact_player(state, ctx.get("attacker"))
    defender = _fact_player(state, ctx.get("defender"))
    position = ctx.get("position")
    system = (
        position
        if isinstance(position, str) and position in state.systems
        else None
    )
    planet = _planet_name(registry, ctx.get("planet"))
    # A landing on several planets names none of them, only the system: the
    # first one may belong to a player the window is not about.
    landed = ctx.get("planets")
    if planet is None and isinstance(landed, list) and len(landed) == 1:
        planet = _planet_name(registry, landed[0])
    units: list[str] = []
    if _fact_text(ctx.get("base_type")):
        units.append(str(ctx["base_type"]))
    # No provider emits a ``units`` list in its window context (the sustain
    # windows carry ``base_type``; units committed carry ``planets``).
    hits = _fact_int(ctx.get("hits"))
    # A technology is named only AFTER it was researched (that window); a
    # technology merely to be researched is never announced beforehand.
    card = (
        _fact_text(ctx.get("agenda"))
        or _fact_text(ctx.get("card"))
        or (
            _fact_text(ctx.get("technology"))
            if (window.event, window.moment) == (_E.TECHNOLOGY_RESEARCH, _M.AFTER)
            else None
        )
    )
    kind = (
        _fact_text(ctx.get("kind"))
        or _fact_text(ctx.get("ability"))
        or _fact_text(ctx.get("phase"))
    )

    combat = state.active_combat
    if combat is not None:
        attacker = attacker or _fact_player(state, combat.attacker)
        defender = defender or _fact_player(state, combat.defender)
        system = system or (combat.position if combat.position in state.systems else None)
        planet = planet or _planet_name(registry, combat.planet)
        kind = kind or _fact_text(combat.kind)
    invasion = state.invasion
    if invasion is not None:
        attacker = attacker or _fact_player(state, invasion.attacker)
        # ``InvasionState`` has no defender field - the window context names one or none.
        system = system or (invasion.position if invasion.position in state.systems else None)

    hits_by: dict[str, int] = {}
    if combat is not None:
        for pid in (attacker, defender):
            if pid is None:
                continue
            pending = _fact_int(combat.pending_hits.get(pid))
            if pending is not None:
                hits_by[pid] = pending
    if hits is None and actor is not None and actor in hits_by:
        hits = hits_by[actor]
    target = _fact_player(state, ctx.get("target"))
    if (window.event, window.moment) == (_E.HITS_ASSIGNED, _M.BEFORE) and combat is None:
        # Outside combat the hits belong to the target, not the roller in
        # ``player``: Space Cannon Offense pending hits, or the invasion's
        # Space Cannon Defense hits still to assign on that planet.
        from src.core import space_cannon  # local: its stack pulls the window modules

        sc_pending = space_cannon.pending_hits(state)
        if sc_pending is not None:
            hits = sc_pending.hits
            # Neutral units: the speaker assigns their hits (R_neutral_units
            # notes/10.1), never the roller by default; no speaker = nobody named.
            actor = _fact_player(state, decision_maker(state, sc_pending.target))
        elif invasion is not None:
            planet_id = _fact_text(ctx.get("planet"))
            defense_hits = (
                _fact_int(invasion.defense_pending.get(planet_id))
                if planet_id is not None
                else None
            )
            if defense_hits is not None:
                hits = defense_hits
                actor = target or actor

    # Hits the subject still has to assign - the public pending hits, never
    # the sustained-ship count: 0 when the combat records none left, ``None``
    # when no pending-hit source names the subject. The banner shows neither.
    hits_left: int | None = None
    if (window.event, window.moment) in (
        (_E.UNIT_SUSTAIN_DAMAGE, _M.WHEN),
        (_E.UNIT_SUSTAIN_DAMAGE, _M.AFTER),
    ):
        if combat is not None and actor is not None:
            hits_left = _fact_int(combat.pending_hits.get(actor))
        elif combat is None and actor is not None:
            from src.core import space_cannon  # local: its stack pulls the window modules

            sc_pending = space_cannon.pending_hits(state)
            if sc_pending is not None and sc_pending.target == actor:
                hits_left = sc_pending.hits

    return WindowFacts(
        actor=actor,
        target=target,
        attacker=attacker,
        defender=defender,
        system=system,
        planet=planet,
        units=units,
        hits=hits,
        hits_by=hits_by,
        hits_left=hits_left,
        card=card,
        kind=kind,
    )


def window_key(state: GameState, window: OpenWindow) -> str:
    """Klucz okna pauzy: runda gry + zdarzenie + kontekst (bez szczegółów pojedynczego statku)."""
    point = (window.event, window.moment)
    if point in _GROUPED_ROUND_START or (
        point == _UNIT_ABILITY_WHEN and window.ctx.get("ability") == "afb"
    ):
        # ONE pause for the whole grouped start (T-0312): the members differ in subject
        # (attacker vs the AFB side) and in ``kind`` (space vs afb), so the key names only
        # the combat itself - the grouped windows stay one pause while any of them is open.
        # Ambuscade's AFB branch (T-0401) is the same moment and shares this key.
        data = _combat_key_data(state, window, include_kind=False)
        return f"{state.round_number}|combat.round_start|{data}"
    if point == (_E.INVASION, _M.START) or (
        point == _UNIT_ABILITY_WHEN
        and window.ctx.get("ability") == "bombardment"
        and state.active_combat is None
    ):
        # ONE pause at the start of an invasion (T-0401): Ambuscade's Bombardment branch is
        # before the same first roll. In a ground combat (Harrow) the moment keeps its own key.
        data = json.dumps(
            {"player": window.ctx.get("player"), "position": window.ctx.get("position")},
            sort_keys=True, default=str,
        )
        return f"{state.round_number}|invasion.start|{data}"
    if point in _GROUPED_ROLL_AFTER or (
        point == (_E.HITS_ASSIGNED, _M.BEFORE) and "attacker" in window.ctx
    ):
        # ONE pause after a combat roll, not one per side (T-0348 finding 1): the per-side
        # ``player`` of the provider windows is not part of the key. The Thundarian's
        # ``combat.step/after`` moment and a combat's ``hits_assigned/before`` windows are
        # the same moment (T-0400) and share the key, so the moment pauses once.
        data = _combat_key_data(state, window, include_kind=True)
        return f"{state.round_number}|combat.roll_after|{data}"
    if point == (_E.HITS_ASSIGNED, _M.BEFORE):
        # Outside a combat (Space Cannon Offense/Defense): one key per shot - the roller
        # and the planet do not multiply the pause, the target and kind keep shots apart.
        ctx = {
            k: window.ctx.get(k)
            for k in ("position", "kind", "target", "ability")
        }
        data = json.dumps(ctx, sort_keys=True, default=str)
        return f"{state.round_number}|hits.before|{data}"
    if point in _GROUPED_DONE:
        # ONE pause at the end of a won combat (T-0348 finding 3), per planet like the roll.
        data = _combat_key_data(state, window, include_kind=True)
        return f"{state.round_number}|combat.done|{data}"
    ctx = {k: v for k, v in window.ctx.items() if k not in _KEY_IGNORED}
    if window.event is _E.UNIT_SUSTAIN_DAMAGE and state.active_combat is not None:
        # Every use is its own window: Direct Hit may answer each one (C_action_cards
        # direct-hit/1, 3), also the second "Sustain now" of the same round.
        uses = state.active_combat.sustain_seq.get(window.subject or "", 0)
        if uses:  # 0 = a pause of an older save keeps its key
            ctx["use"] = uses
    data = json.dumps(ctx, sort_keys=True, default=str)
    return f"{state.round_number}|{window.event.value}|{window.moment.value}|{data}"


def _pause_label(window: OpenWindow) -> str:
    """Banner label of a pause point; the grouped round-1 start reads "Start of combat"
    (T-0348 - combat AND round start share the window there), later rounds keep theirs."""
    point = (window.event, window.moment)
    if (
        point in _GROUPED_ROUND_START
        or (point == _UNIT_ABILITY_WHEN and window.ctx.get("ability") == "afb")
    ) and window.ctx.get("round") == 1:
        return "Start of combat"
    if point == (_E.HITS_ASSIGNED, _M.BEFORE) and "attacker" in window.ctx:
        return "After the combat roll"  # the grouped combat moment (T-0400)
    if point == (_E.UNIT_ABILITY_USED, _M.AFTER) and window.ctx.get(LUCKY_ROLL):
        return "After the Space Cannon Defense roll"
    return _PAUSE_LABELS.get(point, timing_view.label(window.event, window.moment, window.ctx))


def _family_relation_subjects(
    state: GameState,
    registry: StaticDataRegistry,
    window: OpenWindow,
    points_tuple: tuple[Point, ...],
) -> tuple[dict[str, set[str | None]], set[Point]]:
    """Live relations of a pause's whole window family, per relation with its subjects.

    Returns the relations together with the grouped points that actually have an open
    window in the family (T-0401): eligibility notes (faction-note owners, reacting
    notes) count only those present points, never a grouped point with no live window -
    e.g. Ambuscade's WHEN point must not prompt note holders at a combat start with no
    AFB roll, nor at an invasion start whose Bombardment already resolved.

    The family is every public window of the grouped points that shares this pause's key
    (the combat groups - both roll sides, the DONE points) or, for the WHEN/AFTER pairs
    (agenda, Sustain Damage), the same event with the same context. Testing each card
    against ITS window gives the kind filter of ``timing_view.live_relation_subjects``
    (a ground-only Fire Team does not open a space-combat pause, T-0348) and the right
    subject per relation (Salvage's "you" is the winner, not the attacker of the
    end-of-combat window).

    A grouped point with NO open window contributes nothing (T-0348 attempt 2): attributing
    its point-level live relations to this window's subject opened a spurious grouped DONE
    pause - e.g. a ground combat (or a drawn space combat) has no ``COMBAT_WON/AFTER``
    window, so a Salvage in the deck must not prompt the attacker (43.4 pt 5)."""
    key = window_key(state, window)
    family = [
        w
        for w in reaction_cards.open_windows(state)
        if w.public
        and (w.event, w.moment) in points_tuple
        and (window_key(state, w) == key or (w.event == window.event and w.ctx == window.ctx))
    ]
    if all((w.event, w.moment) != (window.event, window.moment) for w in family):
        family.append(window)
    found: dict[str, set[str | None]] = {}
    for fam_window in family:
        for relation, subjects in timing_view.live_relation_subjects(
            state, registry, fam_window
        ).items():
            found.setdefault(relation, set()).update(subjects)
    return found, {(w.event, w.moment) for w in family}


def eligible_players(
    state: GameState, registry: StaticDataRegistry, window: OpenWindow
) -> list[str]:
    """Kto może odpowiedzieć w pauzie (z informacji jawnej; pusto = pauza niepotrzebna).

    Hook functions and input builders DO run under this question (``playability`` -> the
    dry run ``component_action.play_component_action(run_effect=False)`` ->
    ``actions_allowed`` -> ``modify``, plus window checks and offer inputs), so the rule
    for everything under it is: nothing may WRITE to ``state`` - hooks are pure
    ``(state, player, ctx) -> value``, input builders only describe choices, window
    checks only report a block reason, and the dry run clones first.
    """
    from src.core.card_hold import _seating

    points_tuple = PAUSE_POINTS.get((window.event, window.moment), ())
    relation_subjects, points = _family_relation_subjects(state, registry, window, points_tuple)
    relations = set(relation_subjects)
    # Komponent frakcji z oknem użycia (Quash) - jawny, więc też otwiera pauzę (RULES.md 62.9).
    users = set(reaction_window.window_component_users(state, registry, _seating(state)))
    # Notka frakcji reagująca w tym oknie (Gift of Prescience): każdy inny gracz z notką w ręce.
    from src.core import promissory_play  # lokalnie: promissory_play importuje moduły okien

    # Only grouped points with a live family window count (see _family_relation_subjects).
    owners = promissory_play.faction_note_owners(state, registry, points)
    if owners:
        users |= {
            pid for pid, p in state.players.items()
            if p.private.promissory_notes and any(o != pid for o in owners)
        }
    if not relations:
        return [pid for pid in _seating(state) if pid in users]
    # A promissory note that reacts here (Trade Agreement): holders of any note are prompted too
    # (how many notes a player holds is public).
    notes = _notes_react(state, registry, points)
    candidates = {
        pid
        for pid in state.players
        if ANY in relations
        or (SELF in relations and pid in relation_subjects.get(SELF, set()))
        or (
            OTHER in relations
            and any(pid != subject for subject in relation_subjects.get(OTHER, set()))
        )
    }
    from src.core import card_draw  # local: card_draw pulls the trigger stack

    return [
        pid for pid in _seating(state)
        if (
            pid in candidates
            and (
                state.players[pid].private.action_cards
                # Attempt 4/fix 9: Salvage Yard contents are PUBLIC - a yard card that could
                # react counts for eligibility exactly like a hand card (count only).
                or card_draw.salvage_yard_cards(state, pid)
                or (notes and state.players[pid].private.promissory_notes)
            )
        )
        or pid in users
    ]


def _notes_react(state: GameState, registry: StaticDataRegistry, points: set[Point]) -> bool:
    """Some promissory note in a hand reacts at ``points``: generic notes everywhere
    (Trade Agreement), faction notes ONLY at the turn start (T-0398 attempt 2 - the
    reviewer's restriction: at other pause points faction notes keep counting through
    their owner branch in :func:`eligible_players`, e.g. Gift of Prescience never prompts
    the Naalu player, RULES.md 54.10).

    At the turn start a faction note's holder may be the note's own faction player (a
    Creuss player keeping their IFF), whom the owner branch deliberately excludes -
    without this branch that holder was never asked, so the pause could not cover their
    note. Note counts are public, so prompting every note holder leaks nothing (43.4). A
    faction note counts only while its faction player is in the game (the public proof
    the note can react at all - no Naalu, no Gift pause)."""
    from src.core import promissory_play  # lokalnie: promissory_play importuje moduły okien

    for player in state.players.values():
        for note_id in player.private.promissory_notes:
            try:
                template, owner = promissory_play.resolve(state, registry, note_id)
            except (KeyError, ValueError):
                continue
            if not promissory_play.is_implemented(template):
                continue
            if not (points & set(promissory_play.reaction_points(registry, template))):
                continue
            if promissory_play.note_def(registry, template).faction and (
                owner is None or (_E.TURN, _M.START) not in points
            ):
                continue
            return True
    return False


def window_live(state: GameState, window: OpenWindow) -> bool:
    """A "when" window that exists only at the moment of its event (Trade Agreement): live until
    the engine decided its pause (``sync``) and, if one opened, while that pause lasts."""
    key = window_key(state, window)
    pause = state.reaction_pause
    return key not in state.reaction_pause_seen or (pause is not None and pause.key == key)


def _ambuscade_pax_blocked(
    state: GameState, registry: StaticDataRegistry, window: OpenWindow
) -> bool:
    """PAX Ambuscade cannot react when the roll is made against units controlled by the
    Argent player (``promissory_pax.ambuscade_pax_blocked`` - the one public helper the
    note condition shares). When public data proves that, the WHEN window opens no pause
    of its own (43.4 pt 5). Inside the grouped AFB pause the grouped windows still stand,
    so other reactors are unaffected."""
    if registry.content_set != variants.PAX or window.subject is None:
        return False
    from src.core.hooks import promissory_pax  # local: its stack pulls the window modules

    return promissory_pax.ambuscade_pax_blocked(state, registry, window.subject)


def _key_windows(
    state: GameState, registry: StaticDataRegistry | None = None
) -> list[OpenWindow]:
    # ``registry`` may be omitted by window-liveness checks (``queued_plays``): fall back
    # to the bound registry, the same catalog the providers were built against.
    if registry is None:
        from src.core import rules_hooks  # local: rules_hooks pulls the hook stack

        registry = rules_hooks.bound_registry()
    windows: list[OpenWindow] = []
    for w in reaction_cards.open_windows(state):
        if not w.public or (w.event, w.moment) not in PAUSE_POINTS:
            continue
        # Scramble Frequency pauses only its AFB branch (T-0312): the same point carries the
        # Bombardment and Space Cannon rolls, which this ticket does not pause. The PAX Lucky Shot
        # after-Space-Cannon-Defense-roll window (T-0652) has its own key and pauses.
        if (
            (w.event, w.moment) == (_E.UNIT_ABILITY_USED, _M.AFTER)
            and w.ctx.get("scramble") != KIND_AFB
            and not w.ctx.get(LUCKY_ROLL)
        ):
            continue
        # Research Agreement (T-0399) is the only reactor at this point; its own module
        # decides which researches it can answer (local import: it pulls the trigger stack).
        if (w.event, w.moment) == (_E.TECHNOLOGY_RESEARCH, _M.AFTER):
            from src.core.hooks.factions import jolnar

            if not jolnar.research_agreement_window_live(state, w, registry):
                continue
        # The EMPTY Space Cannon Offense step start window only (Emergency Repairs;
        # R_tactical_action notes/1, C_action_cards emergency-repairs/1). A busy step is held
        # by its pending SPACE_CANNON window (no new pause - existing flow unchanged). The
        # same point also carries Rout's announce-retreats window (ctx step="announce_retreats"),
        # which has its own combat queue.
        if (w.event, w.moment) == (_E.COMBAT_STEP, _M.START) and (
            w.ctx.get("step") != "space_cannon_offense" or state.pending_window is not None
        ):
            continue
        # The Thundarian's catalog moment (T-0400): only the roll_dice step, only while
        # the roll step is still open (public combat state).
        if (w.event, w.moment) == (_E.COMBAT_STEP, _M.AFTER):
            from src.core.hooks.factions import nomad

            if not nomad.roll_step_window_live(state, w):
                continue
        # Before hits are assigned (T-0400): inside a combat the grouped roll-after
        # window is canonical (same key), so hits windows there never open a second
        # pause; outside a combat the normal eligibility decides (live relations +
        # window-component users - no component-specific filter, attempt 2).
        if (w.event, w.moment) == (_E.HITS_ASSIGNED, _M.BEFORE) and "attacker" in w.ctx:
            continue
        # Ambuscade (T-0401): the PAX clause can prove nobody can react at this roll.
        if (w.event, w.moment) == _UNIT_ABILITY_WHEN and _ambuscade_pax_blocked(state, registry, w):
            continue
        windows.append(w)
    return windows


def sync(state: GameState, registry: StaticDataRegistry, now: float) -> None:
    """Po zatwierdzonym kroku: zamyka pauzę, której okno minęło, i otwiera nową (MUTUJE).

    Okno, które już miało pauzę (albo uznano, że nikt nie może zareagować), drugi raz jej nie
    dostaje (``reaction_pause_seen``).
    """
    windows = _key_windows(state, registry)
    # T-0906 attempt 2: a pending reopen marker whose window is no longer live (the resolved
    # play ended its own window, e.g. Skilled Retreat closing the combat) must not outlive
    # this settle - clear it instead of letting it floor some later, unrelated pause.
    pending = state.pending_window_reopen
    if pending is not None and all(window_key(state, w) != pending.key for w in windows):
        state.pending_window_reopen = None
    pause = state.reaction_pause
    if pause is not None:
        if any(window_key(state, w) == pause.key for w in windows):
            return
        reaction_window.record_pause_passed(
            state, label=pause.label,
            eligible=pause.eligible, played=pause.played,
        )
        reaction_window.record_window_result(
            state, kind="pause", label=pause.label,
            played_by=pause.played, window_key=pause.key,
        )
        state.reaction_pause = None  # okno minęło (np. Coup zakończył turę, Veto zmieniło agendę)
    for window in windows:
        key = window_key(state, window)
        if key in state.reaction_pause_seen:
            continue
        state.reaction_pause_seen = [*state.reaction_pause_seen, key][-_SEEN_LIMIT:]
        # T-0906: a play resolved in this window and its key was dropped for exactly this
        # reopening - consume the marker (it stamps the pause below and raises the close
        # moment's floor to 6 s; the public play it names already resolved publicly).
        reopen = state.pending_window_reopen
        if reopen is not None and reopen.key == key:
            state.pending_window_reopen = None
        else:
            reopen = None
        eligible = eligible_players(state, registry, window)
        if not eligible:
            continue
        category = reaction_prefs.category_of_event(window.event.value)
        involved = reaction_prefs.involved_players(
            state, eligible, subject=window.subject, ctx=window.ctx, category=category
        )
        strategy_card, played_by, strategy_ability, card_owner = _strategy_context(state, window)
        state.reaction_pause = ReactionPause(
            key=key,
            event=window.event.value,
            moment=window.moment.value,
            label=_pause_label(window),
            subject=window.subject,
            strategy_card=strategy_card,
            played_by=played_by,
            strategy_ability=strategy_ability,
            card_owner=card_owner,
            opened_at=float(now),
            eligible=eligible,
            involved=involved,
            facts=window_facts(state, window, registry),
            reopened=reopen is not None,
            reopened_after_player_id=reopen.player_id if reopen is not None else None,
            reopened_after_card_id=reopen.card_id if reopen is not None else None,
            reopened_after_kind=reopen.kind if reopen is not None else "",
        )
        # Auto-pass (54.11-54.12): no matching card, pass declarations, "only when involved" -
        # the pass list is private. A reopened pause (54.17/T-0906) does not auto-pass for a
        # human with a waiting play - that owner must decide Keep/Take back themselves.
        state.reaction_pause.passed = reaction_window.auto_passers(
            state, registry, eligible, category=category, involved=involved, window_key=key
        )
        reaction_window.start_clock(state, state.reaction_pause, key, reopened=reopen is not None)
        if reaction_window.settles_now(state, state.reaction_pause):
            reaction_window.record_pause_passed(
                state,
                label=state.reaction_pause.label,
                eligible=state.reaction_pause.eligible,
                played=state.reaction_pause.played,
            )
            # No window result here: the pause opened and settled inside this one
            # step - nobody ever saw it (T-0886 attempt 2).
            state.reaction_pause = None  # solo: nobody can react (54.11)
            continue  # a second unseen window in the same state may still pause
        return


def would_open(state: GameState, registry: StaticDataRegistry) -> bool:
    """Czy ``sync`` otworzyłby teraz pauzę (nowe kluczowe okno z uprawnionymi graczami)."""
    seen = set(state.reaction_pause_seen)
    return any(
        window_key(state, w) not in seen and eligible_players(state, registry, w)
        for w in _key_windows(state, registry)
    )


def would_pause_stay(state: GameState, registry: StaticDataRegistry) -> bool:
    """Whether ``sync`` would open a pause now that is still open when it returns.

    ``would_open`` is true whenever the window has eligible players, but with fewer than two
    human seats an all-auto-passed window closes immediately (RULES.md 54.11). Used by
    ``tactical.advance_skipping_empty``: an empty step is kept only when its start window really
    pauses, otherwise the step is skipped silently. Mirrors ``sync`` without mutating.
    """
    seen = set(state.reaction_pause_seen)
    for window in _key_windows(state, registry):
        key = window_key(state, window)
        if key in seen:
            continue
        seen.add(key)
        eligible = eligible_players(state, registry, window)
        if not eligible:
            continue
        if not reaction_window.unlimited(state):
            # Network: stays until its secret moment - unless nobody eligible could answer at
            # all (passive bots only), when ``sync`` closes it at once (54.11).
            if not reaction_window.only_passive_bots(state, eligible):
                return True
            continue
        category = reaction_prefs.category_of_event(window.event.value)
        involved = reaction_prefs.involved_players(
            state, eligible, subject=window.subject, ctx=window.ctx, category=category
        )
        passers = reaction_window.auto_passers(
            state, registry, eligible, category=category, involved=involved, window_key=key
        )
        if len(passers) < len(eligible):
            return True
    return False


def answer_pause(state: GameState, player_id: str) -> None:
    """Record ``player_id``'s own pass; close the pause if nobody is left (MUTATES).

    The ONE close logic shared by a manual pass (``pass_pause``) and a queued play
    (``queued_plays.mark_answered``, T-0353 attempt 4/fix 3) - queue == pass by
    construction. Unlike ``reaction_window.settle_answered`` it never settles an open
    Sabotage hold: it only closes THIS pause (record + drop).
    """
    pause = state.reaction_pause
    if pause is None:
        return
    reaction_window.answer(pause, player_id)
    if reaction_window.settles_now(state, pause):
        reaction_window.record_pause_passed(
            state,
            label=pause.label,
            eligible=pause.eligible,
            played=pause.played,
        )
        reaction_window.record_window_result(
            state, kind="pause", label=pause.label,
            played_by=pause.played, window_key=pause.key,
        )
        state.reaction_pause = None


def pass_pause(state: GameState, player_id: str) -> GameState:
    """An eligible player's own Pass (new state).

    Open also to a player the engine has passed for: an early close would otherwise tell the
    table that everybody held a card (54.11).

    Raises:
        ValueError: No pause, the player is not eligible or has already clicked Pass.
    """
    pause = state.reaction_pause
    if pause is None:
        raise ValueError("Nobody is waiting for reactions right now.")
    if player_id not in pause.eligible:
        raise ValueError(f"{player_id} is not asked to react in this window.")
    if player_id in pause.answered:
        raise ValueError(f"{player_id} has already passed.")
    new_state = state.clone()
    answer_pause(new_state, player_id)
    return new_state


def ask_for_time(state: GameState, player_id: str) -> GameState:
    """„More time” w pauzie (nowy stan; RULES.md 54.11).

    Raises:
        ValueError: Brak pauzy, gracz nieuprawniony albo już prosił.
    """
    if state.reaction_pause is None:
        raise ValueError("Nobody is waiting for reactions right now.")
    new_state = state.clone()
    assert new_state.reaction_pause is not None
    reaction_window.ask_for_time(new_state, new_state.reaction_pause, player_id)
    return new_state


def try_release(state: GameState, now: float) -> tuple[GameState, bool]:
    """Non-raising release attempt: a still-open pause is a normal outcome, not an error.

    Returns ``(state, False)`` unchanged while the pause has not expired yet (clients
    ask once per second, R54.11); ``(new_state, True)`` once it has.

    Raises:
        ValueError: Brak pauzy (asking when nobody is waiting stays an error).
    """
    pause = state.reaction_pause
    if pause is None:
        raise ValueError("Nobody is waiting for reactions right now.")
    if not reaction_window.expired(state, pause, now):
        return state, False
    new_state = state.clone()
    reaction_window.record_pause_passed(
        new_state, label=pause.label,
        eligible=pause.eligible, played=pause.played,
    )
    reaction_window.record_window_result(
        new_state, kind="pause", label=pause.label,
        played_by=pause.played, window_key=pause.key,
    )
    new_state.reaction_pause = None
    return new_state, True


def release(state: GameState, now: float) -> GameState:
    """Kończy pauzę po czasie (zegar serwera). Nowy stan.

    Raises:
        ValueError: Brak pauzy albo czas jeszcze nie minął.
    """
    new_state, released = try_release(state, now)
    if not released:
        raise ValueError("The reaction window is still open.")
    return new_state

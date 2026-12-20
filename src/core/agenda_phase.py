"""Faza agendy - głosowanie Rady Galaktycznej wg R_agenda_phase (RULES.md 51).

Czyste funkcje ``state -> state``. Zakres: SAMA FAZA i jej zasady. Efekty konkretnych agend to
hooki źródła ``agenda`` (``core/hooks/agendas_*.py``, RULES.md 51.6): rozstrzygana karta
(``agenda.resolving``) obowiązuje każdego gracza w zdarzeniu ``AGENDA_OUTCOME_RESOLVED``/DURING,
prawa w grze - przez punkty zaczepienia reguł bazowych. Riders rozstrzygają się PO efekcie (AFTER).

Przebieg fazy (R_agenda_phase):

1. First Agenda - ``reveal_agenda`` (mówca) → ``cast_vote`` / ``abstain`` (gracze po kolei,
   zaczynając od LEWEJ mówcy zegarowo; mówca ostatni) → wynik: największa liczba głosów,
   a przy remisie albo braku głosów wybiera MÓWCA (``decide_tie``, to nie jest głos).
2. Second Agenda - to samo (``continue_agenda`` po wyniku pierwszej).
3. Ready Planets - ``continue_agenda`` po drugiej agendzie odświeża planety wszystkich;
   potem mówca ogłasza ``Next phase`` (``finish_agenda`` → nowa runda).

Głosowanie: gracz wyczerpuje dowolną liczbę GOTOWYCH planet i wybiera JEDEN wynik;
liczba głosów = suma wpływów wyczerpanych planet (pełna wartość planety). Trade goods nie
dają głosów. Zero głosów = wstrzymanie się.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from src.core import (
    ability_notes,
    active_effects,
    agenda_riders,
    agenda_tally,
    card_amounts,
    card_draw,
    chronicle_log,
    economy,
    exhaust,
    law_tokens,
    messages,
    objective_events,
    objectives,
    payment,
    planet_stats,
    relic_planets,
    rules_hooks,
    secret_objectives,
    spend_scope,
    strategy_phase,
    timing,
    triggers,
    turn_flow,
    variants,
    wormhole_research,
)
from src.core.components import AgendaDef, ComponentCategory
from src.core.game_events import Duration, GameEvent, Moment
from src.core.game_state import (
    ActiveEffect,
    AgendaPhaseState,
    AgendaStep,
    AgendaVote,
    GameState,
    PendingRider,
    Phase,
)
from src.core.messages import UNKNOWN_PLAYER_MESSAGE
from src.core.planet_stats import influence_of, resources_of
from src.core.registry import StaticDataRegistry

# Liczba agend rozstrzyganych w jednej fazie agendy (R_agenda_phase, kroki 1-2).
AGENDAS_PER_PHASE = 2
# PAX Emergency Session (R67 §67.8, T-0126): the card is not an agenda. It waits in the common
# play area (one effect per copy) and grants one additional agenda after the phase's own
# agendas; several copies stack, one agenda each. A copy is discarded as soon as the additional
# agenda it granted has resolved (C_agendas/emergency-session/6, T-0416), and a copy whose
# agenda the Pax Magnifica "Against" skipped stays in the common play area for the NEXT agenda
# phase (Absol FAQ 8, R51 §51.11).
EMERGENCY_SESSION_KEY = "agenda:emergency_session"
EMERGENCY_SESSION_TYPE = "agenda phase"
# PAX Pax Magnifica, Bellum Gloriosum "Against": after its outcome the phase jumps to the Ready
# Planets step, so the remaining agendas (Emergency Session extras included) are not resolved.
SKIP_TO_READY_KEY = "agenda:skip_to_ready"
# Tarrock return-over-limit marker (T-0552): scheduled by the payout in ``_resolve`` when the
# drawn secret objective puts the player over the limit; the mandatory return offer is the
# hook registered for this effect source in ``hooks/planets_legendary`` (shared Search Warrant
# form). The key matches ``hooks.agendas_common.effect_key("tarrock", "return")`` so the shared
# apply step removes it by the same name.
TARROCK_RETURN_KEY = "agendas:tarrock:return"
# Maksymalna długość wyniku wpisywanego ręcznie (rodzaje wyników bez modelu - ``manual``).
_MANUAL_MAX = 80

# Rodzaje wyników wyliczane z ``target`` karty. Kolejność ma znaczenie (dłuższe prefiksy
# przed krótszymi). ``(prefiks, rodzaj, dokładne_dopasowanie)``.
_TARGET_KINDS: tuple[tuple[str, str, bool], ...] = (
    ("for/against", "for_against", False),
    ("elect player or against", "player_or_against", False),
    ("elect player who owns at least 2 technologies", "player_techs", False),
    ("elect player", "player", True),
    ("elect a player", "player", True),
    ("elect non-home planet other than mecatol rex", "planet_non_home_not_mecatol", True),
    ("elect non-home planet", "planet_non_home", True),
    ("elect planet trait", "planet_trait", True),
    ("elect planet", "planet", True),
    ("elect strategy card", "strategy_card", False),
    ("elect law", "law", False),
    ("elect scored secret objective", "secret_objective", False),
    ("elect public objective", "public_objective", False),
    # PAX Publicize Weapon Schematics (T-0123): a unit upgrade some player owns.
    ("elect owned non-faction unit upgrade technology", "owned_unit_upgrade", False),
    ("elect technology group", "tech_group", False),
    ("elect command token pool", "command_pool", False),
)

# Pauza przed rozstrzygnięciem wyniku (krok ``COUNTED``) - miejsce na karty reakcji grane PO
# głosach, a PRZED wynikiem (RULES.md 53.5.a, 43.4). User decision 2026-11-30: ``True`` - the
# pause is ALWAYS there (uniform rhythm), so it never says anything about anybody's hand.
# ``False`` = only when somebody holds any action card (a public fact).
PAUSE_BEFORE_RESOLUTION_ALWAYS = True

# Wartości wyborów bez własnych danych w assetach (grupy technologii i pule żetonów to
# nazwy z reguł, nie liczby). Cechy planet: R_planets.
_TECH_GROUPS = ("propulsion", "biotic", "cybernetic", "warfare")
_COMMAND_POOLS = ("tactic", "fleet", "strategy")
_PLANET_TRAITS = ("cultural", "hazardous", "industrial")

# Covert Legislation: mówca dobiera ukrytą agendę, gracze głosują nad JEJ wynikami (C_agendas).
COVERT_LEGISLATION = "covert"
COVERT_LEGISLATION_KEY = f"{ComponentCategory.AGENDA.value}:{COVERT_LEGISLATION}"

# PAX Absol's Political Secret (R51 §51.9): "When you cast votes: You may exhaust up to 3 of the
# <color> player's planets and cast votes as if you controlled the exhausted planets." Playing
# the note adds this marker effect (its real note key, ``promissory_play.effect_key``) for the
# holder; ``voting_planets`` lists the givers' planets on the holder's ballot and ``cast_vote``
# exhausts them as the givers' (M7, T-0124). The cap is read from the card text
# (``card_amounts.political_secret_planets``) - no number in Python.
PAX_POLITICAL_SECRET = f"{ComponentCategory.PROMISSORY_NOTE.value}:<color>_ps"


def covert_legislation_active(registry: StaticDataRegistry) -> bool:
    """Is the OFFICIAL Covert Legislation in play? A PAX replacement has its own branch."""
    return variants.official_active(registry, COVERT_LEGISLATION_KEY)
# Zwrot z tekstu kart „When this agenda is revealed, if there are no laws in play, discard this
# card and reveal another agenda" (Judicial Abolishment, Miscount Disclosed, New Constitution).
_NEEDS_LAWS_TEXT = "if there are no laws in play"
_REVEAL_ANOTHER_TEXT = "discard this card and reveal another"


# --- Klasyfikacja agendy ------------------------------------------------------------------



def note_reaction_played(state: GameState, window: Mapping[str, Any]) -> None:
    """Zagrano kartę w oknie ``window``: „after an agenda is revealed” zamyka okno „when revealed”
    (wszystkie „when” przed „after”, R_abilities; ruling Veto: przed oknem riderów). MUTUJE."""
    agenda = state.agenda
    if (
        agenda is not None
        and window.get("event") == GameEvent.AGENDA_REVEALED.value
        and window.get("moment") == Moment.AFTER.value
    ):
        agenda.after_reveal_played = agenda.agenda_id

def agenda_def(registry: StaticDataRegistry, agenda_id: str) -> AgendaDef | None:
    """Definicja karty agendy z Katalogu_Komponentów (``None`` dla nieznanego id)."""
    definition = registry.catalog.get(ComponentCategory.AGENDA, agenda_id)
    return definition if isinstance(definition, AgendaDef) else None


def effective_card(agenda: AgendaPhaseState) -> str | None:
    """Karta, której wyniki i efekt się rozstrzyga (ukryta przy Covert Legislation)."""
    return agenda.covert_card or agenda.agenda_id


def emergency_session(registry: StaticDataRegistry, agenda_id: str | None) -> bool:
    """Is this card an Emergency Session (PAX, T-0126)?

    An Emergency Session is a card of the agenda deck whose printed type is "Agenda Phase": it
    is not an agenda (nobody votes on it); it is placed in the common play area and grants one
    additional agenda after the phase's own agendas. Only a PAX registry holds such cards.
    """
    if not agenda_id:
        return False
    definition = agenda_def(registry, agenda_id)
    return (
        definition is not None
        and (definition.type or "").strip().lower() == EMERGENCY_SESSION_TYPE
    )


def agendas_this_phase(state: GameState) -> int:
    """How many agendas this phase resolves: the two base ones plus one per Emergency Session.

    A copy kept from the previous phase (its agenda was skipped there) counts too. An Executive
    Order agenda is one card outside the agenda phase, so there the answer is 1: copies waiting in
    the common play area say nothing about that action.
    """
    if is_executive(state):
        return 1
    extra = sum(1 for e in state.active_effects if e.key == EMERGENCY_SESSION_KEY)
    if state.agenda is None:
        return AGENDAS_PER_PHASE + extra
    if state.agenda.step is AgendaStep.COMPLETE:
        # The phase resolved exactly ``agenda_number`` agendas. Copies still in play at
        # COMPLETE are Pax Magnifica "Against" leftovers kept for the NEXT phase - they are
        # not part of this phase's total (T-0416 attempt 2).
        return state.agenda.agenda_number
    # A copy whose extra agenda already resolved has left play (T-0416), so it no longer
    # shows up in ``extra``; the phase total must still count it until the phase ends. The
    # extras already resolved are the agenda slots past the phase's own two that are done:
    # while a slot is open (REVEAL/VOTE/.../RESOLVED) that is ``number - 3`` (slot 3 open =
    # none resolved yet).
    resolved_extra = max(0, state.agenda.agenda_number - AGENDAS_PER_PHASE - 1)
    return AGENDAS_PER_PHASE + extra + resolved_extra


def skip_to_ready_planets(state: GameState) -> None:
    """Mark the phase to go straight to the Ready Planets step (MUTATES; PAX card effect).

    Pax Magnifica, Bellum Gloriosum "Against" (R51 §51.11): after the outcome resolves the
    speaker readies planets instead of revealing the remaining agendas.
    """
    active_effects.add_effect(state, SKIP_TO_READY_KEY, Duration.PHASE, data={})


def _skips_to_ready(state: GameState) -> bool:
    return any(e.key == SKIP_TO_READY_KEY for e in state.active_effects)


def _place_emergency_session(work: GameState, card: str) -> None:
    """The revealed Emergency Session goes to the common play area (phase-long marker, MUTATES).

    The copy leaves play again (discarded) as soon as the additional agenda it grants has
    resolved (C_agendas/emergency-session/6).
    """
    active_effects.add_effect(
        work, EMERGENCY_SESSION_KEY, Duration.PHASE, data={"card": card, "granted": False}
    )
    assert work.agenda is not None
    work.agenda.history.append(
        {"number": work.agenda.agenda_number, "agenda": card, "emergency": True}
    )
    ability_notes.note(
        work,
        agenda_speaker(work) or work.active_player_id or "",
        f"agendas:{card}",
        "places Emergency Session in the common play area (1 additional agenda this phase)",
    )


def _discard_spent_emergency_session(work: GameState) -> None:
    """One copy's additional agenda just resolved: discard that copy at once (MUTATES).

    One copy grants exactly one agenda, so the oldest copy without ``granted`` is the one whose
    agenda resolved (C_agendas/emergency-session/6, T-0416). The discard goes through the same
    central helper as the phase-end discard in ``_end_emergency_sessions``.
    """
    for effect in list(work.active_effects):
        if effect.key == EMERGENCY_SESSION_KEY and not effect.data.get("granted"):
            card = str(effect.data.get("card") or "")
            active_effects.remove_effect(work, effect.id)
            if card:
                card_draw.discard_agenda(work, card)
                if work.agenda is not None:
                    work.agenda.history.append(
                        {"number": work.agenda.agenda_number, "agenda": card, "discarded": True}
                    )
            return


def _end_emergency_sessions(work: GameState, *, keep_skipped: bool) -> None:
    """Ends the Emergency Sessions left at the phase end: "Then discard this card" (MUTATES).

    A copy whose extra agenda resolved was already discarded at that moment
    (``_discard_spent_emergency_session``); what is left here is a copy whose ``granted`` flag a
    legacy/hand-built state left on, or one whose agenda never resolved. ``keep_skipped`` (the
    Pax Magnifica "Against" jumped straight to Ready Planets) leaves copies whose agenda never
    resolved in the common play area: they grant their agenda in the NEXT agenda phase (Absol
    FAQ 8), so they outlive the phase as a ``while in play`` effect and that phase discards
    them once it ran it.
    """
    held = [e for e in work.active_effects if e.key == EMERGENCY_SESSION_KEY]
    gone: list[ActiveEffect] = []
    for effect in held:
        if effect.data.get("granted") or not keep_skipped:
            gone.append(effect)
        else:
            active_effects.amend(work, effect.id, scope=Duration.WHILE_IN_PLAY)
    for effect in gone:
        active_effects.remove_effect(work, effect.id)
    if work.agenda is None:
        return
    for effect in gone:
        card = str(effect.data.get("card") or "")
        if not card:
            continue
        card_draw.discard_agenda(work, card)
        work.agenda.history.append(
            {"number": work.agenda.agenda_number, "agenda": card, "discarded": True}
        )


def _emergency_session_drawn(work: GameState, card: str) -> None:
    """An Emergency Session was drawn (MUTATES): it is not an agenda, nobody votes on it.

    In the agenda phase it goes to the common play area and the speaker reveals the next card
    for the same slot; an Executive Order draw grants nothing there and discards it on the spot
    (R51 §51.11, T-0126).
    """
    if is_executive(work):
        card_draw.discard_agenda(work, card)
        assert work.agenda is not None
        work.agenda.history.append(
            {"number": work.agenda.agenda_number, "agenda": card, "discarded": True}
        )
        return
    _place_emergency_session(work, card)


def _card_text(definition: AgendaDef) -> str:
    texts = [definition.target or "", *(str(v) for v in (definition.texts or {}).values())]
    return " ".join(texts).lower()


def discarded_on_reveal(
    state: GameState, registry: StaticDataRegistry, definition: AgendaDef | None
) -> bool:
    """„When this agenda is revealed, if there are no <X>, discard this card and reveal another".

    Judicial Abolishment / Miscount Disclosed / New Constitution (brak praw w grze) i Classified
    Document Leaks (brak zdobytych tajnych celów) - warunek z tekstu karty: brak praw albo brak
    kandydatów do wyboru.
    """
    if definition is None:
        return False
    text = _card_text(definition)
    if _REVEAL_ANOTHER_TEXT not in text:
        return False
    if _NEEDS_LAWS_TEXT in text and not state.decks.agenda_laws:
        return True
    kind = classify_target(definition.target)
    return kind != "manual" and not candidate_outcomes(state, registry, kind)


def classify_target(target: str | None) -> str:
    """Rodzaj wyniku agendy z pola ``target`` (``for_against``, ``player``, ``planet``…).

    Dopiski w nawiasie (warunki i skutki) są pomijane. Rodzaje bez modelu zwracają
    ``manual`` - wynik wpisuje wtedy operator, a silnik tylko liczy głosy.
    """
    head = (target or "").split("(")[0].strip().lower()
    for prefix, kind, exact in _TARGET_KINDS:
        if (head == prefix) if exact else head.startswith(prefix):
            return kind
    return "manual"


def _home_planets(state: GameState, registry: StaticDataRegistry) -> set[str]:
    homes: set[str] = set()
    for player in state.players.values():
        faction = registry.factions.get(player.faction) if player.faction else None
        if faction is not None:
            homes.update(faction.home_planets)
    return homes


def is_mecatol(registry: StaticDataRegistry, planet_id: str) -> bool:
    definition = registry.planets.get(planet_id)
    return definition is not None and definition.name.strip().lower() == "mecatol rex"


def _owned_unit_upgrades(state: GameState, registry: StaticDataRegistry) -> list[str]:
    """Unit upgrade technologies some player owns (PAX Publicize Weapon Schematics, T-0123).

    A unit upgrade is a technology a registry unit points at with ``required_tech_id``; the card
    elects a non-faction one, so factional upgrades (Prototype War Sun II) never appear.
    """
    upgrade_ids = {
        u.required_tech_id for u in registry.units.values() if u.required_tech_id
    }
    owned = {tech for player in state.players.values() for tech in player.technologies}
    return sorted(
        tech_id
        for tech_id in owned & upgrade_ids
        if (definition := registry.technologies.get(tech_id)) is not None
        and not definition.faction
    )


def candidate_outcomes(state: GameState, registry: StaticDataRegistry, kind: str) -> list[str]:
    """Dopuszczalne wyniki głosowania dla rodzaju ``kind`` (stan w chwili ujawnienia)."""
    seats = list(strategy_phase.speaker_order(state))
    if kind == "for_against":
        return ["for", "against"]
    if kind == "player":
        return seats
    if kind == "player_or_against":
        return [*seats, "against"]
    if kind == "player_techs":
        return [p for p in seats if len(state.players[p].technologies) >= 2]
    if kind in ("planet", "planet_non_home", "planet_non_home_not_mecatol"):
        owned = objectives.planet_owners(state)
        homes = _home_planets(state, registry) if "non_home" in kind else set()
        return sorted(
            planet
            for planet in owned
            # R_space_stations notes/9 + R_agenda_phase 10.2: a station's influence votes, but
            # a station is not a planet and can never be the elected planet.
            if not planet_stats.is_space_station(registry, planet)
            and planet not in homes
            and not (kind.endswith("not_mecatol") and is_mecatol(registry, planet))
        )
    if kind == "planet_trait":
        return list(_PLANET_TRAITS)
    if kind == "strategy_card":
        return [str(n) for n in strategy_phase.available_initiatives(registry)]
    if kind == "law":
        return sorted(state.decks.agenda_laws)
    if kind == "secret_objective":
        return sorted({s for p in state.players.values() for s in p.scored_secrets})
    if kind == "public_objective":
        return list(state.objectives.revealed)
    if kind == "owned_unit_upgrade":
        return _owned_unit_upgrades(state, registry)
    if kind == "tech_group":
        return list(_TECH_GROUPS)
    if kind == "command_pool":
        return list(_COMMAND_POOLS)
    return []  # manual


# --- Dostęp / walidacja -------------------------------------------------------------------


def agenda_speaker(state: GameState) -> str | None:
    """Who acts as the speaker for the agenda being voted on: the Executive Order player outside
    the agenda phase (RULES.md 62.25), otherwise the speaker. The ONE place agenda rules read it."""
    agenda = state.agenda
    if agenda is not None and agenda.executive is not None:
        return agenda.executive
    return state.speaker_id


def executive_player(state: GameState) -> str | None:
    """The Executive Order player of the agenda being voted on (``None`` in the agenda phase)."""
    return state.agenda.executive if state.agenda is not None else None


def trade_goods_as_votes(state: GameState, player_id: str) -> int:
    """How many trade goods ``player_id`` may spend as votes now: Executive Order lets its player
    spend trade goods on its agenda as if they were votes (RULES.md 62.25); otherwise 0."""
    if executive_player(state) != player_id:
        return 0
    return economy.spendable_trade_goods(state, player_id)


def commodities_as_votes(state: GameState, player_id: str) -> int:
    """Commodities the Executive Order player may add to those votes by opting in."""
    if executive_player(state) != player_id:
        return 0
    return economy.lendable_commodities(state, player_id)


def is_executive(state: GameState) -> bool:
    """Whether the agenda being voted on is an Executive Order agenda (action phase)."""
    return state.agenda is not None and state.agenda.executive is not None


def voting_open(state: GameState) -> bool:
    """Whether an agenda can be revealed / voted on now: the initialised agenda phase or an
    Executive Order agenda in the action phase (RULES.md 62.25)."""
    return state.agenda is not None and (state.phase is Phase.AGENDA or is_executive(state))


def _require_agenda(state: GameState, *steps: AgendaStep) -> AgendaPhaseState:
    """Waliduje: gra trwa, faza AGENDA, stan zainicjowany i bieżący krok ∈ ``steps``."""
    if state.winner_id is not None:
        raise ValueError("The game has ended.")
    if not voting_open(state):
        if state.phase is not Phase.AGENDA:
            raise ValueError("This action is only available in the agenda phase.")
        raise ValueError("The agenda phase has not been initialised.")
    assert state.agenda is not None
    if state.agenda.step not in steps:
        wanted = "/".join(s.value for s in steps)
        raise ValueError(
            f"Wrong agenda step (now: {state.agenda.step.value}, expected: {wanted})."
        )
    return state.agenda


def _require_votable(state: GameState, player_id: str) -> None:
    """Waliduje, że agendę da się rozstrzygnąć i to kolej ``player_id`` na głos."""
    assert state.agenda is not None
    if state.agenda.unresolvable:
        raise ValueError("This agenda has no valid outcome - the speaker must discard it.")
    current = current_voter(state)
    if player_id != current:
        if current is None:
            raise ValueError("You cannot vote now.")
        voter = messages.player_name(state, rules_hooks.bound_registry(), current)
        raise ValueError(f"You cannot vote now. It is {voter}'s turn to vote.")
    require_no_agenda_decisions(state)


def require_no_agenda_decisions(state: GameState) -> None:
    """Głosowanie czeka, aż gracze rozstrzygną decyzje z kart agendy (np. Committee Formation)."""
    waiting = [o for o in state.pending_offers if o.event.startswith("agenda.")]
    if waiting:
        who = messages.player_name(
            state, rules_hooks.bound_registry(), waiting[0].player_id
        )
        raise ValueError(f"Waiting for {who} to decide on {waiting[0].label} first.")


def required_outcomes(state: GameState, player_id: str) -> frozenset[str]:
    """Outcomes the player MUST vote for (hook FORBID ``agenda.required_outcome`` - Genetic
    Recombination, RULES.md 62.23); empty = free vote."""
    agenda = state.agenda
    return rules_hooks.forbidden(
        rules_hooks.POINT_AGENDA_REQUIRED_OUTCOME, state, player_id,
        {"agenda": agenda.agenda_id if agenda is not None else ""},
    )


def single_vote(state: GameState, player_id: str) -> bool:
    """Representative Government: 1 głos bez wyczerpywania planet i bez dodatkowych głosów.

    Only in the agenda phase: during Executive Order players exhaust planets (F_keleres
    executive-order 5)."""
    if is_executive(state):
        return False
    return rules_hooks.permits(rules_hooks.POINT_AGENDA_SINGLE_VOTE, state, player_id)


def _require_speaker(state: GameState, player_id: str) -> None:
    speaker = agenda_speaker(state)
    if player_id != speaker:
        raise ValueError(f"Only the speaker can do this (speaker: {speaker}).")


def vote_order(state: GameState) -> list[str]:
    """Kolejność głosowania: od gracza po LEWEJ mówcy zegarowo, mówca OSTATNI (R_agenda_phase).

    Executive Order: the Keleres player is the speaker (votes last) and the Argent does not vote
    first (F_keleres executive-order 10)."""
    order = strategy_phase.speaker_order(state)  # mówca pierwszy, zegarowo
    speaker = agenda_speaker(state)
    if speaker in order:
        cut = order.index(speaker)
        order = [*order[cut:], *order[:cut]]
    base = [*order[1:], *order[:1]] if order else []
    if is_executive(state):
        return base
    # Zeal (F_argent): gracz z hookiem głosuje zawsze pierwszy, także jako mówca; pozostali w
    # zwykłej kolejności (pomijając go).
    first = [p for p in base if rules_hooks.permits(rules_hooks.POINT_AGENDA_VOTE_FIRST, state, p)]
    return [*first, *(p for p in base if p not in first)]


def current_voter(state: GameState) -> str | None:
    """Gracz, który teraz głosuje (pierwszy z kolejki bez głosu/wstrzymania/blokady)."""
    agenda = state.agenda
    if agenda is None or agenda.step is not AgendaStep.VOTE:
        return None
    for pid in agenda.vote_order:
        if pid in agenda.votes or pid in agenda.abstained or pid in agenda.blocked:
            continue
        return pid
    return None


def _point_to_voter(state: GameState) -> None:
    """Aktywny gracz = kto teraz głosuje; poza głosowaniem = mówca (zasada 31.4).

    Executive Order is voted on during the Keleres' turn: they stay the active player."""
    if is_executive(state):
        state.active_player_id = agenda_speaker(state)
        return
    voter = current_voter(state)
    state.active_player_id = voter or agenda_speaker(state) or state.active_player_id


# --- Głosy ---------------------------------------------------------------------------------


def extra_votes(
    state: GameState, registry: StaticDataRegistry, player_id: str, base_votes: int = 0
) -> int:
    """Dodatkowe głosy z efektów gry - hook MODIFY ``agenda.vote_modifier`` (RULES.md 43).

    ``base_votes`` = głosy z planet i kart, zanim doliczy się efekty (ctx hooka). Efekt
    „cast N additional votes" bez zwykłych głosów nie działa (F_hacan: Gila przy 0 głosach).
    Representative Government (PAX): "Players cannot cast additional votes from other sources" -
    no modifier applies at all.
    """
    if votes_by_planet_count(state, player_id):
        return 0
    agenda_id = state.agenda.agenda_id if state.agenda is not None else None
    return rules_hooks.modify(
        rules_hooks.POINT_AGENDA_VOTE_MODIFIER,
        state,
        player_id,
        0,
        {"agenda_id": agenda_id, "base_votes": base_votes},
    )


# PAX Representative Government (T-0125): votes = number of planets exhausted (Mecatol Rex one
# more), never influence and never an additional-vote source.
def votes_by_planet_count(state: GameState, player_id: str) -> bool:
    """Does the player vote by the number of planets (PAX Representative Government "For")?"""
    if is_executive(state):
        return False  # Executive Order: its player spends resources as votes (RULES.md 62.25)
    return rules_hooks.permits(rules_hooks.POINT_AGENDA_PLANET_COUNT_VOTES, state, player_id)


def no_additional_votes(state: GameState, player_id: str) -> bool:
    """Representative Government ("For"): players cannot cast additional votes at all.

    The law's printed text (`assets/data/agendas/pok.json`, R51 51.6) overrides every card that
    would cast additional votes, so the SAME check must gate both playability and the effect:
    a card that cannot add a vote is not playable (`R_agenda_phase` 14). The PAX law instead
    makes players vote by planet count (`agenda_phase.votes_by_planet_count`), which likewise
    forbids additional votes.
    """
    return single_vote(state, player_id) or votes_by_planet_count(state, player_id)


# The part of that spend paid with commodities (RULES.md 62.25) - refunded as commodities.
VOTE_REFUND_COMMODITIES = "refund_commodities_on_abstain"
VOTE_REFUND_KEY = "refund_trade_goods_on_abstain"  # data efektu: TG zwracane przy wstrzymaniu


def _refund_vote_effects(state: GameState, player_id: str) -> None:
    """Wstrzymanie się: efekty „wydaj TG -> dodatkowe głosy" przepadają, TG wracają.

    Efekt zapisuje w ``data[VOTE_REFUND_KEY]`` wydane TG (F_hacan: gracz, który się wstrzymał,
    nie oddaje dodatkowych głosów - więc nie mógł też za nie zapłacić).
    """
    for effect in list(active_effects.effects_for(state, player_id)):
        spent = int(effect.data.get(VOTE_REFUND_KEY, 0) or 0)
        if spent <= 0:
            continue
        economy.refund_spent(
            state, player_id, spent, spent=spent,
            commodities=int(effect.data.get(VOTE_REFUND_COMMODITIES, 0) or 0),
        )
        active_effects.remove_effect(state, effect.id)


PREDICTIVE_INTELLIGENCE = "pi"  # alias z technologies/pok.json
PREDICTIVE_INTELLIGENCE_KEY = (
    f"{ComponentCategory.TECHNOLOGY.value}:{PREDICTIVE_INTELLIGENCE}"
)
PREDICTIVE_VOTES = 3  # „you may cast 3 additional votes" (tekst karty oficjalnej)


def structure_count(
    state: GameState, registry: StaticDataRegistry, player_id: str
) -> int:
    """How many structures the player has on the game board (PAX Predictive Intelligence).

    Structures are read from the unit definitions (``is_structure``), so a Space Dock II / PDS
    variant counts like the base unit; a structure in space (Floating Factory) counts too.
    """
    from src.core import combat  # local: combat imports the technology hooks

    player = state.players.get(player_id)
    if player is None:
        return 0
    total = 0
    for system in state.systems.values():
        for by_type in system.space_units.get(player_id, {}).items():
            unit = combat.resolve_unit_variant(
                registry, player.faction, player.technologies, by_type[0],
                player.breakthrough_unlocked, player.breakthrough_flipped,
            )
            if unit is not None and unit.is_structure:
                total += by_type[1]
        for by_player in system.planet_units.values():
            for base_type, count in by_player.get(player_id, {}).items():
                unit = combat.resolve_unit_variant(
                    registry, player.faction, player.technologies, base_type,
                    player.breakthrough_unlocked, player.breakthrough_flipped,
                )
                if unit is not None and unit.is_structure:
                    total += count
    return total


def predictive_votes(
    state: GameState,
    registry: StaticDataRegistry,
    player_id: str,
) -> int:
    """Votes the card adds right now: 3 (official text) or 1 per structure (PAX text).

    0 = the card is not owned, not ready, or the PAX version has no structure to count.
    """
    if not predictive_ready(state, player_id, registry):
        return 0
    reg = registry if registry is not None else rules_hooks.bound_registry()
    if reg is not None and variants.official_active(reg, PREDICTIVE_INTELLIGENCE_KEY):
        return PREDICTIVE_VOTES
    return structure_count(state, registry, player_id) if registry is not None else 0


def predictive_ready(
    state: GameState,
    player_id: str,
    registry: StaticDataRegistry | None = None,
) -> bool:
    """Predictive Intelligence owned and ready (both abilities need a ready card).

    The official version gives +3 votes; the PAX version (R67 §67.8) casts 1 additional vote per
    structure on the game board and is exhausted when the votes are cast. A ``registry`` omitted
    falls back to the hooks' bound registry.
    """
    reg = registry if registry is not None else rules_hooks.bound_registry()
    player = state.players.get(player_id)
    if (
        player is None
        or PREDICTIVE_INTELLIGENCE not in player.technologies
        or PREDICTIVE_INTELLIGENCE in player.exhausted_technologies
    ):
        return False
    if reg is not None and not variants.official_active(reg, PREDICTIVE_INTELLIGENCE_KEY):
        # PAX: "1 additional vote for each of your structures" - no structure, no offer.
        return structure_count(state, reg, player_id) > 0
    return True


def predictive_exhausts_up_front(
    registry: StaticDataRegistry | None = None,
) -> bool:
    """Is the card exhausted WHEN the votes are cast (PAX) rather than on a losing outcome?

    The ballot UI labels the toggle from this flag: the official card says "exhausts if the outcome
    loses", the PAX card "exhausted now; readies if the outcome wins" (R67 §67.8, T-0111).
    """
    reg = registry if registry is not None else rules_hooks.bound_registry()
    return reg is not None and not variants.official_active(
        reg, PREDICTIVE_INTELLIGENCE_KEY
    )


def _planets_of(
    state: GameState, registry: StaticDataRegistry, player_id: str
) -> list[dict[str, Any]]:
    """Planety ``player_id`` dające głosy: ``{planet, influence, exhausted}`` (głosy > 0).

    ``influence`` = GŁOSY z planety: wpływ z danych po attachmentach (``planet_stats``) plus
    głosy za każdą wyczerpaną planetę (hook MODIFY ``agenda.votes_per_planet`` - Elder Qanoj: +1,
    także planeta z 0 wpływu, F_xxcha). Stacje kosmiczne, The Triad i Oceany (ruling Dane)
    wchodzą tu, gdy silnik trzyma je jako kontrolowane planety.
    """
    player = state.players.get(player_id)
    if player is None:
        return []
    exhausted = set(player.exhausted_planets)
    per_planet = max(
        0, rules_hooks.modify(rules_hooks.POINT_AGENDA_VOTES_PER_PLANET, state, player_id, 0)
    )
    result: list[dict[str, Any]] = []
    # Executive Order: its player spends resources as if they were votes (RULES.md 62.25).
    # PAX Archon's Gift: the planet's resource and influence values may be swapped when it is
    # exhausted - voting exhausts it, so the larger value counts (``payment.planet_swap``).
    as_resources = executive_player(state) == player_id or payment.planet_swap(state, player_id)
    # PAX Representative Government "For" (T-0125): every controlled planet votes 1 (Mecatol
    # Rex one more from the card text), no matter its influence - so 0-influence planets count.
    planet_count = votes_by_planet_count(state, player_id)
    mecatol_extra = (
        card_amounts.law_extra_votes(registry, "rep_govt") if planet_count else 0
    )
    for planet, owner in objectives.planet_owners(state).items():
        if owner != player_id:
            continue
        if planet_count:
            value = 1 + (mecatol_extra if is_mecatol(registry, planet) else 0)
        else:
            value = influence_of(state, registry, planet) + per_planet
            if as_resources:
                value = max(value, resources_of(state, registry, planet) + per_planet)
        if value > 0:
            result.append(
                {"planet": planet, "influence": value, "exhausted": planet in exhausted}
            )
    for card in player.ocean_cards:  # ocean cards vote like planets (R_agenda_phase)
        value = 1 if planet_count else influence_of(state, registry, card) + per_planet
        if not planet_count and as_resources:
            value = max(value, resources_of(state, registry, card) + per_planet)
        result.append({"planet": card, "influence": value, "exhausted": card in exhausted})
    for pseudo, value in relic_planets.values(state, registry, player_id).items():
        if value > 0:  # relikt działający jak planeta (The Triad) daje głosy
            relic = relic_planets.relic_of(pseudo)
            result.append(
                {
                    "planet": pseudo,
                    "influence": 1 if planet_count else value + per_planet,
                    "exhausted": relic in player.exhausted_relics,
                    # False = the Syncretone: votes only, no resource figure to show.
                    "spendable": relic_planets.spendable(registry, relic),
                }
            )
    return sorted(result, key=lambda r: (-int(r["influence"]), str(r["planet"])))


def pax_political_secret_givers(state: GameState, player_id: str) -> list[str]:
    """The <color> players whose planets ``player_id`` may use with Absol's Political Secret.

    One marker per note; several givers can be active in the same vote (one note from each).
    """
    givers: list[str] = []
    for effect in state.active_effects:
        if effect.key != PAX_POLITICAL_SECRET or effect.owner != player_id:
            continue
        giver = effect.data.get("giver")
        if giver in state.players and giver != player_id and giver not in givers:
            givers.append(str(giver))
    return givers


def pax_political_secret_giver(state: GameState, player_id: str) -> str | None:
    """The first <color> player whose planets ``player_id`` may use (single-note helper)."""
    givers = pax_political_secret_givers(state, player_id)
    return givers[0] if givers else None


def pax_political_secret_cap(registry: StaticDataRegistry) -> int:
    """How many planets of EACH giver Absol's Political Secret allows (read from the card)."""
    return card_amounts.political_secret_planets(
        registry, PAX_POLITICAL_SECRET.partition(":")[2]
    )


def _clear_pax_political_secret(state: GameState, player_id: str) -> None:
    """The notes' vote window is spent with the holder's vote/abstention (MUTATES ``state``)."""
    for effect in list(state.active_effects):
        if effect.key == PAX_POLITICAL_SECRET and effect.owner == player_id:
            active_effects.remove_effect(state, effect.id)


def voting_planets(
    state: GameState, registry: StaticDataRegistry, player_id: str
) -> list[dict[str, Any]]:
    """Planets that give ``player_id`` votes, plus the givers' planets under Absol's Political
    Secret (those rows carry ``owner``; the holder exhausts them as the giver's, R51 §51.9)."""
    result = _planets_of(state, registry, player_id)
    for giver in pax_political_secret_givers(state, player_id):
        result.extend(
            {**row, "owner": giver} for row in _planets_of(state, registry, giver)
        )
    return sorted(result, key=lambda r: (-int(r["influence"]), str(r["planet"])))


def totals(agenda: AgendaPhaseState) -> dict[str, int]:
    """Suma głosów per wynik (każdy dopuszczalny wynik ma wpis, także z zerem)."""
    result = {outcome: 0 for outcome in agenda.outcomes}
    for vote in agenda.votes.values():
        result[vote.outcome] = result.get(vote.outcome, 0) + vote.votes
    return result


@dataclass(frozen=True)
class VoteSources:
    """Every source of one player's ballot, computed once (``vote_sources``).

    ``cast_vote`` validates a ballot against it and ``votes_cast`` turns that ballot into votes;
    a reader that only asks "does this player have a vote at all" (``counted_voters``) uses the
    same pair, so there is ONE model of the base vote.
    """

    planets: dict[str, int]  # usable planet -> votes (own, or a Political Secret giver's)
    foreign: dict[str, str]  # planet -> the giver whose planet it is (Absol's Political Secret)
    trade_goods: int  # trade goods the player may spend as votes now
    commodities: int  # commodities a rule lets join those votes (opt-in, RULES.md 62.25)
    lone_vote: bool  # Representative Government: exactly 1 vote, no planets
    planet_count: bool  # Representative Government: votes = exhausted planets (+1 Mecatol)


def vote_sources(state: GameState, registry: StaticDataRegistry, player_id: str) -> VoteSources:
    """The ONE base-vote model: what ``player_id`` could vote with, before a ballot is chosen."""
    rows = [row for row in voting_planets(state, registry, player_id) if not row["exhausted"]]
    # ``trade_goods_as_votes`` already counts commodities inside an opt-in payment scope (the
    # route) or a "could they pay" query; only the remaining opt-in is extra here.
    opt_in_counted = spend_scope.opted_in(player_id) or spend_scope.is_potential()
    return VoteSources(
        planets={row["planet"]: int(row["influence"]) for row in rows},
        foreign={row["planet"]: str(row["owner"]) for row in rows if row.get("owner")},
        trade_goods=trade_goods_as_votes(state, player_id),
        commodities=(
            0 if opt_in_counted else commodities_as_votes(state, player_id)
        ),
        lone_vote=single_vote(state, player_id),
        planet_count=votes_by_planet_count(state, player_id),
    )


def ordinary_vote_base(
    sources: VoteSources, planets: list[str], trade_goods: int = 0
) -> int:
    """Ordinary votes of one ballot: planets + trade goods (commodities passed as trade_goods)."""
    return sum(sources.planets[planet] for planet in planets) + trade_goods


def predictive_votes_allowed(ordinary: int) -> bool:
    """Predictive Intelligence is never a vote source alone (R57, user decision 2026-12-19;
    F_hacan Gila ruling by analogy): it adds votes only when the ballot has an ordinary vote."""
    return ordinary > 0


def votes_cast(
    state: GameState,
    registry: StaticDataRegistry,
    player_id: str,
    sources: VoteSources,
    planets: list[str],
    trade_goods: int = 0,
    *,
    use_predictive: bool = False,
) -> int:
    """Votes of one ballot over ``sources`` (0 = the ballot casts nothing).

    ``planets`` are names from ``sources.planets`` and ``trade_goods`` no more than
    ``sources.trade_goods``: ``cast_vote`` validates both before calling this.

    The ordinary base is planets + trade goods (+ commodities passed as ``trade_goods``).
    Predictive Intelligence adds its votes only when that base is positive (user decision
    2026-12-19, R57) and is never part of ``base_votes`` for ``agenda.vote_modifier``.
    """
    base = ordinary_vote_base(sources, planets, trade_goods)
    if sources.lone_vote:
        return 1
    votes = base
    if use_predictive and predictive_votes_allowed(base):
        votes += predictive_votes(state, registry, player_id)
    if not sources.planet_count:
        votes += extra_votes(state, registry, player_id, base_votes=base)
    return votes


def max_votes(state: GameState, registry: StaticDataRegistry, player_id: str) -> int:
    """The most votes ``player_id`` could cast now (0 = nothing to vote with)."""
    sources = vote_sources(state, registry, player_id)
    return votes_cast(
        state, registry, player_id, sources, list(sources.planets),
        sources.trade_goods + sources.commodities,
    )


def _normalise_outcome(agenda: AgendaPhaseState, outcome: str) -> str:
    """Zwraca wynik w postaci kanonicznej albo ``ValueError`` (ręczne wyniki są rozszerzalne)."""
    text = outcome.strip()
    if agenda.kind == "manual":
        if not text or len(text) > _MANUAL_MAX:
            raise ValueError(f"Describe the outcome in 1-{_MANUAL_MAX} characters.")
        for known in agenda.outcomes:
            if known.lower() == text.lower():
                return known
        return text
    if text not in agenda.outcomes:
        raise ValueError(f"{outcome!r} is not a possible outcome of this agenda.")
    return text


def _after_vote(state: GameState, registry: StaticDataRegistry) -> GameState:
    """Po głosie/wstrzymaniu: kolejny głosujący albo zliczenie wyników."""
    assert state.agenda is not None
    if current_voter(state) is not None:
        _point_to_voter(state)
        return state
    return _close_count(state, registry)


def _count_reaction_held(state: GameState, registry: StaticDataRegistry) -> bool:
    """Filtr jawny (RULES.md 43.4 pkt 5): pauza, gdy KTOKOLWIEK ma jakąkolwiek kartę akcji.

    Liczba kart akcji w ręce jest informacją publiczną, więc brak pauzy przy pustych rękach nie
    zdradza niczego. Treść ręki NIGDY nie wpływa na decyzję (gdyby wpływała, pauza ujawniałaby
    posiadacza np. Deadly Plot) - dlatego ``registry`` nie jest tu używany.
    """
    del registry
    if PAUSE_BEFORE_RESOLUTION_ALWAYS:
        return True
    return any(player.private.action_cards for player in state.players.values())


def _close_count(state: GameState, registry: StaticDataRegistry) -> GameState:
    """Głosowanie skończone: zliczenie -> wynik (``_conclude``) albo remis (``TIEBREAK``)."""
    assert state.agenda is not None
    agenda = state.agenda
    sums = totals(agenda)
    best = max(sums.values(), default=0)
    leaders = [o for o, n in sums.items() if n == best]
    if best > 0 and len(leaders) == 1:
        return _conclude(state, registry, leaders[0], by_speaker=False)
    # Remis albo brak głosów: wybiera mówca spośród remisujących (przy 0 głosów - wszystkich).
    agenda.tied = leaders if best > 0 else list(agenda.outcomes)
    agenda.pending_outcome = None
    agenda.step = AgendaStep.TIEBREAK
    _point_to_voter(state)
    return state


def _conclude(
    state: GameState, registry: StaticDataRegistry, outcome: str, *, by_speaker: bool
) -> GameState:
    """Wynik ustalony: pauza na reakcje (``COUNTED``) przed rozstrzygnięciem wyniku."""
    assert state.agenda is not None
    agenda = state.agenda
    agenda.tied = []
    agenda.pending_outcome = outcome
    agenda.pending_by_speaker = by_speaker
    pause = agenda.step is AgendaStep.COUNTED or _count_reaction_held(state, registry)
    if not pause:
        # No reaction window was held: the speaker still decides a "most votes" tie before the
        # effect (and then waits in COUNTED for the answer). With a window, the question is
        # asked once it closes (``confirm_outcome``), so vote-changing cards resolve first.
        asked = agenda_tally.ask_top_voter(
            state, registry, effective_card(agenda), agenda_speaker(state)
        )
        pause = asked
    if pause:
        agenda.step = AgendaStep.COUNTED
        state.active_player_id = agenda_speaker(state) or state.active_player_id
        return state
    return _resolve(state, registry, outcome, by_speaker=by_speaker)


def cast_vote(
    state: GameState,
    registry: StaticDataRegistry,
    player_id: str,
    outcome: str,
    planets: list[str],
    *,
    use_predictive: bool = False,
    trade_goods: int = 0,
) -> GameState:
    """Gracz, którego kolej, wyczerpuje ``planets`` i oddaje głosy na ``outcome``.

    ``trade_goods`` - Executive Order: its player spends trade goods as votes (RULES.md 62.25).

    ``use_predictive`` - Predictive Intelligence: additional votes (3 official / 1 per structure
    PAX), player's choice. Requires at least one ordinary vote (planets + trade goods; user
    decision 2026-12-19, R57). Karta wyczerpuje się dopiero, gdy wybrany wynik NIE zostanie
    rozstrzygnięty (``_resolve``).

    Raises:
        ValueError: Zły krok/kolejność, wynik spoza agendy, planeta nie gracza / wyczerpana /
            zdublowana / bez wpływu, gracz zablokowany albo zero głosów (to wstrzymanie się).
    """
    timing.require_no_reaction_pause(state)  # pauza ochronna (RULES.md 54.10)
    agenda = _require_agenda(state, AgendaStep.VOTE)
    _require_votable(state, player_id)
    sources = vote_sources(state, registry, player_id)
    lone_vote = sources.lone_vote
    planet_count = sources.planet_count
    if lone_vote and (planets or use_predictive):
        raise ValueError(
            "Representative Government: you cannot exhaust planets or cast additional votes - "
            "you cast exactly 1 vote."
        )
    if planet_count and use_predictive:
        raise ValueError(
            "Representative Government: players cannot cast additional votes."
        )
    if use_predictive and not predictive_ready(state, player_id, registry):
        raise ValueError("Predictive Intelligence is not ready (not owned or exhausted).")
    if trade_goods < 0:
        raise ValueError("Trade goods spent as votes cannot be negative.")
    if trade_goods > sources.trade_goods:
        raise ValueError(
            "Only the Executive Order player can spend trade goods as votes "
            f"(at most {sources.trade_goods})."
        )
    if len(set(planets)) != len(planets):
        raise ValueError("The same planet was selected twice.")
    usable = sources.planets
    # Absol's Political Secret: the giver's planets on this ballot are exhausted as the giver's
    # (the holder casts their influence as their own votes), at most 3 of them (R51 §51.9).
    foreign = sources.foreign
    for planet in planets:
        if planet not in usable:
            raise ValueError(
                f"Planet {planet} cannot give votes (not yours, exhausted or 0 influence)."
            )
    foreign_picked = [planet for planet in planets if planet in foreign]
    cap = pax_political_secret_cap(registry) if foreign_picked else 0
    per_giver: dict[str, int] = {}
    for planet in foreign_picked:
        giver = foreign[planet]
        per_giver[giver] = per_giver.get(giver, 0) + 1
    for giver, count in per_giver.items():
        if count > cap:
            raise ValueError(
                "Political Secret: exhaust at most "
                f"{cap} planets of each other player ({giver})."
            )
    ordinary = ordinary_vote_base(sources, planets, trade_goods)
    if use_predictive and not predictive_votes_allowed(ordinary):
        raise ValueError(
            "Predictive Intelligence adds votes only to votes you cast - abstain instead."
        )
    votes = votes_cast(
        state, registry, player_id, sources, planets, trade_goods,
        use_predictive=use_predictive,
    )
    if votes <= 0:
        raise ValueError("Casting zero votes is the same as abstaining - abstain instead.")
    chosen = _normalise_outcome(agenda, outcome)
    required = required_outcomes(state, player_id)
    if required and chosen not in required:
        raise ValueError(
            f"You must cast your votes for {sorted(required)[0]} (Genetic Recombination)."
        )
    work = state.clone()
    assert work.agenda is not None
    vote_ctx = {
        "player": player_id,
        "outcome": chosen,
        "votes": votes,
        "agenda": agenda.agenda_id or "",
    }
    triggers.fire(work, GameEvent.AGENDA_VOTES_CAST, Moment.WHEN, subject=player_id, ctx=vote_ctx)
    if chosen not in work.agenda.outcomes:
        work.agenda.outcomes = [*work.agenda.outcomes, chosen]
    work.agenda.votes[player_id] = AgendaVote(
        outcome=chosen,
        votes=votes,
        planets=list(planets),
        techs=[PREDICTIVE_INTELLIGENCE] if use_predictive else [],
    )
    work.agenda.last_vote_by = player_id
    local_picked = [planet for planet in planets if planet not in foreign]
    exhaust.exhaust_planets(work, player_id, local_picked)  # R_agenda_phase: głos = wyczerpanie
    for giver in sorted({foreign[planet] for planet in foreign_picked}):
        exhaust.exhaust_planets(
            work, giver, [p for p in foreign_picked if foreign[p] == giver]
        )
    _clear_pax_political_secret(work, player_id)
    if use_predictive and not variants.official_active(registry, PREDICTIVE_INTELLIGENCE_KEY):
        # PAX text: the card is exhausted WHEN the votes are cast (then readied if the outcome
        # is resolved - ``_resolve``); the official card exhausts only when its outcome loses.
        exhaust.exhaust_technology(work, player_id, PREDICTIVE_INTELLIGENCE)
    if trade_goods:
        economy.spend_as_trade_goods(work, player_id, trade_goods)
    if not is_executive(work):
        work.players[player_id].passed = True
    triggers.fire(work, GameEvent.AGENDA_VOTES_CAST, Moment.AFTER, subject=player_id, ctx=vote_ctx)
    return _after_vote(work, registry)


def _own_max_votes(state: GameState, registry: StaticDataRegistry, player_id: str) -> int:
    """The most votes ``player_id`` could cast without a vote-despite-unable effect.

    Like ``max_votes``, but foreign planets (Absol's Political Secret, R_absol_rules
    8.16b) do not count: that effect grants votes only if the player uses it, and
    abstaining is not using it - so a holder with no votes of their own is unable.
    Computed before ``abstain`` spends the note's window (which would clear the effect).
    """
    sources = vote_sources(state, registry, player_id)
    own_planets = [planet for planet in sources.planets if planet not in sources.foreign]
    return votes_cast(
        state, registry, player_id, sources, own_planets,
        sources.trade_goods + sources.commodities,
    )


def abstain(state: GameState, registry: StaticDataRegistry, player_id: str) -> GameState:
    """Gracz, którego kolej, wstrzymuje się od głosu (nic nie wyczerpuje)."""
    timing.require_no_reaction_pause(state)  # pauza ochronna (RULES.md 54.10)
    _require_agenda(state, AgendaStep.VOTE)
    _require_votable(state, player_id)
    if required_outcomes(state, player_id):
        raise ValueError(
            "You must cast at least 1 vote for the chosen outcome (Genetic Recombination)."
        )
    # PAX Absol 8.14b (docs/rules_pax/R_absol_rules): a player with no votes, or unable
    # to vote (an unused vote-despite-unable effect included), is NOT considered to have
    # abstained, so no "each player who abstained" outcome effect reaches them. They are
    # recorded in ``blocked`` instead - the engine's "cannot vote (further) on this
    # agenda" list - which keeps ``current_voter`` past them and shows in the voting
    # record that they did not vote, without entering ``abstained`` (the list the
    # outcome hooks read). The Activity feed is built from the
    # ``agenda:abstain:<player>`` commit label, but (T-0418) it also reads this list:
    # a newly ``blocked`` player gets ``agenda.cannot_vote`` ("could not vote"),
    # not ``agenda.abstain``. An official game
    # keeps the old behaviour (R_agenda_phase: casting zero votes is abstaining).
    unable = exhaust.pax_rules_active(state) and _own_max_votes(state, registry, player_id) == 0
    work = state.clone()
    assert work.agenda is not None
    if unable:
        if player_id not in work.agenda.blocked:
            work.agenda.blocked = [*work.agenda.blocked, player_id]
        if player_id not in work.agenda.unable_passed:
            work.agenda.unable_passed = [*work.agenda.unable_passed, player_id]
    else:
        work.agenda.abstained.append(player_id)
    _refund_vote_effects(work, player_id)
    _clear_pax_political_secret(work, player_id)  # the note's vote window is spent
    work.agenda.last_vote_by = None  # okno „po głosach poprzednika" zamknięte
    if not is_executive(work):
        work.players[player_id].passed = True
    return _after_vote(work, registry)


# --- Wynik ---------------------------------------------------------------------------------


def _resolve(
    state: GameState, registry: StaticDataRegistry, outcome: str, *, by_speaker: bool
) -> GameState:
    """Rozstrzyga wynik: zapis prawa / odrzucenie karty, EFEKT agendy (hooki), potem riders.

    R_agenda_card: jeśli rozstrzygnięto „For" albo wybory prawa, karta zostaje w grze;
    dyrektywa i „Against" trafiają na stos odrzuconych. Efekt karty to hooki źródła ``agenda``
    w zdarzeniu ``AGENDA_OUTCOME_RESOLVED``/DURING (RULES.md 51.6): karta ``agenda.resolving``
    obowiązuje każdego gracza aż do „dalej" mówcy (decyzje graczy z jej efektu). Riders - AFTER
    (C_action_cards: „effect of a successful rider will be resolved after the effect of the
    agenda"), in speaker order; a player with 2+ successful predictions picks their order one at
    a time (R_agenda_phase notes/8-9, ``core.agenda_riders``).
    """
    assert state.agenda is not None
    agenda = state.agenda
    shown = agenda.agenda_id
    card = effective_card(agenda)
    assert card is not None and shown is not None
    resolve_ctx = {
        "agenda": card, "outcome": outcome, "kind": agenda.kind,
        "speaker": agenda_speaker(state) or "",
    }
    if is_player_election(state) and outcome in state.players:
        # Timing event "a player is elected" (Confusing/Confounding Legal Text, RULES.md 54).
        triggers.fire(state, GameEvent.AGENDA_ELECTED, Moment.WHEN, subject=outcome,
                      ctx={**resolve_ctx, "player": outcome})
    triggers.fire(state, GameEvent.AGENDA_OUTCOME_RESOLVED, Moment.WHEN, ctx=resolve_ctx)
    objective_events.on_agenda_resolving(state, agenda.kind, outcome)  # Drive the Debate
    definition = agenda_def(registry, card)
    is_law = definition is not None and (definition.type or "").strip().lower() == "law"
    stays = is_law and outcome != "against"
    previous = state.decks.agenda_laws.get(card)
    if stays:
        state.decks.agenda_laws[card] = outcome
        # Miscount na Committee Formation: właściciel odrzucił ją w ponownym głosowaniu,
        # a wybrany gracz bierze ją ze stosu odrzuconych (C_agendas).
        card_draw.take_agenda_from_discard(state, card)
        objective_events.on_laws_changed(state, for_outcome=(outcome == "for"))  # Dictate Policy
    elif previous is not None:
        remove_law(state, card)  # Miscount Disclosed: prawo przegłosowane „Against"
    else:
        card_draw.discard_agenda(state, card)
    if shown != card:
        card_draw.discard_agenda(state, shown)  # Covert Legislation idzie na stos odrzuconych
    agenda.resolved_outcome = outcome
    agenda.decided_by_speaker = by_speaker
    agenda.pending_outcome = None
    agenda.pending_by_speaker = False
    agenda.last_vote_by = None
    # PAX Absol 8.14c + the Agenda Phase FAQ (T-0189): when nobody cast a vote for the resolved
    # outcome, the speaker is considered to have cast the most votes for it. The record is
    # central (``deemed_top_voter``), so every "most votes" clause and every note giver reads the
    # speaker without a per-card special case. A card that already named its own deemed top voter
    # (Committee Formation) keeps that record; PAX Confusing Legal Text's declared player wins
    # instead (its rank read puts the previous speaker right after them). An official game
    # records nothing.
    if (
        exhaust.pax_rules_active(state)
        and outcome not in agenda.deemed_top_voter
        and not any(vote.outcome == outcome for vote in agenda.votes.values())
    ):
        holder = agenda_tally.declared_role(state, outcome) or agenda_speaker(state)
        if holder in state.players:
            agenda.deemed_top_voter = {**agenda.deemed_top_voter, outcome: holder}
    # Predictive Intelligence: the official card's +3 (``techs``) exhausts when its outcome is not
    # resolved; the PAX card was exhausted up front and is READIED when its outcome is resolved.
    pax_predictive = not variants.official_active(registry, PREDICTIVE_INTELLIGENCE_KEY)
    for voter_id, vote in agenda.votes.items():
        if PREDICTIVE_INTELLIGENCE not in vote.techs:
            continue
        if pax_predictive:
            if vote.outcome == outcome:
                exhaust.ready_technology(state, voter_id, PREDICTIVE_INTELLIGENCE, paid=0)
        elif vote.outcome != outcome:
            exhaust.exhaust_technology(state, voter_id, PREDICTIVE_INTELLIGENCE)
    # Tarrock — Council Black Site (R60 60.7, PAX): the aloud prediction made right after this
    # agenda was revealed pays out when the outcome resolves and matches it - draw 1 secret
    # objective. A prediction that misses draws nothing. Over the hand limit the player MUST
    # choose an unscored secret objective to return (R_objective_cards:48; all scored -> the
    # drawn one goes back): ``draw_to_hand`` + the scheduled marker effect whose mandatory
    # return offer the AFTER pass below opens (the Search Warrant pattern,
    # ``hooks.agendas_directives``); the chosen card returns to the deck, shuffled
    # (``secret_objectives.discard_unscored``).
    predictions = dict(agenda.tarrock_predictions)
    agenda.tarrock_predictions = {}
    for predictor_id, predicted in predictions.items():
        if predicted != outcome or predictor_id not in state.players:
            continue
        drawn = secret_objectives.draw_to_hand(state, predictor_id)
        if drawn is not None and secret_objectives.excess(state, predictor_id) > 0:
            active_effects.add_effect(
                state, TARROCK_RETURN_KEY, Duration.PHASE, owner=predictor_id,
                data={"drawn": drawn},
            )
    agenda.tied = []
    agenda.step = AgendaStep.RESOLVED
    agenda.history.append(
        {
            "number": agenda.agenda_number,
            "agenda": card,
            "covert": shown if shown != card else None,
            "kind": agenda.kind,
            "outcome": outcome,
            "bySpeaker": by_speaker,
            "stays": stays,
            "totals": totals(agenda),
            "votes": {
                pid: {"outcome": v.outcome, "votes": v.votes} for pid, v in agenda.votes.items()
            },
        }
    )
    chronicle_log.record_agenda(state, outcome, agenda.history[-1]["votes"])
    state.active_player_id = agenda_speaker(state) or state.active_player_id
    agenda.resolving = card
    effect_ctx = {**resolve_ctx, "previous": previous or ""}
    triggers.fire(state, GameEvent.AGENDA_OUTCOME_RESOLVED, Moment.DURING, ctx=effect_ctx)
    # Riders resolve after the agenda effect; keep their predictions past the AFTER pass (it
    # expires every AGENDA effect), then queue and settle them (R_agenda_phase notes/8-9).
    held = agenda_riders.withhold(state, registry)
    triggers.fire(state, GameEvent.AGENDA_OUTCOME_RESOLVED, Moment.AFTER, ctx=resolve_ctx)
    if held:
        agenda_riders.restore(state, held)
        agenda_riders.collect(state, registry)
        # Riders wait until the agenda's own decisions are answered (R51, R_agenda_phase 58):
        # ``core.step_settle.settle_step`` settles them once the last open decision closes.
        if turn_flow.agenda_decisions_reason(state) is None:
            agenda_riders.settle_available(state, registry)
    return state


def voters_for(state: GameState, outcome: str) -> list[str]:
    """Gracze, którzy głosowali na ``outcome`` w bieżącej agendzie (kolejność głosowania)."""
    agenda = state.agenda
    if agenda is None:
        return []
    return [
        pid for pid in agenda.vote_order
        if (vote := agenda.votes.get(pid)) is not None and vote.outcome == outcome
    ]


def counted_voters(state: GameState, registry: StaticDataRegistry) -> list[str]:
    """Players counted for an "all players voted X" clause (absol-faq Mutiny).

    Only the players who cast votes or abstained are counted: a player who could not vote
    (``agenda.blocked``) or had no vote available (``max_votes`` = 0) is not
    (docs/rules_pax/C_agendas.md, Mutiny). An abstainer whose vote the state still shows - a ready
    planet, or trade goods the Executive Order grants as votes - counts, so their abstention still
    breaks a unanimous clause. A source spent by the abstention itself (Absol's Political Secret)
    leaves nothing to vote with, so the holder is treated as unable (C_agendas, Agendas (general),
    "an effect that lets a player vote while they are unable counts only if they use it").
    """
    agenda = state.agenda
    if agenda is None:
        return []
    counted = set(agenda.votes)
    counted.update(pid for pid in agenda.abstained if max_votes(state, registry, pid) > 0)
    return [pid for pid in agenda.vote_order if pid in counted]


def decide_tie(
    state: GameState, registry: StaticDataRegistry, player_id: str, outcome: str
) -> GameState:
    """Mówca rozstrzyga remis / brak głosów (to NIE jest głos - R_agenda_phase)."""
    timing.require_no_reaction_pause(state)  # protective pause (RULES.md 54.10)
    agenda = _require_agenda(state, AgendaStep.TIEBREAK)
    _require_speaker(state, player_id)
    chosen = _normalise_outcome(agenda, outcome)
    if agenda.tied and chosen not in agenda.tied:
        raise ValueError("The speaker must pick one of the tied outcomes.")
    work = state.clone()
    assert work.agenda is not None
    if chosen not in work.agenda.outcomes:
        work.agenda.outcomes = [*work.agenda.outcomes, chosen]
    return _conclude(work, registry, chosen, by_speaker=True)


def confirm_outcome(state: GameState, registry: StaticDataRegistry, player_id: str) -> GameState:
    """Mówca potwierdza wynik czekający w kroku ``COUNTED`` (po oknie na reakcje) i go rozstrzyga.

    Raises:
        ValueError: Zły krok albo ``player_id`` nie jest mówcą.
    """
    timing.require_no_reaction_pause(state)  # protective pause (RULES.md 54.10)
    agenda = _require_agenda(state, AgendaStep.COUNTED)
    _require_speaker(state, player_id)
    if agenda_tally.top_voter_pending(state):
        raise ValueError(
            "The speaker must decide who cast the most votes for the outcome first."
        )
    if agenda.pending_outcome is None:
        raise ValueError("There is no outcome waiting to be resolved.")
    work = state.clone()
    assert work.agenda is not None and work.agenda.pending_outcome is not None
    # The reaction window is over: now ask the speaker about a "most votes" tie, if any. The
    # answer is a mandatory offer; the speaker confirms again once it is answered.
    if agenda_tally.ask_top_voter(
        work, registry, effective_card(work.agenda), agenda_speaker(work)
    ):
        return work
    return _resolve(
        work, registry, work.agenda.pending_outcome, by_speaker=work.agenda.pending_by_speaker
    )


# --- Riders: kolejność rozstrzygania (R_agenda_phase notes/8-9) -----------------------------


def rider_chooser(state: GameState) -> str | None:
    """Gracz, który wybiera, który z jego udanych riderów rozstrzyga się teraz (``None`` = brak)."""
    return agenda_riders.chooser(state)


def rider_options(state: GameState) -> list[PendingRider]:
    """Ridery do wyboru: 2+ udane predykcje wybierającego (pusta lista = nie ma wyboru)."""
    return agenda_riders.options(state)


def choose_rider(
    state: GameState, registry: StaticDataRegistry, player_id: str, card: str
) -> GameState:
    """Gracz wybiera, który z jego udanych riderów rozstrzyga się następny (po jednym naraz).

    Raises:
        ValueError: Zły krok, brak wyboru, wybór innego gracza albo karta spoza jego riderów.
    """
    _require_agenda(state, AgendaStep.RESOLVED)
    return agenda_riders.choose(state, registry, player_id, card)


# --- Przebieg fazy -------------------------------------------------------------------------


def _clear_round_of_voting(work: GameState) -> None:
    """Czyści dane BIEŻĄCEJ agendy; nowa agenda = nowy zestaw transakcji (R_agenda_phase)."""
    assert work.agenda is not None
    agenda = work.agenda
    agenda.agenda_id = None
    agenda.kind = ""
    agenda.outcomes = []
    agenda.unresolvable = False
    agenda.vote_order = []
    agenda.votes = {}
    agenda.abstained = []
    agenda.blocked = []
    agenda.unable_passed = []
    agenda.tied = []
    agenda.resolved_outcome = None
    agenda.decided_by_speaker = False
    agenda.last_vote_by = None
    agenda.after_reveal_played = None
    agenda.pending_outcome = None
    agenda.pending_by_speaker = False
    agenda.tarrock_predictions = {}
    agenda.pending_riders = []
    agenda.top_voter_order = {}
    agenda.deemed_top_voter = {}
    agenda.covert_card = None
    agenda.resolving = None
    if is_executive(work):
        return  # action phase: passes and this turn's transactions stay (RULES.md 62.25)
    for player in work.players.values():
        player.passed = False
        # Każda para graczy może zawrzeć jedną transakcję w trakcie każdej agendy.
        player.transacted_with = []


def reveal_agenda(state: GameState, registry: StaticDataRegistry, player_id: str) -> GameState:
    """Mówca ujawnia wierzchnią agendę; zaczyna się głosowanie od lewej mówcy.

    Raises:
        ValueError: Gdy to nie krok ujawniania, ``player_id`` to nie mówca albo talia jest pusta.
    """
    timing.require_no_reaction_pause(state)  # protective pause (RULES.md 54.10)
    _require_agenda(state, AgendaStep.REVEAL)
    _require_speaker(state, player_id)
    return _open_top_agenda(state.clone(), registry, player_id)


def _draw_hidden_agenda(
    work: GameState, registry: StaticDataRegistry, *, bottom: bool
) -> str:
    """The hidden agenda of Covert Legislation, drawn on the clone ``work`` (MUTATES).

    An Emergency Session drawn here is not an agenda: it is played as normal (placed in the
    common play area, or discarded under an Executive Order where it grants nothing) and the
    speaker draws the next card, still hidden - the PAX clause repeats as often as one shows up.
    ``bottom`` is the side the Covert card itself came from and stays for every hidden draw: the
    official note on the card has the bottom draw hide the bottom card, and our ruling keeps the
    side for each replacement draw (``docs/rules_pax/C_agendas.md``, Covert Legislation).

    Raises:
        ValueError: The agenda deck is empty.
    """
    while True:
        hidden = card_draw.draw_agenda(work, registry, bottom=bottom)
        if hidden is None:
            raise ValueError("The agenda deck is empty.")
        if not emergency_session(registry, hidden):
            return hidden
        _emergency_session_drawn(work, hidden)


def _open_top_agenda(
    work: GameState, registry: StaticDataRegistry, player_id: str, *, bottom: bool = False
) -> GameState:
    """Ujawnia wierzchnią agendę z talii na KLONIE ``work`` i otwiera głosowanie (mutuje ``work``).

    Wspólne dla ``reveal_agenda`` i Veto (ponowne ujawnienie po odrzuceniu agendy). Karta
    wymagająca praw (Judicial Abolishment, Miscount Disclosed, New Constitution) przy braku praw
    w grze idzie na stos odrzuconych i ujawnia się kolejna (tekst karty). Covert Legislation:
    mówca dobiera ukrytą agendę, a głosuje się nad JEJ wynikami (C_agendas).

    Raises:
        ValueError: Gdy talia agend jest pusta.
    """
    objective_events.on_laws_changed(work)  # 3 prawa już w grze na starcie agendy: dp
    assert work.agenda is not None
    seen_discarded: set[str] = set()
    while True:
        from_bottom = bottom  # the side this card came from (the hidden draw follows it)
        card = card_draw.draw_agenda(work, registry, bottom=bottom)
        bottom = False  # a replacement is revealed from the top (Executive Order: bottom first)
        if card is None:
            raise ValueError("The agenda deck is empty.")
        if emergency_session(registry, card):
            # PAX Emergency Session: not an agenda - it waits in the common play area and the
            # speaker reveals the next card for the same agenda slot (T-0126).
            _emergency_session_drawn(work, card)
            continue
        hidden: str | None = None
        if card == COVERT_LEGISLATION and covert_legislation_active(registry):
            hidden = _draw_hidden_agenda(work, registry, bottom=from_bottom)
        target = hidden or card
        if (
            discarded_on_reveal(work, registry, agenda_def(registry, target))
            and target not in seen_discarded
        ):
            # ✅ User decision (2026-12-20, no rules source): if every remaining agenda is
            # discarded on reveal, open the repeated card after one full pass (RULES.md R51).
            seen_discarded.add(target)
            # „...discard this card and reveal another agenda" (przy Covert - obie karty).
            for discarded in (card, hidden):
                if discarded is not None:
                    card_draw.discard_agenda(work, discarded)
                    work.agenda.history.append(
                        {"number": work.agenda.agenda_number, "agenda": discarded,
                         "discarded": True}
                    )
            continue
        return _open_card(work, registry, player_id, card, hidden=hidden)


def _open_card(
    work: GameState,
    registry: StaticDataRegistry,
    player_id: str,
    card: str,
    *,
    hidden: str | None = None,
) -> GameState:
    """Otwiera głosowanie nad ``card`` (ujawnioną z talii albo prawem z Miscount Disclosed)."""
    assert work.agenda is not None
    _clear_round_of_voting(work)
    agenda = work.agenda
    agenda.agenda_id = card
    agenda.covert_card = hidden
    definition = agenda_def(registry, hidden or card)
    agenda.kind = classify_target(definition.target if definition is not None else None)
    agenda.outcomes = candidate_outcomes(work, registry, agenda.kind)
    if card in work.decks.agenda_laws and agenda.kind == "secret_objective":
        # Miscount na Classified Document Leaks: wybrany cel jest już publiczny (C_agendas).
        agenda.outcomes = [o for o in agenda.outcomes if o != work.decks.agenda_laws[card]]
    agenda.unresolvable = agenda.kind != "manual" and not agenda.outcomes
    agenda.vote_order = vote_order(work)
    agenda.blocked = [
        p for p in agenda.phase_blocked if p in work.players and not vote_unblockable(work, p)
    ]
    # "You cannot vote on agendas" (Galactic Threat, RULES.md 62.24) - unless game effects cannot
    # prevent the player from voting (Elder Qanoj via Alliance - F_nekro galactic-threat 2).
    agenda.blocked += [
        p for p in agenda.vote_order
        if p not in agenda.blocked and not vote_unblockable(work, p)
        and rules_hooks.permits(rules_hooks.POINT_AGENDA_CANNOT_VOTE, work, p)
    ]
    agenda.step = AgendaStep.VOTE
    reveal_ctx = {"agenda": hidden or card, "kind": agenda.kind}
    triggers.fire(work, GameEvent.AGENDA_REVEALED, Moment.WHEN, subject=player_id, ctx=reveal_ctx)
    triggers.fire(work, GameEvent.AGENDA_REVEALED, Moment.AFTER, subject=player_id, ctx=reveal_ctx)
    if not agenda.unresolvable and current_voter(work) is None and not work.pending_offers:
        return _after_vote(work, registry)
    _point_to_voter(work)
    return work


def discard_unresolvable(
    state: GameState, registry: StaticDataRegistry, player_id: str
) -> GameState:
    """Mówca odrzuca agendę bez możliwych wyników i ujawnia kolejną (numer agendy bez zmian)."""
    agenda = _require_agenda(state, AgendaStep.VOTE)
    _require_speaker(state, player_id)
    if not agenda.unresolvable:
        raise ValueError("This agenda has valid outcomes - players must vote on it.")
    work = state.clone()
    assert work.agenda is not None and work.agenda.agenda_id is not None
    for card in (work.agenda.agenda_id, work.agenda.covert_card):
        if card is None:
            continue
        if card in work.decks.agenda_laws:
            # Miscount na Classified Document Leaks bez innych celów: prawo odrzucone (C_agendas).
            remove_law(work, card)
        else:  # Covert Legislation: odrzucana razem z ukrytą agendą
            card_draw.discard_agenda(work, card)
        work.agenda.history.append(
            {"number": work.agenda.agenda_number, "agenda": card, "discarded": True}
        )
    _clear_round_of_voting(work)
    work.agenda.step = AgendaStep.REVEAL
    work.active_player_id = agenda_speaker(work) or work.active_player_id
    if is_executive(work):  # Executive Order: the discarded card is replaced at once
        return _open_top_agenda(work, registry, player_id)
    return work


def _ready_all_planets(work: GameState) -> None:
    """Krok 3 fazy: każdy gracz odświeża wszystkie swoje wyczerpane planety.

    Limit z hooka FORBID ``agenda.planets_ready_limit`` (Checks and Balances „Against": tylko 3
    planety): gracz z większą liczbą wyczerpanych planet wybiera je w decyzji zdarzenia
    ``COMPONENT_READIED``/WHEN (``component = planets``, ``limit``).
    """
    for pid in list(work.players):
        caps = rules_hooks.forbidden(rules_hooks.POINT_PLANETS_READY_LIMIT, work, pid)
        limit = min(int(c) for c in caps) if caps else None
        if limit is None or len(work.players[pid].exhausted_planets) <= limit:
            exhaust.ready_all_planets(work, pid)
            continue
        ctx = {"player": pid, "component": "planets", "phase": "agenda", "limit": limit}
        triggers.fire(work, GameEvent.COMPONENT_READIED, Moment.WHEN, subject=pid, ctx=ctx)


def continue_agenda(state: GameState, registry: StaticDataRegistry, player_id: str) -> GameState:
    """Po wyniku: ponowne głosowanie (Miscount Disclosed), druga agenda albo odświeżenie planet.

    Raises:
        ValueError: Zły krok, nie mówca albo gracze mają jeszcze decyzje z efektu agendy.
    """
    agenda = _require_agenda(state, AgendaStep.RESOLVED)
    _require_speaker(state, player_id)
    reason = turn_flow.agenda_decisions_reason(state)
    if reason is not None:
        # Includes a card-granted standalone production window opened by an agenda effect
        # (PAX Discretionary Spending / Pax Magnifica, R51 §51.11).
        raise ValueError(reason)
    chooser = agenda_riders.chooser(state)
    if chooser is not None:
        raise ValueError(f"{chooser} must choose the order of their successful riders first.")
    if agenda.pending_riders:
        raise ValueError("Resolve the remaining successful riders first.")
    # Wormhole Research: ships are destroyed only after research / Anti-Intellectual Revolution /
    # capacity choices are done (C_agendas). A capacity window or a paused ship destruction
    # (Metali Void Shielding, T-0242) keeps the speaker here.
    work = wormhole_research.settle(state, registry, player_id=player_id)
    if work.pending_window is not None or work.pending_destruction is not None:
        return work
    return continue_after_wormhole(work, registry, player_id)


def continue_after_wormhole(
    work: GameState, registry: StaticDataRegistry, player_id: str
) -> GameState:
    """The rest of ``continue_agenda`` once Wormhole Research's destruction is done (T-0242)."""
    work = work.clone()
    assert work.agenda is not None
    agenda = work.agenda
    revote = agenda.revote_law
    work.agenda.revote_law = None
    new_law = _take_new_revote(work, revote)
    if revote is not None and (revote in work.decks.agenda_laws or new_law):
        # Miscount Disclosed: głosowanie nad prawem „jak gdyby ujawnionym" (numer agendy bez zmian).
        return _open_card(work, registry, player_id, revote)
    if is_executive(work):
        return _end_executive(work)
    # Whether another agenda follows must be decided before a spent copy leaves play: once it
    # is discarded it no longer counts among the copies in play for this slot.
    has_next_agenda = (
        agenda.agenda_number < agendas_this_phase(work) and not _skips_to_ready(work)
    )
    if agenda.agenda_number > AGENDAS_PER_PHASE:
        # The additional agenda of an Emergency Session just resolved (R51 §51.11): its copy
        # is discarded right now, not at the end of the phase
        # (C_agendas/emergency-session/6, T-0416).
        _discard_spent_emergency_session(work)
    if has_next_agenda:
        work.agenda.agenda_number += 1
        _clear_round_of_voting(work)
        work.agenda.step = AgendaStep.REVEAL
    else:
        _complete_agenda_phase(work)
    work.active_player_id = agenda_speaker(work) or work.active_player_id
    return work


def _complete_agenda_phase(work: GameState) -> None:
    """Ready Planets + the end of the phase (also the PAX "skip to Ready Planets" landing)."""
    assert work.agenda is not None
    work.agenda.resolving = None  # efekt ostatniej agendy skończony (karta zostaje na podglądzie)
    # PAX: "Then discard this card" (T-0126). A copy whose agenda the Pax Magnifica "Against"
    # skipped stays in the common play area and grants its agenda next phase (Absol FAQ 8).
    _end_emergency_sessions(work, keep_skipped=_skips_to_ready(work))
    active_effects.remove_by_key(work, SKIP_TO_READY_KEY)
    _ready_all_planets(work)
    work.agenda.step = AgendaStep.COMPLETE
    for player in work.players.values():
        player.passed = True


# --- Executive Order (RULES.md 62.25) -------------------------------------------------------


def open_executive_agenda(
    work: GameState, registry: StaticDataRegistry, player_id: str, *, bottom: bool = False,
    source: str = "",
) -> GameState:
    """Executive Order: draw the top or bottom agenda and vote on it now with ``player_id`` as the
    speaker (MUTATES ``work`` - the effect's clone). The action phase goes on afterwards.

    Raises:
        ValueError: Another agenda is being resolved or the agenda deck is empty.
    """
    if work.agenda is not None:
        raise ValueError("Another agenda is being resolved right now.")
    work.agenda = AgendaPhaseState(
        executive=player_id, executive_source=source,
    )
    return _open_top_agenda(work, registry, player_id, bottom=bottom)


def _end_executive(work: GameState) -> GameState:
    """The Executive Order agenda is resolved: the action phase resumes with its player active
    (planets NOT readied); only now the component action is over (Suffi An)."""
    agenda = work.agenda
    assert agenda is not None and agenda.executive is not None
    keleres = agenda.executive
    active_effects.expire(work, Duration.AGENDA)
    work.agenda = None
    work.active_player_id = keleres
    triggers.fire(
        work, GameEvent.COMPONENT_ACTION, Moment.AFTER, subject=keleres,
        ctx={"player": keleres, "component": agenda.executive_source},
    )
    return work


def finish_agenda(state: GameState, registry: StaticDataRegistry) -> GameState:
    """Mówca ogłasza koniec fazy agendy: nowa runda od fazy strategii."""
    del registry
    _require_agenda(state, AgendaStep.COMPLETE)
    if state.held_play is not None:  # a played card waits for Sabotage (RULES.md 53.6)
        raise ValueError("A played card is waiting for a possible Sabotage - wait for it.")
    if state.pending_strategy is not None:  # RULES.md 30.5, same block as held_play
        raise ValueError(
            "A strategy card's primary is still unresolved - "
            "resolve the strategy card's primary first."
        )
    turn_flow.require_no_open_decisions(state)
    work = state.clone()
    return turn_flow.next_round(work)


def skip_agenda(state: GameState, registry: StaticDataRegistry) -> GameState:
    """Tryb testowy (God-Mode ``/phase/skip``): pomija głosowania, odświeża planety, nowa runda."""
    del registry
    work = state.clone()
    _end_emergency_sessions(work, keep_skipped=False)
    _ready_all_planets(work)
    return turn_flow.next_round(work)


_PLAYER_KINDS = ("player", "player_techs", "player_or_against")

# Marker of a revote whose law is not in play yet (PAX New Constitution, T-0123).
REVOTE_NEW_KEY = "agenda:revote_new"


def repeal_law(state: GameState, law_id: str) -> None:
    """Zdejmuje prawo z gry i kładzie jego kartę na stosie odrzuconych agend (Repeal Law).

    Raises:
        ValueError: Gdy takiego prawa nie ma w grze.
    """
    remove_law(state, law_id)


def remove_law(state: GameState, law_id: str) -> None:
    """JEDYNE miejsce zdejmowania prawa z gry (RULES.md 51.6): stos odrzuconych + zdarzenie.

    ``LAW_DISCARDED``/WHEN pada, gdy prawo jeszcze leży w grze (hooki „gdy właściciel traci tę
    kartę" - Political Censure - wciąż działają); AFTER - po zdjęciu.

    Raises:
        ValueError: Gdy takiego prawa nie ma w grze.
    """
    if law_id not in state.decks.agenda_laws:
        raise ValueError(f"{law_id} is not a law in play.")
    ctx = {"law": law_id, "outcome": state.decks.agenda_laws[law_id]}
    triggers.fire(state, GameEvent.LAW_DISCARDED, Moment.WHEN, ctx=ctx)
    del state.decks.agenda_laws[law_id]
    law_tokens.clear(state, law_id)  # PAX control tokens go back to their players
    card_draw.discard_agenda(state, law_id)
    triggers.fire(state, GameEvent.LAW_DISCARDED, Moment.AFTER, ctx=ctx)


def law_outcome(state: GameState, law_id: str) -> str | None:
    """Wynik prawa w grze (``for``, id gracza, planety...) albo ``None``, gdy go nie ma."""
    return state.decks.agenda_laws.get(law_id)


def vote_unblockable(state: GameState, player_id: str) -> bool:
    """Elder Qanoj: „Game effects cannot prevent you from voting on an agenda” - hook PERMIT
    ``agenda.vote_unblockable`` (RULES.md 62.9). Zakaz głosowania pomija takiego gracza."""
    return rules_hooks.permits(rules_hooks.POINT_AGENDA_VOTE_UNBLOCKABLE, state, player_id)


def block_voter_for_phase(state: GameState, player_id: str) -> None:
    """Gracz nie może głosować nad ŻADNĄ agendą do końca tej fazy (Public Execution)."""
    agenda = state.agenda
    if agenda is None or player_id not in state.players or vote_unblockable(state, player_id):
        return
    if player_id not in agenda.phase_blocked:
        agenda.phase_blocked = [*agenda.phase_blocked, player_id]


def resolve_revealed_law(state: GameState, law: str, outcome: str, voter: str) -> None:
    """Resolve a revealed law's outcome as the win of ``voter`` (PAX Judicial Abolishment, T-0123).

    The law was revealed during another agenda's resolution, so it never took part in the current
    vote: reading that tally would hand its "most votes" clauses to the Abolishment voters. The
    Absol text says the top "Against" voter "is considered to have cast the most votes for that
    law", so the law's outcome hooks run against a ONE-VOTE tally (only ``voter``, for ``outcome``)
    and that player is also the "speaker" for the law's one-shot clauses. The real tally is put
    back untouched afterwards.

    Raises:
        ValueError: No agenda phase state or the law is not in play.
    """
    agenda = state.agenda
    if agenda is None:
        raise ValueError("There is no agenda phase to resolve a revealed law in.")
    if law not in state.decks.agenda_laws:
        raise ValueError(f"{law} is not a law in play.")
    saved_votes = dict(agenda.votes)
    saved_order = list(agenda.vote_order)
    saved_top = dict(agenda.top_voter_order)
    saved_deemed = dict(agenda.deemed_top_voter)
    agenda.votes = {voter: AgendaVote(outcome=outcome, votes=1)}
    agenda.vote_order = [voter]
    agenda.top_voter_order = {}
    agenda.deemed_top_voter = {}
    try:
        triggers.fire(
            state,
            GameEvent.AGENDA_OUTCOME_RESOLVED,
            Moment.DURING,
            subject=voter,
            ctx={"agenda": law, "outcome": outcome, "kind": "law", "speaker": voter},
        )
    finally:
        agenda.votes = saved_votes
        agenda.vote_order = saved_order
        agenda.top_voter_order = saved_top
        agenda.deemed_top_voter = saved_deemed


def schedule_revote(state: GameState, law_id: str, *, new_law: bool = False) -> None:
    """After the speaker's "continue" the players vote again on ``law_id`` (Miscount Disclosed).

    ``new_law=True`` (PAX New Constitution, T-0123): the law was just revealed from the bottom of
    the deck and is NOT in play yet - the revote decides whether it enters play.
    """
    if state.agenda is None:
        return
    if new_law:
        active_effects.add_effect(
            state, REVOTE_NEW_KEY, Duration.PHASE, data={"law": law_id}
        )
        state.agenda.revote_law = law_id
        return
    if law_id in state.decks.agenda_laws:
        state.agenda.revote_law = law_id


def _take_new_revote(state: GameState, law_id: str | None) -> bool:
    """Was this revote scheduled for a law that is not in play? Removes the marker (MUTATES)."""
    if law_id is None:
        return False
    held = [
        e for e in state.active_effects
        if e.key == REVOTE_NEW_KEY and e.data.get("law") == law_id
    ]
    for effect in held:
        active_effects.remove_effect(state, effect.id)
    return bool(held)


def elect_without_vote(
    state: GameState,
    registry: StaticDataRegistry,
    outcome: str,
    *,
    deemed_top: str | None = None,
) -> GameState:
    """Committee Formation: wynik wybrany bez głosowania (riders zagrane wcześniej działają).

    ``deemed_top`` (PAX): the card owner is "considered to have cast the most votes for the
    resolved outcome", so the "most votes" reads of other cards see them as that outcome's top
    voter even though nobody voted.

    Raises:
        ValueError: Poza głosowaniem albo ``outcome`` spoza wyników agendy.
    """
    agenda = _require_agenda(state, AgendaStep.VOTE)
    if outcome not in agenda.outcomes:
        raise ValueError(f"{outcome!r} is not a possible outcome of this agenda.")
    agenda.blocked = list(agenda.vote_order)  # nikt już nie głosuje nad tą agendą
    if deemed_top is not None:
        if deemed_top not in state.players:
            raise ValueError(UNKNOWN_PLAYER_MESSAGE)
        agenda.deemed_top_voter = {**agenda.deemed_top_voter, outcome: deemed_top}
    return _conclude(state, registry, outcome, by_speaker=False)


def effects_of(state: GameState, key: str) -> list[ActiveEffect]:
    """Efekty trwałe o kluczu ``key`` (np. odroczone „at the start of the next strategy phase")."""
    return [e for e in state.active_effects if e.key == key]


def law_owner(state: GameState, registry: StaticDataRegistry, agenda_id: str) -> str | None:
    """Gracz, który POSIADA prawo w grze (wygrał wybory „Elect Player"), albo ``None``.

    R_agenda_card: prawo leżące w strefie gracza należy do niego. Wynik wyborów gracza jest
    zapisany w ``decks.agenda_laws`` jako jego ``player_id`` - to jedyne źródło prawdy.
    """
    outcome = state.decks.agenda_laws.get(agenda_id)
    definition = agenda_def(registry, agenda_id)
    if outcome is None or definition is None or outcome not in state.players:
        return None
    return outcome if classify_target(definition.target) in _PLAYER_KINDS else None


def owned_laws(state: GameState, registry: StaticDataRegistry, player_id: str) -> list[str]:
    """Prawa leżące w strefie gracza (jawne, kolejność wejścia w życie)."""
    return [
        card for card in state.decks.agenda_laws if law_owner(state, registry, card) == player_id
    ]


# --- Efekty kart grywanych w trakcie agendy (RULES.md 53.5.a) ------------------------------
# Funkcje MUTUJĄ przekazany stan (KLON roboczy wołającego, jak efekty kart akcji) i zwracają go.
# Karty (``core/hooks/reactions_agenda.py``) zmieniają stan agendy WYŁĄCZNIE tędy.


def is_player_election(state: GameState) -> bool:
    """Czy bieżąca agenda wybiera GRACZA (Elect Player i pokrewne)."""
    return state.agenda is not None and state.agenda.kind in _PLAYER_KINDS


def elected_player(state: GameState) -> str | None:
    """Gracz, który zostanie wybrany wynikiem czekającym w kroku ``COUNTED`` (albo ``None``)."""
    agenda = state.agenda
    if (
        agenda is None
        or agenda.step is not AgendaStep.COUNTED
        or not is_player_election(state)
        or agenda.pending_outcome not in state.players
    ):
        return None
    return agenda.pending_outcome


def block_voter(state: GameState, registry: StaticDataRegistry, player_id: str) -> GameState:
    """Gracz NIE może głosować w tej agendzie (riders, Assassinate Representative).

    Raises:
        ValueError: Poza krokiem głosowania albo nieznany gracz.
    """
    agenda = _require_agenda(state, AgendaStep.VOTE)
    if player_id not in state.players:
        raise ValueError(UNKNOWN_PLAYER_MESSAGE)
    if vote_unblockable(state, player_id):
        return state  # Elder Qanoj: efekty gry nie mogą zabronić głosowania (F_xxcha)
    if player_id in agenda.votes or player_id in agenda.abstained:
        return state  # już zagłosował - zakaz dotyczy kolejnych głosowań (nic do zmiany)
    if player_id not in agenda.blocked:
        agenda.blocked = [*agenda.blocked, player_id]
    return _after_vote(state, registry)


def vote_last(state: GameState, player_id: str) -> GameState:
    """Hack Election Ω (Thunder's Edge): ``player_id`` głosuje w tej agendzie OSTATNI - także po
    mówcy (ruling ``C_action_cards``: „The speaker votes before the player that played Hack
    Election Ω"). Zablokowany gracz nadal nie głosuje (zostaje w ``blocked``).

    Raises:
        ValueError: Poza krokiem głosowania, nieznany gracz albo gracz już zagłosował.
    """
    agenda = _require_agenda(state, AgendaStep.VOTE)
    if player_id not in agenda.vote_order:
        raise ValueError(f"{player_id} is not in the voting order.")
    if player_id in agenda.votes or player_id in agenda.abstained:
        raise ValueError("That player has already voted on this agenda.")
    agenda.vote_order = [*(p for p in agenda.vote_order if p != player_id), player_id]
    _point_to_voter(state)
    return state


def veto_agenda(state: GameState, registry: StaticDataRegistry) -> GameState:
    """Veto: odrzuca ujawnioną agendę i ujawnia kolejną z wierzchu talii (gracze głosują nad nią).

    Predykcje i zakazy głosowania z odrzuconej agendy znikają razem z nią. Numer agendy
    (pierwsza/druga) się nie zmienia.

    Raises:
        ValueError: Poza krokiem głosowania.
    """
    agenda = _require_agenda(state, AgendaStep.VOTE)
    vetoed = agenda.agenda_id
    assert vetoed is not None
    for card in (vetoed, agenda.covert_card):
        if card is None:
            continue
        if card in state.decks.agenda_laws:
            remove_law(state, card)  # Miscount: Veto na prawie „ujawnionym" - odrzucone (C_agendas)
        else:  # Covert Legislation: odrzucana razem z ukrytą agendą (C_agendas)
            card_draw.discard_agenda(state, card)
        agenda.history.append({"number": agenda.agenda_number, "agenda": card, "vetoed": True})
    active_effects.expire(state, Duration.AGENDA)
    return _open_top_agenda(state, registry, agenda_speaker(state) or "")


def add_votes(
    state: GameState, registry: StaticDataRegistry, player_id: str, amount: int
) -> GameState:
    """Dodatkowe głosy na wynik, na który gracz już głosował (Bribery, Distinguished Councilor).

    Po zmianie sum wynik jest liczony od nowa (remis może powstać albo zniknąć); wybór mówcy
    przy remisie unieważnia dodanie głosów po nim.

    Raises:
        ValueError: Ujemna liczba, krok inny niż głosowanie/remis/pauza albo brak oddanych głosów.
    """
    agenda = _require_agenda(
        state, AgendaStep.VOTE, AgendaStep.TIEBREAK, AgendaStep.COUNTED
    )
    if amount < 0:
        raise ValueError("The number of additional votes cannot be negative.")
    if amount > 0 and no_additional_votes(state, player_id):
        raise ValueError("Representative Government: players cannot cast additional votes.")
    vote = agenda.votes.get(player_id)
    if vote is None:
        raise ValueError("You must have cast votes on this agenda to cast additional votes.")
    agenda.votes[player_id] = vote.model_copy(update={"votes": vote.votes + amount})
    if agenda.step is not AgendaStep.VOTE and amount > 0:
        agenda.pending_outcome = None
        return _close_count(state, registry)
    return state


def move_votes(
    state: GameState,
    registry: StaticDataRegistry,
    player_id: str,
    outcome: str,
) -> GameState:
    """Hack Election (PAX): cast all of ``player_id``'s votes for another outcome instead.

    ``outcome`` must be a different outcome of the current agenda; every vote the player has on
    this agenda (including additional votes) moves there. During voting the cast-votes trace
    closes (``last_vote_by``); once the votes are tallied (``TIEBREAK``/``COUNTED``) the result
    is counted again from scratch, so a tie may appear or disappear.

    Raises:
        ValueError: Outside voting/counting, an unknown player, a player with no votes, an
            outcome outside the agenda or the outcome that player already chose.
    """
    agenda = _require_agenda(state, AgendaStep.VOTE, AgendaStep.TIEBREAK, AgendaStep.COUNTED)
    if player_id not in state.players:
        raise ValueError(UNKNOWN_PLAYER_MESSAGE)
    vote = agenda.votes.get(player_id)
    if vote is None or vote.votes < 1:
        raise ValueError("That player has not cast any votes on this agenda.")
    if not isinstance(outcome, str) or outcome not in agenda.outcomes:
        raise ValueError("Choose an outcome of the current agenda ('outcome').")
    if outcome == vote.outcome:
        raise ValueError("Choose an outcome other than the one that player voted for.")
    agenda.votes[player_id] = vote.model_copy(update={"outcome": outcome})
    agenda.last_vote_by = None
    if agenda.step is AgendaStep.VOTE:
        return state
    agenda.pending_outcome = None
    agenda.tied = []
    return _close_count(state, registry)


def replace_elected(state: GameState, player_id: str) -> GameState:
    """Confounding/Confusing Legal Text: wybranym graczem zostaje ``player_id`` (w kroku COUNTED).

    Predykcje rozstrzygają się wg NOWO wybranego gracza (C_action_cards).

    Raises:
        ValueError: Gdy nie ma wybranego gracza do podmiany albo ``player_id`` jest nieznany.
    """
    agenda = _require_agenda(state, AgendaStep.COUNTED)
    if elected_player(state) is None:
        raise ValueError("No player is being elected by this agenda.")
    if player_id not in state.players:
        raise ValueError(UNKNOWN_PLAYER_MESSAGE)
    if player_id not in agenda.outcomes:
        agenda.outcomes = [*agenda.outcomes, player_id]
    agenda.pending_outcome = player_id
    return state


def void_agenda(state: GameState) -> GameState:
    """Deadly Plot: agenda zostaje odrzucona BEZ efektu i bez zastąpienia; predykcje nie działają.

    Raises:
        ValueError: Poza krokiem ``COUNTED`` (wynik miałby być właśnie rozstrzygnięty).
    """
    agenda = _require_agenda(state, AgendaStep.COUNTED)
    card = agenda.agenda_id
    assert card is not None
    for discarded in (card, agenda.covert_card):
        if discarded is None:
            continue
        if discarded in state.decks.agenda_laws:
            remove_law(state, discarded)  # Miscount: Deadly Plot przy ponownym głosowaniu
        else:
            card_draw.discard_agenda(state, discarded)
    agenda.history.append(
        {
            "number": agenda.agenda_number,
            "agenda": card,
            "kind": agenda.kind,
            "outcome": None,
            "voided": True,
            "totals": totals(agenda),
            "votes": {
                pid: {"outcome": v.outcome, "votes": v.votes} for pid, v in agenda.votes.items()
            },
        }
    )
    for pid in list(state.players):  # Operation Archon pays even for a voided agenda (62.25)
        rules_hooks.run_persistent(rules_hooks.POINT_AGENDA_VOIDED, state, pid, {"agenda": card})
    active_effects.expire(state, Duration.AGENDA)  # predykcje i zakazy tej agendy znikają
    agenda.tarrock_predictions = {}  # voided agenda: no outcome, no Tarrock draw (R60 60.7)
    agenda.resolved_outcome = None
    agenda.decided_by_speaker = False
    agenda.pending_outcome = None
    agenda.pending_by_speaker = False
    agenda.last_vote_by = None
    agenda.tied = []
    agenda.step = AgendaStep.RESOLVED
    state.active_player_id = agenda_speaker(state) or state.active_player_id
    return state

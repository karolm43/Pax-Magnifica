"""Dziennik aktywności graczy — „kto co zrobił" (feed powiadomień).

Każdy commit stanu ma etykietę techniczną (``strategy:pick:p2:3``, ``turn:pass``…).
Etykieta nie mówi, KTO działał ani CO się zmieniło, więc sama nie nadaje się do
czytelnego feedu. Ten moduł to CZYSTA funkcja ``derive_activity(label, before, after)``,
która tłumaczy parę migawek na ustrukturyzowany wpis :class:`Activity`:

- ``actor_id`` / ``target_id`` — kto działał i (opcjonalnie) kogo dotyczy akcja,
- ``kind`` / ``action`` — kategoria (do filtrów) i klucz akcji (do opisu we froncie),
- ``subject`` / ``detail`` — o czym mowa (planeta, system, karta, cel…),
- ``facts`` — skutki wyliczone z RÓŻNICY stanów (VP, technologie, planety, TG).

Nazwy do wyświetlenia (planety, technologie, karty) rozwiązuje frontend z własnych
lookupów — backend przekazuje wyłącznie identyfikatory. The module knows no HTTP; it reads
``GameState`` (the ``core`` layer) and — for a card id only — the registry bound by the game
through ``rules_hooks.bind_registry``.

Etykiety czysto wewnętrzne (krok maszyny stanów, otwarcie okna czasowego…) nie tworzą
wpisu, chyba że niosą widoczny skutek (``facts``) — wtedy trafiają do feedu jako
``misc/update``. Dzięki temu np. zbadanie technologii nie ginie, nawet jeśli commituje je
etykieta „krok".
"""

from __future__ import annotations

import json
import logging
from collections import Counter
from typing import Any, Literal, get_args

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from src.core import (
    board_graph,
    breaches,
    destruction,
    galvanize,
    map_anomalies,
    movement,
    relic_actions,
    rules_hooks,
    settle_labels,
    unit_ops,
    variants,
)
from src.core.agenda_tally import ROLE_EFFECT
from src.core.game_state import ActiveCombat, GameState, Phase, SystemState, TacticalStep
from src.core.neutral import NEUTRAL_PLAYER_ID

# Kategorie wpisów (do filtrów w UI).
ActivityKind = Literal[
    "turn",  # tura, pas, zmiana fazy/rundy, mówca
    "strategy",  # karty strategii
    "tactical",  # aktywacja, ruch, produkcja, akcje komponentów
    "combat",  # walka, inwazja, space cannon
    "economy",  # transakcje, długi
    "scoring",  # cele, punkty
    "exploration",  # eksploracja planet
    "misc",  # skutki widoczne tylko w różnicy stanów
    "godmode",  # ręczne korekty operatora
]


_log = logging.getLogger(__name__)
_unknown_logged: set[tuple[str, str]] = set()


def _log_unknown(kind: str, value: str) -> None:
    """Log an unknown stored vocabulary value once per (kind, value) pair."""
    if (kind, value) in _unknown_logged:
        return
    _unknown_logged.add((kind, value))
    _log.warning("activity: unknown %s %r in stored entry", kind, value)


# Fact types carried by ``ActivityFact`` (a closed vocabulary; mirrors ``describeFact`` in
# ``describeActivity.tsx`` 1:1). New game effect => add its fact here and its description in
# ``describeActivity.tsx``. New Activity ``action`` => add it to ``ActivityAction`` (guarded by
# ``tests/test_activity_contract.py``).
ActivityFactType = Literal[
    # Player totals and board-visible diffs.
    "vp",
    "tech",
    "tech_lost",
    "tech_exhausted",
    "tech_readied",
    "repaired",
    "ability_used",
    "planet_gained",
    "planet_lost",
    "tg",
    # Explicit cards/objectives the state diff alone cannot name.
    "action_card",  # zagrana
    "action_card_discarded",  # odrzucona bez zagrania
    "action_card_taken",  # wzięta ze stosu odrzuconych do ręki - Reverse Engineer, The Codex
    "action_card_revealed",  # shown from the hand by choice - R_action_cards/notes/3
    "agenda",  # zużyta
    "explore_card",  # ujawniona
    "relic_fragment",
    "promissory_in_play",
    # a note changed hands; value = the note id only once it is public in play, else None -
    # R_promissory_notes notes/3.1
    "promissory_traded",
    "objective_revealed",
    "secret_scored",
    # Resources and components.
    "commodities",
    # Debt token change from the diff: player_id = issuer (debtor), value = holder (creditor),
    # detail = kind ("tg" / "commodities"), delta = change in tokens (RULES.md 47.1c/47.3).
    "debt",
    # A promise card given, kept, broken or shown (47.9; the entry's action says which):
    # player_id = giver, value = holder, detail = its text. Only for a text the table may read.
    "promise",
    "cc",  # value = the pool
    "hand",  # value = the hand, a count only
    "relic",
    "frontier_card",
    "leader",
    # value = the id of the gained breakthrough, the same as ``breakthroughId`` in web-data;
    # None when no static data is bound
    "breakthrough_unlocked",
    "strategy_card_gained",
    # a card in the common play area, value = initiative, detail = "trade_goods" when its
    # trade goods went to the supply - PAX 8.23
    "strategy_card_exhausted",
    "strategy_card_readied",  # PAX 81.6a
    "strategy_card_returned",  # a card taken back during the strategy phase (Public Disgrace)
    # Board facts.
    "units",  # value = typ, delta = zmiana liczby
    "system_token",
    "law_enacted",
    "law_repealed",
    "attached",
    "objective_scored",
    "effect",
    "speaker",
    # Politics: value = "top"/"bottom", delta = how many viewed cards went there; no ids -
    # R_politics notes/2.1
    "agenda_placement",
    "custodians_removed",
    "custodians_returned",  # landing abandoned
    "custodians_placed",  # setup: the token lands on Mecatol Rex automatically
    # value = planet id, units = starting ground forces/structures placed there
    "setup_placement",
    "deck_reshuffled",  # value = deck name
    "fracture_entered",  # player_id = kto wprowadził The Fracture
    # player_id = wyeliminowany, value = frakcja, detail = nazwa gracza
    "eliminated",
    "winner",
    # player_id = zwycięzca walki, detail = "winner"/"draw", delta = liczba rund
    "battle_result",
    # value = karta, detail = przewidziany wynik agendy; also for the Keleres Rider note
    # (value = the note id)
    "rider",
    # a rider resolved after the outcome: value = card, detail = predicted outcome,
    # delta = 1 correct / 0 missed - R_agenda_phase notes/8-9
    "rider_settled",
    # value = pozycja, detail = "<stary kafel>><nowy kafel>"; Nova Seed
    "tile_replaced",
    # value = planet id, detail = system position; Stellar Converter, The Silver Flame - the
    # destroyed planet token lies there now
    "planet_destroyed",
    # value = rodzaj żetonu, detail = planeta / space, position = system; Creuss wormhole
    # token moved = removed + placed in one entry
    "faction_token",
    "faction_token_removed",
    # ruch floty: player_id, value = typ jednostki, delta = liczba, detail = pozycja celu —
    # ruch sam się znosi w sumach, więc dopisujemy go osobno
    "moved",
    "landed",  # desant: value = typ, delta = liczba, detail = id planety
    # T-0551, R60 60.7 DS legendaries: player_id = who used it, value = planet id,
    # detail = ship type / "frontier_token", position = system the effect landed in,
    # source_position = Domna's source system, units = the ship moved or placed
    "legendary_ability",
    # T-0552, R60 60.7: player_id = who predicted, value = "tarrock", detail = the predicted
    # outcome, delta = 1 correct (a secret objective was drawn) / 0 missed. Prism's
    # "legendary_ability" detail is "<purged tech>|<gained tech>".
    "tarrock_result",
    # value = planet id: the planet a hero acted on, from its effect's ``data.planets`` -
    # Devour World, RULES.md 62.24; KeyMoments aim the board FX at it
    "hero_planet",
    # L1Z1X's Helmsman names the ships that really moved into the chosen system (RULES.md
    # 64.4): player_id = owner or hero user, value = base type, delta = count
    "hero_ship",
    # one per fleet move: route/hops/anomalies, so every client replays the flight
    "move_route",
    # cargo of that move: value = unit type, delta = count, detail = source zone "space" /
    # planet id
    "carried",
    # a ship / its cargo removed by a gravity rift roll on that move: value = unit type,
    # delta = count, detail = the rift system
    "rift_lost",
    # that move's ship type that spent the one-ship +1 bonus: value = unit type,
    # detail = "relics:dominusorb" when the PAX Dominus Orb supplied it, else Gravity Drive
    "gravity_drive",
    # one Space Cannon Offense roll group, ``spacecannon.fire``: value = target player,
    # detail = shooter zone "space" / planet id, delta = hits, dice = dice thrown,
    # route = [shooter system, active system]
    "cannon_shot",
    # a wormhole carried by a unit - Hil Colish's delta, RULES.md 62.19 - appeared in / left
    # a system: player_id = owner, value = wormhole type in lower case, position = system;
    # the ship moved = removed + appeared in one entry
    "unit_wormhole",
    "unit_wormhole_removed",
    # TYLKO we wpisie z użyciem bohatera: value = pozycja systemu, detail = "gain" / "loss"
    # jednostek gracza albo "token_removed" jego żetonu dowodzenia, "frontier" / "explore" -
    # frontier token placed / explored by Multiverse Shift — miejsce efektu na planszy,
    # RULES.md 64.4; feed go nie wypisuje. Also an effect's own word
    # (``ActiveEffect.data["areas"]`` = {position: detail} of a hero effect that moves
    # nothing: Ahk-Syl Siven's "time_warp" on the flagship's system and "time_warp_token" on
    # systems with the Nomad's command tokens, RULES.md 62.21).
    "area",
    "frontier_tokens",  # delta = frontier tokens placed in this entry, RULES.md 62.20
    # trade goods put on / taken off a leader card - Artuno the Betrayer: value = leader id,
    # delta = change of the card's trade goods, RULES.md 62.21
    "leader_tg",
    # player_id = the Executive Order player, value = the agenda voted on in the action phase
    "executive_agenda",
    # player_id = who used Law's Order; every law is blank until the end of the turn
    "laws_blanked",
    # player_id = who may spend commodities as trade goods for one payment - Xander Alexin
    # Victori III - RULES.md 62.25
    "commodities_as_tg",
    # ``core.card_reveal``: a card the engine revealed face up and resolved itself:
    # player_id = who revealed, value = card id, detail = outcome "relic_fragment" /
    # "discarded"; also the exploration card a draw revealed - R_exploration/notes/2: detail
    # "drawn"
    "card_revealed",
    "card_reveal_source",  # value = "<kind>:<id>" of the component
    # Deepwrought (RULES.md 62.26): value = card, detail "gained" / "discarded"
    "ocean_card",
    # player_id starts coexisting on planet ``value`` in system ``position``
    "coexisting",
    "eanautic_dive",  # value = system left, detail = home system reached
    # Last Bastion (RULES.md 62.27): galvanize tokens placed: player_id = unit owner,
    # value = unit type, detail = zone "space" / planet id, position = system, delta = count
    "galvanized",
    # The Icon: value = producing system, detail = system the ships went to
    "icon_rally",
    # Crimson Rebellion (RULES.md 62.28): value = side, position = system, delta = count
    "breach_placed",
    "breach_removed",
    "breach_flipped",  # value = the NEW side
    # player_id = owner of the destroyed units, position = Ahk Creuxx, delta = units
    "sundered",
    "crimson_swap",  # player_id = whose ships, value / detail = the two systems
    # Ral Nel (RULES.md 62.29): an action card went onto Data Skimmer: player_id = its
    # holder, value = card, detail = the discarding player
    "skimmed",
    # ships moved in: player_id = Ral Nel, value = active system, detail = source system,
    # delta = ships
    "survival_instinct",
    # Miniaturization / Nano-Link: value = planet, position = system, detail = "space" or
    # the source system, delta = structures
    "structures_landed",
    # value = destroyed unit type, detail = its owner, position = system
    "last_dispatch",
    # Firmament / Obsidian (RULES.md 62.30): player_id = Firmament, value = plot number,
    # detail = player whose control token is on it
    "plot_placed",
    "plot_token",  # another token on plot ``value``: detail = that player
    "plot_secret",  # Plots Within Plots: value = objective, detail = the player who scored it
    "plot_revealed",  # value = plot card id, delta = number
    # value = new faction, detail = previous faction, position = home system
    "faction_flipped",
    # value = system, detail = "obsidian_orchestra" / "obsidian_marionette" /
    # "obsidian_seethe" - board effects of The Blade's Orchestra and Seethe
    "obsidian_fx",
    # PAX action cards (T-0204, T-0222): Confusing Legal Text: player_id = who chose the
    # role, value = "proponent", the single role: the outcome's top voter, detail = the
    # outcome it ranks first
    "role_declared",
    # Tactical Bombardment: player_id = the planet's owner, value = planet id
    "planet_exhausted",
    # Destruction prevention (T-0226a): player_id = the owner of the saved ground forces,
    # value = planet id, position = system, delta = how many were kept, units = their types
    # when the owner picked them
    "destruction_prevented",
    # T-0268: a MANDATORY offer whose condition no longer held, or whose effect a "cannot"
    # forbade, was dropped instead of stalling the game: player_id = whose offer,
    # value = the component key, detail = the short reason
    "offer_lapsed",
    # T-0276: an automatic phase transition inside the closing commit - the speaker no longer
    # clicks "Next phase": value = the new phase, detail = the round when the round also
    # changed, so "Action phase begins" / "Round 3 begins"
    "phase_started",
    # T-0333: one per passer in the grouped fact; player_id = who passed, detail = the closed
    # pause's label. Recorded by ``reaction_window.record_pause_passed`` at the settled close
    # of a reaction pause only - never while the window is open, and never distinguishing an
    # engine auto-pass from a manual pass.
    "reactions_passed",
    # T-0353: a play queued in a protective pause ACTUALLY resolved in this commit:
    # player_id = who played, value = the card/note/component id, detail = the queue kind.
    # Recorded by ``queued_plays`` at resolution only - a queued play that returns unused gets
    # no such fact, so it never appears as played before (or without) resolving.
    "queued_played",
    # T-0422: player_id = the skipped respondent, value = the card initiative,
    # detail = "no_strategy_token": recorded by ``strategic_action`` when the queue reaches a
    # player who cannot pay the secondary's token (RULES.md 30.1a).
    "secondary_skipped",
    # T-0561: one per player who withdrew when a battle ended as a draw, e.g. Skilled
    # Retreat: player_id = who withdrew, value = destination system. Emitted by
    # ``_battle_summary`` at battle close, so the Chronicle reads a withdrawal, not
    # annihilation.
    "battle_retreat",
    # Prototype War Sun II (PAX): a system made a supernova for this action (R67.9);
    # player_id = effect owner, position = system
    "supernova",
    # PAX 1.1 Hack Election: the voter whose ballot outcome changed on the agenda
    # (value = the new outcome, detail = the old one, delta = all votes that moved,
    # additional votes included)
    "votes_moved",
    # PAX 1.1 Overrule performed for one planet gained (value = initiative,
    # detail = primary/secondary, planet/position set)
    "overrule_performed",
    # The tactical action ended in this commit (T-0881): player_id = the active player,
    # value = "moved" / "none_arrived" (every ship was lost on the way) / "not_moved",
    # detail = comma-separated steps the engine passed over because nothing could happen in
    # them (``TacticalStep`` values), absent = none.
    "tactical_finished",
]
_FACT_TYPES: frozenset[str] = frozenset(get_args(ActivityFactType))


class ActivityFact(BaseModel):
    """Skutek akcji wyliczony z różnicy stanów przed/po."""

    model_config = ConfigDict(extra="forbid")

    type: ActivityFactType
    # Czyj skutek; None dla zdarzeń talii/stołu bez jednego właściciela.
    player_id: str | None = None
    # Identyfikator techn./planety/karty (dla faktów nieliczbowych); None dla liczbowych.
    value: str | None = None
    # Dodatkowy kontekst (np. talia eksploracji); None, gdy zbędny.
    detail: str | None = None
    # Zmiana liczbowa (dla "vp"/"tg"); None dla identyfikatorów.
    delta: int | None = None
    # Only "relic": which physical copy of a repeated relic moved (PAX Shard of the
    # Throne, T-0245) - ``value`` keeps the single state id, the viewer adds " (n)" and
    # that copy's lore. Absent = a relic without copy numbers (official game, or an
    # exhausted/readied copy whose identity the state does not track).
    copy_number: int | None = None
    # Only "move_route": ordered route (source -> destination), how each hop was crossed
    # (``hops``: lane / wormhole / portal / jump) and anomalies of route systems
    # (position -> anomaly names).
    route: list[str] | None = None
    hops: list[str] | None = None
    anomalies: dict[str, list[str]] | None = None
    # Only "cannon_shot": how many dice the roll group threw (``delta`` = how many hit).
    dice: int | None = None
    # The system a fact is anchored in: a "faction_token" / "unit_wormhole" placement
    # (the map animates Creuss wormholes there, RULES.md 62.19), an "ability_used" effect's
    # system, or an exploration "card_revealed" draw's system (T-0487).
    position: str | None = None
    # "ability_used": the planet inside that system where the effect happens (RULES.md 64.5);
    # the signature draws its mark on the planet, the flash spreads from it. Also "obsidian_fx"
    # (Seethe burns one planet) and an exploration "card_revealed" draw (T-0487: the explored
    # planet; a frontier draw carries ``position`` only).
    planet: str | None = None
    # Only "ability_used": the system the acting units came FROM when the effect happens in
    # another system (PAX Trrakan remote ANTI-FIGHTER BARRAGE / BOMBARDMENT, T-0235).
    # ``position`` stays the system of the effect (the active system).
    source_position: str | None = None
    # "ability_used": base types with counts of the units the effect placed, in the order of
    # placing (RULES.md 64.5: `{"destroyer": 1}`); an empty mapping = nothing was placed. A
    # signature draws these units, never a guess from the system; absent = an old save. Also the
    # units a board moment consumed or moved and must not guess: "sundered" (destroyed intruders),
    # "crimson_swap" (the two ships that traded places), "obsidian_fx" (Seethe, destroyed), and
    # "icon_rally" (the produced ships) - RULES.md 64.4/64.5.
    units: dict[str, int] | None = None
    # Only "ability_used": the player the effect took something from (RULES.md 64.5) - the rival
    # infantry Indoctrination replaces, the command token Edict takes. Signatures show that
    # player's piece in their colour; absent (an old save) = the mark keeps its guess.
    victim: str | None = None
    # Only "ability_used": base types with counts of the units the effect DESTROYED or CAPTURED
    # (RULES.md 64.5) - Exotrireme II's targets, the ship Devour swallows. A signature draws those
    # real sprites in the victim's colour where its plain silhouette stood; absent = an old save.
    lost: dict[str, int] | None = None
    # Only "ability_used": an opaque routing tag of a note that continues its component's own
    # scene instead of opening a new one (RULES.md 64.5) - "sleeper_taken": the batch of ships
    # Sleeper Cell hauls out of the wrecks in a later entry, played as its hero scene (T-0172).
    # It never gates behaviour; absent = an ordinary note (an old save too).
    marker: str | None = None
    # The component that was really used when ``value`` is only the text it borrowed: the leader id
    # of the proxy (``yssarilagent`` = Ssruu used as another player's agent, RULES.md 62.22).
    # Public - the proxy lies exhausted on the table; absent = the component itself (an old save
    # too). Filled in one place, ``_with_borrowed``.
    via: str | None = None


# Every ``action`` value ``derive_activity`` can emit. Guarded by
# ``tests/test_activity_contract.py`` (equals the actions its AST walk finds in this module and
# every one has its own headline case in ``describeActivity.tsx``).
ActivityAction = Literal[
    "agenda.abstain",
    "agenda.cannot_vote",
    "agenda.decide",
    "agenda.discard",
    "agenda.next",
    "agenda.reveal",
    "agenda.rider",
    "agenda.vote",
    "boost.request",
    "capture.return_own",
    "combat.end",
    "combat.losses",
    "combat.retreat",
    "combat.retreat_announce",
    "combat.start",
    "component.use",
    "debt.give",
    "debt.return",
    "explore.draw",
    "explore.resolve",
    "game.start",
    "godmode.edit",
    "invasion.begin",
    "invasion.bombard",
    "invasion.commit",
    "invasion.declare",
    "invasion.defense",
    "invasion.establish",
    "leader.state",
    "objective.reveal",
    "objective.score",
    "phase.start",
    "promise.broken",
    "promise.give",
    "promise.kept",
    "promise.reveal",
    "promise.settle",
    "promissory.play",
    "proposal.agree",
    "proposal.change",
    "proposal.create",
    "proposal.decline",
    "reactions.passed",
    "reactions.quick",
    "reactions.wait",
    "reactions.window",
    "round.start",
    "scoring.finish",
    "scoring.redistribute",
    "seat_covered_by_bot",
    "seat_returned",
    "setup.faction",
    "setup.home",
    "spacecannon.fire",
    "spacecannon.losses",
    "speaker.set",
    "station.convert",
    "strategy.pick",
    "strategy.play",
    "strategy.secondary",
    "tactical.activate",
    "tactical.capture",
    "tactical.component",
    "tactical.end",
    "tactical.move",
    "tactical.produce",
    "tech.ability",
    "tech.exhaust",
    "tech.gained",
    "tech.research",
    "transaction",
    "transaction.agreed",
    "transaction.closed",
    "transaction.opened",
    "turn.end",
    "turn.next",
    "turn.pass",
    "turn.undo",
    "update",
]
ACTIVITY_ACTIONS: frozenset[str] = frozenset(get_args(ActivityAction))


class Activity(BaseModel):
    """Jeden wpis feedu aktywności (powiązany z migawką historii)."""

    model_config = ConfigDict(extra="forbid")

    kind: ActivityKind
    action: ActivityAction
    actor_id: str | None = None
    target_id: str | None = None
    subject: str | None = None
    detail: str | None = None
    round: int = 1
    phase: str = ""
    # Whose turn the commit happened in (``active_player_id`` in the action phase, the same
    # source as web-data ``activeTurnPlayer``; None outside the action phase or an old save).
    turn_player: str | None = None
    # Tactical-action step in force when the commit happened (``TacticalStep`` value;
    # "ACTIVATION" for the activating commit itself; None outside a tactical action).
    step: str | None = None
    # As ``ActivityFact.via``, for the component the headline names (``subject``).
    via: str | None = None
    facts: list[ActivityFact] = Field(default_factory=list)

    @classmethod
    def from_stored(cls, raw: str) -> Activity:
        """Read persisted ``activity_json``, tolerating values outside the closed vocabulary.

        Unknown fact types are dropped from that entry and an unknown action becomes ``"update"``,
        logged once per unknown value, so a legacy row never crashes a load.
        """
        try:
            return cls.model_validate_json(raw)
        except ValidationError:
            pass
        data = json.loads(raw)
        if isinstance(data, dict):
            action = data.get("action")
            if isinstance(action, str) and action not in ACTIVITY_ACTIONS:
                _log_unknown("action", action)
                data["action"] = "update"
            facts = data.get("facts")
            if isinstance(facts, list):
                kept: list[Any] = []
                for fact in facts:
                    fact_type = fact.get("type") if isinstance(fact, dict) else None
                    if isinstance(fact_type, str) and fact_type not in _FACT_TYPES:
                        _log_unknown("fact type", fact_type)
                        continue
                    kept.append(fact)
                data["facts"] = kept
        return cls.model_validate(data)


# Wynik rozbioru etykiety: (kind, action, actor, target, subject, detail).
_Parsed = tuple[ActivityKind, ActivityAction, str | None, str | None, str | None, str | None]

# Sources of the two dynamic action families (``tactical.<step>`` and ``transaction.<step>``);
# the Literal above expands them explicitly, never retyped.
_TACTICAL_ACTIONS: dict[str, ActivityAction] = {
    "activate": "tactical.activate",
    "move": "tactical.move",
    "produce": "tactical.produce",
}
_TABLE_ACTIONS: dict[str, ActivityAction] = {
    "opened": "transaction.opened",
    "agreed": "transaction.agreed",
    "closed": "transaction.closed",
}
# Promise cards and proposals (RULES.md 47.9): ``<head>:<verb>:<actor>:<other>[:private]``.
_DEAL_ACTIONS: dict[str, ActivityAction] = {
    "promise:broken": "promise.broken",
    "promise:give": "promise.give",
    "promise:kept": "promise.kept",
    "promise:reveal": "promise.reveal",
    "promise:settle": "promise.settle",
    "proposal:agree": "proposal.agree",
    "proposal:change": "proposal.change",
    "proposal:create": "proposal.create",
    "proposal:decline": "proposal.decline",
}

# Etykiety bez własnej treści — wpis powstaje tylko, gdy zmieniły się fakty.
_QUIET_PREFIXES = (
    "tactical:step",
    "tactical:set-step",
    "turn:phase-step",
    "strategy:primary-step",
    "window:",
    "battle:afb",
    "battle:roll",
    "battle:assign",
    "invasion:bombard",
    "invasion:defense",
    "invasion:next",
    "space-cannon:pass",
    "space-cannon:assign",
    "cc:",
    "planet-exhaust:",
    "hand:",
    "decks:",
    "capacity:",
    "fleet-pool:",
    "production:skip-grant",
    "setup:secret",
    "setup:skip",
    "epilogue:",
    "exploration:finish",
)

_GODMODE_PREFIXES = (
    "god-mode-patch",
    "replace",
    "move-units",
    "edit:",
    "space:",
    "planet:",
    "player:",
)

# Labels whose own activity entry IS the phase/round start; no extra fact (T-0276).
_PHASE_FLOW_LABELS = ("phase:next", "phase:skip", "round:next")

_PAX_ABS_KEY = "action_cards:abs"
_PAX_ABS_CARD = _PAX_ABS_KEY.partition(":")[2]


def _card_was_played(before: GameState, after: GameState, card_id: str) -> bool:
    """Whether ``card_id`` just entered the discard pile (a play or reaction resolution)."""
    return after.decks.action_card_discard.count(card_id) > (
        before.decks.action_card_discard.count(card_id)
    )



def _is_quiet(label: str) -> bool:
    return any(label == p or label.startswith(p) for p in _QUIET_PREFIXES)


def is_godmode(label: str) -> bool:
    return any(label == p or label.startswith(p) for p in _GODMODE_PREFIXES)


def _active(before: GameState | None, after: GameState) -> str | None:
    if before is not None and before.active_player_id is not None:
        return before.active_player_id
    return after.active_player_id


def _combat_pair(before: GameState | None, after: GameState) -> tuple[str | None, str | None]:
    combat = after.active_combat or (before.active_combat if before else None)
    if combat is None:
        return None, None
    return combat.attacker, combat.defender


def _parse_flow(
    label: str, parts: list[str], active: str | None, after: GameState,
    before: GameState | None = None,
) -> _Parsed | None:
    """Tury, fazy, rundy, mówca, początek gry."""
    if label in ("initial", "game:new"):
        return "turn", "game.start", None, None, None, None
    # T-0863 (R31.10): the hand-over ran inside a commit whose label is not ``turn:end`` (the
    # last offer answer / expedition of the held window) - read the turn end from the diff,
    # exactly once: before = held pause with the ending player active, after = handed over.
    held_before = before.turn_end_window if before is not None else None
    if (
        before is not None
        and label != "turn:end"
        and held_before is not None
        and held_before.held
        and held_before.ended_player is not None
        and before.active_player_id == held_before.ended_player
        # The hand-over itself, read from the window transition - NOT from an active-player
        # change: at the phase end the same player can stay active (speaker fallback / all
        # others passed), and the fact must still appear exactly once. A bonus action entered
        # from the held window (Jupiter Brain / Puppets on a String) clears the window too, but
        # it is not the hand-over - the turn ends when the bonus action hands over.
        and after.bonus_turn is None
        and (after.turn_end_window is None or not after.turn_end_window.held)
    ):
        return "turn", "turn.end", active, after.active_player_id, None, None
    if label.startswith(settle_labels.SEAT_COVERED_PREFIX):
        # Disconnect hand-over (RULES 65.10): ``seat-covered:<gracz>`` — a bot took the seat.
        pid = label[len(settle_labels.SEAT_COVERED_PREFIX) :]
        return "turn", "seat_covered_by_bot", pid or None, None, None, None
    if label.startswith(settle_labels.SEAT_RETURNED_PREFIX):
        # Disconnect hand-over (RULES 65.10): ``seat-returned:<gracz>`` — the person is back.
        pid = label[len(settle_labels.SEAT_RETURNED_PREFIX) :]
        return "turn", "seat_returned", pid or None, None, None, None
    if parts[0] == "player-undo" and len(parts) > 1:
        # Undo gracza (RULES.md 44.7): ``player-undo:<gracz>:<etykieta cofniętego kroku>``.
        return "turn", "turn.undo", parts[1], None, ":".join(parts[2:]) or None, None
    if label == "turn:end":
        # T-0863: an End Turn click that only OPENS the held window has not ended the turn
        # yet - its entry waits for the hand-over commit (above), so the fact appears once.
        if after.turn_end_window is not None and after.turn_end_window.held:
            return None
        return "turn", "turn.end", active, after.active_player_id, None, None
    if label == "turn:pass":
        return "turn", "turn.pass", active, after.active_player_id, None, None
    if label in ("turn:next-player", "turn:skip-player"):
        return "turn", "turn.next", active, after.active_player_id, None, None
    if label in ("phase:next", "phase:skip"):
        return "turn", "phase.start", None, None, after.phase.value, None
    if label == "round:next":
        return "turn", "round.start", None, None, str(after.round_number), None
    # Okna reakcji (RULES.md 54.11): prośba o czas jest anonimowa. (Wpisy starszych gier o dawnej
    # długości okna / „Quick windows” czyta ``Activity.from_stored`` - nie etykiety.)
    if label == "reaction-wait":
        return "turn", "reactions.wait", None, None, None, None
    if parts[0] == "boost" and len(parts) > 4 and parts[1] == "request":
        # Cooperative boost request (RULES.md 54.15): ``boost:request:<who>:<boost>:<paid>``.
        deal = next(
            (d for o in after.pending_offers
             if isinstance(d := o.ctx.get("__deal"), dict)
             and d.get("boost") == parts[3] and d.get("requester") == parts[2]),
            None,
        )
        if deal is None:
            return None
        leader = str(deal.get("source", "")).partition(":")[2]
        return "turn", "boost.request", parts[2], str(deal.get("owner")), leader, parts[4]
    if parts[0] == "speaker" and len(parts) > 1:
        return "turn", "speaker.set", None, parts[1], None, None
    if parts[0] == "setup" and len(parts) == 2 and parts[1] not in ("custodians", "skip"):
        return "turn", "setup.faction", None, None, parts[1], None
    if parts[0] == "setup" and len(parts) >= 3 and parts[1] == "home":
        # ``setup:home:<gracz>`` (R45 §45.4): placement + starting technologies commit.
        return "turn", "setup.home", parts[2], None, None, None
    return None


def _parse_strategy(parts: list[str]) -> _Parsed | None:
    if parts[0] != "strategy" or len(parts) < 3:
        return None
    verb, pid = parts[1], parts[2]
    initiative = parts[3] if len(parts) > 3 else None
    if verb == "pick":
        return "strategy", "strategy.pick", pid, None, initiative, None
    if verb == "play":
        return "strategy", "strategy.play", pid, None, initiative, None
    if verb == "secondary":
        return "strategy", "strategy.secondary", pid, None, None, initiative
    return None


def _parse_tactical(parts: list[str], active: str | None) -> _Parsed | None:
    head = parts[0]
    arg = parts[1] if len(parts) > 1 else None
    if head == "tactical" and arg is not None:
        pos = parts[2] if len(parts) > 2 else None
        if arg in _TACTICAL_ACTIONS:
            return "tactical", _TACTICAL_ACTIONS[arg], active, None, pos, None
        if arg == "end":
            return "tactical", "tactical.end", active, None, None, None
    if head == "capture" and len(parts) > 2:
        return "tactical", "tactical.capture", active, None, parts[2], parts[1]
    if head == "component-action":
        return "tactical", "tactical.component", active, None, ":".join(parts[1:]) or None, None
    if head == "tech-exhaust" and arg:
        return "tactical", "tech.exhaust", active, None, arg, None
    if head == "technology" and len(parts) > 2 and parts[1] == "ability":
        # A technology ability used outside an action (Psychoarchaeology). The card is public
        # (R_technology), so the feed names it instead of guessing from the state diff (T-0274).
        return "tactical", "tech.ability", active, None, parts[2], None
    if head == "leader" and len(parts) > 2:
        return "tactical", "leader.state", active, None, arg, parts[2]
    if head == "component-use" and len(parts) > 2:
        # Lider / zdolność frakcji / przełom / technologia z oknem użycia (RULES.md 61.3, 62.9);
        # czwarta część = gracz, który użył komponentu (także nieaktywny - Quash).
        user = parts[3] if len(parts) > 3 and parts[3] else active
        return "tactical", "component.use", user, None, parts[2], arg
    if head == "promissory" and len(parts) > 2:
        # Zagrana notka (jawna od chwili zagrania; ręka zostaje ukryta) — RULES.md 61.2.
        return "tactical", "promissory.play", arg, None, parts[2], None
    return None


def _parse_combat(
    label: str, parts: list[str], active: str | None, before: GameState | None, after: GameState
) -> _Parsed | None:
    head = parts[0]
    att, dfn = _combat_pair(before, after)
    if label.startswith("battle:start"):
        where = parts[2] if len(parts) > 2 else "space"
        combat = after.active_combat
        position = combat.position if combat is not None else after.active_system
        return "combat", "combat.start", att or active, dfn, where, position
    if label == "battle:close":
        return "combat", "combat.end", att or active, dfn, None, None
    if parts[:2] == ["battle", "retreat-announce"] and len(parts) > 2:
        return "combat", "combat.retreat_announce", parts[2], None, None, None
    if parts[:2] == ["battle", "retreat"] and len(parts) > 3:
        return "combat", "combat.retreat", parts[2], None, parts[3], None
    if label == "invasion:begin":
        return "combat", "invasion.begin", active, None, after.active_system, None
    if label == "invasion:commit":
        return "combat", "invasion.commit", active, None, after.active_system, None
    if parts[:2] == ["invasion", "declare"] and len(parts) > 3:
        # R_coexistence 12-15: a chosen ground combat (target, planet, system).
        return "combat", "invasion.declare", active, parts[3], parts[2], after.active_system
    if head == "space-cannon" and len(parts) > 2 and parts[1] == "fire":
        return "combat", "spacecannon.fire", parts[2], None, None, None
    return None


def _battle_where(combat: ActiveCombat) -> str:
    """Miejsce walki do opisu: id planety (walka naziemna) albo ``"space"``."""
    return combat.planet or "space"


def _battle_summary(combat: ActiveCombat) -> list[ActivityFact]:
    """Podsumowanie zakończonej walki: łączne straty stron z całego logu rund (``units`` < 0)."""
    totals: dict[str, dict[str, int]] = {}
    for entry in combat.log:
        for pid, by_type in dict(entry.get("losses") or {}).items():
            side = totals.setdefault(str(pid), {})
            for base_type, count in dict(by_type).items():
                side[str(base_type)] = side.get(str(base_type), 0) + int(count)
    # Wynik: zwycięzca (player_id; None przy remisie), "winner"/"draw" i liczba rund (delta).
    facts: list[ActivityFact] = [
        ActivityFact(
            type="battle_result", player_id=combat.winner,
            detail=combat.outcome or "draw", delta=combat.round,
        )
    ]
    for pid in (combat.attacker, combat.defender):
        for base_type, count in sorted(totals.get(pid, {}).items()):
            if count > 0:
                facts.append(
                    ActivityFact(type="units", player_id=pid, value=base_type, delta=-count)
                )
    # T-0561: a retreat-ended draw (Skilled Retreat) names who withdrew and where,
    # so the Chronicle can tell a withdrawal from a real mutual destruction.
    for pid, destination in sorted(combat.retreated.items()):
        facts.append(ActivityFact(type="battle_retreat", player_id=pid, value=destination))
    return facts


def _entry_base(before: GameState | None, after: GameState) -> dict[str, Any]:
    """Shared fields of every activity entry: round, phase, turn holder, tactical step.

    The turn holder is read from ``before`` (the state the commit happened in), falling back
    to ``after`` when there is no prior snapshot; it is set only in the action phase. The
    step is the tactical-action step already in force (the activating commit overrides it
    to ``ACTIVATION`` because it starts the step machine).
    """
    source = before if before is not None else after
    in_action = source.phase is Phase.ACTION
    step = source.tactical_step
    return {
        "round": after.round_number,
        "phase": after.phase.value,
        "turn_player": _active(before, after) if in_action else None,
        "step": step.value if in_action and step is not None else None,
    }


def _combat_named(
    label: str, parts: list[str], before: GameState | None, after: GameState,
    facts: list[ActivityFact],
) -> Activity | None:
    """Wpisy walki/inwazji z NAZWĄ zdarzenia zamiast anonimowego „misc/update".

    Kroki techniczne walki (rzut, przypisanie strat, AFB, bombardowanie, Space Cannon Defense,
    Establish Control) są ciche, dopóki nic nie zmieniły; gdy niosą skutki (straty, przejęte
    planety), wpis dostaje nazwę bitwy/kroku. ``battle:close`` = podsumowanie całej walki.
    """
    base = _entry_base(before, after)
    combat = (before.active_combat if before is not None else None) or after.active_combat
    invasion = (before.invasion if before is not None else None) or after.invasion
    head = parts[0]
    if label == "battle:close" and combat is not None:
        return Activity(
            kind="combat", action="combat.end", actor_id=combat.attacker,
            target_id=combat.defender, subject=_battle_where(combat), detail=combat.position,
            facts=[*_battle_summary(combat), *facts],
            **base,
        )
    if not facts:
        return None
    if head == "battle" and combat is not None and len(parts) > 1 and parts[1] in (
        "afb", "assign", "roll"
    ):
        actor = parts[2] if parts[1] == "assign" and len(parts) > 2 else combat.attacker
        return Activity(
            kind="combat", action="combat.losses", actor_id=actor,
            target_id=combat.defender if actor == combat.attacker else combat.attacker,
            subject=_battle_where(combat), detail=combat.position, facts=facts,
            **base,
        )
    if head == "invasion" and invasion is not None and len(parts) > 1:
        verb = parts[1]
        planet = parts[2] if len(parts) > 2 else None
        action: ActivityAction
        if verb in ("bombard", "bombard-assign"):
            action = "invasion.bombard"
        elif verb.startswith("defense"):
            action = "invasion.defense"
        elif verb == "next":
            action = "invasion.establish"
        else:
            return None
        return Activity(
            kind="combat", action=action, actor_id=invasion.attacker, subject=planet,
            detail=invasion.position, facts=facts,
            **base,
        )
    if head == "space-cannon" and len(parts) > 2 and parts[1] == "assign":
        return Activity(
            kind="combat", action="spacecannon.losses", actor_id=parts[2],
            detail=after.active_system, facts=facts,
            **base,
        )
    return None


def _parse_economy_scoring(
    parts: list[str], active: str | None, after: GameState
) -> _Parsed | None:
    head = parts[0]
    if head == "transaction" and len(parts) > 1:
        # ``transaction:<partner>[:<gracz>]`` - w fazie agendy stroną nie jest aktywny (47.5).
        actor = parts[2] if len(parts) > 2 else active
        return "economy", "transaction", actor, parts[1], None, None
    if head == "transaction-table" and len(parts) > 3 and parts[1] in _TABLE_ACTIONS:
        # Stół transakcji (RULES.md 47.1b): usiadł / umowa bez transakcji (dług, Trade) / wstał.
        # Kładzenie rzeczy i Ready to szczegóły negocjacji - poza feedem.
        return "economy", _TABLE_ACTIONS[parts[1]], parts[2], parts[3], None, None
    if head == "debt" and len(parts) > 2 and "->" in parts[2]:
        left, right = parts[2].split("->", 1)
        action: ActivityAction = "debt.give" if parts[1] == "give" else "debt.return"
        return "economy", action, left, right, None, None
    deal = ":".join(parts[:2])
    if deal in _DEAL_ACTIONS and len(parts) > 3:
        # The feed has no viewer: a private deal shows the two players and that it is private.
        private = "private" if parts[4:] == ["private"] else None
        return "economy", _DEAL_ACTIONS[deal], parts[2], parts[3], None, private
    if label_is(parts, "captured", "return-own") and len(parts) > 3:
        # ``captured:return-own:<gracz>:<etykieta jednostek>`` (R_capture notes/5).
        return "economy", "capture.return_own", parts[2], None, None, parts[3]
    if label_is(parts, "station", "convert") and len(parts) > 3:
        # ``station:convert:<gracz>:<stacja>[:<ile>]`` - wyczerpanie stacji kosmicznej na trade
        # goods (R_space_stations notes/6, R_commodities notes/4).
        return "economy", "station.convert", parts[2], None, parts[3], None
    if label_is(parts, "status", "score") and len(parts) > 2:
        return "scoring", "objective.score", active, None, parts[2], None
    if label_is(parts, "status", "finish-scoring"):
        return "scoring", "scoring.finish", None, None, None, None
    if label_is(parts, "status", "reveal"):
        return "scoring", "objective.reveal", after.speaker_id, None, (
            after.objectives.revealed[-1] if after.objectives.revealed else None
        ), None
    if label_is(parts, "status", "redistribute") and len(parts) > 2:
        return "scoring", "scoring.redistribute", parts[2], None, None, None
    if head == "exploration" and len(parts) > 2:
        if parts[1] == "draw":
            return "exploration", "explore.draw", active, None, parts[2], None
        if parts[1] == "resolve":
            return "exploration", "explore.resolve", active, None, None, parts[2]
    return None


def _parse_agenda(parts: list[str], before: GameState | None, after: GameState) -> _Parsed | None:
    """Faza agendy (RULES.md 51): ujawnienie, głos, wstrzymanie, wynik mówcy, kolejny krok."""
    if parts[0] != "agenda" or len(parts) < 2:
        return None
    verb = parts[1]
    pid = parts[2] if len(parts) > 2 else None
    card = after.agenda.agenda_id if after.agenda is not None else None
    if verb == "reveal":
        return "scoring", "agenda.reveal", after.speaker_id, None, card, None
    if verb == "vote" and pid is not None and after.agenda is not None:
        cast = after.agenda.votes.get(pid)
        votes = str(cast.votes) if cast is not None else None
        return "scoring", "agenda.vote", pid, None, cast.outcome if cast else None, votes
    if verb == "abstain" and pid is not None:
        # PAX 8.14b (T-0413): a player unable to vote lands in ``agenda.blocked``, not
        # ``agenda.abstained``, so the feed must not call them an abstainer.
        was_blocked = (
            before.agenda.blocked
            if before is not None and before.agenda is not None
            else []
        )
        if (
            after.agenda is not None
            and pid in after.agenda.blocked
            and pid not in was_blocked
        ):
            return "scoring", "agenda.cannot_vote", pid, None, None, None
        return "scoring", "agenda.abstain", pid, None, None, None
    if verb == "decide" and pid is not None:
        outcome = after.agenda.resolved_outcome if after.agenda is not None else None
        return "scoring", "agenda.decide", pid, None, outcome, None
    if verb == "discard":
        return "scoring", "agenda.discard", after.speaker_id, None, None, None
    if verb == "continue":
        step = after.agenda.step.value if after.agenda is not None else ""
        return "scoring", "agenda.next", after.speaker_id, None, step, None
    if verb == "rider" and pid is not None:
        # R_agenda_phase notes/9: which of the player's successful riders resolved first.
        fresh = _new_rider_notes(before, after) if before is not None else []
        card = fresh[0][2] if fresh else None
        return "scoring", "agenda.rider", pid, None, card, None
    if verb == "law-token" and pid is not None:
        # PAX Absol law-token spend (``core.law_tokens.spend``): the label names the spender,
        # who may be a non-active player.
        return "misc", "update", pid, None, None, None
    del before
    return None


def label_is(parts: list[str], head: str, verb: str) -> bool:
    return len(parts) > 1 and parts[0] == head and parts[1] == verb


def _borrowed_texts(state: GameState) -> dict[str, dict[str, str]]:
    """Per player: component whose text they borrow -> the proxy leader that lends it (Ssruu -
    another player's agent or relic agent, RULES.md 62.22); their own relics are not borrowed."""
    return {
        pid: {
            component: via
            for component, via in {
                **relic_actions.relic_proxies(state, pid), **rules_hooks.leader_proxies(state, pid)
            }.items()
            if component not in player.relics
        }
        for pid, player in state.players.items()
    }


def _exhausted(state: GameState, player_id: str, component: str) -> bool:
    player = state.players.get(player_id)
    return player is not None and (
        player.leader_states.get(component) == "exhausted"
        or component in player.exhausted_relics
    )


# Facts that say a component was USED. Others only mention one (``offer_lapsed``: nothing was used).
_USE_FACTS: frozenset[str] = frozenset(
    {"ability_used", "effect", "laws_blanked", "commodities_as_tg", "card_reveal_source"}
)


def _used_via(
    fact: ActivityFact,
    component: str,
    borrowed: dict[str, dict[str, str]],
    before: GameState,
    after: GameState,
) -> str | None:
    """The proxy leader used for ``component`` in this commit, read from the exhausted cards.

    A note or an effect names the player it helps, who may differ from the player who used the
    agent: on a requested deal (54.15 g) the owner exhausts their own agent although the Yssaril
    asked. So the card that became exhausted decides, not the player of the fact. A later step of
    the same use (nothing newly exhausted) counts as borrowed only when nobody's own card can
    explain it.
    """
    proxies = [(pid, texts[component]) for pid, texts in borrowed.items() if component in texts]
    if not proxies:
        return None

    def newly(pid: str, card: str) -> bool:
        return _exhausted(after, pid, card) and not _exhausted(before, pid, card)

    used = [(pid, via) for pid, via in proxies if newly(pid, via)]
    if any(newly(pid, component) for pid in after.players):
        # The copy and the agent itself in one commit: the note written at the use names its user;
        # an effect names only the player it helps, so it keeps the plain name.
        mine = dict(used).get(fact.player_id or "")
        return mine if fact.type == "ability_used" else None
    if used:
        return used[0][1]
    if fact.type == "card_reveal_source" or any(
        _exhausted(state, pid, component) for state in (before, after) for pid in after.players
    ):
        return None
    return next((via for pid, via in proxies if _exhausted(after, pid, via)), None)


def _with_borrowed(
    facts: list[ActivityFact],
    borrowed: dict[str, dict[str, str]],
    before: GameState,
    after: GameState,
) -> list[ActivityFact]:
    """Facts that say a component (``<category>:<id>``) was used, with ``via`` filled (T-0907)."""
    marked: list[ActivityFact] = []
    for fact in facts:
        parts = (fact.value or "").split(":")
        via = None
        if len(parts) > 1 and fact.type == "queued_played":  # its player is the one who used it
            via = borrowed.get(fact.player_id or "", {}).get(parts[1])
        elif len(parts) > 1 and fact.type in _USE_FACTS:
            via = _used_via(fact, parts[1], borrowed, before, after)
        marked.append(fact.model_copy(update={"via": via}) if via else fact)
    return marked


def _parse(label: str, before: GameState | None, after: GameState) -> _Parsed | None:
    parts = label.split(":")
    active = _active(before, after)
    for parsed in (
        _parse_flow(label, parts, active, after, before),
        _parse_strategy(parts),
        _parse_tactical(parts, active),
        _parse_combat(label, parts, active, before, after),
        _parse_economy_scoring(parts, active, after),
        _parse_agenda(parts, before, after),
    ):
        if parsed is not None:
            return parsed
    return None


def _phase_change_facts(before: GameState, after: GameState) -> list[ActivityFact]:
    """A phase (or round) change that happened inside a commit of its own (T-0276).

    Automatic advance runs inside ``step_settle`` after the closing action, so the feed must read
    the change from the state diff, not from the commit label. ``value`` = the new phase;
    ``detail`` = the round when the round also changed (rendered as "Round 3 begins").
    """
    if before.phase is after.phase and before.round_number == after.round_number:
        return []
    round_changed = before.round_number != after.round_number
    return [
        ActivityFact(
            type="phase_started",
            value=after.phase.value,
            detail=str(after.round_number) if round_changed else None,
        )
    ]


# Steps named in the feed when the closing "next step" passed over them (Space Cannon is not one
# of them: nobody expects it, and it has its own entries when somebody fires).
_SKIPPABLE_STEPS = (TacticalStep.SPACE_COMBAT, TacticalStep.INVASION, TacticalStep.PRODUCTION)

# The active player's own ways out of a tactical action ("Next step", "End action", "End turn").
# Undo, the host's skips and effects that end the turn (Nullification Field, Minister of Peace)
# clear the step too, but there nobody finished anything. The bot engine labels the same moves
# ``bot:<action kind>`` (``engine.actions.step_label``); its "next step" is the same
# ``tactical.advance_guided``, so it passes over empty steps like the player's.
_NEXT_STEP_LABELS = ("tactical:step", "bot:tactical_next")
_TACTICAL_FINISH_LABELS = (
    *_NEXT_STEP_LABELS, "tactical:end", "bot:tactical_end",
    "turn:end", "turn:end-blocked", "bot:turn_end",
)


def _tactical_finished_facts(
    label: str, before: GameState, after: GameState
) -> list[ActivityFact]:
    """The end of a tactical action (T-0881), read from the step machine: before = in a step,
    after = none, in a commit of ``_TACTICAL_FINISH_LABELS``.

    Only "next step" (``tactical.advance_skipping_empty``) passes over steps because they are
    empty; any other end leaves them by choice or by force, so it names none.
    """
    # shortcut: steps skipped by an earlier commit of the same action (Move -> Invasion) are not
    # named, the state keeps no trace of them. Needs a field in GameState if that is ever wanted.
    left = before.tactical_step
    if left is None or after.tactical_step is not None or label not in _TACTICAL_FINISH_LABELS:
        return []
    if movement.ships_arrived(before):
        ships = "moved"
    else:
        ships = "none_arrived" if before.tactical_moved else "not_moved"
    order = list(TacticalStep)
    skipped = [
        step.value for step in _SKIPPABLE_STEPS
        if label in _NEXT_STEP_LABELS and order.index(step) > order.index(left)
    ]
    return [
        ActivityFact(
            type="tactical_finished",
            player_id=before.active_player_id,
            value=ships,
            detail=",".join(skipped) or None,
        )
    ]


def _facts(before: GameState | None, after: GameState) -> list[ActivityFact]:
    """Skutki widoczne w różnicy stanów (VP, technologie, planety, TG)."""
    if before is None:
        return []
    facts: list[ActivityFact] = []
    for pid, new in after.players.items():
        old = before.players.get(pid)
        if old is None:
            continue
        if new.victory_points != old.victory_points:
            facts.append(
                ActivityFact(
                    type="vp",
                    player_id=pid,
                    delta=new.victory_points - old.victory_points,
                )
            )
        if new.trade_goods != old.trade_goods:
            facts.append(
                ActivityFact(type="tg", player_id=pid, delta=new.trade_goods - old.trade_goods)
            )
        for tech in new.technologies:
            if tech not in old.technologies:
                facts.append(ActivityFact(type="tech", player_id=pid, value=tech))
        for tech in old.technologies:
            if tech not in new.technologies:  # zwrot do talii (Genetic Memory, Divert Funding)
                facts.append(ActivityFact(type="tech_lost", player_id=pid, value=tech))
        for planet in new.controlled_planets:
            if planet not in old.controlled_planets:
                facts.append(ActivityFact(type="planet_gained", player_id=pid, value=planet))
        for planet in old.controlled_planets:
            if planet not in new.controlled_planets:
                facts.append(ActivityFact(type="planet_lost", player_id=pid, value=planet))
    card_facts = public_card_facts(before, after)
    facts.extend(card_facts)
    facts.extend(_resource_facts(before, after, card_facts))
    facts.extend(_debt_facts(before, after))
    facts.extend(_promise_facts(before, after))
    facts.extend(_unit_facts(before, after))
    facts.extend(_repair_facts(before, after))
    facts.extend(_tech_exhaust_facts(before, after))
    facts.extend(_tech_ready_facts(before, after))
    facts.extend(_destruction_facts(before, after))
    facts.extend(_supernova_facts(before, after))
    facts.extend(_table_facts(before, after))
    facts.extend(_rider_result_facts(before, after))
    facts.extend(_hero_area_facts(before, after, facts))
    facts.extend(_pax_action_card_facts(before, after))
    facts.extend(_legendary_ability_facts(before, after))
    facts.extend(_tarrock_result_facts(before, after))
    facts.extend(_pax_hack_overrule_facts(before, after))
    facts.extend(_objective_scored_planet_facts(before, after))
    return facts


def _pax_action_card_facts(before: GameState, after: GameState) -> list[ActivityFact]:
    """PAX action cards (T-0204): Confusing Legal Text's top voter and the Bombardment planets.

    ``role_declared``: the player the card makes the top voter (``proponent``) of ``detail`` (the
    outcome) for the rest of the agenda. ``planet_exhausted``: one per planet the card's hits
    exhausted (the owner is the fact's player, the roll is already in the entry).
    """
    facts: list[ActivityFact] = []
    seen = {
        (str(effect.owner), str(effect.data.get("role")), str(effect.data.get("outcome")))
        for effect in before.active_effects
        if effect.key == ROLE_EFFECT
    }
    for effect in after.active_effects:
        if effect.key != ROLE_EFFECT:
            continue
        key = (str(effect.owner), str(effect.data.get("role")), str(effect.data.get("outcome")))
        if key in seen:
            continue
        facts.append(
            ActivityFact(
                type="role_declared", player_id=str(effect.owner),
                value=str(effect.data.get("role")), detail=str(effect.data.get("outcome")),
            )
        )
    roll = after.table_roll
    previous = before.table_roll
    if (
        roll is not None
        and roll.get("kind") == "tactical_bombardment"
        and (previous is None or previous.get("seq") != roll.get("seq"))
    ):
        facts.extend(_exhausted_planet_facts(before, after))
    # PAX Ancient Burial Sites (T-0652): every player's newly exhausted planets.
    if after.decks.content_set == variants.PAX and _card_was_played(
        before, after, _PAX_ABS_CARD
    ):
        facts.extend(_exhausted_planet_facts(before, after))
    return facts


def _exhausted_planet_facts(
    before: GameState, after: GameState, players: tuple[str, ...] | None = None
) -> list[ActivityFact]:
    """Facts for planets players newly exhausted (``players`` = only those; all when None)."""
    facts: list[ActivityFact] = []
    for pid in (tuple(after.players) if players is None else players):
        old = before.players.get(pid)
        new = after.players.get(pid)
        if old is None or new is None:
            continue
        for planet in new.exhausted_planets:
            if planet not in old.exhausted_planets:
                facts.append(
                    ActivityFact(type="planet_exhausted", player_id=pid, value=planet)
                )
    return facts


def _rider_notes(state: GameState) -> list[tuple[Any, str, str, str, bool]]:
    """Settled riders of the phase so far: ``(agenda number, player, card, predicted, correct)``.

    The agenda history records every rider after its settlement (public: "predict aloud"), so a
    difference between two snapshots is exactly the riders just resolved.
    """
    agenda = state.agenda
    found: list[tuple[Any, str, str, str, bool]] = []
    for entry in agenda.history if agenda is not None else []:
        for rider in entry.get("riders", []):
            found.append(
                (
                    entry.get("number"),
                    str(rider.get("player")),
                    str(rider.get("card")),
                    str(rider.get("predicted")),
                    bool(rider.get("correct")),
                )
            )
    return found


def _new_rider_notes(
    before: GameState, after: GameState
) -> list[tuple[Any, str, str, str, bool]]:
    """Riders resolved between the two snapshots (unchanged notes are matched away)."""
    seen = Counter(_rider_notes(before))
    fresh: list[tuple[Any, str, str, str, bool]] = []
    for note in _rider_notes(after):
        if seen[note] > 0:
            seen[note] -= 1
            continue
        fresh.append(note)
    return fresh


def _rider_result_facts(before: GameState, after: GameState) -> list[ActivityFact]:
    """Riders resolved after an agenda outcome (R_agenda_phase notes/8-9).

    ``delta`` is 1 for a correct prediction, 0 for a miss; ``detail`` is the predicted outcome.
    """
    return [
        ActivityFact(
            type="rider_settled", player_id=player, value=card,
            detail=predicted, delta=1 if correct else 0,
        )
        for _number, player, card, predicted, correct in _new_rider_notes(before, after)
    ]


def _is_hero_card(card: str | None) -> bool:
    """Karta bohatera (``<frakcja>hero``, ``xxchahero-te``) - po samym id, bez rejestru."""
    return bool(card) and "hero" in str(card)


def _hero_area_facts(
    before: GameState, after: GameState, facts: list[ActivityFact]
) -> list[ActivityFact]:
    """Gdzie na planszy zadziałał bohater (RULES.md 64.4): systemy, w których zmieniła się liczba
    jednostek graczy albo zniknął żeton dowodzenia - tylko we wpisie z użyciem bohatera (purge,
    dołączenie albo nowy efekt ``leaders:<bohater>`` — karta trwająca do końca rundy, np. Time
    Warp), żeby efekt animacji trafił w miejsce zdolności (Sol, Argent, L1Z1X, Saar...)."""
    used = any(
        (f.type == "leader" and f.detail == "purged" and _is_hero_card(f.value))
        or (f.type == "attached" and _is_hero_card(f.value))
        # A hero whose purge waits for the end of the round has no purge fact on its ACTION:
        # its own new effect is the use (and the marker), so the use entry names the areas.
        or (
            f.type == "effect"
            and (f.value or "").startswith("leaders:")
            and _is_hero_card(f.value)
        )
        for f in facts
    )
    if not used:
        return []
    out: list[ActivityFact] = []
    hero_user = next(
        (f.player_id for f in facts
         if f.type in ("leader", "attached") and _is_hero_card(f.value) and f.player_id),
        None,
    )
    # A hero effect that changes no units names its systems itself (Time Warp, RULES.md 62.21).
    known = {effect.id for effect in before.active_effects}
    for effect in after.active_effects:
        if effect.id in known:
            continue
        areas = effect.data.get("areas") or {}  # {position: what happens there}
        for position, detail in sorted(dict(areas).items()):
            out.append(ActivityFact(
                type="area", player_id=effect.owner or hero_user, value=str(position),
                detail=str(detail or "effect"),
            ))
        for planet in effect.data.get("planets") or ():  # the exact planet (Devour World)
            out.append(ActivityFact(type="hero_planet", player_id=effect.owner or hero_user,
                                    value=str(planet)))
        # A hero that places ground forces names the planets AND how many it placed there
        # (Yin's Quantum Dissemination, RULES.md 64.4): the hero mark draws that many real units
        # instead of everything already standing on the planet.
        for planet, count in sorted(dict(effect.data.get("hero_units") or {}).items()):
            out.append(ActivityFact(
                type="hero_planet", player_id=effect.owner or hero_user,
                value=str(planet), delta=int(count),
            ))
        # L1Z1X's Helmsman names the ships that really moved into the chosen system (RULES.md
        # 64.4): the hero mark draws those sprites instead of the ones already standing there.
        for base_type, count in sorted(dict(effect.data.get("hero_ships") or {}).items()):
            out.append(ActivityFact(
                type="hero_ship", player_id=effect.owner or hero_user,
                value=str(base_type), delta=int(count),
            ))
    # Multiverse Shift (RULES.md 62.20): frontier tokens placed / waiting to be explored.
    for position in _placed_frontier(before, after):
        out.append(ActivityFact(type="area", player_id=hero_user, value=position,
                                detail="frontier"))
    ex = after.exploration
    if ex is not None and ex.player_id == hero_user:
        exploring = ([ex.position] if ex.current is not None and not ex.current.planet else [])
        for position in [*exploring, *ex.frontier_queue]:
            out.append(ActivityFact(type="area", player_id=hero_user, value=position,
                                    detail="explore"))
    for position in sorted(set(before.systems) | set(after.systems)):
        old, new = before.systems.get(position), after.systems.get(position)
        for pid in sorted(after.players):
            diff = _units_in(new, pid) - _units_in(old, pid)
            if diff:
                detail = "gain" if diff > 0 else "loss"
                out.append(ActivityFact(type="area", player_id=pid, value=position, detail=detail))
            old_tokens = old.command_tokens.count(pid) if old else 0
            new_tokens = new.command_tokens.count(pid) if new else 0
            if new_tokens < old_tokens:
                out.append(
                    ActivityFact(type="area", player_id=pid, value=position, detail="token_removed")
                )
    return out


def _units_in(system: SystemState | None, pid: str) -> int:
    """Liczba jednostek gracza w systemie (kosmos + planety)."""
    if system is None:
        return 0
    total = sum(system.space_units.get(pid, {}).values())
    for owners in system.planet_units.values():
        total += sum(owners.get(pid, {}).values())
    return total


def _breakthrough_id(faction: str | None) -> str | None:
    """Id of the faction's breakthrough (the same as ``breakthroughId`` in web-data).

    The feed and the key-moment scene name the card, so the fact carries its id. The static
    data registry is bound to the game (``rules_hooks.bind_registry``); without it (a pure feed
    test) we return None — the frontend then shows the old, generic line.
    """
    registry = rules_hooks.bound_registry()
    if registry is None or faction is None:
        return None
    breakthrough = registry.breakthrough_for_faction(faction)
    return breakthrough.id if breakthrough is not None else None


def _copy_counter(
    copies: dict[str, Counter[int]], relic_id: str
) -> Counter[int]:
    """Copy numbers of ``relic_id`` in one snapshot, as a multiset (T-0245)."""
    return copies.get(relic_id, Counter())


def _promise_facts(before: GameState, after: GameState) -> list[ActivityFact]:
    """Texts of promises given, kept, broken or shown (RULES.md 47.9) - public ones only.

    The feed has no viewer, so a private promise gives no fact until its holder shows the text
    (and its debt lives in a ledger ``_debt_facts`` never reads).
    """
    old = {p.id: (p.state, p.revealed) for p in before.promises}
    return [
        ActivityFact(type="promise", player_id=p.giver, value=p.holder, detail=p.text)
        for p in after.promises
        if p.text
        and (not p.private or p.revealed)
        and old.get(p.id) != (p.state, p.revealed)
        and (p.id not in old or p.state != "open")  # an Undo that reopens it is no news
    ]


def _debt_facts(before: GameState, after: GameState) -> list[ActivityFact]:
    """Debt-token changes (RULES.md 47.1c/47.3): one fact per issuer/holder/kind change.

    A promise row exchanged at the table lands as debt tokens, so the feed shows the debt fact
    alongside the transaction entry. Old (flat) values are read as the ``tg`` kind.
    """
    def kinds(raw: object) -> dict[str, int]:
        if isinstance(raw, dict):
            return {str(k): int(v) for k, v in raw.items()}
        return {"tg": int(raw)} if isinstance(raw, int) else {}

    facts: list[ActivityFact] = []
    for holder in sorted(set(before.debt_tokens) | set(after.debt_tokens)):
        old_by = before.debt_tokens.get(holder, {})
        new_by = after.debt_tokens.get(holder, {})
        for issuer in sorted(set(old_by) | set(new_by)):
            old = kinds(old_by.get(issuer))
            new = kinds(new_by.get(issuer))
            for kind in sorted(set(old) | set(new)):
                delta = new.get(kind, 0) - old.get(kind, 0)
                if delta:
                    facts.append(
                        ActivityFact(
                            type="debt", player_id=issuer, value=holder,
                            detail=kind, delta=delta,
                        )
                    )
    return facts


def _resource_facts(
    before: GameState, after: GameState, card_facts: list[ActivityFact]
) -> list[ActivityFact]:
    """Zasoby i komponenty graczy: commodities, żetony dowodzenia, ręce (tylko LICZBY), liderzy.

    Ręce są prywatne, więc ujawniamy wyłącznie zmianę liczby kart (kto dobrał/oddał), nigdy
    ich zawartość. Spadek liczby kart akcji pomijamy, gdy ten gracz właśnie zagrał kartę
    (to pokazuje już fakt ``action_card``).
    """
    facts: list[ActivityFact] = []
    played = {f.player_id for f in card_facts if f.type == "action_card"}
    for pid, new in after.players.items():
        old = before.players.get(pid)
        if old is None:
            continue
        if new.commodities != old.commodities:
            facts.append(
                ActivityFact(
                    type="commodities", player_id=pid, delta=new.commodities - old.commodities
                )
            )
        for pool in ("tactical_cc", "fleet_cc", "strategic_cc"):
            diff = getattr(new, pool) - getattr(old, pool)
            if diff:
                facts.append(ActivityFact(type="cc", player_id=pid, value=pool, delta=diff))
        for hand in ("action_cards", "promissory_notes", "secret_objectives"):
            diff = len(getattr(new.private, hand)) - len(getattr(old.private, hand))
            if diff == 0 or (diff < 0 and hand == "action_cards" and pid in played):
                continue
            facts.append(ActivityFact(type="hand", player_id=pid, value=hand, delta=diff))
        # Relics are compared as MULTISETS: two Shard of the Throne copies are two
        # cards, so gaining or losing one of them must show up, not only the first
        # (T-0245). ``relic_copies`` names the physical copy that moved; a transfer
        # gives the receiver the same number, so both entries describe that card.
        old_relics = Counter(old.relics)
        new_relics = Counter(new.relics)
        old_copies = {r: Counter(n) for r, n in old.relic_copies.items()}
        new_copies = {r: Counter(n) for r, n in new.relic_copies.items()}
        placed_gained = Counter(new.placed_relics) - Counter(old.placed_relics)
        for relic, count in (new_relics - old_relics).items():
            before_copies = _copy_counter(old_copies, relic)
            after_copies = _copy_counter(new_copies, relic)
            numbers = sorted((after_copies - before_copies).elements())
            for index in range(count):
                facts.append(
                    ActivityFact(
                        type="relic", player_id=pid, value=relic, detail="gained",
                        copy_number=numbers[index] if index < len(numbers) else None,
                    )
                )
        for relic, count in (old_relics - new_relics).items():
            before_copies = _copy_counter(old_copies, relic)
            after_copies = _copy_counter(new_copies, relic)
            numbers = sorted((before_copies - after_copies).elements())
            # A card placed next to the board (Luxarch Treatise) left the play area but
            # is not lost (C_relics "Luxarch Treatise"); the feed says so.
            placed = placed_gained.get(relic, 0) > 0
            for index in range(count):
                facts.append(
                    ActivityFact(
                        type="relic", player_id=pid, value=relic,
                        detail="placed" if placed else "lost",
                        copy_number=numbers[index] if index < len(numbers) else None,
                    )
                )
        for relic in old.placed_relics:
            if relic not in new.placed_relics:
                # A card that was next to the board is purged at the end of the action: visible.
                facts.append(
                    ActivityFact(
                        type="relic", player_id=pid, value=relic, detail="purged"
                    )
                )
        for relic in new.exhausted_relics:
            if relic not in old.exhausted_relics and relic in new.relics:
                facts.append(
                    ActivityFact(type="relic", player_id=pid, value=relic, detail="exhausted")
                )
        for relic in old.exhausted_relics:
            # A relic that left play is "lost", not "readied": suppress the ready fact then.
            if relic not in new.exhausted_relics and relic in new.relics:
                facts.append(
                    ActivityFact(type="relic", player_id=pid, value=relic, detail="ready")
                )
        for card in new.frontier_cards:
            if card not in old.frontier_cards:
                facts.append(ActivityFact(type="frontier_card", player_id=pid, value=card))
        for leader, state in new.leader_states.items():
            if old.leader_states.get(leader) != state:
                facts.append(ActivityFact(type="leader", player_id=pid, value=leader, detail=state))
        for leader in sorted(set(new.leader_trade_goods) | set(old.leader_trade_goods)):
            diff = new.leader_trade_goods.get(leader, 0) - old.leader_trade_goods.get(leader, 0)
            if diff:
                facts.append(
                    ActivityFact(type="leader_tg", player_id=pid, value=leader, delta=diff)
                )
        if new.breakthrough_unlocked and not old.breakthrough_unlocked:
            facts.append(
                ActivityFact(
                    type="breakthrough_unlocked",
                    player_id=pid,
                    value=_breakthrough_id(new.faction),
                )
            )
        for number in new.strategy_cards:
            if number not in old.strategy_cards:
                facts.append(
                    ActivityFact(type="strategy_card_gained", player_id=pid, value=str(number))
                )
        # A card taken back during the strategy phase (Public Disgrace).
        if before.phase is Phase.STRATEGY and after.phase is Phase.STRATEGY:
            facts.extend(
                ActivityFact(type="strategy_card_returned", player_id=pid, value=str(number))
                for number in old.strategy_cards
                if number not in new.strategy_cards
            )
    # PAX Absol 8.23/84.1d/81.6a (T-0189): a strategy card in the common play area exhausted by an
    # agenda (its trade goods first go back to the supply) and readied in status step 6. It has no
    # owner, so the fact carries no player; ``detail = "trade_goods"`` marks the 8.23 return.
    for number in after.exhausted_pool_strategy_cards:
        if number in before.exhausted_pool_strategy_cards:
            continue
        returned = before.strategy_card_tg.get(number, 0) > 0
        facts.append(
            ActivityFact(
                type="strategy_card_exhausted",
                value=str(number),
                detail="trade_goods" if returned else "pool",
            )
        )
    for number in before.exhausted_pool_strategy_cards:
        if number not in after.exhausted_pool_strategy_cards:
            facts.append(
                ActivityFact(type="strategy_card_readied", value=str(number))
            )
    return facts


def _totals(state: GameState, pid: str) -> dict[str, int]:
    """Suma jednostek gracza na całej planszy wg typu bazowego (kosmos + planety)."""
    totals: dict[str, int] = {}
    for system in state.systems.values():
        for unit, count in system.space_units.get(pid, {}).items():
            totals[unit] = totals.get(unit, 0) + count
        for owners in system.planet_units.values():
            for unit, count in owners.get(pid, {}).items():
                totals[unit] = totals.get(unit, 0) + count
    return totals


def _unit_facts(before: GameState, after: GameState) -> list[ActivityFact]:
    """Change in the number of units an owner has on the board (production, losses).

    The neutral group is listed too (R_neutral_units): it has no ``state.players`` entry, yet its
    losses and placements are visible effects (combat, Space Cannon, Bombardment, effects).
    """
    facts: list[ActivityFact] = []
    for pid in [*after.players, NEUTRAL_PLAYER_ID]:
        if pid != NEUTRAL_PLAYER_ID and pid not in before.players:
            continue
        old, new = _totals(before, pid), _totals(after, pid)
        for unit in sorted(set(old) | set(new)):
            diff = new.get(unit, 0) - old.get(unit, 0)
            if diff:
                facts.append(ActivityFact(type="units", player_id=pid, value=unit, delta=diff))
    return facts


def _zone_unit_count(
    system: SystemState, zone: str, player_id: str, base_type: str
) -> int:
    """Units of one type in a zone (space or a planet id)."""
    if zone == "space":
        return int(system.space_units.get(player_id, {}).get(base_type, 0))
    return int(system.planet_units.get(zone, {}).get(player_id, {}).get(base_type, 0))


def _zone_damaged_count(
    system: SystemState, zone: str, player_id: str, base_type: str
) -> int:
    """Damaged units of one type, clipped to the number of units in that zone."""
    raw = int(system.damaged_units.get(zone, {}).get(player_id, {}).get(base_type, 0))
    return max(0, min(raw, _zone_unit_count(system, zone, player_id, base_type)))


def _repair_facts(
    before: GameState, after: GameState
) -> list[ActivityFact]:
    """A damaged unit becoming undamaged (Duranium Armor, status repair) - T-0110.

    A destroyed damaged unit also lowers the damaged count, so the number of UNDAMAGED units
    must grow: ``(old damaged - new damaged) - (old total - new total)``. The status phase
    repairs every unit at once (``damage.repair_all``): like bulk readying, it is not a stream
    of feed facts.
    """
    if before.phase is Phase.STATUS or after.phase is Phase.STATUS:
        return []
    facts: list[ActivityFact] = []
    for position in sorted(set(before.systems) | set(after.systems)):
        old, new = before.systems.get(position), after.systems.get(position)
        if old is None or new is None:
            continue
        zones = set(old.damaged_units) | set(new.damaged_units)
        for zone in sorted(zones):
            players = set(old.damaged_units.get(zone, {})) | set(
                new.damaged_units.get(zone, {})
            )
            for player_id in sorted(players):
                types = set(old.damaged_units.get(zone, {}).get(player_id, {})) | set(
                    new.damaged_units.get(zone, {}).get(player_id, {})
                )
                for base_type in sorted(types):
                    repaired = (
                        _zone_damaged_count(old, zone, player_id, base_type)
                        - _zone_damaged_count(new, zone, player_id, base_type)
                        - max(
                            0,
                            _zone_unit_count(old, zone, player_id, base_type)
                            - _zone_unit_count(new, zone, player_id, base_type),
                        )
                    )
                    if repaired > 0:
                        facts.append(
                            ActivityFact(
                                type="repaired",
                                player_id=player_id,
                                value=base_type,
                                detail=zone,
                                position=position,
                                delta=repaired,
                            )
                        )
    return facts


def _tech_exhaust_facts(
    before: GameState, after: GameState
) -> list[ActivityFact]:
    """A technology the player exhausted (Duranium, Assault Cannon, Transit Diodes, Gravity
    Drive) - T-0110. Readying is a separate fact (:func:`_tech_ready_facts`)."""
    facts: list[ActivityFact] = []
    for player_id, new in after.players.items():
        old = before.players.get(player_id)
        if old is None:
            continue
        for tech in new.exhausted_technologies:
            if tech not in old.exhausted_technologies:
                facts.append(
                    ActivityFact(type="tech_exhausted", player_id=player_id, value=tech)
                )
    return facts


def _tech_ready_facts(before: GameState, after: GameState) -> list[ActivityFact]:
    """A single technology readied during play (Super-Dreadnought II, Bio-Stims).

    The status phase readies every technology at once, so it is not a stream of facts (the same
    rule as repairs).
    """
    if before.phase is Phase.STATUS or after.phase is Phase.STATUS:
        return []
    facts: list[ActivityFact] = []
    for player_id, new in after.players.items():
        old = before.players.get(player_id)
        if old is None:
            continue
        for tech in old.exhausted_technologies:
            if tech not in new.exhausted_technologies:
                facts.append(
                    ActivityFact(type="tech_readied", player_id=player_id, value=tech)
                )
    return facts


def _supernova_facts(before: GameState, after: GameState) -> list[ActivityFact]:
    """Prototype War Sun II (PAX): a system made a supernova for this action (R67.9)."""
    known = {effect.id for effect in before.active_effects}
    return [
        ActivityFact(
            type="supernova",
            player_id=effect.owner,
            position=str(effect.data.get("position") or "") or None,
        )
        for effect in after.active_effects
        if effect.id not in known and effect.key == map_anomalies.SUPERNOVA_EFFECT
    ]


def _dominus_move_active(state: GameState, player_id: str) -> bool:
    """Did this move use the PAX Dominus Orb +1 (it rides the shared one-ship boost slot)?"""
    from src.core import active_effects  # local: keeps the activity import list small

    return bool(active_effects.effects_for(state, player_id, "relics:dominusorb:move"))


def _movement_facts(
    action: str, subject: str | None, actor: str | None, before: GameState | None, after: GameState
) -> list[ActivityFact]:
    """Ruch i desant: jednostki zmieniają miejsce, więc sumy na planszy (``_unit_facts``) są równe.

    ``tactical.move`` (subject = system źródłowy): ubytek statków aktora w źródle ->
    ``moved`` z celem = aktywny system. ``invasion.commit``: przyrost jednostek aktora na
    planetach aktywnego systemu -> ``landed``.
    """
    if before is None or actor is None:
        return []
    facts: list[ActivityFact] = []
    if action == "tactical.move" and subject:
        record = after.last_move
        if record is not None and record.player_id == actor and len(record.route) > 1:
            facts.append(
                ActivityFact(
                    type="move_route", player_id=actor, route=list(record.route),
                    hops=list(record.hops), anomalies=dict(record.anomalies),
                )
            )
            facts.extend(
                ActivityFact(
                    type="carried", player_id=actor, value=item.base_type, delta=item.count,
                    detail=item.from_zone,
                )
                for item in record.cargo
            )
            facts.extend(
                ActivityFact(
                    type="rift_lost", player_id=actor, value=loss.base_type, delta=loss.count,
                    detail=loss.at,
                )
                for loss in record.lost
            )
            facts.extend(
                ActivityFact(
                    type="gravity_drive", player_id=actor, value=base_type,
                    detail=("relics:dominusorb" if _dominus_move_active(after, actor) else None),
                )
                for base_type in record.boosted
            )
        old = before.systems.get(subject)
        new = after.systems.get(subject)
        old_ships = old.space_units.get(actor, {}) if old else {}
        new_ships = new.space_units.get(actor, {}) if new else {}
        for unit in sorted(old_ships):
            gone = old_ships[unit] - new_ships.get(unit, 0)
            if gone > 0:
                facts.append(
                    ActivityFact(
                        type="moved", player_id=actor, value=unit, delta=gone,
                        detail=after.active_system,
                    )
                )
    elif action == "invasion.commit":
        old = before.systems.get(after.active_system or "")
        new = after.systems.get(after.active_system or "")
        if old is not None and new is not None:
            for planet, owners in sorted(new.planet_units.items()):
                before_units = old.planet_units.get(planet, {}).get(actor, {})
                for unit, count in sorted(owners.get(actor, {}).items()):
                    gain = count - before_units.get(unit, 0)
                    if gain > 0:
                        facts.append(
                            ActivityFact(
                                type="landed", player_id=actor, value=unit, delta=gain,
                                detail=planet,
                            )
                        )
    elif action == "spacecannon.fire":
        facts.extend(_cannon_shot_facts(actor, after))
    return facts


def _cannon_shot_facts(actor: str, after: GameState) -> list[ActivityFact]:
    """One ``cannon_shot`` per Space Cannon Offense roll group of the shot just fired, so every
    client can replay it on the board (presentation only)."""
    from src.core import space_cannon  # late: space_cannon pulls in most of the engine

    log = space_cannon.read_log(after)
    entry = log[-1] if log else None
    active = after.active_system
    if entry is None or entry.get("roller") != actor or entry.get("passed") or active is None:
        return []
    return [
        ActivityFact(
            type="cannon_shot", player_id=actor, value=str(entry.get("target") or ""),
            detail=str(roll.get("zone") or "space"), delta=int(roll.get("hits", 0)),
            dice=len(roll.get("dice", [])),
            route=[str(roll.get("position") or active), active],
        )
        for roll in entry.get("rolls", [])
    ]


def _rider_card(key: str) -> str | None:
    """The card of a rider prediction effect: ``action_cards:<card>`` or the Keleres Rider note
    ``promissory_notes:<note>:prediction`` (RULES.md 62.25); else ``None``."""
    if key == ROLE_EFFECT:  # PAX Confusing Legal Text names a role, not a rider
        return None
    if key.startswith("action_cards:"):
        return key.removeprefix("action_cards:")
    parts = key.split(":")
    if len(parts) == 3 and parts[0] == "promissory_notes" and parts[2] == "prediction":
        return parts[1]
    return None


def _keleres_table_facts(before: GameState, after: GameState) -> list[ActivityFact]:
    """Executive Order agenda opened, laws blanked (Law's Order), commodities spendable as trade
    goods (Xander Alexin Victori III) - RULES.md 62.25."""
    facts: list[ActivityFact] = []
    agenda = after.agenda
    if agenda is not None and agenda.executive is not None and (
        before.agenda is None or before.agenda.executive is None
    ):
        facts.append(ActivityFact(type="executive_agenda", player_id=agenda.executive,
                                  value=agenda.agenda_id))
    old_effects = {e.id for e in before.active_effects}
    for effect in after.active_effects:
        if effect.id in old_effects:
            continue
        if effect.data.get(rules_hooks.LAWS_BLANK_FLAG):
            by = effect.data.get("by")
            facts.append(ActivityFact(type="laws_blanked", player_id=str(by) if by else None,
                                      value=effect.key))
        elif effect.data.get("commodities_as_trade_goods"):
            facts.append(ActivityFact(type="commodities_as_tg", player_id=effect.owner,
                                      value=effect.key))
    return facts


def _ocean_facts(before: GameState, after: GameState) -> list[ActivityFact]:
    """Oceanbound and Eanautic (RULES.md 62.26): public cards, where coexistence began (board
    effect) and the mech's dive home."""
    facts: list[ActivityFact] = []
    for pid, new in after.players.items():
        old = before.players.get(pid)
        if old is None:
            continue
        for key in new.ocean_planets:
            if key not in old.ocean_planets:
                position, _, planet = key.partition(":")
                facts.append(ActivityFact(
                    type="coexisting", player_id=pid, value=planet, position=position
                ))
        for card in new.ocean_cards:
            if card not in old.ocean_cards:
                facts.append(ActivityFact(
                    type="ocean_card", player_id=pid, value=card, detail="gained"
                ))
        for card in old.ocean_cards:
            if card not in new.ocean_cards:
                facts.append(ActivityFact(
                    type="ocean_card", player_id=pid, value=card, detail="discarded"
                ))
    known = {effect.id for effect in before.active_effects}
    for effect in after.active_effects:
        if effect.id in known or effect.key != DIVE_EFFECT:
            continue
        areas = {str(v): str(k) for k, v in dict(effect.data.get("areas") or {}).items()}
        facts.append(ActivityFact(
            type="eanautic_dive", player_id=effect.owner,
            value=areas.get("eanautic_from"), detail=areas.get("eanautic_to"),
        ))
    return facts


# Effect the Eanautic leaves when it returns home (``hooks/factions/deepwrought.MECH_MOVE``).
DIVE_EFFECT = "units:deepwrought_mech:move"
# Effect The Icon leaves when produced ships rally elsewhere (``hooks/factions/bastion``).
ICON_EFFECT = "breakthroughs:bastionbt:rally"


def _galvanize_facts(before: GameState, after: GameState) -> list[ActivityFact]:
    """Galvanize tokens placed (RULES.md 62.27): one fact per group that gained tokens, only when
    the number of tokens on the board grew (a token moving with its unit is not a new one)."""
    facts: list[ActivityFact] = []
    new_tokens = galvanize.on_board(after) - galvanize.on_board(before)
    for position, system in sorted(after.systems.items()):
        if new_tokens <= 0:
            break
        old = before.systems.get(position)
        for zone, by_player in sorted(system.galvanized_units.items()):
            for pid, by_type in sorted(by_player.items()):
                for base_type in sorted(by_type):
                    gained = min(new_tokens, galvanize.count(system, zone, pid, base_type) - (
                        galvanize.count(old, zone, pid, base_type) if old else 0
                    ))
                    if gained > 0:
                        new_tokens -= gained
                        facts.append(ActivityFact(
                            type="galvanized", player_id=pid, value=base_type, detail=zone,
                            position=position, delta=gained,
                        ))
    known = {effect.id for effect in before.active_effects}
    for effect in after.active_effects:
        if effect.id in known or effect.key != ICON_EFFECT:
            continue
        areas = {str(v): str(k) for k, v in dict(effect.data.get("areas") or {}).items()}
        facts.append(ActivityFact(
            type="icon_rally", player_id=effect.owner,
            value=areas.get("icon_from"), detail=areas.get("icon_to"),
            units=effect.data.get("units"),
        ))
    return facts


# Effect Ahk Ravin's swap leaves (``hooks/factions/crimson.SWAP_AREAS``).
SWAP_EFFECT = "leaders:crimsonagent:swap"


def _destruction_facts(before: GameState, after: GameState) -> list[ActivityFact]:
    """Ground forces a card kept from being destroyed (X-89 PAX, T-0226a).

    The trace is an ``ActiveEffect`` the one destruction point writes (``destruction.PREVENTED``),
    because the board shows FEWER removals than the effect called for - nothing in the diff would
    name the card's rescue.
    """
    known = {effect.id for effect in before.active_effects}
    return [
        ActivityFact(
            type="destruction_prevented", player_id=effect.owner or None,
            value=str(effect.data.get("planet") or "") or None,
            position=str(effect.data.get("position") or "") or None,
            delta=int(effect.data.get("count") or 0),
            units=effect.data.get("units") or None,
        )
        for effect in after.active_effects
        if effect.id not in known and effect.key == destruction.PREVENTED
    ]


def _breach_facts(before: GameState, after: GameState) -> list[ActivityFact]:
    """Breaches placed / flipped / removed (a flip = one side down, the other up in the same
    system), units destroyed in Ahk Creuxx and ships swapped by Ahk Ravin (RULES.md 62.28)."""
    facts: list[ActivityFact] = []
    for position in sorted({*before.systems, *after.systems}):
        old, new = before.systems.get(position), after.systems.get(position)
        delta = {
            side: breaches.count(new, side) - breaches.count(old, side)
            for side in breaches.SIDES
        }
        for side in breaches.SIDES:
            other = breaches.other_side(side)
            flipped = min(delta[side], -delta[other])
            if flipped > 0:
                facts.append(ActivityFact(
                    type="breach_flipped", value=side, position=position, delta=flipped,
                ))
                delta[side] -= flipped
                delta[other] += flipped
        facts.extend(
            ActivityFact(
                type="breach_placed" if n > 0 else "breach_removed", value=side,
                position=position, delta=abs(n),
            )
            for side, n in delta.items() if n
        )
    known = {effect.id for effect in before.active_effects}
    for effect in after.active_effects:
        if effect.id in known:
            continue
        if effect.key == unit_ops.INTRUDERS_DESTROYED:
            facts.append(ActivityFact(
                type="sundered", player_id=str(effect.data["victim"]),
                position=str(effect.data["position"]), delta=int(effect.data["count"]),
                units=effect.data.get("units"),
            ))
        elif effect.key == SWAP_EFFECT:
            areas = {str(v): str(k) for k, v in dict(effect.data.get("areas") or {}).items()}
            facts.append(ActivityFact(
                type="crimson_swap", player_id=effect.owner,
                value=areas.get("crimson_swap_a"), detail=areas.get("crimson_swap_b"),
                units=effect.data.get("units"),
            ))
    return facts


# Effects the Ral Nel components leave (``hooks/factions/ralnel``, RULES.md 62.29).
SURVIVAL_EFFECT = "abilities:survivalinstinct:moves"
LANDED_EFFECT = "abilities:miniaturization:landed"
DISPATCH_EFFECT = "units:ralnel_flagship:dispatch"


def _ralnel_facts(before: GameState, after: GameState) -> list[ActivityFact]:
    """Survival Instinct ships flying in, structures landed by Miniaturization / Nano-Link Permit
    and Last Dispatch's destroyed ship (RULES.md 62.29) - one fact per new effect entry."""
    facts: list[ActivityFact] = []
    known = {effect.id for effect in before.active_effects}
    for effect in after.active_effects:
        if effect.id in known:
            continue
        if effect.key == SURVIVAL_EFFECT:
            facts.extend(
                ActivityFact(type="survival_instinct", player_id=effect.owner,
                             value=str(move[1]), detail=str(move[0]), delta=int(move[2]))
                for move in effect.data.get("moves") or ()
            )
        elif effect.key == LANDED_EFFECT:
            facts.extend(
                ActivityFact(type="structures_landed", player_id=effect.owner,
                             value=str(item[1]), detail=str(item[0]),
                             position=str(item[2]), delta=int(item[3]))
                for item in effect.data.get("landings") or ()
            )
        elif effect.key == DISPATCH_EFFECT:
            facts.append(ActivityFact(
                type="last_dispatch", player_id=effect.owner,
                value=str(effect.data.get("unit")), detail=str(effect.data.get("victim")),
                position=str(effect.data.get("position")),
            ))
    return facts


# Board effects of the Obsidian (``hooks/factions/firmament``, RULES.md 62.30): the effect's
# ``areas`` = {position: "obsidian_orchestra" | "obsidian_marionette" | "obsidian_seethe"}.
ORCHESTRA_EFFECT = "abilities:bladesorchestra"
SEETHE_EFFECT = "plots:seethe"


def _plot_facts(before: GameState, after: GameState) -> list[ActivityFact]:
    """Plot cards placed / tokens added / revealed, Plots Within Plots scores and a faction flip
    (Firmament -> Obsidian, RULES.md 62.30) - public parts only (a facedown plot has no id)."""
    facts: list[ActivityFact] = []
    for pid, player in after.players.items():
        old_player = before.players.get(pid)
        old_cards = {c.identifier: c for c in (old_player.plots if old_player else [])}
        for card in player.plots:
            old = old_cards.get(card.identifier)
            if old is None:
                facts.append(ActivityFact(type="plot_placed", player_id=pid,
                                          value=str(card.identifier),
                                          detail=card.tokens[0] if card.tokens else None))
                extra = card.tokens[1:]
            else:
                extra = [t for t in card.tokens if t not in old.tokens]
            facts.extend(
                ActivityFact(type="plot_token", player_id=pid, value=str(card.identifier),
                             detail=token)
                for token in extra
            )
            if card.plot is not None and (old is None or old.plot is None):
                facts.append(ActivityFact(type="plot_revealed", player_id=pid, value=card.plot,
                                          delta=card.identifier))
        if old_player is not None and old_player.faction and player.faction and (
            old_player.faction != player.faction
        ):
            facts.append(ActivityFact(type="faction_flipped", player_id=pid,
                                      value=player.faction, detail=old_player.faction,
                                      position=player.home_position))
    known = {effect.id for effect in before.active_effects}
    for effect in after.active_effects:
        if effect.id in known or effect.key not in (ORCHESTRA_EFFECT, SEETHE_EFFECT):
            continue
        planets = [str(p) for p in effect.data.get("planets") or ()]
        facts.extend(
            ActivityFact(type="obsidian_fx", player_id=effect.owner, value=str(position),
                         detail=str(detail), planet=planets[0] if planets else None,
                         units=effect.data.get("units"))
            for position, detail in sorted(dict(effect.data.get("areas") or {}).items())
        )
    for objective, scorers in after.objectives.plot_scored.items():
        old_scorers = before.objectives.plot_scored.get(objective, [])
        for pid in scorers:
            if pid in old_scorers:
                continue
            owner = next((o for o, p in after.players.items() if objective in p.scored_secrets),
                         None)
            facts.append(ActivityFact(type="plot_secret", player_id=pid, value=objective,
                                      detail=owner))
    return facts


def _table_facts(before: GameState, after: GameState) -> list[ActivityFact]:
    """Skutki wspólne dla stołu: prawa, przyczepione karty, cele publiczne, żetony, mówca."""
    facts: list[ActivityFact] = []
    for law, outcome in after.decks.agenda_laws.items():
        if before.decks.agenda_laws.get(law) != outcome:
            facts.append(ActivityFact(type="law_enacted", value=law, detail=outcome))
    for law in before.decks.agenda_laws:
        if law not in after.decks.agenda_laws:
            facts.append(ActivityFact(type="law_repealed", value=law))
    # Rider zagrany: przewidywanie jest jawne („predict aloud") - na co gracz postawił. Also the
    # Keleres Rider note (``promissory_notes:<note>:prediction``) and in an Executive Order agenda.
    old_effects = {e.id for e in before.active_effects}
    for effect in after.active_effects:
        card = _rider_card(effect.key)
        if (
            effect.id not in old_effects
            and card is not None
            and "outcome" in effect.data
            and (after.phase is Phase.AGENDA or after.agenda is not None)
        ):
            facts.append(
                ActivityFact(
                    type="rider", player_id=effect.owner, value=card,
                    detail=str(effect.data["outcome"]),
                )
            )
    facts.extend(_keleres_table_facts(before, after))
    placement = after.agenda_placement
    if placement is not None and (
        before.agenda_placement is None or placement.seq > before.agenda_placement.seq
    ):
        # R_politics/notes/2.1: the table sees which pile each viewed agenda card went to,
        # never the card identities (notes/2) - one fact per pile keeps it that way.
        for pile in ("top", "bottom"):
            count = placement.piles.count(pile)
            if count:
                facts.append(ActivityFact(
                    type="agenda_placement", player_id=placement.owner_id,
                    value=pile, delta=count,
                ))
    for planet, cards in after.planet_attachments.items():
        old_cards = before.planet_attachments.get(planet, [])
        for card in cards:
            if card not in old_cards:
                facts.append(ActivityFact(type="attached", value=card, detail=planet))
    facts.extend(_promissory_trade_facts(before, after))
    facts.extend(_faction_token_facts(before, after))
    facts.extend(_frontier_token_facts(before, after))
    facts.extend(_unit_wormhole_facts(before, after))
    facts.extend(_ocean_facts(before, after))
    facts.extend(_galvanize_facts(before, after))
    facts.extend(_breach_facts(before, after))
    facts.extend(_ralnel_facts(before, after))
    facts.extend(_plot_facts(before, after))
    for objective, scorers in after.objectives.scored.items():
        old_scorers = before.objectives.scored.get(objective, [])
        for pid in set(scorers):
            gained = scorers.count(pid) - old_scorers.count(pid)
            if gained > 0:
                facts.append(ActivityFact(type="objective_scored", player_id=pid, value=objective))
    for position, system in after.systems.items():
        old_system = before.systems.get(position)
        old_tokens = old_system.command_tokens if old_system else []
        for pid in system.command_tokens:
            if system.command_tokens.count(pid) > old_tokens.count(pid):
                facts.append(ActivityFact(type="system_token", player_id=pid, value=position))
    known = {effect.id for effect in before.active_effects}
    for effect in after.active_effects:
        # ``data.silent``: bookkeeping effects (once-per-action marks, board-FX areas) and effects
        # with their own fact (Law's Order, Xander Alexin Victori III) - RULES.md 62.25.
        quiet = effect.data.get("silent") or effect.data.get(rules_hooks.LAWS_BLANK_FLAG) or (
            effect.data.get("commodities_as_trade_goods")
        ) or effect.key == map_anomalies.SUPERNOVA_EFFECT  # has its own "supernova" fact
        if effect.id not in known and not quiet:
            facts.append(
                ActivityFact(
                    type="effect", player_id=effect.owner, value=effect.key, detail=effect.scope
                )
            )
    for entry in after.ability_notes:  # zdolności zastosowane automatycznie (ability_notes)
        if int(entry.get("seq") or 0) > before.ability_note_seq:
            if entry.get("reactions_passed"):
                # T-0333: a settled reaction-pause close - one grouped ``reactions_passed``
                # fact per passer (detail = the pause label), recorded at the close sites in
                # ``reaction_pause``/``reaction_window``; never an ability use, never per-pass.
                label = entry.get("label") or entry.get("detail") or None
                for pid in entry.get("passed") or []:
                    facts.append(
                        ActivityFact(
                            type="reactions_passed", player_id=str(pid),
                            detail=str(label) if label else None,
                        )
                    )
                continue
            if entry.get("secondary_skipped"):
                # T-0422 (RULES.md 30.1a): a respondent skipped because the secondary's token
                # cannot be paid from public information. ``value`` = the card initiative,
                # ``detail`` = the reason code; the feed words it as a cannot-use line.
                facts.append(
                    ActivityFact(
                        type="secondary_skipped", player_id=entry.get("player"),
                        value=entry.get("initiative"), detail=entry.get("reason") or None,
                    )
                )
                continue
            if entry.get("queued_resolved"):
                # T-0353/1: a queued play resolving in this commit - the named play entry.
                facts.append(
                    ActivityFact(
                        type="queued_played", player_id=entry.get("player"),
                        value=entry.get("component"), detail=entry.get("kind") or None,
                    )
                )
                continue
            if entry.get("lapsed"):
                # T-0268: a mandatory offer that can no longer resolve was dropped. `value` =
                # the component, `detail` = the short reason (never an ability use).
                facts.append(
                    ActivityFact(
                        type="offer_lapsed", player_id=entry.get("player"),
                        value=entry.get("component"), detail=entry.get("detail") or None,
                    )
                )
                continue
            facts.append(
                ActivityFact(
                    type="ability_used", player_id=entry.get("player"),
                    value=entry.get("component"), detail=entry.get("detail") or None,
                    position=entry.get("position") or None,
                    planet=entry.get("planet") or None,
                    source_position=entry.get("source_position") or None,
                    units=entry.get("units"),
                    victim=entry.get("victim") or None,
                    lost=entry.get("lost"),
                    marker=entry.get("marker") or None,
                )
            )
    if after.speaker_id != before.speaker_id and after.speaker_id:
        facts.append(ActivityFact(type="speaker", player_id=after.speaker_id))
    if after.custodians_removed and not before.custodians_removed:
        facts.append(ActivityFact(type="custodians_removed"))
    if before.custodians_removed and not after.custodians_removed:
        facts.append(ActivityFact(type="custodians_returned"))
    placed_before = (
        before.setup.custodians_placed if before.setup is not None else True
    )
    placed_after = after.setup.custodians_placed if after.setup is not None else True
    if not placed_before and placed_after:
        facts.append(ActivityFact(type="custodians_placed"))
    if after.fracture.in_play and not before.fracture.in_play:
        # The Fracture weszła do gry (rzut po przełomie, efekt karty, God-Mode) — RULES.md 64.
        facts.append(ActivityFact(type="fracture_entered", player_id=after.fracture.entered_by))
    for position, tile in sorted(after.replaced_tiles.items()):
        if before.replaced_tiles.get(position) != tile:  # Nova Seed: kafel -> supernowa
            old_system = before.systems.get(position)
            old_tile = old_system.system_id if old_system is not None else ""
            facts.append(
                ActivityFact(type="tile_replaced", value=position, detail=f"{old_tile}>{tile}")
            )
    for position, system in sorted(after.systems.items()):
        old_system = before.systems.get(position)
        gone_before = set(old_system.destroyed_planets) if old_system is not None else set()
        for planet in system.destroyed_planets:
            if planet not in gone_before:  # Stellar Converter / The Silver Flame
                facts.append(ActivityFact(type="planet_destroyed", value=planet, detail=position))
    if after.winner_id and not before.winner_id:
        facts.append(ActivityFact(type="winner", player_id=after.winner_id))
    known = {e.player_id for e in before.eliminated_players}
    for gone in after.eliminated_players:
        if gone.player_id not in known:  # R_elimination: gracz odpada z gry
            facts.append(
                ActivityFact(
                    type="eliminated", player_id=gone.player_id, value=gone.faction,
                    detail=gone.display_name or None,
                )
            )
    return facts


def _promissory_trade_facts(
    before: GameState, after: GameState
) -> list[ActivityFact]:
    """R_promissory_notes/notes/3.1: "a promissory note was traded" is public.

    The note's identity may stay hidden (notes/3), so the fact carries no card id - EXCEPT when
    the traded note must be played immediately (Alliance, Support for the Throne: notes/3.2):
    it is then already in the play area (public), and the existing chip describes it.
    """
    new_deals = after.chronicle.deals[len(before.chronicle.deals):]
    facts: list[ActivityFact] = []
    for deal in new_deals:
        if not deal.get("note"):
            continue
        parties = (str(deal.get("a", "")), str(deal.get("b", "")))
        new_in_play = [
            note
            for pid in parties
            if pid in after.players and pid in before.players
            for note in after.players[pid].promissory_notes_in_play
            if note not in before.players[pid].promissory_notes_in_play
        ]
        facts.append(ActivityFact(
            type="promissory_traded", player_id=parties[0], detail=parties[1],
            value=new_in_play[0] if len(new_in_play) == 1 else None,
        ))
    return facts


def _placed_frontier(before: GameState, after: GameState) -> list[str]:
    """Systems where a frontier token appeared (Multiverse Shift, RULES.md 62.20)."""
    return sorted(
        position for position, system in after.systems.items()
        if system.frontier_token
        and not (before.systems.get(position) is not None
                 and before.systems[position].frontier_token)
    )


def _frontier_token_facts(before: GameState, after: GameState) -> list[ActivityFact]:
    """ONE fact "frontier_tokens" (delta = how many were placed) - not one line per system."""
    placed = _placed_frontier(before, after)
    return [ActivityFact(type="frontier_tokens", delta=len(placed))] if placed else []


# Discordant Stars legendaries (R60 60.7, T-0551/T-0552): one feed line per use, derived
# from the exhausted-card diff of the same commit - Silence's placement also shows as a
# ``units`` fact, Echo's as ``frontier_tokens``, but Domna's ship move nets to zero in
# both, so the use itself must name the systems. Tarrock's prediction is public ("aloud",
# R60 60.7): the fact carries the predicted outcome; Prism's carries the purged|gained pair
# (the plain ``tech``/``tech_lost`` facts ride along).
_DS_LEGENDARY_ABILITIES = frozenset({"silence", "echo", "domna", "prism", "tarrock"})


def _space_ship_count(system: SystemState | None, pid: str, base_type: str) -> int:
    return system.space_units.get(pid, {}).get(base_type, 0) if system is not None else 0


def _legendary_ability_facts(before: GameState, after: GameState) -> list[ActivityFact]:
    """A use of a DS legendary ability (Silence / Echo / Domna / Prism / Tarrock, R60 60.7):
    the card newly exhausted in this commit, with the system its effect landed in read from
    the board diff (the cruiser Silence placed, the frontier token Echo placed, Domna's
    ship pair, Prism's purged|gained technologies, Tarrock's predicted outcome)."""
    facts: list[ActivityFact] = []
    for pid, new in after.players.items():
        old = before.players.get(pid)
        if old is None:
            continue
        for planet in sorted(set(new.exhausted_legendaries) - set(old.exhausted_legendaries)):
            if planet not in _DS_LEGENDARY_ABILITIES:
                continue
            if planet == "echo":
                placed = _placed_frontier(before, after)
                facts.append(ActivityFact(
                    type="legendary_ability", player_id=pid, value=planet,
                    detail="frontier_token", position=placed[0] if placed else None,
                ))
            elif planet == "silence":
                position = next(
                    (
                        pos for pos in sorted(after.systems)
                        if _space_ship_count(after.systems[pos], pid, "cruiser")
                        > _space_ship_count(before.systems.get(pos), pid, "cruiser")
                    ),
                    None,
                )
                facts.append(ActivityFact(
                    type="legendary_ability", player_id=pid, value=planet,
                    detail="cruiser", position=position, units={"cruiser": 1},
                ))
            elif planet == "prism":
                purged = next(
                    (t for t in old.technologies if t not in new.technologies), None
                )
                gained = next(
                    (t for t in new.technologies if t not in old.technologies), None
                )
                facts.append(ActivityFact(
                    type="legendary_ability", player_id=pid, value=planet,
                    detail=f"{purged}|{gained}" if purged and gained else None,
                ))
            elif planet == "tarrock":
                predicted = (
                    after.agenda.tarrock_predictions.get(pid)
                    if after.agenda is not None else None
                )
                facts.append(ActivityFact(
                    type="legendary_ability", player_id=pid, value=planet,
                    detail=predicted,
                ))
            else:  # domna: one ship type down in the source, up in the destination
                source_position: str | None = None
                destination: str | None = None
                moved: str | None = None
                for base_type in sorted({
                    bt
                    for system in after.systems.values()
                    for bt in system.space_units.get(pid, {})
                } | {
                    bt
                    for system in before.systems.values()
                    for bt in system.space_units.get(pid, {})
                }):
                    down = next(
                        (
                            pos for pos in sorted(before.systems)
                            if _space_ship_count(before.systems[pos], pid, base_type)
                            > _space_ship_count(after.systems.get(pos), pid, base_type)
                        ),
                        None,
                    )
                    up = next(
                        (
                            pos for pos in sorted(after.systems)
                            if _space_ship_count(after.systems[pos], pid, base_type)
                            > _space_ship_count(before.systems.get(pos), pid, base_type)
                        ),
                        None,
                    )
                    if down is not None and up is not None:
                        source_position, destination, moved = down, up, base_type
                        break
                facts.append(ActivityFact(
                    type="legendary_ability", player_id=pid, value=planet,
                    detail=moved, position=destination, source_position=source_position,
                    units={moved: 1} if moved is not None else None,
                ))
    return facts


def _tarrock_result_facts(before: GameState, after: GameState) -> list[ActivityFact]:
    """Tarrock's prediction settled (R60 60.7, T-0552): this commit resolved the agenda
    (``resolved_outcome`` appeared) while a prediction from before the vote was on record -
    one fact per predictor, ``delta`` 1 when the outcome matched (a secret objective was
    drawn) and 0 when it missed. A discarded agenda never resolves, so it draws nothing
    and leaves no result line."""
    if before.agenda is None or after.agenda is None:
        return []
    if before.agenda.resolved_outcome is not None or after.agenda.resolved_outcome is None:
        return []
    outcome = after.agenda.resolved_outcome
    return [
        ActivityFact(
            type="tarrock_result", player_id=pid, value="tarrock", detail=predicted,
            delta=1 if predicted == outcome else 0,
        )
        for pid, predicted in sorted(before.agenda.tarrock_predictions.items())
    ]


def _faction_token_facts(before: GameState, after: GameState) -> list[ActivityFact]:
    """Żetony frakcji położone / zdjęte (sleeper Titans, RULES.md 61.6): strefa = planeta/space."""
    def tokens(state: GameState) -> dict[tuple[str, str, str], str]:
        return {
            (position, zone, kind): owner
            for position, system in state.systems.items()
            for zone, kinds in system.faction_tokens.items()
            for kind, owner in kinds.items()
        }

    old, new = tokens(before), tokens(after)
    facts = [
        ActivityFact(type="faction_token", player_id=owner, value=key[2], detail=key[1],
                     position=key[0])
        for key, owner in sorted(new.items()) if old.get(key) != owner
    ]
    facts += [
        ActivityFact(type="faction_token_removed", player_id=owner, value=key[2], detail=key[1],
                     position=key[0])
        for key, owner in sorted(old.items()) if key not in new
    ]
    return facts


def _unit_wormhole_facts(before: GameState, after: GameState) -> list[ActivityFact]:
    """Wormholes carried by units (Hil Colish's delta, RULES.md 62.19) that appeared in / left a
    system - the map opens / collapses a vortex there, the feed says where the wormhole went."""
    old = set(board_graph.unit_wormholes_by_owner(before))
    new = set(board_graph.unit_wormholes_by_owner(after))
    facts = [
        ActivityFact(type="unit_wormhole", player_id=owner, value=kind.lower(), position=position)
        for position, kind, owner in sorted(new - old)
    ]
    facts += [
        ActivityFact(
            type="unit_wormhole_removed", player_id=owner, value=kind.lower(), position=position
        )
        for position, kind, owner in sorted(old - new)
    ]
    return facts


def _without(pile: list[str], taken: list[ActivityFact]) -> list[str]:
    """``pile`` with each taken card removed (its LAST copy, as ``card_draw.take_from_discard``)."""
    rest = list(pile)
    for fact in taken:
        card = fact.value or ""
        if card in rest:
            del rest[len(rest) - 1 - rest[::-1].index(card)]
    return rest


def _taken_from_discard(before: GameState, after: GameState) -> list[ActivityFact]:
    """Action cards moved from the (public) discard pile into a hand: Reverse Engineer, The Codex.

    Which card was taken is public knowledge (C_action_cards/reverse-engineer/2). The hand is read
    only to find WHO took it. A reshuffle also empties the discard pile, and a card drawn from the
    new deck must stay hidden - so with a deck that gained cards, or an empty deck before and
    after that leaves the discard pile empty (a one-card reshuffle drawn straight back), nothing
    is reported.
    """
    if len(after.decks.action_card_deck) > len(before.decks.action_card_deck):
        return []
    if (
        not before.decks.action_card_deck
        and not after.decks.action_card_deck
        and not after.decks.action_card_discard
    ):
        return []
    removed = Counter(before.decks.action_card_discard) - Counter(after.decks.action_card_discard)
    facts: list[ActivityFact] = []
    for card, count in sorted(removed.items()):
        gained = {
            pid: new.private.action_cards.count(card)
            - before.players[pid].private.action_cards.count(card)
            for pid, new in after.players.items()
            if pid in before.players
        }
        takers = [pid for pid, delta in gained.items() if delta > 0]
        if len(takers) != 1:
            continue  # moved elsewhere (e.g. Salvage Yard) or ambiguous: say nothing
        facts.extend(
            ActivityFact(type="action_card_taken", player_id=takers[0], value=card)
            for _ in range(min(count, gained[takers[0]]))
        )
    return facts


def _reshuffle_facts(before: GameState, after: GameState) -> list[ActivityFact]:
    """A discard pile was shuffled back into its deck (every effect is visible, RULES.md 34)."""
    old, new = before.decks, after.decks
    piles = [
        ("action card", old.action_card_deck, old.action_card_discard,
         new.action_card_deck, new.action_card_discard),
        ("agenda", old.agenda_deck, old.agenda_discard, new.agenda_deck, new.agenda_discard),
        ("relic", old.relic_deck, old.relic_discard, new.relic_deck, new.relic_discard),
        *(
            (f"{key} exploration", old.exploration_deck.get(key, []),
             old.exploration_discard.get(key, []), new.exploration_deck.get(key, []),
             new.exploration_discard.get(key, []))
            for key in sorted(new.exploration_deck)
        ),
    ]
    return [
        ActivityFact(type="deck_reshuffled", value=name)
        for name, old_deck, old_discard, new_deck, new_discard in piles
        # The whole old discard pile left it and (at least partly) ended up in the deck.
        if not set(old_discard) & set(new_discard)
        and (set(old_discard) & set(new_deck)) - set(old_deck)
    ]


def _discard_trace_hit(
    before: GameState, after: GameState, cards: list[str]
) -> bool:
    """Whether this commit's ``last_action_discard`` trace records one of ``cards``."""
    trace = after.last_action_discard
    return trace is not None and trace != before.last_action_discard and trace.card in cards


def _card_owner(before: GameState, after: GameState, card: str) -> str | None:
    """The player who had ``card`` in hand before and not after (played or discarded it)."""
    return next(
        (
            pid
            for pid, old_player in before.players.items()
            if pid in after.players
            and card in old_player.private.action_cards
            and card not in after.players[pid].private.action_cards
        ),
        None,
    )


def _skimmed_facts(before: GameState, after: GameState) -> list[ActivityFact]:
    """Action cards that went onto Data Skimmer instead of the discard pile (RULES.md 62.29):
    the same "played" / "discarded" fact as the discard pile gives, plus "skimmed" (player_id =
    the card's holder, value = card, detail = whose card it was)."""
    facts: list[ActivityFact] = []
    for holder, player in sorted(after.players.items()):
        old_player = before.players.get(holder)
        old = list(old_player.skimmed_action_cards) if old_player is not None else []
        new = list(player.skimmed_action_cards)
        if len(new) <= len(old) or new[: len(old)] != old:
            continue
        added = new[len(old):]
        discarded = _discard_trace_hit(before, after, added)
        for card in added:
            owner = _card_owner(before, after, card)
            kind: ActivityFactType = "action_card_discarded" if discarded else "action_card"
            facts.append(ActivityFact(type=kind, player_id=owner, value=card))
            facts.append(ActivityFact(type="skimmed", player_id=holder, value=card, detail=owner))
    return facts


def _new_exploration_outcomes(before: GameState | None, after: GameState) -> list[dict[str, Any]]:
    """Exploration resolutions that landed in THIS commit (T-0906 attempt 2).

    ``GameState.exploration_outcomes`` survives ``finish``, watermarked by
    ``exploration_outcome_seq`` - a card that draws and resolves itself in one commit is
    gone from ``after.exploration`` already, so these entries are its only trace.
    """
    watermark = before.exploration_outcome_seq if before is not None else 0
    return [
        entry
        for entry in after.exploration_outcomes
        if isinstance(entry.get("seq"), int) and entry["seq"] > watermark
    ]


def public_card_facts(before: GameState, after: GameState) -> list[ActivityFact]:
    """Karty i cele JAWNE, które zmieniły się między migawkami.

    Czytamy WYŁĄCZNIE miejsca publiczne (stosy odrzuconych, strefa gracza, odkryte cele,
    ujawniona karta eksploracji). Zawartość rąk (prywatna) nigdy nie trafia do wpisu — ręka
    służy tylko do ustalenia, KTO zagrał kartę, która właśnie leży odkryta na stosie.
    """
    facts: list[ActivityFact] = []

    # Karty akcji zagrane/odrzucone: nowe wpisy na stosie odrzuconych (leży odkryty).
    old_discard = list(before.decks.action_card_discard)
    new_discard = list(after.decks.action_card_discard)
    taken = _taken_from_discard(before, after)
    kept = _without(old_discard, taken)
    if len(new_discard) > len(kept) and new_discard[: len(kept)] == kept:
        added = new_discard[len(kept) :]
        # Odrzucenie bez zagrania (limit ręki, koszt celu) zostawia ślad ``last_action_discard``
        # (``card_draw``); zagranie idzie przez ``deck_piles`` bez tego śladu.
        discarded = _discard_trace_hit(before, after, added)
        for card in added:
            owner = _card_owner(before, after, card)
            kind: ActivityFactType = "action_card_discarded" if discarded else "action_card"
            facts.append(ActivityFact(type=kind, player_id=owner, value=card))
    facts.extend(taken)
    facts.extend(_skimmed_facts(before, after))

    # Action cards a player chose to reveal from their hand (public: R_action_cards/notes/3).
    reveal = after.action_card_reveal
    shown_before = before.action_card_reveal.seq if before.action_card_reveal is not None else 0
    if reveal is not None and reveal.seq > shown_before:
        facts.extend(
            ActivityFact(type="action_card_revealed", player_id=reveal.player, value=card)
            for card in reveal.cards
        )

    facts.extend(_reshuffle_facts(before, after))

    # Agendy zużyte (ujawnione na stole).
    for card in after.decks.agenda_discard[len(before.decks.agenda_discard) :]:
        facts.append(ActivityFact(type="agenda", value=card))

    # Karta eksploracji właśnie ujawniona (jawna dla wszystkich). The same moment also reaches the
    # card-reveal banner: R_exploration/notes/2 - the card is revealed to every player before it is
    # resolved. Distant Suns draws two and the player picks first, so no card is announced while the
    # pair is pending; the chosen one is announced when the player commits (T-0274).
    exploring = after.exploration
    cur = exploring.current if exploring else None
    prev = before.exploration.current if before.exploration else None
    if exploring is not None and cur is not None and cur != prev and not cur.candidates:
        facts.append(
            ActivityFact(
                type="explore_card",
                player_id=exploring.player_id,
                value=cur.card_id,
                detail=cur.deck,
                planet=cur.planet or None,
                position=exploring.position,
            )
        )
        if cur.card_id:
            facts.append(
                ActivityFact(
                    type="card_revealed",
                    player_id=exploring.player_id,
                    value=cur.card_id,
                    detail="drawn",
                    planet=cur.planet or None,
                    position=exploring.position,
                )
            )

    # Self-resolved cards (T-0906): drawn and resolved in this same commit, so neither the
    # reveal above (``after.current`` is already gone/next) nor the headline below can see
    # them. Each new outcome gets the same reveal facts a drawn card gets - unless the card
    # was already revealed before this commit (the manual draw/choose flow, ``prev``), in
    # which case its reveal facts were emitted then. General: driven by the outcome entries,
    # never by card names. The result summary rides the explore.resolve headline below.
    for outcome in _new_exploration_outcomes(before, after):
        card_id = str(outcome.get("cardId") or "")
        if not card_id:
            continue
        already_revealed = prev is not None and prev.card_id == card_id and not prev.candidates
        if already_revealed:
            continue
        player = str(outcome.get("player") or "")
        facts.append(
            ActivityFact(
                type="explore_card",
                player_id=player or None,
                value=card_id,
                detail=str(outcome.get("deck") or "") or None,
                planet=str(outcome.get("planet") or "") or None,
                position=str(outcome.get("position") or "") or None,
            )
        )
        facts.append(
            ActivityFact(
                type="card_revealed",
                player_id=player or None,
                value=card_id,
                detail="drawn",
                planet=str(outcome.get("planet") or "") or None,
                position=str(outcome.get("position") or "") or None,
            )
        )

    # Cards the engine revealed face up and resolved itself (``core.card_reveal``): each card with
    # its fate, so nobody has to guess (Archaeological Expedition). A fragment gained that way is
    # already told by its ``card_revealed`` fact.
    told: set[tuple[str, str]] = set()
    shown = after.card_reveal
    if shown is not None and shown.seq > (before.card_reveal.seq if before.card_reveal else 0):
        for revealed in shown.cards:
            facts.append(
                ActivityFact(
                    type="card_revealed",
                    player_id=shown.player,
                    value=revealed.card,
                    detail=revealed.outcome,
                )
            )
            told.add((shown.player, revealed.card))
        if shown.source:
            facts.append(
                ActivityFact(type="card_reveal_source", player_id=shown.player, value=shown.source)
            )

    for pid, new in after.players.items():
        old = before.players.get(pid)
        if old is None:
            continue
        for card in new.relic_fragments:
            if card not in old.relic_fragments and (pid, card) not in told:
                facts.append(ActivityFact(type="relic_fragment", player_id=pid, value=card))
        for card in new.promissory_notes_in_play:
            if card not in old.promissory_notes_in_play:
                facts.append(ActivityFact(type="promissory_in_play", player_id=pid, value=card))
        for card in new.scored_secrets:
            if card not in old.scored_secrets:
                facts.append(ActivityFact(type="secret_scored", player_id=pid, value=card))

    for objective in after.objectives.revealed:
        if objective not in before.objectives.revealed:
            facts.append(ActivityFact(type="objective_revealed", value=objective))
    return facts


# Labels that really research a technology: the Technology strategy card's multi-step primary
# (``strategy:primary-step:<player>``). Anything else that adds a technology (a relic, an agenda,
# a promissory note) is a gain, not a research (T-0274 review).
_RESEARCH_LABELS: tuple[str, ...] = ("strategy:primary-step",)


def _setup_home_placement_facts(player_id: str, state: GameState) -> list[ActivityFact]:
    """One ``setup_placement`` fact per home planet with its placed ground forces/structures.

    Read from the committed state (after ``set_home_setup``): the player's controlled home
    planets hold the chosen placement; an emptied planet is skipped.
    """
    player = state.players.get(player_id)
    if player is None:
        return []
    by_planet: dict[str, dict[str, int]] = {}
    for system in state.systems.values():
        for planet, owners in system.planet_units.items():
            units = owners.get(player_id) or {}
            clean = {
                base: int(count)
                for base, count in sorted(units.items())
                if int(count) > 0
            }
            if clean:
                by_planet[planet] = clean
    facts: list[ActivityFact] = []
    ordered = [
        planet for planet in player.controlled_planets if planet in by_planet
    ]
    ordered.extend(planet for planet in sorted(by_planet) if planet not in ordered)
    for planet in ordered:
        facts.append(
            ActivityFact(
                type="setup_placement",
                player_id=player_id,
                value=planet,
                units=by_planet[planet],
            )
        )
    return facts


def _gained_tech(facts: list[ActivityFact]) -> ActivityFact | None:
    """The single technology this commit added, or ``None`` (T-0274).

    No technology or several at once (setup, an agenda) means there is no single one to name.
    """
    gained = [f for f in facts if f.type == "tech" and f.value]
    if len(gained) != 1:
        return None
    return gained[0]


def _unlabelled_entry(
    facts: list[ActivityFact], actor: str | None, base: dict[str, Any], label: str
) -> Activity | None:
    """Entry for a commit whose label says nothing: facts only, unless one technology arrived."""
    if not facts:
        return None
    tech = _gained_tech(facts)
    if tech is not None:
        # Only a real research route says "researched"; a relic/agenda/promissory technology is a
        # gain, and it belongs to the player who gained it (T-0274 review).
        researched = label.startswith(_RESEARCH_LABELS) and (
            actor is None or tech.player_id == actor
        )
        return Activity(
            kind="misc",
            action="tech.research" if researched else "tech.gained",
            actor_id=tech.player_id,
            subject=tech.value,
            facts=facts,
            **base,
        )
    return Activity(
        kind="misc",
        action="update",
        actor_id=actor,
        facts=facts,
        **base,
    )


def _component_action_name(facts: list[ActivityFact]) -> tuple[str, str] | None:
    """Which component a ``component-action`` really used, read from its own public facts.

    Returns ``(component id, kind)`` - kind "action_card", "technology" or "relic" - or ``None``
    when no public fact names one. A hidden hand never appears: ``action_card`` facts only describe
    cards that already lie face up on the discard pile (R_action_cards).
    """
    for fact in facts:
        if fact.type == "action_card" and fact.value:
            return fact.value, "action_card"
    for fact in facts:
        if fact.type == "tech_exhausted" and fact.value:
            return fact.value, "technology"
    for fact in facts:
        if fact.type == "relic" and fact.value and fact.detail == "exhausted":
            return fact.value, "relic"
    return None


def derive_activity(label: str, before: GameState | None, after: GameState) -> Activity | None:
    """Tłumaczy commit (etykieta + stany przed/po) na wpis feedu albo ``None``.

    ``None`` = zmiana czysto techniczna bez widocznego skutku (nie trafia do feedu).
    """
    facts = _facts(before, after)
    borrowed = _borrowed_texts(before or after)
    if before is not None:
        facts = _with_borrowed(facts, borrowed, before, after)
    relic = label.removeprefix("relic:")
    if relic != label and relic in borrowed.get(_active(before, after) or "", {}):
        # A relic agent copied by a leader (Ssruu): no relic of the user changes, so no fact would
        # name it - it reads as a component use (T-0907).
        label = f"component-use:relic:{relic}"
    base = _entry_base(before, after)

    if is_godmode(label):
        # Korekta operatora: pokazujemy tylko, gdy realnie coś zmieniła u graczy.
        if not facts:
            return None
        return Activity(kind="godmode", action="godmode.edit", facts=facts, **base)

    # T-0276: an automatic phase transition happens INSIDE the commit that closed the phase
    # (``step_settle``), so no ``phase:next`` label reaches the feed. Add the change as a fact
    # here; the dedicated flow labels already carry it as their own ``phase.start`` entry.
    if before is not None and label not in _PHASE_FLOW_LABELS:
        facts = [*facts, *_phase_change_facts(before, after)]
    if before is not None:
        facts = [*facts, *_tactical_finished_facts(label, before, after)]

    named = _combat_named(label, label.split(":"), before, after, facts)
    if named is not None:
        return named
    parsed = _parse(label, before, after)

    # T-0333: a reaction pause settled-closed inside this commit (manual pass, expiry, quick
    # settle at ``closes_after``, or the window passing in ``sync``). The grouped facts ride
    # this commit - as their own ``reactions.passed`` entry when the commit's label says
    # nothing else, or as fact lines under the closing commit's own entry otherwise. Players
    # who played in the pause are already excluded from the record itself (T-0346: membership
    # is ``eligible`` minus ``pause.played``, recorded by ``record_pause_passed``) - no
    # re-derivation from this commit's facts.
    passed_facts = [f for f in facts if f.type == "reactions_passed"]
    if passed_facts:
        # T-0353/4b + T-0346: the one exception kept - a queued play that ACTUALLY resolved
        # in this same settle commit (its ``queued_played`` fact) resolves only AFTER the
        # pause closed and its record was published, so ``pause.played`` could not exclude
        # it; drop it here (its resolution entry tells the play). A returned play has no
        # such fact and stays a passer, exactly like a manual pass. Direct plays need no
        # ``action_card``-fact filter: the central play paths mark ``pause.played``.
        played = {
            f.player_id for f in facts
            if f.type == "queued_played" and f.player_id
        }
        facts = [f for f in facts if f.type != "reactions_passed"]
        passed_facts = [f for f in passed_facts if f.player_id not in played]
        facts = [*passed_facts, *facts]
        if passed_facts and (_is_quiet(label) or parsed is None):
            return Activity(
                kind="turn",
                action="reactions.passed",
                subject=passed_facts[0].detail,
                facts=facts,
                **base,
            )

    # T-0422 (RULES.md 30.1a): cannot-pay skips recorded in this commit. When the commit's
    # own label names nothing of its own (e.g. the primary-step commit that opened the
    # window), the first skip IS the entry - kind ``strategy``, action
    # ``strategy.secondary``, detail ``cannot_pay:<reason>``. Under a label that does name
    # the commit (the previous respondent's exec/pass), the skips ride along as facts,
    # in seat order, and the feed renders one cannot-use line per skip.
    skip_facts = [f for f in facts if f.type == "secondary_skipped"]
    if skip_facts and (_is_quiet(label) or parsed is None):
        first = skip_facts[0]
        return Activity(
            kind="strategy",
            action="strategy.secondary",
            actor_id=first.player_id,
            subject=first.value,
            detail=f"cannot_pay:{first.detail or 'no_strategy_token'}",
            facts=facts,
            **base,
        )

    finished = next((f for f in facts if f.type == "tactical_finished"), None)
    if finished is not None and parsed is None:
        # The same entry as "End action" (T-0881): one line per action, however it was closed.
        return Activity(
            kind="tactical", action="tactical.end", actor_id=finished.player_id, facts=facts, **base
        )

    if _is_quiet(label):
        return _unlabelled_entry(facts, _active(before, after), base, label)

    if parsed is None:
        return _unlabelled_entry(facts, _active(before, after), base, label)
    kind, action, actor, target, subject, detail = parsed
    if action == "setup.home" and actor is not None:
        # The home setup commit always reports the placement per planet, even when the
        # totals and placement are unchanged from the default (no units diff).
        facts = [*_setup_home_placement_facts(actor, after), *facts]
    facts = [*facts, *_movement_facts(action, subject, actor, before, after)]
    if action == "tech.ability":
        # Whoever exhausted the technology used it (a non-active player may have an ability too),
        # so the fact names the real user instead of the active player (T-0274 review).
        user = next(
            (
                f.player_id for f in facts
                if f.type == "tech_exhausted" and f.value == subject and f.player_id
            ),
            None,
        )
        if user is not None:
            actor = user
    if action == "strategy.secondary" and subject is None:
        # Numer karty (inicjatywa) siedzi w kontekście okna secondary — do nazwy w feedzie.
        window = (before.pending_window if before is not None else None) or after.pending_window
        if window is not None and window.context.get("initiative") is not None:
            subject = str(window.context["initiative"])
    if action == "explore.draw":
        # Subject = the drawn card, the planet (or "frontier") in ``detail`` (T-0274): a watcher
        # reads "explored Lodor: Mirage Hunt" instead of only the planet.
        exploring = after.exploration
        cur = exploring.current if exploring is not None else None
        if cur is not None and exploring is not None:
            actor = exploring.player_id
            detail = cur.planet or "frontier"
            subject = cur.card_id if cur.card_id and not cur.candidates else None
        else:
            # T-0906: the drawn card already resolved (and the window finished) in this
            # commit - its outcome entry carries the same public facts.
            outcomes = _new_exploration_outcomes(before, after)
            if outcomes:
                last = outcomes[-1]
                actor = str(last.get("player") or "") or actor
                detail = str(last.get("planet") or "") or "frontier"
                subject = str(last.get("cardId") or "") or subject
    if action == "explore.resolve" and after.exploration and after.exploration.log:
        # Rozstrzygnięta karta eksploracji jest jawna: id karty + skrót skutku z logu okna.
        # ``detail`` = the summary only; the raw option id from the label is not prose.
        last = after.exploration.log[-1]
        subject = str(last.get("cardId") or "") or subject
        detail = str(last.get("summary") or "") or None
        actor = after.exploration.player_id
    elif action == "explore.resolve":
        # T-0906: the resolved card finished the window in this commit (log gone with it) -
        # the GameState-level outcome carries card, summary/planet and the explorer.
        outcomes = _new_exploration_outcomes(before, after)
        if outcomes:
            last = outcomes[-1]
            subject = str(last.get("cardId") or "") or subject
            detail = str(last.get("summary") or "") or detail
            actor = str(last.get("player") or "") or actor
    if action == "tactical.component" and subject in (None, "", "other"):
        # The route sends "other" when the client did not say what it played; the public trace of
        # the effect names it (T-0274). Never the hand: only already-public facts carry an id.
        named_component = _component_action_name(facts)
        if named_component is not None:
            subject, detail = named_component
    if action == "tactical.activate":
        # The activating commit starts the step machine in ``after`` (``tactical_step = MOVEMENT``),
        # so the old state's empty step is overridden: the entry itself is the Activation step.
        base = {**base, "step": "ACTIVATION"}
    if action in ("component.use", "tactical.component"):
        # The label names the user, so the proxy is read straight from their cards.
        base = {**base, "via": borrowed.get(actor or "", {}).get(subject or "")}
    return Activity(
        kind=kind,
        action=action,
        actor_id=actor,
        target_id=target,
        subject=subject,
        detail=detail,
        facts=facts,
        **base,
    )

# --- PAX Hack Election and Overrule (T-0651) ------------------------------------------------
_OVERRULE_USED_FX = "action_cards:overrule:used"  # mirror of hooks.action_cards_board.OVERRULE_USED


def _pax_hack_overrule_facts(before: GameState, after: GameState) -> list[ActivityFact]:
    """Facts for the PAX 1.1 Hack Election and Overrule effects (T-0651).

    ``votes_moved``: the voter whose ballot outcome changed on the agenda (``value`` = the new
    outcome, ``detail`` = the old one, ``delta`` = all votes that moved, additional votes
    included). ``overrule_performed``: the strategy card ability Overrule performed for one
    planet gained (``value`` = initiative, ``detail`` = primary/secondary, planet/position set).
    """
    facts: list[ActivityFact] = []
    old_agenda, new_agenda = before.agenda, after.agenda
    if old_agenda is not None and new_agenda is not None:
        for voter, vote in new_agenda.votes.items():
            was = old_agenda.votes.get(voter)
            if was is not None and was.outcome != vote.outcome and vote.votes > 0:
                facts.append(
                    ActivityFact(
                        type="votes_moved", player_id=voter, value=vote.outcome,
                        detail=was.outcome, delta=vote.votes,
                    )
                )
    seen = {
        (
            str(effect.data.get("planet") or ""),
            str(effect.data.get("position") or ""),
            str(effect.data.get("previous") or ""),
            str(effect.data.get("initiative") or ""),
            str(effect.data.get("ability") or ""),
        )
        for effect in before.active_effects
        if effect.key == _OVERRULE_USED_FX
    }
    for effect in after.active_effects:
        if effect.key != _OVERRULE_USED_FX:
            continue
        key = (
            str(effect.data.get("planet") or ""),
            str(effect.data.get("position") or ""),
            str(effect.data.get("previous") or ""),
            str(effect.data.get("initiative") or ""),
            str(effect.data.get("ability") or ""),
        )
        if key in seen:
            continue
        seen.add(key)
        facts.append(
            ActivityFact(
                type="overrule_performed", player_id=effect.owner,
                value=str(effect.data.get("initiative") or "") or None,
                detail=str(effect.data.get("ability") or "") or None,
                position=str(effect.data.get("position") or "") or None,
                planet=str(effect.data.get("planet") or "") or None,
            )
        )
    return facts


# --- PAX objective payment that exhausts a planet (T-0650) ----------------------------------
def _objective_scored_planet_facts(before: GameState, after: GameState) -> list[ActivityFact]:
    """A scored secret objective that exhausted a planet in the same commit names it (PAX DHW)."""
    facts: list[ActivityFact] = []
    for pid, new in after.players.items():
        old = before.players.get(pid)
        if old is None:
            continue
        if not any(card not in old.scored_secrets for card in new.scored_secrets):
            continue
        facts.extend(_exhausted_planet_facts(before, after, (pid,)))
    return facts

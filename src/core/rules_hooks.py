"""Rejestr hooków reguł: wyjątki frakcji, technologii i kart BEZ edycji reguły bazowej.

RULES.md 43.1: reguła bazowa nie zna wyjątków. W miejscu, na które coś może wpływać, wywołuje
PUNKT ZACZEPIENIA (``point``, napis), a wyjątek rejestruje się osobno (pakiet ``core/hooks/``)
jako ``(źródło, punkt, rodzaj, funkcja)``. Hook jest CZYSTĄ funkcją ``(state, player_id, ctx)``.

Hook obowiązuje gracza tylko wtedy, gdy ten POSIADA jego źródło (frakcja, technologia, ...) —
patrz ``owned_sources``. Kolejność wielu hooków na jednym punkcie jest deterministyczna
(RULES.md 43.1 pkt 5): REPLACE, FORBID, PERMIT, MODIFY, TRIGGER, PERSISTENT, a w obrębie rodzaju
kolejność rejestracji.

API: ``forbidden`` (FORBID), ``permits`` (PERMIT), ``modify`` (MODIFY) — pytania „w miejscu”;
``on_event`` rejestruje hooki zdarzeń (TRIGGER/REPLACE), które uruchamia ``core/triggers.fire``
(RULES.md 54). PERSISTENT = efekt trwały w ``GameState.active_effects`` (``core/active_effects``),
będący źródłem hooków (``SOURCE_EFFECT``) do czasu wygaśnięcia.

God-Mode omija hooki tak jak resztę reguł (RULES.md 43.1 pkt 11).
"""

from __future__ import annotations

import functools
from collections.abc import Callable, Iterator, Mapping
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from enum import Enum
from typing import Any, cast

from src.core import spend_forms, variants
from src.core.game_events import GameEvent, Moment, event_point
from src.core.game_state import GameState

# Punkty zaczepienia (nazwy). Dopisuj tu, gdy reguła bazowa dostaje nowy punkt.
POINT_PRODUCTION_FORBIDS = "production.forbids"  # FORBID -> typy jednostek (ctx: producer_type)
POINT_MOVEMENT_ENTER_ASTEROIDS = "movement.enter_asteroids"  # PERMIT -> bool
POINT_MOVEMENT_MOVE_VALUE = "movement.move_value"  # MODIFY -> delta (ctx: base_type)
# PERMIT (ctx: position, from, base_type = typ ruszającego statku albo "" gdy nieznany,
# transporting = the moving group carries units - Myru Vos, RULES.md 62.30)
POINT_MOVEMENT_PASS_FOREIGN_SHIPS = "movement.pass_foreign_ships"
POINT_COMBAT_ROLL_MODIFIER = "combat.roll_modifier"  # MODIFY -> +N do wyniku rzutu
# ctx: kind, position, planet, defender, base_type
POINT_COMBAT_EXTRA_DICE = "combat.extra_dice"  # MODIFY -> delta kości na jednostkę (ctx jak wyżej)
# MODIFY -> dodatkowe trafienia strony po rzutach obu stron (ctx: kind, opponent_hits, own_hits);
# Valkyrie Particle Weave (RULES.md 62.1).
POINT_COMBAT_EXTRA_HITS = "combat.extra_hits"
# MODIFY -> dodatkowe kości dla GRUPY jednostek łącznie (nie na egzemplarz), ctx: kind, base_type;
# agent Letnev „that ship rolls 1 additional die" (RULES.md 62.2).
POINT_COMBAT_BONUS_DICE = "combat.bonus_dice"
# MODIFY -> +X do wyników kości JEDNEJ jednostki danego typu (ctx: kind, base_type); Gravleash.
POINT_COMBAT_SINGLE_UNIT_BONUS = "combat.single_unit_bonus"
# MODIFY -> o ile więcej trafień anuluje jedno użycie Sustain Damage (Non-Euclidean Shielding).
POINT_COMBAT_SUSTAIN_CANCELS = "combat.sustain_cancels"
# MODIFY -> damaged units the player repairs after each round of combat (Duranium Armor: +1);
# read by the stalemate check ``battle_stalemate`` (F_nekro valefar-assimilator 10.2).
POINT_COMBAT_ROUND_REPAIRS = "combat.round_repairs"
# MODIFY -> +N do pojemności puli floty w każdym systemie (Armada).
POINT_FLEET_POOL_CAPACITY = "fleet_pool.capacity"
# PERMIT -> statki niemyśliwskie gracza nie są ograniczone pulą floty (Darktalon Treilla).
POINT_FLEET_POOL_UNLIMITED = "fleet_pool.unlimited"
# PERMIT -> jednostki INNYCH graczy w systemie (ctx: position) tracą PLANETARY SHIELD (Arc
# Secundus).
POINT_STRIPS_PLANETARY_SHIELD = "invasion.strips_planetary_shield"
# PERMIT -> w inwazji Space Cannon nie strzela w jednostki gracza (L4 Disruptors).
POINT_SPACE_CANNON_DEFENSE_IMMUNE = "space_cannon.defense_immune"
POINT_COMBAT_REROLL_MISSES = "combat.reroll_misses"  # PERMIT -> przerzut chybień (ctx: base_type)
# PERMIT -> trafienia z rzutu AFB właściciela hooka są wyprodukowane przeciw WSZYSTKIM statkom
# przeciwnika, nie tylko myśliwcom (Waylay; przypisuje je przeciwnik w kroku ASSIGN).
POINT_COMBAT_AFB_ALL_SHIPS = "combat.afb_all_ships"
POINT_AGENDA_VOTE_MODIFIER = "agenda.vote_modifier"  # MODIFY -> delta głosów (ctx: agenda_id)
POINT_PRODUCTION_VALUE = "production.value"  # MODIFY -> delta PRODUCTION jednostki
# ctx: base_type, zone
POINT_PRODUCTION_TOTAL_VALUE = "production.total_value"  # MODIFY -> delta SUMY PRODUCTION gracza
# FORBID (used as a set): planets the hook owner treats as being in their home system
# (Space Dock II and its PAX variants, R67.7: "this space dock and this planet"). Read by
# ``board_graph.is_home_for_player`` / ``home_positions_by_player``.
POINT_HOME_TREATED_PLANETS = "home.treated_planets"
POINT_MOVEMENT_ALPHA_BETA_ADJACENT = "movement.alpha_beta_adjacent"  # PERMIT (Lost Star Chart)
POINT_MOVEMENT_IGNORE_ANOMALIES = "movement.ignore_anomalies"  # PERMIT (Nav Suite)
# PERMIT: ignoruj efekty anomalii w ruchu, ale szczelina nadal daje +1 do ruchu - tylko bez rzutu
# (Circlet of the Void, C_relics: „still applies the movement bonus … gravity rifts”).
POINT_MOVEMENT_IGNORE_ANOMALIES_KEEP_RIFT = "movement.ignore_anomalies_keep_rift"
POINT_SPACE_CANNON_OFFENSE_IMMUNE = "space_cannon.offense_immune"  # PERMIT (Solar Flare)
POINT_PRODUCTION_COST = "production.cost"  # MODIFY -> delta łącznego kosztu zamówienia
# PERMIT -> bool: the hook's OWNER lends ``ctx["spender"]`` the right to spend commodities as trade
# goods in one spend (opt-in per request - ``spend_scope``; ``economy.commodity_lender``).
POINT_PAYMENT_COMMODITIES_AS_TG = "payment.commodities_as_trade_goods"
# Space Cannon: modyfikator wyniku rzutów PRZECIWKO właścicielowi hooka (pytamy właściciela CELU;
# ctx: shooter) - np. Antimass Deflectors: -1 do wyniku każdej kości.
POINT_SPACE_CANNON_ROLL_MODIFIER = "space_cannon.roll_modifier"
# Space Cannon: dodatkowe kości dla JEDNEJ jednostki strzelca przy jednym użyciu (Plasma Scoring).
POINT_SPACE_CANNON_EXTRA_DICE = "space_cannon.extra_dice"
# Space Cannon: modifier to every die the hook owner's own units roll (asked of the SHOOTER;
# ctx: position, zone, base_type, target). Magen Defense Grid (PAX): +1 against units in the system.
POINT_SPACE_CANNON_SHOOTER_MODIFIER = "space_cannon.shooter_modifier"
# Bombardment: dodatkowe kości dla JEDNEJ jednostki przy jednym użyciu (Plasma Scoring).
POINT_BOMBARDMENT_EXTRA_DICE = "bombardment.extra_dice"

# MODIFY -> galvanize tokens the hook owner owns (Galvanize: the Last Bastion's 7 tokens - they are
# placed from its reinforcements, RULES.md 62.27; ``core/galvanize.supply_left``).
POINT_GALVANIZE_TOKENS = "galvanize.tokens"
# MODIFY -> BOMBARDMENT hits against the hook owner's ground forces on a planet that the owner
# cancels (asked of the TARGET; ctx: planet, position) - Proxima Targeting VI (RULES.md 62.27).
POINT_BOMBARDMENT_CANCEL_HITS = "bombardment.cancel_hits"
# MODIFY -> resource value bonus of a planet (asked of its CONTROLLER; ctx: planet) - 4X41C
# "Helios" (RULES.md 62.27). Read in ``planet_stats``, so every reader of planet values sees it.
POINT_PLANET_RESOURCE_BONUS = "planet.resource_bonus"
# PERMIT -> the planet counts as legendary (ctx: planet). PAX Affirmation of Divine Right "For":
# "Mecatol Rex is a legendary planet" (R51 §51.11); read in ``planet_stats.is_legendary``.
POINT_PLANET_LEGENDARY = "planet.legendary"
# PERMIT -> "Sabotage" cannot cancel the hook owner's action cards (Nip and Tuck, RULES.md 62.27);
# other cancels still work. ctx: player (who plays), card.
POINT_ACTION_CARD_SABOTAGE_IMMUNE = "action_cards.sabotage_immune"
# PERMIT -> the Nekro Virus cannot place assimilator tokens on the hook owner's components (Nip
# and Tuck, RULES.md 62.27): faction technologies (X/Y) and the faction sheet (Z).
POINT_TECHNOLOGY_ASSIMILATOR_PROTECTED = "technology.assimilator_protected"

# Bombardment: statki niefighterowe BEZ własnego Bombardment zyskują go (Blitz: BOMBARDMENT 6).
# Hook FORBID użyty jako „zbiór wartości": zwraca napisy z progiem trafienia (np. {"6"}); silnik
# bierze najniższy próg (pytamy atakującego).
POINT_BOMBARDMENT_GRANTED = "bombardment.granted_hits_on"

# Bombardment: modyfikator wyniku każdej kości rzutu PRZECIW planecie właściciela hooka
# (pytamy kontrolującego planetę; Bunker: -4). ctx: planet, attacker.
POINT_BOMBARDMENT_ROLL_MODIFIER = "bombardment.roll_modifier"

# PDS gracza ``ctx["victim"]`` traci PLANETARY SHIELD i SPACE CANNON (Disable). PERMIT pytany
# o KAŻDEGO gracza przy stole (właściciel efektu odpowiada, czyje PDS wyłącza).
POINT_PDS_DISABLED = "space_cannon.pds_disabled"
# Mnożnik trafień z rzutów (bazowo 1; X-89 ΩΩ: ×2). ctx: kind = ground | space | bombardment.
POINT_COMBAT_HIT_MULTIPLIER = "combat.hit_multiplier"
# PERMIT -> inwazja zaczyna się od Commit Ground Forces (bez Bombardment): Tekklar Conditioning.
POINT_INVASION_SKIP_BOMBARDMENT = "invasion.skip_bombardment"
# PERMIT -> inwazja otwiera Commit Ground Forces, choć w przestrzeni nie ma sił naziemnych: gracz
# może lądować prosto z planet (G'hom Sek'kus, F_norr). Pytany o aktywnego gracza.
POINT_INVASION_COMMIT_FROM_PLANETS = "invasion.commit_from_planets"
# Bombardment wolno rzucać także przeciw planecie cudzej BEZ sił naziemnych (X-89 ΩΩ).
POINT_BOMBARD_EMPTY_PLANETS = "bombardment.empty_planets"  # PERMIT -> bool
# Odwrót do sąsiedniego systemu bez cudzych jednostek, także bez własnej obecności
# (Dark Energy Tap).
POINT_RETREAT_ANYWHERE = "retreat.anywhere"  # PERMIT -> bool
# Specjalności technologii planet działają bez wyczerpywania, także na wyczerpanych planetach
# (Psychoarchaeology).
POINT_TECHNOLOGY_SPECIALTY_FREE = "technology.specialty_without_exhaust"  # PERMIT -> bool
# Liczba akcji gracza w jego turze fazy akcji (bazowo 1; Fleet Logistics: +1).
POINT_TURN_ACTIONS = "turn.actions"
# Gracz właśnie rozpoczął akcję (``action_budget.register_action``); hooki PERSISTENT uruchamiane
# przez ``run_persistent`` (ctx: strategic = czy to akcja strategiczna). Np. Extreme Duress.
POINT_ACTION_STARTED = "turn.action_started"
# Transakcja może obejmować relikty, karty akcji i nieodsłonięte tajne cele (Black Market Dealings);
# PERMIT -> bool (pytamy obu uczestników transakcji; ctx: partner).
POINT_TRANSACTION_EXTRA_ITEMS = "transaction.extra_items"
# Relikty, które WOLNO wymienić w transakcji z mocy własnego tekstu („may be exchanged as part of
# a transaction”: The Silver Flame). Hook FORBID jako zbiór id posiadanych takich reliktów.
POINT_TRANSACTION_TRADABLE_RELICS = "transaction.tradable_relics"
# Transakcja z graczem, który NIE jest sąsiadem (Guild Ships, Trade Convoys); PERMIT -> bool
# (pytamy obu stron; ctx: partner). Nie czyni graczy sąsiadami (F_hacan).
POINT_TRANSACTION_ANY_PLAYER = "transaction.any_player"
# W transakcji można wymieniać karty akcji (Arbiters); PERMIT -> bool (obie strony; ctx: partner).
POINT_TRANSACTION_ACTION_CARDS = "transaction.action_cards"
# Planety, których kartę gracz może oddać w transakcji (Pride of Kenara); FORBID jako zbiór id
# planet (pytamy oddającego). Jego jednostki z planety idą na inną jego planetę (RULES.md 62.6).
POINT_TRANSACTION_PLANETS = "transaction.planets"
# PERMIT -> secondary karty strategii bez wydania żetonu ze strategy pool (ctx: initiative, owner);
# Masters of Trade (Trade), Acquiescence (karta Winnu) — RULES.md 62.6, 62.7.
POINT_STRATEGY_SECONDARY_FREE = "strategy.secondary_free"
# PERMIT -> łączny koszt jednostek w tym użyciu PRODUCTION = 0 (Harrugh Gefhara); limity zostają.
POINT_PRODUCTION_FREE = "production.free"
# PERMIT -> zdjęcie żetonu Custodians bez wydawania wpływu (Blood Ties, RULES.md 62.7).
POINT_CUSTODIANS_FREE = "custodians.free"
# FORBID -> the Imperial primary cannot give its victory point for controlling Mecatol Rex (PAX
# Affirmation of Divine Right "Against", R51 §51.11).
POINT_IMPERIAL_MECATOL_VP = "imperial.mecatol_vp"
# Planety z zamienionymi wartościami zasobów i wpływu (Hegemonic Trade Policy); FORBID jako zbiór
# id planet, pytamy KONTROLUJĄCEGO planetę (RULES.md 62.7).
POINT_PLANET_SWAP_VALUES = "planet.swap_values"
# Faza statusu: liczba kart akcji dobieranych przez gracza (bazowo 1; Neural Motivator: +1).
POINT_STATUS_ACTION_CARDS = "status.action_cards"
# Faza statusu: liczba żetonów dowodzenia zdobywanych przez gracza (bazowo 2; Hyper Metabolism: +1).
POINT_STATUS_COMMAND_TOKENS = "status.command_tokens"

# Commodity value gracza (bazowo z arkusza frakcji; Dynamis Core: +2). MODIFY -> delta.
POINT_COMMODITY_VALUE = "economy.commodity_value"

# Space Cannon nadany jednostce BEZ własnego (Lightrail Ordnance: stocznia). Hook FORBID jako zbiór
# napisów "<base_type>:<próg trafienia>:<kości na jednostkę>"; strzela też na sąsiednie systemy.
POINT_SPACE_CANNON_GRANTED = "space_cannon.granted"

# Sustain Damage nadany statkom niemyśliwskim bez własnego (Metali Void Shielding). PERMIT -> bool.
POINT_COMBAT_GRANTED_SUSTAIN = "combat.granted_sustain"
# AFB nadany właścicielowi hooka (Metali Void Armaments): FORBID jako zbiór "<próg>:<kości>".
POINT_COMBAT_AFB_GRANTED = "combat.afb_granted"
# Właściciel może w KAŻDEJ rundzie walki przerzucić kości z +1 do wyniku (Thalnos). PERMIT.
POINT_COMBAT_REROLL_PLUS_ONE = "combat.reroll_plus_one"
# Zmiana wyniku DOWOLNEJ kości o ±1 po rzucie (Heart of Ixth). Hook FORBID jako zbiór id GOTOWYCH
# reliktów, którymi wolno to zrobić (silnik wyczerpuje wskazany relikt).
POINT_DIE_ADJUST = "dice.adjust_result"

# Zamiast wydać żeton z puli strategicznej gracz może wydać żeton z rezerwy (Scepter of Emelpar).
# Hook FORBID jako zbiór id GOTOWYCH reliktów, którymi wolno (silnik wyczerpuje wskazany).
POINT_STRATEGY_TOKEN_FROM_REINFORCEMENTS = "command_tokens.strategy_from_reinforcements"

# Ruch i transport z systemów zawierających WŁASNY żeton dowodzenia (Dominus Orb). PERMIT -> bool.
POINT_MOVEMENT_IGNORE_OWN_CC = "movement.ignore_own_command_token"
# PERMIT -> a ship already moving may PICK UP infantry in a system with the player's own command
# token (PAX Claire Gibson: "transport infantry from systems containing your command tokens"), but
# does NOT let a ship start its move there (unlike Dominus Orb). Read by the pickup check in
# ``movement.can_move``.
POINT_MOVEMENT_TRANSPORT_OWN_CC = "movement.transport_own_cc"
# PERMIT -> statki niemyśliwskie mają wartość ruchu równą najwyższej spośród statków ruszających
# z tego samego systemu (Gravleash Maneuvers, RULES.md 62.2).
POINT_MOVEMENT_MATCH_HIGHEST = "movement.match_highest"

# Ignorowanie 1 prerekwizytu przy badaniu przez wyczerpanie reliktu (Prophet's Tears).
# Hook FORBID jako zbiór id GOTOWYCH reliktów; skip w planie badania: ``relic:<id>``.
POINT_TECHNOLOGY_IGNORE_PREREQUISITE = "technology.ignore_prerequisite"
# PERMIT -> using a relic's "ignore 1 prerequisite" skip does NOT exhaust the relic (ctx:
# ``relic``). Absent by default, so the skip exhausts it (official Prophet's Tears); the PAX
# passive registers it. Read in ``technology.plan_research`` (``ResearchPlan.passive_relics``).
POINT_TECHNOLOGY_IGNORE_PREREQUISITE_PASSIVE = "technology.ignore_prerequisite_passive"

# MODIFY -> ile symboli prerekwizytu koloru ``ctx["color"]`` gracz ma dodatkowo (karta „satisfies
# a green technology prerequisite”: Brother Omar, RULES.md 62.10).
POINT_TECHNOLOGY_VIRTUAL_PREREQUISITES = "technology.virtual_prerequisites"
# PERMIT -> gracz może zwrócić 1 swoją piechotę do rezerwy, by zignorować WSZYSTKIE prerekwizyty
# badanej technologii (ctx: technology); skip ``infantry:<pozycja>|<strefa>`` (Brother Omar).
POINT_TECHNOLOGY_INFANTRY_SKIP = "technology.infantry_skip"

# Synergia dla WSZYSTKICH czterech typów technologii (The Quantumcore). PERMIT -> bool.
POINT_TECHNOLOGY_SYNERGY_ALL = "technology.synergy_all"

# Limit tajnych celów gracza (bazowo 3; The Obsidian: +1). MODIFY -> delta.
POINT_SECRET_OBJECTIVE_LIMIT = "objectives.secret_limit"

# MODIFY -> dodatkowe trafienia z JEDNEJ kości rzutu combat wg wyniku przed modyfikatorami
# (ctx: kind, base_type, natural); flagowiec Jol-Nar (RULES.md 62.3).
POINT_COMBAT_NATURAL_EXTRA_HITS = "combat.natural_extra_hits"
# MODIFY -> ile brakujących symboli prerekwizytów badanie ignoruje bez kosztu (ctx: unit_upgrade
# = "true" | "false"); Analytical (RULES.md 62.3).
POINT_TECHNOLOGY_FREE_IGNORES = "technology.free_prerequisite_ignores"
# MODIFY -> extra multiplier of every printed prerequisite (ctx: technology id); Anti-Intellectual
# Revolution, PAX Absol "double the prerequisites on all technologies" (R51 §51.11).
POINT_TECHNOLOGY_PREREQUISITE_MULTIPLIER = "technology.prerequisite_multiplier"
# PERMIT -> po wydaniu żetonu na secondary karty strategii gracz rozstrzyga primary (ctx:
# initiative); Brilliant (RULES.md 62.3).
POINT_STRATEGY_SECONDARY_AS_PRIMARY = "strategy.secondary_as_primary"
# FORBID -> pozycje dodatkowo sąsiadujące z ``ctx["position"]`` w RUCHU gracza (warstwa ruchu,
# graf mapy bez zmian); Spatial Conduit Cylinder (RULES.md 62.3).
POINT_MOVEMENT_EXTRA_ADJACENT = "movement.extra_adjacent"
# FORBID -> positions additionally adjacent to ``ctx["position"]`` ONLY for this player,
# persistently (ctx: position, grid: HexGrid | None); map graph untouched. Read solely via
# ``board_graph.extra_adjacent_for_player`` (RULES.md 61.7, e.g. Quantum Entanglement).
POINT_ADJACENCY_EXTRA_FOR_PLAYER = "adjacency.extra_for_player"
# FORBID -> positions that are NOT adjacent to ``ctx["position"]`` for this player although the
# lower layers make them adjacent (layer 4 of RULES.md 61.7: Empyrean Void Tether - "other players
# do not treat those systems as adjacent"); ctx: position, grid. Read solely via
# ``board_graph.cut_adjacent_for_player``.
POINT_ADJACENCY_CUT_FOR_PLAYER = "adjacency.cut_for_player"
# FORBID -> ``"<position>|<TYPE>"`` wormholes carried by the player's units (Hil Colish: "This
# ship's system contains a delta wormhole"); read ONLY via ``board_graph.unit_wormholes``
# (map sync + ``wormholes_at``), RULES.md 62.19.
POINT_BOARD_UNIT_WORMHOLES = "board.unit_wormholes"
# FORBID -> ``"<TYPE>|<TYPE>"`` pairs of wormhole types that are linked on the map graph for
# EVERYONE (law Wormhole Reconstruction "For": "All systems that contain either an alpha or beta
# wormhole are adjacent to each other" - every "adjacent" effect, not only movement; user decision
# 2026-11-28, RULES.md 51.6). Read ONLY via ``board_graph.linked_wormhole_types`` (map sync).
POINT_BOARD_LINKED_WORMHOLES = "board.linked_wormholes"
# PERMIT -> game effects (laws: Enforced Travel Ban, Nexus Sovereignty) cannot block this
# player's wormhole movement (Creuss Quantum Entanglement); read in
# ``movement_paths.wormhole_link_blocked`` (RULES.md 62.19).
POINT_MOVEMENT_WORMHOLE_LAWS_IMMUNE = "movement.wormhole_laws_immune"
# PERMIT -> the player's ship ``ctx["base_type"]`` moves before or after the other ships (Hil
# Colish): the Ion Storm it used flips right after its move (C_exploration_cards ion-storm 2.1).
POINT_MOVEMENT_MOVES_SEPARATELY = "movement.moves_separately"
# FORBID -> wormhole types the ACTIVE player treats ``ctx["position"]`` as having during their
# tactical action (Lazax Gate Folding: Mecatol Rex "as if it has both an alpha and beta wormhole");
# read only via ``board_graph.wormhole_list`` (F_winnu 2.4: Dimensional Splicer there).
POINT_SYSTEM_ACTION_WORMHOLES = "system.action_wormholes"
# PERMIT -> myśliwce i siły naziemne do łącznej capacity produkowanych statków nie liczą się do
# limitu PRODUCTION; Bellum Gloriosum (RULES.md 62.4).
POINT_PRODUCTION_FREE_CARGO = "production.free_cargo"
# PERMIT -> w płatnym badaniu z karty Technology wolno wyczerpać planetę ze specjalnością
# zamiast płacić (kolor musi pasować); Specialist Compounds (RULES.md 62.3).
POINT_TECHNOLOGY_SPECIALTY_PAYS = "technology.specialty_pays"
# MODIFY -> influence the player must spend to ready a technology (ctx: ``technology``);
# 0 = free. Read in ``exhaust.ready_technology``: PAX Hyper Metabolism cannot be readied by a
# game effect during the action phase unless the owner pays 2 influence (R67 §67.8, T-0111).
POINT_TECHNOLOGY_READY_COST = "technology.ready_cost"
# PERMIT -> jednostki gracza ``ctx["victim"]`` w strefie ``ctx["zone"]`` (``space`` albo id
# planety) systemu ``ctx["position"]`` nie mogą użyć SUSTAIN DAMAGE. Pytany KAŻDY inny gracz
# (właściciel efektu); Fourth Moon, Moll Terminus (RULES.md 62.8).
POINT_COMBAT_SUSTAIN_DENIED = "combat.sustain_denied"
# MODIFY -> ile zasobów/wpływu jest wart 1 trade good w płatności (bazowo 1; Mirror Computing:
# +1). Nie dotyczy wymogu wydania samych TG (RULES.md 62.8).
POINT_PAYMENT_TRADE_GOOD_VALUE = "payment.trade_good_value"
# --- Prawa agend (RULES.md 51.6) ---
# PERMIT -> gracz głosuje 1 głosem bez wyczerpywania planet, bez dodatkowych głosów
# (Representative Government).
POINT_AGENDA_SINGLE_VOTE = "agenda.single_vote"  # PERMIT -> 1 vote, no planets, no extras
# PERMIT -> glosy = liczba wyczerpanych planet, nie wplyw; Mecatol Rex wiecej (PAX
# Representative Government "For", T-0125). Czytane przez ``agenda_phase.votes_by_planet_count``.
POINT_AGENDA_PLANET_COUNT_VOTES = "agenda.votes_by_planet_count"
# FORBID -> powody, dla ktorych gracz nie moze przyjac/zabrac zetonu mowcy (PAX Political Censure
# i Term Limits, T-0125). Czytane przez ``strategy_phase.set_speaker``.
POINT_CANNOT_TAKE_SPEAKER = "speaker.cannot_take"
# MODIFY -> delta limitu kart akcji w ręce (ctx: base; Executive Sanctions).
POINT_HAND_LIMIT = "hand_limit.action_cards"
# PERMIT -> the player has no action card hand limit at all; read BEFORE ``POINT_HAND_LIMIT``, so
# no game effect can lower it (Crafty, RULES.md 62.22).
POINT_HAND_LIMIT_UNLIMITED = "hand_limit.unlimited"
# FORBID -> powody, dla których gracz nie może zagrywać kart akcji (Political Censure).
POINT_ACTION_CARDS_FORBIDDEN = "action_cards.forbidden"
# MODIFY -> maks. liczba żetonów w fleet pool (baza 0 = bez limitu; Fleet Regulations).
POINT_FLEET_POOL_TOKEN_CAP = "fleet_pool.token_cap"
# PERMIT -> brak limitu PDS na planecie (Homeland Defense Act).
POINT_PDS_UNLIMITED = "limits.pds_unlimited"
# FORBID -> rodzaje planet, których nie wolno bombardować (``cultural``…; Conventions of War).
POINT_BOMBARDMENT_FORBIDDEN_TRAITS = "bombardment.forbidden_traits"
# FORBID -> typy wormholi bez efektu w ruchu; ctx: ``position`` (system z wormholem) albo brak
# (Enforced Travel Ban - wszędzie, Nexus Sovereignty - tylko Wormhole Nexus).
POINT_MOVEMENT_WORMHOLES_BLOCKED = "movement.wormholes_blocked"
# PERMIT -> jednostki mogą przelatywać przez mgławice (Shared Research).
POINT_MOVEMENT_THROUGH_NEBULA = "movement.through_nebula"
# PERMIT -> a ship starting its move in a nebula keeps its move value (Empyrean Voidborn:
# "Nebulae do not affect your ships' movement"); read in ``movement.move_value``.
POINT_MOVEMENT_NEBULA_IGNORED = "movement.nebula_ignored"
# MODIFY -> delta liczby myśliwców/piechoty za jeden koszt (ctx: base_type; Regulated Conscription).
POINT_PRODUCTION_UNITS_PER_COST = "production.units_per_cost"
# FORBID -> typy jednostek gracza, które tracą SUSTAIN DAMAGE (Publicize Weapon Schematics).
POINT_UNIT_SUSTAIN_LOST = "units.sustain_lost"
# FORBID -> limit odświeżanych planet w kroku 3 fazy agendy (liczby jako napisy; Checks and
# Balances „Against": 3). Gracz z limitem wybiera planety w decyzji (``COMPONENT_READIED``).
POINT_PLANETS_READY_LIMIT = "agenda.planets_ready_limit"
# PERMIT -> wybrana karta strategii trafia do innego gracza (Checks and Balances).
POINT_STRATEGY_GIVE_CHOSEN = "strategy.give_chosen_card"
# PERMIT -> badanie technologii przez kartę Technology bez wydawania zasobów (Minister of Sciences).
POINT_TECHNOLOGY_SC_FREE = "technology.strategy_card_free"
# --- Xxcha Kingdom (RULES.md 62.9) ---
# PERMIT -> gracz wydaje wpływ jak zasoby i zasoby jak wpływ (Archon's Gift): planeta wnosi do
# płatności większą z dwóch wartości; tylko WYDAWANIE, nie inne efekty (F_xxcha).
POINT_PAYMENT_FLEX_SPEND = "payment.flex_spend"
# PERMIT -> "when you exhaust a planet, you may swap its resource and influence values for that
# exhaustion" (PAX Archon's Gift). Read by ``payment.planet_swap`` (spending and agenda votes);
# ``payment.flex_spend`` answers true for it too, so every spending reader serves both cards.
POINT_PAYMENT_PLANET_SWAP = "payment.planet_swap"
# MODIFY -> dodatkowe głosy za KAŻDĄ planetę wyczerpaną do głosowania (Elder Qanoj: +1; planeta
# z 0 wpływu też może wtedy głosować - F_xxcha).
POINT_AGENDA_VOTES_PER_PLANET = "agenda.votes_per_planet"
# PERMIT -> efekty gry nie mogą zabronić graczowi głosowania (Elder Qanoj).
POINT_AGENDA_VOTE_UNBLOCKABLE = "agenda.vote_unblockable"
# PERMIT -> gracz może anulować zagraną kartę akcji bez karty w ręce (Instinct Training; jawne:
# technologia gotowa + żeton w strategy pool). ctx: ``player`` (zagrywający), ``card``.
POINT_ACTION_CARD_CANCELLER = "action_cards.canceller"
# CANNOT claims (``register_cannot``) -> the played action card resolves: an ENABLING claim = "this
# card cannot be canceled" (Black Market Dealings); nobody may cancel it (R_abilities 6, 6.1).
# ctx: ``player`` (who plays it), ``card``.
POINT_ACTION_CARD_RESOLVES = "action_cards.resolves"
# --- Argent Flight (RULES.md 62.11) ---
# PERMIT -> gracz zawsze głosuje PIERWSZY w fazie agendy, także jako mówca (Zeal).
POINT_AGENDA_VOTE_FIRST = "agenda.vote_first"
# MODIFY -> dodatkowe kości AFB dla JEDNEJ grupy jednostek gracza przy jednym rzucie AFB
# (commander Argent, Strike Wing Ambuscade; odpowiednik ``space_cannon.extra_dice``).
POINT_COMBAT_AFB_EXTRA_DICE = "combat.afb_extra_dice"
# PERMIT -> trafienia AFB gracza ponad liczbę myśliwców przeciwnika uszkadzają statki przeciwnika
# z SUSTAIN DAMAGE wybrane przez gracza (Raid Formation).
POINT_COMBAT_AFB_RAID = "combat.afb_raid"
# FORBID jako zbiór "<base_type>:<najniższy wynik>": każdy wynik AFB tej grupy >= progu niszczy też
# 1 piechotę przeciwnika w przestrzeni aktywnego systemu (Strike Wing Alpha II: "destroyer:9").
POINT_COMBAT_AFB_INFANTRY_KILL = "combat.afb_infantry_kill"
# PERMIT -> inni gracze (``ctx["mover"]``) nie mogą przelatywać statkami przez system
# ``ctx["position"]``. Pytany KAŻDY gracz poza ruszającym (Aerie Hololattice).
POINT_MOVEMENT_PASSAGE_BLOCKED = "movement.passage_blocked"
# PERMIT -> in the space combat in ``ctx["position"]`` the player cannot resolve abilities that
# would move ships (retreats stay allowed - unlike ``ActiveCombat.no_retreat``); the ONE reader
# is ``retreat.ships_move_destinations`` (PAX Ipswitch, R67.8).
POINT_MOVEMENT_SHIP_ABILITIES_LOCKED = "movement.ship_abilities_locked"
# MODIFY -> extra capacity of each unit of ``ctx["base_type"]`` in ``ctx["position"]`` (PAX
# Magmus: war suns gain +1 per war sun/flagship/supernova); read by ``capacity.capacity_report``
# and ``movement._capacity_provided``.
POINT_CAPACITY_BONUS = "capacity.bonus"
# MODIFY -> flat capacity the player gets in ``ctx["position"]`` (not per unit): Plenary Orbital
# "Up to 8 fighters in this system do not count against your ships' capacity". Read by
# ``capacity.capacity_report`` (one reader for the whole system).
POINT_CAPACITY_SYSTEM_BONUS = "capacity.system_bonus"
# PERMIT -> a unit type of the hook owner that does NOT count against capacity in
# ``ctx["position"]`` (Valkyrie Exoskeleton PAX). Read by ``capacity.capacity_report``.
POINT_CAPACITY_CARGO_EXEMPT = "capacity.cargo_exempt"
# PERMIT -> the group in ``ctx["position"]`` may use its SPACE CANNON against the active system
# without DEEP SPACE CANNON (PAX Trrakan: systems with your command tokens adjacent to the
# active system); read only by ``space_cannon.fires_remotely``.
POINT_SPACE_CANNON_REMOTE = "space_cannon.remote"
# PERMIT -> the hook owner's units in ``ctx["position"]`` may use the unit ability named by
# ``ctx["ability"]`` ("afb" / "bombardment") against the active system ``ctx["active"]`` at
# range (PAX Trrakan: every unit ability, not only SPACE CANNON - user 2026-12-08). Read by
# ``battle.remote_afb_units`` and ``invasion_bombard.remote_bombard_units``; the SPACE CANNON
# reader keeps its own point ``space_cannon.remote``.
POINT_UNIT_ABILITY_REMOTE = "unit_ability.remote"
# MODIFY -> wartość PRODUCTION samej PLANETY gracza (``ctx["planet"]``, ``position``) - planeta
# produkuje „jak jednostka” (Aerie Hololattice: planeta ze strukturą gracza = PRODUCTION 1).
POINT_PRODUCTION_PLANET_VALUE = "production.planet_value"
# PERSISTENT -> a card-granted production window is finished (produced or "Finish production"),
# ctx: source (the card's ``covers`` key), produced (bool). Fired by ``production.produce`` when the
# grant is consumed and by ``production.skip_grant``; PAX Discretionary Spending / Pax Magnifica
# continue their agenda step through it (R51 §51.11).
POINT_PRODUCTION_FINISHED = "production.finished"
# --- L1Z1X Mindnet (RULES.md 62.12) ---
# PERMIT -> przy przejęciu planety cudze struktury NIE są niszczone od razu (Assimilate wymienia je
# w hooku „gain control”; czego nie wymieni, niszczy sam).
POINT_CONTROL_STRUCTURES_REPLACED = "control.structures_replaced"
# PERMIT -> Planetary Shield nie blokuje BOMBARDMENT gracza (2RAM); jednostki nadal mają tarczę.
POINT_BOMBARDMENT_IGNORES_SHIELD = "bombardment.ignores_planetary_shield"
# PERMIT -> game effects cannot prevent this player's BOMBARDMENT (PAX 2RAM: laws that ban planets,
# unit abilities lost in an Entropic Scar / Quietus - ``invasion_bombard.bombard_targets`` and
# ``bombard_groups``). The ordinary shield clause stays ``bombardment.ignores_planetary_shield``.
POINT_BOMBARDMENT_PREVENTION_IMMUNE = "bombardment.prevention_immune"
# FORBID -> typy sił naziemnych gracza, które bombardują „jak statek”, gdy nie walczą (Annihilator).
POINT_BOMBARDMENT_GROUND_UNITS = "bombardment.ground_units"
# FORBID -> typy jednostek gracza, których trafienia w walce kosmicznej muszą trafić statki
# przeciwnika inne niż myśliwce, o ile się da ([0.0.1]: flagowiec i pancerniki).
POINT_COMBAT_HITS_TO_NON_FIGHTERS = "combat.hits_to_non_fighters"
# PERMIT -> the hook owner's unit type (ctx: base_type) cannot be destroyed by a "Direct Hit"
# action card (Magen Defense Grid PAX: war suns). Asked of the unit's owner in
# ``hooks/reactions_combat._direct_hit_immune``.
POINT_COMBAT_DIRECT_HIT_IMMUNE = "combat.direct_hit_immune"
# PERMIT -> the hook owner's unit type (ctx: base_type) is untouched by an effect of
# ``ctx["kind"]`` ("action_card" / "anomaly" / "owner_ability", see ``core/unit_immunity``) coming
# from ``ctx["source_player"]``; asked of the unit's owner (PAX Tyrant's Lament, Plenary Orbital).
POINT_UNIT_IMMUNITY = "unit.immunity"
# FORBID jako zbiór "<karta>:<koszt>": wyczerpanie karty i OSOBNA zapłata kosztu zasobami ignoruje
# WSZYSTKIE prerekwizyty badanej technologii (Inheritance Systems: "is:2").
POINT_TECHNOLOGY_PAID_IGNORE_ALL = "technology.paid_ignore_all"
# --- Embers of Muaat (RULES.md 62.13) ---
# PERMIT -> statki gracza przelatują PRZEZ supernowe (węzeł pośredni trasy; Gashlai Physiology).
POINT_MOVEMENT_THROUGH_SUPERNOVA = "movement.through_supernova"
# PERMIT -> jednostki gracza wchodzą DO supernowej (cel ruchu, odwrót, wejście sił; Magmus Reactor).
POINT_MOVEMENT_INTO_SUPERNOVA = "movement.into_supernova"
# MODIFY -> wartość PRODUCTION samego SYSTEMU (``ctx["position"]``) „jak jednostki” gracza -
# producent w przestrzeni (Magmus Reactor: supernowa z jednostką gracza = PRODUCTION 5).
POINT_PRODUCTION_SYSTEM_VALUE = "production.system_value"
# PERMIT -> gracz ma zdolność PRODUCTION na planszy spoza jednostek (warunek eliminacji, Magmus Ω).
POINT_ELIMINATION_HAS_PRODUCTION = "elimination.has_production"
# --- Clan of Saar (RULES.md 62.14) ---
# PERMIT -> struktura gracza (``ctx["base_type"]``) stoi w PRZESTRZENI i rusza się / wycofuje jak
# statek, a zablokowana ginie (Floating Factory) - ``core/floating_structures``.
POINT_UNIT_FLOATING_STRUCTURE = "units.floating_structure"
# PERMIT -> gracz-właściciel hooka zabrania INNEMU graczowi (``ctx["activator"]``) aktywować system
# ``ctx["position"]`` (Chaos Mapping) - sprawdzane w ``tactical.activate_system``.
POINT_TACTICAL_ACTIVATION_BLOCKED = "tactical.activation_blocked"
# --- Mahact Gene-Sorcerers (RULES.md 62.23) ---
# PERMIT -> the active player may activate a system that already holds their own command token
# (Il Na Viroset; ctx: position) - ``tactical.activate_system`` returns both tokens, ends the turn.
POINT_TACTICAL_ACTIVATE_OWN_TOKEN = "tactical.activate_own_token"
# FORBID (set of ready relic ids) -> the active player may activate a system that already holds
# their own command token as a NORMAL tactical action: one tactics token is returned to the
# reinforcements (no second token is placed) and the turn does not end (unlike Il Na Viroset).
# The engine exhausts the returned relic. Luxarch Treatise (PAX).
POINT_TACTICAL_ACTIVATE_OWN_TOKEN_NORMAL = "tactical.activate_own_token_normal"
# FORBID -> outcomes the player must vote for (Genetic Recombination; ctx: agenda) - checked in
# ``agenda_phase.cast_vote`` / ``abstain``.
POINT_AGENDA_REQUIRED_OUTCOME = "agenda.required_outcome"
# FORBID -> promissory note templates the player cannot receive (Hubris: "_an") - checked in
# ``promissory_notes.transfer`` / ``giveable``.
POINT_PROMISSORY_CANNOT_RECEIVE = "promissory.cannot_receive"
# MODIFY -> docelowa wartość ruchu JEDNEGO statku (``ctx``: ``from``, ``base_type``); 0 = brak.
# Silnik bierze max(własna, docelowa) po regule mgławicy, przed premiami (Captain Mendosa).
POINT_MOVEMENT_SINGLE_SHIP_VALUE = "movement.single_ship_value"
# PERMIT -> gracz zdobywa cele bez kontroli planet swojego systemu domowego (Nomadic).
POINT_OBJECTIVES_IGNORE_HOME_CONTROL = "objectives.ignore_home_control"
# --- Naaz-Rokha Alliance (RULES.md 62.15) ---
# PERMIT -> gracz eksplorujący planetę ``ctx["planet"]`` może dobrać 1 dodatkową kartę i wybrać
# jedną do rozstrzygnięcia (Distant Suns) - ``exploration.extra_draw_allowed``.
POINT_EXPLORATION_EXTRA_DRAW = "exploration.extra_draw"
# MODIFY -> influence a player must spend to explore the planet (ctx: planet, trait); PAX
# Preservation of Historical Sites "For" (R51 §51.11). Read in ``exploration.start_exploration``.
POINT_EXPLORATION_PLANET_COST = "exploration.planet_cost"
# FORBID (zbiór id wariantów) -> siły naziemne gracza w PRZESTRZENI systemu ``ctx["position"]``,
# które teraz walczą w walce kosmicznej jak statki, z wartościami podanego wariantu (Z-Grav
# Eidolon, Eidolon Maximum) - ``ship_roles`` (walka kosmiczna, Assault Cannon, cele).
POINT_COMBAT_SPACE_GROUND_VARIANT = "combat.space_ground_variant"
# PERMIT -> siła naziemna gracza (``ctx["base_type"]``) w przestrzeni rusza się i wycofuje jak
# statek ze swoją wartością ruchu (Eidolon Maximum) - ``floating_structures.moves_as_ship``.
POINT_UNIT_GROUND_MOVES_AS_SHIP = "units.ground_moves_as_ship"
# FORBID (typy jednostek) -> efekty gry nie mogą STAWIAĆ tych jednostek gracza (Eidolon Maximum:
# „Game effects cannot place or produce your mechs”) - ``unit_ops.place_units``,
# ``board_reinforcements.can_place``.
POINT_UNIT_PLACE_FORBIDDEN = "units.place_forbidden"
# FORBID (typy jednostek) -> jednostki gracza, którym NIE wolno przypisać trafień ze zdolności
# jednostek (Space Cannon, bombardowanie; Eidolon Maximum) - ``battle.ability_hit_targets``.
POINT_COMBAT_ABILITY_HIT_IMMUNE = "combat.ability_hit_immune"
# --- Naalu Collective (RULES.md 62.16) ---
# PERMIT -> myśliwce gracza ponad pojemność liczą się do puli floty zamiast przepadać (Fighter II
# ma to z aliasu ``ff2``; Hybrid Crystal Fighter II - hook) - ``capacity`` / ``fleet_pool``.
POINT_FLEET_POOL_FIGHTERS_OVERFLOW = "fleet_pool.fighters_overflow"
# MODIFY -> delta liczby myśliwców ponad pojemność, które razem liczą się jako 1 statek puli floty
# (baza 1; Hybrid Crystal Fighter II: +1 = „count as 1/2 of a ship”) - ``fleet_pool``.
POINT_FLEET_POOL_FIGHTERS_PER_SHIP = "fleet_pool.fighters_per_ship"
# FORBID (typy jednostek) -> statki gracza, które w inwazji w systemie ``ctx["position"]`` lądują
# i walczą na planetach jak siły naziemne (Matriarch: myśliwce) - ``ship_roles.ground_force_types``.
POINT_INVASION_GROUND_FORCE_TYPES = "invasion.ground_force_types"
# FORBID (rodzaje podglądu) -> ukryte informacje, które gracz widzi stale (M'aban:
# ``neighbors_promissory``, ``agenda_top``, ``agenda_bottom``) - ``core/peek.py``.
POINT_INFO_PEEK = "info.peek"
# --- Capture (RULES.md 61.5) i Vuil'raith Cabal (62.17) ---
# PERMIT -> gracz przechwytuje zniszczoną jednostkę (ctx: player = właściciel, base_type,
# position, zone) - ``capture.on_destroyed`` (Devour, The Terror Between, Reanimator).
POINT_CAPTURE_DESTROYED = "capture.destroyed"
# FORBID (pozycje) -> systemy, które jednostki gracza czynią gravity rift (Dimensional Tear) -
# ``map_anomalies.extra_anomalies`` -> ``HexGrid.sync_extra_anomalies``.
POINT_MAP_GRAVITY_RIFTS = "map.gravity_rifts"
# FORBID (pozycje) -> szczeliny, za które statki gracza nie rzucają (Dimensional Tear) -
# ``movement_paths.rift_roll_nodes``.
POINT_MOVEMENT_RIFT_NO_ROLL = "movement.rift_no_roll"
# PERMIT -> w tym ruchu statki gracza nie rzucają za żadną szczelinę i dostają JEDNO dodatkowe +1,
# gdy trasa wychodzi z/przechodzi przez szczelinę (Crucible) - ``movement_paths.rift_bonus``.
POINT_MOVEMENT_RIFT_EXTRA_BONUS = "movement.rift_extra_bonus"
# PERMIT -> gracz produkuje jednostki, zwracając przechwycone tego typu zamiast zasobów
# (Amalgamation) - ``production.produce`` (``captured``).
POINT_PRODUCTION_CAPTURED_FREE = "production.captured_free"
# MODIFY -> ile myśliwców/piechoty w kroku produkcji nie liczy się do limitu PRODUCTION (That Which
# Molds Flesh: +2) - ``production.free_small_units``.
POINT_PRODUCTION_FREE_SMALL_UNITS = "production.free_small_units"
# PERMIT -> zwrot 1 przechwyconej jednostki typu ulepszanej jednostki ignoruje wszystkie
# prerekwizyty ulepszenia (Riftmeld) - ``technology`` (skip ``captured:<właściciel>``).
POINT_TECHNOLOGY_CAPTURED_SKIP = "technology.captured_skip"
# PERMIT -> zdobyty przełom wprowadza The Fracture bez rzutu (Al'raith Ix Ianovar) -
# ``expeditions.gain_breakthrough``.
POINT_BREAKTHROUGH_FRACTURE_NO_ROLL = "breakthrough.fracture_no_roll"
# --- Titans of Ul (RULES.md 62.18) ---
# FORBID (typy struktur) -> struktury gracza, które są TEŻ siłami naziemnymi (Hel-Titan: ``pds``) -
# ``ship_roles.structure_ground_forces`` (obrońcy planety, walka naziemna, bombardowanie).
POINT_UNIT_STRUCTURE_GROUND_FORCES = "units.structure_ground_forces"
# FORBID (typy sił naziemnych) -> siły naziemne gracza, które są TEŻ strukturami (PAX Letani
# Behemoth: ``mech``) - the opposite direction of the point above (F_ul.md:42-46 is the template).
# The ONE reader is ``ship_roles.ground_force_structures``.
POINT_UNIT_GROUND_FORCE_STRUCTURES = "units.ground_force_structures"
# FORBID -> base types of the player's ground forces that cannot be transported while on a planet
# (PAX Letani Behemoth). The ONE reader is ``movement.planet_cargo_forbidden``; retreat and the
# route preview read it too.
POINT_MOVEMENT_PLANET_CARGO_FORBIDDEN = "movement.planet_cargo_forbidden"
# PERMIT -> gracz może postawić 1 mecha i 1 piechotę zamiast PDS (Hecatoncheires: DEPLOY) -
# ``strategy_cards.common.place_structure(instead_mech=True)``.
POINT_STRUCTURE_PDS_AS_MECH = "structures.pds_as_mech"
# PERMIT -> gdy jednostki gracza używają PRODUCTION, może zdobyć 1 TG przed zapłatą (Tungstantus) -
# ``production.produce(commander_trade_good=True)``.
POINT_PRODUCTION_GAIN_TRADE_GOOD = "production.gain_trade_good"
# FORBID -> positions a MOVING unit treats as adjacent to every system on its route (ctx:
# ``position``, ``base_type``) - movement only, not board adjacency (Memoria, RULES.md 62.21).
POINT_MOVEMENT_UNIT_EXTRA_ADJACENT = "movement.unit_extra_adjacent"
# FORBID -> base types the player produces without spending resources: their cost is left out of
# the order's total (Navarch Feng: the flagship, RULES.md 62.21).
POINT_PRODUCTION_FREE_TYPES = "production.free_types"
# FORBID -> ``"<base_type>|<hits_on>|<dice>|<afb_hits_on>|<afb_dice>"``: ONE ship of that group
# fights with these values and may use SUSTAIN DAMAGE (The Cavalry, RULES.md 62.21).
POINT_COMBAT_CHAMPION = "combat.champion"
# FORBID -> base types of the player's NON-ship units in the space area of their space combat
# that may use SUSTAIN DAMAGE to cancel hits against their ships (Quantum Manipulator, 62.21).
POINT_COMBAT_HIT_SHIELDS = "combat.hit_shields"
# PERMIT -> the player's non-ship units with PLANETARY SHIELD gain SUSTAIN DAMAGE for this combat
# and may cancel, with it, a hit produced against ANY of their units in the system (PAX Graviton
# Laser System). The ONE reader is ``battle_units.hit_shields``.
POINT_COMBAT_PLANETARY_SHIELD = "combat.planetary_shield_sustain"

# Rodzaje źródeł hooka (kto "posiada" wyjątek).
# PERMIT -> the player's "research" is replaced by another effect (Propagation: "When you would
# research a technology: Gain 3 command tokens instead") - ``technology.apply_research``.
POINT_TECHNOLOGY_RESEARCH_REPLACED = "technology.research_replaced"
# MODIFY -> command tokens the replacement really gains for one research (capped by
# reinforcements); the same count the replacement decision gives
# (``technology.replaced_research_info``).
POINT_TECHNOLOGY_RESEARCH_REPLACED_TOKENS = "technology.research_replaced_tokens"
# PERMIT: the player gains ocean cards for coexisting planets (Oceanbound, ``core/oceans``).
POINT_COEXISTENCE_OCEAN_CARDS = "coexistence.ocean_cards"
# FORBID (set of player ids): holders of a -1 resource research discount (Aello).
POINT_TECHNOLOGY_COST_DISCOUNTS = "technology.cost_discounts"
# MODIFY: extra move value a ship gets for the route it takes (D.W.S. Luminous); ctx
# ``base_type``, ``route``.
POINT_MOVEMENT_ROUTE_BONUS = "movement.route_bonus"
# PERMIT -> the player cannot vote on agendas (Galactic Threat) - ``agenda_phase._open_card``
# puts them in ``agenda.blocked`` unless ``agenda.vote_unblockable``.
POINT_AGENDA_CANNOT_VOTE = "agenda.cannot_vote"
# --- Council Keleres (RULES.md 62.25) ---
# FORBID -> extra neighbours of the hook's owner (player ids; ctx: presence = {position: player
# ids present}, grid) - made symmetric in ``neighbors.neighbors_by_player`` (I.I.H.Q.).
POINT_NEIGHBORS_EXTRA = "neighbors.extra"
# PERMIT -> the hook's owner forbids ``ctx["committer"]`` to commit ground forces to
# ``ctx["planets"]`` in one commit (Omniopiares: the committer cannot pay) -
# ``invasion.require_commit_allowed``.
POINT_INVASION_COMMIT_BLOCKED = "invasion.commit_blocked"
# PERSISTENT -> run for the LENDER (``economy.commodity_lender``) when ``ctx["spender"]`` just spent
# commodities as trade goods through ``economy.spend_as_trade_goods`` (ctx: spender, amount,
# commodities) - the lender pays its cost at that moment (Xander Alexin Victori III exhausts).
POINT_PAYMENT_TRADE_GOODS_SPENT = "payment.trade_goods_spent"
# PERSISTENT -> run for the SPENDER right after ``ctx["amount"]`` trade goods were paid as a COST
# (not commodities, not a gift: ``taken=False``; ctx: player, amount) - the ONE reader is
# ``economy.spend_trade_goods``. PAX L4 Disruptors ("After you spend 2 or more trade goods, gain 1
# trade good", T-0114). A payment of N trade goods is ONE spend.
POINT_PAYMENT_TRADE_GOODS_PAID = "payment.trade_goods_paid"
# PERSISTENT -> the agenda is discarded without effect (Deadly Plot - ``agenda_phase.void_agenda``;
# ctx: agenda) before its predictions expire (Operation Archon still pays, F_keleres odlynn 3).
POINT_AGENDA_VOIDED = "agenda.voided"
# MODIFY -> breach tokens the player owns (Incursion - ``core/breaches.tokens_owned``, 62.28).
POINT_BREACH_TOKENS = "breaches.tokens"
# FORBID -> wormhole types the player's own ships cannot move or retreat THROUGH (Sundered: all but
# epsilon). Unlike ``movement.wormholes_blocked`` the wormholes themselves keep working.
POINT_MOVEMENT_WORMHOLES_UNUSABLE = "movement.wormholes_unusable"
# FORBID -> systems where units of ``ctx["owner"]`` are destroyed as soon as they move or are
# placed there (Sundered: Ahk Creuxx) - the ONE reader is ``unit_ops.destroy_intruders``.
POINT_UNITS_DESTROYED_IN = "units.destroyed_in"
# PERMIT -> the units of ``ctx["victim"]`` in ``ctx["position"]`` lose all their unit abilities;
# asked about every OTHER player (Quietus) - the ONE reader is ``core/unit_abilities.lost``.
POINT_UNIT_ABILITIES_LOST = "units.abilities_lost"
# PERMIT -> the player can DEPLOY units straight from reinforcements in the Commit Ground Forces
# step, so the invasion opens even with nothing to land (Revenant; ctx: ``position``).
POINT_INVASION_DEPLOY_COMMIT = "invasion.deploy_commit"
# PERMIT -> any of the player's moving ships may transport the player's structures (PDS, space
# dock), needing and using no capacity (Miniaturization, RULES.md 62.29) - ``movement.move_fleet``.
POINT_MOVEMENT_STRUCTURES_TRANSPORTED = "movement.structures_transported"
# PERMIT -> the player's units of ``ctx["base_type"]`` in zone ``ctx["zone"]`` ("space" / planet)
# have no unit abilities there (Miniaturization: structures in a space area) - the ONE reader is
# ``core/unit_abilities.zone_lost``.
POINT_UNIT_ZONE_ABILITIES_LOST = "units.zone_abilities_lost"
# FORBID -> ``"<base_type>:<once|each>"``: the player's ships of that type in the active system use
# the SPACE CANNON of the player's structures in their space area in Space Cannon Offense; "once" =
# each structure is triggered by one ship, "each" = every ship may use the same structure
# (Linkship I / II, RULES.md 62.29) - the ONE reader is ``space_cannon.borrowed_shooters``.
POINT_SPACE_CANNON_BORROWED = "space_cannon.borrowed"
# PERMIT -> asked of every OTHER player when ``ctx["discarder"]`` would discard action cards: the
# cards go onto that player's component instead of the discard pile (Data Skimmer, RULES.md
# 62.29) - the ONE reader is ``card_draw``.
POINT_ACTION_CARDS_SKIMMED = "action_cards.skimmed"
# PERMIT -> the player may score secret objectives other players have scored, outside the secret
# limit and the one-per-phase limit, without a victory point (Plots Within Plots, RULES.md 62.30)
# - the ONE reader is ``objectives.foreign_secret_owner``.
POINT_OBJECTIVES_FOREIGN_SECRETS = "objectives.foreign_secrets"
# FORBID -> planets the player treats as controlled when a SECRET objective's requirements are
# checked (Captain Aroz, RULES.md 62.30) - the ONE reader is ``objective_progress.View``.
POINT_OBJECTIVES_SECRET_PLANETS = "objectives.secret_planets"
# MODIFY -> +N to every die the player rolls against ``ctx["opponent"]`` (``ctx["kind"]`` =
# combat / afb / space_cannon / bombardment; Assail, RULES.md 62.30) - asked of the ROLLER, unlike
# the defender-side ``space_cannon.roll_modifier`` / ``bombardment.roll_modifier``.
POINT_ROLL_VS_PLAYER = "combat.roll_vs_player"
SOURCE_FACTION = "faction"
SOURCE_TECHNOLOGY = "technology"
SOURCE_AGENDA = "agenda"  # prawo w grze (decks.agenda_laws) - obowiązuje KAŻDEGO gracza
SOURCE_PROMISSORY = "promissory"  # notka leżąca w strefie gracza (promissory_notes_in_play)
SOURCE_RELIC = "relic"  # relikt przed graczem (PlayerState.relics)
SOURCE_LEADER = "leader"  # lider odblokowany lub gotowy (stan domyślny z danych frakcji)
SOURCE_BREAKTHROUGH = "breakthrough"  # odblokowany przełom frakcji
SOURCE_EFFECT = "effect"  # efekt trwały z magazynu (GameState.active_effects)
# Wydarzenie galaktyczne AKTYWNE w grze (``GameState.galactic_event``, R_status_phase notes/1.2):
# źródło globalne - obowiązuje KAŻDEGO gracza, dopóki wydarzenie jest w grze.
SOURCE_EVENT = "event"
# Legendarna planeta kontrolowana przez gracza (karta zdolności legendarnej, RULES.md 60).
SOURCE_PLANET = "planet"
# Jednostka frakcyjna z polem ``ability`` (flagowiec, mech, ulepszenie frakcyjne) — id WARIANTU,
# którego gracz używa (RULES.md 61.3). Hook sam sprawdza, czy jednostka jest w danym systemie.
SOURCE_UNIT = "unit"
# Zasada ogólna z elementu planszy (Entropic Scar - RULES.md 1.5): źródło posiada KAŻDY gracz,
# a hook sam sprawdza warunek (np. statki w bliźnie). Rejestracja: ``declare_rule_source``.
SOURCE_RULE = "rule"
_RULE_SOURCES: set[str] = set()
# Sources that are "your faction abilities or technologies" for a unit (PAX Tyrant's Lament:
# they do not apply to it, R67). The card text names only faction abilities and technologies, so
# generic technologies and faction technologies/unit upgrades are in; leaders, breakthroughs,
# relics, laws and effects are NOT - they still apply to the unit.
OWNER_UNIT_SOURCES = frozenset({SOURCE_FACTION, SOURCE_TECHNOLOGY})


def declare_rule_source(rule_id: str) -> HookSource:
    """Zgłasza zasadę ogólną jako źródło hooków posiadane przez każdego gracza."""
    _RULE_SOURCES.add(rule_id)
    _registry_changed()
    return HookSource(SOURCE_RULE, rule_id)


class HookKind(Enum):
    """Rodzaj hooka; kolejność wartości = kolejność rozstrzygania (RULES.md 43.1 pkt 5)."""

    REPLACE = 0
    FORBID = 1
    PERMIT = 2
    MODIFY = 3
    TRIGGER = 4
    PERSISTENT = 5


@dataclass(frozen=True)
class HookSource:
    """Komponent, który wnosi wyjątek (np. frakcja ``arborec``, technologia ``amd``)."""

    kind: str
    component_id: str


@dataclass(frozen=True)
class CannotClaim:
    """An ability that uses the word "cannot" (R_abilities rules-reference/6, 6.1).

    The claim is about the outcome of its point: ``enabling`` = the event cannot be stopped
    ("this card cannot be canceled"); otherwise it is a cancel claim = the event cannot happen
    ("players cannot ..."). ``persistent`` = a lasting ability (faction, technology, law, effect
    for a duration); otherwise a one-time ability (the text of a card being resolved).
    """

    persistent: bool
    enabling: bool

    @property
    def precedence(self) -> tuple[bool, bool]:
        """Higher wins: persistent over one-time, then enabling over cancel (6.1)."""
        return (self.persistent, self.enabling)


HookFn = Callable[[GameState, str, Mapping[str, Any]], Any]
# Warunek hooka zdarzenia sprawdzany w chwili wyzwolenia: (stan, gracz, kontekst) -> bool.
ConditionFn = Callable[[GameState, str, Mapping[str, Any]], bool]
# Efekt jednorazowy komponentu (np. karty akcji): (stan-klon, rejestr, gracz, parametry) -> None.
# Mutuje przekazany klon; błąd walidacji = ValueError (wołający pracuje na klonie).
# ``registry`` typowany jako Any, by uniknąć cyklu importów (registry importuje ten moduł).
EffectFn = Callable[[GameState, Any, str, Mapping[str, Any]], None]


@dataclass(frozen=True)
class Hook:
    """Jeden zarejestrowany wyjątek."""

    point: str
    source: HookSource
    kind: HookKind
    fn: HookFn
    seq: int  # kolejność rejestracji (rozstrzyga remis w obrębie rodzaju)
    covers: str | None = None  # "<kategoria>:<id>" komponentu, który hook implementuje
    # --- tylko hooki zdarzeń (``on_event``) ---
    optional: bool = False  # „you may ...” -> oferta zamiast automatycznego uruchomienia
    where: tuple[tuple[str, str], ...] = ()  # filtr kontekstu zdarzenia (np. phase=strategy)
    condition: ConditionFn | None = None  # warunek sprawdzany przy wyzwoleniu
    label: str = ""  # opis dla UI/oferty
    # Wybór gracza (RULES.md 56): opis wejść formularza (liczy legalne opcje silnik). Z ``optional``
    # = oferta „may" (można odmówić); z ``decide`` = decyzja OBOWIĄZKOWA: gdy wybór jest realny,
    # silnik pyta gracza (nigdy nie wybiera za niego), a gdy opcja jest jedna - stosuje ją od razu.
    inputs: OfferInputsFn | None = None
    decide: bool = False
    # Kto podejmuje decyzję, jeśli to NIE właściciel źródła (np. ofiara Assault Cannon).
    decider: DeciderFn | None = None
    # Moduł wariantu (źródło, np. "black_spectrum"): hook działa TYLKO w grze, w której ten
    # moduł nałożył erratę na komponent ``covers``/źródła; ``None`` = wersja oficjalna
    # (wyłączana, gdy komponent podmieniono). Patrz ``variant_active`` i core/variants.py.
    variant: str | None = None
    # A "cannot" ability (``register_cannot``): its fn says whether the claim applies in ctx.
    cannot: CannotClaim | None = None
    # A hook that PURGES the leader it covers at this moment ("At the end of that game round ...
    # purge this card", PAX Darktalon Treilla). ``leaders`` trusts this declaration instead of
    # treating "any ROUND.END hook for the card" as a purge.
    purges_leader: str | None = None
    # Stable identity (T-0486):
    # ``"<module>.<qualname>|<point>|<source.kind>:<component_id>|<covers>|<variant>|<extra>"``
    # (``extra`` = an event hook's ``where`` filter), independent of import/registration order,
    # so a saved offer resolves to its own hook after a code update adds or removes an earlier
    # hook (which shifts ``seq``). Empty for hooks constructed directly (tests); every
    # registered hook gets one at registration.
    hook_id: str = ""


# Opis wyborów gracza dla efektu (formularz UI): (stan, rejestr, gracz) -> lista wejść.
InputsFn = Callable[[GameState, Any, str], list[dict[str, Any]]]
# Opis wyborów dla oferty/decyzji hooka zdarzenia: (stan, rejestr, decydent, kontekst) -> wejścia.
OfferInputsFn = Callable[[GameState, Any, str, Mapping[str, Any]], list[dict[str, Any]]]
# Wskazanie decydenta: (stan, właściciel źródła, kontekst) -> id gracza.
DeciderFn = Callable[[GameState, str, Mapping[str, Any]], str]

_REGISTRY: list[Hook] = []
_EFFECTS: dict[str, EffectFn] = {}
_INPUTS: dict[str, InputsFn] = {}
# Efekty/wejścia/zdolności WERSJI WARIANTU komponentu: (źródło modułu, klucz) -> funkcja.
_VARIANT_EFFECTS: dict[tuple[str, str], EffectFn] = {}
_VARIANT_INPUTS: dict[tuple[str, str], InputsFn] = {}
_VARIANT_ABILITIES: dict[tuple[str, str], EffectFn] = {}
_VARIANT_ABILITY_INPUTS: dict[tuple[str, str], InputsFn] = {}
_DATA_DRIVEN: set[str] = set()
# Fully coded PAX components. A component with a partial registration (some clauses not
# automated yet) is declared here per content-set source: the report must not call it ``coded``
# (T-0110 follow-up). Key = (variant source or ``None``, component key).
_PARTIAL: dict[tuple[str | None, str], str] = {}
# Declarations made for a component VERSION: (źródło modułu, klucz komponentu). A PAX entry
# declared this way counts only while that source's version is in play (R67 §67.8 point 7).
_VARIANT_DATA_DRIVEN: set[tuple[str, str]] = set()
# Components replaced by errata (`declare_superseded`): counted as covered in the reports,
# but the engine implements only the winning version, so they get no hook of their own.
_SUPERSEDED: set[str] = set()
# Zdolności technologii używane NIE jako akcja (np. Psychoarchaeology) - RULES.md 57.
_ABILITIES: dict[str, EffectFn] = {}
_ABILITY_INPUTS: dict[str, InputsFn] = {}
_loaded = False

# The two hot caches: ``covered_components`` answers and the by-point hook index live in
# ONE epoch object, ``_HOOK_CACHES``. Every registration that can change either answer
# calls ``_registry_changed()``, which swaps in a fresh empty epoch with a single
# assignment. Builders build into LOCAL structures and publish with one assignment/store,
# guarded by the ``_HOOK_CACHES is caches`` identity check before the store: a build that
# started before a registration publishes into its captured (now orphaned) epoch or not
# at all, so a stale value can never be served after the swap; concurrent first reads
# each publish a complete value (last one wins, all identical), never a half-filled
# shared structure. Epochs are replaced wholesale, so a swapped-out epoch (and the
# registries it keys) is garbage-collected with it.
class _HookCaches:
    """One cache epoch: ``covered_components`` answers and the by-point hook index."""

    __slots__ = ("covered", "index")

    def __init__(self) -> None:
        # (registry object itself, exclusion tuple) -> frozenset. The registry is the
        # immutable static-data object (``registry.py``), hashable by identity; holding
        # it in the key keeps it alive for the epoch - never a bare ``id()``.
        self.covered: dict[tuple[Any, Any], frozenset[str]] = {}
        # point -> hooks in ``seq`` order, frozen tuples; ``None`` = not built this epoch.
        self.index: dict[str, tuple[Hook, ...]] | None = None


_HOOK_CACHES = _HookCaches()


def _registry_changed() -> None:
    """Starts a fresh cache epoch (called by every registration, and on `temporary_hooks` exit)."""
    global _HOOK_CACHES
    _HOOK_CACHES = _HookCaches()


def _hooks_by_point() -> dict[str, tuple[Hook, ...]]:
    """The by-point index of the current epoch, built locally and published at once."""
    caches = _HOOK_CACHES
    if caches.index is not None:
        return caches.index
    built_lists: dict[str, list[Hook]] = {}
    for hook in _REGISTRY:
        built_lists.setdefault(hook.point, []).append(hook)
    built = {point: tuple(hooks) for point, hooks in built_lists.items()}
    if _HOOK_CACHES is caches:  # no registration raced the build
        caches.index = built
    return built


def _unique_hook_id(
    fn: HookFn, point: str, source: HookSource, covers: str | None, variant: str | None,
    extra: str = "",
) -> str:
    """Stable id for a hook being registered (T-0486): identity, not registration position.

    ``"<module>.<qualname>|<point>|<source.kind>:<component_id>|<covers>|<variant>[|<extra>]"``
    - the same hook computes the same id on older and newer code even when an earlier hook was
    added or removed (which shifts every later ``seq``). ``extra`` carries what else makes a
    registration distinct (an event hook's ``where`` filter: one function may serve several
    ``where`` variants). A duplicate id is a programming error and raises - real (``src/``)
    hooks must never silently get an order-dependent ``#n`` suffix. Only genuine test doubles
    (lambdas, or functions defined in a test module) may reuse an id base with a ``#n`` suffix.
    """
    qualname = getattr(fn, "__qualname__", "") or type(fn).__name__
    module = getattr(fn, "__module__", "") or ""
    base = (
        f"{module}.{qualname}|{point}"
        f"|{source.kind}:{source.component_id}|{covers or ''}|{variant or ''}|{extra}"
    )
    taken = {h.hook_id for h in _REGISTRY}
    if base not in taken:
        return base
    is_test_double = (
        "<lambda>" in qualname or module == "tests" or module.startswith("tests.")
    )
    if not is_test_double:
        raise ValueError(f"Duplicate hook id: {base}.")
    suffix = 2
    while f"{base}#{suffix}" in taken:
        suffix += 1
    return f"{base}#{suffix}"


def register(
    point: str,
    source: HookSource,
    kind: HookKind,
    covers: str | None = None,
    *,
    variant: str | None = None,
) -> Callable[[HookFn], HookFn]:
    """Dekorator rejestrujący funkcję jako hook na ``point`` dla ``source``.

    ``covers`` (``"<kategoria>:<id>"``, np. ``"technologies:amd"``) wskazuje komponent,
    którego efekt hook realizuje; na tej podstawie rejestr efektów oznacza go jako
    IMPLEMENTED i powstaje raport pokrycia (H3). Brak = hook bez przypisanego komponentu.
    ``variant`` = źródło modułu wariantu, którego wersję komponentu hook realizuje.
    """

    def decorate(fn: HookFn) -> HookFn:
        hook = Hook(point, source, kind, fn, len(_REGISTRY), covers, variant=variant,
                    hook_id=_unique_hook_id(fn, point, source, covers, variant))
        _REGISTRY.append(hook)
        _registry_changed()
        return fn

    return decorate


def register_cannot(
    point: str,
    source: HookSource,
    *,
    persistent: bool,
    enabling: bool,
    covers: str | None = None,
) -> Callable[[HookFn], HookFn]:
    """Registers a "cannot" ability on ``point`` (R_abilities rules-reference/6, 6.1).

    The hook ``fn(state, owner, ctx) -> bool`` says whether the claim applies. Claims are never
    resolved locally: :func:`cannot_verdict` arbitrates every claim of every player at once, and
    the verdict is absolute - no PERMIT or other ability overrides it.
    """
    claim = CannotClaim(persistent=persistent, enabling=enabling)

    def decorate(fn: HookFn) -> HookFn:
        hook = Hook(point, source, HookKind.FORBID, fn, len(_REGISTRY), covers,
                    cannot=claim,
                    hook_id=_unique_hook_id(fn, point, source, covers, None))
        _REGISTRY.append(hook)
        _registry_changed()
        return fn

    return decorate


def on_event(
    event: GameEvent,
    moment: Moment,
    source: HookSource,
    *,
    kind: HookKind = HookKind.TRIGGER,
    optional: bool = False,
    where: Mapping[str, str] | None = None,
    condition: ConditionFn | None = None,
    covers: str | None = None,
    label: str = "",
    inputs: OfferInputsFn | None = None,
    decide: bool = False,
    decider: DeciderFn | None = None,
    variant: str | None = None,
    purges_leader: str | None = None,
) -> Callable[[HookFn], HookFn]:
    """Rejestruje hook ZDARZENIA: ``fn(state, player_id, ctx)`` odpalane przez ``triggers.fire``.

    * ``kind=TRIGGER`` (domyślnie): reakcja. ``optional=False`` = obowiązkowa (komponent w grze),
      ``optional=True`` = „you may” -> oferta w oknie REACTION dla posiadacza publicznego źródła.
    * ``kind=REPLACE``: „instead of” — ``fn`` zwraca prawdę, gdy zastąpiła zdarzenie (wołający
      pomija wtedy swój krok); opcjonalny REPLACE też staje się ofertą.
    * ``where``: filtr kontekstu (np. ``{"phase": "strategy"}``); ``condition``: warunek
      sprawdzany przy wyzwoleniu.
    * ``covers``: komponent, który hook realizuje (status IMPLEMENTED w rejestrze efektów).
    * ``inputs`` / ``decide`` / ``decider``: decyzje gracza (RULES.md 56) - patrz ``Hook``. Hook z
      ``decide`` czyta wybór z ``ctx["params"]`` (gdy wyboru nie ma, ``params`` zawiera jedyną
      legalną odpowiedź), a ``ctx["decider"]`` to gracz podejmujący decyzję.
    * ``purges_leader``: the hook PURGES this leader when it fires (the deferred purge, PAX
      Darktalon Treilla); ``leaders.usage_cost`` / ``use_reason`` read the declaration.
    """
    if kind not in (HookKind.TRIGGER, HookKind.REPLACE):
        raise ValueError("Event hooks must be TRIGGER or REPLACE.")
    where_items = tuple(sorted((k, str(v)) for k, v in (where or {}).items()))

    def decorate(fn: HookFn) -> HookFn:
        hook = Hook(
            event_point(event, moment), source, kind, fn,
            len(_REGISTRY), covers, optional, where_items,
            spend_forms.wrap_condition(condition), label,
            spend_forms.wrap_offer_inputs(inputs, condition), decide, decider,
            variant, purges_leader=purges_leader,
            hook_id=_unique_hook_id(
                fn, event_point(event, moment), source, covers, variant,
                extra=repr(where_items),
            ),
        )
        _REGISTRY.append(hook)
        _registry_changed()
        return fn

    return decorate


def register_effect(
    component_key: str, *, variant: str | None = None
) -> Callable[[EffectFn], EffectFn]:
    """Rejestruje efekt jednorazowy komponentu (``\"<kategoria>:<id>\"``), np. karty akcji.

    Komponent z efektem jest IMPLEMENTED (``covered_components``). Jeden efekt na komponent.
    ``variant`` = efekt wersji z modułu wariantu (core/variants.py).
    """

    def decorate(fn: EffectFn) -> EffectFn:
        if variant is not None:
            _register_variant(
                _VARIANT_EFFECTS, variant, component_key, spend_forms.wrap_effect(fn)
            )
            return fn
        if component_key in _EFFECTS:
            raise ValueError(f"Effect already registered for {component_key}.")
        _EFFECTS[component_key] = spend_forms.wrap_effect(fn)
        _registry_changed()
        return fn

    return decorate


def register_effect_inputs(
    component_key: str, *, variant: str | None = None
) -> Callable[[InputsFn], InputsFn]:
    """Rejestruje opis wyborów gracza dla efektu komponentu (patrz ``hooks/action_card_inputs``)."""

    def decorate(fn: InputsFn) -> InputsFn:
        if variant is not None:
            _register_variant(
                _VARIANT_INPUTS, variant, component_key, spend_forms.wrap_inputs(fn)
            )
            return fn
        if component_key in _INPUTS:
            raise ValueError(f"Inputs already registered for {component_key}.")
        _INPUTS[component_key] = spend_forms.wrap_inputs(fn)
        _registry_changed()
        return fn

    return decorate


def register_ability(
    tech_id: str, *, variant: str | None = None
) -> Callable[[EffectFn], EffectFn]:
    """Rejestruje zdolność technologii używaną poza akcją (``technologies:<id>`` = pokryta)."""

    def decorate(fn: EffectFn) -> EffectFn:
        if variant is not None:
            _register_variant(
                _VARIANT_ABILITIES, variant, tech_id, spend_forms.wrap_effect(fn)
            )
            return fn
        if tech_id in _ABILITIES:
            raise ValueError(f"Ability already registered for {tech_id}.")
        _ABILITIES[tech_id] = spend_forms.wrap_effect(fn)
        _DATA_DRIVEN.add(f"technologies:{tech_id}")
        _registry_changed()
        return fn

    return decorate


def register_ability_inputs(
    tech_id: str, *, variant: str | None = None
) -> Callable[[InputsFn], InputsFn]:
    """Rejestruje opis wyborów zdolności technologii (formularz w UI)."""

    def decorate(fn: InputsFn) -> InputsFn:
        if variant is not None:
            _VARIANT_ABILITY_INPUTS[(variant, tech_id)] = spend_forms.wrap_inputs(fn)
            _registry_changed()
            return fn
        _ABILITY_INPUTS[tech_id] = spend_forms.wrap_inputs(fn)
        _registry_changed()
        return fn

    return decorate


def ability_for(tech_id: str) -> tuple[EffectFn, InputsFn | None] | None:
    """Zdolność technologii używana poza akcją albo ``None`` (wersja wariantu, gdy podmieniona)."""
    _ensure_loaded()
    key = f"technologies:{tech_id}"
    official = _ABILITIES.get(tech_id)
    official_inputs = _ABILITY_INPUTS.get(tech_id)
    variant = _version_in_play(key)
    if variant is None:
        return None if official is None else (official, official_inputs)
    delta = _VARIANT_ABILITIES.get((variant, tech_id))
    delta_inputs = _VARIANT_ABILITY_INPUTS.get((variant, tech_id))
    if not inherits_official(key):
        return None if delta is None else (delta, delta_inputs)
    if official is None:
        return None if delta is None else (delta, delta_inputs)
    inputs = (
        _combined_inputs(official_inputs, delta_inputs)
        if official_inputs is not None and delta_inputs is not None
        else official_inputs or delta_inputs
    )
    fn = official if delta is None else _combined_effect(official, delta)
    return fn, inputs


def all_abilities() -> list[str]:
    """Id technologii z zarejestrowaną zdolnością poza akcją."""
    _ensure_loaded()
    return sorted(_ABILITIES)


def _version_in_play(component_key: str) -> str | None:
    """Source of the version the game plays for ``component_key``: the erratum or the new card.

    A replaced component answers through ``registry.variant_replaced``; a component only the
    content set adds (``sigma_forgotten``, R67.8) has no official counterpart and is registered
    under its own id, so its source comes from ``variants.variant_source_of``.
    """
    replaced = replaced_by(component_key)
    if replaced is not None:
        return replaced
    registry = _BOUND_REGISTRY.get()
    if registry is None:
        return None
    from src.core import variants  # lokalnie: rules_hooks jest importowany przez variants

    return variants.variant_source_of(registry, component_key)


def inputs_for(component_key: str) -> InputsFn | None:
    """Opis wyborów efektu albo ``None`` (efekt bez parametrów lub brak efektu)."""
    _ensure_loaded()
    official = _INPUTS.get(component_key)
    variant = _version_in_play(component_key)
    if variant is None:
        return official
    delta = _VARIANT_INPUTS.get((variant, component_key))
    if not inherits_official(component_key):
        return delta
    if official is None or delta is None:
        return official or delta
    return _combined_inputs(official, delta)


def effect_for(component_key: str) -> EffectFn | None:
    """Efekt jednorazowy komponentu albo ``None`` (brak = MANUAL, rozstrzyga operator).

    Komponent podmieniony erratą modułu wariantu ma efekt tylko z ``register_effect(...,
    variant=<źródło>)`` - oficjalny efekt nie pasuje już do jego tekstu. Wyjątek: errata z
    ``inherit_official`` (``assets/config/pax.json``) zachowuje efekt oficjalny i dokłada
    rejestrację wariantu jako różnicę - oficjalny efekt działa pierwszy (R67.8).
    """
    _ensure_loaded()
    official = _EFFECTS.get(component_key)
    variant = _version_in_play(component_key)
    if variant is None:
        return official
    delta = _VARIANT_EFFECTS.get((variant, component_key))
    if not inherits_official(component_key):
        return delta
    if official is None or delta is None:
        return official or delta
    return _combined_effect(official, delta)


def _register_variant(
    table: dict[tuple[str, str], Any], variant: str, key: str, fn: Any
) -> None:
    if (variant, key) in table:
        raise ValueError(f"Variant {variant!r} effect already registered for {key}.")
    table[(variant, key)] = fn
    _registry_changed()


# Rodzaj źródła hooka -> kategoria komponentu (klucz ``"<kategoria>:<id>"`` errat wariantów).
_SOURCE_CATEGORY: dict[str, str] = {
    SOURCE_TECHNOLOGY: "technologies",
    SOURCE_RELIC: "relics",
    SOURCE_LEADER: "leaders",
    SOURCE_BREAKTHROUGH: "breakthroughs",
    SOURCE_PROMISSORY: "promissory_notes",
    SOURCE_AGENDA: "agendas",
    SOURCE_UNIT: "units",
    SOURCE_PLANET: "planets",
    SOURCE_EVENT: "galactic_events",
}


def replaced_by(component_key: str) -> str | None:
    """Źródło modułu, którego errata podmieniła komponent w bieżącej grze, albo ``None``."""
    registry = _BOUND_REGISTRY.get()
    if registry is None:
        return None
    from src.core import variants  # lokalnie: rules_hooks jest importowany przez variants

    return variants.replaced_by(registry, component_key)


def gate_key(component_key: str) -> str:
    """Registry key the PAX gate is asked about.

    An event-unlock hook covers ``unlocks:<leader>`` but is a registration of the LEADER
    component (``leaders:<leader>``): the gate must see the leader's replacement (T-0095 L2).
    ``covered_components`` lists the raw ``unlocks:`` key in the official-only form and the
    leader key when a registry is passed; the PAX status (``variant_registered``) asks about
    the leader key, so an ``unlocks:`` hook counts as a registration of that leader.
    """
    prefix = "unlocks:"
    if component_key.startswith(prefix):
        return f"leaders:{component_key[len(prefix):]}"
    return component_key


def variant_registered(component_key: str, variant: str | None) -> bool:
    """Does ``variant`` register any effect/inputs/ability/hook for ``component_key``?

    Registry-only question (no game state): a replaced component with no such registration is
    inert (R67 §67.8 point 7). ``variant_delta_registered`` pairs it with the replacement of the
    bound registry.
    """
    if variant is None:
        return False
    _ensure_loaded()
    if (variant, component_key) in _VARIANT_EFFECTS:
        return True
    if (variant, component_key) in _VARIANT_INPUTS:
        return True
    if (variant, component_key) in _VARIANT_DATA_DRIVEN:
        return True
    if component_key.startswith("technologies:"):
        tech_id = component_key.partition(":")[2]
        if (variant, tech_id) in _VARIANT_ABILITIES:
            return True
        if (variant, tech_id) in _VARIANT_ABILITY_INPUTS:
            return True
    return any(
        hook.variant == variant
        and gate_key(hook_component_key(hook) or "") == component_key
        for hook in _REGISTRY
    )


def variant_delta_registered(component_key: str) -> bool:
    """Czy PAX-owa wersja komponentu rejestruje choć jedną różnicę (hook/efekt/wejścia/zdolność).

    ``inherit_official`` only adds a difference to the official effect; a flagged card with no
    variant registration would quietly play as the official card (R67.8 forbids that).
    """
    return variant_registered(component_key, _version_in_play(component_key))


def unlock_hook_registered(leader_id: str, variant: str | None) -> bool:
    """Is the leader's unlock condition coded by an event hook of ``variant`` (``unlocks:<id>``)?"""
    _ensure_loaded()
    return any(
        hook.variant == variant and hook_component_key(hook) == f"unlocks:{leader_id}"
        for hook in _REGISTRY
    )


def inherits_official(component_key: str | None) -> bool:
    """Czy wersja komponentu w bieżącej grze zachowuje efekt oficjalny (``inherit_official``).

    Errata z tym znacznikiem (``assets/config/pax.json`` -> ``VariantLoadPlan.inherit_official``)
    zostawia oficjalne hooki/efekty aktywne, a rejestracje wariantu działa jako RÓŻNICA po nich
    (R67.8, plan rozdz. 9 pkt 4). Komponent niepodmieniony nie potrzebuje znacznika - jego
    oficjalna wersja i tak jest w grze.
    """
    if component_key is None:
        return False
    registry = _BOUND_REGISTRY.get()
    plan = getattr(registry, "variant_plan", None) if registry is not None else None
    inherited: frozenset[str] = getattr(plan, "inherit_official", frozenset())
    return component_key in inherited


# Złożone efekty/wejścia oficjalne + różnica (``inherit_official``) - jeden obiekt na parę,
# bo ``effect_for`` bywa wołany w gorącej pętli budowania danych dla UI.
_COMBINED_EFFECTS: dict[tuple[EffectFn, EffectFn], EffectFn] = {}
_COMBINED_INPUTS: dict[tuple[InputsFn, InputsFn], InputsFn] = {}


def _combined_effect(official: EffectFn, delta: EffectFn) -> EffectFn:
    """Efekt oficjalny, potem różnica wariantu (kolejność z R67.8)."""
    key = (official, delta)
    combined = _COMBINED_EFFECTS.get(key)
    if combined is None:
        def run(
            state: GameState, registry: Any, player_id: str, params: Mapping[str, Any]
        ) -> None:
            official(state, registry, player_id, params)
            delta(state, registry, player_id, params)

        _COMBINED_EFFECTS[key] = combined = run
    return combined


def _combined_inputs(official: InputsFn, delta: InputsFn) -> InputsFn:
    """Formularz oficjalny + różnica; pole różnicy z tym samym ``key`` zastępuje oficjalne."""
    key = (official, delta)
    combined = _COMBINED_INPUTS.get(key)
    if combined is None:
        def merge(
            state: GameState, registry: Any, player_id: str
        ) -> list[dict[str, Any]]:
            base = list(official(state, registry, player_id))
            extra = list(delta(state, registry, player_id))
            replaced = {
                entry.get("key") for entry in extra if isinstance(entry.get("key"), str)
            }
            return [
                entry for entry in base if entry.get("key") not in replaced
            ] + extra

        _COMBINED_INPUTS[key] = combined = merge
    return combined


def hook_component_key(hook: Hook) -> str | None:
    """Komponent hooka: ``covers`` albo klucz z rodzaju i id źródła."""
    if hook.covers is not None:
        return hook.covers
    category = _SOURCE_CATEGORY.get(hook.source.kind)
    return f"{category}:{hook.source.component_id}" if category else None


def variant_active_for(hook: Hook, registry: Any) -> bool:
    """``variant_active`` against an explicit registry (``None`` = no content set bound).

    The keys ``unlocks:<leader>`` are gated as the leader's own key (``gate_key``).
    """
    key = hook_component_key(hook)
    if key is None:
        return hook.variant is None
    if registry is None:
        return hook.variant is None
    return variants.entry_active(registry, gate_key(key), hook.variant)


def variant_active(hook: Hook) -> bool:
    """Czy hook obowiązuje w bieżącej grze: wersja hooka = wersja komponentu w grze.

    Oficjalny hook (``variant=None``) działa, dopóki komponentu nie podmieniono. Errata z
    ``inherit_official`` nie wyłącza go: działa RAZEM z hookiem wariantu (oficjalny pierwszy,
    różnica druga - ``hooks_at``). Hook wariantu działa tylko, gdy ten moduł podmienił komponent.
    """
    return variant_active_for(hook, _BOUND_REGISTRY.get())


def _ensure_loaded() -> None:
    """Leniwie importuje pakiet ``core.hooks`` (jego moduły rejestrują się przy imporcie)."""
    global _loaded
    if not _loaded:
        _loaded = True
        import src.core.hooks  # noqa: F401  (import dla efektu ubocznego: rejestracja)


def ensure_loaded() -> None:
    """Public form of ``_ensure_loaded`` for registries outside this module (``core.deals``)."""
    _ensure_loaded()


def all_hooks() -> list[Hook]:
    """Wszystkie zarejestrowane hooki (po załadowaniu pakietu ``core.hooks``)."""
    _ensure_loaded()
    return list(_REGISTRY)


def hook_by_seq(seq: int) -> Hook | None:
    """Hook o danym numerze rejestracji (do rozstrzygania ofert) albo ``None``."""
    _ensure_loaded()
    return next((h for h in _REGISTRY if h.seq == seq), None)


def hook_by_id(hook_id: str) -> Hook | None:
    """Hook o stabilnym id (T-0486) albo ``None`` - nie zależy od kolejności rejestracji."""
    _ensure_loaded()
    return next((h for h in _REGISTRY if h.hook_id == hook_id), None)


def hook_by_id_or_seq(hook_id: str | None, seq: int) -> Hook | None:
    """The ONE offer/boost resolution (T-0486): prefer the stable ``hook_id``.

    ``hook_seq`` is used only when ``hook_id`` is missing (a save from older code); a present
    but unknown ``hook_id`` resolves to ``None`` rather than to whatever hook now sits at that
    seq - the wrong component resumed is worse than none.
    """
    if hook_id:
        return hook_by_id(hook_id)
    return hook_by_seq(seq)


def declare_superseded(*component_keys: str) -> None:
    """Oznacza wersje kart zastąpione errata (np. Magen Defense Grid bez Ω).

    Talia gry zawiera tylko najnowszą wersję (``technology.generic_pool``), więc starsze nie
    wchodzą do rozgrywki i nie potrzebują hooka; liczą się jako pokryte w raporcie.
    """
    _SUPERSEDED.update(component_keys)
    _DATA_DRIVEN.update(component_keys)
    _registry_changed()


def superseded_components() -> frozenset[str]:
    """``"<category>:<id>"`` keys of the components replaced by errata (``declare_superseded``)."""
    _ensure_loaded()
    return frozenset(_SUPERSEDED)


def _declare(
    component_keys: tuple[str, ...], variant: str | None
) -> None:
    """Stores a declaration for the official version or for one variant version."""
    if variant is None:
        _DATA_DRIVEN.update(component_keys)
    else:
        _VARIANT_DATA_DRIVEN.update((variant, gate_key(key)) for key in component_keys)
    _registry_changed()


def declare_player_option(*component_keys: str, variant: str | None = None) -> None:
    """Oznacza komponenty zrealizowane jako JAWNY wybór gracza w regule bazowej (parametr akcji).

    Np. Graviton Laser System (``exhaust_gls`` przy strzale Space Cannon) i AI Development
    Algorithm (``exhaust_aida`` przy produkcji): gracz świadomie włącza efekt, więc nie ma
    hooka, a komponent liczy się jako pokryty w raporcie.

    ``variant`` = źródło modułu wariantu: the declaration counts only while that source's
    version is in play (R67 §67.8 point 7); the official one counts only while the official
    version is in play (``covered_components(registry)``).
    """
    _declare(component_keys, variant)


def declare_data_driven(*component_keys: str, variant: str | None = None) -> None:
    """Oznacza komponenty, których efekt w całości wynika z DANYCH (statystyki z assetów).

    Np. ulepszenia jednostek: liczby (koszt, walka, ruch, pojemność, Space Cannon...) czyta silnik
    z wariantu jednostki (``combat.resolve_unit_variant``), więc nie potrzeba hooka. Komponent
    liczy się jako pokryty (IMPLEMENTED) w raporcie, ale NIE ma funkcji hooka.

    ``variant`` as in :func:`declare_player_option`.
    """
    _declare(component_keys, variant)


def declare_partial(
    component_key: str, reason: str = "", *, variant: str | None = None
) -> None:
    """Declare a PAX component PARTIALLY coded: some clauses are automated, others are not.

    ``variant`` = the content-set source whose version is partial (``None`` = official, which
    no card should use in practice). The coverage report and the card mark must not call that
    version ``coded`` (T-0110 follow-up). The declaration is separate from the variant
    registration, so the hook/effect still runs and is testable. ``reason`` is for the
    report/ticket, never for rules.
    """
    _PARTIAL[(variant, component_key)] = reason
    _registry_changed()


def partial_reason(
    component_key: str, variant: str | None = None
) -> str | None:
    """Why this version of ``component_key`` is only partially coded (``None`` = not partial)."""
    return _PARTIAL.get((variant, component_key))


def is_partial(component_key: str, variant: str | None = None) -> bool:
    """Is this version of ``component_key`` declared partially coded?"""
    return (variant, component_key) in _PARTIAL


def declare_core_rule(*component_keys: str, variant: str | None = None) -> None:
    """Oznacza komponenty, których efekt realizuje sama reguła bazowa w ``core/`` (bez hooka).

    Np. Covert Legislation: ukrytą agendę dobiera i rozstrzyga ``agenda_phase`` (RULES.md 51.6).

    ``variant`` as in :func:`declare_player_option`.
    """
    _declare(component_keys, variant)


def covered_components(registry: Any = None) -> frozenset[str]:
    """Klucze ``"<kategoria>:<id>"`` komponentów działających w grze rejestru.

    Without ``registry``: every official hook/effect/declaration (the report's own set, as
    before). With ``registry``: the official entries only while their version is in play
    (``variants.official_active``) plus the PAX registrations of the version in play - a
    replaced, uncoded component is NOT covered (R67 §67.8 point 7), and an official
    ``declare_data_driven`` cannot mark a PAX component implemented by accident.

    A component the user excluded from the game (``assets/excluded_components.json``, T-0260)
    is never covered: its hook still exists, but the card is not in this game, so the report
    must not count it as implemented and the ``covers`` guard must not demand it.

    The raw key is kept next to its gate key (``unlocks:<leader>`` stays, ``leaders:<leader>``
    is added), so callers of both inventions keep working (T-0098 review finding 8).

    Cached per (registry object, exclusion list) within the current cache epoch - see
    ``_HookCaches``. The returned frozenset is the cached object itself; frozensets
    cannot be mutated by a caller.
    """
    _ensure_loaded()
    from src.core.component_loader import load_exclusions

    caches = _HOOK_CACHES
    key = (registry, load_exclusions())
    cached = caches.covered.get(key)
    if cached is not None:
        return cached
    result = _covered_components_uncached(registry)
    if _HOOK_CACHES is caches:  # no registration raced the computation
        if len(caches.covered) >= 32:  # bounded: evict the oldest entry (dict order)
            oldest = next(iter(list(caches.covered)), None)
            if oldest is not None:
                caches.covered.pop(oldest, None)
        caches.covered[key] = result
    return result


def _covered_components_uncached(registry: Any = None) -> frozenset[str]:
    """Uncached body of :func:`covered_components` (see the cache wrapper above)."""
    official = {h.covers for h in _REGISTRY if h.covers is not None and h.variant is None}
    official |= set(_EFFECTS) | _DATA_DRIVEN
    official = {key for key in official if not _excluded_component(key)}
    if registry is None:
        return frozenset(official)
    covered: set[str] = set()
    for key in official:
        if variants.official_active(registry, gate_key(key)):
            covered.add(key)  # the raw key (``unlocks:<leader>``, ``galactic_events:...``)
            covered.add(gate_key(key))  # and the component key it is gated as
    covered |= _variant_covered(registry)
    return frozenset(key for key in covered if not _excluded_component(key))


def _excluded_component(key: str) -> bool:
    """Is this component ``"<kategoria>:<id>"`` excluded from the game (T-0260)?"""
    from src.core.component_loader import excluded_key, load_exclusions

    return excluded_key(key, load_exclusions())


def _variant_covered(registry: Any) -> set[str]:
    """Component keys with a registration of the version in play (hooks/effects/declarations)."""
    found: set[str] = set()
    replaced = getattr(registry, "variant_replaced", {})
    entries = getattr(registry, "variant_entries", {})

    def add(component_key: str, variant: str) -> None:
        key = gate_key(component_key)
        if replaced.get(key) == variant:
            found.add(component_key)  # the raw key (``unlocks:<leader>``)
            found.add(key)  # and the component key it is gated as
            return
        if key in replaced:
            return
        entry = entries.get(key)
        source = (entry.get("variantSource") or entry.get("source")) if entry else None
        if source == variant:
            found.add(component_key)
            found.add(key)

    for hook in _REGISTRY:
        if hook.variant is not None and hook.covers is not None:
            add(hook.covers, hook.variant)
    for variant, key in _VARIANT_EFFECTS:
        add(key, variant)
    for variant, key in _VARIANT_INPUTS:
        add(key, variant)
    for variant, tech_id in _VARIANT_ABILITIES:
        add(f"technologies:{tech_id}", variant)
    for variant, tech_id in _VARIANT_ABILITY_INPUTS:
        add(f"technologies:{tech_id}", variant)
    for variant, key in _VARIANT_DATA_DRIVEN:
        add(key, variant)
    return found


# Podgląd skutku efektu (UI: „dotyczy: …"): (stan, rejestr, gracz) -> krótki tekst.
PreviewFn = Callable[[GameState, Any, str], str]
_PREVIEWS: dict[str, PreviewFn] = {}


def register_effect_preview(component_key: str) -> Callable[[PreviewFn], PreviewFn]:
    """Rejestruje podgląd skutku efektu liczony z bieżącego stanu (pole ``summary`` formularza)."""

    def decorate(fn: PreviewFn) -> PreviewFn:
        if component_key in _PREVIEWS:
            raise ValueError(f"Preview already registered for {component_key}.")
        _PREVIEWS[component_key] = fn
        _registry_changed()
        return fn

    return decorate


def preview_for(component_key: str) -> PreviewFn | None:
    """Podgląd skutku komponentu albo ``None``."""
    _ensure_loaded()
    return _PREVIEWS.get(component_key)


def all_previews() -> list[str]:
    """Klucze komponentów z zarejestrowanym podglądem."""
    _ensure_loaded()
    return sorted(_PREVIEWS)


def all_input_keys() -> list[str]:
    """Klucze komponentów z zarejestrowanym formularzem wyborów."""
    _ensure_loaded()
    return sorted(_INPUTS)


_BOUND_REGISTRY: ContextVar[Any] = ContextVar("rules_hooks_bound_registry", default=None)


def bind_registry(registry: Any) -> None:
    """Bind the static-data registry (a ``StaticDataRegistry``) for the current task context.

    Static data (factions, leaders, breakthroughs) is immutable, but two tables in one process
    may use different content sets (official vs PAX), so the binding is a ``ContextVar``: each
    request task reads the registry its own table bound. Scripts and tests that bind once still
    work through the default context.
    """
    _BOUND_REGISTRY.set(registry)


def bound_registry() -> Any:
    """Rejestr danych statycznych powiązany w bieżącym kontekście (``None`` przed inicjalizacją)."""
    return _BOUND_REGISTRY.get()


def _registry_sources(player: Any) -> set[HookSource]:
    """Źródła wymagające danych statycznych: rodzina frakcji, liderzy, przełom."""
    registry = _BOUND_REGISTRY.get()
    sources: set[HookSource] = set()
    if registry is None or player.faction is None:
        return sources
    faction = registry.factions.get(player.faction)
    if faction is not None:
        sources.add(HookSource(SOURCE_FACTION, registry.faction_family(faction)))
        for leader_id in faction.leaders:
            leader = registry.leaders.get(leader_id)
            default = "unlocked" if leader is not None and leader.type == "agent" else "locked"
            # Zablokowany i purge'owany lider nie jest źródłem (RULES.md 61.1).
            if player.leader_states.get(leader_id, default) not in ("locked", "purged"):
                sources.add(HookSource(SOURCE_LEADER, leader_id))
    if player.breakthrough_unlocked:
        breakthrough = registry.breakthrough_for_faction(player.faction)
        if breakthrough is not None:
            sources.add(HookSource(SOURCE_BREAKTHROUGH, breakthrough.id))
    return sources


# Filtry zdolności jednostek: (stan, gracz) -> typy bazowe, których jednostki frakcyjne tracą
# wydrukowane zdolności (Articles of War: mechy - RULES.md 51.6). Rejestrowane przez moduły
# hooków; czytają stan bezpośrednio (bez hooków - inaczej rekurencja przez ``owned_sources``).
UnitAbilityFilter = Callable[[GameState, str], frozenset[str]]
_UNIT_ABILITY_FILTERS: list[UnitAbilityFilter] = []


def register_unit_ability_filter(fn: UnitAbilityFilter) -> UnitAbilityFilter:
    """Rejestruje filtr zdolności jednostek (patrz ``_UNIT_ABILITY_FILTERS``)."""
    _UNIT_ABILITY_FILTERS.append(fn)
    _registry_changed()
    return fn


def _suppressed_unit_types(state: GameState, player_id: str) -> frozenset[str]:
    _ensure_loaded()
    found: set[str] = set()
    for fn in _UNIT_ABILITY_FILTERS:
        found |= fn(state, player_id)
    return frozenset(found)


def unit_abilities_lost(state: GameState, player_id: str, base_type: str) -> bool:
    """Czy jednostki ``base_type`` gracza straciły wydrukowane zdolności (poza SUSTAIN DAMAGE)."""
    return base_type in _suppressed_unit_types(state, player_id)


# Printed unit abilities stored as data fields (everything except SUSTAIN DAMAGE). Cost, combat
# value/dice, move and capacity are attributes, not abilities - they stay (C_agendas Articles
# of War: "Their cost and combat values are unchanged, including any additional dice").
_LOST_ABILITY_FIELDS: dict[str, Any] = {
    "space_cannon_hits_on": None, "space_cannon_die_count": None, "deep_space_cannon": False,
    "afb_hits_on": None, "afb_die_count": None,
    "bombard_hits_on": None, "bombard_die_count": None,
    "planetary_shield": False, "disables_planetary_shield": False,
    "production_value": None, "basic_production": None,
}


def effective_unit[U](state: GameState, player_id: str, unit: U) -> U:
    """The unit variant as the player's units use it NOW - the ONE place that applies lost
    printed abilities (RULES.md 51.6, Articles of War: mechs keep only SUSTAIN DAMAGE, losing
    BOMBARDMENT, SPACE CANNON, PRODUCTION, AFB and PLANETARY SHIELD from data too).

    Readers of those data fields call it on the resolved variant (``None`` passes through).
    """
    base_type = getattr(unit, "base_type", None)
    if base_type is None or not unit_abilities_lost(state, player_id, base_type):
        return unit
    return cast(U, unit.model_copy(update=_LOST_ABILITY_FIELDS))  # type: ignore[attr-defined]


# Leader proxies: (state, player) -> {leader id: proxy leader id}. A leader the player does NOT own
# that they may use as if it were theirs, its state being the proxy's (Ssruu: every other
# player's agent resolves to ``yssarilagent``, RULES.md 62.22). Registered by hook modules; they
# read the state directly (no hooks - ``owned_sources`` calls them).
LeaderProxyFn = Callable[[GameState, str], Mapping[str, str]]
_LEADER_PROXIES: list[LeaderProxyFn] = []


def register_leader_proxy(fn: LeaderProxyFn) -> LeaderProxyFn:
    """Registers a leader proxy provider (see ``_LEADER_PROXIES``)."""
    _LEADER_PROXIES.append(fn)
    _registry_changed()
    return fn


def leader_proxies(state: GameState, player_id: str) -> dict[str, str]:
    """``{borrowed leader id: proxy leader id}`` the player may use (RULES.md 62.22)."""
    _ensure_loaded()
    if player_id not in state.players:
        return {}
    found: dict[str, str] = {}
    for fn in _LEADER_PROXIES:
        found.update(fn(state, player_id))
    return found


def leader_proxy(state: GameState, player_id: str, leader_id: str) -> str:
    """The leader whose state stands for ``leader_id`` for this player (itself without a proxy)."""
    return leader_proxies(state, player_id).get(leader_id, leader_id)


def _unit_base_type(unit_id: str) -> str:
    registry = _BOUND_REGISTRY.get()
    unit = registry.units.get(unit_id) if registry is not None else None
    return str(unit.base_type) if unit is not None else ""


def _unit_sources(player: Any) -> frozenset[HookSource]:
    """Warianty jednostek frakcyjnych ze zdolnością, których gracz używa (RULES.md 61.3)."""
    registry = _BOUND_REGISTRY.get()
    if registry is None or player.faction is None:
        return frozenset()
    return _unit_sources_cached(
        registry,
        player.faction, tuple(sorted(player.technologies)), bool(player.breakthrough_unlocked),
        bool(player.breakthrough_flipped),
    )


@functools.lru_cache(maxsize=512)
def _unit_sources_cached(
    registry: Any,
    faction_id: str, technologies: tuple[str, ...], breakthrough: bool, flipped: bool = False
) -> frozenset[HookSource]:
    from src.core.combat import resolve_unit_variant  # lokalnie: combat importuje rules_hooks

    if registry is None:
        return frozenset()
    base_types = {unit.base_type for unit in registry.units.values()}
    found: set[HookSource] = set()
    for base_type in base_types:
        unit = resolve_unit_variant(
            registry, faction_id, list(technologies), base_type, breakthrough, flipped
        )
        if unit is not None and unit.faction and unit.ability:
            found.add(HookSource(SOURCE_UNIT, unit.id))
    return frozenset(found)


# Unit source providers: (state, player) -> unit ids whose text abilities the player's units gain
# (Valefar Assimilator Z: other factions' flagships, RULES.md 62.24). Registered by hook modules;
# they read the state directly (no hooks - ``owned_sources`` calls them).
UnitSourceProviderFn = Callable[[GameState, str], list[str]]
_UNIT_SOURCE_PROVIDERS: list[UnitSourceProviderFn] = []


def register_unit_source_provider(fn: UnitSourceProviderFn) -> UnitSourceProviderFn:
    """Registers a borrowed unit-text provider (see ``_UNIT_SOURCE_PROVIDERS``)."""
    _UNIT_SOURCE_PROVIDERS.append(fn)
    _registry_changed()
    return fn


def _provided_unit_sources(state: GameState, player_id: str) -> set[HookSource]:
    _ensure_loaded()
    return {
        HookSource(SOURCE_UNIT, unit_id)
        for fn in _UNIT_SOURCE_PROVIDERS for unit_id in fn(state, player_id)
    }


def _promissory_sources(state: GameState, player_id: str) -> set[HookSource]:
    """Szablony notek w strefie (``<color>_sftt``) + commanderzy z Alliance (RULES.md 61.2)."""
    registry = _BOUND_REGISTRY.get()
    player = state.players[player_id]
    if registry is None or not player.promissory_notes_in_play:
        return set()
    from src.core import promissory_play  # lokalnie: promissory_play importuje ten moduł
    from src.core.hooks import promissory_generic

    sources: set[HookSource] = set()
    for note_id in player.promissory_notes_in_play:
        try:
            template, _owner = promissory_play.resolve(state, registry, note_id)
        except ValueError:
            continue
        sources.add(HookSource(SOURCE_PROMISSORY, template))
    sources.update(
        HookSource(SOURCE_LEADER, leader_id)
        for leader_id in promissory_generic.alliance_commanders(state, player_id)
    )
    return sources


# Commander providers: (state, player) -> other factions' commander ids the player may use as if
# unlocked for them (Imperia: the owners of tokens in the Mahact fleet pool, RULES.md 62.23).
# Registered by hook modules; they read the state directly (no hooks - ``owned_sources`` calls
# them).
CommanderProviderFn = Callable[[GameState, str], list[str]]
_COMMANDER_PROVIDERS: list[CommanderProviderFn] = []


def register_commander_provider(fn: CommanderProviderFn) -> CommanderProviderFn:
    """Registers a borrowed-commander provider (see ``_COMMANDER_PROVIDERS``)."""
    _COMMANDER_PROVIDERS.append(fn)
    _registry_changed()
    return fn


def granted_commanders(state: GameState, player_id: str) -> list[str]:
    """Id commanderów innych frakcji z efektów trwałych gracza (Yin Ascendant) - dla widoku."""
    return sorted({src.component_id for src in _granted_commanders(state, player_id)})


def _granted_commanders(state: GameState, player_id: str) -> set[HookSource]:
    """Commanderzy innych frakcji z efektów trwałych gracza (``data.commanders``) — działają „tak,
    jakby byli odblokowani” (Yin Ascendant, RULES.md 62.10)."""
    found = {
        HookSource(SOURCE_LEADER, str(leader_id))
        for effect in state.active_effects
        if effect.owner == player_id
        for leader_id in effect.data.get("commanders") or ()
    }
    _ensure_loaded()
    for fn in _COMMANDER_PROVIDERS:
        found.update(HookSource(SOURCE_LEADER, lid) for lid in fn(state, player_id))
    return found


def _legendary_sources(player: Any) -> set[HookSource]:
    """Karty zdolności legendarnych planet, które gracz ma (kontroluje ich planety)."""
    registry = _BOUND_REGISTRY.get()
    if registry is None:
        return set()
    sources: set[HookSource] = set()
    for planet_id in player.controlled_planets:
        planet = registry.planets.get(planet_id)
        if planet is not None and planet.legendary_ability_name:
            sources.add(HookSource(SOURCE_PLANET, planet_id))
    return sources


# Effect data flag "treat all laws as blank" (Law's Order, RULES.md 62.25): while an effect with
# ``data[LAWS_BLANK_FLAG]`` is in ``state.active_effects`` no law is a hook source and
# ``agendas_laws`` reads no law outcome.
LAWS_BLANK_FLAG = "laws_blank"


def laws_blank(state: GameState) -> bool:
    """Whether every law in play is currently treated as blank (the ONE check, RULES.md 62.25)."""
    return any(e.data.get(LAWS_BLANK_FLAG) for e in state.active_effects)


# --- Memoization of the hook hot path (H10, T-0017) --------------------------
#
# ``owned_sources`` and ``hooks_at`` are the dominant cost of listing a player's moves and of
# ``build_web_data`` (``space_cannon.coverage`` calls them thousands of times per build). They
# are pure functions of ``(state, player)`` ONLY while the state is not mutated, and the engine
# mutates ``GameState`` in place between calls (``state.decks.agenda_laws = …``). A cache keyed
# by ``id(state)`` alone is therefore unsafe: a temporary copy (``s.model_copy(...)`` in
# ``legal_tactical._targets``, a dry run of a component) is freed, the NEXT copy gets the same
# id, and a stale hit silently answers with another state's hooks - a wrong move list nobody
# notices.
#
# ``memoize_hooks(state, ...)`` opens a scope that is safe BY CONSTRUCTION:
#
# * only states explicitly declared READ-ONLY are cached; every other state inside the scope
#   (a clone, a dry-run copy, a projection of something not declared) is computed fresh;
# * the scope keeps a STRONG reference to EVERY registered object - declared states and the
#   copies registered with ``share_hooks`` alike - and every lookup checks object IDENTITY
#   (``entry.object is state``), so a freed copy whose address is reused can never inherit the
#   hooks of the state it was copied from. Two independent belts on the same gun: the strong
#   reference alone already makes an id unique, the identity check also survives a future change
#   that drops the reference;
# * ``share_hooks(copy, declared)`` registers a copy that differs ONLY in fields
#   ``owned_sources``/``hooks_at`` do not read. The cached value is the list of hooks; every
#   hook is still CALLED with the copy itself, so hook results follow the copy;
# * ``hooks_at`` hands out a COPY of the cached list, so no caller can corrupt the cache.
#
# Nesting: a nested ``memoize_hooks`` SHADOWS the outer scope (fresh answers computed
# inside it; nothing computed inside leaks into the outer scope), and the outer scope is
# restored intact on exit - the ``ContextVar`` token reset in the ``finally`` covers
# exceptions too. The scope lives in a ``ContextVar`` and its three users -
# ``engine.legal``, ``api.web_data``, ``movement._auto_route`` - are synchronous
# functions, so a scope opens and closes without ever yielding to another task or thread
# inside it; two request/bot threads each hold their own context.
#
# Outside the scope there is no caching at all.


class _HookMemo:
    """One memo scope: every registered object (strong refs) and their cached hook answers."""

    __slots__ = ("_values", "_registered")

    def __init__(self) -> None:
        # key -> (owning state, value); the state keeps ``id(state)`` unique (see above).
        self._values: dict[tuple[object, ...], tuple[GameState, object]] = {}
        # id(object) -> (object, the declared state it answers for). The tuple holds the object
        # ITSELF, so its id cannot be reused while the scope is open - a shared copy stays alive
        # just like a declared state does.
        self._registered: dict[int, tuple[GameState, GameState]] = {}

    def declare(self, state: GameState) -> None:
        """Registers ``state`` as read-only for the rest of the scope."""
        self._registered[id(state)] = (state, state)

    def share(self, state: GameState, canonical: GameState) -> bool:
        """Makes ``state`` reuse ``canonical``'s entries; ``False`` = nothing declared."""
        entry = self._registered.get(id(canonical))
        if entry is None or entry[0] is not canonical:
            return False
        self._registered[id(state)] = (state, entry[1])
        return True

    def owner(self, state: GameState) -> GameState | None:
        """The declared state ``state`` answers for, ``None`` when it must be computed fresh."""
        entry = self._registered.get(id(state))
        if entry is None or entry[0] is not state:  # identity, never the bare id
            return None
        return entry[1]

    def get(self, key: tuple[object, ...], owner: GameState) -> object | None:
        entry = self._values.get(key)
        if entry is None or entry[0] is not owner:
            return None
        return entry[1]

    def put(self, key: tuple[object, ...], owner: GameState, value: object) -> None:
        self._values[key] = (owner, value)

    def __contains__(self, key: object) -> bool:
        """Whether ``key`` has a cached answer (diagnostics and tests)."""
        return key in self._values

    def __iter__(self) -> Iterator[tuple[object, ...]]:
        """The cached keys, in insertion order (diagnostics and tests)."""
        return iter(self._values)


_hook_memo: ContextVar[_HookMemo | None] = ContextVar("hook_memo", default=None)


@contextmanager
def memoize_hooks(*states: GameState) -> Iterator[None]:
    """Opens a memo scope for ``owned_sources``/``hooks_at`` of the given READ-ONLY states.

    ``memoize_hooks(state)`` caches only ``state`` (plus copies registered with
    :func:`share_hooks`); a state that is not declared is always computed fresh, so an in-place
    mutation or a temporary copy can never be answered from a stale entry (see ``_HookMemo``).

    A nested scope shadows the outer one (its answers are computed fresh and do not leak
    into the outer scope; the outer scope resumes intact on exit, also after an exception).
    """
    scope = _HookMemo()
    for state in states:
        scope.declare(state)
    token = _hook_memo.set(scope)
    try:
        yield
    finally:
        _hook_memo.reset(token)


def share_hooks(state: GameState, canonical: GameState) -> bool:
    """Lets ``state`` reuse the cached hook lists of the declared read-only ``canonical``.

    For a copy that differs ONLY in fields ``owned_sources``/``hooks_at`` do not read (hidden
    hands, the active system, action flags) - e.g. the visibility projection of the state a
    build declared. The cached value is the LIST of hooks; each hook function is still called
    with ``state``, so its result reflects the copy. Returns ``False`` outside a scope or when
    ``canonical`` was not declared (nothing is cached then).
    """
    scope = _hook_memo.get()
    return False if scope is None else scope.share(state, canonical)


def _memo_key(
    kind: str, state: GameState, player_id: str, point: str = ""
) -> tuple[_HookMemo, GameState, tuple[object, ...]] | None:
    """``(scope, owner, cache key)`` for this read, ``None`` = compute fresh (not declared).

    The key keeps the historic ``("s"|"h", id(state), player, [point])`` shape, with the id of
    the DECLARED state the object answers for - unique while the scope holds it.
    """
    scope = _hook_memo.get()
    if scope is None:
        return None
    owner = scope.owner(state)
    if owner is None:
        return None
    if kind == "s":
        return scope, owner, ("s", id(owner), player_id)
    return scope, owner, ("h", id(owner), player_id, point)


def owned_sources(state: GameState, player_id: str) -> frozenset[HookSource]:
    """Źródła wyjątków gracza (RULES.md 54).

    Publiczne i zawsze widoczne dla wszystkich: frakcja (i jej rodzina), technologie, relikty przed
    graczem, notki w jego strefie, odblokowani liderzy, odblokowany przełom, prawa w grze
    (``decks.agenda_laws`` - obowiązują KAŻDEGO gracza; hook prawa sprawdza w kontekście, kogo
    dotyczy) oraz efekty trwałe z magazynu (własne i globalne).

    Karty NA RĘCE (karty akcji, ukryte notki) NIE są źródłami — gra się nimi przez STOP
    (RULES.md 43.4), żeby pytanie nie zdradzało ręki. Liderzy i przełom wymagają
    ``bind_registry`` (dane statyczne); bez niego są pomijani.
    """
    resolved = _memo_key("s", state, player_id)
    if resolved is None:
        return _owned_sources_uncached(state, player_id)
    scope, owner, key = resolved
    cached = scope.get(key, owner)
    if cached is not None:
        return cast("frozenset[HookSource]", cached)
    result = _owned_sources_uncached(owner, player_id)  # the declared state, never the copy
    scope.put(key, owner, result)
    return result


def _owned_sources_uncached(state: GameState, player_id: str) -> frozenset[HookSource]:
    """Uncached body of :func:`owned_sources` (see the memoization wrapper above)."""
    player = state.players.get(player_id)
    if player is None:
        return frozenset()
    sources: set[HookSource] = {HookSource(SOURCE_TECHNOLOGY, t) for t in player.technologies}
    sources.update(HookSource(SOURCE_PROMISSORY, n) for n in player.promissory_notes_in_play)
    sources.update(_promissory_sources(state, player_id))
    sources.update(_granted_commanders(state, player_id))
    sources.update(HookSource(SOURCE_LEADER, lid) for lid in leader_proxies(state, player_id))
    suppressed = _suppressed_unit_types(state, player_id)
    sources.update(
        src for src in _unit_sources(player) | _provided_unit_sources(state, player_id)
        if not suppressed or _unit_base_type(src.component_id) not in suppressed
    )
    sources.update(HookSource(SOURCE_RELIC, r) for r in player.relics)
    sources.update(_legendary_sources(player))
    if state.galactic_event is not None:  # global: the active event is everyone's source
        sources.add(HookSource(SOURCE_EVENT, state.galactic_event))
    if not laws_blank(state):  # Law's Order: every law is blank for everyone (RULES.md 62.25)
        sources.update(HookSource(SOURCE_AGENDA, law) for law in state.decks.agenda_laws)
    if state.agenda is not None and state.agenda.resolving is not None:
        # Rozstrzygana agenda (także dyrektywa i „Against”) obowiązuje każdego gracza, dopóki
        # trwa jej efekt (decyzje graczy) - RULES.md 51.6.
        sources.add(HookSource(SOURCE_AGENDA, state.agenda.resolving))
    sources.update(
        HookSource(SOURCE_EFFECT, e.key)
        for e in state.active_effects
        if e.owner is None or e.owner == player_id
    )
    if player.faction is not None:
        sources.add(HookSource(SOURCE_FACTION, player.faction))
    sources.update(_registry_sources(player))
    sources.update(HookSource(SOURCE_RULE, rule) for rule in _RULE_SOURCES)
    return frozenset(sources)


def hooks_at(point: str, state: GameState, player_id: str) -> list[Hook]:
    """Hooki punktu ``point`` należące do gracza, w deterministycznej kolejności.

    The returned list is a FRESH copy inside a memo scope: the cache holds one list per
    ``(state, player, point)`` and a caller that sorts or truncates it must not corrupt the
    answer for every later caller (T-0017).
    """
    resolved = _memo_key("h", state, player_id, point)
    if resolved is None:
        return _hooks_at_uncached(point, state, player_id)
    scope, owner, key = resolved
    cached = scope.get(key, owner)
    if cached is not None:
        return list(cast("list[Hook]", cached))
    result = _hooks_at_uncached(point, owner, player_id)
    scope.put(key, owner, result)
    return list(result)


def _hooks_at_uncached(point: str, state: GameState, player_id: str) -> list[Hook]:
    """Uncached body of :func:`hooks_at` (see the memoization wrapper above)."""
    _ensure_loaded()
    owned = owned_sources(state, player_id)
    found = [
        h for h in _hooks_by_point().get(point, ()) if h.source in owned and variant_active(h)
    ]
    # W obrębie rodzaju oficjalna wersja idzie przed różnicą wariantu (``inherit_official``,
    # R67.8); reszta kolejności bez zmian (RULES.md 43.1 pkt 5).
    return sorted(found, key=lambda h: (h.kind.value, h.variant is not None, h.seq))


def forbidden(
    point: str, state: GameState, player_id: str, ctx: Mapping[str, Any] | None = None
) -> frozenset[str]:
    """Suma zakazów ze wszystkich hooków FORBID punktu (każdy zwraca iterowalne napisy)."""
    context = ctx or {}
    result: set[str] = set()
    for hook in hooks_at(point, state, player_id):
        if hook.kind is HookKind.FORBID and hook.cannot is None:
            result.update(hook.fn(state, player_id, context))
    return frozenset(result)


def cannot_claims(
    point: str, state: GameState, ctx: Mapping[str, Any] | None = None
) -> list[tuple[str, Hook]]:
    """Every applicable "cannot" claim on ``point``, of every player: ``[(owner, hook)]``.

    A "cannot" binds the whole table, whoever owns the ability (R_abilities rules-reference/6),
    so the claims of all players' sources and of the general rules are collected together.
    """
    context = ctx or {}
    found: list[tuple[str, Hook]] = []
    seen: set[int] = set()
    for owner in sorted(state.players):
        for hook in hooks_at(point, state, owner):
            if hook.cannot is None or hook.seq in seen:
                continue
            if hook.fn(state, owner, context):
                seen.add(hook.seq)  # a general-rule source is owned by everyone - count once
                found.append((owner, hook))
    return found


def cannot_verdict(
    point: str, state: GameState, ctx: Mapping[str, Any] | None = None
) -> bool | None:
    """The single, absolute "cannot" verdict on ``point`` (R_abilities rules-reference/6, 6.1).

    ``None`` = no "cannot" applies (the caller's normal rules decide). Otherwise the strongest
    claim wins - a persistent ability over a one-time one, then an enabling ability over a cancel
    one - and the result is ``True`` (the event happens, it cannot be stopped) for an enabling
    winner, ``False`` (it cannot happen) for a cancel winner.
    """
    claims = [hook.cannot for _owner, hook in cannot_claims(point, state, ctx) if hook.cannot]
    if not claims:
        return None
    return max(claims, key=lambda claim: claim.precedence).enabling


def cannot_allows(
    point: str, state: GameState, ctx: Mapping[str, Any] | None = None, *, default: bool
) -> bool:
    """Whether the event of ``point`` may happen: the "cannot" verdict, else ``default``.

    ``default`` is what the normal rules and PERMIT hooks say; a "cannot" verdict overrides it
    in both directions (it is absolute - rules-reference/6).
    """
    verdict = cannot_verdict(point, state, ctx)
    return default if verdict is None else verdict


def permits(
    point: str, state: GameState, player_id: str, ctx: Mapping[str, Any] | None = None
) -> bool:
    """Czy którykolwiek hook PERMIT punktu zezwala (brak hooków = ``False``)."""
    context = ctx or {}
    return any(
        bool(hook.fn(state, player_id, context))
        for hook in hooks_at(point, state, player_id)
        if hook.kind is HookKind.PERMIT
    )


def run_persistent(
    point: str, state: GameState, player_id: str, ctx: Mapping[str, Any] | None = None
) -> int:
    """Uruchamia hooki PERSISTENT punktu (efekt trwały reaguje na zdarzenie silnika).

    Zwraca liczbę uruchomionych hooków. Hook MUTUJE ``state`` (klon wołającego).
    """
    context = ctx or {}
    count = 0
    for hook in hooks_at(point, state, player_id):
        if hook.kind is HookKind.PERSISTENT:
            hook.fn(state, player_id, context)
            count += 1
    return count


def roll_vs(
    state: GameState,
    roller: str,
    opponent: str | None,
    kind: str,
    *,
    without_owner_unit_sources: bool = False,
) -> int:
    """+N to each die ``roller`` rolls against ``opponent`` (``POINT_ROLL_VS_PLAYER``; Assail).

    ``kind`` = combat / afb / space_cannon / bombardment. No opponent or the roller itself = 0.
    ``without_owner_unit_sources`` skips the roller's own faction abilities/technologies (a unit
    immune to them, Tyrant's Lament).
    """
    if not opponent or opponent == roller or roller not in state.players:
        return 0
    return modify(
        POINT_ROLL_VS_PLAYER, state, roller, 0, {"kind": kind, "opponent": opponent},
        without_owner_unit_sources=without_owner_unit_sources,
    )


def modify[N: (int, float)](
    point: str,
    state: GameState,
    player_id: str,
    base: N,
    ctx: Mapping[str, Any] | None = None,
    *,
    without_owner_unit_sources: bool = False,
) -> N:
    """Przepuszcza ``base`` przez hooki MODIFY (każdy: ``fn(...) -> delta`` dodawana do wyniku).

    Typ wyniku = typ ``base`` (int dla liczb całkowitych, float dla kosztów ułamkowych).
    ``without_owner_unit_sources`` skips the player's faction abilities and technologies for one
    unit type (its ``ctx["base_type"]``; Tyrant's Lament - see ``OWNER_UNIT_SOURCES``).
    """
    context = ctx or {}
    hooks = hooks_at(point, state, player_id)
    if without_owner_unit_sources:
        hooks = [h for h in hooks if h.source.kind not in OWNER_UNIT_SOURCES]
    total = float(base)
    for hook in hooks:
        if hook.kind is HookKind.MODIFY:
            total += float(hook.fn(state, player_id, context))
    result: int | float = int(total) if isinstance(base, int) else total
    return cast(N, result)


@contextmanager
def temporary_hooks() -> Iterator[None]:
    """Testy: rejestracje dokonane w bloku znikają po wyjściu (rejestr wraca do stanu sprzed).

    Declarations (``declare_data_driven`` / ``declare_player_option`` / ``declare_core_rule``)
    are snapshotted too, so a public ``declare_*(..., variant=...)`` inside the block does not
    leak into the next test.
    """
    _ensure_loaded()
    snapshot = list(_REGISTRY)
    effects = dict(_EFFECTS)
    inputs = dict(_INPUTS)
    data_driven = set(_DATA_DRIVEN)
    variant_data_driven = set(_VARIANT_DATA_DRIVEN)
    partial = dict(_PARTIAL)
    variant_effects = dict(_VARIANT_EFFECTS)
    variant_inputs = dict(_VARIANT_INPUTS)
    variant_abilities = dict(_VARIANT_ABILITIES)
    variant_ability_inputs = dict(_VARIANT_ABILITY_INPUTS)
    previews = dict(_PREVIEWS)
    superseded = set(_SUPERSEDED)
    abilities = dict(_ABILITIES)
    ability_inputs = dict(_ABILITY_INPUTS)
    rule_sources = set(_RULE_SOURCES)
    unit_ability_filters = list(_UNIT_ABILITY_FILTERS)
    leader_proxies = list(_LEADER_PROXIES)
    unit_source_providers = list(_UNIT_SOURCE_PROVIDERS)
    commander_providers = list(_COMMANDER_PROVIDERS)
    try:
        yield
    finally:
        _REGISTRY[:] = snapshot
        _EFFECTS.clear()
        _EFFECTS.update(effects)
        _INPUTS.clear()
        _INPUTS.update(inputs)
        _DATA_DRIVEN.clear()
        _DATA_DRIVEN.update(data_driven)
        _VARIANT_DATA_DRIVEN.clear()
        _VARIANT_DATA_DRIVEN.update(variant_data_driven)
        _PARTIAL.clear()
        _PARTIAL.update(partial)
        _VARIANT_EFFECTS.clear()
        _VARIANT_EFFECTS.update(variant_effects)
        _VARIANT_INPUTS.clear()
        _VARIANT_INPUTS.update(variant_inputs)
        _VARIANT_ABILITIES.clear()
        _VARIANT_ABILITIES.update(variant_abilities)
        _VARIANT_ABILITY_INPUTS.clear()
        _VARIANT_ABILITY_INPUTS.update(variant_ability_inputs)
        _PREVIEWS.clear()
        _PREVIEWS.update(previews)
        _SUPERSEDED.clear()
        _SUPERSEDED.update(superseded)
        _ABILITIES.clear()
        _ABILITIES.update(abilities)
        _ABILITY_INPUTS.clear()
        _ABILITY_INPUTS.update(ability_inputs)
        _RULE_SOURCES.clear()
        _RULE_SOURCES.update(rule_sources)
        _UNIT_ABILITY_FILTERS[:] = unit_ability_filters
        _LEADER_PROXIES[:] = leader_proxies
        _UNIT_SOURCE_PROVIDERS[:] = unit_source_providers
        _COMMANDER_PROVIDERS[:] = commander_providers
        _registry_changed()

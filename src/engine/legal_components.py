"""Generatory komponentów dla bota (B9): relikty, liderzy, notki, technologie, planety, stacje.

Ta sama umowa co ``legal`` / ``legal_tactical``: kandydaci wyłącznie z PROJEKCJI gracza
(``obs.view``), PIERWSZY z listy to bezpieczny ruch domyślny, a ostateczną legalność sprawdza
Sędzia (``apply_action``). Moduł nie zna reguł: pyta enumeratory ``core/``
(``relic_cards.playability``, ``faction_components.playability``, ``promissory_play.playability``,
``technology_abilities.free_abilities``, ``planet_abilities.playability``, ``relic_forge.options``,
``battle_rerolls.dice_relic_tools``, ``expeditions.free_slices``…) i składa payloady z formularzy.

Rodziny i ich miejsce w ``legal_actions``:

* ``turn_actions`` - komponenty zagrywane jako AKCJA tury (własna tura, przed akcją): relikty,
  forge, karty frontier, komponenty frakcji z „ACTION:”, ACTION notki, „ACTION:” technologii i
  legendarnych planet;
* ``any_time`` - użycie „During X: you may…” poza akcją: okna komponentów frakcji, zdolności
  technologii, stacje kosmiczne, przechwycone jednostki, notki reakcyjne i kości reliktów
  (dwie ostatnie tylko z ``reactions=True`` - zwykły bot ich nie gra, RULES.md 65.8);
* ``mandatory`` - decyzje bez „pass”: położenie Thunder's Edge i żetonów ingress The Fracture
  (bez nich gra stoi);
* ``end_of_turn`` - ekspedycje na koniec własnej tury, z najtańszą płatnością dla każdego plastra;
* ``afb_extra_dice`` - przypisanie dodatkowych kości AFB przed rzutem (RULES.md 62.11).

Wydajność: ``legal_actions`` liczy się dla każdego miejsca w każdym kroku, więc każda rodzina
najpierw sprawdza, czy gracz cokolwiek w niej MA (pusta lista reliktów, brak fragmentów, brak
technologii…), a ``Scan`` trzyma wynik ``faction_components.playability`` wspólny dla obu rodzin.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from src.core import (
    battle,
    battle_rerolls,
    cooperative,
    economy,
    expeditions,
    faction_components,
    fracture,
    frontier_cards,
    offer_inputs,
    payment,
    planet_abilities,
    planet_stats,
    promissory_play,
    relic_actions,
    relic_cards,
    relic_forge,
    technology_abilities,
)
from src.core import technology as technology_rules
from src.core.dice import DIE_SIDES
from src.core.game_state import CombatStep, GameState, Phase
from src.engine import actions_components as cmp
from src.engine.action_base import EngineContext
from src.engine.actions import Action
from src.engine.observation import Observation

_MAX_PER_FAMILY = 12  # warianty jednego komponentu (formularze: ``param_variants``)
_MAX_INGRESS = 40  # kandydaci jednego koloru ingress (lista systemów z planszy)
_MAX_COMBAT_DICE = 8  # par (wpis rzutu, kość) w wariantach reliktów bojowych
_MAX_STATIONS = 8  # stacji obsługiwanych w jednej turze


# --- Skan komponentów (jedno ``legal_actions``) ------------------------------------------------


@dataclass
class Scan:
    """Wynik enumeratorów ``core/`` dla jednej obserwacji (leniwie, z pamięcią)."""

    obs: Observation
    ctx: EngineContext
    reactions: bool = False
    s: GameState = field(init=False)
    pid: str = field(init=False)
    _cache: dict[str, Any] = field(default_factory=dict, init=False)

    def __post_init__(self) -> None:
        self.s = self.obs.view
        self.pid = self.obs.player_id

    def get(self, key: str, fn: Any) -> Any:
        """Wynik ``fn()`` raz na ten skan (deterministyczny klucz)."""
        if key not in self._cache:
            self._cache[key] = fn()
        return self._cache[key]

    @property
    def player(self) -> Any:
        return self.s.players[self.pid]

    def faction_rows(self) -> list[dict[str, Any]]:
        return self.get(  # type: ignore[no-any-return]
            "faction_rows",
            lambda: faction_components.playability(self.s, self.ctx.registry, self.pid),
        )


def _params(scan: Scan, inputs: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Odpowiedzi formularza komponentu: minimalna pierwsza, potem warianty wyborów.

    Ten sam zbiór co dla ofert (``legal.offer_param_variants``: ``param_variants`` + domyślne
    odpowiedzi pól ``research``), żeby karta/relic/notka nie dostała odpowiedzi, której UI
    nigdy nie wysyła.
    """
    from src.engine import legal  # lokalnie: ``legal`` importuje ten moduł

    return legal.offer_param_variants(inputs)[:_MAX_PER_FAMILY]


# --- Własna tura: AKCJA komponentu -------------------------------------------------------------


def turn_actions(scan: Scan) -> list[Action]:
    """Komponenty zagrywane jako akcja tury (gracz jeszcze nie wykonał akcji)."""
    return [
        *_relics(scan),
        *_forge(scan),
        *_frontier(scan),
        *_faction_actions(scan),
        *_promissory_actions(scan),
        *_technology_actions(scan),
        *_planet_actions(scan),
    ]


def _relics(scan: Scan) -> list[Action]:
    player = scan.player
    if not player.relics and not relic_actions.relic_proxies(scan.s, scan.pid):
        return []
    result: list[Action] = []
    for row in relic_cards.playability(scan.s, scan.ctx.registry, scan.pid):
        # An any-time relic is ``playable`` with kind ``passive`` (its use goes through
        # ``/relic/use``); offering it as a turn-action ``RelicPlay`` would be refused by core.
        if row["kind"] != "action" or not row["playable"] or not row["implemented"]:
            continue
        relic_id = str(row["relic_id"])
        inputs = relic_actions.form(scan.s, scan.ctx.registry, scan.pid, relic_id)["inputs"]
        result.extend(
            cmp.RelicPlay(player_id=scan.pid, relic_id=relic_id, params=params)
            for params in _params(scan, inputs)
        )
    return result


def _any_time_relics(scan: Scan) -> list[Action]:
    player = scan.player
    if not player.relics and not relic_actions.relic_proxies(scan.s, scan.pid):
        return []
    result: list[Action] = []
    for row in relic_cards.playability(scan.s, scan.ctx.registry, scan.pid):
        if not row["any_time"] or not row["playable"] or not row["implemented"]:
            continue
        relic_id = str(row["relic_id"])
        inputs = relic_actions.form(scan.s, scan.ctx.registry, scan.pid, relic_id)["inputs"]
        result.extend(
            cmp.RelicUse(player_id=scan.pid, relic_id=relic_id, params=params)
            for params in _params(scan, inputs)
        )
    return result


def _forge(scan: Scan) -> list[Action]:
    if not scan.player.relic_fragments:
        return []
    options = relic_forge.options(scan.s, scan.ctx.registry, scan.pid)
    return [
        cmp.RelicForge(player_id=scan.pid, fragments=tuple(row["fragments"]))
        for row in options[:_MAX_PER_FAMILY]
        if row["reason"] is None and row["fragments"]
    ]


def _frontier(scan: Scan) -> list[Action]:
    if not scan.player.frontier_cards:
        return []
    result: list[Action] = []
    for row in frontier_cards.playability(scan.s, scan.ctx.registry, scan.pid):
        if not row["playable"] or not row["implemented"]:
            continue
        card_id = str(row["relic_id"])
        inputs = frontier_cards.form(scan.s, scan.ctx.registry, scan.pid, card_id)["inputs"]
        result.extend(
            cmp.FrontierCardPlay(player_id=scan.pid, card_id=card_id, params=params)
            for params in _params(scan, inputs)
        )
    return result


def _faction_actions(scan: Scan) -> list[Action]:
    result: list[Action] = []
    for row in scan.faction_rows():
        if row["mode"] != "action" or not row["playable"] or not row["implemented"]:
            continue
        kind, component = str(row["kind"]), str(row["component_id"])
        info = faction_components.form(scan.s, scan.ctx.registry, scan.pid, kind, component)
        result.extend(
            cmp.FactionComponentPlay(
                player_id=scan.pid, component_kind=kind, component_id=component, params=params
            )
            for params in _params(scan, info["inputs"])
        )
    return result


def _promissory_actions(scan: Scan) -> list[Action]:
    if not scan.player.private.promissory_notes:
        return []
    result: list[Action] = []
    for row in promissory_play.playability(scan.s, scan.ctx.registry, scan.pid):
        if row["reaction"] or not row["playable"] or not row["implemented"]:
            continue
        note_id = str(row["note_id"])
        inputs = promissory_play.form(scan.s, scan.ctx.registry, scan.pid, note_id)["inputs"]
        result.extend(
            cmp.PromissoryPlay(player_id=scan.pid, note_id=note_id, params=params)
            for params in _params(scan, inputs)
        )
    return result


def _faction_action_technologies(scan: Scan) -> set[str]:
    """Technologie już obsłużone jako komponent frakcji (mają okno użycia - nie dublujemy)."""
    return {
        str(row["component_id"])
        for row in scan.faction_rows()
        if row["kind"] == "technology" and row["mode"] == "action"
    }


def _technology_actions(scan: Scan) -> list[Action]:
    if not scan.player.technologies:
        return []
    handled = _faction_action_technologies(scan)
    result: list[Action] = []
    for tech_id in scan.player.technologies:
        if tech_id in handled:
            continue
        try:
            info = technology_abilities.form(scan.s, scan.ctx.registry, scan.pid, tech_id)
        except ValueError:
            continue  # technologia spoza danych (God-Mode) - nie oferuj
        if info["kind"] != "action" or not info["implemented"] or info["exhausted"]:
            continue
        if not offer_inputs.has_legal_answer(info["inputs"]):
            continue
        result.extend(
            cmp.ComponentAction(
                player_id=scan.pid, component_id=tech_id, params=params
            )
            for params in _params(scan, info["inputs"])
        )
    return result


def _planet_actions(scan: Scan) -> list[Action]:
    result: list[Action] = []
    for row in planet_abilities.playability(scan.s, scan.ctx.registry, scan.pid):
        if row["kind"] != "action" or not row["playable"] or not row["implemented"]:
            continue
        planet_id = str(row["planet_id"])
        inputs = planet_abilities.form(
            scan.s, scan.ctx.registry, scan.pid, planet_id
        )["inputs"]
        result.extend(
            cmp.ComponentAction(
                player_id=scan.pid,
                component_id=planet_abilities.component_id(planet_id),
                params=params,
            )
            for params in _params(scan, inputs)
        )
    return result


# --- Użycie poza akcją („During X: you may…”) --------------------------------------------------


def any_time(scan: Scan) -> list[Action]:
    """Komponenty używane poza własną akcją: okna, zdolności, stacje, jeńcy, kości reliktów."""
    return [
        *_any_time_relics(scan),
        *_faction_windows(scan),
        *_free_technologies(scan),
        *_stations(scan),
        *_captured(scan),
        *(_promissory_reactions(scan) if scan.reactions else []),
        *(_combat_dice_relics(scan) if scan.reactions else []),
    ]


def _faction_windows(scan: Scan) -> list[Action]:
    result: list[Action] = []
    for row in scan.faction_rows():
        if row["mode"] != "window" or not row["playable"] or not row["implemented"]:
            continue
        kind, component = str(row["kind"]), str(row["component_id"])
        key = faction_components.effect_key(kind, component)
        if cooperative.component_for_others(scan.s, scan.pid, key, scan.ctx.registry):
            continue  # pomoc tylko innym: na prośbę (RULES.md 54.15), nie z własnej woli
        info = faction_components.form(scan.s, scan.ctx.registry, scan.pid, kind, component)
        result.extend(
            cmp.FactionComponentPlay(
                player_id=scan.pid, component_kind=kind, component_id=component, params=params
            )
            for params in _params(scan, info["inputs"])
        )
    return result


def _free_technologies(scan: Scan) -> list[Action]:
    if not scan.player.technologies:
        return []
    result: list[Action] = []
    for row in technology_abilities.free_abilities(scan.s, scan.ctx.registry, scan.pid):
        if not row["usable"]:
            continue
        result.extend(
            cmp.TechnologyAbility(
                player_id=scan.pid, tech_id=str(row["tech_id"]), params=params
            )
            for params in _params(scan, row["inputs"])
        )
    return result


def _stations(scan: Scan) -> list[Action]:
    player = scan.player
    if player.commodities <= 0:
        return []
    result: list[Action] = []
    for planet in sorted(player.controlled_planets):
        if len(result) >= _MAX_STATIONS:
            break
        if planet in player.exhausted_planets:
            continue
        if not planet_stats.is_space_station(scan.ctx.registry, planet):
            continue
        result.append(cmp.StationConvert(player_id=scan.pid, station=planet))
    return result


def _captured(scan: Scan) -> list[Action]:
    own = scan.player.captured_units.get(scan.pid, {})
    return [
        cmp.CaptureReturnOwn(player_id=scan.pid, base_type=base_type, count=count)
        for base_type, count in sorted(own.items())[:_MAX_PER_FAMILY]
        if count > 0
    ]


def _promissory_reactions(scan: Scan) -> list[Action]:
    if not scan.player.private.promissory_notes:
        return []
    result: list[Action] = []
    for row in promissory_play.playability(scan.s, scan.ctx.registry, scan.pid):
        if not row["reaction"] or not row["playable"] or not row["implemented"]:
            continue
        note_id = str(row["note_id"])
        inputs = promissory_play.form(scan.s, scan.ctx.registry, scan.pid, note_id)["inputs"]
        result.extend(
            cmp.PromissoryPlay(player_id=scan.pid, note_id=note_id, params=params)
            for params in _params(scan, inputs)
        )
    return result


def _combat_rolls(scan: Scan) -> tuple[Any, dict[str, list[dict[str, Any]]]] | None:
    combat = scan.s.active_combat
    if combat is None:
        return None
    return combat, {pid: list(rolls) for pid, rolls in combat.rolls.items()}


def _combat_dice_relics(scan: Scan) -> list[Action]:
    tools = {
        row["tool"]
        for row in battle_rerolls.dice_relic_tools(scan.s)
        if row["player"] == scan.pid
    }
    if not tools:
        return []
    rolled = _combat_rolls(scan)
    if rolled is None:
        return []
    _combat, rolls = rolled
    result: list[Action] = []
    if "reroll" in tools:
        result.extend(_reroll_variants(scan, rolls.get(scan.pid, [])))
    if "adjust" in tools:
        result.extend(_adjust_variants(scan, rolls))
    return result


def _reroll_variants(scan: Scan, own: list[dict[str, Any]]) -> list[Action]:
    """Jedna kość jednego wpisu na wariant (ograniczone, deterministyczne)."""
    result: list[Action] = []
    for entry_index, entry in enumerate(own):
        for die_index in range(len(entry.get("dice") or [])):
            result.append(
                cmp.RelicReroll(
                    player_id=scan.pid,
                    picks=(
                        cmp.RelicRerollPick(entry=entry_index, dice=(die_index,)),
                    ),
                )
            )
            if len(result) >= _MAX_COMBAT_DICE:
                return result
    return result


def _adjust_variants(scan: Scan, rolls: dict[str, list[dict[str, Any]]]) -> list[Action]:
    """±1 on one die of either side (Heart of Ixth) - exactly the deltas core accepts.

    ``battle_rerolls.adjust_die_with_relic`` keeps the result within ``1..DIE_SIDES``, so a die
    showing 1 only goes up and a die showing 10 only goes down.
    """
    result: list[Action] = []
    for target in sorted(rolls):
        for entry_index, entry in enumerate(rolls[target]):
            for die_index, value in enumerate(entry.get("dice") or []):
                for delta in (1, -1):
                    if not 1 <= int(value) + delta <= DIE_SIDES:
                        continue
                    result.append(
                        cmp.RelicAdjust(
                            player_id=scan.pid, target=target, entry=entry_index,
                            die=die_index, delta=delta,
                        )
                    )
                    if len(result) >= _MAX_COMBAT_DICE:
                        return result
    return result


# --- Decyzje obowiązkowe (bez „pass”) ----------------------------------------------------------


def mandatory(scan: Scan) -> list[Action]:
    """Położenie Thunder's Edge i ingress The Fracture - gra czeka na tego gracza."""
    return [*_thunders_edge(scan), *_ingress(scan)]


def _thunders_edge(scan: Scan) -> list[Action]:
    placement = scan.s.expeditions.pending_placement
    if placement is None or placement.player_id != scan.pid:
        return []
    targets = expeditions.thunders_edge_targets(scan.s, scan.ctx.registry, scan.ctx.grid)
    leaders: list[str | None] = (
        list(placement.leaders) if len(placement.leaders) > 1 else [None]
    )
    return [
        cmp.ThundersEdgePlace(
            player_id=scan.pid, position=position, infantry_player_id=leader
        )
        for position in targets[:_MAX_INGRESS]
        for leader in leaders
    ]


def _ingress(scan: Scan) -> list[Action]:
    pending = scan.s.fracture.pending
    if not pending or scan.s.fracture.entered_by != scan.pid:
        return []
    result: list[Action] = []
    for choice in pending:
        candidates = fracture.ingress_candidates(
            scan.s, scan.ctx.registry, scan.ctx.grid, choice.color
        )
        result.extend(
            cmp.FractureIngress(player_id=scan.pid, color=choice.color, position=position)
            for position in candidates[:_MAX_INGRESS]
        )
    return result


# --- Koniec tury: ekspedycje -------------------------------------------------------------------


def end_of_turn(scan: Scan) -> list[Action]:
    """Ekspedycja z najtańszą płatnością dla każdego wolnego plastra (RULES.md 50)."""
    s = scan.s
    if s.phase is not Phase.ACTION:
        return []
    if expeditions.expedition_block_reason(s, scan.pid) != "":
        return []
    result: list[Action] = []
    for slice_id in expeditions.free_slices(s):
        payment_args = _cheapest_payment(scan, slice_id)
        if payment_args is None:
            continue
        result.append(
            cmp.ExpeditionPerform(player_id=scan.pid, slice=slice_id, **payment_args)
        )
    return result


def _cheapest_payment(scan: Scan, slice_id: str) -> dict[str, Any] | None:
    """Najtańsza poprawna płatność za plaster; ``None`` = gracza nie stać."""
    player = scan.player
    if slice_id in ("fiveRes", "fiveInf"):
        kind: payment.Kind = "resources" if slice_id == "fiveRes" else "influence"
        needed = (
            expeditions.RESOURCES_COST
            if slice_id == "fiveRes"
            else expeditions.INFLUENCE_COST
        )
        values = payment.ready_planet_values(scan.s, scan.ctx.registry, scan.pid, kind)
        planets: list[str] = []
        spent = 0
        for planet, value in sorted(values.items(), key=lambda row: (-row[1], row[0])):
            if spent >= needed:
                break
            if value <= 0:
                continue
            planets.append(planet)
            spent += value
        worth = max(1, payment.trade_good_value(scan.s, scan.pid))
        trade_goods = -(-max(0, needed - spent) // worth)
        if trade_goods > economy.spendable_trade_goods(scan.s, scan.pid):
            return None
        try:
            really = payment.validate_payment(
                scan.s, scan.ctx.registry, scan.pid, kind, planets, trade_goods
            )
        except ValueError:
            return None
        if really < needed:
            return None
        return {"planets": tuple(planets), "trade_goods": trade_goods}
    if slice_id == "tradeGoods":
        if economy.spendable_trade_goods(scan.s, scan.pid) < expeditions.TRADE_GOODS_COST:
            return None
        return {}
    if slice_id == "actionCards":
        hand = list(player.private.action_cards)
        if len(hand) < expeditions.ACTION_CARDS_COST:
            return None
        return {"action_cards": tuple(hand[: expeditions.ACTION_CARDS_COST])}
    if slice_id == "secret":
        secrets = list(player.private.secret_objectives)
        return {"secret": secrets[0]} if secrets else None
    if slice_id == "techSkip":
        ready = sorted(technology_rules.specialty_planets(scan.s, scan.ctx.registry, scan.pid))
        return {"tech_planet": ready[0]} if ready else None
    return None


# --- Walka: dodatkowe kości AFB -----------------------------------------------------------------


def afb_extra_dice(scan: Scan) -> list[Action]:
    """Przypisanie dodatkowych kości AFB przed rzutem (tylko gdy gracz je ma i nie wybrał)."""
    s = scan.s
    combat = s.active_combat
    if combat is None or combat.step is not CombatStep.AFB:
        return []
    if scan.pid in combat.afb_picks:
        return []  # wybór już zapisany - nie oferuj drugi raz
    sources = battle.afb_extra_sources(s, scan.pid)
    if not sources:
        return []
    groups = sorted(
        {
            unit.base_type
            for unit in battle.side_units(s, scan.ctx.grid, scan.ctx.registry, scan.pid)
            if unit.afb_hits_on
        }
    )
    if not groups:
        return []
    variants: list[dict[str, str]] = []
    for source in sources:
        variants.extend({source.key: group} for group in groups)
    variants.append({source.key: "none" for source in sources})
    if len(sources) > 1:
        for source in sources:
            variants.append({source.key: "none"})
    seen: list[dict[str, str]] = []
    for picks in variants:
        if picks in seen:
            continue
        seen.append(picks)
    return [
        cmp.AfbExtraDice(player_id=scan.pid, picks=picks)
        for picks in seen[:_MAX_PER_FAMILY]
    ]

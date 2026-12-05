"""Event-triggered secret objectives (action / agenda phase): offered privately, never auto-scored.

Status-phase objectives are computed by ``objective_progress`` (board state). The remaining secret
objectives describe a moment in the game ("win a combat in an anomaly", "destroy the last fighters
in the AFB step"...). These hooks are called from central points (combat end,
``unit_ops.remove_units``, pass, planet lost, agenda outcome) and, when the player holds the
objective, record it as CLAIMABLE in their private state
(``PlayerPrivateState.claimable_objectives``). The player scores it themselves (``claim``) or lets
it lapse - the engine never scores it and never opens a public prompt that would reveal the hand
(user decision 2026-11-30, RULES.md 41.5, 43.4).

A claim made in a combat window is bound to that combat (``combat_key``): it can be scored only
while that combat's window is open, and at most one objective per combat (R_objective_cards,
checked at claim time via ``ActiveCombat.objective_scorers``). Other claims last for the rest of
the phase in which the condition was met ("they can do so at any time during that phase").

Rules source: ``docs/rules_tirules/C_objectives.md``. Hook functions MUTATE the (cloned) state.
Covered: baf, bam, btv, dtd, dtgs, dts, dyp, fwp, mew, pe, sar, ttfd, uf (+ dp in agenda).
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from src.core import board_graph, objective_progress, rules_hooks, ship_roles, variants
from src.core.components import ComponentCategory, PromissoryNoteDef
from src.core.game_state import (
    AgendaStep,
    ClaimableObjective,
    CombatStep,
    GameState,
    InvasionPhase,
    TacticalStep,
    WindowType,
)
from src.core.neutral import NEUTRAL_PLAYER_ID
from src.core.unit_catalog import PLACEMENT_BY_BASE_TYPE, Placement

if TYPE_CHECKING:
    from src.core.game_state import ActiveCombat
    from src.core.hex_grid import HexGrid
    from src.core.registry import StaticDataRegistry

# Cele zdobywane zdarzeniem (fazy Action/Agenda); test pokrycia pilnuje, że żaden cel katalogu
# nie zostaje bez sprawdzania (``objective_progress`` albo ten zbiór).
EVENT_OBJECTIVES = frozenset({
    "baf", "bam", "btv", "dtd", "dtgs", "dts", "dyp", "fwp", "mew", "pe", "sar", "ttfd",
    "uf", "dp",
})

_FIGHTER = "fighter"
_GROUND = ("infantry", "mech")
_BIG_SHIPS = ("warsun", "flagship")
# Per-variant numbers, read from the card text of the version in play (R67 §67.8 point 7):
# official Demonstrate Your Power 3 ships, Black Spectrum 5; Dictate Policy is 3 laws in both
# (`assets/data/secret_objectives/*.json`). The source comes from ``registry.variant_replaced``.
_DYP_SHIPS: dict[str, int] = {"official": 3, "black_spectrum": 5}
_DICTATE_LAWS: dict[str, int] = {"official": 3, "black_spectrum": 3}
_ELECT_PLAYER_KINDS = ("player", "player_techs")
_ELECT_PLANET_KINDS = ("planet", "planet_non_home", "planet_non_home_not_mecatol")


def _variant_value(
    registry: StaticDataRegistry | None, objective_id: str, values: dict[str, int]
) -> int:
    """The number of the version in play for an event objective (official when not replaced)."""
    source = (
        registry.variant_replaced.get(f"secret_objectives:{objective_id}")
        if registry is not None
        else None
    )
    return values.get(source or "official", values["official"])


def _official_active(registry: StaticDataRegistry | None, objective_id: str) -> bool:
    """Does the OFFICIAL version of this event objective run in this content set?"""
    return registry is None or variants.official_active(
        registry, f"secret_objectives:{objective_id}"
    )


def _registry() -> StaticDataRegistry | None:
    registry: StaticDataRegistry | None = rules_hooks.bound_registry()
    return registry


def _coded(registry: StaticDataRegistry | None, objective_id: str) -> bool:
    """Is the objective coded for ``registry`` (official or a variant declaration)?

    With no bound registry the callers still behave officially (unit tests call these hooks
    without a game); a PAX game always binds its registry.
    """
    return registry is None or objective_progress.is_coded(registry, objective_id)


def current_combat(state: GameState) -> ActiveCombat | None:
    """Trwająca walka (krok inny niż DONE) - czas „w trakcie walki" dla limitu celów."""
    combat = state.active_combat
    if combat is None or combat.step is CombatStep.DONE:
        return None
    return combat


def combat_objective_used(combat: ActiveCombat | None, player_id: str) -> bool:
    """Czy gracz zdobył już cel w trakcie albo po tej walce (R_objective_cards: najwyżej 1)."""
    return combat is not None and player_id in combat.objective_scorers


def note_combat_objective(combat: ActiveCombat | None, player_id: str) -> None:
    """Zapisuje cel zdobyty w trakcie/po walce (wołają wszystkie ścieżki punktowania w walce)."""
    if combat is not None and player_id not in combat.objective_scorers:
        combat.objective_scorers = [*combat.objective_scorers, player_id]


def combat_key(combat: ActiveCombat) -> str:
    """Identity of a combat for the claims it produced (one per side pair and zone at once)."""
    return ":".join(
        (combat.kind, combat.position, combat.planet or "", combat.attacker, combat.defender)
    )


def forget_combat_claims(state: GameState) -> None:
    """A new combat starts: claims bound to an earlier combat are gone for good (MUTATES)."""
    for player in state.players.values():
        private = player.private
        if any(c.combat for c in private.claimable_objectives):
            private.claimable_objectives = [c for c in private.claimable_objectives if not c.combat]


def _claim_open(state: GameState, claim: ClaimableObjective) -> bool:
    """The claim's window is still open: its combat is on the table, or its phase still runs."""
    if claim.combat:
        combat = state.active_combat
        return combat is not None and combat_key(combat) == claim.combat
    return claim.round == state.round_number and claim.phase == state.phase.value


def _scoring_combat(state: GameState, player_id: str) -> ActiveCombat | None:
    """The combat in which (or right after which) a score by this player would happen.

    "During or after each combat" (R_objective_cards): the open combat window - also a finished
    one not yet closed - when the player fights in it.
    """
    combat = state.active_combat
    if combat is None or player_id not in (combat.attacker, combat.defender):
        return None
    return combat


def _still_holds(
    state: GameState, registry: StaticDataRegistry, player_id: str, objective_id: str
) -> bool:
    """The player still holds the secret (or it lies revealed as a public one they can score)."""
    player = state.players.get(player_id)
    if player is None:
        return False
    from src.core import objectives  # lokalnie: unika cyklu importów

    return (
        objective_id in player.private.secret_objectives
        or _public_scorable(state, registry, player_id, objective_id)
        # Plots Within Plots: another player's scored secret (RULES.md 62.30).
        or objectives.foreign_secret_owner(state, registry, player_id, objective_id) is not None
    )


def _foreign(state: GameState, registry: StaticDataRegistry, player_id: str, objective_id: str
             ) -> str | None:
    """Owner of the foreign secret the claim is for (Plots Within Plots), else ``None``."""
    from src.core import objectives  # lokalnie: unika cyklu importów

    player = state.players[player_id]
    if objective_id in player.private.secret_objectives or _public_scorable(
        state, registry, player_id, objective_id
    ):
        return None
    return objectives.foreign_secret_owner(state, registry, player_id, objective_id)


def offer_secret_if_held(
    state: GameState,
    player_id: str,
    objective_id: str,
    combat: ActiveCombat | None = None,
) -> bool:
    """The player met an event objective's condition: record it as claimable (MUTATES).

    ``combat`` = the combat AFTER which the condition was met (combat end); without it the ongoing
    combat counts. Nothing is scored and nothing is announced - only the holder sees the claim.
    Returns whether a claim is open for the player afterwards.
    """
    from src.core import objectives  # lokalnie: unika cyklu importów

    fight = combat if combat is not None else current_combat(state)
    registry = _registry()
    player = state.players.get(player_id)
    if registry is None or player is None or player_id == NEUTRAL_PLAYER_ID:
        return False
    # Inert objective (replaced, no variant logic): no offer in this content set (R67 §67.8).
    if not objective_progress.is_coded(registry, objective_id):
        return False
    if combat_objective_used(fight, player_id) and _foreign(
        state, registry, player_id, objective_id
    ) is None:
        return False
    if objectives.objective_def(registry, objective_id) is None:
        return False
    # A secret revealed by Neuraloop is a PUBLIC objective (C_relics): anyone meeting the
    # condition may score it - still within the one-objective-per-combat limit.
    if not _still_holds(state, registry, player_id, objective_id):
        return False
    entry = ClaimableObjective(
        objective=objective_id,
        phase=state.phase.value,
        round=state.round_number,
        combat=combat_key(fight) if fight is not None else "",
    )
    kept = [
        c for c in player.private.claimable_objectives
        if _claim_open(state, c) and c.objective != objective_id
    ]
    player.private.claimable_objectives = [*kept, entry]
    return True


def claimable(state: GameState, registry: StaticDataRegistry, player_id: str) -> list[str]:
    """Objectives the player may score right now (private: only the holder's own UI asks)."""
    player = state.players.get(player_id)
    if player is None:
        return []
    used = combat_objective_used(_scoring_combat(state, player_id), player_id)
    return [
        c.objective
        for c in player.private.claimable_objectives
        if _claim_open(state, c) and _still_holds(state, registry, player_id, c.objective)
        and (not used or _foreign(state, registry, player_id, c.objective) is not None)
    ]


def claim(
    state: GameState, registry: StaticDataRegistry, player_id: str, objective_id: str
) -> GameState:
    """The player scores a claimable objective (reveal + VP, RULES.md 41.5). Returns a NEW state.

    Raises:
        ValueError: The objective is not claimable now (window closed, already scored, card gone)
            or the player already scored an objective during or after this combat.
    """
    from src.core import objectives, secret_objectives  # lokalnie: unika cyklu importów

    player = state.players.get(player_id)
    if player is None:
        raise ValueError(f"Unknown player: {player_id}.")
    if not objective_progress.is_coded(registry, objective_id):
        definition = objectives.objective_def(registry, objective_id)
        name = (definition.name if definition is not None and definition.name else None) or (
            objective_id
        )
        raise ValueError(f"This objective is not yet coded for PAX: {name}.")
    entry = next(
        (
            c for c in player.private.claimable_objectives
            if c.objective == objective_id and _claim_open(state, c)
        ),
        None,
    )
    if entry is None or not _still_holds(state, registry, player_id, objective_id):
        raise ValueError("That objective cannot be scored now.")
    owner = _foreign(state, registry, player_id, objective_id)
    if owner is not None:
        # Plots Within Plots: no VP, outside every scoring limit (RULES.md 62.30).
        new_state = state.clone()
        objectives.record_foreign_secret(new_state, player_id, objective_id, owner)
        private = new_state.players[player_id].private
        private.claimable_objectives = [
            c for c in private.claimable_objectives if c.objective != objective_id
        ]
        return new_state
    if combat_objective_used(_scoring_combat(state, player_id), player_id):
        raise ValueError("You already scored an objective during or after this combat.")
    definition = objectives.objective_def(registry, objective_id)
    if definition is None:
        raise ValueError(f"Unknown objective: {objective_id}.")

    new_state = state.clone()
    if objective_id in new_state.players[player_id].private.secret_objectives:
        secret_objectives.score(new_state, player_id, objective_id)
    else:
        objectives.record_public_score(new_state, player_id, objective_id)
    note_combat_objective(_scoring_combat(new_state, player_id), player_id)
    objectives.award_points(new_state, player_id, definition.points or 1)
    private = new_state.players[player_id].private
    private.claimable_objectives = [
        c for c in private.claimable_objectives
        if c.objective != objective_id and _claim_open(new_state, c)
    ]
    return new_state


def _public_scorable(
    state: GameState, registry: StaticDataRegistry, player_id: str, objective_id: str
) -> bool:
    """Cel zdarzeniowy leży odkryty jako publiczny (Neuraloop) i gracz może go zdobyć."""
    from src.core import objectives

    return (
        objective_id in state.objectives.revealed
        and not objectives.has_scored_public(state, player_id, objective_id)
        and not objectives.is_retired(state, objective_id)
        and objectives.controls_home_planets(state, registry, player_id)
    )


# --- ślad do „betray a friend" ------------------------------------------------------------


def note_owner(state: GameState, registry: StaticDataRegistry, note_id: str) -> str | None:
    """Właściciel (twórca) notki: po kolorze w id albo po frakcji (publiczny wrapper)."""
    return _note_owner(state, registry, note_id)


def _note_owner(state: GameState, registry: StaticDataRegistry, note_id: str) -> str | None:
    """Właściciel (twórca) notki leżącej w strefie gry: po kolorze w id albo po frakcji.

    Najpierw szablony z danych (``promissory_play.resolve``: ``<color>_cf`` -> ``red_cf``),
    potem dawny wzorzec ``<id>_<kolor>`` (notki spoza danych).
    """
    from src.core import promissory_play  # lokalnie: unika cyklu importów

    try:
        _template, owner = promissory_play.resolve(state, registry, note_id)
    except ValueError:
        owner = None
    if owner is not None:
        return owner
    for pid, player in state.players.items():
        if player.color and (note_id.endswith(f"_{player.color}") or note_id == player.color):
            return pid
    card = registry.catalog.get(ComponentCategory.PROMISSORY_NOTE, note_id)
    faction = card.faction if isinstance(card, PromissoryNoteDef) else None
    for pid, player in state.players.items():
        if faction and player.faction == faction:
            return pid
    return None


def play_area_notes(state: GameState, registry: StaticDataRegistry, player_id: str) -> list[str]:
    """Promissory notes in the player's play area (Betray a Friend, Strengthen Bonds).

    Notes placed there (``promissory_notes_in_play`` - only notes whose text says so; a held
    Trade Agreement is not in the play area) plus notes ATTACHED to a planet the player controls:
    Terraform "counts as being in that planet owner's play area" (C_objectives betray-a-friend
    1-2, strengthen-bonds 1-2).
    """
    player = state.players.get(player_id)
    if player is None:
        return []
    found = list(player.promissory_notes_in_play)
    for system in state.systems.values():
        for planet, owner in system.planet_owners.items():
            if owner != player_id:
                continue
            for card in state.planet_attachments.get(planet, []):
                note = registry.catalog.get(ComponentCategory.PROMISSORY_NOTE, card)
                if isinstance(note, PromissoryNoteDef) and card not in found:
                    found.append(card)
    return found


def other_players_notes(
    state: GameState, registry: StaticDataRegistry, player_id: str
) -> list[str]:
    """Notes in the player's play area that belong to ANOTHER player (Strengthen Bonds)."""
    return [
        note_id for note_id in play_area_notes(state, registry, player_id)
        if _note_owner(state, registry, note_id) != player_id
    ]


def snapshot_tactical_start(state: GameState) -> None:
    """Początek akcji taktycznej: czyje notki leżą w strefie gry aktywnego gracza."""
    registry = _registry()
    active = state.players.get(state.active_player_id or "")
    state.tactical_pn_owners = []
    if registry is None or active is None:
        return
    owners = {
        owner
        for note_id in play_area_notes(state, registry, active.player_id)
        if (owner := _note_owner(state, registry, note_id)) is not None
        and owner != active.player_id
    }
    state.tactical_pn_owners = sorted(owners)


def _other_homes(state: GameState, player_id: str) -> set[str]:
    """Home systems of players other than ``player_id`` - eliminated players' too (Darken the
    Skies, C_objectives darken-the-skies 1); the Creuss Gate is NOT a home system (only the
    Creuss tile is - ``board_graph.home_positions_by_player``, control-the-borderlands 4)."""
    registry = _registry()
    if registry is None:
        return set()
    homes = {
        pos
        for pid, positions in board_graph.home_positions_by_player(state, registry).items()
        if pid != player_id
        for pos in positions
    }
    return homes | {
        e.home_position for e in state.eliminated_players
        if e.home_position and e.player_id != player_id
    }


# --- walka --------------------------------------------------------------------------------


def _is_ship(base_type: str) -> bool:
    return PLACEMENT_BY_BASE_TYPE.get(base_type) is Placement.SPACE


def _non_fighter_ships(state: GameState, position: str, player_id: str) -> int:
    system = state.systems.get(position)
    if system is None:
        return 0
    return sum(
        n for bt, n in system.space_units.get(player_id, {}).items()
        if n > 0 and bt != _FIGHTER and _is_ship(bt)
    )


def _dyp_ships(state: GameState, position: str, player_id: str) -> int:
    """Statki niemyśliwskie na koniec walki - z siłami naziemnymi, które w niej walczyły jako
    statki (Z-Grav Eidolon liczy się do Demonstrate Your Power - F_naaz_rokha eidolon 5)."""
    registry = rules_hooks.bound_registry()
    if registry is None:
        return _non_fighter_ships(state, position, player_id)
    ships = ship_roles.space_ships(state, registry, player_id, position, finished_combat=True)
    return sum(n for bt, n in ships.items() if bt != _FIGHTER)


def _space_units(state: GameState, position: str, player_id: str, base_type: str) -> int:
    system = state.systems.get(position)
    if system is None:
        return 0
    return system.space_units.get(player_id, {}).get(base_type, 0)


def _ground_in_space(state: GameState, position: str, player_id: str) -> int:
    """Ground forces carried in the space area (Brave the Void uses the active system)."""
    system = state.systems.get(position)
    if system is None:
        return 0
    units = system.space_units.get(player_id, {})
    return sum(units.get(base_type, 0) for base_type in _GROUND)


def _is_player(state: GameState, player_id: str | None) -> bool:
    """A neutral is not a player ("against a player" - official handling)."""
    return player_id is not None and player_id in state.players


def on_combat_end(
    state: GameState, grid: HexGrid | None, combat: ActiveCombat, winner: str | None
) -> None:
    """Koniec walki (zwycięzca albo remis): btv, dts, baf, sar, uf, dyp.

    PAX (`R67 §67.8 point 7`) replaces four of them with their own condition: the wrapper here
    only picks the version in play, the condition stays next to the official one.
    """
    registry = _registry()
    sides = [combat.attacker, combat.defender]
    dyp_official = _official_active(registry, "dyp")
    if combat.kind == "space" and _coded(registry, "dyp") and dyp_official:
        for pid in sides:
            if _dyp_ships(state, combat.position, pid) >= _variant_value(
                registry, "dyp", _DYP_SHIPS
            ):
                offer_secret_if_held(state, pid, "dyp", combat)  # nie trzeba wygrywać
    if winner is None:
        return
    loser = combat.defender if winner == combat.attacker else combat.attacker
    both_players = _is_player(state, winner) and _is_player(state, loser)
    if (
        not dyp_official
        and combat.kind == "space"
        and both_players
        and _coded(registry, "dyp")
        and _dyp_ships(state, combat.position, winner)
        >= _variant_value(registry, "dyp", _DYP_SHIPS)
    ):
        offer_secret_if_held(state, winner, "dyp", combat)  # PAX: must win + 5 ships
    if _official_active(registry, "btv"):
        if grid is not None and grid.anomalies_at(combat.position):
            offer_secret_if_held(state, winner, "btv", combat)
    elif (
        combat.kind == "space"
        and both_players
        and _coded(registry, "btv")
        and grid is not None
        and grid.anomalies_at(combat.position)
        and _ground_in_space(state, combat.position, winner) >= 3
    ):
        offer_secret_if_held(state, winner, "btv", combat)  # PAX: space + 3 ground forces
    if combat.position in _other_homes(state, winner):
        offer_secret_if_held(state, winner, "dts", combat)
    if winner == combat.attacker and loser in state.tactical_pn_owners:
        offer_secret_if_held(state, winner, "baf", combat)  # obrońca nie może zdobyć tego celu
    vps = {pid: p.victory_points for pid, p in state.players.items()}
    if _official_active(registry, "sar"):
        if loser in vps and vps[loser] == max(vps.values()) and loser != winner:
            offer_secret_if_held(state, winner, "sar", combat)
    elif (
        both_players
        and winner in vps
        and vps[loser] == max(vps.values())
        and vps[loser] > vps[winner]
    ):
        offer_secret_if_held(state, winner, "sar", combat)  # PAX: strictly more than the winner
    system = state.systems.get(combat.position)
    if _official_active(registry, "uf"):
        if (
            combat.kind == "space"
            and system is not None
            and system.space_units.get(winner, {}).get("flagship", 0) > 0
            and winner not in combat.flagships_destroyed
        ):
            offer_secret_if_held(state, winner, "uf", combat)
    elif (
        combat.kind == "space"
        and both_players
        and system is not None
        and system.space_units.get(winner, {}).get("flagship", 0) > 0
        and _space_units(state, combat.position, winner, _FIGHTER) >= 3
    ):
        offer_secret_if_held(state, winner, "uf", combat)  # PAX: flagship + 3 fighters


# --- zniszczenie jednostek ----------------------------------------------------------------


def _killer(state: GameState, owner: str) -> str | None:
    """Kto zniszczył jednostki gracza ``owner`` (kontekst: walka, Space Cannon, bombardowanie)."""
    if state.destroyed_by is not None:
        return state.destroyed_by  # efekt niszczący własne jednostki (np. Crown of Thalnos)
    combat = state.active_combat
    if combat is not None and combat.step is not CombatStep.DONE:
        if owner == combat.attacker:
            return combat.defender
        if owner == combat.defender:
            return combat.attacker
        return None
    window = state.pending_window
    if window is not None and window.window_type is WindowType.SPACE_CANNON:
        roller = window.context.get("roller")
        return str(roller) if roller and roller != owner else None
    invasion = state.invasion
    if invasion is not None and invasion.phase is InvasionPhase.BOMBARDMENT:
        return invasion.attacker if owner != invasion.attacker else None
    return None


def _score_kill(state: GameState, killer: str, owner: str, objective_id: str) -> None:
    """Scores a kill objective - deferred while the unit fell to its owner's simultaneous hit
    assignment and the killer still has to assign hits in the same step: their own losses may
    eliminate them first (F_nekro the-alastor 10; ``battle._settle_assigned``)."""
    combat = state.active_combat
    window = state.pending_window
    if (
        combat is not None and combat.assigning_losses == owner
        and window is not None and window.window_type is WindowType.COMBAT_ASSIGN_HITS
        and killer in window.queue[window.cursor + 1:]
    ):
        combat.deferred_scores = [
            *combat.deferred_scores, {"player": killer, "objective": objective_id}
        ]
        return
    offer_secret_if_held(state, killer, objective_id)


def on_unit_destroyed(
    state: GameState, position: str, zone: str, owner: str, base_type: str
) -> None:
    """Po zniszczeniu jednostek (``unit_ops.remove_units``): dtgs, fwp, ttfd, mew (+ ślad uf)."""
    combat = state.active_combat
    if base_type == "flagship" and combat is not None and combat.step is not CombatStep.DONE:
        # Unveil Flagship: zniszczony w walce flagowiec przekreśla cel do końca TEJ walki,
        # nawet jeśli efekt później postawi go z powrotem (C_objectives).
        if owner not in combat.flagships_destroyed:
            combat.flagships_destroyed = [*combat.flagships_destroyed, owner]
    killer = _killer(state, owner)
    if killer is None or killer == owner or owner == NEUTRAL_PLAYER_ID:
        return
    system = state.systems.get(position)
    if system is None:
        return
    if base_type in _BIG_SHIPS:
        _score_kill(state, killer, owner, "dtgs")
    in_afb = combat is not None and (combat.step is CombatStep.AFB or combat.afb_assign)
    left_ships = system.space_units.get(owner, {})
    if base_type == _FIGHTER and in_afb and left_ships.get(_FIGHTER, 0) == 0:
        _score_kill(state, killer, owner, "fwp")
    if (
        _is_ship(base_type)
        and base_type != _FIGHTER
        and state.tactical_step is TacticalStep.SPACE_CANNON
        and state.invasion is None
        and _non_fighter_ships(state, position, owner) == 0
    ):
        offer_secret_if_held(state, killer, "ttfd")
    invasion = state.invasion
    bombardment_step = invasion is not None and invasion.phase is InvasionPhase.BOMBARDMENT
    # Harrow (L1Z1X): BOMBARDMENT at the end of a ground combat round also counts; it is then
    # the one objective for that combat (C_objectives make-an-example-of-their-world 4, 4.1).
    harrowed = (
        combat is not None
        and combat.kind == "ground"
        and combat.round_end_assign
        and owner in combat.round_end_bombardment
    )
    if zone != "space" and base_type in _GROUND and (bombardment_step or harrowed):
        left = system.planet_units.get(zone, {}).get(owner, {})
        if sum(left.get(bt, 0) for bt in _GROUND) == 0:
            offer_secret_if_held(state, killer, "mew")


# --- pozostałe zdarzenia ------------------------------------------------------------------


def on_planet_lost(state: GameState, player_id: str, position: str) -> None:
    """Utrata kontroli nad planetą w systemie domowym (czyimkolwiek): bam.

    Also the home system of an eliminated player (C_objectives become-a-martyr 1.1). A player
    who now meets every elimination condition is eliminated before they could score
    (become-a-martyr 2) - the elimination itself is settled at the end of the turn.
    """
    registry = _registry()
    if registry is None or position not in board_graph.home_positions(state, registry):
        return
    from src.core import elimination  # lokalnie: elimination importuje ten moduł

    if elimination.meets_conditions(state, registry, player_id):
        return
    offer_secret_if_held(state, player_id, "bam")


def on_last_pass(state: GameState, player_id: str) -> None:
    """Ostatni gracz, który spasował w rundzie: pe."""
    offer_secret_if_held(state, player_id, "pe")


def on_agenda_resolving(
    state: GameState, kind: str, outcome: str
) -> None:
    """Tuż przed rozstrzygnięciem wyboru agendy: wybrany gracz albo właściciel planety - dtd.

    Not while resolving Executive Order (F_keleres executive-order 7, RULES.md 62.25)."""
    if state.agenda is not None and state.agenda.executive is not None:
        return
    elected: str | None = None
    if kind in _ELECT_PLAYER_KINDS and outcome in state.players:
        elected = outcome
    elif kind in _ELECT_PLANET_KINDS:
        for system in state.systems.values():
            if outcome in system.planet_owners:
                elected = system.planet_owners[outcome]
                break
    if elected is not None:
        offer_secret_if_held(state, elected, "dtd")


def on_laws_changed(state: GameState, *, for_outcome: bool | None = None) -> None:
    """At least 3 laws in play: dp.

    Called after a law resolution (``for_outcome`` = whether the outcome was "For") and at the
    start of the agenda phase (``for_outcome=None``). Official Dictate Policy accepts both
    moments; the Black Spectrum text requires a "For" outcome and ignores the agenda-start one
    (R67 §67.8 point 7, ``assets/data/secret_objectives/black_spectrum.json``).
    """
    registry = _registry()
    if not _coded(registry, "dp"):
        return
    if not _official_active(registry, "dp") and for_outcome is not True:
        return
    if len(state.decks.agenda_laws) < _variant_value(registry, "dp", _DICTATE_LAWS):
        return
    if state.agenda is not None and state.agenda.step is AgendaStep.COMPLETE:
        return
    if state.agenda is not None and state.agenda.executive is not None:
        return  # a third law from Executive Order: scored in the agenda phase (executive-order 6)
    for pid in list(state.players):
        offer_secret_if_held(state, pid, "dp")

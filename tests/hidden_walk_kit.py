"""Shared kit for the T-0912 hidden-bug walks (kinds A and B).

One rich table builder for both walks, the hidden-information mutation (fields
taken from ``src/core/visibility.py``: the private lists it redacts and the
hidden decks it blanks), a set-order-independent serializer, the generic event
context for offer forms, and source granting for event hooks. Nothing here is
computed at import time; registries are built by the fixtures that call these.
"""

from __future__ import annotations

import json
from collections.abc import Callable, Iterator
from typing import Any

import pytest

from src.core import active_effects, board_graph
from src.core import rules_hooks as rh
from src.core.components import ComponentCategory
from src.core.game_events import Duration
from src.core.game_state import (
    ActiveCombat,
    AgendaPhaseState,
    AgendaStep,
    AgendaVote,
    ClaimableObjective,
    CombatStep,
    GameState,
    InvasionPhase,
    InvasionState,
    Phase,
    PlayerState,
    SystemState,
)
from src.core.registry import StaticDataRegistry
from src.core.rules_hooks import Hook, HookSource
from src.core.visibility import _PRIVATE_LIST_FIELDS

# Plot ids a Firmament hand can hold (src/core/hooks/factions/firmament.py).
PLOT_IDS = ("seethe", "assail", "enervate", "extract")


@pytest.fixture(scope="module")
def walk_registry() -> Iterator[StaticDataRegistry]:
    """The one registry/grid fixture shared by both walks (bound demo grid)."""
    registry = StaticDataRegistry()
    rh.ensure_loaded()
    rh.bind_registry(registry)
    from src.api.demo_map import build_demo_grid

    previous = board_graph.grid_provider()
    bound = rh.bound_registry()
    board_graph.bind_grid_provider(lambda: build_demo_grid(registry))
    yield registry
    board_graph.bind_grid_provider(previous)
    rh.bind_registry(bound)


def catalog_ids(registry: StaticDataRegistry, category: ComponentCategory) -> list[str]:
    return [
        text
        for item in registry.catalog.all(category)
        if "<" not in (text := str(item))
    ]


def rich_state(
    registry: StaticDataRegistry,
    kind: str = "base",
    *,
    phase: Phase = Phase.ACTION,
    with_agenda: bool = True,
) -> GameState:
    """A table on which nearly every form has something to offer (mirror of the
    rich states in ``tests/test_card_hold.py``), with the other players' hidden
    piles filled: secret candidates, plot hands and plot identities included."""
    action_ids = catalog_ids(registry, ComponentCategory.ACTION_CARD)
    secret_ids = catalog_ids(registry, ComponentCategory.SECRET_OBJECTIVE)
    promissory_ids = catalog_ids(registry, ComponentCategory.PROMISSORY_NOTE)
    agenda_ids = catalog_ids(registry, ComponentCategory.AGENDA)
    exploration_ids = catalog_ids(registry, ComponentCategory.EXPLORATION)
    relic_ids = catalog_ids(registry, ComponentCategory.RELIC)
    state = GameState(
        phase=phase,
        active_player_id="p1",
        seating_order=["p1", "p2", "p3"],
        active_system="101",
        players={
            "p1": PlayerState(
                player_id="p1", color="red", faction="sol", home_position="103",
                trade_goods=9, commodities=2, fleet_cc=2, tactical_cc=2, strategic_cc=2,
                exhausted_planets=["industrex", "lirtaiv", "bereg"],
            ),
            "p2": PlayerState(
                player_id="p2", color="blue", faction="arborec", home_position="105",
                trade_goods=4, commodities=3, fleet_cc=2, tactical_cc=2, strategic_cc=2,
                relic_fragments=["crf1"],
            ),
            "p3": PlayerState(
                player_id="p3", color="green", faction="hacan",
                trade_goods=5, commodities=2, fleet_cc=2, tactical_cc=2, strategic_cc=2,
            ),
        },
        systems={
            "000": SystemState(
                position="000", system_id="18", command_tokens=["p1"],
                space_units={"p1": {"dreadnought": 1, "cruiser": 1}},
            ),
            "101": SystemState(
                position="101", system_id="35",
                planet_owners={"bereg": "p2", "lirtaiv": "p1"},
                planet_units={"bereg": {"p2": {"pds": 1, "spacedock": 1, "infantry": 1}}},
                space_units={"p1": {"infantry": 1}, "p2": {"destroyer": 1}},
            ),
            "102": SystemState(
                position="102", system_id="115", planet_owners={"industrex": "p1"},
                planet_units={"industrex": {"p1": {"infantry": 2}}},
                space_units={"p1": {"carrier": 1}},
            ),
            "103": SystemState(
                position="103", system_id="01", planet_owners={"jord": "p1"},
                planet_units={"jord": {"p1": {"spacedock": 1}}},
            ),
            "105": SystemState(
                position="105", system_id="05", planet_owners={"nestphar": "p2"},
                planet_units={"nestphar": {"p2": {"spacedock": 1}}},
            ),
            "106": SystemState(position="106", system_id="39", frontier_token=True),
        },
    )
    if with_agenda:
        state.agenda = AgendaPhaseState(
            step=AgendaStep.COUNTED, kind="player", outcomes=["p1", "p2"],
            pending_outcome="p1", votes={"p2": AgendaVote(outcome="p2", votes=3)},
            last_vote_by="p2",
        )
    state.players["p1"].private.action_cards = action_ids[:1]
    state.players["p2"].private.action_cards = action_ids[1:3]
    state.players["p3"].private.action_cards = action_ids[3:4]
    # At the limit of 3, so a draw has to ask which one goes back.
    state.players["p1"].private.secret_objectives = [secret_ids[0], *secret_ids[24:26]]
    state.players["p2"].private.secret_objectives = secret_ids[1:3]
    state.players["p3"].private.secret_objectives = secret_ids[3:4]
    state.players["p2"].private.secret_candidates = secret_ids[4:6]
    state.players["p3"].private.secret_candidates = secret_ids[6:8]
    if promissory_ids:
        state.players["p2"].private.promissory_notes = promissory_ids[:1]
    if len(promissory_ids) > 1:
        state.players["p3"].private.promissory_notes = promissory_ids[1:2]
    if len(promissory_ids) > 2:
        state.players["p1"].private.promissory_notes = promissory_ids[2:3]
    state.players["p2"].private.plot_hand = [PLOT_IDS[0]]
    state.players["p3"].private.plot_hand = [PLOT_IDS[1]]
    state.players["p2"].private.plot_identities = {"1": PLOT_IDS[1]}
    state.players["p3"].private.plot_identities = {"1": PLOT_IDS[0]}
    state.players["p2"].private.agenda_peek = agenda_ids[4:5]
    state.players["p2"].private.agenda_peek_bottom = agenda_ids[5:6]
    state.players["p3"].private.agenda_peek = agenda_ids[6:7]
    state.players["p3"].private.agenda_peek_bottom = agenda_ids[7:8]
    state.players["p2"].private.claimable_objectives = [
        ClaimableObjective(objective=secret_ids[20], phase="action", round=1, combat="space")
    ]
    state.players["p3"].private.claimable_objectives = [
        ClaimableObjective(objective=secret_ids[21], phase="status", round=2, combat="none")
    ]
    state.players["p2"].private.revealed_secrets = {"p3": [secret_ids[22]]}
    state.players["p3"].private.revealed_secrets = {"p2": [secret_ids[23]]}
    state.players["p2"].strategy_cards = [1, 3]
    state.players["p3"].strategy_cards = [2]
    state.players["p1"].technologies = ["aida"]
    state.players["p2"].technologies = ["amd"]
    state.decks.agenda_laws = {"censure": "for"}
    state.last_transaction = ["p2", "p3"]
    state.decks.action_card_deck = action_ids[10:16]
    state.decks.secret_objective_deck = secret_ids[8:12]
    state.decks.agenda_deck = agenda_ids[:4]
    state.decks.relic_deck = relic_ids[:4]
    state.decks.exploration_deck = {
        kind_name: exploration_ids[index * 3 : index * 3 + 3]
        for index, kind_name in enumerate(("industrial", "hazardous", "cultural", "frontier"))
    }
    state.objectives.stage1_deck = secret_ids[12:16]
    state.objectives.stage2_deck = secret_ids[16:20]
    if kind == "combat":
        state.systems["101"].space_units = {
            "p1": {"cruiser": 1, "infantry": 1}, "p2": {"destroyer": 1},
        }
        state.systems["101"].damaged_units = {"space": {"p2": {"destroyer": 1}}}
        state.active_combat = ActiveCombat(
            kind="space", position="101", attacker="p1", defender="p2",
            step=CombatStep.ASSIGN, pending_hits={"p1": 1},
            rolls={"p1": [{"dice": [5, 9], "modifier": 0, "hitsOn": 6, "name": "Cruiser"}]},
            sustained_ships=[{"player": "p2", "base_type": "destroyer", "count": 1}],
            destroyed_ships=[{"player": "p1", "base_type": "cruiser", "hits_on": 5}],
        )
    elif kind == "invasion":
        state.systems["101"].planet_owners = {"bereg": "p1", "lirtaiv": "p1"}
        state.systems["101"].planet_units = {
            "bereg": {"p1": {"infantry": 2, "mech": 1, "spacedock": 1}, "p2": {"pds": 1}},
            "lirtaiv": {"p1": {"infantry": 1}},
        }
        state.invasion = InvasionState(
            position="101", attacker="p2", phase=InvasionPhase.COMMIT,
            last_commit={"bereg": {"infantry": 1}},
            log=[{
                "phase": "DEFENSE", "planet": "lirtaiv", "defender": "p1",
                "rolls": [{"owner": "p1", "dice": [9], "modifier": 0}],
            }],
        )
    return state


def _fresh_pools(registry: StaticDataRegistry, state: GameState) -> dict[str, list[str]]:
    def fresh(category: ComponentCategory, held: set[str]) -> list[str]:
        return [c for c in catalog_ids(registry, category) if c not in held]

    pools: dict[str, list[str]] = {}
    for field, category in (
        ("action_cards", ComponentCategory.ACTION_CARD),
        ("secret_objectives", ComponentCategory.SECRET_OBJECTIVE),
        ("secret_candidates", ComponentCategory.SECRET_OBJECTIVE),
        ("promissory_notes", ComponentCategory.PROMISSORY_NOTE),
        ("agenda_peek", ComponentCategory.AGENDA),
        ("agenda_peek_bottom", ComponentCategory.AGENDA),
    ):
        held = {
            card
            for player in state.players.values()
            for card in getattr(player.private, field) or []
        }
        pools[field] = fresh(category, held)
    pools["plot_hand"] = [p for p in PLOT_IDS if p not in {
        card for player in state.players.values() for card in player.private.plot_hand
    }]
    pools["claimable_objectives"] = fresh(
        ComponentCategory.SECRET_OBJECTIVE,
        {
            item.objective
            for player in state.players.values()
            for item in player.private.claimable_objectives
        },
    )
    pools["revealed_secrets"] = pools["secret_objectives"]
    pools["relic_deck"] = fresh(
        ComponentCategory.RELIC, set(state.decks.relic_deck)
    )
    pools["action_card_deck"] = pools["action_cards"]
    pools["secret_objective_deck"] = pools["secret_objectives"]
    pools["agenda_deck"] = pools["agenda_peek"]
    return pools


def mutate_hidden(
    state: GameState, viewer: str, registry: StaticDataRegistry
) -> GameState:
    """Same public counts, different hidden contents: every field in
    ``visibility._PRIVATE_LIST_FIELDS`` (taken from visibility itself, claimable
    objectives and revealed secrets included - `project_counts` does not count
    claimable objectives, and revealed secrets keep their length) is replaced
    with other valid cards of the same length for the other players, and every
    hidden deck (action, secret, agenda, relic, stage I/II, exploration piles
    incl. frontier) gets other cards / the reverse order."""
    mutated = state.model_copy(deep=True)
    pools = _fresh_pools(registry, mutated)
    cursors: dict[str, int] = {field: 0 for field in pools}
    for pid, player in mutated.players.items():
        if pid == viewer:
            continue
        for field in _PRIVATE_LIST_FIELDS:
            current = getattr(player.private, field)
            if field == "plot_identities":
                pool = pools["plot_hand"]
                start = cursors["plot_hand"]
                player.private.plot_identities = {
                    key: pool[(start + index) % len(pool)] if pool else value
                    for index, (key, value) in enumerate(sorted(current.items()))
                }
                cursors["plot_hand"] = start + len(current)
            elif field == "revealed_secrets":
                pool = pools["revealed_secrets"]
                start = cursors["revealed_secrets"]
                replaced: dict[str, list[str]] = {}
                for key in sorted(current):
                    size = len(current[key])
                    replaced[key] = pool[start : start + size]
                    start += size
                player.private.revealed_secrets = replaced
                cursors["revealed_secrets"] = start
            elif field == "claimable_objectives":
                pool = pools["claimable_objectives"]
                start = cursors[field]
                player.private.claimable_objectives = [
                    ClaimableObjective(
                        objective=pool[start + i], phase="status",
                        round=item.round + 1, combat="none",
                    )
                    for i, item in enumerate(current)
                ]
                cursors[field] = start + len(current)
            elif field == "plot_hand":
                pool = pools["plot_hand"]
                start = cursors[field]
                if pool:
                    setattr(
                        player.private,
                        field,
                        [pool[(start + i) % len(pool)] for i in range(len(current))],
                    )
                cursors[field] = start + len(current)
            else:
                pool = pools[field]
                start = cursors[field]
                setattr(player.private, field, pool[start : start + len(current)])
                cursors[field] = start + len(current)
    decks = mutated.decks

    def swap_deck(current: list[str], pool: list[str]) -> list[str]:
        if not current:
            return current
        fresh = [c for c in pool if c not in current]
        if len(fresh) >= len(current):
            return fresh[: len(current)]
        return list(reversed(current))

    decks.action_card_deck = swap_deck(decks.action_card_deck, pools["action_card_deck"])
    decks.secret_objective_deck = swap_deck(
        decks.secret_objective_deck, pools["secret_objective_deck"]
    )
    decks.agenda_deck = swap_deck(decks.agenda_deck, pools["agenda_deck"])
    decks.relic_deck = swap_deck(decks.relic_deck, pools["relic_deck"])
    decks.exploration_deck = {
        kind: list(reversed(cards)) for kind, cards in decks.exploration_deck.items()
    }
    mutated.objectives.stage1_deck = list(reversed(mutated.objectives.stage1_deck))
    mutated.objectives.stage2_deck = list(reversed(mutated.objectives.stage2_deck))
    return mutated


def assert_public_counts_preserved(base: GameState, mutated: GameState) -> None:
    """The mutation may only change what the viewer may not see: every player's
    hidden-card counts (the public sizes visibility keeps) stay identical."""
    from src.core import visibility

    for pid, player in base.players.items():
        assert visibility.project_counts(player.private) == visibility.project_counts(
            mutated.players[pid].private
        ), f"hidden counts changed for {pid}"


def ser(value: Any) -> str:
    """Canonical serialization that never depends on set/dict iteration order."""

    def canon(item: Any) -> Any:
        if isinstance(item, dict):
            return {str(k): canon(item[k]) for k in sorted(item, key=str)}
        if isinstance(item, (set, frozenset)):
            return sorted((canon(v) for v in item), key=repr)
        if isinstance(item, (list, tuple)):
            return [canon(v) for v in item]
        return item

    return json.dumps(canon(value), sort_keys=True, default=str)


def has_real_inputs_fn(hook: Hook) -> bool:
    """True when the hook carries a real offer-inputs function, False for a
    condition-toggle-only wrapper (``src/core/spend_forms.wrap_offer_inputs``
    with ``fn=None``: the form is just an accept/decline toggle, no options to
    leak). ``src/`` offers no public accessor for this, so the check lives here
    alone - and its own test (`test_inputs_fn_recognition_helper`) pins both
    kinds, so a rename in `spend_forms` fails there with this
    message instead of silently changing the walk's universe."""
    fn = hook.inputs
    code = getattr(fn, "__code__", None)
    closure = getattr(fn, "__closure__", None)
    if code is None or not closure:
        return True
    if "fn" not in code.co_freevars:
        raise AssertionError(
            "spend_forms.wrap_offer_inputs closure changed (no 'fn' freevar "
            f"on {hook.hook_id}): update has_real_inputs_fn in "
            "tests/hidden_walk_kit.py"
        )
    values = dict(
        zip(code.co_freevars, (c.cell_contents for c in closure), strict=True)
    )
    return values["fn"] is not None


def generic_ctx(hook: Hook, viewer: str) -> dict[str, Any]:
    """A cheap real context for an offer form: the hook's own ``where`` values
    plus the event facts the rich table actually has."""
    ctx: dict[str, Any] = dict(hook.where)
    if hook.point.startswith("event:"):
        event_text, _, moment_text = hook.point[len("event:") :].rpartition(":")
        ctx["event"] = event_text
        ctx["moment"] = moment_text
    other = "p2" if viewer != "p2" else "p1"
    ctx.update(
        {
            "player": viewer, "subject": viewer, "decider": viewer, "owner": viewer,
            "target": other, "active": viewer, "producer": viewer, "mover": viewer,
            "winner": viewer, "loser": other, "attacker": viewer, "defender": other,
            "planet": "bereg", "planets": ["bereg", "lirtaiv"],
            "position": "101", "system": "101", "systems": ["101"],
            "component": ctx.get("component", "planets"),
            "card": ctx.get("card", "fs1"),
            "agenda": ctx.get("agenda", "secret"),
            "outcome": ctx.get("outcome", "for"),
            "law": ctx.get("agenda", "secret"),
            "elected": viewer,
            "ability": ctx.get("ability", "x"),
            "decision": ctx.get("decision", "x"),
            "technology": "amd", "unit": "cruiser", "base_type": "cruiser",
            "kind": "space", "zone": "space",
            "total": 2, "amount": 2, "count": 1, "votes": 3,
            "pair": ["p2", "p3"], "note": "red_cf",
            "strategy": 1, "initiative": 1, "phase": "action",
            "hand": "action_cards",  # So Ata: the kind of hand the player chose to look at
        }
    )
    ctx.update(dict(hook.where))
    return ctx


def _faction_where(registry: StaticDataRegistry, wanted: Callable[[str], bool]) -> str:
    """The first faction id ``wanted`` accepts (``StopIteration`` = the reason reported)."""
    return next(fid for fid in sorted(registry.factions) if wanted(fid))


def _grant_unit(state: GameState, unit_id: str, registry: StaticDataRegistry) -> None:
    """p1 plays the unit's faction with the unit's technology and has one on the table."""
    unit = registry.units[unit_id]
    player = state.players["p1"]
    player.faction = _faction_where(
        registry,
        lambda fid: unit_id in registry.factions[fid].units
        or unit.upgrades_from_unit_id in registry.factions[fid].units
        or unit.faction in (fid, registry.faction_family(registry.factions[fid])),
    )
    if unit.required_tech_id and unit.required_tech_id not in player.technologies:
        player.technologies.append(unit.required_tech_id)
    system = state.systems["101"]
    where = system.space_units if unit.is_ship else system.planet_units.setdefault("lirtaiv", {})
    where.setdefault("p1", {})[unit.base_type] = 1


def grant_source(
    state: GameState, hook: Hook, registry: StaticDataRegistry
) -> tuple[bool, str]:
    """Give p1 the hook's source. Returns (granted_and_owned, reason_if_not).
    Leaders and breakthroughs are unlocked, units and planets put on the table, event
    sources set on the state; the caller uses the result instead of skipping silently."""
    kind, cid = hook.source.kind, hook.source.component_id
    player = state.players["p1"]
    try:
        if kind == "effect":
            # The queue is what agenda_tally.queue_notes stores; other effects ignore it.
            active_effects.add_effect(
                state, cid, Duration.GAME, owner="p1", data={"queue": ["p2", "p3"]}
            )
        elif kind == "agenda":
            state.decks.agenda_laws[cid] = "for"
        elif kind == "faction":
            # A family id (Keleres) stands for its variants.
            player.faction = cid if cid in registry.factions else _faction_where(
                registry, lambda fid: registry.faction_family(registry.factions[fid]) == cid
            )
        elif kind == "technology":
            if cid not in player.technologies:
                player.technologies.append(cid)
        elif kind == "promissory":
            player.private.promissory_notes.append(cid)
            if cid not in player.promissory_notes_in_play:
                player.promissory_notes_in_play.append(cid)
        elif kind == "relic":
            if cid not in player.relics:
                player.relics.append(cid)
        elif kind == "leader":
            player.faction = _faction_where(
                registry, lambda fid: cid in registry.factions[fid].leaders
            )
            player.leader_states[cid] = "unlocked"
        elif kind == "event":
            state.galactic_event = cid
        elif kind == "breakthrough":
            player.faction = _faction_where(
                registry,
                lambda fid: getattr(registry.breakthrough_for_faction(fid), "id", "") == cid,
            )
            player.breakthrough_unlocked = True
        elif kind == "unit":
            _grant_unit(state, cid, registry)
        elif kind == "planet":
            state.systems["101"].planet_owners[cid] = "p1"
            player.controlled_planets = [*player.controlled_planets, cid]
        elif kind != "rule":  # a rule is owned by everyone while it applies
            return False, f"source kind {kind} not grantable on the walk table"
    except Exception as exc:  # noqa: BLE001 - reported as the reason, not swallowed
        return False, f"grant raised {type(exc).__name__}: {exc}"
    if HookSource(kind, cid) not in rh.owned_sources(state, "p1"):
        return False, f"source {kind}:{cid} not in owned_sources after grant"
    return True, ""


def only_hook(target: Hook) -> Any:
    return lambda hh: hh is target


# --- Expected lists of the kind B walk. The walk compares its own lists with these by key.
# "observed" = what the form did on the generic tables above, not a statement about the card:
# with its real context the form may have choices, and the walk did not check those.
# Only the DIFF list (and Lie in Wait's play form) rests on a card text or a ruling.
_EMPTY_SEEN = "observed: empty on every generic table"
EXPECTED_RAISING_EFFECT_FORMS: dict[str, str] = {}
EXPECTED_DIFF_EFFECT_FORMS: dict[str, str] = {}
EXPECTED_EMPTY_EFFECT_FORMS: dict[str, str] = {
    'abilities:quash': _EMPTY_SEEN,
    'action_cards:lieinwait': (
        'plays with no choice by design, R53 53.6 (T-0910); '
        'the look/take is the separate pick hook'
    ),
    'leaders:jolnarcommander': _EMPTY_SEEN,
    'leaders:sardakkcommander': _EMPTY_SEEN,
    'promissory_notes:iff': _EMPTY_SEEN,
    'technologies:it': _EMPTY_SEEN,
    'units:empyrean_mech': _EMPTY_SEEN,
    'units:muaat_flagship': _EMPTY_SEEN,
}
EXPECTED_RAISING_EVENT_HOOKS: dict[str, str] = {
    (
        'src.core.hooks.action_cards_economy._tactical_assign|event:cards'
        '.action_played:after|effect:action_cards:tactical_pick|action_ca'
        "rds:tactical|black_spectrum|(('card', 'tactical_assign'),)"
    ): 'observed: KeyError on granted/p1, empty on the other tables',
    (
        'src.core.hooks.agendas_pax.incentive_choice|event:faction.abilit'
        "y_used:after|rule:agendas:pax|||(('ability', 'agendas:incentive:"
        "choice'),)"
    ): 'observed: KeyError on every generic table',
    (
        'src.core.hooks.agendas_pax_2.arbiter_swap|event:strategy.card_ch'
        'osen:after|agenda:arbiter|agendas:arbiter|absol|()'
    ): 'observed: ValueError on every generic table',
    (
        'src.core.hooks.agendas_pax_5.wh_research_a|event:faction.ability'
        "_used:after|rule:agendas:pax:batch5|||(('ability', 'agendas:worm"
        "hole_research:pax:research_a'),)"
    ): 'observed: ValueError on every generic table',
    (
        'src.core.hooks.agendas_pax_5.wh_research_b|event:faction.ability'
        "_used:after|rule:agendas:pax:batch5|||(('ability', 'agendas:worm"
        "hole_research:pax:research_b'),)"
    ): 'observed: ValueError on every generic table',
    (
        'src.core.hooks.factions.deepwrought.carrina_place|event:faction.'
        'ability_used:after|rule:deepwrought:any_player|leaders:deepwroug'
        "htagent||(('ability', 'leaders:deepwroughtagent:place'),)"
    ): 'observed: KeyError on every generic table',
    (
        'src.core.hooks.factions.firmament.extract_reveal|event:faction.a'
        "bility_used:after|faction:obsidian|genericcards:extract||(('abil"
        "ity', 'obsidian:extract_reveal'),)"
    ): 'observed: KeyError on every generic table',
    (
        'src.core.hooks.factions.winnu.reclamation|event:tactical.action:'
        'end|faction:winnu|abilities:reclamation||()'
    ): 'observed: StopIteration on every generic table',
    (
        'src.core.hooks.firmament_pax.extract_reveal_pax|event:faction.ab'
        'ility_used:after|faction:obsidian|genericcards:extract|black_spe'
        "ctrum|(('ability', 'obsidian:extract_reveal'),)"
    ): 'observed: KeyError on every generic table',
    (
        'src.core.hooks.firmament_pax.siphon_reveal|event:faction.ability'
        '_used:after|faction:obsidian|genericcards:siphon|black_spectrum|'
        "(('ability', 'pax_siphon_reveal'),)"
    ): 'observed: KeyError on every generic table',
    (
        'src.core.hooks.promissory_pax.spy_net_show|event:faction.ability'
        '_used:after|rule:pax:promissory_notes|promissory_notes:spynet|bl'
        "ack_spectrum|(('ability', 'pax_promissory_spynet_show'),)"
    ): 'observed: ValueError on every generic table',
}
EXPECTED_EMPTY_EVENT_HOOKS: dict[str, str] = {
    (
        'src.core.hooks.agendas_common._top_voter_choice|event:faction.ab'
        "ility_used:after|rule:agenda_top_voter|||(('ability', 'agendas:t"
        "op_voter'),)"
    ): _EMPTY_SEEN,
    (
        'src.core.hooks.agendas_directives._arms_for|event:agenda.outcome'
        '_resolved:during|agenda:arms_reduction|agendas:arms_reduction||('
        "('agenda', 'arms_reduction'), ('outcome', 'for'))"
    ): _EMPTY_SEEN,
    (
        'src.core.hooks.agendas_directives._artifact_losses|event:agenda.'
        'outcome_resolved:after|effect:agendas:artifact:losses|agendas:ar'
        "tifact|absol|(('agenda', 'artifact'),)"
    ): _EMPTY_SEEN,
    (
        'src.core.hooks.agendas_directives._artifact_losses|event:agenda.'
        'outcome_resolved:after|effect:agendas:artifact:losses|agendas:ar'
        "tifact||(('agenda', 'artifact'),)"
    ): _EMPTY_SEEN,
    (
        'src.core.hooks.agendas_directives._defense_against|event:agenda.'
        'outcome_resolved:during|agenda:defense_act|agendas:defense_act|a'
        "bsol|(('agenda', 'defense_act'), ('outcome', 'against'))"
    ): _EMPTY_SEEN,
    (
        'src.core.hooks.agendas_directives._defense_against|event:agenda.'
        'outcome_resolved:during|agenda:defense_act|agendas:defense_act||'
        "(('agenda', 'defense_act'), ('outcome', 'against'))"
    ): _EMPTY_SEEN,
    (
        'src.core.hooks.agendas_pax._exec_take|event:faction.ability_used'
        ":after|rule:agendas:pax|||(('ability', 'agendas:execution:take1'"
        '),)'
    ): _EMPTY_SEEN,
    (
        'src.core.hooks.agendas_pax._exec_take|event:faction.ability_used'
        ":after|rule:agendas:pax|||(('ability', 'agendas:execution:take2'"
        '),)'
    ): _EMPTY_SEEN,
    (
        'src.core.hooks.agendas_pax._redist_controller|event:faction.abil'
        "ity_used:after|rule:agendas:pax|||(('ability', 'agendas:redistri"
        "bution:pax:controller'),)"
    ): _EMPTY_SEEN,
    (
        'src.core.hooks.agendas_pax.seed_choose|event:faction.ability_use'
        "d:after|rule:agendas:pax|||(('ability', 'agendas:seed_empire:cho"
        "ose'),)"
    ): _EMPTY_SEEN,
    (
        'src.core.hooks.agendas_pax_1.clandestine_remove|event:faction.ab'
        "ility_used:after|rule:agendas:pax:batch1|||(('ability', 'agendas"
        ":cladenstine:pax:remove'),)"
    ): _EMPTY_SEEN,
    (
        'src.core.hooks.agendas_pax_1.constitution_note|event:faction.abi'
        "lity_used:after|rule:agendas:pax:batch1|||(('ability', 'agendas:"
        "constitution:pax:note'),)"
    ): _EMPTY_SEEN,
    (
        'src.core.hooks.agendas_pax_1.most_with_choose|event:faction.abil'
        "ity_used:after|rule:agendas:pax:batch1|||(('ability', 'agendas:m"
        "ost_planets:pax:choose'),)"
    ): _EMPTY_SEEN,
    (
        'src.core.hooks.agendas_pax_1.schematics_gain|event:faction.abili'
        "ty_used:after|rule:agendas:pax:batch1|||(('ability', 'agendas:sc"
        "hematics:pax:gain'),)"
    ): _EMPTY_SEEN,
    (
        'src.core.hooks.agendas_pax_2.crisis_primary|event:faction.abilit'
        "y_used:after|rule:agendas:pax:batch2|||(('ability', 'agendas:cri"
        "sis:pax:primary'),)"
    ): _EMPTY_SEEN,
    (
        'src.core.hooks.agendas_pax_3._register_warrant_take.<locals>.war'
        'rant_take|event:faction.ability_used:after|rule:agendas:pax:batc'
        "h3|||(('ability', 'agendas:warrant:pax:take_a'),)"
    ): _EMPTY_SEEN,
    (
        'src.core.hooks.agendas_pax_3._register_warrant_take.<locals>.war'
        'rant_take|event:faction.ability_used:after|rule:agendas:pax:batc'
        "h3|||(('ability', 'agendas:warrant:pax:take_b'),)"
    ): _EMPTY_SEEN,
    (
        'src.core.hooks.agendas_pax_3.limits_note|event:faction.ability_u'
        "sed:after|rule:agendas:pax:batch3|||(('ability', 'agendas:limits"
        ":pax:note'),)"
    ): _EMPTY_SEEN,
    (
        'src.core.hooks.agendas_pax_3.nexus_destroy|event:faction.ability'
        "_used:after|rule:agendas:pax:batch3|||(('ability', 'agendas:nexu"
        "s:pax:destroy'),)"
    ): _EMPTY_SEEN,
    (
        'src.core.hooks.agendas_pax_3.shared_explore|event:faction.abilit'
        "y_used:after|rule:agendas:pax:batch3|||(('ability', 'agendas:sha"
        "red_research:pax:explore'),)"
    ): _EMPTY_SEEN,
    (
        'src.core.hooks.agendas_pax_4.affirmation_note|event:faction.abil'
        "ity_used:after|rule:agendas:pax:batch4|||(('ability', 'agendas:a"
        "ffirmation:note'),)"
    ): _EMPTY_SEEN,
    (
        'src.core.hooks.agendas_pax_4.defense_for|event:agenda.outcome_re'
        "solved:during|agenda:defense_act|agendas:defense_act|absol|(('ag"
        "enda', 'defense_act'), ('outcome', 'for'))"
    ): _EMPTY_SEEN,
    (
        'src.core.hooks.agendas_pax_4.defense_note_choice|event:faction.a'
        "bility_used:after|rule:agendas:pax:batch4|||(('ability', 'agenda"
        "s:defense:note'),)"
    ): _EMPTY_SEEN,
    (
        'src.core.hooks.agendas_pax_4.defense_note|event:agenda.outcome_r'
        "esolved:during|agenda:defense_act|agendas:defense_act|absol|(('a"
        "genda', 'defense_act'), ('outcome', 'against'))"
    ): _EMPTY_SEEN,
    (
        'src.core.hooks.agendas_pax_4.hyperlane_place|event:agenda.outcom'
        'e_resolved:during|agenda:absol_hyperlane|agendas:absol_hyperlane'
        "|absol|(('agenda', 'absol_hyperlane'), ('outcome', 'against'))"
    ): _EMPTY_SEEN,
    (
        'src.core.hooks.agendas_pax_4.hyperlane_research|event:agenda.out'
        'come_resolved:during|agenda:absol_hyperlane|agendas:absol_hyperl'
        "ane|absol|(('agenda', 'absol_hyperlane'), ('outcome', 'for'))"
    ): _EMPTY_SEEN,
    (
        'src.core.hooks.agendas_pax_4.pax_give_ceasefire|event:faction.ab'
        "ility_used:after|rule:agendas:pax:batch4|||(('ability', 'agendas"
        ":pax:pax:ceasefire'),)"
    ): _EMPTY_SEEN,
    (
        'src.core.hooks.agendas_pax_4.pax_produce_a|event:faction.ability'
        "_used:after|rule:agendas:pax:batch4|||(('ability', 'agendas:pax:"
        "production_a'),)"
    ): _EMPTY_SEEN,
    (
        'src.core.hooks.agendas_pax_4.pax_produce_b|event:faction.ability'
        "_used:after|rule:agendas:pax:batch4|||(('ability', 'agendas:pax:"
        "production_b'),)"
    ): _EMPTY_SEEN,
    (
        'src.core.hooks.agendas_pax_4.rearm_extra|event:agenda.outcome_re'
        "solved:during|agenda:rearmament|agendas:rearmament|absol|(('agen"
        "da', 'rearmament'), ('outcome', 'for'))"
    ): _EMPTY_SEEN,
    (
        'src.core.hooks.agendas_pax_4.revolution_against|event:agenda.out'
        'come_resolved:during|agenda:revolution|agendas:revolution|absol|'
        "(('agenda', 'revolution'), ('outcome', 'against'))"
    ): _EMPTY_SEEN,
    (
        'src.core.hooks.agendas_pax_4.revolution_for|event:agenda.outcome'
        "_resolved:during|agenda:revolution|agendas:revolution|absol|(('a"
        "genda', 'revolution'), ('outcome', 'for'))"
    ): _EMPTY_SEEN,
    (
        'src.core.hooks.agendas_pax_4.sites_against|event:agenda.outcome_'
        "resolved:during|agenda:absol_sites|agendas:absol_sites|absol|(('"
        "agenda', 'absol_sites'), ('outcome', 'against'))"
    ): _EMPTY_SEEN,
    (
        'src.core.hooks.agendas_pax_4.spending_menu_a|event:faction.abili'
        "ty_used:after|rule:agendas:pax:batch4|||(('ability', 'agendas:sp"
        "ending:menu_a'),)"
    ): _EMPTY_SEEN,
    (
        'src.core.hooks.agendas_pax_4.spending_menu_b|event:faction.abili'
        "ty_used:after|rule:agendas:pax:batch4|||(('ability', 'agendas:sp"
        "ending:menu_b'),)"
    ): _EMPTY_SEEN,
    (
        'src.core.hooks.agendas_pax_5.measures_against_exhaust|event:agen'
        'da.outcome_resolved:during|agenda:unconventional|agendas:unconve'
        "ntional|absol|(('agenda', 'unconventional'), ('outcome', 'agains"
        "t'))"
    ): _EMPTY_SEEN,
    (
        'src.core.hooks.agendas_pax_5.measures_for_token|event:agenda.out'
        'come_resolved:during|agenda:unconventional|agendas:unconventiona'
        "l|absol|(('agenda', 'unconventional'), ('outcome', 'for'))"
    ): _EMPTY_SEEN,
    (
        'src.core.hooks.agendas_pax_5.recon_place_a|event:faction.ability'
        "_used:after|rule:agendas:pax:batch5|||(('ability', 'agendas:worm"
        "hole_recon:pax:place_a'),)"
    ): _EMPTY_SEEN,
    (
        'src.core.hooks.agendas_pax_5.recon_place_b|event:faction.ability'
        "_used:after|rule:agendas:pax:batch5|||(('ability', 'agendas:worm"
        "hole_recon:pax:place_b'),)"
    ): _EMPTY_SEEN,
    (
        'src.core.hooks.agendas_pax_5.wh_destroy|event:agenda.outcome_res'
        'olved:during|agenda:wormhole_research|agendas:wormhole_research|'
        "absol|(('agenda', 'wormhole_research'), ('outcome', 'against'))"
    ): _EMPTY_SEEN,
    (
        'src.core.hooks.agendas_pax_5.wh_gain|event:faction.ability_used:'
        "after|rule:agendas:pax:batch5|||(('ability', 'agendas:wormhole_r"
        "esearch:pax:gain'),)"
    ): _EMPTY_SEEN,
    (
        'src.core.hooks.factions.argent.raid_formation_choice|event:facti'
        'on.ability_used:after|faction:argent|abilities:raid_formation||('
        "('ability', 'raid_formation'),)"
    ): _EMPTY_SEEN,
    (
        'src.core.hooks.factions.argent.trilossa_place|event:faction.abil'
        "ity_used:after|leader:argentagent|||(('ability', 'trilossa_place"
        "'),)"
    ): _EMPTY_SEEN,
    (
        'src.core.hooks.factions.crimson.phantom_store|event:production.u'
        'nits_produced:after|leader:crimsonhero|leaders:crimsonhero||()'
    ): _EMPTY_SEEN,
    (
        'src.core.hooks.factions.ghost.dimensional_splicer_pax|event:comb'
        'at:start|technology:ds|technologies:ds|black_spectrum|()'
    ): _EMPTY_SEEN,
    (
        'src.core.hooks.factions.l1z1x.assimilate|event:planet.control_ga'
        'ined:after|faction:l1z1x|abilities:assimilate||()'
    ): _EMPTY_SEEN,
    (
        'src.core.hooks.factions.l1z1x.fealty_uplink|event:planet.control'
        '_gained:after|breakthrough:l1z1xbt|breakthroughs:l1z1xbt||()'
    ): _EMPTY_SEEN,
    (
        'src.core.hooks.factions.l1z1x.harrow|event:combat.round:end|fact'
        'ion:l1z1x|abilities:harrow||()'
    ): _EMPTY_SEEN,
    (
        'src.core.hooks.factions.l1z1x.i48s_swap|event:faction.ability_us'
        "ed:after|leader:l1z1xagent|||(('ability', 'i48s_swap'),)"
    ): _EMPTY_SEEN,
    (
        'src.core.hooks.factions.letnev.gravleash_again|event:combat.step'
        ":start|effect:breakthroughs:letnevbt:ship|||(('step', 'roll_dice"
        "'),)"
    ): _EMPTY_SEEN,
    (
        'src.core.hooks.factions.mahact.edict_standardize|event:faction.a'
        "bility_used:after|faction:mahact|||(('ability', 'agendas:standar"
        "dization:foreign_fleet_tokens'),)"
    ): _EMPTY_SEEN,
    (
        'src.core.hooks.factions.mentak.sleeper_after_losses|event:combat'
        '.round:end|effect:leaders:mentakhero:sleeper|leaders:mentakhero|'
        '|()'
    ): _EMPTY_SEEN,
    (
        'src.core.hooks.factions.mentak.sleeper_before_round|event:combat'
        '.round:start|effect:leaders:mentakhero:sleeper|leaders:mentakher'
        'o||()'
    ): _EMPTY_SEEN,
    (
        'src.core.hooks.factions.mentak.sleeper_pax_after_losses|event:co'
        'mbat.round:end|effect:leaders:mentakhero:pax_sleeper|leaders:men'
        'takhero|black_spectrum|()'
    ): _EMPTY_SEEN,
    (
        'src.core.hooks.factions.mentak.sleeper_pax_before_round|event:co'
        'mbat.round:start|effect:leaders:mentakhero:pax_sleeper|leaders:m'
        'entakhero|black_spectrum|()'
    ): _EMPTY_SEEN,
    (
        'src.core.hooks.factions.nekro.docks_land|event:faction.ability_u'
        "sed:after|faction:nekro|||(('ability', 'nekro_docks_land'),)"
    ): _EMPTY_SEEN,
    (
        'src.core.hooks.factions.nekro.the_alastor|event:combat:start|uni'
        't:nekro_flagship|units:nekro_flagship||()'
    ): _EMPTY_SEEN,
    (
        'src.core.hooks.factions.saar.deorbit_assign|event:faction.abilit'
        "y_used:after|breakthrough:saarbt|||(('ability', 'deorbit_assign'"
        '),)'
    ): _EMPTY_SEEN,
    (
        'src.core.hooks.factions.saar.deorbit_sustain|event:faction.abili'
        "ty_used:after|breakthrough:saarbt|||(('ability', 'deorbit_sustai"
        "n'),)"
    ): _EMPTY_SEEN,
    (
        'src.core.hooks.factions.saar.scavenger_zeta_after_exploration|ev'
        'ent:planet.explored:after|effect:units:saar_mech:after_explore||'
        '|()'
    ): _EMPTY_SEEN,
    (
        'src.core.hooks.factions.saar.scavenger_zeta|event:planet.control'
        '_gained:after|unit:saar_mech|units:saar_mech||()'
    ): _EMPTY_SEEN,
    (
        'src.core.hooks.factions.sardakk.pax_hero_hits|event:faction.abil'
        'ity_used:after|effect:leaders:sardakkhero:pax|leaders:sardakkher'
        "o|black_spectrum|(('ability', 'shval_pax_hits'),)"
    ): _EMPTY_SEEN,
    (
        'src.core.hooks.factions.sol.claire_gibson_pax_landing|event:tact'
        'ical.ships_moved:after|leader:solcommander|leaders:solcommander|'
        'black_spectrum|()'
    ): _EMPTY_SEEN,
    (
        'src.core.hooks.factions.titans.awaken|event:tactical.system_acti'
        'vated:after|faction:titans|abilities:awaken||()'
    ): _EMPTY_SEEN,
    (
        'src.core.hooks.factions.winnu.reclaimer|event:tactical.action:en'
        'd|unit:winnu_mech|units:winnu_mech|black_spectrum|()'
    ): _EMPTY_SEEN,
    (
        'src.core.hooks.factions.winnu.reclaimer|event:tactical.action:en'
        'd|unit:winnu_mech|units:winnu_mech||()'
    ): _EMPTY_SEEN,
    (
        'src.core.hooks.factions.xxcha.nullification_field|event:tactical'
        '.system_activated:after|technology:nf|technologies:nf||()'
    ): _EMPTY_SEEN,
    (
        'src.core.hooks.factions.yin.impulse_pax_hits|event:faction.abili'
        "ty_used:after|technology:ic|technologies:ic|black_spectrum|(('ab"
        "ility', 'technologies:ic:pax_hits_ability'),)"
    ): _EMPTY_SEEN,
    (
        'src.core.hooks.factions.yin.indoctrination|event:combat:start|fa'
        'ction:yin|abilities:indoctrination||()'
    ): _EMPTY_SEEN,
    (
        'src.core.hooks.firmament_pax._assail_pick|event:faction.ability_'
        'used:after|faction:obsidian|genericcards:assail|black_spectrum|('
        "('ability', 'pax_assail_pick'),)"
    ): _EMPTY_SEEN,
    (
        'src.core.hooks.firmament_pax.seethe_status_pax|event:phase:start'
        "|faction:obsidian|genericcards:seethe|black_spectrum|(('phase', "
        "'status'),)"
    ): _EMPTY_SEEN,
    (
        'src.core.hooks.relics_pax_b.metali_void_shielding_pax|event:unit'
        '.would_be_destroyed:when|relic:metalivoidshielding|relics:metali'
        'voidshielding|black_spectrum|()'
    ): _EMPTY_SEEN,
    (
        'src.core.hooks.relics_pax_b.thalnos_dice|event:combat:start|reli'
        'c:thalnos|relics:thalnos|absol|()'
    ): _EMPTY_SEEN,
    (
        'src.core.hooks.technologies_passive.infantry_ii_place|event:phas'
        "e:start|technology:inf2|technologies:inf2||(('phase', 'action'),"
        ')'
    ): _EMPTY_SEEN,
    (
        'src.core.hooks.technologies_passive.infantry_ii_place|event:phas'
        "e:start|technology:lw2|technologies:lw2||(('phase', 'action'),)"
    ): _EMPTY_SEEN,
    (
        'src.core.hooks.technologies_passive.infantry_ii_place|event:phas'
        "e:start|technology:so2|technologies:so2||(('phase', 'action'),)"
    ): _EMPTY_SEEN,
    (
        'src.core.hooks.technologies_passive.infantry_ii_place|event:turn'
        ':start|technology:inf2|technologies:inf2||()'
    ): _EMPTY_SEEN,
    (
        'src.core.hooks.technologies_passive.infantry_ii_place|event:turn'
        ':start|technology:lw2|technologies:lw2||()'
    ): _EMPTY_SEEN,
    (
        'src.core.hooks.technologies_passive.infantry_ii_place|event:turn'
        ':start|technology:so2|technologies:so2||()'
    ): _EMPTY_SEEN,
    (
        'src.core.hooks.technologies_passive.pax_infantry_ii_place|event:'
        "phase:start|technology:inf2|technologies:inf2|black_spectrum|(('"
        "phase', 'action'),)"
    ): _EMPTY_SEEN,
    (
        'src.core.hooks.technologies_passive.pax_infantry_ii_place|event:'
        "phase:start|technology:lw2|technologies:lw2|black_spectrum|(('ph"
        "ase', 'action'),)"
    ): _EMPTY_SEEN,
    (
        'src.core.hooks.technologies_passive.pax_infantry_ii_place|event:'
        "phase:start|technology:so2|technologies:so2|black_spectrum|(('ph"
        "ase', 'action'),)"
    ): _EMPTY_SEEN,
    (
        'src.core.hooks.technologies_passive.pax_infantry_ii_place|event:'
        'turn:start|technology:cl2|technologies:cl2|black_spectrum|()'
    ): _EMPTY_SEEN,
    (
        'src.core.hooks.technologies_passive.pax_infantry_ii_place|event:'
        'turn:start|technology:inf2|technologies:inf2|black_spectrum|()'
    ): _EMPTY_SEEN,
    (
        'src.core.hooks.technologies_passive.pax_infantry_ii_place|event:'
        'turn:start|technology:lw2|technologies:lw2|black_spectrum|()'
    ): _EMPTY_SEEN,
    (
        'src.core.hooks.technologies_passive.pax_infantry_ii_place|event:'
        'turn:start|technology:so2|technologies:so2|black_spectrum|()'
    ): _EMPTY_SEEN,
    (
        'src.core.hooks.technologies_pax.light_wave_ready|event:tactical.'
        'ships_moved:after|technology:lwd|technologies:lwd|black_spectrum'
        '|()'
    ): _EMPTY_SEEN,
    (
        'src.core.hooks.technologies_pax.x89_pax_prevent|event:unit.would'
        '_be_destroyed:when|technology:x89c4|technologies:x89c4|black_spe'
        'ctrum|()'
    ): _EMPTY_SEEN,
}
EXPECTED_DIFF_EVENT_HOOKS: dict[str, str] = {
    (
        'src.core.hooks.agendas_pax_2.policy_deal|event:faction.ability_u'
        "sed:after|rule:agendas:pax:batch2|||(('ability', 'status:action_"
        "card_deal'),)"
    ): (
        'Minister of Policy (PAX): the owner looks at the top players+1 '
        'action cards and deals them (card text), so the pool follows deck order'
    ),
    (
        'src.core.hooks.factions.yssaril.mageon_pick|event:faction.abilit'
        "y_used:after|faction:yssaril|||(('ability', 'technologies:mi:pic"
        "k'),)"
    ): (
        'Mageon Implants: take 1 action card from another player hand at '
        'resolution, so the form lists that hand'
    ),
    (
        'src.core.hooks.factions.yssaril.spy_net_pick|event:faction.abili'
        "ty_used:after|faction:yssaril|||(('ability', 'promissory_notes:s"
        "pynet:pick'),)"
    ): (
        'Spy Net: look at the target hand and take a card at resolution, '
        'so the form lists that hand'
    ),
    (
        'src.core.hooks.factions.yssaril.so_ata_look|event:faction.abilit'
        "y_used:after|leader:yssarilcommander|||(('ability', 'leaders:yss"
        "arilcommander:look'),)"
    ): (
        "So Ata: \"You may look at that player's action cards, promissory notes, or "
        'secret objectives" (assets/data/leaders/pok.json:882, docs/rules/R62.md:331); '
        'the form shows the chosen hand to the Yssaril only'
    ),
    (
        'src.core.hooks.reactions_misc._lie_in_wait_pick|event:cards.acti'
        "on_played:after|effect:action_cards:lieinwait_pick|||(('card', '"
        "lieinwait_pick'),)"
    ): (
        'Lie in Wait pick (R53 53.6): after Sabotage the player looks at '
        'both hands and takes a card from each; the pick form lists both '
        'hands by the text'
    ),
}

EXPECTED_REACTION_COVERED = frozenset({"sabo1", "sabo2", "sabo3", "sabo4"})

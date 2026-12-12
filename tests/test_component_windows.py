"""Component-window audit: every note/leader/ability/technology/breakthrough/relic once.

The static part mirrors ``tests/test_action_card_windows.py``: every component in the
audited categories with a player-decision channel is classified exactly once per content
set, every measured point has a declared closing rule, pause coverage comes from
``PAUSE_POINTS`` and no excluded component is listed. The API part proves the two
non-trivial classes on a real game: an optional offer blocks the next step (``waits``),
and a promissory-note window has no HOLD step while an action card at the same window
does (``slips`` - ``hold_rewind._cards_at`` covers action cards only).
"""

from __future__ import annotations

import os
import subprocess
import sys
from collections.abc import Iterator
from typing import Any

import pytest

from src.audit import action_card_windows as cards
from src.audit import component_windows as audit
from src.core import agenda_phase, rules_hooks, variants
from src.core.component_loader import excluded_key, load_exclusions
from src.core.game_events import GameEvent, Moment
from src.core.hooks.factions import mahact, winnu
from src.core.hooks.reactions_agenda import agenda_windows
from src.core.reaction_cards import SELF
from src.core.reaction_pause import PAUSE_POINTS
from src.core.registry import StaticDataRegistry
from tests.factions.flow_harness import Flow

Json = dict[str, Any]


@pytest.fixture(autouse=True)
def _rebind_official(registry: StaticDataRegistry) -> Iterator[None]:
    """``analyse`` binds the registry it audits; leave the session fixture bound afterwards."""
    yield
    rules_hooks.bind_registry(registry)


def _rows(target: StaticDataRegistry) -> dict[str, audit.Window]:
    return {row.key: row for row in audit.analyse(target)}


def _row(flow: Flow, player_id: str, note: str) -> Json:
    return flow.notes_playable(player_id)[note]


def _service_state(flow: Flow) -> Any:
    """The live backend state behind a Flow (for probing hook windows directly)."""
    service = flow.client.app.state.ctx.service  # type: ignore[attr-defined]
    return service.current_state().clone()


def _hold(flow: Flow, player_id: str) -> Json:
    body: Json = flow.client.get(
        "/hold/candidates", params={"player_id": player_id}
    ).json()
    return body


# --------------------------------------------------------------------- static contract


@pytest.mark.parametrize("content_set", [variants.OFFICIAL, variants.PAX])
def test_every_component_is_classified_exactly_once(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry, content_set: str
) -> None:
    target = registry if content_set == variants.OFFICIAL else pax_registry
    rows = audit.analyse(target)
    keys = sorted(row.key for row in rows)
    assert keys == sorted(set(keys))
    assert keys == sorted(audit.universe(target))
    assert all(row.klass in audit.CLASSES for row in rows)


@pytest.mark.parametrize("content_set", [variants.OFFICIAL, variants.PAX])
def test_every_measured_point_has_a_closing_rule(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry, content_set: str
) -> None:
    target = registry if content_set == variants.OFFICIAL else pax_registry
    for row in audit.analyse(target):
        for point in row.points:
            assert point in audit.RULES, f"{row.key}: no rule for {point}"


def test_extra_rules_do_not_shadow_the_action_card_table() -> None:
    assert not set(audit.EXTRA_RULES) & set(cards.RULES)
    assert {rule.gate for rule in audit.RULES.values()} <= audit.GATES
    assert {rule.block for rule in audit.RULES.values()} <= audit.BLOCK_KINDS | {None}


def test_unknown_gate_and_missing_rule_are_unreachable() -> None:
    unknown = audit.PointRule("not-a-gate", "x")
    # Probe point is not pause-covered (turn/start waits since T-0398).
    klass, _closes, _block = audit.classify_point(
        ("turn", "end"), unknown, SELF, channel="hand"
    )
    assert klass == audit.UNREACHABLE
    missing, _closes, _block = audit.classify_point(
        ("no.such", "point"), None, SELF, channel="hand"
    )
    assert missing == audit.UNREACHABLE


def test_pause_points_come_from_reaction_pause() -> None:
    expected = {
        (event.value, moment.value)
        for key, covered in PAUSE_POINTS.items()
        for event, moment in (key, *covered)
    }
    assert audit.pause_coverage() == expected
    for point in expected:
        # The phase/start pause is gated in the agenda and strategy phases
        # (T-0307/T-0324 GATED_BY_PHASE); the other pause points hold in every engine window.
        gated = cards.GATED_BY_PHASE.get(point)
        phase: str = next(iter(gated)) if gated else ""
        klass, _closes, _block = audit.classify_point(
            point, audit.RULES.get(point), SELF, phase=phase, channel="hand"
        )
        assert klass == audit.WAITS, point


def test_phase_start_pause_is_agenda_and_strategy() -> None:
    """T-0307/T-0324: both phase starts pause - the agenda reveal and the first pick wait."""
    rule = audit.RULES[("phase", "start")]
    assert audit.classify_point(
        ("phase", "start"), rule, SELF, phase="agenda", channel="hand"
    )[0] == audit.WAITS
    assert audit.classify_point(
        ("phase", "start"), rule, SELF, phase="strategy", channel="hand"
    )[0] == audit.WAITS


def test_block_kinds_are_irreversible_in_hold_rewind() -> None:
    reasons = audit.irreversible_reasons()
    assert set(reasons) == set(audit.BLOCK_KINDS)
    assert all(reason for reason in reasons.values()), reasons
    assert len(set(reasons.values())) == len(reasons)


@pytest.mark.parametrize("content_set", [variants.OFFICIAL, variants.PAX])
def test_no_excluded_component_is_listed(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry, content_set: str
) -> None:
    target = registry if content_set == variants.OFFICIAL else pax_registry
    exclusions = load_exclusions()
    assert exclusions
    rows = _rows(target)
    assert not [key for key in rows if excluded_key(key, exclusions)]
    assert "leaders:naaluagent" not in rows  # the newest Naalu agent is the one in play
    assert "technologies:iihq" not in rows  # replaced by a Thunder's Edge breakthrough


@pytest.mark.parametrize("content_set", [variants.OFFICIAL, variants.PAX])
def test_offer_only_components_are_waits(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry, content_set: str
) -> None:
    target = registry if content_set == variants.OFFICIAL else pax_registry
    rows = list(_rows(target).values())
    offer_only = [row for row in rows if set(row.channels) == {"offer"}]
    assert offer_only
    assert all(row.klass == audit.WAITS for row in offer_only)


@pytest.mark.parametrize("content_set", [variants.OFFICIAL, variants.PAX])
def test_hold_rewind_never_covers_a_component(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry, content_set: str
) -> None:
    target = registry if content_set == variants.OFFICIAL else pax_registry
    assert not [row for row in audit.analyse(target) if row.klass == audit.REWIND]


@pytest.mark.parametrize("content_set", [variants.OFFICIAL, variants.PAX])
def test_declared_points_have_a_rule_and_match_the_hooks_window(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry, content_set: str
) -> None:
    """T-0402: GR/HTP windows the text classifier misses are declared, with a rule each."""
    target = registry if content_set == variants.OFFICIAL else pax_registry
    rows = _rows(target)
    assert audit.DECLARED_POINTS == {
        "technologies:gr": ("agenda.votes_cast", "when"),
        "technologies:htp": ("production.used", "when"),
    }
    for key, point in audit.DECLARED_POINTS.items():
        assert point in audit.RULES, key
        assert rows[key].points == (point,), key
        assert rows[key].klass != audit.UNREACHABLE, key


def test_pax_fires_is_not_a_decision_window(
    pax_registry: StaticDataRegistry,
) -> None:
    """T-0402/T-0280: Fires runs while held (auto/mod), so no hand window to audit."""
    assert "promissory_notes:fires" not in audit.universe(pax_registry)
    assert "promissory_notes:fires" not in _rows(pax_registry)
    reach = audit._reach(pax_registry)  # noqa: SLF001 - the audit's own reach reading
    channels = {item.split("@")[0] for item in reach.channels["promissory_notes:fires"]}
    assert {"auto", "mod"} <= channels
    assert "promissory_notes:fires" in audit._dead_keys(reach)  # noqa: SLF001


def test_scenario_components_have_the_claimed_class(registry: StaticDataRegistry) -> None:
    rows = _rows(registry)
    assert rows["abilities:munitions"].klass == audit.WAITS  # offer
    assert rows["abilities:quash"].klass == audit.WAITS  # protective pause
    assert rows["technologies:it"].klass == audit.WAITS  # window_use(holds=True)
    assert rows["promissory_notes:gift"].klass == audit.WAITS  # phase/end pause
    assert rows["promissory_notes:scepter"].klass == audit.WAITS  # strategy-start pause (T-0324)
    assert rows["promissory_notes:stymie"].klass == audit.WAITS  # ships-moved pause (T-0400)
    # T-0312: "after you commit units" waits for the units-committed pause (54.10).
    assert rows["promissory_notes:ragh"].klass == audit.WAITS
    assert rows["promissory_notes:ragh"].block is None
    assert rows["promissory_notes:malevolency"].klass == audit.WAITS  # tactical-end pause (T-0400)
    assert rows["promissory_notes:ce"].klass == audit.HOLDER_GATED
    assert rows["promissory_notes:<color>_cf"].klass == audit.HOLDER_GATED
    assert rows["leaders:keleresagent"].klass == audit.HOLDER_GATED  # any time
    assert rows["leaders:sardakkcommander"].klass == audit.HOLDER_GATED
    assert rows["leaders:hacancommander"].klass == audit.WAITS  # votes-cast pause (T-0398)
    assert rows["leaders:titansagent"].klass == audit.WAITS  # hits-assigned pause (T-0400)
    assert rows["leaders:nomadagentthundarian"].klass == audit.WAITS  # grouped roll pause
    assert rows["leaders:sardakkhero"].klass == audit.WAITS  # ships-moved pause (T-0400)
    assert rows["technologies:pa"].klass == audit.HOLDER_GATED  # standing phase
    # T-0402: the official HTP text classifies to no window, so its point is declared
    # (production.used/when, the holder's own production order gates it).
    assert rows["technologies:htp"].klass == audit.HOLDER_GATED
    assert rows["technologies:htp"].points == (("production.used", "when"),)
    # T-0402: GR's point is declared (agenda.votes_cast/when); it waits only while a
    # protective pause covers that point (T-0398 owns the agenda-votes pause).
    assert rows["technologies:gr"].points == (("agenda.votes_cast", "when"),)
    gr_expected = (
        audit.WAITS
        if ("agenda.votes_cast", "when") in audit.pause_coverage()
        else audit.SLIPS
    )
    assert rows["technologies:gr"].klass == gr_expected
    if gr_expected == audit.WAITS:
        assert rows["technologies:gr"].closes == "protective pause (54.10)"
    else:
        assert "casts votes" in rows["technologies:gr"].closes


_DETERMINISM_SCRIPT = (
    "from src.audit import component_windows as audit\n"
    "data, coverage = audit._analyse_all()\n"
    "print(audit.render_markdown(data, coverage), end='')\n"
)


def _render_with_hash_seed(seed: str) -> str:
    result = subprocess.run(
        [sys.executable, "-c", _DETERMINISM_SCRIPT],
        capture_output=True,
        text=True,
        env={**os.environ, "PYTHONHASHSEED": seed},
        check=True,
    )
    return result.stdout


def test_report_is_independent_of_hash_seed() -> None:
    """The report order must not depend on set iteration (``PYTHONHASHSEED``)."""
    assert _render_with_hash_seed("0") == _render_with_hash_seed("1")


def test_pax_identical_rows_are_labelled_official_also_in_pax(
    registry: StaticDataRegistry,
) -> None:
    data, coverage = audit._analyse_all()  # noqa: SLF001 - the report's own contract
    pax = data[variants.PAX]
    identical = [row for row in pax if row.same_as_official]
    assert identical
    assert all(audit._row_set(row) == "official (also in PAX)" for row in identical)  # noqa: SLF001
    assert any(not row.same_as_official for row in pax)
    markdown = audit.render_markdown(data, coverage)
    assert "official (also in PAX)" in markdown
    assert "## Slips" in markdown and "## Unreachable" in markdown


# ----------------------------------------------------------------------------- real API games


def test_an_optional_offer_blocks_the_next_step(registry: StaticDataRegistry) -> None:
    """waits (offer): while Munitions Reserves is unanswered the combat cannot roll."""
    with Flow(registry, "letnev") as flow:
        flow.player(lambda p: p.update(trade_goods=4))
        flow.space_combat({"dreadnought": 2}, {"cruiser": 2})
        assert flow.has_offer("Munitions")
        assert flow.battle()["step"] == "TRIGGERS"

        blocked = flow.post("/tactical/battle/roll", ok=False)
        assert blocked.status_code == 422
        assert flow.has_offer("Munitions")  # the offer is still waiting

        flow.decline_all()
        played = flow.post("/tactical/battle/roll")
        assert played.status_code == 200


def test_gr_hook_window_is_the_declared_votes_cast_point(
    registry: StaticDataRegistry,
) -> None:
    """T-0402: GR is usable exactly while the provider's votes_cast/when window is open."""
    with Flow(registry, "mahact") as flow:
        flow.player(lambda p: p["technologies"].append("gr"))
        flow.post("/god-mode/patch", {"custodians_removed": True})
        flow.to_status()
        flow.finish_status()
        service = flow.client.app.state.ctx.service  # type: ignore[attr-defined]
        state = service.current_state().clone()
        assert state.phase.value == "AGENDA"
        state.decks.agenda_deck = ["regulations"]
        state.decks.agenda_deck_seeded = True
        service.replace_state(state, label="test")
        flow.post("/agenda/reveal", {"player_id": state.speaker_id})
        if flow.state()["agenda"]["vote_order"][0] == flow.me:
            flow.post("/agenda/abstain", {"player_id": flow.me})

        assert flow.playable()["gr"]["playable"]
        live = _service_state(flow)
        voter = agenda_phase.current_voter(live)
        assert voter == flow.other
        # The hook's own window check passes now, and the provider's open window for
        # this voter is the declared point.
        assert mahact._gr_window(live, registry, flow.me) is None  # noqa: SLF001
        opened = [
            window for window in agenda_windows(live)
            if (window.event, window.moment)
            == (GameEvent.AGENDA_VOTES_CAST, Moment.WHEN)
        ]
        assert opened and opened[0].ctx["player"] == voter
        assert audit.DECLARED_POINTS["technologies:gr"] == (
            GameEvent.AGENDA_VOTES_CAST.value,
            Moment.WHEN.value,
        )


def test_htp_hook_window_is_the_declared_production_point(
    registry: StaticDataRegistry,
) -> None:
    """T-0402: official HTP is usable exactly while the holder is the producing player."""
    with Flow(registry, "winnu") as flow:
        flow.player(lambda p: p["technologies"].append("htp"))
        position, _ = flow.plain_pair()
        flow.set_tile(position, "27")  # New Albion + Starpoint
        flow.ground(position, "newalbion", flow.me, {"spacedock": 1})
        flow.space(position, flow.me, {"carrier": 1})
        flow.activate(position)
        flow.to_step("PRODUCTION")

        live = _service_state(flow)
        assert winnu._producing(live, flow.me) == flow.me  # noqa: SLF001
        assert audit.DECLARED_POINTS["technologies:htp"] == (
            GameEvent.PRODUCTION_USED.value,
            Moment.WHEN.value,
        )
        played = flow.post("/technology/ability", {
            "actor_id": flow.me, "tech_id": "htp", "params": {"planet": "newalbion"},
        })
        assert played.status_code == 200
        assert "htp" in flow.state()["players"][flow.me]["exhausted_technologies"]


def test_note_window_slips_while_an_action_card_is_rewound(
    registry: StaticDataRegistry,
) -> None:
    """slips (no HOLD): the same window offers the action card to HOLD, never the note."""
    with Flow(registry, "arborec") as flow:
        note = flow.give_note("stymie", flow.other)
        flow.player(
            lambda p: p["private"].__setitem__("action_cards", ["rescue"]), flow.other
        )
        source, target = flow.plain_pair()
        flow.space(source, flow.me, {"cruiser": 1})
        flow.space(target, flow.other, {"destroyer": 1})
        flow.activate(target)
        flow.move(source, target, {"cruiser": 1})

        assert _row(flow, flow.other, note)["playable"] is True
        cards_now = flow.client.get(
            "/action-card/playable", params={"player_id": flow.other}
        ).json()["cards"]
        assert next(row for row in cards_now if row["card_id"] == "rescue")["playable"]

        flow.post("/tactical/step/next")
        assert _row(flow, flow.other, note)["playable"] is False

        body = _hold(flow, flow.other)
        assert body["steps"]
        held = [card["card_id"] for step in body["steps"] for card in step["cards"]]
        assert "rescue" in held  # an action card at the same window IS rewindable
        assert note not in held  # a promissory note never is

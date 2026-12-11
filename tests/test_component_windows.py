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
from src.core import rules_hooks, variants
from src.core.component_loader import excluded_key, load_exclusions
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
    klass, _closes, _block = audit.classify_point(
        ("turn", "start"), unknown, SELF, channel="hand"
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
        # The phase/start pause is agenda-only (T-0307 GATED_BY_PHASE); the other
        # pause points hold in every engine window.
        phase = cards.GATED_BY_PHASE.get(point, "")
        klass, _closes, _block = audit.classify_point(
            point, audit.RULES.get(point), SELF, phase=phase, channel="hand"
        )
        assert klass == audit.WAITS, point


def test_phase_start_pause_is_agenda_only() -> None:
    """T-0307: the strategy-phase start is not paused; only the agenda reveal is."""
    rule = audit.RULES[("phase", "start")]
    assert audit.classify_point(
        ("phase", "start"), rule, SELF, phase="agenda", channel="hand"
    )[0] == audit.WAITS
    assert audit.classify_point(
        ("phase", "start"), rule, SELF, phase="strategy", channel="hand"
    )[0] == audit.SLIPS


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


def test_scenario_components_have_the_claimed_class(registry: StaticDataRegistry) -> None:
    rows = _rows(registry)
    assert rows["abilities:munitions"].klass == audit.WAITS  # offer
    assert rows["abilities:quash"].klass == audit.WAITS  # protective pause
    assert rows["technologies:it"].klass == audit.WAITS  # window_use(holds=True)
    assert rows["promissory_notes:gift"].klass == audit.WAITS  # phase/end pause
    assert rows["promissory_notes:scepter"].klass == audit.SLIPS  # strategy start, no pause
    assert rows["promissory_notes:stymie"].klass == audit.SLIPS  # no HOLD net
    # T-0312: "after you commit units" waits for the units-committed pause (54.10).
    assert rows["promissory_notes:ragh"].klass == audit.WAITS
    assert rows["promissory_notes:ragh"].block is None
    assert rows["promissory_notes:malevolency"].klass == audit.HOLDER_GATED
    assert rows["promissory_notes:ce"].klass == audit.HOLDER_GATED
    assert rows["promissory_notes:<color>_cf"].klass == audit.HOLDER_GATED
    assert rows["leaders:keleresagent"].klass == audit.HOLDER_GATED  # any time
    assert rows["leaders:sardakkcommander"].klass == audit.HOLDER_GATED
    assert rows["leaders:hacancommander"].klass == audit.SLIPS
    assert rows["leaders:titansagent"].klass == audit.SLIPS
    assert rows["technologies:pa"].klass == audit.HOLDER_GATED  # standing phase
    assert rows["technologies:htp"].klass == audit.UNREACHABLE  # no classified window
    assert rows["technologies:gr"].klass == audit.UNREACHABLE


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

"""Compliance sweep (T-0254, T-0261): every component once, buckets are not vacuous, guards match.

The report itself is generated (``uv run python -m src.audit.compliance_sweep --write``); these
tests keep the sweep honest: it sees every catalog component exactly once, only the components a
faction or a deck uses can be broken, the guard readers are the guards' own, a ruling status is
not a test, and the markdown puts the guard state at the top.
"""

from __future__ import annotations

import io
import sys
from collections.abc import Mapping
from pathlib import Path
from typing import cast, get_args

import pytest

from src.audit import compliance_sweep as sweep_module
from src.audit import text_pins, timing_reach
from src.audit.text_pins import PinKind
from src.core import rules_hooks, variants
from src.core.components import ComponentCategory
from src.core.registry import StaticDataRegistry

_PIN_UNVERIFIED = cast(PinKind, get_args(PinKind)[0])
_PIN_TEXT_CHANGED = cast(PinKind, get_args(PinKind)[1])

Sweeps = Mapping[str, tuple[StaticDataRegistry, sweep_module.Sweep]]

EXPECTED_CATEGORIES = {
    "abilities",
    "action_cards",
    "agendas",
    "attachments",
    "border_anomalies",
    "breakthroughs",
    "explores",
    "genericcards",
    "leaders",
    "planets",
    "promissory_notes",
    "public_objectives",
    "relics",
    "secret_objectives",
    "technologies",
    "units",
}
# ``galactic_events`` may be excluded from the catalog by ``assets/excluded_components.json``
# (T-0260): the sweep lists it only when the catalog still has the entries.
EXCLUDED_CATEGORY = "galactic_events"
STRUCTURAL_CATEGORIES = (ComponentCategory.TOKEN, ComponentCategory.DECK)
# T-0451: objectives are implemented inline and evaluated automatically (no engine key, no
# window channel), so the ok/untested invariants below exempt them from the effect/channel
# requirements - their tested-ness still comes only from a flow scenario or a ruling test.
OBJECTIVE_CATEGORIES = {"public_objectives", "secret_objectives"}


@pytest.fixture(scope="module")
def sweeps() -> dict[str, tuple[StaticDataRegistry, sweep_module.Sweep]]:
    """Both content sets, collected once (the registry build is the slow part)."""
    built: dict[str, tuple[StaticDataRegistry, sweep_module.Sweep]] = {}
    for content_set in variants.CONTENT_SETS:
        registry = StaticDataRegistry(content_set=content_set)
        built[content_set] = (registry, sweep_module.collect(registry))
    return built


def _row(sweep: sweep_module.Sweep, key: str) -> sweep_module.Row:
    return next(row for row in sweep.rows if row.key == key)


# ------------------------------------------------------------------ every component, exactly once


@pytest.mark.parametrize("content_set", variants.CONTENT_SETS)
def test_every_catalog_component_appears_exactly_once(
    sweeps: Sweeps, content_set: str
) -> None:
    """The sweep is the catalog plus the engine tables, with no duplicate and no invented row."""
    registry, sweep = sweeps[content_set]
    keys = [row.key for row in sweep.rows]
    assert len(keys) == len(set(keys))
    assert {row.category for row in sweep.rows} <= EXPECTED_CATEGORIES | {EXCLUDED_CATEGORY}
    for category in ComponentCategory:
        listed = {row.component_id for row in sweep.rows if row.category == category.value}
        catalog = set(registry.catalog.all(category))
        if category.value in EXPECTED_CATEGORIES | {EXCLUDED_CATEGORY}:
            assert catalog <= listed, f"{category.value}: {sorted(catalog - listed)}"
        elif category in STRUCTURAL_CATEGORIES:
            assert not listed, category.value
    all_keys = set(keys)
    replaced = {
        leader.replaces_id for leader in registry.leaders.values() if leader.replaces_id
    }
    for leader_id in registry.leaders:
        if leader_id not in replaced:
            assert f"leaders:{leader_id}" in all_keys
    for table, prefix in (
        (registry.technologies, "technologies"),
        (registry.abilities, "abilities"),
        (registry.breakthroughs, "breakthroughs"),
    ):
        for component_id in table:
            assert f"{prefix}:{component_id}" in all_keys
    for unit_id, unit in registry.units.items():
        if unit.faction and unit.ability:
            assert f"units:{unit_id}" in all_keys
    for planet_id, planet in registry.planets.items():
        if planet.legendary_ability_name:
            assert f"planets:{planet_id}" in all_keys


# ------------------------------------------------------------------------- severity is not vacuous


@pytest.mark.parametrize("content_set", variants.CONTENT_SETS)
def test_broken_rows_are_specific(sweeps: Sweeps, content_set: str) -> None:
    """Every broken row is broken for one of the three documented reasons, on every row."""
    registry, sweep = sweeps[content_set]
    universe = sweep_module.reachable_universe(registry)
    for row in sweep.of(sweep_module.BROKEN):
        assert row.reason
        # no engine code, or a dead window, or an effect with no channel at all
        assert (not row.effect) or row.dead or (not row.channels), row.key
        # T-0261: only a component a faction or a deck uses can be broken
        assert row.key in universe, row.key


def test_pax_shapes_the_static_window_analysis_could_not_see_are_ok(sweeps: Sweeps) -> None:
    """T-0280: a PAX window use and two notes without a hand play still reach the player.

    Ggrocuto Rinn's PAX text starts with "At any time:" - a ``window_use`` registered for the
    version in play, which ``timing_reach`` did not list as a channel. Fires of the Gashlai runs
    while the holder keeps the note and Gift of Prescience is placed faceup in the play area on
    receipt (``docs/rules_pax/C_promissory_notes.md``), so neither is played from the hand. All
    three were reported broken; the sweep now reads the engine's own gate instead of the official
    registration tables.
    """
    registry, sweep = sweeps[variants.PAX]
    faction_keys = _faction_keys(registry)
    expected = {
        "leaders:xxchaagent": ("now",),  # "At any time: You may exhaust this card…"
        "promissory_notes:fires": ("auto", "mod"),  # free-ignore hook + return on research
        "promissory_notes:gift": ("auto",),  # placed in play on receipt, phase-end hooks
    }
    for key, channels in expected.items():
        row = _row(sweep, key)
        assert row.key in faction_keys, key
        assert set(channels) <= set(row.channels), (key, row.channels)
        assert row.effect and not row.dead, (key, row.reason)
        assert row.severity != sweep_module.BROKEN, (key, row.reason)
        assert key not in sweep.dead_effects, key
        assert not any(entry.partition(" @ ")[0] == key for entry in sweep.dead_hand), key
    # The PAX content set has no component left that the sweep calls broken (the ticket's
    # goal). The last Discordant Stars legendary planets (R67 67.15), admitted by T-0550,
    # landed with T-0551 (Silence, Echo, Domna) and T-0552 (Tarrock, Prism) - the temporary
    # exemption is gone, so any broken row fails here.
    broken = {row.key for row in sweep.of(sweep_module.BROKEN)}
    assert not broken, broken


@pytest.mark.parametrize("content_set", variants.CONTENT_SETS)
def test_no_row_is_untested(sweeps: Sweeps, content_set: str) -> None:
    """No component in either set is left untested (gate row B, T-0503).

    Officially the condition tests credit the last 20 objectives; in PAX the
    ten different-text objectives keep their own rulings credit (attempt 2
    removes only the archetype credit), so neither set has an untested row.
    """
    _, sweep = sweeps[content_set]
    untested = sweep.of(sweep_module.UNTESTED)
    assert not untested, [row.key for row in untested]


@pytest.mark.parametrize("content_set", variants.CONTENT_SETS)
def test_ok_rows_have_a_test(sweeps: Sweeps, content_set: str) -> None:
    _, sweep = sweeps[content_set]
    ok = sweep.of(sweep_module.OK)
    assert ok
    for row in ok:
        if row.category not in OBJECTIVE_CATEGORIES:
            assert row.effect and row.channels, row.key
        assert row.flow or row.rulings_tested or row.archetype_tested, row.key


def test_a_fully_covered_component_is_ok(sweeps: Sweeps) -> None:
    """The Cavalry: effect, player inputs, a hand window and a flow scenario (Step 2)."""
    _, sweep = sweeps[variants.OFFICIAL]
    row = _row(sweep, "promissory_notes:cavalry")
    assert row.effect and row.inputs
    assert "hand" in row.channels, row.channels
    assert row.flow
    assert row.severity == sweep_module.OK, row.reason


@pytest.mark.parametrize("content_set", variants.CONTENT_SETS)
def test_severity_counts_add_up(sweeps: Sweeps, content_set: str) -> None:
    _, sweep = sweeps[content_set]
    counted = sum(sweep.severity[severity] for severity in sweep_module.SEVERITIES)
    assert counted == sweep.total == len(sweep.rows)
    per_category = sum(sum(counts.values()) for counts in sweep.by_category.values())
    assert per_category == sweep.total


# ------------------------------------------------------------------------ the review buckets


@pytest.mark.parametrize("content_set", variants.CONTENT_SETS)
def test_unit_ability_through_its_tech_key_is_not_broken(
    sweeps: Sweeps, content_set: str
) -> None:
    """A unit ability registered under the upgrade technology key is listed, never broken."""
    _, sweep = sweeps[content_set]
    keys = (
        "units:cabal_spacedock2",
        "units:saar_spacedock2",
        "units:titans_pds2",
        "units:ralnel_destroyer2",
        "units:bastion_spacedock2",
        "units:sol_infantry2",
        "units:arborec_infantry2",
        "units:sol_carrier2",  # the asset carries its ability text only in PAX
    )
    checked = 0
    for key in keys:
        row = next((row for row in sweep.rows if row.key == key), None)
        if row is None:
            continue
        checked += 1
        assert row.severity == sweep_module.VIA_UNIT, (key, row.severity, row.reason)
    assert checked >= 7


def test_review_buckets_are_listed(sweeps: Sweeps) -> None:
    """The false `broken` rows of the review land in their own, listed buckets."""
    _, sweep = sweeps[variants.OFFICIAL]
    assert _row(sweep, "technologies:ff2").severity == sweep_module.INLINE
    # T-0451: objectives leave the inline bucket - expand_borders is named by a ruling test.
    assert _row(sweep, "public_objectives:expand_borders").severity == sweep_module.OK
    assert _row(sweep, "units:cabal_spacedock2").severity == sweep_module.VIA_UNIT
    assert _row(sweep, "genericcards:mutated_assail").severity == sweep_module.NO_EFFECT
    assert _row(sweep, "agendas:core_mining").severity == sweep_module.OFF_DECK
    assert _row(sweep, "attachments:biotic").severity == sweep_module.NO_TEXT


def test_agenda_text_keeps_the_target_clause(sweeps: Sweeps) -> None:
    """Covert Legislation carries its whole text in the asset's `target`, not `text1`."""
    _, sweep = sweeps[variants.OFFICIAL]
    row = _row(sweep, "agendas:covert")
    assert "speaker draws the next card" in row.body
    assert row.severity != sweep_module.NO_TEXT


def test_a_component_action_is_a_channel(sweeps: Sweeps) -> None:
    """An ACTION component reaches the player through the core dispatch, not the card text."""
    _, sweep = sweeps[variants.OFFICIAL]
    for key in (
        "action_cards:cripple",
        "technologies:sr",
        "abilities:star_forge",
        "relics:titanprototype",
    ):
        row = _row(sweep, key)
        assert "action" in row.channels, (key, row.channels)
        assert row.severity != sweep_module.BROKEN, (key, row.reason)


def test_an_effect_without_a_channel_is_broken() -> None:
    """The classifier's own rule: implemented, but the player has no way to reach it."""
    component = sweep_module._Component(
        "abilities:audit_probe", ComponentCategory.ABILITY, "audit_probe", "Probe", "audit", "Text"
    )
    severity, reason = sweep_module._classify(
        component=component,
        category=ComponentCategory.ABILITY,
        implemented=True,
        inline=False,
        via_unit=None,
        dead=None,
        channels=(),
        tested=True,
        agenda_deck=frozenset(),
    )
    assert severity == sweep_module.BROKEN
    assert "no channel" in reason


def test_a_dead_window_is_broken() -> None:
    """The dead-window branch of the classifier: a channel does not excuse a dead hand window."""
    component = sweep_module._Component(
        "action_cards:audit_probe",
        ComponentCategory.ACTION_CARD,
        "audit_probe",
        "Probe",
        "audit",
        "When you do a thing: do the thing.",
    )
    severity, reason = sweep_module._classify(
        component=component,
        category=ComponentCategory.ACTION_CARD,
        implemented=True,
        inline=False,
        via_unit=None,
        dead="hand window never opened",
        channels=("mod",),
        tested=True,
        agenda_deck=frozenset(),
    )
    assert severity == sweep_module.BROKEN, "a mod@ channel alone must not excuse a dead window"
    assert reason == "hand window never opened"


def test_only_a_held_or_placed_note_excuses_a_dead_hand_window() -> None:
    """``_apply_reach`` is narrow (T-0280): ``mod@`` on a non-note stays dead, and a note without
    its own held/placed mechanism stays dead too."""
    registry = StaticDataRegistry()
    reach = timing_reach.Reach()
    reach.channels["action_cards:audit_probe"].append("mod@audit.point")
    reach.dead_hand.append("action_cards:audit_probe @ ('turn', 'end')")
    reach.channels["promissory_notes:audit_probe"].append("mod@audit.point")
    reach.dead_hand.append("promissory_notes:audit_probe @ ('turn', 'end')")
    sweep_module._apply_reach(registry, reach)
    assert "action_cards:audit_probe @ ('turn', 'end')" in reach.dead_hand
    assert "promissory_notes:audit_probe @ ('turn', 'end')" in reach.dead_hand


def test_a_pax_note_without_a_hand_play_is_excused(sweeps: Sweeps) -> None:
    """The positive side of the same predicate: the PAX Gift/Fires dead windows are dropped."""
    registry, _ = sweeps[variants.PAX]
    reach = timing_reach.Reach()
    for key in ("promissory_notes:fires", "promissory_notes:gift"):
        reach.channels[key].extend(("auto@phase/end", "hand@turn/end"))
        reach.dead_hand.append(f"{key} @ ('turn', 'end')")
    sweep_module._apply_reach(registry, reach)
    assert reach.dead_hand == []


# ------------------------------------------------------------- reachable universe (T-0261)


def _faction_keys(registry: StaticDataRegistry) -> frozenset[str]:
    """Every component key a faction list of the registry names (all variants)."""
    keys: set[str] = set()
    for faction_id, faction in registry.factions.items():
        keys.update(f"units:{item}" for item in faction.units)
        keys.update(
            f"technologies:{item}"
            for item in (
                *faction.faction_tech,
                *faction.starting_tech,
                *faction.starting_tech_options,
            )
        )
        keys.update(f"leaders:{item}" for item in faction.leaders)
        keys.update(f"promissory_notes:{item}" for item in faction.promissory_notes)
        keys.update(f"abilities:{item}" for item in faction.abilities)
        breakthrough = registry.breakthrough_for_faction(faction_id)
        if breakthrough is not None:
            keys.add(f"breakthroughs:{breakthrough.id}")
    return frozenset(keys)


@pytest.mark.parametrize("content_set", variants.CONTENT_SETS)
def test_reachable_universe_has_the_documented_edges(
    sweeps: Sweeps, content_set: str
) -> None:
    """Faction lists, deck cards, unit upgrades, placed attachments and legendary planets."""
    registry, _ = sweeps[content_set]
    universe = sweep_module.reachable_universe(registry)
    assert _faction_keys(registry) <= universe
    # a faction unit card behind its upgrade technology (lw2 is in the technology deck)
    assert "units:arborec_infantry2" in universe
    # an attachment exists only when an exploration card places it
    assert "attachments:biotic" in universe
    # a legendary planet is a rule component
    assert "planets:hopesend" in universe
    # old action-card duplicates are not in the deck
    assert "action_cards:veto" in universe
    assert "action_cards:veto3" not in universe
    assert "units:mentak_cruiser3" not in universe


@pytest.mark.parametrize("content_set", variants.CONTENT_SETS)
def test_only_the_universe_has_severity_buckets(
    sweeps: Sweeps, content_set: str
) -> None:
    """Every row is either used (any bucket but not-used/token-of) or listed separately."""
    registry, sweep = sweeps[content_set]
    universe = sweep_module.reachable_universe(registry)
    superseded = rules_hooks.superseded_components()
    for row in sweep.rows:
        if row.key in universe and row.key not in superseded:
            assert row.severity not in (sweep_module.UNUSED, sweep_module.TOKEN_OF), row.key
        elif row.key in superseded:
            # T-0451: superseded even when a deck lists it (md_c1 / x89 stay in the universe).
            assert row.severity == sweep_module.UNUSED, row.key
        else:
            assert row.severity in (sweep_module.UNUSED, sweep_module.TOKEN_OF), row.key
    assert sweep.severity[sweep_module.UNUSED]
    assert sweep.severity[sweep_module.TOKEN_OF]
    assert sweep.reachable == sum(1 for row in sweep.rows if row.key in universe)


@pytest.mark.parametrize("content_set", variants.CONTENT_SETS)
def test_review_examples_are_not_broken(sweeps: Sweeps, content_set: str) -> None:
    """The 2026-12-09 review list: old versions, another mode, a token - never broken.

    T-0260 removes the old versions from the catalog; a key it excluded is skipped here and
    the remaining ones still prove the reachability rule.
    """
    _, sweep = sweeps[content_set]
    keys = (
        "units:naalu_mech",
        "units:naalu_mech_omega",
        "leaders:naaluagent",
        "leaders:orlandohero",
        "technologies:nekroc4r",
        "technologies:nekroc4y",
        "promissory_notes:rider",
        "border_anomalies:void_tether",
    )
    present = [row for row in sweep.rows if row.key in keys]
    assert present
    for row in present:
        assert row.severity != sweep_module.BROKEN, (row.key, row.reason)
        assert row.severity in (sweep_module.UNUSED, sweep_module.TOKEN_OF), row.key


def test_unused_entries_carry_a_reason_from_the_data(sweeps: Sweeps) -> None:
    """A replacement names the used entry; a token names its component; nothing is guessed."""
    registry, sweep = sweeps[variants.OFFICIAL]
    expected = {
        # old Naalu mech, replaced by the Thunder's Edge entry
        "units:naalu_mech": {"units:naalu_mech_te"},
        "units:naalu_mech_omega": {"units:naalu_mech_te"},
        # old Bastion hero, replaced by the faction's hero
        "leaders:orlandohero": {"leaders:bastionhero"},
        # generic Keleres notes, the three variants replace them
        "promissory_notes:rider": {
            "promissory_notes:riderm",
            "promissory_notes:riderx",
            "promissory_notes:ridera",
        },
        # the reviewed token is the Empyrean breakthrough's marker
        "border_anomalies:void_tether": {"breakthroughs:empyreanbt"},
        # data duplicates that stay in the official catalog
        "action_cards:veto3": {"action_cards:veto"},
        "attachments:bioticstat": {"attachments:biotic"},
        "units:absol_naaz_mech_space": {"units:naaz_mech_space"},
    }
    checked = 0
    for key, owners in expected.items():
        row = next((row for row in sweep.rows if row.key == key), None)
        if row is None:
            continue  # excluded from the catalog (T-0260)
        checked += 1
        assert row.severity in (sweep_module.UNUSED, sweep_module.TOKEN_OF), (key, row.severity)
        owner = row.duplicate_of or next(
            (
                candidate
                for candidate in owners
                if f"`{candidate}`" in row.reason
            ),
            None,
        )
        assert owner in owners, (key, owner, row.reason)
    assert checked >= 4


def test_token_link_is_derived_from_the_name(sweeps: Sweeps) -> None:
    """A board object with the name of a used component is its token, with no id pair."""
    registry, _ = sweeps[variants.OFFICIAL]
    token = sweep_module._Component(
        "attachments:audit_probe_token",
        ComponentCategory.ATTACHMENT,
        "audit_probe_token",
        "Probe Relay",
        "audit",
        "",
    )
    used = sweep_module._Component(
        "breakthroughs:audit_probe",
        ComponentCategory.BREAKTHROUGH,
        "audit_probe",
        "Probe Relay",
        "audit",
        "Text",
    )
    unused = sweep_module._unused_reason(registry, token, (used,))
    assert unused.severity == sweep_module.TOKEN_OF
    assert unused.duplicate_of == "breakthroughs:audit_probe"


def test_token_duplicate_is_reported_under_its_component(sweeps: Sweeps) -> None:
    """`void_tether` is the `empyreanbt` breakthrough's marker, listed under it."""
    _, sweep = sweeps[variants.OFFICIAL]
    row = _row(sweep, "border_anomalies:void_tether")
    assert row.severity == sweep_module.TOKEN_OF
    assert row.duplicate_of == "breakthroughs:empyreanbt"
    assert "breakthroughs:empyreanbt" in row.reason
    guards = (sweep_module.GuardResult("tests/test_timing_reach.py", "pass", "10 passed"),)
    text = sweep_module.render_markdown(sweep, guards)
    assert "### `breakthroughs:empyreanbt` (1)" in text


# ------------------------------------------------------------------- the guard inputs are real


def test_ruling_marks_are_the_guards_own() -> None:
    """The sweep must see exactly the IDs the ruling guard sees (f-string decorators included)."""
    from tests.test_ruling_coverage import marked_ids

    expected = frozenset(marked_ids())
    assert sweep_module.ruling_marks() == expected
    assert len(expected) >= 4000


def test_rows_carry_pin_state_from_text_pins(sweeps: Sweeps) -> None:
    """T-0828: every sweep row carries the ``text_pins.check`` state for its own key."""
    pins = text_pins.load_pins()
    for content_set in variants.CONTENT_SETS:
        registry, sweep = sweeps[content_set]
        issues = text_pins.check(registry, pins)
        expected = {
            issue.key: issue.kind for issue in issues if issue.kind != "stale_pin"
        }
        expected_stale = tuple(sorted(issue.key for issue in issues if issue.kind == "stale_pin"))
        assert sweep.stale_pins == expected_stale
        for row in sweep.rows:
            assert row.pin_state == expected.get(row.key, sweep_module.PIN_OK), row.key
        if content_set == variants.PAX:
            unverified = {
                row.key
                for row in sweep.rows
                if row.pin_state == _PIN_UNVERIFIED
            }
            assert unverified
            assert all(expected[key] == _PIN_UNVERIFIED for key in unverified)


def test_pin_issue_is_a_separate_column_and_keeps_severities(
    sweeps: Sweeps, monkeypatch: pytest.MonkeyPatch
) -> None:
    """T-0828: an unverified / text_changed pin surfaces on its row without moving severity."""
    registry, base = sweeps[variants.OFFICIAL]
    issues = [
        text_pins.PinIssue(
            "action_cards:blitz", _PIN_TEXT_CHANGED, "pinned != current"
        ),
        text_pins.PinIssue("promissory_notes:cavalry", _PIN_UNVERIFIED, "no pin"),
    ]
    monkeypatch.setattr(text_pins, "check", lambda _registry, _pins: issues)
    sweep = sweep_module.collect(registry)
    assert _row(sweep, "action_cards:blitz").pin_state == _PIN_TEXT_CHANGED
    assert _row(sweep, "promissory_notes:cavalry").pin_state == _PIN_UNVERIFIED
    assert _row(sweep, "agendas:covert").pin_state == sweep_module.PIN_OK
    assert sweep.severity == base.severity
    assert len(sweep.of(sweep_module.BROKEN)) == len(base.of(sweep_module.BROKEN))
    assert len(sweep.of(sweep_module.UNTESTED)) == len(base.of(sweep_module.UNTESTED))


def test_stale_pin_key_is_carried_on_the_sweep(
    sweeps: Sweeps, monkeypatch: pytest.MonkeyPatch
) -> None:
    """T-0828: a pinned key the catalog no longer has is kept in ``Sweep.stale_pins``."""
    registry, base = sweeps[variants.OFFICIAL]
    pins = text_pins.load_pins()
    pins["official"] = {
        **pins["official"],
        "action_cards:audit_orphan": {
            "hash": "0" * 64,
            "verified": "2026-12-20",
            "by": "baseline",
        },
    }
    monkeypatch.setattr(text_pins, "load_pins", lambda _path: pins)
    sweep = sweep_module.collect(registry)
    assert sweep.stale_pins == ("action_cards:audit_orphan",)
    assert _row(sweep, "action_cards:blitz").pin_state == sweep_module.PIN_OK
    assert sweep.severity == base.severity


@pytest.mark.parametrize("contents", [None, "{not json"])
def test_missing_or_corrupt_pins_file_reads_as_unverified(
    sweeps: Sweeps,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    contents: str | None,
) -> None:
    """T-0828: no pins file or an unreadable one never aborts the sweep - all unverified."""
    registry, base = sweeps[variants.OFFICIAL]
    path = tmp_path / "text_pins.json"
    if contents is not None:
        path.write_text(contents, encoding="utf-8")
    monkeypatch.setattr(text_pins, "PINS_PATH", path)
    sweep = sweep_module.collect(registry)
    assert _row(sweep, "action_cards:blitz").pin_state == _PIN_UNVERIFIED
    assert _row(sweep, "agendas:covert").pin_state == _PIN_UNVERIFIED
    assert sweep.severity == base.severity


def test_flow_scenarios_are_the_guards_own() -> None:
    from tests.factions.test_flow_coverage import scenario_covers as guard_scenarios

    expected = {
        content_set: frozenset(keys) for content_set, keys in guard_scenarios().items()
    }
    assert sweep_module.scenario_covers() == expected
    assert "promissory_notes:cavalry" in expected[variants.OFFICIAL]
    # T-0452: a PAX scenario's key lands (stripped) in the PAX set, not the official one.
    assert "action_cards:dh2" in expected[variants.PAX]
    assert "action_cards:dh2" not in expected[variants.OFFICIAL]


# ------------------------------------------- flow coverage per content set (T-0452)


def test_pax_changed_component_covered_only_by_an_official_scenario_has_no_pax_flow_credit(
    sweeps: Sweeps,
) -> None:
    """Direct Hit `dh1`: the official scenario exists, but the PAX text differs and the PAX copies
    (`dh2`-`dh4`) carry their own `pax:` scenarios - so the official scenario gives `dh1` no flow
    credit in PAX (T-0452). Its PAX row is `ok` through its `@pax_ruling` tests (T-0453)."""
    _, official_sweep = sweeps[variants.OFFICIAL]
    _, pax_sweep = sweeps[variants.PAX]
    official_row = _row(official_sweep, "action_cards:dh1")
    pax_row = _row(pax_sweep, "action_cards:dh1")
    assert official_row.body.strip() != pax_row.body.strip()
    assert "action_cards:dh1" in sweep_module.scenario_covers()[variants.OFFICIAL]
    assert "action_cards:dh1" not in sweep_module.scenario_covers()[variants.PAX]
    assert official_row.flow and official_row.severity == sweep_module.OK
    assert not pax_row.flow and not pax_row.archetype_tested
    assert pax_row.rulings_tested
    assert pax_row.severity == sweep_module.OK, pax_row.reason


def test_pax_changed_component_with_a_pax_key_is_ok_in_pax(sweeps: Sweeps) -> None:
    """Direct Hit `dh2` exists only in the PAX set; its `pax:` scenario credits it there."""
    _, pax_sweep = sweeps[variants.PAX]
    row = _row(pax_sweep, "action_cards:dh2")
    assert "action_cards:dh2" in sweep_module.scenario_covers()[variants.PAX]
    assert row.flow
    assert row.severity == sweep_module.OK, row.reason


def test_identical_text_component_covered_by_an_official_key_is_ok_in_both_sets(
    sweeps: Sweeps,
) -> None:
    """Mentak Ambush: identical text in both sets and only an official ``@covers`` key, so the
    PAX set inherits the credit (T-0452 same-text rule)."""
    assert "abilities:ambush" in sweep_module.scenario_covers()[variants.OFFICIAL]
    assert "abilities:ambush" not in sweep_module.scenario_covers()[variants.PAX]
    for content_set in variants.CONTENT_SETS:
        _, sweep = sweeps[content_set]
        row = _row(sweep, "abilities:ambush")
        assert row.flow, content_set
        assert row.severity == sweep_module.OK, (content_set, row.reason)
    official_body = _row(sweeps[variants.OFFICIAL][1], "abilities:ambush").body
    pax_body = _row(sweeps[variants.PAX][1], "abilities:ambush").body
    assert official_body.strip() == pax_body.strip()


def test_flow_credit_rule_per_content_set() -> None:
    """The pure rule behind the sweep rows (T-0452): official keys never credit a changed PAX
    component, `pax:` keys never credit the official set, identical text inherits."""
    official_only = frozenset({"abilities:x"})
    pax_only = frozenset({"abilities:y"})
    assert sweep_module._flow_credited(
        "abilities:x", content_set=variants.OFFICIAL, official_covers=official_only,
        pax_covers=pax_only, same_text_as_official=False,
    )
    assert not sweep_module._flow_credited(
        "abilities:y", content_set=variants.OFFICIAL, official_covers=official_only,
        pax_covers=pax_only, same_text_as_official=True,
    )
    assert not sweep_module._flow_credited(
        "abilities:x", content_set=variants.PAX, official_covers=official_only,
        pax_covers=pax_only, same_text_as_official=False,
    )
    assert sweep_module._flow_credited(
        "abilities:x", content_set=variants.PAX, official_covers=official_only,
        pax_covers=pax_only, same_text_as_official=True,
    )
    assert sweep_module._flow_credited(
        "abilities:y", content_set=variants.PAX, official_covers=official_only,
        pax_covers=pax_only, same_text_as_official=False,
    )


# ------------------------------------------- PAX ruling tests per content set (T-0453)


def test_pax_ruling_marks_are_the_guards_own() -> None:
    """The sweep must see exactly the IDs the PAX ruling guard sees."""
    from tests.test_pax_ruling_coverage import marked_ids

    expected = frozenset(marked_ids())
    assert sweep_module.pax_ruling_marks() == expected
    assert len(expected) >= 1000


def test_pax_ruling_point_credits_only_its_own_component(sweeps: Sweeps) -> None:
    """`C_exploration_cards/abandoned-warehouses/1` names `bsp_abandoned_warehouses1`, so it
    credits `explores:aw1` - and no other copy - in the PAX set (T-0453)."""
    registry, pax_sweep = sweeps[variants.PAX]
    known = frozenset(row.key for row in pax_sweep.rows)
    prefixes = sweep_module._pax_ruling_prefixes(registry, known)
    point = "C_exploration_cards/abandoned-warehouses/1"
    assert point in prefixes["explores:aw1"]
    for cid in ("aw2", "aw3", "aw4"):
        assert point not in prefixes.get(f"explores:{cid}", frozenset()), cid
    row = _row(pax_sweep, "explores:aw1")
    assert row.rulings_tested
    assert row.severity == sweep_module.OK, (row.key, row.severity, row.reason)


def test_pax_ruling_mark_gives_no_credit_in_the_official_set(sweeps: Sweeps) -> None:
    """Overrule's PAX points are cited by `@pax_ruling` tests (`bsp_overrule`): credited in
    PAX, while the official row keeps `rulings_tested` False - the PAX mark must not leak
    into the official set (its ids reuse the tirules id shape) (T-0453)."""
    _, official_sweep = sweeps[variants.OFFICIAL]
    _, pax_sweep = sweeps[variants.PAX]
    pax_row = _row(pax_sweep, "action_cards:overrule")
    official_row = _row(official_sweep, "action_cards:overrule")
    assert pax_row.rulings_tested
    assert pax_row.severity == sweep_module.OK, (pax_row.key, pax_row.severity, pax_row.reason)
    assert not official_row.rulings_tested


def test_a_pax_status_alone_gives_no_pax_ruling_credit(sweeps: Sweeps) -> None:
    """A `covered-by-flow` status is not a test: the point below is named by no
    `@pax_ruling` test, so it contributes no PAX ruling credit to any component -
    in particular not to the Sardakk commander its partner `card` token names (T-0453)."""
    from tests.test_pax_ruling_coverage import statuses

    point = "C_technology/valkyrie-particle-weave/2"
    assert statuses()[point]["status"] == "covered-by-flow"
    assert point not in sweep_module.pax_ruling_marks()
    registry, _ = sweeps[variants.PAX]
    known = frozenset(row.key for row in sweeps[variants.PAX][1].rows)
    prefixes = sweep_module._pax_ruling_prefixes(registry, known)
    assert point not in prefixes.get("leaders:sardakkcommander", frozenset())
    assert all(point not in ids for ids in prefixes.values())


def test_a_ruling_status_is_not_a_test(sweeps: Sweeps) -> None:
    """`na` / `gap` / `requires` suppresses the guard, but never makes a component ok.

    T-0451: x89 / md_c1 are errata-superseded (see ``test_superseded_technologies_are_not_used``),
    so their status-bearing rows are ``not-used`` rather than ``untested`` - still never ``ok``.
    """
    _, sweep = sweeps[variants.OFFICIAL]
    assert sweep_module.ruling_statuses()
    for key in ("technologies:x89", "technologies:md_c1"):
        row = _row(sweep, key)
        assert not row.rulings_tested, key
        assert row.severity == sweep_module.UNUSED, (key, row.severity)
        assert "superseded by" in row.reason, (key, row.reason)


# ------------------------------------------- superseded technologies and objectives (T-0451)


@pytest.mark.parametrize("content_set", variants.CONTENT_SETS)
def test_superseded_technologies_are_not_used(sweeps: Sweeps, content_set: str) -> None:
    """md_c1 / x89 are errata-superseded: ``not-used`` with the winning version as the reason,
    even though the old ``techs_pok`` deck still lists them."""
    _, sweep = sweeps[content_set]
    for key, winner in (
        ("technologies:md_c1", "technologies:md"),
        ("technologies:x89", "technologies:x89c4"),
    ):
        row = _row(sweep, key)
        assert row.severity == sweep_module.UNUSED, (key, row.severity, row.reason)
        assert row.reason == f"superseded by `{winner}`", (key, row.reason)
        assert row.key in sweep_module.reachable_universe(sweeps[content_set][0]), key


@pytest.mark.parametrize("content_set", variants.CONTENT_SETS)
def test_objective_named_by_a_ruling_test_is_ok(sweeps: Sweeps, content_set: str) -> None:
    """`C_objectives/amass-wealth/*` marks credit `public_objectives:amass_wealth` (T-0451)."""
    _, sweep = sweeps[content_set]
    row = _row(sweep, "public_objectives:amass_wealth")
    assert row.rulings_tested, row.key
    assert row.severity == sweep_module.OK, (row.key, row.severity, row.reason)


@pytest.mark.parametrize("content_set", variants.CONTENT_SETS)
def test_every_objective_has_a_test_and_none_is_inline(
    sweeps: Sweeps, content_set: str
) -> None:
    """Every objective is named by a test and listed - never hidden in `inline` (T-0451).

    `build_defenses` was the T-0451 example of an objective no test named; since
    T-0503 its condition test credits it, so the invariant is now the whole deck:
    no objective row is untested and none is inline.
    """
    _, sweep = sweeps[content_set]
    objectives = [item for item in sweep.rows if item.category in OBJECTIVE_CATEGORIES]
    assert objectives
    assert all(item.severity != sweep_module.INLINE for item in objectives)
    assert all(item.severity != sweep_module.UNTESTED for item in objectives)
    for item in objectives:
        assert item.flow or item.rulings_tested or item.archetype_tested, item.key


# ------------------------------------------------------- exploration archetype credit (T-0428)

# Explore ids an archetype / specific exploration test proves: derived from the
# ``ARCHETYPE_COVERS`` mappings of the two exploration test files themselves, so this
# suite can never drift from the mapping it credits (a hand-copied subset here would
# silently pass while the mapping shrank or grew).
def _mapped_explore_keys() -> frozenset[str]:
    import importlib

    keys: set[str] = set()
    for module_name in (
        "tests.test_exploration",
        "tests.rulings_general.test_rulings_exploration",
    ):
        module = importlib.import_module(module_name)
        for mapped in module.ARCHETYPE_COVERS.values():
            keys.update(mapped)
    return frozenset(keys)


def _mapped_objective_keys() -> frozenset[str]:
    import importlib

    module = importlib.import_module("tests.test_objective_conditions")
    keys: set[str] = set()
    for mapped in module.OBJECTIVE_COVERS.values():
        keys.update(mapped)
    return frozenset(keys)


# The T-0359 archetypes (17 ids) plus Dead World, Volatile Fuel Source x3, Expedition
# x3, the three remaining research facilities and Gamma Wormhole: 28 ids in total.
EXPECTED_ARCHETYPE_COUNT = 28
# T-0503: the 20 objectives (9 public, 11 secret) whose condition tests prove the
# threshold boundary - the gate's official Untested list before this ticket.
EXPECTED_OBJECTIVE_CONDITION_KEYS = frozenset({
    "public_objectives:build_defenses",
    "public_objectives:command_armada",
    "public_objectives:corner",
    "public_objectives:diversify",
    "public_objectives:engineer_marvel",
    "public_objectives:massive_cities",
    "public_objectives:master_science",
    "public_objectives:raise_fleet",
    "public_objectives:unify_colonies",
    "secret_objectives:csl",
    "secret_objectives:eap",
    "secret_objectives:faa",
    "secret_objectives:fwm",
    "secret_objectives:gamf",
    "secret_objectives:mlp",
    "secret_objectives:mp",
    "secret_objectives:mrm",
    "secret_objectives:mtm",
    "secret_objectives:ose",
    "secret_objectives:sai",
})
# The subset of those 20 the PAX sweep credits through the identical-text condition tests:
# the other twelve are credited by their PAX rulings (Build Defenses and Construct Massive
# Cities have different PAX texts since T-0650).
PAX_OBJECTIVE_CONDITION_KEYS = frozenset({
    "public_objectives:corner",
    "public_objectives:unify_colonies",
    "secret_objectives:csl",
    "secret_objectives:eap",
    "secret_objectives:faa",
    "secret_objectives:mp",
    "secret_objectives:mrm",
    "secret_objectives:ose",
})
# The mapped objectives whose PAX text differs from the official one (the Black Spectrum
# replacements, including T-0650's Build Defenses and Construct Massive Cities), so an
# official-text condition test must NOT credit them in the PAX sweep (T-0503 attempt 2,
# the T-0452 same-text guard).
PAX_DIFFERENT_TEXT_OBJECTIVE_KEYS = frozenset({
    "public_objectives:build_defenses",
    "public_objectives:command_armada",
    "public_objectives:diversify",
    "public_objectives:engineer_marvel",
    "public_objectives:massive_cities",
    "public_objectives:master_science",
    "public_objectives:raise_fleet",
    "secret_objectives:fwm",
    "secret_objectives:gamf",
    "secret_objectives:mlp",
    "secret_objectives:mtm",
    "secret_objectives:sai",
})
# Explore ids no archetype test in the two scoped exploration files proves (the Entropic
# Field test lives in ``tests/test_frontier_cards.py``, the Gamma Relay / Lost Crew
# behaviour in ``tests/test_technologies_actions.py`` and the Tomb of Emphidia attachment
# in the Crown-of-Emphidia relic tests): credited by API flow scenarios instead (T-0454).
UNTESTED_EXPLORES = ("ent", "gamma", "lc1", "lc2", "propulsion", "toe")


@pytest.mark.parametrize("content_set", variants.CONTENT_SETS)
def test_archetype_credited_explores_are_not_untested(
    sweeps: Sweeps, content_set: str
) -> None:
    """Every id of the ``ARCHETYPE_COVERS`` mappings leaves the Untested list (T-0428)."""
    _, sweep = sweeps[content_set]
    credited = _mapped_explore_keys()
    objectives = _mapped_objective_keys()
    assert len(credited) == EXPECTED_ARCHETYPE_COUNT, sorted(credited)
    assert objectives == EXPECTED_OBJECTIVE_CONDITION_KEYS, sorted(objectives)
    # Equality, not subset: the sweep must read exactly the tests' mappings
    # (exploration archetypes plus the T-0503 objective condition tests).
    assert credited | objectives == sweep_module.archetype_covers()
    for key in sorted(credited):
        row = _row(sweep, key)
        assert row.archetype_tested, key
        assert row.severity == sweep_module.OK, (key, row.severity, row.reason)


@pytest.mark.parametrize("content_set", variants.CONTENT_SETS)
def test_objective_condition_credited_objectives_are_not_untested(
    sweeps: Sweeps, content_set: str
) -> None:
    """The T-0503 condition tests take their objectives off the Untested list.

    Officially all 20 mapped objectives; in the PAX set the 10 whose PAX text is
    identical to the official one (the other 10 were already credited there).
    """
    _, sweep = sweeps[content_set]
    if content_set == variants.PAX:
        credited = PAX_OBJECTIVE_CONDITION_KEYS
    else:
        credited = EXPECTED_OBJECTIVE_CONDITION_KEYS
    assert _mapped_objective_keys() == EXPECTED_OBJECTIVE_CONDITION_KEYS
    for key in sorted(credited):
        row = _row(sweep, key)
        assert row.archetype_tested, key
        assert row.severity == sweep_module.OK, (key, row.severity, row.reason)


def test_pax_objective_with_different_text_is_not_archetype_tested(
    sweeps: Sweeps,
) -> None:
    """Official-text condition tests never credit a PAX objective whose text differs.

    The differing set is derived by comparing the PAX and official sweep bodies
    for the mapped objective keys (assets data, not a hand-picked list), and it
    must be exactly the ten Black Spectrum replacements. Each of them is coded
    in PAX (director tickets their own tests), but the official condition test
    proves a different card text, so `archetype_tested` stays False (T-0452
    same-text guard, T-0503 attempt 2).
    """
    _, official_sweep = sweeps[variants.OFFICIAL]
    _, pax_sweep = sweeps[variants.PAX]
    differing = {
        key
        for key in _mapped_objective_keys()
        if _row(pax_sweep, key).body.strip() != _row(official_sweep, key).body.strip()
    }
    assert differing == PAX_DIFFERENT_TEXT_OBJECTIVE_KEYS, sorted(differing)
    for key in sorted(differing):
        row = _row(pax_sweep, key)
        assert not row.archetype_tested, (key, row.body)


@pytest.mark.parametrize("content_set", variants.CONTENT_SETS)
def test_explore_without_an_archetype_test_is_flow_credited(
    sweeps: Sweeps, content_set: str
) -> None:
    """An explore with no archetype test in the scoped files (T-0428) is credited by its API
    flow scenario instead (T-0454): not archetype-tested, but flow-tested and `ok`."""
    _, sweep = sweeps[content_set]
    for cid in UNTESTED_EXPLORES:
        row = _row(sweep, f"explores:{cid}")
        assert not row.archetype_tested, cid
        assert row.flow, cid
        assert row.severity == sweep_module.OK, (cid, row.severity, row.reason)


def test_archetype_mapping_names_real_tests_and_existing_ids(sweeps: Sweeps) -> None:
    """The mapping is checkable: real test functions, real ids, identical texts (T-0428).

    The credit applies to both content sets, so every mapped card must carry the same
    text and type in official and in PAX - the test proves the official card, and only
    an identical PAX card may inherit that credit.
    """
    import importlib

    official, _ = sweeps[variants.OFFICIAL]
    pax, pax_sweep = sweeps[variants.PAX]
    for module_name in (
        "tests.test_exploration",
        "tests.rulings_general.test_rulings_exploration",
    ):
        module = importlib.import_module(module_name)
        mapping = module.ARCHETYPE_COVERS
        assert mapping, module_name
        for test_name, keys in mapping.items():
            assert callable(getattr(module, test_name, None)), (module_name, test_name)
            for key in keys:
                category, _, cid = key.partition(":")
                assert category == "explores", key
                off = official.catalog.get(ComponentCategory.EXPLORATION, cid)
                pax_card = pax.catalog.get(ComponentCategory.EXPLORATION, cid)
                assert off is not None and pax_card is not None, key
                assert (off.texts, getattr(off, "type", None)) == (
                    pax_card.texts,
                    getattr(pax_card, "type", None),
                ), key
    # The PAX Abandoned Warehouses / Freelancers carry different texts (see the catalog),
    # so the official archetype tests must never credit them in the PAX set. They are
    # credited there by their own `@pax_ruling` tests instead (T-0453, below).
    credited = sweep_module.archetype_covers()
    for cid in ("aw1", "frln1"):
        assert f"explores:{cid}" not in credited, cid
        row = _row(pax_sweep, f"explores:{cid}")
        assert not row.archetype_tested, cid
        assert row.rulings_tested, cid
        assert row.severity == sweep_module.OK, (cid, row.severity, row.reason)


def test_main_prints_utf8_on_a_cp1250_console(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """``main([])`` itself reconfigures stdout (T-0428, reviewer attempt 2).

    The regression is the call inside ``main``: deleting it must fail this test, so the
    test drives ``main`` (with the registry build, guards, collect and render patched
    out to stay cheap) against a cp1250 ``sys.stdout`` and a report containing ``✅`` -
    printing that glyph raises ``UnicodeEncodeError`` unless ``main`` reconfigured.
    """
    raw = io.BytesIO()
    stream = io.TextIOWrapper(raw, encoding="cp1250")
    monkeypatch.setattr(sys, "stdout", stream)
    monkeypatch.setattr(
        sweep_module, "StaticDataRegistry", lambda content_set=None: object()
    )
    monkeypatch.setattr(sweep_module, "run_guards", lambda registry: ())
    monkeypatch.setattr(sweep_module, "collect", lambda registry: object())
    monkeypatch.setattr(
        sweep_module, "render_markdown", lambda sweep, guards: "\u2705 pass"
    )
    assert sweep_module.main([]) == 0
    stream.flush()
    printed = raw.getvalue().decode("utf-8").replace("\r\n", "\n")
    assert printed == "\u2705 pass\n\n\u2705 pass\n"


def test_stdout_reconfigure_tolerates_a_plain_stream() -> None:
    """A non-reconfigurable stdout (StringIO) is left alone instead of raising."""
    previous = sys.stdout
    sys.stdout = io.StringIO()
    try:
        sweep_module._reconfigure_stdout()
        print("ok")
    finally:
        sys.stdout = previous


# --------------------------------------------------------------------------------- the report


def test_report_header_lists_the_exclusions(sweeps: Sweeps) -> None:
    """The header shows the count and ids of ``assets/excluded_components.json`` (read only)."""
    registry, sweep = sweeps[variants.OFFICIAL]
    assert sweep.exclusions == registry.exclusions
    assert sweep.exclusions
    head = sweep_module.render_markdown(sweep, ()).split("## Summary")[0]
    assert f"**{len(registry.exclusions)}** entries" in head
    for entry in registry.exclusions:
        assert f"`{entry.category.value}:{entry.id}`" in head, entry


def test_report_has_the_unused_and_token_sections(sweeps: Sweeps) -> None:
    """The new sections exist, in order, and the summary counts them."""
    _, sweep = sweeps[variants.OFFICIAL]
    guards = (sweep_module.GuardResult("tests/test_timing_reach.py", "pass", "10 passed"),)
    text = sweep_module.render_markdown(sweep, guards)
    assert f"| {sweep_module.UNUSED} | {sweep.severity[sweep_module.UNUSED]} |" in text
    assert f"| {sweep_module.TOKEN_OF} | {sweep.severity[sweep_module.TOKEN_OF]} |" in text
    token = text.index("## Token or marker of another component")
    unused = text.index("## Not used by any faction or deck")
    untested = text.index("## Untested")
    assert text.index("## Broken") < token < unused < untested
    section = text[unused:untested]
    assert "`mentak_cruiser3`" in section
    assert "no faction or deck of this content set references it" in section


def test_report_starts_with_guard_state_then_broken(sweeps: Sweeps) -> None:
    _, sweep = sweeps[variants.OFFICIAL]
    guards = (
        sweep_module.GuardResult("tests/test_timing_reach.py", "pass", "10 passed"),
        sweep_module.GuardResult("tests/test_ruling_coverage.py", "fail", "1 failed"),
        sweep_module.GuardResult(sweep_module.DATA_AUDIT, "pass", "critical=0"),
    )
    text = sweep_module.render_markdown(sweep, guards)
    assert text.index("## Guard state") < text.index("## Summary")
    assert text.index("## Summary") < text.index("## Broken")
    assert text.index("## Broken") < text.index("## Untested")
    head = text.split("## Summary")[0]
    assert "| `tests/test_timing_reach.py` | \u2705 pass |" in head
    assert "\u274c fail" in head
    assert "tests/test_pax_ruling_coverage.py" not in head
    assert f"| broken | {sweep.severity[sweep_module.BROKEN]} |" in text


def test_pax_report_shows_its_own_guard_and_statuses(sweeps: Sweeps) -> None:
    registry, pax = sweeps[variants.PAX]
    real = {
        variants.PAX_STATUS_CODED,
        variants.PAX_STATUS_PARTIAL,
        variants.PAX_STATUS_INHERITS_OFFICIAL,
        variants.PAX_STATUS_TEXT_ONLY,
    }
    statuses = {row.pax_status for row in pax.rows if row.pax_status is not None}
    assert statuses <= real
    assert variants.PAX_STATUS_OFFICIAL not in statuses
    assert sum(1 for row in pax.rows if row.pax_status) == pax.pax_statuses.total()
    assert pax.pax_cards == sweep_module.pax_card_counts(registry)
    assert pax.pax_points and pax.pax_point_statuses
    guards = (sweep_module.GuardResult("tests/test_pax_ruling_coverage.py", "pass", "5 passed"),)
    head = sweep_module.render_markdown(pax, guards).split("## Summary")[0]
    assert "`tests/test_pax_ruling_coverage.py`" in head


def test_reports_are_clean_utf8() -> None:
    """No mojibake in the checked-in reports (T-0254 review 7)."""
    for path in sweep_module.REPORT_PATHS.values():
        text = path.read_text(encoding="utf-8")
        assert "\ufffd" not in text
        for marker in ("\u00e2\u20ac", "\u00e2\u015b", "\u00c4", "\u00d4", "\u252c"):
            assert marker not in text, (path.name, marker)

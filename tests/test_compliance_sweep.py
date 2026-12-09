"""Compliance sweep (T-0254, T-0261): every component once, buckets are not vacuous, guards match.

The report itself is generated (``uv run python -m src.audit.compliance_sweep --write``); these
tests keep the sweep honest: it sees every catalog component exactly once, only the components a
faction or a deck uses can be broken, the guard readers are the guards' own, a ruling status is
not a test, and the markdown puts the guard state at the top.
"""

from __future__ import annotations

from collections.abc import Mapping

import pytest

from src.audit import compliance_sweep as sweep_module
from src.audit import timing_reach
from src.core import variants
from src.core.components import ComponentCategory
from src.core.registry import StaticDataRegistry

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
    # The PAX content set has no component left that the sweep calls broken (the ticket's goal).
    assert sweep.severity[sweep_module.BROKEN] == 0


@pytest.mark.parametrize("content_set", variants.CONTENT_SETS)
def test_untested_rows_work_but_no_test_names_them(
    sweeps: Sweeps, content_set: str
) -> None:
    _, sweep = sweeps[content_set]
    untested = sweep.of(sweep_module.UNTESTED)
    assert untested
    for row in untested:
        assert row.effect and row.channels, row.key
        assert not row.flow and not row.rulings_tested, row.key


@pytest.mark.parametrize("content_set", variants.CONTENT_SETS)
def test_ok_rows_have_a_test(sweeps: Sweeps, content_set: str) -> None:
    _, sweep = sweeps[content_set]
    ok = sweep.of(sweep_module.OK)
    assert ok
    for row in ok:
        assert row.effect and row.channels, row.key
        assert row.flow or row.rulings_tested, row.key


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
    assert _row(sweep, "public_objectives:expand_borders").severity == sweep_module.INLINE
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
    for row in sweep.rows:
        if row.key in universe:
            assert row.severity not in (sweep_module.UNUSED, sweep_module.TOKEN_OF), row.key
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


def test_flow_scenarios_are_the_guards_own() -> None:
    from tests.factions.test_flow_coverage import scenario_covers as guard_scenarios

    assert sweep_module.scenario_covers() == frozenset(guard_scenarios())
    assert "promissory_notes:cavalry" in sweep_module.scenario_covers()


def test_a_ruling_status_is_not_a_test(sweeps: Sweeps) -> None:
    """`na` / `gap` / `requires` suppresses the guard, but never makes a component ok."""
    _, sweep = sweeps[variants.OFFICIAL]
    assert sweep_module.ruling_statuses()
    for key in ("technologies:x89", "action_cards:counterstroke"):
        row = _row(sweep, key)
        assert not row.rulings_tested, key
        assert row.severity == sweep_module.UNTESTED, (key, row.severity)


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

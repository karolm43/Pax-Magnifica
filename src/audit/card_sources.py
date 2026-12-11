"""Audit helper: non-official action-card aliases must not leak outside ``assets/``.

The game uses only officially enabled content (see ``assets/enabled_sources.json``)
or PAX. Action-card entries that exist solely in disabled homebrew decks are kept
in ``assets/`` but are not part of any game the player can start, so no code, test
or script may reference them by alias. This module derives that disabled-only set
from the data itself and scans the tree for exact-match occurrences.
"""

from __future__ import annotations

import ast
import re
from bisect import bisect_right
from collections.abc import Mapping
from functools import cache
from pathlib import Path
from typing import NamedTuple

from src.core import variants
from src.core.component_loader import iter_entries_with_origin
from src.core.components import CATEGORY_SPECS, ComponentCategory
from src.core.registry import StaticDataRegistry

# The frontend mirror still holds entries from disabled decks; T-0320 trims this
# mirror and removes the exclusion.
EXCLUDED_FILES: tuple[str, ...] = ("frontend/src/entities/data/actionCards.ts",)

# This module and its guard test necessarily name disabled aliases (the allowlist
# below, the planted-leak fixtures), so the scan skips both files.
_SELF_FILES: frozenset[str] = frozenset(
    {"src/audit/card_sources.py", "tests/test_card_source_guard.py"}
)

_PYTHON_ROOTS: tuple[str, ...] = ("src", "tests", "scripts")
_FRONTEND_ROOTS: tuple[str, ...] = ("frontend/src", "frontend/e2e")
_FRONTEND_SUFFIXES: frozenset[str] = frozenset({".ts", ".tsx", ".mjs"})
_SKIP_DIR_NAMES: frozenset[str] = frozenset({"node_modules", "__pycache__"})

# A single/double/backtick quoted literal (backtick literals may span lines).
_TS_STRING_RE = re.compile(r"""'(?:[^'\\\n]|\\.)*'|"(?:[^"\\\n]|\\.)*"|`(?:[^`\\]|\\.)*`""")


class Leak(NamedTuple):
    """One disabled-only alias occurrence: POSIX path, 1-based line, alias."""

    path: str
    line: int
    alias: str


# (POSIX path, alias) -> reason, for occurrences that match a disabled-only alias
# but are not action-card references (same string, different domain). Most entries
# are generic domain vocabulary that collides with a disabled-only alias
# ("invasion" steps, "breakthrough" component kind, "reinforcements" token origin,
# the "audit" directory); the chronicle keys and absence assertions are the rest.
ALLOWED: dict[tuple[str, str], str] = {
    (
        "frontend/src/api/boardQueries.ts",
        "breakthrough",
    ): "breakthrough component-kind vocabulary, not an action-card reference",
    (
        "frontend/src/api/useActionCard.test.ts",
        "reinforcements",
    ): "reinforcements token-origin vocabulary, not an action-card reference",
    (
        "frontend/src/api/useFactionComponents.ts",
        "breakthrough",
    ): "breakthrough component-kind vocabulary, not an action-card reference",
    (
        "frontend/src/api/useOffers.ts",
        "invasion",
    ): "invasion step/event vocabulary, not an action-card reference",
    (
        "frontend/src/domains/battle/battleStatus.ts",
        "invasion",
    ): "invasion step/event vocabulary, not an action-card reference",
    (
        "frontend/src/domains/cards/components/BreakthroughCard.tsx",
        "breakthrough",
    ): "breakthrough component-kind vocabulary, not an action-card reference",
    (
        "frontend/src/domains/cards/components/ComponentInfo/ComponentInfo.tsx",
        "breakthrough",
    ): "breakthrough component-kind vocabulary, not an action-card reference",
    (
        "frontend/src/domains/exploration/useExploration.ts",
        "invasion",
    ): "invasion step/event vocabulary, not an action-card reference",
    (
        "frontend/src/domains/game-shell/components/ActivityPanel/Named.tsx",
        "breakthrough",
    ): "breakthrough component-kind vocabulary, not an action-card reference",
    (
        "frontend/src/domains/game-shell/components/ActivityPanel/describeActivity.tsx",
        "breakthrough",
    ): "breakthrough component-kind vocabulary, not an action-card reference",
    (
        "frontend/src/domains/game-shell/components/KeyMoments/KeyMomentStage.breakthrough.test.tsx",
        "breakthrough",
    ): "breakthrough component-kind vocabulary, not an action-card reference",
    (
        "frontend/src/domains/game-shell/components/KeyMoments/KeyMomentStage.tsx",
        "breakthrough",
    ): "breakthrough component-kind vocabulary, not an action-card reference",
    (
        "frontend/src/domains/game-shell/components/KeyMoments/cabalFx.test.tsx",
        "breakthrough",
    ): "breakthrough component-kind vocabulary, not an action-card reference",
    (
        "frontend/src/domains/game-shell/components/KeyMoments/heroBoardFx.test.ts",
        "breakthrough",
    ): "breakthrough component-kind vocabulary, not an action-card reference",
    (
        "frontend/src/domains/game-shell/components/KeyMoments/keyMoments.test.ts",
        "breakthrough",
    ): "breakthrough component-kind vocabulary, not an action-card reference",
    (
        "frontend/src/domains/game-shell/components/KeyMoments/keyMoments.ts",
        "breakthrough",
    ): "breakthrough component-kind vocabulary, not an action-card reference",
    (
        "frontend/src/domains/game-shell/components/SecondaryDecisionModal.tsx",
        "reinforcements",
    ): "reinforcements token-origin vocabulary, not an action-card reference",
    (
        "frontend/src/domains/game-shell/components/TurnControls/FactionComponentUseModal.tsx",
        "breakthrough",
    ): "breakthrough component-kind vocabulary, not an action-card reference",
    (
        "frontend/src/domains/game-shell/components/TurnControls/TurnControls.tsx",
        "breakthrough",
    ): "breakthrough component-kind vocabulary, not an action-card reference",
    (
        "frontend/src/domains/game-shell/components/TurnControls/componentActions.ts",
        "breakthrough",
    ): "breakthrough component-kind vocabulary, not an action-card reference",
    (
        "frontend/src/domains/invasion/InvasionOverlay.tsx",
        "invasion",
    ): "invasion step/event vocabulary, not an action-card reference",
    (
        "frontend/src/domains/invasion/InvasionStepPanel.tsx",
        "invasion",
    ): "invasion step/event vocabulary, not an action-card reference",
    (
        "frontend/src/domains/invasion/useInvasion.ts",
        "invasion",
    ): "invasion step/event vocabulary, not an action-card reference",
    (
        "frontend/src/domains/offers/DecisionFields.test.tsx",
        "reinforcements",
    ): "reinforcements token-origin vocabulary, not an action-card reference",
    (
        "frontend/src/domains/offers/DecisionPickers.tsx",
        "breakthrough",
    ): "breakthrough component-kind vocabulary, not an action-card reference",
    (
        "frontend/src/domains/offers/DecisionPickers.tsx",
        "reinforcements",
    ): "reinforcements token-origin vocabulary, not an action-card reference",
    (
        "frontend/src/domains/player/components/PlayerTab/EmpirePanel.tsx",
        "reinforcements",
    ): "reinforcements token-origin vocabulary, not an action-card reference",
    (
        "frontend/src/domains/player/components/PlayerTab/board/productionTips.ts",
        "reinforcements",
    ): "reinforcements token-origin vocabulary, not an action-card reference",
    (
        "frontend/src/domains/player/components/PlayerTab/empireStats.test.ts",
        "reinforcements",
    ): "reinforcements token-origin vocabulary, not an action-card reference",
    (
        "frontend/src/domains/player/components/PlayerTab/empireStats.ts",
        "reinforcements",
    ): "reinforcements token-origin vocabulary, not an action-card reference",
    (
        "frontend/src/domains/tutorial/coachHint.test.ts",
        "invasion",
    ): "invasion step/event vocabulary, not an action-card reference",
    (
        "frontend/src/domains/tutorial/guides/invasion.ts",
        "invasion",
    ): "invasion step/event vocabulary, not an action-card reference",
    (
        "frontend/src/domains/tutorial/guides/types.ts",
        "invasion",
    ): "invasion step/event vocabulary, not an action-card reference",
    (
        "frontend/src/entities/data/abilities.ts",
        "contagion",
    ): "ability id in a frontend data mirror, not an action-card reference",
    (
        "frontend/src/entities/data/abilities.ts",
        "syndicate",
    ): "faction id in frontend data mirrors, not an action-card reference",
    (
        "frontend/src/entities/data/leaders.ts",
        "syndicate",
    ): "faction id in frontend data mirrors, not an action-card reference",
    (
        "frontend/src/entities/data/planets.ts",
        "silence",
    ): "planet/system id in frontend data mirrors, not an action-card reference",
    (
        "frontend/src/entities/data/promissoryNotes.ts",
        "syndicate",
    ): "faction id in frontend data mirrors, not an action-card reference",
    (
        "frontend/src/entities/data/systems.ts",
        "silence",
    ): "planet/system id in frontend data mirrors, not an action-card reference",
    (
        "frontend/src/entities/data/systems.ts",
        "syndicate",
    ): "faction id in frontend data mirrors, not an action-card reference",
    (
        "frontend/src/entities/data/tech.ts",
        "syndicate",
    ): "faction id in frontend data mirrors, not an action-card reference",
    (
        "frontend/src/entities/data/types.ts",
        "invasion",
    ): "invasion step/event vocabulary, not an action-card reference",
    (
        "frontend/src/entities/geometry/tilePositioning.ts",
        "pivot",
    ): "word in a JSDoc comment, not an action-card reference",
    (
        "frontend/src/entities/lore/cardLore.ts",
        "war_machinell",
    ): "absence assertion / lore-mirror key, not a hand or deck reference",
    (
        "frontend/src/pages/DevUiPage.tsx",
        "reinforcements",
    ): "reinforcements token-origin vocabulary, not an action-card reference",
    (
        "frontend/src/shared/assets/localAssets.test.ts",
        "audit",
    ): "'audit' directory / sweep vocabulary, not an action-card reference",
    (
        "scripts/gen_lore_template.py",
        "breakthrough",
    ): "breakthrough component-kind vocabulary, not an action-card reference",
    (
        "src/api/routers/production.py",
        "reinforcements",
    ): "reinforcements token-origin vocabulary, not an action-card reference",
    (
        "src/api/web_players.py",
        "breakthrough",
    ): "breakthrough component-kind vocabulary, not an action-card reference",
    (
        "src/audit/action_card_windows.py",
        "audit",
    ): "'audit' directory / sweep vocabulary, not an action-card reference",
    (
        "src/audit/action_card_windows.py",
        "invasion",
    ): "invasion step/event vocabulary, not an action-card reference",
    (
        "src/audit/compliance_sweep.py",
        "audit",
    ): "'audit' directory / sweep vocabulary, not an action-card reference",
    (
        "src/audit/component_windows.py",
        "audit",
    ): "'audit' directory / sweep vocabulary, not an action-card reference",
    (
        "src/audit/timing_reach.py",
        "audit",
    ): "'audit' directory / sweep vocabulary, not an action-card reference",
    (
        "src/config.py",
        "audit",
    ): "'audit' directory / sweep vocabulary, not an action-card reference",
    (
        "src/core/activity.py",
        "invasion",
    ): "invasion step/event vocabulary, not an action-card reference",
    (
        "src/core/actor.py",
        "invasion",
    ): "invasion step/event vocabulary, not an action-card reference",
    ("src/core/chronicle.py", "betrayal"): "chronicle key, not an action-card reference",
    (
        "src/core/chronicle_feats.py",
        "tactical_retreat",
    ): "chronicle feat key, not an action-card reference",
    (
        "src/core/component_text.py",
        "breakthrough",
    ): "breakthrough component-kind vocabulary, not an action-card reference",
    (
        "src/core/component_text.py",
        "invasion",
    ): "invasion step/event vocabulary, not an action-card reference",
    (
        "src/core/faction_components.py",
        "breakthrough",
    ): "breakthrough component-kind vocabulary, not an action-card reference",
    (
        "src/core/fracture.py",
        "breakthrough",
    ): "breakthrough component-kind vocabulary, not an action-card reference",
    (
        "src/core/game_events.py",
        "breakthrough",
    ): "breakthrough component-kind vocabulary, not an action-card reference",
    (
        "src/core/game_events.py",
        "invasion",
    ): "invasion step/event vocabulary, not an action-card reference",
    (
        "src/core/hooks/factions/arborec.py",
        "breakthrough",
    ): "breakthrough component-kind vocabulary, not an action-card reference",
    (
        "src/core/hooks/factions/bastion.py",
        "breakthrough",
    ): "breakthrough component-kind vocabulary, not an action-card reference",
    (
        "src/core/hooks/factions/crimson.py",
        "breakthrough",
    ): "breakthrough component-kind vocabulary, not an action-card reference",
    (
        "src/core/hooks/factions/deepwrought.py",
        "breakthrough",
    ): "breakthrough component-kind vocabulary, not an action-card reference",
    (
        "src/core/hooks/factions/mahact.py",
        "breakthrough",
    ): "breakthrough component-kind vocabulary, not an action-card reference",
    (
        "src/core/hooks/factions/naalu.py",
        "breakthrough",
    ): "breakthrough component-kind vocabulary, not an action-card reference",
    (
        "src/core/hooks/factions/naaz.py",
        "breakthrough",
    ): "breakthrough component-kind vocabulary, not an action-card reference",
    (
        "src/core/hooks/factions/nekro.py",
        "breakthrough",
    ): "breakthrough component-kind vocabulary, not an action-card reference",
    (
        "src/core/hooks/factions/saar.py",
        "breakthrough",
    ): "breakthrough component-kind vocabulary, not an action-card reference",
    (
        "src/core/hooks/factions/titans.py",
        "breakthrough",
    ): "breakthrough component-kind vocabulary, not an action-card reference",
    (
        "src/core/hooks/factions/yssaril.py",
        "breakthrough",
    ): "breakthrough component-kind vocabulary, not an action-card reference",
    (
        "src/core/hooks/planets_legendary.py",
        "breakthrough",
    ): "breakthrough component-kind vocabulary, not an action-card reference",
    (
        "src/core/hooks/reactions_tactical.py",
        "reinforcements",
    ): "reinforcements token-origin vocabulary, not an action-card reference",
    (
        "src/core/hooks/technologies_passive.py",
        "invasion",
    ): "invasion step/event vocabulary, not an action-card reference",
    (
        "src/core/hooks/technologies_pax.py",
        "invasion",
    ): "invasion step/event vocabulary, not an action-card reference",
    (
        "src/core/offer_inputs.py",
        "breakthrough",
    ): "breakthrough component-kind vocabulary, not an action-card reference",
    (
        "src/core/retreat.py",
        "reinforcements",
    ): "reinforcements token-origin vocabulary, not an action-card reference",
    (
        "src/core/rules_hooks.py",
        "breakthrough",
    ): "breakthrough component-kind vocabulary, not an action-card reference",
    (
        "src/core/strategic_action.py",
        "reinforcements",
    ): "reinforcements token-origin vocabulary, not an action-card reference",
    (
        "src/core/strategy_cards/leadership.py",
        "reinforcements",
    ): "reinforcements token-origin vocabulary, not an action-card reference",
    (
        "src/core/strategy_cards/technology.py",
        "breakthrough",
    ): "breakthrough component-kind vocabulary, not an action-card reference",
    (
        "src/core/tech_effects.py",
        "invasion",
    ): "invasion step/event vocabulary, not an action-card reference",
    (
        "src/engine/legal.py",
        "reinforcements",
    ): "reinforcements token-origin vocabulary, not an action-card reference",
    (
        "src/engine/legal_strategy.py",
        "reinforcements",
    ): "reinforcements token-origin vocabulary, not an action-card reference",
    (
        "tests/factions/flow_harness.py",
        "invasion",
    ): "invasion step/event vocabulary, not an action-card reference",
    (
        "tests/factions/test_arborec.py",
        "breakthrough",
    ): "breakthrough component-kind vocabulary, not an action-card reference",
    (
        "tests/factions/test_deepwrought.py",
        "breakthrough",
    ): "breakthrough component-kind vocabulary, not an action-card reference",
    (
        "tests/factions/test_flow_coverage.py",
        "breakthrough",
    ): "breakthrough component-kind vocabulary, not an action-card reference",
    (
        "tests/factions/test_flows_absol.py",
        "invasion",
    ): "invasion step/event vocabulary, not an action-card reference",
    (
        "tests/factions/test_flows_argent.py",
        "invasion",
    ): "invasion step/event vocabulary, not an action-card reference",
    (
        "tests/factions/test_flows_bastion.py",
        "invasion",
    ): "invasion step/event vocabulary, not an action-card reference",
    (
        "tests/factions/test_flows_crimson.py",
        "breakthrough",
    ): "breakthrough component-kind vocabulary, not an action-card reference",
    (
        "tests/factions/test_flows_crimson.py",
        "invasion",
    ): "invasion step/event vocabulary, not an action-card reference",
    (
        "tests/factions/test_flows_deepwrought.py",
        "breakthrough",
    ): "breakthrough component-kind vocabulary, not an action-card reference",
    (
        "tests/factions/test_flows_deepwrought.py",
        "invasion",
    ): "invasion step/event vocabulary, not an action-card reference",
    (
        "tests/factions/test_flows_firmament.py",
        "invasion",
    ): "invasion step/event vocabulary, not an action-card reference",
    (
        "tests/factions/test_flows_keleres.py",
        "invasion",
    ): "invasion step/event vocabulary, not an action-card reference",
    (
        "tests/factions/test_flows_l1z1x.py",
        "invasion",
    ): "invasion step/event vocabulary, not an action-card reference",
    (
        "tests/factions/test_flows_mahact.py",
        "breakthrough",
    ): "breakthrough component-kind vocabulary, not an action-card reference",
    (
        "tests/factions/test_flows_mentak.py",
        "invasion",
    ): "invasion step/event vocabulary, not an action-card reference",
    (
        "tests/factions/test_flows_naalu.py",
        "breakthrough",
    ): "breakthrough component-kind vocabulary, not an action-card reference",
    (
        "tests/factions/test_flows_naaz.py",
        "breakthrough",
    ): "breakthrough component-kind vocabulary, not an action-card reference",
    (
        "tests/factions/test_flows_naaz.py",
        "invasion",
    ): "invasion step/event vocabulary, not an action-card reference",
    (
        "tests/factions/test_flows_pax_tech.py",
        "breakthrough",
    ): "breakthrough component-kind vocabulary, not an action-card reference",
    (
        "tests/factions/test_flows_pax_tech.py",
        "invasion",
    ): "invasion step/event vocabulary, not an action-card reference",
    (
        "tests/factions/test_flows_ralnel.py",
        "invasion",
    ): "invasion step/event vocabulary, not an action-card reference",
    (
        "tests/factions/test_flows_saar.py",
        "breakthrough",
    ): "breakthrough component-kind vocabulary, not an action-card reference",
    (
        "tests/factions/test_flows_saar.py",
        "invasion",
    ): "invasion step/event vocabulary, not an action-card reference",
    (
        "tests/factions/test_flows_sardakk.py",
        "invasion",
    ): "invasion step/event vocabulary, not an action-card reference",
    (
        "tests/factions/test_flows_titans.py",
        "breakthrough",
    ): "breakthrough component-kind vocabulary, not an action-card reference",
    (
        "tests/factions/test_flows_titans.py",
        "invasion",
    ): "invasion step/event vocabulary, not an action-card reference",
    (
        "tests/factions/test_flows_winnu.py",
        "invasion",
    ): "invasion step/event vocabulary, not an action-card reference",
    (
        "tests/factions/test_flows_yin.py",
        "invasion",
    ): "invasion step/event vocabulary, not an action-card reference",
    (
        "tests/factions/test_flows_yssaril.py",
        "breakthrough",
    ): "breakthrough component-kind vocabulary, not an action-card reference",
    (
        "tests/factions/test_mahact.py",
        "breakthrough",
    ): "breakthrough component-kind vocabulary, not an action-card reference",
    (
        "tests/factions/test_naalu.py",
        "breakthrough",
    ): "breakthrough component-kind vocabulary, not an action-card reference",
    (
        "tests/factions/test_naalu.py",
        "reinforcements",
    ): "reinforcements token-origin vocabulary, not an action-card reference",
    (
        "tests/factions/test_naaz.py",
        "breakthrough",
    ): "breakthrough component-kind vocabulary, not an action-card reference",
    (
        "tests/factions/test_rulings_arborec.py",
        "reinforcements",
    ): "reinforcements token-origin vocabulary, not an action-card reference",
    (
        "tests/factions/test_rulings_sol.py",
        "invasion",
    ): "invasion step/event vocabulary, not an action-card reference",
    (
        "tests/factions/test_rulings_titans.py",
        "breakthrough",
    ): "breakthrough component-kind vocabulary, not an action-card reference",
    (
        "tests/factions/test_rulings_yin.py",
        "invasion",
    ): "invasion step/event vocabulary, not an action-card reference",
    (
        "tests/factions/test_saar.py",
        "breakthrough",
    ): "breakthrough component-kind vocabulary, not an action-card reference",
    (
        "tests/factions/test_titans.py",
        "breakthrough",
    ): "breakthrough component-kind vocabulary, not an action-card reference",
    (
        "tests/factions/test_yssaril.py",
        "breakthrough",
    ): "breakthrough component-kind vocabulary, not an action-card reference",
    (
        "tests/rulings_general/test_rulings_ac_combat_move.py",
        "reinforcements",
    ): "reinforcements token-origin vocabulary, not an action-card reference",
    (
        "tests/rulings_general/test_rulings_strategy_te.py",
        "reinforcements",
    ): "reinforcements token-origin vocabulary, not an action-card reference",
    (
        "tests/test_action_cards_board.py",
        "reinforcements",
    ): "reinforcements token-origin vocabulary, not an action-card reference",
    (
        "tests/test_action_cards_economy.py",
        "breakthrough",
    ): "breakthrough component-kind vocabulary, not an action-card reference",
    (
        "tests/test_animation_notes_a.py",
        "breakthrough",
    ): "breakthrough component-kind vocabulary, not an action-card reference",
    ("tests/test_chronicle.py", "betrayal"): "chronicle key, not an action-card reference",
    (
        "tests/test_chronicle_feats.py",
        "tactical_retreat",
    ): "chronicle feat key, not an action-card reference",
    (
        "tests/test_compliance_sweep.py",
        "audit",
    ): "'audit' directory / sweep vocabulary, not an action-card reference",
    (
        "tests/test_components_api.py",
        "breakthrough",
    ): "breakthrough component-kind vocabulary, not an action-card reference",
    (
        "tests/test_components_real_data.py",
        "unchart_space",
    ): "test asserts this alias is absent from the catalog",
    (
        "tests/test_components_real_data.py",
        "war_machinell",
    ): "absence assertion / lore-mirror key, not a hand or deck reference",
    (
        "tests/test_exploration.py",
        "reinforcements",
    ): "reinforcements token-origin vocabulary, not an action-card reference",
    (
        "tests/test_flow_window_dump.py",
        "invasion",
    ): "invasion step/event vocabulary, not an action-card reference",
    (
        "tests/test_offer_inputs_structure.py",
        "reinforcements",
    ): "reinforcements token-origin vocabulary, not an action-card reference",
    (
        "tests/test_production.py",
        "reinforcements",
    ): "reinforcements token-origin vocabulary, not an action-card reference",
    (
        "tests/test_reactions_tactical.py",
        "reinforcements",
    ): "reinforcements token-origin vocabulary, not an action-card reference",
    (
        "tests/test_strategic_action_steps.py",
        "reinforcements",
    ): "reinforcements token-origin vocabulary, not an action-card reference",
    (
        "tests/test_strategy_construction_warfare.py",
        "reinforcements",
    ): "reinforcements token-origin vocabulary, not an action-card reference",
    (
        "tests/test_turn_flow.py",
        "invasion",
    ): "invasion step/event vocabulary, not an action-card reference",
    (
        "tests/test_variants.py",
        "bsp_special_session",
    ): "absence assertion, not a hand or deck reference",
    (
        "tests/test_wait_reasons.py",
        "invasion",
    ): "invasion step/event vocabulary, not an action-card reference",
    (
        "tests/test_web_data.py",
        "breakthrough",
    ): "breakthrough component-kind vocabulary, not an action-card reference",
}


@cache
def legal_ids() -> frozenset[str]:
    """Every component id reachable in an official or a PAX game, all categories."""
    ids: set[str] = set()
    for registry in (
        StaticDataRegistry(),
        StaticDataRegistry(content_set=variants.PAX),
    ):
        for category in ComponentCategory:
            ids.update(registry.catalog.all(category))
        # PAX asset ids (e.g. the ``bsp_*`` action cards) are selected by the variant
        # plan and overlaid onto official ids in the catalog; the asset id itself is
        # still a legal reference (manifest, variant tests, lore mirrors).
        for selected in registry.variant_plan.selected.values():
            ids.update(selected)
        for deck_cards in registry.variant_plan.deck_cards.values():
            ids.update(deck_cards)
        for key in (*registry.variant_replaced, *registry.variant_entries):
            ids.add(key.partition(":")[2])
        legacy_tables: tuple[Mapping[str, object], ...] = (
            registry.factions,
            registry.planets,
            registry.systems,
            registry.units,
            registry.strategy_cards,
            registry.leaders,
            registry.abilities,
            registry.technologies,
            registry.breakthroughs,
        )
        for table in legacy_tables:
            ids.update(table)
    return frozenset(ids)


@cache
def disabled_only_action_card_ids() -> frozenset[str]:
    """Action-card aliases from ``assets/`` that no official or PAX game contains."""
    spec = CATEGORY_SPECS[ComponentCategory.ACTION_CARD]
    aliases: set[str] = set()
    for _origin, entry in iter_entries_with_origin(spec.directory):
        alias = entry.get(spec.id_field)
        if isinstance(alias, str) and alias:
            aliases.add(alias)
    return frozenset(aliases - legal_ids())


def _is_skipped(rel: str) -> bool:
    if rel in EXCLUDED_FILES or rel in _SELF_FILES:
        return True
    parts = rel.split("/")
    if parts[0] == "assets" or rel.startswith("frontend/trailer/"):
        return True
    return any(part in _SKIP_DIR_NAMES for part in parts)


def _relative(root: Path, path: Path) -> str:
    return path.relative_to(root).as_posix()


def _python_candidates(root: Path) -> list[Path]:
    found = False
    paths: list[Path] = []
    for sub in _PYTHON_ROOTS:
        base = root / sub
        if base.is_dir():
            found = True
            paths.extend(base.rglob("*.py"))
    if not found:
        paths.extend(root.rglob("*.py"))
    return sorted(paths)


def _frontend_candidates(root: Path) -> list[Path]:
    found = False
    paths: list[Path] = []
    for sub in _FRONTEND_ROOTS:
        base = root / sub
        if base.is_dir():
            found = True
            paths.extend(path for path in base.rglob("*") if path.suffix in _FRONTEND_SUFFIXES)
    if not found:
        paths.extend(
            path for path in root.rglob("*") if path.is_file() and path.suffix in _FRONTEND_SUFFIXES
        )
    return sorted(paths)


def _python_leaks(root: Path, path: Path, disabled: frozenset[str]) -> list[Leak]:
    rel = _relative(root, path)
    try:
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=rel)
    except (OSError, SyntaxError, UnicodeDecodeError):
        return []
    return [
        Leak(rel, node.lineno, node.value)
        for node in ast.walk(tree)
        if isinstance(node, ast.Constant) and isinstance(node.value, str) and node.value in disabled
    ]


def _frontend_leaks(root: Path, path: Path, disabled: frozenset[str]) -> list[Leak]:
    rel = _relative(root, path)
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return []
    newline_at = [index for index, char in enumerate(text) if char == "\n"]
    leaks: list[Leak] = []
    for match in _TS_STRING_RE.finditer(text):
        literal = match.group()
        value = literal[1:-1]
        if "${" in value or value not in disabled:
            continue
        line = bisect_right(newline_at, match.start()) + 1
        leaks.append(Leak(rel, line, value))
    return leaks


def find_leaks(root: Path) -> list[Leak]:
    """Find disabled-only action-card aliases used outside ``assets/`` under ``root``.

    Python files under ``src/``, ``tests/`` and ``scripts/`` are checked by AST
    string constants; ``.ts``/``.tsx``/``.mjs`` files under ``frontend/src/`` and
    ``frontend/e2e/`` by quoted string literals (JSX attributes included). The
    frontend mirror in :data:`EXCLUDED_FILES`, ``frontend/trailer/**``,
    ``node_modules``, ``assets/`` and this module with its guard test are skipped.
    """
    disabled = disabled_only_action_card_ids()
    leaks: list[Leak] = []
    for path in _python_candidates(root):
        if not _is_skipped(_relative(root, path)):
            leaks.extend(_python_leaks(root, path, disabled))
    for path in _frontend_candidates(root):
        if not _is_skipped(_relative(root, path)):
            leaks.extend(_frontend_leaks(root, path, disabled))
    return sorted(leaks)

"""Audit of decision-form STRUCTURE (``core/offer_inputs``): every registered inputs function.

Why: a component that says "do A OR do B" must be ONE decision (``exclusive_group``), a field
that only matters after an earlier answer must carry ``when``, map targets must be map-pickable
(``frontend/src/domains/offers/optionKinds.ts``), and moves must be map moves - not lists of
"Do not ..." options and ``from_N`` / ``to_N`` slots. This script finds candidates; a human
reviews them (the report has a verdict column to fill in).

Inspected registries (``core/rules_hooks``): ``register_effect_inputs`` (+ variants),
``register_ability_inputs`` (+ variants) and every ``on_event`` / ``on_outcome`` hook with
``inputs=``.

* static (AST of the function source): literal decline labels ("Do not", "Decline", ...),
  ``None`` option values, field keys built in loops (f-strings like ``from_{n}``);
* dynamic: each function runs against rich synthetic games (all implemented factions, six per
  table, every player tried as decider) - failures are reported as "not executed";
* component text (``StaticDataRegistry``) is cross-checked for " or ".

Flags: (a) 2+ fields with a decline/None option; (b) "or" text modelled as 2+ required fields;
(c) field after a decline-able field without ``when``; (d) paired ``from_N``/``to_N`` or
loop-generated choice fields; (e) planet/system options the UI cannot map-pick; (f) ``merge``
choices / unclassified flat lists with more than 30 options.

Run: ``uv run python scripts/audit_offer_inputs.py`` (writes ``docs/AUDIT_OFFER_INPUTS.md``
unless ``--no-write``; ``--verdicts`` keeps the hand-written verdict table from the old file).
"""

from __future__ import annotations

import argparse
import ast
import inspect
import io
import re
import sys
import textwrap
from collections.abc import Callable, Mapping
from contextlib import redirect_stderr, redirect_stdout
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from fastapi.testclient import TestClient  # noqa: E402

from src.api.app import create_app  # noqa: E402
from src.core import faction_support, rules_hooks  # noqa: E402
from src.core.event_store import EventStore  # noqa: E402
from src.core.game_state import GameState, Phase  # noqa: E402
from src.core.registry import StaticDataRegistry  # noqa: E402
from tests.setup_helpers import finish_setup  # noqa: E402

REPORT = ROOT / "docs" / "AUDIT_OFFER_INPUTS.md"
VERDICTS_MARK = "<!-- verdicts -->"

DECLINE_LABEL = re.compile(
    r"^(do not|don't|decline|keep the|place nothing|skip|no change|none\b|nothing\b|pass\b)", re.I
)
DECLINE_VALUES = {"none", "skip", "keep", "decline", "no", "", "pass"}
LOOP_KEY = re.compile(r"^(?P<stem>.*?)[_:](?P<n>\d+)$")
FLAT_LIMIT = 30
TABLE_SIZE = 6


@dataclass
class Target:
    """One inputs function to audit."""

    name: str  # registry key ("action_cards:brilliance", "hook:<label>")
    fn: Callable[..., Any]
    offer: bool  # (state, registry, pid, ctx) signature
    where: dict[str, str] = field(default_factory=dict)
    covers: str | None = None


@dataclass
class Finding:
    target: str
    module: str
    flags: list[str]
    executed: str  # "yes" / "empty" / "not executed: ..."
    detail: str


# --------------------------------------------------------------------------- collection


def collect_targets() -> list[Target]:
    rules_hooks.all_hooks()  # loads ``core.hooks`` (registration side effects)
    targets: list[Target] = []
    for key, fn in sorted(rules_hooks._INPUTS.items()):
        targets.append(Target(key, fn, False, covers=key))
    for (variant, key), fn in sorted(rules_hooks._VARIANT_INPUTS.items()):
        targets.append(Target(f"{key} [{variant}]", fn, False, covers=key))
    for tech, fn in sorted(rules_hooks._ABILITY_INPUTS.items()):
        targets.append(Target(f"technologies:{tech} (ability)", fn, False,
                              covers=f"technologies:{tech}"))
    for (variant, tech), fn in sorted(rules_hooks._VARIANT_ABILITY_INPUTS.items()):
        targets.append(Target(f"technologies:{tech} (ability) [{variant}]", fn, False,
                              covers=f"technologies:{tech}"))
    seen: set[int] = set()
    for hook in rules_hooks.all_hooks():
        if hook.inputs is None or id(hook.inputs) in seen:
            continue
        seen.add(id(hook.inputs))
        label = hook.label or hook.covers or hook.point
        targets.append(Target(f"hook: {label}", hook.inputs, True, dict(hook.where),
                              hook.covers))
    return targets


# --------------------------------------------------------------------------- component text


def component_text(registry: StaticDataRegistry, key: str | None) -> str:
    """All text-like fields of the component ``"<category>:<id>"`` (empty when unknown)."""
    if not key or ":" not in key:
        return ""
    category, cid = key.split(":", 1)
    tables: dict[str, Mapping[str, Any]] = {
        "technologies": registry.technologies, "leaders": registry.leaders,
        "abilities": registry.abilities, "breakthroughs": registry.breakthroughs,
        "units": registry.units, "planets": registry.planets,
        "strategy_cards": registry.strategy_cards,
    }
    for cat, table in registry.catalog._tables.items():
        tables.setdefault(cat.value, table)
    obj = tables.get(category, {}).get(cid)
    if obj is None:
        return ""
    dump = obj.model_dump() if hasattr(obj, "model_dump") else vars(obj)
    parts: list[str] = []

    def walk(value: Any, name: str) -> None:
        if isinstance(value, str) and any(t in name.lower() for t in ("text", "abilit", "desc")):
            parts.append(value)
        elif isinstance(value, Mapping):
            for k, v in value.items():
                walk(v, str(k))
        elif isinstance(value, list | tuple):
            for v in value:
                walk(v, name)

    walk(dump, "")
    return " ".join(parts)


# --------------------------------------------------------------------------- static analysis


def static_scan(fn: Callable[..., Any]) -> dict[str, Any]:
    """Decline literals, ``None`` option values and loop-built keys in the function source."""
    result: dict[str, Any] = {
        "declines": 0, "none_values": 0, "loop_keys": [], "module": "", "fields": 0,
        "when": False,
    }
    try:
        source = textwrap.dedent(inspect.getsource(fn))
        result["module"] = Path(inspect.getfile(fn)).relative_to(ROOT).as_posix()
        result["line"] = inspect.getsourcelines(fn)[1]
    except (OSError, TypeError, ValueError):
        return result
    tree = ast.parse(source)
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            if DECLINE_LABEL.match(node.value.strip()):
                result["declines"] += 1
        if (
            isinstance(node, ast.Subscript) and isinstance(node.slice, ast.Constant)
            and node.slice.value in {"when", "exclusive"}
        ):
            result["when"] = True
        if isinstance(node, ast.Call) and getattr(node.func, "attr", "") in {
            "exclusive_group", "when_in", "when_not_in"
        }:
            result["when"] = True
        if isinstance(node, ast.Call) and node.args:
            name = getattr(node.func, "attr", None) or getattr(node.func, "id", "")
            if str(name).lstrip("_") in {"choice", "multi", "number"}:
                result["fields"] += 1
                result["when"] = result["when"] or any(
                    k.arg in {"when", "exclusive"} for k in node.keywords)
            if "option" in str(name) and isinstance(node.args[0], ast.Constant) \
                    and node.args[0].value is None:
                result["none_values"] += 1
        if isinstance(node, ast.For | ast.comprehension):
            for sub in ast.walk(node if isinstance(node, ast.For) else node.iter):
                if isinstance(sub, ast.Call) and sub.args:
                    name = getattr(sub.func, "attr", None) or getattr(sub.func, "id", "")
                    if str(name).lstrip("_") in {"choice", "multi"} and isinstance(
                        sub.args[0], ast.JoinedStr
                    ):
                        result["loop_keys"].append(ast.unparse(sub.args[0]))
    return result


# --------------------------------------------------------------------------- dynamic setup


def _tables(registry: StaticDataRegistry) -> list[list[str]]:
    """Implemented factions dealt into tables of six, one faction per family per table."""
    pool = sorted(
        fid for fid, f in registry.factions.items()
        if f.is_playable and faction_support.is_implemented(fid)
    )
    tables: list[list[str]] = []
    for fid in pool:
        family = registry.faction_family(registry.factions[fid])
        for table in tables:
            if len(table) < TABLE_SIZE and all(
                registry.faction_family(registry.factions[o]) != family for o in table
            ):
                table.append(fid)
                break
        else:
            tables.append([fid])
    for table in tables:  # setup needs at least 3 players
        filler = (f for f in pool if f not in table and all(
            registry.faction_family(registry.factions[f])
            != registry.faction_family(registry.factions[o]) for o in table))
        while len(table) < 3:
            table.append(next(filler))
    return tables


def build_games(registry: StaticDataRegistry) -> list[tuple[GameState, Any]]:
    """Rich synthetic games: action phase, relics, breakthroughs, goods; bound grid/registry."""
    games: list[tuple[GameState, Any]] = []
    relics = sorted(registry.catalog._tables.get(_category("relics"), {}))
    for factions in _tables(registry):
        app = create_app(registry=registry, store=EventStore(":memory:"), now=lambda: 1_000_000.0)
        client = TestClient(app)
        body = {"players": [{"faction_id": f, "control_type": "HUMAN"} for f in factions]}
        resp = client.post("/game/new", json=body)
        if resp.status_code != 200:
            print(f"! table {factions}: {resp.text[:200]}", file=sys.stderr)
            continue
        finish_setup(client)
        state = app.state.ctx.service.current_state().clone()
        state.phase = Phase.ACTION
        for index, player in enumerate(state.players.values()):
            player.trade_goods = 8
            player.commodities = 2
            player.breakthrough_unlocked = index % 2 == 0
            player.relics = relics[index::len(state.players)]
        state.active_player_id = next(iter(state.players))
        games.append((state, app.state.ctx))
    return games


def _category(value: str) -> Any:
    from src.core.components import ComponentCategory

    return ComponentCategory(value)


def _ctx_for(target: Target, state: GameState, pid: str) -> dict[str, Any]:
    player = state.players[pid]
    home = player.home_position or next(iter(state.systems))
    system = state.systems.get(home)
    planet = next(iter(system.planet_owners), "") if system is not None else ""
    others = [p for p in state.players if p != pid]
    return {
        "player": pid, "target": others[0] if others else pid, "position": home,
        "system": home, "planet": planet, "active_system": home, "owner": pid,
        "attacker": pid, "defender": others[0] if others else pid, **target.where,
    }


def _provider(grid: Any) -> Callable[[], Any]:
    return lambda: grid


def run_target(
    target: Target, games: list[tuple[GameState, Any]], registry: StaticDataRegistry
) -> tuple[list[dict[str, Any]] | None, str]:
    """Richest inputs over all games and deciders (most options); ``(None, reason)`` on failure."""
    best: list[dict[str, Any]] | None = None
    best_score = -1
    error = ""
    for state, app_ctx in games:
        from src.core import board_graph

        board_graph.bind_grid_provider(_provider(app_ctx.current_grid))
        rules_hooks.bind_registry(registry)
        for pid in state.players:
            work = state.clone()
            try:
                with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                    if target.offer:
                        inputs = target.fn(work, registry, pid, _ctx_for(target, work, pid))
                    else:
                        inputs = target.fn(work, registry, pid)
            except Exception as exc:  # noqa: BLE001 - audit: report, never crash
                error = f"{type(exc).__name__}: {str(exc)[:80]}"
                continue
            score = sum(len(i.get("options") or []) + 1 for i in inputs or [])
            if score > best_score:
                best, best_score = list(inputs or []), score
    if best is None:
        return None, error or "no game"
    return best, ""


# --------------------------------------------------------------------------- classification


def _is_decline(option: Mapping[str, Any]) -> bool:
    value = option.get("value")
    if value is None:
        return True
    if isinstance(value, str) and value.lower() in DECLINE_VALUES:
        return True
    return bool(DECLINE_LABEL.match(str(option.get("label", "")).strip()))


def _parts(value: str) -> list[str]:
    split = [p for p in re.split(r"[|>]", value) if p]
    return split if len(split) > 1 else [value]


class Look:
    """Lookups of the UI (``OptionLookups``) over ALL synthetic games (inputs come from any)."""

    def __init__(self, registry: StaticDataRegistry, games: list[tuple[GameState, Any]]) -> None:
        self.techs = set(registry.technologies)
        self.players = {pid for state, _ in games for pid in state.players}
        self.planets = set(registry.planets)
        self.systems = {pos for state, _ in games for pos in state.systems} | {
            pos for _, app_ctx in games for pos in getattr(app_ctx.current_grid, "positions", ())
        }

    def planet_of(self, option: Mapping[str, Any]) -> str | None:
        meta = _fields(option)
        ref = (option.get("meta") or {}).get("ref") or {}
        if ref.get("kind") == "planet" and ref.get("id") in self.planets:
            return str(ref["id"])
        if isinstance(meta.get("planet"), str) and meta["planet"] in self.planets:
            return str(meta["planet"])
        value = option.get("value")
        if isinstance(value, str) and value:
            return next((p for p in _parts(value) if p in self.planets), None)
        return None

    def system_of(self, option: Mapping[str, Any]) -> str | None:
        meta = _fields(option)
        for key in ("position", "system"):
            if isinstance(meta.get(key), str) and meta[key] in self.systems:
                return str(meta[key])
        value = option.get("value")
        if isinstance(value, str) and value:
            return next((p for p in _parts(value) if p in self.systems), None)
        return None

    def is_loose(self, option: Mapping[str, Any]) -> bool:
        value = option.get("value")
        if not isinstance(value, str) or not value:
            return value is None or not isinstance(value, dict)
        return not any(value in s for s in (self.techs, self.players, self.planets, self.systems))


def _fields(option: Mapping[str, Any]) -> dict[str, Any]:
    value = option.get("value")
    from_value = dict(value) if isinstance(value, dict) else {}
    return {**from_value, **(option.get("meta") or {})}


def classify(options: list[dict[str, Any]], look: Look) -> str | None:
    """Python port of ``classifyOptions`` (optionKinds.ts): map/tech/player kind or ``None``."""
    if not options:
        return None
    metas = [o.get("meta") or {} for o in options]
    if any("die" in m or (m.get("ref") and m["ref"].get("kind") not in {"planet", "tech"})
           for m in metas):
        return "other-ref"
    units = any("unit" in m for m in metas)
    if not units:
        techs = [(o.get("meta") or {}).get("ref", {}).get("id") if
                 (o.get("meta") or {}).get("ref", {}).get("kind") == "tech" else o.get("value")
                 for o in options]
        if all(isinstance(t, str) and t in look.techs for t in techs) and len(set(techs)) == len(
                techs):
            return "technology"
        values = [o.get("value") for o in options]
        if all(isinstance(v, str) and v in look.players for v in values) \
                and len(set(values)) == len(values):
            return "player"
    for kind, pick in (("planet", look.planet_of), ("system", look.system_of)):
        hits: dict[str, int] = {}
        loose = 0
        ok = True
        for option in options:
            target = pick(option)
            if target is None:
                if look.system_of(option):
                    continue
                if not look.is_loose(option):
                    ok = False
                    break
                loose += 1
                continue
            hits[target] = hits.get(target, 0) + 1
        if not ok or not hits or loose > 2:
            continue
        if any(n > 1 for n in hits.values()) and len(hits) < 2:
            continue
        return kind
    if units:
        return None
    if any(isinstance(o.get("value"), str) and o["value"] in look.players for o in options):
        return "player"
    return None


def places_count(options: list[dict[str, Any]], look: Look) -> int:
    """Distinct map places the options point at (one place = unit tiles, not a map pick)."""
    return len({look.planet_of(o) or look.system_of(o) for o in options} - {None})


# --------------------------------------------------------------------------- checks


def check(
    target: Target,
    inputs: list[dict[str, Any]] | None,
    scan: dict[str, Any],
    text: str,
    look: Look | None,
) -> list[str]:
    flags: list[str] = []
    fields = [i for i in inputs or [] if i.get("kind") in {"choice", "multi"}]
    decline_fields = [
        i for i in fields
        if not i.get("exclusive") and any(_is_decline(o) for o in i.get("options") or [])
    ]
    # (a) 2+ decline options across fields that are shown together (no ``when``); the static
    # count covers branches the synthetic game did not reach
    shown = [i for i in decline_fields if not i.get("when")]
    static_declines = scan["declines"] + scan["none_values"]
    if len(shown) >= 2:
        flags.append(f"a:{len(shown)} decline fields")
    elif static_declines >= 2 and scan["fields"] >= 2 and not scan["when"]:
        flags.append(f"a?(static):{static_declines} decline literals")
    # (b) "or" component modelled as 2+ required fields (one of them decline-able)
    required = [
        i for i in fields
        if not i.get("exclusive") and not i.get("when") and not i.get("optional")
        and not i.get("auto")
    ]
    if re.search(r"\bor\b", text, re.I) and len(required) >= 2 and decline_fields:
        flags.append("b:'or' text with 2+ required fields")
    # (c) a field after a decline-able field, without ``when``
    keys = [str(i["key"]) for i in inputs or []]
    for item in decline_fields:
        index = keys.index(str(item["key"]))
        later = [i for i in (inputs or [])[index + 1:] if not i.get("when")
                 and not i.get("exclusive") and i.get("kind") != "info"]
        if later and not _per_item(item, later):
            flags.append(f"c:'{later[0]['key']}' after decline-able '{item['key']}' lacks when")
            break
    if (
        not any(f.startswith("c") for f in flags) and static_declines and scan["fields"] >= 2
        and not scan["when"] and len(fields) < scan["fields"]
    ):
        flags.append("c?(static):decline literal + 2+ fields (branch not reached), no when")
    # (d) paired from_N/to_N or loop-generated choice fields
    stems: dict[str, int] = {}
    scoped = {str(i["key"]) for i in inputs or [] if i.get("when") or i.get("exclusive")}
    for key in (k for k in keys if k not in scoped):
        match = LOOP_KEY.match(key)
        if match:
            stems[match["stem"]] = stems.get(match["stem"], 0) + 1
    if ("from" in stems and "to" in stems) or any(
        s.startswith("from") for s in stems
    ):
        flags.append("d:paired from_N/to_N fields")
    elif any(n >= 2 for n in stems.values()) or (scan["loop_keys"] and not scan["when"]):
        flags.append(f"d:loop-generated keys {sorted(stems) or scan['loop_keys'][:2]}")
    # (e) planet/system options the UI cannot pick on the map; (f) huge flat lists
    for item in fields:
        options = item.get("options") or []
        if look is None or not options:
            continue
        kind = classify(options, look)
        if places_count(options, look) >= 2 and kind not in {"planet", "system"}:
            flags.append(f"e:'{item['key']}' place options not map-pickable ({kind})")
        moves = all("move" in (o.get("meta") or {}) for o in options)  # unit_moves = map drag
        if len(options) > FLAT_LIMIT and not moves and kind not in {
            "planet", "system", "technology", "player"
        }:
            flags.append(f"f:'{item['key']}' {len(options)} flat options")
    return flags


def _per_item(item: Mapping[str, Any], later: list[dict[str, Any]]) -> bool:
    """Repeated per-item decisions (``x:<planet>``, ``x_<n>``) are independent, not dependent."""
    def stem(key: str) -> str:
        return re.split(r"[:_]", key, maxsplit=1)[0]

    return all(stem(str(i["key"])) == stem(str(item["key"])) for i in later) and (
        ":" in str(item["key"]) or LOOP_KEY.match(str(item["key"])) is not None
    )


# --------------------------------------------------------------------------- report


def render(findings: list[Finding], total: int, executed: int, verdicts: str) -> str:
    flagged = [f for f in findings if f.flags]
    counts: dict[str, int] = {}
    for f in flagged:
        for flag in f.flags:
            counts[flag[0]] = counts.get(flag[0], 0) + 1
    lines = [
        "# Audit: decision-form structure (offer inputs)",
        "",
        "Generated by `uv run python scripts/audit_offer_inputs.py` (flags are heuristics; the "
        "verdict table below is the manual review).",
        "",
        f"- inputs functions: **{total}**, executed against synthetic games: **{executed}**, "
        f"flagged: **{len(flagged)}**",
        "- flags: " + ", ".join(f"({k}) {v}" for k, v in sorted(counts.items())),
        "- (a) 2+ decline/None options across fields · (b) 'or' text as 2+ required fields · "
        "(c) dependent field without `when` · (d) from_N/to_N or loop-generated fields · "
        "(e) planet/system options not map-pickable · (f) >30 flat options",
        "",
        "## Flagged (automatic)",
        "",
        "| Inputs | Module | Flags | Executed |",
        "|---|---|---|---|",
    ]
    for f in sorted(flagged, key=lambda x: (x.module, x.target)):
        flags = "; ".join(f.flags).replace("|", "/")
        lines.append(f"| `{f.target}` | `{f.module}` | {flags} | {f.executed} |")
    not_run = [f for f in findings if f.executed.startswith("not executed")]
    lines += ["", f"## Not executed ({len(not_run)})", "",
              "Static checks only (the synthetic game lacks the context these need).", ""]
    lines += [f"- `{f.target}` ({f.module}) - {f.executed[14:]}" for f in not_run]
    lines += ["", "## Verdicts (manual review)", "", VERDICTS_MARK, verdicts.strip(), ""]
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    parser.add_argument("--no-write", action="store_true", help="print the summary only")
    args = parser.parse_args(argv)
    registry = StaticDataRegistry()
    targets = collect_targets()
    games = build_games(registry)
    look = Look(registry, games) if games else None
    findings: list[Finding] = []
    executed = 0
    for target in targets:
        scan = static_scan(target.fn)
        inputs, error = run_target(target, games, registry)
        if inputs is not None:
            executed += 1
            ran = "yes" if any(i.get("options") or i.get("kind") == "number" for i in inputs) \
                else "empty"
        else:
            ran = f"not executed: {error}"
        text = component_text(registry, target.covers)
        flags = check(target, inputs, scan, text, look)
        module = f"{scan.get('module', '')}:{scan.get('line', '')}"
        findings.append(Finding(target.name, module, flags, ran, error))
    verdicts = "_(fill in after review)_"
    if REPORT.exists() and VERDICTS_MARK in REPORT.read_text(encoding="utf-8"):
        verdicts = REPORT.read_text(encoding="utf-8").split(VERDICTS_MARK, 1)[1]
    report = render(findings, len(targets), executed, verdicts)
    summary = report.split("## Flagged", 1)[0]
    print(summary)
    for f in findings:
        if f.flags:
            print(f"{f.target} [{f.module}] {f.executed[:40]}: {'; '.join(f.flags)}")
    if not args.no_write:
        REPORT.write_text(report, encoding="utf-8")
        print(f"Written {REPORT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

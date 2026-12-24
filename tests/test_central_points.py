"""Strażnik punktów centralnych (RULES.md 43.1a): pola stanu zmienia tylko ich funkcja centralna.

Skanuje drzewo ``src/`` (AST) i pada, gdy ktoś ZMIENIA chronione pole stanu poza modułem, który
jest jego jedynym właścicielem. Wykrywane formy zmiany:

* przypisanie ``x.pole = ...`` / ``x.pole += ...`` (także w krotce: ``a.p1, a.p2 = ...``),
* zapis/usunięcie po kluczu: ``x.pole[k] = ...`` / ``del x.pole[k]``,
* mutacja kolekcji: ``x.pole.append(...)`` / ``.remove`` / ``.extend`` / ``.pop`` / ``.update``...,
* to samo przez ALIAS: ``units = system.space_units.get(p, {}); units[bt] = n`` albo pętla
  ``for pid, by_type in system.space_units.items(): by_type[bt] = n`` (prosta analiza aliasów
  w obrębie funkcji; kopie ``dict(...)``/``list(...)`` aliasami nie są),
* ``setattr(...)`` poza krótką listą modułów, które używają go ogólnie (kopiowanie stanu).

Dzięki temu hook (np. „commodities jak trade goods") dopisany w funkcji centralnej obejmuje
wszystkie miejsca, a rozproszenie nie wraca. Wyjątek: God-Mode (``core/board_edit.py``) — wentyl.

Dodając kolejny punkt centralny (technologie, VP…), dopisz wiersz do ``OWNERS``.
"""

from __future__ import annotations

import ast
from pathlib import Path

SRC = Path(__file__).resolve().parent.parent / "src"

_GOD_MODE = "core/board_edit.py"

# pole stanu -> moduły (ścieżki względem ``src/``, POSIX), którym wolno je zmieniać.
OWNERS: dict[str, frozenset[str]] = {
    "trade_goods": frozenset({"core/economy.py", _GOD_MODE}),
    "commodities": frozenset({"core/economy.py", _GOD_MODE}),
    "cc_reinf": frozenset({"core/command_tokens.py", _GOD_MODE}),
    "tactical_cc": frozenset({"core/command_tokens.py", _GOD_MODE}),
    "fleet_cc": frozenset({"core/command_tokens.py", _GOD_MODE}),
    "strategic_cc": frozenset({"core/command_tokens.py", _GOD_MODE}),
    # Other players' tokens in the fleet pool (Mahact Edict, RULES.md 62.23).
    "foreign_fleet_tokens": frozenset({"core/command_tokens.py", _GOD_MODE}),
    "purged_technologies": frozenset({"core/technology.py", _GOD_MODE}),
    "exhausted_planets": frozenset({"core/exhaust.py", "core/nexus.py", _GOD_MODE}),
    "exhausted_technologies": frozenset({"core/exhaust.py", _GOD_MODE}),
    "exhausted_strategy_cards": frozenset({"core/exhaust.py", _GOD_MODE}),
    # Cykl życia liderów (RULES.md 61.1): odblokowanie / purge w core/leaders.py.
    "leader_states": frozenset({"core/exhaust.py", "core/leaders.py", _GOD_MODE}),
    "breakthrough_exhausted": frozenset({"core/exhaust.py", _GOD_MODE}),
    "planet_owners": frozenset({"core/control.py", _GOD_MODE}),
    "controlled_planets": frozenset({"core/control.py", "core/nexus.py", _GOD_MODE}),
    # Jednostki: ``faction_setup.py`` buduje LOKALNY ``SetupPlan`` (dataclass z polami o tych
    # samych nazwach, nie ``SystemState``); do stanu gry jednostki trafiają przez ``unit_ops``.
    "space_units": frozenset({"core/unit_ops.py", "core/faction_setup.py", _GOD_MODE}),
    "planet_units": frozenset({"core/unit_ops.py", "core/faction_setup.py", _GOD_MODE}),
    "damaged_units": frozenset({"core/damage.py", _GOD_MODE}),
    # Technologie: ``registry.py`` ma KATALOG technologii (słownik definicji), nie listę gracza.
    "technologies": frozenset({"core/technology.py", "core/registry.py", _GOD_MODE}),
    "victory_points": frozenset({"core/objectives.py", _GOD_MODE}),
    "speaker_id": frozenset({"core/strategy_phase.py", _GOD_MODE}),
    # Karty akcji: ręka i talie. ``deck_piles.py`` to narzędzie DEBUG (God-Mode, RULES.md 46.4).
    "action_cards": frozenset({"core/card_draw.py", _GOD_MODE}),
    "action_card_deck": frozenset({"core/card_draw.py", "core/deck_piles.py", _GOD_MODE}),
    "action_card_discard": frozenset({"core/card_draw.py", "core/deck_piles.py", _GOD_MODE}),
    # --- C9: reszta kart i zasobów ---
    # Talia agend: zasiew i układanie wierzchu (Politics) w ``card_draw``.
    "agenda_deck": frozenset({"core/card_draw.py", _GOD_MODE}),
    "agenda_discard": frozenset({"core/card_draw.py", _GOD_MODE}),
    # Tajne cele: talia, ręka, kandydaci z setupu i zdobyte.
    "secret_objective_deck": frozenset({"core/secret_objectives.py", _GOD_MODE}),
    "secret_objectives": frozenset({"core/secret_objectives.py", _GOD_MODE}),
    "secret_candidates": frozenset({"core/secret_objectives.py", _GOD_MODE}),
    "scored_secrets": frozenset({"core/secret_objectives.py", _GOD_MODE}),
    # Promissory notes: ręka i strefa gry.
    "promissory_notes": frozenset({"core/promissory_notes.py", _GOD_MODE}),
    "promissory_notes_in_play": frozenset({"core/promissory_notes.py", _GOD_MODE}),
    # Fragmenty reliktów w strefie gracza.
    "relic_fragments": frozenset({"core/relic_fragments.py", _GOD_MODE}),
    # Eksploracja: talie, odrzucone, purge i attachmenty planet należą do ``exploration``;
    # ``deck_piles.py`` to narzędzie DEBUG (God-Mode, RULES.md 46.4).
    "exploration_deck": frozenset({"core/exploration.py", "core/deck_piles.py", _GOD_MODE}),
    "exploration_discard": frozenset({"core/exploration.py", "core/deck_piles.py", _GOD_MODE}),
    "purged": frozenset(
        {"core/exploration.py", "core/deck_piles.py", "core/relics.py",
         "core/promissory_notes.py", _GOD_MODE}  # Hubris purges an Alliance note (62.23)
    ),
    "planet_attachments": frozenset({"core/exploration.py", _GOD_MODE}),
    # Przełom frakcji: odblokowanie idzie przez core/breakthrough.py (ekspedycje, RULES.md 50);
    # odłożenie TG dojdzie z hookami.
    "breakthrough_unlocked": frozenset({"core/breakthrough.py", _GOD_MODE}),
    # Trade goods on the breakthrough card (The Sowing / The Reaping, RULES.md 62.30).
    "breakthrough_tg": frozenset({"core/breakthrough.py", _GOD_MODE}),
    # Efekty trwałe i oferty reakcji (RULES.md 54): magazyn efektów i licznik id.
    "active_effects": frozenset({"core/active_effects.py", _GOD_MODE}),
    "effect_seq": frozenset({"core/active_effects.py", _GOD_MODE}),
    "pending_offers": frozenset({"core/triggers.py", _GOD_MODE}),
}

# ``setattr`` ogólnego przeznaczenia (nazwa pola zmienna): moduły dozwolone poza właścicielami pól.
# command_tokens.py używa go na pulach; reszta kopiuje/projektuje cały stan (nie konkretne pole).
_SETATTR_ALLOWED = frozenset(
    {
        "core/command_tokens.py",
        _GOD_MODE,
        "core/visibility.py",
        "core/strategy_cards/imperial.py",
        "core/strategy_cards/warfare.py",
    }
)

_MUTATORS = frozenset(
    {
        "append", "remove", "extend", "pop", "clear", "insert", "sort", "reverse",
        "update", "setdefault", "popitem",
    }
)
# Metody zwracające widok/element tej samej kolekcji (alias), a nie kopię.
_ALIAS_METHODS = frozenset({"get", "setdefault", "pop", "items", "values", "keys"})


def _names(target: ast.expr) -> list[str]:
    if isinstance(target, ast.Name):
        return [target.id]
    if isinstance(target, ast.Tuple | ast.List):
        return [name for item in target.elts for name in _names(item)]
    if isinstance(target, ast.Starred):
        return _names(target.value)
    return []


def _flatten(target: ast.expr) -> list[ast.expr]:
    if isinstance(target, ast.Tuple | ast.List):
        return [leaf for item in target.elts for leaf in _flatten(item)]
    if isinstance(target, ast.Starred):
        return _flatten(target.value)
    return [target]


class _Scan(ast.NodeVisitor):
    """Przechodzi kod w kolejności źródła, śledząc aliasy chronionych pól w obrębie funkcji."""

    def __init__(self, fields: set[str], tainted: dict[str, set[str]] | None = None) -> None:
        self.fields = fields
        self.tainted: dict[str, set[str]] = dict(tainted or {})
        self.found: list[tuple[int, str]] = []

    # --- aliasy ---------------------------------------------------------------------------

    def alias(self, expr: ast.expr | None) -> set[str]:
        """Które chronione pola mogą być (żywym) widokiem wartości ``expr``."""
        if expr is None:
            return set()
        if isinstance(expr, ast.Attribute):
            if expr.attr in self.fields:
                return {expr.attr}
            return self.alias(expr.value)
        if isinstance(expr, ast.Subscript):
            return self.alias(expr.value)
        if isinstance(expr, ast.Name):
            return set(self.tainted.get(expr.id, set()))
        if isinstance(expr, ast.Call):
            if isinstance(expr.func, ast.Attribute) and expr.func.attr in _ALIAS_METHODS:
                return self.alias(expr.func.value)
            return set()
        if isinstance(expr, ast.BoolOp):
            return set().union(*(self.alias(v) for v in expr.values))
        if isinstance(expr, ast.IfExp):
            return self.alias(expr.body) | self.alias(expr.orelse)
        return set()

    def _bind(self, targets: list[ast.expr], value: ast.expr | None) -> None:
        fields = self.alias(value)
        for target in targets:
            for name in _names(target):
                if fields:
                    self.tainted[name] = set(fields)
                else:
                    self.tainted.pop(name, None)

    # --- mutacje --------------------------------------------------------------------------

    def _flag(self, lineno: int, fields: set[str]) -> None:
        for field in sorted(fields & self.fields):
            self.found.append((lineno, field))

    def _mutation_target(self, target: ast.expr, lineno: int) -> None:
        """Zapis do ``target`` (Attribute = samo pole; Subscript = element kolekcji)."""
        if isinstance(target, ast.Attribute):
            if target.attr in self.fields:
                self._flag(lineno, {target.attr})
            return
        if isinstance(target, ast.Subscript):
            self._flag(lineno, self.alias(target))

    # --- węzły ----------------------------------------------------------------------------

    def visit_Assign(self, node: ast.Assign) -> None:
        self.visit(node.value)
        leaves = [leaf for t in node.targets for leaf in _flatten(t)]
        for leaf in leaves:
            self._mutation_target(leaf, node.lineno)
        self._bind(leaves, node.value)

    def visit_AnnAssign(self, node: ast.AnnAssign) -> None:
        if node.value is not None:
            self.visit(node.value)
            for leaf in _flatten(node.target):
                self._mutation_target(leaf, node.lineno)
            self._bind(_flatten(node.target), node.value)

    def visit_AugAssign(self, node: ast.AugAssign) -> None:
        self.visit(node.value)
        for leaf in _flatten(node.target):
            self._mutation_target(leaf, node.lineno)

    def visit_Delete(self, node: ast.Delete) -> None:
        for target in node.targets:
            for leaf in _flatten(target):
                self._mutation_target(leaf, node.lineno)

    def visit_For(self, node: ast.For) -> None:
        self.visit(node.iter)
        self._bind(_flatten(node.target), node.iter)
        for stmt in node.body + node.orelse:
            self.visit(stmt)

    def visit_Call(self, node: ast.Call) -> None:
        func = node.func
        if isinstance(func, ast.Attribute) and func.attr in _MUTATORS:
            self._flag(node.lineno, self.alias(func.value))
        self.generic_visit(node)

    def _scope(self, node: ast.FunctionDef | ast.AsyncFunctionDef) -> None:
        inner = _Scan(self.fields, self.tainted)
        for stmt in node.body:
            inner.visit(stmt)
        self.found.extend(inner.found)

    def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
        self._scope(node)

    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> None:
        self._scope(node)


def _writes_in_source(source: str, fields: set[str]) -> list[tuple[int, str]]:
    scan = _Scan(fields)
    scan.visit(ast.parse(source))
    return sorted(set(scan.found))


def _writes(path: Path, fields: set[str]) -> list[tuple[int, str]]:
    return _writes_in_source(path.read_text(encoding="utf-8-sig"), fields)  # -sig: BOM


def _setattr_calls(path: Path) -> list[int]:
    tree = ast.parse(path.read_text(encoding="utf-8-sig"))
    return [
        node.lineno
        for node in ast.walk(tree)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "setattr"
    ]


def test_pola_stanu_zmienia_tylko_modul_wlasciciel() -> None:
    violations: list[str] = []
    for path in sorted(SRC.rglob("*.py")):
        rel = path.relative_to(SRC).as_posix()
        for lineno, field in _writes(path, set(OWNERS)):
            if rel not in OWNERS[field]:
                violations.append(f"{rel}:{lineno} zmienia '{field}' poza {sorted(OWNERS[field])}")
    assert not violations, "Naruszenie punktu centralnego:\n" + "\n".join(violations)


def test_setattr_tylko_w_dozwolonych_modulach() -> None:
    violations = [
        f"{path.relative_to(SRC).as_posix()}:{lineno} używa setattr()"
        for path in sorted(SRC.rglob("*.py"))
        if path.relative_to(SRC).as_posix() not in _SETATTR_ALLOWED
        for lineno in _setattr_calls(path)
    ]
    assert not violations, (
        "setattr() może obejść punkt centralny (nazwa pola jest zmienna):\n" + "\n".join(violations)
    )


# --- test samego strażnika: musi łapać wszystkie formy zmiany i nie krzyczeć na kopie/odczyty ----

_FIELDS = {"space_units", "trade_goods"}


def _hits(source: str) -> list[str]:
    return [field for _, field in _writes_in_source(source, _FIELDS)]


def test_straznik_lapie_przypisania_krotki_i_mutacje() -> None:
    assert _hits("def f(p):\n    p.trade_goods -= 1\n") == ["trade_goods"]
    assert _hits("def f(p):\n    p.a, p.trade_goods = 1, 2\n") == ["trade_goods"]
    assert _hits("def f(s):\n    s.space_units['p'] = {}\n") == ["space_units"]
    assert _hits("def f(s):\n    del s.space_units['p']\n") == ["space_units"]
    assert _hits("def f(s):\n    s.space_units.pop('p', None)\n") == ["space_units"]


def test_straznik_lapie_aliasy() -> None:
    alias_get = "def f(s):\n    u = s.space_units.get('p', {})\n    u['x'] = 1\n"
    assert _hits(alias_get) == ["space_units"]
    alias_loop = (
        "def f(s):\n    for pid, by in s.space_units.items():\n        by['x'] -= 1\n"
    )
    assert _hits(alias_loop) == ["space_units"]
    alias_chain = "def f(s):\n    a = s.space_units['p']\n    b = a\n    b.pop('x', None)\n"
    assert _hits(alias_chain) == ["space_units"]
    call_receiver = "def f(s):\n    s.space_units.get('p', {}).pop('x', None)\n"
    assert _hits(call_receiver) == ["space_units"]


def _payment_pick_loops(path: Path) -> list[int]:
    return _payment_pick_loops_in_source(path.read_text(encoding="utf-8-sig"))


def _payment_pick_loops_in_source(source: str) -> list[int]:
    """Lines of descending ``for x in sorted(...)`` loops that accumulate the loop item
    (``append``/``extend``/``+=``) behind a ``<``/``<=``/``>``/``>=`` guard - the shape of a
    largest-first payment pick outside ``core/payment.py`` (T-0910 attempt 2).

    Limits (as far as a simple source check tells): only a direct ``for`` over a
    ``sorted(...)`` call whose key negates a value or that passes ``reverse=True``, with the
    loop variable itself accumulated in the body behind a comparison guard. It misses
    comprehensions, ``while`` loops, picks delegated to helpers, accumulation through an
    alias or a subscript, and guards written without a comparison - false negatives are
    possible; a descending loop that merely collects (no guard) is not flagged.
    """
    tree = ast.parse(source)
    hits: list[int] = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.For) or not isinstance(node.iter, ast.Call):
            continue
        call = node.iter
        if not (isinstance(call.func, ast.Name) and call.func.id == "sorted"):
            continue
        key = next((kw.value for kw in call.keywords if kw.arg == "key"), None)
        reverse = next((kw.value for kw in call.keywords if kw.arg == "reverse"), None)
        descending = (
            isinstance(reverse, ast.Constant) and reverse.value is True
        ) or (
            isinstance(key, ast.Lambda)
            and any(isinstance(n, ast.UnaryOp) and isinstance(n.op, ast.USub)
                    for n in ast.walk(key))
        )
        if not descending:
            continue
        target_names = {n.id for n in ast.walk(node.target) if isinstance(n, ast.Name)}
        appends_target = False
        guards_on_total = False
        for sub in ast.walk(node):
            if (
                isinstance(sub, ast.Call)
                and isinstance(sub.func, ast.Attribute)
                and sub.func.attr in ("append", "extend")
                and sub.args
                and target_names & {n.id for n in ast.walk(sub.args[0]) if isinstance(n, ast.Name)}
            ):
                appends_target = True
            if (
                isinstance(sub, ast.AugAssign)
                and isinstance(sub.op, ast.Add)
                and target_names & {n.id for n in ast.walk(sub.value) if isinstance(n, ast.Name)}
            ):
                appends_target = True
            if isinstance(sub, ast.Compare) and any(
                isinstance(op, (ast.GtE, ast.Gt, ast.LtE, ast.Lt)) for op in sub.ops
            ):
                guards_on_total = True
        if appends_target and guards_on_total:
            hits.append(node.lineno)
    return hits


_TG_COUNT_CALLS = frozenset(
    {"spendable_trade_goods", "affordable_trade_goods", "payable_trade_goods"}
)


def _tg_call_names(tree: ast.AST) -> frozenset[str]:
    """Trade-good-count call names in this source, including import aliases."""
    names = set(_TG_COUNT_CALLS)
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            for alias in node.names:
                if alias.name in _TG_COUNT_CALLS:
                    names.add(alias.asname or alias.name)
    return frozenset(names)


def _is_tg_count_call(node: ast.AST, names: frozenset[str]) -> bool:
    return isinstance(node, ast.Call) and (
        (isinstance(node.func, ast.Attribute) and node.func.attr in _TG_COUNT_CALLS)
        or (isinstance(node.func, ast.Name) and node.func.id in names)
    )


def _has_worth(node: ast.AST, worth_vars: frozenset[str]) -> bool:
    return any(
        (isinstance(n, ast.Attribute) and n.attr in {"trade_good_value", "tradeGoodValue"})
        or (isinstance(n, ast.Name) and n.id in worth_vars | {"trade_good_value", "tg_value"})
        or (isinstance(n, ast.Constant) and n.value in {"tradeGoodValue", "trade_good_value"})
        for n in ast.walk(node)
    )


def _is_planet_sum(node: ast.AST, planet_vars: frozenset[str]) -> bool:
    """``sum(<dict>.values())`` (not a generator count), or a variable holding one."""
    return any(
        (isinstance(n, ast.Name) and n.id in planet_vars)
        or (
            isinstance(n, ast.Call)
            and isinstance(n.func, ast.Name)
            and n.func.id == "sum"
            and bool(n.args)
            and isinstance(n.args[0], ast.Call)
            and isinstance(n.args[0].func, ast.Attribute)
            and n.args[0].func.attr == "values"
        )
        for n in ast.walk(node)
    )


def _raw_tg_sums_in_source(source: str) -> list[int]:
    """Lines adding a RAW trade-good count to a ready-planet value sum (T-0913 attempt 2).

    Flags ``sum(ready.values()) + spendable_trade_goods(...)`` and the same with the planet
    sum or the trade-good count held in a variable (plain or annotated assignment), attribute
    calls, direct imports and aliased imports. A count multiplied by the trade-good value in
    the same addition - inline ``* trade_good_value`` or through a ``worth`` variable - is
    the correct form and is not flagged; a generator count (``sum(1 for ...)`` - separate
    payments, Omniopiares) is not a planet-value sum.
    """
    tree = ast.parse(source)
    names = _tg_call_names(tree)
    hits: list[int] = []
    for func in (n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)):
        tg_vars: set[str] = set()
        planet_vars: set[str] = set()
        worth_vars: set[str] = set()
        for sub in ast.walk(func):
            targets: list[ast.expr] = []
            value: ast.expr | None = None
            if isinstance(sub, ast.Assign):
                targets, value = list(sub.targets), sub.value
            elif isinstance(sub, ast.AnnAssign) and sub.value is not None:
                targets, value = [sub.target], sub.value
            if value is None:
                continue
            held = {n.id for t in targets for n in ast.walk(t) if isinstance(n, ast.Name)}
            if _is_tg_count_call(value, names):
                tg_vars.update(held)
            if _is_planet_sum(value, frozenset()):
                planet_vars.update(held)
            if isinstance(value, ast.Call) and _has_worth(value, frozenset()):
                worth_vars.update(held)
        tg_frozen, planet_frozen, worth_frozen = (
            frozenset(tg_vars),
            frozenset(planet_vars),
            frozenset(worth_vars),
        )
        for node in ast.walk(func):
            if not (isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add)):
                continue
            if not _is_planet_sum(node, planet_frozen):
                continue

            def _raw(
                expr: ast.AST,
                aliases: frozenset[str],
                worths: frozenset[str],
                under_worth: bool = False,
            ) -> bool:
                if (
                    isinstance(expr, ast.BinOp)
                    and isinstance(expr.op, ast.Mult)
                    and _has_worth(expr, worths)
                ):
                    under_worth = True
                if isinstance(expr, ast.Call) and _is_tg_count_call(expr, names):
                    return not under_worth
                if isinstance(expr, ast.Name) and expr.id in aliases:
                    return not under_worth
                return any(
                    _raw(child, aliases, worths, under_worth)
                    for child in ast.iter_child_nodes(expr)
                )

            if _raw(node, tg_frozen, worth_frozen):
                hits.append(node.lineno)
    return sorted(set(hits))


def _raw_tg_sums(path: Path) -> list[int]:
    return _raw_tg_sums_in_source(path.read_text(encoding="utf-8-sig"))


def test_raw_trade_good_sum_tylko_w_centralnym_miejscu() -> None:
    """T-0913 guard (43.1a): no module outside ``src/core/payment.py`` adds a raw trade-good
    count to a ready-planet sum for a resources/influence cost (Mirror Computing counts 2)."""
    violations: list[str] = []
    for root in (SRC / "core", SRC / "engine"):
        for path in sorted(root.rglob("*.py")):
            rel = path.relative_to(SRC).as_posix()
            if rel == "core/payment.py":
                continue
            for lineno in _raw_tg_sums(path):
                violations.append(
                    f"{rel}:{lineno} dodaje surowe trade goods do sumy planet"
                    " (pominiety mnoznik trade_good_value)"
                )
    assert not violations, "Surowa suma trade goods poza payment.py:\n" + "\n".join(violations)


def test_raw_trade_good_sum_guard_selftest() -> None:
    direct = (
        "def f(state, registry, pid):\n"
        "    ready = payment.ready_planet_values(state, registry, pid, 'resources')\n"
        "    return sum(ready.values()) + economy.spendable_trade_goods(state, pid) >= 6\n"
    )
    alias = (
        "def f(state, registry, pid):\n"
        "    spendable = economy.spendable_trade_goods(state, pid)\n"
        "    return sum(ready.values()) + spendable >= 5\n"
    )
    imported = (
        "def f(state, registry, pid):\n"
        "    return sum(ready.values()) + affordable_trade_goods(state, pid) >= 4\n"
    )
    multiplied = (
        "def f(state, registry, pid):\n"
        "    return sum(ready.values()) + economy.spendable_trade_goods(state, pid)"
        " * payment.trade_good_value(state, pid) >= 6\n"
    )
    separate = (
        "def f(state, registry, pid):\n"
        "    return sum(1 for v in ready.values() if v >= 1)"
        " + economy.spendable_trade_goods(state, pid)\n"
    )
    tg_as_such = (
        "def f(state, pid):\n"
        "    return economy.spendable_trade_goods(state, pid) >= 2\n"
    )
    assert _raw_tg_sums_in_source(direct) == [3]
    assert _raw_tg_sums_in_source(alias) == [3]
    assert _raw_tg_sums_in_source(imported) == [2]
    assert _raw_tg_sums_in_source(multiplied) == []
    assert _raw_tg_sums_in_source(separate) == []
    assert _raw_tg_sums_in_source(tg_as_such) == []
    held_sum = (
        "def f(state, pid):\n"
        "    total = sum(ready.values())\n"
        "    return total + economy.spendable_trade_goods(state, pid) >= 6\n"
    )
    worth_var = (
        "def f(state, pid):\n"
        "    worth = payment.trade_good_value(state, pid)\n"
        "    return sum(ready.values()) + economy.spendable_trade_goods(state, pid) * worth >= 6\n"
    )
    alias_import = (
        "from src.core.economy import spendable_trade_goods as spend_now\n"
        "def f(state, pid):\n"
        "    return sum(ready.values()) + spend_now(state, pid) >= 6\n"
    )
    annotated = (
        "def f(state, pid):\n"
        "    spendable: int = economy.spendable_trade_goods(state, pid)\n"
        "    return sum(ready.values()) + spendable >= 5\n"
    )
    assert _raw_tg_sums_in_source(held_sum) == [3]
    assert _raw_tg_sums_in_source(worth_var) == []
    assert _raw_tg_sums_in_source(alias_import) == [3]
    assert _raw_tg_sums_in_source(annotated) == [3]


def test_payment_pick_tylko_w_centralnym_miejscu() -> None:
    """T-0910 guard (43.1a): no module outside ``src/core/payment.py`` picks planets for
    a payment with a largest-first loop of its own (as far as this source check tells)."""
    violations: list[str] = []
    for root in (SRC / "core", SRC / "engine"):
        for path in sorted(root.rglob("*.py")):
            rel = path.relative_to(SRC).as_posix()
            if rel == "core/payment.py":
                continue
            for lineno in _payment_pick_loops(path):
                violations.append(f"{rel}:{lineno} ma wlasna petle wyboru planet do platnosci")
    assert not violations, (
        "Wlasny wybor planet do platnosci poza payment.py:\n" + "\n".join(violations)
    )


def test_payment_pick_guard_selftest() -> None:
    """Attempt 2: the guard catches reverse=True, extend and += forms, and does not flag
    a descending loop that is no payment pick (collecting names, no guard)."""
    reverse_form = (
        "def f(values, need):\n"
        "    picked, paid = [], 0\n"
        "    for planet, value in sorted(values.items(), key=lambda kv: kv[1], reverse=True):\n"
        "        if paid >= need:\n"
        "            break\n"
        "        picked.append(planet)\n"
        "        paid += value\n"
        "    return picked\n"
    )
    extend_form = (
        "def f(values, need):\n"
        "    picked, paid = [], 0\n"
        "    for planet in sorted(values, key=lambda p: -values[p]):\n"
        "        if paid >= need:\n"
        "            break\n"
        "        picked.extend([planet])\n"
        "        paid += values[planet]\n"
        "    return picked\n"
    )
    plus_form = (
        "def f(values, need):\n"
        "    picked, paid = [], 0\n"
        "    for planet in sorted(values, key=lambda p: -values[p]):\n"
        "        if paid >= need:\n"
        "            break\n"
        "        picked += [planet]\n"
        "        paid += values[planet]\n"
        "    return picked\n"
    )
    not_a_payment = (
        "def f(names):\n"
        "    out = []\n"
        "    for name in sorted(names, reverse=True):\n"
        "        out.append(name)\n"
        "    return out\n"
    )
    assert _payment_pick_loops_in_source(reverse_form) == [3]
    assert _payment_pick_loops_in_source(extend_form) == [3]
    assert _payment_pick_loops_in_source(plus_form) == [3]
    assert _payment_pick_loops_in_source(not_a_payment) == []


def test_straznik_nie_krzyczy_na_odczyty_i_kopie() -> None:
    assert _hits("def f(s):\n    return s.space_units.get('p', {}).get('x', 0)\n") == []
    copy = "def f(s):\n    u = dict(s.space_units.get('p', {}))\n    u['x'] = 1\n"
    assert _hits(copy) == []
    rebound = (
        "def f(s):\n    u = s.space_units.get('p', {})\n    u = []\n    u.append(1)\n"
    )
    assert _hits(rebound) == []
    assert _hits("def f(s):\n    n = len(s.space_units)\n    n += 1\n") == []

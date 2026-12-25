"""Wejścia decyzji gracza dla ofert (RULES.md 56): opis, wykrycie braku wyboru, walidacja.

Ten sam format opisu co formularz kart akcji (``hooks/action_card_inputs``): ``choice`` (jedna
opcja), ``multi`` (min..max opcji), ``pairs`` (moving "take X, put it in Y"), ``number``.
Frontend renderuje je wspólnym polem formularza, a silnik NIGDY nie wybiera za gracza: jeśli
wybór jest realny, powstaje oferta i gracz decyduje.
Auto-rozstrzygnięcie wolno tylko wtedy, gdy każde wejście ma dokładnie jedną legalną odpowiedź.

Moduł jest liściem (bez importów silnika), więc korzystają z niego ``triggers`` i ``hooks``.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from src.core import spend_scope

Input = dict[str, Any]


def option(
    value: Any,
    label: str,
    option_id: str | None = None,
    meta: dict[str, Any] | None = None,
    ref: tuple[str, str | int] | None = None,
) -> dict[str, Any]:
    """Opcja wejścia: ``id`` unikalne w obrębie wejścia, ``value`` trafia do parametrów hooka.

    ``meta`` = dane strukturalne dla graficznych formularzy (np. Transit Diodes: system, strefa,
    typ i liczba jednostek); silnik ich nie waliduje, UI może je pokazać zamiast etykiety.
    ``ref`` = ``(rodzaj, id)`` komponentu gry, którego dotyczy opcja (``REF_KINDS``): UI pokazuje
    jego pełny tekst i kartę po kliknięciu - gdy ``value`` nie jest gołym id (prefiks, inicjatywa).
    """
    result: dict[str, Any] = {
        "id": str(value) if option_id is None else option_id, "value": value, "label": label
    }
    if meta is not None or ref is not None:
        result["meta"] = with_ref(meta, ref)
    return result


# Rodzaje odnośników zrozumiałe dla UI (``frontend/src/domains/offers/optionRefs.ts``).
REF_KINDS = frozenset({
    "strategy", "relic", "tech", "breakthrough", "agenda", "objective", "actionCard",
    "promissory", "leader", "planet", "explore", "plot",
})


def with_ref(meta: dict[str, Any] | None, ref: tuple[str, str | int] | None) -> dict[str, Any]:
    """Kopia ``meta`` z odnośnikiem ``ref`` do komponentu gry (``None`` = bez zmian)."""
    result = dict(meta or {})
    if ref is not None:
        kind, ref_id = ref
        if kind not in REF_KINDS:
            raise ValueError(f"Unknown option ref kind {kind!r}.")
        result["ref"] = {"kind": kind, "id": str(ref_id)}
    return result


# --- Form structure: "A or B" branches and dependent fields -----------------------------------
#
# A component that says "do A OR do B" is ONE decision, not two required fields each with a
# "Do not ..." option. A field that only matters after an earlier answer ("place a mech" ->
# "on which planet") stays hidden until that answer is given. Both live in the schema, so the
# UI, the validator, the playability gate and the bots read the same structure.

Condition = dict[str, Any]


def when_in(key: str, *values: Any) -> Condition:
    """Field applies only when the EARLIER field ``key`` is answered with one of ``values``."""
    return {"key": key, "in": list(values)}


def when_not_in(key: str, *values: Any) -> Condition:
    """Field applies only when the earlier field ``key`` is answered and NOT with ``values``
    (e.g. hide "home planet for the mech" after "Do not place a mech" = ``None``)."""
    return {"key": key, "not_in": list(values)}


def when_count_gte(key: str, count: int) -> Condition:
    """Field applies only when the earlier field ``key`` holds at least ``count`` picks (a
    ``multi`` answer's length, a ``number`` answer's value) - e.g. "planet for ground force 2"
    only after 2 ground forces were selected."""
    return {"key": key, "min_count": int(count)}


def _answer_count(value: Any) -> int:
    if isinstance(value, list):
        return len(value)
    if isinstance(value, int) and not isinstance(value, bool):
        return value
    return 1 if _answered(value) else 0


def exclusive_group(name: str, *items: Input) -> list[Input]:
    """Marks ``items`` as the branches of one "A or B" decision: exactly one is answered, the
    others are omitted from the parameters (the UI clears them when a branch is picked).

    Branches without options are dropped; a lone remaining branch stays a plain field. When
    every branch is empty the first one is kept, so the playability gate sees no legal answer."""
    present = [item for item in items if item.get("options")]  # choice / multi branches
    if len(present) > 1:
        for item in present:
            item["exclusive"] = name
    return present or list(items[:1])


def sum_group(name: str, total: int, items: list[Input]) -> list[Input]:
    """Marks ``number`` inputs that must add up to ``total`` (e.g. redistributing command tokens).

    The form itself cannot express "the three pools add up to 3" with per-field ``min``/``max``
    alone, so ``minimal_params`` fills such a group evenly after the first pass. Without this the
    bots tried an all-zeros distribution, which the effect rejects (``lead_rider``,
    Predictive Intelligence).
    """
    for item in items:
        item["sum"] = name
        item["sum_total"] = int(total)
    return items


def _scoped(item: Input, exclusive: str | None, when: Condition | None) -> Input:
    if exclusive:
        item["exclusive"] = exclusive
    if when is not None:
        item["when"] = when
    return item


def _answered(value: Any) -> bool:
    return value is not None and value != []


def condition_met(item: Input, params: Mapping[str, Any]) -> bool:
    """Whether the ``when`` condition of ``item`` holds for the (cleaned) earlier answers."""
    cond = item.get("when")
    if not cond:
        return True
    key = cond.get("key")
    if key not in params:
        return False
    value = params[key]
    if "in" in cond:
        return bool(value in cond["in"])
    if "not_in" in cond:
        return bool(value not in cond["not_in"])
    if "min_count" in cond:
        return _answer_count(value) >= int(cond["min_count"])
    return _answered(value)


def choice(
    key: str,
    label: str,
    options: list[dict[str, Any]],
    hint: str = "",
    *,
    always: bool = False,
    auto: Any = None,
    optional: bool = False,
    exclusive: str | None = None,
    when: Condition | None = None,
) -> Input:
    """Wejście „wybierz jedną opcję”.

    ``exclusive`` / ``when`` - see ``exclusive_group`` / ``when_in``: a branch of an "A or B"
    decision, or a field that only applies after an earlier answer.

    ``optional=True`` - pole wolno pominąć (brak klucza w parametrach), np. cel dla 2. jednostki,
    gdy gracz wybrał tylko jedną; efekt sam sprawdza, czy potrzebna wartość jest podana.

    ``always=True`` - gracz widzi decyzję NAWET przy jednej legalnej opcji (efekt obowiązkowy,
    o którym ma wiedzieć, np. trafienie Magen Defense Grid), zamiast cichego zastosowania.
    ``auto`` = wartość opcji „Auto”: WYŁĄCZNIE dla decyzji w walce i przy wydawaniu/płatnościach
    (decyzja użytkownika 2026-11-27; każdy inny wybór - cel na mapie, karta, jednostka, gracz,
    żeton, kolejność, akcja - jest ręczny, bez „Auto”). UI pokazuje przycisk „Auto”, brak
    odpowiedzi (pominięte pole) = ta opcja. Musi być wśród opcji.
    """
    item: Input = {
        "key": key, "kind": "choice", "label": label, "options": options,
        "merge": False, "hint": hint, "always": always,
    }
    if auto is not None and any(o["value"] == auto for o in options):
        item["auto"] = auto
    if optional:
        item["optional"] = True
    return _scoped(item, exclusive, when)


def multi(
    key: str,
    label: str,
    options: list[dict[str, Any]],
    minimum: int,
    maximum: int,
    hint: str = "",
    *,
    auto: list[Any] | None = None,
    exclusive: str | None = None,
    when: Condition | None = None,
) -> Input:
    """Wejście „wybierz od ``minimum`` do ``maximum`` opcji”.

    ``auto`` = option values the "Auto" button picks - ONLY for spending and combat decisions;
    an omitted field means the same."""
    item: Input = {
        "key": key, "kind": "multi", "label": label, "options": options,
        "min": minimum, "max": maximum, "hint": hint,
    }
    if auto is not None:
        item["auto"] = list(auto)
    return _scoped(item, exclusive, when)


def source_capacity(option: Mapping[str, Any]) -> int:
    """How many times a ``pairs`` source option may be used: ``meta.count``, but at least 1.

    A stack option (Transit Diodes: "Infantry on Ares (101) x2") stands for several ground
    forces, so the same source id may be picked once per item. An option without ``count`` is
    one item (the Al'raith Ix Ianovar ingress token, a single ground force of Mercer).
    """
    meta = option.get("meta") or {}
    try:
        count = int(meta.get("count", 1))
    except (TypeError, ValueError):
        return 1
    return max(1, count)


def pairs(
    key: str,
    label: str,
    sources: list[dict[str, Any]],
    targets: list[dict[str, Any]],
    minimum: int,
    maximum: int,
    *,
    source_label: str,
    target_label: str,
    distinct_sources: bool = True,
    distinct_targets: bool = True,
    hint: str | None = None,
    when: Condition | None = None,
) -> Input:
    """Input "take X, put it in Y" - one pair at a time, the way it is done at the table.

    ``sources`` / ``targets`` = option lists like ``multi`` (``option`` with ``meta`` holding
    ``position`` or ``planet``), ``source_label`` / ``target_label`` name the UI step
    ("Pick an ingress token to move" / "Place it in a gravity rift"). The answer is a list of
    pairs ``"<source id>><target id>"`` (``MOVE_SEP``); ``distinct_*`` keeps one element from
    appearing twice. A source option that is a STACK (Transit Diodes: ``meta.count`` > 1) may be
    used up to its ``count`` (``source_capacity``) instead of once. The UI draws every pair as a
    "source → target" row with removal (``frontend/src/domains/offers/PairsField.tsx``); the count
    and validity of pairs are checked by ``validate_params`` like any other input."""
    item: Input = {
        "key": key, "kind": "pairs", "label": label,
        "sources": list(sources), "targets": list(targets),
        "min": minimum, "max": maximum,
        "sourceLabel": source_label, "targetLabel": target_label,
        "distinctSources": distinct_sources, "distinctTargets": distinct_targets,
        "hint": hint or "",
    }
    return _scoped(item, None, when)


def number(
    key: str,
    label: str,
    minimum: int,
    maximum: int,
    hint: str = "",
    meta: dict[str, Any] | None = None,
    *,
    auto: int | None = None,
    when: Condition | None = None,
) -> Input:
    """Wejście liczbowe. ``meta = route_meta(...)`` = ile jednostek przenieść z planety na planetę:
    UI zbiera takie wejścia w jeden wybór NA MAPIE (źródło, potem cel), nie listę stepperów.

    ``auto`` = sensowna wartość domyślna - WYŁĄCZNIE dla wydawania (trade goods, płatność) i walki
    (decyzja użytkownika 2026-11-27): UI wstawia ją od razu i pokazuje przycisk „Auto”; brak
    odpowiedzi (pominięte pole) = ta wartość. Bez ``auto`` pole startuje od ``minimum``."""
    item: Input = {"key": key, "kind": "number", "label": label, "min": minimum, "max": maximum,
                   "hint": hint}
    if meta is not None:
        item["meta"] = meta
    if auto is not None:
        item["auto"] = max(minimum, min(maximum, auto))
    return _scoped(item, None, when)


def hit_number(
    key: str,
    label: str,
    maximum: int,
    *,
    unit: str,
    part: str,
    count: int,
    damaged: int,
    total: int,
    weight: int = 1,
    priority: int = 0,
    minimum: int = 0,
) -> Input:
    """A ``number`` input of an "assign exactly N hits" form (T-0227).

    ``unit`` = the unit bank the field belongs to - one ``battle.plan_losses`` call per bank
    (a planet+type for Sh'val, a type for Impulse Core); ``part`` = which part of the loss
    assignment it counts (``sustain`` / ``destroy`` / ``destroy_damaged``); ``count`` and
    ``damaged`` describe that bank, ``weight`` (Sustain Damage) how many hits one sustain use
    cancels, ``priority`` orders banks for the bot (a rule that says "these units first").
    The bot reads ``hits`` to build ONE legal distribution of ``total`` hits: the fields
    cannot be filled independently (a unit that used Sustain Damage can no longer be
    destroyed as undamaged), so the coupling travels with the form.
    """
    item = number(key, label, minimum, maximum)
    item["hits"] = {
        "total": int(total),
        "unit": str(unit),
        "part": part,
        "count": int(count),
        "damaged": int(damaged),
        "weight": int(weight),
        "priority": int(priority),
    }
    return item


def route_meta(source: str, destination: str, base_type: str = "infantry") -> dict[str, Any]:
    """Wejście liczbowe = przeniesienie ``base_type`` z planety ``source`` na ``destination``."""
    return {"from": source, "to": destination, "unit": base_type}


MOVE_SEP = ">"  # wartość opcji ruchu: ``<id jednostki>><cel>``


def unit_moves(
    key: str,
    label: str,
    units: list[dict[str, Any]],
    destinations: list[str],
    hint: str = "",
    *,
    destination_names: Mapping[str, str] | None = None,
    cargo_ships: list[dict[str, Any]] | None = None,
) -> Input:
    """Ruch jednostek z efektu (bohater, przełom, karta) jako PRZECIĄGANIE NA MAPIE.

    ``units`` = opcje egzemplarzy (``option(id, nazwa, meta=unit_at(..., position=...))``),
    ``destinations`` = systemy, do których wolno je przenieść. Wejście to zwykłe ``multi``
    (walidacja, auto-rozstrzygnięcie bez zmian) z opcjami „jednostka -> cel”; UI
    (``frontend/src/domains/offers/UnitMovesField.tsx``) rysuje je jak ruch taktyczny: gracz
    przeciąga jednostki na świecący system, linia trasy na mapie, −/+ w oknie (decyzja
    użytkownika 2026-11-18: ruch zawsze jak ruch, nigdy sloty „Destination N”).
    Jedna jednostka może trafić tylko do jednego celu - pilnuje tego efekt przy parsowaniu.

    Optional ``destination_names`` names systems in labels (Ahk Ravin's transport question)
    and ``cargo_ships`` attaches its per-ship sections (``item["cargo"]``); without them the
    output stays exactly the plain ``unit_moves`` form.
    """
    names = destination_names or {}
    options: list[dict[str, Any]] = []
    for unit in units:
        meta = dict(unit.get("meta") or {})
        source = str(meta.get("position") or "")
        for dest in destinations:
            if dest == source:
                continue
            options.append(option(
                f"{unit['value']}{MOVE_SEP}{dest}", f"{unit['label']} to {names.get(dest, dest)}",
                meta={**meta, "move": {"unit": str(unit["value"]), "from": source, "to": dest}},
            ))
    hint = hint or "Click a glowing system, choose units, then click the destination (or drag)."
    item = multi(key, label, options, 0, len(units), hint)
    if cargo_ships is not None:
        item["cargo"] = {"ships": list(cargo_ships)}
    return item


def split_pair(value: str) -> tuple[str, str]:
    """``"<source>><target>"`` -> ``(source, target)``; ``ValueError`` if a side is missing."""
    source, sep, target = str(value).rpartition(MOVE_SEP)
    if not sep or not source or not target:
        raise ValueError(f"Invalid pair {value!r}.")
    return source, target


def split_move(value: str) -> tuple[str, str]:
    """``"<id jednostki>><cel>"`` -> ``(id jednostki, cel)``."""
    return split_pair(value)


def research(key: str, label: str, view: dict[str, Any], hint: str = "") -> Input:
    """Wejście „zbadaj technologię”: UI otwiera okno badania (drzewo + płatność) z ``view``
    (``strategy_cards.technology.research_view``). Odpowiedź to słownik ``{tech, skips, planets,
    trade_goods}`` (``tech: None`` = rezygnacja); waliduje ją efekt (``core/research_offer``)."""
    return {"key": key, "kind": "research", "label": label, "research": view, "hint": hint}


def info(
    key: str, label: str, options: list[dict[str, Any]], hint: str = "", *, show: bool = False
) -> Input:
    """Wejście INFORMACYJNE (bez wyboru): UI pokazuje tylko ``label``/``hint``. ``options`` to
    legalne cele dla bramki zagrywalności (pusta lista = komponentu nie da się teraz zagrać),
    np. technologie do zbadania, gdy wybór pada dopiero PO zagraniu (Focused Research).

    ``show=True``: the UI also shows ``options`` as read-only chips (description on click) - the
    cards a player looks at (So Ata, Kyver - RULES.md 62.22)."""
    item: Input = {"key": key, "kind": "info", "label": label, "options": options, "hint": hint}
    if show:
        item["show"] = True
    return item


def needs_player(inputs: list[Input]) -> bool:
    """Czy gracz ma realny wybór (więcej niż jedna legalna odpowiedź w którymkolwiek wejściu)."""
    if any(item.get("exclusive") for item in inputs):
        return True  # "A or B" = at least two answers
    for item in inputs:
        kind = item.get("kind")
        options = item.get("options", [])
        if kind == "choice" and (len(options) > 1 or (item.get("always") and options)):
            return True
        if kind == "multi" and len(options) > int(item.get("min", 0)):
            return True
        if kind == "pairs" and _pair_answers(item) > 1:
            return True
        if kind == "research":
            return True
        if kind == "number" and int(item.get("max", 0)) > int(item.get("min", 0)):
            return True
    return False


def single_params(inputs: list[Input]) -> dict[str, Any]:
    """Parametry, gdy NIE ma wyboru (``needs_player`` = False): jedyna legalna odpowiedź."""
    params: dict[str, Any] = {}
    for item in inputs:
        if not condition_met(item, params):
            continue
        kind = item.get("kind")
        options = item.get("options", [])
        if kind == "choice" and options:
            params[item["key"]] = options[0]["value"]
        elif kind == "multi":
            params[item["key"]] = [o["value"] for o in options[: int(item.get("min", 0))]]
        elif kind == "pairs":
            params[item["key"]] = _pairs_up_to(item, int(item.get("min", 0)))
        elif kind == "number":
            params[item["key"]] = int(item.get("auto") or item.get("min") or 0)
    return params


def validate_params(inputs: list[Input], params: Mapping[str, Any]) -> dict[str, Any]:
    """Sprawdza odpowiedź gracza względem legalnych opcji; zwraca oczyszczone parametry.

    Raises:
        ValueError: Brak wartości, wartość spoza opcji, zła liczba wyborów, liczba poza zakresem.
    """
    cleaned: dict[str, Any] = {}
    groups = _exclusive_answers(inputs, params)
    for item in inputs:
        key = str(item["key"])
        kind = item.get("kind")
        label = str(item.get("label", key))
        if not condition_met(item, cleaned):
            continue  # dependent field whose condition does not hold: ignored
        group = item.get("exclusive")
        if group and groups[str(group)] != key:
            continue  # another branch of the "A or B" decision was answered
        if kind == "choice":
            allowed = [o["value"] for o in item.get("options", [])]
            if key not in params and "auto" in item:
                params = {**params, key: item["auto"]}  # pominięte pole = wartość „Auto”
            if key not in params and item.get("optional"):
                continue  # pole opcjonalne pominięte
            if key not in params or params[key] not in allowed:
                raise ValueError(f"Choose a valid option for: {label}.")
            cleaned[key] = params[key]
        elif kind == "multi":
            raw = params.get(key)
            if raw is None and "auto" in item:
                raw = list(item["auto"])  # an omitted field = "Auto"
            if raw is None and int(item.get("min", 0)) == 0:
                raw = []  # wybór opcjonalny pominięty = pusta lista
            if not isinstance(raw, list):
                raise ValueError(f"Choose the options for: {label}.")
            allowed = [o["value"] for o in item.get("options", [])]
            if any(value not in allowed for value in raw):
                raise ValueError(f"Invalid selection for: {label}.")
            if not int(item.get("min", 0)) <= len(raw) <= _maximum(item, cleaned, len(allowed)):
                raise ValueError(f"Wrong number of choices for: {label}.")
            cleaned[key] = raw
        elif kind == "pairs":
            raw = params.get(key)
            if raw is None and int(item.get("min", 0)) == 0:
                raw = []  # an omitted optional field = empty list
            if not isinstance(raw, list) or not all(isinstance(v, str) for v in raw):
                raise ValueError(f"Choose the pairs for: {label}.")
            sources = [str(o["value"]) for o in item.get("sources", [])]
            targets = [str(o["value"]) for o in item.get("targets", [])]
            if not int(item.get("min", 0)) <= len(raw) <= _maximum(item, cleaned, len(sources)):
                raise ValueError(f"Wrong number of pairs for: {label}.")
            capacity = {
                str(o["value"]): source_capacity(o) for o in item.get("sources", [])
            }
            used_sources: dict[str, int] = {}
            taken_targets: list[str] = []
            for value in raw:
                source, target = split_pair(value)
                if source not in sources or target not in targets:
                    raise ValueError(f"Invalid pair for: {label}.")
                used_sources[source] = used_sources.get(source, 0) + 1
                taken_targets.append(target)
            if int(item.get("distinctSources", True)) and any(
                used > capacity[source] for source, used in used_sources.items()
            ):
                raise ValueError(f"Use each source up to its count for: {label}.")
            if int(item.get("distinctTargets", True)) and (
                len(set(taken_targets)) != len(taken_targets)
            ):
                raise ValueError(f"Use each target once for: {label}.")
            cleaned[key] = raw
        elif kind == "research":
            value = params.get(key)
            if not isinstance(value, dict):
                raise ValueError(f"Choose a technology for: {label}.")
            cleaned[key] = value
        elif kind == "number":
            # Pominięte pole = wartość „Auto” (gdy jest), inaczej minimum - od niego startuje
            # stepper w UI (jak pominięty ``multi`` = pusta lista), to nie jest „Auto”.
            value = params.get(key, item.get("auto", item.get("min", 0)))
            if not isinstance(value, int) or isinstance(value, bool):
                raise ValueError(f"Enter a number for: {label}.")
            if not int(item.get("min", 0)) <= value <= _maximum(item, cleaned, 0):
                raise ValueError(f"The number for {label} is out of range.")
            cleaned[key] = value
    return cleaned


def _maximum(item: Input, cleaned: Mapping[str, Any], default: int) -> int:
    """``max`` of an input; ``baseMax`` while the player has not opted in to spend commodities as
    trade goods (``spend_forms``, RULES.md 62.25)."""
    if "baseMax" in item and not spend_scope.chosen(cleaned):
        return int(item["baseMax"])
    return int(item.get("max", default))


def _exclusive_answers(inputs: list[Input], params: Mapping[str, Any]) -> dict[str, str]:
    """``{group: key of its answered branch}`` for every "A or B" group in ``inputs``.

    Raises:
        ValueError: No branch, or more than one branch, of an "A or B" decision answered.
    """
    members: dict[str, list[Input]] = {}
    for item in inputs:
        if item.get("exclusive"):
            members.setdefault(str(item["exclusive"]), []).append(item)
    result: dict[str, str] = {}
    for group, items in members.items():
        answered = [str(i["key"]) for i in items if _answered(params.get(str(i["key"])))]
        if len(answered) != 1:
            labels = " or ".join(str(i.get("label", i["key"])) for i in items)
            raise ValueError(f"Choose exactly one of: {labels}.")
        result[group] = answered[0]
    return result


def _enough_options(item: Input) -> bool:
    if item.get("kind") == "pairs":
        need = int(item.get("min", 0))
        if need <= 0:
            return True
        sources = item.get("sources") or []
        targets = item.get("targets") or []
        if item.get("distinctSources", True):
            if sum(source_capacity(o) for o in sources) < need:
                return False
        elif not sources:
            return False
        if item.get("distinctTargets", True):
            return len(targets) >= need
        return bool(targets)
    options = item.get("options")
    if not isinstance(options, list):
        return True
    need = int(item.get("min", 0)) if item.get("kind") == "multi" else 1
    return len(options) >= need


def has_legal_answer(inputs: list[Input]) -> bool:
    """Czy każde wymagane wejście ma dość opcji, by dało się odpowiedzieć.

    An "A or B" group needs ONE branch with enough options; a dependent (``when``) field is not
    required up front - the controlling answer decides whether it applies at all."""
    groups: dict[str, bool] = {}
    for item in inputs:
        if item.get("when"):
            continue
        group = item.get("exclusive")
        if group:
            groups[str(group)] = groups.get(str(group), False) or _enough_options(item)
        elif not _enough_options(item):
            return False
    return all(groups.values())


def _pairs_up_to(item: Input, count: int) -> list[str]:
    """First ``count`` pairs of a ``pairs`` input, sources taken up to their capacity.

    Targets are distinct when the field says so; otherwise they cycle (two ground forces may go
    to the same planet). ``minimal_params`` / ``single_params`` rely on the answer being legal.
    """
    sources, targets = item.get("sources") or [], item.get("targets") or []
    if count <= 0 or not sources or not targets:
        return []
    distinct_sources = bool(item.get("distinctSources", True))
    distinct_targets = bool(item.get("distinctTargets", True))
    pairs: list[str] = []
    target_index = 0
    for option in sources:
        capacity = source_capacity(option) if distinct_sources else count
        for _ in range(capacity):
            if len(pairs) >= count:
                return pairs
            if distinct_targets:
                if target_index >= len(targets):
                    return pairs
                target = targets[target_index]
            else:
                target = targets[target_index % len(targets)]
            pairs.append(f"{option['value']}{MOVE_SEP}{target['value']}")
            target_index += 1
    return pairs


def _pair_answers(item: Input) -> int:
    """How many legal answers a ``pairs`` input has, capped at 2 (one vs several).

    Answers are unordered pair SETS, like ``_pairs_up_to``: the same pairs in a different order
    are one decision, not two. ``needs_player`` must still see a real choice even when
    ``min == max`` (e.g. "move 1 token" with two tokens and two rifts = FOUR answers): the
    engine never chooses the target for the player (RULES.md 56.1). Only exactly one answer may
    be applied automatically. A stack source (``meta.count`` > 1) can be used several times, so
    it multiplies the answers too.
    """
    sources = item.get("sources") or []
    targets = item.get("targets") or []
    minimum = int(item.get("min", 0))
    maximum = int(item.get("max", 0))
    distinct_sources = bool(item.get("distinctSources", True))
    distinct_targets = bool(item.get("distinctTargets", True))
    if not sources or not targets:
        return 1 if minimum == 0 else 0
    capacities = [
        source_capacity(option) if distinct_sources else maximum for option in sources
    ]
    total = 0
    for size in range(minimum, maximum + 1):
        total += _pair_sets_of_size_count(
            capacities, len(targets), size, distinct_sources, distinct_targets, 2 - total
        )
        if total > 1:
            return 2
    return total


def _pair_sets_of_size_count(
    capacities: list[int],
    target_count: int,
    size: int,
    distinct_sources: bool,
    distinct_targets: bool,
    cap: int,
) -> int:
    """Pair MULTISETS of exactly ``size``, counted until ``cap`` (each set once: index order).

    A target may repeat when ``distinct_targets`` is false (both ground forces onto one planet);
    a source may repeat up to its capacity when it is a stack.
    """
    width = target_count
    total = 0
    used_sources = [0] * len(capacities)
    used_targets: set[int] = set()

    def walk(start: int, left: int) -> None:
        nonlocal total
        if total >= cap:
            return
        if left == 0:
            total += 1
            return
        for index in range(start, len(capacities) * width):
            source_index, target_index = divmod(index, width)
            if distinct_sources and used_sources[source_index] >= capacities[source_index]:
                continue
            if distinct_targets and target_index in used_targets:
                continue
            used_sources[source_index] += 1
            used_targets.add(target_index)
            walk(index, left - 1)
            used_sources[source_index] -= 1
            used_targets.discard(target_index)
            if total >= cap:
                return

    walk(0, size)
    return total


def minimal_params(
    inputs: list[Input], fixed: Mapping[str, Any] | None = None
) -> dict[str, Any]:
    """Simplest answer (bots): first option of each choice, minimum of each number - only the
    first non-empty branch of an "A or B" group, dependent fields only when their condition
    holds. ``fixed`` = answers chosen up front (``{key: option value}``; a fixed branch wins its
    group). ``research`` inputs are left to the caller.

    Lent commodities (``spend_forms``) are used only when the answer cannot pay without them: the
    toggle is answered "yes" then, unless ``fixed`` already answers it (T-0913)."""
    fixed = fixed or {}
    params = _first_answer(inputs, fixed)
    if spend_scope.FLAG not in fixed and not covers_payments(inputs, params):
        opted = _first_answer(inputs, {**fixed, spend_scope.FLAG: spend_scope.YES})
        if covers_payments(inputs, opted):
            return opted
    return params


def _first_answer(inputs: list[Input], fixed: Mapping[str, Any]) -> dict[str, Any]:
    params: dict[str, Any] = {}
    taken = {str(i["exclusive"]) for i in inputs if i.get("exclusive") and i.get("key") in fixed}
    for item in inputs:
        if not condition_met(item, params):
            continue
        group = item.get("exclusive")
        key = str(item.get("key", ""))
        if key in fixed:
            params[key] = fixed[key]
            continue
        options = [o["value"] for o in item.get("options", [])]
        if group:
            if str(group) in taken or not options:
                continue
            taken.add(str(group))
        kind = item.get("kind")
        if kind == "choice" and options:
            params[key] = options[0]
        elif kind == "multi":
            minimum = int(item.get("min", 0) or 0)
            params[key] = options[: max(minimum, 1 if group else 0)]
        elif kind == "pairs":
            minimum = int(item.get("min", 0) or 0)
            params[key] = _pairs_up_to(item, minimum)
        elif kind == "number":
            params[key] = item.get("min", 0)
    _apply_payments(inputs, params)
    _fill_sum_groups(inputs, params)
    return params


def covers_payments(inputs: list[Input], params: Mapping[str, Any]) -> bool:
    """Does the answer pay every payment that applies to it, within the limits that hold for its
    commodities toggle (``baseMax``)?"""
    for item in inputs:
        key = str(item.get("key", ""))
        if key not in params or not condition_met(item, params):
            continue
        if "baseMax" in item and _answer_count(params[key]) > _maximum(item, params, 0):
            return False
        if item.get("payment") and _missing_payment(item, params) > 0:
            return False
    return True


def _payment_values(item: Input) -> dict[str, int]:
    return {
        str(option["value"]): int((option.get("meta") or {}).get("value", 0) or 0)
        for option in item.get("options", [])
    }


def _missing_payment(item: Input, params: Mapping[str, Any]) -> int:
    """What the answer still lacks of the cost of the payment input ``item`` (<= 0 = paid)."""
    payment = item["payment"]
    values = _payment_values(item)
    picked = params.get(str(item.get("key", ""))) or []
    goods = int(params.get(str(payment["tradeGoods"]), 0) or 0)
    return (
        int(payment["cost"])
        - sum(values.get(str(p), 0) for p in picked)
        - goods * int(payment["tradeGoodValue"])
    )


def _apply_payments(inputs: list[Input], params: dict[str, Any]) -> None:
    """Fills a SUFFICIENT payment for every input marked with ``payment`` (MUTATES).

    A form that says "spend at least N resources/influence" is not answered with zero: the input
    carries its ``cost`` and every planet option its value (``planet_meta``), so the minimal
    answer takes the central pick for what is missing (``payment.pick_payment``: planets losing
    the least, trade goods only for the gap, T-0910) - the same pick the browser's Auto makes.
    Trade goods count at the marker's ``tradeGoodValue`` (``payment.trade_good_value`` of the
    paying player). Paying MORE than the cost is always legal, so this never under-pays.

    An answer that already pays (``fixed`` planets/trade goods, "pay all with trade goods") is
    left alone; without enough planets AND trade goods nothing is written - the form stays at its
    minimum and the effect's own condition decides (an unpayable card/offer is not offered at
    all: ``has_legal_answer`` / ``playability``). A field that does not apply to this answer
    (a ``when`` condition that does not hold, the branch of an "A or B" group that was not
    answered - Titan Prototype's "declined" placement) keeps its payment untouched.
    """
    from src.core.payment import pick_payment  # local: ``payment`` imports this module

    answered = {
        str(item.get("key")) for item in inputs if _answered(params.get(str(item.get("key"))))
    }
    for item in inputs:
        payment = item.get("payment")
        if not payment or not condition_met(item, params):
            continue
        planets_key, tg_key = str(item.get("key", "")), str(payment["tradeGoods"])
        if item.get("exclusive") and planets_key not in answered:
            continue  # the other branch of "A or B" was chosen
        missing = _missing_payment(item, params)
        if missing <= 0:
            continue  # nothing to pay, or the caller's answer already covers it
        values = _payment_values(item)
        picked = [str(p) for p in params.get(planets_key) or []]
        goods = int(params.get(tg_key, 0) or 0)
        worth = int(payment["tradeGoodValue"])
        planets, extra = pick_payment(
            {p: v for p, v in values.items() if p not in picked},
            missing,
            max(0, _number_max(inputs, tg_key, params) - goods),
            worth,
        )
        if sum(values[p] for p in planets) + extra * worth < missing:
            continue  # cannot pay at all: no half payment written
        params[planets_key] = picked + planets
        params[tg_key] = goods + extra


def _number_max(inputs: list[Input], key: str, params: Mapping[str, Any]) -> int:
    """The limit ``validate_params`` sets for the number input ``key`` of THIS answer (0 when the
    form has no such field). Forms with one payment block per cost repeat the key under different
    ``when`` conditions."""
    for item in inputs:
        if item.get("key") == key and item.get("kind") == "number" and condition_met(item, params):
            return _maximum(item, params, 0)
    return 0


def _fill_sum_groups(inputs: list[Input], params: dict[str, Any]) -> None:
    """Raises/lowers the active fields of each ``sum_group`` to its ``sum_total`` (MUTATES).

    Values are spread round-robin between the fields, each within its own ``min``/``max``, so the
    first bot answer is a legal distribution (even all-in-one-pool would be legal, but balanced is
    a safer default). An impossible total (outside the fields' range) is left for the effect to
    reject - a broken form is a card bug, not the generator's.
    """
    groups: dict[str, list[Input]] = {}
    for item in inputs:
        name = item.get("sum")
        key = str(item.get("key", ""))
        if name and item.get("kind") == "number" and key in params:
            groups.setdefault(str(name), []).append(item)
    for items in groups.values():
        total = int(items[0].get("sum_total", 0))
        values = {str(item["key"]): int(params[str(item["key"])]) for item in items}
        current = sum(values.values())
        while current < total:
            changed = False
            for item in items:
                key = str(item["key"])
                if values[key] < int(item.get("max", values[key])):
                    values[key] += 1
                    current += 1
                    changed = True
                    if current == total:
                        break
            if not changed:
                break  # every field is at its maximum - the form cannot reach the total
        while current > total:
            changed = False
            for item in reversed(items):
                key = str(item["key"])
                if values[key] > int(item.get("min", 0)):
                    values[key] -= 1
                    current -= 1
                    changed = True
                    if current == total:
                        break
            if not changed:
                break
        params.update(values)


# --- Metadane opcji dla graficznych formularzy ------------------------------------------------
#
# Silnik ich nie waliduje; UI rysuje z nich kafelki (sprite jednostki w kolorze gracza, planeta
# z wartością, kość z wynikiem) zamiast samej etykiety tekstowej.


def unit_meta(
    base_type: str, player_id: str, faction: str | None, color: str | None, count: int = 0
) -> dict[str, Any]:
    """Opcja = jednostka gracza (``base_type``), opcjonalnie z liczbą sztuk."""
    meta: dict[str, Any] = {
        "unit": base_type, "player": player_id, "faction": faction or "", "color": color or "",
    }
    if count:
        meta["count"] = count
    return meta


def unit_at(
    state: Any,
    player_id: str,
    base_type: str,
    *,
    position: str | None = None,
    planet: str | None = None,
) -> dict[str, Any]:
    """Opcja = jednostka gracza W MIEJSCU (planeta / system) - ``unit_meta`` + miejsce.

    UI grupuje takie opcje po miejscu (klik w planetę/system na mapie, potem wybór, co tam) i
    zwija jednakowe sztuki w licznik −/+ (``frontend/src/domains/offers/GroupedMapField.tsx``)
    zamiast długiej listy „X on Y #n” (decyzja użytkownika 2026-11-16).
    """
    player = state.players.get(player_id)
    meta = unit_meta(
        base_type, player_id, getattr(player, "faction", None), getattr(player, "color", None)
    )
    if position:
        meta["position"] = position
    if planet:
        meta["planet"] = planet
    return meta


def planet_meta(planet_id: str, value: int, value_kind: str) -> dict[str, Any]:
    """Opcja = planeta do wyczerpania; ``value`` w ``value_kind`` (resources / influence)."""
    return {"planet": planet_id, "value": value, "valueKind": value_kind}


def die_meta(value: int, hits_on: int, base_type: str) -> dict[str, Any]:
    """Opcja = kość rzutu walki: wynik, próg trafienia i rzucająca jednostka."""
    return {"die": value, "hitsOn": hits_on, "unit": base_type}


def payment_planets(
    planets: list[tuple[str, str, int]],
    value_kind: str,
    cost: int,
    *,
    trade_goods_key: str = "trade_goods",
    minimum: int = 0,
    hint: str = "",
    trade_good_value: int,
) -> Input:
    """Wejście „planety do wyczerpania” jako część płatności ``cost`` (planety + TG).

    ``planets`` = ``[(id, nazwa, wartość)]``. Pole ``payment`` mówi UI, że to płatność: ile
    trzeba zapłacić, czym (resources / influence) i które pole liczbowe to trade goods — UI
    pokazuje wtedy kafelki planet z wartościami, licznik TG i pasek „zapłacono X / Y”.
    """
    options = [
        option(pid, f"{name} ({value})", meta=planet_meta(pid, value, value_kind))
        for pid, name, value in planets
        if value > 0
    ]
    item = multi(
        "planets", "Planets to exhaust", options, minimum, len(options),
        hint or f"Pay {cost} {value_kind} with planets and/or trade goods.",
    )
    item["payment"] = {
        "cost": cost, "valueKind": value_kind, "tradeGoods": trade_goods_key,
        "tradeGoodValue": trade_good_value,
    }
    return item


def blocked_payment(value_kind: str, cost: int) -> Input:
    """A required payment field with no options when the cost cannot be paid at all.

    ``has_legal_answer`` is then false, so the ACTION / card is not offered instead of being
    offered and refused when played.
    """
    return multi("planets", f"Planets to exhaust ({cost} {value_kind} needed)", [], 1, 1)


def as_payment(
    item: Input, ready: Mapping[str, int], value_kind: str, cost: int,
    trade_goods_key: str = "trade_goods", *, trade_good_value: int,
    payer: str | None = None, payer_key: str | None = None,
) -> Input:
    """Oznacza istniejące wejście „planety do wyczerpania” jako płatność (jak ``payment_planets``).

    ``ready`` = wartości gotowych planet (``payment.ready_planet_values``); opcje dostają
    ``planet_meta``, a wejście pole ``payment`` — UI pokazuje widżet płatności z paskiem.

    ``payer`` / ``payer_key`` name the chosen answer's player when the form first asks which
    player pays (Titan Prototype): the commodities toggle and its limit follow that answer.
    """
    if (payer is None) != (payer_key is None):
        raise ValueError("A payment marker's payer and payer_key are set together.")
    for opt in item.get("options", []):
        value = ready.get(str(opt.get("value")))
        if value is not None:
            meta = planet_meta(str(opt["value"]), value, value_kind)
            opt["meta"] = {**opt.get("meta", {}), **meta}
    item["payment"] = {
        "cost": cost, "valueKind": value_kind, "tradeGoods": trade_goods_key,
        "tradeGoodValue": trade_good_value,
    }
    if payer is not None and payer_key is not None:
        item["payment"]["payer"] = payer
        item["payment"]["payerKey"] = payer_key
    return item

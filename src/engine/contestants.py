"""Bot contestants: ``name``, ``label=name`` or ``label=name:key=value,key=value``.

One grammar for both entry points: the arena's ``--bots`` list (many contestants) and the live
server's ``--bot`` (exactly one). The same algorithm can meet itself under two labels with
different parameters.

The ``--bots`` list is comma separated. A comma after a contestant's parameter list is
ambiguous (it can start a parameter or the next contestant), so ``parse_contestants`` reads a
segment as a new contestant when it is a bare algorithm name, when it has a ``:`` parameter list,
or when its ``label=name`` value is a registered algorithm name (``label`` is the algorithm
label and the value the algorithm). ``;`` always starts a new contestant, which removes the
ambiguity for a parameter whose value happens to be an algorithm name:

    random,first                                  two contestants
    fast=random,slow=first                        two labelled contestants
    greedy=random:depth=3,width=2                 one contestant with two parameters
    greedy=random:depth=3;random                  one contestant with a parameter + one more

``parse_contestant`` reads the single-contestant form of ``--bot``. There is no next
contestant, so every comma after the first ``:`` starts a parameter - ``--bot greedy:samples=2``
is unambiguous.

This module is pure data (no rules, no algorithms): ``api`` and ``arena`` both import it.
"""

from __future__ import annotations

import re
from collections.abc import Collection
from dataclasses import dataclass, field
from typing import Any

_INT = re.compile(r"^[+-]?\d+$")
_FLOAT = re.compile(r"^[+-]?(?:\d+\.\d*|\.\d+)(?:[eE][+-]?\d+)?$")


@dataclass(frozen=True)
class Contestant:
    """One algorithm in a game: a unique label, the algorithm name and its parameters."""

    label: str
    algorithm: str
    params: dict[str, Any] = field(default_factory=dict)


def _value(text: str) -> Any:
    """A parameter value: bool, int, float, otherwise the raw string."""
    lowered = text.strip().lower()
    if lowered in ("true", "yes", "on"):
        return True
    if lowered in ("false", "no", "off"):
        return False
    if _INT.match(text):
        return int(text)
    if _FLOAT.match(text):
        return float(text)
    return text


def _pair(segment: str) -> tuple[str, Any]:
    key, separator, raw = segment.partition("=")
    key = key.strip()
    if not separator or not key:
        raise ValueError(f"Expected key=value, got {segment!r}.")
    return key, _value(raw.strip())


def _head(segment: str) -> tuple[str, str, dict[str, Any]]:
    """``[label=]algorithm[:params]`` -> ``(label, algorithm, params)``."""
    head, _colon, params_text = segment.partition(":")
    label, separator, algorithm = head.partition("=")
    label = label.strip()
    algorithm = algorithm.strip() if separator else label
    if not label or not algorithm:
        raise ValueError(f"Expected name, label=name or label=name:params, got {segment!r}.")
    params: dict[str, Any] = {}
    if params_text.strip():
        key, value = _pair(params_text.strip())
        params[key] = value
    return label, algorithm, params


def _starts_contestant(segment: str, known: Collection[str] | None) -> bool:
    """Whether a comma-separated segment is a new contestant (not a ``key=value`` pair)."""
    head, colon, _params = segment.partition(":")
    if "=" not in head:
        return True  # bare algorithm name
    if colon:
        return True  # label=name:params
    _label, _separator, value = head.partition("=")
    return known is not None and value.strip() in known


def parse_contestants(
    text: str, *, known_algorithms: Collection[str] | None = None
) -> list[Contestant]:
    """Parses the ``--bots`` value (see the module docstring for the grammar).

    ``known_algorithms`` is only needed to tell ``label=name`` apart from a ``key=value``
    parameter that follows another contestant's parameters; ``;`` works without it.
    """
    groups = [group.strip() for group in text.replace("\n", ";").split(";") if group.strip()]
    if not groups:
        raise ValueError("No contestants given (try --bots random,first).")
    build: list[tuple[str, str, dict[str, Any]]] = []
    for group in groups:
        segments = [segment.strip() for segment in group.split(",") if segment.strip()]
        if not segments:
            continue
        build.append(_head(segments[0]))
        for segment in segments[1:]:
            if _starts_contestant(segment, known_algorithms):
                build.append(_head(segment))
                continue
            key, value = _pair(segment)
            params = build[-1][2]
            if key in params:
                raise ValueError(
                    f"Contestant {build[-1][0]!r} repeats the parameter {key!r}."
                )
            params[key] = value
    contestants = [
        Contestant(label=label, algorithm=algorithm, params=params)
        for label, algorithm, params in build
    ]
    labels = [contestant.label for contestant in contestants]
    duplicates = sorted({label for label in labels if labels.count(label) > 1})
    if duplicates:
        raise ValueError(f"Contestant labels must be unique; repeated: {duplicates}.")
    return contestants


def parse_contestant(text: str) -> Contestant:
    """Parses one ``name[:key=value,...]`` (the ``--bot`` flag, the arena's single entry).

    The label is the algorithm name: a live server has one algorithm, so it needs no labels.
    Raises ``ValueError`` for anything that is not a name with optional parameters.
    """
    head, _colon, params_text = text.strip().partition(":")
    algorithm = head.strip()
    if not algorithm or "=" in algorithm:
        raise ValueError(
            f"Expected name or name:key=value,..., got {text!r} (one algorithm, no label)."
        )
    params: dict[str, Any] = {}
    for segment in params_text.split(","):
        segment = segment.strip()
        if not segment:
            continue
        key, value = _pair(segment)
        if key in params:
            raise ValueError(f"Algorithm {algorithm!r} repeats the parameter {key!r}.")
        params[key] = value
    return Contestant(label=algorithm, algorithm=algorithm, params=params)


__all__ = ["Contestant", "parse_contestant", "parse_contestants"]

"""Bot arena (T-0010, ``docs/bot/PLAN.md`` B4): many full bot games, no server.

One command plays complete games between bot algorithms, reports who is better and by how
much, and keeps a file that reproduces every broken or stalled game. The package is its own
top-level layer (``src/arena``) because ``src/engine`` may not import ``os``/``time``
(``tests/engine/test_layer_guard.py``); the arena may import ``engine`` and ``core``, never
``api``.

Modules:
    config      contestants and the whole run (seats, budget, limits, output)
    lineup      random faction line-ups (implemented factions, one per family)
    match       one deterministic game: seats, decisions, verdict, failure file, save
    tournament  the match list and the worker pool (results in a stable order)
    report      per contestant / pair / faction aggregates, Wilson intervals, text + JSON
"""

from __future__ import annotations

__all__ = ["config", "lineup", "match", "report", "tournament"]

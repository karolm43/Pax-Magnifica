## Stan
Director, hot-spot audit (plan `docs/plans/hotspot-audit.md`, approved 2026-12-19). Waves 0 and 1 audited, verified
in code and ticketed; nothing implemented yet. All files below are UNCOMMITTED (director docs only, no code).

## Zrobione
- Wave 0 (`game_state`, `activity`, `agenda_phase`, `describeActivity`): T-0768..T-0774, T-0780..T-0782.
- Wave 1 (`battle`, `production`, `reaction_pause`, `objective_progress`): 11 Must -> T-0800..T-0809.
- QUEUE.md Active Queue rows + Block 95 notes (lanes, priority, deferred items); `tests/test_tickets.py` green.

## Do zrobienia
- Orchestrator: Block 95 lanes from QUEUE.md. Priority: T-0800, T-0801, T-0806 (stall / lost-window area of
  gate row D), then the rest; T-0774 optional. Commit the director docs (tickets, QUEUE.md, plan, this file).
- Then T-0257 night run (after T-0741, T-0748 and Block 95), per plan step 3.
- Director after the night run: wave 2 targeted at the night's failures; ticket the deferred `battle.py`
  refactor (4 assign-window openers `:628-652, 1919-1949, 2943-2969, 3194-3223`, hit-target parser
  `:382-396` vs `:494-507`); Proxima `bombardment` flag question (`battle.py:330-331` vs
  `objective_events.py:621-626`, needs `rulings`); the `activity.py` vs `describeActivity` contract test (plan
  "Follow-up").

## Decyzje
- User 2026-12-19: PI = only "additional votes" (T-0782); Veto on an empty deck = literal card order (T-0781).
- Wave ticket ids start at T-0800 (parallel session holds T-0775, T-0783..T-0786).
- Audit coverage: hot modules only, not the whole app (src 424 .py / 166k lines, frontend 1161 .ts(x) / 210k).
  Stop rule: a wave with < 2 Must ends audits before v1. Wave 3 (PAX) after v1.

## Otwarte pytania
- User: after v1, a rotating audit (next hottest 4 modules per release) or stop at the stop rule?

## Pliki
docs/plans/hotspot-audit.md, docs/tickets/QUEUE.md, docs/tickets/T-0768..T-0774, T-0780..T-0782, T-0800..T-0809

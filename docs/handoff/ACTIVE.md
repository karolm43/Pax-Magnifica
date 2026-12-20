## Stan
2026-12-20 night audit (T-0257) and architecture-deepening plan (GLOSSARY.md, T-0821..T-0828) committed (0ded71f9, 0d2198ae). Gate A/B/C/E GREEN, F not run, D RED: official 4p greedy stalls at round 7 under an open REACTION window. Backend restart needed before play.
## Zrobione
- 0ded71f9: docs/plans/architecture-deepening.md, GLOSSARY.md, tickets T-0821..T-0828; T-0824 done (four reaction-card timing overrides coded right; ruling/reason values for T-0825 in docs/audit/2026-12-20/TIMING_OVERRIDES.md).
- 0d2198ae: T-0257 night audit done (docs/audit/2026-12-20/NIGHT_RUN.md), GATE.md regenerated, PROGRESS entry.
## Do zrobienia
1. Director writes fix tickets: 4p stall (of106 N'orr Supremacy mandatory p2 + of107 Dame Briar p1, REACTION window open while p3 table_open/boost_request succeeded; replay `uv run python -m src.arena --replay fuzz_reports/greedy/official/4p/failures/match_seed201-s0-r0.json`), the 3 dumps unfished in the 75-min cap (official fuzz_mixed_seed65, pax fuzz_mixed_seed58, fuzz_siege_seed83), possibly the explorer Fighter II offer_accept rejection.
2. Open queue: T-0821..T-0823, T-0825..T-0828 (T-0825 now unblocked).
3. Restart backend before manual play; leave `docs/LORE_STYLE.md` alone.
## Decyzje
- Orchestrator moved 3 pax-1.0 dumps to `fuzz_reports/archive/obsolete_pax-1.0/` (content set no longer supported); not in the ticket, needs director/user confirmation.
- Row E stays GREEN on fresh window-slot/visual runs; CPU-heavy runs never alongside e2e; no two e2e at once.
## Otwarte pytania
- T-0785: user still to judge the tall/narrow combat hover card in a live game.
- Unticketed ideas: Senate `voterSeats` ignores Executive Order trade goods; `actionCardPool` / `deckPiles.entriesFromIds` multi-copy lore gap.
## Pliki
docs/plans/architecture-deepening.md
GLOSSARY.md
docs/audit/2026-12-20/TIMING_OVERRIDES.md
docs/audit/2026-12-20/NIGHT_RUN.md
docs/audit/GATE.md
docs/PROGRESS.md
docs/tickets/QUEUE.md
docs/tickets/T-0257-greedy-full-games-audit.md, docs/tickets/T-0821..T-0828 (new), docs/handoff/ACTIVE.md
.opencode/agents/director.md (uncommitted; parallel session, not ours)

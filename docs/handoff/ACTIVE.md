# Handoff 2026-12-08 (morning cleanup after the PAX night) - next session: implement the audit decisions

You are the Opus orchestrator in a fresh session. Talk to the user in Polish. Never push.

## State

- The night's mess is cleaned up: every night ticket closed or committed, old worktrees removed (only `main`).
- Committed this session: T-0196, T-0221, T-0222, T-0223, T-0224, T-0225, T-0227, T-0228, T-0229, T-0230,
  T-0231, T-0232, T-0192 closed, the PAX holdings font size, the PAX lore audit regenerated.
- Full QA at the end: backend non-engine 9081 passed, engine legal windows + fuzz 48 passed, `ruff` + `mypy src
  tests` clean, fuzz corpus 12 games 0 failed, `src.audit` OK; frontend tsc / eslint / full vitest / build - see
  the last PROGRESS block.
- New response field (production view `integratedEconomy.placed`): restart the server before manual testing.

## Next, in order

1. Implement `docs/rules_pax/audit_2026-12-08/DECISIONS.md` (K1-K17, H6, H13, H25 and the H/L items they
   settle). One ticket per area (agendas; action cards + promissory notes; technology / units / leaders /
   Firmament), `rulings` check first, a builder per ticket, a reviewer, commit. Every point becomes `[U]`
   (`user 2026-12-08`) at the same position (point ids are positional, `tests/test_pax_ruling_coverage.py`).
   Unanswered L rows keep today's behaviour; the user does not have to answer the L table
   (`REPORT.md` stays as the reference).
2. T-0233 Rickar Rickani +4 (open, ready).
3. T-0226 X-89 on every destruction: create the four tickets from its design (a framework + combat + bombardment +
   Space Cannon Defense, b action cards + relics, c agendas, d faction abilities + docs/coverage). User decisions:
   the owner picks the surviving units; the work fits a night queue (builder only).

Follow-ups (not urgent): the bot lands only one infantry of several (Claire Gibson, one-input variants); Lost Star
Chart overlay pair-blind vs Nexus Sovereignty (`movement_paths.py:226`); one central "cannot be placed" predicate
for the DMZ; `ANIMATIONS_UNITS_HEROES.md` §1.2 stale line numbers; dossier sections titled with a plain word
("Ability", "Effect") suppress prose-timing clauses (needs a `timing` prop on `DetailsCard.Section`); T-0087
player-facing error messages; phase 6 (the user's manual PAX game); base-game audit.

## Decisions (user, 2026-12-08)

- QA runs once at the end of a plan, never in the middle (the night broke this).
- Model trial: `reviewer`, `explore`, `rulings`, `scribe`, `briefer` run on `opencode/subq-savant-1.4-free#high`
  (pass it as `model`). First verdict: the Subq review of T-0232 was thorough, reproduced issues on real data, no
  false positives; the Subq handoff draft needed two factual fixes. Builders stay on DeepSeek; visual work only on
  the Opus `designer`.
- Celdauri / Myko-Mentori / Cymiae / Zelian entries in the `black_spectrum` data are Discordant Stars, not PAX:
  never touch them.
- Timing windows: every window in a card's text uses that renderer's own header style; a prose timing clause is
  highlighted only when the card prints no header window.
- Seethe follows the official structure rule; Integrated Economy counts a PAX dock treated as home; Research Grant
  Reallocation allows Inheritance Systems; Confusing Legal Text has the user's new text (all committed).

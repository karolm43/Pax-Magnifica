# Two blocks open — read both (updated 2026-12-06 night)

## A. Faction animations (current; user: "animations first; PAX waits for DeepSeek")

- Plan: `docs/ANIMATIONS_PLAN.md` § "Work queue". Last session summary: `docs/PROGRESS.md` last section.
- Unit and hero work only since 2026-12-07 (all other animations frozen): status of every unit look and hero -
  done / to redraw / to add - in `docs/ANIMATIONS_UNITS_HEROES.md`.
- User's animation inbox: `docs/ANIMATIONS_FEEDBACK.md` (Polish; only the user writes `Nowe`). Read it before
  picking the next ticket: open entries become tickets first. Triage is a DeepSeek job (scribe/explore), the
  visual fix stays with an Opus designer.
- 2026-12-07: T-0145, T-0155 (+ Last Bastion emblem on the pennant), T-0156, T-0157 (`/dev` preview menu),
  T-0146 (U1 Advanced Carrier + Hybrid Crystal Fighter), T-0158 (`/dev/units` replay), T-0159 (infantry II badge
  halo, own U1 sounds) done.
  User decision: bombardment keeps the generic orbital lance (no per-unit look).
- Next: T-0148..T-0152 (22 signature items), then the user's open entries in `docs/ANIMATIONS_FEEDBACK.md`, then
  T-0134..T-0136 (11 redraws). New preview views must be added to `UNIT_VIEWS` / `SCENE_VIEWS` (guard test).
- Note from T-0156 review: with X-89 the Proxima window draws one ward per hitting die, so hits > dice cannot be
  shown (visual follow-up, not ticketed).
- Done this session: T-0132, T-0133, T-0142, T-0143, T-0144, T-0147, T-0153, T-0154.
- **User decision 2026-12-06: never Sonnet for anything graphic** (also in `.opencode/agents/orchestrator.md`).
  Visual work = Opus `designer` only. Two Opus designers in parallel worked well when their file sets did not
  overlap (U1 files vs signature files vs hero files). Ask the Claude usage % before every designer start; the
  session ended at ~60 %+.
- Free models: Savant (`opencode-go/subq-savant-1.4-free`) = good reviewer, explorer and doc paster (pass
  `model` explicitly; DeepSeek quota was out until 2026-12-07).
- T-0147 leftovers for the designer of the next signature ticket: `glyphMark` cast in `signatureFx.ts` and
  `signatureMapUnits` in `keyMoments.ts` were stop-gaps while T-0133 held `heroBoardFx.ts`; T-0133 is done, so
  the Vortex glyph name can move into the `heroBoardFx.ts` type list.
- Each designer ticket ends with R64 / `ANIMATIONS_LORE.md` row texts in `## Result`; scribe pastes them.
  New unit tickets add to the shared LAST reduced-motion block in `BattleOverlay.module.css`.

## B. PAX — waiting for DeepSeek (back 2026-12-07)

**Night 2026-12-07 automated:** at 00:52 a fresh orchestrator session runs `docs/handoff/NIGHT_PAX.md`
(DeepSeek workers on PAX only). In the morning read what it wrote into this block and the tickets.

Read `docs/tickets/QUEUE.md` first. To do, in order:
1. T-0116 independent review: re-run `reviewer` on `98c3eee^..b399f469` (T-0116 files), fix findings, close.
2. T-0130 independent review (`cbf34d96`, small), close.
3. T-0126 (13 heavy Absol agendas) and T-0119 (15 promissory notes): big batches, DeepSeek, one at a time,
   review by Savant.
4. New ticket: per-unit immunity for Tyrant's Lament (all anomaly effects; action cards; own faction abilities
   and technologies) and Plenary Orbital (opponent's action cards).
5. Small follow-ups in QUEUE.md "Follow-ups".
Decisions and open questions from 2026-12-06 day: see the previous version of this file in git
(`git show HEAD~1:docs/handoff/ACTIVE.md`), sections "Decyzje" and "Otwarte pytania" (T-0125 decision 13
Nexus Sovereignty / Mallice; T-0116 and T-0125 "Decisions for review").

## Tree

- Root debris: `own.patch`, `paxdump*.txt`, `tmp_pax_debug.py` (builder debris, delete after a glance);
  `tmp_cmd_scan*.py` belong to another session — leave them.
- `frontend/test-results/` stills are not committed.

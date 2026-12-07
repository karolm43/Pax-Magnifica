# Master plan - a working, verified app (updated 2026-12-07, night)

User goal (2026-12-07): **a working, checked application** - PAX fully coded and audited, then the whole app
verified end to end. One orchestrator session runs the plan; workers are DeepSeek (`builder`, `reviewer`,
`rulings`, `scribe`, `explore`, `briefer`); `designer` (Opus) only for visual tickets, one at a time, after
asking the user for the limit %. Stage explicit files only, never push.

## State

- Tree clean at `06bca045` (PAX batch T-0116/T-0119/T-0126/T-0130/T-0176, Opus review of the shared core: no
  behaviour change for official games; non-engine suite 8737 passed / 0 failed). `66b908aa` = PAX fuzzer (T-0184).
- Untracked and not ours: `tmp_cmd_scan.py`, `tmp_cmd_scan2.py` (leave). Not committed by design:
  `fuzz_reports/pax/`, `frontend/test-results/`.
- Old briefs (animation pause, night run, T-0114 fix round) moved to `docs/archive/handoff/`.

## Plan (in order; tick here as phases close)

1. **PAX fuzzer fixes - T-0190** (in progress): Economic Equality commodity cap, AFB deadlock in the bot
   generator, Checks and Balances VP source; replay the six seeds. Covert Legislation is NOT in T-0190 (phase 4).
2. **PAX relic rulings follow-ups**: T-0186 (relic units vs plots) -> T-0187 (relic ruling fixes; shared files,
   serial) -> T-0188 (rules browser shows PAX rulings) -> T-0189 (Absol: strategy cards exhausted by agendas,
   all-abstain speaker, missing-voter fallback).
3. **PAX rulings areas** (`docs/rules_pax/README.md` format; read `SOURCE_absol_faq.md` + `R_absol_rules.md`
   first): Absol agendas -> Obsidian/Firmament -> leaders -> techs/mechs/breakthroughs -> notes -> action cards ->
   objectives/exploration. Per area: `rulings` draft -> Opus review of `[B]`/`[C?]` -> user answers -> `[U]` ->
   `humanizer` pass on the wording (players read it, README "Style") -> fix tickets. `C_relics.md` gets the same
   wording pass once. T-0185 "### Absol FAQ pass" lists engine gaps that need tickets.
4. **"Nothing manual" block**: Covert Legislation first (`absol_covert` lacks `inherit_official`; 7 of 150 fuzz
   games stall), 3 text-only agendas, 14 partial cards (QUEUE.md "Follow-ups found during the night" + GLS,
   Prototype War Sun II, Integrated Economy, X-89, Claire Gibson, Assail, Enervate, Confusing Legal Text,
   Lightrail Ordnance, Maw of Worlds, Minister of Antiquities, Minister of Policy, Search Warrant, Shared Research).
5. **PAX frontend windows** (logic ticket for `builder` first, then a small `designer` ticket): Hyperlane
   Development Program passage consent; Trade Convoys in production; Military Support in the strategy window;
   Imperial `mecatolVPBlocked`; Support for the Throne `promissoryTokens`; Emergency Session row in
   `AgendaHistory.tsx`; `ObjectiveSpendForm` `planet_traits`; Crown of Thalnos roll sprite. Same phase: PAX
   lore T-0082 (audit + PAX lore map) then T-0083 (texts, `humanizer` Lore Mode). Before phase 6: T-0087
   (player-facing error messages, checked with `humanizer`).
6. **Full verification gate**: backend full suite incl. `tests/engine`, ruff, mypy `src tests`; fuzzer official
   + `--content pax` (150+ games each, zero stalls); frontend tsc, eslint, vitest, `npm run build`, `npm run e2e`;
   one manual PAX game by the user. Every failure becomes a ticket.
7. **Base-game audit per mechanic** (separate project after PAX): movement, space combat, invasion, production,
   agenda, strategy cards, then factions - `rulings` report per mechanic, one ticket each, Opus judges only the
   discrepancies.

Side track (animations, needs the limit %): T-0136 J.N.S. Hylarim + Munitions Reserves (the last unfrozen redraw);
T-0148..T-0152 stay frozen.

## Follow-ups (not ticketed yet)

- PAX: T-0130 item 7 (read-only `objectives.can_score`); T-0116 item 9 (Valkyrie end to end); T-0176 Antimass-style
  target tech on a mixed fleet keeps one -1; `movement_paths._RIFT_SEARCH_CAP` limits Hyperlane long routes;
  QUEUE.md T-0128/T-0129; four minor notes from the Opus review (PROGRESS, PAX batch entry).
- Animations: T-0172 findings 3/6/7; T-0178 faint Orbital aura on bright planets; T-0179 broadside die timings and
  aura flinch; ANIMATIONS_LORE header counts stale since T-0134; T-0134 Mageon always 3 cards.

## Decisions (user, 2026-12-07)

- PAX must be finished (all coded) and audited; the base-game audit comes later.
- PAX rulings are our own corpus (`rulings` drafts, Opus reviews `[B]`/`[C?]` - mandatory, user answers);
  shown in the Rules browser only in PAX (T-0188).
- Relic units: plots count as faction abilities (Assail cannot pick Tyrant's Lament, Siphon cannot take
  Tyrant/Plenary); Plenary Orbital is immune to opponents' action cards and faction abilities, the owner's apply;
  purging a relic-unit card removes the unit. "Not affected by action cards" = not a target and no card-made hits;
  Tyrant ignores every anomaly and its owner's faction abilities and technologies (not leaders/breakthroughs).
- Thalnos space combat only; Quantumcore may move the Plenary; Luxarch goes to the out-of-play area. Obsidian
  loss: discard 1 unscored over limit, no VP lost. Siphon take = lose/gain.
- Moll Terminus (PAX): a Letani Behemoth destroyed in ground combat on that planet counts as a destroyed structure.
- Galactic events (TE optional mode) are skipped. Builders run targeted QA; the orchestrator runs the full suite.
- Animations: units and heroes only (`docs/ANIMATIONS.md`); mechs/flagships get no new special animations except
  the listed deaths and unfrozen redraws; heavy deaths ~2.45 s.
- DeepSeek builders cut corners: every batch gets an independent `reviewer` and a re-verify; every card ticket
  gets a `rulings` report first.

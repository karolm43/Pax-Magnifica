---
id: T-0724
title: Discordant Stars lore entries lose their empty closers (user sample first)
status: done
owner: builder
scope: frontend
created: 2026-12-19
---

## Goal

When a player reads the lore line under a Discordant Stars card, a short ending that only comments on the scene
("The walker stood up.", "Dividends, first.") is gone; punchlines that add a fact, a consequence or a
character's words stay. Only the endings change; the rest of each entry, which the user accepted, stays.

## Context

- User decisions 2026-12-19: DS rewrites (T-0688..T-0690) are kept; punchlines are not bad in themselves, but
  the ones written were; always a sample to the user before the bulk run.
- Rule source: `docs/LORE_STYLE.md` after T-0723 (anti-pattern "Empty closer", checklist item 8, section 7 user
  sample gate). Read T-0723 `## Context` for the measurement and the official vs rejected examples.
- File: `frontend/src/entities/lore/dsCardLore.ts` (447 entries; about 80 end on a short last sentence, not all
  of them bad).
- Models (user 2026-12-19: no Fable access, Astra quota is short, Kimi K3 / Grok eat the Go allowance too fast):
  writer Opus (`claude-agent/opus#medium`) with the `humanizer` skill. Reviewer from another family:
  `opencode-go/subq-savant-1.4-free#high` in a fresh session (free, no training on prompts; ahead of Muse Ember
  on public prose tests - Khalil Bench creative writing 29 vs 13, AI Roleplay Bench prose 8.0 vs 6.4). Fallback
  reviewer: `opencode-go/muse-ember-1.1#high`. Never Beam Contributor or Iceman Contributor (they train on the
  prompts). The reviewer checks against `LORE_STYLE.md` section 6; the user's verdict on the sample outranks it.
  Pass the model on each subagent call.
- Format rules: `docs/LORE_STYLE.md:1079-1090` (one entry per line, `\"` escapes, straight quotes, no em dashes).

## Steps

1. Scan `dsCardLore.ts` and list every entry with an empty closer (comment, wink, restatement, faction tag).
   Write the list to `+docs/audit/2026-12-19/DS_CLOSERS.md`: key, current ending, proposed fix (cut, or fold it
   into the image before it). Mark 10 items spread over different factions and kinds as **SAMPLE**.
2. **STOP - user sample gate.** Set `status: blocked` with `## Question`: the user approves or rejects the 10
   SAMPLE fixes and may strike any item from the list. Continue only after the answer; apply the user's notes
   to the rest of the list.
3. `frontend/src/entities/lore/dsCardLore.ts` - apply the approved fixes only. Preferred fix is deleting the
   closer; a rewrite touches only the last sentence (or the last two when the closer must fold into them).
4. Read the changed entries in file order once more for a new repeated ending pattern; fix any you created.

## Done when

- Every approved item in `DS_CLOSERS.md` is changed; no other entry is changed
  (`git diff frontend/src/entities/lore/dsCardLore.ts` touches only listed keys).
- The SubQ Savant reviewer in a fresh session reads 15 random changed entries next to official ones and finds no empty
  closer left and no entry made worse; verdict in `## Result`.
- Lore vitest green.

## QA

```bash
cd frontend
npx vitest --run src/entities/lore src/entities/lookup
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/entities/lore
```

## Out of scope

- `cardLore.ts` and `paxLore.ts` (user-curated; not touched).
- Openings and middles of DS entries; entries not on the approved list.
- Do not write to `frontend/src` while `npm run e2e:windows` (T-0721) runs.

## Sample gate question (answered)

User sample gate (Step 2). `docs/audit/2026-12-19/DS_CLOSERS.md` lists 12 Discordant Stars entries that end
on an empty closer, each with its current ending quoted and the proposed new ending. Ten are marked
**SAMPLE** (`lanefir_mech`, `corporate_entity`, `glory` (line 320), `gheminabt`, `bentorbt`,
`rohdhnacommander`, `nokarhero`, `olradinagent`, `lizhoagent`, `gheminaherolord`).

1. For each of the 10 SAMPLE fixes: approve or reject (and say what you want instead for a rejected one)?
2. Strike any item from the list that you want kept as it is, including the two non-sample items
   (`bentorcommander`, `fortune_seekers`)?
3. Should any entry from the "Read and kept off the list" table (for example `dslaneb`, `vadenagent`,
   `celdauribt`) be added to the list?
4. `fortune_seekers` becomes a single short line after the cut. Keep the cut, or ask for a new last sentence?

### Answer

User, 2026-12-19 ("dobrze niech zrobi cały ticket, ja ocenię potem"): approve the whole list as proposed, all
12 items, `fortune_seekers` as a plain cut; no close calls added. The user judges the result afterwards.

## Result

### Steps 1 and 2 (sample gate)

- Scanned all 447 entries of `dsCardLore.ts`; 113 end on a sentence of nine words or fewer; all endings,
  short and long, were read against `LORE_STYLE.md` section 5 "Empty closer" and checklist item 8.
- Listed: 12 entries with an empty closer (9 cuts, 3 folds) over 9 factions; by kind leader 6, ability 3,
  breakthrough 2, unit 1. The 10 SAMPLE items cover 9 factions (Ghemina twice) and 4 kinds (leader 5,
  ability 2, breakthrough 2, unit 1).
- Read and kept off the list as adding a fact, consequence or character's words: 12 close calls, recorded
  in the second table of `DS_CLOSERS.md` so the user can strike them in.
- Changed files: `docs/audit/2026-12-19/DS_CLOSERS.md` (new), this ticket.
- QA: `uv run pytest -q tests/test_tickets.py` -> `6 passed in 0.88s`. Frontend QA of the ticket is for Step 3 and
  was not run (no frontend change).
- Anti-vacuity: not applicable (no code or behaviour change in this run).

### Steps 3 and 4 (after the user's answer)

- `frontend/src/entities/lore/dsCardLore.ts`: the 12 fixes applied exactly as in `DS_CLOSERS.md` (9 cuts,
  3 folds), endings only, one entry per line, `\"` escapes kept, straight quotes, no dashes.
  `git diff --stat` shows 12 insertions and 12 deletions; the changed lines are exactly the 12 listed keys
  (`bentorcommander`, `gheminaherolord`, `lizhoagent`, `nokarhero`, `olradinagent`, `rohdhnacommander`,
  `bentorbt`, `gheminabt`, `fortune_seekers`, `glory` (ability, line 320), `corporate_entity`,
  `lanefir_mech`). `cardLore.ts` and `paxLore.ts` were not touched.
- Step 4: I read the 12 changed entries in file order. They now end on an image, a fact or a character's words
  (a flagship in orbit, fighters on deck, hulls coming off the line, a clerk left on site, a quoted line). No new
  shared ending shape appears; no "still ..." or faction-tag ending remains among them.
- QA (inside `frontend/`):
  - `npx vitest --run src/entities/lore src/entities/lookup` -> 12 files, 55 tests passed.
  - `npx tsc --noEmit -p tsconfig.app.json` -> exit 0, no output.
  - `npx eslint src/entities/lore` -> exit 0, no output.
- Anti-vacuity: not applicable. These are lore text edits with no behaviour change; no test asserts the prose.
- Not run here (orchestrator's step): the SubQ Savant reviewer in a fresh session (Done when, item 2).
- `## Question` was renamed `## Sample gate question (answered)` (it keeps the user's answer under
  `### Answer`), because the `tests/test_tickets.py` contract rejects a `## Question` section on a review
  ticket. `uv run pytest -q tests/test_tickets.py` -> 6 passed.
- Open: the user said they will judge the result afterwards.
- User verdict 2026-12-19 (orchestrator session, Polish: "mogą być te lore"): the 12 changed endings are accepted.

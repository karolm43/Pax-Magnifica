---
id: T-0724
title: Discordant Stars lore entries lose their empty closers (user sample first)
status: open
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

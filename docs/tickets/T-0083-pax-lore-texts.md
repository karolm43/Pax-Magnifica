---
id: T-0083
title: Write the missing PAX lore texts
status: open
owner: scribe
scope: frontend
created: 2026-12-05
---

## Goal

Every PAX card with no fitting lore gets a short English flavour text in the voice of the existing TI4 lore, so a
PAX game never shows a card without lore.

## Context

- **Style gate (user decision 2026-12-07):** every text is written and then checked with the `humanizer` skill
  (`.agents/skills/humanizer/SKILL.md`, section "Pax Magnifica Lore Mode (TI4)": 1-3 sentences, concrete objects,
  places and named characters, end on an action or a line of dialogue, no one-line moral, no dashes, no
  not-X-but-Y). Its lore exceptions (Nekro machine logs, epigraph litanies, `cardLore.ts` formatting) apply.
- Input: `docs/PAX_LORE_AUDIT.md` and the empty entries in `frontend/src/entities/lore/paxLore.ts` (T-0082).
- Voice and length: the existing entries in `frontend/src/entities/lore/cardLore.ts` (1-3 sentences, in-world,
  no game terms, no puns); faction lore in `frontend/src/entities/lore/factionLore.ts`; motifs in
  `docs/ANIMATIONS_LORE.md`.
- After drafting, the orchestrator runs the `humanizer` skill over every text and the user approves the set.
- Canon: never invent facts that contradict official lore; stay vague where the lore is silent.

## Steps

1. `frontend/src/entities/lore/paxLore.ts` — fill every empty entry flagged in the audit (new cards first, then
   changed cards whose official lore does not fit the new effect, with one line in `## Result` saying why).
2. Re-run the audit so its header shows zero PAX cards without lore.

## Done when

- `docs/PAX_LORE_AUDIT.md` header: 0 PAX cards without lore.
- Texts passed the humanizer review and the user's approval (recorded in `## Result`).

## QA

```bash
uv run python scripts/gen_lore_template.py --pax --write
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx vitest --run src/entities
```

## Out of scope

- Any code change, `cardLore.ts` official texts, `docs/rules/*`.

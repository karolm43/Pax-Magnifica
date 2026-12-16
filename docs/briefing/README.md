# Faction briefings

One markdown file per faction: `docs/briefing/<faction_id>.md` (a Keleres variant falls back to
`<short_name lower>.md`, e.g. `keleres.md`). The server serves it as structured data through
`GET /factions/{faction_id}/briefing`; `src/core/faction_briefing.py` parses it and
`tests/test_faction_briefing.py` guards the folder.

## Format

```markdown
---
faction: ghost
---
# The Ghosts of Creuss
> One-line identity, at most 160 characters.

## How you play
- 3 to 5 bullets: the game plan and what to aim for in the first rounds.

## Your edge
- 2 to 5 bullets: the components that make the faction different, each naming the component in *italics*.

## Rules to remember
- 3 to 8 bullets, each ending with a source tag [F_creuss#Slipstream].

## Watch out
- 2 to 4 bullets: common mistakes and what opponents do against you; a source tag is optional.
```

The four sections must appear in this order with these exact headings and bullet counts. The tagline
is at most 160 characters. Inline markdown (such as `*italics*`) stays in the item text.

## Source tags

A source tag is `[<file stem>#<exact ## heading>]`, e.g. `[F_creuss#Slipstream]` or
`[C_action_cards#Sabotage]`. The file lives in `docs/rules_tirules/` (or `docs/rules_pax/` for
PAX-only points); the heading must exist in that file, matched through the shared heading
normalisation of `src/core/rules_content.py` (dashes, quotes, case and a leading `The` do not
matter). Every bullet in **Rules to remember** must end with a tag; **Watch out** tags are
optional.

## Writing rules

- English, plain words.
- No rule without a tag in **Rules to remember**.
- No numbers that are not in `assets/`.
- Each **Your edge** bullet names its component in `*italics*`.
- The frontmatter `faction` is a known faction id or its short name.

# Faction briefing drafts

Skeletons for every official faction. The top-level files in `docs/briefing/` are lorem placeholders for the
briefing window; overwrite them from your draft.

Neutral is excluded (not a player faction); Obsidian has its own draft.

## Filling a draft

1. Copy `docs/briefing/drafts/<faction_id>.md` to `docs/briefing/<faction_id>.md`.
2. Fill the tagline and the `## How you play` and `## Watch out` bullets.
3. Pick `## Your edge` bullets from its `<!-- CANDIDATES ... -->` block, naming each component in `*italics*`.
4. Pick `## Rules to remember` bullets from its candidates block, keeping each source tag at the end.
5. Delete both `CANDIDATES` comment blocks.
6. Stay within the counts and rules in `docs/briefing/README.md` (tagline 160 chars; How you play 3-5;
   Your edge 2-5; Rules to remember 3-8; Watch out 2-4).
7. Run `uv run pytest -q tests/test_faction_briefing.py`.
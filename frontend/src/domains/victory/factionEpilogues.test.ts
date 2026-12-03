import { describe, expect, it } from "vitest";
import { FACTION_EPILOGUES, getEpilogue, parseEpilogues } from "./factionEpilogues";

const EXPECTED_FACTIONS = [
  "arborec",
  "argent",
  "bastion",
  "cabal",
  "crimson",
  "deepwrought",
  "empyrean",
  "firmament",
  "ghost",
  "hacan",
  "jolnar",
  "keleresa",
  "keleresm",
  "keleresx",
  "l1z1x",
  "letnev",
  "mahact",
  "mentak",
  "muaat",
  "naalu",
  "naaz",
  "nekro",
  "nomad",
  "obsidian",
  "ralnel",
  "saar",
  "sardakk",
  "sol",
  "titans",
  "winnu",
  "xxcha",
  "yin",
  "yssaril",
] as const;

describe("factionEpilogues", () => {
  it("parses title, paragraphs, quote, and author from epilogues syntax", () => {
    const parsed = parseEpilogues(`
// ignored comment
## testfac | Test Faction
### honorable
# Dawn Over Mecatol
First paragraph line one
line two.

Second paragraph.
> Peace holds along the rim.
-- Archivist Tavorin
`);

    expect(parsed.testfac?.honorable).toMatchObject({
      title: "Dawn Over Mecatol",
      paragraphs: ["First paragraph line one line two.", "Second paragraph."],
      blocks: [
        { text: "First paragraph line one line two." },
        { text: "Second paragraph." },
      ],
      quote: "Peace holds along the rim.",
      author: "Archivist Tavorin",
    });
  });

  it("parses seam, glyph, tone markers, and glitch phrases", () => {
    const parsed = parseEpilogues(`
## twin | Twin Faction
### honorable
# Twin Crown
Public victory line.

[seam][glyph][red] HIDDEN HALF ONE.

[glyph][dark-red] HIDDEN HALF TWO.
~ A SHADOW GROWS
> Shared truth.
-- Chronicler
`);

    expect(parsed.twin?.honorable).toMatchObject({
      title: "Twin Crown",
      hasGlyphs: true,
      glitchPhrases: ["A SHADOW GROWS"],
      blocks: [
        { text: "Public victory line." },
        { text: "HIDDEN HALF ONE.", seam: true, glyph: true, tone: "red" },
        { text: "HIDDEN HALF TWO.", glyph: true, tone: "dark-red" },
      ],
    });
  });

  it("links firmament and obsidian with seams and glyph blocks", () => {
    for (const factionId of ["firmament", "obsidian"] as const) {
      for (const choice of ["honorable", "dishonorable"] as const) {
        const entry = FACTION_EPILOGUES[factionId]?.[choice];
        expect(entry?.hasGlyphs, `${factionId}.${choice} hasGlyphs`).toBe(true);
        expect(
          entry?.blocks?.some((b) => b.seam),
          `${factionId}.${choice} has seam`,
        ).toBe(true);
        expect(entry?.glitchPhrases?.length, `${factionId}.${choice} glitchPhrases`).toBeGreaterThan(0);
      }
    }
  });

  it("provides complete honorable and dishonorable epilogues for all 33 factions", () => {
    for (const factionId of EXPECTED_FACTIONS) {
      for (const choice of ["honorable", "dishonorable"] as const) {
        const entry = FACTION_EPILOGUES[factionId]?.[choice];
        expect(entry, `${factionId}.${choice} should exist`).toBeDefined();
        expect(entry?.title, `${factionId}.${choice} title`).toBeTruthy();
        expect(entry?.title?.endsWith("!"), `${factionId}.${choice} title exclamation`).toBe(false);
        expect(entry?.paragraphs.length, `${factionId}.${choice} paragraphs`).toBeGreaterThanOrEqual(2);
        expect(entry?.quote, `${factionId}.${choice} quote`).toBeTruthy();
        expect(entry?.author, `${factionId}.${choice} author`).toBeTruthy();

        const joined = [entry?.title ?? "", ...(entry?.paragraphs ?? []), entry?.quote ?? ""].join("\n");
        expect(joined).not.toMatch(/[—–\u0003]/);
      }
    }
  });

  it("falls back cleanly to generic epilogue for an unknown faction", () => {
    const fallback = getEpilogue("unknown_faction", "Unknown House", "honorable");
    expect(fallback.paragraphs[0]).toContain("Unknown House");
    expect(fallback.author).toBeTruthy();
  });
});

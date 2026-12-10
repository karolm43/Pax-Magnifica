/**
 * T-0306: since T-0276 (RULES.md 31.4(2)) a phase advances by itself once nothing is pending.
 * The How-to-play chapters and the live guides must say so and must never send a player to a
 * "Next phase" button or make the speaker / host end a phase by hand (T-0289 did the same for
 * the coach hints; see `coachHint.test.ts`).
 */
import { describe, expect, it } from "vitest";
import { GUIDES } from "./guides";
import { CHAPTERS } from "./tutorialContent";

/** Every player-facing string of the How-to-play window: title, intro, points and the hint. */
const chapterTexts = CHAPTERS.map((chapter) => ({
  where: `chapter "${chapter.id}"`,
  text: [chapter.title, chapter.intro, ...chapter.points, chapter.hint ?? ""].join("\n"),
}));

/** Every player-facing string of the live guides: the title, each step and its folded line. */
const guideTexts = GUIDES.flatMap((guide) => [
  { where: `guide "${guide.id}" title`, text: guide.title },
  ...guide.steps.map((step) => ({
    where: `guide "${guide.id}": ${step.short ?? step.text}`,
    text: `${step.text} ${step.short ?? ""}`,
  })),
]);

const allTexts = [...chapterTexts, ...guideTexts];

// The button label is written "Next phase"; "the next phase starts by itself" is fine.
const BUTTON_NEXT_PHASE = [
  /\bNext phase\b/,
  /(press|click|tap)[^.;]{0,40}\bnext[\s-]+phase/i,
  /["“'][\s]*next[\s-]+phase[\s]*["”']/i,
  /\bwith[\s]+next[\s-]+phase\b/i,
];

// The speaker keeps the tiebreak and picks first (RULES.md 31.3); the phase does not.
const SPEAKER_ADVANCES = /(speaker|host)[^.;]*\b(advanc|end|finish|complet|continu)\w*[^.;]*\bphase\b/i;

// "by itself" / "on its own" / "no button" - the tolerant way the copy explains the auto step.
const BY_ITSELF = /by itself|by themselves|on its own|on their own|automatically|no button/i;

describe("tutorial copy: phases advance by themselves (T-0306)", () => {
  it("checks the chapter copy and the guide copy", () => {
    expect(chapterTexts.length).toBeGreaterThan(10);
    expect(guideTexts.length).toBeGreaterThan(10);
  });

  it("never sends a player to a Next phase button", () => {
    for (const { where, text } of allTexts) {
      for (const pattern of BUTTON_NEXT_PHASE) {
        expect(pattern.test(text), `${where} names the button: ${text}`).toBe(false);
      }
    }
  });

  it("never has the speaker or the host advance or end a phase", () => {
    for (const { where, text } of allTexts) {
      expect(SPEAKER_ADVANCES.test(text), `${where} hands the phase to the speaker: ${text}`).toBe(
        false,
      );
    }
  });

  it("says the status and agenda phases end by themselves", () => {
    const statusChapter = CHAPTERS.find((chapter) => chapter.id === "status")!;
    expect([statusChapter.intro, ...statusChapter.points].join("\n")).toMatch(BY_ITSELF);
    const roundChapter = CHAPTERS.find((chapter) => chapter.id === "round")!;
    expect(roundChapter.hint ?? "").toMatch(BY_ITSELF);

    for (const id of ["status", "agenda"]) {
      const guide = GUIDES.find((g) => g.id === id)!;
      expect(guide.steps.map((step) => step.text).join("\n"), `guide "${id}"`).toMatch(BY_ITSELF);
    }
  });
});

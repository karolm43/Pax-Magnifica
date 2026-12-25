/*
 * The area under the map (T-0925): the rows share their left, middle and right edges, and two boxes in a row end on
 * one line - in round 1 without a law and in a late round with six. Needs a real layout, which vitest does not have.
 * The late round is the scenario's own document with more on the table; the server's state is not touched.
 */
/// <reference lib="dom" />
import type { Page } from "@playwright/test";
import { expect, test } from "./fixtures";
import { createScenario } from "./tacticalScenario";

type Doc = {
  lawsInPlay?: object[];
  objectives: Record<"stage1Objectives" | "stage2Objectives" | "customObjectives", Record<string, unknown>[]>;
  playerData: { leaders: { type: string }[] }[];
};

const LAWS = ["minister_commerce", "minister_policy", "regulations", "conventions", "censure", "rep_govt"];
const SIZES = [[2560, 1440], [1920, 1080], [1366, 768]] as const;

/** Every objective open, seven sources of other points, six laws, and a borrowed commander who is exhausted. */
function lateRound(doc: Doc) {
  const { objectives } = doc;
  for (const card of [...objectives.stage1Objectives, ...objectives.stage2Objectives]) card.revealed = true;
  const [sample] = objectives.customObjectives;
  objectives.customObjectives = Array.from({ length: 7 }, (_, i) => ({ ...sample, key: `other-${i}`, name: `Other source ${i + 1}` }));
  doc.lawsInPlay = LAWS.map((id, i) => ({
    id, name: `Law ${i + 1}`, uniqueId: i, type: "Law", target: "", text1: "", text2: "", mapText: "",
    electedInfo: "For", electedFaction: null, electedType: null, controlTokens: [], displaysElectedFaction: false,
  }));
  doc.playerData[0].leaders = doc.playerData[0].leaders.map((leader) => ({
    ...leader, locked: false, exhausted: true, alliance: leader.type === "commander",
  }));
}

async function open(page: Page, change?: (doc: Doc) => void) {
  // The guide and its tips open on their own over the page; they are not what is measured here.
  await page.addInitScript(() => localStorage.setItem("tutorial:tips-off", "1"));
  await createScenario(page);
  if (change) {
    await page.route("**/web-data*", async (route) => {
      const response = await route.fetch();
      const doc = (await response.json()) as Doc;
      change(doc);
      await route.fulfill({ response, json: doc });
    });
  }
  await page.goto("/game");
  // The Objectives page has a race of its own; only the area under the map is measured.
  const area = page.locator("[data-jump-objectives]");
  // Run alone, this spec pays the cold Vite transform of the whole table (see board-rotation.e2e.ts).
  await expect(area.getByRole("group", { name: "Laws in play" })).toBeAttached({ timeout: 90_000 });
  return area;
}

for (const [name, change, laws] of [
  ["round 1 without a law", undefined, 0],
  ["a late round with six laws and every objective open", lateRound, 6],
] as const) {
  test(`the rows under the map share their edges in ${name}`, async ({ page }) => {
    test.setTimeout(180_000);
    const area = await open(page, change);
    await expect(area.getByRole("group", { name: "Laws in play" }).getByRole("button")).toHaveCount(laws);
    const group = (box: string) => area.getByRole("group", { name: box, exact: true });
    const boxes = {
      track: group("Victory track"),
      stage1: group("Stage I"),
      stage2: group("Stage II"),
      other: group("Other points"),
      laws: group("Laws in play"),
      race: area.getByRole("region", { name: /^First to/ }),
    };
    for (const [width, height] of SIZES) {
      await page.setViewportSize({ width, height });
      // The UI scale follows the window a moment later.
      await expect(async () => {
        const edges = Object.fromEntries(
          await Promise.all(
            Object.entries(boxes).map(async ([key, box]) => {
              const rect = await box.evaluate((el) => {
                const { left, right, top, bottom } = el.getBoundingClientRect();
                return { left, right, top, bottom };
              });
              return [key, rect] as const;
            }),
          ),
        );
        const same = (what: string, a: number, b: number) =>
          expect(Math.abs(a - b), `${what} at ${width}x${height}: ${a} and ${b}`).toBeLessThan(1);
        for (const key of ["track", "stage1", "other"]) same(`left edge of ${key} and the race`, edges[key].left, edges.race.left);
        for (const key of ["track", "stage2", "laws"]) same(`right edge of ${key} and the race`, edges[key].right, edges.race.right);
        for (const [left, right] of [["stage1", "stage2"], ["other", "laws"]]) {
          same(`top of ${left} and ${right}`, edges[left].top, edges[right].top);
          same(`bottom of ${left} and ${right}`, edges[left].bottom, edges[right].bottom);
          expect(edges[left].right, `${left} stands beside ${right}`).toBeLessThan(edges[right].left);
        }
        same("middle line, left side", edges.stage1.right, edges.other.right);
        same("middle line, right side", edges.stage2.left, edges.laws.left);
        // Fewer laws than other points beside them: one law a line (`--law-columns` is 1).
        const cards = await boxes.laws.getByRole("button").evaluateAll((all) => all.map((el) => el.getBoundingClientRect().toJSON() as DOMRect));
        for (const card of cards) same("left edge of a law and the first law", card.left, cards[0].left);
        expect(new Set(cards.map((card) => Math.round(card.top))).size, `lines of laws at ${width}x${height}`).toBe(laws);
      }).toPass({ timeout: 10_000 });
    }
  });
}

test("a leader's row under the map is one line that always says the state", async ({ page }) => {
  test.setTimeout(180_000);
  await open(page, lateRound);
  const rows = page.locator("[data-areas-scroller]").getByRole("button", { name: /exhausted$/ });
  await expect(rows).toHaveCount(3);
  for (const [width, height] of SIZES) {
    await page.setViewportSize({ width, height });
    await expect(async () => {
      for (const row of await rows.all()) {
        const caption = await row.locator("em").evaluate((em) => {
          const box = em.getBoundingClientRect();
          const state = em.children[0];
          const word = state.getBoundingClientRect();
          return {
            state: state.textContent,
            whole: word.left >= box.left - 1 && word.right <= box.right + 1 && word.top >= box.top - 1 && word.bottom <= box.bottom + 1,
            // One word is one line high. Both sizes are read on the screen: a computed `line-height` leaves out the UI scale.
            lines: box.height / word.height,
          };
        });
        expect(caption.state).toBe("exhausted");
        expect(caption.whole, `the state is not cut at ${width}x${height}`).toBe(true);
        expect(caption.lines, `lines of the caption at ${width}x${height}`).toBeCloseTo(1, 1);
      }
    }).toPass({ timeout: 10_000 });
  }
});

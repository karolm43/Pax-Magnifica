/*
 * "Seat on my side" (Display settings) is a lattice turn: tile POSITIONS move in
 * 60° steps, the painted tiles stay upright. These checks pin that down on a real
 * board — tile 101 sits straight north of the home system, so a half turn puts it
 * straight south of it, and no rotation matrix may appear on the painting.
 */
/// <reference lib="dom" />
import type { Page } from "@playwright/test";
import { expect, openMenu, startSoloGame, test } from "./fixtures";

/** Settings persist as flat keys in `ti4_settings`; the board is turned before boot. */
async function seatAtBottom(page: Page): Promise<void> {
  await page.addInitScript(() => {
    const raw = localStorage.getItem("ti4_settings");
    const current = raw ? (JSON.parse(raw) as Record<string, unknown>) : {};
    localStorage.setItem(
      "ti4_settings",
      JSON.stringify({
        ...current,
        skipPhases: true,
        rotateBoardToSeat: true,
        seatRotationSide: "bottom",
      }),
    );
  });
}

/** Screen offset of a tile image from the home system's image. */
async function offsetFromHome(page: Page, position: string) {
  const home = await page.locator("#tile-000 [data-map-tile-visual]").boundingBox();
  const tile = await page.locator(`#tile-${position} [data-map-tile-visual]`).boundingBox();
  if (!home || !tile) throw new Error(`tile ${position} is not painted`);
  return { x: tile.x - home.x, y: tile.y - home.y };
}

/**
 * |b| + |c| of the largest transform matrix on the tile and every ancestor: 0
 * unless the painting (board, layer or image) is turned.
 */
async function paintingRotation(page: Page) {
  return page.locator("#tile-000 [data-map-tile-visual]").evaluate((image) => {
    const skew = (element: Element) => {
      const transform = getComputedStyle(element).transform;
      const numbers = (transform.match(/-?[\d.]+(?:e-?\d+)?/g) ?? []).map(Number);
      const [b, c] =
        numbers.length === 6
          ? [numbers[1], numbers[2]]
          : numbers.length === 16
            ? [numbers[1], numbers[4]]
            : [0, 0];
      return Math.abs(b) + Math.abs(c);
    };
    let worst = skew(image);
    for (let node = image.parentElement; node; node = node.parentElement) {
      worst = Math.max(worst, skew(node));
    }
    return worst;
  });
}

test("seat rotation moves tile positions and leaves the painting upright", async ({
  page,
}) => {
  // First spec alphabetically: pays the cold Vite transform cost for the whole
  // game graph (~40 s for the GameMapPage import), so the 60 s default is too tight.
  test.setTimeout(180_000);
  await seatAtBottom(page);
  await startSoloGame(page);
  // The setup dialog keeps the board hidden; "Skip setup (random)" needs
  // `skipPhases`, which `seatAtBottom` stores with the rotation setting.
  await page.getByRole("button", { name: "Skip setup (random)" }).click();
  await expect(page.getByRole("dialog", { name: "Game setup" })).toBeHidden();
  await expect(page.locator("#tile-000 [data-map-tile-visual]")).toBeVisible();

  // Turned: the northern neighbour now lies straight south of the home system.
  const turned = await offsetFromHome(page, "101");
  expect(turned.y).toBeGreaterThan(50);
  expect(Math.abs(turned.x)).toBeLessThan(10);
  expect(await paintingRotation(page)).toBeLessThan(0.01);

  // Turning it off the way a player does: Settings -> Display.
  await (await openMenu(page)).getByRole("button", { name: "Settings" }).click();
  await page.getByRole("tab", { name: "Display" }).click();
  await page.getByRole("switch", { name: "Seat on my side" }).click();
  await page.keyboard.press("Escape");
  await expect(
    page.getByRole("switch", { name: "Seat on my side" }),
  ).toHaveCount(0);

  const unturned = await offsetFromHome(page, "101");
  expect(unturned.y).toBeLessThan(-50);
  expect(Math.abs(unturned.x)).toBeLessThan(10);
  expect(await paintingRotation(page)).toBeLessThan(0.01);
});

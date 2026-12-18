import { closeFactionBriefing, expect, openSoloIntro, test } from "./fixtures";

// The shell gallery stops at the lobby. Exercise the real transition into setup too.
test.describe.configure({ timeout: 240_000 });
test("the opening reveals two equal, upright objective cards", async ({ page }) => {
  const sizes = [[2560, 1440], [1280, 720], [1366, 768], [1920, 1080]] as const;
  const shot = async (scene: string, width: number) => {
    if (process.env.OPENING_SHOTS) {
      await page.screenshot({ path: `../fuzz_reports/shell/shots/${scene}__${width}.png` });
    }
  };
  if (process.env.OPENING_SHOTS) {
    for (const [width, height] of sizes) {
      await page.setViewportSize({ width, height });
      await page.goto("/", { waitUntil: "domcontentloaded" });
      for (const [scene, name] of [["boot", /STUDIO ADEPTUS/], ["boot-partner", /SKN JUGO/]] as const) {
        await expect(page.getByRole("heading", { name })).toBeVisible({ timeout: 40_000 });
        await page.waitForTimeout(900);
        await shot(scene, width);
      }
    }
  }
  const faction = "The Federation of Sol";
  await page.emulateMedia({ reducedMotion: "reduce" });
  await openSoloIntro(page, faction);
  const intro = page.getByRole("dialog", { name: "Game introduction" });
  await expect(intro.getByRole("button", { name: "Begin" })).toBeVisible();
  for (const [width, height] of sizes) {
    await page.setViewportSize({ width, height });
    await shot("game-intro", width);
  }
  await intro.getByRole("button", { name: "Begin" }).click();
  await expect(page).toHaveURL(/\/game$/);
  await closeFactionBriefing(page, faction);
  await page.emulateMedia({ reducedMotion: "no-preference" });
  const setup = page.getByRole("dialog", { name: "Game setup" });
  const pause = await page.addStyleTag({ content: 'article[aria-label] > div { animation-play-state: paused !important; }' });
  await setup.getByRole("button", { name: /^Secret objective: / }).first().click();
  await setup.getByRole("button", { name: "Ready" }).click();
  const cards = setup.getByRole("region", { name: "Stage I objectives" }).getByRole("article");
  await expect(cards).toHaveCount(2);
  await expect(cards.first()).toContainText("1 VP");
  await expect.poll(() => cards.evaluateAll((nodes) =>
    nodes.map((node) => node.firstElementChild!.getAnimations().length),
  )).toEqual([1, 1]);
  for (const [width, height] of sizes) {
    await page.setViewportSize({ width, height });
    await shot("objective-backs", width);
  }
  await pause.evaluate((style: HTMLStyleElement) => style.remove());
  await cards.evaluateAll(async (nodes) => {
    await Promise.all(nodes.flatMap((node) => node.firstElementChild!.getAnimations().map((a) => a.finished)));
  });
  await page.emulateMedia({ reducedMotion: "reduce" });
  await expect.poll(() => cards.evaluateAll((nodes) =>
    nodes.map((node) => getComputedStyle(node.firstElementChild!).animationName),
  )).toEqual(["none", "none"]);
  for (const [width, height] of sizes) {
    await page.setViewportSize({ width, height });
    const [left, right] = await cards.evaluateAll((nodes) => nodes.map((node) => {
      const { width, height, top } = node.getBoundingClientRect();
      return { width, height, top, transform: getComputedStyle(node.firstElementChild!).transform };
    }));
    expect(left).toEqual(right);
    expect(left.width / left.height).toBeCloseTo(92 / 128, 3);
    expect(left.transform).toBe("none");
    await expect(setup.getByRole("button", { name: "Begin the Strategy Phase" })).toBeInViewport({ ratio: 1 });
    await shot("objective-reveal", width);
  }
});

/*
 * T-0879: "Fly" sends the ships it names. Real pointer input on the backend-built board of
 * tacticalScenario.ts (my fleet in 102) plus two cruisers in 106, both next to the active 101.
 */
import type { Page } from "@playwright/test";
import { expect, test } from "./fixtures";
import { clickTileAt, createScenario, dismissStartOverlays } from "./tacticalScenario";

type State = {
  active_system: string | null;
  systems: Record<string, { space_units: Record<string, Record<string, number>> } & Record<string, unknown>>;
};

async function readState(page: Page): Promise<State> {
  const response = await page.request.get("/bot/state");
  return ((await response.json()) as { state: State }).state;
}

const mine = async (page: Page, position: string) =>
  (await readState(page)).systems[position]?.space_units.p1 ?? {};

/** Paths of the tactical requests the client sends from now on. */
function watchRequests(page: Page) {
  const sent: { path: string; body: string }[] = [];
  page.on("request", (request) => {
    const path = new URL(request.url()).pathname;
    if (request.method() === "POST" && path.includes("/tactical/")) {
      sent.push({ path, body: request.postData() ?? "" });
    }
  });
  const of = (end: string) => sent.filter((r) => r.path.endsWith(end));
  return { batches: () => of("/tactical/move-batch"), skips: () => of("/tactical/step/next") };
}

async function openActivated(page: Page) {
  await createScenario(page);
  const state = await readState(page);
  state.systems["106"] = {
    ...state.systems["102"],
    position: "106",
    system_id: "34",
    space_units: { p1: { cruiser: 2 } },
    planet_units: {},
    planet_owners: {},
  };
  const saved = await page.request.put("/bot/state", { data: state });
  expect(saved.ok(), await saved.text()).toBe(true);
  await page.addInitScript(() => {
    localStorage.setItem("ti4_settings", JSON.stringify({ adminFastMode: true, skipPhases: true }));
    localStorage.setItem("tutorial:tips-off", "1");
  });
  await page.setViewportSize({ width: 1920, height: 1080 });
  await page.goto("/game");
  await dismissStartOverlays(page);
  await clickTileAt(page, "101");
  await page
    .getByRole("menu", { name: "Activate system" })
    .getByRole("menuitem", { name: "Activate system", exact: true })
    .click();
  const panel = page.getByRole("region", { name: "Tactical action" });
  await expect(panel.getByRole("button", { name: "Undo activation" })).toBeEnabled();
  await expect(page.locator("#tile-102 [data-route-pick], #tile-102[data-route-pick]").first()).toBeAttached();
  return panel;
}

const stack = (page: Page, position: string, asyncId: string) =>
  page.locator(`#tile-${position} [data-ship-async="${asyncId}"]`).first();

/** Drags a unit stack onto the active system, step by step like a hand. */
async function dropOnActive(page: Page, position: string, asyncId: string) {
  const box = await stack(page, position, asyncId).boundingBox();
  if (!box) throw new Error(`No ${asyncId} drawn in ${position}`);
  let to = { x: 0, y: 0 };
  await clickTileAt(page, "101", (x, y) => {
    to = { x, y };
    return Promise.resolve();
  });
  await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2);
  await page.mouse.down();
  await page.mouse.move(to.x, to.y, { steps: 12 });
  await page.mouse.up();
}

test.describe("Move Ships: nothing picked is lost", () => {
  test.setTimeout(120_000);

  test("a dropped stack flies with one press of Fly", async ({ page }) => {
    const panel = await openActivated(page);
    const sent = watchRequests(page);
    await dropOnActive(page, "102", "cv");
    await expect(panel.getByRole("list", { name: "Flight plan" })).toContainText(/\d+ free cargo slots/);
    await panel.getByRole("button", { name: "Fly 2 ships from 1 system" }).click();
    await expect.poll(() => mine(page, "101")).toMatchObject({ carrier: 2 });
    expect(sent.batches()).toHaveLength(1);
  });

  test("a Ctrl selection flies exactly what was selected", async ({ page }) => {
    const panel = await openActivated(page);
    const sent = watchRequests(page);
    await stack(page, "102", "cv").click({ modifiers: ["Control"] });
    await dropOnActive(page, "102", "cv");
    await panel.getByRole("button", { name: "Fly 1 ship from 1 system" }).click();
    await expect.poll(() => mine(page, "101")).toMatchObject({ carrier: 1 });
    expect(await mine(page, "102")).toMatchObject({ carrier: 1, dreadnought: 1 });
    expect(sent.batches()).toHaveLength(1);
  });

  test("drops from two systems fly together", async ({ page }) => {
    const panel = await openActivated(page);
    const sent = watchRequests(page);
    await dropOnActive(page, "102", "cv");
    await dropOnActive(page, "106", "ca");
    await panel.getByRole("button", { name: "Fly 4 ships from 2 systems" }).click();
    await expect.poll(() => mine(page, "101")).toMatchObject({ carrier: 2, cruiser: 2 });
    expect(sent.batches()).toHaveLength(1);
  });

  test("the controls of the docked panel and the picker both add the leg", async ({ page }) => {
    const panel = await openActivated(page);
    const sent = watchRequests(page);
    await expect(panel.getByRole("button", { name: /without moving$/ })).toBeVisible();
    const pickOne = async (position: string, ship: RegExp) => {
      await clickTileAt(page, position);
      const picker = page.getByRole("group", { name: `Pick units moving from ${position}` });
      await picker.getByRole("button", { name: ship }).click();
      return picker;
    };
    await pickOne("102", /Carrier.*selected$/);
    await panel.getByRole("button", { name: "Add to flight plan (1 ship)" }).click();
    await expect(panel.getByRole("button", { name: "Fly 1 ship from 1 system" })).toBeEnabled();
    const picker = await pickOne("106", /Cruiser.*selected$/);
    await picker.getByRole("button", { name: /^Add 1/ }).click();
    await panel.getByRole("button", { name: "Fly 2 ships from 2 systems" }).click();
    await expect.poll(() => mine(page, "101")).toMatchObject({ carrier: 1, cruiser: 1 });
    expect(sent.batches()).toHaveLength(1);
  });

  test("a click on the empty board drops an unfinished pick", async ({ page }) => {
    const panel = await openActivated(page);
    await clickTileAt(page, "102");
    const picker = page.getByRole("group", { name: "Pick units moving from 102" });
    await picker.getByRole("button", { name: /Carrier.*selected$/ }).click();
    await expect(panel.getByRole("button", { name: "Fly 1 ship from 1 system" })).toBeVisible();
    await clickTileAt(page, "104");
    await expect(picker).toBeHidden();
    await expect(panel.getByRole("button", { name: /without moving$/ })).toBeVisible();
  });

  test("Undo activation sends no next step, also with a pick open", async ({ page }) => {
    const panel = await openActivated(page);
    const sent = watchRequests(page);
    await dropOnActive(page, "102", "cv");
    await expect(panel.getByRole("button", { name: "Fly 2 ships from 1 system" })).toBeEnabled();
    await panel.getByRole("button", { name: "Undo activation" }).click();
    await expect.poll(async () => (await readState(page)).active_system).toBeNull();
    // The surplus request came right after the undo: give it the time to show up.
    await page.waitForTimeout(1_500);
    expect(sent.skips()).toEqual([]);
    expect(await mine(page, "102")).toMatchObject({ carrier: 2, dreadnought: 1 });
  });
});

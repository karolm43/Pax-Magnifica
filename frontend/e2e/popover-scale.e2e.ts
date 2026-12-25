/*
 * T-0872: help popovers land next to their anchor at every UI scale.
 *
 * The whole UI is scaled with CSS `zoom` on <html> (0.85 below 1, 1, 1.25 above 1 here:
 * a 3440x1080 window has automatic scale 1 (the height ratio caps it), so the Settings
 * slider is the effective scale; the wide window also keeps the top-bar resource strip's
 * help buttons visible instead of fit-stripped away).
 * jsdom has no layout, so the position is proven in a real browser: the gap between the
 * button and its popover (client px, from getBoundingClientRect via boundingBox) must stay
 * within the configured offset plus the arrow, and the popover must be fully inside the
 * window. Three anchors: the top-bar help button, a planet card in the bottom hand dock,
 * and the help button inside the open tactical-action panel.
 *
 * The board is the tactical-flow scenario (backend-built state, one activation) so the
 * tactical panel is a real open window; the scale is then changed by reloading /game,
 * which keeps the backend state. Scenario and board helpers live in
 * `e2e/tacticalScenario.ts`, shared with tactical-flow.e2e.ts.
 *
 * Attempt 2 also proves the portal roots add no scroll height on `/` (both mounted, three
 * scales), measures the battle-window help popover and one ds Select inside the God Mode
 * editor Modal, and a popover on the scrolled `/rules` page (at 0.85, where the zoom bug
 * shows).
 */
import type { Locator } from "@playwright/test";
import { expect, openMenu, test } from "./fixtures";
import { clickTileAt, createScenario, dismissStartOverlays } from "./tacticalScenario";

const SCALES = [0.85, 1, 1.25] as const;

/**
 * Client-px slack on top of `(offset + arrow) * scale` in the gap bounds below.
 * `boundingBox()` returns fractional client px: at zoom 0.85/1.25 a layout length lands
 * between client pixels, and Floating UI rounds its coordinates (by devicePixelRatio), so
 * an exact landing reads a few client px off. 6px covers that rounding at all three scales
 * while staying two orders of magnitude below the defect this guards (100px+ at 0.85).
 */
const ROUNDING_PX = 6;

type Box = { x: number; y: number; width: number; height: number };

/** Waits until the element's client box stops moving (positioning pass + open animation). */
async function settledBox(locator: Locator): Promise<Box> {
  await expect(locator).toBeVisible({ timeout: 15_000 });
  let previous: Box | null = null;
  const deadline = Date.now() + 10_000;
  while (Date.now() < deadline) {
    const box = await locator.boundingBox();
    expect(box, "element has a layout box").not.toBeNull();
    if (
      previous &&
      Math.abs(box!.x - previous.x) < 0.6 &&
      Math.abs(box!.y - previous.y) < 0.6 &&
      Math.abs(box!.width - previous.width) < 0.6 &&
      Math.abs(box!.height - previous.height) < 0.6
    ) {
      return box!;
    }
    previous = box!;
    await locator.page().waitForTimeout(120);
  }
  throw new Error("element box never settled");
}

/** Fully inside the window (client px against the viewport size). */
function expectInsideWindow(box: Box, scale: number): void {
  expect(box.x, `scale ${scale}: popover left inside window`).toBeGreaterThanOrEqual(0);
  expect(box.y, `scale ${scale}: popover top inside window`).toBeGreaterThanOrEqual(0);
  expect(box.x + box.width, `scale ${scale}: popover right inside window`).toBeLessThanOrEqual(3440);
  expect(box.y + box.height, `scale ${scale}: popover bottom inside window`).toBeLessThanOrEqual(1080);
}

test("help popovers sit next to their button at UI scales 0.85 / 1 / 1.25", async ({ page }) => {
  test.setTimeout(300_000);
  await createScenario(page);
  await page.addInitScript(() => {
    const raw = localStorage.getItem("ti4_settings");
    const current = raw ? (JSON.parse(raw) as Record<string, unknown>) : {};
    localStorage.setItem(
      "ti4_settings",
      // Preserve a uiScale the test set before a reload; default 1 on the first load.
      JSON.stringify({ ...current, adminFastMode: true, skipPhases: true, uiScale: current.uiScale ?? 1 }),
    );
    localStorage.setItem("tutorial:tips-off", "1");
  });
  await page.setViewportSize({ width: 3440, height: 1080 });
  const tableReady = page.waitForResponse(
    (response) => response.url().endsWith("/web-data") && response.ok(),
    { timeout: 90_000 },
  );
  await page.goto("/game");
  await tableReady;
  await dismissStartOverlays(page);
  await expect(page.locator("#tile-101 [data-planet-circle]").first()).toBeVisible({
    timeout: 30_000,
  });

  const panel = page.getByRole("region", { name: "Tactical action" });
  await clickTileAt(page, "101");
  const confirm = page.getByRole("menu", { name: "Activate system" });
  await expect(confirm).toBeVisible();
  await confirm.getByRole("menuitem", { name: "Activate system", exact: true }).click();
  await expect(confirm).toBeHidden();
  await expect(panel).toBeVisible({ timeout: 15_000 });

  const topHelp = page.getByRole("button", { name: "Help: Trade goods and commodities" });
  const topPopover = page.getByRole("dialog", { name: "Trade goods & commodities" });
  const panelHelp = panel.getByRole("button", { name: "Help: Tactical action" });
  const panelPopover = page.getByRole("dialog", { name: "Tactical action" });
  const dock = page.getByRole("region", { name: "Your hand" });
  const planetCard = dock.getByText("Lisis", { exact: true }).first();

  for (const scale of SCALES) {
    await page.evaluate((value) => {
      const raw = localStorage.getItem("ti4_settings");
      const current = raw ? (JSON.parse(raw) as Record<string, unknown>) : {};
      localStorage.setItem("ti4_settings", JSON.stringify({ ...current, uiScale: value }));
    }, scale);
    await page.reload({ waitUntil: "domcontentloaded" });
    await dismissStartOverlays(page);
    await expect(topHelp).toBeVisible({ timeout: 30_000 });
    await expect(panel).toBeVisible({ timeout: 30_000 });
    // The effective scale really is the configured one (3440x1080 -> automatic scale 1).
    const effective = await page.evaluate(() => {
      const root = document.documentElement;
      return Number.parseFloat(root.style.getPropertyValue("--ui-scale") || getComputedStyle(root).zoom);
    });
    expect(effective, `scale ${scale} applied`).toBeCloseTo(scale, 2);

    // --- Top-bar button: popover below it, offset 6 layout px.
    await topHelp.click();
    const topBox = await settledBox(topPopover);
    const topButton = await settledBox(topHelp);
    expect(topButton.y, `scale ${scale}: anchor is in the top bar`).toBeLessThan(1080 * 0.15);
    const topGap = topBox.y - (topButton.y + topButton.height);
    expect(topGap, `scale ${scale}: top popover gap`).toBeGreaterThanOrEqual(-2);
    expect(topGap, `scale ${scale}: top popover gap within offset+arrow`).toBeLessThanOrEqual(
      (6 + 10) * scale + ROUNDING_PX,
    );
    expectInsideWindow(topBox, scale);
    await topHelp.click();
    await expect(topPopover).toBeHidden();

    // --- The name of the top-bar menu button (hover).
    const menuButton = page.getByRole("button", { name: "Menu", exact: true });
    await menuButton.hover();
    const tip = menuButton.locator("[data-tip]");
    const tipBox = await settledBox(tip);
    const lensBox = await settledBox(menuButton);
    const tipGap = tipBox.y - (lensBox.y + lensBox.height);
    expect(tipGap, `scale ${scale}: top tooltip gap`).toBeGreaterThanOrEqual(-2);
    expect(tipGap, `scale ${scale}: top tooltip gap within offset+arrow`).toBeLessThanOrEqual(
      (6 + 10) * scale + ROUNDING_PX,
    );
    expectInsideWindow(tipBox, scale);
    await page.mouse.move(1720, 540);
    await expect(tip).toBeHidden();

    // --- Inside the open tactical panel: popover below its help button, offset 6.
    await expect(panelHelp).toBeVisible();
    const panelBoxBefore = await settledBox(panel);
    await panelHelp.click();
    const panelPopBox = await settledBox(panelPopover);
    const panelButton = await settledBox(panelHelp);
    expect(panelButton.x, `scale ${scale}: help button inside the panel`).toBeGreaterThanOrEqual(
      panelBoxBefore.x,
    );
    expect(panelButton.x + panelButton.width).toBeLessThanOrEqual(
      panelBoxBefore.x + panelBoxBefore.width,
    );
    const panelGap = panelPopBox.y - (panelButton.y + panelButton.height);
    expect(panelGap, `scale ${scale}: in-window popover gap`).toBeGreaterThanOrEqual(-2);
    expect(panelGap, `scale ${scale}: in-window popover gap within offset+arrow`).toBeLessThanOrEqual(
      (6 + 10) * scale + ROUNDING_PX,
    );
    expectInsideWindow(panelPopBox, scale);
    await panelHelp.click();
    await expect(panelPopover).toBeHidden();

    // --- Near the lower edge: planet card in the bottom hand dock, popover above it.
    await dock.getByRole("tab", { name: /^Planets/ }).click();
    await expect(planetCard).toBeVisible({ timeout: 15_000 });
    // The popover anchor is the card's root stack; the name text sits inside it.
    const cardBox = await planetCard.evaluate((el) => {
      const anchor = el.closest("[data-search-key]") ?? el;
      const rect = anchor.getBoundingClientRect();
      return { x: rect.x, y: rect.y, width: rect.width, height: rect.height };
    });
    expect(
      cardBox.y + cardBox.height,
      `scale ${scale}: planet card anchor is near the lower edge`,
    ).toBeGreaterThan(1080 * 0.75);
    await planetCard.click();
    // The details card popover for this planet (portal popup holding its name + values).
    const planetPopover = page.locator("#ds-portal-root [data-open]").filter({ hasText: "Lisis" }).last();
    const planetBox = await settledBox(planetPopover);
    const planetGap = cardBox.y - (planetBox.y + planetBox.height);
    expect(planetGap, `scale ${scale}: dock popover gap`).toBeGreaterThanOrEqual(-2);
    // SmoothPopover default offset 8 layout px (no arrow on the bare dropdown).
    expect(planetGap, `scale ${scale}: dock popover gap within offset+arrow`).toBeLessThanOrEqual(
      (8 + 10) * scale + ROUNDING_PX,
    );
    expectInsideWindow(planetBox, scale);
    await planetCard.click();
    await expect(planetPopover).toBeHidden();
  }

  // --- Once, at scale 1: first a ds Select inside a real ds Modal window, then a help
  // popover inside the battle scene window (FullscreenWindow/Dialog) after flying in.
  await page.evaluate(() => {
    const raw = localStorage.getItem("ti4_settings");
    const current = raw ? (JSON.parse(raw) as Record<string, unknown>) : {};
    localStorage.setItem("ti4_settings", JSON.stringify({ ...current, uiScale: 1 }));
  });
  await page.reload({ waitUntil: "domcontentloaded" });
  await dismissStartOverlays(page);
  await expect(panel).toBeVisible({ timeout: 30_000 });
  // --- Once, at scale 1: one ds Select inside a real ds Modal window (God Mode player
  // editor, opened from the top-bar menu over the battle scene). The Select popup is
  // portaled, so it is located by its popup class, not by role.
  await (await openMenu(page)).getByRole("button", { name: "Edit players" }).click();
  const editor = page.getByRole("dialog", { name: "God Mode · edit player" });
  await expect(editor).toBeVisible({ timeout: 15_000 });
  const editorBox = await settledBox(editor);
  await editor.getByRole("tab", { name: /^Tech/ }).click();
  const techTrigger = editor.locator("button", { hasText: "Add technology" }).first();
  await expect(techTrigger).toBeVisible({ timeout: 15_000 });
  await techTrigger.click();
  const selectPopup = page.locator('[class*="selectPopup"]');
  const selectPopBox = await settledBox(selectPopup);
  const techBox = await settledBox(techTrigger);
  expect(techBox.x, "select trigger inside the editor Modal").toBeGreaterThanOrEqual(editorBox.x);
  expect(techBox.x + techBox.width, "select trigger inside the editor Modal").toBeLessThanOrEqual(
    editorBox.x + editorBox.width,
  );
  // Select positioner sideOffset 4 layout px, no arrow (scale 1 here).
  const selectGap = selectPopBox.y - (techBox.y + techBox.height);
  expect(selectGap, "in-Modal select popup gap").toBeGreaterThanOrEqual(-2);
  expect(selectGap, "in-Modal select popup gap within offset+rounding").toBeLessThanOrEqual(
    4 + ROUNDING_PX,
  );
  expectInsideWindow(selectPopBox, 1);
  await editor.getByRole("button", { name: "Close", exact: true }).first().click();
  await expect(editor).toBeHidden();

  await clickTileAt(page, "102");
  const picker = page.getByRole("group", { name: "Pick units moving from 102" });
  await expect(picker).toBeVisible({ timeout: 15_000 });
  await picker.getByRole("button", { name: /Carrier.*selected$/ }).click({ modifiers: ["Shift"] });
  await picker.getByRole("button", { name: /Dreadnought.*selected$/ }).click({ modifiers: ["Shift"] });
  await picker.getByRole("button", { name: /Spec Ops.*selected$/ }).click({ modifiers: ["Shift"] });
  await picker.getByRole("button", { name: /^Add\b/ }).click();
  await expect(picker).toBeHidden();
  await panel.getByRole("button", { name: /^Fly \d+ ship/ }).click();
  const cannonPass = panel.getByRole("button", { name: "Don't fire", exact: true });
  await expect(cannonPass).toBeVisible({ timeout: 15_000 });
  await cannonPass.click();
  await panel.getByRole("button", { name: "Next step", exact: true }).click();

  const battle = page.getByRole("dialog", { name: /^Space combat:/ });
  await expect(battle).toBeVisible({ timeout: 20_000 });
  const battleBox = await settledBox(battle);
  const battleHelp = battle.getByRole("button", { name: "Help: Combat" });
  await expect(battleHelp).toBeVisible({ timeout: 15_000 });
  const battleHelpBox = await settledBox(battleHelp);
  expect(battleHelpBox.x, "battle help inside the battle window").toBeGreaterThanOrEqual(battleBox.x);
  expect(battleHelpBox.x + battleHelpBox.width, "battle help inside the battle window").toBeLessThanOrEqual(
    battleBox.x + battleBox.width,
  );
  await battleHelp.click();
  // CSS locator, not role: the battle Dialog marks the rest of the page aria-hidden,
  // which hides the portaled popover from the a11y tree (it is visibly open next to "?").
  const battlePopover = page.locator("#ds-portal-root [data-open]").filter({ hasText: "How combat works" }).last();
  const battlePopBox = await settledBox(battlePopover);
  // HelpPopover offset 6 layout px, position bottom-end (scale 1 here).
  const battleGap = battlePopBox.y - (battleHelpBox.y + battleHelpBox.height);
  expect(battleGap, "in-battle-window popover gap").toBeGreaterThanOrEqual(-2);
  expect(battleGap, "in-battle-window popover gap within offset+arrow").toBeLessThanOrEqual(
    (6 + 10) * 1 + ROUNDING_PX,
  );
  expectInsideWindow(battlePopBox, 1);
  await battleHelp.click();
  await expect(battlePopover).toBeHidden();

});

// T-0926: an information card never covers the token whose pointer opened it, at the 2560x1440
// auto scale (1.083). The pointer rests on the upper, middle and lower part of an Ingress token
// for 3 s: the map lines start once (one enter, no leave), the card opens once above the token
// and stays; a card that only informs does not take the pointer from the token.
test("an Ingress token keeps its card above it at 2560x1440 (scale 1.083)", async ({ page }) => {
  test.setTimeout(240_000);
  await page.setViewportSize({ width: 2560, height: 1440 });
  await page.addInitScript(() => {
    const raw = localStorage.getItem("ti4_settings");
    const current = raw ? (JSON.parse(raw) as Record<string, unknown>) : {};
    localStorage.setItem(
      "ti4_settings",
      JSON.stringify({ ...current, adminFastMode: true, skipPhases: true, uiScale: 1 }),
    );
    localStorage.setItem("tutorial:tips-off", "1");
  });
  await createScenario(page);
  const stateResponse = await page.request.get("/bot/state");
  const body = (await stateResponse.json()) as {
    state: { systems: Record<string, Record<string, unknown>> };
  };
  body.state.systems["102"].ingress_token = true;
  const saved = await page.request.put("/bot/state", { data: body.state });
  expect(saved.ok(), await saved.text()).toBe(true);

  const tableReady = page.waitForResponse(
    (response) => response.url().endsWith("/web-data") && response.ok(),
    { timeout: 90_000 },
  );
  await page.goto("/game", { waitUntil: "domcontentloaded" });
  await tableReady;
  await dismissStartOverlays(page);
  const token = page.getByRole("button", { name: "Ingress" }).first();
  await expect(token).toBeVisible({ timeout: 30_000 });
  const scale = await page.evaluate(() =>
    Number.parseFloat(document.documentElement.style.zoom || getComputedStyle(document.documentElement).zoom),
  );
  expect(scale, "the 2560x1440 automatic UI scale").toBeCloseTo(1.0833, 2);

  await token.evaluate((el) => {
    const counts = { enter: 0, leave: 0 };
    (window as unknown as { __ingressCounts: typeof counts }).__ingressCounts = counts;
    el.addEventListener("mouseenter", () => {
      counts.enter += 1;
    });
    el.addEventListener("mouseleave", () => {
      counts.leave += 1;
    });
  });

  const tokenBox = await token.boundingBox();
  expect(tokenBox).not.toBeNull();
  const cx = tokenBox!.x + tokenBox!.width / 2;
  for (const fraction of [0.25, 0.5, 0.75]) {
    await page.mouse.move(cx, tokenBox!.y + tokenBox!.height * fraction);
    await page.waitForTimeout(1000);
  }

  const card = page
    .locator("#ds-portal-root [data-open]")
    .filter({ hasText: "A tear leading into the Fracture" })
    .last();
  await expect(card).toBeVisible({ timeout: 5_000 });
  const cardBox = await settledBox(card);
  expect(cardBox.y + cardBox.height, "the card stands above the token").toBeLessThanOrEqual(
    tokenBox!.y + 0.5,
  );
  expect(Math.abs(cardBox.x + cardBox.width / 2 - cx), "the card is centred on the token").toBeLessThan(3);
  const counts = await page.evaluate(
    () => (window as unknown as { __ingressCounts: { enter: number; leave: number } }).__ingressCounts,
  );
  expect(counts, "the pointer started on the token once and never left it").toEqual({ enter: 1, leave: 0 });
  const under = await page.evaluate(([x, y]) => {
    const el = document.elementFromPoint(x, y);
    return { inCard: !!el?.closest("#ds-portal-root"), aria: el?.closest('[role="button"]')?.getAttribute("aria-label") };
  }, [cx, tokenBox!.y + tokenBox!.height / 2]);
  expect(under, "the card does not cover the token").toEqual({ inCard: false, aria: "Ingress" });
});

test("portal roots add no scroll height; popover on a scrolled page", async ({ page }) => {
  test.setTimeout(240_000);
  await page.setViewportSize({ width: 3440, height: 1080 });
  await page.addInitScript(() => {
    const raw = localStorage.getItem("ti4_settings");
    const current = raw ? (JSON.parse(raw) as Record<string, unknown>) : {};
    localStorage.setItem(
      "ti4_settings",
      JSON.stringify({ ...current, uiScale: current.uiScale ?? 1 }),
    );
    localStorage.setItem("tutorial:tips-off", "1");
  });

  // Both portal roots mounted on `/`: out of flow, so the document is exactly one window
  // high at every scale (attempt 1's in-flow 1px roots added 1-2px and a possible scrollbar).
  await page.goto("/", { waitUntil: "domcontentloaded" });
  for (const scale of SCALES) {
    await page.evaluate((value) => {
      const raw = localStorage.getItem("ti4_settings");
      const current = raw ? (JSON.parse(raw) as Record<string, unknown>) : {};
      localStorage.setItem("ti4_settings", JSON.stringify({ ...current, uiScale: value }));
    }, scale);
    await page.reload({ waitUntil: "domcontentloaded" });
    await expect(page.getByRole("button", { name: "Play", exact: true })).toBeVisible({
      timeout: 30_000,
    });
    const metrics = await page.evaluate(async () => {
      const overlays = (await import("/src/ds/overlays.tsx")) as {
        getPortalRoot: () => void;
        getScenePortalRoot: () => void;
      };
      overlays.getPortalRoot();
      overlays.getScenePortalRoot();
      const doc = document.documentElement;
      const portal = document.getElementById("ds-portal-root");
      const scene = document.getElementById("ds-scene-portal-root");
      const describe = (el: HTMLElement | null) => {
        if (!el) return null;
        const style = getComputedStyle(el);
        return {
          position: style.position,
          pointerEvents: style.pointerEvents,
          offsetHeight: el.offsetHeight,
        };
      };
      return {
        scrollHeight: doc.scrollHeight,
        clientHeight: doc.clientHeight,
        scrollWidth: doc.scrollWidth,
        clientWidth: doc.clientWidth,
        portal: describe(portal),
        scene: describe(scene),
      };
    });
    expect(metrics.portal, `scale ${scale}: portal root mounted`).not.toBeNull();
    expect(metrics.scene, `scale ${scale}: scene root mounted`).not.toBeNull();
    // The measurable box is still there (Floating UI scale), but out of flow and click-through.
    expect(metrics.portal!.offsetHeight, `scale ${scale}: portal root measurable`).toBeGreaterThan(0);
    expect(metrics.portal!.position, `scale ${scale}: portal root out of flow`).toBe("absolute");
    expect(metrics.portal!.pointerEvents, `scale ${scale}: portal root click-through`).toBe("none");
    expect(metrics.scene!.position, `scale ${scale}: scene root out of flow`).toBe("absolute");
    expect(metrics.scrollHeight, `scale ${scale}: no extra scroll height`).toBe(metrics.clientHeight);
    expect(metrics.scrollWidth, `scale ${scale}: no extra scroll width`).toBe(metrics.clientWidth);
  }

  // The scrolled-page measurement runs at 0.85, where the zoom bug actually shows (at
  // scale 1 client px and layout px coincide and the defect is invisible).
  await page.evaluate(() => {
    const raw = localStorage.getItem("ti4_settings");
    const current = raw ? (JSON.parse(raw) as Record<string, unknown>) : {};
    localStorage.setItem("ti4_settings", JSON.stringify({ ...current, uiScale: 0.85 }));
  });

  // The popover still lands at its anchor on a page that really scrolls, scrolled down:
  // a rules-page component link (SmoothPopover, position bottom, offset 8) opened near the
  // bottom of the document. It may flip above the link near the viewport edge, so the gap
  // is measured on whichever side it lands.
  await page.goto("/rules", { waitUntil: "domcontentloaded" });
  const rulesScale = await page.evaluate(() => {
    const root = document.documentElement;
    return Number.parseFloat(root.style.getPropertyValue("--ui-scale") || getComputedStyle(root).zoom);
  });
  expect(rulesScale, "scrolled-page measurement runs at scale 0.85").toBeCloseTo(0.85, 2);
  const cardLink = page.getByRole("button", { name: /^Show card:/ }).last();
  await expect(cardLink).toBeVisible({ timeout: 30_000 });
  await cardLink.click();
  // The rules page scrolls in an inner container, not the window: walk up from the link.
  const scrolled = await cardLink.evaluate((el) => {
    let node: HTMLElement | null = el;
    while (node) {
      if (node.scrollTop > 0) return node.scrollTop;
      node = node.parentElement;
    }
    return 0;
  });
  expect(scrolled, "the popover was opened on a scrolled page").toBeGreaterThan(0);
  const rulesPopover = page.locator("#ds-portal-root [data-open]").last();
  const rulesPopBox = await settledBox(rulesPopover);
  const rulesLinkBox = await settledBox(cardLink);
  const rulesGap =
    rulesPopBox.y >= rulesLinkBox.y + rulesLinkBox.height
      ? rulesPopBox.y - (rulesLinkBox.y + rulesLinkBox.height)
      : rulesLinkBox.y - (rulesPopBox.y + rulesPopBox.height);
  expect(rulesGap, "scrolled-page popover gap").toBeGreaterThanOrEqual(-2);
  expect(rulesGap, "scrolled-page popover gap within offset+arrow").toBeLessThanOrEqual(
    (8 + 10) * 0.85 + ROUNDING_PX,
  );
  expectInsideWindow(rulesPopBox, 0.85);

  // The zero-specificity portal opt-in must not re-enable the tutorial rings: a real
  // element carrying the module's ring class under the root computes `none`, while the
  // callout class computes `auto`. (Reaching a live tutorial spotlight in this spec is
  // disproportionate; the classes are imported from the shipped module stylesheet.)
  const pointerEvents = await page.evaluate(async () => {
    const css = (await import("/src/domains/tutorial/TutorialSpotlight.module.css")) as {
      default: Record<string, string>;
    };
    const root = document.getElementById("ds-portal-root")!;
    const ring = document.createElement("div");
    ring.className = css.default.ring;
    const callout = document.createElement("div");
    callout.className = css.default.callout;
    root.append(ring, callout);
    const result = {
      ring: getComputedStyle(ring).pointerEvents,
      callout: getComputedStyle(callout).pointerEvents,
    };
    ring.remove();
    callout.remove();
    return result;
  });
  expect(pointerEvents.ring, "tutorial ring stays click-through under the portal root").toBe("none");
  expect(pointerEvents.callout, "tutorial callout receives clicks under the portal root").toBe("auto");
});

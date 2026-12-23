/*
 * The training game (T-0047): one click from the main menu into a small table against bots,
 * the human as speaker and the live guide on. A running solo game is not replaced without the
 * question; then the guide leads to the first Strategy Card pick.
 *
 * The backend (:8100) and Vite (:5273) come from playwright.config.ts; neither :8000/:5173 nor
 * `saves/` is touched. Run alone with an output folder outside `frontend/test-results`, because
 * Playwright wipes its own output directory (pictures of other tickets live there).
 */
import { mkdirSync } from "node:fs";
import { closeFactionBriefing, expect, startSoloGame, test } from "./fixtures";

const SHOTS = "test-results/T-0047";

test("the training game starts from the menu and the guide leads to the first card", async ({
  page,
}) => {
  // A cold Vite transforms the whole game graph first (see board-rotation.e2e.ts).
  test.setTimeout(180_000);
  mkdirSync(SHOTS, { recursive: true });

  // A game in progress: the training start must ask before it replaces this one.
  await startSoloGame(page);
  await page.setViewportSize({ width: 1366, height: 768 });
  await page.goto("/");

  const training = page.getByRole("button", { name: "Training game" });
  await expect(training).toBeVisible();
  await page.screenshot({ path: `${SHOTS}/menu-1366.png` });

  await training.click();
  // The question names the running game and says that it stays in the saves.
  await expect(page.getByRole("button", { name: "Start training game" })).toBeVisible();
  await expect(page.getByText(/stays in your saves/)).toBeVisible();
  await page.screenshot({ path: `${SHOTS}/confirmation-1366.png` });
  await page.getByRole("button", { name: "Start training game" }).click();

  // The same in-game setup window as any solo game: keep a secret objective and click
  // Ready; the engine then places Custodians and reveals the two Stage I objectives itself.
  await expect(page).toHaveURL(/\/game$/);
  await closeFactionBriefing(page, "The Federation of Sol");
  const setup = page.getByRole("dialog", { name: "Game setup" });
  await expect(setup.getByRole("heading", { name: "Home setup" })).toBeVisible();
  await expect(setup.getByRole("region", { name: "Secret objective" })).toBeVisible();
  await setup.getByRole("button", { name: /^Secret objective: / }).first().click();
  await setup.getByRole("button", { name: "Ready" }).click();
  await expect(setup.getByRole("heading", { name: "Public objectives" })).toBeVisible();
  await expect(setup.getByRole("img", { name: "Custodians token" })).toBeVisible();
  await setup.getByRole("button", { name: "Begin the Strategy Phase" }).click();
  await expect(setup).toBeHidden();

  // The live guide is on by itself: the speaker picks first, and the card explains the pick.
  await expect(page.getByRole("dialog", { name: "Pick a Strategy Card" })).toBeVisible();
  const cards = page.getByRole("list", { name: "Strategy cards" });
  const firstCard = cards.getByRole("button").first();
  // T-0867: a click opens the card's own window; only "Confirm choice" there takes the card.
  await firstCard.click();
  const window = page.getByRole("dialog", { name: "Leadership" });
  await expect(window).toBeVisible();
  await expect(firstCard).not.toHaveAccessibleName(/taken by/);
  await window.getByRole("button", { name: "Confirm choice" }).click();
  await expect(firstCard).toHaveAccessibleName(/taken by/);
});

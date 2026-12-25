/*
 * Scenariusze dymne gry solo (człowiek + 5 botów): od menu do fazy strategii.
 * Backend E2E żyje przez cały przebieg, ale każdy scenariusz zaczyna NOWĄ grę z menu,
 * więc stan poprzedniego testu nie przeszkadza.
 */
import type { Page } from "@playwright/test";
import { enableSkipShortcuts, expect, startSoloGame, strategyPick, test } from "./fixtures";

/**
 * The strategy cards must come on their own after the setup scenes (never by clicking Skip or
 * turning the scenes off). A Crimson Rebellion bot starts with the Resonance Generator
 * breakthrough, so the breakthrough scene (7000 ms + 450 ms fade) and sometimes The Fracture
 * scene (5200 ms + 450 ms fade, plus its d10 read/grace) run before the cards:
 * KeyMomentStage.tsx DURATION/LEAVE_MS/DICE_READ_MS. That is ~13-22 s nominally; 60 s leaves
 * room for a loaded computer.
 */
const STRATEGY_CARDS_MS = 60_000;

async function expectStrategyCards(page: Page): Promise<void> {
  await expect(strategyPick(page)).toBeVisible({ timeout: STRATEGY_CARDS_MS });
}

test("menu startowe ładuje się bez błędów", async ({ page }) => {
  await page.goto("/");
  for (const name of ["Play", "Load game", "Settings", "How to play", "Rules"]) {
    await expect(page.getByRole("button", { name, exact: true })).toBeVisible();
  }
});

test("setup przeklikany ręcznie: brama → dom + tajny cel → Ready → cele publiczne → faza strategii", async ({
  page,
}) => {
  // Manual setup flow on top of startSoloGame measured ~57 s warm (cold Vite
  // module graph on top) — the 60 s default is too tight (T-0527 attempt 3).
  test.setTimeout(180_000);
  await startSoloGame(page);
  const setup = page.getByRole("dialog", { name: "Game setup" });

  // 1. Solo game: the dialog shows Tester's own home + secret objective on one screen.
  await expect(setup.getByRole("heading", { name: "Home setup" })).toBeVisible();
  await expect(setup.getByRole("region", { name: "Your home" })).toBeVisible();
  await expect(setup.getByRole("region", { name: "Secret objective" })).toBeVisible();

  // 2. Bots are ready at creation; the human keeps one secret objective and clicks Ready.
  const ready = setup.getByRole("button", { name: "Ready" });
  await expect(ready).toBeDisabled();
  await setup.getByRole("button", { name: /^Secret objective: / }).first().click();
  await expect(ready).toBeEnabled();
  await ready.click();

  // 3. Last Ready: Custodians token + two Stage I objectives are revealed automatically.
  await expect(setup.getByRole("heading", { name: "Public objectives" })).toBeVisible();
  await expect(setup.getByRole("img", { name: "Custodians token" })).toBeVisible();
  await expect(setup.getByRole("region", { name: "Stage I objectives" })).toContainText("1 VP");
  await setup.getByRole("button", { name: "Begin the Strategy Phase" }).click();

  await expect(setup).toBeHidden();
  await expectStrategyCards(page);
});

test("bez opcji w Settings ekran setupu nie ma „Skip setup (random)”", async ({ page }) => {
  await startSoloGame(page);
  const setup = page.getByRole("dialog", { name: "Game setup" });
  await expect(setup.getByRole("heading", { name: "Home setup" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Skip setup (random)" })).toHaveCount(0);
});

test("Skip setup (random) (opcja w Settings) też kończy w fazie strategii", async ({ page }) => {
  test.setTimeout(180_000);
  await enableSkipShortcuts(page);
  await startSoloGame(page);
  await page.getByRole("button", { name: "Skip setup (random)" }).click();
  await expect(page.getByRole("dialog", { name: "Game setup" })).toBeHidden();
  await expectStrategyCards(page);
});

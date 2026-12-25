/*
 * Narzędzia stołu: zoom mapy (Ctrl + kółko, klawisze), skróty nawigacji po polach graczy oraz zgłoszenie błędu („Report bug")
 * ze zrzutem ekranu, zapisywane przez backend w katalogu raportów hosta.
 */
import { enableSkipShortcuts, expect, openMenu, startSoloGame, strategyPick, test } from "./fixtures";

test.beforeEach(async ({ page }) => {
  // A cold Vite transforms the whole game graph first (see board-rotation.e2e.ts).
  test.setTimeout(180_000);
  // Diagnostyka: odrzucone żądania backendu trafiają do logu testu (łatwiej znaleźć źródło).
  page.on("response", (r) => {
    if (r.status() >= 400) console.log("HTTP", r.status(), r.request().method(), r.url());
  });
  await enableSkipShortcuts(page);
  await startSoloGame(page);
  await page.getByRole("button", { name: "Skip setup (random)" }).click();
  // Skróty mapy milczą, dopóki otwarte jest okno (`isModalOpen()` in `useKeyboardShortcuts`) —
  // a okno setupu znika dopiero po odpowiedzi `Skip setup (random)`. Bez tego pierwszy
  // klawisz wpada w okno, które właśnie się zamyka, i przepada (widziane: „1" bez skoku).
  await expect(page.getByRole("dialog", { name: "Game setup" })).toBeHidden();
  // The whole setup of six seats is settled first; some random factions take longer.
  await expect(strategyPick(page)).toBeVisible({ timeout: 30_000 });
});

test("Ctrl + kółko i klawisze +/-/0 zmieniają zoom mapy", async ({ page }) => {
  // The rail names the zoom; "100%" is also what a fitted board offers to go back to.
  const label = page.getByRole("button", { name: "Zoom to 100%" });
  await label.click();
  await expect(label).toHaveText(/^100%/);
  const percent = async () => Number.parseInt(await label.innerText(), 10);
  const before = await percent();

  // The pointer over the board with the strategy cards put aside.
  await page.getByRole("button", { name: "See the map" }).click();
  await page.mouse.move(1300, 700);
  await page.keyboard.down("Control");
  await page.mouse.wheel(0, -100);
  await page.keyboard.up("Control");
  await expect.poll(percent).toBeGreaterThan(before);

  await page.keyboard.press("-");
  await expect.poll(percent).toBe(before);
  await page.keyboard.press("0"); // dopasuj planszę — zoom ze szczebla drabinki
  await expect(page.getByRole("button", { name: "Fit the board" })).toHaveAttribute("aria-pressed", "true");
});

test("Skróty: 1–8 skacze do pola gracza, ta sama cyfra wraca na planszę, ? pokazuje listę", async ({ page }) => {
  const areas = page.getByRole("region", { name: "Player areas" });
  // Przewijany kontener planszy (bez roli ARIA — to zwykły scroller).
  const boardScroll = (): Promise<number> =>
    page.locator(".dragscroll").first().evaluate((el: { scrollTop: number }) => el.scrollTop);

  await page.mouse.move(1300, 400);
  expect(await boardScroll()).toBe(0);

  await page.keyboard.press("1");
  await expect(areas).toBeInViewport();
  await expect.poll(boardScroll).toBeGreaterThan(0);

  await page.keyboard.press("1"); // ta sama cyfra = powrót na planszę
  await expect.poll(boardScroll).toBe(0);

  await page.keyboard.press("]"); // następny gracz
  await expect(areas).toBeInViewport();
  await page.keyboard.press("b");
  await expect.poll(boardScroll).toBe(0);

  await page.keyboard.press("?");
  const help = page.getByRole("dialog", { name: "Keyboard shortcuts" });
  await expect(help).toBeVisible();
  await expect(help.getByText("Player area by seat")).toBeVisible();
  // Pod otwartym oknem skróty mapy milczą.
  await page.keyboard.press("2");
  expect(await boardScroll()).toBe(0);
  await page.keyboard.press("Escape");
  await expect(help).toBeHidden();
});

test("Report bug: zrzut + opis trafia do hosta", async ({ page }) => {
  // The guide's callout may lie there too: the opened menu is above it (T-0867).
  await expect(page.getByRole("dialog", { name: "Pick a Strategy Card" })).toBeVisible();
  const trigger = (await openMenu(page)).getByRole("button", { name: "Report bug" });
  const dialog = page.getByRole("dialog", { name: "Report a bug" });
  await trigger.click();
  // The window opens only after captureScreenshot renders the whole board to a PNG
  // (BugReportButton.tsx open()); on a loaded computer that takes tens of seconds. Wait for
  // the window — the test timeout bounds it, not a fixed 30 s guess.
  await expect(dialog).toBeVisible({ timeout: 0 });
  await expect(dialog.getByRole("img", { name: "Screenshot of your view" })).toBeVisible();
  await expect(dialog.getByRole("checkbox", { name: "Attach this screenshot" })).toBeChecked();

  const send = dialog.getByRole("button", { name: "Send report" });
  await dialog.getByRole("textbox", { name: "What went wrong?" }).fill("E2E: test zgłoszenia");
  await send.click();
  await expect(dialog.getByRole("status")).toContainText("Report sent");
  await dialog.getByRole("button", { name: "Close", exact: true }).last().click();
  await expect(dialog).toBeHidden();
});

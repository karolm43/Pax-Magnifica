/*
 * Gra sieciowa w dwóch przeglądarkach naraz (RULES.md 44.x, 45.3): host + gość.
 *
 * Gość wchodzi linkiem z panelu „Invite friends" (adres LAN/ZeroTier tego komputera),
 * więc backend widzi INNY adres niż loopback i traktuje go jak gościa — tak jak u znajomego.
 * Bez interfejsu sieciowego (brak linku w panelu) test jest pomijany.
 */
import type { Page } from "@playwright/test";
import { closeLeftoverLobby, expect, test, waitForTableCode, watchErrors } from "./fixtures";

async function hostLobbyFor2(page: Page): Promise<string | null> {
  await closeLeftoverLobby(page);
  await page.goto("/");
  await page.getByRole("button", { name: "Play", exact: true }).click();
  await page.getByRole("textbox", { name: "Your name" }).fill("Host");
  await page.getByRole("textbox", { name: "Lobby name" }).fill("Friday game");
  await page.getByRole("button", { name: "Create lobby" }).click();
  await page.getByRole("radio", { name: "2", exact: true }).click();
  await page.getByRole("region", { name: "Invite friends" }).waitFor();
  const links = page.locator("code");
  if ((await links.count()) === 0) return null;
  return (await links.first().textContent())?.trim() ?? null;
}

test("host + gość: lobby na żywo, każdy wybiera frakcję, wspólny start i tajne cele", async ({
  page: host,
  browser,
}) => {
  test.setTimeout(120_000);
  const link = await hostLobbyFor2(host);
  test.skip(!link, "Brak adresu LAN/ZeroTier — gość nie odróżni się od hosta.");

  const guestContext = await browser.newContext();
  const guest = await guestContext.newPage();
  const guestErrors = watchErrors(guest);

  // Gość dołącza; host widzi go w lobby na żywo (push przez WebSocket).
  // A plain link opens the main menu, the lobby waits under "Play" (RULES.md 44.5b).
  await guest.goto(link!);
  await expect(guest.getByRole("navigation", { name: "Main menu" })).toBeVisible();
  await expect(guest.getByRole("button", { name: "Load game" })).toHaveCount(0);
  await guest.getByRole("button", { name: "Play", exact: true }).click();
  await guest.getByRole("textbox", { name: "Your name" }).fill("Gosc");
  await guest.getByRole("button", { name: "Join Friday game" }).click();
  await expect(guest.getByText(/Gosc \(you\)/).first()).toBeVisible();
  await expect(host.getByText(/Gosc · joined/).first()).toBeVisible();
  // Ustawienia partii należą do hosta.
  await expect(guest.getByRole("button", { name: "Choose factions" })).toBeDisabled();

  // Krok frakcji: każdy wybiera swoją, drugi widzi to od razu.
  await host.getByRole("button", { name: "Choose factions" }).click();
  await host.getByRole("option", { name: "The Federation of Sol" }).click();
  await host.getByRole("button", { name: "Choose for player 1" }).click();
  await expect(guest.getByRole("tab").first()).toContainText("The Federation of Sol");

  await guest.getByRole("option", { name: "The Emirates of Hacan" }).click();
  await guest.getByRole("button", { name: "Choose for player 2" }).click();
  await expect(host.getByRole("tab").nth(1)).toContainText("The Emirates of Hacan");

  // Start: tylko host prowadzi kreator dalej.
  await host.getByRole("button", { name: "Choose colors" }).click();
  await Promise.all([waitForTableCode(host), waitForTableCode(guest)]);
  await host.getByRole("button", { name: "Start game" }).click();

  // Obaj dostają intro i trafiają do wyboru tajnych celów — równocześnie, każdy swoje karty.
  for (const page of [host, guest]) {
    await page.getByRole("button", { name: "Skip" }).click();
    await expect(page).toHaveURL(/\/game$/);
    const setup = page.getByRole("dialog", { name: "Game setup" });
    await expect(setup.getByRole("heading", { name: "Secret objectives" })).toBeVisible();
    await setup.getByRole("button", { name: /Secret objective ·/ }).first().click();
    await setup.getByRole("button", { name: "Keep this objective" }).click();
  }

  // Obaj wybrali → setup idzie dalej u obu (krok Custodians).
  for (const page of [host, guest]) {
    await expect(page.getByRole("heading", { name: "Custodians token" })).toBeVisible();
  }

  expect(guestErrors, "błędy JS / konsoli u gościa").toEqual([]);
  await guestContext.close();
});

test("gość z listy innego komputera: od razu w lobby, po wyjściu i zamknięciu wraca do listy", async ({
  page: host,
  browser,
}) => {
  const link = await hostLobbyFor2(host);
  test.skip(!link, "Brak adresu LAN/ZeroTier — gość nie odróżni się od hosta.");
  const guestContext = await browser.newContext();
  const guest = await guestContext.newPage();

  // The address a lobby list opens: joins by name at once, the parameters leave the address bar.
  await guest.goto(`${link}/?join=1&name=Ania`);
  await expect(guest.getByText(/Ania \(you\)/).first()).toBeVisible();
  await expect(guest).toHaveURL(/\/$/);

  // Refresh = main menu, with a way back to the seat.
  await guest.reload();
  await guest.getByRole("button", { name: "Return to lobby" }).click();
  await expect(guest.getByText(/Ania \(you\)/).first()).toBeVisible();

  // Leaving frees the seat for the host.
  await guest.getByRole("button", { name: "Leave lobby" }).click();
  await expect(host.getByText("Open seat")).toBeVisible();

  // Back in; then the host closes the lobby and the guest lands in the list with a reason.
  await guest.getByRole("button", { name: "Join Friday game" }).click();
  await expect(host.getByText(/Ania · joined/).first()).toBeVisible();
  await host.getByRole("button", { name: "Close lobby" }).click();
  await expect(guest.getByText(/You are no longer in that lobby/)).toBeVisible();
  await expect(guest.getByText("The host has no open lobby")).toBeVisible();
  await guestContext.close();
});

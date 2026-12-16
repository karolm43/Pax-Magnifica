/*
 * Gra sieciowa w dwóch przeglądarkach naraz (RULES.md 44.x, 45.3): host + gość.
 *
 * Gość wchodzi linkiem z panelu „Invite friends" (adres LAN/ZeroTier tego komputera),
 * więc backend widzi INNY adres niż loopback i traktuje go jak gościa — tak jak u znajomego.
 * Bez interfejsu sieciowego (brak linku w panelu) test jest pomijany.
 */
import type { Page } from "@playwright/test";
import {
  closeFactionBriefing,
  closeLeftoverLobby,
  enableSkipShortcuts,
  expect,
  test,
  waitForTableCode,
  watchErrors,
} from "./fixtures";

async function hostLobbyFor2(page: Page): Promise<string | null> {
  await closeLeftoverLobby(page);
  await page.goto("/");
  await page.getByRole("button", { name: "Play", exact: true }).click();
  await page.getByRole("textbox", { name: "Your name" }).fill("Host");
  await page.getByRole("button", { name: "Create lobby" }).click();
  // T-0533: name, player count and every setting live in the creator now.
  await page.getByRole("textbox", { name: "Lobby name" }).fill("Friday game");
  await page.getByRole("radio", { name: "2", exact: true }).click();
  await page.getByRole("button", { name: "Open lobby" }).click();
  await page.getByRole("region", { name: "Invite friends" }).waitFor();
  const links = page.locator("code");
  if ((await links.count()) === 0) return null;
  return (await links.first().textContent())?.trim() ?? null;
}

/*
 * Wspólny początek gry na dwóch ludzkich miejscach: gość wchodzi linkiem, każdy wybiera
 * swoją frakcję, host startuje, obaj pomijają intro i wybierają swój tajny cel oraz dom.
 * Ostatni Ready automatycznie kładzie Custodians i odkrywa dwa cele I etapu — okno stoi
 * na ekranie odkrycia u obu graczy (Begin zamyka je po stronie każdego klienta).
 */
async function joinTwoPlayerGame(host: Page, guest: Page, link: string): Promise<void> {
  // Gość dołącza; host widzi go w lobby na żywo (push przez WebSocket).
  // A plain link opens the main menu, the lobby waits under "Play" (RULES.md 44.5b).
  await guest.goto(link);
  await expect(guest.getByRole("navigation", { name: "Main menu" })).toBeVisible();
  await expect(guest.getByRole("button", { name: "Load game" })).toHaveCount(0);
  await guest.getByRole("button", { name: "Play", exact: true }).click();
  await guest.getByRole("textbox", { name: "Your name" }).fill("Gosc");
  await guest.getByRole("button", { name: "Join Friday game" }).click();
  await expect(guest.getByRole("article", { name: "Seat 2" })).toContainText("Gosc", {
    timeout: 20_000,
  });
  await expect(host.getByRole("article", { name: "Seat 2" })).toContainText("Gosc", {
    timeout: 20_000,
  });
  // Ustawienia partii należą do hosta.
  await expect(guest.getByRole("button", { name: "Start game" })).toBeDisabled();

  // Krok frakcji: każdy wybiera swoją z planszy (kafelek → podgląd → wybór), drugi widzi to od razu.
  await host.getByRole("button", { name: "The Federation of Sol", exact: true }).click();
  const hostPicker = host.getByRole("dialog", { name: /Faction for seat 1/ });
  await hostPicker.getByRole("button", { name: "Choose for seat 1" }).click();
  await expect(guest.getByRole("button", { name: /Faction for seat 1: The Federation of Sol/ })).toBeVisible();

  await guest.getByRole("button", { name: "The Emirates of Hacan", exact: true }).click();
  const guestPicker = guest.getByRole("dialog", { name: /Faction for seat 2/ });
  await guestPicker.getByRole("button", { name: "Choose for seat 2" }).click();
  await expect(host.getByRole("button", { name: /Faction for seat 2: The Emirates of Hacan/ })).toBeVisible();

  // Start: tylko host prowadzi kreator dalej.
  await Promise.all([waitForTableCode(host), waitForTableCode(guest)]);
  await host.getByRole("button", { name: "Start game" }).click();

  // Network game: each browser shows only its own home + secret block (no pass-screen gate).
  const seats: [Page, string][] = [
    [host, "The Federation of Sol"],
    [guest, "The Emirates of Hacan"],
  ];
  for (const [page, faction] of seats) {
    await page.getByRole("button", { name: "Skip" }).click();
    await expect(page).toHaveURL(/\/game$/);
    await closeFactionBriefing(page, faction);
    const setup = page.getByRole("dialog", { name: "Game setup" });
    await expect(setup.getByRole("heading", { name: "Home setup" })).toBeVisible();
    await expect(setup.getByRole("region", { name: "Your home" })).toBeVisible();
    await expect(setup.getByRole("region", { name: "Secret objective" })).toBeVisible();
    await expect(setup.getByRole("button", { name: /— show my setup$/ })).toHaveCount(0);
    await setup.getByRole("button", { name: /^Secret objective: / }).first().click();
    await setup.getByRole("button", { name: "Ready" }).click();
  }

  // Both ready → the engine reveals Custodians + the two Stage I objectives in both windows.
  for (const page of [host, guest]) {
    await expect(
      page.getByRole("dialog", { name: "Game setup" }).getByRole("heading", { name: "Public objectives" }),
    ).toBeVisible();
  }
}

/*
 * The guest's own view of the table: closer than the host's (zoom index 5) and turned so
 * their own seat lands at the top (Display → "Seat on my side"). Both settings are read
 * before the app boots. See T-0021 (rotation) and T-0024 (hand placement).
 */
async function guestLooksFromTheirSeat(page: Page): Promise<void> {
  await page.addInitScript(() => {
    localStorage.setItem("zoomIndex", "5");
    const raw = localStorage.getItem("ti4_settings");
    const current = raw ? (JSON.parse(raw) as Record<string, unknown>) : {};
    localStorage.setItem(
      "ti4_settings",
      JSON.stringify({ ...current, rotateBoardToSeat: true }),
    );
  });
}

/** The board's scale in this browser: CSS `zoom` (panels) or a `transform: scale()` (pannable). */
async function boardZoom(page: Page): Promise<number> {
  return page.locator("#tile-000").evaluate((tile) => {
    for (let node = tile.parentElement; node; node = node.parentElement) {
      const style = getComputedStyle(node);
      const cssZoom = Number.parseFloat(style.zoom);
      if (Number.isFinite(cssZoom) && cssZoom !== 1) return cssZoom;
      const matrix = style.transform.match(/^matrix\(([^)]+)\)$/);
      const scale = matrix ? Number.parseFloat(matrix[1].split(",")[0]) : 1;
      if (Number.isFinite(scale) && scale !== 1) return scale;
    }
    return 1;
  });
}

/**
 * Centre of a tile in client pixels. `#tile-<position>` is an element without its own size —
 * its corner is the tile's corner, the centre is half a tile away in unscaled board units.
 */
async function tileCentre(page: Page, position: string): Promise<{ x: number; y: number }> {
  const tile = page.locator(`#tile-${position}`);
  await tile.waitFor({ state: "attached" });
  const corner = await tile.evaluate((element) => {
    const rect = element.getBoundingClientRect();
    return { x: rect.left, y: rect.top };
  });
  const zoom = await boardZoom(page);
  // TILE_WIDTH / TILE_HEIGHT from `entities/geometry/tilePositioning`.
  return { x: corner.x + 172.5 * zoom, y: corner.y + 149.5 * zoom };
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

  await joinTwoPlayerGame(host, guest, link!);

  expect(guestErrors, "błędy JS / konsoli u gościa").toEqual([]);
  await guestContext.close();
});

test("host + gość: ręka gospodarza nad tym samym kaflem, choć gość ma inny zoom i obróconą planszę", async ({
  page: host,
  browser,
}) => {
  test.setTimeout(120_000);
  // "Skip setup (random)" is a Settings → Testing shortcut (see fixtures).
  await enableSkipShortcuts(host);
  const link = await hostLobbyFor2(host);
  test.skip(!link, "Brak adresu LAN/ZeroTier — gość nie odróżni się od hosta.");

  const guestContext = await browser.newContext();
  const guest = await guestContext.newPage();
  const guestErrors = watchErrors(guest);
  await guestLooksFromTheirSeat(guest);

  await joinTwoPlayerGame(host, guest, link!);
  // Both players see the auto reveal; Begin closes the setup window on each client.
  for (const page of [host, guest]) {
    await page.getByRole("button", { name: "Begin the Strategy Phase" }).click();
    await expect(page.getByRole("dialog", { name: "Game setup" })).toBeHidden();
  }

  // The tour is offered only once the host has their Strategy Cards (T-0044/T-0048). Two players
  // pick two cards each; the Speaker is drawn at setup, so drive whichever page has the turn.
  // T-0518: the <li> owns list semantics and the card button inside it carries
  // `data-picked`/`data-disabled` — select the button, not the listitem.
  const freeCard = (page: Page) =>
    page
      .getByRole("list", { name: "Strategy cards" })
      .locator("button:not([data-picked]):not([data-disabled])")
      .first();
  const pickedCards = (page: Page) =>
    page.getByRole("list", { name: "Strategy cards" }).locator("button[data-picked]");
  const whoseTurn = async (): Promise<Page | null> => {
    for (const page of [host, guest]) if ((await freeCard(page).count()) > 0) return page;
    return null;
  };
  for (let pick = 0; pick < 4; pick++) {
    await expect.poll(async () => (await whoseTurn()) !== null, { timeout: 20_000 }).toBe(true);
    const page = (await whoseTurn())!;
    const before = await pickedCards(page).count();
    // Select-then-confirm (T-0427): a single click only selects; the "Take <card>"
    // button confirms, and only then does the server-picked card count rise.
    await freeCard(page).click();
    await page.getByRole("button", { name: /^Take / }).click();
    // The fourth pick ends the strategy phase: the picker unmounts (no Take
    // button) before its picked marker can be observed — that is proof enough.
    await expect
      .poll(
        async () =>
          (await pickedCards(page).count()) > before ||
          (pick === 3 && (await page.getByRole("button", { name: /^Take / }).count()) === 0),
        { timeout: 20_000 },
      )
      .toBe(true);
  }

  // The offer lies over the board; declining it is what a player does to see the table.
  await host
    .getByRole("dialog", { name: "Screen tour" })
    .getByRole("button", { name: "Not now" })
    .click();

  // The strategy picker lies over the board while it waits for a pick; collapsing it is the
  // player's way to see the table again ("Collapse strategy cards" in its banner). After the
  // fourth pick the phase has already moved on and the picker is gone on its own — the board
  // is clear either way, so collapse only if it is still up.
  const collapseCards = host.getByRole("button", { name: "Collapse strategy cards" });
  try {
    await collapseCards.waitFor({ timeout: 5_000 });
    await collapseCards.click();
  } catch {
    // No picker over the board: nothing to collapse.
  }

  // The host's pointer rests on the centre of their home tile (RULES.md 44.8).
  const pointedAt = await tileCentre(host, "000");
  await host.mouse.move(pointedAt.x, pointedAt.y);

  // The guest sees that hand on THEIR tile 000 — another zoom, a turned board.
  const hand = guest.getByRole("group", { name: "Host's hand", exact: true });
  await expect(hand).toHaveCount(1);
  const seenAt = await tileCentre(guest, "000");
  await expect
    .poll(
      async () => {
        const corner = await hand.evaluate((element) => {
          const rect = element.getBoundingClientRect();
          return { x: rect.left, y: rect.top };
        });
        return Math.hypot(corner.x - seenAt.x, corner.y - seenAt.y);
      },
      { message: "the host's hand over the guest's tile 000", timeout: 15_000 },
    )
    .toBeLessThan(3);

  // The host leaves the map for the Objectives tab: the hand disappears.
  await host.getByRole("tab", { name: "Objectives", exact: true }).click();
  await expect(hand).toHaveCount(0);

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
  await expect(guest.getByRole("article", { name: "Seat 2" })).toContainText("Ania");
  await expect(guest).toHaveURL(/\/$/);

  // Refresh = main menu, with a way back to the seat.
  await guest.reload();
  await guest.getByRole("button", { name: "Return to lobby" }).click();
  await expect(guest.getByRole("article", { name: "Seat 2" })).toContainText("Ania");

  // Leaving frees the seat for the host.
  await guest.getByRole("button", { name: "Leave lobby" }).click();
  await expect(host.getByText("Open seat")).toBeVisible();

  // Back in; then the host closes the lobby and the guest lands in the list with a reason.
  await guest.getByRole("button", { name: "Join Friday game" }).click();
  await expect(host.getByRole("article", { name: "Seat 2" })).toContainText("Ania");
  await host.getByRole("button", { name: "Close lobby" }).click();
  await expect(guest.getByText(/You are no longer in that lobby/)).toBeVisible();
  await expect(guest.getByText("The host has no open lobby")).toBeVisible();
  await guestContext.close();
});

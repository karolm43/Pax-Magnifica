/*
 * Milty draft end to end (R44.5d, T-0536 + attempt 2): the host creates a
 * Milty lobby (creator → generate → accept), fills the five empty seats
 * with bots, starts the draft, makes their picks while the bot seats act
 * server-side, verifies the assembled final map, and starts the game.
 * A second scenario runs the ban round (bans on in the creator). One
 * browser only: every bot turn resolves without any UI interaction, and
 * at least one position is picked by clicking the map.
 */
import type { Page } from "@playwright/test";
import { closeLeftoverLobby, expect, test, waitForTableCode } from "./fixtures";

/** Board positions of each home's slice, in R44 slot order (44.5d). */
const SLICE_POSITIONS: Record<string, string[]> = {
  "301": ["201", "101", "302", "318", "202"],
  "304": ["203", "102", "305", "303", "204"],
  "307": ["205", "103", "308", "306", "206"],
  "310": ["207", "104", "311", "309", "208"],
  "313": ["209", "105", "314", "312", "210"],
  "316": ["211", "106", "317", "315", "212"],
};
const HOMES = ["301", "304", "307", "310", "313", "316"];
const BOARD_POSITIONS = [
  "101", "102", "103", "104", "105", "106",
  "201", "202", "203", "204", "205", "206", "207", "208", "209", "210", "211", "212",
  "301", "302", "303", "304", "305", "306", "307", "308", "309", "310",
  "311", "312", "313", "314", "315", "316", "317", "318",
];

/** Creator flow to an accepted Milty lobby (bans on/off per scenario). */
async function createMiltyLobby(page: Page, bans: boolean): Promise<void> {
  await closeLeftoverLobby(page);
  // A previous spec's started game leaves the seats' started-lock on, and the
  // stateless Milty preview generate (which runs before any lobby open)
  // refuses 409 while it is on. An open-reset lifts it; close again so the
  // Play screen offers creating a lobby.
  const reopened = await page.request.post("/bot/lobby/open", { data: { reset: true } });
  expect(reopened.ok()).toBe(true);
  await closeLeftoverLobby(page);
  await page.goto("/");
  await page.getByRole("button", { name: "Play", exact: true }).click();
  await page.getByRole("textbox", { name: "Your name" }).fill("Host");
  await page.getByRole("button", { name: "Create lobby" }).click();

  await page.getByRole("textbox", { name: "Lobby name" }).fill(bans ? "Milty bans" : "Milty game");
  await page.getByRole("radio", { name: "Milty" }).click();
  if (bans) await page.getByRole("switch", { name: "Faction bans" }).click();
  await page.getByRole("button", { name: "Generate draft" }).click();
  await page.getByRole("button", { name: "Accept and open lobby" }).click();
}

/** Fill seats 2–6 with bots, waiting per seat for the SERVER draft to agree. */
async function fillSeatsWithBots(page: Page): Promise<void> {
  const serverSlotControl = async (seatIndex: number): Promise<string | null> => {
    const res = await page.request.get("/bot/lobby");
    const body = (await res.json()) as { draft?: { slots?: Array<{ controlType?: string }> } };
    return body.draft?.slots?.[seatIndex]?.controlType ?? null;
  };
  for (let seat = 2; seat <= 6; seat++) {
    // Click, then keep confirming against the server: a poll-applied draft
    // can occasionally land between the click and the debounced patch, in
    // which case the button reappears and the click is simply retried.
    await expect
      .poll(
        async () => {
          if ((await serverSlotControl(seat - 1)) === "BOT") return true;
          const addBot = page.getByRole("button", { name: `Add a bot as seat ${seat}` });
          if ((await addBot.count()) > 0 && (await addBot.isEnabled())) {
            await addBot.click().catch(() => undefined);
          }
          return false;
        },
        { timeout: 30_000, message: `seat ${seat} is a bot on the server` },
      )
      .toBe(true);
  }
  await expect(page.getByRole("button", { name: "Start draft" })).toBeEnabled();
}

/** One ban for the host: Factions tile → preview → "Ban faction". */
async function hostMakesOneBan(page: Page): Promise<void> {
  await page.getByRole("tab", { name: "Factions" }).click();
  const tiles = page.getByRole("group", { name: "Factions" }).locator("button");
  for (let i = 0; i < (await tiles.count()); i++) {
    const tile = tiles.nth(i);
    const name = (await tile.getAttribute("aria-label")) ?? "";
    if (name.includes("banned by")) continue;
    await tile.click();
    const ban = page.getByRole("dialog").getByRole("button", { name: "Ban faction" });
    if ((await ban.count()) > 0 && (await ban.isEnabled())) {
      await ban.click();
      return;
    }
    await page.keyboard.press("Escape");
    await expect(page.getByRole("dialog")).toHaveCount(0);
  }
  throw new Error("the host had a ban turn but no faction could be banned");
}

/**
 * One draft pick for the host: the first enabled control — the map corner
 * first (clicking a home picks the position), then the tabs in order.
 */
async function hostMakesOnePick(page: Page): Promise<void> {
  const map = page.getByRole("group", { name: "Seats around the galaxy" });
  const pickHome = map.getByRole("button", { name: /^Pick position \d/ }).first();
  if ((await pickHome.count()) > 0 && (await pickHome.isEnabled())) {
    await pickHome.click();
    return;
  }
  await page.getByRole("tab", { name: "Positions" }).click();
  const freePosition = page.getByRole("button", { name: /Position \d, free/ }).first();
  if ((await freePosition.count()) > 0 && (await freePosition.isEnabled())) {
    await freePosition.click();
    return;
  }
  await page.getByRole("tab", { name: "Slices" }).click();
  const takeButtons = page.getByRole("button", { name: /^Take slice [A-Z]$/ });
  for (let i = 0; i < (await takeButtons.count()); i++) {
    const takeSlice = takeButtons.nth(i);
    if (await takeSlice.isEnabled()) {
      await takeSlice.click();
      return;
    }
  }
  await page.getByRole("tab", { name: "Factions" }).click();
  const tiles = page.getByRole("group", { name: "Factions" }).locator("button");
  for (let i = 0; i < (await tiles.count()); i++) {
    const tile = tiles.nth(i);
    const name = (await tile.getAttribute("aria-label")) ?? "";
    if (name.includes("taken by") || name.includes("banned by")) continue;
    await tile.click();
    const choose = page.getByRole("dialog").getByRole("button", { name: /Choose for seat/ });
    if ((await choose.count()) > 0 && (await choose.isEnabled())) {
      await choose.click();
      return;
    }
    await page.keyboard.press("Escape");
    await expect(page.getByRole("dialog")).toHaveCount(0);
  }
  throw new Error("the host had a turn but no enabled draft control made a pick");
}

/** Drive the draft to completion: bots act server-side between host turns. */
async function playDraftToDone(page: Page): Promise<void> {
  const order = page.getByRole("region", { name: "Draft order" });
  const startGame = page.getByRole("button", { name: /Start game/ });
  for (let visit = 0; visit < 10; visit++) {
    const yourTurn = order.getByText(/Your turn:/);
    await expect
      .poll(
        async () => (await yourTurn.count()) > 0 || (await startGame.isEnabled().catch(() => false)),
        { timeout: 30_000, message: "the host's turn (or the finished draft)" },
      )
      .toBe(true);
    if (await startGame.isEnabled()) break;
    const before = (await order.textContent()) ?? "";
    if (before.includes("Your turn: ban a faction")) {
      await hostMakesOneBan(page);
    } else {
      await hostMakesOnePick(page);
    }
    await expect
      .poll(async () => ((await order.textContent()) ?? "") !== before, { timeout: 30_000 })
      .toBe(true);
  }
  await expect(order.getByText(/host can start the game/)).toBeVisible();
  await expect(startGame).toBeEnabled();
}

/**
 * The assembled final map: every seat's slice tiles sit around its home in
 * the server's map string, position 1's holder is the speaker, and the UI
 * map shows the host slice's tiles on their cells with the crown on 301's
 * corner.
 */
async function assertFinalMap(page: Page): Promise<void> {
  const res = await page.request.get("/bot/lobby");
  const body = (await res.json()) as {
    draft?: {
      milty?: {
        mapString: string;
        slices: Array<{ tiles: string[] }>;
        picks: Array<{ slice: number | null; faction: string | null; position: number | null }>;
      };
    };
  };
  const milty = body.draft?.milty;
  expect(milty, "the accepted draft is in the lobby view").toBeDefined();
  const tokens = milty!.mapString.trim().split(/\s+/);
  expect(tokens).toHaveLength(36);
  const tokenAt = (position: string): string => tokens[BOARD_POSITIONS.indexOf(position)];
  for (const [seat, pick] of milty!.picks.entries()) {
    expect(pick.position, `seat ${seat + 1} has a position`).not.toBeNull();
    expect(pick.slice, `seat ${seat + 1} has a slice`).not.toBeNull();
    const home = HOMES[pick.position! - 1];
    const placed = SLICE_POSITIONS[home].map(tokenAt);
    expect(placed, `seat ${seat + 1}'s slice around home ${home}`).toEqual(
      milty!.slices[pick.slice!].tiles,
    );
  }
  const speakerSeat = milty!.picks.findIndex((p) => p.position === 1);
  expect(speakerSeat).toBeGreaterThanOrEqual(0);

  // UI: the crown sits on the position-1 corner, and the host seat's slice
  // tiles are drawn on their cells around its home.
  const board = page.getByRole("group", { name: "Seats around the galaxy" });
  await expect(board.getByRole("button", { name: /Position 1 \(Speaker\), taken by/ })).toBeVisible();
  await expect(board.getByText("♛")).toBeVisible();
  const hostPick = milty!.picks[0];
  const hostHome = HOMES[hostPick.position! - 1];
  for (const position of SLICE_POSITIONS[hostHome]) {
    await expect(board.getByRole("img", { name: new RegExp(` at ${position}$`) })).toBeVisible();
  }
}

/** Start the game from the completed draft and check the board's factions. */
async function startGameAndCheckFactions(page: Page): Promise<void> {
  await waitForTableCode(page);
  await page.getByRole("button", { name: /Start game/ }).click();
  const skipIntro = page.getByRole("button", { name: "Skip", exact: true });
  await expect(skipIntro).toHaveCSS("opacity", "1");
  await skipIntro.click();
  await expect(page).toHaveURL(/\/game$/);

  const state = await page.request.get("/bot/state");
  expect(state.ok()).toBe(true);
  const body = (await state.json()) as {
    state: { players: Record<string, { faction?: string }> };
  };
  const factions = Object.values(body.state.players).map((p) => p.faction);
  expect(factions).toHaveLength(6);
  expect(factions.every((f) => typeof f === "string" && f.length > 0)).toBe(true);
  expect(new Set(factions).size).toBe(6);
}

test("milty: host creates the lobby, drafts against five bots, starts the game", async ({ page }) => {
  test.setTimeout(300_000);
  await createMiltyLobby(page, false);

  const order = page.getByRole("region", { name: "Draft order" });
  await expect(order.getByText(/need a player or a bot/)).toBeVisible();
  await expect(page.getByRole("button", { name: "Start draft" })).toBeDisabled();
  await page.getByRole("tab", { name: "Slices" }).click();
  await expect(page.getByRole("group", { name: "Slices" })).toBeVisible();
  await expect(page.getByRole("button", { name: /^Take slice [A-Z]$/ }).first()).toBeDisabled();

  await fillSeatsWithBots(page);
  await page.getByRole("button", { name: "Start draft" }).click();

  // Bans are off (the default): the strip shows the snake only, no ban chips.
  await expect(order.getByText("Snake draft", { exact: true })).toBeVisible();
  await expect(order.getByRole("listitem", { name: /, ban,/ })).toHaveCount(0);

  await playDraftToDone(page);
  await assertFinalMap(page);

  const hostSeat = page.getByRole("article", { name: "Seat 1" });
  await expect(hostSeat).toContainText(/Slice [A-Z]/);
  await expect(hostSeat).not.toContainText("No faction yet");

  await startGameAndCheckFactions(page);
});

test("milty: generate works from a leftover Random lobby draft (T-0599)", async ({ page }) => {
  test.setTimeout(300_000);
  // Seed a leftover Random lobby (as an earlier lobby leaves behind in the
  // save): open it, PUT a Random draft, then close it. The draft stays stored
  // while the lobby is closed — this used to refuse "Generate draft" with
  // "This lobby is not a Milty lobby".
  const opened = await page.request.post("/bot/lobby/open", {
    data: { reset: true, name: "Leftover random", listed: true },
  });
  expect(opened.ok()).toBe(true);
  const slot = { name: "", controlType: "HUMAN", factionId: "", color: "", seat: null };
  const put = await page.request.put("/bot/lobby/draft", {
    data: {
      draft: {
        slots: [{ ...slot, name: "Host" }, slot, { ...slot, controlType: "BOT" }],
        mapString: "",
        step: 0,
        lobbyType: "random",
        pax: false,
      },
    },
  });
  expect(put.ok()).toBe(true);
  const closed = await page.request.post("/bot/lobby/close", { data: {} });
  expect(closed.ok()).toBe(true);

  await page.goto("/");
  await page.getByRole("button", { name: "Play", exact: true }).click();
  await page.getByRole("textbox", { name: "Your name" }).fill("Host");
  await page.getByRole("button", { name: "Create lobby" }).click();

  await page.getByRole("textbox", { name: "Lobby name" }).fill("Milty after random");
  await page.getByRole("radio", { name: "Milty" }).click();
  await page.getByRole("button", { name: "Generate draft" }).click();
  await expect(page.getByRole("alert")).toHaveCount(0);
  await page.getByRole("button", { name: "Accept and open lobby" }).click();

  // The new Milty lobby is the accepted one, not the leftover Random draft.
  // (Poll: the accept sequence's reset briefly clears the draft.)
  await expect
    .poll(
      async () => {
        const view = await page.request.get("/bot/lobby");
        const body = (await view.json()) as {
          draft?: { lobbyType?: string; milty?: unknown };
        };
        return body.draft?.lobbyType === "milty" && body.draft?.milty !== undefined;
      },
      { timeout: 30_000, message: "the accepted Milty draft is in the lobby view" },
    )
    .toBe(true);
});

test("milty with bans: the ban round runs before the snake", async ({ page }) => {
  test.setTimeout(300_000);
  await createMiltyLobby(page, true);

  await expect(page.getByRole("button", { name: "Start draft" })).toBeDisabled();
  await fillSeatsWithBots(page);
  await page.getByRole("button", { name: "Start draft" }).click();

  // Ban round first: six ban chips lead the strip; the host bans when their
  // turn comes (bots ban at once server-side).
  await playDraftToDone(page);

  // The banned factions show on the Factions board, and the final map and
  // game come out of the completed draft as in the no-bans scenario.
  await page.getByRole("tab", { name: "Factions" }).click();
  await expect(
    page.getByRole("group", { name: "Factions" }).getByText(/Banned by seat/),
  ).toHaveCount(6);
  await assertFinalMap(page);
  await startGameAndCheckFactions(page);
});

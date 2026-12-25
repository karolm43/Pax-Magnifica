/*
 * T-0889: two players settle a deal from the portrait menu, and the third seat learns nothing private.
 *
 * Three browsers: the host (Sol) and two guests over the LAN link, as in network-game.e2e.ts. The table is
 * put at the Sol player's turn with Hacan as a neighbour, so the agreed components can change hands.
 */
import type { Browser, Page } from "@playwright/test";
import { closeFactionBriefing, closeLeftoverLobby, expect, test, waitForTableCode, watchErrors } from "./fixtures";

const SECRET = "Quiet word about Mecatol";
const FACTIONS = ["The Federation of Sol", "The Emirates of Hacan", "The Barony of Letnev"];

type RawState = {
  phase: string;
  active_player_id: string | null;
  players: Record<string, { faction: string; trade_goods: number; strategy_cards: number[]; passed: boolean }>;
  systems: Record<string, { space_units: Record<string, Record<string, number>> }>;
};

const rawState = async (host: Page): Promise<RawState> => {
  const response = await host.request.get("/bot/state");
  expect(response.ok()).toBe(true);
  return ((await response.json()) as { state: RawState }).state;
};
const seatOf = (state: RawState, faction: string) => Object.entries(state.players).find(([, p]) => p.faction === faction)![0];
const tradeGoods = async (host: Page, faction: string) => {
  const state = await rawState(host);
  return state.players[seatOf(state, faction)].trade_goods;
};

/** Everything the server sends to this page: answers of the game routes and socket messages. */
function recordTraffic(page: Page): string[] {
  const seen: string[] = [];
  page.on("response", (response) => {
    if (!new URL(response.url()).pathname.startsWith("/bot/")) return;
    void response.text().then((body) => seen.push(body)).catch(() => undefined);
  });
  page.on("websocket", (socket) => socket.on("framereceived", ({ payload }) => seen.push(String(payload))));
  return seen;
}

/** Opens a lobby for three; null without a LAN address (then a guest cannot be told from the host). */
async function openLobby(host: Page): Promise<string | null> {
  await closeLeftoverLobby(host);
  await host.goto("/");
  await host.getByRole("button", { name: "Play", exact: true }).click();
  await host.getByRole("textbox", { name: "Your name" }).fill("Host");
  await host.getByRole("button", { name: "Create lobby" }).click();
  await host.getByRole("textbox", { name: "Lobby name" }).fill("Deal game");
  await host.getByRole("radio", { name: "3", exact: true }).click();
  await host.getByRole("button", { name: "Open lobby" }).click();
  await host.getByRole("region", { name: "Invite friends" }).waitFor();
  const links = host.locator("code");
  return (await links.count()) === 0 ? null : ((await links.first().textContent())?.trim() ?? null);
}

async function seatGuest(browser: Browser, link: string, name: string, seat: number): Promise<Page> {
  const page = await (await browser.newContext()).newPage();
  await page.goto(`${link}/?join=1&name=${name}`);
  await expect(page.getByRole("article", { name: `Seat ${seat}` })).toContainText(name, { timeout: 20_000 });
  return page;
}

async function startAtSolsTurn(host: Page, pages: Page[]): Promise<void> {
  for (const [i, page] of pages.entries()) {
    await page.getByRole("button", { name: FACTIONS[i], exact: true }).click();
    await page.getByRole("dialog", { name: new RegExp(`Faction for seat ${i + 1}`) })
      .getByRole("button", { name: `Choose for seat ${i + 1}` }).click();
    await expect(host.getByRole("button", { name: new RegExp(`Faction for seat ${i + 1}: ${FACTIONS[i]}`) })).toBeVisible();
  }
  await Promise.all(pages.map(waitForTableCode));
  await host.getByRole("button", { name: "Start game" }).click();
  for (const page of pages) await expect(page.getByRole("button", { name: "Skip", exact: true })).toBeVisible({ timeout: 30_000 });

  const skipped = await host.request.post("/bot/setup/skip");
  expect(skipped.ok(), await skipped.text()).toBe(true);
  const state = await rawState(host);
  const sol = seatOf(state, "sol");
  const hacan = seatOf(state, "hacan");
  state.phase = "ACTION";
  state.active_player_id = sol;
  for (const player of Object.values(state.players)) Object.assign(player, { trade_goods: 3, strategy_cards: [], passed: false });
  // Neighbours: a Hacan ship in the same system as Sol's.
  Object.values(state.systems).find((system) => system.space_units[sol])!.space_units[hacan] = { carrier: 1 };
  const saved = await host.request.put("/bot/state", { data: state });
  expect(saved.ok(), await saved.text()).toBe(true);

  for (const [i, page] of pages.entries()) {
    // The offer of the tour lies over the table whenever it comes.
    const tour = page.getByRole("dialog", { name: "Screen tour" });
    await page.addLocatorHandler(tour, () => tour.getByRole("button", { name: "Not now" }).click());
    await page.getByRole("button", { name: "Skip", exact: true }).click();
    await closeFactionBriefing(page, FACTIONS[i]);
    await page.getByRole("button", { name: "Begin the Strategy Phase" }).click();
    await expect(page.getByRole("dialog", { name: "Game setup" })).toBeHidden();
  }
}

const portrait = (page: Page, name: RegExp) => page.getByRole("region", { name: "Players", exact: true }).getByRole("button", { name });
async function fromPortrait(page: Page, name: RegExp, item: string): Promise<void> {
  await portrait(page, name).click();
  await page.getByRole("menuitem", { name: item }).click();
}

test("a private promise, then propose, change, agree, both Ready, keep", async ({ page: host, browser }) => {
  test.setTimeout(180_000);
  const link = await openLobby(host);
  test.skip(!link, "No LAN / ZeroTier address: a guest cannot be told from the host.");
  const guest = await seatGuest(browser, link!, "Bob", 2);
  const third = await seatGuest(browser, link!, "Cy", 3);
  const thirdReceived = recordTraffic(third);
  const errors = [watchErrors(guest), watchErrors(third)];
  await startAtSolsTurn(host, [host, guest, third]);

  // A private promise from Sol to Hacan.
  await fromPortrait(host, /Hacan/, "Promise");
  const form = host.getByRole("dialog", { name: /^Promise to/ });
  await form.getByRole("textbox", { name: "Promise text" }).fill(SECRET);
  await form.getByRole("radio", { name: "Private" }).click();
  await form.getByRole("button", { name: "Give the promise" }).click();
  await expect(form).toBeHidden();
  await portrait(guest, /Hacan/).click();
  await expect(guest.getByRole("button", { name: new RegExp(`^Promise from .*${SECRET}`) })).toBeVisible();
  // Over the player areas the seats slide out.
  await guest.getByRole("button", { name: "Back to map" }).click();
  // The third seat: a private deal, and nothing more, on the screen and in everything it was sent.
  await fromPortrait(third, /Hacan/, "Show their area");
  await expect(third.getByRole("button", { name: /^Promise from .*Private deal/ })).toBeVisible();
  expect(thirdReceived.some((body) => body.includes('"promises"'))).toBe(true);
  expect(thirdReceived.filter((body) => body.includes(SECRET))).toEqual([]);

  // Sol proposes: 1 trade good and a vote.
  await fromPortrait(host, /Hacan/, "Message");
  await host.getByRole("button", { name: "Propose a deal" }).click();
  const draft = host.getByRole("dialog", { name: "Propose a deal" });
  const mine = draft.getByRole("region", { name: "I give" });
  await mine.getByRole("button", { name: "More Trade goods" }).click();
  await mine.getByRole("button", { name: "Add a promise" }).click();
  await mine.getByRole("button", { name: "A vote" }).click();
  await draft.getByRole("button", { name: "Send the proposal" }).click();
  await expect(draft).toBeHidden();

  // Hacan wants 2 trade goods; the vote stays in without typing it again.
  await guest.getByRole("button", { name: /^Open chat/ }).click();
  await guest.getByRole("region", { name: "Chat", exact: true }).getByRole("button", { name: "Change", exact: true }).click();
  const change = guest.getByRole("dialog", { name: /^Change the proposal/ });
  await change.getByRole("region", { name: /gives$/ }).getByRole("button", { name: "More Trade goods" }).click();
  await change.getByRole("button", { name: "Send the proposal" }).click();
  await expect(change).toBeHidden();
  const hostChat = host.getByRole("region", { name: "Chat", exact: true });
  await expect(hostChat.getByText("Replaced by another proposal")).toBeVisible();

  // Agree opens the filled-in transaction; both press Ready.
  await hostChat.getByRole("button", { name: "Agree" }).click();
  const before = { sol: await tradeGoods(host, "sol"), hacan: await tradeGoods(host, "hacan") };
  await host.getByRole("dialog", { name: "Transaction" }).getByRole("button", { name: "Ready", exact: true }).click();
  // Hacan's own proposal was agreed: its card leads to the same table.
  await guest.getByRole("region", { name: "Chat", exact: true }).getByRole("button", { name: "Open the transaction" }).click();
  await guest.getByRole("dialog", { name: "Transaction" }).getByRole("button", { name: "Ready", exact: true }).click();
  await expect.poll(() => tradeGoods(host, "hacan")).toBe(before.hacan + 2);
  expect(await tradeGoods(host, "sol")).toBe(before.sol - 2);
  await guest.getByRole("dialog", { name: "Transaction" }).getByRole("button", { name: "Close", exact: true }).last().click();

  // Hacan holds the vote and marks it as kept.
  await portrait(guest, /Hacan/).click();
  await guest.getByRole("button", { name: /^Promise from .*I will vote/ }).click();
  await guest.getByRole("dialog", { name: "Promise", exact: true }).getByRole("button", { name: "Kept" }).click();
  await expect(guest.getByRole("button", { name: /^Promise from .*I will vote.*Kept$/ })).toBeVisible();

  expect(errors.flat(), "JS / console / 5xx errors of the guests").toEqual([]);
  await guest.context().close();
  await third.context().close();
});

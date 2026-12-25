/*
 * Wspólne fixture'y E2E: `page` zbiera błędy JS i błędy konsoli, a test pada, jeśli jakiś wystąpił.
 * Dzięki temu każdy scenariusz przy okazji łapie wyjątki Reacta i nieudane żądania.
 */
import { test as base, expect, type Page } from "@playwright/test";

/*
 * Znane, nieszkodliwe komunikaty konsoli:
 * - ws-stomp: martwy socket STOMP z kodu odziedziczonego po AsyncTI4 (`useGameSocket`,
 *   `config.api.websocketUrl`), backend go nie obsługuje. Push stanu idzie przez `/bot/ws`.
 */
const IGNORED_CONSOLE = [/ws-stomp/];

/** T-0736: repo-relative root of the monkey harness's findings and the e2e server's saves dir. */
export const MONKEY_REPORT_DIR = "fuzz_reports/monkey";
export const MONKEY_SAVES_DIR = `${MONKEY_REPORT_DIR}/saves`;

/** T-0736: 5xx responses fail every spec using this fixture too (method, path, status, detail head). */
export function watchErrors(page: Page): string[] {
  const errors: string[] = [];
  page.on("pageerror", (err) => errors.push(`pageerror: ${err.message}`));
  page.on("console", (msg) => {
    if (msg.type() !== "error") return;
    const text = msg.text();
    if (IGNORED_CONSOLE.some((re) => re.test(text))) return;
    errors.push(`console: ${text}`);
  });
  page.on("response", (response) => {
    const status = response.status();
    if (status < 500) return;
    const method = response.request().method();
    let target = response.url();
    try {
      const parsed = new URL(target);
      for (const key of [...parsed.searchParams.keys()]) {
        if (key.toLowerCase().includes("token")) parsed.searchParams.set(key, "REDACTED");
      }
      target = `${parsed.pathname}${parsed.search}`;
    } catch {
      // Keep the raw URL when it cannot be parsed.
    }
    const index = errors.push(`http ${status} ${method} ${target}`) - 1;
    // Best effort: the synchronous http line above already fails the test; the detail head is
    // filled in when the async body read lands (it may not have landed when a test ends).
    void response
      .text()
      .then((body) => {
        let detail = body.trim();
        try {
          const parsed = JSON.parse(body) as { detail?: unknown };
          if (parsed?.detail !== undefined) {
            detail =
              typeof parsed.detail === "string"
                ? parsed.detail
                : JSON.stringify(parsed.detail);
          }
        } catch {
          // Plain or empty body: keep its head as the detail.
        }
        detail = detail.replace(/\s+/g, " ").slice(0, 200);
        if (detail) errors[index] = `http ${status} ${method} ${target} — ${detail}`;
      })
      .catch(() => undefined);
  });
  return errors;
}

export const test = base.extend<{ errors: string[] }>({
  // auto: działa w KAŻDYM teście, także gdy test nie prosi o `errors`.
  errors: [
    async ({ page }, use) => {
      const errors = watchErrors(page);
      await use(errors);
      expect(errors, "błędy JS / konsoli / 5xx podczas testu").toEqual([]);
    },
    { auto: true },
  ],
});

export { expect };

/** T-0867: Settings, Report bug, the host's tools and the like lie in the menu of the top bar. */
export async function openMenu(page: Page) {
  await page.getByRole("button", { name: "Menu", exact: true }).click();
  const menu = page.getByRole("group", { name: "Menu", exact: true });
  await expect(menu).toBeVisible();
  return menu;
}

/** T-0867: the strategy cards lie over the board while they are picked. */
export const strategyPick = (page: Page) => page.getByRole("list", { name: "Strategy cards" });

/*
 * One shared clean slate for every scenario (T-0920): one backend serves the whole run, so a
 * previous spec's lobby, draft or network mode would meet the next one. A stored Milty draft
 * makes POST /bot/game/new read the draft instead of the request (src/api/routers/game.py
 * post_new_game), and a solo game's creator opens the network lobby (POST /bot/lobby/open),
 * which leaves /network/me in network mode. `reset: true` clears the lobby, its members, seats
 * and draft and lifts the started lock; `close` returns the server to local play. Both routes
 * already exist (src/api/routers/network.py).
 */
export async function resetServer(page: Page): Promise<void> {
  const opened = await page.request.post("/bot/lobby/open", { data: { reset: true } });
  expect(opened.ok(), await opened.text()).toBe(true);
  const closed = await page.request.post("/bot/lobby/close", { data: {} });
  expect(closed.ok(), await closed.text()).toBe(true);
}

/*
 * Włącza w ustawieniach (localStorage `ti4_settings`) opcję „Skip buttons” (Settings → Testing),
 * bez której ekran setupu nie pokazuje „Skip setup (random)”. Wołać PRZED `page.goto`.
 */
export async function enableSkipShortcuts(page: Page): Promise<void> {
  await page.addInitScript(() => {
    const raw = localStorage.getItem("ti4_settings");
    const current = raw ? (JSON.parse(raw) as Record<string, unknown>) : {};
    localStorage.setItem("ti4_settings", JSON.stringify({ ...current, skipPhases: true }));
  });
}

/**
 * T-0617: after a new game starts, the viewer's faction briefing opens above the setup window.
 * Close it by role so setup interactions are not intercepted. If the faction has no briefing
 * (404), the dialog simply does not appear and the helper continues.
 */
export async function closeFactionBriefing(page: Page, factionName: string): Promise<void> {
  const briefing = page.getByRole("dialog", { name: factionName });
  const appeared = await briefing
    .waitFor({ state: "visible", timeout: 10_000 })
    .then(() => true)
    .catch(() => false);
  if (!appeared) return;
  await briefing.getByRole("button", { name: "Close", exact: true }).click();
  await expect(briefing).toBeHidden();
}

/**
 * The first speaker is drawn at random (`strategy_phase.draw_speaker`). The E2E backend runs
 * without bots (`create_app(bots=False)`), so a bot that draws the token would keep the setup
 * waiting forever. The host route gives the token to the human before setup needs it.
 */
export async function makeHumanSpeaker(page: Page): Promise<void> {
  const state = await page.request.get("/bot/state");
  expect(state.ok()).toBe(true);
  const body = (await state.json()) as {
    state: { players: Record<string, { control_type?: string }> };
  };
  const human = Object.entries(body.state.players).find(
    ([, player]) => player.control_type !== "BOT",
  );
  expect(human, "the solo table seats exactly one human").toBeDefined();
  const response = await page.request.post("/bot/speaker/set", {
    data: { player_id: human![0] },
  });
  expect(response.ok()).toBe(true);
}

/**
 * Waits for the table's code, which StartScreen preloads in the lobby. The dev server sends it as
 * hundreds of separate modules to every fresh browser context (over 10 s under load), and they
 * compete with "Start game" for the same connections. A built game has a few files instead.
 */
export async function waitForTableCode(page: Page): Promise<void> {
  await page.evaluate('import("/src/pages/GameMapPage.tsx").then(() => undefined)');
}

/*
 * Kreator „Play → Me vs. bots": gracz 1 (host) gra wskazaną frakcją, pozostali to boty.
 * Kończy na planszy po pominięciu intro (okno setupu z tajnymi celami jest otwarte) i oddaje
 * żeton mówcy człowiekowi.
 */
export async function startSoloGame(page: Page, faction = "The Federation of Sol"): Promise<void> {
  await openSoloIntro(page, faction);
  await page.getByRole("button", { name: "Skip", exact: true }).click();
  await expect(page).toHaveURL(/\/game$/);
  await closeFactionBriefing(page, faction);
  await makeHumanSpeaker(page);
}

export async function openSoloIntro(page: Page, faction: string): Promise<void> {
  await resetServer(page);
  await page.goto("/");
  await page.getByRole("button", { name: "Play", exact: true }).click();
  await page.getByRole("textbox", { name: "Your name" }).fill("Tester");
  await page.getByRole("button", { name: "Solo vs bots" }).click();
  // T-0533: Solo opens the creator with Random preselected; "Open lobby" opens it.
  await page.getByRole("heading", { name: "Create lobby" }).waitFor();
  await page.getByRole("button", { name: "Open lobby" }).click();
  // Kafelek frakcji na planszy otwiera podgląd — wybór zatwierdza osobny przycisk.
  await page.getByRole("button", { name: faction, exact: true }).click();
  const picker = page.getByRole("dialog", { name: /Faction for seat 1/ });
  await picker.getByRole("button", { name: "Choose for seat 1" }).click();
  await expect(page.getByRole("button", { name: new RegExp("Faction for seat 1: " + faction) })).toBeVisible();
  await waitForTableCode(page);
  await page.getByRole("button", { name: "Start game" }).click();
  // "Skip" fades in with the intro; click it when a player could see it. The address changes
  // once the table's lazy chunk has loaded (StartScreen preloads it in the lobby).
  const skipIntro = page.getByRole("button", { name: "Skip", exact: true });
  await expect(skipIntro).toHaveCSS("opacity", "1");
}

/* Finished games in the lobby (T-0841). */
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import { HistoryPanel, type GameRecord } from "./HistoryPanel";

const GAME: GameRecord = {
  id: 1,
  table_name: "Friday",
  visibility: "public",
  ended_at: 1_700_000_000,
  rounds: 5,
  players: [
    { name: "Alice", faction: "sol", victory_points: 10, place: 1, winner: true },
    { name: "bot (for Bob)", faction: "arborec", victory_points: 7, place: 2, winner: false },
    { name: "Carol", faction: null, victory_points: null, place: 3, winner: false },
  ],
};

const json = (status: number, body: unknown) =>
  Promise.resolve(new Response(JSON.stringify(body), { status }));

function show(history: () => Promise<Response>) {
  vi.stubGlobal(
    "fetch",
    vi.fn((path: string) =>
      path === "/bot/lobby-hub/history"
        ? history()
        : path === "/bot/factions"
          ? json(200, [{ id: "sol", name: "The Federation of Sol" }])
          : json(404, { detail: path }),
    ),
  );
  render(
    <QueryClientProvider
      client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}
    >
      <HistoryPanel />
    </QueryClientProvider>,
  );
}

afterEach(() => vi.unstubAllGlobals());

describe("HistoryPanel", () => {
  it("shows table, date, rounds and every seat, with only the winner highlighted", async () => {
    show(() => json(200, [GAME]));
    const game = await screen.findByRole("article", { name: "Friday" });
    expect(game).toHaveTextContent(new Date(GAME.ended_at * 1000).toLocaleString());
    expect(game).toHaveTextContent("5 rounds");
    const winner = await within(game).findByText("1. Alice · The Federation of Sol · 10 VP · Winner");
    expect(winner.tagName).toBe("STRONG");
    const seats = within(game).getAllByRole("listitem");
    expect(seats.map((seat) => seat.textContent)).toEqual([
      "1. Alice · The Federation of Sol · 10 VP · Winner",
      "2. bot (for Bob) · arborec · 7 VP",
      "3. Carol · eliminated",
    ]);
    expect(within(seats[1]).queryByText(/./, { selector: "strong" })).toBeNull();
  });

  it("says so when nothing has finished yet", async () => {
    show(() => json(200, []));
    expect(await screen.findByText("No finished games yet.")).toBeVisible();
  });

  it("reports a failed read and loads after Try again", async () => {
    let broken = true;
    show(() => (broken ? json(500, { detail: "boom" }) : json(200, [GAME])));
    expect(await screen.findByRole("alert")).toHaveTextContent("Could not load");
    broken = false;
    await userEvent.setup().click(screen.getByRole("button", { name: "Try again" }));
    expect(await screen.findByRole("article", { name: "Friday" })).toBeVisible();
  });
});

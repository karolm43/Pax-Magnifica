import { fireEvent, render, screen, within } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { SecondaryQueueChip } from "./SecondaryQueueChip";

vi.mock("@/api/useGameState", () => ({
  useGameState: () => ({ data: { pendingWindow: { windowType: "STRATEGY_SECONDARY" } }, dataUpdatedAt: 1 }),
}));

const reply = vi.hoisted(() => ({ current: {} as Record<string, unknown> }));
const posts: { url: string; body: unknown }[] = [];
vi.mock("@/api/fetchJson", () => ({ fetchJson: () => Promise.resolve(reply.current) }));

function show(options: Record<string, unknown>) {
  reply.current = { initiative: 4, options: {}, queued: null, ahead: [], cost: 1, ...options };
  render(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
      <MemoryRouter><SecondaryQueueChip playerId="p1" /></MemoryRouter>
    </QueryClientProvider>,
  );
}

beforeEach(() => {
  posts.length = 0;
  vi.stubGlobal("fetch", vi.fn((url: string, init: { body: string }) => {
    posts.push({ url, body: JSON.parse(init.body) });
    return Promise.resolve(new Response("{}"));
  }));
});

describe("SecondaryQueueChip", () => {
  // The longest card names must not get into the label: the cell has room for one short word.
  it.each([
    [4, null, "Queue", "Queue Construction secondary"],
    [7, { execute: true }, "Follow", "Queue Technology secondary: follow queued"],
    [1, { execute: false }, "Pass", "Queue Leadership secondary: pass queued"],
  ])("card %i, queued %j: a short word on the button, the whole meaning in its name", async (initiative, queued, word, name) => {
    show({ initiative, queued });
    const button = await screen.findByRole("button", { name });
    expect(button).toHaveTextContent(new RegExp(`^${word}$`));
    expect(button.hasAttribute("data-queued")).toBe(queued !== null);
  });

  it("names the card in the panel it opens and queues the answer there", async () => {
    show({});
    fireEvent.click(await screen.findByRole("button", { name: "Queue Construction secondary" }));
    const panel = screen.getByRole("complementary", { name: "Queue the Construction secondary" });
    fireEvent.click(within(panel).getByRole("button", { name: "Don't follow" }));
    expect(posts).toEqual([{ url: "/bot/strategy/secondary/queue", body: { player_id: "p1", execute: false, payload: {} } }]);
  });
});

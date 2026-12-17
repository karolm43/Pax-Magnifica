import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, expect, it, vi } from "vitest";
import { LoadGameModal } from "./LobbyScreens";
import { SAVES_KEY } from "./useLobby";

// Opening a modal may fetch the audio manifest. Keep this spy exclusive to save previews.
vi.mock("@/shared/audio/uiSounds", () => ({ playUi: vi.fn() }));

afterEach(() => vi.unstubAllGlobals());

it("identifies matching saves by file and previews standings only for readable rows", async () => {
  const client = new QueryClient({ defaultOptions: { queries: { staleTime: Infinity } } });
  const save = {
    name: "Friday night.db", round_number: 3, phase: "ACTION", players: ["Player p1"],
    modified: Date.now() / 1000 - 7200, current: true, broken: false,
  };
  client.setQueryData(SAVES_KEY, {
    enabled: true, saves: [save, { ...save, name: "old.db", current: false, broken: true }],
  });
  const fetch = vi.fn().mockResolvedValue(Response.json({
    players: [{ id: "p1", name: "Player p1", faction_id: "hacan", victory_points: 4 }],
  }));
  vi.stubGlobal("fetch", fetch);
  const intersections = new Map<Element, (visible: boolean) => void>();
  const disconnect = vi.fn();
  vi.stubGlobal("IntersectionObserver", class {
    constructor(private callback: (entries: { isIntersecting: boolean }[]) => void) {}
    observe(target: Element) {
      intersections.set(target, (isIntersecting) => this.callback([{ isIntersecting }]));
    }
    disconnect = disconnect;
  });
  const { unmount } = render(
    <QueryClientProvider client={client}>
      <MemoryRouter><LoadGameModal opened onClose={vi.fn()} /></MemoryRouter>
    </QueryClientProvider>,
  );
  const row = await screen.findByRole("article", { name: save.name });
  const report = intersections.get(row);
  if (!report) throw new Error("Save row was not observed");
  act(() => report(false));
  expect(fetch).not.toHaveBeenCalled();
  act(() => {
    for (const intersect of intersections.values()) intersect(true);
  });
  expect(await within(row).findByRole("img", { name: "hacan" })).toBeVisible();
  expect(row).toHaveTextContent("4 VP");
  expect(row).toHaveTextContent("2 hours ago");
  expect(within(row).getByRole("button", { name: "Continue" })).toBeEnabled();
  expect(screen.getByRole("button", { name: "Load" })).toBeDisabled();
  expect(fetch).toHaveBeenCalledTimes(1);
  expect(String(fetch.mock.calls[0][0])).toBe("/bot/saves/Friday%20night.db/story");
  disconnect.mockClear();
  unmount();
  expect(disconnect).toHaveBeenCalledTimes(2);
});

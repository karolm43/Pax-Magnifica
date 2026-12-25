/*
 * The "Spectating · Leave" pill (T-0475): visible only to a seatless spectator, mirrors
 * `appStore.isSpectator` (via `useIsSpectator`), and Leave calls `/lobby/leave`, which
 * forgets this tab's seat token.
 */
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter, useLocation } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import {
  clearAllTableSeatTokens,
  getCurrentTableId,
  getSeatToken,
  setCurrentTableId,
  storeSeatToken,
} from "@/api/actorIdentity";
import { useAppStore } from "@/state/appStore";
import { SpectatorPill } from "./SpectatorPill";

const state = { spectator: true, public: false, posts: [] as string[] };

function Address() {
  const { pathname, search } = useLocation();
  return <p>at {pathname + search}</p>;
}

function stubFetch() {
  vi.stubGlobal(
    "fetch",
    vi.fn((path: string, init?: { method?: string }) => {
      const body = path.endsWith("/network/me")
        ? {
            network: true,
            authenticated: true,
            player_id: null,
            host: false,
            spectator: state.spectator,
            public: state.public,
          }
        : {};
      if (init?.method === "POST") {
        state.posts.push(path);
        if (path.endsWith("/lobby/leave")) state.spectator = false;
      }
      return Promise.resolve(new Response(JSON.stringify(body), { status: 200 }));
    }),
  );
}

const renderPill = () =>
  render(
    <QueryClientProvider
      client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}
    >
      <MemoryRouter initialEntries={["/game"]}>
        <SpectatorPill />
        <Address />
      </MemoryRouter>
    </QueryClientProvider>,
  );

describe("SpectatorPill", () => {
  beforeEach(() => {
    state.spectator = true;
    state.public = false;
    state.posts = [];
    useAppStore.setState({ isSpectator: false });
    sessionStorage.clear();
    stubFetch();
  });

  afterEach(() => {
    vi.unstubAllGlobals();
    clearAllTableSeatTokens();
    sessionStorage.clear();
  });

  it("shows Spectating + Leave for a spectator and flags the store", async () => {
    renderPill();
    expect(await screen.findByRole("status", { name: "Spectating" })).toHaveTextContent("Spectating");
    expect(screen.getByRole("button", { name: "Leave" })).toBeVisible();
    await waitFor(() => expect(useAppStore.getState().isSpectator).toBe(true));
  });

  it("Leave posts /lobby/leave and clears the stored seat token", async () => {
    storeSeatToken("watch-token");
    expect(sessionStorage.getItem("custodian.token")).toBe("watch-token");
    renderPill();
    fireEvent.click(await screen.findByRole("button", { name: "Leave" }));
    await waitFor(() => expect(state.posts).toContain("/bot/lobby/leave"));
    await waitFor(() => expect(getSeatToken()).toBeNull());
    expect(sessionStorage.getItem("custodian.token")).toBeNull();
    await waitFor(() => expect(useAppStore.getState().isSpectator).toBe(false));
  });

  it.each([
    ["public table", "t1", true, "/lobby"],
    ["public server without a table", null, true, "/lobby"],
    ["LAN game", null, false, "/?lobbies=1"],
  ])("Leave from a %s", async (_name, table, isPublic, destination) => {
    state.public = isPublic;
    setCurrentTableId(table);
    storeSeatToken("watch-token");
    renderPill();
    fireEvent.click(await screen.findByRole("button", { name: "Leave" }));
    expect(await screen.findByText(`at ${destination}`)).toBeVisible();
    // The watch slot is freed first, while the token still says whose it is.
    expect(state.posts).toEqual([
      "/bot/lobby/leave",
      ...(table ? [`/bot/tables/${table}/leave`] : []),
    ]);
    expect(getCurrentTableId()).toBeNull();
    expect(getSeatToken()).toBeNull();
  });

  it("renders nothing for a seated player", async () => {
    state.spectator = false;
    renderPill();
    // Let the /network/me query settle, then assert absence.
    await waitFor(() => expect(useAppStore.getState().isSpectator).toBe(false));
    expect(screen.queryByRole("status", { name: "Spectating" })).toBeNull();
    expect(screen.queryByRole("button", { name: "Leave" })).toBeNull();
  });
});

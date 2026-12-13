/*
 * The "Spectating · Leave" pill (T-0475): visible only to a seatless spectator, mirrors
 * `appStore.isSpectator` (via `useIsSpectator`), and Leave calls `/lobby/leave`, which
 * forgets this tab's seat token.
 */
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { getSeatToken, storeSeatToken } from "@/api/actorIdentity";
import { useAppStore } from "@/state/appStore";
import { SpectatorPill } from "./SpectatorPill";

const state = { spectator: true, posts: [] as string[] };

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
      </MemoryRouter>
    </QueryClientProvider>,
  );

describe("SpectatorPill", () => {
  beforeEach(() => {
    state.spectator = true;
    state.posts = [];
    useAppStore.setState({ isSpectator: false });
    sessionStorage.clear();
    stubFetch();
  });

  afterEach(() => {
    vi.unstubAllGlobals();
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

  it("renders nothing for a seated player", async () => {
    state.spectator = false;
    renderPill();
    // Let the /network/me query settle, then assert absence.
    await waitFor(() => expect(useAppStore.getState().isSpectator).toBe(false));
    expect(screen.queryByRole("status", { name: "Spectating" })).toBeNull();
    expect(screen.queryByRole("button", { name: "Leave" })).toBeNull();
  });
});

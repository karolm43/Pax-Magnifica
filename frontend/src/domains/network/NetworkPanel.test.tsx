import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import {
  clearAllTableSeatTokens,
  getCurrentTableId,
  readSeatToken,
  setCurrentTableId,
  UNAUTHORIZED_EVENT,
} from "@/api/actorIdentity";
import { InvitesButton, NetworkPanel } from "./NetworkPanel";
import { useBackendPush } from "./useBackendPush";

vi.mock("./useBackendPush", () => ({ useBackendPush: vi.fn() }));

const HOST = { network: true, authenticated: true, player_id: "p2", host: true, public: true };

/** `answers`: path -> what the backend says right now (a number = that status, no body). */
function show(ui: React.ReactNode, answers: Record<string, unknown>) {
  vi.stubGlobal(
    "fetch",
    vi.fn((path: string) => {
      const answer = answers[path];
      return Promise.resolve(
        typeof answer === "number"
          ? new Response("{}", { status: answer })
          : new Response(JSON.stringify(answer ?? {}), { status: 200 }),
      );
    }),
  );
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(<QueryClientProvider client={client}>{ui}</QueryClientProvider>);
}

const seat = (player_id: string, name: string, link_renewed: boolean) => ({
  player_id,
  name,
  faction: null,
  color: null,
  token: `t-${player_id}`,
  is_host_seat: false,
  link_renewed,
});

describe("NetworkPanel (T-0932)", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    clearAllTableSeatTokens();
    readSeatToken("?token=");
  });

  it.each([
    ["a hub table", "t 1", "/game?table=t+1&token=t-p1"],
    ["no table (LAN)", null, "/game?token=t-p1"],
  ])("the copied link opens the seat at its own table: %s", async (_name, table, expected) => {
    const writeText = vi.fn(() => Promise.resolve());
    vi.stubGlobal("navigator", { ...navigator, clipboard: { writeText } });
    setCurrentTableId(table);
    show(<InvitesButton />, {
      "/bot/network/me": HOST,
      "/bot/network/seats": { network: true, host_seat: "p2", seats: [seat("p1", "Ann", false)] },
    });
    fireEvent.click(await screen.findByRole("button", { name: "Invites" }));
    fireEvent.click(await screen.findByRole("button", { name: "Copy link" }));
    const link = new URL(String(writeText.mock.calls[0]?.at(0)));
    expect(link.pathname + link.search).toBe(expected);
    setCurrentTableId("elsewhere"); // the browser that opens it
    expect(readSeatToken(link.search)).toBe("t-p1");
    expect(getCurrentTableId()).toBe(table);
  });

  it("does not speak of accounts on a LAN server", async () => {
    show(<NetworkPanel />, { "/bot/network/me": { ...HOST, authenticated: false, public: false } });
    expect(await screen.findByRole("alert")).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "sign in again" })).toBeNull();
  });

  it("tells a new host whose link has to be sent again", async () => {
    show(<InvitesButton />, {
      "/bot/network/me": HOST,
      "/bot/network/seats": {
        network: true,
        host_seat: "p2",
        seats: [seat("p1", "Ann", true), seat("p2", "Bea", false), seat("p3", "Cid", true)],
      },
    });
    fireEvent.click(await screen.findByRole("button", { name: "Invites" }));
    expect(
      await screen.findByText("The host changed, so send these players their new link: Ann, Cid."),
    ).toBeInTheDocument();
  });

  it("offers to sign in again when a refused request shows that the login has ended", async () => {
    const answers: Record<string, unknown> = { "/bot/network/me": HOST };
    show(<NetworkPanel />, answers);
    await vi.waitFor(() => expect(useBackendPush).toHaveBeenLastCalledWith(true)); // seated
    expect(screen.queryByRole("alert")).toBeNull();
    answers["/bot/network/me"] = 401;
    act(() => void window.dispatchEvent(new Event(UNAUTHORIZED_EVENT)));
    expect(await screen.findByRole("alert")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "sign in again" })).toHaveAttribute("href", "/login");
  });
});
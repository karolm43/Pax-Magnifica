/*
 * Clicks made while a lobby request is on its way (RULES.md 44.5a): the server's answer describes
 * the state BEFORE them and must not undo them.
 */
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, renderHook, waitFor } from "@testing-library/react";
import { StrictMode, type ReactNode } from "react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { useSetupStore } from "@/domains/setup/useSetupStore";
import { useSettingsStore } from "@/state/appStore";
import { LOBBY_KEY, type LobbyView } from "./useLobby";
import {
  putInitialDraft,
  rebase,
  useLobbyRole,
  useSetupSync,
  type LobbyDraft,
} from "./setupSync";

type Body = { draft?: LobbyDraft; step?: number; slots?: Record<string, object> };

/** A lobby server in miniature; `hold` keeps the answer to the first PUT back. */
function fakeServer() {
  let draft: LobbyDraft | null = null;
  let release: () => void = () => undefined;
  const hold = new Promise<void>((resolve) => (release = resolve));
  const patches: Body[] = [];
  const view = () => ({
    open: true,
    name: "L",
    host_name: "H",
    listed: true,
    members: [],
    game_started: false,
    addresses: [],
    save_name: null,
    draft,
    you: "host",
  });
  const fetchMock = async (_path: string, init?: { method?: string; body?: string }) => {
    const body = JSON.parse(init?.body ?? "{}") as Body;
    if (init?.method === "PUT" && body.draft) {
      const next = { ...body.draft, ownerNames: [], version: (draft?.version ?? 0) + 1 };
      await hold;
      draft = next;
    }
    if (init?.method === "PATCH" && draft) {
      patches.push(body);
      draft = {
        ...draft,
        step: body.step ?? draft.step,
        slots: draft.slots.map((s, i) => ({ ...s, ...body.slots?.[String(i)] })),
        version: draft.version + 1,
      };
    }
    return new Response(JSON.stringify(view()), { status: 200 });
  };
  return { fetchMock, patches, release: () => release(), draft: () => draft };
}

describe("setup sync under latency", () => {
  beforeEach(() => {
    useSettingsStore.getState().updateSettings({ paxDefault: false });
    useSetupStore.getState().reset();
  });
  afterEach(() => {
    vi.unstubAllGlobals();
    useSettingsStore.getState().updateSettings({ paxDefault: false });
  });

  it("keeps a step change and a name typed while the first draft is being saved", async () => {
    const server = fakeServer();
    const fetchSpy = vi.fn(server.fetchMock);
    vi.stubGlobal("fetch", fetchSpy);
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    const wrapper = ({ children }: { children: ReactNode }) => (
      <QueryClientProvider client={client}>
        <MemoryRouter>{children}</MemoryRouter>
      </QueryClientProvider>
    );
    renderHook(() => useSetupSync(true), { wrapper });
    await waitFor(() =>
      expect(fetchSpy.mock.calls.some(([, init]) => init?.method === "PUT")).toBe(true),
    );

    act(() => {
      useSetupStore.getState().nextStep();
      useSetupStore.getState().updateSlot(0, { name: "Olek" });
    });
    act(() => server.release());

    await waitFor(() => expect(server.patches.length).toBeGreaterThan(0));
    expect(useSetupStore.getState().currentStepIndex).toBe(1);
    expect(useSetupStore.getState().slots[0].name).toBe("Olek");
    await waitFor(() => expect(server.draft()?.step).toBe(1));
    expect(server.draft()?.slots[0].name).toBe("Olek");
  });

  it("putInitialDraft seeds the lobby cache: mounting the sync sends no second PUT (StrictMode)", async () => {
    // T-0533 attempt 2: the creator's PUT answer seeds LOBBY_KEY, so the room's
    // first render already sees the draft and useSetupSync never re-PUTs.
    let draft: LobbyDraft | null = null;
    let puts = 0;
    const view = (): LobbyView =>
      ({
        open: true,
        name: "L",
        host_name: "H",
        listed: true,
        members: [],
        game_started: false,
        addresses: [],
        save_name: null,
        draft,
        you: "host",
      }) as LobbyView;
    vi.stubGlobal(
      "fetch",
      vi.fn((_path: string, init?: { method?: string; body?: string }) => {
        if (init?.method === "PUT") {
          puts += 1;
          const body = JSON.parse(init.body ?? "{}") as Body;
          draft = { ...body.draft, ownerNames: [], version: 1 } as LobbyDraft;
        }
        return Promise.resolve(new Response(JSON.stringify(view()), { status: 200 }));
      }),
    );
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });

    await act(async () => {
      await putInitialDraft(client);
    });
    expect(puts).toBe(1);
    expect(client.getQueryData<LobbyView>(LOBBY_KEY)?.draft).toMatchObject({ version: 1 });

    const wrapper = ({ children }: { children: ReactNode }) => (
      <StrictMode>
        <QueryClientProvider client={client}>
          <MemoryRouter>{children}</MemoryRouter>
        </QueryClientProvider>
      </StrictMode>
    );
    renderHook(() => useSetupSync(true), { wrapper });
    // Let the double-mounted effects and the first poll settle.
    await waitFor(() => expect(useSetupStore.getState().slots.length).toBeGreaterThan(0));
    await act(async () => {
      await new Promise((resolve) => setTimeout(resolve, 50));
    });
    expect(puts).toBe(1);
  });

  it("the host's lobby role falls back to the remembered PAX default before the first draft (T-0743)", async () => {
    useSettingsStore.getState().updateSettings({ paxDefault: true });
    useSetupStore.getState().reset();
    const view = (): LobbyView =>
      ({
        open: true,
        name: "L",
        host_name: "H",
        listed: true,
        members: [],
        game_started: false,
        addresses: [],
        save_name: null,
        draft: null,
        you: "host",
      }) as LobbyView;
    vi.stubGlobal(
      "fetch",
      vi.fn(() => Promise.resolve(new Response(JSON.stringify(view()), { status: 200 }))),
    );
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    const wrapper = ({ children }: { children: ReactNode }) => (
      <QueryClientProvider client={client}>
        <MemoryRouter>{children}</MemoryRouter>
      </QueryClientProvider>
    );
    renderHook(() => useSetupSync(true), { wrapper });
    await waitFor(() => expect(useLobbyRole.getState().active).toBe(true));
    expect(useLobbyRole.getState().pax).toBe(true);
  });

  it("merges my late change with what others changed on the server", () => {
    const sent = {
      slots: useSetupStore.getState().slots,
      mapString: "",
      step: 0,
      pax: false,
      paxShardCopies: 3,
    };
    const edit = (index: number, name: string) =>
      sent.slots.map((slot, i) => (i === index ? { ...slot, name } : slot));
    const merged = rebase({ ...sent, slots: edit(1, "Ania") }, sent, {
      ...sent,
      slots: edit(0, "Olek"),
    });
    expect(merged.slots[0].name).toBe("Olek");
    expect(merged.slots[1].name).toBe("Ania");
    expect(merged.step).toBe(0);
  });
});

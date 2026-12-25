import { QueryClient, QueryClientProvider, useQueryClient } from "@tanstack/react-query";
import { fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { afterEach, expect, it, vi } from "vitest";
import { NETWORK_ME_KEY, type NetworkMe } from "@/domains/network/useNetworkMe";
import SetupWizard from "./SetupWizard";

const intro = vi.hoisted(() => ({ fastMode: false }));

vi.mock("@/domains/network/setupSync", () => ({
  useLobbyRole: () => false,
  useSetupSync: () => undefined,
}));
vi.mock("@/domains/network/useLobby", () => ({ useLobby: () => ({ data: undefined }) }));
vi.mock("@/shared/audio/music", () => ({ stopMenuTheme: () => undefined }));
vi.mock("@/state/appStore", () => ({
  useSettingsStore: (selector: (s: { settings: { adminFastMode: boolean } }) => unknown) =>
    selector({ settings: { adminFastMode: intro.fastMode } }),
}));
vi.mock("@/api/usePlayerData", () => ({ prefetchGameDocument: () => Promise.resolve() }));
vi.mock("@/api/useContentSetVariantData", () => ({
  useContentSetVariantData: () => ({ loading: false }),
}));
vi.mock("@/api/useNewGame", () => ({
  useFactions: () => ({ data: [] }),
  useEngineConfig: () => ({ data: undefined }),
}));
vi.mock("./useSetupStore", () => ({
  useSetupStore: (selector: (s: { slots: never[]; pax: boolean }) => unknown) =>
    selector({ slots: [], pax: false }),
}));
vi.mock("./useMapSeatInfo", () => ({ useMapSeatInfo: () => ({ seatFactions: null }) }));
vi.mock("./introPlayers", () => ({ loadIntroPlayers: () => Promise.resolve([{}]) }));
vi.mock("./GameIntro", () => ({
  default: ({ onFinish }: { onFinish: () => void }) => (
    <button type="button" onClick={onFinish}>
      Skip
    </button>
  ),
}));
vi.mock("./room/LobbyRoom", () => ({
  LobbyRoom: ({ onStarted }: { onStarted: () => void }) => (
    <button type="button" onClick={onStarted}>
      Start game
    </button>
  ),
}));

const LOBBY_HOST: NetworkMe = { network: true, authenticated: true, player_id: null, host: true };
const LOCAL: NetworkMe = { network: false, authenticated: true, player_id: null, host: true };

afterEach(() => vi.unstubAllGlobals());

/** The identity the board has in its first render. */
function Board() {
  const me = useQueryClient().getQueryData<NetworkMe>(NETWORK_ME_KEY);
  return <h1>Board, network: {String(me?.network)}</h1>;
}

it.each([
  ["after the intro", false],
  ["without the intro", true],
])("the board opens with the identity from after the start, %s (T-0932)", async (_name, fastMode) => {
  intro.fastMode = fastMode;
  vi.stubGlobal(
    "fetch",
    vi.fn(() => Promise.resolve(new Response(JSON.stringify(LOCAL), { status: 200 }))),
  );
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  client.setQueryData(NETWORK_ME_KEY, LOBBY_HOST);
  render(
    <QueryClientProvider client={client}>
      <MemoryRouter>
        <Routes>
          <Route path="/" element={<SetupWizard />} />
          <Route path="/game" element={<Board />} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  );

  fireEvent.click(screen.getByRole("button", { name: "Start game" }));
  if (!fastMode) fireEvent.click(await screen.findByRole("button", { name: "Skip" }));
  expect(await screen.findByRole("heading", { name: "Board, network: false" })).toBeVisible();
});

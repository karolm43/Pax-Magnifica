/*
 * Lobby gry sieciowej i zapisy partii (RULES.md 44.4, 44.6) — zapytania i akcje.
 *
 * Host (ten komputer) otwiera lobby, gracze z innych komputerów (np. ZeroTier) dołączają
 * imieniem i dostają token członka (zapamiętany w karcie, `storeSeatToken`). Kreator gry
 * jest wspólny na żywo — synchronizację robi `setupSync.ts`.
 */
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { clearSeatToken, getSeatToken, storeSeatToken } from "@/api/actorIdentity";
import { FetchJsonError } from "@/api/fetchJson";
import { watchTokenDecision } from "./lobbyNavigation";
import type {
  MiltyGenerateRequest,
  MiltyProposal,
} from "@/domains/setup/creator/miltySettings";
import { NETWORK_ME_KEY, type NetworkMe } from "./useNetworkMe";

export type LobbyMember = { member_id: string; name: string; player_id: string | null };

export type LobbyStatus = "open" | "full" | "in_game";

/** One row of the lobby browser (`GET /lobbies`, RULES.md 44.5b). */
export type LobbyListing = {
  id: string;
  name: string;
  host_name: string;
  players: number;
  /** Human seats; `null` until the host's setup reaches the server. */
  capacity: number | null;
  bots: number;
  status: LobbyStatus;
  /** Address of that player's game; `null` = the server this page comes from. */
  url: string | null;
  own: boolean;
  /** VP target of the running game (T-0471); `null`/absent before it starts or on old servers. */
  vps_to_win?: number | null;
  /** Wire map kind (T-0471): `"default" | "random" | "custom"`. */
  map_kind?: string;
  /** Content-set labels (T-0471): `pok` / `thunders_edge` / `pax`. */
  tags?: string[];
  round?: number | null;
  phase?: string | null;
  last_move_at?: string | null;
  seats?: { kind: string }[];
  spectators?: number;
};

export type LobbiesResponse = { scanned: boolean; lobbies: LobbyListing[] };

export type OpenLobbyOptions = {
  /** New lobby: old guests, seats and the draft are dropped. */
  reset?: boolean;
  name?: string;
  host_name?: string;
  listed?: boolean;
};

export type LobbyView = {
  open: boolean;
  name: string;
  host_name: string;
  /** Visible in the friends' lobby list (otherwise only by link). */
  listed: boolean;
  members: LobbyMember[];
  game_started: boolean;
  addresses: string[];
  save_name: string | null;
  /** Wspólny szkic kreatora (patrz `setupSync.ts`). */
  draft?: unknown;
  /** Kim jestem w szkicu: "host" albo mój member_id. */
  you?: string | null;
  /** Highest lobby-chat seq (T-0470): poll `/lobby/chat?after=<chat_seq>` on growth. */
  chat_seq?: number;
  /** Seatless watchers of the running game (T-0471); never players/bots. */
  spectators?: number;
};

export type SaveEntry = {
  name: string;
  modified: number;
  round_number: number | null;
  phase: string | null;
  players: string[];
  broken: boolean;
  current: boolean;
};

export const LOBBY_KEY = ["network", "lobby"] as const;
export const LOBBIES_KEY = ["network", "lobbies"] as const;
export const SAVES_KEY = ["network", "saves"] as const;
const LOBBIES_REFRESH_MS = 3000;

async function readBody<T>(res: Response): Promise<T> {
  if (!res.ok) {
    const raw = await res.text().catch(() => "");
    let message = raw || `Error ${res.status}`;
    try {
      const parsed = JSON.parse(raw) as { detail?: unknown };
      if (typeof parsed.detail === "string") message = parsed.detail;
    } catch {
      // nie-JSON — zostaje surowy tekst
    }
    throw new FetchJsonError(message, res.status);
  }
  return (await res.json()) as T;
}

async function call<T>(path: string, body?: unknown): Promise<T> {
  const res = await fetch(`/bot${path}`, {
    method: body === undefined ? "GET" : "POST",
    headers: body === undefined ? undefined : { "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  return readBody<T>(res);
}

/** A watch/join answer from `POST /lobby/watch` (T-0471): a seatless spectator token. */
export type WatchResponse = { member_id: string; name: string; token: string; spectator: boolean };

/** Stan lobby (odświeżany co 2 s, gdy otwarte — widać dołączających). */
export function useLobby(enabled = true) {
  return useQuery({
    queryKey: LOBBY_KEY,
    queryFn: () => call<LobbyView>("/lobby"),
    enabled,
    refetchInterval: (query) => (query.state.data?.open ? 1000 : false),
  });
}

/** Lobbies in the LAN / ZeroTier network, refreshed while the browser is on screen. */
export function useLobbies(enabled: boolean) {
  return useQuery({
    queryKey: LOBBIES_KEY,
    queryFn: () => call<LobbiesResponse>("/lobbies"),
    enabled,
    staleTime: 0,
    refetchInterval: LOBBIES_REFRESH_MS,
  });
}

export function useSaves(enabled: boolean) {
  return useQuery({
    queryKey: SAVES_KEY,
    queryFn: () => call<{ enabled: boolean; saves: SaveEntry[] }>("/saves"),
    enabled,
  });
}

/** Akcje lobby/zapisów z odświeżeniem zależnych zapytań. */
export function useLobbyActions() {
  const queryClient = useQueryClient();
  const refresh = async (lobby?: LobbyView) => {
    if (lobby) queryClient.setQueryData(LOBBY_KEY, lobby);
    await queryClient.invalidateQueries({ queryKey: NETWORK_ME_KEY });
    await queryClient.invalidateQueries({ queryKey: LOBBY_KEY });
    void queryClient.invalidateQueries({ queryKey: LOBBIES_KEY });
  };
  return {
    open: async (options: OpenLobbyOptions = {}) =>
      refresh(await call<LobbyView>("/lobby/open", options)),
    close: async () => refresh(await call<LobbyView>("/lobby/close", {})),
    /** Guest: frees the seat and forgets this tab's token (also when the server is gone). */
    leave: async () => {
      await call("/lobby/leave", {}).catch(() => undefined);
      clearSeatToken();
      queryClient.removeQueries({ queryKey: LOBBY_KEY });
      await refresh();
    },
    kick: async (memberId: string) =>
      refresh(await call<LobbyView>(`/lobby/kick/${encodeURIComponent(memberId)}`, {})),
    /** Dołączenie imieniem: token członka trafia do karty (od teraz wszystkie żądania z nim). */
    join: async (name: string) => {
      const joined = await call<{ member_id: string; name: string; token: string }>(
        "/lobby/join",
        { name },
      );
      storeSeatToken(joined.token);
      await refresh();
      return joined;
    },
    /**
     * Watch this server's running game without a seat (T-0471): the spectator token lands in
     * this tab exactly like a member token, so `/network/me` reports `spectator: true`.
     *
     * Identity guard (T-0512): a tab that already holds a seat/member token for
     * this server keeps it — opening a watch link must never overwrite a
     * player's own seat with a spectator token. An existing spectator token is
     * sent back so the server returns that same watcher (no duplicate slot).
     */
    watch: async (name: string) => {
      const existing = getSeatToken();
      let resendToken: string | undefined;
      if (existing) {
        // Fail closed (T-0512 attempt 2): a failed identity lookup (network
        // error / server error) aborts the watch instead of guessing — only an
        // explicit `authenticated: false` answer counts as a stale token.
        const me = await call<NetworkMe>("/network/me");
        const decision = watchTokenDecision(existing, me);
        if (decision === "keep-seat") {
          throw new Error(
            "You are already seated in this game, so watching will not replace your seat.",
          );
        }
        if (decision === "reuse-watch") resendToken = existing;
      }
      const watcher = await call<WatchResponse>(
        "/lobby/watch",
        resendToken ? { name, token: resendToken } : { name },
      );
      storeSeatToken(watcher.token);
      await refresh();
      return watcher;
    },
    loadSave: async (name: string) => {
      await call("/saves/load", { name });
      await queryClient.invalidateQueries();
    },
    /**
     * Milty host preview (T-0534, R44.5d): stateless generate/reroll. Nothing
     * is stored server-side, so this deliberately does NOT refresh the lobby —
     * the proposal must stay invisible to guests until accept.
     */
    miltyGenerate: async (request: MiltyGenerateRequest) =>
      call<MiltyProposal>("/lobby/milty/generate", request),
    /**
     * Accept the previewed slices/factions into the (already open) lobby.
     * The lobby must already carry the creator's `miltySettings` (first draft
     * PUT); the settings echoed here must match them exactly.
     */
    miltyAccept: async (request: {
      sliceCount: number;
      factionCount: number;
      bans: boolean;
      sliceSettings: MiltyGenerateRequest["sliceSettings"];
      slices: string[][];
      factions: string[];
      pax: boolean;
      factionPool: readonly string[] | null;
    }) => refresh(await call<LobbyView>("/lobby/milty/accept", request)),
  };
}

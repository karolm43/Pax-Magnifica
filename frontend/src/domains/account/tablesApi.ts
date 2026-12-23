/*
 * Lobby tables + hub hooks (online beta, T-0836; backend `src/api/routers/tables.py`).
 *
 * Routes are table-independent hub routes (`/bot/tables…`, `/bot/lobby-hub…`): the
 * table id travels in the path, URL-encoded. Joining returns the seat token, which
 * is stored per table (`actorIdentity`) and makes that table current — from then on
 * every game request and the WebSocket carry `X-Table-Id` / `?table=` for it.
 * Leaving or deleting the CURRENT table also clears the current table id; leaving
 * another table leaves the current one untouched. Join/leave/delete drop every
 * identity-scoped query cache (`resetIdentityScopedQueries` in `accountApi.ts`).
 * Errors reach the caller untouched as `FetchJsonError` (`.status` + backend
 * detail): 401 not logged in, 403 not the table host, 404 unknown/invisible table,
 * 422 table full/cap reached/empty chat …
 */
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  claimTableSeatTokens,
  clearSeatToken,
  getCurrentTableId,
  setCurrentTableId,
  storeSeatToken,
} from "@/api/actorIdentity";
import type { FetchJsonError } from "@/api/fetchJson";
import {
  ACCOUNT_ME_KEY,
  accountCall,
  resetIdentityScopedQueries,
  type AccountView,
} from "./accountApi";

/** Wire shape of `TableMemberView`. */
export type TableMemberView = {
  member_id: string;
  name: string;
  account_id: number | null;
  player_id: string | null;
};

/** Wire shape of `TableView`. */
export type TableView = {
  table_id: string;
  name: string;
  visibility: string;
  state: string;
  closing: boolean;
  creator_account_id: number | null;
  host_account_id: number | null;
  created_at: number;
  save_name: string | null;
  invited_account_ids: number[];
  members: TableMemberView[];
};

/** Wire shape of `JoinResponse` for `/tables/{id}/join`. */
export type JoinTableResponse = {
  table_id: string;
  account_id: number;
  member_id: string;
  name: string;
  token: string;
  player_id: string | null;
  spectator: boolean;
  host: boolean;
};

/** Wire shape of `LeaveResponse` for `/tables/{id}/leave`. */
export type LeaveTableResponse = {
  left: boolean;
  table_id: string;
  host_account_id: number | null;
};

/** Wire shape of one `HubChatMessage`. */
export type HubChatMessage = {
  seq: number;
  sender: string;
  text: string;
  at: number;
};

/** Wire shape of one `OnlineEntry`. */
export type OnlineEntry = {
  account_id: number;
  nick: string;
  admin: boolean;
};

export const TABLES_KEY = ["tables"] as const;
export const LOBBY_CHAT_KEY = ["lobbyHub", "chat"] as const;
export const ONLINE_ACCOUNTS_KEY = ["lobbyHub", "online"] as const;

/** Lobby surfaces poll: there is no hub push socket, someone else's table/chat
 *  change only shows up on the next read. */
const LOBBY_REFRESH_MS = 3000;

/** Retained hub messages, mirroring `HUB_CHAT_LIMIT` in `src/api/routers/tables.py`. */
export const HUB_CHAT_LIMIT = 200;

/**
 * Merges a hub-chat page into the cached list, deduped by `seq` (a poll that raced
 * a send, or a send answer overlapping a poll, never duplicates a line). A page
 * whose seqs all run below the cached tail is a restarted backend log (seq starts
 * again from the beginning): it replaces the list instead of merging into a
 * foreign one. The result stays bounded to the backend's retained window.
 */
/** Dedupe-by-seq merge with no reset detection (for pages already verified to
 *  come from the same log as the cached tail — a probe answer below the tail is
 *  an overlap, not a restart). */
function mergeHubChatBySeq(
  current: HubChatMessage[] | undefined,
  incoming: HubChatMessage[],
): HubChatMessage[] {
  const bySeq = new Map((current ?? []).map((message) => [message.seq, message]));
  for (const message of incoming) bySeq.set(message.seq, message);
  return [...bySeq.values()].sort((a, b) => a.seq - b.seq).slice(-HUB_CHAT_LIMIT);
}

export function mergeHubChatMessages(
  current: HubChatMessage[] | undefined,
  incoming: HubChatMessage[],
): HubChatMessage[] {
  const existing = current ?? [];
  if (incoming.length === 0) return existing;
  const lastSeq = existing.length > 0 ? existing[existing.length - 1].seq : 0;
  const incomingLastSeq = incoming[incoming.length - 1].seq;
  if (existing.length > 0 && incomingLastSeq < lastSeq) {
    return incoming.slice(-HUB_CHAT_LIMIT);
  }
  return mergeHubChatBySeq(existing, incoming);
}

function tableUrl(tableId: string): string {
  return `/bot/tables/${encodeURIComponent(tableId)}`;
}

/** Tables visible to the caller: public ones plus their private invites. */
export function useTables(enabled = true) {
  return useQuery<TableView[]>({
    queryKey: TABLES_KEY,
    enabled,
    refetchInterval: enabled ? LOBBY_REFRESH_MS : false,
    queryFn: () => accountCall<TableView[]>("/bot/tables", "GET"),
  });
}

/** Create a table (any logged-in account). The creator is its host but takes no
 *  seat yet — join afterwards to sit down (`useJoinTable`). */
export function useCreateTable() {
  const queryClient = useQueryClient();
  return useMutation<
    TableView,
    FetchJsonError,
    { name?: string | null; visibility?: "public" | "private" }
  >({
    mutationFn: ({ name, visibility }) =>
      accountCall<TableView>("/bot/tables", "POST", {
        ...(name === undefined ? {} : { name }),
        ...(visibility === undefined ? {} : { visibility }),
      }),
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: TABLES_KEY }),
  });
}

/** Join a table: stores the returned seat token under that table and makes the
 *  table current (URL `?table=` included), so game requests and the socket route
 *  to it from here on; drops every table-scoped cache of the previous context.
 *  Re-joining returns the same seat/token. */
export function useJoinTable() {
  const queryClient = useQueryClient();
  return useMutation<JoinTableResponse, FetchJsonError, string>({
    mutationFn: (tableId) =>
      accountCall<JoinTableResponse>(`${tableUrl(tableId)}/join`, "POST", {}),
    onSuccess: (joined) => {
      // Logged out (`null`) or switched account while the join was in flight: the
      // answer belongs to the old identity — store nothing, switch nothing.
      // `undefined` = `/account/me` has not answered: unknown, not a mismatch.
      const account = queryClient.getQueryData<AccountView | null>(ACCOUNT_ME_KEY);
      if (account !== undefined && account?.id !== joined.account_id) return;
      // Owner first, so the token is never stored without one.
      claimTableSeatTokens(joined.account_id);
      storeSeatToken(joined.token, joined.table_id);
      setCurrentTableId(joined.table_id);
      resetIdentityScopedQueries(queryClient);
    },
  });
}

/** Forgets a table on leave/delete, or once it turns out to be gone. When it was
 *  current: switch away first (one identity notification), then drop its token and
 *  every identity-scoped cache.
 *  Otherwise only that table's token goes and the tables list is invalidated —
 *  the current table and its caches stay untouched. */
export function forgetTable(
  queryClient: ReturnType<typeof useQueryClient>,
  tableId: string,
): void {
  const wasCurrent = getCurrentTableId() === tableId.trim();
  if (wasCurrent) {
    setCurrentTableId(null);
    clearSeatToken(tableId);
    resetIdentityScopedQueries(queryClient);
  } else {
    clearSeatToken(tableId);
    void queryClient.invalidateQueries({ queryKey: TABLES_KEY });
  }
}

/** Leave a table: forgets that table's seat token (other tables keep theirs). */
export function useLeaveTable() {
  const queryClient = useQueryClient();
  return useMutation<LeaveTableResponse, FetchJsonError, string>({
    mutationFn: (tableId) => accountCall<LeaveTableResponse>(`${tableUrl(tableId)}/leave`, "POST", {}),
    onSuccess: (_data, tableId) => forgetTable(queryClient, tableId),
  });
}

/** Delete a table (creator before the start, host of a finished table, or admin). */
export function useDeleteTable() {
  const queryClient = useQueryClient();
  return useMutation<{ ok: boolean }, FetchJsonError, string>({
    mutationFn: (tableId) => accountCall<{ ok: boolean }>(tableUrl(tableId), "DELETE"),
    onSuccess: (_data, tableId) => forgetTable(queryClient, tableId),
  });
}

/** Invite an account (by id or nick — exactly one) to a table; creator/host/admin only. */
export function useInviteToTable() {
  const queryClient = useQueryClient();
  return useMutation<
    TableView,
    FetchJsonError,
    { tableId: string; accountId?: number | null; nick?: string | null }
  >({
    mutationFn: ({ tableId, accountId, nick }) =>
      accountCall<TableView>(`${tableUrl(tableId)}/invite`, "POST", {
        ...(accountId === undefined ? {} : { account_id: accountId }),
        ...(nick === undefined ? {} : { nick }),
      }),
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: TABLES_KEY }),
  });
}

function fetchHubChat(after: number): Promise<HubChatMessage[]> {
  return accountCall<{ messages: HubChatMessage[] }>(
    `/bot/lobby-hub/chat?after=${after}`,
    "GET",
  ).then((body) => body.messages);
}

/** Global lobby-hub chat (bounded history, oldest first). Each poll asks from
 *  `lastSeq - 1`, so the known tail line must come back when the log is unchanged
 *  (checked by `seq` + `at`). A restarted backend restarts its seqs at 1, so its
 *  `messages_after(lastSeq)` would answer empty forever — the missing/mismatched
 *  tail is how the probe notices, and a full read (`after=0`) then replaces the
 *  cached list (also covering a restarted log that already passed the old seq). */
export function useLobbyChat(enabled = true) {
  return useQuery<HubChatMessage[]>({
    queryKey: LOBBY_CHAT_KEY,
    enabled,
    refetchInterval: enabled ? LOBBY_REFRESH_MS : false,
    queryFn: async ({ client }) => {
      const current = client.getQueryData<HubChatMessage[]>(LOBBY_CHAT_KEY);
      if (!current || current.length === 0) {
        const rows = await fetchHubChat(0);
        return mergeHubChatMessages(client.getQueryData<HubChatMessage[]>(LOBBY_CHAT_KEY), rows);
      }
      const last = current[current.length - 1];
      const probe = await fetchHubChat(Math.max(0, last.seq - 1));
      const tail = probe.find((message) => message.seq === last.seq);
      // Re-read after the await: a line sent during this poll is already cached —
      // merging into the at-start list would make it disappear.
      const latest = client.getQueryData<HubChatMessage[]>(LOBBY_CHAT_KEY) ?? current;
      if (tail && tail.at === last.at) return mergeHubChatBySeq(latest, probe);
      const full = await fetchHubChat(0);
      // Nothing was sent meanwhile: the cached list is the old log, so the new one
      // replaces it even when it is still empty.
      const cached = client.getQueryData<HubChatMessage[]>(LOBBY_CHAT_KEY);
      return cached === current ? full : mergeHubChatMessages(cached, full);
    },
  });
}

/** Post one hub chat line; the backend answer carries the full retained history,
 *  merged (deduped by seq) into the cache rather than replacing blindly. */
export function useSendLobbyChat() {
  const queryClient = useQueryClient();
  return useMutation<HubChatMessage[], FetchJsonError, string>({
    mutationFn: async (text) =>
      (await accountCall<{ messages: HubChatMessage[] }>("/bot/lobby-hub/chat", "POST", { text }))
        .messages,
    onSuccess: (messages) =>
      queryClient.setQueryData<HubChatMessage[]>(LOBBY_CHAT_KEY, (current) =>
        mergeHubChatMessages(current, messages),
      ),
  });
}

/** Accounts seen on the hub/tables recently (the lobby "players online" list). */
export function useOnlineAccounts(enabled = true) {
  return useQuery<OnlineEntry[]>({
    queryKey: ONLINE_ACCOUNTS_KEY,
    enabled,
    refetchInterval: enabled ? LOBBY_REFRESH_MS : false,
    queryFn: async () =>
      (await accountCall<{ online: OnlineEntry[] }>("/bot/lobby-hub/online", "GET")).online,
  });
}

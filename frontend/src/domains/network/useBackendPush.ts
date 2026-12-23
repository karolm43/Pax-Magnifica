/*
 * State push (RULES.md 44.3): WebSocket `/bot/ws?token=...`.
 *
 * After every change the backend sends this client its own projection of the state. We do not
 * build UI from that message; it is a "something changed" signal, so we refetch the active
 * queries (web-data, offers, combat...), which the server projects from the seat's perspective.
 *
 * Local play uses it too: the middleware resolves local clients to LOCAL, so bot moves and
 * timed-window expiries arrive without a click. While the socket is not open,
 * `usePlayerData` polls every FALLBACK_POLL_MS (see `api/pushStatus`).
 */
import { useEffect } from "react";
import { useQueryClient, type Query } from "@tanstack/react-query";
import {
  backendSocketUrl,
  getCurrentTableId,
  getSeatToken,
  subscribeIdentityChange,
} from "@/api/actorIdentity";
import { getLastLocalRefreshAt, setPushStatus as setStatus } from "@/api/pushStatus";
import {
  isPresenceMessage,
  receivePresence,
  setPresenceSocket,
} from "@/domains/presence/presenceStore";

const DEBOUNCE_MS = 25;
const RECONNECT_MS = 2000;
// 4401 = permanent seat rejection (token rotation / kick / new lobby) and
// 4404 = unknown/closed table (src/api/tables.py): back off slowly (10-60 s)
// instead of hammering the upgrade every 2 s, but never stop — a re-issued
// token, or a table that comes back after a backend restart, must recover
// without a page reload (polling covers the gap). A table change still
// reconnects at once via the identity subscription below.
const PERMANENT_CLOSE_CODES = new Set([4401, 4404]);
const PERMANENT_BASE_MS = 10_000;
const PERMANENT_MAX_MS = 60_000;
/** Truly static catalog roots, kept across identity/table switches (shared with the
 *  account hooks' cache reset in `domains/account/accountApi.ts`). */
export const STATIC_QUERY_KEYS = new Set([
  "factions",
  "faction",
  "factionBriefing",
  "engineConfig",
  "variantData",
  "rules",
  "mapSeats",
]);

export function isDynamicGameQuery(query: Query): boolean {
  const root = query.queryKey[0];
  return typeof root !== "string" || !STATIC_QUERY_KEYS.has(root);
}

export function useBackendPush(enabled: boolean): void {
  const queryClient = useQueryClient();

  useEffect(() => {
    if (!enabled) return;
    let socket: WebSocket | null = null;
    let closed = false;
    let refreshTimer: ReturnType<typeof setTimeout> | undefined;
    let reconnectTimer: ReturnType<typeof setTimeout> | undefined;
    let permanentDelayMs = PERMANENT_BASE_MS;
    let batchStartAt = 0;
    let connectedIdentity = `${getCurrentTableId() ?? ""}\n${getSeatToken() ?? ""}`;

    const refresh = (event: MessageEvent) => {
      // Hands over the board (RULES.md 44.8) come many times a second and are not game state.
      if (isPresenceMessage(event.data)) {
        receivePresence(event.data);
        return;
      }
      // Chat (RULES.md 47.6) does not change game state: refresh only the chat log.
      if (typeof event.data === "string" && event.data.startsWith('{"type":"chat"')) {
        void queryClient.invalidateQueries({ queryKey: ["chat"] });
        return;
      }
      if (refreshTimer === undefined) {
        batchStartAt = performance.now();
      } else {
        clearTimeout(refreshTimer);
      }
      // One action sends several messages (state + map): one refresh per burst.
      refreshTimer = setTimeout(() => {
        refreshTimer = undefined;
        // Skip redundant refetch if this tab already invalidated queries for this burst.
        if (getLastLocalRefreshAt() >= batchStartAt) return;
        void queryClient.invalidateQueries({
          refetchType: "active",
          predicate: isDynamicGameQuery,
        });
      }, DEBOUNCE_MS);
    };

    const connect = () => {
      connectedIdentity = `${getCurrentTableId() ?? ""}\n${getSeatToken() ?? ""}`;
      setStatus("connecting");
      const current = new WebSocket(backendSocketUrl());
      socket = current;
      current.onopen = () => {
        permanentDelayMs = PERMANENT_BASE_MS;
        setStatus("open");
        setPresenceSocket(current);
        // Anything that changed while we were disconnected.
        void queryClient.invalidateQueries({ refetchType: "active" });
      };
      current.onmessage = refresh;
      current.onclose = (event) => {
        if (closed || socket !== current) return;
        setStatus("closed");
        setPresenceSocket(null);
        let delayMs = RECONNECT_MS;
        if (event && PERMANENT_CLOSE_CODES.has(event.code)) {
          delayMs = permanentDelayMs;
          permanentDelayMs = Math.min(permanentDelayMs * 2, PERMANENT_MAX_MS);
        }
        reconnectTimer = setTimeout(connect, delayMs);
      };
    };
    connect();

    // Table/token changed under a mounted hook (join/leave/logout/...): reconnect
    // at once with the new socket URL instead of serving the old table.
    const unsubscribe = subscribeIdentityChange(() => {
      if (closed) return;
      const identity = `${getCurrentTableId() ?? ""}\n${getSeatToken() ?? ""}`;
      if (identity === connectedIdentity) return;
      connectedIdentity = identity;
      clearTimeout(reconnectTimer);
      reconnectTimer = undefined;
      socket?.close();
      connect();
    });

    return () => {
      closed = true;
      unsubscribe();
      clearTimeout(refreshTimer);
      clearTimeout(reconnectTimer);
      setPresenceSocket(null);
      socket?.close();
      setStatus("off");
    };
  }, [enabled, queryClient]);
}

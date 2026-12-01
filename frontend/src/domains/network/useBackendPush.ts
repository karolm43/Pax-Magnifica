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
import { useQueryClient } from "@tanstack/react-query";
import { backendSocketUrl } from "@/api/actorIdentity";
import { setPushStatus as setStatus } from "@/api/pushStatus";

const DEBOUNCE_MS = 200;
const RECONNECT_MS = 2000;

export function useBackendPush(enabled: boolean): void {
  const queryClient = useQueryClient();

  useEffect(() => {
    if (!enabled) return;
    let socket: WebSocket | null = null;
    let closed = false;
    let refreshTimer: ReturnType<typeof setTimeout> | undefined;
    let reconnectTimer: ReturnType<typeof setTimeout> | undefined;

    const refresh = (event: MessageEvent) => {
      // Chat (RULES.md 47.6) does not change game state: refresh only the chat log.
      if (typeof event.data === "string" && event.data.startsWith('{"type":"chat"')) {
        void queryClient.invalidateQueries({ queryKey: ["chat"] });
        return;
      }
      clearTimeout(refreshTimer);
      // One action sends several messages (state + map): one refresh per burst.
      refreshTimer = setTimeout(() => {
        void queryClient.invalidateQueries({ refetchType: "active" });
      }, DEBOUNCE_MS);
    };

    const connect = () => {
      setStatus("connecting");
      const current = new WebSocket(backendSocketUrl());
      socket = current;
      current.onopen = () => {
        setStatus("open");
        // Anything that changed while we were disconnected.
        void queryClient.invalidateQueries({ refetchType: "active" });
      };
      current.onmessage = refresh;
      current.onclose = () => {
        if (closed) return;
        setStatus("closed");
        reconnectTimer = setTimeout(connect, RECONNECT_MS);
      };
    };
    connect();

    return () => {
      closed = true;
      clearTimeout(refreshTimer);
      clearTimeout(reconnectTimer);
      socket?.close();
      setStatus("off");
    };
  }, [enabled, queryClient]);
}

/*
 * Milty draft actions (T-0536): the lobby-room buttons only forward to these
 * calls — `POST /lobby/milty/start|ban|pick` (T-0534). Each answer is a full
 * `LobbyView`, seeded into the lobby cache so every tab re-renders from the
 * server at once (the 1 s poll keeps it fresh for the other clients; bot
 * turns already chained server-side into that same answer). A synchronous
 * in-flight lock makes a double click / StrictMode double event fire exactly
 * one request; the server refuses a duplicate anyway (422), but the UI never
 * relies on that.
 */
import { useCallback, useRef, useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { LOBBY_KEY, type LobbyView } from "@/domains/network/useLobby";
import type { MiltyPickKind } from "./miltyView";

async function postMilty(path: string, body: unknown): Promise<LobbyView> {
  const res = await fetch(`/bot${path}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!res.ok) {
    let message = `The Milty draft action failed (${res.status}).`;
    try {
      const parsed = (await res.json()) as { detail?: unknown };
      if (typeof parsed.detail === "string") message = parsed.detail;
    } catch {
      // keep the generic message
    }
    throw new Error(message);
  }
  return (await res.json()) as LobbyView;
}

export function useMiltyActions() {
  const queryClient = useQueryClient();
  const inFlight = useRef(false);
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const run = useCallback(
    async (path: string, body: unknown): Promise<boolean> => {
      if (inFlight.current) return false;
      inFlight.current = true;
      setPending(true);
      setError(null);
      try {
        const view = await postMilty(path, body);
        queryClient.setQueryData(LOBBY_KEY, view);
        void queryClient.invalidateQueries({ queryKey: LOBBY_KEY });
        return true;
      } catch (e) {
        setError(e instanceof Error ? e.message : "The Milty draft action failed.");
        return false;
      } finally {
        inFlight.current = false;
        setPending(false);
      }
    },
    [queryClient],
  );

  const startDraft = useCallback(() => run("/lobby/milty/start", {}), [run]);
  const ban = useCallback(
    (factionId: string, seat: number) => run("/lobby/milty/ban", { factionId, seat }),
    [run],
  );
  const pick = useCallback(
    (kind: MiltyPickKind, value: string | number, seat: number) =>
      run("/lobby/milty/pick", { kind, value, seat }),
    [run],
  );

  return { startDraft, ban, pick, pending, error };
}

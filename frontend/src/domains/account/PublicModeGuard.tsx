/*
 * Public-mode gate for game routes (T-0837; `/network/me` reports `public`).
 *
 * Local/LAN mode (no `public` flag) renders children exactly as before the
 * ticket and never asks for the account — no `/account/me` request, no
 * login. While `/network/me` is still in flight — or fails outright (the
 * frontend starts before the backend with `start.cmd`, and a backend
 * restart answers late) — the children render too: a local player keeps the
 * menu/boot screen exactly as before, never a guard loading wall or error
 * replacement. The gate only acts once the mode is known. In public mode
 * the backend's own rule decides who already has a game session:
 * `me.authenticated` (host, seat, lobby member or spectator) — everyone
 * else without an account is sent to `/login`, including when the account
 * check itself fails (an error must not open the gate). Only the
 * known-public account check shows a brief loading placeholder, so a public
 * visitor does not flash the menu or the game before the redirect.
 * `/login` only sends account holders to `/lobby`, so the two never loop.
 *
 * A link to a table that does not exist (dropped by the fetch wrapper before
 * the first `/network/me` answer) lands an account holder in `/lobby`. This is
 * settled once, on that first answer; later changes of table are not arrivals.
 */
import { useEffect, useRef, useState, type ReactNode } from "react";
import { Navigate, useNavigate } from "react-router-dom";
import { getCurrentTableId, tableIdFromUrl } from "@/api/actorIdentity";
import { Text } from "@/ds";
import { useNetworkMe } from "@/domains/network/useNetworkMe";
import { useAccountMe } from "./accountApi";

export function PublicModeGuard({ children }: { children: ReactNode }) {
  const meQuery = useNetworkMe();
  const me = meQuery.data;
  const isPublic = me?.public === true;
  const accountQuery = useAccountMe(isPublic);

  const navigate = useNavigate();
  const [arrivedTableId] = useState(tableIdFromUrl);
  const settled = useRef(false);
  useEffect(() => {
    if (settled.current || !me) return;
    settled.current = true;
    if (me.public && me.account && arrivedTableId && getCurrentTableId() !== arrivedTableId) {
      navigate("/lobby", { replace: true });
    }
  }, [me, arrivedTableId, navigate]);

  if (isPublic && accountQuery.isPending) {
    return <Text role="status">Loading…</Text>;
  }
  if (!isPublic) return <>{children}</>;
  const hasGameToken = me?.authenticated === true;
  if (accountQuery.isError) {
    return hasGameToken ? <>{children}</> : <Navigate to="/login" replace />;
  }
  if (accountQuery.data == null && !hasGameToken) {
    return <Navigate to="/login" replace />;
  }
  return <>{children}</>;
}

/*
 * The "Spectating" pill (T-0475): shown while watching a running game without a seat.
 *
 * Syncs `appStore.isSpectator` from `/network/me` so every gate reads the same flag, and
 * offers Leave: spectators may call `/lobby/leave` (T-0471), which frees the watch slot and
 * forgets this tab's token; navigation then returns to the lobby browser (the remembered
 * home game when this is a visit, otherwise this server's browser).
 */
import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { buttonClass } from "@/ds";
import { useLobbyActions } from "@/domains/network/useLobby";
import { homeLobbiesUrl, readHome } from "@/domains/network/lobbyNavigation";
import { useIsSpectator } from "@/domains/network/useIsSpectator";
import { useAppStore } from "@/state/appStore";

export function SpectatorPill() {
  // `useIsSpectator` also mirrors the flag into `appStore.isSpectator` for the other gates.
  const spectator = useIsSpectator();
  const setSpectator = useAppStore((s) => s.setSpectator);
  const actions = useLobbyActions();
  const navigate = useNavigate();
  const [leaving, setLeaving] = useState(false);

  if (!spectator) return null;

  const leave = async () => {
    setLeaving(true);
    const home = readHome();
    await actions.leave().catch(() => undefined);
    setSpectator(false);
    if (home) {
      window.location.assign(homeLobbiesUrl(home));
    } else {
      navigate("/?lobbies=1");
    }
  };

  return (
    <div
      role="status"
      aria-label="Spectating"
      style={{
        position: "fixed",
        top: "calc(var(--app-header-height, 48px) + 8px)",
        right: 12,
        zIndex: 60,
        display: "flex",
        alignItems: "center",
        gap: 8,
      }}
    >
      <span>Spectating</span>
      <button
        type="button"
        className={buttonClass("default", "md")}
        disabled={leaving}
        onClick={() => void leave()}
      >
        {leaving ? "Leaving…" : "Leave"}
      </button>
    </div>
  );
}

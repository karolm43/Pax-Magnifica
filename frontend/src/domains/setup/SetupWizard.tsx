// Setup wizard container: one screen now — the lobby room (T-0474).
//
// The wizard used to walk three full-screen steps (players/map, faction,
// seat colour); the room screen replaced them with one layout whose logic
// lives in the T-0473 hooks (`room/useLobbyRoom.ts`, `useLobbyChat.ts`).
// This container keeps only what is not the room's: the faction list, the
// lobby sync (`useSetupSync`), the map-seat faction defaults, and the
// submit → `GameIntro` → `/game` path — for the host after Start, and for a
// guest when the host's start lands (the same intro, then the game).

import { tableDestination, useCurrentTableId } from "@/api/actorIdentity";
import { useLobbyRole, useSetupSync } from "@/domains/network/setupSync";
import { useLobby } from "@/domains/network/useLobby";
import { NETWORK_ME_KEY, useNetworkMe } from "@/domains/network/useNetworkMe";
import { useEffect, useMemo, useState } from "react";
import { stopMenuTheme } from "@/shared/audio/music";
import { useNavigate } from "react-router-dom";
import { useQueryClient } from "@tanstack/react-query";
import { useSettingsStore } from "@/state/appStore";
import { DEFAULT_GAME_ID } from "@/config";
import { prefetchGameDocument } from "@/api/usePlayerData";
import { useContentSetVariantData } from "@/api/useContentSetVariantData";
import { withVariant } from "@/entities/lookup/variantData";
import { useFactions, useEngineConfig, type FactionInfo } from "@/api/useNewGame";
import { useSetupStore } from "./useSetupStore";
import GameIntro from "./GameIntro";
import { loadIntroPlayers, type IntroPlayer } from "./introPlayers";
import { useMapSeatInfo } from "./useMapSeatInfo";
import { LobbyRoom } from "./room/LobbyRoom";

/**
 * The game-setup screen.
 *
 * @param onExit called by the room's Leave/Close button (back to the menu /
 *   out of the lobby).
 * @param onSettings opens the shared Settings window from the room top bar.
 * @param live the wizard is on screen: only then it follows the shared lobby
 *   draft and the host's start (a guest browsing the main menu must not be
 *   pulled into the intro).
 */
export default function SetupWizard({
  onExit,
  onSettings,
  live = true,
}: {
  onExit?: () => void;
  onSettings?: () => void;
  live?: boolean;
} = {}) {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const { data: factions } = useFactions();
  const { data: engineConfig } = useEngineConfig();
  const seatPositions = engineConfig?.seats;

  const slots = useSetupStore((s) => s.slots);
  const pax = useSetupStore((s) => s.pax);

  // The faction picker shows the content set's cards before a game exists (the network lobby
  // feeds the same `pax` through the shared draft). `loading` is in the memo deps so the
  // faction objects pick up the payload the moment the query lands.
  const { loading: paxLoading } = useContentSetVariantData(pax);
  const factionList = useMemo(
    () => (factions ?? []).map((f) => withVariant("factions", f.id, f) ?? f),
    [factions, pax, paxLoading],
  );

  // Participants for the opening board; `null` = intro not shown.
  const [introPlayers, setIntroPlayers] = useState<IntroPlayer[] | null>(null);
  // The intro has its own music — the menu theme fades when it starts.
  useEffect(() => {
    if (introPlayers) stopMenuTheme();
  }, [introPlayers]);
  // Admin fast mode (quick tests) skips the intro and goes straight to the game.
  const adminFastMode = useSettingsStore((s) => s.settings.adminFastMode);
  // Network lobby (RULES.md 44.5a): the same room, shared live.
  const { data: me } = useNetworkMe();
  // Decided here once, for the live sync and the room's Start gate alike. A table is one by
  // itself, and so is an open lobby, also while `/network/me` is loading or failing.
  const tableId = useCurrentTableId();
  const { data: lobby } = useLobby();
  const networkLobby = tableId !== null || me?.network === true || lobby?.open === true;
  // Guest: the host started the game → the same opening board as the host, then the game.
  const [guestStarted, setGuestStarted] = useState(false);
  useSetupSync(networkLobby && live, () => {
    queryClient.removeQueries({ queryKey: ["playerData"] }); // same as the host's start
    void prefetchGameDocument(queryClient, DEFAULT_GAME_ID);
    setGuestStarted(true);
  });
  // `newGame` keeps the setup backdrop up while the game page loads (no board flash).
  const enterGame = () =>
    navigate(tableDestination(tableId, true), { state: { newGame: true } });
  const isGuest = useLobbyRole((r) => r.active && r.isGuest);

  const factionById = useMemo(() => {
    const map = new Map<string, FactionInfo>();
    for (const f of factionList) map.set(f.id, f);
    return map;
  }, [factionList]);

  // A seat on a home system of a ready map defaults to that home's faction; only
  // on seat/map change, not on faction choice (so a player's pick is never undone).
  // In a lobby the host does this (a guest changes only their own slot).
  const { seatFactions } = useMapSeatInfo();
  const seatKey = slots.map((s) => s.seat).join(",");
  const seatFactionsKey = seatFactions?.join(",") ?? "";
  useEffect(() => {
    if (!seatFactions || isGuest) return;
    useSetupStore.getState().applySeatFactions(seatFactions);
    // The keys describe the change; `seatFactions` is their source.
  }, [seatKey, seatFactionsKey, isGuest]);

  /** Host start landed: new game = new state (drop the cached web-data), then the intro. */
  const handleStarted = async () => {
    queryClient.removeQueries({ queryKey: ["playerData"] });
    void prefetchGameDocument(queryClient, DEFAULT_GAME_ID);
    // The start gave the host a seat, or closed the lobby of a solo game without bots (T-0932):
    // the board must not open with the lobby's answer, which is kept for a minute.
    await queryClient.invalidateQueries({ queryKey: NETWORK_ME_KEY });
    if (!adminFastMode) {
      try {
        const players = await loadIntroPlayers(factionById);
        if (players.length > 0) {
          setIntroPlayers(players);
          return;
        }
      } catch {
        /* the intro is garnish only */
      }
    }
    enterGame();
  };

  useEffect(() => {
    if (!guestStarted) return;
    if (adminFastMode) {
      enterGame();
      return;
    }
    let cancelled = false;
    loadIntroPlayers(factionById)
      .then((players) => {
        if (cancelled) return;
        if (players.length > 0) setIntroPlayers(players);
        else enterGame();
      })
      .catch(() => {
        if (!cancelled) enterGame(); // the intro is garnish only
      });
    return () => {
      cancelled = true;
    };
    // Once per game start (the factions are loaded — the guest just picked one).
  }, [guestStarted]);

  // The opening board overlays the room (portal) until the game starts.
  const intro = introPlayers && <GameIntro players={introPlayers} onFinish={enterGame} />;

  return (
    <>
      <LobbyRoom
        factions={factionList}
        factionById={factionById}
        seatPositions={seatPositions}
        networkLobby={networkLobby}
        onExit={onExit}
        onSettings={onSettings}
        onStarted={() => void handleStarted()}
      />
      {intro}
    </>
  );
}

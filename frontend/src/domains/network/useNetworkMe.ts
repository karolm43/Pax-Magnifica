/*
 * Kim jestem w grze sieciowej (RULES.md 44.2): GET /network/me.
 * Tryb lokalny zwraca `network: false` — wtedy UI działa jak dotychczas.
 */
import { useQuery } from "@tanstack/react-query";
import { useGameData } from "@/state/useGameContext";

export type NetworkMe = {
  network: boolean;
  authenticated: boolean;
  player_id: string | null;
  host: boolean;
  /** Członek lobby (dołączył imieniem), także zanim dostał miejsce. */
  member_id?: string | null;
  name?: string | null;
  /** Watching a running game without a seat (T-0471): read-only, never acts. */
  spectator?: boolean;
  /** ``True`` when logged in with an account (T-0832); says nothing about seats. */
  account?: boolean;
  /** ``True`` when the logged-in account is an admin account (T-0832). Says nothing about
   *  this table: at somebody else's an admin is an ordinary player (T-0921). */
  admin?: boolean;
  /**
   * ``True`` while the server runs in public mode (T-0831/T-0837): login is
   * required for game routes. The backend always reports it; absent in
   * hand-built fixtures means local/LAN behaviour, exactly as before.
   */
  public?: boolean;
  /** Others can find or join this server's lobby or game; a running solo game is none (T-0932). */
  lobby_open?: boolean;
};

export const NETWORK_ME_KEY = ["network", "me"] as const;

export function useNetworkMe() {
  return useQuery({
    queryKey: NETWORK_ME_KEY,
    queryFn: async (): Promise<NetworkMe> => {
      const res = await fetch("/bot/network/me");
      // Public server, this table: the link or the login behind it has ended (T-0932). An error
      // would keep the old answer, and the page would go on as if the seat were still there.
      if (res.status === 401) {
        return { network: true, authenticated: false, player_id: null, host: false, public: true };
      }
      if (!res.ok) throw new Error(`network/me: ${res.status}`);
      return (await res.json()) as NetworkMe;
    },
    staleTime: 60_000,
  });
}

/**
 * Czy ten klient jest hostem stołu (tryb lokalny = host). Dopóki /network/me się
 * ładuje: ``false`` — narzędzia God-Mode nie mignują graczom sieciowym.
 */
export function useIsHost(): boolean {
  const { data: me } = useNetworkMe();
  return !!me && (!me.network || me.host);
}

/**
 * Czy ten klient może działać jako ``playerId`` i widzieć jego dane prywatne — lustro
 * ``Identity.sees_everything`` / ``require_view`` (RULES.md 44.3): tryb lokalny albo host
 * bez miejsca widzi wszystkich, gracz sieciowy tylko siebie. Monity adresowane do innego
 * gracza (primary/secondary karty strategii) chowamy — status „Waiting for X" daje
 * ``TurnStatusChip``. Dopóki /network/me się ładuje: ``false`` (bez zapytań kończących 403).
 */
export function canActAs(me: NetworkMe | undefined, playerId: string | null | undefined): boolean {
  if (!me || !playerId) return false;
  if (!me.network || (me.host && !me.player_id)) return true;
  return me.player_id === playerId;
}

/** Hook: ``canActAs`` z bieżącym ``/network/me``. */
export function useCanActAs(): (playerId: string | null | undefined) => boolean {
  const { data: me } = useNetworkMe();
  return (playerId) => canActAs(me, playerId);
}

/**
 * ``canActAs`` for views that name the player by identity key (``playerData[].faction``,
 * e.g. exploration / invasion views) instead of ``player_id``. Decision windows of another
 * player are hidden from watchers - the "Waiting for X" status comes from ``TurnStatusChip``.
 */
export function useCanActAsFaction(): (faction: string | null | undefined) => boolean {
  const { data: me } = useNetworkMe();
  const gameData = useGameData();
  return (faction) => {
    if (!faction) return false;
    const player = gameData?.playerData?.find((p) => p.faction === faction);
    return canActAs(me, player?.discordId);
  };
}

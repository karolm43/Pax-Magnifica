import { useQuery, type QueryClient } from "@tanstack/react-query";
import { PlayerDataResponse } from "@/entities/data/types";
import { config } from "@/config";
import { gameVariantIds } from "@/entities/data/officialSources";
import { setVariantData, type VariantPayload } from "@/entities/lookup/variantData";
import { FALLBACK_POLL_MS, usePushStatus } from "./pushStatus";

/**
 * Carries the HTTP status through to the UI. A missing game and a busy bot need
 * different sentences, and a plain Error threw that distinction away.
 */
export class GameDataFetchError extends Error {
  readonly status: number;

  constructor(status: number, statusText: string) {
    super(`Failed to fetch player data: ${status} ${statusText}`);
    this.name = "GameDataFetchError";
    this.status = status;
  }
}

async function fetchPlayerData(
  gameId: string
): Promise<PlayerDataResponse> {
  const response = await fetch(`${config.api.gameDataUrl}/${gameId}/web-data`);
  if (!response.ok) {
    throw new GameDataFetchError(response.status, response.statusText);
  }
  return response.json() as Promise<PlayerDataResponse>;
}

export function usePlayerData<TData = PlayerDataResponse>(
  gameId: string,
  options?: { select?: (data: PlayerDataResponse) => TData }
) {
  const push = usePushStatus();
  return useQuery<PlayerDataResponse, Error, TData>({
    queryKey: ["playerData", gameId],
    queryFn: () => fetchPlayerData(gameId),
    // The push socket invalidates this document on every change, so a mount never needs
    // to refetch it. While the socket is not open, poll so bots and timers still show up.
    staleTime: Infinity,
    refetchInterval: push === "open" ? false : FALLBACK_POLL_MS,
    retry: false,
    select: options?.select,
  });
}

async function fetchVariantData(gameId: string): Promise<VariantPayload> {
  const response = await fetch(`${config.api.gameDataUrl}/${gameId}/variant-data`);
  if (!response.ok) {
    throw new GameDataFetchError(response.status, response.statusText);
  }
  const payload = (await response.json()) as VariantPayload;
  // Dane wariantów nakładają się w lookupach (getTechData, getRelicData…) - ustawiamy je
  // ZANIM gra się wyrenderuje (patrz `isLoading` niżej).
  setVariantData(payload);
  return payload;
}

/**
 * Moduły wariantów gry (fanowskie zestawy, erraty): teksty i talie z `/variant-data`,
 * pobierane raz na zestaw modułów (klucz = lista modułów z `cardPool.variants`).
 */
function useVariantData(gameId: string, data: PlayerDataResponse | undefined) {
  const ids = data ? gameVariantIds(data.cardPool) : [];
  const key = ids.join(",");
  const query = useQuery({
    queryKey: ["variantData", gameId, key],
    queryFn: () => fetchVariantData(gameId),
    enabled: !!data && ids.length > 0,
    staleTime: Infinity,
    retry: false,
  });
  if (data && ids.length === 0) setVariantData(null);
  return { loading: ids.length > 0 && query.isLoading };
}

/** The web-data document plus the variant payload it depends on (live via push / polling). */
export function useGameDocument(gameId: string) {
  const { data, isLoading: dataLoading, isError, error, refetch } = usePlayerData(gameId);
  const variantState = useVariantData(gameId, data);
  const isLoading = dataLoading || variantState.loading;
  return { data, isLoading, isError, error, refetch };
}

/**
 * Prefetches `web-data` (and `variant-data` when active) into the React Query cache so
 * navigating to `/game` after the intro renders the map immediately without a fetch stall.
 */
export async function prefetchGameDocument(
  queryClient: QueryClient,
  gameId: string,
): Promise<void> {
  try {
    const data = await queryClient.fetchQuery({
      queryKey: ["playerData", gameId],
      queryFn: () => fetchPlayerData(gameId),
      staleTime: Infinity,
    });
    const ids = gameVariantIds(data.cardPool);
    if (ids.length > 0) {
      await queryClient.prefetchQuery({
        queryKey: ["variantData", gameId, ids.join(",")],
        queryFn: () => fetchVariantData(gameId),
        staleTime: Infinity,
      });
    } else {
      setVariantData(null);
    }
  } catch {
    // Non-fatal: `useGameDocument` will fetch normally on `/game` mount.
  }
}

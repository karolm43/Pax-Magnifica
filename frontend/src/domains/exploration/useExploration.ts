import { useCallback } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { fetchJson } from "@/api/fetchJson";
import { useAppStore } from "@/state/appStore";

/*
 * Okno EKSPLORACJI (RULES.md 46): odczyt stanu (`GET /exploration`) i akcje. Akcje WALIDUJE
 * silnik (422 z powodem → panel komunikatów), okno tylko prowadzi.
 */
const BOT_ROOT = "/bot";

export type ExploreDeck = "cultural" | "hazardous" | "industrial";

export type ExploreCard = {
  cardId: string;
  name: string;
  deck: string;
  /** Instant / Attach / Token / Fragment (z danych karty). */
  resolution: string;
  text: string;
  flavorText: string;
};

export type ExploreOption = {
  id: string;
  label: string;
  enabled: boolean;
  /** Powód niedostępności (puste, gdy opcja jest dostępna). */
  reason: string;
  /** Dodatkowy wybór (np. pula żetonu dowodzenia); puste = opcja bez parametru. */
  params: { id: string; label: string }[];
};

export type ExploreLogItem = {
  planet: string;
  deck: string;
  card: ExploreCard;
  summary: string;
  fate: "discarded" | "attached" | "kept" | "purged";
};

export type ExplorationView = {
  active: boolean;
  /** Klucz tożsamości eksplorującego gracza. */
  player: string | null;
  position: string | null;
  /**
   * Planety czekające na eksplorację — gracz wybiera kolejność (i talię przy kilku cechach).
   * `extraDraw` = Distant Suns: można dobrać 1 dodatkową kartę (decyzja przed ujawnieniem).
   */
  queue: { planet: string; traits: ExploreDeck[]; extraDraw?: boolean }[];
  current: {
    planet: string;
    card: ExploreCard;
    options: ExploreOption[];
    /** Distant Suns: dobrane karty do wyboru (niepuste = gracz wybiera jedną). */
    candidates?: ExploreCard[];
  } | null;
  log: ExploreLogItem[];
  /** Frontier tokens waiting for the player's choice of order (a decision picked on the map). */
  frontierPending?: number;
  /** Wszystko rozstrzygnięte — zostaje zamknąć okno. */
  done: boolean;
};

/**
 * One exploration window per game: same query key from the moment `activeExploration`
 * appears until it is gone. Every snapshot inside the window keeps the last view on screen
 * while a refetch runs; a new window, another game or an undo before the window starts a
 * different key, so old cards can never appear.
 */
const episodes = new Map<string, { open: boolean; id: number }>();
let nextEpisodeId = 1;

function explorationEpisode(gameId: string, open: boolean): string {
  const current = episodes.get(gameId);
  if (!open) {
    if (current) current.open = false;
    return current ? `closed-${current.id}` : "closed";
  }
  if (current?.open) return `open-${current.id}`;
  const next = { open: true, id: nextEpisodeId++ };
  episodes.set(gameId, next);
  return `open-${next.id}`;
}

/**
 * Stan okna eksploracji; `open` = trwa eksploracja (gameState.activeExploration); `enabled`
 * wyłącza zapytanie, gdy okno jest przykryte (np. produkcją z karty).
 */
export function useExploration(gameId: string, open: boolean, enabled = open) {
  const episode = explorationEpisode(gameId, open);
  return useQuery<ExplorationView>({
    queryKey: ["exploration", gameId, episode],
    enabled,
    queryFn: async () =>
      fetchJson<ExplorationView>("/bot/exploration", "exploration"),
    staleTime: 0,
    gcTime: 0,
  });
}

async function post(path: string, body: unknown): Promise<void> {
  const response = await fetch(`${BOT_ROOT}${path}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!response.ok) {
    const raw = await response.text().catch(() => "");
    let message = raw || `Error ${response.status}`;
    try {
      const parsed = JSON.parse(raw) as { detail?: unknown };
      if (typeof parsed.detail === "string") message = parsed.detail;
    } catch {
      // nie-JSON — zostaje surowy tekst
    }
    useAppStore.getState().setNotice(message, "error");
    throw new Error(message);
  }
}

/** Akcje okna eksploracji; po sukcesie oznaczają zapytania jako nieświeże. */
export function useExplorationActions() {
  const queryClient = useQueryClient();
  const refresh = useCallback(() => {
    for (const key of [
      "exploration",
      "invasion",
      "playerData",
      "history",
      "production",
    ]) {
      void queryClient.invalidateQueries({ queryKey: [key] });
    }
  }, [queryClient]);

  const draw = useCallback(
    async (planet: string, deck?: ExploreDeck, extra = false) => {
      await post("/exploration/draw", { planet, deck: deck ?? null, extra });
      refresh();
    },
    [refresh],
  );

  const choose = useCallback(
    async (card: string) => {
      await post("/exploration/choose", { card });
      refresh();
    },
    [refresh],
  );

  const resolve = useCallback(
    async (option: string, param?: string) => {
      await post("/exploration/resolve", { option, param: param ?? null });
      refresh();
    },
    [refresh],
  );

  const finish = useCallback(async () => {
    await post("/exploration/finish", {});
    refresh();
  }, [refresh]);

  return { draw, choose, resolve, finish };
}

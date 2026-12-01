import type { ReactNode } from "react";
import type { MapReplayPlan } from "@/entities/replay/types";
import type { GameData, MapStatePreview } from "@/entities/game/types";

export type MapReplayState = MapReplayPlan & {
  active: boolean;
  key: number;
  /** Ends the running replay at once (the map shows its final state). */
  skip?: () => void;
};

export type GameContext = {
  data: GameData | undefined;
  dataState: GameDataState;
  decalOverrides: Record<string, string>;
  setDecalOverride: (faction: string, decalId: string | null) => void;
  clearDecalOverride: (faction: string) => void;
  colorOverrides: Record<string, string>;
  setColorOverride: (faction: string, colorAlias: string | null) => void;
  clearColorOverride: (faction: string) => void;
  setMapStatePreview: (preview: MapStatePreview | null) => void;
  mapReplay: MapReplayState;
};

export type GameDataState = {
  isLoading: boolean;
  isError: boolean;
  /** The failed web-data fetch, for surfaces that report why the link is down. */
  error: Error | null;
  /** Retries the web-data fetch. */
  refetch: () => void;
};

export type Props = {
  children: ReactNode;
  gameId: string;
};

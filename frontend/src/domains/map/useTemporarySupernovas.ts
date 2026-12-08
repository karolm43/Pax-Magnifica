import { useParams } from "react-router-dom";
import { DEFAULT_GAME_ID } from "@/config";
import { usePlayerData } from "@/api/usePlayerData";
import type { ActiveEffectData, PlayerDataResponse } from "@/entities/data/types";
import { PWS2_SUPERNOVA } from "@/domains/game-shell/components/KeyMoments/signatureFx";
import { useHeroFx } from "@/domains/game-shell/components/KeyMoments/heroBoardFx";
import type { SupernovaIgnition } from "./components/layers/Pws2SupernovaMarks";

/** `detail` of the effect row names its system as "system <position>" (`core/component_text.py`). */
const SYSTEM = /(?:^|,\s*)system (\S+?)(?:,|$)/;

/**
 * Systems a Prototype War Sun II treats as a supernova right now (PAX, R67.9): the active effects
 * with that key, their system read from `detail`. Sorted, so the list is stable between documents.
 */
export function temporarySupernovas(effects: ActiveEffectData[] | undefined): string[] {
  const positions = new Set<string>();
  for (const effect of effects ?? []) {
    if (effect.key !== PWS2_SUPERNOVA) continue;
    const position = SYSTEM.exec(effect.detail ?? "")?.[1];
    if (position) positions.add(position);
  }
  return [...positions].sort();
}

const select = (data: PlayerDataResponse) => temporarySupernovas(data.gameState?.activeEffects);

/**
 * The running PWS II supernova signature on `position` (its run id and clock), else `null`: the
 * tile draws the ignition itself, under its units (T-0213).
 */
export function useSupernovaIgnition(position: string): SupernovaIgnition | null {
  const id = useHeroFx((s) =>
    s.run?.heroId === PWS2_SUPERNOVA && s.run.areas?.some((a) => a.position === position)
      ? s.run.id
      : null,
  );
  const ms = useHeroFx((s) => s.run?.recipe.ms ?? 0);
  return id === null ? null : { id, ms };
}

/**
 * True while `position` is a temporary supernova and its signature is not still waiting to play
 * (the map then shows the lasting supernova look instead of the generic anomaly image).
 */
export function useTemporarySupernova(position: string): boolean {
  const params = useParams<{ mapid: string }>();
  const { data } = usePlayerData(params.mapid ?? DEFAULT_GAME_ID, { select });
  const held = useHeroFx((s) => position in s.heldSupernovas);
  return !held && (data?.includes(position) ?? false);
}

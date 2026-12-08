import { IconMapPin } from "@tabler/icons-react";
import type { OfferView } from "@/api/useOffers";
import { getTileById } from "@/entities/lookup/systems";
import { useMapTargets } from "@/domains/strategy/mapPick";
import { useGameData } from "@/state/useGameContext";
import styles from "./HyperlaneConsent.module.css";

/**
 * Absol Hyperlane Development Program: the standing consent a player gives at the law's
 * resolution ("Players may allow other players' ships to move through their ships in those
 * systems"). The offer travels through the ordinary decision column; this hint adds what the
 * generic card cannot say: which systems it concerns, and a map highlight for them.
 */
export const HYPERLANE_LAW = "agendas:absol_hyperlane";

/** The consent offer of the law (the research offer shares the source but has no systems). */
export function isHyperlaneConsent(
  offer: Pick<OfferView, "source" | "systems">,
): boolean {
  return offer.source === HYPERLANE_LAW && (offer.systems?.length ?? 0) > 0;
}

/** `"103 · Quann"` (the position first, so it matches what the map and the log say). */
export function systemLabel(
  tiles: Record<string, { systemId: string }> | undefined,
  position: string,
): string {
  const tile = tiles?.[position];
  const name = tile ? getTileById(tile.systemId)?.name : undefined;
  return name ? `${position} · ${name}` : position;
}

/**
 * Systems of the consent, listed in the offer and glowing on the map while the prompt is open.
 * The map highlight is the usual pick-target layer (``useMapTargets``); the answer itself is
 * Accept/Decline, so a click on a glowing system changes nothing.
 */
export function HyperlaneConsentHint({ systems }: { systems: string[] }) {
  const gameData = useGameData();
  useMapTargets({ systems }, () => {}, { hue: "#38bdf8" });
  const places = systems.map((position) => systemLabel(gameData?.tiles, position));
  return (
    <p className={styles.hint} data-testid="hyperlane-consent">
      <IconMapPin size={14} aria-hidden="true" />
      <span>
        Other players&apos; ships may pass through your ships in{" "}
        <b>{places.join(", ")}</b> while you allow it.
      </span>
    </p>
  );
}

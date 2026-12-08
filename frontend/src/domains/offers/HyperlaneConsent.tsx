import { IconMapPin } from "@tabler/icons-react";
import type { OfferView } from "@/api/useOffers";
import { getTileById } from "@/entities/lookup/systems";
import { useMapTargets } from "@/domains/strategy/mapPick";
import { PaxSeal } from "@/shared/ui/PaxCardMark";
import { useGameData } from "@/state/useGameContext";
import styles from "./HyperlaneConsent.module.css";

/**
 * Absol Hyperlane Development Program: the standing consent a player gives at the law's
 * resolution ("Players may allow other players' ships to move through their ships in those
 * systems"). The offer travels through the ordinary decision column; this hint adds what the
 * generic card cannot say: which systems it concerns, and a map highlight for them.
 *
 * Look (T-0220): one plain sentence of what is allowed, the systems as quiet chips (position in
 * the data face, then the tile name), and one muted line of the ruling (docs/rules_pax/C_agendas.md
 * "Hyperlane Development Program": the route opens only when every other player with ships
 * there allows it). The PAX seal sits on the frame's title (`HyperlaneConsentSeal`). Static: the
 * map highlight is a still outline with a single slow settle, never a pulse (docs/ANIMATIONS.md
 * tone rule).
 */
export const HYPERLANE_LAW = "agendas:absol_hyperlane";

/** Hue of the map highlight: a cool lane blue, distinct from player colours and the accent. */
export const HYPERLANE_HUE = "#38bdf8";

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

/** The PAX seal in front of the law's title (the only PAX marker on this prompt). */
export function HyperlaneConsentSeal() {
  return <PaxSeal label="PAX law" className={styles.seal} />;
}

/**
 * Systems of the consent, listed in the offer and glowing on the map while the prompt is open.
 * The map highlight is the usual pick-target layer (``useMapTargets``) in its still form; the
 * answer itself is Accept/Decline, so a click on a highlighted system changes nothing.
 */
export function HyperlaneConsentHint({ systems }: { systems: string[] }) {
  const gameData = useGameData();
  useMapTargets({ systems }, () => {}, { hue: HYPERLANE_HUE, still: true });
  const tiles = gameData?.tiles;
  return (
    <div
      className={styles.hint}
      role="group"
      aria-label="Hyperlane consent"
      data-testid="hyperlane-consent"
    >
      <p className={styles.line}>
        Other players&apos; ships may pass through your ships in these systems while you allow
        it.
      </p>
      <ul className={styles.chips} aria-label="Systems on the map">
        {systems.map((position, index) => {
          const label = systemLabel(tiles, position);
          const name = label === position ? null : label.slice(position.length + 3);
          return (
            <li key={position} className={styles.chip}>
              <IconMapPin size={13} aria-hidden="true" className={styles.pin} />
              <span className={styles.pos}>{position}</span>
              {name && (
                <span className={styles.name}>
                  <span className={styles.sep}> · </span>
                  {name}
                </span>
              )}
              {/* The hidden separators keep the list one readable phrase ("103 · Quann, 104"). */}
              {index < systems.length - 1 && <span className={styles.sep}>, </span>}
            </li>
          );
        })}
      </ul>
      <p className={styles.rule}>
        A route opens only when every other player with ships there allows it.
      </p>
    </div>
  );
}

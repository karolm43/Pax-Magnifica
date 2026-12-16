import { useParams } from "react-router-dom";
import { IconRocket } from "@tabler/icons-react";
import { DEFAULT_GAME_ID } from "@/config";
import { useGameState } from "@/api/useGameState";
import {
  useCanActAsFaction,
  useNetworkMe,
} from "@/domains/network/useNetworkMe";
import { useIsSpectator } from "@/domains/network/useIsSpectator";
import { useDeskPlayer } from "@/domains/game-shell/components/TurnControls/useDeskPlayer";
import hud from "@/shared/ui/hudChrome.module.css";
import { InvasionPanelBody } from "./InvasionPanelBody";
import { invasionInvolved, useSpeakerKey } from "./invasionUi";
import { useInvasion } from "./useInvasion";
import styles from "./InvasionPanelBody.module.css";

/**
 * Defender-side mount of the invasion body (T-0640): in a networked tactical invasion the
 * action panel renders only for the turn player's client, so the invaded players (planet
 * owners / force owners / Space Cannon shooters / bombarded defenders / the Speaker deciding
 * for neutral units) get the same `InvasionPanelBody` at the same anchor. The body gates the
 * attacker-only controls by seat; this mount only decides who sees the window at all.
 * Spectators and bystanders see nothing.
 */
export function InvasionDefenderPanel() {
  const params = useParams<{ mapid: string }>();
  const gameId = params.mapid ?? DEFAULT_GAME_ID;
  const { data: gameState } = useGameState(gameId);
  const { data: me } = useNetworkMe();
  const spectator = useIsSpectator();
  const desk = useDeskPlayer();
  const canActAsFaction = useCanActAsFaction();
  const speaker = useSpeakerKey();
  const active = gameState?.activeInvasion != null;
  const { data: view } = useInvasion(active);
  const turnColor = gameState?.activeTurnPlayer ?? gameState?.activePlayer ?? null;
  const isTurnPlayer = !!desk && !!turnColor && desk.color === turnColor;
  const show =
    !!me?.network &&
    !spectator &&
    gameState?.tacticalStep === "INVASION" &&
    active &&
    !!view?.active &&
    !isTurnPlayer &&
    invasionInvolved(view, speaker, canActAsFaction);

  if (!show) return null;
  return (
    <aside
      className={`${hud.plate} ${styles.defenderWindow}`}
      aria-label="Invasion"
      data-tactical-defender=""
      data-chrome=""
    >
      <header className={`${hud.plateHead} ${styles.defenderHead}`}>
        <IconRocket size={15} aria-hidden="true" />
        <span className={hud.plateTitle} role="heading" aria-level={2}>
          Invasion
        </span>
      </header>
      <div className={styles.defenderBody}>
        <InvasionPanelBody />
      </div>
    </aside>
  );
}

export default InvasionDefenderPanel;

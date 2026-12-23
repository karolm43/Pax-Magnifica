import { useEffect, useRef, useState, type CSSProperties } from "react";
import { createPortal } from "react-dom";
import { useParams } from "react-router-dom";
import { useQueryClient } from "@tanstack/react-query";
import { IconMinimize, IconRocket } from "@tabler/icons-react";
import { DEFAULT_GAME_ID } from "@/config";
import { useGameState } from "@/api/useGameState";
import { useGameData } from "@/state/useGameContext";
import { getTileById } from "@/entities/lookup/systems";
import { FullscreenWindow, SceneHeading, buttonClass } from "@/ds";
import { KEEPS_HAND } from "@/hooks/useDecisionZone";
import { CircularFactionIcon } from "@/shared/ui/CircularFactionIcon";
import { useHeroFx } from "@/domains/game-shell/components/KeyMoments/heroBoardFx";
import { useDeskPlayer } from "@/domains/game-shell/components/TurnControls/useDeskPlayer";
import { invasionStepLabel } from "@/domains/game-shell/components/TacticalActionWindow/tacticalSteps";
import { useCanActAsFaction } from "@/domains/network/useNetworkMe";
import { InvasionPanelBody } from "./InvasionPanelBody";
import {
  invasionInvolved,
  usePlayerLook,
  useSpeakerKey,
} from "./invasionUi";
import {
  isSimpleTacticalInvasion,
  useInvasion,
  useInvasionActions,
  type InvasionView,
} from "./useInvasion";
import styles from "./InvasionOverlay.module.css";

/* One background for every ground sub-step (bombardment, landing, Space Cannon Defense,
   ground combat, establish control); the battle has its own window. */
const INVASION_BG = "/static/extra/invasion_bombard.jpg";

/**
 * The fullscreen invasion scene (RULES.md 40, T-0665): hosts the one `InvasionPanelBody`
 * used by both tactical and component invasions. The body owns the per-phase controls and
 * the planet cards (including picking the landing target inside the scene).
 */
function InvasionScene({ view }: { view: InvasionView }) {
  const gameData = useGameData();
  const look = usePlayerLook();
  const [hidden, setHidden] = useState(false);
  const attacker = view.attacker ? look(view.attacker) : null;
  const tile = view.position ? gameData?.tiles?.[view.position] : undefined;
  const systemName = tile
    ? (getTileById(tile.systemId)?.name ?? view.position)
    : view.position;

  if (hidden) {
    return createPortal(
      <button
        type="button"
        className={buttonClass("primary", "lg", styles.returnPill)}
        onClick={() => setHidden(false)}
      >
        <IconRocket size={16} aria-hidden="true" />
        Invasion in progress - return
      </button>,
      document.body,
    );
  }

  return (
    <FullscreenWindow
      className={styles.overlay}
      // The hand stays visible and usable like in the battle scene (user decision
      // 2026-12-09, T-0662): action cards reacting to the invasion stay under the hand.
      data-fullscreen-overlay=""
      data-invasion-scene=""
      {...KEEPS_HAND}
      label={`Invasion of ${systemName ?? ""}`}
      style={{ "--att-rgb": attacker?.rgb ?? "148 163 184" } as CSSProperties}
    >
      <div
        className={styles.backdrop}
        style={{ backgroundImage: `url("${INVASION_BG}")` }}
        aria-hidden="true"
      />
      <SceneHeading
        icon={<IconRocket size={18} aria-hidden="true" />}
        title="Invasion"
        subtitle={[invasionStepLabel(view.phase), view.position, systemName].filter(Boolean).join(" · ")}
        who={
          view.attacker ? (
            <>
              <CircularFactionIcon faction={view.attacker} size={22} />
              {attacker?.name}
            </>
          ) : undefined
        }
        whoTitle="Active player"
      >
        <button
          type="button"
          className={buttonClass("default", "sm")}
          onClick={() => setHidden(true)}
          title="Hide the invasion and look at the map"
        >
          <IconMinimize size={14} aria-hidden="true" /> Hide
        </button>
      </SceneHeading>
      <div className={styles.planets}>
        <InvasionPanelBody />
      </div>
    </FullscreenWindow>
  );
}

/**
 * Invasion scene (RULES.md 40) for tactical invasions and component invasions
 * (Quantum Dissemination, Lazax Gate Folding PAX). One body drives both; involved seats
 * (attacker, planet/force owners, Space Cannon shooters, bombarded defenders, the Speaker
 * for neutral units) see the scene, spectators and bystanders nothing. Ground combat opens
 * the battle window above it and returns to the scene when it closes.
 */
export function InvasionOverlay() {
  const params = useParams<{ mapid: string }>();
  const gameId = params.mapid ?? DEFAULT_GAME_ID;
  const { data: gameState } = useGameState(gameId);
  const queryClient = useQueryClient();
  const active = gameState?.activeInvasion != null;
  const { data: live } = useInvasion(active);

  // Every game-state change (battle closed, another player's move…) refreshes the scene's view.
  // Guard by the state object so a React StrictMode double effect invalidates only once.
  const lastState = useRef<unknown>(null);
  useEffect(() => {
    if (!active || lastState.current === gameState) return;
    lastState.current = gameState;
    void queryClient.invalidateQueries({ queryKey: ["invasion"] });
  }, [gameState, active, queryClient]);

  // The hero scene and its board effect (Quantum Dissemination) go before the invasion window.
  const stageBusy = useHeroFx((s) => s.stageBusy);
  const actions = useInvasionActions();
  const desk = useDeskPlayer();
  // A component invasion without opposing ground forces (no combat, Space Cannon Defense or
  // bombardment) has nothing to ask the attacker: skip it on its own (Commit -> Establish -> end).
  // When the step fails (e.g. exploring a captured planet), the window stays and shows the reason.
  const trivial =
    !!live?.active &&
    !!live.source &&
    !live.inCombat &&
    live.combatPlanets.length === 0 &&
    Object.keys(live.optionalCombats ?? {}).length === 0 &&
    live.defense.length === 0 &&
    live.bombard.pending.length === 0 &&
    (live.phase === "COMMIT" || live.phase === "ESTABLISH");
  const [skipFailed, setSkipFailed] = useState<string | null>(null);
  const skipKey = `${live?.position}|${live?.phase}`;
  const mine = !!desk && !!live?.attacker && desk.faction === live.attacker;
  // Network game: only the attacker and the invaded players see the scene, not bystanders.
  const canActAsFaction = useCanActAsFaction();
  const speaker = useSpeakerKey();
  const involved = invasionInvolved(live, speaker, canActAsFaction);
  const skipSent = useRef<string | null>(null);
  useEffect(() => {
    if (!trivial || stageBusy || !mine || skipFailed === skipKey) return;
    if (skipSent.current === skipKey) return; // one call per step
    skipSent.current = skipKey;
    actions.next().catch(() => setSkipFailed(skipKey));
  }, [trivial, stageBusy, mine, skipKey, skipFailed]);

  if (!active || !live?.active || stageBusy || !involved) return null;
  if (trivial && skipFailed !== skipKey && mine) return null;
  // A simple tactical invasion (RULES.md 40, T-0857): nobody defends, so the landing
  // happens in the action panel and no fullscreen scene opens.
  if (isSimpleTacticalInvasion(gameState?.activeInvasion, live)) return null;
  return <InvasionScene key={live.position ?? "invasion"} view={live} />;
}

export default InvasionOverlay;

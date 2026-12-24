import { useEffect, useId, useRef, useState } from "react";
import { useParams } from "react-router-dom";
import {
  IconArrowBackUp,
  IconArrowRight,
  IconMinimize,
  IconRocket,
  IconSwords,
  IconTarget,
} from "@tabler/icons-react";
import { DEFAULT_GAME_ID } from "@/config";
import { useGameState } from "@/api/useGameState";
import { useBoardEditor, useMoveRange } from "@/api/useBoardEditor";
import { useAppStore } from "@/state/appStore";
import { useGameData } from "@/state/useGameContext";
import { getPlanetData } from "@/entities/lookup/planets";
import { getTileById } from "@/entities/lookup/systems";
import { CircularFactionIcon } from "@/shared/ui/CircularFactionIcon";
import {
  isSimpleTacticalInvasion,
  useInvasion,
  useInvasionActions,
} from "@/domains/invasion/useInvasion";
import { InvasionPanelBody } from "@/domains/invasion/InvasionPanelBody";
import { TacticalProductionStep } from "@/domains/production/ProductionPanelBody";
import { useFlightPlan } from "@/domains/movement/useFlightPlan";
import { MovementStepPanel } from "../MovementStepPanel";
import { SpaceCannonStepPanel } from "../SpaceCannonStepPanel";
import {
  autoContinue,
  lockReason,
  primaryAction,
  stepPrompt,
  type StepContext,
} from "./tacticalSteps";
import { useAutoContinue, useOwnActiveTurn } from "./useAutoContinue";
import { HelpPopover } from "@/domains/tutorial/HelpPopover";
import { tutorialTarget } from "@/domains/tutorial/targets";
import { buttonClass } from "@/ds";
import { StepScroll } from "./StepScroll";
import styles from "./TacticalActionWindow.module.css";

/* Ships (asyncId) - who has a fleet in the system (space combat, RULES.md 39 W2). */
const SHIP_ASYNC_IDS = new Set(["ff", "dd", "ca", "cv", "dn", "fs", "ws"]);

/** Planets of the active system: name, resources / influence and the controller's icon. */
function PlanetSummary({ position }: { position: string }) {
  const gameData = useGameData();
  const tile = gameData?.tiles?.[position];
  const planets = Object.entries(tile?.planets ?? {});
  if (planets.length === 0) return null;
  return (
    <ul className={styles.planets} aria-label="Planets in the system">
      {planets.map(([id, planet]) => {
        const data = getPlanetData(id);
        const resources = planet.resources ?? data?.resources;
        const influence = planet.influence ?? data?.influence;
        return (
          <li key={id} className={styles.planet}>
            {planet.controlledBy && (
              <CircularFactionIcon faction={planet.controlledBy} size={14} />
            )}
            <b>{data?.name ?? id}</b>
            {resources != null && influence != null && (
              <small>
                {resources}/{influence}
              </small>
            )}
          </li>
        );
      })}
    </ul>
  );
}

/**
 * Guided tactical action (RULES.md 19, 19.1): the active system with its planets, a one-line
 * prompt for the current step, the step's own controls, and a sticky footer with ONE
 * context-aware primary action (Fly the flight plan, Next step, Return to battle, Finish
 * action), Undo and Minimize on the left and the rule lock - phrased as what to do - right
 * above it. The top-bar trail shows the step progress; this panel shows only the current step.
 * The battle and invasion scenes open by themselves while a combat or invasion runs (the
 * panel stays hidden then); so does the production scene, which `docked` (desktop) leaves to
 * `ProductionOverlay` (T-0877) - on the phone it is a body rendered inside this panel (T-0641).
 *
 * Without an active system it shows the "Activate system" starter (Action phase panel).
 */
export function TacticalActionPanel({
  activeSystem,
  tacticalStep,
  systemLabel,
  activePlayerColor,
  onMinimize,
  docked = false,
}: {
  activeSystem: string | null;
  tacticalStep: string | null;
  systemLabel: string | null;
  activePlayerColor: string | null;
  onMinimize?: () => void;
  docked?: boolean;
}) {
  const endLockId = useId();
  const { tacticalNextStep, endTactical, battleStart, undoMove } = useBoardEditor();
  const invasionActions = useInvasionActions();
  const activateMode = useAppStore((s) => s.activateMode);
  const toggleActivateMode = useAppStore((s) => s.toggleActivateMode);
  const setBattleHidden = useAppStore((s) => s.setBattleHidden);
  const params = useParams<{ mapid: string }>();
  const { data: gameState } = useGameState(params.mapid ?? DEFAULT_GAME_ID);
  // A simple tactical invasion lands here in the panel instead of the fullscreen scene
  // (RULES.md 40, T-0857); the backend `simple` flag already excludes component invasions.
  const { data: liveInvasion } = useInvasion(gameState?.activeInvasion != null);
  const simpleInvasion = isSimpleTacticalInvasion(
    gameState?.activeInvasion,
    liveInvasion,
  );
  // Latch "this invasion was simple" while it is active: once it closes the view is
  // gone, but the resolved step must still auto-continue to production (T-0857 Attempt 2).
  // A known non-simple invasion (or leaving the INVASION step) clears the latch.
  const [wasSimpleInvasion, setWasSimpleInvasion] = useState(false);
  useEffect(() => {
    if (simpleInvasion) {
      setWasSimpleInvasion(true);
    } else if (
      (gameState?.activeInvasion != null && liveInvasion != null) ||
      tacticalStep !== "INVASION"
    ) {
      setWasSimpleInvasion(false);
    }
  }, [simpleInvasion, liveInvasion, gameState?.activeInvasion, tacticalStep]);
  const gameData = useGameData();
  const flight = useFlightPlan();
  const [busy, setBusy] = useState(false);
  const busyRef = useRef(false);
  // Movement reachability: same query (and same toggles) as MovementStepPanel so both share
  // one cache entry; no ship can reach the system only when the fresh range is loaded, answers
  // for this system (after an undone activation it answers for none) and is empty.
  const player = gameData?.playerData?.find((p) => p.color === activePlayerColor);
  const faction = player?.faction ?? null;
  const gravityDrive = useAppStore((s) => s.gravityDrive);
  const tempesta = useAppStore((s) => s.tempesta);
  const imperator = useAppStore((s) => s.imperator);
  const gravityDriveReady =
    (player?.techs ?? []).includes("gd") && gameState?.gravityDriveUsed !== true;
  const tempestaReady =
    gameState?.extraMoveBoostActive === true && gameState?.tempestaUsed !== true;
  const imperatorReady =
    gameState?.imperatorBoostActive === true && gameState?.imperatorUsed !== true;
  const { data: moveRange, isFetching: rangeFetching } = useMoveRange(
    faction,
    activeSystem !== null && tacticalStep === "MOVEMENT",
    gravityDrive && gravityDriveReady,
    tempesta && tempestaReady,
    imperator && imperatorReady,
  );

  const run = async (fn: () => Promise<void>): Promise<boolean> => {
    if (busyRef.current) return false;
    busyRef.current = true;
    setBusy(true);
    try {
      await fn();
      return true;
    } catch {
      // The reason (422) is shown by the notice panel.
      return false;
    } finally {
      busyRef.current = false;
      setBusy(false);
    }
  };

  // The battle window opens with its step (RULES.md 19.1): once per step entry, so "Hide" sticks.
  const opened = useRef<string | null>(null);
  const inCombat = gameState?.activeCombat != null;
  useEffect(() => {
    const key = `${activeSystem}:${tacticalStep}:${inCombat}`;
    if (!activeSystem || opened.current === key) return;
    opened.current = key;
    if (inCombat) setBattleHidden(false);
  }, [activeSystem, tacticalStep, inCombat, setBattleHidden]);

  const activeTile = activeSystem ? gameData?.tiles?.[activeSystem] : undefined;
  const combatOwed =
    Object.values(activeTile?.unitsByFaction ?? {}).filter((entities) =>
      entities.some(
        (e) => e.entityType === "unit" && e.count > 0 && SHIP_ASYNC_IDS.has(e.entityId),
      ),
    ).length >= 2;
  const systemName = activeTile ? getTileById(activeTile.systemId)?.name : undefined;
  const activePlayerData = activePlayerColor
    ? gameData?.playerData?.find((p) => p.color === activePlayerColor)
    : undefined;
  const ownOffer = (gameState?.pendingOffers ?? []).some(
    (offer) => offer.playerId === activePlayerData?.discordId,
  );
  const noShipsCanReach =
    tacticalStep === "MOVEMENT" &&
    !rangeFetching &&
    moveRange !== undefined &&
    moveRange.active === activeSystem &&
    Object.keys(moveRange.sources ?? {}).length === 0;
  const ctx: StepContext = {
    system: systemName ?? activeSystem ?? "",
    moved: gameState?.tacticalMoved === true,
    stagedShips: flight.ships,
    stagedCargo: flight.cargo,
    stagedSystems: flight.systems,
    flightBlocker: flight.blocker,
    windowType: gameState?.pendingWindow?.windowType ?? null,
    inCombat,
    combatOwed,
    invasionOpen:
      tacticalStep === "INVASION" &&
      gameState?.activeInvasion != null &&
      gameState.activeInvasion.phase !== "ESTABLISH",
    invasionEstablish:
      tacticalStep === "INVASION" && gameState?.activeInvasion?.phase === "ESTABLISH",
    invasionResolved: gameState?.invasionResolved === true,
    invasionSimple: simpleInvasion || wasSimpleInvasion,
    invasionPossible: gameState?.invasionPossible === true,
    reactionPause: gameState?.reactionPause != null,
    heldPlay: gameState?.heldPlay != null,
    ownOffer,
    noShipsCanReach,
    skippingEndsAction: gameState?.skippingMovementEndsAction === true,
  };
  const auto = autoContinue(tacticalStep, ctx);
  const autoStatus = useAutoContinue({
    enabled: auto,
    stepKey: activeSystem && tacticalStep ? `${activeSystem}:${tacticalStep}` : null,
    activePlayerColor,
    onNext: async () => {
      const ok = await run(async () => {
        await tacticalNextStep();
        flight.discard();
      });
      if (!ok) throw new Error("Tactical next step failed");
    },
  });
  const ownTurn = useOwnActiveTurn(activePlayerColor);
  const showPrimary = !auto || autoStatus === "failed";

  // A fullscreen scene (invasion or battle) owns the screen: the action panel stays out of
  // the way completely and resumes when the scene ends. A simple tactical invasion has no
  // scene (T-0857), so the panel stays and hosts the landing body below.
  if (
    (gameState?.activeInvasion != null && !simpleInvasion) ||
    gameState?.activeCombat != null
  )
    return null;

  if (!activeSystem) {
    return (
      <button
        type="button"
        className={buttonClass(activateMode ? "filled" : "primary", "lg", styles.bigAction)}
        {...tutorialTarget("tactical-action")}
        onClick={toggleActivateMode}
        title="Click, then pick a system on the map to activate it"
      >
        <IconTarget size={16} aria-hidden="true" />
        <span>{activateMode ? "Pick a system on the map…" : "Activate system"}</span>
      </button>
    );
  }

  const primary = primaryAction(tacticalStep, ctx);
  // While the invasion body owns the step it carries its own confirm ("Land N units" /
  // "Finish invasion"); the footer "Next step" must not compete with it. "Return to battle"
  // stays available in ground combat.
  const invasionOwns = tacticalStep === "INVASION" && gameState?.activeInvasion != null;
  // The backend may hold opening the invasion while a window / pause blocks step entry
  // (`src/core/tactical.py:494-497`): tacticalStep is INVASION, invasion is still null and
  // `invasionPossible` comes from the core empty-step rule (web_game.py). The active player
  // starts it by hand (never automatically); an empty step or another seat keeps Next / note.
  const canStartInvasion =
    ownTurn &&
    tacticalStep === "INVASION" &&
    gameState?.activeInvasion == null &&
    gameState?.invasionPossible === true &&
    gameState?.invasionResolved !== true;
  const invasionNote =
    tacticalStep === "INVASION" &&
    gameState?.activeInvasion == null &&
    (gameState?.invasionResolved === true || gameState?.invasionPossible !== true);
  // The production body owns the PRODUCTION step: its one finish control produces and ends the
  // action, so the footer has no second "Finish action" or "End action now" (T-0641). Also while
  // TacticalProductionStep waits on another player's grant there is no legal footer action:
  // `_check_can_leave` refuses to leave the action while a foreign production grant is open
  // (`src/core/tactical.py:296`, called by `end_action` at :366 and `next_step` at :388).
  const productionOwns = tacticalStep === "PRODUCTION";
  const hidePrimary =
    ((invasionOwns || canStartInvasion) && primary.kind === "next") || productionOwns;
  // The start waits while the same block that kept the backend from auto-opening stands.
  const actionLock = lockReason(ctx, null);
  // Ending the action early: legal unless something is unresolved (backend: tactical.end_action).
  const endLock =
    actionLock ??
    (combatOwed && ["MOVEMENT", "SPACE_CANNON", "SPACE_COMBAT"].includes(tacticalStep ?? "")
      ? "Space combat is mandatory - resolve it first."
      : null);
  const callout = primary.disabled ?? null;

  const onPrimary = () => {
    switch (primary.kind) {
      case "fly":
        return void run(flight.fly);
      case "battle":
        return setBattleHidden(false);
      case "startCombat":
        return void run(async () => {
          setBattleHidden(false);
          await battleStart(null);
        });
      default:
        return void run(async () => {
          await tacticalNextStep();
          flight.discard();
        });
    }
  };

  return (
    <div className={styles.panel} {...tutorialTarget("tactical-action")}>
      <StepScroll cue={tacticalStep !== "PRODUCTION" && tacticalStep !== "INVASION"}>
      <header className={styles.head} aria-label={systemLabel ?? activeSystem}>
        <div className={styles.system}>
          <HelpPopover help="tacticalAction" />
        </div>
        <PlanetSummary position={activeSystem} />
      </header>

      <p className={styles.prompt} role="status">
        {stepPrompt(tacticalStep, ctx)}
      </p>

      <div className={styles.body}>
        {tacticalStep === "MOVEMENT" && (
          <MovementStepPanel activeSystem={activeSystem} activePlayerColor={activePlayerColor} />
        )}
        {tacticalStep === "SPACE_CANNON" && <SpaceCannonStepPanel />}
        {canStartInvasion && (
          <div>
            <button
              type="button"
              className={buttonClass("primary", "lg")}
              disabled={busy || actionLock !== null}
              title={actionLock ?? undefined}
              onClick={() => void run(invasionActions.begin)}
            >
              <IconRocket size={14} aria-hidden="true" /> Start invasion
            </button>
            <span className={styles.prompt}>
              Land ground forces from orbit. Bombardment, Space Cannon and ground
              combat open only when someone defends.
            </span>
          </div>
        )}
        {simpleInvasion && tacticalStep === "INVASION" && <InvasionPanelBody />}
        {invasionNote && (
          <span className={styles.prompt} role="status">
            {gameState?.invasionResolved === true && ctx.invasionSimple
              ? "Invasion resolved."
              : "Invasion resolved for this action - go on to the next step."}
          </span>
        )}
        {tacticalStep === "PRODUCTION" && <TacticalProductionStep inScene={docked} />}
      </div>

      </StepScroll>

      <footer className={styles.foot} data-tactical-foot>
        {/* The landing's own button says it: land, or land nothing. */}
        {callout && !(docked && simpleInvasion) && (
          <p className={styles.lock} role="status">
            {callout}
          </p>
        )}
        <div className={styles.footRow}>
            {tacticalStep === "MOVEMENT" && (
              <button
                type="button"
                className={buttonClass("default", "xs")}
                {...tutorialTarget("tactical-undo")}
                disabled={busy}
                onClick={() =>
                  void run(async () => {
                    // Only once the server agreed: a refused undo keeps the plan.
                    await undoMove();
                    flight.discard();
                  })
                }
                title={
                  ctx.moved
                    ? "Undo the whole flight plan that just flew"
                    : "Nothing moved yet - take the command token back and cancel the activation"
                }
              >
                <IconArrowBackUp size={14} aria-hidden="true" />
                {ctx.moved ? "Undo movement" : "Undo activation"}
              </button>
            )}
            {onMinimize && (
              <button
                type="button"
                className={buttonClass("default", "xs")}
                onClick={onMinimize}
                title="Minimize to look at the map"
              >
                <IconMinimize size={14} aria-hidden="true" /> Map
              </button>
            )}
          {!productionOwns && (
            // The reason stands on the wrapper span: a disabled button takes no hover title of
            // its own, so without it the lock is unreadable (in the docked quick landing the
            // callout line above is suppressed and this was the only place left). The hidden
            // twin span gives the same words to a screen reader via aria-describedby.
            <span className={styles.endActionWrap} title={endLock ?? "End the tactical action now (skip the remaining steps)"}>
              <button
                type="button"
                className={buttonClass("subtle", "xs", styles.endAction)}
                disabled={busy || endLock !== null}
                aria-describedby={endLock !== null ? endLockId : undefined}
                onClick={() =>
                  void run(async () => {
                    await endTactical();
                    flight.discard();
                  })
                }
              >
                End action now
              </button>
              {endLock !== null && (
                <span id={endLockId} hidden>
                  {endLock}
                </span>
              )}
            </span>
          )}
        </div>
        {showPrimary && !hidePrimary && (
          <button
            // Its own element per action: a press begun on "Fly" can never end as "next step".
            key={primary.kind}
            type="button"
            className={buttonClass(primary.emphasis === "secondary" ? "default" : "primary", "lg", styles.next)}
            {...tutorialTarget("tactical-next")}
            disabled={busy || primary.disabled !== null}
            onClick={onPrimary}
            title={primary.disabled ?? undefined}
          >
            {primary.kind === "fly" ? (
              <IconRocket size={16} aria-hidden="true" />
            ) : primary.kind === "battle" || primary.kind === "startCombat" ? (
              <IconSwords size={16} aria-hidden="true" />
            ) : null}
            {primary.label}
            {(primary.kind === "next" || primary.kind === "finish") && (
              <IconArrowRight size={16} aria-hidden="true" />
            )}
          </button>
        )}
      </footer>
    </div>
  );
}

import { useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { IconCrosshair, IconGripVertical, IconMaximize } from "@tabler/icons-react";
import { DEFAULT_GAME_ID } from "@/config";
import { useGameState } from "@/api/useGameState";
import { useGameData } from "@/state/useGameContext";
import { getTileById } from "@/entities/lookup/systems";
import { useHudMetric } from "@/hooks/useHudMetric";
import { useDraggablePanel } from "@/hooks/useDraggablePanel";
import { useResizablePanel } from "@/hooks/useResizablePanel";
import { useNetworkMe } from "@/domains/network/useNetworkMe";
import { useIsSpectator } from "@/domains/network/useIsSpectator";
import { useDeskPlayer } from "@/domains/game-shell/components/TurnControls/useDeskPlayer";
import { tutorialTarget } from "@/domains/tutorial/targets";
import { FoldTab } from "@/domains/navigation/FoldTab";
import { useTacticalRoom } from "@/domains/navigation/hudRoom";
import { useStepAside } from "@/domains/navigation/useTableView";
import { useSpaceCannon } from "@/api/useBoardEditor";
import { isSimpleTacticalInvasion, useInvasion } from "@/domains/invasion/useInvasion";
import { spaceCannonRole } from "./spaceCannonRole";
import { ActionPanelFrame } from "./ActionPanelFrame";
import { TacticalActionPanel } from "./TacticalActionPanel";
import { stepTitle } from "./tacticalSteps";
import { buttonClass } from "@/ds";
import styles from "./TacticalActionWindow.module.css";

/** Saved size of the window (localStorage) - kept between sessions. Position: window slot. */
const SIZE_KEY = "ti4_tactical_window_size";

/**
 * Tactical Action Window on the map view: ONE guided wizard for the whole tactical action
 * (RULES.md 19) - move ships (flight plan), Space Cannon, space combat, invasion, production.
 *
 * Draggable (header grip, double-click resets) and resizable; "Map" minimizes it to a slim bar
 * so the board can be inspected - the panel stays mounted (staged flight plan, map targets).
 * Shown only during a tactical action and, in a network game, only to the active player (the
 * others see combat and reaction decisions in their own windows).
 */
export function TacticalActionWindow() {
  const params = useParams<{ mapid: string }>();
  const { data: gameState } = useGameState(params.mapid ?? DEFAULT_GAME_ID);
  const gameData = useGameData();
  const drag = useDraggablePanel("action");
  // Minimum height leaves room for the header and the whole footer (incl. the lock callout):
  // measured from the rendered pieces below so a wrapped callout or button never clips.
  const [minH, setMinH] = useState(140);
  const resize = useResizablePanel(SIZE_KEY, {
    minW: 300,
    minH,
    maxW: 680,
    maxH: 960,
  });
  const [minimized, setMinimized] = useState(false);
  const { data: me } = useNetworkMe();
  const desk = useDeskPlayer();
  // Covering Space Cannon hits (or firing back) is answered in this window: then it stays in view.
  const cannonStep = gameState?.tacticalStep === "SPACE_CANNON";
  const { data: cannon } = useSpaceCannon(cannonStep);
  const cannonRole = cannonStep && cannon && desk ? spaceCannonRole(cannon, desk.faction) : null;
  // A simple tactical invasion lands in the action panel (T-0857), so only a non-simple
  // invasion hides the panel behind its fullscreen scene; the backend `simple` flag
  // already excludes component invasions.
  const { data: liveInvasion } = useInvasion(gameState?.activeInvasion != null);
  const simpleInvasion = isSimpleTacticalInvasion(gameState?.activeInvasion, liveInvasion);
  const mustAnswer = cannonRole === "assign" || cannonRole === "fire";
  const stepAside = useStepAside();
  const aside = stepAside.aside && !mustAnswer;
  const folded = stepAside.folded && !mustAnswer;
  // HUD slot "bottom left": the hand narrows from the left while the window sits there.
  useHudMetric(drag.el, "--hud-left-w", (rect) => rect.right, !drag.isMoved && !folded);
  useTacticalRoom(drag.el !== null && !drag.isMoved && !minimized);

  useEffect(() => {
    const root = drag.el;
    if (!root || minimized) return;
    const head = root.querySelector<HTMLElement>("[data-tactical-head]");
    const body = root.querySelector<HTMLElement>("[data-tactical-body]");
    const foot = root.querySelector<HTMLElement>("[data-tactical-foot]");
    if (!head || !body || !foot) return;
    const measure = () => {
      const bodyStyle = window.getComputedStyle(body);
      const padding =
        (parseFloat(bodyStyle.paddingTop) || 0) + (parseFloat(bodyStyle.paddingBottom) || 0);
      const panel = foot.parentElement;
      const gap = panel ? parseFloat(window.getComputedStyle(panel).rowGap) || 0 : 0;
      const next = Math.ceil(head.offsetHeight + padding + gap + foot.offsetHeight);
      if (next <= 0) return;
      setMinH((current) => (current === next ? current : next));
    };
    measure();
    if (typeof ResizeObserver === "undefined") return;
    const observer = new ResizeObserver(measure);
    observer.observe(head);
    observer.observe(foot);
    return () => observer.disconnect();
  }, [drag.el, minimized]);

  const spectator = useIsSpectator();
  const activeSystem = gameState?.activeSystem ?? null;
  // A spectator has no desk player, so the desk check below cannot hide this wizard for them.
  if (spectator) return null;
  if (!activeSystem) return null;
  // While a fullscreen scene (invasion or battle) is open the action panel is hidden
  // completely - no panel and no fold pill - and returns in its fixed place when it ends.
  // A simple tactical invasion opens no scene (T-0857): the panel stays in place.
  if (
    (gameState?.activeInvasion != null && !simpleInvasion) ||
    gameState?.activeCombat != null
  )
    return null;
  const turnColor = gameState?.activeTurnPlayer ?? gameState?.activePlayer ?? null;
  if (me?.network && desk && turnColor && desk.color !== turnColor) return null;

  const sysId = gameData?.tiles?.[activeSystem]?.systemId;
  const name = sysId ? getTileById(sysId)?.name : undefined;
  const label = name ? `${activeSystem} · ${name}` : activeSystem;
  const step = gameState?.tacticalStep ?? null;
  const currentStep = stepTitle(step);

  const title = currentStep ? `${currentStep} · ${label}` : label;

  return (
    <>
      {aside && (
        <FoldTab
          slot="tactical"
          name="Tactical action"
          target="tactical-action"
          open={!folded}
          onToggle={stepAside.toggle}
          alert
          icon={<IconCrosshair size={15} aria-hidden="true" />}
        >
          {title}
        </FoldTab>
      )}
      <ActionPanelFrame
        label="Tactical action"
        heading={title}
        icon={
          <>
            <span className={styles.grip} aria-hidden="true">
              <IconGripVertical size={13} />
            </span>
            <IconCrosshair size={15} aria-hidden="true" />
          </>
        }
        asideRef={drag.ref}
        asideProps={{
          "data-chrome": mustAnswer ? undefined : "",
          "data-needs-viewer": mustAnswer || undefined,
          "data-aside": aside || undefined,
          "data-window-slot": "action",
          "data-draggable-panel": "",
          "data-production": step === "PRODUCTION" ? "" : undefined,
          "data-step": step ?? undefined,
          "data-minimized": minimized || undefined,
          "data-dragging": drag.isDragging || undefined,
          "data-slotted": !drag.isMoved || undefined,
          "data-resizing": resize.isResizing || undefined,
          style: {
            ...drag.style,
            ...(minimized ? {} : resize.style),
            ...(folded ? { display: "none" } : {}),
          },
          ...tutorialTarget("tactical-action"),
        }}
        headProps={{
          "data-tactical-head": "",
          onPointerDown: drag.onHandlePointerDown,
          onDoubleClick: drag.reset,
          title: "Drag to move · double-click resets position",
        }}
        headExtra={
          minimized && (
            <button
              type="button"
              className={buttonClass("default", "xs")}
              data-no-drag
              onClick={() => setMinimized(false)}
            >
              <IconMaximize size={13} aria-hidden="true" /> Open
            </button>
          )
        }
        bodyClassName={styles.windowBody}
        bodyHidden={minimized}
        bodyProps={{ "data-tactical-body": "" }}
        after={
          !minimized && (
            <span
              className={styles.resizeHandle}
              data-no-drag
              onPointerDown={resize.onHandlePointerDown}
              onDoubleClick={resize.reset}
              title="Drag to resize · double-click resets size"
              aria-hidden="true"
            />
          )
        }
      >
        <TacticalActionPanel
          activeSystem={activeSystem}
          tacticalStep={step}
          systemLabel={label}
          activePlayerColor={turnColor}
          onMinimize={() => setMinimized(true)}
        />
      </ActionPanelFrame>
    </>
  );
}

export default TacticalActionWindow;

/**
 * /dev/slots (T-0739) - every window slot open at once, each as a labelled placeholder box of a
 * realistic size at its default place, over an empty board.
 *
 * The boxes go through the SAME positioning path as the real windows: the real default CSS class
 * and `useDraggablePanel(slotId)` for the draggable panels, the real `AppModal floating` path for
 * the decision slot, and the real reaction-banner / hand-dock / Activity-rail mechanics for the
 * reserved chrome. Query params: `?banner=1` adds a placeholder reaction banner in the top slot
 * (publishes `--banner-slot-h`), `?activity=1` opens the Activity rail placeholder (publishes
 * `--activity-w`), `?chat=closed` puts the real closed-chat launcher in the chat slot (T-0760). Each box carries `data-window-slot="<id>"` and is a `region` named by the id.
 *
 * Placeholder sizes = the largest real window of that slot at 1920x1080 (UI scale 1, layout
 * viewport 1920x1080; `--map-viewport-top` = 60 + 44 = 104 px, `--hand-dock-clear` = 54 px),
 * read from the window CSS:
 *  - decision 1080 x 720: TransactionModal is the widest floating decision window (size 1080);
 *    the floating max-height cap is 1080 - 112 - 54 - 16 = 898 px, the tallest content ~720.
 *  - action 420 x 896: TacticalActionWindow width 420 above a 1400 px layout width (376 below);
 *    the production step height max(840, 1080 - 116 - 54 - 12) = 898 clamped by its
 *    max-height 1080 - 116 - 68 = 896 (invasion / Space Cannon step: 840).
 *  - move-route 340 x 560: MoveRouteBox .box width min(340px, ...) and
 *    height min(560px, 1080 - 112 - 8) = 560.
 *  - response 420 x 440: SpaceCannonResponseWindow uses the same .window shell at its default
 *    height 440 (resizable up to 680 x 896 by hand).
 *  - phase: StatusPhasePanel computes its own frame - 1100 x 600 at 1920x1080
 *    (frame-w min(1100, 1920 - 2 * 312, ...) = 1100; frame-h min(600, 1014 - 116) = 600).
 *  - decisions-column 460 x 544: .stack width var(--decision-w); the right band less the
 *    chat panel or launcher's reserve caps its height.
 *  - turn-cards 300 x 230: left column width, capped at 26% of the band below the clock
 *    (compact: 21%, at most 96px including the side grip).
 *  - turn-actions 300 x 408: same width; measured with testing tools and hint. The cap is
 *    48% of the band below the clock, at most 420px (compact: 310px).
 *  - game-state 300 x 480: GameStatePanel .panel width 300; expanded phase body measured ~480
 *    (the overlay ends above the turn cards).
 *  - chat 340 x 400: ChatPanel .panel width min(340px, ...) and height min(400px, 60vh) = 400.
 *  - chess-clock 560 x 70: ChessClockPanel .bar with 8 seats (8 * 64 px + gaps + padding) and
 *    its two text lines.
 *
 * Default places (T-0740): the columns of `styles/windowSlots.css`; only `EXCLUSIVE_SLOT_PAIRS` and the
 * `decision` box over `DECISION_MAY_COVER` may intersect. Dev-only: the route lives in
 * the `devRoutes` block of `main.tsx`; the shipped bundle has no `/dev*` routes at all.
 */
import {
  useLayoutEffect,
  useRef,
  useState,
  type CSSProperties,
} from "react";
import { useSearchParams } from "react-router-dom";
import cx from "clsx";
import { usePageThemeClass } from "@/hooks/usePageThemeClass";
import { useDraggablePanel } from "@/hooks/useDraggablePanel";
import { AppModal } from "@/shared/ui/AppModal";
import {
  clearSlotPosition,
  WINDOW_SLOTS,
  type WindowSlotId,
} from "@/shared/layout/windowSlots";
import { BANNER_SLOT_VAR } from "@/domains/game-shell/components/BottomHandDock/ReactionBannerShell";
import { useHandDockClear } from "@/domains/game-shell/components/BottomHandDock/useHandDockClear";
import { clientToLayoutPx, UI_SCALE_EVENT } from "@/utils/layoutViewport";
import { DevBackLink } from "./DevBackLink";
import hud from "@/shared/ui/hudChrome.module.css";
import tacticalStyles from "@/domains/game-shell/components/TacticalActionWindow/TacticalActionWindow.module.css";
import statusStyles from "@/domains/game-shell/components/StatusPhasePanel/StatusPhasePanel.module.css";
import moveRouteStyles from "@/domains/movement/MoveRouteBox.module.css";
import promptStyles from "@/domains/offers/AbilityPrompts.module.css";
import turnStyles from "@/domains/game-shell/components/TurnControls/TurnControls.module.css";
import gameStateStyles from "@/domains/game-shell/components/GameStatePanel.module.css";
import mapStyles from "@/shared/ui/map/MapUI.module.css";
import chatStyles from "@/domains/chat/ChatPanel.module.css";
import { ChatLauncher } from "@/domains/chat/ChatPanel";
import clockStyles from "@/domains/clock/ChessClockPanel.module.css";
import heldBannerStyles from "@/domains/game-shell/components/BottomHandDock/HeldPlayBanner.module.css";
import toolbarStyles from "@/domains/game-shell/components/FloatingMapToolbar/FloatingMapToolbar.module.css";
import styles from "./DevSlotsPage.module.css";

/** Placeholder sizes at 1920x1080 - see the derivation table in the file header. */
const SLOT_SIZES: Record<WindowSlotId, { width: number; height: number }> = {
  decision: { width: 1080, height: 720 },
  action: { width: 420, height: 896 },
  "move-route": { width: 340, height: 560 },
  response: { width: 420, height: 440 },
  phase: { width: 1100, height: 600 },
  "decisions-column": { width: 460, height: 544 },
  "turn-cards": { width: 300, height: 230 },
  "turn-actions": { width: 300, height: 408 },
  "game-state": { width: 300, height: 480 },
  chat: { width: 340, height: 400 },
  "chess-clock": { width: 560, height: 70 },
};

type SlotSize = { width: number; height: number };

type DraggableSlotProps = {
  slot: WindowSlotId;
  className: string;
  /** Inline box size; omitted where the real default CSS sets the size (phase panel). */
  boxSize?: SlotSize;
  /** Marker published while the box sits in its default place (decisions column HUD slot). */
  hudSlot?: string;
  /** Real default-place CSS keyed on `[data-slotted]` while the box is at its default place. */
  dataSlotted?: boolean;
  /** The phase panel takes its dragged place through `--drag-x` / `--drag-y`, not left/top. */
  cssVarDrag?: boolean;
  /** The chess-clock bar is centred by `translateX(-50%)` until it is dragged. */
  cancelTransform?: boolean;
};

/** One placeholder box rendered through the real `useDraggablePanel(slot)` positioning path. */
function DraggableSlot({
  slot,
  className,
  boxSize,
  hudSlot,
  dataSlotted,
  cssVarDrag = false,
  cancelTransform = false,
}: DraggableSlotProps) {
  const drag = useDraggablePanel(slot);
  const boxSizeStyle: CSSProperties = boxSize
    ? { width: boxSize.width, height: boxSize.height }
    : {};
  const boxStyle: CSSProperties = cssVarDrag
    ? drag.style.left == null
      ? boxSizeStyle
      : ({
          ...boxSizeStyle,
          "--drag-x": `${drag.style.left}px`,
          "--drag-y": `${drag.style.top}px`,
        } as CSSProperties)
    : cancelTransform && "left" in drag.style
      ? { ...boxSizeStyle, ...drag.style, transform: "none" }
      : { ...boxSizeStyle, ...drag.style };
  const size = SLOT_SIZES[slot];

  return (
    <section
      ref={drag.ref}
      className={cx(className, styles.placeholder)}
      style={boxStyle}
      role="region"
      aria-label={slot}
      data-window-slot={slot}
      data-draggable-panel
      data-hud-slot={hudSlot && !drag.isMoved ? hudSlot : undefined}
      data-slotted={dataSlotted ? !drag.isMoved || undefined : undefined}
      data-dragging={drag.isDragging || undefined}
    >
      <header
        className={styles.slotHead}
        onPointerDown={drag.onHandlePointerDown}
        onDoubleClick={drag.reset}
        title="Drag to move · double-click resets position"
      >
        <span className={styles.slotName}>{slot}</span>
        <span className={styles.slotSize}>
          {size.width} × {size.height}
        </span>
      </header>
      <div className={styles.slotBody}>{slot} placeholder</div>
    </section>
  );
}

/**
 * The decision slot: the real floating `AppModal` path (centred in the map area, below
 * `--map-viewport-top` and an open banner, above `--hand-dock-clear`, right of `--activity-w`).
 * Without a title the whole body drags, so the placeholder's own header strip is the drag handle.
 */
function DecisionSlot() {
  const size = SLOT_SIZES.decision;
  return (
    <AppModal
      opened
      onClose={() => undefined}
      floating
      floatingKey="decision"
      ariaLabel="decision"
      size={size.width}
      padding={0}
      withCloseButton={false}
    >
      <div
        role="region"
        aria-label="decision"
        data-window-slot="decision"
        className={cx(styles.placeholder, styles.decisionBox)}
      >
        <header
          className={styles.slotHead}
          title="Drag to move · double-click resets position"
          onDoubleClick={() => clearSlotPosition("decision")}
        >
          <span className={styles.slotName}>decision</span>
          <span className={styles.slotSize}>
            {size.width} × {size.height}
          </span>
        </header>
        <div className={styles.slotBody}>decision placeholder</div>
      </div>
    </AppModal>
  );
}

/** The game-state plate sits in the real `.gameStateOverlay` wrapper at the map area's corner. */
function GameStateSlot() {
  return (
    <div className={mapStyles.gameStateOverlay} data-slot-frame="game-state">
      <DraggableSlot
        slot="game-state"
        className={cx(hud.plate, gameStateStyles.panel, styles.gameStateBox)}
      />
    </div>
  );
}

/**
 * One placeholder per slot id, each through its real window's default-place path. With
 * `chatClosed` the chat slot is the real closed-chat launcher (T-0760).
 */
function SlotPlaceholder({ slot, chatClosed }: { slot: WindowSlotId; chatClosed: boolean }) {
  if (slot === "chat" && chatClosed) return <ChatLauncher unread={3} onOpen={() => undefined} />;
  switch (slot) {
    case "decision":
      return <DecisionSlot />;
    case "action":
      return (
        <DraggableSlot
          slot="action"
          className={cx(hud.plate, tacticalStyles.window)}
          boxSize={SLOT_SIZES.action}
          dataSlotted
        />
      );
    case "response":
      return (
        <DraggableSlot
          slot="response"
          className={cx(hud.plate, tacticalStyles.window)}
          boxSize={SLOT_SIZES.response}
          dataSlotted
        />
      );
    case "move-route":
      return (
        <DraggableSlot
          slot="move-route"
          className={moveRouteStyles.box}
          boxSize={SLOT_SIZES["move-route"]}
        />
      );
    case "phase":
      return (
        <DraggableSlot
          slot="phase"
          className={statusStyles.panel}
          cssVarDrag
        />
      );
    case "decisions-column":
      return (
        <DraggableSlot
          slot="decisions-column"
          className={promptStyles.stack}
          boxSize={SLOT_SIZES["decisions-column"]}
          hudSlot="decisions"
        />
      );
    case "turn-cards":
      return (
        <DraggableSlot
          slot="turn-cards"
          className={turnStyles.cardZone}
          boxSize={SLOT_SIZES["turn-cards"]}
        />
      );
    case "turn-actions":
      return (
        <DraggableSlot
          slot="turn-actions"
          className={cx(hud.plate, turnStyles.actionZone)}
          boxSize={SLOT_SIZES["turn-actions"]}
        />
      );
    case "game-state":
      return <GameStateSlot />;
    case "chat":
      return (
        <DraggableSlot
          slot="chat"
          className={cx(hud.plate, chatStyles.panel)}
          boxSize={SLOT_SIZES.chat}
        />
      );
    case "chess-clock":
      return (
        <DraggableSlot
          slot="chess-clock"
          className={clockStyles.bar}
          boxSize={SLOT_SIZES["chess-clock"]}
          cancelTransform
        />
      );
    default: {
      const unreachable: never = slot;
      return unreachable;
    }
  }
}

/** Placeholder reaction banner in the fixed top slot; publishes `--banner-slot-h` like the real one. */
function BannerPlaceholder() {
  const ref = useRef<HTMLDivElement | null>(null);
  useLayoutEffect(() => {
    const el = ref.current;
    if (!el) return;
    const root = document.documentElement;
    const write = () => {
      root.style.setProperty(
        BANNER_SLOT_VAR,
        `${Math.ceil(clientToLayoutPx(el.getBoundingClientRect().bottom))}px`,
      );
    };
    write();
    const observer = typeof ResizeObserver === "undefined" ? null : new ResizeObserver(write);
    observer?.observe(el);
    window.addEventListener("resize", write);
    window.addEventListener(UI_SCALE_EVENT, write);
    return () => {
      observer?.disconnect();
      window.removeEventListener("resize", write);
      window.removeEventListener(UI_SCALE_EVENT, write);
      root.style.removeProperty(BANNER_SLOT_VAR);
    };
  }, []);
  return (
    <div
      ref={ref}
      className={heldBannerStyles.banner}
      role="status"
      aria-label="Reaction banner placeholder"
    >
      <span className={styles.bannerText}>Reaction banner placeholder ({BANNER_SLOT_VAR})</span>
    </div>
  );
}

/** The reserved hand-dock strip; publishes its height as `--hand-dock-clear` through the real hook. */
function HandDockReservation() {
  const [dock, setDock] = useState<HTMLDivElement | null>(null);
  useHandDockClear(dock, true);
  return (
    <div ref={setDock} className={styles.handDock} aria-hidden="true">
      <span>Hand dock reserved (--hand-dock-clear)</span>
    </div>
  );
}

/** The open Activity rail: its real panel class, marking it `[data-activity-rail]` so `--activity-w` applies. */
function ActivityRailPlaceholder() {
  return (
    <aside
      className={cx(toolbarStyles.panel, toolbarStyles.eventsPanel, styles.rail)}
      data-activity-rail
      aria-label="Activity rail placeholder"
    >
      <span>Activity rail reserved (--activity-w)</span>
    </aside>
  );
}

export function DevSlotsPage() {
  const themeClass = usePageThemeClass();
  const [searchParams] = useSearchParams();
  const banner = searchParams.get("banner") === "1";
  const activity = searchParams.get("activity") === "1";
  const chatClosed = searchParams.get("chat") === "closed";

  return (
    <div className={cx(styles.root, themeClass)}>
      <DevBackLink />
      <div className={styles.board} aria-hidden="true" />
      <div className={styles.topBar} aria-hidden="true">
        <span>Top bar clearance (--map-viewport-top)</span>
      </div>
      <HandDockReservation />
      {activity && <ActivityRailPlaceholder />}
      {banner && <BannerPlaceholder />}
      {WINDOW_SLOTS.map((slot) => (
        <SlotPlaceholder key={slot} slot={slot} chatClosed={chatClosed} />
      ))}
    </div>
  );
}

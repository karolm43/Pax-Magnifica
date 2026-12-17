import { useEffect, useId, useState, type ReactNode } from "react";
import { CloseButton, ESCAPE_PRIORITY, Transition, useEscapeLayer } from "@/ds";
import { IconHistory } from "@tabler/icons-react";
import cx from "clsx";
import { EventsHub, useActivityUnread } from "@/domains/game-shell/components/ActivityPanel";
import { SecretHand } from "@/domains/game-shell/components/SecretHand";
import { usePlayerHand } from "@/domains/game-shell/components/SecretHand/usePlayerHand";
import { useSecretHandAccess } from "@/domains/game-shell/components/SecretHand/useSecretHandAccess";
import { ChronicleBook, ChronicleButton } from "@/domains/chronicle";
import { AudioSettingsButton } from "@/shared/audio/AudioSettingsButton";
import { assetUrl } from "@/shared/assets/resolveAsset";
import type { PlayerHandData } from "@/shared/types/playerHand";
import zoomClasses from "@/shared/ui/map/ZoomControls.module.css";
import { TUTORIAL_TARGETS, tutorialTarget } from "@/domains/tutorial/targets";
import { useAppStore } from "@/state/appStore";
import { initialRailOpen } from "@/state/activityRail";
import classes from "./FloatingMapToolbar.module.css";

type FloatingPanel = "events" | "cards";

type Props = {
  gameId: string;
  rightOffset: string;
  /** Fixed top of the control float. Defaults to just under the tab strip. */
  topOffset?: number;
  isDragging?: boolean;
  /**
   * Renders the map controls float with the events button seated at its end,
   * so zoom and the log share one float. Without it the events button floats
   * on its own.
   */
  renderControls?: (eventsButton: ReactNode) => ReactNode;
};

function EventsButton({
  open,
  panelId,
  onClick,
}: {
  open: boolean;
  panelId: string;
  onClick: () => void;
}) {
  const unread = useActivityUnread(open);
  const label = unread > 0 ? `Events, ${unread} new` : "Events";
  return (
    <button
      type="button"
      className={cx(
        zoomClasses.zoomButton,
        open && [zoomClasses.zoomButtonActive, classes.eventsButtonOpen]
      )}
      aria-label={label}
      title={label}
      aria-controls={panelId}
      aria-expanded={open}
      onClick={onClick}
      {...tutorialTarget(TUTORIAL_TARGETS.eventLog)}
    >
      <IconHistory size={15} />
      {unread > 0 && (
        <span className={classes.badge}>{unread > 99 ? "99+" : unread}</span>
      )}
    </button>
  );
}

const FAN_BACKS = [
  "/cardback/cardback_action.png",
  assetUrl("/player_area/cardback_secret.jpg"),
  assetUrl("/player_area/pa_cardbacks_pn.png"),
];

function handSummary(hand: PlayerHandData | undefined): string {
  if (!hand) return "Your hand";
  const parts = [
    `${hand.actionCards.length} actions`,
    `${hand.secretObjectives.length} secrets`,
    `${hand.promissoryNotes.length} notes`,
  ];
  return parts.join(" · ");
}

/** The hand's entry point: a small fan of real card backs and the counts. */
function HandButton({
  hand,
  open,
  panelId,
  onClick,
  style,
}: {
  hand: PlayerHandData | undefined;
  open: boolean;
  panelId: string;
  onClick: () => void;
  style: React.CSSProperties;
}) {
  return (
    <button
      type="button"
      className={cx(classes.hand, open && classes.handOpen)}
      style={style}
      aria-label="Your cards"
      aria-controls={panelId}
      aria-expanded={open}
      onClick={onClick}
    >
      <span className={classes.fan} aria-hidden="true">
        {FAN_BACKS.map((src, index) => (
          <i
            key={src}
            style={{ backgroundImage: `url("${src}")` }}
            data-i={index}
          />
        ))}
      </span>
      <span className={classes.handText}>
        <b>Your cards</b>
        <small>{handSummary(hand)}</small>
      </span>
    </button>
  );
}

function PanelHeader({
  title,
  children,
  onClose,
}: {
  title: string;
  children?: ReactNode;
  onClose: () => void;
}) {
  return (
    <div className={classes.panelHeader}>
      <h4 className={classes.panelTitle}>{title}</h4>
      <div className={classes.panelHeaderEnd}>
        {children}
        <CloseButton
          aria-label="Close panel"
          size="sm"
          className={classes.close}
          onClick={onClose}
        />
      </div>
    </div>
  );
}

export function FloatingMapToolbar({
  gameId,
  rightOffset,
  topOffset,
  isDragging = false,
  renderControls,
}: Props) {
  /* The Activity panel open state lives in the app store (T-0425) so the L
     shortcut and this button toggle the same panel; the hand stays local. */
  const activityPanelOpen = useAppStore((s) => s.activityPanelOpen);
  const setActivityPanelOpen = useAppStore((s) => s.setActivityPanelOpen);
  const [cardsOpen, setCardsOpen] = useState(false);
  useEffect(() => {
    // The hand borrows the panel without changing the saved rail preference.
    if (cardsOpen) return;
    const adapt = () => useAppStore.setState({ activityPanelOpen: initialRailOpen() });
    window.addEventListener("resize", adapt);
    return () => window.removeEventListener("resize", adapt);
  }, [cardsOpen]);
  const openPanel: FloatingPanel | null = activityPanelOpen
    ? "events"
    : cardsOpen
      ? "cards"
      : null;
  /* The panel keeps rendering what was last open while it animates out, so
     closing the hand doesn't flash the events log on its way out. */
  const [lastPanel, setLastPanel] = useState<FloatingPanel>("events");
  const { canViewSecretHand } = useSecretHandAccess();
  const { data: handData, isLoading, error } = usePlayerHand(gameId);
  /* One id per panel: `aria-controls` must point at the panel it opens, and the
     hand and the log share one animated panel node. */
  const eventsPanelId = useId();
  const handPanelId = useId();

  const togglePanel = (panel: FloatingPanel) => {
    if (panel === "events") {
      setActivityPanelOpen(!activityPanelOpen);
      if (!activityPanelOpen) setCardsOpen(false);
    } else {
      setCardsOpen((current) => !current);
      useAppStore.setState({ activityPanelOpen: cardsOpen && initialRailOpen() });
    }
  };

  const closePanels = () => {
    if (cardsOpen) useAppStore.setState({ activityPanelOpen: initialRailOpen() });
    else setActivityPanelOpen(false);
    setCardsOpen(false);
  };

  useEscapeLayer(ESCAPE_PRIORITY.hud, closePanels, openPanel !== null);

  useEffect(() => {
    if (openPanel) setLastPanel(openPanel);
  }, [openPanel]);

  /* Opening Activity (e.g. via L) replaces the hand panel, as the button does. */
  useEffect(() => {
    if (activityPanelOpen) setCardsOpen(false);
  }, [activityPanelOpen]);

  useEffect(() => {
    if (canViewSecretHand) return;
    setCardsOpen(false);
  }, [canViewSecretHand]);

  const noTransition = isDragging ? classes.noTransition : undefined;
  const controlsTop =
    topOffset !== undefined
      ? `${topOffset}px`
      : "calc(var(--map-viewport-top) + 12px)";
  const renderedPanel = openPanel ?? lastPanel;

  const eventsButton = (
    <>
      <EventsButton
        open={openPanel === "events"}
        panelId={eventsPanelId}
        onClick={() => togglePanel("events")}
      />
      <ChronicleButton />
      <AudioSettingsButton />
    </>
  );

  return (
    <>
      <div
        className={cx(classes.controls, noTransition)}
        {...tutorialTarget(TUTORIAL_TARGETS.mapToolbar)}
        style={{ right: rightOffset, top: controlsTop }}
      >
        {renderControls ? (
          renderControls(eventsButton)
        ) : (
          <div className={classes.float}>{eventsButton}</div>
        )}
      </div>

      <ChronicleBook />

      {canViewSecretHand && (
        <HandButton
          hand={handData}
          open={openPanel === "cards"}
          panelId={handPanelId}
          onClick={() => togglePanel("cards")}
          style={{ right: rightOffset }}
        />
      )}

      <Transition
        mounted={openPanel !== null}
        transition={renderedPanel === "cards" ? "slide-up" : "slide-left"}
        duration={180}
        timingFunction="ease-out"
      >
        {(transitionStyles) => (
          <div
            id={renderedPanel === "cards" ? handPanelId : eventsPanelId}
            className={cx(
              classes.panel,
              renderedPanel === "cards"
                ? classes.handPanel
                : classes.eventsPanel,
              noTransition,
            )}
            style={{
              ...transitionStyles,
              right: renderedPanel === "cards" ? rightOffset : 0,
            }}
            data-activity-rail={openPanel === "events" || undefined}
            role={renderedPanel === "events" ? "complementary" : undefined}
          aria-label={renderedPanel === "events" ? "Activity & History" : undefined}
          >
            {renderedPanel === "cards" ? (
              <>
                <PanelHeader title="Your cards" onClose={closePanels} />
                <SecretHand
                  handData={handData}
                  isLoading={isLoading}
                  error={error}
                />
              </>
            ) : (
              <>
                <PanelHeader title="Activity & History" onClose={closePanels} />
                <div className={classes.panelBody}>
                  <EventsHub />
                </div>
              </>
            )}
          </div>
        )}
      </Transition>
    </>
  );
}

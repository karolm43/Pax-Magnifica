import {
  useCallback,
  useEffect,
  useLayoutEffect,
  useRef,
  useState,
  type CSSProperties,
} from "react";
import { createPortal } from "react-dom";
import { IconInfoCircle } from "@tabler/icons-react";
import { ActionIcon, Button, ESCAPE_PRIORITY, getPortalRoot, Tooltip, useEscapeLayer } from "@/ds";
import { getColorAlias } from "@/entities/lookup/colors";
import { systemDisplayName } from "@/entities/lookup/systems";
import { useDeskPlayer } from "@/domains/game-shell/components/TurnControls/useDeskPlayer";
import { useGameData } from "@/state/useGameContext";
import { useAppStore } from "@/state/appStore";
import { clientToLayoutPx, layoutViewportSize } from "@/utils/layoutViewport";
import { hasOwnToken, useCanActivateSystem } from "../useCanActivateSystem";
import { CommandCounter } from "./CommandCounter";
import styles from "./ActivationConfirm.module.css";

const MARGIN = 8;

/**
 * Activation confirmation bubble (T-0579): every activation path asks first
 * (system name, cost, "Activate"). Mounted once in the map shell; reads ``activationAsk``
 * and answers it through ``answerActivation`` so the caller can post the activation.
 */
export function ActivationConfirm({ gameId }: { gameId: string }) {
  const ask = useAppStore((s) => s.activationAsk);
  const answerActivation = useAppStore((s) => s.answerActivation);
  const cancelActivationAsk = useAppStore((s) => s.cancelActivationAsk);
  const openSystemDossier = useAppStore((s) => s.openSystemDossier);
  const zoomLevel = useAppStore((s) => s.zoomLevel);
  const gameData = useGameData();
  const player = useDeskPlayer();
  const { canActivate, isLegalSystem } = useCanActivateSystem(player);
  const boxRef = useRef<HTMLDivElement>(null);
  const tokens = player?.tacticalCC ?? 0;

  const open = ask !== null;
  const tile = ask ? gameData?.tiles?.[ask.position] : undefined;
  const activePlayer = gameData?.playerData?.find((p) => p.active);
  const ownTokenActivation =
    !!activePlayer?.canActivateOwnTokens &&
    !!tile &&
    hasOwnToken(tile, activePlayer);

  const confirm = useCallback(() => answerActivation(true), [answerActivation]);
  const cancel = useCallback(() => answerActivation(false), [answerActivation]);

  // A pending ask belongs to the current game view: leave it behind on game switch/unmount.
  useEffect(() => {
    cancelActivationAsk();
    return () => cancelActivationAsk();
  }, [gameId, cancelActivationAsk]);

  // The target stopped being legal (state moved on, or the system got my token): close.
  // The Warfare variant (T-0862) is exempt: it allows already-tokened systems and places
  // no token, so the normal activation legality gate must not apply to it.
  const legalTarget =
    ask !== null &&
    (ask.warfare === true || (canActivate && isLegalSystem(ask.position)));
  const wasLegal = useRef<boolean | null>(null);
  useEffect(() => {
    if (!ask) {
      wasLegal.current = null;
      return;
    }
    if (wasLegal.current === true && !legalTarget) answerActivation(false);
    wasLegal.current = legalTarget;
  }, [ask, legalTarget, answerActivation]);

  // Wheel zoom moves the hex out from under the bubble: close it.
  const zoomAtOpen = useRef<number | null>(null);
  useEffect(() => {
    if (!ask) {
      zoomAtOpen.current = null;
      return;
    }
    if (zoomAtOpen.current === null) {
      zoomAtOpen.current = zoomLevel;
      return;
    }
    if (zoomAtOpen.current !== zoomLevel) answerActivation(false);
  }, [ask, zoomLevel, answerActivation]);
  useEffect(() => {
    if (!open) return;
    const onWheel = (event: WheelEvent) => {
      if (event.ctrlKey || event.metaKey) cancel();
    };
    window.addEventListener("wheel", onWheel, { passive: true });
    return () => window.removeEventListener("wheel", onWheel);
  }, [open, cancel]);

  useEscapeLayer(ESCAPE_PRIORITY.transient, () => cancel(), open);

  // Enter confirms (a focused button keeps its own Enter activation).
  useEffect(() => {
    if (!open) return;
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key !== "Enter" || event.defaultPrevented) return;
      const target = event.target as HTMLElement | null;
      if (target?.closest?.("button")) return;
      event.preventDefault();
      confirm();
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [open, confirm]);

  // A click outside the bubble is a Cancel.
  useEffect(() => {
    if (!open) return;
    const onPointerDown = (event: PointerEvent) => {
      const node = boxRef.current;
      if (node && event.target instanceof Node && node.contains(event.target)) return;
      cancel();
    };
    document.addEventListener("pointerdown", onPointerDown, true);
    return () => document.removeEventListener("pointerdown", onPointerDown, true);
  }, [open, cancel]);

  // Measure the bubble so the clamp keeps it inside the viewport; focus Activate and restore
  // the previously focused element when the bubble closes.
  const [box, setBox] = useState<{ width: number; height: number } | null>(null);
  useLayoutEffect(() => {
    if (!ask) return;
    const el = boxRef.current;
    if (!el) return;
    const rect = el.getBoundingClientRect();
    // Layout px (T-0703): the bubble is positioned with style left/top.
    const width = clientToLayoutPx(rect.width);
    const height = clientToLayoutPx(rect.height);
    setBox((prev) =>
      prev && prev.width === width && prev.height === height
        ? prev
        : { width, height },
    );
  }, [ask]);
  useLayoutEffect(() => {
    if (!open) return;
    const previous =
      document.activeElement instanceof HTMLElement ? document.activeElement : null;
    boxRef.current?.querySelector<HTMLButtonElement>("button")?.focus();
    return () => {
      if (previous && previous.isConnected) previous.focus();
    };
  }, [open]);

  if (!ask) return null;
  const root = getPortalRoot();
  if (!root) return null;

  let positionStyle: CSSProperties;
  let side: "above" | "below" | undefined;
  const clearance = `calc(max(var(--map-viewport-top, 0px), var(--banner-slot-h, 0px)) + ${MARGIN}px)`;
  if (ask.x == null || ask.y == null) {
    positionStyle = {
      left: "50%",
      transform: "translateX(-50%)",
      top: clearance,
    };
  } else {
    // ask.x/y are layout px (converted at the click sites, T-0703); the clamp
    // and the style below are layout space too.
    const viewport = typeof window !== "undefined" ? layoutViewportSize() : null;
    const viewportWidth = viewport?.width ?? ask.x;
    const viewportHeight = viewport?.height ?? ask.y;
    const width = box?.width ?? 0;
    const height = box?.height ?? 0;
    const x = Math.max(MARGIN, Math.min(ask.x - width / 2, viewportWidth - width - MARGIN));
    const gap = 18;
    side = ask.y + gap + height + MARGIN > viewportHeight ? "above" : "below";
    const y = side === "above" ? ask.y - gap - height : ask.y + gap;
    positionStyle = {
      left: x,
      top: `max(${clearance}, ${y}px)`,
      "--tip": `${ask.x - x}px`,
    } as CSSProperties;
  }

  const systemLabel = systemDisplayName(tile?.systemId, ask.position);
  const left = Math.max(0, tokens - 1);
  const note = ask.warfare
    ? "Warfare: no token placed"
    : ownTokenActivation
      ? "Il Na Viroset: both tokens return, your turn ends"
      : null;

  return createPortal(
    <div
      ref={boxRef}
      role="dialog"
      aria-label="Activate system"
      className={styles.bubble}
      data-side={side}
      style={positionStyle}
    >
      <strong className={styles.title}>{systemLabel}</strong>
      {note && <p className={styles.note}>{note}</p>}
      {/* Escape or a press anywhere else closes it, so there is no third button. */}
      <div className={styles.actions}>
        {!note && (
          <span className={styles.cost} role="img" aria-label={`Costs 1 tactic token: ${tokens} to ${left}`}>
            <CommandCounter fluid className={styles.token} colorAlias={getColorAlias(player?.color)} faction={player?.faction} />
            {tokens} to {left}
          </span>
        )}
        <Button size="xs" className={styles.go} data-sound="none" onClick={confirm}>Activate</Button>
        <Tooltip label="More info">
          <ActionIcon
            variant="default"
            style={{ width: "var(--press)", minWidth: "var(--press)", height: "var(--press)" }}
            aria-label="More info"
            onClick={() => {
              answerActivation(false);
              if (tile) openSystemDossier(ask.position, tile.systemId);
            }}
          >
            <IconInfoCircle size={16} aria-hidden="true" />
          </ActionIcon>
        </Tooltip>
      </div>
    </div>,
    root,
  );
}

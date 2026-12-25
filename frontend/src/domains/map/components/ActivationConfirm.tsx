import {
  useCallback,
  useEffect,
  useLayoutEffect,
  useRef,
} from "react";
import { createPortal } from "react-dom";
import { IconInfoCircle, IconTarget } from "@tabler/icons-react";
import { ESCAPE_PRIORITY, getPortalRoot, useEscapeLayer } from "@/ds";
import { systemDisplayName } from "@/entities/lookup/systems";
import { useDeskPlayer } from "@/domains/game-shell/components/TurnControls/useDeskPlayer";
import { useGameData } from "@/state/useGameContext";
import { useAppStore } from "@/state/appStore";
import {
  ContextMenuPanel,
  type ContextMenuItem,
} from "@/shared/ui/ContextMenu/ContextMenu";
import { hasOwnToken, useCanActivateSystem } from "../useCanActivateSystem";

/**
 * Activation question (T-0579): every activation path asks first through the small
 * menu in the look of the context menu (T-0927): "Activate system" and "System details".
 * Mounted once in the map shell; reads ``activationAsk`` and answers it through
 * ``answerActivation`` so the caller can post the activation.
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

  // Wheel zoom moves the hex out from under the menu: close it.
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

  // A click outside the menu is a Cancel.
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

  // Focus Activate system and restore the previously focused element when the menu closes.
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

  const systemLabel = systemDisplayName(tile?.systemId, ask.position);
  const activateLabel = ask.warfare
    ? "Activate system (Warfare: no token placed)"
    : ownTokenActivation
      ? "Activate again (Il Na Viroset: both tokens return, your turn ends)"
      : "Activate system";
  const items: ContextMenuItem[] = [
    {
      label: activateLabel,
      icon: <IconTarget size={14} />,
      onSelect: confirm,
    },
    {
      label: "System details",
      icon: <IconInfoCircle size={14} />,
      onSelect: () => {
        cancel();
        if (tile) openSystemDossier(ask.position, tile.systemId);
      },
    },
  ];

  return createPortal(
    <ContextMenuPanel
      menuRef={boxRef}
      position={{ x: ask.x, y: ask.y }}
      title={systemLabel}
      ariaLabel="Activate system"
      items={items}
    />,
    root,
  );
}

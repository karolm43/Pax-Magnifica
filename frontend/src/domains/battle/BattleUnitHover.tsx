import { useLayoutEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { UnitDetailsCard } from "@/domains/cards/components/UnitDetailsCard";
import { placeHoverCard, type Box, type Size } from "./hoverPlacement";
import { layoutViewportSize } from "@/utils/layoutViewport";
import styles from "./BattleOverlay.module.css";

/**
 * The unit description card of a hovered ship (the same UnitDetailsCard as on the board).
 * Portal to body: the battlefield shakes on volleys (`translate`), which would break `fixed`
 * inside it. Placed BESIDE the hovered fleet's panel (`hoverPlacement`) so it never hides the
 * ships the player is about to click; it shrinks when there is no room.
 */
export function BattleUnitHover({
  unitId,
  color,
  anchor,
  avoid,
  side,
}: {
  unitId: string;
  color?: string;
  anchor: Box;
  avoid: Box;
  side: "left" | "right";
}) {
  const cardRef = useRef<HTMLDivElement>(null);
  // Natural (unscaled) card size; the first frame uses a guess, then the measured size.
  const [size, setSize] = useState<Size>({ width: 380, height: 400 });
  useLayoutEffect(() => {
    const el = cardRef.current;
    if (!el) return;
    const width = el.offsetWidth;
    const height = el.offsetHeight;
    if (width !== size.width || height !== size.height) setSize({ width, height });
  });
  // Layout px throughout (T-0703): anchor/avoid arrive converted from
  // BattleFleet, the card size is offsetWidth/Height (layout), and the style
  // below is layout px - so the viewport is the layout viewport too.
  const place = placeHoverCard({
    anchor,
    avoid,
    side,
    card: size,
    viewport: layoutViewportSize(),
  });
  return createPortal(
    <div
      className={styles.unitHover}
      style={{ left: place.left, top: place.top }}
      role="tooltip"
      data-scaled={place.scale < 1 || undefined}
    >
      <div
        ref={cardRef}
        className={styles.unitHoverCard}
        style={place.scale < 1 ? { transform: `scale(${place.scale})` } : undefined}
      >
        <UnitDetailsCard unitId={unitId} color={color} />
      </div>
    </div>,
    document.body,
  );
}

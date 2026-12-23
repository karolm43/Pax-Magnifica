import { useEffect, useState } from "react";
import { UI_SCALE_EVENT, layoutViewportSize } from "@/utils/layoutViewport";

/** Layout px the board may not use: the bar with its hanging tokens (98), the open hand (225) and a gap. */
const TAKEN = 98 + 225 + 24;

/** Zoom that shows the painted board (`paintedHeight`, unscaled) between the top bar and the open hand. */
export function useFitZoom(paintedHeight: number): number {
  const [height, setHeight] = useState(() => layoutViewportSize().height);
  useEffect(() => {
    const measure = () => setHeight(layoutViewportSize().height);
    measure();
    window.addEventListener("resize", measure);
    window.addEventListener(UI_SCALE_EVENT, measure);
    return () => {
      window.removeEventListener("resize", measure);
      window.removeEventListener(UI_SCALE_EVENT, measure);
    };
  }, []);
  // Before the board is there, a middle zoom.
  return paintedHeight > 0 ? Math.max(0.2, (height - TAKEN) / paintedHeight) : 0.4;
}

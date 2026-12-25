import type { CSSProperties } from "react";
import type { Point } from "@/entities/data/types";

/** Cuts a globe-sized layer along the planet's outline; a round planet keeps its CSS circle. */
export function shapeClip(outline: Point[] | undefined): CSSProperties | undefined {
  if (!outline) return undefined;
  const points = outline.map((p) => `${p.x.toFixed(1)}px ${p.y.toFixed(1)}px`);
  return { clipPath: `polygon(${points.join(", ")})`, borderRadius: 0 };
}

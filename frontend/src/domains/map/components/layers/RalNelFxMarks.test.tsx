import { render } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import type { Tile } from "@/entities/game/types";
import { HERO_BOARD_FX } from "@/domains/game-shell/components/KeyMoments/heroBoardFx";
import {
  BEAT,
  DEAD_TRACE,
  DispatchMark,
  PACKETS,
  SLICES,
  SignalMark,
  SurvivalMark,
  liveHalf,
} from "./RalNelFxMarks";

const tile = (position: string, x: number): Tile =>
  ({
    position,
    systemId: "19",
    unitsByFaction: {},
    planets: {},
    properties: { x, y: 200 },
  }) as unknown as Tile;

describe("Ral Nel board marks (RULES.md 62.29)", () => {
  it("Signal Intrusion: passed -> back in - a dead flat trace revived into a beat and a wave, no label, no lock", () => {
    const { container } = render(
      <svg>
        <SignalMark tile={tile("301", 100)} index={0} />
      </svg>,
    );
    expect(container.querySelectorAll("[data-packet]")).toHaveLength(PACKETS.length);
    expect(container.querySelectorAll("rect").length).toBeGreaterThanOrEqual(
      SLICES.length + PACKETS.length + DEAD_TRACE.length,
    );
    expect(container.querySelectorAll("[data-bar]")).toHaveLength(4);
    // The flat trace: unbroken pieces on one line, as wide as the tile's middle.
    const trace = [...container.querySelectorAll("[data-pass] [data-trace]")];
    expect(trace).toHaveLength(DEAD_TRACE.length);
    expect(new Set(trace.map((r) => r.getAttribute("y")))).toEqual(new Set(["-2"]));
    DEAD_TRACE.slice(1).forEach((piece, i) => expect(piece.x).toBe(DEAD_TRACE[i].x + DEAD_TRACE[i].w));
    // The noise reaches the middle last and is done before the flash.
    const lags = DEAD_TRACE.map((p) => p.lag);
    expect(lags[0]).toBeLessThan(lags[5]);
    expect(lags[11]).toBeLessThan(lags[6]);
    expect(Math.max(...lags) + 1000).toBeLessThanOrEqual(HERO_BOARD_FX.ralnelhero.flashAt ?? 0);
    // The revived carrier: two halves drawn from the middle out, each starting with the beat.
    const halves = [...container.querySelectorAll("[data-live] path")].map((p) => p.getAttribute("d"));
    expect(new Set(halves)).toEqual(new Set([liveHalf(1), liveHalf(-1)]));
    const points = (d: string) => d.split(/[ML] /).filter(Boolean).map((p) => p.trim().split(" ").map(Number));
    for (const side of [1, -1] as const) {
      const pts = points(liveHalf(side));
      expect(pts[0]).toEqual([0, 0]);
      expect(Math.min(...pts.map(([, y]) => y))).toBe(-BEAT.spike);
      expect(Math.abs(pts[pts.length - 1][0])).toBeCloseTo(108, 0);
      expect(pts.every(([x]) => x * side >= 0)).toBe(true);
    }
    // The static bits are gone: the trace comes back to life instead of burning out.
    expect(container.querySelector("[data-static]")).toBeNull();
    // No sticker: no text anywhere, and no padlock.
    expect(container.querySelector("text")).toBeNull();
    expect(container.querySelector("[data-lock]")).toBeNull();
  });

  it("Survival Instinct: ships answer along a beacon from the adjacent system", () => {
    const { container } = render(
      <svg>
        <SurvivalMark from={tile("103", 0)} to={tile("102", 300)} />
      </svg>,
    );
    const beacon = container.querySelector("[data-survival] > path");
    expect(beacon?.getAttribute("d")).toMatch(/^M /);
    expect(container.querySelectorAll("[data-survival] > g[style]")).toHaveLength(2);
  });

  it("Last Dispatch fires a lance", () => {
    const shot = render(
      <svg>
        <DispatchMark tile={tile("104", 100)} />
      </svg>,
    );
    expect(shot.container.querySelector("line")).not.toBeNull();
  });

  it("layouts are fixed (no randomness)", () => {
    expect(SLICES.map((s) => s.lag)).toEqual(SLICES.map((_, i) => 300 + ((i * 197) % 1900)));
  });
});

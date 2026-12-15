/* T-0538/T-0539: the per-faction portrait framing table — neutral default for
 * unknown ids, the tuned entry for the worst offender (deepwrought), every
 * shipped entry inside the sane ranges, and a framing entry (or an explicit
 * neutral allowlist) for every lore-quote channel. Tests mutate the table,
 * so the shipped entries are deep-cloned and restored around each test. */
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import { FACTION_LORE, getFactionLore } from "@/entities/lore/factionLore";
import {
  DEFAULT_PORTRAIT_FRAMING,
  PORTRAIT_FRAMING,
  framingFor,
} from "./portraitFraming";

const shipped = structuredClone(PORTRAIT_FRAMING);

function restoreShipped() {
  for (const id of Object.keys(PORTRAIT_FRAMING)) delete PORTRAIT_FRAMING[id];
  Object.assign(PORTRAIT_FRAMING, structuredClone(shipped));
}

beforeEach(restoreShipped);
afterEach(restoreShipped);

/** Channels deliberately framed by the neutral default, with the reason. */
const NEUTRAL_ALLOWLIST: Record<string, string> = {
  hacan:
    "already at the target (computed scale 1.011); Transmission.test.tsx asserts hacan renders the neutral framing",
};

describe("portraitFraming", () => {
  it("returns the neutral default for unknown faction ids", () => {
    expect(framingFor("no-such-faction")).toEqual({ scale: 1, x: 0, y: 0 });
    expect(framingFor("")).toEqual(DEFAULT_PORTRAIT_FRAMING);
    // hacan sits at the target already and deliberately has no entry.
    expect(framingFor("hacan")).toEqual({ scale: 1, x: 0, y: 0 });
  });

  it("returns the tuned table entry for a known faction id (T-0539)", () => {
    expect(framingFor("deepwrought")).toEqual(PORTRAIT_FRAMING.deepwrought);
    expect(framingFor("deepwrought").scale).toBeGreaterThan(1.3);
  });

  it("returns the table entry for a known faction id", () => {
    PORTRAIT_FRAMING.deepwrought = { scale: 1.3, x: -4, y: 6 };
    expect(framingFor("deepwrought")).toEqual({ scale: 1.3, x: -4, y: 6 });
  });

  it("keeps every entry within sane ranges (scale 0.5-2, x/y -50..50)", () => {
    // Seed one extra entry so the range assertions cover mutated tables too.
    PORTRAIT_FRAMING.sample = { scale: 1.25, x: 10, y: -12 };
    for (const [id, framing] of Object.entries(PORTRAIT_FRAMING)) {
      expect(framing.scale, `${id} scale`).toBeGreaterThanOrEqual(0.5);
      expect(framing.scale, `${id} scale`).toBeLessThanOrEqual(2);
      expect(framing.x, `${id} x`).toBeGreaterThanOrEqual(-50);
      expect(framing.x, `${id} x`).toBeLessThanOrEqual(50);
      expect(framing.y, `${id} y`).toBeGreaterThanOrEqual(-50);
      expect(framing.y, `${id} y`).toBeLessThanOrEqual(50);
    }
    expect(Object.keys(PORTRAIT_FRAMING)).toContain("sample");
  });

  it("never pushes the portrait box right of the left edge (T-0601 flush-left)", () => {
    // Box left edge, % of box width: centre-origin scale moves it by
    // -50*(scale-1), the x shift by x. A positive value would leave a gap
    // between the screen edge and the portrait box for that faction.
    const entries = Object.entries(PORTRAIT_FRAMING);
    expect(entries.length).toBeGreaterThanOrEqual(32); // anti-vacuity
    for (const [id, framing] of entries) {
      const boxLeftPct = framing.x - 50 * (framing.scale - 1);
      expect(boxLeftPct, `${id} box left edge`).toBeLessThanOrEqual(0.01);
    }
    // The neutral default (hacan) sits exactly on the edge.
    const hacan = framingFor("hacan");
    expect(hacan.x - 50 * (hacan.scale - 1)).toBeLessThanOrEqual(0.01);
    // Regression anchors from the 1920x1080 silhouette-gap measurement
    // (winnu's figure floated +126px from the edge, keleres +56px).
    expect(PORTRAIT_FRAMING.winnu?.x).toBe(-14.07);
    expect(PORTRAIT_FRAMING.keleresa?.x).toBe(-8.85);
    expect(PORTRAIT_FRAMING.arborec?.x).toBe(1.5);
    expect(PORTRAIT_FRAMING.nekro?.x).toBe(-4.92);
    // Channels already cropped by the edge keep their T-0539 centring.
    expect(PORTRAIT_FRAMING.deepwrought?.x).toBe(13);
    expect(PORTRAIT_FRAMING.yin?.x).toBe(-1.3);
  });

  it("frames the Discordant Stars menu channels axis and celdauri (T-0610)", () => {
    for (const id of ["axis", "celdauri"]) {
      expect(Object.keys(PORTRAIT_FRAMING), `${id} has a framing entry`).toContain(id);
      const framing = framingFor(id);
      expect(framing).toEqual(PORTRAIT_FRAMING[id]);
      // Flush left: the box's left edge never sits right of the screen edge.
      expect(framing.x - 50 * (framing.scale - 1), `${id} flush left`).toBeLessThanOrEqual(0.01);
    }
    // Celdauri's silhouette has a wide transparent left margin: it needs a
    // real left shift, unlike axis whose art fills its canvas.
    expect(PORTRAIT_FRAMING.celdauri.x).toBeLessThan(-10);
    expect(PORTRAIT_FRAMING.axis.x).toBeGreaterThan(-2);
  });

  it("frames every lore-quote channel, derived from FACTION_LORE (T-0539 attempt 2)", () => {
    // Same derivation as Transmission.channelsFromLore: FACTION_LORE keys
    // carrying a quote. Derived rather than hardcoded, so a new faction
    // without framing fails here. Anti-vacuity: the count and membership
    // assertions fail if the derivation itself breaks (e.g. returns []),
    // and removing obsidian's entry — without allowlisting it — turns this
    // red; obsidian is the lore-only channel a hardcoded backend list missed.
    const channelIds = Object.keys(FACTION_LORE).filter((id) =>
      Boolean(getFactionLore(id)?.quote?.trim()),
    );
    expect(channelIds.length).toBeGreaterThanOrEqual(32);
    expect(channelIds).toContain("obsidian");
    expect(channelIds).toContain("hacan");

    for (const id of channelIds) {
      if (id in NEUTRAL_ALLOWLIST) continue;
      expect(
        PORTRAIT_FRAMING[id],
        `${id} has a framing entry (or allowlist it as deliberately neutral, with a reason)`,
      ).toBeDefined();
    }
    for (const [id, reason] of Object.entries(NEUTRAL_ALLOWLIST)) {
      expect(channelIds, `${id} allowlisted but not a lore-quote channel`).toContain(id);
      expect(reason.length, `${id} allowlist needs a reason`).toBeGreaterThan(0);
      expect(PORTRAIT_FRAMING[id], `${id} allowlisted as neutral but has an entry`).toBeUndefined();
    }
  });
});

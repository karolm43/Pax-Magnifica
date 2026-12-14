/*
 * `FactionThumb` (T-0527 attempt 3): never request art for an empty or
 * Random faction id — the portrait ladder ends at
 * `/static/factions/<id>.png`, so `""` produced a 404 the e2e console
 * guard (correctly) fails on. Real factions still get their portrait
 * thumbnail (and the optional symbol overlay). T-0541 adds the
 * smooth-scroll contract: explicit 600x800 sizing, async decoding and
 * a per-src `data-loaded` flag for the board's fade-in.
 */
import { StrictMode } from "react";
import { fireEvent, render } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import type { FactionInfo } from "@/api/useNewGame";
import { portraitCandidates } from "../FactionBackdrop";
import { RANDOM_FACTION } from "../useSetupStore";
import { FactionThumb } from "./FactionThumb";

function fakeFaction(id: string): FactionInfo {
  return { id, leaders: [] } as unknown as FactionInfo;
}

describe("FactionThumb", () => {
  it("renders no image and no symbol for an empty faction id", () => {
    const { container } = render(
      <FactionThumb
        faction={fakeFaction("")}
        imgClassName="thumb"
        symbolClassName="symbol"
        symbolSize={26}
      />,
    );

    expect(container.querySelectorAll("img")).toHaveLength(0);
  });

  it("renders no image and no symbol for the random-faction sentinel", () => {
    const { container } = render(
      <FactionThumb
        faction={fakeFaction(RANDOM_FACTION)}
        imgClassName="thumb"
        symbolClassName="symbol"
        symbolSize={26}
      />,
    );

    expect(container.querySelectorAll("img")).toHaveLength(0);
  });

  it("renders the portrait thumbnail (and symbol when asked) for a real faction", () => {
    const { container } = render(
      <FactionThumb
        faction={fakeFaction("sol")}
        imgClassName="thumb"
        symbolClassName="symbol"
        symbolSize={26}
      />,
    );

    const images = container.querySelectorAll("img");
    expect(images.length).toBeGreaterThan(0);
    expect(images[0].getAttribute("src")).not.toContain("/static/factions/.png");
  });

  // T-0541 smooth scroll: explicit sizing + async decode reserve the
  // portrait box before the (multi-MB) image arrives, and the loaded
  // flag (which the board CSS fades in on) only appears after a real
  // load — including across an error-fallback candidate swap.
  it("reserves the portrait box and flags load for the fade-in", () => {
    const { container } = render(
      <StrictMode>
        <FactionThumb faction={fakeFaction("sol")} imgClassName="thumb" />
      </StrictMode>,
    );

    // Via container.querySelector, not getByRole: decorative alt="" has no ARIA img role.
    const img = container.querySelector<HTMLImageElement>("img.thumb");
    expect(img).not.toBeNull();
    expect(img?.getAttribute("width")).toBe("600");
    expect(img?.getAttribute("height")).toBe("800");
    expect(img?.getAttribute("decoding")).toBe("async");
    expect(img?.getAttribute("loading")).toBe("lazy");
    expect(img?.hasAttribute("data-loaded")).toBe(false);

    Object.defineProperty(img, "naturalWidth", { value: 600, configurable: true });
    fireEvent.load(img as HTMLImageElement);
    expect(img?.getAttribute("data-loaded")).toBe("true");
  });

  it("clears the loaded flag when an error swaps to the next candidate", () => {
    const { container } = render(
      <StrictMode>
        <FactionThumb faction={fakeFaction("sol")} imgClassName="thumb" />
      </StrictMode>,
    );

    const img = container.querySelector<HTMLImageElement>("img.thumb");
    const firstSrc = img?.getAttribute("src");
    Object.defineProperty(img, "naturalWidth", { value: 600, configurable: true });
    fireEvent.load(img as HTMLImageElement);
    expect(img?.hasAttribute("data-loaded")).toBe(true);

    fireEvent.error(img as HTMLImageElement);
    const swapped = container.querySelector<HTMLImageElement>("img.thumb");
    expect(swapped?.getAttribute("src")).not.toBe(firstSrc);
    expect(swapped?.hasAttribute("data-loaded")).toBe(false);
    expect(swapped?.getAttribute("width")).toBe("600");
    expect(swapped?.getAttribute("decoding")).toBe("async");
  });

  // Attempt 2: a candidate the browser already fetched (broken) before
  // onError was wired arrives `complete` with naturalWidth 0 — the ref
  // guard must walk the ladder like onError (bounded at the last
  // candidate) instead of leaving the tile faded out forever.
  it("advances past a candidate that completed broken before handlers fired", () => {
    const candidates = portraitCandidates(fakeFaction("sol"));
    expect(candidates.length).toBeGreaterThan(1);

    const proto = window.HTMLImageElement.prototype;
    const completeDesc = Object.getOwnPropertyDescriptor(proto, "complete");
    const naturalWidthDesc = Object.getOwnPropertyDescriptor(proto, "naturalWidth");
    Object.defineProperty(proto, "complete", {
      configurable: true,
      get: () => true,
    });
    Object.defineProperty(proto, "naturalWidth", {
      configurable: true,
      get: () => 0,
    });
    try {
      const { container } = render(
        <FactionThumb faction={fakeFaction("sol")} imgClassName="thumb" />,
      );

      // Every candidate reports broken-complete, so the walk stops at
      // (and does not loop past) the last candidate, never loaded.
      const img = container.querySelector<HTMLImageElement>("img.thumb");
      expect(img?.getAttribute("src")).toBe(candidates[candidates.length - 1]);
      expect(img?.getAttribute("src")).not.toBe(candidates[0]);
      expect(img?.hasAttribute("data-loaded")).toBe(false);
    } finally {
      if (completeDesc) Object.defineProperty(proto, "complete", completeDesc);
      else Reflect.deleteProperty(proto, "complete");
      if (naturalWidthDesc) Object.defineProperty(proto, "naturalWidth", naturalWidthDesc);
      else Reflect.deleteProperty(proto, "naturalWidth");
    }
  });

  // Attempt 3: StrictMode's simulated remount detaches/reattaches host
  // refs, so the ref guard fires twice for a cached-broken candidate.
  // The advance must be idempotent per src: land on the SECOND
  // candidate (the good one here) and mark it loaded, never skip it.
  it("does not skip the second candidate under StrictMode double-ref", () => {
    const candidates = portraitCandidates(fakeFaction("sol"));
    expect(candidates.length).toBeGreaterThan(1);

    const proto = window.HTMLImageElement.prototype;
    const completeDesc = Object.getOwnPropertyDescriptor(proto, "complete");
    const naturalWidthDesc = Object.getOwnPropertyDescriptor(proto, "naturalWidth");
    Object.defineProperty(proto, "complete", {
      configurable: true,
      get: () => true,
    });
    Object.defineProperty(proto, "naturalWidth", {
      configurable: true,
      // Src-keyed: first candidate completed broken, the rest good.
      get(this: HTMLImageElement) {
        return this.getAttribute("src") === candidates[0] ? 0 : 600;
      },
    });
    try {
      const { container } = render(
        <StrictMode>
          <FactionThumb faction={fakeFaction("sol")} imgClassName="thumb" />
        </StrictMode>,
      );

      const img = container.querySelector<HTMLImageElement>("img.thumb");
      expect(img?.getAttribute("src")).toBe(candidates[1]);
      expect(img?.getAttribute("data-loaded")).toBe("true");
    } finally {
      if (completeDesc) Object.defineProperty(proto, "complete", completeDesc);
      else Reflect.deleteProperty(proto, "complete");
      if (naturalWidthDesc) Object.defineProperty(proto, "naturalWidth", naturalWidthDesc);
      else Reflect.deleteProperty(proto, "naturalWidth");
    }
  });
});

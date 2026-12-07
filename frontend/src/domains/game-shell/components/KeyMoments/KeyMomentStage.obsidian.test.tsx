import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { render, screen } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { KeyMoment } from "./keyMoments";
import { ORCHESTRA_SCENE_MS } from "./heroBoardFx";
import { ObsidianScene } from "./KeyMomentStage";

// Read from disk: a `?raw` CSS import is not the source text under vitest.
const css = readFileSync(resolve(__dirname, "KeyMomentStage.module.css"), "utf8");
const obsidianCss = css.slice(css.indexOf("--- The Firmament -> The Obsidian"));

const moment = (puppets: string[], plots?: number): Extract<KeyMoment, { kind: "obsidian" }> => ({
  kind: "obsidian",
  seq: 1,
  player: "p1",
  fx: "orchestra",
  position: "101",
  puppets,
  ...(plots !== undefined ? { plots } : {}),
  from: "firmament",
  to: "obsidian",
});

function renderScene(m: Extract<KeyMoment, { kind: "obsidian" }>, still = false) {
  const client = new QueryClient({ defaultOptions: { queries: { enabled: false } } });
  return render(
    <QueryClientProvider client={client}>
      <ObsidianScene moment={m} player={undefined} still={still} />
    </QueryClientProvider>,
  );
}

/** Delay (ms) of the first animation in a CSS rule of the obsidian section. */
const delayOf = (selector: string) => {
  // The last rule of that selector alone (the shared `.obsidianTo, .obsidianFrom` comes first).
  const start = obsidianCss.lastIndexOf(`\n${selector} {`);
  expect(start, selector).toBeGreaterThanOrEqual(0);
  const rule = obsidianCss.slice(start, obsidianCss.indexOf("}", start));
  const match = /animation:[^;]*?\s(\d+)ms\s+(?:forwards|both)/.exec(rule.replace(/\s+/g, " "));
  return Number(match?.[1]);
};

describe("ObsidianScene - The Blade's Orchestra portrait (T-0164)", () => {
  // The faction portrait measures its figure (jsdom has no ResizeObserver).
  beforeEach(() =>
    vi.stubGlobal(
      "ResizeObserver",
      class {
        observe() {}
        disconnect() {}
      },
    ),
  );
  afterEach(() => vi.unstubAllGlobals());

  it("shows both sides of the turn, one card per revealed plot and one string per puppet", () => {
    const { container } = renderScene(moment(["104", "105"], 3));
    expect(screen.getByRole("heading", { name: "The Obsidian" })).toBeInTheDocument();
    // The Firmament side is there for the turn, hidden from assistive tech.
    expect(container.querySelector("[aria-hidden='true'] h2")?.textContent).toBe("The Firmament");
    expect(screen.getByRole("img", { name: "3 plot cards revealed" }).children).toHaveLength(3);
    expect(container.querySelector("[data-strings]")?.getAttribute("data-strings")).toBe("2");
  });

  it("draws no plot row without plot facts and no strings without puppets", () => {
    const { container } = renderScene(moment([]));
    expect(screen.queryByRole("img", { name: /plot card/ })).toBeNull();
    expect(container.querySelector("[data-strings]")).toBeNull();
  });

  it("keeps the beats in order on its own clock", () => {
    const turnAway = delayOf(".obsidianFrom");
    const turnIn = delayOf(".obsidianTo");
    const plots = delayOf(".obsidianPlots");
    expect(turnAway).toBeLessThan(turnIn);
    expect(turnIn).toBeLessThan(plots);
    // The cards turn from 3200 ms (+ at most 800 ms), the strings snap taut at 4500, the cut at 4800.
    expect(obsidianCss).toContain("calc(3200ms + var(--k, 0) * 1ms)");
    expect(obsidianCss).toContain("obsidianTaut 1000ms linear 4500ms");
    expect(obsidianCss).toContain("obsidianSlash 150ms cubic-bezier(0.6, 0, 1, 1) 4800ms");
    // `non-scaling-stroke` ignores `pathLength`: no dash-drawn line in this scene (it showed as
    // dashes from the first frame).
    expect(obsidianCss).not.toMatch(/stroke-dash/);
    expect(3200 + 800 + 600).toBeLessThanOrEqual(4800);
    expect(4800).toBeLessThan(ORCHESTRA_SCENE_MS);
    // The stage shakes on the landing and on the cut; no white burst, no cracks.
    expect(obsidianCss).toContain("shake 520ms linear 2400ms, shake 520ms linear 4800ms");
    expect(obsidianCss).not.toMatch(/obsidianFlash|obsidianCracks|puppetJerk/);
  });

  it("reduced motion: a static picture of the end - Obsidian side, cards face up, no strings", () => {
    const { container } = renderScene(moment(["104"], 2), true);
    expect(container.querySelector("[data-static]")).not.toBeNull();
    expect(screen.getByRole("heading", { name: "The Obsidian" })).toBeInTheDocument();
    expect(screen.queryByText("The Firmament")).toBeNull();
    expect(container.querySelector("[data-strings]")).toBeNull();
    expect(screen.getByRole("img", { name: "2 plot cards revealed" })).toBeInTheDocument();
    expect(obsidianCss).toContain(".obsidianScene[data-static] *");
    expect(obsidianCss).toMatch(/\[data-static\] \.obsidianPlotFace[\s\S]*?opacity: 1/);
  });
});

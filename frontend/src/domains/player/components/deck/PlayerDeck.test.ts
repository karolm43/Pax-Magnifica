import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";

/*
 * T-0860: jsdom has no layout, so the seat spine's centring is guarded on its
 * CSS. A nowrap "N VP to win" readout wider than the 88px spine used to widen
 * the spine's implicit grid track, and `justify-items: center` then shifted
 * the faction emblem and VP numeral ~5.6px right for every faction.
 */
const css = readFileSync(resolve(__dirname, "PlayerDeck.module.css"), "utf-8").replace(
  /\/\*[\s\S]*?\*\//g,
  "",
);

function rule(selector: string): string {
  const escaped = selector.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  const match = new RegExp(`(?:^|\\})\\s*${escaped}\\s*\\{([^}]*)\\}`).exec(css);
  if (!match) throw new Error(`no rule for ${selector}`);
  return match[1];
}

describe("player deck seat spine", () => {
  it("pins its single track to the spine width so centred items stay centred", () => {
    expect(rule(".seat")).toMatch(/grid-template-columns:\s*minmax\(0,\s*1fr\)/);
    expect(rule(".seat")).toMatch(/justify-items:\s*center/);
  });

  it("lets the VP readout wrap inside the spine instead of overflowing it", () => {
    const readout = rule(".vp small");
    expect(readout).not.toMatch(/white-space:\s*nowrap/);
    expect(readout).toMatch(/max-width:\s*100%/);
  });
});

import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import type { ActivityPlayer } from "@/api/useBoardEditor";
import { getBreakthroughData } from "@/entities/lookup/breakthroughs";
import { BreakthroughScene } from "./KeyMomentStage";

const player = (faction: string): ActivityPlayer => ({
  faction,
  color: "red",
  display_name: "Vuil'raith",
  is_bot: false,
});

const cabal = getBreakthroughData("cabalbt")!;
const sol = getBreakthroughData("solbt")!;

describe("BreakthroughScene (T-0105)", () => {
  it("shows the card named by the fact, not the player's faction card", () => {
    const { container } = render(
      <BreakthroughScene
        moment={{ kind: "breakthrough", seq: 1, player: "p1", breakthroughId: "cabalbt" }}
        player={player("sol")}
      />,
    );
    const text = (document.body.textContent ?? "").replace(/\s+/g, " ");
    expect(text).toContain(cabal.text.replace(/\s+/g, " "));
    expect(text).not.toContain(sol.text.replace(/\s+/g, " "));
    // The whole ability text: no line clamp on this scene.
    const ability = container.querySelector("[data-full]");
    expect(ability).not.toBeNull();
    expect(ability?.textContent).toBe(cabal.text);
  });

  it("falls back to the faction's card when the entry has no id (old saves)", () => {
    render(
      <BreakthroughScene
        moment={{ kind: "breakthrough", seq: 1, player: "p1" }}
        player={player("sol")}
      />,
    );
    expect(screen.getByText(sol.text)).toBeInTheDocument();
  });

  it("puts the ability text on a solid DS box with the player-colour accent (T-0786)", () => {
    // Read from disk: a `?raw` CSS import is not the source text under vitest.
    const css = readFileSync(resolve(__dirname, "KeyMomentStage.module.css"), "utf8");
    const rule = css.match(/\.abilityText\[data-full\]\s*\{([^}]*)\}/)?.[1] ?? "";
    expect(rule).toMatch(/background:\s*var\(--ds-ground\)/);
    expect(rule).toMatch(/color:\s*var\(--ds-ink-hi\)/);
    expect(rule).toMatch(/border-top:[^;]*rgb\(var\(--pc\)\)/);
    const px = Number(rule.match(/font-size:\s*(\d+(?:\.\d+)?)px/)?.[1]);
    expect(px).toBeGreaterThanOrEqual(12);
  });
});

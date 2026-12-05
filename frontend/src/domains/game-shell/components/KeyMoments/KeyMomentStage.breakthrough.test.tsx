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
});

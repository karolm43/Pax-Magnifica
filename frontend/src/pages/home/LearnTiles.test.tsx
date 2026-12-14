/*
 * Learn tiles (T-0519): each tile is one link whose accessible name carries
 * the blurb exactly once — the blurb used to also be the link's
 * `aria-describedby` target, so a screen reader announced it twice.
 */
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it } from "vitest";
import LearnTiles from "./LearnTiles";

const TILES = [
  { title: "Rules", blurb: "The Living Rules Reference and the rulings that govern every game." },
  { title: "Faction Codex", blurb: "Every faction up close: abilities, leaders, technology and lore." },
  { title: "How a round works", blurb: "Strategy, action, movement and the road to ten points — step by step." },
];

function renderTiles() {
  return render(
    <MemoryRouter>
      <LearnTiles />
    </MemoryRouter>,
  );
}

describe("LearnTiles", () => {
  it("announces each blurb once: part of the link name, never a describedby duplicate", () => {
    renderTiles();
    for (const { title, blurb } of TILES) {
      const link = screen.getByRole("link", { name: new RegExp(title) });
      // The blurb is in the link's accessible name...
      expect(link).toHaveAccessibleName(new RegExp(blurb.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")));
      // ...exactly once, and not again as an aria-describedby description.
      expect(link.getAttribute("aria-describedby")).toBeNull();
      expect(screen.getAllByText(blurb)).toHaveLength(1);
    }
  });
});

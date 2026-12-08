import { render } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

// The Travel Ban marker draws on top of a wormhole tile; the game's content set decides whether
// Wormhole Reconstruction lifts half of the ban (official) or not at all (PAX, T-0228).
const game = vi.hoisted(() => ({ data: null as unknown }));

vi.mock("@/state/useGameContext", () => ({
  useGameData: () => game.data,
}));

vi.mock("@/entities/lookup/systems", () => ({
  getTileById: () => ({ wormholes: ["ALPHA"], shipPositionsType: null }),
  systemDisplayName: () => "System",
}));

import { WormholeBlockedLayer } from "./WormholeBlockedLayer";

const law = (id: string) => ({ id }) as never;

function markerSrc(variants: string[], laws: string[]): string | null {
  game.data = {
    lawsInPlay: laws.map(law),
    cardPool: { variants },
  };
  const { container } = render(<WormholeBlockedLayer systemId="999" />);
  const img = container.querySelector<HTMLImageElement>('img[alt="Wormhole Blocked"]');
  return img?.getAttribute("src") ?? null;
}

describe("WormholeBlockedLayer — Travel Ban vs Wormhole Reconstruction", () => {
  it("an official game lifts half the ban with Wormhole Reconstruction", () => {
    expect(markerSrc([], ["travel_ban", "wormhole_recon"])).toContain(
      "agenda_wormhole_blocked_half.png",
    );
  });

  it("a PAX game keeps the whole ban: Wormhole Reconstruction gains nothing there", () => {
    expect(markerSrc(["pax-1.0"], ["travel_ban", "absol_recon"])).toContain(
      "/tokens/agenda_wormhole_blocked.png",
    );
  });

  it("without Wormhole Reconstruction both games show the whole ban", () => {
    expect(markerSrc([], ["travel_ban"])).toContain("/tokens/agenda_wormhole_blocked.png");
    expect(markerSrc(["pax-1.0"], ["travel_ban"])).toContain("/tokens/agenda_wormhole_blocked.png");
  });

  it("no Travel Ban, no marker", () => {
    expect(markerSrc(["pax-1.0"], ["wormhole_recon"])).toBeNull();
  });
});

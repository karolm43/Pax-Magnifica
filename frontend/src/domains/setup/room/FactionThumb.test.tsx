/*
 * `FactionThumb` (T-0527 attempt 3): never request art for an empty or
 * Random faction id — the portrait ladder ends at
 * `/static/factions/<id>.png`, so `""` produced a 404 the e2e console
 * guard (correctly) fails on. Real factions still get their portrait
 * thumbnail (and the optional symbol overlay).
 */
import { render } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import type { FactionInfo } from "@/api/useNewGame";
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
});

import { render } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { ProducerIcon } from "./ProductionPanelBody";
import type { ProductionProducer } from "./useProduction";

const producer = (over: Partial<ProductionProducer>): ProductionProducer => ({
  zone: "space",
  baseType: "system",
  asyncId: "system",
  kind: "breakthrough",
  sourceId: "ghostbt",
  name: "Particle Synthesis",
  count: 1,
  value: 1,
  perUnit: 1,
  forbids: [],
  ...over,
});

describe("ProducerIcon", () => {
  it("draws a card for a breakthrough producer instead of a unit sprite", () => {
    const { container } = render(<ProducerIcon producer={producer({})} colorAlias="red" />);
    expect(container.querySelector(".tabler-icon-cards")).not.toBeNull();
  });

  it("keeps the unit sprite for a unit producer", () => {
    const { container } = render(
      <ProducerIcon
        producer={producer({ kind: "unit", asyncId: "sd", baseType: "spacedock" })}
        colorAlias="red"
      />,
    );
    expect(container.querySelector(".tabler-icon-cards")).toBeNull();
  });
});

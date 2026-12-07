/*
 * A unit's detail card: a PAX-changed unit (Infantry II) carries the PAX mark next to its
 * name, an unchanged official unit (Fighter I) does not (user report 2026-12-07).
 */
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import { PAX_CONTENT_SET } from "@/entities/data/officialSources";
import { setVariantData } from "@/entities/lookup/variantData";
import { UnitDetailsCard } from "./UnitDetailsCard";

afterEach(() => {
  setVariantData(null);
  cleanup();
});

describe("UnitDetailsCard - PAX mark on changed units", () => {
  it("marks a PAX-changed unit", () => {
    setVariantData({
      variants: [PAX_CONTENT_SET],
      badges: {},
      entries: {
        units: {
          infantry2: {
            id: "infantry2",
            name: "Infantry II (PAX)",
            ability: "PAX ability.",
          },
        },
      },
      decks: {},
    });

    render(<UnitDetailsCard unitId="infantry2" />);

    expect(screen.getByText(/Infantry II \(PAX\)/)).toBeTruthy();
    expect(screen.getByRole("img", { name: "Changed by PAX" })).toBeTruthy();
  });

  it("leaves an unchanged official unit unmarked", () => {
    setVariantData({
      variants: [PAX_CONTENT_SET],
      badges: {},
      entries: { units: {} },
      decks: {},
    });

    render(<UnitDetailsCard unitId="fighter" />);

    expect(screen.getByText(/^Fighter I$/)).toBeTruthy();
    expect(screen.queryByRole("img", { name: "Changed by PAX" })).toBeNull();
  });
});

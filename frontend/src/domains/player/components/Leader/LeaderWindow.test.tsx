import { render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import { setVariantData } from "@/entities/lookup/variantData";
import { LeaderChip } from "./LeaderChip";
import { PAX_CONTENT_SET } from "@/entities/data/officialSources";

/*
 * A PAX leader shows its own timing window once (T-0210). `/variant-data` serves the card's
 * window in `abilityWindow` and the effect alone in `abilityText`; the popover prints the window
 * as the section label and the text below it. The old data kept the official window AND repeated
 * the PAX one at the start of the text, so I48S showed two windows.
 *
 * The fixture is the payload the engine now sends for I48S; a payload with the window repeated
 * in the text fails here (two matches).
 */
const WINDOW = "After a player's BOMBARDMENT roll destroys 1 or more ground forces:";
const TEXT =
  "You may exhaust this card to allow that player to remove 2 of their infantry in the active system.";

const I48S = {
  id: "bsp_l1z1xagent",
  faction: "l1z1x",
  type: "agent",
  name: "I48S",
  title: "Enhancer Prodigy",
  abilityWindow: WINDOW,
  abilityText: TEXT,
  unlockCondition: "Always Unlocked",
  source: "black_spectrum",
  variantSource: "black_spectrum",
};

afterEach(() => setVariantData(null));

describe("PAX leader popover", () => {
  it("shows the PAX window once, not the official one as well", () => {
    setVariantData({
      variants: [PAX_CONTENT_SET],
      badges: { black_spectrum: "BSP" },
      entries: { leaders: { "bsp_l1z1xagent": I48S } },
      decks: {},
    });

    render(
      <LeaderChip
        id="bsp_l1z1xagent"
        type="agent"
        exhausted={false}
        locked={false}
        active
        opened
        onOpenChange={() => {}}
      />,
    );

    expect(screen.getAllByText(WINDOW)).toHaveLength(1);
    expect(screen.getByText(TEXT)).toBeInTheDocument();
    expect(screen.queryByText("After a player activates a system:")).not.toBeInTheDocument();
  });
});

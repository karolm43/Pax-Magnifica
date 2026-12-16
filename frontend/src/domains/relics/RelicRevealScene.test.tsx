/*
 * The reveal scene shows the exact Shard of the Throne copy that was drawn (T-0245): the
 * backend puts the copy number in `relicReveal.copy`, the scene resolves that copy's own
 * name and lore.
 */
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { setVariantData } from "@/entities/lookup/variantData";
import { RelicRevealScene } from "./RelicRevealScene";
import styles from "./RelicReveal.module.css";
import { PAX_CONTENT_SET } from "@/entities/data/officialSources";

afterEach(() => {
  cleanup();
  setVariantData(null);
});

describe("RelicRevealScene - relic copies (T-0245)", () => {
  it("names and explains the physical copy from the reveal", () => {
    setVariantData({
      variants: [PAX_CONTENT_SET],
      badges: {},
      // The Absol shard copies are not in the (official-only) frontend mirrors; in a
      // PAX game their entries arrive with `/variant-data`, as here (T-0405).
      entries: {
        relics: {
          absol_shardofthethrone1: {
            alias: "absol_shardofthethrone1",
            name: "Shard of the Throne (1)",
            text: "x",
            source: "absol",
          },
          absol_shardofthethrone2: {
            alias: "absol_shardofthethrone2",
            name: "Shard of the Throne (2)",
            text: "x",
            source: "absol",
          },
          absol_shardofthethrone3: {
            alias: "absol_shardofthethrone3",
            name: "Shard of the Throne (3)",
            text: "x",
            source: "absol",
          },
        },
      },
      decks: { relic: ["codex", "shard", "shard", "shard"] },
      relic_copies: {
        shard: [
          "absol_shardofthethrone1",
          "absol_shardofthethrone2",
          "absol_shardofthethrone3",
        ],
      },
    });
    render(
      <RelicRevealScene
        reveal={{ seq: 1, playerId: "p1", relicId: "shard", source: "deck", copy: 3 }}
        who="Sol Table"
        rgb="255 0 0"
        names={{}}
        onClose={() => {}}
      />,
    );
    expect(
      screen.getByRole("dialog", { name: "Relic revealed: Shard of the Throne (3)" }),
    ).toBeTruthy();
    expect(screen.getByText(/Old Winnaran chronicles/)).toBeTruthy();
  });

  // T-0529: the reveal rides the shared scene shell, so the audit's `centred` check can measure
  // it (`data-fullscreen-overlay` on the shell popup, the stage as its panel child) and
  // useBlockingScene keeps holding strategy windows back (`data-blocking-scene`).
  it("renders on the scene shell with both markers, the relic layer and OK still closing", () => {
    const onClose = vi.fn();
    render(
      <RelicRevealScene
        reveal={{ seq: 1, playerId: "p1", relicId: null, source: "deck" }}
        who="Sol Table"
        rgb="255 0 0"
        names={{}}
        onClose={onClose}
      />,
    );
    const dialog = screen.getByRole("dialog", { name: "Sol Table gains a relic" });
    expect(dialog).toHaveAttribute("data-fullscreen-overlay");
    expect(dialog).toHaveAttribute("data-blocking-scene");
    expect(dialog.style.getPropertyValue("--scene-z")).toBe("var(--z-relic-reveal)");
    // The panel the audit measures: the stage is the shell's first (content) child; the only
    // other child is the shell's zero-height MoreBelow cue anchor.
    expect(dialog.firstElementChild?.className.split(" ")).toContain(styles.stage);

    // T-0529 attempt 2: focus on open matches the pre-shell scene, where OK carried autoFocus.
    expect(screen.getByRole("button", { name: "OK" })).toBe(document.activeElement);

    fireEvent.click(screen.getByRole("button", { name: "OK" }));
    expect(onClose).toHaveBeenCalledTimes(1);
  });
});

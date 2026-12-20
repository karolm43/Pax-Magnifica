/*
 * The Components library card grid. Every title row has to be the same height: a card whose
 * name row carries the PAX mark (a 22 px disc) must not push its header taller than a card
 * without one, or neighbouring grid cards stop lining up (user report 2026-12-07).
 */
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { cleanup, render, within } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import { PAX_CONTENT_SET } from "@/entities/data/officialSources";
import { setVariantData } from "@/entities/lookup/variantData";
import type { PoolGroup } from "@/domains/cards/model/cardPoolBrowser";
import { CardPoolBrowser } from "./CardPoolBrowser";
import styles from "./CardPoolBrowser.module.css";

/** Two relics: only the first has a PAX variant entry, so only it gets the mark. */
const GROUPS: PoolGroup[] = [
  {
    title: "Relics",
    entries: [
      { alias: "shard", name: "Shard of the Throne", text: "x", paxCategory: "relics" },
      { alias: "thetriad", name: "The Triad", text: "y", paxCategory: "relics" },
    ],
  },
];

const css = readFileSync(resolve(__dirname, "CardPoolBrowser.module.css"), "utf8").replace(
  /\/\*[\s\S]*?\*\//g,
  "",
);

afterEach(() => {
  setVariantData(null);
  cleanup();
});

describe("CardPoolBrowser - one header height with and without the PAX mark", () => {
  it("uses the shared header class and the reserved header height", () => {
    setVariantData({
      variants: [PAX_CONTENT_SET],
      badges: {},
      entries: {
        relics: { shard: { alias: "shard", text: "PAX text", variantSource: "absol" } },
      },
      decks: {},
    });

    const { container } = render(<CardPoolBrowser groups={GROUPS} />);
    const headers = [...container.querySelectorAll("header")];
    expect(headers).toHaveLength(2);
    const [marked, plain] = headers;

    expect(within(marked).getByRole("img", { name: "Changed by PAX" })).toBeTruthy();
    expect(within(plain).queryByRole("img")).toBeNull();

    // Same class both ways, and that class is the shared header with the reserved height.
    expect(marked.className).toBe(plain.className);
    expect(marked.classList.contains(styles.header)).toBe(true);

    const headerRule = css.match(/\.header\s*\{([^}]*)\}/)?.[1] ?? "";
    expect(headerRule).toContain("--card-header-min: 35px");
    expect(headerRule).toContain("min-height: var(--card-header-min)");
  });
});

describe("CardPoolBrowser - multi-copy lore", () => {
  it("renders each copy's lore as its own paragraph", () => {
    const groups: PoolGroup[] = [
      {
        title: "Frontier exploration",
        entries: [
          {
            alias: "ed1",
            name: "Enigmatic Device",
            text: "x",
            copies: 2,
            flavor: "First lore\n\nSecond lore",
          },
        ],
      },
    ];
    const { container } = render(<CardPoolBrowser groups={groups} />);
    const flavor = container.querySelector(`.${styles.flavor}`);
    expect(flavor).not.toBeNull();
    const paragraphs = [...(flavor?.querySelectorAll("p") ?? [])];
    expect(paragraphs.map((p) => p.textContent)).toEqual([
      "First lore",
      "Second lore",
    ]);
  });
});

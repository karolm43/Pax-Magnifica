import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import type { Activity } from "@/api/useBoardEditor";
import { setVariantData } from "@/entities/lookup/variantData";
import { resolvePlanetName } from "../GameEventPanel/eventFormatting";
import { describeActivity, type ActivityContext } from "./describeActivity";
import { PAX_CONTENT_SET } from "@/entities/data/officialSources";

// T-0551 (R60 60.7): one named feed line per DS legendary use - the planet whose card was
// exhausted, what it did and the system(s) it landed in (Domna's move nets to zero in the
// plain unit totals, so the fact carries both systems).
const ctx: ActivityContext = {
  players: {
    p1: { faction: "sol", color: "red", display_name: "Red", is_bot: false },
  },
  systemName: (pos) => `System ${pos}`,
  systemHint: () => "",
};

type EntryOverrides = Omit<Partial<Activity>, "facts"> & { facts?: unknown };

function activity(overrides: EntryOverrides): Activity {
  return {
    kind: "misc",
    action: "update",
    actor_id: "p1",
    target_id: null,
    subject: null,
    detail: null,
    round: 3,
    phase: "action",
    facts: [],
    ...overrides,
  } as unknown as Activity;
}

function renderEntry(entry: Activity): HTMLElement {
  const view = describeActivity(entry, ctx);
  render(
    <>
      <h1 data-testid="headline">{view.headline}</h1>
      {view.facts.map((f) => (
        <div key={f.key}>{f.text}</div>
      ))}
    </>,
  );
  return screen.getByTestId("headline");
}

// T-0602: in a PAX game `/variant-data` sends the five DS legendary planets; the feed
// names the ability and hovers its card text. Fields copied from assets/planets/<id>.json.
function seedDsPlanets() {
  setVariantData({
    variants: [PAX_CONTENT_SET],
    badges: {},
    entries: {
      planets: {
        domna: {
          id: "domna",
          tileId: "d104",
          name: "Domna",
          aliases: ["domna", "dom"],
          resources: 2,
          influence: 1,
          planetType: "HAZARDOUS",
          legendaryAbilityName: "Fractal Gate",
          legendaryAbilityText:
            "You may exhaust this card at the end of your turn to remove 1 of your ships from the game board and place that unit in an adjacent system that does not contain another player's ships.",
          source: "uncharted_space",
        },
        silence: {
          id: "silence",
          tileId: "d100",
          name: "Silence",
          aliases: ["silence"],
          resources: 2,
          influence: 2,
          planetType: "INDUSTRIAL",
          legendaryAbilityName: "Imperial Salvage Yard",
          legendaryAbilityText:
            "You may exhaust this card at the end of your turn to place 1 cruiser from your reinforcements in any system that contains 1 or more of your ships.",
          source: "uncharted_space",
        },
        echo: {
          id: "echo",
          tileId: "d101",
          name: "Echo",
          aliases: ["echo", "ech"],
          resources: 1,
          influence: 2,
          planetType: "HAZARDOUS",
          legendaryAbilityName: "Bi-Phasic Generators",
          legendaryAbilityText:
            "You may exhaust this card at the end of your turn to place 1 frontier token in a system that does not contain a planet.",
          source: "uncharted_space",
        },
        prism: {
          id: "prism",
          tileId: "d103",
          name: "Prism",
          aliases: ["prism", "pris"],
          resources: 0,
          influence: 3,
          planetType: "INDUSTRIAL",
          legendaryAbilityName: "Mystic Library",
          legendaryAbilityText:
            "You may exhaust this card at the end of your turn and purge a non-faction, non-unit upgrade technology you own to gain 1 technology with the same number of prerequisites.",
          source: "uncharted_space",
        },
        tarrock: {
          id: "tarrock",
          tileId: "d102",
          name: "Tarrock",
          aliases: ["tarrock", "tar", "tarr"],
          resources: 3,
          influence: 0,
          planetType: "INDUSTRIAL",
          legendaryAbilityName: "Council Black Site",
          legendaryAbilityText:
            "After an agenda is revealed, you may exhaust this card to predict aloud an outcome of that agenda. If your prediction is correct, draw 1 secret objective.",
          source: "uncharted_space",
        },
      },
    },
    decks: {},
  });
}

afterEach(() => {
  cleanup();
  setVariantData(null);
});

describe("describeActivity — DS legendary abilities (T-0551)", () => {
  it("Silence places a cruiser in a named system", () => {
    const headline = renderEntry(
      activity({
        facts: [
          {
            type: "legendary_ability",
            player_id: "p1",
            value: "silence",
            detail: "cruiser",
            position: "102",
            units: { cruiser: 1 },
          },
        ],
      }),
    );
    expect(headline).toHaveTextContent("used Silence: placed 1 cruiser in System 102");
  });

  it("Echo places a frontier token in a named system", () => {
    const headline = renderEntry(
      activity({
        facts: [
          {
            type: "legendary_ability",
            player_id: "p1",
            value: "echo",
            detail: "frontier_token",
            position: "103",
          },
        ],
      }),
    );
    expect(headline).toHaveTextContent("used Echo: placed a frontier token in System 103");
  });

  it("Prism purges one technology and gains another (T-0552)", () => {
    const headline = renderEntry(
      activity({
        facts: [
          {
            type: "legendary_ability",
            player_id: "p1",
            value: "prism",
            detail: "md|sr",
          },
        ],
      }),
    );
    expect(headline).toHaveTextContent(/purged/);
    expect(headline).toHaveTextContent(/gained/);
  });

  it("Tarrock predicts an outcome aloud (T-0552)", () => {
    const headline = renderEntry(
      activity({
        facts: [
          {
            type: "legendary_ability",
            player_id: "p1",
            value: "tarrock",
            detail: "for",
          },
        ],
      }),
    );
    expect(headline).toHaveTextContent("used Tarrock: predicted For");
  });

  it("Tarrock's correct prediction drew a secret objective (T-0552)", () => {
    const headline = renderEntry(
      activity({
        facts: [
          {
            type: "tarrock_result",
            player_id: "p1",
            value: "tarrock",
            detail: "for",
            delta: 1,
          },
        ],
      }),
    );
    expect(headline).toHaveTextContent(/correct/);
    expect(headline).toHaveTextContent(/secret objective/);
  });

  it("Tarrock's wrong prediction drew nothing (T-0552)", () => {
    const headline = renderEntry(
      activity({
        facts: [
          {
            type: "tarrock_result",
            player_id: "p1",
            value: "tarrock",
            detail: "for",
            delta: 0,
          },
        ],
      }),
    );
    expect(headline).toHaveTextContent(/wrong/);
  });

  it("Domna moves one ship from the source system to the destination", () => {
    const headline = renderEntry(
      activity({
        facts: [
          {
            type: "legendary_ability",
            player_id: "p1",
            value: "domna",
            detail: "destroyer",
            source_position: "101",
            position: "104",
            units: { destroyer: 1 },
          },
        ],
      }),
    );
    expect(headline).toHaveTextContent(
      "used Domna: moved 1 destroyer from System 101 to System 104",
    );
  });
});

describe("describeActivity — DS legendary ability names from variant data (T-0602)", () => {
  it("names Fractal Gate on a Domna move", () => {
    seedDsPlanets();
    const headline = renderEntry(
      activity({
        facts: [
          {
            type: "legendary_ability",
            player_id: "p1",
            value: "domna",
            detail: "destroyer",
            source_position: "101",
            position: "104",
            units: { destroyer: 1 },
          },
        ],
      }),
    );
    expect(headline).toHaveTextContent(
      "used Fractal Gate (Domna): moved 1 destroyer from System 101 to System 104",
    );
  });

  it("names Imperial Salvage Yard on a Silence placement", () => {
    seedDsPlanets();
    const headline = renderEntry(
      activity({
        facts: [
          {
            type: "legendary_ability",
            player_id: "p1",
            value: "silence",
            detail: "cruiser",
            position: "102",
            units: { cruiser: 1 },
          },
        ],
      }),
    );
    expect(headline).toHaveTextContent(
      "used Imperial Salvage Yard (Silence): placed 1 cruiser in System 102",
    );
  });

  it("names Bi-Phasic Generators on an Echo frontier token", () => {
    seedDsPlanets();
    const headline = renderEntry(
      activity({
        facts: [
          {
            type: "legendary_ability",
            player_id: "p1",
            value: "echo",
            detail: "frontier_token",
            position: "103",
          },
        ],
      }),
    );
    expect(headline).toHaveTextContent(
      "used Bi-Phasic Generators (Echo): placed a frontier token in System 103",
    );
  });

  it("names Mystic Library on a Prism purge/gain", () => {
    seedDsPlanets();
    const headline = renderEntry(
      activity({
        facts: [
          {
            type: "legendary_ability",
            player_id: "p1",
            value: "prism",
            detail: "md|sr",
          },
        ],
      }),
    );
    expect(headline).toHaveTextContent(
      "used Mystic Library (Prism): purged",
    );
    expect(headline).toHaveTextContent(/gained/);
  });

  it("names Council Black Site on a Tarrock prediction", () => {
    seedDsPlanets();
    const headline = renderEntry(
      activity({
        facts: [
          {
            type: "legendary_ability",
            player_id: "p1",
            value: "tarrock",
            detail: "for",
          },
        ],
      }),
    );
    expect(headline).toHaveTextContent(
      "used Council Black Site (Tarrock): predicted For",
    );
  });

  it("the rendered feed line's ability target hovers with its planet and card text", async () => {
    seedDsPlanets();
    renderEntry(
      activity({
        facts: [
          {
            type: "legendary_ability",
            player_id: "p1",
            value: "domna",
            detail: "destroyer",
            source_position: "101",
            position: "104",
            units: { destroyer: 1 },
          },
        ],
      }),
    );
    const targets = screen
      .getAllByText("Fractal Gate")
      .filter((el) => el.tagName === "I");
    expect(targets.length).toBeGreaterThan(0);
    const target = targets[0];
    expect(target).toHaveAttribute("tabindex", "0");
    fireEvent.focus(target);
    expect(await screen.findByText("Planet ability · Domna")).toBeInTheDocument();
    expect(await screen.findByText(/remove 1 of your ships/)).toBeInTheDocument();
  });

  it("resolvePlanetName resolves a variant planet whose name differs from prettifyId", () => {
    // Without the variant lookup, prettifyId would produce "DS Shattered Gate".
    expect(resolvePlanetName("ds_shattered_gate")).toBe("DS Shattered Gate");
    setVariantData({
      variants: [PAX_CONTENT_SET],
      badges: {},
      entries: {
        planets: {
          ds_shattered_gate: {
            id: "ds_shattered_gate",
            name: "The Shattered Gate",
            aliases: ["ds_shattered_gate"],
            resources: 1,
            influence: 2,
            source: "uncharted_space",
          },
        },
      },
      decks: {},
    });
    expect(resolvePlanetName("ds_shattered_gate")).toBe("The Shattered Gate");
  });

  it("keeps the old planet-only line without variant data", () => {
    const headline = renderEntry(
      activity({
        facts: [
          {
            type: "legendary_ability",
            player_id: "p1",
            value: "domna",
            detail: "destroyer",
            source_position: "101",
            position: "104",
            units: { destroyer: 1 },
          },
        ],
      }),
    );
    expect(headline).toHaveTextContent(
      "used Domna: moved 1 destroyer from System 101 to System 104",
    );
    expect(headline).not.toHaveTextContent("Fractal Gate");
  });
});

import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import type { Activity } from "@/api/useBoardEditor";
import { setVariantData } from "@/entities/lookup/variantData";
import { describeActivity, type ActivityContext } from "./describeActivity";
import { PAX_CONTENT_SET } from "@/entities/data/officialSources";

const ctx: ActivityContext = {
  players: {
    p1: { faction: "sol", color: "red", display_name: "Jace", is_bot: false },
  },
  systemName: (pos) => `System ${pos}`,
  systemHint: () => "",
};

function activity(facts: Activity["facts"]): Activity {
  return {
    kind: "misc",
    action: "update",
    actor_id: "p1",
    target_id: null,
    subject: null,
    detail: null,
    round: 1,
    phase: "action",
    facts,
  } as Activity;
}

function renderFacts(facts: Activity["facts"]) {
  const described = describeActivity(activity(facts), ctx);
  render(
    <>
      {described.facts.map((f) => (
        <div key={f.key}>{f.text}</div>
      ))}
    </>
  );
  return described.facts;
}

describe("describeActivity — relic facts (T-0120)", () => {
  afterEach(() => {
    cleanup();
    setVariantData(null);
  });

  it("names the physical copy of a Shard of the Throne (T-0245)", () => {
    setVariantData({
      variants: [PAX_CONTENT_SET],
      badges: {},
      // The Absol shard copies are not in the (official-only) frontend mirrors;
      // in a PAX game their entries arrive with `/variant-data`, as here (T-0405).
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
    renderFacts([
      {
        type: "relic",
        player_id: "p1",
        value: "shard",
        detail: "gained",
        delta: null,
        copy_number: 2,
      },
    ]);
    expect(screen.getByText(/gained relic/)).toBeInTheDocument();
    expect(screen.getByText("Shard of the Throne (2)")).toBeInTheDocument();
  });

  it("names an exhausted relic", () => {
    renderFacts([
      { type: "relic", player_id: "p1", value: "codex", detail: "exhausted", delta: null },
    ]);
    expect(screen.getByText(/exhausted relic/)).toBeInTheDocument();
  });

  it("names a readied relic", () => {
    renderFacts([{ type: "relic", player_id: "p1", value: "codex", detail: "ready", delta: null }]);
    expect(screen.getByText(/readied relic/)).toBeInTheDocument();
  });

  it("describes a card placed next to the board, not a loss (T-0187)", () => {
    renderFacts([
      {
        type: "relic",
        player_id: "p1",
        value: "absol_luxarchtreatise",
        detail: "placed",
        delta: null,
      },
    ]);
    expect(screen.getByText(/placed relic/)).toBeInTheDocument();
    expect(screen.getByText(/next to the board/)).toBeInTheDocument();
    expect(screen.queryByText(/lost relic/)).toBeNull();
  });

  it("names a placed card purged at the end of the action (T-0187)", () => {
    renderFacts([
      {
        type: "relic",
        player_id: "p1",
        value: "absol_luxarchtreatise",
        detail: "purged",
        delta: null,
      },
    ]);
    expect(screen.getByText(/purged relic/)).toBeInTheDocument();
  });

  it("names the PAX Dominus Orb when it supplied the one-ship +1", () => {
    renderFacts([
      {
        type: "gravity_drive",
        player_id: "p1",
        value: "cruiser",
        detail: "relics:dominusorb",
        delta: null,
      },
    ]);
    expect(document.body).toHaveTextContent(/used Dominus Orb on a Cruiser/);
  });
});

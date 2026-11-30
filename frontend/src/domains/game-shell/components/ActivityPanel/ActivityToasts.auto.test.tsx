import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import type { Activity, ActivityEntry } from "@/api/useBoardEditor";
import { shouldToast } from "./ActivityToasts";
import { describeActivity, type ActivityContext } from "./describeActivity";

const ctx: ActivityContext = {
  players: { p1: { faction: "sol", color: "blue", display_name: "Ala", is_bot: false } },
  systemName: (pos) => pos,
  systemHint: () => "",
};

const entry = (facts: Activity["facts"], actor: string | null = "p1"): ActivityEntry =>
  ({
    seq: 3,
    is_current: true,
    created_at: null,
    activity: {
      kind: "combat",
      action: "update",
      actor_id: actor,
      target_id: null,
      subject: null,
      detail: null,
      round: 1,
      phase: "action",
      facts,
    },
  }) as unknown as ActivityEntry;

const secret = { type: "secret_scored", player_id: "p1", value: "dyp", detail: null };

describe("effects the engine resolved itself are told to everyone", () => {
  it("toasts a card reveal also for the player concerned", () => {
    const notBot = () => false;
    const reveal = [{ type: "card_revealed", player_id: "p1", value: "crf1", detail: "discarded" }];
    expect(shouldToast(entry(reveal as Activity["facts"]), "p1", notBot, true)).toBe(true);
  });

  it("a secret is only ever scored by its holder's click: no toast for the scorer", () => {
    // RULES.md 41.5: the engine never scores action/agenda secrets itself.
    const notBot = () => false;
    expect(shouldToast(entry([secret] as Activity["facts"]), "p1", notBot, true)).toBe(false);
    const view = describeActivity(entry([secret] as Activity["facts"]).activity, ctx);
    render(<div>{view.facts.map((f) => <p key={f.key}>{f.text}</p>)}</div>);
    const line = screen.getByText(/scored secret/);
    expect(line).not.toHaveTextContent(/automatically/);
    expect(line).not.toHaveTextContent(/\bdyp\b/);
  });
});

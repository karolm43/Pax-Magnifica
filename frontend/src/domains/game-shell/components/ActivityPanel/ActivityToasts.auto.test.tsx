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

const auto = { type: "secret_scored", player_id: "p1", value: "dyp", detail: "auto" };

describe("effects the engine resolved itself are told to everyone", () => {
  it("toasts an automatic secret objective and a card reveal also for the player concerned", () => {
    const notBot = () => false;
    expect(shouldToast(entry([auto] as Activity["facts"]), "p1", notBot, true)).toBe(true);
    const reveal = [{ type: "card_revealed", player_id: "p1", value: "crf1", detail: "discarded" }];
    expect(shouldToast(entry(reveal as Activity["facts"]), "p1", notBot, true)).toBe(true);
    // A secret scored by the player's own click stays out of their own toasts.
    const manual = [{ ...auto, detail: null }];
    expect(shouldToast(entry(manual as Activity["facts"]), "p1", notBot, true)).toBe(false);
  });

  it("the feed says the secret was scored automatically, by its full name", () => {
    const view = describeActivity(entry([auto] as Activity["facts"]).activity, ctx);
    render(<div>{view.facts.map((f) => <p key={f.key}>{f.text}</p>)}</div>);
    const line = screen.getByText(/scored secret/);
    expect(line).toHaveTextContent(/automatically \(its condition was just met\)/);
    expect(line).not.toHaveTextContent(/\bdyp\b/);
  });
});

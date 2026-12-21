import { afterEach, describe, expect, it, vi } from "vitest";
import type { Activity, ActivityFactType } from "@/api/useBoardEditor";
import {
  ACTIVITY_ACTIONS,
  ACTIVITY_FACT_TYPES,
  type ActivityAction,
} from "@/entities/data/activity.gen";
import { describeActivity, type ActivityContext } from "./describeActivity";

const ctx: ActivityContext = {
  players: {},
  systemName: (pos) => `System ${pos}`,
  systemHint: () => "",
};

function minimalActivity(
  action: ActivityAction,
  facts: Activity["facts"] = [],
): Activity {
  return {
    kind: "misc",
    action,
    actor_id: null,
    target_id: null,
    subject: null,
    detail: null,
    round: 1,
    phase: "action",
    facts,
  };
}

describe("describeActivity — generated vocabularies are exhaustive (T-0823)", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("every generated fact type reaches a real case", () => {
    const error = vi.spyOn(console, "error").mockImplementation(() => {});
    for (const type of ACTIVITY_FACT_TYPES) {
      const entry = minimalActivity("update", [
        { type, player_id: null, value: null, delta: null, detail: null },
      ]);
      describeActivity(entry, ctx);
      expect(error, `fact type ${type} hit the fallback`).not.toHaveBeenCalled();
    }
  });

  it("every generated action reaches a real headline case", () => {
    const error = vi.spyOn(console, "error").mockImplementation(() => {});
    for (const action of ACTIVITY_ACTIONS) {
      describeActivity(minimalActivity(action), ctx);
      expect(error, `action ${action} hit the fallback`).not.toHaveBeenCalled();
    }
  });

  it("an unknown fact type logs once and renders a neutral fallback chip", () => {
    const error = vi.spyOn(console, "error").mockImplementation(() => {});
    // @ts-expect-error — deliberately outside the vocabulary (e.g. an old save)
    const unknownType: ActivityFactType = "old_save_fact";
    const entry = minimalActivity("game.start", [
      { type: unknownType, player_id: null, value: null, delta: null, detail: null },
    ]);
    const view = describeActivity(entry, ctx);
    describeActivity(entry, ctx);

    expect(error).toHaveBeenCalledTimes(1);
    expect(view.facts).toHaveLength(1);
    expect(view.facts[0]).toMatchObject({ tone: "info", text: "Old Save Fact" });
  });

  it("an unknown action logs once and renders the prettified fallback headline", () => {
    const error = vi.spyOn(console, "error").mockImplementation(() => {});
    // @ts-expect-error — deliberately outside the vocabulary (e.g. an old save)
    const unknownAction: ActivityAction = "old_save_action";
    const entry = minimalActivity(unknownAction);
    const view = describeActivity(entry, ctx);
    describeActivity(entry, ctx);

    expect(error).toHaveBeenCalledTimes(1);
    expect(view.headline).toBe("Old Save Action");
  });
});

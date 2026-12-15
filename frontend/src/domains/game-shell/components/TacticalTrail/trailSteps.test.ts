import { describe, expect, it } from "vitest";
import { buildTrail, selectTrail, type TrailGameState } from "./trailSteps";

const base = (over: Partial<TrailGameState> = {}): TrailGameState => ({
  phase: "action",
  activeSystem: "101",
  tacticalStep: "MOVEMENT",
  tacticalMoved: false,
  activeInvasion: null,
  pendingWindow: null,
  activeCombat: null,
  invasionResolved: false,
  ...over,
});

const subStatuses = (subs: { key: string; status: string }[]) =>
  Object.fromEntries(subs.map((s) => [s.key, s.status]));

describe("buildTrail phases", () => {
  it("ticks finished phases, lights the current one and leaves later ones upcoming", () => {
    const trail = buildTrail(base({ phase: "action" }));
    expect(trail.phases.map((p) => [p.key, p.status])).toEqual([
      ["strategy", "done"],
      ["action", "active"],
      ["status", "upcoming"],
      ["agenda", "upcoming"],
    ]);
  });
});

describe("buildTrail tactical steps", () => {
  it("has no steps without an active system", () => {
    const trail = buildTrail(base({ activeSystem: null, tacticalStep: null }));
    expect(trail.steps).toBeNull();
    expect(trail.phases.find((p) => p.key === "action")?.status).toBe("active");
  });

  it("MOVEMENT with no ships moved: Activation done, Movement current, Move ships current", () => {
    const trail = buildTrail(base({ tacticalStep: "MOVEMENT", tacticalMoved: false }));
    const steps = trail.steps!;
    expect(steps.map((s) => s.key)).toEqual([
      "ACTIVATION",
      "MOVEMENT",
      "SPACE_COMBAT",
      "INVASION",
      "PRODUCTION",
    ]);
    expect(steps.find((s) => s.key === "ACTIVATION")?.status).toBe("done");
    const movement = steps.find((s) => s.key === "MOVEMENT")!;
    expect(movement.status).toBe("active");
    expect(movement.subs?.map((s) => [s.label, s.status])).toEqual([
      ["Move ships", "active"],
      ["Space cannon offense", "upcoming"],
    ]);
    expect(steps.find((s) => s.key === "SPACE_COMBAT")?.status).toBe("upcoming");
  });

  it("SPACE_CANNON is Movement's 'Space cannon offense' sub-step, not a main step", () => {
    const trail = buildTrail(
      base({ tacticalStep: "SPACE_CANNON", tacticalMoved: true }),
    );
    const steps = trail.steps!;
    expect(steps.map((s) => s.key)).not.toContain("SPACE_CANNON");
    const movement = steps.find((s) => s.key === "MOVEMENT")!;
    expect(movement.status).toBe("active");
    expect(subStatuses(movement.subs ?? [])).toEqual({
      MOVEMENT: "done",
      SPACE_CANNON: "active",
    });
    expect(movement.subs?.find((s) => s.key === "SPACE_CANNON")?.label).toBe(
      "Space cannon offense",
    );
    expect(steps.find((s) => s.key === "SPACE_COMBAT")?.status).toBe("upcoming");
  });

  it("INVASION at GROUND_COMBAT: Invasion current, Ground combat current, earlier subs done", () => {
    const trail = buildTrail(
      base({
        tacticalStep: "INVASION",
        activeInvasion: { phase: "GROUND_COMBAT" },
      }),
    );
    const steps = trail.steps!;
    expect(steps.find((s) => s.key === "ACTIVATION")?.status).toBe("done");
    expect(steps.find((s) => s.key === "SPACE_COMBAT")?.status).toBe("done");
    const invasion = steps.find((s) => s.key === "INVASION")!;
    expect(invasion.status).toBe("active");
    expect(subStatuses(invasion.subs ?? [])).toEqual({
      BOMBARDMENT: "done",
      COMMIT: "done",
      SPACE_CANNON_DEFENSE: "done",
      GROUND_COMBAT: "active",
      ESTABLISH: "upcoming",
    });
    expect(invasion.subs?.map((s) => s.label)).toEqual([
      "Bombardment",
      "Commit ground forces",
      "Space cannon defense",
      "Ground combat",
      "Establish control",
    ]);
  });

  it("PRODUCTION: earlier steps are done or skipped, Production is current", () => {
    const trail = buildTrail(
      base({
        tacticalStep: "PRODUCTION",
        tacticalMoved: true,
        invasionResolved: true,
      }),
    );
    const steps = trail.steps!;
    const production = steps.find((s) => s.key === "PRODUCTION")!;
    expect(production.status).toBe("active");
    expect(production.subs).toBeUndefined();
    for (const step of steps.slice(0, -1)) {
      expect(["done", "skipped"]).toContain(step.status);
    }
    expect(steps.find((s) => s.key === "MOVEMENT")?.status).toBe("done");
    expect(steps.find((s) => s.key === "SPACE_COMBAT")?.status).toBe("skipped");
    expect(steps.find((s) => s.key === "INVASION")?.status).toBe("done");
  });

  it("every step and sub-step carries a rule sentence as its tooltip", () => {
    const trail = buildTrail(
      base({ tacticalStep: "INVASION", activeInvasion: { phase: "COMMIT" } }),
    );
    for (const step of trail.steps ?? []) {
      expect(step.tip.length).toBeGreaterThan(0);
      for (const sub of step.subs ?? []) {
        expect(sub.tip.length).toBeGreaterThan(0);
      }
    }
  });
});

describe("selectTrail compact mode", () => {
  it("keeps the whole trail when space is wide", () => {
    const trail = buildTrail(
      base({ tacticalStep: "INVASION", activeInvasion: { phase: "GROUND_COMBAT" } }),
    );
    expect(selectTrail(trail, false)).toBe(trail);
  });

  it("collapses earlier phases and steps to the current step group and its sub-steps", () => {
    const trail = buildTrail(
      base({ tacticalStep: "INVASION", activeInvasion: { phase: "GROUND_COMBAT" } }),
    );
    const compact = selectTrail(trail, true);
    expect(compact.phases.map((p) => p.key)).toEqual(["action"]);
    expect(compact.steps?.map((s) => s.key)).toEqual(["INVASION"]);
    const invasion = compact.steps![0];
    expect(invasion.status).toBe("active");
    expect(invasion.subs?.map((s) => s.key)).toEqual([
      "BOMBARDMENT",
      "COMMIT",
      "SPACE_CANNON_DEFENSE",
      "GROUND_COMBAT",
      "ESTABLISH",
    ]);
    expect(invasion.subs?.find((s) => s.key === "GROUND_COMBAT")?.status).toBe(
      "active",
    );
  });

  it("keeps the current step and both Movement sub-steps while Movement is current", () => {
    const trail = buildTrail(
      base({ tacticalStep: "SPACE_CANNON", tacticalMoved: true }),
    );
    const compact = selectTrail(trail, true);
    expect(compact.steps?.map((s) => s.key)).toEqual(["MOVEMENT"]);
    expect(compact.steps?.[0].subs?.map((s) => s.key)).toEqual([
      "MOVEMENT",
      "SPACE_CANNON",
    ]);
    expect(
      compact.steps?.[0].subs?.find((s) => s.key === "SPACE_CANNON")?.status,
    ).toBe("active");
  });

  it("collapses the phases to the active phase when no tactical action runs", () => {
    const trail = buildTrail(
      base({ activeSystem: null, tacticalStep: null }),
    );
    const compact = selectTrail(trail, true);
    expect(compact.steps).toBeNull();
    expect(compact.phases.map((p) => p.key)).toEqual(["action"]);
  });
});

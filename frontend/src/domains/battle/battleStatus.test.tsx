import { render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import type { BattleLogEntry, BattleSide, BattleView } from "@/api/useBoardEditor";
import type { WaitReason } from "@/entities/data/types";
import { BattleStatusLine, BattleTrack } from "./BattleStatusLine";
import { battleStatus } from "./battleStatus";

type LiveStep = NonNullable<BattleView["step"]>;

const NAMES: Record<string, string> = {
  sol: "The Federation of Sol",
  mentak: "The Mentak Coalition",
  p1: "The Federation of Sol",
  p2: "The Mentak Coalition",
  p3: "The Emirates of Hacan",
};
const PLAYER_OF: Record<string, string> = { sol: "p1", mentak: "p2" };

const side = (faction: string) =>
  ({ faction, playerId: PLAYER_OF[faction], units: [] }) as unknown as BattleSide;

const battle = (step: LiveStep, extra: Partial<BattleView> = {}): BattleView =>
  ({
    active: true,
    kind: "space",
    round: 1,
    step,
    attacker: side("sol"),
    defender: side("mentak"),
    required: {},
    assigning: null,
    announcing: null,
    retreating: [],
    log: [],
    ...extra,
  }) as unknown as BattleView;

const rolled = (round: number) => ({ phase: "COMBAT", round }) as unknown as BattleLogEntry;

const reason = (playerId: string, reasonCode: string, summary: string): WaitReason => ({
  playerId,
  reasonCode,
  summary,
  blocking: true,
});
/** A pending ability offer, as the engine words it. */
const ability = (playerId: string) =>
  reason(playerId, "decide", "deciding whether to use an ability");

/** The sentence the client of `me` shows (null = host test mode, plays for everyone). */
function line(
  view: BattleView,
  me: string | null,
  reasons: WaitReason[] = [],
  extra: { passed?: boolean; rolling?: boolean } = {},
): string {
  const status = battleStatus({
    view,
    reasons,
    me,
    control: me === null,
    canDecide: (key) => me === null || PLAYER_OF[key] === me,
    nameOf: (key) => NAMES[key],
    playerName: (id) => NAMES[id],
    ...extra,
  });
  if (!status) return "";
  const { unmount } = render(<BattleStatusLine status={status} />);
  const text = screen.getByRole("status").textContent ?? "";
  unmount();
  return text;
}

describe("battle status line", () => {
  it("names the bot that decides on a start-of-combat ability", () => {
    expect(line(battle("TRIGGERS"), "p1", [ability("p2")])).toBe(
      "Waiting for The Mentak Coalition: start-of-combat abilities",
    );
  });

  it("tells the deciding player that it is their move", () => {
    expect(line(battle("TRIGGERS"), "p2", [ability("p2")])).toBe(
      "Your move: start-of-combat abilities",
    );
  });

  it("names the moment of later abilities", () => {
    const view = (round: number, log: BattleLogEntry[]) => battle("TRIGGERS", { round, log });
    expect(line(view(1, [rolled(1)]), "p1", [ability("p2")])).toContain("after the combat roll");
    expect(line(view(2, [rolled(1)]), "p1", [ability("p2")])).toContain("start-of-round");
  });

  it("shows an opponent and a viewer who assigns hits, the assigner what to do", () => {
    const view = battle("ASSIGN", { assigning: "mentak", required: { mentak: 2 } });
    const waiting = "Waiting for The Mentak Coalition: assigning 2 hits";
    expect(line(view, "p1")).toBe(waiting);
    expect(line(view, "p3")).toBe(waiting);
    expect(line(view, "p2")).toBe("Your move: assign 2 hits");
    expect(line(view, null)).toBe("Your move - The Mentak Coalition: assign 2 hits");
  });

  it("waits only for the side that has not rolled", () => {
    expect(line(battle("ROLL"), "p3")).toBe(
      "Waiting for The Federation of Sol, The Mentak Coalition: rolling combat dice",
    );
    expect(line(battle("ROLL", { sideRolls: { sol: [] } }), "p1")).toBe(
      "Waiting for The Mentak Coalition: rolling combat dice",
    );
  });

  it("a reaction window comes before the battle step; a player who passed only waits", () => {
    const react = [
      reason("p1", "react", "may react: combat roll"),
      reason("p2", "react", "may react: combat roll"),
    ];
    expect(line(battle("ROLL"), "p1", react)).toBe("Your move: may react: combat roll");
    expect(line(battle("ROLL"), "p1", react, { passed: true })).toMatch(/^Waiting for /);
  });

  it("is never empty while the battle runs, also without any reason from the engine", () => {
    const steps: LiveStep[] = ["TRIGGERS", "AFB", "ANNOUNCE", "ROLL", "ASSIGN", "RETREAT"];
    for (const kind of ["space", "ground"] as const) {
      for (const step of steps) {
        for (const me of ["p1", "p3", null]) {
          expect(line(battle(step, { kind }), me), `${kind} ${step} ${me}`).not.toBe("");
        }
      }
    }
  });

  it("does not give the next step away while the volley is in flight", () => {
    const view = battle("ASSIGN", { resolving: true, assigning: "mentak", log: [rolled(1)] });
    expect(line(view, "p1", [], { rolling: true })).toBe("Dice are rolling…");
    expect(line(view, "p1")).toBe("Volley in flight…");
  });
});

describe("combat progress line", () => {
  const states = (view: BattleView) => {
    const { unmount } = render(<BattleTrack view={view} />);
    const items = within(screen.getByRole("list", { name: "Combat steps" })).getAllByRole("listitem");
    const result = items.map((li) => `${li.textContent} ${li.dataset.state}`);
    expect(items.filter((li) => li.getAttribute("aria-current") === "step")).toHaveLength(1);
    unmount();
    return result;
  };

  it("marks steps as done, now and next", () => {
    expect(states(battle("ROLL"))).toEqual([
      "Start done",
      "Retreat? done",
      "Roll now",
      "Assign hits next",
    ]);
    expect(states(battle("TRIGGERS"))[0]).toBe("Start now");
  });

  it("never shows more than five steps", () => {
    const barrage = { phase: "AFB", round: 1 } as unknown as BattleLogEntry;
    expect(states(battle("RETREAT", { retreating: ["sol"], log: [barrage, rolled(1)] }))).toEqual([
      "Barrage done",
      "Retreat? done",
      "Roll done",
      "Assign hits done",
      "Withdraw now",
    ]);
  });

  it("ground combat has no retreat; an announced one adds the withdrawal", () => {
    expect(states(battle("ASSIGN", { kind: "ground" }))).toEqual([
      "Start done",
      "Roll done",
      "Assign hits now",
    ]);
    expect(states(battle("ROLL", { retreating: ["sol"] })).at(-1)).toBe("Withdraw next");
  });
});

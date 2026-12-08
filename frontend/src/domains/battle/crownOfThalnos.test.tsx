import { render, renderHook, screen, within } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { BattleLogEntry, BattleRoll, BattleView } from "@/api/useBoardEditor";
import { BattleCenter } from "./BattleCenter";
import { VolleyLayer } from "./BattleVolley";
import { countDice } from "./diceRoll";
import type { Field } from "./flightMath";
import { planVolley, type Flying } from "./manoeuvres";
import { useVolley, type Bolt, type Volley } from "./useBattleFx";

/**
 * T-0229: The Crown of Thalnos (PAX relic) joins the owner's combat rolls with its own entry
 * (`src/core/battle.py` `_CROWN_ENTRY = "crownDice"`, name "The Crown of Thalnos"). Its dice are
 * rolled and labelled like any roll, but no ship on the field fires them - before this fix the
 * planner fell back to an arbitrary ship of the side, so its bolts left a random hull.
 */

const CROWN = "The Crown of Thalnos";

const crownRoll: BattleRoll = {
  baseType: "crownDice",
  asyncId: "crownDice",
  name: CROWN,
  hitsOn: 5,
  modifier: 0,
  dice: [6, 4],
  hits: 1,
};

const cruiserRoll = (dice: number[]): BattleRoll => ({
  baseType: "cruiser",
  asyncId: "ca",
  name: "Cruiser",
  hitsOn: 7,
  modifier: 0,
  dice,
  hits: dice.filter((value) => value >= 7).length,
});

const ENTRY = {
  round: 1,
  phase: "COMBAT",
  rolls: { sol: [cruiserRoll([8, 2]), crownRoll], xxcha: [cruiserRoll([9, 1])] },
  hits: { sol: 3, xxcha: 1 },
  losses: {},
  sustained: {},
} as unknown as BattleLogEntry;

/* --- The planner: a roll entry no ship of the side matches fires nothing ---------------------- */

const FIELD: Field = {
  width: 1880,
  height: 920,
  top: 110,
  bottom: { left: 760, right: 800 },
  plate: { left: 740, right: 1140, top: 250, bottom: 670 },
};

function craft(side: "left" | "right", baseType: string, asyncId: string, i: number): Flying {
  const unit = {
    key: `${side}:${baseType}-${i}`,
    side,
    asyncId,
    baseType,
    size: 80,
    home: { x: side === "left" ? 340 : 1540, y: 300 + i * 110 },
    foot: 50,
    room: 0,
  };
  return { ...unit, at: () => ({ f: 0, l: 0 }) };
}

const bolt = (id: string, baseType: string, hit = true): Bolt => ({
  id,
  from: "left",
  hit,
  baseType,
  shot: 0,
  delayMs: 2400,
});

describe("the Crown of Thalnos roll has no ship source", () => {
  it("plans no shot for a non-unit roll entry, and still fires the real ships", () => {
    const plan = planVolley({
      units: [
        craft("left", "cruiser", "ca", 0),
        craft("left", "fighter", "ff", 0),
        craft("right", "cruiser", "ca", 0),
      ],
      bolts: [
        bolt("ship", "cruiser"),
        bolt("crown", "crownDice"),
        // Any other non-unit entry behaves the same - no `if name ==` on the card.
        bolt("relic", "relic", false),
      ],
      start: 1000,
      field: FIELD,
      seed: 7,
      travel: () => 900,
    });
    expect(plan.shots.map((shot) => shot.bolt.id)).toEqual(["ship"]);
    expect(plan.shots[0].shooter).toBe("left:cruiser-0");
  });

  it("draws no beam for a crownDice bolt when there is no flight plan (reduced motion)", () => {
    const container = drawVolley(volley([bolt("ship", "cruiser"), bolt("crown", "crownDice")]));
    expect(container.querySelectorAll("[data-kind]")).toHaveLength(1);
  });

  it("keeps the relic dice and its label in the volley, but makes no crown bolt", () => {
    vi.useFakeTimers();
    const { result, rerender } = renderHook(({ v }: { v: BattleView }) => useVolley(v), {
      initialProps: { v: battleView([]) },
    });
    rerender({ v: battleView([ENTRY]) });
    const played = result.current[0];
    expect(played.bolts.some((b) => b.baseType === "crownDice")).toBe(false);
    // Both sides fire their cruisers (two dice each); the crown's dice make no bolt.
    expect(played.bolts.filter((b) => b.baseType === "cruiser")).toHaveLength(4);
    // The dice table and the roll table read `rolls`: the relic's dice and name survive.
    expect(played.rolls.left.find((roll) => roll.baseType === "crownDice")?.name).toBe(CROWN);
    expect(countDice(played.rolls.left)).toBe(4);
  });

  it("names the relic roll in the battle window's roll table", () => {
    renderCenter();
    // The last volley table (ASSIGN step) lists every roll entry by its engine name.
    expect(screen.getByLabelText("Last volley").textContent).toContain(CROWN);
  });

  it("marks only the relic's roll entry with the still relic seal and gold dice (T-0230)", () => {
    renderCenter();
    const table = screen.getByLabelText("Last volley");
    const seals = within(table).getAllByRole("img", { name: "Relic roll" });
    expect(seals).toHaveLength(1);
    const line = seals[0].closest("[data-relic-roll]")!;
    expect(line.textContent).toContain(CROWN);
    // Its own two dice carry the signature; the cruiser lines do not.
    expect(line.querySelectorAll('[title="Hit"], [title="Miss"]')).toHaveLength(2);
    expect(table.querySelectorAll("[data-relic-roll]")).toHaveLength(1);
    for (const cruiser of within(table).getAllByText(/Cruiser/)) {
      expect(cruiser.closest("[data-relic-roll]")).toBeNull();
    }
  });
});

function renderCenter() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
      <QueryClientProvider client={client}>
        <BattleCenter
          view={battleView([ENTRY])}
          status={null}
          nameOf={(key) => (key === "sol" ? "Sol" : "Xxcha")}
          colorOf={() => "red"}
          busy={false}
          rolling={false}
          absorbed={0}
          ready={false}
          onAfb={() => {}}
          onRoll={() => {}}
          onAuto={() => {}}
          onClearMarks={() => {}}
          onConfirmAssign={() => {}}
          onClose={() => {}}
          onAnnounce={() => {}}
          onRetreat={() => {}}
          systemLabel={(position) => position}
          onHold={() => {}}
        />
      </QueryClientProvider>,
    );
}

/* --- Helpers ---------------------------------------------------------------------------------- */

const cruiserUnit = {
  baseType: "cruiser",
  asyncId: "ca",
  name: "Cruiser",
  count: 1,
  damaged: 0,
  hitsOn: 7,
  baseHitsOn: 7,
  modifier: 0,
  dicePerUnit: 1,
  totalDice: 1,
  expectedHits: 0.4,
  sustain: false,
  sustainable: 0,
  afbHitsOn: null,
  afbDice: 0,
};

const side = (faction: string) =>
  ({
    faction,
    playerId: faction,
    role: faction === "sol" ? "attacker" : "defender",
    units: [cruiserUnit],
    unitCount: 1,
    totalDice: 1,
    expectedHits: 0.4,
    hp: 1,
  }) as unknown as BattleView["attacker"];

function battleView(log: BattleLogEntry[]): BattleView {
  return {
    active: true,
    kind: "space",
    position: "1",
    planet: null,
    round: 1,
    step: "ASSIGN",
    nebula: false,
    attacker: side("sol"),
    defender: side("xxcha"),
    pendingHits: {},
    required: { sol: 1, xxcha: 0 },
    assigning: null,
    rolls: { sol: [cruiserRoll([8, 2]), crownRoll], xxcha: [cruiserRoll([9, 1])] },
    afb: {},
    log,
    winner: null,
    outcome: null,
    announcing: null,
    retreating: [],
    retreated: {},
    retreatOptions: {},
  } as unknown as BattleView;
}

const volley = (bolts: Bolt[]): Volley => ({
  id: 1,
  phase: "COMBAT",
  bolts,
  rolls: { left: [], right: [] },
  diceMs: 0,
});

/** The battle field first, the volley layer in the next commit (as the app mounts them). */
function drawVolley(v: Volley): HTMLElement {
  function Harness() {
    const ref = useRef<HTMLDivElement>(null);
    const [ready, setReady] = useState(false);
    useEffect(() => setReady(true), []);
    return (
      <div>
        <div ref={ref} data-field>
          <div data-formation="left" />
          <div data-formation="right" />
          <div data-ship-side="left" data-ship-base="cruiser" data-base="ca" />
          <div data-ship-side="right" data-ship-base="cruiser" data-base="ca" />
        </div>
        {ready && <VolleyLayer volley={v} fieldRef={ref} ground={false} flight={null} />}
      </div>
    );
  }
  return render(<Harness />).container;
}

afterEach(() => {
  vi.useRealTimers();
});

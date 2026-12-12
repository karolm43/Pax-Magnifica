import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { fireEvent, render, screen, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import type { PlayerData, StatusObjectiveOption, StatusPhaseData } from "@/entities/data/types";
import { ObjectiveRow, ScoreStep } from "./StatusPhasePanel";

vi.mock("@/shared/ui/CircularFactionIcon", () => ({ CircularFactionIcon: () => null }));

/**
 * An objective not coded for the content set (a PAX card with no logic) is inert: the backend
 * sends `manual: false`, so the row must not claim "confirm manually" (R67 §67.8).
 */
function option(over: Partial<StatusObjectiveOption> = {}): StatusObjectiveOption {
  return {
    key: "raise_fleet",
    progress: null,
    threshold: 0,
    ready: false,
    manual: false,
    spend: null,
    ...over,
  };
}

function show(value: StatusObjectiveOption) {
  return render(
    <ObjectiveRow
      name="Raise a Fleet"
      points={1}
      option={value}
      stage="orange"
      scored={false}
      busy={false}
      onScore={() => {}}
    />,
  );
}

describe("ObjectiveRow manual confirmation", () => {
  it("does not offer manual confirmation for an inert objective", () => {
    show(option());
    expect(screen.queryByText("confirm manually")).toBeNull();
    expect(screen.getByRole("button", { name: "Not yet" })).toBeDisabled();
  });

  it("still offers manual confirmation when the backend marks the objective manual", () => {
    show(option({ manual: true, threshold: 5 }));
    expect(screen.getByText("confirm manually")).toBeInTheDocument();
  });
});

/**
 * T-0437 (docs/audit/2026-12-09/WINDOWS_REVIEW.md N6): "Score nothing" sat under the status
 * window's bottom edge. It now lives in a sticky footer of the scrolling well.
 */
const css = readFileSync(resolve(__dirname, "StatusPhasePanel.module.css"), "utf8");

function rule(selector: string): string {
  const start = css.lastIndexOf(`\n${selector} {`);
  expect(start, `${selector} rule exists`).toBeGreaterThanOrEqual(0);
  return css.slice(start, css.indexOf("}", start));
}

const scorer = { discordId: "p1", faction: "letnev", totalVps: 0 } as unknown as PlayerData;

function status(): StatusPhaseData {
  const many = Array.from({ length: 5 }, (_, i) => option({ key: `objective_${i}` }));
  return {
    step: "SCORE_OBJECTIVES",
    scoredPublic: [],
    scoredSecret: [],
    done: [],
    unassignedCc: {},
    fleetExcess: {},
    scoreablePublic: {},
    scoreableSecret: {},
    publicOptions: { p1: many },
    secretOptions: { p1: [option({ key: "secret_0" })] },
    homeControlled: { p1: true },
    log: [],
    isComplete: false,
    custodiansRemoved: false,
  };
}

describe("ScoreStep finish bar (T-0437, N6)", () => {
  it("puts Score nothing in its own footer group after every objective row", () => {
    const onFinish = vi.fn();
    render(
      <ScoreStep
        scorer={scorer}
        status={status()}
        objectivesByKey={new Map()}
        busy={false}
        onScore={() => {}}
        onFinish={onFinish}
      />,
    );
    const bar = screen.getByRole("group", { name: "Finish scoring" });
    const finish = within(bar).getByRole("button", { name: "Score nothing" });
    // The footer is the last thing in the section: every row sits above it.
    const rows = screen.getAllByRole("button", { name: "Not yet" });
    expect(rows).toHaveLength(6);
    for (const row of rows) {
      expect(row.compareDocumentPosition(bar) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    }
    expect(bar.parentElement?.lastElementChild).toBe(bar);
    fireEvent.click(finish);
    expect(onFinish).toHaveBeenCalledTimes(1);
  });

  it("keeps the footer stuck to the bottom of the scrolling well on an opaque floor", () => {
    expect(rule(".well")).toMatch(/overflow-y:\s*auto/);
    const bar = rule(".finishBar");
    expect(bar).toMatch(/position:\s*sticky/);
    expect(bar).toMatch(/bottom:\s*0/);
    expect(bar).toMatch(/background:\s*var\(--ds-ground\)/);
    // The bar spans the section's own padding, read from the section's variables.
    expect(rule(".section")).toMatch(/padding:\s*16px var\(--section-pad-x\) var\(--section-pad-bottom\)/);
    expect(bar).toMatch(
      /margin:\s*-6px calc\(-1 \* var\(--section-pad-x\)\) calc\(-1 \* var\(--section-pad-bottom\)\)/,
    );
  });
});

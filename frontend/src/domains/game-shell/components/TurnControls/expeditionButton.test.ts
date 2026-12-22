import { describe, expect, it } from "vitest";
import {
  canExpedition,
  type ExpeditionButtonState,
} from "./expeditionButton";

/** Koniec tury po jednej akcji: przycisk wolno kliknąć. */
const afterLastAction: ExpeditionButtonState = {
  isAction: true,
  hasPassed: false,
  tookAction: true,
  actionsLeft: 0,
  inTacticalAction: false,
  windowOpen: false,
};

describe("the Expedition button follows the end-of-turn moment", () => {
  it("is enabled after the last action of the turn", () => {
    expect(canExpedition(afterLastAction)).toBe(true);
  });

  it("is enabled after passing, with no action taken", () => {
    expect(
      canExpedition({
        ...afterLastAction,
        hasPassed: true,
        tookAction: false,
        actionsLeft: 0,
      }),
    ).toBe(true);
  });

  it("is disabled with an action still to take (Fleet Logistics)", () => {
    expect(
      canExpedition({ ...afterLastAction, actionsLeft: 1 }),
    ).toBe(false);
  });

  it("is disabled during a tactical action", () => {
    expect(
      canExpedition({ ...afterLastAction, inTacticalAction: true }),
    ).toBe(false);
  });

  it("is disabled while a timing window is open", () => {
    expect(canExpedition({ ...afterLastAction, windowOpen: true })).toBe(false);
  });

  it("is enabled inside the held end-of-turn window (T-0863)", () => {
    expect(
      canExpedition({
        ...afterLastAction,
        windowOpen: true,
        turnEndWindowOpen: true,
      }),
    ).toBe(true);
  });

  it("is enabled when a forced end left tookAction false (T-0863)", () => {
    expect(
      canExpedition({
        ...afterLastAction,
        tookAction: false,
        turnEndedEarly: true,
      }),
    ).toBe(true);
  });

  it("is disabled outside the action phase", () => {
    expect(canExpedition({ ...afterLastAction, isAction: false })).toBe(false);
  });

  it("treats a snapshot without actionsLeft as one action per turn", () => {
    // Old web-data has no ``actionsLeft``: the moment comes with tookActionThisTurn.
    expect(canExpedition({ ...afterLastAction, actionsLeft: undefined })).toBe(true);
    expect(
      canExpedition({
        ...afterLastAction,
        actionsLeft: undefined,
        tookAction: false,
      }),
    ).toBe(false);
  });
});

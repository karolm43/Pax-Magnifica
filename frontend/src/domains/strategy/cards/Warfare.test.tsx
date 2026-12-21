import { act, render } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { useAppStore } from "@/state/appStore";
import type { StrategyPrompt } from "../strategyPrompt";
import { WarfarePrimary } from "./Warfare";
import type { PrimaryViewProps } from "./types";

/**
 * T-0862 attempt 2: the Warfare dock must ask through the activation bubble
 * (``warfare: true``) and submit only on Activate. The map pick is mocked: invoking the
 * captured ``onPick`` is exactly what a click on a glowing system does.
 */
const mocks = vi.hoisted(() => ({
  pick: null as {
    kind: string;
    targets: string[];
    onPick: (target: string) => void;
  } | null,
  submit: vi.fn<(payload: Record<string, unknown>) => void>(),
}));

vi.mock("../mapPick", () => ({
  useMapPick: (
    kind: string,
    targets: string[],
    onPick: (target: string) => void,
  ) => {
    mocks.pick = { kind, targets, onPick };
    return { active: true, registered: targets.length > 0, claim: vi.fn() };
  },
  useMapTargets: () => ({ active: true, registered: false, claim: vi.fn() }),
}));

function props(): PrimaryViewProps {
  const prompt: StrategyPrompt = {
    kind: "primary",
    initiative: 6,
    step: "activate_system",
    draft: {},
    options: { systems: ["NE3c", "101"] },
  };
  return {
    prompt,
    shell: { hue: "#888", initiative: 6, title: "Warfare" },
    owner: undefined,
    players: [],
    table: { seating: [], speaker: null },
    busy: false,
    submit: mocks.submit,
  };
}

const clickSystem = (position: string) =>
  act(() => mocks.pick?.onPick(position));
const answer = (ok: boolean) =>
  act(async () => {
    useAppStore.getState().answerActivation(ok);
    await Promise.resolve();
  });

describe("WarfarePrimary activate_system (T-0862)", () => {
  beforeEach(() => {
    mocks.pick = null;
    mocks.submit.mockReset();
    useAppStore.setState({ activationAsk: null });
  });
  afterEach(() => {
    act(() => useAppStore.getState().answerActivation(false));
    useAppStore.setState({ activationAsk: null });
  });

  it("a map pick opens the Warfare activation ask; Cancel submits nothing", async () => {
    render(<WarfarePrimary {...props()} />);
    expect(mocks.pick?.kind).toBe("system");
    expect(mocks.pick?.targets).toEqual(["NE3c", "101"]);

    clickSystem("NE3c");
    const ask = useAppStore.getState().activationAsk;
    expect(ask?.position).toBe("NE3c");
    expect(ask?.warfare).toBe(true);

    await answer(false);
    expect(mocks.submit).not.toHaveBeenCalled();
    expect(useAppStore.getState().activationAsk).toBeNull();
  });

  it("Activate submits {system} exactly once", async () => {
    render(<WarfarePrimary {...props()} />);
    clickSystem("101");
    expect(useAppStore.getState().activationAsk?.warfare).toBe(true);

    await answer(true);
    expect(mocks.submit).toHaveBeenCalledTimes(1);
    expect(mocks.submit).toHaveBeenCalledWith({ system: "101" });
  });

  it("unmounting while the ask is open clears it, so a stale Activate never submits", async () => {
    const { unmount } = render(<WarfarePrimary {...props()} />);
    clickSystem("NE3c");
    expect(useAppStore.getState().activationAsk?.warfare).toBe(true);

    unmount();
    expect(useAppStore.getState().activationAsk).toBeNull();
    await answer(true);
    expect(mocks.submit).not.toHaveBeenCalled();
  });
});

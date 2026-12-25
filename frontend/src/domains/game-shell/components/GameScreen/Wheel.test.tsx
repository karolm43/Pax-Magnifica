import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { TurnActions } from "@/domains/game-shell/components/TurnControls/useTurnActions";
import type { StrategyPicker } from "@/shared/ui/StrategyCardPicker/useStrategyPicker";
import { Wheel } from "./Wheel";

vi.mock("@/domains/tutorial/HelpPopover", () => ({ HelpPopover: () => null }));
vi.mock("@/domains/game-shell/components/TurnControls/ReactionSettings", () => ({ ReactionSettings: () => null }));

const endTurn = vi.fn();
const expedition = "Hand over. Until then an expedition is possible, if you can pay for it";

function show(over: Record<string, unknown>, can: Record<string, boolean> = {}) {
  const t = {
    phase: "action", inAction: true, isAction: true, isTurnPlayer: true, active: { discordId: "p1", faction: "sol" },
    myCards: [], components: [], gameState: {}, hasFreeExpedition: true, endLabel: "End turn", endTurn, setDialog: vi.fn(),
    can: { expedition: false, endTurn: false, pass: false, ...can }, why: { endTurn: expedition }, ...over,
  } as unknown as TurnActions;
  render(<Wheel t={t} picker={{ allPicked: true } as unknown as StrategyPicker} />);
}
const seal = (name: RegExp) => screen.getByRole("button", { name });
const noEndTurn = () => expect(screen.queryByRole("button", { name: /end turn/i })).toBeNull();

describe("the seal at the end of the turn (T-0881)", () => {
  beforeEach(() => endTurn.mockClear());

  it("effects are waiting: End of turn, and it cannot be pressed", () => {
    show({ turnEndWindowOpen: true, windowOpen: true, tookAction: true, turnEndedEarly: true, endLabel: "Finish turn", myEffects: true });
    const button = seal(/^End of turn/);
    expect(button).toHaveTextContent("Use or decline your effects");
    expect(button).toHaveAttribute("aria-disabled", "true");
    fireEvent.click(button);
    expect(endTurn).not.toHaveBeenCalled();
    noEndTurn();
  });

  it("somebody else's effects: it says who is asked", () => {
    show({ turnEndWindowOpen: true, windowOpen: true, tookAction: true, myEffects: false });
    expect(seal(/^End of turn/)).toHaveTextContent("Others are deciding");
  });

  it("only the expedition is left: Finish turn hands over with one press", () => {
    show({ turnEndedEarly: true, endLabel: "Finish turn" }, { endTurn: true, expedition: true });
    const button = seal(/^Finish turn$/);
    expect(button).toHaveAttribute("data-kind", "end-turn");
    // The gold seal is a main button: confirm on click, hover tick on entry.
    expect(button).toHaveAttribute("data-sound", "confirm");
    fireEvent.focus(button);
    expect(screen.getByText(expedition)).toBeInTheDocument();
    expect(seal(/^Expedition$/)).not.toHaveAttribute("aria-disabled");
    fireEvent.click(button);
    expect(endTurn).toHaveBeenCalledTimes(1);
    noEndTurn();
  });

  it("a forced end of the turn never falls back to Pass when it cannot be handed over yet", () => {
    show({ turnEndedEarly: true, endLabel: "Finish turn" });
    expect(seal(/^Finish turn/)).toHaveAttribute("aria-disabled", "true");
    expect(screen.queryByRole("button", { name: /^Pass/ })).toBeNull();
  });

  it("a reaction window: everybody reads that the game waits for reactions, nobody for whom", () => {
    show({ reactionOpen: true, tookAction: true }, { endTurn: true });
    expect(seal(/^End turn/)).toHaveTextContent("Waiting for reactions");
    fireEvent.click(seal(/^End turn/));
    expect(endTurn).not.toHaveBeenCalled();
    cleanup();
    const blue = { discordId: "p2", faction: "hacan", color: "blue" };
    show({ reactionOpen: true, isAction: false, isTurnPlayer: false, players: [blue], gameState: { activeTurnPlayer: "blue" } });
    expect(screen.getByText("waits for reactions")).toBeVisible();
  });

  it("the last action is done and no window opened: End turn, the expedition is named", () => {
    show({ tookAction: true }, { endTurn: true, expedition: true });
    fireEvent.focus(seal(/^End turn$/));
    expect(screen.getByText(expedition)).toBeInTheDocument();
  });
});

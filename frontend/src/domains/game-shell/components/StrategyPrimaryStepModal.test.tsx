import { render, screen } from "@testing-library/react";
import type { ReactNode } from "react";
import { describe, expect, it, vi } from "vitest";
import { StrategyPrimaryStepModal } from "./StrategyPrimaryStepModal";

vi.mock("react-router-dom", () => ({ useParams: () => ({ mapid: "g" }) }));
vi.mock("@/api/useGameState", () => ({
  useGameState: () => ({
    data: {
      pendingStrategy: { ownerId: "p1", initiative: 3, step: "choose" },
      seatingOrder: [],
      speaker: null,
    },
  }),
}));
vi.mock("@/state/useGameContext", () => ({
  useGameData: () => ({
    playerData: [{ discordId: "p1" }],
    strategyCards: [],
  }),
}));
vi.mock("@/api/useBoardEditor", () => ({
  useBoardEditor: () => ({ strategyPrimaryStep: vi.fn() }),
}));
vi.mock("@/domains/strategy/strategyPrompt", () => ({
  useStrategyPrompt: () => ({ data: { kind: "primary", step: "choose" } }),
}));
vi.mock("@/domains/network/useNetworkMe", () => ({ useCanActAs: () => () => true }));
vi.mock("@/domains/strategy/cards", () => ({
  PRIMARY_VIEWS: { 3: () => <p>Card view</p> },
  PRIMARY_STEP_MODE: {},
  PRIMARY_MODAL_SIZE: {},
}));
vi.mock("@/domains/strategy/PromptDock", () => ({
  PromptDock: ({ children }: { children: ReactNode }) => <div>{children}</div>,
}));

describe("StrategyPrimaryStepModal", () => {
  it("names the dialog for screen readers, even though the card view draws its own header", () => {
    render(<StrategyPrimaryStepModal />);
    expect(screen.getByRole("dialog", { name: /primary/i })).toBeInTheDocument();
  });
});

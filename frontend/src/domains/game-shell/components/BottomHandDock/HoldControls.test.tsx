import { fireEvent, render, screen } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { describe, expect, it, vi } from "vitest";
import { HoldControls } from "./HoldControls";

vi.mock("@/api/useActionCard", () => ({
  useHoldCandidates: () => ({
    data: {
      steps: [
        {
          seq: 3,
          label: "reaction-pause:release",
          nextLabel: "reaction-pause:release",
          nextSeq: 4,
          round: 2,
          phase: "action",
          stepsBack: 1,
          windowLabel: "A strategic action is announced",
          cards: [{ card_id: "coup", name: "Coup d'Etat", window: "When another player…" }],
        },
      ],
      limitReason: null,
    },
    isLoading: false,
  }),
}));
vi.mock("@/api/useBoardEditor", () => ({ useActivityFeed: () => ({ data: undefined }) }));
vi.mock("@/domains/game-shell/components/ActivityPanel/useActivityContext", () => ({
  useActivityContext: () => ({}),
}));

describe("HoldControls (RULES.md 53.7)", () => {
  it("krok zamkniętego okna pokazuje „Window: <label>” (T-0887)", () => {
    render(
      <QueryClientProvider client={new QueryClient()}>
        <HoldControls playerId="p2" />
      </QueryClientProvider>,
    );
    fireEvent.click(screen.getByRole("button", { name: /hold/i }));
    const item = screen.getByRole("listitem");
    expect(item.textContent).toContain("Window: A strategic action is announced");
    expect(screen.getByRole("button", { name: /coup d'etat/i })).toBeTruthy();
  });
});

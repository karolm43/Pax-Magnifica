import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import type { ActionCardInput } from "@/api/useActionCard";
import type { OfferView } from "@/api/useOffers";
import { OfferCard } from "./OffersModal";

/*
 * Token-pool offers (Predictive Intelligence): the window says where each pool stands and where
 * it will land ("now -> after"), and the button counts the tokens still to place.
 */
vi.mock("@/api/useOffers", () => ({
  useOfferActions: () => ({ accept: vi.fn(), decline: vi.fn() }),
  useOffers: () => ({ data: [] }),
}));
vi.mock("@/state/useGameContext", () => ({
  useGameData: () => ({
    playerData: [{ discordId: "p1", tacticalCC: 2, fleetCC: 1, strategicCC: 1 }],
  }),
}));
vi.mock("react-router-dom", () => ({ useParams: () => ({}) }));

const numberInput = (key: string, max: number): ActionCardInput => ({
  key,
  kind: "number",
  label: key,
  hint: "",
  min: 0,
  max,
});

const offer = (over: Partial<OfferView> = {}): OfferView => ({
  id: "pools1",
  player_id: "p1",
  owner_id: "p1",
  name: "Predictive Intelligence",
  label: "Predictive Intelligence: move your command tokens",
  text: "After another player's turn: move your command tokens between your pools.",
  source: "technologies:pi",
  mandatory: false,
  inputs: [numberInput("tactical", 5), numberInput("fleet", 3), numberInput("strategic", 3)],
  ...over,
});

describe("OfferCard: token pools", () => {
  it("shows now -> after per pool and counts the tokens still to place", () => {
    render(<OfferCard offer={offer()} queued={0} />);

    expect(
      screen.getByText("Tactic 2 to 2 · Fleet 1 to 1 · Strategy 1 to 1"),
    ).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Place 1 more/ })).toBeDisabled();
  });

  it("becomes Confirm once every token is placed", async () => {
    const user = userEvent.setup();
    render(<OfferCard offer={offer()} queued={0} />);

    await user.click(screen.getByRole("button", { name: "More Tactic tokens" }));

    expect(
      screen.getByText("Tactic 2 to 3 · Fleet 1 to 1 · Strategy 1 to 1"),
    ).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Confirm/ })).toBeEnabled();
    expect(screen.queryByRole("button", { name: /Place .* more/ })).toBeNull();
  });

  it("shows no pools hint for the Leadership Rider (gains tokens, no redistribution)", () => {
    render(
      <OfferCard
        offer={offer({
          id: "lead",
          name: "Leadership Rider",
          label: "Leadership Rider: gain 3 command tokens",
          source: "action_cards:lead_rider",
        })}
        queued={0}
      />,
    );

    expect(screen.queryByLabelText("Pools now and after")).toBeNull();
    expect(screen.queryByRole("group", { name: "Command token pools" })).toBeNull();
    expect(screen.queryByRole("button", { name: /Place .* more/ })).toBeNull();
  });

  it("Ahk Ravin cargo button says what the chosen units will do", async () => {
    const user = userEvent.setup();
    const cargoOffer: OfferView = offer({
      id: "ravin-cargo",
      name: "Ahk Ravin: transport units",
      label: "Ahk Ravin: transport units",
      mandatory: true,
      inputs: [
        {
          key: "cargo",
          kind: "multi",
          label: "What the swapped ships take along",
          hint: "Pick units in the rows, or click them on the map.",
          min: 0,
          max: 2,
          options: [0, 1].map((i) => ({
            id: `302|space|fighter|${i}>tr`,
            value: `302|space|fighter|${i}>tr`,
            label: "Fighter I to Ahk Creuxx - Rebellion",
            meta: {
              unit: "fighter",
              faction: "crimson",
              player: "p1",
              color: "red",
              position: "302",
              move: { unit: `302|space|fighter|${i}`, from: "302", to: "tr" },
            },
          })),
          cargo: {
            ships: [
              {
                position: "302",
                name: "Carrier I",
                destination: "tr",
                destinationName: "Ahk Creuxx - Rebellion",
                capacity: 4,
                groups: [
                  {
                    key: "302|space|fighter",
                    baseType: "fighter",
                    name: "Fighter I",
                    place: "Space area",
                    count: 2,
                    cost: 1,
                  },
                ],
              },
            ],
          },
        } as unknown as ActionCardInput,
      ],
    });
    const view = render(<OfferCard offer={cargoOffer} queued={0} />);
    expect(screen.getByRole("button", { name: /Swap without cargo/ })).toBeInTheDocument();
    const fighter = screen.getByRole("button", { name: "Fighter I (Space area): 0 of 2 selected" });
    await user.click(fighter);
    await user.click(fighter);
    expect(screen.getByRole("button", { name: /Swap and take 2 units/ })).toBeInTheDocument();
    const cargo = cargoOffer.inputs[0] as unknown as {
      options: unknown[];
      cargo: { ships: [{ groups: [{ count: number }] }] };
    };
    view.rerender(
      <OfferCard
        offer={{
          ...cargoOffer,
          inputs: [
            {
              ...cargo,
              max: 1,
              options: cargo.options.slice(0, 1),
              cargo: {
                ships: [
                  {
                    ...cargo.cargo.ships[0],
                    groups: [{ ...cargo.cargo.ships[0].groups[0], count: 1 }],
                  },
                ],
              },
            } as unknown as ActionCardInput,
          ],
        }}
        queued={0}
      />,
    );
    expect(await screen.findByRole("button", { name: /Swap and take 1 unit/ })).toBeEnabled();
  });
});

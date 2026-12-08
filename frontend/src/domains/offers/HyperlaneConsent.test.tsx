import { act, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { OfferView } from "@/api/useOffers";
import { useAppStore } from "@/state/appStore";
import { OfferCard } from "./OffersModal";

vi.mock("@/api/useOffers", () => ({
  useOfferActions: () => ({ accept: vi.fn(), decline: vi.fn() }),
  useOffers: () => ({ data: [] }),
}));
vi.mock("@/state/useGameContext", () => ({ useGameData: () => undefined }));
vi.mock("react-router-dom", () => ({ useParams: () => ({}) }));

/** The Absol Hyperlane Development Program consent offer (T-0216). */
const offer = (over: Partial<OfferView> = {}): OfferView => ({
  id: "of-hyperlane",
  player_id: "p2",
  owner_id: "p2",
  name: "Hyperlane Development Program",
  label: "Hyperlane: allow other ships through yours",
  text: "Players may allow other players' ships to move through their ships in those systems.",
  kind: "Law",
  source: "agendas:absol_hyperlane",
  mandatory: false,
  inputs: [],
  ...over,
});

const pick = () => useAppStore.getState().mapPick;

afterEach(() => act(() => useAppStore.setState({ mapPicks: [], mapPick: null })));

describe("Hyperlane Development Program consent", () => {
  it("names the law and its systems, and highlights them on the map", () => {
    render(<OfferCard offer={offer({ systems: ["103", "104"] })} queued={0} />);
    expect(screen.getByText("Hyperlane Development Program")).toBeInTheDocument();
    expect(screen.getByTestId("hyperlane-consent")).toHaveTextContent("103, 104");
    // The map glows exactly those systems while the prompt is open.
    expect(pick()?.systems).toEqual(["103", "104"]);
  });

  it("drops the map highlight when the prompt closes", () => {
    const { unmount } = render(
      <OfferCard offer={offer({ systems: ["103"] })} queued={0} />,
    );
    expect(pick()?.systems).toEqual(["103"]);
    unmount();
    expect(pick()).toBeNull();
  });

  it("leaves the law's other offer (research) alone", () => {
    render(
      <OfferCard
        offer={offer({
          label: "Hyperlane Development Program: research a propulsion technology",
          text: "",
        })}
        queued={0}
      />,
    );
    expect(screen.queryByTestId("hyperlane-consent")).toBeNull();
    expect(pick()).toBeNull();
  });
});

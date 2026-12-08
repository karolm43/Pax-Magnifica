import { act, render, screen, within } from "@testing-library/react";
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

/** The Absol Hyperlane Development Program consent offer (T-0216, look T-0220). */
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

afterEach(() => act(() => useAppStore.setState({ mapPicks: [], mapPick: null })));

describe("Hyperlane Development Program consent - look (T-0220)", () => {
  it("carries the PAX seal on the law's frame", () => {
    render(<OfferCard offer={offer({ systems: ["103"] })} queued={0} />);
    const frame = screen.getByRole("group", { name: "Decision: Hyperlane Development Program" });
    expect(within(frame).getByRole("img", { name: "PAX law" })).toBeInTheDocument();
  });

  it("lists every system as its own chip, in the offer's order", () => {
    render(<OfferCard offer={offer({ systems: ["103", "104", "205"] })} queued={0} />);
    const consent = screen.getByRole("group", { name: "Hyperlane consent" });
    const list = within(consent).getByRole("list", { name: "Systems on the map" });
    const chips = within(list).getAllByRole("listitem");
    expect(chips.map((chip) => chip.textContent)).toEqual(["103, ", "104, ", "205"]);
  });

  it("says what is allowed and when the route opens, in plain lines", () => {
    render(<OfferCard offer={offer({ systems: ["103"] })} queued={0} />);
    const consent = screen.getByRole("group", { name: "Hyperlane consent" });
    expect(consent).toHaveTextContent(
      "Other players' ships may pass through your ships in these systems while you allow it.",
    );
    expect(consent).toHaveTextContent(
      "A route opens only when every other player with ships there allows it.",
    );
  });

  it("answers with the decision window's own buttons", () => {
    render(<OfferCard offer={offer({ systems: ["103"] })} queued={0} />);
    const frame = screen.getByRole("group", { name: "Decision: Hyperlane Development Program" });
    expect(within(frame).getByRole("button", { name: /Don't use/ })).toBeEnabled();
    expect(within(frame).getByRole("button", { name: "Never ask" })).toBeEnabled();
    expect(within(frame).getAllByRole("button", { name: /Enter/ })).toHaveLength(1);
  });

  it("highlights the systems on the map as a still, show-only outline", () => {
    render(<OfferCard offer={offer({ systems: ["103", "104"] })} queued={0} />);
    const pick = useAppStore.getState().mapPick;
    expect(pick?.systems).toEqual(["103", "104"]);
    expect(pick?.still).toBe(true);
    expect(pick?.hue).toBe("#38bdf8");
  });

  it("puts no seal and no still highlight on the law's research offer", () => {
    render(
      <OfferCard
        offer={offer({ label: "Hyperlane Development Program: research a propulsion technology" })}
        queued={0}
      />,
    );
    expect(screen.queryByRole("img", { name: "PAX law" })).toBeNull();
    expect(screen.queryByRole("group", { name: "Hyperlane consent" })).toBeNull();
  });
});

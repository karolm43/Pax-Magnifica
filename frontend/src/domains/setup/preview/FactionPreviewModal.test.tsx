/**
 * `FactionPreviewModal` logic (T-0525), queried by ARIA role:
 * - previous/next through `order` by buttons and arrow keys, wrapping around,
 *   including a collapsed variant family (order holds one representative) and
 *   arrow keys ignored while a text input / editable element has focus;
 * - pick bar states: enabled `Choose for <seat>`, disabled `Taken by <seat>`,
 *   and no pick bar at all in preview-only mode;
 * - dialog accessible name (`Faction for <seat>` when picking, the faction
 *   name otherwise), Escape closes and focus returns to the opener.
 */
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useState, type ReactNode } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { FactionInfo } from "@/api/useNewGame";
import { setVariantData } from "@/entities/lookup/variantData";
import { FactionPreviewModal } from "./FactionPreviewModal";
import type { FactionPreviewModalProps } from "./FactionPreviewModal";

vi.mock("@/shared/audio/voices", () => ({
  hasVoice: vi.fn(() => true),
  sayVoice: vi.fn(() => true),
  sayTransmission: vi.fn(() => true),
  loadVoices: vi.fn(() => Promise.resolve()),
  voiceCategory: (file: string) => file.replace(/\.[^.]+$/, "").toLowerCase(),
  buildVoiceBank: vi.fn(() => ({})),
}));

vi.mock("@/shared/audio/audioManifest", () => ({
  audioManifest: vi.fn(() =>
    Promise.resolve({ voices: {}, transmissions: [], music: {}, ui: [] }),
  ),
  voiceUrl: (faction: string, file: string) => `/static/voices/${faction}/${file}`,
  transmissionUrl: (file: string) => `/static/voices/transmissions/${file}`,
  musicUrl: (mood: string, file: string) => `/static/music/${mood}/${file}`,
  uiUrl: (file: string) => `/static/extra/sfx/ui/${file}`,
}));

function makeFaction(overrides: Partial<FactionInfo>): FactionInfo {
  return {
    id: "sol",
    name: "Federation of Sol",
    source: "base",
    home_system: null,
    home_planets: [],
    starting_fleet: null,
    preferred_colours: [],
    starting_tech_options: [],
    starting_tech_amount: 0,
    starting_tech: [],
    abilities: [],
    faction_tech: [],
    leaders: [],
    units: [],
    promissory_notes: [],
    commodities: 4,
    complexity: "Medium",
    breakthrough: null,
    starting_units: [],
    ...overrides,
  };
}

const SOL = makeFaction({});
const HACAN = makeFaction({ id: "hacan", name: "The Emirates of Hacan", commodities: 6 });
const ARBOREC = makeFaction({ id: "arborec", name: "The Arborec", source: "pok", commodities: 3 });
const FACTIONS = [SOL, HACAN, ARBOREC];
const ORDER = ["sol", "hacan", "arborec"];
const KELERESM = makeFaction({ id: "keleresm", name: "The Council Keleres - Mentak", source: "codex3" });
const KELERESX = makeFaction({ id: "keleresx", name: "The Council Keleres - Xxcha", source: "codex3" });
const KELERESA = makeFaction({ id: "keleresa", name: "The Council Keleres - Argent", source: "codex3" });

type HarnessProps = Partial<FactionPreviewModalProps>;

/** Opener + modal with local open/faction state, wired like the lobby will. */
function Harness({
  factionId: initialFactionId,
  extraFields,
  ...overrides
}: HarnessProps & { extraFields?: ReactNode } = {}) {
  const [opened, setOpened] = useState(false);
  const [factionId, setFactionId] = useState(initialFactionId ?? "sol");
  const {
    onPick,
    onNavigate: navOverride,
    onClose: closeOverride,
    ...rest
  } = overrides;
  return (
    <>
      <button type="button" onClick={() => setOpened(true)}>
        Open preview
      </button>
      {extraFields}
      <FactionPreviewModal
        opened={opened}
        factionId={factionId}
        order={ORDER}
        factions={FACTIONS}
        seatLabel="seat 2"
        onNavigate={(id) => {
          setFactionId(id);
          navOverride?.(id);
        }}
        onClose={() => {
          setOpened(false);
          closeOverride?.();
        }}
        onPick={onPick}
        {...rest}
      />
    </>
  );
}

function renderModal(
  overrides: HarnessProps = {},
  extraFields?: ReactNode,
) {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(
    <QueryClientProvider client={client}>
      <Harness {...overrides} extraFields={extraFields} />
    </QueryClientProvider>,
  );
}

async function openModal(user: ReturnType<typeof userEvent.setup>) {
  await user.click(screen.getByRole("button", { name: "Open preview" }));
  return screen.findByRole("dialog");
}

beforeEach(() => {
  vi.stubGlobal(
    "ResizeObserver",
    class {
      observe() {}
      unobserve() {}
      disconnect() {}
    },
  );
});

afterEach(() => {
  vi.unstubAllGlobals();
  setVariantData(null);
});

describe("FactionPreviewModal navigation", () => {
  it("is named for the seat when picking and walks factions with buttons, wrapping", async () => {
    const user = userEvent.setup();
    renderModal({ onPick: vi.fn(() => true) });

    const dialog = await openModal(user);
    expect(dialog).toHaveAttribute("aria-label", "Faction for seat 2");
    expect(screen.getByRole("heading", { name: "Federation of Sol" })).toBeVisible();

    await user.click(screen.getByRole("button", { name: "Next faction" }));
    expect(screen.getByRole("heading", { name: "The Emirates of Hacan" })).toBeVisible();
    // Dialog name stays the seat's, not the faction's.
    expect(screen.getByRole("dialog", { name: "Faction for seat 2" })).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Next faction" }));
    expect(screen.getByRole("heading", { name: "The Arborec" })).toBeVisible();

    // Wrap: next past the last returns to the first; previous from the first to the last.
    await user.click(screen.getByRole("button", { name: "Next faction" }));
    expect(screen.getByRole("heading", { name: "Federation of Sol" })).toBeVisible();
    await user.click(screen.getByRole("button", { name: "Previous faction" }));
    expect(screen.getByRole("heading", { name: "The Arborec" })).toBeVisible();
  });

  it("walks factions with ArrowLeft/ArrowRight, wrapping around", async () => {
    const user = userEvent.setup();
    renderModal({ onPick: vi.fn(() => true) });
    await openModal(user);
    expect(screen.getByRole("heading", { name: "Federation of Sol" })).toBeVisible();

    await user.keyboard("{ArrowRight}");
    expect(screen.getByRole("heading", { name: "The Emirates of Hacan" })).toBeVisible();

    await user.keyboard("{ArrowLeft}");
    expect(screen.getByRole("heading", { name: "Federation of Sol" })).toBeVisible();

    // Wrap backwards from the first to the last.
    await user.keyboard("{ArrowLeft}");
    expect(screen.getByRole("heading", { name: "The Arborec" })).toBeVisible();
  });

  it("does not navigate with arrow keys while a text input or editable element has focus", async () => {
    const user = userEvent.setup();
    renderModal(
      { onPick: vi.fn(() => true) },
      <>
        <input aria-label="Modal note input" />
        <div
          role="textbox"
          aria-label="Modal editable note"
          contentEditable
          suppressContentEditableWarning
        />
      </>,
    );
    await openModal(user);
    expect(screen.getByRole("heading", { name: "Federation of Sol" })).toBeVisible();

    // The modal inerts the background, so the test fields are hidden from
    // role queries while it is open — ask for hidden elements explicitly.
    const input = screen.getByRole("textbox", { name: "Modal note input", hidden: true });
    await user.click(input);
    expect(input).toHaveFocus();
    await user.keyboard("{ArrowRight}");
    expect(screen.getByRole("heading", { name: "Federation of Sol" })).toBeVisible();
    expect(screen.queryByRole("heading", { name: "The Emirates of Hacan" })).toBeNull();

    const editable = screen.getByRole("textbox", { name: "Modal editable note", hidden: true });
    await user.click(editable);
    expect(editable).toHaveFocus();
    await user.keyboard("{ArrowLeft}");
    expect(screen.getByRole("heading", { name: "Federation of Sol" })).toBeVisible();

    // Focus back on a plain button inside the dialog: arrows navigate again.
    const next = screen.getByRole("button", { name: "Next faction" });
    next.focus();
    expect(next).toHaveFocus();
    await user.keyboard("{ArrowRight}");
    expect(screen.getByRole("heading", { name: "The Emirates of Hacan" })).toBeVisible();
  });

  it("resolves prev/next from a collapsed variant family's slot after a variant switch", async () => {
    const user = userEvent.setup();
    const onNavigate = vi.fn();
    renderModal({
      onPick: vi.fn(() => true),
      onNavigate,
      factionId: "keleresm",
      factions: [SOL, KELERESM, KELERESX, KELERESA, HACAN],
      // The caller contract: `order` collapses Keleres to its representative.
      order: ["sol", "keleresm", "hacan"],
    });
    await openModal(user);
    expect(
      screen.getByRole("heading", { name: "The Council Keleres - Mentak" }),
    ).toBeVisible();
    expect(screen.getByRole("button", { name: "Xxcha" })).toHaveAttribute(
      "aria-pressed",
      "false",
    );

    // Variant switching bypasses `order` and calls onNavigate directly.
    await user.click(screen.getByRole("button", { name: "Xxcha" }));
    expect(onNavigate).toHaveBeenCalledWith("keleresx");
    expect(
      screen.getByRole("heading", { name: "The Council Keleres - Xxcha" }),
    ).toBeVisible();
    expect(screen.getByRole("button", { name: "Xxcha" })).toHaveAttribute(
      "aria-pressed",
      "true",
    );

    // Next resolves relative to the family's slot (after the representative),
    // not to the start of `order`.
    await user.click(screen.getByRole("button", { name: "Next faction" }));
    expect(screen.getByRole("heading", { name: "The Emirates of Hacan" })).toBeVisible();

    // Previous back onto the slot shows the representative variant again.
    await user.click(screen.getByRole("button", { name: "Previous faction" }));
    expect(
      screen.getByRole("heading", { name: "The Council Keleres - Mentak" }),
    ).toBeVisible();
  });

  it("Escape closes the modal and focus returns to the opener", async () => {
    const user = userEvent.setup();
    const onClose = vi.fn();
    renderModal({ onPick: vi.fn(() => true), onClose });
    const opener = screen.getByRole("button", { name: "Open preview" });
    await openModal(user);
    expect(screen.getByRole("dialog", { name: "Faction for seat 2" })).toBeInTheDocument();

    await user.keyboard("{Escape}");

    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    expect(onClose).toHaveBeenCalled();
    expect(document.activeElement).toBe(opener);
  });
});

describe("FactionPreviewModal pick bar", () => {
  it("enables Choose for the seat when free, picks and closes on success", async () => {
    const user = userEvent.setup();
    const onPick = vi.fn(() => true);
    const onClose = vi.fn();
    renderModal({ onPick, onClose });
    await openModal(user);

    const choose = screen.getByRole("button", { name: "Choose for seat 2" });
    expect(choose).toBeEnabled();
    await user.click(choose);

    expect(onPick).toHaveBeenCalledWith("sol");
    expect(onClose).toHaveBeenCalled();
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
  });

  it("stays open when the pick is rejected (onPick returns false)", async () => {
    const user = userEvent.setup();
    const onPick = vi.fn(() => false);
    const onClose = vi.fn();
    renderModal({ onPick, onClose });
    await openModal(user);

    await user.click(screen.getByRole("button", { name: "Choose for seat 2" }));

    expect(onPick).toHaveBeenCalledWith("sol");
    expect(onClose).not.toHaveBeenCalled();
    expect(screen.getByRole("dialog", { name: "Faction for seat 2" })).toBeInTheDocument();
  });

  it("shows a disabled Taken by button for a taken faction and enables Choose when free", async () => {
    const user = userEvent.setup();
    const onPick = vi.fn(() => true);
    renderModal({
      onPick,
      takenBy: (id) => (id === "sol" ? "seat 3" : null),
    });
    await openModal(user);

    const taken = screen.getByRole("button", { name: "Taken by seat 3" });
    expect(taken).toBeDisabled();
    expect(screen.queryByRole("button", { name: "Choose for seat 2" })).toBeNull();

    // Move to a free faction: the enabled Choose button replaces it.
    await user.click(screen.getByRole("button", { name: "Next faction" }));
    expect(screen.getByRole("button", { name: "Choose for seat 2" })).toBeEnabled();
    expect(screen.queryByRole("button", { name: "Taken by seat 3" })).toBeNull();
  });

  it("keeps the starting-technology chooser visible and usable in the modal (T-0527)", async () => {
    const user = userEvent.setup();
    const onChange = vi.fn();
    const solTech = makeFaction({
      starting_tech_amount: 1,
      starting_tech_options: ["amd", "gd"],
    });
    renderModal({
      onPick: vi.fn(() => true),
      factions: [solTech, HACAN, ARBOREC],
      startingTech: { value: [], onChange },
    });
    await openModal(user);

    // The chooser renders inside the modal's summary (scene layout) and the
    // pick buttons report the raw tech alias.
    expect(screen.getByText(/chosen 0 of 1/)).toBeVisible();
    await user.click(
      screen.getByRole("button", { name: /Pick Antimass Deflectors/ }),
    );
    expect(onChange).toHaveBeenCalledWith(["amd"]);
  });

  it("shows no pick bar in preview-only mode and names the dialog by the faction", async () => {
    const user = userEvent.setup();
    renderModal({ seatLabel: undefined });
    await openModal(user);

    expect(screen.getByRole("dialog", { name: "Federation of Sol" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Choose for/ })).toBeNull();
    expect(screen.queryByRole("button", { name: /Taken by/ })).toBeNull();
    // Navigation still works in preview-only mode.
    await user.click(screen.getByRole("button", { name: "Next faction" }));
    expect(screen.getByRole("dialog", { name: "The Emirates of Hacan" })).toBeInTheDocument();
  });
});

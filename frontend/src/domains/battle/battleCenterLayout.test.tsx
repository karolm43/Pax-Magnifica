import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { BattleLogEntry, BattleRoll, BattleView } from "@/api/useBoardEditor";
import { BattleCenter } from "./BattleCenter";
import { WipedCaption } from "./BattleFleet";

/**
 * T-0436 (docs/audit/2026-12-09/WINDOWS_REVIEW.md items 4, 5, 6, N1): the battle window keeps every
 * piece readable - Close battle in an opaque footer under the summary, the assign-hits box in view
 * while Munitions Reserves and a reroll block sit above it, a "More below" cue when the centre
 * column scrolls, and one-line fleet captions.
 */

const css = readFileSync(resolve(__dirname, "BattleOverlay.module.css"), "utf8");

/** The last top-level rule for exactly this selector (later rules win the cascade). */
function rule(selector: string): string {
  const start = css.lastIndexOf(`\n${selector} {`);
  expect(start, `${selector} rule exists`).toBeGreaterThanOrEqual(0);
  return css.slice(start, css.indexOf("}", start));
}

const cruiserRoll = (dice: number[]): BattleRoll => ({
  baseType: "cruiser",
  asyncId: "ca",
  name: "Cruiser",
  hitsOn: 7,
  modifier: 0,
  dice,
  hits: dice.filter((value) => value >= 7).length,
});

const ENTRY = {
  round: 1,
  phase: "COMBAT",
  rolls: { letnev: [cruiserRoll([8, 2])], sol: [cruiserRoll([9, 1])] },
  hits: { letnev: 1, sol: 1 },
  losses: {},
  sustained: {},
} as unknown as BattleLogEntry;

const cruiserUnit = {
  baseType: "cruiser",
  asyncId: "ca",
  name: "Cruiser",
  count: 1,
  damaged: 0,
  hitsOn: 7,
  baseHitsOn: 7,
  modifier: 0,
  dicePerUnit: 1,
  totalDice: 1,
  expectedHits: 0.4,
  sustain: false,
  sustainable: 0,
  afbHitsOn: null,
  afbDice: 0,
};

const side = (faction: string) =>
  ({
    faction,
    playerId: faction,
    role: faction === "letnev" ? "attacker" : "defender",
    units: [cruiserUnit],
    unitCount: 1,
    totalDice: 1,
    expectedHits: 0.4,
    hp: 1,
  }) as unknown as BattleView["attacker"];

/** Shot 18.3: Letnev assigns a hit with Munitions Reserves and a Crown of Thalnos reroll open. */
function assignView(): BattleView {
  return {
    active: true,
    kind: "space",
    position: "102",
    planet: null,
    round: 1,
    step: "ASSIGN",
    nebula: false,
    attacker: side("letnev"),
    defender: side("sol"),
    pendingHits: {},
    required: { letnev: 1, sol: 1 },
    assigning: "letnev",
    rolls: { letnev: [cruiserRoll([8, 2])], sol: [cruiserRoll([9, 1])] },
    afb: {},
    log: [ENTRY],
    winner: null,
    outcome: null,
    announcing: null,
    retreating: [],
    retreated: {},
    retreatOptions: {},
    relicTools: [{ faction: "letnev", tool: "reroll" }],
    abilityTools: [
      {
        faction: "letnev",
        playerId: "letnev",
        kind: "ability",
        componentId: "munitions",
        name: "Munitions Reserves",
        text: "At the start of each round of space combat, you may spend 2 trade goods to re-roll any number of your dice.",
        min: 1,
        max: 5,
      },
    ],
  } as unknown as BattleView;
}

/** Shots 22.3 / 07.3: a won combat, the loser withdrew, players may still react. */
function doneView(): BattleView {
  return {
    ...assignView(),
    step: "DONE",
    assigning: null,
    required: {},
    relicTools: [],
    abilityTools: [],
    outcome: "winner",
    winner: "sol",
    retreated: { letnev: "203" },
  } as unknown as BattleView;
}

function renderCenter(
  view: BattleView,
  reactionLabel: string | null = null,
  canDecide: (side: string) => boolean = () => true,
) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <BattleCenter
        view={view}
        status={null}
        nameOf={(key) => (key === "sol" ? "The Federation of Sol" : "The Barony of Letnev")}
        colorOf={() => "red"}
        busy={false}
        rolling={false}
        absorbed={0}
        ready={false}
        reactionLabel={reactionLabel}
        canDecide={canDecide}
        onAfb={() => {}}
        onRoll={() => {}}
        onAuto={() => {}}
        onClearMarks={() => {}}
        onConfirmAssign={() => {}}
        onClose={() => {}}
        onAnnounce={() => {}}
        onRetreat={() => {}}
        systemLabel={(position) => `System ${position}`}
        onHold={() => {}}
      />
    </QueryClientProvider>,
  );
}

const notHidden = (el: HTMLElement) => expect(el.closest('[aria-hidden="true"]')).toBeNull();

/** Gives the centre column a fixed scroll geometry (jsdom has no layout). */
function scrollGeometry(el: HTMLElement, { height, view, top }: { height: number; view: number; top: number }) {
  Object.defineProperty(el, "scrollHeight", { configurable: true, value: height });
  Object.defineProperty(el, "clientHeight", { configurable: true, value: view });
  Object.defineProperty(el, "scrollTop", { configurable: true, writable: true, value: top });
  fireEvent.scroll(el);
}

describe("assign hits with Munitions Reserves and a reroll block (review N1)", () => {
  it("shows the dice tools and the whole assign-hits box with its buttons", () => {
    renderCenter(assignView());
    expect(screen.getByRole("region", { name: "Munitions Reserves: reroll dice" })).toBeTruthy();
    expect(screen.getByText("The Crown of Thalnos")).toBeTruthy();
    const box = screen.getByRole("group", { name: "Assign hits" });
    for (const name of [/Auto/, /^Clear$/, /Confirm losses/]) {
      const button = within(box).getByRole("button", { name });
      notHidden(button);
    }
  });

  it("keeps the assign-hits box on an opaque plate stuck to the column's bottom", () => {
    const sticky = rule(".actionCard[data-assign]");
    expect(sticky).toMatch(/position:\s*sticky/);
    expect(sticky).toMatch(/bottom:\s*0/);
    expect(sticky).toMatch(/background:\s*var\(--center-floor\)/);
    expect(sticky).toMatch(/0 var\(--center-pad-y, 16px\) 0 var\(--center-floor\)/);
    expect(rule(".center")).toMatch(/--center-floor:\s*rgb\(\d+ \d+ \d+\)/);
  });
});

describe("Close battle under the summary (review item 4)", () => {
  it("renders Close battle after the summary, in its own footer, not hidden", () => {
    renderCenter(doneView(), "After a space combat is won");
    const close = screen.getByRole("button", { name: "Close battle" });
    notHidden(close);
    const footer = close.parentElement!;
    // The summary and the result text come before the footer, never inside or after it.
    expect(footer.textContent).not.toContain("Victory");
    expect(footer.previousElementSibling).not.toBeNull();
    expect(footer.nextElementSibling).toBeNull();
  });

  it("gives the footer an opaque floor that also covers the column's bottom padding", () => {
    const bar = rule(".closeBar");
    expect(bar).toMatch(/position:\s*sticky/);
    expect(bar).toMatch(/z-index:\s*3/);
    expect(bar).toMatch(/background:\s*var\(--center-floor\)/);
    expect(bar).toMatch(/box-shadow:\s*0 var\(--center-pad-y, 16px\) 0 var\(--center-floor\)/);
  });
});

describe("the centre column says when it scrolls (review item 6)", () => {
  it("shows 'More below' while content is hidden below, and drops it at the end", () => {
    // This client plays Letnev; Sol assigns - no assign-hits box here, so no sticky footer.
    renderCenter({ ...assignView(), assigning: "sol" } as unknown as BattleView, null, (s) => s === "letnev");
    const center = screen.getByRole("region", { name: "Last volley" }).parentElement!;
    expect(screen.queryByRole("button", { name: /More below/ })).toBeNull();

    scrollGeometry(center, { height: 1200, view: 600, top: 0 });
    const cue = screen.getByRole("button", { name: /More below/ });
    expect(center.hasAttribute("data-more-below")).toBe(true);
    // No sticky footer for this client (it does not assign): the cue docks at the column's end.
    expect(center.lastElementChild?.contains(cue)).toBe(true);

    fireEvent.click(cue);
    expect(center.scrollTop).toBeGreaterThan(0);

    scrollGeometry(center, { height: 1200, view: 600, top: 600 });
    expect(screen.queryByRole("button", { name: /More below/ })).toBeNull();
  });

  it("hangs the cue on the assign-hits box when that box is the sticky footer", () => {
    renderCenter(assignView());
    const box = screen.getByRole("group", { name: "Assign hits" });
    scrollGeometry(box.parentElement!, { height: 1400, view: 640, top: 0 });
    expect(within(box).getByRole("button", { name: /More below/ })).toBeTruthy();
  });

  it("draws the cue with the ds button, not its own look", () => {
    renderCenter({ ...assignView(), assigning: "sol" } as unknown as BattleView, null, (s) => s === "letnev");
    const center = screen.getByRole("region", { name: "Last volley" }).parentElement!;
    scrollGeometry(center, { height: 1200, view: 600, top: 0 });
    const cue = screen.getByRole("button", { name: /More below/ });
    const own = screen.getByRole("button", { name: /Select misses/ });
    // Same ds classes as the dice-tool buttons (`buttonClass("default", "sm")`), plus its place.
    for (const cls of own.className.split(" ").filter((c) => !/scrollCue/.test(c))) {
      expect(cue.classList.contains(cls), cls).toBe(true);
    }
    expect(rule(".scrollCueBtn")).not.toMatch(/font-size|background|border:/);
  });
});

describe("the 'More below' strip never lies over content (T-0494, WINDOWS_VERIFY B)", () => {
  it("is an in-flow opaque strip, not a fade laid over the column", () => {
    const strip = rule(".scrollCue");
    expect(strip).not.toMatch(/position:\s*absolute/);
    expect(strip).not.toMatch(/gradient|transparent|pointer-events:\s*none/);
    expect(strip).toMatch(/background:\s*var\(--center-floor\)/);
  });

  it("reserves its height in the dock at the column's end", () => {
    const dock = rule(".cueDock");
    expect(dock).toMatch(/position:\s*sticky/);
    expect(dock).not.toMatch(/height:\s*0/);
    expect(dock).not.toMatch(/margin-top:\s*-/);
    expect(dock).toMatch(/background:\s*var\(--center-floor\)/);
  });

  it("is the first row of the assign-hits footer, above its text and buttons", () => {
    renderCenter(assignView());
    const box = screen.getByRole("group", { name: "Assign hits" });
    scrollGeometry(box.parentElement!, { height: 1400, view: 640, top: 0 });
    const cue = within(box).getByRole("button", { name: /More below/ });
    expect(box.firstElementChild?.contains(cue)).toBe(true);
    // Every other button of the box comes after the strip in flow.
    for (const name of [/Auto/, /^Clear$/, /Confirm losses/]) {
      const other = within(box).getByRole("button", { name });
      expect(cue.compareDocumentPosition(other) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    }
  });
});

describe("the Round header clears the reaction banner (T-0494, WINDOWS_VERIFY A)", () => {
  const root = document.documentElement;
  afterEach(() => {
    root.style.removeProperty("--banner-slot-h");
    vi.restoreAllMocks();
  });

  it("drops the column below the banner's bottom edge and gives up that height", async () => {
    // The field starts at y 100; the banner (fixed on the title bar) ends at y 200.
    vi.spyOn(Element.prototype, "getBoundingClientRect").mockReturnValue({ top: 100 } as DOMRect);
    renderCenter(assignView());
    const center = screen.getByRole("region", { name: "Last volley" }).parentElement!;
    expect(center.style.getPropertyValue("--banner-clear")).toBe("0px");

    root.style.setProperty("--banner-slot-h", "200px");
    // 200 - 100 + 8 px of air.
    await waitFor(() => expect(center.style.getPropertyValue("--banner-clear")).toBe("108px"));

    root.style.removeProperty("--banner-slot-h");
    await waitFor(() => expect(center.style.getPropertyValue("--banner-clear")).toBe("0px"));

    const col = rule(".center");
    expect(col).toMatch(/margin-top:\s*var\(--banner-clear, 0px\)/);
    expect(col).toMatch(/max-height:\s*calc\(100% - var\(--banner-clear, 0px\)\)/);
    // Reduced motion: the column jumps below the banner instead of sliding.
    expect(css).toMatch(/prefers-reduced-motion: reduce\)[^@]*\n {2}\.center \{\s*transition: none;/);
  });

  it("stops watching the banner and the window when the column unmounts", () => {
    const disconnect = vi.spyOn(MutationObserver.prototype, "disconnect");
    const remove = vi.spyOn(window, "removeEventListener");
    const { unmount } = renderCenter(assignView());
    expect(disconnect).not.toHaveBeenCalled();
    unmount();
    expect(disconnect).toHaveBeenCalled();
    expect(remove.mock.calls.filter(([type]) => type === "resize").length).toBeGreaterThan(0);
    // After unmount a banner change writes nothing (no live observer left on <html>).
    root.style.setProperty("--banner-slot-h", "300px");
    expect(document.querySelector("[style*='--banner-clear']")).toBeNull();
  });

  it("never pushes the column when the banner ends above the field", () => {
    vi.spyOn(Element.prototype, "getBoundingClientRect").mockReturnValue({ top: 300 } as DOMRect);
    root.style.setProperty("--banner-slot-h", "200px");
    renderCenter(assignView());
    const center = screen.getByRole("region", { name: "Last volley" }).parentElement!;
    expect(center.style.getPropertyValue("--banner-clear")).toBe("0px");
  });
});

describe("battle unit tags show the whole name (T-0494, WINDOWS_VERIFY G)", () => {
  it("wraps a long name instead of cutting it with an ellipsis", () => {
    const tag = rule(".unitTag");
    expect(tag).not.toMatch(/text-overflow|white-space:\s*nowrap/);
    expect(tag).toMatch(/white-space:\s*normal/);
    // As wide as its cap once wrapped, not squeezed to the longest word.
    expect(tag).toMatch(/width:\s*max-content/);
  });
});

describe("full names in the roll boxes and the header (T-0438, review item 11)", () => {
  const overlaySource = readFileSync(resolve(__dirname, "BattleOverlay.tsx"), "utf8");
  const twoLines = (block: string) => {
    expect(block).toMatch(/-webkit-line-clamp:\s*2/);
    expect(block).not.toMatch(/text-overflow|white-space:\s*nowrap/);
  };

  it("names each roll box by the full faction name and wraps it to two reserved lines", () => {
    renderCenter({ ...assignView(), step: "ROLL", assigning: null, required: {} } as unknown as BattleView);
    for (const name of ["The Barony of Letnev", "The Federation of Sol"]) {
      const box = screen.getByRole("region", { name: `${name}: combat roll` });
      expect(within(box).getByText(name).getAttribute("title")).toBe(name);
    }
    const head = rule(".rollSideHead b");
    twoLines(head);
    // Both sides' roll buttons start at the same height whatever the name length (T-0153).
    expect(head).toMatch(/min-height:\s*2\.4em/);
  });

  it("wraps the header's place and faction names instead of cutting them", () => {
    twoLines(rule(".topTitle small"));
    expect(rule(".topTitle small")).toMatch(/white-space:\s*normal/);
    twoLines(rule(".vsNameText"));
    expect(overlaySource).toMatch(/className=\{styles\.vsNameText\} title=\{a\.name\}/);
    expect(overlaySource).toMatch(/className=\{styles\.vsNameText\} title=\{d\.name\}/);
    expect(overlaySource).toMatch(/<small title=\{`\$\{view\.position\} · \$\{where\}`\}>/);
  });
});

describe("fleet captions do not overlap (review item 5)", () => {
  it("cuts the caption to one line and keeps the full text on hover", () => {
    const text = "Fleet withdrew to Egress Left (FRAC8) - Archon Vail (203)";
    render(<WipedCaption text={text} />);
    expect(screen.getByText(text).getAttribute("title")).toBe(text);
    const wiped = rule(".wiped");
    expect(wiped).toMatch(/white-space:\s*nowrap/);
    expect(wiped).toMatch(/overflow:\s*hidden/);
    expect(wiped).toMatch(/text-overflow:\s*ellipsis/);
    expect(wiped).toMatch(/max-width:\s*100%/);
  });
});

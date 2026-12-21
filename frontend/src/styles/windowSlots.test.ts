/*
 * Window slot default places (T-0740, user decision 2026-12-19 option 1): every slot's place is
 * declared once in windowSlots.css, the windows carry only their look, nothing starts above the
 * top bar / banner slot, and the stylesheet sets no layer or colour. The rectangles themselves
 * are checked in a browser by T-0741 (`/dev/slots`, four viewports).
 */
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";
import {
  DECISION_MAY_COVER,
  WINDOW_SLOT_DECISION_CLASS,
  WINDOW_SLOTS,
  type WindowSlotId,
} from "@/shared/layout/windowSlots";

const read = (path: string) => readFileSync(resolve(__dirname, path), "utf8");
const stripComments = (css: string) => css.replace(/\/\*[\s\S]*?\*\//g, "");
const slots = stripComments(read("windowSlots.css"));

/** The body of the first rule whose selector list starts with `selector`. */
function block(css: string, selector: string): string {
  const start = css.indexOf(`${selector} {`);
  const list = start >= 0 ? start : css.indexOf(`${selector},`);
  expect(list, `${selector} rule exists`).toBeGreaterThanOrEqual(0);
  const open = css.indexOf("{", list);
  return css.slice(open + 1, css.indexOf("}", open));
}

/** Where each slot's default place is declared in windowSlots.css. */
const SLOT_SELECTOR: Record<WindowSlotId, string> = {
  decision: `.${WINDOW_SLOT_DECISION_CLASS}`,
  action: '[data-window-slot="action"]',
  "move-route": '[data-window-slot="move-route"]',
  response: '[data-window-slot="response"]',
  phase: '[data-window-slot="phase"]',
  "decisions-column": '[data-window-slot="decisions-column"]',
  "turn-cards": '[data-window-slot="turn-cards"]',
  "turn-actions": '[data-window-slot="turn-actions"]',
  "game-state": '[data-slot-frame="game-state"]',
  chat: '[data-window-slot="chat"]',
  "chess-clock": '[data-window-slot="chess-clock"]',
};

/** The window component and module CSS rule that must carry only the look. */
const OWNERS: { slot: WindowSlotId; tsx: string; css: string; rule: string }[] = [
  { slot: "action", tsx: "../domains/game-shell/components/TacticalActionWindow/TacticalActionWindow.tsx", css: "../domains/game-shell/components/TacticalActionWindow/TacticalActionWindow.module.css", rule: ".window" },
  { slot: "response", tsx: "../domains/game-shell/components/TacticalActionWindow/SpaceCannonResponseWindow.tsx", css: "../domains/game-shell/components/TacticalActionWindow/TacticalActionWindow.module.css", rule: ".window" },
  { slot: "move-route", tsx: "../domains/movement/MoveRouteBox.tsx", css: "../domains/movement/MoveRouteBox.module.css", rule: ".box" },
  { slot: "phase", tsx: "../domains/game-shell/components/StatusPhasePanel/StatusPhasePanel.tsx", css: "../domains/game-shell/components/StatusPhasePanel/StatusPhasePanel.module.css", rule: ".panel" },
  { slot: "decisions-column", tsx: "../domains/offers/DecisionColumn.tsx", css: "../domains/offers/AbilityPrompts.module.css", rule: ".stack" },
  { slot: "turn-cards", tsx: "../domains/game-shell/components/TurnControls/TurnControls.tsx", css: "../domains/game-shell/components/TurnControls/TurnControls.module.css", rule: ".cardZone" },
  { slot: "turn-actions", tsx: "../domains/game-shell/components/TurnControls/TurnControls.tsx", css: "../domains/game-shell/components/TurnControls/TurnControls.module.css", rule: ".actionZone" },
  { slot: "game-state", tsx: "../domains/game-shell/components/GameStatePanel.tsx", css: "../shared/ui/map/MapUI.module.css", rule: ".gameStateOverlay" },
  { slot: "chat", tsx: "../domains/chat/ChatPanel.tsx", css: "../domains/chat/ChatPanel.module.css", rule: ".panel" },
  { slot: "chess-clock", tsx: "../domains/clock/ChessClockPanel.tsx", css: "../domains/clock/ChessClockPanel.module.css", rule: ".bar" },
];

describe("window slot default places (T-0740)", () => {
  it("is loaded globally with the theme tokens", () => {
    expect(read("theme.css")).toMatch(/@import "\.\/windowSlots\.css";/);
  });

  it("declares a place for every slot, each starting at or below the top bar and banner slot", () => {
    expect(slots).toMatch(
      /--slot-top:\s*calc\(max\(var\(--map-viewport-top, 0px\), var\(--banner-slot-h, 0px\)\) \+ var\(--slot-gap\)\)/,
    );
    for (const slot of WINDOW_SLOTS) {
      const body = block(slots, SLOT_SELECTOR[slot]);
      // Anchored either by its top (from a --slot-* edge) or by its bottom (from --slot-bottom).
      const top = body.match(/(?:^|;)\s*top:\s*([^;]+);/)?.[1] ?? "";
      const bottom = body.match(/(?:^|;)\s*bottom:\s*([^;]+);/)?.[1] ?? "";
      const padding = body.match(/(?:^|;)\s*padding:\s*([^;]+);/)?.[1] ?? "";
      const anchor = `${top} ${bottom} ${padding}`;
      expect(anchor, `${slot} has a declared place`).toMatch(/var\(--(slot-|start)/);
      expect(top, `${slot} top is no px literal`).not.toMatch(/^\s*\d/);
    }
    // Every column edge that a top reads derives from --slot-top (so from the bar and banner).
    expect(slots).toMatch(/--slot-right-top:\s*calc\(var\(--slot-top\) \+ var\(--slot-tools-h\)\)/);
    expect(block(slots, SLOT_SELECTOR.phase)).toMatch(/--start:\s*var\(--slot-top\)/);
  });

  it("lets the decision window grow left only to its readable minimum and never past the edge", () => {
    expect(slots).toMatch(/--slot-decision-min:\s*720px/);
    expect(slots).toMatch(
      /--slot-decision-left:\s*max\(\s*var\(--slot-edge\),\s*min\(var\(--slot-centre-x\), calc\(var\(--slot-centre-end\) - var\(--slot-decision-min\)\)\)\s*\)/,
    );
    // It ends at the right column (never over chat or the Decisions column's corner).
    expect(block(slots, SLOT_SELECTOR.decision)).toMatch(/calc\(var\(--vw-ui\) - var\(--slot-centre-end\)\)/);
    // The left column's clock is not a waiting window.
    expect(DECISION_MAY_COVER).not.toContain("chess-clock");
    expect(slots).toMatch(/clamp\(\s*0px,[\s\S]*?var\(--slot-clock-reserve\)\s*\)/);
  });

  it("keeps both turn slots on the left and reserves the right foot for chat", () => {
    for (const id of ["turn-cards", "turn-actions"] as const) {
      const panel = block(slots, SLOT_SELECTOR[id]);
      expect(panel).toContain("left: var(--slot-left-x)");
      expect(panel).not.toContain("right:");
    }
    expect(block(slots, SLOT_SELECTOR.chat)).toContain("right: var(--slot-right-inset)");
    expect(block(slots, SLOT_SELECTOR["decisions-column"])).toContain("var(--slot-chat-reserve)");
  });

  it("keeps a tall game-state panel reachable: the capped frame scrolls, the clipping panel is uncapped", () => {
    const frame = block(slots, SLOT_SELECTOR["game-state"]);
    expect(frame).toMatch(
      /--slot-game-state-h:\s*calc\(var\(--slot-turn-top\) - var\(--slot-top\) - var\(--slot-clock-reserve\) - var\(--slot-gap\)\)/,
    );
    expect(frame).toMatch(/max-height:\s*var\(--slot-game-state-h\)/);
    // The frame is the scroller (MapUI .gameStateOverlay) ...
    const overlay = block(stripComments(read("../shared/ui/map/MapUI.module.css")), "\n.gameStateOverlay");
    expect(overlay).toMatch(/overflow-y:\s*(auto|scroll)/);
    // ... and the panel clips its own overflow, so no slot rule may cap it (T-0740 review).
    expect(read("../domains/game-shell/components/GameStatePanel.module.css")).toMatch(
      /\.panel \{[^}]*overflow: hidden/,
    );
    expect(slots).not.toContain('[data-window-slot="game-state"]');
  });

  it("caps the route box at its column foot even with a resized (inline) height", () => {
    // /dev/slots below 2560 (T-0740 shots): the route box ran off the bottom edge.
    expect(block(slots, SLOT_SELECTOR["move-route"])).toMatch(/max-height:\s*var\(--slot-route-h\)/);
  });

  it("reserves room for optional windows only while they are mounted", () => {
    for (const slot of ["chess-clock", "chat", "move-route"]) {
      expect(slots).toContain(`:root:has([data-window-slot="${slot}"])`);
    }
  });

  it("puts the closed-chat launcher in the chat slot, reserving only its own room (T-0760)", () => {
    expect(read("../domains/chat/ChatPanel.tsx")).toMatch(/data-window-slot="chat"\s+data-chat-launcher/);
    expect(block(slots, ':root:has([data-window-slot="chat"][data-chat-launcher])')).toMatch(
      /--slot-chat-reserve:\s*calc\(var\(--slot-chat-launcher\) \+ var\(--slot-gap\)\)/,
    );
    const launcher = block(stripComments(read("../domains/chat/ChatPanel.module.css")), "\n.launcher");
    expect(launcher).not.toMatch(/(^|;|\n)\s*(left|top|right|bottom|inset):/);
  });

  it("sets no layer and no colour (layers: zIndexVariables.css, colours: ds tokens)", () => {
    expect(slots).not.toMatch(/z-index/);
    expect(slots).not.toMatch(/#[0-9a-f]{3,8}\b|rgba?\(|hsla?\(|oklch\(/i);
  });

  it.each(OWNERS)("$slot: the window marks its slot and its CSS keeps only the look", ({ slot, tsx, css, rule }) => {
    const source = read(tsx);
    if (slot === "game-state") {
      expect(source).toContain('data-window-slot="game-state"');
      expect(read("../domains/game-shell/components/layouts/PannableMapView.tsx")).toContain(
        'data-slot-frame="game-state"',
      );
    } else {
      expect(source).toMatch(new RegExp(`data-window-slot(=\\{[^}]*|=|"?: ?)"${slot}"`));
    }
    const base = block(stripComments(read(css)), `\n${rule}`);
    expect(base, `${rule} declares no default place`).not.toMatch(/(^|;|\n)\s*(left|top|right|bottom|inset):/);
  });
});

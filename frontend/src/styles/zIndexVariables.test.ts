import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { createElement, Fragment } from "react";
import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { Box } from "@/ds/Box";
import { FullscreenWindow } from "@/ds";
import { KEEPS_HAND } from "@/hooks/useDecisionZone";

/**
 * Stacking layers come only from zIndexVariables.css (AGENTS.md "Window layout").
 * T-0440: a production granted by a card during combat is acted in by its owner while the battle
 * stays mounted underneath. T-0662 (user decision 2026-12-17) settles the order as
 * dock > battle > grant: battle/invasion (KEEPS_HAND) portal into #ds-scene-portal-root
 * (--z-scene-portal) below the hand dock, the grant stays in #root at --z-grant-window below the
 * scene portal, and modals/popovers stay in #ds-portal-root (--z-app-modal) above the dock.
 */
const css = readFileSync(resolve(__dirname, "zIndexVariables.css"), "utf-8");
const productionCss = readFileSync(
  resolve(__dirname, "../domains/production/ProductionOverlay.module.css"),
  "utf-8",
);
const appModalCss = readFileSync(resolve(__dirname, "../shared/ui/AppModal.module.css"), "utf-8");
const relicCss = readFileSync(
  resolve(__dirname, "../domains/relics/RelicReveal.module.css"),
  "utf-8",
);
const factionBriefingTsx = readFileSync(
  resolve(__dirname, "../domains/briefing/FactionBriefing.tsx"),
  "utf-8",
);
const baseCss = readFileSync(resolve(__dirname, "../ds/base.css"), "utf-8");
const decisionsCss = readFileSync(resolve(__dirname, "../domains/offers/AbilityPrompts.module.css"), "utf-8");
const noticeCss = readFileSync(
  resolve(__dirname, "../domains/game-shell/components/Notifications/NotificationArea.module.css"),
  "utf-8",
);
const fullscreenWindowTsx = readFileSync(
  resolve(__dirname, "../ds/FullscreenWindow.tsx"),
  "utf-8",
);
const bottomDockCss = readFileSync(
  resolve(
    __dirname,
    "../domains/game-shell/components/BottomHandDock/BottomHandDock.module.css",
  ),
  "utf-8",
);
const themeTokensCss = readFileSync(resolve(__dirname, "themeSharedTokens.css"), "utf-8");
const gameMapPageTsx = readFileSync(resolve(__dirname, "../pages/GameMapPage.tsx"), "utf-8");

/** The value of a declaration (line-anchored), never of a token-shaped comment. */
function tokenIn(source: string, name: string): number {
  // Comments are stripped first, so a number quoted in prose can never answer for a declaration.
  const text = source.replace(/\/\*[\s\S]*?\*\//g, "");
  const match = text.match(new RegExp(`^[ \\t]*--${name}\\s*:\\s*(\\d+)\\s*;`, "m"));
  if (!match) throw new Error(`--${name} is not declared`);
  return Number(match[1]);
}
const token = (name: string) => tokenIn(css, name);

/** The z-index token named by a CSS rule (comments stripped). */
function zIndexTokenInRule(source: string, selector: string): string {
  const text = source.replace(/\/\*[\s\S]*?\*\//g, "");
  const match = new RegExp(`${selector}\\s*\\{[^}]*z-index:\\s*var\\(--([a-z0-9-]+)`).exec(
    text,
  );
  if (!match) throw new Error(`no z-index token for ${selector}`);
  return match[1];
}

/**
 * Effective layer of an element in the document-level stacking context. Portal roots create the
 * outer stacking contexts; elements staying in #root stack by their own rule's z-index token.
 */
function computedLayer(element: Element): number {
  if (element.closest("#ds-scene-portal-root")) {
    return token(zIndexTokenInRule(baseCss, "#ds-scene-portal-root"));
  }
  if (element.closest("#ds-portal-root")) {
    return token(zIndexTokenInRule(baseCss, "#ds-portal-root"));
  }
  if (element.closest("[data-grant-window]")) {
    return token(zIndexTokenInRule(productionCss, "\\.overlay\\[data-grant-window\\]"));
  }
  if (element.closest('section[aria-label="Your hand"]')) {
    return token(zIndexTokenInRule(bottomDockCss, "\\.dock"));
  }
  throw new Error("element has no known stacking layer");
}

/** A stripped CSS block body matched by `pattern` (first capture group). */
function cssBlockBody(source: string, pattern: RegExp): string {
  const text = source.replace(/\/\*[\s\S]*?\*\//g, "");
  const match = pattern.exec(text);
  if (!match) throw new Error(`missing CSS block ${pattern}`);
  return match[1];
}

function pxDeclaration(block: string, name: string): number {
  const match = new RegExp(`--${name}\\s*:\\s*(\\d+)px`).exec(block);
  if (!match) throw new Error(`missing --${name} in block`);
  return Number(match[1]);
}

describe("z-index layers", () => {
  it("keeps open header disclosures above guides but below modals and reactions", () => {
    expect(token("z-header-disclosure")).toBeGreaterThan(token("z-tutorial"));
    expect(token("z-header-disclosure")).toBeLessThan(token("z-app-modal"));
    expect(token("z-header-disclosure")).toBeLessThan(token("z-reaction"));
  });

  // T-0662: only KEEPS_HAND scenes (battle, invasion) portal into the scene layer below the hand
  // dock; covering scenes and modals/popovers stay in the modal layer above it.
  it("puts the scene portal layer below the dock and the modal portal layer above it", () => {
    expect(token("z-scene-portal")).toBeLessThan(token("z-bottom-dock"));
    expect(token("z-bottom-dock")).toBeLessThan(token("z-app-modal"));
    const base = baseCss.replace(/\/\*[\s\S]*?\*\//g, "");
    expect(base).toMatch(
      /#ds-scene-portal-root\s*\{[^}]*z-index:\s*var\(--z-scene-portal/,
    );
    expect(base).toMatch(/#ds-portal-root\s*\{[^}]*z-index:\s*var\(--z-app-modal/);
    expect(fullscreenWindowTsx).toMatch(
      /const keepsHand = rest\["data-keeps-hand"\] !== undefined;/,
    );
    expect(fullscreenWindowTsx).toMatch(
      /const portalRoot = keepsHand \? getScenePortalRoot\(\) : getPortalRoot\(\);/,
    );
    expect(fullscreenWindowTsx).toMatch(/Dialog\.Portal container=\{portalRoot\}/);
  });

  // T-0662 user decision 2026-12-17: order is dock > battle > grant. The grant stays above the
  // battle's local token but below the scene portal context that wraps battle/invasion, and
  // below the dock.
  it("puts the granted production window below the scene portal and dock, above the battle token", () => {
    expect(token("z-grant-window")).toBeGreaterThan(token("z-battle-overlay"));
    expect(token("z-grant-window")).toBeLessThan(token("z-scene-portal"));
    expect(token("z-grant-window")).toBeLessThan(token("z-bottom-dock"));
    expect(token("z-grant-window")).toBeGreaterThan(token("z-overlay-window"));
  });

  // T-0662: compute the effective document-context stacking from the real rendered portal
  // ancestry (battle is a real KEEPS_HAND FullscreenWindow, not a fake div) plus the actual
  // portal-root / grant / dock rules: dock > battle > grant.
  it("computes the real stacking of the battle, grant and hand dock: dock > battle > grant", async () => {
    const { container } = render(
      createElement(
        Fragment,
        null,
        createElement("aside", { "data-grant-window": "" }),
        createElement("section", { "aria-label": "Your hand" }),
        createElement(
          FullscreenWindow,
          {
            label: "Space combat",
            layout: "scene",
            sceneZ: "var(--z-battle-overlay)",
            "data-fullscreen-overlay": "",
            ...KEEPS_HAND,
          },
          "Battle",
        ),
      ),
    );
    const battle = await screen.findByRole("dialog", { name: "Space combat" });
    const grant = container.querySelector("[data-grant-window]");
    const dock = container.querySelector('section[aria-label="Your hand"]');
    expect(grant).not.toBeNull();
    expect(dock).not.toBeNull();
    const battleLayer = computedLayer(battle);
    const grantLayer = computedLayer(grant!);
    const dockLayer = computedLayer(dock!);
    expect(battleLayer).toBeGreaterThan(grantLayer);
    expect(dockLayer).toBeGreaterThan(battleLayer);
  });

  it("routes the granted production window through the grant token", () => {
    expect(productionCss).toMatch(
      /\.overlay\[data-grant-window\]\s*\{[^}]*z-index:\s*var\(--z-grant-window/,
    );
  });

  // T-0457: window pills (minimized AppModal / PromptDock, "Open production" - the only way back
  // into a hidden granted production) live in the shared pill tray on --z-minimized-pill.
  it("routes the pill tray and dragged-out pills through the minimized-pill token", () => {
    expect(appModalCss).toMatch(/\.tray\s*\{[^}]*z-index:\s*var\(--z-minimized-pill/);
    expect(appModalCss).toMatch(/\.pill\s*\{[^}]*z-index:\s*var\(--z-minimized-pill/);
  });

  it("puts the pill tray above the battle and a granted production, below modals and reactions", () => {
    expect(token("z-minimized-pill")).toBeGreaterThan(token("z-battle-overlay"));
    expect(token("z-minimized-pill")).toBeGreaterThan(token("z-grant-window"));
    expect(token("z-minimized-pill")).toBeLessThan(token("z-app-modal"));
    expect(token("z-minimized-pill")).toBeLessThan(token("z-reaction"));
  });

  it("keeps the granted production window below modals and reactions", () => {
    expect(token("z-grant-window")).toBeLessThan(token("z-app-modal"));
    expect(token("z-reaction")).toBeGreaterThan(token("z-grant-window"));
  });

  // T-0529: the relic reveal moved onto the shared scene shell; its layer is a token now, and
  // the token keeps the scene's former hard-coded stacking (3300).
  it("puts the relic reveal on its token at its former layer, below modals and reactions", () => {
    expect(token("z-relic-reveal")).toBe(3300);
    expect(token("z-relic-reveal")).toBeGreaterThan(token("z-battle-overlay"));
    expect(token("z-relic-reveal")).toBeLessThan(token("z-app-modal"));
    expect(token("z-relic-reveal")).toBeLessThan(token("z-reaction"));
    expect(relicCss).not.toMatch(/z-index:\s*\d/);
  });

  // T-0908: a live reaction in the Decisions panel is above every scene, phase window and modal;
  // the one notice, which leaves by itself, is above both. Tooltips lie over all of them.
  it("puts a live reaction and the notice above every scene and modal, below tooltips", () => {
    for (const scene of ["z-relic-reveal", "z-scene-portal", "z-battle-overlay", "z-invasion-overlay", "z-overlay-window", "z-exploration-overlay"]) {
      expect(token("z-reaction"), scene).toBeGreaterThan(token(scene));
    }
    expect(token("z-reaction")).toBeGreaterThan(token("z-app-modal"));
    expect(token("z-toast")).toBeGreaterThan(token("z-reaction"));
    expect(token("z-tooltip")).toBeGreaterThan(token("z-toast"));
    expect(zIndexTokenInRule(decisionsCss, "\\.stack\\[data-live\\]")).toBe("z-reaction");
    expect(zIndexTokenInRule(noticeCss, "\\.area")).toBe("z-toast");
  });

  // T-0617: the faction briefing sits above the setup overlay and below the intro overlay.
  it("puts the faction briefing above setup and below the intro on its own token", () => {
    expect(token("z-faction-briefing")).toBeGreaterThan(token("z-setup-overlay"));
    expect(token("z-faction-briefing")).toBeLessThan(token("z-intro-overlay"));
    expect(factionBriefingTsx).toMatch(/zIndex="var\(--z-faction-briefing\)"/);
  });

  it("reads declarations, never a token-shaped comment", () => {
    expect(tokenIn(":root {\n  --z-grant-window: 2950;\n}", "z-grant-window")).toBe(2950);
    expect(() =>
      tokenIn("/*\n--z-grant-window: 9999;\n*/", "z-grant-window"),
    ).toThrow();
  });
});

describe("map viewport top at :root (T-0662)", () => {
  const baseRoot = cssBlockBody(themeTokensCss, /:root\s*\{([^}]*)\}/);
  const desktopRoot = cssBlockBody(
    themeTokensCss,
    /:root:where\(\[data-lw-min-768\]\)\s*\{([^}]*)\}/,
  );
  const channelRoot = cssBlockBody(
    themeTokensCss,
    /:root:where\(\[data-lw-max-767_9\]\):has\(\[data-channel-links\]\)\s*\{([^}]*)\}/,
  );
  const cleanRoot = cssBlockBody(themeTokensCss, /:root\[data-clean-view\]\s*\{([^}]*)\}/);

  it("resolves the real chrome height at :root for each width and clean view", () => {
    expect(baseRoot).toMatch(
      /--map-viewport-top:\s*calc\(var\(--app-header-height\) \+ var\(--map-tabs-height\)\);/,
    );
    expect(desktopRoot).toMatch(
      /--map-viewport-top:\s*calc\(var\(--app-header-height\) \+ var\(--map-tabs-height\)\);/,
    );
    expect(channelRoot).toMatch(
      /--map-viewport-top:\s*calc\(var\(--app-header-height\) \+ var\(--map-tabs-height\)\);/,
    );
    expect(cleanRoot).toMatch(/--map-viewport-top:\s*0px;/);

    const header = pxDeclaration(baseRoot, "app-header-height");
    const narrowTabs = pxDeclaration(baseRoot, "map-tabs-height");
    const desktopTabs = pxDeclaration(desktopRoot, "map-tabs-height");
    const channelTabs = pxDeclaration(channelRoot, "map-tabs-height");
    expect(header).toBe(60);
    expect(narrowTabs).toBe(54);
    expect(desktopTabs).toBe(44);
    expect(channelTabs).toBe(80);

    expect(header + narrowTabs).toBe(114); // narrow without channel links
    expect(header + channelTabs).toBe(140); // narrow with channel links
    expect(header + desktopTabs).toBe(104); // desktop
  });

  it("leaves [data-channel-links] absent when hasChannelLinks is false", () => {
    expect(gameMapPageTsx).toMatch(
      /const hasChannelLinks = !!\(data\?\.actionsJumpLink \|\| data\?\.tableTalkJumpLink\);/,
    );
    expect(gameMapPageTsx).toMatch(/mod=\{\{ "channel-links": hasChannelLinks \}\}/);
    const { container, rerender } = render(
      createElement(Box, { mod: { "channel-links": false } }),
    );
    expect(container.firstElementChild).not.toHaveAttribute("data-channel-links");
    rerender(createElement(Box, { mod: { "channel-links": true } }));
    expect(container.firstElementChild).toHaveAttribute("data-channel-links", "true");
  });
});

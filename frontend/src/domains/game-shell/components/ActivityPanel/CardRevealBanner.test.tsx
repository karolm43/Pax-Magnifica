import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { Activity, ActivityEntry } from "@/api/useBoardEditor";
import { getExploration } from "@/entities/lookup/explorations";
import { getActionCard } from "@/entities/lookup/actionCards";
import {
  CardRevealDock,
  CardRevealPanel,
  REVEAL_AUTO_COLLAPSE_MS,
  revealChipText,
  revealFrom,
} from "./CardRevealBanner";
import { describeActivity, revealOutcomeText, type ActivityContext } from "./describeActivity";

const ctx: ActivityContext = {
  players: { p1: { faction: "sol", color: "blue", display_name: "Ala", is_bot: false } },
  systemName: (pos) => pos,
  systemHint: () => "",
};

const activity = {
  kind: "tactical",
  action: "action_card.play",
  actor_id: "p1",
  target_id: null,
  subject: "arch_expedition",
  detail: null,
  round: 1,
  phase: "action",
  facts: [
    { type: "card_revealed", player_id: "p1", value: "crf1", detail: "relic_fragment" },
    { type: "card_revealed", player_id: "p1", value: "dyson_sphere", detail: "discarded" },
    { type: "card_reveal_source", player_id: "p1", value: "action_card:arch_expedition" },
  ],
} as unknown as Activity;

const entry = { seq: 4, is_current: true, created_at: null, activity } as ActivityEntry;

describe("card reveals resolved by the engine (core.card_reveal)", () => {
  it("revealFrom reads every revealed card, its fate and the source by full name", () => {
    const reveal = revealFrom(entry);
    expect(reveal?.cards).toEqual([
      { card: "crf1", outcome: "relic_fragment" },
      { card: "dyson_sphere", outcome: "discarded" },
    ]);
    expect(reveal?.source).toBe(getActionCard("arch_expedition")?.name);
    expect(reveal?.player).toBe("p1");
    expect(revealFrom({ ...entry, activity: { ...activity, facts: [] } })).toBeNull();
  });

  it("Erwan's Covenant: only the drawn cards, and the source is the hero's name", () => {
    const heroActivity = {
      ...activity,
      subject: "keleresheroharka",
      facts: [
        { type: "card_revealed", player_id: "p1", value: "sabo1", detail: "drawn" },
        { type: "card_reveal_source", player_id: "p1", value: "leaders:keleresheroharka" },
      ],
    } as unknown as Activity;
    const reveal = revealFrom({ ...entry, activity: heroActivity });
    expect(reveal?.cards).toEqual([{ card: "sabo1", outcome: "drawn" }]);
    expect(reveal?.source).toBe("Harka Leeds");
  });

  it("the panel shows each card face up with what happened to it, in English", () => {
    const onClose = vi.fn();
    render(<CardRevealPanel reveal={revealFrom(entry)!} ctx={ctx} onClose={onClose} />);
    const region = screen.getByRole("region", { name: "Revealed cards" });
    expect(within(region).getByRole("heading", { level: 4 })).toHaveTextContent(
      /Ala revealed 2 cards — Archaeological Expedition/,
    );
    const items = within(region).getAllByRole("listitem");
    expect(items).toHaveLength(2);
    expect(items[0]).toHaveTextContent(getExploration("crf1")!.name);
    expect(items[0]).toHaveTextContent("gained as a relic fragment");
    expect(items[1]).toHaveTextContent("discarded");
    expect(region).not.toHaveTextContent("crf1");
    fireEvent.click(within(region).getByRole("button", { name: "Close revealed cards" }));
    expect(onClose).toHaveBeenCalled();
  });

  it("an exploration draw reaches the banner for every player (R_exploration/notes/2)", () => {
    // The backend emits the same ``card_revealed`` fact for a drawn exploration card (T-0274);
    // the banner needs no extra plumbing - it pops up from that fact alone.
    const exploration = {
      ...activity,
      kind: "exploration",
      action: "explore.draw",
      subject: "aw1",
      detail: "lodor",
      facts: [
        { type: "explore_card", player_id: "p1", value: "aw1", detail: "industrial" },
        { type: "card_revealed", player_id: "p1", value: "aw1", detail: "drawn" },
      ],
    } as unknown as Activity;
    const reveal = revealFrom({ ...entry, activity: exploration });
    expect(reveal?.cards).toEqual([{ card: "aw1", outcome: "drawn" }]);
    expect(reveal?.player).toBe("p1");
    render(<CardRevealPanel reveal={reveal!} ctx={ctx} onClose={vi.fn()} />);
    const region = screen.getByRole("region", { name: "Revealed cards" });
    expect(within(region).getByRole("heading", { level: 4 })).toHaveTextContent(
      /Ala revealed 1 card/,
    );
    expect(within(region).getByRole("listitem")).toHaveTextContent(getExploration("aw1")!.name);
  });

  it.each([2, 3])("caps a %i-card reveal at the Council column width", (count) => {
    const css = readFileSync(resolve(__dirname, "CardRevealBanner.module.css"), "utf8");
    const rule = css.split(`.panel:has(.item:nth-child(${count}))`)[1]?.split("}")[0];
    expect(rule).toContain(`width: min(100%, calc(${count} * var(--face-width)`);
    expect(rule).toContain("var(--face-gap)");
  });

  it("centres incomplete reveal rows and aligns outcomes below equal-height faces", () => {
    const css = readFileSync(resolve(__dirname, "CardRevealBanner.module.css"), "utf8");
    expect(css).toMatch(/\.cards\s*\{[^}]*justify-content:\s*center/);
    expect(css).toMatch(/\.item > :first-child\s*\{[^}]*flex:\s*1;/);
    expect(css).toMatch(/\.outcome\s*\{[^}]*align-self:\s*center/);
  });

  it("the Activity feed tells each card and its fate, never a raw id", () => {
    const view = describeActivity(activity, ctx);
    render(
      <ul>
        {view.facts.map((f) => (
          <li key={f.key}>{f.text}</li>
        ))}
      </ul>,
    );
    const lines = screen.getAllByRole("listitem").map((li) => li.textContent ?? "");
    expect(lines.some((l) => /revealed .+ — gained as a relic fragment/.test(l))).toBe(true);
    expect(lines.some((l) => /— discarded$/.test(l))).toBe(true);
    expect(lines).toContain("Revealed by Archaeological Expedition");
    expect(lines.join(" ")).not.toMatch(/crf1|arch_expedition|relic_fragment/);
    expect(revealOutcomeText("drawn")).toBe("drawn");
  });

  it("the feed names a leader reveal source", () => {
    const leaderEntry = {
      ...activity,
      facts: [
        { type: "card_revealed", player_id: "p1", value: "sabo1", detail: "drawn" },
        { type: "card_reveal_source", player_id: "p1", value: "leaders:keleresheroharka" },
      ],
    } as unknown as Activity;
    const leaderView = describeActivity(leaderEntry, ctx);
    render(
      <ul>
        {leaderView.facts.map((f) => (
          <li key={f.key}>{f.text}</li>
        ))}
      </ul>,
    );
    const lines = screen.getAllByRole("listitem").map((li) => li.textContent ?? "");
    expect(lines).toContain("Revealed by Harka Leeds");
    expect(lines.join(" ")).not.toMatch(/keleresheroharka/);
  });

  it("an empty reveal source renders no Revealed by line", () => {
    const emptyEntry = {
      ...activity,
      facts: [
        { type: "card_revealed", player_id: "p1", value: "aw1", detail: "drawn" },
        { type: "card_reveal_source", player_id: "p1", value: "" },
      ],
    } as unknown as Activity;
    const emptyView = describeActivity(emptyEntry, ctx);
    render(
      <ul>
        {emptyView.facts.map((f) => (
          <li key={f.key}>{f.text}</li>
        ))}
      </ul>,
    );
    const emptyLines = screen.getAllByRole("listitem").map((li) => li.textContent ?? "");
    expect(emptyLines.join(" ")).not.toContain("Revealed by");
  });

  it("an exploration reveal names the explored planet in the banner (T-0487)", () => {
    const exploration = {
      ...activity,
      kind: "exploration",
      action: "explore.draw",
      subject: "aw1",
      detail: "lodor",
      facts: [
        { type: "card_revealed", player_id: "p1", value: "aw1", detail: "drawn", planet: "lodor", position: "101" },
      ],
    } as unknown as Activity;
    const reveal = revealFrom({ ...entry, activity: exploration });
    expect(reveal?.planet).toBe("lodor");
    expect(reveal?.position).toBe("101");
    render(<CardRevealPanel reveal={reveal!} ctx={ctx} onClose={vi.fn()} />);
    const region = screen.getByRole("region", { name: "Revealed cards" });
    expect(within(region).getByRole("heading", { level: 4 })).toHaveTextContent(/on Lodor/);
    expect(within(region).getByRole("heading", { level: 4 }).textContent).not.toMatch(/lodor/);
  });

  it("a frontier reveal names the system, and a fact without a place renders as before (T-0487)", () => {
    const frontierCtx: ActivityContext = {
      ...ctx,
      systemName: (pos) => (pos === "42" ? "Krell" : pos),
    };
    const frontier = {
      ...activity,
      kind: "exploration",
      action: "explore.draw",
      subject: "urf1",
      facts: [
        { type: "card_revealed", player_id: "p1", value: "urf1", detail: "drawn", planet: null, position: "42" },
      ],
    } as unknown as Activity;
    const reveal = revealFrom({ ...entry, activity: frontier });
    expect(reveal?.planet).toBeNull();
    expect(reveal?.position).toBe("42");
    render(<CardRevealPanel reveal={reveal!} ctx={frontierCtx} onClose={vi.fn()} />);
    const region = screen.getByRole("region", { name: "Revealed cards" });
    expect(within(region).getByRole("heading", { level: 4 })).toHaveTextContent(/in Krell/);

    const plain = revealFrom(entry);
    expect(plain?.planet).toBeNull();
    expect(plain?.position).toBeNull();
  });
});

describe("the reveal folds into a chip (T-0491, PT-01)", () => {
  const reveal = revealFrom(entry)!;
  const chipName = new RegExp(`^Revealed: ${getExploration("crf1")!.name} \\+1$`);

  afterEach(() => {
    vi.useRealTimers();
    document.querySelectorAll("[data-ds-window]").forEach((el) => el.remove());
  });

  it("collapses to a chip after the auto-collapse timer", () => {
    vi.useFakeTimers();
    render(<CardRevealDock reveal={reveal} ctx={ctx} onDismiss={vi.fn()} />);
    expect(screen.getByRole("region", { name: "Revealed cards" })).toBeInTheDocument();
    act(() => { vi.advanceTimersByTime(REVEAL_AUTO_COLLAPSE_MS - 100); });
    expect(screen.getByRole("region", { name: "Revealed cards" })).toBeInTheDocument();
    act(() => { vi.advanceTimersByTime(200); });
    expect(screen.queryByRole("region", { name: "Revealed cards" })).toBeNull();
    expect(screen.getByRole("button", { name: chipName })).toBeInTheDocument();
  });

  it("collapses as soon as a decision window (data-ds-window) opens", async () => {
    render(<CardRevealDock reveal={reveal} ctx={ctx} onDismiss={vi.fn()} />);
    expect(screen.getByRole("region", { name: "Revealed cards" })).toBeInTheDocument();
    const win = document.createElement("div");
    win.setAttribute("data-ds-window", "modal");
    act(() => {
      document.body.appendChild(win);
    });
    await waitFor(() =>
      expect(screen.queryByRole("region", { name: "Revealed cards" })).toBeNull(),
    );
    expect(screen.getByRole("button", { name: chipName })).toBeInTheDocument();
  });

  it("the chip expands on click and X dismisses it in either state", () => {
    vi.useFakeTimers();
    const onDismiss = vi.fn();
    render(<CardRevealDock reveal={reveal} ctx={ctx} onDismiss={onDismiss} />);
    fireEvent.click(screen.getByRole("button", { name: "Collapse revealed cards" }));
    fireEvent.click(screen.getByRole("button", { name: chipName }));
    const region = screen.getByRole("region", { name: "Revealed cards" });
    // Expanded on request: no auto-collapse timer.
    act(() => { vi.advanceTimersByTime(REVEAL_AUTO_COLLAPSE_MS * 2); });
    expect(region).toBeInTheDocument();
    fireEvent.click(within(region).getByRole("button", { name: "Close revealed cards" }));
    fireEvent.click(screen.getByRole("button", { name: "Collapse revealed cards" }));
    fireEvent.click(screen.getByRole("button", { name: "Close revealed cards" }));
    expect(onDismiss).toHaveBeenCalledTimes(2);
  });

  it("a newer reveal expands again", () => {
    vi.useFakeTimers();
    const { rerender } = render(<CardRevealDock reveal={reveal} ctx={ctx} onDismiss={vi.fn()} />);
    act(() => { vi.advanceTimersByTime(REVEAL_AUTO_COLLAPSE_MS + 1); });
    expect(screen.queryByRole("region", { name: "Revealed cards" })).toBeNull();
    rerender(<CardRevealDock reveal={{ ...reveal, seq: 9 }} ctx={ctx} onDismiss={vi.fn()} />);
    expect(screen.getByRole("region", { name: "Revealed cards" })).toBeInTheDocument();
    act(() => { vi.advanceTimersByTime(REVEAL_AUTO_COLLAPSE_MS + 1); });
    expect(screen.queryByRole("region", { name: "Revealed cards" })).toBeNull();
  });

  it("chip text names the first card and counts the rest", () => {
    expect(revealChipText({ ...reveal, cards: [{ card: "dyson_sphere", outcome: null }] })).toBe(
      `Revealed: ${getExploration("dyson_sphere")?.name ?? "Dyson Sphere"}`,
    );
  });
});

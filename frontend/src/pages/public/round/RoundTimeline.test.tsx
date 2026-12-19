/**
 * Round timeline (T-0482): four phase stations as DS Tabs in round order.
 * Selecting a station shows its title + intro line (verbatim from CHAPTERS,
 * never the full chapter — that stays below), the art, a "Read the full
 * chapter" anchor and the `/rules` topic links (return context preserved).
 * Keyboard behaviour (arrows, Home/End) is the DS/Base UI tabs primitive's.
 */
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";
import { chapterById } from "@/domains/tutorial/tutorialContent";
import { RoundTimeline } from "./RoundTimeline";

function renderTimeline(path = "/round") {
  render(
    <MemoryRouter initialEntries={[path]}>
      <RoundTimeline />
    </MemoryRouter>,
  );
}

afterEach(() => {
  vi.unstubAllGlobals();
  document.documentElement.style.removeProperty("--ui-scale");
  document.documentElement.style.zoom = "";
  Object.defineProperty(window, "innerWidth", { value: 1024, configurable: true });
  Object.defineProperty(window, "innerHeight", { value: 768, configurable: true });
});

describe("RoundTimeline", () => {
  it("shows the four phase stations as tabs in round order, queried by accessible name", () => {
    renderTimeline();
    const strategy = screen.getByRole("tab", { name: "Strategy phase" });
    const action = screen.getByRole("tab", { name: "Action phase" });
    const status = screen.getByRole("tab", { name: "Status phase" });
    const agenda = screen.getByRole("tab", { name: "Agenda phase" });

    // DOM order = round order.
    expect(strategy.compareDocumentPosition(action) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(action.compareDocumentPosition(status) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(status.compareDocumentPosition(agenda) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();

    expect(strategy).toHaveAttribute("aria-selected", "true");
    expect(screen.getByRole("tabpanel", { name: "Strategy phase" })).toBeVisible();
  });

  it("every tab's aria-controls resolves to a mounted panel", () => {
    renderTimeline();
    for (const tab of screen.getAllByRole("tab")) {
      const controls = tab.getAttribute("aria-controls");
      expect(controls).toBeTruthy();
      expect(document.getElementById(controls ?? "")).not.toBeNull();
    }
  });

  it("shows only the title + intro line in the panel, with a link to the full chapter below", async () => {
    renderTimeline();
    const user = userEvent.setup();

    await user.click(screen.getByRole("tab", { name: "Agenda phase" }));

    const panel = screen.getByRole("tabpanel", { name: "Agenda phase" });
    expect(within(panel).getByText(chapterById("agenda").title)).toBeVisible();
    expect(within(panel).getByText(chapterById("agenda").intro)).toBeVisible();
    // The full chapter (points, hint) is not repeated in the panel.
    expect(within(panel).queryByText(chapterById("agenda").points[0])).toBeNull();
    const readFull = within(panel).getByRole("link", { name: "Read the full chapter" });
    expect(readFull).toHaveAttribute("href", "#round-chapter-agenda");
    // The agenda station illustrates itself with the real AgendaCard.
    expect(within(panel).getByText(/Anti-Intellectual Revolution/)).toBeVisible();
  });

  it("moves the selection with ArrowRight/ArrowLeft and jumps with Home/End", async () => {
    renderTimeline();
    const user = userEvent.setup();

    const strategyTab = screen.getByRole("tab", { name: "Strategy phase" });
    // Click (not .focus()) so Base UI registers the tab as focused before keys.
    await user.click(strategyTab);
    await user.keyboard("{ArrowRight}");

    const actionTab = screen.getByRole("tab", { name: "Action phase" });
    expect(actionTab).toHaveAttribute("aria-selected", "true");
    expect(actionTab).toHaveFocus();
    expect(screen.getByRole("tabpanel", { name: "Action phase" })).toBeVisible();
    expect(
      within(screen.getByRole("tabpanel", { name: "Action phase" })).getByText(
        chapterById("action").intro,
      ),
    ).toBeVisible();

    await user.keyboard("{End}");
    const agendaTab = screen.getByRole("tab", { name: "Agenda phase" });
    expect(agendaTab).toHaveAttribute("aria-selected", "true");
    expect(agendaTab).toHaveFocus();
    expect(screen.getByRole("tabpanel", { name: "Agenda phase" })).toBeVisible();

    await user.keyboard("{Home}");
    expect(strategyTab).toHaveAttribute("aria-selected", "true");
    expect(strategyTab).toHaveFocus();

    await user.keyboard("{ArrowLeft}");
    // ArrowLeft wraps from the first station to the last.
    expect(agendaTab).toHaveAttribute("aria-selected", "true");
  });

  it("uses vertical orientation under 720px layout width, where ArrowDown moves between stations", async () => {
    // 900 px window at UI scale 1.5 = 600 layout px <= 720 (T-0714: not raw matchMedia).
    Object.defineProperty(window, "innerWidth", { value: 900, configurable: true });
    Object.defineProperty(window, "innerHeight", { value: 768, configurable: true });
    document.documentElement.style.setProperty("--ui-scale", "1.5");
    renderTimeline();
    const user = userEvent.setup();

    await user.click(screen.getByRole("tab", { name: "Strategy phase" }));
    await user.keyboard("{ArrowDown}");

    expect(screen.getByRole("tab", { name: "Action phase" })).toHaveAttribute(
      "aria-selected",
      "true",
    );
    expect(screen.getByRole("tabpanel", { name: "Action phase" })).toBeVisible();
  });

  it("links each station to its rules topics", async () => {
    renderTimeline();
    const user = userEvent.setup();

    const strategyLinks = within(screen.getByRole("tabpanel", { name: "Strategy phase" }))
      .getAllByRole("link")
      .map((link) => link.getAttribute("href"));
    expect(strategyLinks).toEqual([
      "#round-chapter-strategy",
      "/rules/R_strategy_phase",
      "/rules/R_strategy_card",
    ]);

    await user.click(screen.getByRole("tab", { name: "Agenda phase" }));
    const agendaLinks = within(screen.getByRole("tabpanel", { name: "Agenda phase" }))
      .getAllByRole("link")
      .map((link) => link.getAttribute("href"));
    expect(agendaLinks).toEqual([
      "#round-chapter-agenda",
      "/rules/R_agenda_phase",
      "/rules/R_agenda_card",
    ]);
  });

  it("preserves the from/game return context on rules links (topicHref)", async () => {
    renderTimeline("/round?from=game&game=local-1");
    const user = userEvent.setup();

    await user.click(screen.getByRole("tab", { name: "Agenda phase" }));

    const hrefs = within(screen.getByRole("tabpanel", { name: "Agenda phase" }))
      .getAllByRole("link")
      .map((link) => link.getAttribute("href"));
    expect(hrefs).toContain("/rules/R_agenda_phase?from=game&game=local-1");
    expect(hrefs).toContain("/rules/R_agenda_card?from=game&game=local-1");
  });

  it("illustrates the strategy station with the real strategy cards", () => {
    renderTimeline();
    const panel = screen.getByRole("tabpanel", { name: "Strategy phase" });
    expect(within(panel).getByAltText("1 Leadership strategy card")).toBeVisible();
    expect(within(panel).getByAltText("8 Imperial strategy card")).toBeVisible();
  });

  it("illustrates the action station with a command token and unit sprites", async () => {
    renderTimeline();
    const user = userEvent.setup();
    await user.click(screen.getByRole("tab", { name: "Action phase" }));

    const panel = screen.getByRole("tabpanel", { name: "Action phase" });
    expect(within(panel).getByAltText("Blue command token")).toBeVisible();
    // Unit sprites expose their name as role="img", base unit images as alt text.
    expect(within(panel).getByRole("img", { name: "Blue dreadnought" })).toBeVisible();
  });
});

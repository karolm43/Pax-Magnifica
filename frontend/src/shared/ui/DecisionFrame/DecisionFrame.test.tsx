import { act, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { DecisionFrame, LONG_TEXT } from "./DecisionFrame";
import { useAppStore } from "@/state/appStore";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";

const frameCss = readFileSync(resolve(__dirname, "DecisionFrame.module.css"), "utf-8");

afterEach(() => {
  act(() => useAppStore.setState({ mapPicks: [], mapPick: null }));
});

describe("DecisionFrame", () => {
  it("Enter używa, Esc pomija; pole formularza przejmuje klawisze", () => {
    const onUse = vi.fn();
    const onSkip = vi.fn();
    render(
      <DecisionFrame ariaLabel="Decision: X" title="X" onUse={onUse} onSkip={onSkip}>
        <input aria-label="pole" />
      </DecisionFrame>,
    );
    fireEvent.keyDown(window, { key: "Enter" });
    fireEvent.keyDown(window, { key: "Escape" });
    expect(onUse).toHaveBeenCalledTimes(1);
    expect(onSkip).toHaveBeenCalledTimes(1);
    fireEvent.keyDown(screen.getByLabelText("pole"), { key: "Enter" });
    expect(onUse).toHaveBeenCalledTimes(1);
  });

  it("a frame under a hidden ancestor ignores Enter and Esc (T-0435)", () => {
    const onUse = vi.fn();
    const onSkip = vi.fn();
    const view = render(
      <div hidden>
        <DecisionFrame ariaLabel="Decision: X" title="X" onUse={onUse} onSkip={onSkip} />
      </div>,
    );
    fireEvent.keyDown(window, { key: "Enter" });
    fireEvent.keyDown(window, { key: "Escape" });
    expect(onUse).not.toHaveBeenCalled();
    expect(onSkip).not.toHaveBeenCalled();
    view.rerender(
      <div>
        <DecisionFrame ariaLabel="Decision: X" title="X" onUse={onUse} onSkip={onSkip} />
      </div>,
    );
    fireEvent.keyDown(window, { key: "Enter" });
    fireEvent.keyDown(window, { key: "Escape" });
    expect(onUse).toHaveBeenCalledTimes(1);
    expect(onSkip).toHaveBeenCalledTimes(1);
  });

  it("'What just happened' (T-0424): toggle under the subtitle, collapsed, Enter/Esc intact", () => {
    const onUse = vi.fn();
    const onSkip = vi.fn();
    render(
      <DecisionFrame
        ariaLabel="Decision: X"
        title="X"
        subtitle="At the start of combat"
        onUse={onUse}
        onSkip={onSkip}
      />,
    );
    const toggle = screen.getByRole("button", { name: "What just happened" });
    expect(toggle).toHaveAttribute("aria-expanded", "false");
    expect(screen.queryByRole("list", { name: "Recent activity" })).toBeNull();
    // The toggle does not take focus, so the frame's Enter/Esc shortcuts keep working.
    expect(document.activeElement).toBe(document.body);
    fireEvent.keyDown(window, { key: "Enter" });
    fireEvent.keyDown(window, { key: "Escape" });
    expect(onUse).toHaveBeenCalledTimes(1);
    expect(onSkip).toHaveBeenCalledTimes(1);
    // …and the opt-out hides it (stacked prompts).
    render(
      <DecisionFrame ariaLabel="Decision: Y" title="Y" hideRecentActivity onUse={() => {}} />,
    );
    expect(screen.getAllByRole("button", { name: "What just happened" })).toHaveLength(1);
  });

  it("nieaktywna akcja główna nie reaguje na Enter", () => {
    const onUse = vi.fn();
    render(<DecisionFrame ariaLabel="Decision: X" title="X" onUse={onUse} canUse={false} />);
    fireEvent.keyDown(window, { key: "Enter" });
    expect(onUse).not.toHaveBeenCalled();
  });

  it("Required, kolejka i brak Skip przy decyzji wymaganej", () => {
    render(<DecisionFrame ariaLabel="Decision: X" title="X" required queued={2} onUse={() => {}} />);
    expect(screen.getByText("Required")).toBeTruthy();
    expect(screen.getByText("+2 more")).toBeTruthy();
    expect(screen.queryByRole("button", { name: /Skip/ })).toBeNull();
  });

  it("w oknie (embedded) Esc obsługuje okno, nie rama", () => {
    const onSkip = vi.fn();
    render(<DecisionFrame embedded ariaLabel="Decision: X" title="X" onSkip={onSkip} />);
    fireEvent.keyDown(window, { key: "Escape" });
    expect(onSkip).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole("button", { name: "Skip" }));
    expect(onSkip).toHaveBeenCalledTimes(1);
  });

  it("stopka: Never ask, Skip, Secondary, Use w tej kolejności; zawija się zamiast wychodzić poza ramę", () => {    render(
      <DecisionFrame
        ariaLabel="Decision: X"
        title="X"
        onNeverAsk={() => {}}
        onSkip={() => {}}
        secondary={{ label: "Unlock", onClick: () => {} }}
        onUse={() => {}}
        useLabel="Play A Very Long Action Card Name Indeed"
      />,
    );
    const names = screen.getAllByRole("button").map((b) => b.textContent?.trim());
    expect(names).toEqual([
      "What just happened",
      "Never ask",
      "Skip Esc",
      "Unlock",
      "Play A Very Long Action Card Name Indeed Enter",
    ]);
    const actions = /\.actions\s*\{([^}]*)\}/.exec(frameCss)?.[1] ?? "";
    expect(actions).toMatch(/flex-wrap:\s*wrap/);
    expect(actions).toMatch(/justify-content:\s*flex-end/);
  });

  it("bez skrótów (karta obok bieżącej decyzji): Enter/Esc nic nie robią, brak podpowiedzi klawiszy", () => {
    const onUse = vi.fn();
    const onSkip = vi.fn();
    render(
      <DecisionFrame ariaLabel="Decision: X" title="X" shortcuts={false} onUse={onUse} onSkip={onSkip} skipLabel="Not now" />,
    );
    fireEvent.keyDown(window, { key: "Enter" });
    fireEvent.keyDown(window, { key: "Escape" });
    expect(onUse).not.toHaveBeenCalled();
    expect(onSkip).not.toHaveBeenCalled();
    expect(screen.getByRole("button", { name: "Not now" })).toBeTruthy();
    expect(screen.getByRole("button", { name: "Use" })).toBeTruthy();
  });

  it("bez akcji nie ma pustej stopki; ton, ikona i podtytuł trafiają do ramy", () => {
    render(
      <DecisionFrame
        ariaLabel="Window closed: X"
        title="X"
        tone="closed"
        icon={<i data-testid="icon" />}
        subtitle="At the start of combat"
        text="The game moved on."
      />,
    );
    const frame = screen.getByRole("group", { name: "Window closed: X" });
    expect(frame.getAttribute("data-tone")).toBe("closed");
    expect(frame.querySelector("footer")).toBeNull();
    expect(screen.getByTestId("icon")).toBeTruthy();
    expect(screen.getByText("At the start of combat")).toBeTruthy();
  });

  it("długi tekst: domyślnie 2 linie, „Show full text” rozwija i zwija", () => {
    const text = "When another player activates a system that contains your units, ".repeat(4);
    expect(text.length).toBeGreaterThan(LONG_TEXT);
    expect(LONG_TEXT).toBeLessThanOrEqual(160);
    render(<DecisionFrame ariaLabel="Decision: X" title="X" text={text} />);
    const toggle = screen.getByRole("button", { name: "Show full text" });
    expect(toggle).toHaveAttribute("aria-expanded", "false");
    const box = document.getElementById(toggle.getAttribute("aria-controls") ?? "");
    expect(box).not.toHaveAttribute("data-open");
    fireEvent.click(toggle);
    expect(screen.getByRole("button", { name: "Show less" })).toHaveAttribute("aria-expanded", "true");
    expect(box).toHaveAttribute("data-open");
    const clamp = /\.textBox:not\(\[data-open\]\) \.text\s*\{([^}]*)\}/.exec(frameCss)?.[1] ?? "";
    expect(clamp).toMatch(/line-clamp:\s*2/);
  });

  it("krótki tekst bez przełącznika", () => {
    render(<DecisionFrame ariaLabel="Decision: X" title="X" text="Draw 1 action card." />);
    expect(screen.getByText("Draw 1 action card.")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Show full text" })).toBeNull();
  });

  it("notatki kompaktowe: pierwsza widoczna, reszta pod przełącznikiem; ostrzeżenia zawsze", () => {
    render(
      <DecisionFrame
        ariaLabel="Decision: X"
        title="X"
        notes={["First note.", "Second note.", "Third note."]}
        warnings={["Exhausted."]}
      />,
    );
    expect(screen.getByText("First note.")).toBeInTheDocument();
    expect(screen.queryByText("Second note.")).toBeNull();
    expect(screen.getByText("Exhausted.")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "2 more notes" }));
    expect(screen.getByText("Second note.")).toBeInTheDocument();
    expect(screen.getByText("Third note.")).toBeInTheDocument();
  });

  it("collapsible: wiersz (nagłówek + 1 linia) bez pól i przycisków, rozwija się kliknięciem", () => {
    const onUse = vi.fn();
    render(
      <DecisionFrame
        ariaLabel="Available now: X"
        kind="Available now"
        title="X"
        text="After you win a combat, you may do the thing."
        onUse={onUse}
        useLabel="Use X"
        shortcuts={false}
        collapsible
      >
        <input aria-label="pole" />
      </DecisionFrame>,
    );
    const frame = screen.getByRole("group", { name: "Available now: X" });
    expect(frame).toHaveAttribute("data-collapsed");
    expect(screen.getByText("After you win a combat, you may do the thing.")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Use X" })).toBeNull();
    expect(screen.queryByLabelText("pole")).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Show details: X" }));
    expect(frame).not.toHaveAttribute("data-collapsed");
    fireEvent.click(screen.getByRole("button", { name: "Use X" }));
    expect(onUse).toHaveBeenCalledTimes(1);
    fireEvent.click(screen.getByRole("button", { name: "Hide details: X" }));
    expect(screen.queryByRole("button", { name: "Use X" })).toBeNull();
    // A click on the collapsed row itself expands it too.
    fireEvent.click(screen.getByText("After you win a combat, you may do the thing."));
    expect(screen.getByRole("button", { name: "Use X" })).toBeInTheDocument();
  });

  it("a still map outline offers no Focus map targets (it is not a pick target)", () => {
    act(() =>
      useAppStore.getState().putMapPick("hyperlane", {
        systems: ["102"],
        planets: [],
        onPick: () => {},
        still: true,
      }),
    );
    render(<DecisionFrame ariaLabel="Decision: X" title="X" onUse={() => {}} />);
    expect(screen.queryByRole("button", { name: "Focus map targets" })).toBeNull();

    act(() =>
      useAppStore.getState().putMapPick("hyperlane", {
        systems: ["102"],
        planets: [],
        onPick: () => {},
      }),
    );
    expect(screen.getByRole("button", { name: "Focus map targets" })).toBeInTheDocument();
  });
});

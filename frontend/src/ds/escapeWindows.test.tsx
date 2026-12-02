/*
 * Esc with an open window (Settings, Keyboard shortcuts...): the window lies above the map scenes
 * and the pending decision, so it closes first and nothing under it is skipped or declined.
 */
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { useState } from "react";
import { describe, expect, it, vi } from "vitest";
import { DecisionFrame } from "@/shared/ui/DecisionFrame/DecisionFrame";
import { ESCAPE_PRIORITY, useEscapeLayer } from "./escapeLayer";
import { Drawer, Modal } from "./overlays";

function Layer({ priority, onEscape }: { priority: number; onEscape: () => void }) {
  useEscapeLayer(priority, onEscape);
  return null;
}

function Window({ kind }: { kind: "modal" | "floating" | "drawer" }) {
  const [opened, setOpened] = useState(true);
  const props = { opened, onClose: () => setOpened(false), title: "Settings", children: "body" };
  return kind === "drawer" ? <Drawer {...props} /> : <Modal {...props} floating={kind === "floating"} />;
}

const pressEscape = () =>
  fireEvent.keyDown(document.activeElement ?? document.body, { key: "Escape" });
const dialog = () => screen.queryByRole("dialog", { name: "Settings" });

describe("Escape with an open window", () => {
  it.each(["modal", "drawer"] as const)("closes the %s before declining a decision", async (kind) => {
    const onSkip = vi.fn();
    render(
      <>
        <DecisionFrame ariaLabel="Decision: X" title="X" onSkip={onSkip} />
        <Window kind={kind} />
      </>,
    );
    await waitFor(() => expect(dialog()).toBeInTheDocument());
    pressEscape();
    await waitFor(() => expect(dialog()).toBeNull());
    expect(onSkip).not.toHaveBeenCalled();
    pressEscape();
    expect(onSkip).toHaveBeenCalledTimes(1);
  });

  it.each(["hud", "takeover", "cinematic"] as const)("closes the window before a %s layer", async (name) => {
    const onEscape = vi.fn();
    render(
      <>
        <Layer priority={ESCAPE_PRIORITY[name]} onEscape={onEscape} />
        <Window kind="modal" />
      </>,
    );
    await waitFor(() => expect(dialog()).toBeInTheDocument());
    pressEscape();
    await waitFor(() => expect(dialog()).toBeNull());
    expect(onEscape).not.toHaveBeenCalled();
  });

  it("leaves a menu opened from the window on top, and a floating window out of the rule", async () => {
    const menu = vi.fn();
    const { unmount } = render(
      <>
        <Layer priority={ESCAPE_PRIORITY.transient} onEscape={menu} />
        <Window kind="modal" />
      </>,
    );
    await waitFor(() => expect(dialog()).toBeInTheDocument());
    pressEscape();
    expect(menu).toHaveBeenCalledTimes(1);
    expect(dialog()).toBeInTheDocument();
    unmount();

    const cinematic = vi.fn();
    render(
      <>
        <Layer priority={ESCAPE_PRIORITY.cinematic} onEscape={cinematic} />
        <Window kind="floating" />
      </>,
    );
    await waitFor(() => expect(dialog()).toBeInTheDocument());
    pressEscape();
    expect(cinematic).toHaveBeenCalledTimes(1);
  });
});

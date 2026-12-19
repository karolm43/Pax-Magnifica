import { act, fireEvent, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeAll, beforeEach, describe, expect, it, vi } from "vitest";
import { resetAllWindowPositions } from "@/shared/layout/windowSlots";
import { Modal, WindowControls } from "./overlays";

/**
 * Okno pływające (``floating``) współistnieje z planszą: klik w coś poza oknem (np. Ctrl+klik
 * jednostki na mapie przy ruchu bohaterem Argent) zabiera fokus, ale nie zamyka okna.
 */
describe("Modal floating", () => {
  it("nie zamyka się, gdy fokus ucieka do elementu poza oknem", async () => {
    const onClose = vi.fn();
    render(
      <>
        <button type="button">Unit on the map</button>
        <Modal opened floating onClose={onClose} title="Hero">
          <button type="button">Inside</button>
        </Modal>
      </>,
    );
    await userEvent.click(await screen.findByRole("button", { name: "Inside" }));
    await userEvent.click(screen.getByRole("button", { name: "Unit on the map" }));
    expect(onClose).not.toHaveBeenCalled();
    expect(screen.getByRole("button", { name: "Inside" })).toBeInTheDocument();
  });

  it("zwykłe okno nadal zamyka się przyciskiem zamknięcia", async () => {
    const onClose = vi.fn();
    render(
      <Modal opened onClose={onClose} title="Plain">
        <span>Body</span>
      </Modal>,
    );
    const buttons = await screen.findAllByRole("button");
    await userEvent.click(buttons[buttons.length - 1]);
    expect(onClose).toHaveBeenCalled();
  });
});

/**
 * Untitled window whose content draws its own header (strategy card PromptShell): the window
 * controls move into that header row - no corner overlay, no strip reserved on the right.
 */
describe("Modal window controls in a custom header", () => {
  const minimize = <button type="button">Minimize</button>;

  it("renders the controls inside the content header and adds no right padding", async () => {
    render(
      <Modal opened onClose={() => {}} headerActions={minimize} padding={16}>
        <header data-testid="own-header">
          Leadership <WindowControls />
        </header>
      </Modal>,
    );
    const header = await screen.findByTestId("own-header");
    expect(within(header).getByRole("button", { name: "Minimize" })).toBeInTheDocument();
    expect(within(header).getByRole("button", { name: "Close" })).toBeInTheDocument();
    expect(screen.getAllByRole("button", { name: "Minimize" })).toHaveLength(1);
    const body = header.parentElement as HTMLElement;
    expect(body.style.paddingRight).toBe(body.style.paddingLeft);
  });

  it("falls back to its own controls row when the content has no header slot", async () => {
    render(
      <Modal opened onClose={() => {}} headerActions={minimize} withCloseButton={false}>
        <span data-testid="plain">Body</span>
      </Modal>,
    );
    const body = await screen.findByTestId("plain");
    expect(screen.getByRole("button", { name: "Minimize" })).toBeInTheDocument();
    expect(body.parentElement?.contains(screen.getByRole("button", { name: "Minimize" }))).toBe(false);
  });

  it("a titled window keeps the controls in its header; the slot stays empty", async () => {
    render(
      <Modal opened onClose={() => {}} title="Titled" headerActions={minimize}>
        <header data-testid="own-header">
          <WindowControls />
        </header>
      </Modal>,
    );
    const header = await screen.findByTestId("own-header");
    expect(within(header).queryByRole("button")).toBeNull();
    expect(screen.getAllByRole("button", { name: "Minimize" })).toHaveLength(1);
  });
});

/**
 * Window slots (T-0738): all floating decision windows share the `decision` slot, so moving
 * one moves where the next one opens; reset puts them back at the centred default.
 */
describe("Modal floating window slot (T-0738)", () => {
  beforeAll(() => {
    // jsdom has no PointerEvent - without it the event loses the cursor coordinates.
    window.PointerEvent ??= MouseEvent as unknown as typeof PointerEvent;
  });
  beforeEach(() => localStorage.clear());

  /** A centred popup box inside the default jsdom viewport (no refit correction). */
  function centredRect(): DOMRect {
    return {
      left: 300,
      top: 100,
      right: 500,
      bottom: 400,
      width: 200,
      height: 300,
      x: 300,
      y: 100,
      toJSON: () => ({}),
    } as DOMRect;
  }

  it("two floating modals with different titles share the decision slot; reset returns to zero", async () => {
    function Pair({ second }: { second: boolean }) {
      return (
        <>
          <Modal opened={!second} floating onClose={() => {}} title="Secondary">
            <span>first body</span>
          </Modal>
          <Modal opened={second} floating onClose={() => {}} title="Transaction">
            <span>second body</span>
          </Modal>
        </>
      );
    }
    // Every popup reports a box inside the viewport, so the open refit has nothing to fix.
    const rect = vi.spyOn(HTMLElement.prototype, "getBoundingClientRect").mockReturnValue(centredRect());
    try {
      const view = render(<Pair second={false} />);
      const first = await screen.findByRole("dialog", { name: "Secondary" });

      // Drag the Secondary header by (60, 34).
      fireEvent.pointerDown(screen.getByText("Secondary"), { button: 0, clientX: 100, clientY: 100 });
      fireEvent.pointerMove(window, { clientX: 160, clientY: 134 });
      fireEvent.pointerUp(window);
      expect(first.style.translate).toBe("60px 34px");

      // Opening Transaction (different title, same `decision` slot) opens at that offset.
      act(() => view.rerender(<Pair second />));
      const second = await screen.findByRole("dialog", { name: "Transaction" });
      expect(second.style.translate).toBe("60px 34px");

      act(() => resetAllWindowPositions());
      expect(second.style.translate).toBe("0px 0px");
    } finally {
      rect.mockRestore();
    }
  });
});

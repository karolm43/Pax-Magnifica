import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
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

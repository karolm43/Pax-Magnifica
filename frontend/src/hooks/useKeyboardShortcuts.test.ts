import { createElement, type ReactNode } from "react";
import { fireEvent, renderHook } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { useAppStore } from "@/state/appStore";
import { useKeyboardShortcuts } from "./useKeyboardShortcuts";
import { TabActiveContext } from "./useIsTabActive";

vi.mock("@/state/useGameContext", async (original) => ({
  ...(await original<object>()),
  useGameData: () => ({
    playerData: [
      { faction: "sol", color: "red", displayName: "Sol" },
      { faction: "winnu", color: "green", displayName: "Winnu" },
    ],
  }),
}));

function makeProps() {
  return {
    toggleOverlays: vi.fn(),
    toggleTechSkipsMode: vi.fn(),
    toggleAttachmentsMode: vi.fn(),
    togglePlanetTypesMode: vi.fn(),
    togglePdsMode: vi.fn(),
    openShortcutsHelp: vi.fn(),
    handleZoomIn: vi.fn(),
    handleZoomOut: vi.fn(),
    toggleActivityPanel: vi.fn(),
    toggleChat: vi.fn(),
    toggleTransaction: vi.fn(),
    requestEndTurn: vi.fn(),
    jumpToMyHome: vi.fn(),
  };
}

const key = (target: Element, init: { key: string; shiftKey?: boolean; repeat?: boolean }) =>
  fireEvent.keyDown(target, init);

beforeEach(() => {
  useAppStore.setState({
    activityPanelOpen: false,
    chatOpen: false,
    transactionOpen: false,
    transactionAvailable: false,
    endTurnHandler: null,
  });
});

afterEach(() => {
  document.body.innerHTML = "";
});

describe("useKeyboardShortcuts panel / end-turn keys (T-0425)", () => {
  it("L, C, R and M fire their callbacks; plain E does not end the turn", () => {
    const props = makeProps();
    renderHook(() => useKeyboardShortcuts(props));

    key(document.body, { key: "l" });
    key(document.body, { key: "c" });
    key(document.body, { key: "r" });
    key(document.body, { key: "m" });
    key(document.body, { key: "e" });

    expect(props.toggleActivityPanel).toHaveBeenCalledTimes(1);
    expect(props.toggleChat).toHaveBeenCalledTimes(1);
    expect(props.toggleTransaction).toHaveBeenCalledTimes(1);
    expect(props.jumpToMyHome).toHaveBeenCalledTimes(1);
    expect(props.requestEndTurn).not.toHaveBeenCalled();
  });

  it("behind another page only L works: the full log opens over it (T-0875)", () => {
    const props = makeProps();
    const wrapper = ({ children }: { children: ReactNode }) =>
      createElement(TabActiveContext, { value: false }, children);
    renderHook(() => useKeyboardShortcuts(props), { wrapper });

    for (const k of ["l", "c", "r", "m", "o", "+"]) key(document.body, { key: k });
    key(document.body, { key: "E", shiftKey: true });

    expect(props.toggleActivityPanel).toHaveBeenCalledTimes(1);
    for (const other of [props.toggleChat, props.toggleTransaction, props.jumpToMyHome, props.toggleOverlays, props.handleZoomIn, props.requestEndTurn])
      expect(other).not.toHaveBeenCalled();
  });

  it("Shift+E requests the end turn exactly once (held key does not repeat)", () => {
    const props = makeProps();
    renderHook(() => useKeyboardShortcuts(props));

    key(document.body, { key: "E", shiftKey: true });
    key(document.body, { key: "E", shiftKey: true, repeat: true });

    expect(props.requestEndTurn).toHaveBeenCalledTimes(1);
  });

  it("the keys wired to the store toggles actually flip the panels", () => {
    const props = makeProps();
    renderHook(() =>
      useKeyboardShortcuts({
        ...props,
        toggleActivityPanel: () => useAppStore.getState().toggleActivityPanel(),
        toggleChat: () => useAppStore.getState().toggleChat(),
      }),
    );

    key(document.body, { key: "l" });
    key(document.body, { key: "c" });
    expect(useAppStore.getState().activityPanelOpen).toBe(true);
    expect(useAppStore.getState().chatOpen).toBe(true);

    key(document.body, { key: "l" });
    key(document.body, { key: "c" });
    expect(useAppStore.getState().activityPanelOpen).toBe(false);
    expect(useAppStore.getState().chatOpen).toBe(false);
  });

  it("nothing fires while typing in an input or textarea", () => {
    const props = makeProps();
    renderHook(() => useKeyboardShortcuts(props));
    const input = document.createElement("input");
    const area = document.createElement("textarea");
    document.body.append(input, area);

    key(input, { key: "l" });
    key(area, { key: "c" });
    key(input, { key: "E", shiftKey: true });

    expect(props.toggleActivityPanel).not.toHaveBeenCalled();
    expect(props.toggleChat).not.toHaveBeenCalled();
    expect(props.requestEndTurn).not.toHaveBeenCalled();
  });

  it("a focused checkbox, radio or button is not a typing target (T-0515)", () => {
    const props = makeProps();
    renderHook(() => useKeyboardShortcuts(props));
    const checkbox = document.createElement("input");
    checkbox.type = "checkbox";
    checkbox.checked = true;
    const radio = document.createElement("input");
    radio.type = "radio";
    const buttonEl = document.createElement("button");
    const inputButton = document.createElement("input");
    inputButton.type = "button";
    document.body.append(checkbox, radio, buttonEl, inputButton);

    key(checkbox, { key: "l" });
    key(radio, { key: "c" });
    key(buttonEl, { key: "r" });
    key(inputButton, { key: "m" });
    key(checkbox, { key: "E", shiftKey: true });

    expect(props.toggleActivityPanel).toHaveBeenCalledTimes(1);
    expect(props.toggleChat).toHaveBeenCalledTimes(1);
    expect(props.toggleTransaction).toHaveBeenCalledTimes(1);
    expect(props.jumpToMyHome).toHaveBeenCalledTimes(1);
    expect(props.requestEndTurn).toHaveBeenCalledTimes(1);
  });

  it("text-entry fields still swallow the shortcuts: text/search/number inputs, textarea, select, contenteditable (T-0515)", () => {
    const props = makeProps();
    renderHook(() => useKeyboardShortcuts(props));
    const fields: HTMLElement[] = [];
    for (const type of ["text", "search", "number"]) {
      const input = document.createElement("input");
      input.type = type;
      fields.push(input);
    }
    fields.push(document.createElement("textarea"), document.createElement("select"));
    const editable = document.createElement("div");
    editable.contentEditable = "true";
    fields.push(editable);
    document.body.append(...fields);

    for (const field of fields) key(field, { key: "l" });

    expect(props.toggleActivityPanel).not.toHaveBeenCalled();
  });

  it("nothing fires while a modal dialog is open", () => {
    const props = makeProps();
    renderHook(() => useKeyboardShortcuts(props));
    const modal = document.createElement("div");
    modal.setAttribute("role", "dialog");
    modal.setAttribute("aria-modal", "true");
    document.body.append(modal);

    key(document.body, { key: "l" });
    key(document.body, { key: "E", shiftKey: true });

    expect(props.toggleActivityPanel).not.toHaveBeenCalled();
    expect(props.requestEndTurn).not.toHaveBeenCalled();
  });

  it("the new keys stay silent while a decision window owns the keyboard", () => {
    const props = makeProps();
    renderHook(() => useKeyboardShortcuts(props));
    // DecisionFrame is a role="group" with data-decision-zone, not a dialog.
    const zone = document.createElement("section");
    zone.setAttribute("data-decision-zone", "");
    zone.setAttribute("role", "group");
    zone.setAttribute("aria-label", "Decision");
    document.body.append(zone);

    key(document.body, { key: "l" });
    key(document.body, { key: "c" });
    key(document.body, { key: "r" });
    key(document.body, { key: "m" });
    key(document.body, { key: "E", shiftKey: true });
    // Existing map keys keep working: only the T-0425 keys back off.
    key(document.body, { key: "o" });

    expect(props.toggleActivityPanel).not.toHaveBeenCalled();
    expect(props.toggleChat).not.toHaveBeenCalled();
    expect(props.toggleTransaction).not.toHaveBeenCalled();
    expect(props.jumpToMyHome).not.toHaveBeenCalled();
    expect(props.requestEndTurn).not.toHaveBeenCalled();
    expect(props.toggleOverlays).toHaveBeenCalledTimes(1);
  });
});

describe("appStore shortcut gating (T-0425)", () => {
  it("R toggles the transaction window only while its button is available", () => {
    useAppStore.getState().toggleTransaction();
    expect(useAppStore.getState().transactionOpen).toBe(false);

    useAppStore.getState().setTransactionAvailable(true);
    useAppStore.getState().toggleTransaction();
    expect(useAppStore.getState().transactionOpen).toBe(true);
  });

  it("Shift+E is a no-op until TurnControls registers an end-turn handler", () => {
    useAppStore.getState().requestEndTurn();

    const handler = vi.fn();
    useAppStore.getState().setEndTurnHandler(handler);
    useAppStore.getState().requestEndTurn();
    expect(handler).toHaveBeenCalledTimes(1);

    // Deselected again (End turn button disabled): back to a no-op.
    useAppStore.getState().setEndTurnHandler(null);
    useAppStore.getState().requestEndTurn();
    expect(handler).toHaveBeenCalledTimes(1);
  });
});

import { useEffect } from "react";
import { useGameData } from "@/state/useGameContext";
import { useIsTabActive } from "@/hooks/useIsTabActive";
import { DECISION_ZONE_SELECTOR } from "@/hooks/useDecisionZone";
import { filterPlayersWithAssignedFaction } from "@/entities/game/playerUtils";
import {
  backToMap,
  jumpToArea,
  jumpToObjectives,
  jumpToSeatOnBoard,
  stepArea,
} from "@/domains/navigation/tableNav";
import { toggleCleanView } from "@/domains/navigation/cleanView";

export type KeyboardShortcutsProps = {
  toggleOverlays: () => void;
  toggleTechSkipsMode: () => void;
  toggleAttachmentsMode: () => void;
  togglePlanetTypesMode: () => void;
  togglePdsMode: () => void;
  openShortcutsHelp: () => void;
  handleZoomIn: () => void;
  handleZoomOut: () => void;
  /** Dopasowanie planszy do okna (klawisz „0"). */
  handleZoomFit?: () => void;
  /** Activity panel toggle (klawisz „l", T-0425). */
  toggleActivityPanel?: () => void;
  /** Chat toggle (klawisz „c", T-0425). */
  toggleChat?: () => void;
  /** Transaction window toggle (klawisz „r", T-0425); gated by the caller. */
  toggleTransaction?: () => void;
  /** End turn (Shift+E, T-0425); the caller no-ops while the button is disabled. */
  requestEndTurn?: () => void;
  /** Centre on my home system (klawisz „m", T-0425). */
  jumpToMyHome?: () => void;
};

/**
 * Input types that take typed characters (T-0515): only these silence the single-key
 * shortcuts. A focused checkbox, radio or button is NOT a typing target - after ticking
 * one, keys like "m" must still work (the checkbox keeps focus, and Space/Enter still
 * toggle/press it natively).
 */
const TEXT_ENTRY_INPUT_TYPES = new Set(["text", "search", "number"]);

function isTypingTarget(target: EventTarget | null) {
  return (
    (target instanceof HTMLInputElement && TEXT_ENTRY_INPUT_TYPES.has(target.type)) ||
    target instanceof HTMLTextAreaElement ||
    target instanceof HTMLSelectElement ||
    // `contentEditable` covers engines without a working `isContentEditable` (jsdom).
    (target instanceof HTMLElement &&
      (target.isContentEditable || target.contentEditable === "true" || target.contentEditable === ""))
  );
}

/** Otwarte okno modalne (walka, produkcja, ustawienia...) — skróty mapy wtedy milczą. */
function isModalOpen() {
  // Nakładki gry mają aria-modal; okna design systemu (Base UI) — data-open.
  return (
    document.querySelector(
      '[role="dialog"][aria-modal="true"], [role="dialog"][data-open], [role="alertdialog"][data-open]',
    ) !== null
  );
}

/** Cyfra 1–8 z kodu fizycznego klawisza — działa też z Shiftem i na numpadzie. */
function seatDigit(event: KeyboardEvent): number | null {
  const match = /^(?:Digit|Numpad)([1-8])$/.exec(event.code);
  return match ? Number(match[1]) - 1 : null;
}

/**
 * Skróty klawiszowe widoku mapy. Pełna lista (i jedyne miejsce jej opisu dla gracza):
 * `KeyboardShortcutsModal`. Skróty milkną, gdy gracz pisze w polu albo gdy otwarte jest
 * okno modalne; Ctrl/Alt/Cmd zostawiamy przeglądarce (Ctrl+F obsługuje `BoardSearch`).
 */
export function useKeyboardShortcuts({
  toggleOverlays,
  toggleTechSkipsMode,
  toggleAttachmentsMode,
  togglePlanetTypesMode,
  togglePdsMode,
  openShortcutsHelp,
  handleZoomIn,
  handleZoomOut,
  handleZoomFit,
  toggleActivityPanel,
  toggleChat,
  toggleTransaction,
  requestEndTurn,
  jumpToMyHome,
}: KeyboardShortcutsProps) {
  const enhancedData = useGameData();
  const isTabActive = useIsTabActive();

  useEffect(() => {
    if (!isTabActive && !toggleActivityPanel) return;
    const factions = filterPlayersWithAssignedFaction(enhancedData?.playerData ?? []).map(
      (player) => player.faction,
    );

    const mapActions: Record<string, () => void> = {
      "+": handleZoomIn,
      "=": handleZoomIn,
      "-": handleZoomOut,
      // Polska klawiatura: „_" to Shift + „-", numpad daje „+"/„-" jak wyżej.
      _: handleZoomOut,
      ...(handleZoomFit ? { "0": handleZoomFit } : {}),
      y: togglePlanetTypesMode,
      t: toggleTechSkipsMode,
      a: toggleAttachmentsMode,
      p: togglePdsMode,
      o: toggleOverlays,
      g: jumpToObjectives,
      b: backToMap,
      Home: backToMap,
      "[": () => stepArea(factions, -1),
      "]": () => stepArea(factions, 1),
      h: toggleCleanView,
      "?": openShortcutsHelp,
      ...(toggleActivityPanel ? { l: toggleActivityPanel } : {}),
      ...(toggleChat ? { c: toggleChat } : {}),
      ...(toggleTransaction ? { r: toggleTransaction } : {}),
      ...(jumpToMyHome ? { m: jumpToMyHome } : {}),
    };
    // The full log opens over every page; the other keys belong to the map.
    const keyActions: Record<string, () => void> =
      isTabActive || !toggleActivityPanel ? mapActions : { l: toggleActivityPanel };

    function handleKeyDown(event: KeyboardEvent) {
      if (event.defaultPrevented || isTypingTarget(event.target)) return;
      if (event.ctrlKey || event.metaKey || event.altKey) return;
      if (isModalOpen()) return;
      // An open decision window owns the keyboard (T-0425 review): the new
      // panel and end-turn keys back off so Shift+E cannot end the turn mid-offer.
      const decisionZoneOpen =
        document.querySelector(DECISION_ZONE_SELECTOR) !== null;

      const seat = seatDigit(event);
      if (isTabActive && seat !== null) {
        event.preventDefault();
        const faction = factions[seat];
        if (!event.repeat && faction) {
          if (event.shiftKey) jumpToSeatOnBoard(faction);
          else jumpToArea(faction);
        }
        return;
      }

      // Shift+E ends the turn (T-0425); plain „e" stays free. Checked before
      // the lookup so the lowered key can never swallow it.
      if (isTabActive && event.shiftKey && event.key.toLowerCase() === "e") {
        if (!requestEndTurn || decisionZoneOpen) return;
        event.preventDefault();
        if (!event.repeat) requestEndTurn();
        return;
      }

      const action = keyActions[event.key] ?? keyActions[event.key.toLowerCase()];
      if (!action) return;
      const panelAction =
        action === toggleActivityPanel ||
        action === toggleChat ||
        action === toggleTransaction ||
        action === jumpToMyHome;
      if (decisionZoneOpen && panelAction) return;
      event.preventDefault();
      // Held down, toggles would flicker to and fro.
      if (
        event.repeat &&
        (action === toggleCleanView ||
          action === jumpToObjectives ||
          action === toggleActivityPanel ||
          action === toggleChat ||
          action === toggleTransaction ||
          action === jumpToMyHome)
      )
        return;
      action();
    }

    document.addEventListener("keydown", handleKeyDown);
    return () => document.removeEventListener("keydown", handleKeyDown);
  }, [
    isTabActive,
    enhancedData?.playerData,
    toggleOverlays,
    toggleTechSkipsMode,
    toggleAttachmentsMode,
    togglePlanetTypesMode,
    togglePdsMode,
    openShortcutsHelp,
    handleZoomIn,
    handleZoomOut,
    handleZoomFit,
    toggleActivityPanel,
    toggleChat,
    toggleTransaction,
    requestEndTurn,
    jumpToMyHome,
  ]);
}

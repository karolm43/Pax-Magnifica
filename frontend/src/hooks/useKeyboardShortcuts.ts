import { useEffect } from "react";
import { useGameData } from "@/state/useGameContext";
import { useIsTabActive } from "@/hooks/useIsTabActive";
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
};

function isTypingTarget(target: EventTarget | null) {
  return (
    target instanceof HTMLInputElement ||
    target instanceof HTMLTextAreaElement ||
    target instanceof HTMLSelectElement ||
    (target instanceof HTMLElement && target.isContentEditable)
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
}: KeyboardShortcutsProps) {
  const enhancedData = useGameData();
  const isTabActive = useIsTabActive();

  useEffect(() => {
    if (!isTabActive) return;
    const factions = filterPlayersWithAssignedFaction(enhancedData?.playerData ?? []).map(
      (player) => player.faction,
    );

    const keyActions: Record<string, () => void> = {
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
    };

    function handleKeyDown(event: KeyboardEvent) {
      if (event.defaultPrevented || isTypingTarget(event.target)) return;
      if (event.ctrlKey || event.metaKey || event.altKey) return;
      if (isModalOpen()) return;

      const seat = seatDigit(event);
      if (seat !== null) {
        event.preventDefault();
        const faction = factions[seat];
        if (!event.repeat && faction) {
          if (event.shiftKey) jumpToSeatOnBoard(faction);
          else jumpToArea(faction);
        }
        return;
      }

      const action = keyActions[event.key] ?? keyActions[event.key.toLowerCase()];
      if (!action) return;
      event.preventDefault();
      // Held down, these two would flicker to and fro.
      if (event.repeat && (action === toggleCleanView || action === jumpToObjectives)) return;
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
  ]);
}

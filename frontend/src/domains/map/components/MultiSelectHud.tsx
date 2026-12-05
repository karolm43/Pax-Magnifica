import { useEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { useParams } from "react-router-dom";
import { ESCAPE_PRIORITY, useEscapeLayer } from "@/ds";
import { useAppStore } from "@/state/appStore";
import { useGameState } from "@/api/useGameState";
import { useGameData } from "@/state/useGameContext";
import { DEFAULT_GAME_ID } from "@/config";
import { useUnitHand } from "../unitHandStore";
import { summarizeSelection } from "./UnitStack/selectionCapacity";
import { tutorialTarget } from "@/domains/tutorial/targets";
import styles from "./MultiSelectHud.module.css";

/** More cargo slots than this are shown as a number only. */
const MAX_PIPS = 16;

/** Cargo space of the chosen ships: one pip per slot, the overflow in red. */
function CargoPips({ used, capacity }: { used: number; capacity: number }) {
  const slots = Math.max(used, capacity);
  if (slots === 0 || slots > MAX_PIPS) return null;
  return (
    <span className={styles.pips} role="img" aria-label={`${used} of ${capacity} cargo slots filled`}>
      {Array.from({ length: slots }, (_, i) => (
        <i key={i} data-state={i >= capacity ? "over" : i < used ? "filled" : "free"} />
      ))}
    </span>
  );
}

/**
 * Badge at the pointer for units chosen on the map, by Ctrl+click or held in the hand: how many,
 * and how full their cargo space is. Esc (or the end of the tactical action) clears a Ctrl
 * selection; a hand has its own Esc (``useUnitDrag``).
 */
export function MultiSelectHud() {
  const params = useParams<{ mapid: string }>();
  const gameId = params.mapid ?? DEFAULT_GAME_ID;
  const { data: gameState } = useGameState(gameId);
  const gameData = useGameData();
  const selected = useAppStore((s) => s.multiSelect);
  const clear = useAppStore((s) => s.clearMultiSelect);
  const hand = useUnitHand((s) => s.hand);
  const refusal = useUnitHand((s) => s.refusal);
  const pointer = useRef({ x: 0, y: 0 });
  const [pos, setPos] = useState(pointer.current);
  const active = selected !== null;
  const visible = active || hand !== null;

  // The pointer is followed all the time, so the badge opens where the pointer already is.
  useEffect(() => {
    const onMove = (e: PointerEvent) => {
      pointer.current = { x: e.clientX, y: e.clientY };
      if (visible) setPos(pointer.current);
    };
    if (visible) setPos(pointer.current);
    window.addEventListener("pointermove", onMove, true);
    return () => window.removeEventListener("pointermove", onMove, true);
  }, [visible]);
  useEscapeLayer(ESCAPE_PRIORITY.hud, () => clear(), active);

  // Koniec akcji taktycznej (brak aktywnego systemu) unieważnia zaznaczenie.
  // Wyjątek: ruch z efektu (bohater, przełom, karta) zaznacza jednostki bez aktywnego systemu.
  const hasActiveSystem = (gameState?.activeSystem ?? null) !== null;
  const effectMove = useAppStore((s) => s.effectMove !== null);
  useEffect(() => {
    if (active && gameState && !hasActiveSystem && !effectMove) clear();
  }, [active, gameState, hasActiveSystem, effectMove, clear]);

  const selection = hand?.selection ?? selected;
  if (!selection) return null;
  const { total, used, capacity } = summarizeSelection(selection, gameData?.playerData);
  // A single stack in the hand speaks for itself, unless it has room for cargo.
  if (hand && !active && capacity === 0 && !refusal) return null;
  const over = used > capacity;
  return createPortal(
    <div
      className={styles.hud}
      style={{ left: `${pos.x + 16}px`, top: `${pos.y + 16 + (hand?.reach ?? 0)}px` }}
      data-over={over || undefined}
      {...tutorialTarget("cargo-strip")}
    >
      <div className={styles.row}>
        <span>
          {hand ? "In hand" : "Selected"} {total}
        </span>
        <span className={styles.cap}>
          Cap {used}/{capacity}
        </span>
        <CargoPips used={used} capacity={capacity} />
      </div>
      {refusal ? (
        <p className={styles.refusal} role="status">
          {refusal}
        </p>
      ) : (
        hand?.canTakeMore &&
        capacity > used && <p className={styles.help}>Right-click units to take them along</p>
      )}
    </div>,
    document.body,
  );
}

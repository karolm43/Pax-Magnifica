/**
 * Faction preview modal (T-0525): the reusable `FactionPreview` in a
 * near-fullscreen dialog with previous/next navigation (buttons and
 * ArrowLeft/ArrowRight, wrapping through `order`) and, when the caller is
 * picking a faction for a seat, a pick bar.
 *
 * Pick states (mirroring the setup picker, T-0474):
 * - preview only (`onPick` absent): no pick bar, dialog named by the faction;
 * - picking and the faction is free: `Choose for <seatLabel>` enabled, calls
 *   `onPick(factionId)` and closes on success (`true`);
 * - picking and the faction is taken (`takenBy` names the seat): a disabled
 *   `Taken by <seat>` button.
 *
 * Escape closes (the `ds` Modal's own handling) and focus returns to the
 * opener. Keyboard navigation never fires while typing in a field.
 * Caller contracts for `order` (collapsed variant families) and `seatLabel`
 * (verbatim wording) are pinned on the props below.
 *
 * Layout (T-0526): the near-fullscreen ds window (94vw capped at 1760px,
 * 92dvh) with the scene preview inside and one pinned bottom bar —
 * previous arrow, centred pick button, next arrow. The close control is
 * hosted in the scene's top-right (`WindowControls`), so no header strip
 * is reserved. Enter motion is the ds Modal transition (fade + slight
 * scale), which the token layer already gates for reduced motion.
 */
import { useCallback, useEffect, useMemo } from "react";
import { Modal, WindowControls } from "@/ds";
import type { FactionInfo } from "@/api/useNewGame";
import { variantData, withVariant } from "@/entities/lookup/variantData";
import { familyOfVariant } from "../factionVariants";
import { FactionPreview } from "./FactionPreview";
import styles from "./FactionPreviewModal.module.css";

export interface FactionPreviewModalProps {
  opened: boolean;
  factionId: string;
  /**
   * Faction ids in navigation order; previous/next wrap around it.
   *
   * Caller contract for variant families (Keleres Mentak/Xxcha/Argent):
   * `order` may collapse a family to ONE representative variant id (the
   * picker-card style). Switching variant inside the preview calls
   * `onNavigate(variantId)` directly — not via `order` — so the caller must
   * accept a non-representative variant id as `factionId`; while such a
   * variant is shown, previous/next resolve relative to the representative's
   * slot in `order` (and navigating back onto the slot shows the
   * representative again). Alternatively list every variant id in `order`
   * to make each variant its own navigation stop.
   */
  order: string[];
  /** Every faction the preview may show (source or variant-applied records). */
  factions: readonly FactionInfo[];
  /** PAX content set; passed through to the preview. */
  pax?: boolean;
  /**
   * Seat being picked for, caller-supplied and interpolated verbatim: the
   * dialog is named `Faction for <seatLabel>` and the pick button reads
   * `Choose for <seatLabel>` — pass exactly the wanted wording, e.g.
   * `"seat 2"` (the `takenBy` label is likewise interpolated verbatim).
   */
  seatLabel?: string;
  /** Seat label holding this faction, or null when it is free. */
  takenBy?: (factionId: string) => string | null;
  /**
   * Pick button wording when it is not "Choose for <seatLabel>" (T-0536: the
   * Milty ban round reads "Ban faction"); the dialog name is unchanged.
   */
  pickLabel?: string;
  /** Picks the faction; returns false to keep the modal open. Absent = preview only. */
  onPick?: (factionId: string) => boolean;
  /** Shows another faction (previous/next buttons, arrow keys, variant switch). */
  onNavigate: (factionId: string) => void;
  /**
   * Starting-technology choice for the shown faction, passed through to the
   * preview's summary (the lobby restores the old picker's chooser this way).
   * The caller gates it — e.g. only for the picking seat's own picked
   * faction, never for deferred factions.
   */
  startingTech?: { value: string[]; onChange: (techs: string[]) => void };
  onClose: () => void;
}

/** True when the key event belongs to a text field the arrows should not steal. */
function isEditableTarget(target: EventTarget | null): boolean {
  if (!(target instanceof HTMLElement)) return false;
  // The attribute checks cover engines without a working `isContentEditable`
  // (jsdom reflects neither the property nor `isContentEditable`) — the
  // `useKeyboardShortcuts` pattern, plus the raw attribute.
  const contentEditableAttr = target.getAttribute("contenteditable");
  return (
    target.tagName === "INPUT" ||
    target.tagName === "TEXTAREA" ||
    target.tagName === "SELECT" ||
    target.isContentEditable ||
    target.contentEditable === "true" ||
    target.contentEditable === "" ||
    (contentEditableAttr !== null && contentEditableAttr !== "false")
  );
}

export function FactionPreviewModal({
  opened,
  factionId,
  order,
  factions,
  pax = false,
  seatLabel,
  takenBy,
  pickLabel,
  onPick,
  onNavigate,
  startingTech,
  onClose,
}: FactionPreviewModalProps) {
  const factionVariants = variantData().entries.factions;
  const faction = useMemo(() => {
    const found = factions.find((candidate) => candidate.id === factionId);
    return found ? (withVariant("factions", found.id, found) ?? found) : null;
  }, [factions, factionId, factionVariants]);

  const picking = onPick !== undefined;
  const seat = seatLabel?.trim() ? seatLabel.trim() : undefined;
  const taken = picking ? (takenBy?.(factionId) ?? null) : null;
  const isTaken = taken !== null && taken !== "";

  const dialogName =
    picking && seat ? `Faction for ${seat}` : (faction?.name ?? factionId);

  const neighbour = useCallback(
    (offset: number): string | null => {
      if (order.length === 0) return null;
      let index = order.indexOf(factionId);
      if (index < 0) {
        // Collapsed variant family: a shown non-representative variant takes
        // the representative's slot in `order` (see the `order` contract).
        const family = familyOfVariant(factionId);
        if (family !== null) {
          index = order.findIndex((id) => familyOfVariant(id) === family);
        }
      }
      if (index < 0) return offset > 0 ? (order[0] ?? null) : (order[order.length - 1] ?? null);
      return order[(index + offset + order.length) % order.length] ?? null;
    },
    [order, factionId],
  );

  const go = useCallback(
    (offset: number) => {
      const id = neighbour(offset);
      if (id !== null && id !== factionId) onNavigate(id);
    },
    [neighbour, factionId, onNavigate],
  );

  // Arrow keys walk the faction order while the modal is open.
  useEffect(() => {
    if (!opened) return;
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.altKey || event.ctrlKey || event.metaKey) return;
      if (event.key !== "ArrowLeft" && event.key !== "ArrowRight") return;
      if (isEditableTarget(event.target)) return;
      event.preventDefault();
      go(event.key === "ArrowLeft" ? -1 : 1);
    };
    // Capture on document: the dialog traps focus in a portal, and a plain
    // window bubble listener does not reliably see keys pressed inside it.
    document.addEventListener("keydown", onKeyDown, true);
    return () => document.removeEventListener("keydown", onKeyDown, true);
  }, [opened, go]);

  const pick = () => {
    if (!onPick || isTaken) return;
    if (onPick(factionId)) onClose();
  };

  const canNavigate = order.length > 1;

  return (
    <Modal
      opened={opened}
      onClose={onClose}
      ariaLabel={dialogName}
      size="min(94vw, 1760px)"
      classNames={{ content: styles.window, body: styles.windowBody }}
      styles={{ content: { height: "92dvh", maxHeight: "92dvh" }, body: { padding: 0 } }}
    >
      <div className={styles.layout}>
        <div className={styles.windowControls}>
          <WindowControls />
        </div>

        <div className={styles.previewScroll}>
          <FactionPreview
            factionId={factionId}
            factions={factions}
            pax={pax}
            onVariantSelect={onNavigate}
            startingTech={startingTech}
            layout="scene"
          />
        </div>

        <div className={styles.bottomBar}>
          <button
            type="button"
            className={styles.navButton}
            aria-label="Previous faction"
            title="Previous faction"
            disabled={!canNavigate}
            onClick={() => go(-1)}
          >
            <span aria-hidden>←</span>
          </button>

          {picking ? (
            isTaken ? (
              <button type="button" className={styles.pickButton} disabled>
                Taken by {taken}
              </button>
            ) : (
              <button type="button" className={styles.pickButton} onClick={pick}>
                {pickLabel ?? (seat ? `Choose for ${seat}` : "Choose this faction")}
              </button>
            )
          ) : (
            <span />
          )}

          <button
            type="button"
            className={styles.navButton}
            aria-label="Next faction"
            title="Next faction"
            disabled={!canNavigate}
            onClick={() => go(1)}
          >
            <span aria-hidden>→</span>
          </button>
        </div>
      </div>
    </Modal>
  );
}

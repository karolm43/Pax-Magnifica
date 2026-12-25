import {
  useCallback,
  useEffect,
  useId,
  useMemo,
  useRef,
  useState,
  type CSSProperties,
  type ReactNode,
} from "react";
import { IconArrowsMaximize, IconMinus, IconStack2 } from "@tabler/icons-react";
import { create } from "zustand";
import { ActionIcon, Modal, MoreBelowAnchor, type ModalProps } from "@/ds";
import cx from "clsx";
import { DraggablePill } from "./DraggablePill";
import { labelText, pillStorageKey } from "./PillTray";
import { WINDOW_SLOT_DECISION_CLASS } from "@/shared/layout/windowSlots";
import styles from "./AppModal.module.css";

type AppModalProps = ModalProps & {
  /**
   * Pozwala ZMINIMALIZOWAĆ okno, żeby zobaczyć planszę (decyzje follow, wybory kart,
   * walka...). Zminimalizowane okno zostaje „w grze" - zamienia się w pastylkę przy dolnej
   * krawędzi; klik przywraca. ``true`` = etykieta pastylki z tytułu; napis = własna etykieta.
   */
  minimizable?: boolean | string;
  /** A new value brings the open window to the front, also from its pill: the player asked for it again. */
  restore?: unknown;
};

/** The window's "−" control: the same button in every minimizable window and dock. */
export function MinimizeButton({ onClick }: { onClick: () => void }) {
  return (
    <ActionIcon
      variant="subtle"
      className={styles.minimize}
      onClick={onClick}
      aria-label="Minimize to see the board"
      title="Minimize to see the board"
    >
      <IconMinus size={16} aria-hidden="true" />
    </ActionIcon>
  );
}

/**
 * Top padding of a centred (non-floating) window's frame: its own gap, but never above the
 * bottom edge of an open reaction banner (`--banner-slot-h` is 0 without one). A floating
 * decision window takes `--slot-decision-top` from its slot instead (T-0740).
 */
function bannerClearTop(gap: string | number): string {
  const own = typeof gap === "number" ? `${gap}px` : gap;
  return `max(${own}, calc(var(--banner-slot-h, 0px) + 8px))`;
}

/**
 * Anchor of the body's "More below" cue: the last child of the scrolling body, zero tall so it
 * takes no room, stuck to the bottom of the visible part. The cue grows upward out of it.
 */
const CUE_ANCHOR: CSSProperties = {
  position: "sticky",
  // Sticky offsets are relative to the padded body. Seal the gap below the cue.
  bottom: "calc(-1 * var(--ds-space-md))",
  background: "var(--ds-ground)",
  display: "flex",
  justifyContent: "center",
  alignItems: "flex-end",
  pointerEvents: "none",
};

/*
 * The floating body's "More below" cue (T-0495) is the shared ds `MoreBelowAnchor` with the
 * anchor style above (extracted in T-0529 attempt 3; the shell uses the same helper).
 */

/**
 * Open floating windows in opening order (T-0435). Only the newest one is shown; an older
 * minimizable one waits as its pill until the newer one closes or is minimized, so two decision
 * windows never stack with one's header sticking out of the other (fleet pool over the
 * Construction primary). A waiting window stays mounted (its picks survive) but concealed; the
 * front window's header names it, so it always has a visible handle even when the front window
 * covers its pill. Restoring it brings that window to the front.
 */
type StackEntry = { id: number; label: string; minimizable: boolean };
export const useFloatingStack = create<{ order: StackEntry[] }>(() => ({ order: [] }));
let nextWindowId = 0;

function raiseWindow(id: number, entry?: StackEntry): void {
  useFloatingStack.setState((s) => {
    const own = entry ?? s.order.find((e) => e.id === id);
    if (!own) return s;
    return { order: [...s.order.filter((e) => e.id !== id), own] };
  });
}

function dropWindow(id: number): void {
  useFloatingStack.setState((s) => ({ order: s.order.filter((e) => e.id !== id) }));
}

/**
 * Membership of one window in the floating stack. `shown` = opened and not minimized by the
 * player. Returns whether the window waits behind a newer one (`waiting`: keep it mounted but
 * concealed, show its pill), the minimizable windows waiting behind it while it is in front
 * (`waitingBehind`: name them in its header) and `raise` (bring it to the front). Shared by
 * `AppModal` and the strategy `PromptDock` (T-0456): one stack, never a second one.
 */
export function useWindowStack(shown: boolean, label: string, minimizable: boolean) {
  const [windowId] = useState(() => ++nextWindowId);
  const entry = useRef<StackEntry>({ id: windowId, label, minimizable });
  entry.current = { id: windowId, label, minimizable };
  useEffect(() => {
    if (!shown) return;
    raiseWindow(windowId, entry.current);
    return () => dropWindow(windowId);
  }, [shown, windowId]);
  // A new label updates the entry in place: renaming never changes which window is in front.
  useEffect(() => {
    useFloatingStack.setState((s) =>
      s.order.some((e) => e.id === windowId && (e.label !== label || e.minimizable !== minimizable))
        ? { order: s.order.map((e) => (e.id === windowId ? { ...e, label, minimizable } : e)) }
        : s,
    );
  }, [windowId, label, minimizable]);
  const order = useFloatingStack((s) => s.order);
  const listed = order.some((e) => e.id === windowId);
  const front = listed && order.at(-1)?.id === windowId;
  const waiting = minimizable && shown && listed && !front;
  const waitingBehind = useMemo(
    () => (front ? order.filter((e) => e.id !== windowId && e.minimizable) : []),
    [front, order, windowId],
  );
  const raise = useCallback(() => raiseWindow(windowId), [windowId]);
  return { waiting, waitingBehind, front, raise };
}

/** Header handle of the front window: one per minimizable window waiting behind it. */
export function WaitingWindows({ entries }: { entries: StackEntry[] }) {
  if (entries.length === 0) return null;
  return (
    <>
      {entries.map((entry) => (
        <button
          key={entry.id}
          type="button"
          className={styles.waiting}
          data-no-drag
          aria-label={`Show waiting window: ${entry.label}`}
          title={`${entry.label} is waiting behind this window. Show it`}
          onClick={() => raiseWindow(entry.id)}
        >
          <IconStack2 size={14} aria-hidden="true" />
          <span>{entry.label}</span>
        </button>
      ))}
    </>
  );
}

/** Typing target (chat textbox, board search...): the same pattern `useKeyboardShortcuts` guards with. */
function isTypingFocus(el: Element | null): boolean {
  return (
    el instanceof HTMLInputElement ||
    el instanceof HTMLTextAreaElement ||
    el instanceof HTMLSelectElement ||
    (el instanceof HTMLElement && el.isContentEditable)
  );
}

/**
 * Move keyboard focus into a just-restored dialog (T-0462). Returns whether focus ended up
 * inside it. A restore the player did not cause by clicking the chip/pill - the window in
 * front closed and this one took its place - must not pull focus out of a field the player
 * is typing in, nor out of the reaction banner (`[data-reaction-banner]`).
 */
function focusRestoredDialog(dialog: HTMLElement): boolean {
  const active = document.activeElement;
  if (active instanceof Node && dialog.contains(active)) return true;
  if (isTypingFocus(active)) return false;
  if (active instanceof HTMLElement && active.closest("[data-reaction-banner]")) return false;
  dialog.focus();
  if (document.activeElement !== dialog) {
    dialog
      .querySelector<HTMLElement>(
        'a[href], button:not([disabled]), input:not([disabled]), select:not([disabled]), ' +
          'textarea:not([disabled]), [contenteditable]:not([contenteditable="false"]), ' +
          '[tabindex]:not([tabindex="-1"])',
      )
      ?.focus();
  }
  return document.activeElement instanceof Node && dialog.contains(document.activeElement);
}

/**
 * The app's modal frame: the ds Modal with the shared header from
 * overlays.css. The header keeps its own padding whatever the body uses, so a
 * modal can lay out a full-bleed body and a decision footer with padding={0}.
 */
export function AppModal({
  zIndex = "var(--z-app-modal)",
  centered = true,
  classNames = {},
  styles: slotStyles = {},
  minimizable,
  restore,
  title,
  opened,
  yOffset = "calc(5dvh / var(--ui-scale))",
  floating = false,
  children,
  ...props
}: AppModalProps) {
  const [minimized, setMinimized] = useState(false);
  // Zamknięcie okna (koniec decyzji) kasuje minimalizację - następne otwiera się normalnie.
  useEffect(() => {
    if (!opened) setMinimized(false);
  }, [opened]);

  const canMinimize = minimizable !== undefined && minimizable !== false;
  // A shown floating window takes the front of the stack; minimizing or closing it gives the
  // front back to the window opened before it.
  const label: ReactNode =
    typeof minimizable === "string" ? minimizable : (title ?? "Window");
  const stackLabel = typeof label === "string" ? label : "Window";
  const inStack = floating && opened && !(canMinimize && minimized);
  const { waiting, waitingBehind, front, raise } = useWindowStack(inStack, stackLabel, canMinimize);

  const restored = useRef(restore);
  useEffect(() => {
    if (restored.current === restore) return;
    restored.current = restore;
    setMinimized(false);
    raise();
  }, [restore, raise]);

  // Restoring a waiting/minimized window (chip click, pill restore, or the window in front
  // closing) must move keyboard focus into it (T-0462): today focus drops to the body, so
  // Tab / Enter / Esc answer nothing. The restored frame only becomes visible on the next
  // render, so this runs in an effect on becoming front, never in the click handler. The
  // dialog itself takes focus (the same target the Modal uses on open), which keeps the
  // window-level Enter/Esc shortcuts working; a first focusable element is the fallback
  // when the dialog cannot take focus. The marker class finds this window's dialog in the
  // portal (the Modal forwards `classNames.content` onto it). No retry loop: a minimized
  // window's popup remounts deferred, but Base UI's `initialFocus` focuses it on open, and
  // a waiting window's popup is already mounted - so one attempt at the front render is all
  // that is live (T-0462 review).
  const dialogClass = `app-modal-window-${useId().replace(/[^a-zA-Z0-9_-]/g, "")}`;
  const wasHiddenRef = useRef(false);
  useEffect(() => {
    const hiddenNow = waiting || (opened && canMinimize && minimized);
    const wasHidden = wasHiddenRef.current;
    // Consume the flag only on the front render (or on close): restoring from minimized
    // takes two renders - re-registering in the stack, then becoming front - and clearing
    // the flag on the intermediate non-front render would lose the restore.
    if (hiddenNow) wasHiddenRef.current = true;
    else if (!opened) wasHiddenRef.current = false;
    if (!wasHidden || hiddenNow || !front || !opened) return;
    wasHiddenRef.current = false;
    const dialog = document.querySelector<HTMLElement>(`.${dialogClass}`);
    if (dialog) focusRestoredDialog(dialog);
  }, [waiting, minimized, front, opened, canMinimize, dialogClass]);

  // Minimalizacja stoi w prawym górnym rogu, tuż obok zamknięcia (×) - w nagłówku okna
  // albo we własnym nagłówku treści (<WindowControls />, np. PromptShell).
  const minimizeButton: ReactNode = canMinimize ? (
    <MinimizeButton onClick={() => setMinimized(true)} />
  ) : null;
  const headerActions: ReactNode =
    waitingBehind.length > 0 ? (
      <>
        <WaitingWindows entries={waitingBehind} />
        {minimizeButton}
      </>
    ) : (
      minimizeButton
    );

  // The window starts below an open reaction banner (`--banner-slot-h`, ReactionBannerShell):
  // the top slot is never covered (layout rule 2026-12-09, T-0434). Full-screen windows keep it.
  // A floating decision window takes its place from the `decision` slot instead
  // (`styles/windowSlots.css`, `.window-slot-decision`, T-0740): the centre column, below the
  // top bar and the banner, above the measured hand; no inline padding may override it.
  const top = bannerClearTop(centered ? "var(--ds-space-md)" : yOffset);
  const inner = props.fullScreen
    ? slotStyles.inner
    : floating
      ? ({ paddingTop: undefined, alignItems: "center", ...slotStyles.inner } as CSSProperties)
      : ({ paddingTop: top, "--ds-modal-top": top, ...slotStyles.inner } as CSSProperties);

  return (
    <>
      <Modal
        opened={opened && !(canMinimize && minimized)}
        concealed={waiting}
        centered={centered}
        zIndex={zIndex}
        title={title}
        yOffset={yOffset}
        floating={floating}
        headerActions={headerActions}
        classNames={{
          ...classNames,
          inner: floating && !props.fullScreen ? cx(WINDOW_SLOT_DECISION_CLASS, classNames.inner) : classNames.inner,
          content: cx(dialogClass, classNames.content),
          header: cx("overlay-modal-header", classNames.header),
        }}
        styles={{
          ...slotStyles,
          inner,
          content: floating && !props.fullScreen ? {
            // The slot frame's padding is the centre column: the window is at most that wide.
            maxWidth: "100%",
            ...slotStyles.content,
          } : slotStyles.content,
          header: { padding: "14px 16px 12px", ...slotStyles.header },
        }}
        {...props}
      >
        {children}
        {/* A floating window fits the free space and its body scrolls: say when more is below. */}
        {floating && !props.fullScreen ? <MoreBelowAnchor style={CUE_ANCHOR} /> : null}
      </Modal>
      {opened && canMinimize && (minimized || waiting) ? (
        <DraggablePill
          tray
          storageKey={pillStorageKey(labelText(label))}
          className={styles.pill}
          title="Restore the window"
          onRestore={() => {
            setMinimized(false);
            raise();
          }}
        >
          <IconArrowsMaximize size={15} aria-hidden="true" />
          <span>{label}</span>
        </DraggablePill>
      ) : null}
    </>
  );
}

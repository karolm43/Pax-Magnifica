import {
  useEffect,
  useId,
  useLayoutEffect,
  useMemo,
  useReducer,
  useRef,
  useState,
  type CSSProperties,
  type ReactNode,
} from "react";
import { IconArrowsMaximize, IconMinus, IconStack2 } from "@tabler/icons-react";
import { create } from "zustand";
import { ActionIcon, Modal, type ModalProps } from "@/ds";
import cx from "clsx";
import { DraggablePill } from "./DraggablePill";
import { MoreBelowCue, useMoreBelow } from "./MoreBelow";
import { labelText, pillStorageKey } from "./PillTray";
import styles from "./AppModal.module.css";

type AppModalProps = ModalProps & {
  /**
   * Pozwala ZMINIMALIZOWAĆ okno, żeby zobaczyć planszę (decyzje follow, wybory kart,
   * walka...). Zminimalizowane okno zostaje „w grze" - zamienia się w pastylkę przy dolnej
   * krawędzi; klik przywraca. ``true`` = etykieta pastylki z tytułu; napis = własna etykieta.
   */
  minimizable?: boolean | string;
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
 * Top padding of a window's frame: its own gap, but never above the bottom edge of an open
 * reaction banner (`--banner-slot-h` is 0 without one). A floating decision window also stays
 * inside the map viewport: never over the top bar (`--map-viewport-top`, T-0435).
 */
function bannerClearTop(gap: string | number, floating: boolean): string {
  const own = typeof gap === "number" ? `${gap}px` : gap;
  const bar = floating ? ", calc(var(--map-viewport-top, 0px) + 8px)" : "";
  return `max(${own}${bar}, calc(var(--banner-slot-h, 0px) + 8px))`;
}

/**
 * Anchor of the body's "More below" cue: the last child of the scrolling body, zero tall so it
 * takes no room, stuck to the bottom of the visible part. The cue grows upward out of it.
 */
const CUE_ANCHOR: CSSProperties = {
  position: "sticky",
  bottom: 8,
  height: 0,
  display: "flex",
  justifyContent: "center",
  alignItems: "flex-end",
  pointerEvents: "none",
};

/**
 * "More below" cue of a floating window's body (T-0495). The window is bound to the free space
 * (ds `.modalFloating`), so a tall decision scrolls inside it; this tells the player that Done /
 * Confirm is further down. It lives inside the body (ds `Modal` owns that element), finds it as its
 * parent, and re-measures when the content changes size without a render of the window.
 */
function FloatingBodyCue() {
  const anchor = useRef<HTMLDivElement>(null);
  const body = useRef<HTMLElement | null>(null);
  // Before `useMoreBelow` subscribes (its effects are passive, this one is a layout effect).
  useLayoutEffect(() => {
    body.current = anchor.current?.parentElement ?? null;
  }, []);
  const [more, scrollOn] = useMoreBelow(body);
  const [, remeasure] = useReducer((n: number) => n + 1, 0);
  useEffect(() => {
    const el = body.current;
    if (!el || typeof ResizeObserver === "undefined") return;
    const sizes = new ResizeObserver(() => remeasure());
    const watch = () => {
      sizes.disconnect();
      for (const child of Array.from(el.children)) if (child !== anchor.current) sizes.observe(child);
    };
    watch();
    const children = new MutationObserver(() => {
      watch();
      remeasure();
    });
    children.observe(el, { childList: true });
    return () => {
      sizes.disconnect();
      children.disconnect();
    };
  }, []);
  return (
    <div ref={anchor} style={CUE_ANCHOR}>
      {more ? <MoreBelowCue onClick={scrollOn} /> : null}
    </div>
  );
}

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
  return { waiting, waitingBehind, front, raise: () => raiseWindow(windowId) };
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
  title,
  opened,
  yOffset = "5dvh",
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
  const top = bannerClearTop(centered ? "var(--ds-space-md)" : yOffset, floating);
  const inner = props.fullScreen
    ? slotStyles.inner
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
          content: cx(dialogClass, classNames.content),
          header: cx("overlay-modal-header", classNames.header),
        }}
        styles={{
          ...slotStyles,
          inner,
          header: { padding: "14px 16px 12px", ...slotStyles.header },
        }}
        {...props}
      >
        {children}
        {/* A floating window fits the free space and its body scrolls: say when more is below. */}
        {floating && !props.fullScreen ? <FloatingBodyCue /> : null}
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

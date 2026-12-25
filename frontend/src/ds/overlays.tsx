import { Dialog } from "@base-ui/react/dialog";
import { clampDragDelta, layoutDragDelta } from "@/utils/keepOnScreen";
import { Popover as BasePopover } from "@base-ui/react/popover";
import { Tooltip as BaseTooltip } from "@base-ui/react/tooltip";
import cx from "clsx";
import {
  cloneElement,
  createContext,
  isValidElement,
  useCallback,
  useContext,
  useEffect,
  useLayoutEffect,
  useMemo,
  useRef,
  useState,
  type CSSProperties,
  type PointerEvent,
  type ReactElement,
  type ReactNode,
  type Ref,
} from "react";
import { CloseButton } from "./buttons";
import { radius, spacing, type SizeKey } from "./styleProps";
import {
  clearSlotPosition,
  readSlotPosition,
  subscribeWindowSlot,
  writeSlotPosition,
  type WindowSlotId,
} from "@/shared/layout/windowSlots";
import classes from "./ds.module.css";

/* ── Portal roots ─────────────────────────────────────────────────────────
 * Two nodes on <body>, each its own stacking context, so closed overlays never leave a trail of
 * empty divs. - #ds-portal-root (modal layer, --z-app-modal): Modals, Drawers, Popovers, Tooltips,
 *   above the hand dock. - #ds-scene-portal-root (scene layer, --z-scene-portal): FullscreenWindow
 *   scenes, below the hand dock so the hand stays visible and playable. Both roots are created
 *   lazily and reused (StrictMode double renders never duplicate them). */

let portalRoot: HTMLElement | null = null;
let scenePortalRoot: HTMLElement | null = null;

function ensurePortalRoot(id: string, cached: HTMLElement | null): HTMLElement | null {
  if (typeof document === "undefined") return null;
  if (cached?.isConnected) return cached;
  let root = document.getElementById(id);
  if (!root) {
    root = document.createElement("div");
    root.id = id;
    document.body.appendChild(root);
  }
  // T-0872: the measurable-box styling of the roots lives in `base.css` (absolute, 1px high,
  // click-through) so Floating UI can derive the UI-zoom scale from their rect/offsetSize.
  return root;
}

export function getPortalRoot() {
  portalRoot = ensurePortalRoot("ds-portal-root", portalRoot);
  return portalRoot;
}

export function getScenePortalRoot() {
  scenePortalRoot = ensurePortalRoot("ds-scene-portal-root", scenePortalRoot);
  return scenePortalRoot;
}

/* ── Position mapping ──────────────────────────────────────────────────── */

export type FloatingPosition =
  | "top" | "bottom" | "left" | "right"
  | "top-start" | "top-end" | "bottom-start" | "bottom-end"
  | "left-start" | "left-end" | "right-start" | "right-end";

function toSideAlign(position: FloatingPosition) {
  const [side, align] = position.split("-") as ["top" | "bottom" | "left" | "right", "start" | "end" | undefined];
  return { side, align: align ?? ("center" as const) };
}

type Slot = "root" | "inner" | "overlay" | "content" | "header" | "title" | "body" | "close";
type SlotClassNames = Partial<Record<Slot, string>>;
type SlotStyles = Partial<Record<Slot, CSSProperties>>;

const MODAL_SIZE: Record<SizeKey, number> = { xs: 320, sm: 380, md: 440, lg: 620, xl: 780 };

/** Registers the explanation on the dialog even if rendered below its controls. */
export const ModalDescription = Dialog.Description;

export type ModalProps = {
  opened: boolean;
  onClose: () => void;
  title?: ReactNode;
  children?: ReactNode;
  size?: SizeKey | number | (string & {});
  centered?: boolean;
  padding?: SizeKey | number;
  radius?: SizeKey | number | (string & {});
  withCloseButton?: boolean;
  closeOnClickOutside?: boolean;
  closeOnEscape?: boolean;
  fullScreen?: boolean;
  zIndex?: number | string;
  yOffset?: number | string;
  classNames?: SlotClassNames;
  styles?: SlotStyles;
  className?: string;
  keepMounted?: boolean;
  /** Accepted for API parity; motion comes from the token layer. */
  transitionProps?: unknown;
  overlayProps?: unknown;
  lockScroll?: boolean;
  trapFocus?: boolean;
  returnFocus?: boolean;
  hiddenFrom?: string;
  /** Decision row (cancel / confirm). Rendered only when there is a decision to make. */
  footer?: ReactNode;
  /** Window controls shown at the top-right, just before the close button (e.g. minimize). */
  headerActions?: ReactNode;
  /**
   * Okno pływające (decyzje w grze): bez tła i blokady planszy, przeciągane za nagłówek,
   * klik poza oknem go nie zamyka. Pozycja zapamiętana w slocie okna ``floatingKey``
   * (domyślnie ``decision`` - wspólny dla wszystkich okien decyzji, T-0738).
   */
  floating?: boolean;
  floatingKey?: WindowSlotId;
  /**
   * Accessible name of the dialog when its content draws its own visible header
   * (otherwise the `title` names it). Lands on the dialog element itself.
   */
  ariaLabel?: string;
  /**
   * Open but not shown (T-0435): the window waits behind a newer one. It stays mounted, so the
   * state of its content survives, under a `hidden` frame; it never closes itself meanwhile.
   */
  concealed?: boolean;
};

type Offset = { x: number; y: number };

const ZERO_OFFSET: Offset = { x: 0, y: 0 };

function storedOffset(slot: WindowSlotId): Offset {
  return readSlotPosition(slot) ?? ZERO_OFFSET;
}

/** Przeciąganie pływającego okna za nagłówek (przesunięcie od pozycji domyślnej). */
function useFloatingDrag(slot: WindowSlotId) {
  const [offset, setOffset] = useState<Offset>(() => storedOffset(slot));
  // The slot is shared by every floating decision window: a drag in one (or the reset from
  // Settings) updates a window that is already mounted without a reload.
  useEffect(
    () =>
      subscribeWindowSlot(slot, () => {
        const next = storedOffset(slot);
        setOffset((cur) => (cur.x === next.x && cur.y === next.y ? cur : next));
      }),
    [slot],
  );
  const onPointerDown = useCallback(
    (event: PointerEvent) => {
      if (event.button !== 0) return;
      if (
        (event.target as HTMLElement).closest(
          "button, input, select, textarea, a, label, [role='button'], [data-no-drag]",
        )
      )
        return;
      event.preventDefault();
      const start = { x: event.clientX, y: event.clientY };
      const base = offset;
      let last = base;
      // Okno zostaje CAŁE na ekranie (nie da się go wyciągnąć poza widok).
      // Uchwyt to nagłówek (rodzic = okno) albo - bez nagłówka - treść okna.
      const handle = event.currentTarget as HTMLElement;
      const popup = handle.closest<HTMLElement>("[data-floating]") ?? handle.parentElement;
      const box = popup?.getBoundingClientRect();
      const move = (e: globalThis.PointerEvent) => {
        const raw = { dx: e.clientX - start.x, dy: e.clientY - start.y };
        const d = box ? clampDragDelta(box, raw.dx, raw.dy) : layoutDragDelta(raw.dx, raw.dy);
        last = { x: base.x + d.dx, y: base.y + d.dy };
        setOffset(last);
      };
      const up = () => {
        window.removeEventListener("pointermove", move);
        window.removeEventListener("pointerup", up);
        writeSlotPosition(slot, last);
      };
      window.addEventListener("pointermove", move);
      window.addEventListener("pointerup", up);
    },
    [slot, offset],
  );
  const reset = useCallback(() => {
    setOffset(ZERO_OFFSET);
    clearSlotPosition(slot);
  }, [slot]);
  /**
   * Przycina BIEŻĄCE przesunięcie, gdy okno wyszłoby poza ekran (zapisana pozycja z większego
   * monitora, zmniejszone okno przeglądarki). Bez zapisu - po powiększeniu wraca zapisane miejsce.
   */
  const refit = useCallback((popup: HTMLElement | null) => {
    if (!popup) return;
    const fix = clampDragDelta(popup.getBoundingClientRect(), 0, 0);
    if (fix.dx === 0 && fix.dy === 0) return;
    setOffset((cur) => ({ x: cur.x + fix.dx, y: cur.y + fix.dy }));
  }, []);
  return { offset, onPointerDown, reset, refit };
}

/* ── Window controls (minimize / close) ────────────────────────────────────
 * A window without a `title` has no header strip. When its content draws its own
 * header (strategy card `PromptShell`, `DecisionFrame`...), that header renders
 * <WindowControls /> and the window's buttons sit in the header row - no corner
 * overlay and no strip reserved down the right side of the body. */

type WindowControlsValue = { controls: ReactNode; setHosted: (hosted: boolean) => void };
const WindowControlsContext = createContext<WindowControlsValue | null>(null);

/**
 * Provides window controls to a custom header inside `children`; `children(hosted)`
 * tells the window whether a header took them (else it shows them itself).
 */
export function WindowControlsHost({
  controls,
  children,
}: {
  controls: ReactNode;
  children: (hosted: boolean) => ReactNode;
}) {
  const [hosted, setHosted] = useState(false);
  const value = useMemo(() => ({ controls, setHosted }), [controls]);
  return (
    <WindowControlsContext.Provider value={value}>{children(hosted && Boolean(controls))}</WindowControlsContext.Provider>
  );
}

/** Slot for the enclosing window's controls, at the end of a custom header row. */
export function WindowControls({ className }: { className?: string }) {
  const ctx = useContext(WindowControlsContext);
  const setHosted = ctx?.setHosted;
  useLayoutEffect(() => {
    if (!setHosted) return;
    setHosted(true);
    return () => setHosted(false);
  }, [setHosted]);
  if (!ctx?.controls) return null;
  return (
    <span className={cx(classes.modalHeaderActions, className)} data-no-drag>
      {ctx.controls}
    </span>
  );
}

/**
 * A centred dialog. Header (title + close) and body; the frame, backdrop and
 * motion are the system's, so every modal in the app reads as one family.
 */
export function Modal({
  opened,
  onClose,
  title,
  children,
  size = "md",
  centered = true,
  padding = "md",
  radius: r,
  withCloseButton = true,
  closeOnClickOutside = true,
  closeOnEscape = true,
  fullScreen,
  zIndex = "var(--z-app-modal, 3000)",
  yOffset = "calc(5dvh / var(--ui-scale))",
  classNames = {},
  styles = {},
  className,
  keepMounted,
  hiddenFrom,
  footer,
  headerActions,
  floating = false,
  floatingKey,
  concealed = false,
  ariaLabel,
}: ModalProps) {
  const popupRef = useRef<HTMLDivElement>(null);
  const drag = useFloatingDrag(floatingKey ?? "decision");
  const { refit } = drag;
  // Opening or closing a window plays nothing: the click that caused it already spoke.
  useEffect(() => {
    // A concealed window has no box: nothing to keep on screen until it is shown again.
    if (!floating || !opened || concealed) return;
    const fit = () => refit(popupRef.current);
    const raf = requestAnimationFrame(fit);
    window.addEventListener("resize", fit);
    const observer =
      typeof ResizeObserver !== "undefined" && popupRef.current ? new ResizeObserver(fit) : null;
    if (observer && popupRef.current) observer.observe(popupRef.current);
    return () => {
      cancelAnimationFrame(raf);
      window.removeEventListener("resize", fit);
      observer?.disconnect();
    };
  }, [floating, opened, concealed, refit]);
  const hasControls = Boolean(withCloseButton || headerActions);
  const controls: ReactNode = hasControls ? (
    <>
      {headerActions}
      {withCloseButton ? (
        <Dialog.Close render={<CloseButton className={classNames.close} style={styles.close} />} />
      ) : null}
    </>
  ) : null;
  // Bez tytułu nie ma paska nagłówka: okno pływające przeciąga się za treść.
  const bodyDrag = floating && title === undefined;
    const width = fullScreen ? "100%" : typeof size === "number" ? size : MODAL_SIZE[size as SizeKey] ?? size;
  return (
    <Dialog.Root
      open={opened}
      modal={!floating}
      onOpenChange={(open, details) => {
        if (open) return;
        if (concealed) return;
        if (details.reason === "outside-press" && (floating || !closeOnClickOutside)) return;
        // Okno pływające współistnieje z planszą: klik / Ctrl+klik / przeciągnięcie jednostki na
        // mapie zabiera fokus, ale NIE zamyka okna (ruch z efektu, wybór celu na mapie).
        if (details.reason === "focus-out" && floating) return;
        if (details.reason === "escape-key" && !closeOnEscape) return;
        onClose();
      }}
    >
      <Dialog.Portal container={getPortalRoot()} keepMounted={keepMounted}>
        {!floating && (
        <Dialog.Backdrop
          // ``ds-modal-backdrop``: stała nazwa dla podglądu mapy spod okna (search/mapPeek.ts)
          // and for the Escape order (escapeLayer.ts).
          className={cx("ds-modal-backdrop", classes.backdrop, classNames.overlay, hiddenFrom && `ds-hidden-from-${hiddenFrom}`)}
          style={{ zIndex, ...styles.overlay }}
        />
        )}
        <div
          hidden={concealed || undefined}
          className={cx(classes.modalInner, floating && classes.modalInnerFloating, centered && classes.modalCentered, fullScreen && classes.modalFull, classNames.inner, hiddenFrom && `ds-hidden-from-${hiddenFrom}`)}
          style={{ zIndex, paddingTop: centered || fullScreen ? undefined : yOffset, ...styles.inner }}
        >
          <Dialog.Popup
            ref={popupRef}
            initialFocus={popupRef}
            aria-label={ariaLabel}
            className={cx(classes.modal, floating && classes.modalFloating, classNames.content, className)}
            data-floating={floating || undefined}
            // Stable marker of a window (not a popover): the Decisions column yields to it (T-0435).
            data-ds-window=""
            style={{
              width,
              borderRadius: r !== undefined ? radius(r) : undefined,
              ...(floating ? { translate: `${drag.offset.x}px ${drag.offset.y}px` } : {}),
              ...styles.content,
            }}
          >
            {/* Untitled window: its content's own header may host the controls
                (<WindowControls />); otherwise they get a slim row above the body. */}
            <WindowControlsHost controls={title === undefined ? controls : null}>
              {(hosted) => (
                <>
            {title === undefined && hasControls && !hosted ? (
              <div className={classes.modalCorner}>{controls}</div>
            ) : null}
            {title !== undefined ? (
              <div
                className={cx(classes.modalHeader, floating && classes.modalHeaderDrag, classNames.header)}
                style={{ padding: `var(--ds-space-sm) ${spacing(padding)}`, ...styles.header }}
                onPointerDown={floating ? drag.onPointerDown : undefined}
                onDoubleClick={floating ? drag.reset : undefined}
                title={floating ? "Drag to move · double-click to reset" : undefined}
              >
                <Dialog.Title render={<div />} className={cx(classes.modalTitle, classNames.title)} style={styles.title}>
                  {title}
                </Dialog.Title>
                {hasControls ? <span className={classes.modalHeaderActions}>{controls}</span> : null}
              </div>
            ) : null}
            <div
              className={cx(classes.modalBody, bodyDrag && classes.modalBodyDrag, classNames.body)}
              style={{ padding: spacing(padding), ...styles.body }}
              // Zwinięty nagłówek był uchwytem - okno przeciąga się wtedy za treść (poza przyciskami i polami).
              onPointerDown={bodyDrag ? drag.onPointerDown : undefined}
            >
              {children}
            </div>
            {footer ? (
              <div className={classes.modalFooter} style={{ padding: `var(--ds-space-sm) ${spacing(padding)}` }}>
                {footer}
              </div>
            ) : null}
                </>
              )}
            </WindowControlsHost>
          </Dialog.Popup>
        </div>
      </Dialog.Portal>
    </Dialog.Root>
  );
}

export type DrawerProps = Omit<ModalProps, "centered" | "fullScreen" | "yOffset"> & {
  /** Drawers only slide in from the right. */
  position?: "right";
};

const DRAWER_SIZE: Record<SizeKey, number> = { xs: 320, sm: 380, md: 440, lg: 620, xl: 780 };

/** A panel that slides in from the right edge. */
export function Drawer({
  opened,
  onClose,
  title,
  children,
  size = "md",
  padding = "md",
  withCloseButton = true,
  closeOnClickOutside = true,
  closeOnEscape = true,
  zIndex = "var(--z-app-modal, 3000)",
  classNames = {},
  styles = {},
  className,
  keepMounted,
  hiddenFrom,
}: DrawerProps) {
  const extent = typeof size === "number" ? size : DRAWER_SIZE[size as SizeKey] ?? size;
  return (
    <Dialog.Root
      open={opened}
      onOpenChange={(open, details) => {
        if (open) return;
        if (details.reason === "outside-press" && !closeOnClickOutside) return;
        if (details.reason === "escape-key" && !closeOnEscape) return;
        onClose();
      }}
    >
      <Dialog.Portal container={getPortalRoot()} keepMounted={keepMounted}>
        <Dialog.Backdrop className={cx("ds-drawer-backdrop", classes.backdrop, classNames.overlay, hiddenFrom && `ds-hidden-from-${hiddenFrom}`)} style={{ zIndex, ...styles.overlay }} />
        <Dialog.Popup
          className={cx(classes.drawer, classes.drawer_right, classNames.content, className, hiddenFrom && `ds-hidden-from-${hiddenFrom}`)}
          style={{ zIndex, width: extent, ...styles.content }}
        >
          {title !== undefined || withCloseButton ? (
            <div className={cx(classes.modalHeader, classNames.header)} style={{ padding: `var(--ds-space-sm) ${spacing(padding)}`, ...styles.header }}>
              {title !== undefined ? <Dialog.Title render={<div />} className={cx(classes.modalTitle, classNames.title)} style={styles.title}>{title}</Dialog.Title> : <span />}
              {withCloseButton ? <Dialog.Close render={<CloseButton className={classNames.close} />} /> : null}
            </div>
          ) : null}
          <div className={cx(classes.drawerBody, classNames.body)} style={{ padding: spacing(padding), ...styles.body }}>
            {children}
          </div>
        </Dialog.Popup>
      </Dialog.Portal>
    </Dialog.Root>
  );
}

/* ── Popover ──────────────────────────────────────────────────────────────
 * Controlled by `opened`. The target is any element; it is used as the
 * positioning anchor, so the caller keeps its own click handling. */

type PopoverCtx = {
  /** Anchor synced into state (only once a dropdown has mounted, see PopoverRoot). */
  anchor: HTMLElement | null;
  /** Latest target node, written by the stable target ref without a state update. */
  anchorRef: { current: HTMLElement | null };
  setAnchor: (el: HTMLElement | null) => void;
  /** Enables the anchor state and syncs it from `anchorRef` (called when a dropdown mounts). */
  syncAnchor: () => void;
};
const PopoverContext = createContext<PopoverCtx | null>(null);

export type PopoverProps = {
  opened: boolean;
  onChange?: (opened: boolean) => void;
  onClose?: () => void;
  position?: FloatingPosition;
  offset?: number;
  withArrow?: boolean;
  width?: number | (string & {}) | "target";
  shadow?: SizeKey;
  zIndex?: number | string;
  /** A card that only informs never takes the pointer from its anchor. */
  passThrough?: boolean;
  closeOnClickOutside?: boolean;
  closeOnEscape?: boolean;
  withinPortal?: boolean;
  children: ReactNode;
  /** Accepted for API parity. */
  transitionProps?: unknown;
  styles?: unknown;
  trapFocus?: boolean;
  returnFocus?: boolean;
  keepMounted?: boolean;
  middlewares?: unknown;
  radius?: SizeKey | number | (string & {});
  arrowSize?: number;
};

type PopoverOwnProps = Omit<PopoverProps, "children">;
const PopoverOptions = createContext<PopoverOwnProps | null>(null);

/**
 * Context providers only (T-0872 attempt 2): the Base UI root lives in `PopoverDropdown`, so a
 * consumer that renders no dropdown yet (SmoothPopover while dormant) pays no Base UI hooks, and
 * the anchor state stays untouched until a dropdown mounts and syncs it. The target ref writes
 * `anchorRef` only, through a stable callback, so mounting or re-rendering a closed popover
 * causes no state update and no ref detach/attach churn.
 */
function PopoverRoot({ children, ...options }: PopoverProps) {
  const [anchor, setAnchorState] = useState<HTMLElement | null>(null);
  const anchorRef = useRef<HTMLElement | null>(null);
  const syncedRef = useRef<HTMLElement | null>(null);
  const enabledRef = useRef(false);
  const setAnchor = useCallback((el: HTMLElement | null) => {
    anchorRef.current = el;
    if (enabledRef.current && syncedRef.current !== el) {
      syncedRef.current = el;
      setAnchorState(el);
    }
  }, []);
  const syncAnchor = useCallback(() => {
    enabledRef.current = true;
    const el = anchorRef.current;
    if (syncedRef.current !== el) {
      syncedRef.current = el;
      setAnchorState(el);
    }
  }, []);
  const ctx = useMemo<PopoverCtx>(
    () => ({ anchor, anchorRef, setAnchor, syncAnchor }),
    [anchor, setAnchor, syncAnchor],
  );
  return (
    <PopoverContext value={ctx}>
      <PopoverOptions value={options}>{children}</PopoverOptions>
    </PopoverContext>
  );
}

function PopoverTarget({ children }: { children: ReactNode; refProp?: string }) {
  const ctx = useContext(PopoverContext);
  const valid = isValidElement(children);
  const childRef = valid ? (children as ReactElement<{ ref?: Ref<HTMLElement> }>).props.ref : undefined;
  const setAnchor = ctx?.setAnchor;
  // Stable unless the child's own ref identity changes: parent re-renders must not detach/attach.
  const mergedRef = useCallback(
    (el: HTMLElement | null) => {
      if (typeof childRef === "function") childRef(el);
      else if (childRef && typeof childRef === "object")
        (childRef as { current: HTMLElement | null }).current = el;
      setAnchor?.(el);
    },
    [childRef, setAnchor],
  );
  if (!ctx || !valid) return <>{children}</>;
  return cloneElement(children as ReactElement<{ ref?: Ref<HTMLElement> }>, { ref: mergedRef });
}

export type PopoverDropdownProps = {
  children?: ReactNode;
  className?: string;
  style?: CSSProperties;
  p?: SizeKey | number;
  /** Render with no frame; the content brings its own surface. */
  unstyled?: boolean;
  onClick?: React.MouseEventHandler<HTMLDivElement>;
  onMouseDown?: React.MouseEventHandler<HTMLDivElement>;
};

function PopoverDropdown({ children, className, style, p, unstyled, ...props }: PopoverDropdownProps) {
  const ctx = useContext(PopoverContext);
  const options = useContext(PopoverOptions) ?? ({ opened: false } as PopoverOwnProps);
  const {
    opened,
    onChange,
    onClose,
    closeOnClickOutside = true,
    closeOnEscape = true,
    position = "bottom",
    offset = 8,
    withArrow,
    width,
    shadow = "md",
    zIndex = "var(--z-smooth-popover, 4000)",
    radius: r,
    passThrough,
  } = options;
  const syncAnchor = ctx?.syncAnchor;
  // Mounting a dropdown is what arms the anchor state (SmoothPopover stays dormant until then).
  useLayoutEffect(() => {
    syncAnchor?.();
  }, [syncAnchor]);
  const { side, align } = toSideAlign(position);
  // State once synced; before that (first render after the ref attached) read the ref directly.
  const anchorEl = ctx?.anchor ?? ctx?.anchorRef.current ?? null;
  const targetWidth = width === "target" ? anchorEl?.offsetWidth : width;
  return (
    <BasePopover.Root
      open={opened}
      onOpenChange={(open, details) => {
        if (open) return;
        if (details.reason === "outside-press") {
          if (!closeOnClickOutside) return;
          const target = details.event?.target as Node | null;
          if (target && anchorEl?.contains(target)) return;
        }
        if (details.reason === "escape-key" && !closeOnEscape) return;
        onChange?.(false);
        onClose?.();
      }}
    >
      <BasePopover.Portal container={getPortalRoot()}>
        {/*
         * T-0926: absolute from the first render. Base UI starts the Positioner as `fixed` until
         * its first measurement lands; Floating UI then sees `window` as the offsetParent and
         * skips the root-zoom scale, so at any UI zoom other than 1 the popup lands off its
         * anchor (at 1.083 an Ingress card covered its token). Our absolute override makes the
         * first measurement use the zoomed portal root, for every popover.
         */}
        <BasePopover.Positioner
          anchor={anchorEl}
          side={side}
          align={align}
          sideOffset={offset}
          collisionPadding={8}
          style={{
            zIndex,
            position: "absolute",
            ...(passThrough ? { pointerEvents: "none" } : null),
          }}
        >
          <BasePopover.Popup
            {...props}
            initialFocus={false}
            className={cx(unstyled ? classes.popoverBare : classes.popover, className)}
            style={{
              width: targetWidth,
              padding: p !== undefined ? spacing(p) : undefined,
              boxShadow: unstyled ? undefined : `var(--ds-shadow-${shadow})`,
              borderRadius: r !== undefined ? radius(r) : undefined,
              ...(passThrough ? { pointerEvents: "none" } : null),
              ...style,
            }}
          >
            {withArrow && !unstyled ? <BasePopover.Arrow className={classes.popoverArrow} /> : null}
            {children}
          </BasePopover.Popup>
        </BasePopover.Positioner>
      </BasePopover.Portal>
    </BasePopover.Root>
  );
}

export const Popover = Object.assign(PopoverRoot, { Target: PopoverTarget, Dropdown: PopoverDropdown });

/* ── Tooltip ──────────────────────────────────────────────────────────── */

export type TooltipProps = {
  label: ReactNode;
  children: ReactNode;
  position?: FloatingPosition;
  offset?: number;
  openDelay?: number;
  closeDelay?: number;
  disabled?: boolean;
  withArrow?: boolean;
  multiline?: boolean;
  w?: number | string;
  maw?: number | string;
  zIndex?: number | string;
  className?: string;
  /** `touch` lets a tap toggle the tooltip; hover and focus always work. */
  events?: { hover?: boolean; focus?: boolean; touch?: boolean };
  withinPortal?: boolean;
  opened?: boolean;
  color?: string;
  transitionProps?: unknown;
};

/* After a tap, the browser's synthetic hover and focus changes must not close
   what the tap just opened. */
const TOUCH_IGNORED_REASONS = new Set<string>(["trigger-hover", "trigger-focus"]);

/** A short hover/focus label. The trigger is the child element. */
export function Tooltip({
  label,
  children,
  position = "top",
  offset = 6,
  openDelay = 300,
  closeDelay = 0,
  disabled,
  withArrow,
  multiline,
  w,
  maw,
  zIndex = "var(--z-tooltip, 4500)",
  className,
  events,
  opened,
}: TooltipProps) {
  const [tapOpen, setTapOpen] = useState(false);
  const pointerType = useRef("");
  const { side, align } = toSideAlign(position);
  if (disabled || label === null || label === undefined || label === "") return <>{children}</>;
  const trigger = isValidElement(children) ? (children as ReactElement) : <span>{children}</span>;
  // Touch has no hover, so a tap toggles the tooltip and an outside tap closes it.
  const tappable = Boolean(events?.touch) && opened === undefined;
  const rootProps = tappable
    ? {
        open: tapOpen,
        onOpenChange: (next: boolean, details: BaseTooltip.Root.ChangeEventDetails) => {
          const touchHoverEnd = pointerType.current === "touch" && TOUCH_IGNORED_REASONS.has(details.reason);
          if (!touchHoverEnd) setTapOpen(next);
        },
      }
    : { open: opened };
  const tapProps = tappable
    ? {
        closeOnClick: false,
        onPointerEnter: (event: PointerEvent) => {
          pointerType.current = event.pointerType;
        },
        onPointerDown: (event: PointerEvent) => {
          pointerType.current = event.pointerType;
        },
        onClick: () => {
          if (pointerType.current === "touch") setTapOpen((open) => !open);
        },
      }
    : {};
  return (
    <BaseTooltip.Root {...rootProps}>
      <BaseTooltip.Trigger render={trigger} delay={openDelay} closeDelay={closeDelay} {...tapProps} />
      <BaseTooltip.Portal container={getPortalRoot()}>
        <BaseTooltip.Positioner side={side} align={align} sideOffset={offset} collisionPadding={8} style={{ zIndex, position: "absolute" }}>
          <BaseTooltip.Popup className={cx(classes.tooltip, multiline && classes.tooltipMulti, "overlay-tooltip", className)} style={{ width: w, maxWidth: maw }}>
            {withArrow ? <BaseTooltip.Arrow className={classes.popoverArrow} /> : null}
            {label}
          </BaseTooltip.Popup>
        </BaseTooltip.Positioner>
      </BaseTooltip.Portal>
    </BaseTooltip.Root>
  );
}

/** Stable callback helper for disclosure state. */
export function useDisclosure(initial = false) {
  const [opened, setOpened] = useState(initial);
  const open = useCallback(() => setOpened(true), []);
  const close = useCallback(() => setOpened(false), []);
  const toggle = useCallback(() => setOpened((o) => !o), []);
  return [opened, { open, close, toggle, set: setOpened }] as const;
}

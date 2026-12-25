import {
  useCallback,
  useEffect,
  useLayoutEffect,
  useRef,
  useState,
  type CSSProperties,
  type ReactNode,
  type RefObject,
} from "react";
import { createPortal } from "react-dom";
import { ESCAPE_PRIORITY, getPortalRoot, useEscapeLayer } from "@/ds";
import {
  clientPointToLayoutPoint,
  clientToLayoutPx,
  layoutViewportSize,
} from "@/utils/layoutViewport";
import styles from "./ContextMenu.module.css";

/**
 * Pojedyncza pozycja menu kontekstowego. Rozszerzalne — dokładasz kolejne obiekty
 * do tablicy ``items`` bez zmiany komponentu.
 */
export type ContextMenuItem = {
  /** Etykieta pozycji. */
  label: ReactNode;
  /** Akcja po kliknięciu (menu zamyka się automatycznie po wywołaniu). */
  onSelect: () => void;
  /** Opcjonalna ikona po lewej. */
  icon?: ReactNode;
  /** Wyszarzenie i blokada kliknięcia. */
  disabled?: boolean;
  /** Ton „ostrzegawczy" (np. akcje destrukcyjne) — inny akcent. */
  danger?: boolean;
};

/** Menu position in layout px (T-0703): the menu is placed with style left/top. */
type Position = { x: number; y: number };

/** Requested menu point in layout px; a null axis centres the menu under the top bar. */
export type ContextMenuPoint = { x: number | null; y: number | null };

const MENU_MARGIN = 8;
const TOP_CLEARANCE = `calc(var(--map-viewport-top, 0px) + ${MENU_MARGIN}px)`;

/** One clamp for every menu (context and activation, T-0927): under the top bar and inside the window. */
function clampMenuStyle(
  x: number | null,
  y: number | null,
  width: number,
  height: number,
): CSSProperties {
  if (x == null || y == null) {
    return { left: "50%", transform: "translateX(-50%)", top: TOP_CLEARANCE };
  }
  if (typeof window === "undefined") return { left: x, top: y };
  const viewport = layoutViewportSize();
  const left = Math.max(MENU_MARGIN, Math.min(x, viewport.width - width - MENU_MARGIN));
  const top = Math.max(MENU_MARGIN, Math.min(y, viewport.height - height - MENU_MARGIN));
  return { left, top: `max(${TOP_CLEARANCE}, ${top}px)` };
}

/**
 * Lekkie menu kontekstowe otwierane pod kursorem (prawy przycisk myszy). Hook
 * ``useContextMenu`` daje handler ``onContextMenu`` i stan; komponent ``ContextMenu``
 * renderuje listę pozycji w porcie DS (nad całą planszą), zamyka się na klik poza,
 * Escape, scroll i zmianę rozmiaru okna. Pozycja jest dociskana do widoku, żeby menu
 * nie wyszło poza ekran.
 */
export function useContextMenu() {
  const [position, setPosition] = useState<Position | null>(null);

  const onContextMenu = useCallback((event: React.MouseEvent) => {
    event.preventDefault();
    event.stopPropagation();
    setPosition(clientPointToLayoutPoint({ x: event.clientX, y: event.clientY }));
  }, []);

  const close = useCallback(() => setPosition(null), []);

  return { position, onContextMenu, close, isOpen: position !== null };
}

/**
 * The menu surface itself: title and rows in the shared look. `ContextMenu` wraps it
 * with its overlay and close handlers; `ActivationConfirm` draws its question with it
 * at the clicked system (T-0927).
 */
export function ContextMenuPanel({
  menuRef,
  position,
  title,
  items,
  ariaLabel,
}: {
  menuRef: RefObject<HTMLDivElement | null>;
  position: ContextMenuPoint;
  title?: ReactNode;
  items: ContextMenuItem[];
  ariaLabel?: string;
}) {
  const [size, setSize] = useState<{ width: number; height: number } | null>(null);
  useLayoutEffect(() => {
    const el = menuRef.current;
    if (!el) return;
    const rect = el.getBoundingClientRect();
    // Layout px (T-0703): measured once per commit so the shared clamp fits the real menu.
    const width = clientToLayoutPx(rect.width);
    const height = clientToLayoutPx(rect.height);
    setSize((prev) =>
      prev && prev.width === width && prev.height === height ? prev : { width, height },
    );
  });
  const style = clampMenuStyle(position.x, position.y, size?.width ?? 0, size?.height ?? 0);
  return (
    <div
      ref={menuRef}
      className={styles.menu}
      style={style}
      role="menu"
      aria-label={ariaLabel}
    >
      {title && <div className={styles.title}>{title}</div>}
      {items.map((item, index) => (
        <button
          key={index}
          type="button"
          role="menuitem"
          className={styles.item}
          data-danger={item.danger || undefined}
          disabled={item.disabled}
          onClick={() => {
            if (item.disabled) return;
            item.onSelect();
          }}
        >
          {item.icon && <span className={styles.itemIcon}>{item.icon}</span>}
          <span className={styles.itemLabel}>{item.label}</span>
        </button>
      ))}
    </div>
  );
}

export function ContextMenu({
  position,
  items,
  onClose,
  title,
}: {
  position: Position | null;
  items: ContextMenuItem[];
  onClose: () => void;
  /** Opcjonalny nagłówek menu (np. nazwa komponentu). */
  title?: ReactNode;
}) {
  const menuRef = useRef<HTMLDivElement>(null);

  // Zamknięcie na Escape, scroll i resize (klik-poza obsługuje overlay niżej).
  useEffect(() => {
    if (!position) return;
    window.addEventListener("resize", onClose);
    window.addEventListener("scroll", onClose, true);
    return () => {
      window.removeEventListener("resize", onClose);
      window.removeEventListener("scroll", onClose, true);
    };
  }, [position, onClose]);
  useEscapeLayer(ESCAPE_PRIORITY.transient, () => onClose(), Boolean(position));

  const root = getPortalRoot();
  if (!position || !root) return null;

  return createPortal(
    <>
      {/* Przezroczysty overlay łapie klik/RMB poza menu → zamknięcie. */}
      <div
        className={styles.overlay}
        onPointerDown={onClose}
        onContextMenu={(e) => {
          e.preventDefault();
          onClose();
        }}
      />
      <ContextMenuPanel
        menuRef={menuRef}
        position={position}
        title={title}
        items={items.map((item) => ({
          ...item,
          onSelect: () => {
            item.onSelect();
            onClose();
          },
        }))}
      />
    </>,
    root,
  );
}

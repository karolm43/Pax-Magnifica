import { useEffect, useId, useRef, useState, type MouseEvent, type ReactNode } from "react";
import { IconChevronDown, IconChevronUp } from "@tabler/icons-react";
import { PlayerTag } from "@/shared/ui/PlayerTag";
import {
  ComponentInfoButton,
  type ComponentRef,
} from "@/domains/cards/components/ComponentInfo";
import { RulesText } from "@/domains/player/components/PlayerTab/board/RulesText";
import { ESCAPE_PRIORITY, useEscapeLayer, WindowControls, buttonClass } from "@/ds";
import styles from "./DecisionFrame.module.css";
import { DECISION_ZONE } from "@/hooks/useDecisionZone";
import { useAppStore } from "@/state/appStore";
import { focusFirstPickTarget } from "@/domains/map/components/layers/PickTargetsLayer";
import { RecentActivity } from "@/domains/game-shell/components/ActivityPanel/RecentActivity";
import { useDecisionRow } from "./decisionRows";

/**
 * Standard widths of every decision box (DecisionCenter cards, decision modals, prompt dock).
 * Mirrors ``--decision-w`` / ``--decision-w-wide`` in ``styles/themeSharedTokens.css``.
 */
export const DECISION_WIDTH = { standard: 460, wide: 560 } as const;

/**
 * Texts longer than this (~2 lines of the frame) start collapsed to 2 lines with a
 * "Show full text" toggle; the full card is also behind the ⓘ button (``infoRef``).
 */
export const LONG_TEXT = 160;

/** Notes shown up front; the rest wait behind a "N more notes" toggle (warnings always show). */
const NOTES_SHOWN = 1;

/** Czy zdarzenie klawiatury trafia w pole, które samo obsługuje Enter/Esc (formularz, przycisk). */
export function isInteractiveTarget(target: EventTarget | null): boolean {
  if (!(target instanceof HTMLElement)) return false;
  return (
    target.isContentEditable ||
    ["INPUT", "SELECT", "TEXTAREA", "BUTTON", "A"].includes(target.tagName)
  );
}

/**
 * The frame is mounted but not shown: inside a `hidden` ancestor (the collapsed Decisions
 * column, a stacked window waiting behind a newer one - T-0435). Its Enter/Esc must not answer
 * a decision the player cannot see.
 */
export function isConcealed(frame: HTMLElement | null): boolean {
  return frame !== null && frame.closest("[hidden]") !== null;
}

export type DecisionFrameProps = {
  ariaLabel: string;
  /** Plakietka rodzaju: Primary / Secondary / Action card / Technology... (może zawierać `PlayerTag`). */
  kind?: ReactNode;
  /** Ikona przed nagłówkiem (np. błyskawica „Available now”, klepsydra okna reakcji). */
  icon?: ReactNode;
  /** Wyróżniona linia pod nagłówkiem, przed tekstem (np. fraza okna „At the start of combat”). */
  subtitle?: ReactNode;
  /** Tooltip całej ramy. */
  hint?: string;
  /** Cudzy komponent (decyduje ofiara): czyj, z logo i kolorem. */
  ownerId?: string;
  /** Tytuł: nazwa albo gotowy chip komponentu (np. `Tech`). Nie powtarzaj go nad ramą. */
  title: ReactNode;
  /** ⓘ obok tytułu: pełna karta komponentu po kliknięciu (jak chip w panelu gracza). */
  infoRef?: ComponentRef;
  infoName?: string;
  required?: boolean;
  /** Ile kolejnych decyzji czeka w kolejce („+N more”). */
  queued?: number;
  /** Pełny tekst komponentu (normalny kolor, zwijany powyżej `LONG_TEXT`). */
  text?: string;
  /** Pola decyzji. */
  children?: ReactNode;
  /** Komunikaty pod polami: neutralne (`notes`) i ostrzeżenia (`warnings`). */
  notes?: string[];
  warnings?: string[];
  /** Akcja główna (Enter). Bez `onUse` stopka ma tylko Cancel/Close. */
  onUse?: () => void;
  useLabel?: string;
  canUse?: boolean;
  /** Pominięcie/anulowanie (Esc). Brak = decyzja wymagana. */
  onSkip?: () => void;
  skipLabel?: string;
  /** „Never ask”: odmowa + wyciszenie komponentu. */
  onNeverAsk?: () => void;
  /** Tooltip „Never ask” (domyślnie o zdolności; karty z ręki mówią o karcie). */
  neverAskHint?: string;
  /** Quiet buttons of the footer, before Skip and the main action. */
  actions?: ReactNode;
  /** Under the buttons of the footer, on a line of its own. */
  below?: ReactNode;
  /** The main button fills its row: another label moves no button. */
  steady?: boolean;
  /** Dodatkowy przycisk w stopce (np. Unlock), przed akcją główną. */
  secondary?: { label: string; onClick: () => void };
  busy?: boolean;
  /** Rama wewnątrz okna (AppModal): bez własnego obramowania; Esc obsługuje okno. */
  embedded?: boolean;
  /**
   * Skróty Enter/Esc. W kolumnie kilku ram (DecisionCenter) skróty ma tylko bieżąca decyzja
   * (oferta) - pozostałe karty podają `false`, żeby jeden Enter nie odpalił kilku akcji.
   */
  shortcuts?: boolean;
  /**
   * Starts collapsed to the header + one summary line; a click (or the chevron) expands the full
   * frame. In the Decisions panel every frame does, and the panel says which one is open.
   */
  collapsible?: boolean;
  /** A timed reaction in the Decisions panel: always open, it cannot be folded. */
  pinned?: boolean;
};

/**
 * Jedna rama okna decyzji gracza (`docs/archive/PLAN_OKNA_DECYZJI.md`, U1): nagłówek (plakietka rodzaju,
 * tytuł z ⓘ, Required, „+N more”), pełny tekst, pola, komunikaty i stopka
 * [Never ask] [Skip Esc] [akcja Enter]. Używają jej: oferty (`OfferDock`), użycie karty/technologii/
 * lidera/legendarnej (`ComponentUseModal`).
 */
export function DecisionFrame({
  ariaLabel,
  kind,
  icon,
  subtitle,
  hint,
  ownerId,
  title,
  infoRef,
  infoName,
  required,
  queued = 0,
  text,
  children,
  notes = [],
  warnings = [],
  onUse,
  useLabel = "Use",
  canUse = true,
  onSkip,
  skipLabel = "Skip",
  onNeverAsk,
  neverAskHint = "Skip and stop offering this ability. Undo in Reactions on the action panel.",
  actions,
  below,
  steady = false,
  secondary,
  busy = false,
  embedded = false,
  shortcuts = true,
  collapsible = false,
  pinned = false,
}: DecisionFrameProps) {
  const [showText, setShowText] = useState(false);
  const [showNotes, setShowNotes] = useState(false);
  const [ownCollapsed, setOwnCollapsed] = useState(collapsible);
  const row = useDecisionRow(!embedded, pinned);
  const collapsed = row ? !row.open : ownCollapsed;
  const setCollapsed = (next: boolean) => (row ? row.setOpen(!next) : setOwnCollapsed(next));
  // While a map pick is active the keyboard path (PickTargetsLayer) is one click away. A still
  // outline is show-only (its answer is in the window), so it has no targets to focus (T-0220).
  const mapPickActive =
    useAppStore((s) => s.mapPick !== null && s.mapPick.still !== true) && !embedded;
  const textId = useId();
  // Skróty czytają najnowszy stan bez ponownego podpinania nasłuchu.
  const latest = useRef({ onUse, canUse, onSkip, busy });
  latest.current = { onUse, canUse, onSkip, busy };
  const frameRef = useRef<HTMLElement>(null);
  useEffect(() => {
    if (!shortcuts || collapsed) return;
    const onKey = (event: KeyboardEvent) => {
      if (event.defaultPrevented || event.ctrlKey || event.metaKey || event.altKey) return;
      if (isInteractiveTarget(event.target)) return;
      if (isConcealed(frameRef.current)) return;
      const cur = latest.current;
      if (event.key === "Enter" && cur.onUse && cur.canUse && !cur.busy) {
        event.preventDefault();
        cur.onUse();
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [shortcuts, collapsed]);
  // Esc = Skip, on the LOWEST escape layer: a menu, HUD or cinematic above the offer takes
  // the key first, so closing it never declines a "may" ability (audit H5).
  useEscapeLayer(
    ESCAPE_PRIORITY.decision,
    (event) => {
      const cur = latest.current;
      if (event.ctrlKey || event.metaKey || event.altKey) return false;
      if (isInteractiveTarget(event.target) || !cur.onSkip || cur.busy) return false;
      if (isConcealed(frameRef.current)) return false;
      // A modal dialog open above the offer owns Esc.
      if (document.querySelector('[role="dialog"][aria-modal="true"], dialog[open]')) return false;
      cur.onSkip();
    },
    shortcuts && !collapsed && !embedded,
  );

  const long = (text?.length ?? 0) > LONG_TEXT;
  // A collapsed row's frame has no Enter/Esc (its buttons are not even shown).
  const keys = shortcuts && !embedded && !collapsed;
  const hasActions = Boolean(onNeverAsk || onSkip || secondary || onUse || actions);
  // A form the player opened (embedded) is closed, not declined, so it is neither.
  const optional = !required && !embedded && Boolean(onSkip);
  const shownNotes = showNotes ? notes : notes.slice(0, NOTES_SHOWN);
  const hiddenNotes = notes.length - NOTES_SHOWN;
  const titleText = typeof title === "string" ? title : ariaLabel;
  // Collapsed row: a click anywhere outside its own controls expands it (mouse convenience;
  // the chevron button is the accessible control).
  const expandOnClick = (event: MouseEvent<HTMLElement>) => {
    if (!collapsed) return;
    if ((event.target as HTMLElement).closest("button, a, input, select, textarea, [data-no-expand]")) return;
    setCollapsed(false);
  };
  if (collapsed) {
    const summary = typeof subtitle === "string" && subtitle ? subtitle : text;
    return (
      <section
        className={styles.frame}
        data-row={row ? (row.awaited ? "awaited" : "") : undefined}
        data-collapsed
        title={hint}
        {...DECISION_ZONE}
        role="group"
        aria-label={ariaLabel}
        onClick={expandOnClick}
      >
        <FrameHead
          icon={icon}
          kind={kind}
          ownerId={ownerId}
          title={title}
          infoRef={infoRef}
          infoName={infoName}
          required={required}
          optional={optional}
          queued={queued}
          toggle={
            <button
              type="button"
              className={styles.toggle}
              aria-expanded={false}
              aria-label={`Show details: ${titleText}`}
              title="Show details"
              onClick={() => setCollapsed(false)}
            >
              <IconChevronDown size={14} aria-hidden="true" />
            </button>
          }
        />
        {summary && !row && <p className={styles.summary}>{summary}</p>}
        {warnings.map((warning) => (
          <p key={warning} className={styles.warn}>
            {warning}
          </p>
        ))}
      </section>
    );
  }
  return (
    <section
      className={styles.frame}
      data-row={row ? (row.awaited ? "awaited" : "") : undefined}
      data-embedded={embedded || undefined}
      title={hint}
      // Strefa decyzji (U3): dymki mapy, dok ręki i baner reakcji jej nie zasłaniają.
      {...DECISION_ZONE}
      ref={frameRef}
      role="group"
      aria-label={ariaLabel}
    >
      <FrameHead
        icon={icon}
        kind={kind}
        ownerId={ownerId}
        title={title}
        infoRef={infoRef}
        infoName={infoName}
        required={required}
        optional={optional}
        queued={queued}
        windowControls={embedded}
        toggle={
          (row ? !pinned : collapsible) ? (
            <button
              type="button"
              className={styles.toggle}
              aria-expanded
              aria-label={`Hide details: ${titleText}`}
              title="Hide details"
              onClick={() => setCollapsed(true)}
            >
              <IconChevronUp size={14} aria-hidden="true" />
            </button>
          ) : undefined
        }
      />

      {subtitle && <p className={styles.subtitle}>{subtitle}</p>}

      {text && (
        <div className={styles.textBlock}>
          <div id={textId} className={styles.textBox} data-open={showText || !long || undefined}>
            <RulesText text={text} className={styles.text} />
          </div>
          {long && (
            <button
              type="button"
              className={styles.more}
              aria-expanded={showText}
              aria-controls={textId}
              onClick={() => setShowText((open) => !open)}
            >
              {showText ? "Show less" : "Show full text"}
              {showText ? (
                <IconChevronUp size={12} aria-hidden="true" />
              ) : (
                <IconChevronDown size={12} aria-hidden="true" />
              )}
            </button>
          )}
        </div>
      )}

      {children}
      {shownNotes.map((note) => (
        <p key={note} className={styles.note}>
          {note}
        </p>
      ))}
      {hiddenNotes > 0 && (
        <button
          type="button"
          className={styles.more}
          aria-expanded={showNotes}
          onClick={() => setShowNotes((open) => !open)}
        >
          {showNotes
            ? "Fewer notes"
            : `${hiddenNotes} more note${hiddenNotes === 1 ? "" : "s"}`}
          {showNotes ? (
            <IconChevronUp size={12} aria-hidden="true" />
          ) : (
            <IconChevronDown size={12} aria-hidden="true" />
          )}
        </button>
      )}
      {warnings.map((warning) => (
        <p key={warning} className={styles.warn}>
          {warning}
        </p>
      ))}

      <RecentActivity />

      {hasActions && (
        <footer className={styles.actions} data-steady={steady || undefined}>
          {mapPickActive && (
            <button
              type="button"
              className={buttonClass("subtle", "sm")}
              onClick={() => focusFirstPickTarget()}
              title="Keyboard: jump to the first map target, then use the arrow keys and Enter"
            >
              Focus map targets
            </button>
          )}
          {actions}
          {onNeverAsk && (
            <button
              type="button"
              className={styles.never}
              disabled={busy}
              onClick={onNeverAsk}
              title={neverAskHint}
            >
              Never ask
            </button>
          )}
          {onSkip && (
            <button type="button" className={buttonClass("subtle", "sm")} disabled={busy} onClick={onSkip}>
              {skipLabel} {keys && <kbd>Esc</kbd>}
            </button>
          )}
          {secondary && (
            <button type="button" className={buttonClass("subtle", "sm")} disabled={busy} onClick={secondary.onClick}>
              {secondary.label}
            </button>
          )}
          {onUse && (
            <button type="button" className={buttonClass(row?.awaited === false ? "default" : "primary", "sm", styles.useWide)} disabled={!canUse || busy} onClick={onUse}>
              <span className={styles.useLabel}>{useLabel}</span> {shortcuts && <kbd>Enter</kbd>}
            </button>
          )}
          {below}
        </footer>
      )}
    </section>
  );
}

/** Header row: icon, kind chip (+ owner), title with ⓘ, Required / "+N more", optional toggle. */
function FrameHead({
  icon,
  kind,
  ownerId,
  title,
  infoRef,
  infoName,
  required,
  optional,
  queued,
  toggle,
  windowControls = false,
}: Pick<
  DecisionFrameProps,
  "icon" | "kind" | "ownerId" | "title" | "infoRef" | "infoName" | "required"
> & { optional: boolean; queued: number; toggle?: ReactNode; windowControls?: boolean }) {
  return (
    <header className={styles.head}>
      {icon && <span className={styles.icon}>{icon}</span>}
      <span className={styles.titleBox}>
        {(kind || ownerId) && (
          <small className={styles.kind}>
            {kind}
            {ownerId && (
              <>
                {kind ? " · " : ""}
                <PlayerTag playerId={ownerId} size={13} />
              </>
            )}
          </small>
        )}
        <span className={styles.titleRow} data-no-drag>
          {typeof title === "string" ? <b className={styles.title}>{title}</b> : title}
          {infoRef && (
            <ComponentInfoButton componentRef={infoRef} name={infoName ?? (typeof title === "string" ? title : (typeof kind === "string" ? kind : "component"))} />
          )}
        </span>
      </span>
      {/* Every window says at the same spot whether it must be answered. */}
      {(required || optional) && (
        <span className={styles.tag} data-tone={required ? "required" : "optional"}>{required ? "Required" : "Optional"}</span>
      )}
      {queued > 0 && <span className={styles.tag}>+{queued} more</span>}
      {toggle}
      {/* Embedded in an untitled window: its minimize / close sit in this header row. */}
      {windowControls && <WindowControls />}
    </header>
  );
}

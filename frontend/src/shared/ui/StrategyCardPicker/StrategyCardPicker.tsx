/*
 * ONE strategy-card picker, rendered in two layouts:
 *
 * - ``layout="fan"``   — the floating "cards on the table" over the map
 *   (``StrategyCardTable``): full card art in an arc, hover tooltips, pick order
 *   in the banner, all-cards-picked banner.
 * - ``layout="panel"`` — the compact list inside the player tab
 *   (``GameStatePanel`` full variant): picking banner, same cards, Speaker
 *   override chips.
 *
 * Both layouts share the same state (``useStrategyPicker``), the same card
 * buttons and therefore the same behaviour: Checks & Balances recipient pick,
 * request serialisation, owner badges and tooltips. Only the chrome differs —
 * new picker rules belong in ``useStrategyPicker`` / this file, never in a call
 * site. Picking is select-then-confirm (T-0427): one click selects, the
 * "Take <card>" button (or a double-click) takes it, Esc clears.
 */
import {
  useEffect,
  useRef,
  useState,
  type CSSProperties,
  type Dispatch,
  type PointerEvent as ReactPointerEvent,
  type ReactElement,
  type ReactNode,
  type SetStateAction,
} from "react";
import cx from "clsx";
import { IconCrown } from "@tabler/icons-react";
import type { StrategyCardState } from "@/api/useBoardEditor";
import type { PlayerData } from "@/entities/data/types";
import { SC_NAMES } from "@/entities/data/strategyCardColors";
import {
  getStrategyCardById,
  getStrategyCardByInitiative,
} from "@/entities/lookup/strategyCards";
import { getPlayerFactionDisplayName } from "@/entities/game/playerUtils";
import { resolvePrimaryRgb } from "@/entities/lookup/colors";
import { CircularFactionIcon } from "@/shared/ui/CircularFactionIcon";
import { SmoothPopover } from "@/shared/ui/SmoothPopover";
import {
  DetailsCard,
  type DetailsCardColor,
} from "@/shared/ui/DetailsCard";
import { SC_TONE } from "@/shared/ui/scTone";
import { ESCAPE_PRIORITY, Stack, buttonClass, useEscapeLayer } from "@/ds";
import { useStrategyPicker, type StrategyPicker } from "./useStrategyPicker";
import styles from "./StrategyCardPicker.module.css";

/*
 * Initiative -> card colour HEX for the hover glow. The card definition's
 * ``colourHexCode`` wins; this map is the manual override/fallback.
 */
const SC_HUE: Record<number, string> = {
  1: "#ec1c24", // Leadership
  2: "#f69421", // Diplomacy
  3: "#fff200", // Politics
  4: "#39b54a", // Construction
  5: "#00a99d", // Trade
  6: "#008ed4", // Warfare
  7: "#15489f", // Technology
  8: "#752b90", // Imperial
};

/* Initiative -> ``DetailsCard`` (tooltip) colour variant. */
const SC_DETAILS_COLOR: Record<number, DetailsCardColor> = {
  1: "red",
  2: "orange",
  3: "yellow",
  4: "green",
  5: "teal",
  6: "cyan",
  7: "blue",
  8: "violet",
};

type Layout = "fan" | "panel";

export type StrategyCardPickerProps = {
  layout: Layout;
  /** Fan layout only: keep the banner, hide the cards (minimised table). */
  collapsed?: boolean;
  /** Fan layout only: chrome drawn inside the banner (e.g. collapse button). */
  bannerSlot?: ReactNode;
  /** Fan layout only: drag handle for the floating table. */
  onBannerPointerDown?: (event: ReactPointerEvent<HTMLDivElement>) => void;
};

/** Faction mark of the card owner — mirrors ``FactionMark`` used across the HUD. */
function FactionMark({
  player,
  size,
}: {
  player: PlayerData | undefined;
  size: number;
}): ReactElement {
  if (!player?.faction) return <span style={{ width: size, height: size }} />;
  return (
    <CircularFactionIcon
      faction={player.faction}
      size={size}
      factionImageOverride={player.factionImage}
      factionImageTypeOverride={player.factionImageType}
    />
  );
}

/** Player colour as a ``"r g b"`` triplet for ``rgb(var(--pc) / a)``. */
function playerRgb(player: PlayerData | undefined): string {
  const rgb = player?.color ? resolvePrimaryRgb(player.color) : undefined;
  return rgb ? `${rgb.red} ${rgb.green} ${rgb.blue}` : "148 163 184";
}

function pickerStyle(vars: Record<string, string>): CSSProperties {
  return vars as CSSProperties;
}

/** Sign of the arc: which way a card leans in the fan. */
function fanGeometry(index: number, count: number, layout: Layout) {
  if (layout === "panel") return { rot: 0, lift: 0, scale: 1 };
  const offset = index - (count - 1) / 2;
  return {
    rot: offset * 2.5,
    // Squared drop keeps the arc convex upwards: the middle sits highest.
    lift: Math.abs(offset) * Math.abs(offset) * 8,
    // Edge cards read smaller through the rotation — nudge them back up.
    scale: 1 + Math.abs(offset) * 0.024,
  };
}

export function StrategyCardPicker({
  layout,
  collapsed = false,
  bannerSlot,
  onBannerPointerDown,
}: StrategyCardPickerProps): ReactElement | null {
  const picker = useStrategyPicker();
  const isFan = layout === "fan";

  /*
   * The fan plays an entrance once: the banner fades in, cards mount after it
   * and cascade in, then the animation attributes drop so later re-renders
   * (hover / busy) never replay them. The panel mounts its cards immediately.
   */
  const [intro, setIntro] = useState(isFan);
  const [showCards, setShowCards] = useState(!isFan);
  useEffect(() => {
    if (!isFan) return;
    const tCards = window.setTimeout(() => setShowCards(true), 480);
    const tDone = window.setTimeout(() => setIntro(false), 1700);
    return () => {
      window.clearTimeout(tCards);
      window.clearTimeout(tDone);
    };
  }, [isFan]);

  // One open tooltip at a time (keyed by initiative).
  const [hovered, setHovered] = useState<number | null>(null);

  // Select-then-confirm (T-0427): a single click only selects; the confirm
  // button (or a double-click) is what actually picks the card, so a misclick
  // never locks in the wrong card.
  const [selected, setSelected] = useState<number | null>(null);

  // Esc clears the selection, on the lowest escape layer (a menu/HUD above
  // takes the key first) — same pattern as DecisionFrame.
  useEscapeLayer(
    ESCAPE_PRIORITY.decision,
    () => {
      setSelected(null);
    },
    selected !== null,
  );

  // The selection belongs to one pick turn: drop it when the picker changes
  // (no longer this player's pick), or when the selected card is gone / taken.
  const prevPickerIdRef = useRef(picker.pickerId);
  useEffect(() => {
    if (prevPickerIdRef.current !== picker.pickerId) {
      prevPickerIdRef.current = picker.pickerId;
      setSelected(null);
      return;
    }
    if (selected === null) return;
    const card = picker.cards.find((c) => c.initiative === selected);
    if (!picker.mayPick || !card || card.picked_by != null) {
      setSelected(null);
    }
  }, [selected, picker.cards, picker.mayPick, picker.pickerId]);

  const confirmPick = (initiative: number) => {
    picker.pick(initiative);
    setSelected(null);
  };

  if (picker.cards.length === 0) return null;

  const cardsVisible = isFan ? showCards : true;

  return (
    <div
      className={styles.root}
      data-layout={layout}
      style={isFan ? pickerStyle({ "--fan-count": String(picker.cards.length) }) : undefined}
      data-intro={(isFan && intro) || undefined}
      data-collapsed={(collapsed && isFan) || undefined}
    >
      {isFan ? (
        <div
          className={styles.header}
          onPointerDown={onBannerPointerDown}
          title={onBannerPointerDown ? "Drag to move" : undefined}
        >
          {bannerSlot}
          <h2 className={styles.heading}>Strategy Phase</h2>
          <FanBannerMeta picker={picker} />
          <PickOrder picker={picker} />
        </div>
      ) : (
        <PickingBanner picker={picker} />
      )}

      {!collapsed && picker.needsRecipient && picker.mayPick && (
        <RecipientRow picker={picker} />
      )}

      {!collapsed && cardsVisible && (
        <div
          className={styles.cards}
          data-layout={layout}
          role="list"
          aria-label="Strategy cards"
        >
          {picker.cards.map((card, index, all) => (
            // The <li> owns the list semantics; the card inside keeps its real
            // button role so aria-pressed/aria-disabled are announced (they are
            // not valid on a listitem).
            <li key={card.initiative} className={styles.cardItem}>
              <StrategyCardButton
                card={card}
                index={index}
                count={all.length}
                layout={layout}
                picker={picker}
                hovered={hovered}
                setHovered={setHovered}
                selected={selected === card.initiative}
                onSelect={() => setSelected(card.initiative)}
                onPickNow={() => confirmPick(card.initiative)}
              />
            </li>
          ))}
        </div>
      )}

      {!collapsed && isFan && cardsVisible && picker.mayPick && selected === null && (
        <p className={styles.pickHint}>Select a card, then confirm your choice.</p>
      )}
      {!collapsed && (
        <ConfirmRow
          picker={picker}
          selected={selected}
          onConfirm={confirmPick}
        />
      )}

      {!collapsed && isFan && !showCards && (
        <div className={styles.cardsPlaceholder} aria-hidden="true" />
      )}

      {!isFan && <SpeakerRow picker={picker} />}
    </div>
  );
}

/** Banner row: all cards picked (the Action Phase begins itself, T-0276) / God-Mode skip. */
function FanBannerMeta({ picker }: { picker: StrategyPicker }) {
  if (!picker.allPicked && !picker.godMode) return null;
  return (
    <div className={styles.meta}>
      {picker.allPicked && (
        <span className={styles.metaItem}>
          <IconCrown size={15} className={styles.speakerCrown} aria-hidden="true" />
          <span className={styles.metaLabel}>
            All cards picked — the Action Phase begins
          </span>
        </span>
      )}
      {picker.godMode && !picker.allPicked && (
        <button
          type="button"
          className={buttonClass("subtle", "xs", styles.skipBtn)}
          data-sound="none"
          disabled={picker.busy}
          onClick={picker.skip}
          title="God Mode: auto-pick the remaining cards and skip to the action phase"
        >
          Skip phase
        </button>
      )}
    </div>
  );
}

/** Speaker-order chips: who is picking now, who already holds which card, Speaker. */
function PickOrder({ picker }: { picker: StrategyPicker }) {
  if (picker.pickOrder.length === 0) return null;
  return (
    <ol className={styles.pickOrder} aria-label="Pick order">
      {picker.pickOrder.map((player) => {
        const mine = picker.cards.filter(
          (c) => c.picked_by === player.discordId,
        );
        const now =
          picker.pickerPlayer !== undefined &&
          player.color === picker.pickerPlayer.color;
        const speaker = picker.isSpeaker(player);
        const name = getPlayerFactionDisplayName(player);
        const names = mine
          .map((c) => c.name || SC_NAMES[c.initiative])
          .join(", ");
        return (
          <li
            key={player.discordId}
            className={styles.pickSeat}
            data-now={now || undefined}
            data-done={mine.length > 0 || undefined}
            style={pickerStyle({ "--pc": playerRgb(player) })}
            title={`${name}${speaker ? " (Speaker)" : ""}${names ? ` - ${names}` : now ? " - picking now" : ""}`}
          >
            <FactionMark player={player} size={24} />
            <span className={styles.pickSeatName}>{name}</span>
            {speaker && (
              <span className={styles.speakerTag}>
                <IconCrown size={13} className={styles.speakerCrown} aria-hidden="true" />
                Speaker
              </span>
            )}
            {mine.map((c) => (
              <b
                key={c.initiative}
                className={styles.pickSeatCard}
                style={pickerStyle({ "--scc": SC_TONE[c.initiative] })}
              >
                {c.initiative} {c.name || SC_NAMES[c.initiative]}
              </b>
            ))}
            {mine.length === 0 && now && (
              <small className={styles.pickSeatNow}>picking…</small>
            )}
          </li>
        );
      })}
    </ol>
  );
}

/** Panel layout: whose turn it is to pick (or the end-of-selection note). */
function PickingBanner({ picker }: { picker: StrategyPicker }) {
  if (picker.pickerPlayer) {
    return (
      <div
        className={styles.pickerNow}
        style={pickerStyle({ "--pc": playerRgb(picker.pickerPlayer) })}
      >
        <FactionMark player={picker.pickerPlayer} size={22} />
        <span className={styles.pickerText}>
          <small className={styles.pickerLabel}>Picking a card</small>
          <b className={styles.pickerName}>
            {getPlayerFactionDisplayName(picker.pickerPlayer)}
          </b>
        </span>
      </div>
    );
  }
  return (
    <span className={styles.pickerStatus}>
      {picker.allPicked
        ? "Everyone has picked — move on to the Action Phase"
        : "Strategy Card selection"}
    </span>
  );
}

/**
 * Checks and Balances (RULES.md 51.6): the chosen card goes to another player.
 * Shown by BOTH layouts — the fan table and the player tab behave the same.
 */
function RecipientRow({ picker }: { picker: StrategyPicker }) {
  return (
    <div
      className={styles.recipients}
      role="group"
      aria-label="Checks and Balances: give the chosen card to"
    >
      <span className={styles.recipientsLabel}>
        Checks and Balances — give the chosen card to:
      </span>
      <button
        type="button"
        className={styles.recipientBtn}
        aria-pressed={picker.recipient === null}
        onClick={() => picker.setRecipient(null)}
      >
        Keep it (yourself)
      </button>
      {picker.recipients.map((player) => (
        <button
          key={player.discordId}
          type="button"
          className={styles.recipientBtn}
          aria-pressed={picker.recipient === player.discordId}
          onClick={() => picker.setRecipient(player.discordId)}
        >
          <FactionMark player={player} size={18} />
          {getPlayerFactionDisplayName(player)}
        </button>
      ))}
    </div>
  );
}

/**
 * Confirm step of select-then-confirm (T-0427): shown only while a free card
 * is selected on this player's pick. The card's own text stays available via
 * its hover/focus tooltip; this row is the one deliberate "take it" action.
 */
function ConfirmRow({
  picker,
  selected,
  onConfirm,
}: {
  picker: StrategyPicker;
  selected: number | null;
  onConfirm: (initiative: number) => void;
}): ReactElement | null {
  if (selected === null || !picker.mayPick) return null;
  const card = picker.cards.find((c) => c.initiative === selected);
  if (!card || card.picked_by != null) return null;
  const name = card.name || SC_NAMES[card.initiative] || "—";
  return (
    <Stack
      role="group"
      aria-label="Confirm strategy card pick"
      align="center"
      justify="center"
      gap="sm"
    >
      <button
        type="button"
        className={buttonClass("primary", "md")}
        disabled={picker.busy}
        onClick={() => onConfirm(selected)}
      >
        Take {name}
      </button>
    </Stack>
  );
}

/** Speaker override chips (panel layout): who starts the pick, labelled by name. */
function SpeakerRow({ picker }: { picker: StrategyPicker }) {
  if (picker.pickOrder.length === 0) return null;
  return (
    <div
      className={styles.speakerRow}
      role="group"
      aria-label="Speaker — starts the strategy card pick"
    >
      <span className={styles.speakerRowLabel}>Speaker</span>
      <div className={styles.speakerChips}>
        {picker.pickOrder.map((player) => {
          const current = picker.isSpeaker(player);
          const name = getPlayerFactionDisplayName(player);
          return (
            <button
              key={player.discordId}
              type="button"
              className={styles.speakerBtn}
              aria-pressed={current}
              aria-label={`Set the Speaker: ${name}${current ? " (current Speaker)" : ""}`}
              title={`Set Speaker: ${name}`}
              disabled={picker.busy}
              onClick={() => picker.setSpeaker(player.discordId)}
            >
              <FactionMark player={player} size={16} />
              <span className={styles.speakerName}>{name}</span>
              {current && (
                <IconCrown
                  size={12}
                  className={styles.speakerCrown}
                  aria-hidden="true"
                />
              )}
            </button>
          );
        })}
      </div>
    </div>
  );
}

/** A single strategy card, identical in both layouts (only geometry differs). */
function StrategyCardButton({
  card,
  index,
  count,
  layout,
  picker,
  hovered,
  setHovered,
  selected,
  onSelect,
  onPickNow,
}: {
  card: StrategyCardState;
  index: number;
  count: number;
  layout: Layout;
  picker: StrategyPicker;
  hovered: number | null;
  setHovered: Dispatch<SetStateAction<number | null>>;
  selected: boolean;
  onSelect: () => void;
  onPickNow: () => void;
}): ReactElement {
  // A card whose art fails to load falls back to its text plate (R8.8).
  const [imageFailed, setImageFailed] = useState(false);

  const def =
    getStrategyCardById(card.id) ?? getStrategyCardByInitiative(card.initiative);
  const imageURL = def?.imageURL;
  const showImage = Boolean(imageURL) && !imageFailed;
  const name = card.name || SC_NAMES[card.initiative] || "—";

  const owner = card.picked_by
    ? picker.players.find((p) => p.discordId === card.picked_by)
    : undefined;
  const isPicked = card.picked_by != null;
  // Free card AND somebody is up to pick (R8.6). The click guard below is the
  // actual lock — the button keeps hover/focus so the tooltip still works.
  const canPick = !isPicked && picker.mayPick;

  const { rot, lift, scale } = fanGeometry(index, count, layout);
  const tooltipOpen = hovered === card.initiative;
  const detailsColor =
    SC_DETAILS_COLOR[card.initiative] ?? ("none" as DetailsCardColor);
  const primaryText = (def?.primaryTexts ?? []).join("\n\n");
  const secondaryText = (def?.secondaryTexts ?? []).join("\n\n");

  return (
    <SmoothPopover
      /*
       * Mounted armed on purpose: the details open on hover and the same press
       * clicks the card, so the wrapper must not appear (and remount the card
       * button) between the pointer going down and up — that drops the click and
       * the card would need a second one. T-0068.
       */
      armed
      opened={tooltipOpen}
      position="top"
      onChange={(next) => {
        if (!next && hovered === card.initiative) setHovered(null);
      }}
    >
      <SmoothPopover.Target>
        <button
          type="button"
          className={cx(styles.card, canPick && styles.pickable)}
          data-picked={isPicked || undefined}
          data-selected={selected || undefined}
          aria-pressed={canPick ? selected : undefined}
          aria-disabled={!canPick || undefined}
          data-disabled={!canPick || undefined}
          style={pickerStyle({
            "--scc": SC_TONE[card.initiative],
            "--sc-hue": def?.colourHexCode ?? SC_HUE[card.initiative],
            "--rot": `${rot}deg`,
            "--lift": `${lift}px`,
            "--scale": `${scale}`,
            "--i": `${index}`,
            "--owner-rgb": playerRgb(owner),
            // Selected (T-0427): a stronger glow than hover, driven through the
            // same CSS variables the card stylesheet already consumes.
            ...(selected
              ? {
                  "--glow-blur": "24px",
                  "--glow-strength": "100%",
                  "--hover-scale": "1.08",
                }
              : {}),
          })}
          onMouseEnter={() => setHovered(card.initiative)}
          onMouseLeave={() =>
            setHovered((h) => (h === card.initiative ? null : h))
          }
          onFocus={() => setHovered(card.initiative)}
          onBlur={() => setHovered((h) => (h === card.initiative ? null : h))}
          onClick={() => {
            if (!canPick) return;
            onSelect();
          }}
          onDoubleClick={() => {
            if (!canPick) return;
            onPickNow();
          }}
          title={
            canPick
              ? `Select ${name} — confirm with “Take ${name}”, or double-click to take it`
              : undefined
          }
        >
          {showImage ? (
            <img
              className={styles.cardImage}
              src={imageURL}
              alt={name}
              loading="lazy"
              onError={() => setImageFailed(true)}
            />
          ) : (
            <div className={styles.cardFallback}>
              <span className={styles.disc}>{card.initiative}</span>
              <span className={styles.name}>{name}</span>
            </div>
          )}

          {card.trade_goods > 0 && (
            <span
              className={styles.tg}
              title={`${card.trade_goods} Trade Goods on the card`}
            >
              <img className={styles.tgIcon} src="/tg.png" alt="" />
              <b className={styles.tgCount}>{card.trade_goods}</b>
            </span>
          )}

          {isPicked && (
            <span className={styles.ownerTag}>
              <FactionMark player={owner} size={20} />
              <span className={styles.ownerTagName}>
                {owner
                  ? getPlayerFactionDisplayName(owner)
                  : (card.picked_by ?? "")}
              </span>
            </span>
          )}
        </button>
      </SmoothPopover.Target>

      <SmoothPopover.Dropdown p={0}>
        <DetailsCard width={340} color={detailsColor}>
          <Stack gap="md">
            <DetailsCard.Title
              title={`${def?.initiative ?? card.initiative} ${def?.name ?? name}`}
              subtitle={`Strategy card · Initiative ${def?.initiative ?? card.initiative}`}
            />
            {primaryText && (
              <DetailsCard.Section title="Primary" content={primaryText} />
            )}
            {secondaryText && (
              <DetailsCard.Section title="Secondary" content={secondaryText} />
            )}
          </Stack>
        </DetailsCard>
      </SmoothPopover.Dropdown>
    </SmoothPopover>
  );
}

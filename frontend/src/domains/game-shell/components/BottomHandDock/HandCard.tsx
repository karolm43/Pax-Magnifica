import { useState, type CSSProperties } from "react";
import {
  IconCards,
  IconClock,
  IconCpu,
  IconDiamond,
  IconHourglassHigh,
  IconLock,
  IconPlanet,
  IconPlayerPlayFilled,
  IconTarget,
  IconTicket,
  IconTrash,
} from "@tabler/icons-react";
import { useFactionColors } from "@/hooks/useFactionColors";
import { SmoothPopover } from "@/shared/ui/SmoothPopover";
import { assetUrl } from "@/shared/assets/resolveAsset";
import { getActionCard } from "@/entities/lookup/actionCards";
import { getSecretObjectiveData } from "@/entities/lookup/secretObjectives";
import { getPublicObjective } from "@/entities/lookup/publicObjectives";
import { useGameData } from "@/state/useGameContext";
import { getPromissoryNoteData } from "@/entities/lookup/promissoryNotes";
import { getRelicData } from "@/entities/lookup/relics";
import type { VariantCategory } from "@/entities/lookup/variantData";
import { PaxCardMark } from "@/shared/ui/PaxCardMark";
import { CardLore } from "@/shared/ui/DetailsCard/CardLore";
import { DetailsCard } from "@/shared/ui/DetailsCard";
import { getExploration } from "@/entities/lookup/explorations";
import { RelicCard } from "@/domains/player/components/Relic/RelicCard";
import { ActionCardDetailsCard } from "@/domains/cards/components/ActionCardDetailsCard";
import { SecretObjectiveCard } from "@/domains/cards/components/SecretObjectiveCard";
import { ObjectiveDetailsCard } from "@/domains/cards/components/ObjectiveDetailsCard/ObjectiveDetailsCard";
import { PromissoryNoteCard } from "@/domains/cards/components/PromissoryNoteCard";
import { getOwnerRgb } from "@/domains/player/components/PromissoryNote";
import { PLANET_DRAG_TYPE } from "@/state/paymentBridge";
import { timingWord, type TimingWord } from "./cardTiming";
import styles from "./BottomHandDock.module.css";

/*
 * Kafelek karty z ręki (rewers + nazwa + znacznik, klik = pełna karta). JEDEN komponent dla
 * paska ręki na mapie (``BottomHandDock``: przeciąganie = zagranie) i zakładki Player
 * (``PlayerTab``: tylko podgląd - bez ``onDragChange`` karty nie da się podnieść).
 */

export type HandTab =
  | "planets"
  | "actions"
  | "secrets"
  | "notes"
  | "relics"
  | "techs";

/**
 * Tabs with HandCard tiles in the fan (planets live in their own list, technologies have
 * their own tile view).
 */
export type CardTab = Exclude<HandTab, "planets" | "techs">;

/**
 * Kind of a tile in the fan: a hand category or a revealed public objective (stage I / II),
 * shown beside the secret objectives in the "Objectives" tab.
 */
export type TileKind = CardTab | "public1" | "public2";

/** Minimalny kształt decyzji silnika o zagrywalności (karta akcji albo relikt). */
export type PlayInfo = { playable: boolean; reason: string | null };

export const TABS: {
  key: HandTab;
  label: string;
  tone: string;
  icon: typeof IconCards;
}[] = [
  { key: "planets", label: "Planets", tone: "74, 222, 128", icon: IconPlanet },
  { key: "actions", label: "Action cards", tone: "239, 68, 68", icon: IconCards },
  { key: "secrets", label: "Objectives", tone: "239, 68, 68", icon: IconTarget },
  { key: "notes", label: "Promissory notes", tone: "6, 182, 212", icon: IconTicket },
  { key: "relics", label: "Relics", tone: "234, 179, 8", icon: IconDiamond },
  { key: "techs", label: "Technologies", tone: "110, 168, 255", icon: IconCpu },
];

export const BACKS: Record<TileKind, string> = {
  actions: assetUrl("/player_area/cardback_action.jpg"),
  secrets: assetUrl("/player_area/cardback_secret.jpg"),
  notes: assetUrl("/player_area/pa_cardbacks_pn.png"),
  relics: assetUrl("/player_area/cardback_relic.jpg"),
  public1: assetUrl("/player_area/cardback_public1.png"),
  public2: assetUrl("/player_area/cardback_public2.png"),
};

/** Variant-data category of each tile kind, for the PAX corner mark (T-0081). */
const PAX_CATEGORY: Record<TileKind, VariantCategory> = {
  actions: "action_cards",
  secrets: "secret_objectives",
  notes: "promissory_notes",
  relics: "relics",
  public1: "public_objectives",
  public2: "public_objectives",
};

/** Tile tone of a public objective (stage I orange, stage II blue). */
const PUBLIC_TONE: Record<"public1" | "public2", string> = {
  public1: "249, 115, 22",
  public2: "59, 130, 246",
};

/** Karty, które można przeciągnąć na strefę zagrania (karta akcji albo relikt z ACTION). */
export const PLAYABLE_TABS: ReadonlySet<TileKind> = new Set<TileKind>(["actions", "relics", "notes"]);

/** Typ przeciąganego elementu w `dataTransfer` (strefa zagrania rozróżnia kartę i relikt). */
export const DRAG_TYPE: Partial<Record<HandTab | TileKind, string>> = {
  planets: PLANET_DRAG_TYPE,
  actions: "text/x-actioncard",
  relics: "text/x-relic",
  notes: "text/x-promissory",
};

/** Typ przeciąganej karty frontier (Enigmatic Device) w `dataTransfer`. */
export const FRONTIER_DRAG_TYPE = "text/x-frontier";

/** Nazwa/etykieta karty wg kategorii (z wbudowanych danych AsyncTI4). */
export function useCardLabel(
  tab: TileKind,
  id: string,
  /** Tylko relikty: znacznik z decyzji silnika (rodzaj + wyczerpanie). */
  relicTag?: string,
  /** Karta frontier (Enigmatic Device) leżąca w zakładce Action cards. */
  frontier?: boolean,
): { name: string; tag?: string; ownerRgb?: string; timing: TimingWord | null } {
  const factionColorMap = useFactionColors();
  if (tab === "actions" && frontier) {
    return { name: getExploration(id)?.name ?? id, tag: "Frontier · Action", timing: null };
  }
  if (tab === "actions") {
    const card = getActionCard(id);
    return {
      name: card?.name ?? id,
      tag: card?.window,
      timing: card ? timingWord(card.window) : null,
    };
  }
  if (tab === "relics") {
    return { name: getRelicData(id)?.name ?? id, tag: relicTag, timing: null };
  }
  if (tab === "public1" || tab === "public2") {
    const objective = getPublicObjective(id);
    return {
      name: objective?.name ?? id,
      tag: objective ? `${objective.points} VP` : undefined,
      timing: null,
    };
  }
  if (tab === "secrets") {
    const secret = getSecretObjectiveData(id);
    return {
      name: secret?.name ?? id,
      tag: secret ? `${secret.points} VP` : undefined,
      timing: null,
    };
  }
  const note = getPromissoryNoteData(id, factionColorMap);
  return {
    name: note?.displayName || id,
    tag: note?.faction,
    // Nota w kolorze gracza, do którego należy (także gdy leży w cudzej ręce).
    ownerRgb: note
      ? getOwnerRgb(note.faction, note.color, factionColorMap)
      : undefined,
    timing: null,
  };
}

/** Pełna karta (treść + grafika) do odsłonięcia w popoverze po kliknięciu. */
export function CardDetails({
  tab,
  id,
  frontier,
}: {
  tab: TileKind;
  id: string;
  frontier?: boolean;
}) {
  if (tab === "public1" || tab === "public2") return <PublicObjectiveDetails id={id} stage={tab} />;
  if (tab === "actions" && frontier) {
    const card = getExploration(id);
    return (
      <DetailsCard width={300} color="teal">
        <DetailsCard.Title
          title={
            <>
              {card?.name ?? id} <PaxCardMark category="explores" id={id} />
            </>
          }
          type="Frontier card"
        />
        <DetailsCard.Section content={card?.text ?? ""} />
        <CardLore kind="exploration" id={id} />
      </DetailsCard>
    );
  }
  // Hand dock: quick-play view (name + window + text; phase and lore on demand).
  if (tab === "actions") return <ActionCardDetailsCard actionCardId={id} quick />;
  if (tab === "secrets") return <SecretObjectiveCard secretId={id} />;
  if (tab === "relics") return <RelicCard relicId={id} />;
  return <PromissoryNoteCard promissoryNoteId={id} />;
}

/** Public objective quick view: the same card as on the objectives board (with progress). */
function PublicObjectiveDetails({ id, stage }: { id: string; stage: "public1" | "public2" }) {
  const gameData = useGameData();
  const objective = gameData?.objectives?.allObjectives.find((o) => o.key === id);
  return (
    <ObjectiveDetailsCard
      objectiveKey={id}
      playerData={gameData?.playerData ?? []}
      color={stage === "public1" ? "orange" : "blue"}
      hasRedTape={objective?.hasRedTape}
      scoredFactions={objective?.scoredFactions}
      factionProgress={objective?.factionProgress}
      progressThreshold={objective?.progressThreshold}
    />
  );
}

/** What a tile can do right now: one quiet glyph + tag line, no animation. */
type CardState = "playable" | "reaction" | "locked" | "discard" | "passive" | "queued";

const STATE_ICON: Partial<Record<CardState, typeof IconCards>> = {
  playable: IconPlayerPlayFilled,
  reaction: IconHourglassHigh,
  locked: IconLock,
  discard: IconTrash,
  queued: IconClock,
};

const STATE_LABEL: Record<CardState, string> = {
  playable: "Playable now",
  reaction: "Window open now",
  locked: "Not now",
  discard: "Discard",
  passive: "Passive",
  queued: "Queued",
};

/**
 * One whole card tile in the fan: card back + name + state/tag line;
 * click = quick view, drag = play. Playable tiles glow in the category tone, locked
 * ones muted with a lock glyph (reason in the tooltip and the quick view).
 */
export function HandCard({
  tab,
  id,
  play,
  relicTag,
  passive,
  frontier,
  reaction,
  discardable,
  queued,
  onDragChange,
  onPlay,
}: {
  tab: TileKind;
  id: string;
  /** Ręka ponad limitem (R_action_cards): kartę akcji przeciąga się na stos odrzuconych. */
  discardable?: boolean;
  /** Karta frontier w zakładce Action cards (przeciągana jak karta akcji). */
  frontier?: boolean;
  /** Decyzja silnika o zagrywalności (karty akcji i relikty z ACTION); brak = jeszcze nie wiadomo. */
  play?: PlayInfo;
  /** Relikt: znacznik rodzaju/wyczerpania pod nazwą. */
  relicTag?: string;
  /** Relikt pasywny: działa sam, nie ma co zagrywać (nie przyciemniamy go jak zablokowanej karty). */
  passive?: boolean;
  /** Okno reakcji tej karty jest otwarte TERAZ (RULES.md 54.8) - static amber marker (the actionable row is in DecisionCenter). */
  reaction?: boolean;
  /** Karta/notka zgłoszona w pauzie ochronnej czeka w kolejce (RULES.md 54.17): nie da się jej zagrać drugi raz. */
  queued?: boolean;
  /** Brak = tylko podgląd (zakładka Player): karty nie da się podnieść. */
  onDragChange?: (cardId: string | null) => void;
  /** Zagranie / odrzucenie KLIKIEM (przycisk w podglądzie) - druga droga obok przeciągnięcia. */
  onPlay?: () => void;
}) {
  const [open, setOpen] = useState(false);
  const { name, tag, timing, ownerRgb } = useCardLabel(tab, id, relicTag, frontier);
  const playableTab = PLAYABLE_TABS.has(tab);
  // A queued play stays in hand but is reserved (RULES.md 54.17): never draggable, never playable twice.
  const canDrag =
    !queued &&
    onDragChange !== undefined &&
    (discardable === true || (playableTab && play?.playable === true));
  const locked =
    !queued && !discardable && playableTab && !passive && play !== undefined && !play.playable;
  // ONE visible state per tile (quiet glyph before the tag line); the reason is in the tooltip.
  const state: CardState | undefined = queued
    ? "queued"
    : discardable
      ? "discard"
      : canDrag
        ? reaction
          ? "reaction"
          : "playable"
        : locked
          ? "locked"
          : passive
            ? "passive"
            : undefined;
  const hint = queued
    ? `${name} - queued: it resolves in turn order after this pause`
    : discardable
    ? `${name} - drag onto the discard pile or click and choose Discard (hand limit)`
    : canDrag
    ? reaction
      ? `${name} - its window is open now: drag onto the play zone, or click and choose Play`
      : `${name} - drag onto the play zone, or click and choose Play`
    : locked
      ? `${name} - can't be played now: ${play?.reason ?? "not available"}`
      : passive
        ? `${name} - passive, works on its own`
        : tag
          ? `${name} - ${tag}`
          : name;
  const tone =
    ownerRgb ??
    (tab === "public1" || tab === "public2" ? PUBLIC_TONE[tab] : undefined) ??
    TABS.find((t) => t.key === tab)?.tone ??
    "148, 163, 184";
  const StateIcon = state ? STATE_ICON[state] : undefined;
  const tagText =
    state === "queued"
      ? STATE_LABEL.queued
      : state === "reaction"
        ? STATE_LABEL.reaction
        : (timing ?? tag ?? (state ? STATE_LABEL[state] : undefined));
  return (
    // Wrapper (nie sam <button>) jest elementem przeciąganym: Firefox nie przeciąga przycisków.
    <div
      className={styles.cardWrap}
      draggable={canDrag}
      onDragStart={(e) => {
        if (!canDrag) {
          e.preventDefault();
          return;
        }
        e.dataTransfer.setData(
          frontier ? FRONTIER_DRAG_TYPE : (DRAG_TYPE[tab] ?? "text/x-actioncard"),
          id,
        );
        e.dataTransfer.effectAllowed = "move";
        setOpen(false);
        onDragChange?.(id);
      }}
      onDragEnd={() => onDragChange?.(null)}
    >
    <SmoothPopover opened={open} onChange={setOpen} position="top">
      <SmoothPopover.Target>
        <button
          type="button"
          className={styles.card}
          style={{ "--hk": tone } as CSSProperties}
          data-open={open || undefined}
          data-tinted={ownerRgb ? true : undefined}
          data-state={state}
          data-playable={canDrag || undefined}
          data-discard={discardable || undefined}
          data-reaction={(canDrag && reaction) || undefined}
          data-locked={locked || undefined}
          data-queued={state === "queued" || undefined}
          onClick={() => setOpen((v) => !v)}
          // The full name is the accessible name; a queued
          // tile names its state in the accessible name too, the reason stays the description.
          aria-label={state === "queued" ? `${name} (queued)` : name}
          aria-expanded={open}
          title={state && tag ? `${hint}\n${tag}` : hint}
        >
          <span
            className={styles.cardArt}
            style={{ backgroundImage: `url("${BACKS[tab]}")` }}
            aria-hidden="true"
          />
          <PaxCardMark category={frontier ? "explores" : PAX_CATEGORY[tab]} id={id} corner />
          <span className={styles.cardMeta}>
            <b className={styles.cardName}>{name}</b>
            {tagText && (
              <small className={styles.cardTag}>
                {StateIcon && (
                  <StateIcon size={10} className={styles.cardStateIcon} aria-hidden="true" />
                )}
                <span className={styles.cardTagText}>{tagText}</span>
              </small>
            )}
          </span>
        </button>
      </SmoothPopover.Target>
      <SmoothPopover.Dropdown p={0}>
        <CardDetails tab={tab} id={id} frontier={frontier} />
        {(canDrag || state === "queued" || (locked && play?.reason)) && (
          <div className={styles.cardFooter}>
            {state === "queued" && (
              <p className={styles.cardLockReason}>
                <IconClock size={12} aria-hidden="true" />
                <span>Queued - it resolves in turn order after this pause.</span>
              </p>
            )}
            {locked && play?.reason && (
              <p className={styles.cardLockReason}>
                <IconLock size={12} aria-hidden="true" />
                <span>Can't be played now: {play.reason}</span>
              </p>
            )}
            {canDrag && (
              <p className={styles.cardHint}>
                {discardable
                  ? "Drag this card onto the discard pile - or use the button below."
                  : "Drag this card onto the play zone - or use the button below."}
              </p>
            )}
            {canDrag && onPlay && (
              <div className={styles.cardActions}>
                <button
                  type="button"
                  className={styles.cardPlayBtn}
                  data-sound={discardable ? undefined : "confirm"}
                  data-discard={discardable || undefined}
                  onClick={() => {
                    setOpen(false);
                    onPlay();
                  }}
                >
                  {discardable ? `Discard ${name}` : `Play ${name}`}
                </button>
              </div>
            )}
          </div>
        )}
      </SmoothPopover.Dropdown>
    </SmoothPopover>
    </div>
  );
}

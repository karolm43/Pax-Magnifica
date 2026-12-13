/*
 * Faction picker for one seat (T-0474): the big portrait picker the old
 * Step_Faction scene had, rebuilt as a modal so the room stays one screen.
 * Left: faction cards (portrait, symbol, name, ability names, complexity
 * pips) — with draw two live, only the seat's two dealt offers as large
 * cards. Right: the rich preview kept from the old scene — portrait stage
 * (`FactionPortraitLayer`), quote + author (`FactionHeader`), lore
 * (`FactionLore`) and the full `FactionSummary`, starting-tech choice included
 * when the previewed faction is the seat's own.
 */
import { Fragment, useEffect, useMemo, useState } from "react";
import { Modal, TextInput } from "@/ds";
import { IconDice5 } from "@tabler/icons-react";
import { CircularFactionIcon } from "@/shared/ui/CircularFactionIcon/CircularFactionIcon";
import type { FactionInfo } from "@/api/useNewGame";
import { getAbility } from "@/entities/lookup/abilities";
import { getTechData } from "@/entities/lookup/tech";
import { getPromissoryNoteData } from "@/entities/lookup/promissoryNotes";
import { FactionHeader, FactionLore, FactionPortraitLayer } from "../FactionBackdrop";
import { FactionSummary } from "../FactionSummary";
import { hasDeferredStartingTech } from "../deferredTech";
import {
  familyOfVariant,
  firstVariant,
  groupByExpansion,
  VARIANT_FAMILIES,
  VARIANT_LABEL,
} from "../factionVariants";
import { RANDOM_FACTION, type SetupSlot } from "../useSetupStore";
import type { LobbySeat } from "./useLobbyRoom";
import { portraitCandidates } from "../FactionBackdrop";
import styles from "./FactionPickerModal.module.css";

/** Complexity pips out of 3, from the faction's complexity word. */
function complexityPips(faction: FactionInfo): number {
  const word = (faction.complexity ?? "").toLowerCase();
  if (word.includes("high") || word.includes("hard") || word.includes("expert")) return 3;
  if (word.includes("med") || word.includes("moderate") || word.includes("normal")) return 2;
  if (word.includes("low") || word.includes("easy") || word.includes("simple")) return 1;
  return 0;
}

/** One-line muted summary under a faction name: abilities · commodities · tech · note. */
function cardSummary(faction: FactionInfo): string {
  const parts: string[] = [];
  const abilities = faction.abilities
    .map((id) => getAbility(id)?.name)
    .filter((n): n is string => Boolean(n));
  if (abilities.length > 0) parts.push(abilities.join(" · "));
  parts.push(`${faction.commodities} commodities`);
  const techs = faction.faction_tech
    .map((id) => getTechData(id)?.name)
    .filter((n): n is string => Boolean(n));
  if (techs.length > 0) parts.push(techs.join(" · "));
  const notes = faction.promissory_notes
    .map((id) => getPromissoryNoteData(id, {})?.displayName)
    .filter((n): n is string => Boolean(n));
  if (notes.length > 0) parts.push(notes.join(" · "));
  return parts.join(" · ");
}

/** Portrait thumbnail with the faction symbol overlaid; walks the candidate chain on error. */
function CardPortrait({ faction }: { faction: FactionInfo }) {
  const candidates = useMemo(() => portraitCandidates(faction), [faction]);
  const [index, setIndex] = useState(0);
  useEffect(() => setIndex(0), [faction.id]);
  const src = candidates[Math.min(index, candidates.length - 1)];
  return (
    <span className={styles.cardArt} aria-hidden>
      {src && (
        <img
          src={src}
          alt=""
          className={styles.cardPortrait}
          loading="lazy"
          onError={() => setIndex((i) => i + 1)}
        />
      )}
      <span className={styles.cardSymbol}>
        <CircularFactionIcon faction={faction.id} size={26} />
      </span>
    </span>
  );
}

export function FactionPickerModal({
  seat,
  seats,
  factions,
  factionById,
  pax,
  onClose,
  onPick,
  onStartingTech,
}: {
  seat: LobbySeat | null;
  seats: readonly LobbySeat[];
  factions: readonly FactionInfo[];
  factionById: ReadonlyMap<string, FactionInfo>;
  pax: boolean;
  onClose: () => void;
  onPick: (seatIndex: number, factionId: string) => boolean;
  onStartingTech: (seatIndex: number, techs: string[]) => void;
}) {
  const [query, setQuery] = useState("");
  const [previewId, setPreviewId] = useState<string | null>(null);
  const [familyVariant, setFamilyVariant] = useState<Record<string, string>>({});
  const [stageFaction, setStageFaction] = useState<FactionInfo | null>(null);

  const opened = seat !== null;
  const activeSlot = seat?.index ?? 0;
  const slot: SetupSlot | undefined = seat?.slot;
  const selectedForActive = slot?.factionId;
  const offer = seat?.offer ?? null;

  // Open on the seat's own faction (or the first card, so a quote is on stage).
  useEffect(() => {
    if (!seat) return;
    setQuery("");
    const explicit =
      seat.factionId && seat.factionId !== RANDOM_FACTION ? seat.factionId : null;
    const family = explicit ? familyOfVariant(explicit) : null;
    if (family && explicit) {
      setFamilyVariant((prev) => ({ ...prev, [family]: explicit }));
    }
    const firstOffer = seat.offer?.[0];
    const firstFaction = factions[0]?.id ?? null;
    setPreviewId(explicit ?? firstOffer ?? firstFaction);
    // Only on open (seat identity), not on every faction list refresh.
  }, [opened, seat?.index]);

  const activeVariant = (family: string): string =>
    familyVariant[family] ?? firstVariant(family);

  const takenBy = useMemo(() => {
    const map = new Map<string, number>();
    seats.forEach((s) => {
      if (s.factionId !== RANDOM_FACTION && s.factionId !== "") map.set(s.factionId, s.index);
    });
    return map;
  }, [seats]);

  /** Seat index of ANOTHER seat holding this faction's family, if any. */
  const familyOwnerOther = (factionId: string): number | undefined => {
    const family = familyOfVariant(factionId);
    for (const [takenId, seatIndex] of takenBy) {
      if (seatIndex === activeSlot) continue;
      const sameFamily =
        family !== null ? familyOfVariant(takenId) === family : takenId === factionId;
      if (sameFamily) return seatIndex;
    }
    return undefined;
  };

  const sections = useMemo(() => {
    const q = query.trim().toLowerCase();
    const sorted = [...factions]
      .sort((a, b) => a.name.localeCompare(b.name))
      .filter((f) => q.length === 0 || f.name.toLowerCase().includes(q) || f.id.toLowerCase().includes(q));
    return groupByExpansion(sorted);
  }, [factions, query]);

  const offerFactions = useMemo(
    () => (offer ?? []).map((id) => factionById.get(id)).filter((f): f is FactionInfo => Boolean(f)),
    [offer, factionById],
  );

  const previewFaction = previewId ? (factionById.get(previewId) ?? null) : null;
  const previewFamily = previewId ? familyOfVariant(previewId) : null;

  const assign = (factionId: string) => {
    if (onPick(activeSlot, factionId)) onClose();
  };

  const variantSwitch =
    previewFamily && previewId
      ? {
          variants: (VARIANT_FAMILIES[previewFamily] ?? []).map((id) => ({
            id,
            label: VARIANT_LABEL[id] ?? id,
          })),
          currentId: previewId,
          onSelect: (id: string) => {
            setFamilyVariant((prev) => ({ ...prev, [previewFamily]: id }));
            setPreviewId(id);
            if (familyOfVariant(selectedForActive ?? "") === previewFamily) assign(id);
          },
        }
      : undefined;

  const previewOwnerOther = previewId !== null ? familyOwnerOther(previewId) : undefined;
  const isChosen = previewId !== null && selectedForActive === previewId;
  const blocked = previewOwnerOther !== undefined && !isChosen;

  const renderCard = (faction: FactionInfo, large = false) => {
    const pips = complexityPips(faction);
    const owner = familyOwnerOther(faction.id);
    return (
      <button
        key={faction.id}
        type="button"
        role="option"
        aria-selected={previewId === faction.id}
        aria-label={faction.name}
        className={`${styles.card} ${large ? styles.cardLarge : ""} ${
          previewId === faction.id ? styles.cardPreview : ""
        } ${selectedForActive === faction.id ? styles.cardSelected : ""}`}
        onClick={() => setPreviewId(faction.id)}
      >
        <CardPortrait faction={faction} />
        <span className={styles.cardBody}>
          <span className={styles.cardName}>{faction.name}</span>
          <span className={styles.cardSummary}>{cardSummary(faction)}</span>
          <span className={styles.cardMeta}>
            <span className={styles.complexity} aria-hidden>
              {[0, 1, 2].map((i) => (
                <span key={i} className={`${styles.pip} ${i < pips ? styles.pipOn : ""}`} />
              ))}
            </span>
            <span className={styles.complexityLabel}>
              {faction.complexity ? `Complexity: ${faction.complexity}` : ""}
            </span>
            {selectedForActive === faction.id && <span className={styles.badge}>Chosen</span>}
            {owner !== undefined && selectedForActive !== faction.id && (
              <span className={styles.badgeTaken}>Seat {owner + 1}</span>
            )}
          </span>
        </span>
      </button>
    );
  };

  return (
    <Modal
      opened={opened}
      onClose={onClose}
      title={seat ? `Faction for seat ${seat.index + 1}` : "Choose a faction"}
      ariaLabel="Choose a faction"
      size={1100}
      classNames={{ content: styles.modalContent }}
      styles={{ content: { maxHeight: "92dvh" } }}
    >
      {seat && (
        <div className={styles.layout}>
          {/* Left: the cards. Draw two = only the two dealt offers, large. */}
          <div className={styles.left}>
            {!offer && (
              <TextInput
                placeholder="Search factions…"
                value={query}
                onChange={(e) => setQuery(e.currentTarget.value)}
                aria-label="Search factions"
              />
            )}
            <div className={styles.cards} role="listbox" aria-label="Factions">
              {offer ? (
                offerFactions.map((faction) => renderCard(faction, true))
              ) : (
                <>
                  <button
                    type="button"
                    role="option"
                    aria-selected={selectedForActive === RANDOM_FACTION}
                    aria-label="Random faction"
                    className={`${styles.card} ${styles.cardRandom} ${
                      selectedForActive === RANDOM_FACTION ? styles.cardSelected : ""
                    }`}
                    onClick={() => assign(RANDOM_FACTION)}
                  >
                    <span className={styles.cardArt} aria-hidden>
                      <span className={styles.randomDie}>
                        <IconDice5 size={30} />
                      </span>
                    </span>
                    <span className={styles.cardBody}>
                      <span className={styles.cardName}>Random faction</span>
                      <span className={styles.cardSummary}>The host's draw decides at the start.</span>
                    </span>
                  </button>
                  {sections.map((section) => (
                    <Fragment key={section.group}>
                      <div className={styles.sectionHeader}>{section.label}</div>
                      {section.entries.map((entry) => {
                        const faction =
                          entry.kind === "single"
                            ? entry.faction
                            : (factionById.get(activeVariant(entry.family)) ??
                              entry.variants[0]);
                        return faction ? renderCard(faction) : null;
                      })}
                    </Fragment>
                  ))}
                </>
              )}
            </div>
          </div>

          {/* Right: portrait stage + quote + lore + full summary (kept rich). */}
          <div className={styles.right}>
            {stageFaction && (
              <div className={styles.stage} key={`stage-${stageFaction.id}`}>
                <FactionPortraitLayer faction={stageFaction} softEdge />
                <FactionHeader faction={stageFaction} />
              </div>
            )}
            {stageFaction && (
              <div className={styles.loreSlot} key={`lore-${stageFaction.id}`}>
                <FactionLore faction={stageFaction} />
              </div>
            )}
            <div className={styles.summary} key={`summary-${previewFaction?.id ?? "empty"}`}>
              <FactionSummary
                faction={previewFaction}
                onActiveFactionChange={setStageFaction}
                variantSwitch={variantSwitch}
                pax={pax}
                startingTech={
                  previewFaction &&
                  selectedForActive === previewFaction.id &&
                  !hasDeferredStartingTech(previewFaction.id)
                    ? {
                        value: slot?.startingTech ?? [],
                        onChange: (techs) => onStartingTech(activeSlot, techs),
                      }
                    : undefined
                }
              />
            </div>
            {previewFaction && (
              <div className={styles.pickBar}>
                {blocked && (
                  <p className={styles.pickNote}>
                    {previewFamily
                      ? `The Council Keleres is already chosen by seat ${(previewOwnerOther ?? 0) + 1}. Only one Keleres variant is allowed per game.`
                      : `This faction is already chosen by seat ${(previewOwnerOther ?? 0) + 1}.`}
                  </p>
                )}
                <button
                  type="button"
                  className={`${styles.pickButton} ${isChosen ? styles.pickButtonDone : ""}`}
                  disabled={blocked || isChosen}
                  onClick={() => previewId && assign(previewId)}
                >
                  {isChosen
                    ? `✓ Chosen for seat ${activeSlot + 1}`
                    : blocked
                      ? "Already taken"
                      : `Choose for seat ${activeSlot + 1}`}
                </button>
              </div>
            )}
          </div>
        </div>
      )}
    </Modal>
  );
}

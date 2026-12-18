import { Image } from "@/ds";
import type { PromissoryNote as PromissoryNoteData } from "@/entities/data/types";
import { getPromissoryNoteData } from "@/entities/lookup/promissoryNotes";
import { getAllianceCommander } from "@/entities/lookup/leaders";
import { useFactionColors } from "@/hooks/useFactionColors";
import { useGameData } from "@/state/useGameContext";
import { headerWindow } from "@/shared/rulesText/timingSegments";
import { TimingText } from "@/shared/rulesText/TimingText";
import { DetailsCard } from "@/shared/ui/DetailsCard";
import { CardLore } from "@/shared/ui/DetailsCard/CardLore";
import { FactionIcon } from "@/shared/ui/FactionIcon";
import { PaxCardMark } from "@/shared/ui/PaxCardMark";
import { showLeader } from "@/entities/lookup/showLeader";
import { resolvePromissoryNoteText } from "@/entities/game/playerUtils";
import styles from "./PromissoryNoteCard.module.css";

type Props = {
  promissoryNoteId: string;
  /** Faction record override (Codex DS catalog; omitted = official lookup). */
  promissoryNote?: PromissoryNoteData;
};

type Commander = NonNullable<ReturnType<typeof getAllianceCommander>>;

function CommanderAbility({ commander }: { commander: Commander }) {
  // A PAX commander may carry its window inside the text (T-0232); then it is printed there.
  const timing = headerWindow(commander.abilityWindow, commander.abilityText);
  return (
    <div className={styles.commander}>
      {showLeader(commander.source) && (
        <Image
          src={`/leaders/${commander.id}.webp`}
          alt=""
          className={styles.portrait}
        />
      )}
      <div className={styles.commanderText}>
        <span className={styles.commanderName}>{commander.name}</span>
        {timing && <span className={styles.window}>{timing}</span>}
        <p>
          <TimingText
            text={commander.abilityText}
            windowClassName={styles.window}
            clauseClassName={styles.clause}
          />
        </p>
      </div>
    </div>
  );
}

export function PromissoryNoteCard({
  promissoryNoteId,
  promissoryNote,
}: Props) {
  const factionColorMap = useFactionColors();
  const gameData = useGameData();
  const noteData = promissoryNote
    ? {
        noteData: promissoryNote,
        faction: promissoryNote.faction ?? "",
        color: promissoryNote.color || undefined,
        displayName: promissoryNote.name,
      }
    : getPromissoryNoteData(promissoryNoteId, factionColorMap);

  if (!noteData) return null;

  // Zawsze pełna nazwa (decyzja użytkownika) — skróty AsyncTI4 typu
  // "Enh'nc'm'nts" są nieczytelne.
  const displayName = noteData.displayName;
  const displayText = resolvePromissoryNoteText(
    noteData.noteData.text,
    noteData,
    gameData?.playerData
  );

  const isAlliance =
    noteData.noteData.alias.includes("_an") ||
    noteData.noteData.name.toLowerCase() === "alliance";

  // Resolve the actual commander in play for alliance notes. Some variants share a
  // faction key (for example Ghosts/Red Creuss), so a plain faction match can pick
  // the wrong leader data.
  const commander = isAlliance
    ? getAllianceCommander(
        noteData.faction,
        gameData?.playerData.find((player) => player.faction === noteData.faction)
          ?.leaders
      )
    : undefined;

  const tileGlyph = noteData.faction ? (
    <FactionIcon faction={noteData.faction} w={28} h={28} />
  ) : (
    <Image src="/pnicon.png" alt="" />
  );

  return (
    <DetailsCard width={264} color="cyan">
      <DetailsCard.Title
        title={
          <>
            {displayName} <PaxCardMark
              category="promissory_notes"
              id={noteData.noteData.alias}
            />
          </>
        }
        type="Promissory note"
        meta={[noteData.faction]}
        icon={<DetailsCard.Icon shape="pn" icon={tileGlyph} />}
      />
      {isAlliance && commander && (
        <DetailsCard.Section
          title="Commander ability"
          content={<CommanderAbility commander={commander} />}
        />
      )}
      <DetailsCard.Section content={displayText} />
      <CardLore kind="promissoryNote" id={noteData.noteData.alias} />
    </DetailsCard>
  );
}

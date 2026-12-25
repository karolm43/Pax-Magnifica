import type { KeyboardEvent } from "react";
import { useDisclosure } from "@/hooks/useDisclosure";
import { SmoothPopover } from "@/shared/ui/SmoothPopover";
import type { LeaderData } from "@/entities/data/types";
import { LeaderDetailsCard } from "@/domains/cards/components/LeaderDetailsCard";
import { getLeaderById } from "@/entities/lookup/leaders";
import { leaderPortraitSrc } from "@/entities/lookup/showLeader";
import styles from "./Leader.module.css";
import { RankChevrons } from "./RankChevrons";
import { lowPriorityImageProps } from "@/shared/ui/imageLoading";
import { searchKey, searchTarget } from "@/domains/search/searchKeys";

type Props = {
  id: string;
  /** Faction record override (Codex DS catalog; omitted = official lookup). */
  leader?: LeaderData;
  type: "agent" | "commander" | "hero";
  exhausted: boolean;
  locked: boolean;
  active: boolean;
  /** Bohater zużyty (RULES.md 61.1). */
  purged?: boolean;
  /** Commander innej frakcji ze zdolnością sojuszu (Alliance, Yin Ascendant). */
  alliance?: boolean;
  /** Właściciel — przyjmowany dla zgodności; menu prawego klawisza usunięte (stan obsługuje gra). */
  playerId?: string;
  /** Components library: the parent owns the popover so its detail survives a content-set change. */
  opened?: boolean;
  onOpenChange?: (opened: boolean) => void;
  keepOpen?: boolean;
};

function getLeaderState(exhausted: boolean, locked: boolean, purged = false) {
  if (purged) return "exhausted";
  if (locked) return "locked";
  if (exhausted) return "exhausted";
  return undefined;
}

/**
 * Leader dossier row: a squared plate with a cut corner and the portrait in an
 * inset well, and rank chevrons (agent 1, commander 2, hero 3) in the top-right
 * corner. Locked leaders are sockets with a small padlock after their role; exhausted
 * ones are hatched.
 */
export function LeaderChip({
  id,
  leader: leaderOverride,
  type,
  exhausted,
  locked,
  active,
  purged = false,
  alliance = false,
  opened: controlledOpened,
  onOpenChange,
  keepOpen = false,
}: Props) {
  const disclosure = useDisclosure(false);
  const opened = controlledOpened ?? disclosure.opened;
  const setOpened = onOpenChange ?? disclosure.setOpened;
  const toggle = () => setOpened(!opened);
  const leaderData = leaderOverride ?? getLeaderById(id);
  if (!leaderData) return null;

  const state = getLeaderState(exhausted, locked, purged);
  const caption = [
    type,
    alliance && "alliance",
    locked ? "locked" : purged ? "purged" : exhausted && "exhausted",
  ].filter((word) => typeof word === "string");
  const portraitSrc = leaderPortraitSrc(leaderData);
  const showPortrait = !locked && portraitSrc !== undefined;
  const handleKeyDown = (event: KeyboardEvent<HTMLDivElement>) => {
    if (event.key !== "Enter" && event.key !== " ") return;
    event.preventDefault();
    toggle();
  };

  return (
    <SmoothPopover
      opened={opened}
      onChange={setOpened}
      closeOnClickOutside={!keepOpen}
    >
      <SmoothPopover.Target>
        <div
          role="button"
          tabIndex={0}
          className={styles.lead}
          data-s={state}
          title={leaderData.name}
          aria-label={`${leaderData.name} ${caption.join(" · ")}`}
          {...searchTarget(searchKey("leader", id))}
          onClick={toggle}
          onKeyDown={handleKeyDown}
        >
          <span className={styles.well}>
            {showPortrait ? (
              <img
                {...lowPriorityImageProps}
                src={portraitSrc}
                alt=""
              />
            ) : (
              <span aria-hidden="true" />
            )}
          </span>
          <span className={styles.text}>
            <strong>{leaderData.name}</strong>
            {/* The state comes first and is drawn last: a narrow row leaves out the rank, then the alliance, never the state. */}
            <em aria-hidden="true">
              {[...caption].reverse().map((word, i) => (
                <span key={word}>{i > 0 ? `${word} · ` : word}</span>
              ))}
            </em>
          </span>
          <span className={styles.corner}>
            {active && <span className={styles.onlineDot} />}
            <RankChevrons type={type} />
          </span>
        </div>
      </SmoothPopover.Target>
      <SmoothPopover.Dropdown p={0}>
        <LeaderDetailsCard leaderId={id} leader={leaderData} />
      </SmoothPopover.Dropdown>
    </SmoothPopover>
  );
}

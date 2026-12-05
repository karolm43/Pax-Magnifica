import type { CSSProperties } from "react";
import { IconCheck, IconEye, IconThumbDown, IconThumbUp } from "@tabler/icons-react";
import type { AgendaPhaseData, AgendaPrediction } from "@/entities/data/types";
import {
  ComponentInfoButton,
  type ComponentKind,
} from "@/domains/cards/components/ComponentInfo";
import { clearMapMarks, mapRefKeys, showOnMap } from "@/domains/search/mapPeek";
import {
  prettifyId,
  resolvePlanetName,
} from "@/domains/game-shell/components/GameEventPanel/eventFormatting";
import {
  HintBody,
  hintFor,
  Named,
  type Hint,
} from "@/domains/game-shell/components/ActivityPanel/Named";
import { CircularFactionIcon } from "@/shared/ui/CircularFactionIcon";
import { Tooltip } from "@/ds";
import { getPlanetData } from "@/entities/lookup/planets";
import { useGameData } from "@/state/useGameContext";
import { tutorialTarget } from "@/domains/tutorial/targets";
import { isPlanetAgenda } from "./AgendaMapPick";
import { chamberVotes, outcomeColor, outcomeKind, outcomesInView } from "./agendaView";
import { CountUp } from "./councilMotion";
import { outcomeLabel } from "./outcomeLabel";
import { usePlayers, type Look, type LookOf } from "./usePlayers";
import styles from "./AgendaOverlay.module.css";

/*
 * OUTCOMES: the two sides of the card. Two outcomes stand left and right of it, a longer list fills
 * both sides in rows. Planets are chosen only on the map (the list is a preview).
 */

/** The component's description behind an outcome, or null. */
function outcomeHint(
  agenda: AgendaPhaseData,
  outcome: string,
  idMap?: Record<number, string>,
): Hint | null {
  const kind = outcomeKind(agenda);
  return kind ? hintFor(kind, outcome, { idMap }) : null;
}

/** One line under an outcome: what is chosen, values, controller or the rule text. */
function OutcomeInfo({
  agenda,
  outcome,
  lookOf,
}: {
  agenda: AgendaPhaseData;
  outcome: string;
  lookOf: LookOf;
}) {
  const { byId } = usePlayers();
  const idMap = useGameData()?.strategyCardIdMap;
  const isPlayer =
    agenda.kind === "player" ||
    agenda.kind === "player_techs" ||
    (agenda.kind === "player_or_against" && outcome !== "against");
  if (isPlayer) {
    const player = byId.get(outcome);
    if (!player) return null;
    return (
      <span className={styles.outcomeInfo}>
        {player.totalVps} VP
        {player.isSpeaker ? " · speaker" : ""}
      </span>
    );
  }
  if (agenda.kind.startsWith("planet") && agenda.kind !== "planet_trait") {
    const planet = getPlanetData(outcome);
    const owner = [...byId.values()].find((p) => p.planets.includes(outcome));
    const ownerName = owner ? lookOf(owner.discordId).name : null;
    const keys = mapRefKeys(outcome, { planet: outcome });
    const traits = (planet?.planetTypes ?? (planet?.planetType ? [planet.planetType] : []))
      .map((t) => prettifyId(t.toLowerCase()))
      .join(", ");
    return (
      <span className={styles.planetInfo}>
        {/* Values first: the traits give way when the row is narrow (the card has them too). */}
        <span title={traits}>
          {planet ? `${planet.resources} res · ${planet.influence} inf` : ""}
          {traits ? ` · ${traits}` : ""}
          {planet?.techSpecialties?.length
            ? ` · ${planet.techSpecialties.map((s) => prettifyId(s.toLowerCase())).join(", ")}`
            : ""}
        </span>
        <ComponentInfoButton
          componentRef={{ kind: "planet", id: outcome }}
          name={resolvePlanetName(outcome)}
        />
        <button
          type="button"
          className={styles.outcomeLocate}
          aria-label={`Show ${resolvePlanetName(outcome)} on the map`}
          title="Hover to see it on the map, click to centre the map on it"
          onMouseEnter={() => showOnMap(keys, { peek: true })}
          onMouseLeave={clearMapMarks}
          onFocus={() => showOnMap(keys, { peek: true })}
          onBlur={clearMapMarks}
          onClick={() => showOnMap(keys, { peek: true, jump: true })}
        >
          <IconEye size={13} aria-hidden="true" />
        </button>
        {/* Who holds the planet, in text (the old row said "held by X" / "uncontrolled"). */}
        <span
          className={styles.planetOwner}
          title={ownerName ? `Controlled by ${ownerName}` : "Uncontrolled"}
        >
          {owner?.faction ? <CircularFactionIcon faction={owner.faction} size={16} /> : null}
          {ownerName ? `held by ${ownerName}` : "uncontrolled"}
        </span>
      </span>
    );
  }
  const hint = outcomeHint(agenda, outcome, idMap);
  const kind: ComponentKind | null = outcomeKind(agenda);
  if (!hint || !kind) return null;
  return (
    <span className={styles.outcomeInfoRow}>
      <Tooltip
        label={<HintBody hint={hint} />}
        multiline
        withArrow
        openDelay={200}
        maw={340}
        events={{ hover: true, focus: true, touch: true }}
      >
        {/* The whole text (e.g. a strategy card's primary and secondary), not just the first line. */}
        <span className={styles.outcomeInfo} data-text="" tabIndex={0}>
          {hint.meta ? <em>{hint.meta}</em> : null} {hint.lines.join(" ")}
        </span>
      </Tooltip>
      <ComponentInfoButton componentRef={{ kind, id: outcome }} name={hint.name || outcome} />
    </span>
  );
}

/** A rider on an outcome: the player's faction icon plus the card (the feed shows the same chip). */
function RiderChip({ rider, look }: { rider: AgendaPrediction; look: Look }) {
  return (
    <span
      className={styles.chip}
      data-rider=""
      style={{ "--seat-rgb": look.rgb } as CSSProperties}
      aria-label={`${look.name}: ${rider.cardName} on ${rider.outcomeLabel}`}
    >
      {look.faction ? <CircularFactionIcon faction={look.faction} size={16} /> : null}
      <Named kind="actionCard" id={rider.card} name={rider.cardName} />
    </span>
  );
}

/** The votes of one outcome as a share of the chamber: one block per voter, in the outcome's colour. */
function VoteBar({
  agenda,
  outcome,
  chamber,
  lookOf,
}: {
  agenda: AgendaPhaseData;
  outcome: string;
  chamber: number;
  lookOf: LookOf;
}) {
  const voters = Object.entries(agenda.votes).filter(
    ([, v]) => v.outcome === outcome && v.votes > 0,
  );
  // The bar is colour only; screen readers get the same breakdown as text ("Sol 6, Hacan 3").
  const label = voters.map(([id, v]) => `${lookOf(id).name} ${v.votes}`).join(", ");
  return (
    <div className={styles.bar} role="img" aria-label={label || "No votes"}>
      {voters.map(([id, v]) => (
        <span
          key={id}
          title={`${lookOf(id).name}: ${v.votes}`}
          style={{ width: `${(v.votes / chamber) * 100}%` }}
        />
      ))}
    </div>
  );
}

export function Outcomes({
  agenda,
  lookOf,
  canPick,
  selected,
  onSelect,
}: {
  agenda: AgendaPhaseData;
  lookOf: LookOf;
  canPick: boolean;
  selected: string | null;
  onSelect: (outcome: string) => void;
}) {
  const predictions = agenda.predictions ?? [];
  const { cast, left } = chamberVotes(agenda);
  const chamber = Math.max(1, cast + left);
  const winner =
    agenda.step === "COUNTED"
      ? agenda.pendingOutcome
      : agenda.step === "RESOLVED" || agenda.step === "COMPLETE"
        ? agenda.resolvedOutcome
        : null;
  const planetPick = isPlanetAgenda(agenda.kind);
  const outcomes = outcomesInView(agenda, selected);
  return (
    <ul
      className={styles.outcomes}
      aria-label="Outcomes"
      data-sides={outcomes.length <= 2 || undefined}
      data-decided={winner != null || undefined}
    >
      {outcomes.map((outcome) => {
        const total = agenda.totals[outcome] ?? 0;
        const isWinner = winner === outcome;
        const isTied = agenda.step === "TIEBREAK" && agenda.tied.includes(outcome);
        const riders = predictions.filter((r) => r.outcome === outcome);
        const face =
          agenda.kind === "player" ||
          agenda.kind === "player_techs" ||
          agenda.kind === "player_or_against"
            ? lookOf(outcome).faction
            : null;
        return (
          <li
            key={outcome}
            className={styles.outcome}
            data-outcome={outcome}
            data-winner={isWinner || undefined}
            data-tied={isTied || undefined}
            data-selected={selected === outcome || undefined}
            style={{ "--ring": outcomeColor(agenda, outcome) } as CSSProperties}
            {...tutorialTarget("agenda-outcomes")}
          >
            <button
              type="button"
              className={styles.outcomeBtn}
              // Planets are picked only on the map, so the row is a preview of the votes.
              data-preview={planetPick || undefined}
              disabled={
                planetPick ||
                !canPick ||
                (agenda.step === "TIEBREAK" && agenda.tied.length > 0 && !isTied)
              }
              onClick={() => onSelect(outcome)}
              aria-pressed={selected === outcome}
            >
              <span className={styles.outcomeName}>
                {outcome === "for" ? (
                  <IconThumbUp size={18} aria-hidden="true" />
                ) : outcome === "against" ? (
                  <IconThumbDown size={18} aria-hidden="true" />
                ) : face ? (
                  <CircularFactionIcon faction={face} size={22} />
                ) : null}
                {outcomeLabel(agenda, outcome, lookOf)}
                {isWinner ? <IconCheck size={16} role="img" aria-label="Winning outcome" /> : null}
              </span>
              <span className={styles.outcomeVotes}>
                <CountUp value={total} />
              </span>
            </button>
            <OutcomeInfo agenda={agenda} outcome={outcome} lookOf={lookOf} />
            <VoteBar agenda={agenda} outcome={outcome} chamber={chamber} lookOf={lookOf} />
            {riders.length > 0 ? (
              <div className={styles.chips} aria-label="Riders on this outcome">
                {riders.map((r, i) => (
                  <RiderChip key={`${r.card}-${i}`} rider={r} look={lookOf(r.playerId)} />
                ))}
              </div>
            ) : null}
          </li>
        );
      })}
    </ul>
  );
}

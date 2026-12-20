import { useEffect, useState, type ReactNode } from "react";
import { IconGavel, IconHandStop } from "@tabler/icons-react";
import type { AgendaPhaseData, AgendaVoter } from "@/entities/data/types";
import { CommoditiesSwitch } from "@/domains/offers/CommoditiesSwitch";
import { PlanetCardCore, relicPlanetId, usePlanetCardModel } from "@/shared/ui/PlanetCard";
import { PlanetDetailsCard } from "@/domains/cards/components/PlanetDetailsCard";
import { RelicCard } from "@/domains/player/components/Relic/RelicCard";
import { ActiveTechs } from "@/shared/ui/ActiveTechs/ActiveTechs";
import { Stepper } from "@/shared/ui/Stepper/Stepper";
import { ToggleChip, Tooltip, buttonClass } from "@/ds";
import { tutorialTarget } from "@/domains/tutorial/targets";
import type { useBoardEditor } from "@/api/useBoardEditor";
import { isPlanetAgenda } from "./AgendaMapPick";
import {
  availableBallotVotes,
  ballotVotes,
  castBlockReason,
  castBlockText,
  castLabel,
  ordinaryBallotVotes,
  predictiveBallotVotes,
  tradeGoodVoteMax,
} from "./agendaView";
import { outcomeLabel } from "./outcomeLabel";
import type { LookOf } from "./usePlayers";
import styles from "./AgendaOverlay.module.css";

type Api = ReturnType<typeof useBoardEditor>;

/** The rack's shared planet face, laid out across the ballot rather than along a spine. */
function VotePlanet({ planet, picked, busy, onPick }: {
  planet: AgendaVoter["planets"][number];
  picked: boolean;
  busy: boolean;
  onPick: () => void;
}) {
  const model = usePlanetCardModel(planet.planet, {
    isExhausted: planet.exhausted,
    values: planet.spendable === false
      ? { influence: planet.influence }
      : { resources: planet.influence, influence: planet.influence },
  });
  if (!model) return null;
  const relic = relicPlanetId(planet.planet);
  const unavailable = planet.exhausted || busy;
  return (
    <Tooltip
      multiline
      events={{ touch: planet.exhausted }}
      label={relic
        ? <RelicCard relicId={relic} />
        : <PlanetDetailsCard planetId={planet.planet} planetTile={model.tile} />}
    >
      <button
        type="button"
        className={styles.votePlanet}
        style={model.cssVariables}
        aria-disabled={unavailable}
        aria-pressed={picked}
        onClick={unavailable ? undefined : onPick}
      >
        <PlanetCardCore.Glyph model={model} size={22} />
        <span>
          {picked && <span aria-hidden="true">✓ </span>}{model.name}
          <PlanetCardCore.AttachmentStrip attachments={model.attachments} size="sm" />
        </span>
        <PlanetCardCore.Values model={model} layout="stack" />
      </button>
    </Tooltip>
  );
}

/** VOTE: the acting voter picks planets and one outcome, then casts or abstains. */
export function VoteStep({
  agenda,
  lookOf,
  voterId,
  voter,
  selected,
  busy,
  reactionLabel,
  onSelect,
  run,
  api,
  passes,
}: {
  agenda: AgendaPhaseData;
  lookOf: LookOf;
  voterId: string;
  voter: AgendaVoter;
  selected: string | null;
  busy: boolean;
  /** Open reaction pause: the engine refuses votes and abstentions until it closes (RULES.md 54.10). */
  reactionLabel: string | null;
  onSelect: (outcome: string | null) => void;
  run: (fn: () => Promise<void>) => void;
  api: Api;
  passes: ReactNode;
}) {
  const [picked, setPicked] = useState<string[]>([]);
  const [usePredictive, setUsePredictive] = useState(false);
  // Executive Order (RULES.md 62.25): trade goods spent as votes by the acting speaker.
  const [tgVotes, setTgVotes] = useState(0);
  const [useCommodities, setUseCommodities] = useState(false); // Xander (RULES.md 62.25)
  const planets = voter.planets;
  const predictive = voter.predictive;
  const single = voter.singleVote === true;
  const required = voter.requiredOutcome ?? null;
  const lendable = voter.commoditiesVotes ?? 0;
  const tgMax = tradeGoodVoteMax(voter, useCommodities);
  const tgSpent = Math.min(tgVotes, tgMax);
  const ordinaryVotes = ordinaryBallotVotes(voter, picked, tgSpent);
  const predictiveVotes = predictiveBallotVotes(voter, usePredictive, ordinaryVotes);
  const votes = ballotVotes(voter, picked, usePredictive, tgSpent);
  const predictiveLabel = predictive.ready
    ? predictive.exhaustUpFront
      ? `Predictive Intelligence: +${predictive.votes} votes (exhausted now; readies if the outcome wins)`
      : `Predictive Intelligence: +${predictive.votes} votes (exhausts if the outcome loses)`
    : "Predictive Intelligence is exhausted";
  const predictiveNeedsOrdinary = predictive.ready && ordinaryVotes <= 0;

  // A new voter gets a clean ballot.
  useEffect(() => {
    setPicked([]);
    setUsePredictive(false);
    setTgVotes(0);
    setUseCommodities(false);
  }, [voterId, agenda.agendaNumber, agenda.step]);
  // Predictive Intelligence cannot stay chosen once no ordinary vote remains.
  useEffect(() => {
    if (ordinaryVotes <= 0) setUsePredictive(false);
  }, [ordinaryVotes]);
  // Genetic Recombination: the bound voter's outcome is preselected.
  useEffect(() => {
    if (required) onSelect(required);
  }, [required, onSelect]);

  const look = lookOf(voterId);
  const ready = planets.filter((p) => !p.exhausted);
  const blocked = castBlockReason({ selected, votes, busy, required, reactionLabel });
  const nameOf = (outcome: string) => outcomeLabel(agenda, outcome, lookOf);
  const why = castBlockText(blocked, {
    planetPick: isPlanetAgenda(agenda.kind),
    requiredLabel: required ? nameOf(required) : null,
  });
  const toggle = (planet: string) =>
    setPicked((cur) => (cur.includes(planet) ? cur.filter((x) => x !== planet) : [...cur, planet]));
  return (
    <div
      className={styles.vote}
      // What the tutorials read: an outcome is chosen and how many planets pay for it.
      data-tour-outcome={selected ?? ""}
      data-tour-picked={picked.length}
    >
      {single ? (
        <p className={styles.note}>
          Representative Government: you cast exactly <b>1</b> vote without exhausting planets.
        </p>
      ) : (
        <div className={styles.planets} role="group" aria-label="Planets to exhaust for votes" {...tutorialTarget("agenda-planets")}>
          {planets.length === 0 ? <p className={styles.note}>No planets with influence.</p> : null}
          {planets.map((p) => (
            <VotePlanet
              key={p.planet}
              planet={p}
              busy={busy}
              picked={picked.includes(p.planet)}
              onPick={() => toggle(p.planet)}
            />
          ))}
        </div>
      )}

      <div className={styles.options} data-wide={tgMax > 0 || lendable > 0 || undefined}>
        <div className={styles.btnRow}>
          {single ? null : (
            <>
              <button
                type="button"
                className={buttonClass("default", "sm")}
                disabled={ready.length === 0 || busy}
                onClick={() => setPicked(ready.map((p) => p.planet))}
              >
                All ready
              </button>
              <button
                type="button"
                className={buttonClass("default", "sm")}
                disabled={picked.length === 0 || busy}
                onClick={() => setPicked([])}
              >
                Clear
              </button>
            </>
          )}
          {passes}
        </div>
        {tgMax > 0 ? (
          <>
            <p className={styles.note}>
              Executive Order: your planets give votes by influence or resources, whichever is
              higher.
            </p>
            <Stepper
              label="Trade goods spent as votes (Executive Order)"
              min={0}
              max={tgMax}
              disabled={busy}
              value={tgSpent}
              onChange={setTgVotes}
            />
          </>
        ) : null}
        <CommoditiesSwitch
          available={lendable}
          checked={useCommodities}
          onChange={setUseCommodities}
          disabled={busy}
        />
        {predictive.owned ? (
          <ToggleChip
            size="xs"
            label={predictiveLabel}
            aria-label={
              predictiveNeedsOrdinary ? `${predictiveLabel} - needs an ordinary vote` : undefined
            }
            checked={usePredictive && predictive.ready && ordinaryVotes > 0}
            onChange={(event) => setUsePredictive(event.currentTarget.checked)}
            disabled={busy || !predictive.ready || ordinaryVotes <= 0}
          />
        ) : null}
        <ActiveTechs context="agenda" faction={look.faction} />
      </div>

      <div className={styles.cast}>
        {required ? (
          <p className={styles.note} role="note">
            Genetic Recombination: cast at least 1 vote for <b>{nameOf(required)}</b> (no
            abstaining).
          </p>
        ) : null}
        <p className={styles.votesBig}>
          <b>{votes}</b> of {availableBallotVotes(voter, tgMax)} votes
        </p>
        <button
          type="button"
          className={buttonClass("primary", "lg", styles.castBtn)}
          disabled={blocked !== null}
          aria-describedby={why ? "agenda-cast-why" : undefined}
          {...tutorialTarget("agenda-cast")}
          onClick={() =>
            run(async () => {
              await api.agendaVote(
                voterId,
                selected ?? "",
                picked,
                predictiveVotes > 0,
                tgSpent,
                useCommodities,
              );
              onSelect(null);
            })
          }
        >
          <IconGavel size={16} aria-hidden="true" />
          <span>{castLabel(votes, selected ? nameOf(selected) : null)}</span>
        </button>
        {/* The line keeps its height, so the buttons stay where they are. */}
        <p id="agenda-cast-why" className={styles.why}>
          {why}
        </p>
        <button
          type="button"
          className={buttonClass("default", "md")}
          disabled={busy || !!required || reactionLabel != null}
          {...tutorialTarget("agenda-abstain")}
          title={
            required
              ? "Genetic Recombination: you may not abstain."
              : reactionLabel != null
                ? why ?? undefined
                : undefined
          }
          onClick={() =>
            run(async () => {
              await api.agendaAbstain(voterId);
              onSelect(null);
            })
          }
        >
          <IconHandStop size={16} aria-hidden="true" /> Abstain
        </button>
      </div>
    </div>
  );
}

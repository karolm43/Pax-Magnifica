/*
 * "Your saga" card (T-0479): the last played game as the cover of a chronicle,
 * under the Transmission hero on the home screen. Data comes only from
 * `useLastSaga` (T-0478) — this component fetches nothing.
 *
 * States (the hook's contract):
 * - `loading` — a quiet placeholder ("Unrolling the scrolls…", the ChronicleBook
 *   wording) at the ready cover's height, never the invitation, so there is no
 *   flash of "first game" and no layout jump;
 * - `empty` — the invitation: "Your saga has not begun" + Play / Training (and
 *   "All saves" — `empty` also covers saves that exist but none readable);
 * - `ready` — the cover: your faction's portrait plate, the chapter title in the
 *   Chronicle display typography with its opener quote, the standings strip
 *   (faction icons, VP against the target), the key moments on the book's
 *   timeline, and the big "Continue the saga" button.
 *
 * The look is the ChronicleBook's, from the one shared source
 * `domains/chronicle/chronicleTokens.css` (palette + Georgia typography) that
 * `ChronicleBook.module.css` also consumes: warm dark ground with a gold glow,
 * gold rules, a standings strip, and the key moments on the book's real
 * timeline spine with gutter nodes.
 * Moment words come from `keyMomentCaption` (`keyMoments.ts`) — the same
 * strings the `KeyMomentStage` captions show. Moment art follows the stage:
 * leader portraits for heroes, the Custodians token, wormhole / tether token
 * images where the stage shows them; the gutter node carries the owner's
 * circular faction icon.
 */
import { useEffect, useMemo, useState } from "react";
import { IconFeather } from "@tabler/icons-react";
import type { FactionInfo } from "@/api/useNewGame";
import { portraitCandidates } from "@/domains/setup/FactionBackdrop";
import {
  PHASE_LABEL,
  isCrimsonTargetMoment,
  keyMomentCaption,
  mainPhaseOf,
  type KeyMoment,
} from "@/domains/game-shell/components/KeyMoments/keyMoments";
import { getLeaderById } from "@/entities/lookup/leaders";
import { getBreakthroughData } from "@/entities/lookup/breakthroughs";
import { getPlanetData } from "@/entities/lookup/planets";
import { wormholeTokenImage, wormholeTokenName } from "@/entities/lookup/wormholeTokens";
import { attribution, quoted } from "@/entities/lore/typography";
import { assetUrl } from "@/shared/assets/resolveAsset";
import { CircularFactionIcon } from "@/shared/ui/CircularFactionIcon";
import type { SagaPlayer, UseLastSagaResult } from "./useLastSaga";
import "@/domains/chronicle/chronicleTokens.css";
import styles from "./SagaCard.module.css";

export interface SagaCardProps {
  /** The whole `useLastSaga` result — the only data source of this card. */
  result: UseLastSagaResult;
  /** Playable factions (for portrait leaders + display names); may be absent while loading. */
  factions?: FactionInfo[];
  /** Opens the lobby browser (the nav's "Play"). */
  onPlay: () => void;
  /** Starts a training game against bots. */
  onTraining: () => void;
  /** Opens the Load game window ("All saves"). */
  onAllSaves: () => void;
}

/** Display name of a faction id: the loaded faction list when it has it, else a capitalised id. */
function factionName(factions: FactionInfo[] | undefined, factionId: string | null): string {
  if (!factionId) return "";
  const found = factions?.find((f) => f.id === factionId);
  return found?.name ?? factionId.charAt(0).toUpperCase() + factionId.slice(1);
}

/**
 * Your faction's portrait plate: the shared `portraitCandidates` chain (own
 * portrait → hero leader → faction icon, the setup scene's chain), walked with
 * `onError` like the Transmission hero's `BroadcastPortrait`. When the chain is
 * exhausted the plate degrades to the circular faction icon over the gradient —
 * never a broken image.
 */
function PortraitPlate({
  factionId,
  factions,
}: {
  factionId: string | null;
  factions?: FactionInfo[];
}) {
  const source = useMemo(() => {
    const found = factionId ? factions?.find((f) => f.id === factionId) : undefined;
    return { id: factionId ?? "", leaders: found?.leaders ?? [] };
  }, [factionId, factions]);
  const candidates = useMemo(() => portraitCandidates(source), [source]);
  const [index, setIndex] = useState(0);
  // A new faction's chain starts from its first candidate (the FactionBackdrop
  // pattern) — otherwise an exhausted index from a previous saga greets this one.
  useEffect(() => setIndex(0), [candidates]);
  const exhausted = index >= candidates.length;
  const isIconFallback = !exhausted && index === candidates.length - 1;

  if (!factionId) {
    return (
      <div className={styles.plate} aria-hidden>
        <span className={styles.plateGlow} />
        <IconFeather className={styles.plateGlyph} size={72} stroke={1.25} />
      </div>
    );
  }
  return (
    <div className={styles.plate} aria-hidden>
      <span className={styles.plateGlow} />
      {exhausted ? (
        <span className={styles.plateIcon}>
          <CircularFactionIcon faction={factionId} size={128} />
        </span>
      ) : (
        <img
          key={candidates[index]}
          src={candidates[index]}
          alt=""
          className={isIconFallback ? styles.plateImgIcon : styles.plateImg}
          loading="lazy"
          onError={() => setIndex((i) => i + 1)}
        />
      )}
      <span className={styles.plateCaption}>{factionName(factions, factionId)}</span>
    </div>
  );
}

type MomentBeat = {
  eyebrow: string;
  title: string;
  detail: string | null;
  /** Thumbnail art of the beat (leader/token image); none = text entry only. */
  image: string | null;
  factionId: string | null;
};

/**
 * The on-cover words + art of one key moment. The words are the shared
 * `keyMomentCaption` (the KeyMomentStage's own strings); only the art choice
 * and the owner's faction (for the gutter node) live here.
 */
function momentBeat(moment: KeyMoment, byPlayerId: Map<string, SagaPlayer>): MomentBeat {
  const owner = moment.player ? byPlayerId.get(moment.player) : undefined;
  const caption = keyMomentCaption(moment, {
    ownerName: owner?.name ?? null,
    planetName: (id) => getPlanetData(id)?.name ?? id,
    leaderName: (id) => getLeaderById(id)?.name ?? id,
    breakthroughName: (id) => {
      const bt = id ? getBreakthroughData(id) : undefined;
      return bt?.displayName ?? bt?.name ?? null;
    },
    wormholeName: wormholeTokenName,
  });

  let image: string | null = null;
  let factionId = isCrimsonTargetMoment(moment) ? "crimson" : owner?.factionId ?? null;
  switch (moment.kind) {
    case "hero":
      image = assetUrl(`/leaders/${moment.leaderId}.webp`);
      factionId = getLeaderById(moment.leaderId)?.faction ?? factionId;
      break;
    case "custodians":
      image = assetUrl("/tokens/token_custodianvp.png");
      break;
    case "breakthrough": {
      const bt = moment.breakthroughId ? getBreakthroughData(moment.breakthroughId) : undefined;
      factionId = bt?.faction ?? factionId;
      break;
    }
    case "wormhole":
      image = wormholeTokenImage(moment.token);
      break;
    case "tether":
      image = assetUrl("/borders/void_tether.png");
      break;
    case "obsidian":
      factionId = moment.to ?? factionId;
      break;
    default:
      break;
  }

  return {
    eyebrow: caption.eyebrow,
    title: caption.title,
    detail: caption.detail || null,
    image,
    factionId,
  };
}

/** One key moment on the timeline: spine node, optional art, Chronicle-style caption. */
function MomentBeatCard({ beat }: { beat: MomentBeat }) {
  const [imageOk, setImageOk] = useState(beat.image !== null);
  // A different beat's art starts loading again (a recycled list row must not
  // keep the previous beat's failed-image state).
  useEffect(() => setImageOk(beat.image !== null), [beat.image]);
  return (
    <li className={styles.beat}>
      <span className={styles.beatNode} aria-hidden>
        {beat.factionId ? (
          <CircularFactionIcon faction={beat.factionId} size={22} />
        ) : (
          <IconFeather size={14} stroke={2} />
        )}
      </span>
      {imageOk && beat.image && (
        <span className={styles.beatArt} aria-hidden>
          <img src={beat.image} alt="" loading="lazy" onError={() => setImageOk(false)} />
        </span>
      )}
      <span className={styles.beatText}>
        <span className={styles.beatKind}>{beat.eyebrow}</span>
        <span className={styles.beatTitle}>{beat.title}</span>
        {beat.detail && <span className={styles.beatDetail}>{beat.detail}</span>}
      </span>
    </li>
  );
}

export default function SagaCard({ result, factions, onPlay, onTraining, onAllSaves }: SagaCardProps) {
  const { status, saga, loading, loadError, load } = result;
  const byPlayerId = useMemo(
    () => new Map((saga?.standings ?? []).map((p) => [p.id, p])),
    [saga],
  );

  // Still in flight: a quiet placeholder in the same cover frame (and the same
  // min-height, see `.cover`) — never the invitation, so a first-time player is
  // never flashed at someone loading a saga, and the cover does not jump.
  if (status === "loading") {
    return (
      <section className={`${styles.cover} ${styles.coverSingle}`} aria-label="Your saga" aria-busy="true">
        <p className={styles.quiet}>Unrolling the scrolls…</p>
      </section>
    );
  }

  // Settled with nothing to show: the invitation in the same cover frame.
  if (status === "empty" || !saga) {
    return <SagaInvitation onPlay={onPlay} onTraining={onTraining} onAllSaves={onAllSaves} />;
  }

  const you = saga.you;
  const phaseLabel = saga.phase ? PHASE_LABEL[mainPhaseOf(saga.phase)] : undefined;
  // The round lives in the chapter heading below ("Round 4") — the eyebrow must
  // not repeat it; it carries only the saga label and the phase.
  const eyebrow = ["Your saga", phaseLabel ?? null].filter(Boolean).join(" · ");
  const chapterHeading =
    saga.chapterTitle ?? (saga.round !== null ? `Round ${saga.round}` : "Your saga");

  return (
    <section className={styles.cover} aria-label="Your saga">
      <PortraitPlate factionId={you?.factionId ?? null} factions={factions} />

      <div className={styles.body}>
        <p className={styles.eyebrow}>{eyebrow}</p>
        <h2 className={styles.chapterTitle}>{chapterHeading}</h2>
        {saga.opener && (
          <figure className={styles.opener}>
            <blockquote>{quoted(saga.opener.text)}</blockquote>
            <figcaption>{attribution(saga.opener.author)}</figcaption>
          </figure>
        )}

        {saga.standings.length > 0 && (
          <ul className={styles.standings} aria-label="Standings">
            {saga.standings.map((player) => (
              <li key={player.id} className={styles.standing}>
                {player.factionId && <CircularFactionIcon faction={player.factionId} size={22} />}
                <span className={styles.standingName}>
                  {player.name}
                  {you && player.id === you.id && <span className={styles.youMark}> · You</span>}
                </span>
                <b className={styles.standingVp}>
                  {saga.vpsToWin !== null ? `${player.victoryPoints} / ${saga.vpsToWin} VP` : `${player.victoryPoints} VP`}
                </b>
              </li>
            ))}
          </ul>
        )}

        {saga.moments.length > 0 && (
          <ul className={styles.beats} aria-label="Key moments">
            {saga.moments.map((moment, i) => (
              <MomentBeatCard key={`${moment.seq}-${moment.kind}-${i}`} beat={momentBeat(moment, byPlayerId)} />
            ))}
          </ul>
        )}

        <div className={styles.actions}>
          <button
            type="button"
            className={styles.continueButton}
            disabled={loading !== null}
            onClick={() => load()}
          >
            {loading !== null ? "Loading…" : "Continue the saga"}
          </button>
          <button type="button" className={styles.allSaves} onClick={onAllSaves}>
            All saves <span aria-hidden>→</span>
          </button>
        </div>
        {loadError && (
          <p className={styles.error} role="alert">
            {loadError}
          </p>
        )}
      </div>
    </section>
  );
}

/** The invitation state (`empty`): the same cover frame, still blank. */
function SagaInvitation({
  onPlay,
  onTraining,
  onAllSaves,
}: {
  onPlay: () => void;
  onTraining: () => void;
  onAllSaves: () => void;
}) {
  return (
    <section className={`${styles.cover} ${styles.coverSingle}`} aria-label="Your saga">
      <div className={styles.invitation}>
        <span className={styles.invitationGlyph} aria-hidden>
          <IconFeather size={26} stroke={1.75} />
        </span>
        <h2 className={styles.chapterTitle}>Your saga has not begun</h2>
        <p className={styles.invitationText}>
          The first page is still blank. Gather your house, take the table, and write the opening
          chapter of your first game.
        </p>
        <div className={styles.invitationActions}>
          <button type="button" className={styles.continueButton} aria-label="Play a new game" onClick={onPlay}>
            Play
          </button>
          <button
            type="button"
            className={styles.secondaryButton}
            aria-label="Start a training game"
            onClick={onTraining}
          >
            Training game
          </button>
        </div>
        {/* `empty` also covers "saves exist but none is readable" — the way to
            those saves stays one click away, as on the ready cover. */}
        <button type="button" className={styles.allSaves} onClick={onAllSaves}>
          All saves <span aria-hidden>→</span>
        </button>
      </div>
    </section>
  );
}

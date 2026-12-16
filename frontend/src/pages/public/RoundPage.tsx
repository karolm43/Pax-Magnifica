/**
 * "How a round works" page (T-0480 shell, T-0482 visual): route `/round`.
 *
 * The illustrated timeline (`round/RoundTimeline`) comes first — four phase
 * stations with the game's own art, each showing its chapter's title and
 * intro line with a link down to the full chapter.
 * Below it, the same chapters stay in full and in order (the round chapter,
 * then the phase chapters with the action sub-chapters), from the same
 * `CHAPTERS` source the How-to-play guide uses — one text, two presentations.
 */
import { chapterById, type ChapterId } from "@/domains/tutorial/tutorialContent";
import { PublicPageShell } from "./PublicPageShell";
import { RoundTimeline } from "./round/RoundTimeline";
import styles from "./RoundPage.module.css";

const ROUND_CHAPTER_IDS: ChapterId[] = [
  "round",
  "strategy",
  "action",
  "tactical",
  "strategic",
  "combat",
  "status",
  "agenda",
];

export function RoundPage() {
  return (
    <PublicPageShell title="How a round works">
      <RoundTimeline />
      <p className={styles.chaptersIntro}>
        The timeline above is the short version — one station per phase. Below, every
        chapter in order, including the steps inside the action phase.
      </p>
      {ROUND_CHAPTER_IDS.map((id) => {
        const chapter = chapterById(id);
        return (
          <section className={styles.chapter} key={chapter.id} aria-labelledby={`round-chapter-${chapter.id}`}>
            <h2 id={`round-chapter-${chapter.id}`}>{chapter.title}</h2>
            <p>{chapter.intro}</p>
            <ol>
              {chapter.points.map((point) => (
                <li key={point}>{point}</li>
              ))}
            </ol>
            {chapter.hint && <p>{chapter.hint}</p>}
          </section>
        );
      })}
    </PublicPageShell>
  );
}

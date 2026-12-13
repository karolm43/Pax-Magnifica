/**
 * "How a round works" page (T-0480): route `/round`.
 *
 * Plain rendering of the tutorial's round chapter followed by the phase
 * chapters, in order, from the same `CHAPTERS` source the How-to-play guide
 * uses — one text, two presentations. The page look arrives with T-0482.
 */
import { chapterById, type ChapterId } from "@/domains/tutorial/tutorialContent";
import { PublicPageShell } from "./PublicPageShell";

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
      {ROUND_CHAPTER_IDS.map((id) => {
        const chapter = chapterById(id);
        return (
          <section key={chapter.id} aria-labelledby={`round-chapter-${chapter.id}`}>
            <h2 id={`round-chapter-${chapter.id}`}>{chapter.title}</h2>
            <p>{chapter.intro}</p>
            <ul>
              {chapter.points.map((point) => (
                <li key={point}>{point}</li>
              ))}
            </ul>
            {chapter.hint && <p>{chapter.hint}</p>}
          </section>
        );
      })}
    </PublicPageShell>
  );
}

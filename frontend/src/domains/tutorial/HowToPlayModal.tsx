import { IconArrowLeft, IconArrowRight, IconBulb, IconRoute } from "@tabler/icons-react";
import { Button, MoreBelowAnchor } from "@/ds";
import frame from "@/ds/MenuModal.module.css";
import { AppModal } from "@/shared/ui/AppModal";
import { useNetworkMe } from "@/domains/network/useNetworkMe";
import { useTrainingGameStore } from "@/domains/setup/trainingGameStore";
import { TrainingGamePrompt } from "@/domains/setup/TrainingGamePrompt";
import { CHAPTERS, chapterById } from "./tutorialContent";
import { TourChapterList, TourLinks } from "./TourChapterList";
import { useTutorialStore } from "./tutorialStore";
import classes from "./HowToPlayModal.module.css";

/**
 * Okno „How to play” — samouczek w rozdziałach (spis po lewej, treść po prawej, Previous/Next).
 * Otwierane z toolbara mapy, z menu głównego i z panelu „What now?” (od razu na właściwym
 * rozdziale). Stan w `useTutorialStore`, więc jedno okno obsługuje wszystkie wejścia.
 */
export function HowToPlayModal() {
  const chapterId = useTutorialStore((s) => s.chapter);
  const openGuide = useTutorialStore((s) => s.openGuide);
  const closeGuide = useTutorialStore((s) => s.closeGuide);
  const restartTour = useTutorialStore((s) => s.restartTour);
  const tourReady = useTutorialStore((s) => s.tourReady);
  const requestTraining = useTrainingGameStore((s) => s.request);
  // The training game creates a new game on this computer: a visitor on somebody else's
  // server has nothing here to start.
  const { data: me } = useNetworkMe();
  const canTrain = me != null && (!me.network || me.host);
  const startTraining = () => {
    closeGuide();
    void requestTraining();
  };
  const chapter = chapterById(chapterId ?? "goal");
  const index = CHAPTERS.findIndex((c) => c.id === chapter.id);
  const prev = CHAPTERS[index - 1];
  const next = CHAPTERS[index + 1];

  return (
    <>
      <AppModal
        opened={chapterId != null}
        onClose={closeGuide}
        title="How to play"
        size={960}
        classNames={{ content: frame.content, header: frame.header, body: frame.body }}
        padding={0}
      >
        <div className={classes.layout}>
          <nav className={classes.toc} aria-label="Chapters">
            {CHAPTERS.map((c, i) => (
              <button
                key={c.id}
                type="button"
                className={classes.tocItem}
                aria-current={c.id === chapter.id ? "page" : undefined}
                onClick={() => openGuide(c.id)}
              >
                <span className={classes.tocNum}>{i + 1}</span>
                {c.title}
              </button>
            ))}
            <MoreBelowAnchor className={frame.cue} />
          </nav>
          {/* A new chapter starts at its top. */}
          <article key={chapter.id} className={classes.body} aria-labelledby="how-to-play-chapter">
            <h2 id="how-to-play-chapter" className={classes.heading}>
              {chapter.title}
            </h2>
            <p className={classes.intro}>{chapter.intro}</p>
            {chapter.id === "goal" && canTrain && (
              <section className={classes.training} aria-label="Training game">
                <p className={classes.trainingText}>
                  New to the game? Play a small table against bots, with the guide on and
                  nobody waiting.
                </p>
                <Button variant="default" onClick={startTraining}>
                  Training game
                </Button>
              </section>
            )}
            <ul className={classes.points}>
              {chapter.points.map((point) => (
                <li key={point}>{point}</li>
              ))}
            </ul>
            {chapter.id === "tour" && <TourChapterList />}
            {chapter.hint && (
              <p className={classes.hint}>
                <IconBulb size={16} aria-hidden="true" />
                <span>{chapter.hint}</span>
              </p>
            )}
            {chapter.tours && <TourLinks tours={chapter.tours} />}
            <MoreBelowAnchor className={frame.cue} />
          </article>
        </div>
        <footer className={`overlay-modal-footer ${classes.footer}`}>
          <p className="overlay-modal-note">Full rules: the Rules button (in game and in the main menu).</p>
          {/* Closes this window (via the store) and replays the whole tour and the first-time tips. */}
          {tourReady && (
            <Button
              variant="subtle"
              size="sm"
              leftSection={<IconRoute size={14} aria-hidden="true" />}
              onClick={restartTour}
            >
              Restart tour
            </Button>
          )}
          <Button
            variant="default"
            size="sm"
            disabled={!prev}
            leftSection={<IconArrowLeft size={14} aria-hidden="true" />}
            onClick={() => prev && openGuide(prev.id)}
          >
            Previous
          </Button>
          {next ? (
            <Button
              size="md"
              rightSection={<IconArrowRight size={14} aria-hidden="true" />}
              onClick={() => openGuide(next.id)}
            >
              Next: {next.title}
            </Button>
          ) : (
            <Button size="md" onClick={closeGuide}>
              Start playing
            </Button>
          )}
        </footer>
      </AppModal>
      {/* One mount for both entries: the menu button starts the same request. */}
      <TrainingGamePrompt />
    </>
  );
}

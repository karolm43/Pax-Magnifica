import { IconCircleCheck, IconPlayerPlay } from "@tabler/icons-react";
import { Button, buttonClass } from "@/ds";
import { TOUR_CHAPTERS, tourChapter, type TourChapterId } from "./tourSteps";
import { useTutorialStore } from "./tutorialStore";
import classes from "./TourChapterList.module.css";

/** Every chapter of the screen tour with a tick on the finished ones; a click plays the chapter. */
export function TourChapterList() {
  const done = useTutorialStore((s) => s.tourDone);
  const ready = useTutorialStore((s) => s.tourReady);
  const startTour = useTutorialStore((s) => s.startTour);
  return (
    <>
      {!ready && <p className={classes.note}>The tour runs in a game. Start or load one first.</p>}
      <ol className={classes.list} aria-label="Tour chapters">
        {TOUR_CHAPTERS.map((chapter) => {
          const finished = done.includes(chapter.id);
          return (
            <li key={chapter.id}>
              <button
                type="button"
                className={buttonClass("default", "sm", classes.chapter)}
                disabled={!ready}
                aria-label={`${chapter.title}${finished ? ", finished" : ""}`}
                aria-description={chapter.summary}
                onClick={() => startTour(chapter.id)}
              >
                {finished ? (
                  <IconCircleCheck size={16} className={classes.done} aria-hidden="true" />
                ) : (
                  <IconPlayerPlay size={16} aria-hidden="true" />
                )}
                <span className={classes.text}>
                  <b>{chapter.title}</b>
                  <small>{chapter.summary}</small>
                </span>
              </button>
            </li>
          );
        })}
      </ol>
    </>
  );
}

/** "Show me" under a guide chapter: the tour chapters that show it on screen. */
export function TourLinks({ tours }: { tours: TourChapterId[] }) {
  const ready = useTutorialStore((s) => s.tourReady);
  const startTour = useTutorialStore((s) => s.startTour);
  if (!ready) return null;
  return (
    <div className={classes.links} role="group" aria-label="Show me on the screen">
      {tours.map((id) => (
        <Button
          key={id}
          variant="default"
          size="xs"
          leftSection={<IconPlayerPlay size={14} aria-hidden="true" />}
          onClick={() => startTour(id)}
        >
          Show me: {tourChapter(id).title}
        </Button>
      ))}
    </div>
  );
}

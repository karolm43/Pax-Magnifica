import type { ReactNode } from "react";
import cx from "clsx";
import { proseClauseOf, timingWindowOf } from "@/shared/rulesText/timingSegments";
import classes from "./DetailsCard.module.css";

type Props = {
  title?: ReactNode;
  content: ReactNode;
};

/*
 * A string body: one paragraph per line, with every timing window in the dossier's own window
 * style - the section label's. A window printed on its own line gets the label itself; a timing
 * clause that opens its paragraph gets the label's ink in the body face (T-0232).
 */
function SectionText({ text, clauses }: { text: string; clauses: boolean }) {
  return (
    <>
      {text
        .split(/\n+/)
        .filter((line) => line.trim())
        .map((line, index) => {
          const window = timingWindowOf(line);
          if (window) {
            return (
              <p key={index} className={cx(classes.label, classes.windowLine)}>
                {window}
              </p>
            );
          }
          const clause = clauses ? proseClauseOf(line) : null;
          return (
            <p key={index} className={classes.text}>
              {clause ? (
                <>
                  <b className={classes.clause}>{clause}</b>
                  {line.trim().slice(clause.length)}
                </>
              ) : (
                line
              )}
            </p>
          );
        })}
    </>
  );
}

/**
 * A labelled block; the label speaks in the object's colour. A titled section already prints its
 * window in the label, so its prose stays prose; a section without a title (an ability, a
 * promissory note) reads the timing that opens its text as the window.
 */
function DetailsCardSection({ title, content }: Props) {
  return (
    <div className={classes.sec}>
      {title && <span className={classes.label}>{title}</span>}
      {typeof content === "string" ? (
        <SectionText text={content} clauses={!title} />
      ) : (
        content
      )}
    </div>
  );
}

export default DetailsCardSection;

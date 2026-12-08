import { Fragment } from "react";
import { rulesSegments } from "./timingSegments";

type Props = {
  /** Timing window from the component's own data field; dropped when the text prints it. */
  timing?: string | null;
  /** The printed rules text. */
  text?: string | null;
  /** Class of a window printed on its own line. */
  windowClassName?: string;
  /** Class of a timing clause that opens a paragraph and runs on in the same sentence. */
  clauseClassName?: string;
};

/**
 * Prints a rules text as prose runs with every timing window in the window style: the window on its
 * own line, and the clause that opens a paragraph. The header window is not printed again when the
 * text already contains it (T-0232).
 */
export function TimingText({ timing, text, windowClassName, clauseClassName }: Props) {
  const segments = rulesSegments(timing, text);
  if (!segments.length) return null;
  return (
    <>
      {segments.map((segment, index) => {
        if (segment.kind === "text") {
          return <Fragment key={index}>{segment.text}</Fragment>;
        }
        if (segment.kind === "clause") {
          // Inline: the sentence continues after the clause.
          return (
            <b key={index} className={clauseClassName ?? windowClassName}>
              {segment.text}
            </b>
          );
        }
        return (
          // The trailing space keeps the window and its effect apart when the caller prints the
          // window inline; a block window (the sheet) drops it.
          <b key={index} className={windowClassName}>
            {segment.text}
            {index === segments.length - 1 ? "" : " "}
          </b>
        );
      })}
    </>
  );
}

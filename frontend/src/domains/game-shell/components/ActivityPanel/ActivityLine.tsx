import type { Described } from "./describeActivity";
import classes from "./ActivityPanel.module.css";

/**
 * One activity entry's text: the headline plus its fact chips, in feed wording
 * (`describeActivity`). Shared by the Activity panel's rows and by
 * `RecentActivity`'s compact rows (T-0517), so both read an entry the same way;
 * each surface keeps its own frame around it (faction badge + time in the panel,
 * a plain list item in the short list).
 */
export function ActivityLine({ view }: { view: Described }) {
  return (
    <>
      <div className={classes.headline}>{view.headline}</div>
      {view.facts.length > 0 && (
        <div className={classes.facts}>
          {view.facts.map((fact) => (
            <span key={fact.key} className={classes.fact} data-tone={fact.tone}>
              {fact.text}
            </span>
          ))}
        </div>
      )}
    </>
  );
}

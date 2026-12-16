/**
 * "What's new" page (T-0483): route `/news`.
 *
 * Renders the player-facing changelog from `content/whatsNew` (newest first)
 * under the shared public-page shell. Opening the page marks everything as
 * seen in this browser, so the main menu stops flagging unseen news.
 * Entry links keep the `from=game` return context like the shell's own links.
 */
import { useEffect } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { WHATS_NEW_ENTRIES, formatWhatsNewDate, markWhatsNewSeen } from "@/content/whatsNew";
import { withReturnContext } from "@/domains/rules/topicHref";
import { PublicPageShell } from "./PublicPageShell";
import styles from "./NewsPage.module.css";

export function NewsPage() {
  const [searchParams] = useSearchParams();

  useEffect(() => {
    markWhatsNewSeen();
  }, []);

  return (
    <PublicPageShell title="What's new">
      <p className={styles.intro}>What changed for players, newest first.</p>
      <ol className={styles.entries}>
        {WHATS_NEW_ENTRIES.map((entry) => (
          <li key={entry.id}>
            <article>
              <h2>
                {entry.href ? (
                  <Link to={withReturnContext(entry.href, searchParams)}>{entry.title}</Link>
                ) : (
                  entry.title
                )}
              </h2>
              <time dateTime={entry.date}>{formatWhatsNewDate(entry.date)}</time>
              <p>{entry.body}</p>
            </article>
          </li>
        ))}
      </ol>
    </PublicPageShell>
  );
}

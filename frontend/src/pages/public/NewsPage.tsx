/**
 * "What's new" page shell (T-0480): route `/news`. The news content arrives
 * with T-0483; until then this is a plain placeholder under the shared shell.
 */
import { PublicPageShell } from "./PublicPageShell";

export function NewsPage() {
  return (
    <PublicPageShell title="What's new">
      <p>News and recent changes will appear here.</p>
    </PublicPageShell>
  );
}

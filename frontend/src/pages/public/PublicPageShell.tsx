/**
 * Shared shell for the public reference pages (T-0480): `/codex`, `/library`,
 * `/round` and `/news`, next to the existing `/rules`.
 *
 * The top bar carries the Back control (the rules browser's `ReturnControl`:
 * "Back to game" with `?from=game`, otherwise "Main menu") and links to the
 * other public pages, preserving the `from`/`game` return context the way
 * `topicHref` does for `/rules` topics. Page-specific content (T-0481..T-0483
 * fill the codex, round and news pages) lands in `children` under the title.
 */
import type { ReactNode } from "react";
import { Link, useLocation, useSearchParams } from "react-router-dom";
import { ReturnControl } from "@/domains/rules/components/ReturnControl";
import { withReturnContext } from "@/domains/rules/topicHref";
import { usePageThemeClass } from "@/hooks/usePageThemeClass";
import styles from "./PublicPageShell.module.css";

const PAGE_LINKS: { to: string; label: string }[] = [
  { to: "/codex", label: "Faction Codex" },
  { to: "/library", label: "Components" },
  { to: "/rules", label: "Rules" },
  { to: "/round", label: "How a round works" },
  { to: "/news", label: "What's new" },
];

export function PublicPageShell({
  title,
  children,
}: {
  title: string;
  children: ReactNode;
}) {
  const themeClassName = usePageThemeClass();
  const [searchParams] = useSearchParams();
  const { pathname } = useLocation();

  return (
    <div className={`${themeClassName} ${styles.root}`}>
      <header className={styles.topBar}>
        <ReturnControl />
        <nav className={styles.nav} aria-label="Public pages">
          {PAGE_LINKS.map((link) => {
            const active =
              pathname === link.to || pathname.startsWith(`${link.to}/`);
            return (
              <Link
                key={link.to}
                to={withReturnContext(link.to, searchParams)}
                className={`${styles.navLink} ${active ? styles.navLinkActive : ""}`}
                aria-current={active ? "page" : undefined}
              >
                {link.label}
              </Link>
            );
          })}
        </nav>
      </header>
      <main className={styles.main}>
        <h1 className={styles.title}>{title}</h1>
        {children}
      </main>
    </div>
  );
}

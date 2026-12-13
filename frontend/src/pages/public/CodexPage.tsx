/**
 * Faction Codex page shell (T-0480): routes `/codex` and `/codex/:faction`.
 * The codex content and look arrive with T-0481; until then the requested
 * faction (when the URL names one) is shown as a plain placeholder line.
 */
import { useParams } from "react-router-dom";
import { PublicPageShell } from "./PublicPageShell";

export function CodexPage() {
  const { faction } = useParams<{ faction?: string }>();
  return (
    <PublicPageShell title="Faction Codex">
      {faction ? (
        <p>The codex entry for “{faction}” is being prepared.</p>
      ) : (
        <p>Every faction up close — abilities, leaders, technology and lore — is being prepared.</p>
      )}
    </PublicPageShell>
  );
}

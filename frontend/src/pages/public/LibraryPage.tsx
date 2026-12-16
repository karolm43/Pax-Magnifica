/**
 * The components encyclopedia as a shareable page (T-0480): routes
 * `/library`, `/library/:section` and `/library/:section/:id`.
 *
 * The section (and the selected faction) come from the URL, and choosing them
 * in the body writes them back with a history-replacing navigation, so a link
 * like `/library/relics/the-obsidian` or `/library/factions/hacan` opens the
 * library already on that section and selection. The body itself is the same
 * `ComponentsLibraryBody` the modal renders; "Try it" goes straight to the game.
 */
import { useNavigate, useParams, useSearchParams } from "react-router-dom";
import { useFactions } from "@/api/useNewGame";
import { firstVariant, groupByExpansion } from "@/domains/setup/factionVariants";
import styles from "@/domains/library/ComponentsLibrary.module.css";
import {
  ComponentsLibraryBody,
  normalizeLibrarySection,
  type SectionId,
} from "@/domains/library/ComponentsLibraryBody";
import { withReturnContext } from "@/domains/rules/topicHref";
import { PublicPageShell } from "./PublicPageShell";

export function LibraryPage() {
  const { section: sectionParam, id } = useParams<{ section?: string; id?: string }>();
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();

  const section: SectionId = normalizeLibrarySection(sectionParam) ?? "factions";
  const { data: factions } = useFactions();
  const first = !id && section === "factions" && factions
    ? groupByExpansion([...factions].sort((a, b) => a.name.localeCompare(b.name)))[0]?.entries[0]
    : undefined;
  const defaultId = first?.kind === "family" ? firstVariant(first.family) : first?.faction.id;
  const selectedFactionId = section === "factions" ? (id ?? defaultId ?? null) : undefined;

  const goToSection = (next: SectionId) => {
    // The `:id` belongs to the current section only: keep it when the user
    // re-clicks the section they are on, never carry a deck card id into
    // Factions (or a faction id into a deck) as if it meant the same thing.
    const path =
      next === section && id
        ? `/library/${next}/${encodeURIComponent(id)}`
        : `/library/${next}`;
    navigate(withReturnContext(path, searchParams), { replace: true });
  };

  /** The user edited the deck search: the URL `:id` no longer describes it, so drop it. */
  const clearDeckId = () => {
    if (!id) return;
    navigate(withReturnContext(`/library/${section}`, searchParams), { replace: true });
  };

  const goToFaction = (factionId: string | null) => {
    if (!factionId) return;
    navigate(
      withReturnContext(`/library/factions/${encodeURIComponent(factionId)}`, searchParams),
      { replace: true },
    );
  };

  return (
    <PublicPageShell title="Components library">
      <div className={styles.page}>
        <ComponentsLibraryBody
          variant="page"
          section={section}
          onSectionChange={goToSection}
          initialId={id ?? null}
          selectedFactionId={selectedFactionId}
          onSelectedFactionIdChange={goToFaction}
          onDeckQueryEdit={clearDeckId}
        />
      </div>
    </PublicPageShell>
  );
}

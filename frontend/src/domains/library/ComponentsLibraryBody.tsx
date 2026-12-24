/*
 * Body of the game components library (T-0480): every faction, strategy cards,
 * generic technologies, units and the COMPLETE decks (action, agenda, objectives,
 * relics, exploration, promissory notes) — outside a game, with no game state.
 *
 * Split from the modal shell so the same body renders inside `ComponentsLibrary`
 * (the AppModal in games/menus) and as the shareable `/library` page
 * (`frontend/src/pages/public/LibraryPage.tsx`), which seeds the section and
 * selection from the URL and syncs them back.
 *
 * Reuse (CLAUDE.md "Spójność"): faction = `FactionSummary` from setup, decks =
 * `CardPoolBrowser` (the same as clicking a deck back in game), technologies =
 * `TechCard`, strategy cards =
 * `StrategyCardDetailsCard`, units = `UnitDetailsCard`.
 */
import { useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { Alert, Button, PaxIcon, Text, TextInput, ToggleChip } from "@/ds";
import { useContentSetVariantData } from "@/api/useContentSetVariantData";
import { useFactions, type FactionInfo } from "@/api/useNewGame";
import { PAX_VERSION_LABEL } from "@/entities/data/officialSources";
import { withVariant, variantData } from "@/entities/lookup/variantData";
import { useSettingsStore } from "@/state/appStore";
import { CircularFactionIcon } from "@/shared/ui/CircularFactionIcon/CircularFactionIcon";
import { FactionSummary } from "@/domains/setup/FactionSummary";
import {
  familyOfVariant,
  firstVariant,
  groupByExpansion,
  VARIANT_FAMILIES,
  VARIANT_LABEL,
  type FactionListEntry,
} from "@/domains/setup/factionVariants";
import { CardPoolBrowser } from "@/domains/cards/components/CardPoolBrowser/CardPoolBrowser";
import {
  actionCardPool,
  agendaPool,
  explorationPool,
  genericPromissoryPool,
  publicObjectivePool,
  relicPool,
  secretObjectivePool,
  type PoolEntry,
  type PoolGroup,
} from "@/domains/cards/model/cardPoolBrowser";
import {
  fetchLabIndex,
  loadLab,
  openLabGame,
  type LabIndex,
} from "./labApi";
import { TechCard } from "@/domains/cards/components/TechCard/TechCard";
import { genericTechs } from "@/domains/technology/tableTechs";
import { StrategyCardDetailsCard } from "@/domains/cards/components/StrategyCardDetailsCard";
import { UnitDetailsCard } from "@/domains/cards/components/UnitDetailsCard";
import styles from "./ComponentsLibrary.module.css";

type DeckSectionId =
  | "action"
  | "agenda"
  | "public"
  | "secret"
  | "relic"
  | "exploration"
  | "promissory";
export type SectionId = "factions" | "strategy" | "tech" | "units" | DeckSectionId;

/** Every library section id, in navigation order (also the `/library/:section` values). */
export const LIBRARY_SECTION_IDS: SectionId[] = [
  "factions",
  "strategy",
  "tech",
  "units",
  "action",
  "agenda",
  "public",
  "secret",
  "relic",
  "exploration",
  "promissory",
];

/** Plural URL spellings accepted for a section (`/library/relics/...`). */
const SECTION_ALIASES: Record<string, SectionId> = {
  actions: "action",
  agendas: "agenda",
  relics: "relic",
  technologies: "tech",
};

/**
 * Resolves a `/library/:section` URL value to a section id, or `null` when it
 * names none (the page then falls back to the default section).
 */
export function normalizeLibrarySection(value: string | null | undefined): SectionId | null {
  if (!value) return null;
  const candidate = SECTION_ALIASES[value] ?? value;
  return (LIBRARY_SECTION_IDS as string[]).includes(candidate)
    ? candidate
    : null;
}

/** Talie: pula kart z danych statycznych (aktywne źródła + moduły wariantów). */
const DECKS: Record<DeckSectionId, () => PoolGroup[]> = {
  action: actionCardPool,
  agenda: agendaPool,
  public: () => [...publicObjectivePool(1), ...publicObjectivePool(2)],
  secret: secretObjectivePool,
  relic: relicPool,
  exploration: () =>
    (["Cultural", "Industrial", "Hazardous", "Frontier"] as const).flatMap((t) =>
      explorationPool(t),
    ),
  promissory: genericPromissoryPool,
};

const NAV: { group: string; items: { id: SectionId; label: string }[] }[] = [
  { group: "Empires", items: [{ id: "factions", label: "Factions" }] },
  {
    group: "Table",
    items: [
      { id: "strategy", label: "Strategy cards" },
      { id: "tech", label: "Technologies" },
      { id: "units", label: "Units" },
    ],
  },
  {
    group: "Decks",
    items: [
      { id: "action", label: "Action cards" },
      { id: "agenda", label: "Agendas" },
      { id: "public", label: "Public objectives" },
      { id: "secret", label: "Secret objectives" },
      { id: "relic", label: "Relics" },
      { id: "exploration", label: "Exploration" },
      { id: "promissory", label: "Promissory notes" },
    ],
  },
];

/** Jednostki ogólne (wersje bazowe; ulepszenia są w Technologiach i na karcie jednostki). */
const GENERIC_UNITS = [
  "fighter",
  "infantry",
  "destroyer",
  "cruiser",
  "carrier",
  "dreadnought",
  "warsun",
  "pds",
  "spacedock",
];

const STRATEGY_INITIATIVES = [1, 2, 3, 4, 5, 6, 7, 8];

/** Liczba FIZYCZNYCH kart w grupach (sumuje kopie). */
function cardCount(groups: PoolGroup[]): number {
  return groups.reduce(
    (sum, g) => sum + g.entries.reduce((n, e) => n + (e.copies ?? 1), 0),
    0,
  );
}

/** Filtr talii po nazwie, tekście i metadanych karty. */
function filterGroups(groups: PoolGroup[], query: string): PoolGroup[] {
  const q = query.trim().toLowerCase();
  if (!q) return groups;
  return groups.map((g) => ({
    ...g,
    entries: g.entries.filter((e) =>
      [e.name, e.alias, e.text, e.meta ?? ""].some((part) =>
        part.toLowerCase().includes(q),
      ),
    ),
  }));
}

/**
 * The card's lab component key (`"<category>:<id>"`): the pool's own variant category (the same
 * pair `PaxCardMark` reads) plus the card alias. `null` when the pool names no category.
 */
function labComponentKey(entry: PoolEntry): string | null {
  return entry.paxCategory ? `${entry.paxCategory}:${entry.alias}` : null;
}

/**
 * The card lab index, fetched once each time the library opens. A missing lab (no folder built)
 * or a failed request leaves it `null`: no buttons, the library looks exactly as it does today.
 */
function useLabIndex(): LabIndex | null {
  const [index, setIndex] = useState<LabIndex | null>(null);
  useEffect(() => {
    let live = true;
    fetchLabIndex()
      .then((loaded) => {
        if (live) setIndex(loaded);
      })
      .catch((error: unknown) => {
        // No lab (or no server): no buttons, no error UI - the library stays a plain catalogue.
        console.warn("Card lab index unavailable:", error);
      });
    return () => {
      live = false;
    };
  }, []);
  return index;
}

/** "Try it" on one card: load that card's save, then open the table as the seat that must act. */
export function LabAction({
  componentKey,
  label,
  onClose,
  onError,
  size = "xs",
}: {
  componentKey: string;
  label: string;
  onClose: () => void;
  /** Why the load failed (the server's own message: 403 non-host, 404, 409 network, 422). */
  onError: (message: string | null) => void;
  /** Button size; the library chips stay `xs`, the codex page passes `sm`. */
  size?: "xs" | "sm" | "md" | "lg";
}) {
  const [loading, setLoading] = useState(false);
  return (
    <Button
      size={size}
      variant="light"
      loading={loading}
      aria-label={label}
      onClick={() => {
        setLoading(true);
        onError(null);
        void loadLab(componentKey)
          .then(({ seat }) => {
            onClose();
            openLabGame(seat);
          })
          .catch((error: unknown) => {
            // Keep the library open and say what the server refused (not just the console).
            setLoading(false);
            onError(error instanceof Error ? error.message : String(error));
          });
      }}
    >
      Try it
    </Button>
  );
}

/** A card the lab has no save for: a quiet line, so the gap is visible without an empty slot. */
function LabHint() {
  return (
    <Text size="xs" c="dimmed">
      No scenario yet
    </Text>
  );
}

function SectionHead({ title, hint }: { title: string; hint: string }) {
  return (
    <header className={styles.sectionHead}>
      <h2 className={styles.sectionTitle}>{title}</h2>
      <p className={styles.sectionHint}>{hint}</p>
    </header>
  );
}

/** Frakcje: lista wg dodatków (jak w kreatorze) + pełny opis frakcji obok. */
function FactionsSection({
  pax,
  labIndex,
  onClose,
  onLabError,
  initialId,
  selectedId: controlledSelectedId,
  onSelectedIdChange,
}: {
  pax: boolean;
  labIndex: LabIndex | null;
  onClose: () => void;
  onLabError: (message: string | null) => void;
  /** Faction preselected from the URL (`/library/factions/:id`), uncontrolled use only. */
  initialId?: string | null;
  /** Controlled selection (the `/library` page owns the URL). */
  selectedId?: string | null;
  onSelectedIdChange?: (id: string | null) => void;
}) {
  const { data: factions = [], isLoading, isError } = useFactions();
  const [query, setQuery] = useState("");
  const [uncontrolledSelectedId, setUncontrolledSelectedId] = useState<string | null>(
    initialId ?? null,
  );
  const selectedId = controlledSelectedId !== undefined ? controlledSelectedId : uncontrolledSelectedId;
  const setSelectedId = (id: string | null) => {
    if (controlledSelectedId === undefined) setUncontrolledSelectedId(id);
    onSelectedIdChange?.(id);
  };

  // A faction component the lab has a save for: its "Try it" goes under the chip. No save means
  // no action (and no "no scenario yet" hint): the faction preview stays as quiet as it is today.
  const componentAction = useMemo(() => {
    if (!labIndex) return undefined;
    return (category: string, id: string) => {
      const componentKey = `${category}:${id}`;
      if (!(componentKey in labIndex)) return null;
      return (
        <LabAction
          componentKey={componentKey}
          label={`Try it: ${id}`}
          onClose={onClose}
          onError={onLabError}
        />
      );
    };
  }, [labIndex, onClose, onLabError]);

  // PAX may change a faction's own record (name, component lists). The variant payload is a
  // dependency so the list picks it up the moment the content set is applied.
  const factionVariants = variantData().entries.factions;
  const paxFactions = useMemo(
    () => factions.map((f) => withVariant("factions", f.id, f) ?? f),
    [factions, factionVariants],
  );

  const sections = useMemo(() => {
    const q = query.trim().toLowerCase();
    const sorted = [...paxFactions]
      .sort((a, b) => a.name.localeCompare(b.name))
      .filter((f) => !q || f.name.toLowerCase().includes(q) || f.id.includes(q));
    return groupByExpansion(sorted);
  }, [paxFactions, query]);

  const byId = useMemo(
    () => new Map(paxFactions.map((f) => [f.id, f])),
    [paxFactions],
  );
  const selected: FactionInfo | null =
    (selectedId ? byId.get(selectedId) : null) ?? null;

  const family = selectedId ? familyOfVariant(selectedId) : null;
  const variantSwitch =
    family && selectedId
      ? {
          variants: (VARIANT_FAMILIES[family] ?? []).map((id) => ({
            id,
            label: VARIANT_LABEL[id] ?? id,
          })),
          currentId: selectedId,
          onSelect: setSelectedId,
        }
      : undefined;

  const renderEntry = (entry: FactionListEntry) => {
    const id = entry.kind === "family" ? firstVariant(entry.family) : entry.faction.id;
    const label = entry.kind === "family" ? entry.label : entry.faction.name;
    const active =
      selectedId !== null &&
      (entry.kind === "family"
        ? familyOfVariant(selectedId) === entry.family
        : selectedId === id);
    return (
      <button
        key={entry.kind === "family" ? entry.family : id}
        type="button"
        role="option"
        aria-selected={active}
        className={`${styles.factionItem} ${active ? styles.factionItemActive : ""}`}
        onClick={() => setSelectedId(id)}
      >
        <CircularFactionIcon faction={id} size={22} />
        <span>{label}</span>
      </button>
    );
  };

  return (
    <div className={styles.factions}>
      <div className={styles.factionList}>
        <TextInput
          placeholder="Search factions…"
          aria-label="Search factions"
          value={query}
          onChange={(e) => setQuery(e.currentTarget.value)}
        />
        {isLoading && <p className={styles.empty}>Loading factions…</p>}
        {isError && <p className={styles.empty}>Failed to load factions from the server.</p>}
        <div role="listbox" aria-label="Factions" className={styles.factionScroll}>
          {sections.map((section) => (
            <div key={section.group} role="group" aria-label={section.label}>
              <div className={styles.factionGroup}>{section.label}</div>
              {section.entries.map(renderEntry)}
            </div>
          ))}
        </div>
      </div>
      <div className={styles.factionDetail} key={selected?.id ?? "none"}>
        <FactionSummary
          faction={selected}
          variantSwitch={variantSwitch}
          pax={pax}
          keepDetailsOpen
          componentAction={componentAction}
        />
      </div>
    </div>
  );
}

/**
 * One deck of the library. A deck the card lab covers shows, per card, either a "Try it" (that
 * component has a saved game) or a quiet "no scenario yet" line (no flow scenario yet). A deck
 * with no lab saves at all keeps its old look: no action row, and no hint under every card.
 */
/** A URL `:id` as a deck search: slugs read as names (`the-obsidian` → `the obsidian`). */
function deckQueryForId(initialId: string | null | undefined): string {
  return initialId?.replace(/-/g, " ") ?? "";
}

function DeckSection({
  id,
  title,
  pax,
  labIndex,
  onClose,
  onLabError,
  initialId,
  onQueryEdit,
}: {
  id: DeckSectionId;
  title: string;
  pax: boolean;
  labIndex: LabIndex | null;
  onClose: () => void;
  onLabError: (message: string | null) => void;
  /** Card preselected from the URL (`/library/:section/:id`): seeds the deck search (slugs read as names). */
  initialId?: string | null;
  /** The user edited the search: the host drops the URL `:id` (the `/library` page). */
  onQueryEdit?: () => void;
}) {
  const groups = useMemo(() => DECKS[id](), [id, pax]);
  const [query, setQuery] = useState(() => deckQueryForId(initialId));
  // Follow external `:id` changes (a shared link, back/forward) while staying
  // mounted in the same section; a disappearance caused by the user's own edit
  // (the host clears `:id`, see onChange) must not wipe what they just typed.
  const appliedId = useRef<string | null>(initialId ?? null);
  const userEditedIds = useRef<Set<string>>(new Set());
  useEffect(() => {
    const nextId = initialId ?? null;
    if (nextId === appliedId.current) return;
    if (appliedId.current === null || !userEditedIds.current.has(appliedId.current)) {
      setQuery(deckQueryForId(nextId));
    }
    appliedId.current = nextId;
  }, [initialId]);
  const visible = filterGroups(groups, query);
  const shown = cardCount(visible);
  const deckCovered = useMemo(
    () =>
      labIndex !== null &&
      groups.some((group) =>
        group.entries.some((entry) => {
          const key = labComponentKey(entry);
          return key !== null && key in labIndex;
        }),
      ),
    [groups, labIndex],
  );
  const renderActions = useMemo(() => {
    if (!labIndex || !deckCovered) return undefined;
    return (entry: PoolEntry) => {
      const componentKey = labComponentKey(entry);
      return componentKey && labIndex[componentKey] ? (
        <LabAction
          componentKey={componentKey}
          label={`Try it: ${entry.name}`}
          onClose={onClose}
          onError={onLabError}
        />
      ) : (
        <LabHint />
      );
    };
  }, [deckCovered, labIndex, onClose, onLabError]);
  return (
    <>
      <SectionHead
        title={title}
        hint={`${cardCount(groups)} cards in the deck. Copies of the same card are shown once with a ×N count.`}
      />
      <TextInput
        className={styles.search}
        placeholder={`Search ${title.toLowerCase()}…`}
        aria-label={`Search ${title.toLowerCase()}`}
        value={query}
        onChange={(e) => {
          setQuery(e.currentTarget.value);
          if (initialId) {
            userEditedIds.current.add(initialId);
            onQueryEdit?.();
          }
        }}
      />
      {shown === 0 ? (
        <p className={styles.empty}>No cards match “{query}”.</p>
      ) : (
        <CardPoolBrowser groups={visible} renderActions={renderActions} />
      )}
    </>
  );
}

function SectionBody({
  id,
  label,
  pax,
  labIndex,
  onClose,
  onLabError,
  initialId,
  selectedFactionId,
  onSelectedFactionIdChange,
  onDeckQueryEdit,
}: {
  id: SectionId;
  label: string;
  pax: boolean;
  labIndex: LabIndex | null;
  onClose: () => void;
  onLabError: (message: string | null) => void;
  /** URL selection (`/library/:section/:id`): faction preselection or deck search seed. */
  initialId?: string | null;
  selectedFactionId?: string | null;
  onSelectedFactionIdChange?: (id: string | null) => void;
  onDeckQueryEdit?: () => void;
}): ReactNode {
  switch (id) {
    case "factions":
      return (
        <>
          <SectionHead
            title="Factions"
            hint="Every playable faction: abilities, technologies, leaders, units, promissory note and starting setup."
          />
          <FactionsSection
            pax={pax}
            labIndex={labIndex}
            onClose={onClose}
            onLabError={onLabError}
            initialId={initialId}
            selectedId={selectedFactionId}
            onSelectedIdChange={onSelectedFactionIdChange}
          />
        </>
      );
    case "strategy":
      return (
        <>
          <SectionHead
            title="Strategy cards"
            hint="Primary ability for the player who holds the card, secondary for everyone else (costs a strategy token)."
          />
          <div className={styles.cardGrid}>
            {STRATEGY_INITIATIVES.map((n) => (
              <StrategyCardDetailsCard key={n} initiative={n} fluid />
            ))}
          </div>
        </>
      );
    case "tech":
      return (
        <>
          <SectionHead
            title="Technologies"
            hint="Generic technologies by colour, then unit upgrades. Faction technologies are listed under each faction."
          />
          <div className={styles.cardGrid}>
            {genericTechs().map((tech) => (
              <TechCard key={tech.id} techId={tech.id} fluid />
            ))}
          </div>
        </>
      );
    case "units":
      return (
        <>
          <SectionHead
            title="Units"
            hint="Base units every faction starts with. Faction units (flagship, mech, special units) are listed under each faction."
          />
          <div className={styles.unitGrid}>
            {GENERIC_UNITS.map((unitId) => (
              <UnitDetailsCard key={unitId} unitId={unitId} />
            ))}
          </div>
        </>
      );
    default:
      return (
        <DeckSection
          key={id}
          id={id}
          title={label}
          pax={pax}
          labIndex={labIndex}
          onClose={onClose}
          onLabError={onLabError}
          initialId={initialId}
          onQueryEdit={onDeckQueryEdit}
        />
      );
  }
}

export type ComponentsLibraryBodyProps = {
  /** Section preselected at mount (`/library/:section`), uncontrolled use only. */
  initialSection?: string | null;
  /** Selection preselected at mount (`/library/:section/:id`), uncontrolled use only. */
  initialId?: string | null;
  /** Controlled section (the `/library` page owns the URL and syncs it back). */
  section?: SectionId;
  onSectionChange?: (section: SectionId) => void;
  /** Controlled selected faction (the `/library/factions/:id` page owns the URL). */
  selectedFactionId?: string | null;
  onSelectedFactionIdChange?: (id: string | null) => void;
  /** The user edited a deck search: the page drops its `:id` from the URL. */
  onDeckQueryEdit?: () => void;
  /** Closes the host (modal close; a no-op on the page, where "Try it" reloads into the game). */
  onClose?: () => void;
  /** `"page"` loosens the fixed modal height so the page scrolls instead. */
  variant?: "modal" | "page";
};

/**
 * The library body shared by the modal (`ComponentsLibrary`) and the `/library`
 * page. The modal shell mounts it only while open, so its PAX hook — which
 * writes the module variant payload — never runs from a closed window and
 * clears a payload some other surface applied; being mounted per open also
 * re-reads `paxDefault` every time. The page mounts it per route instead.
 */
export function ComponentsLibraryBody({
  initialSection,
  initialId,
  section: controlledSection,
  onSectionChange,
  selectedFactionId,
  onSelectedFactionIdChange,
  onDeckQueryEdit,
  onClose = () => undefined,
  variant = "modal",
}: ComponentsLibraryBodyProps) {
  const [uncontrolledSection, setUncontrolledSection] = useState<SectionId>(
    () => normalizeLibrarySection(initialSection) ?? "factions",
  );
  const section = controlledSection ?? uncontrolledSection;
  const setSection = (next: SectionId) => {
    if (controlledSection === undefined) setUncontrolledSection(next);
    onSectionChange?.(next);
  };
  // PAX 1.0 starts at the menu default; the chip switches the whole library to the content set.
  const [pax, setPax] = useState(
    () => useSettingsStore.getState().settings.paxDefault,
  );
  const { loading } = useContentSetVariantData(pax);
  // The card lab index: one request per open, so a fresh `tests.lab_build` shows up next time.
  const labIndex = useLabIndex();
  // Why the last "Try it" failed (the server's message); cleared by the next attempt.
  const [labError, setLabError] = useState<string | null>(null);
  const counts = useMemo(() => {
    const result: Partial<Record<SectionId, number>> = {};
    for (const id of Object.keys(DECKS) as DeckSectionId[]) {
      result[id] = cardCount(DECKS[id]());
    }
    return result;
  }, [pax, loading]);
  const label =
    NAV.flatMap((g) => g.items).find((item) => item.id === section)?.label ?? "";

  return (
    <>
      <div className={styles.libraryBar}>
        <ToggleChip
          checked={pax}
          onChange={(event) => setPax(event.currentTarget.checked)}
          label={
            <>
              <PaxIcon size={14} /> {PAX_VERSION_LABEL}
            </>
          }
        />
      </div>
      <div className={`${styles.layout} ${variant === "page" ? styles.layoutPage : ""}`}>
        <nav className={styles.nav} aria-label="Component categories">
          {NAV.map((group) => (
            <div key={group.group} className={styles.navGroup}>
              <span className={styles.navGroupLabel}>{group.group}</span>
              {group.items.map((item) => (
                <button
                  key={item.id}
                  type="button"
                  aria-current={section === item.id ? "page" : undefined}
                  className={`${styles.navItem} ${section === item.id ? styles.navItemActive : ""}`}
                  onClick={() => setSection(item.id)}
                >
                  <span>{item.label}</span>
                  {counts[item.id] !== undefined && (
                    <span className={styles.navCount}>{counts[item.id]}</span>
                  )}
                </button>
              ))}
            </div>
          ))}
        </nav>
        <div className={styles.content}>
          {labError && (
            <Alert
              color="red"
              title="Cannot open that scenario"
              withCloseButton
              onClose={() => setLabError(null)}
            >
              {labError}
            </Alert>
          )}
          {loading && (
            // Keep the section mounted while the payload lands: the selected faction and an
            // open component detail survive the toggle (user report 2026-12-07).
            <p className={styles.empty} role="status">
              Loading PAX components…
            </p>
          )}
          <SectionBody
            id={section}
            label={label}
            pax={pax}
            labIndex={labIndex}
            onClose={onClose}
            onLabError={setLabError}
            initialId={initialId}
            selectedFactionId={selectedFactionId}
            onSelectedFactionIdChange={onSelectedFactionIdChange}
            onDeckQueryEdit={onDeckQueryEdit}
          />
        </div>
      </div>
    </>
  );
}

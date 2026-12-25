// Podgląd wybranej frakcji na ekranie setupu (faction summary).
//
// Panel środkowy sceny: prosty nagłówek (lokalna ikona frakcji + nazwa + złożoność) oraz
// bogate dane — zdolności, przełom (breakthrough), technologie frakcyjne, liderzy, weksel,
// WSZYSTKIE jednostki frakcyjne, dane startu z PEŁNYMI nazwami i planety z resource/influence.
//
// Portret POSTACI + lore żyją w `FactionBackdrop.tsx` (warstwy sceny rysowane przez
// `Step_Faction`). `FactionSummary` zgłasza tylko, KTÓRĄ frakcję pokazać na scenie
// (`onActiveFactionChange`) — bo widok pochodnej (Obsidian) zmienia aktywną frakcję.
//
// Edge-case Firmament → Obsidian: Obsidian to „druga frakcja" Firmamentu (rozwinięcie),
// niewybieralna przy setupie, ale wchodząca do gry przez akcję Firmamentu. Dla Firmamentu
// pokazujemy przycisk „View Obsidian", który dociąga i renderuje summary Obsidiana
// (osobny endpoint /factions/{id}).
//
// Reużywa komponenty panelu gracza (`Ability`, `Tech`, `LeaderChip`, `PromissoryNote`,
// `Breakthrough`, `UnitDetailsCard`) — identyfikatory rozwiązywane po danych AsyncTI4,
// spójnie z grą. Działa na etapie setupu (hooki stanu gry degradują do undefined).

import { useEffect, useMemo, useState } from "react";
import { Button, Stack, Text } from "@/ds";
import {
  IconArrowLeft,
  IconCards,
  IconChevronRight,
} from "@tabler/icons-react";
import { type FactionInfo, useFaction } from "@/api/useNewGame";
import { SmoothPopover } from "@/shared/ui/SmoothPopover";
import { Ability } from "@/domains/player/components/Ability";
import { Tech } from "@/domains/player/components/Tech";
import { LeaderChip } from "@/domains/player/components/Leader/LeaderChip";
import { PromissoryNote } from "@/domains/player/components/PromissoryNote";
import { Breakthrough } from "@/domains/player/components/Breakthrough/Breakthrough";
import { UnitDetailsCard } from "@/domains/cards/components/UnitDetailsCard/UnitDetailsCard";
import { PlanetDetailsCard } from "@/domains/cards/components/PlanetDetailsCard";
import { Unit } from "@/shared/ui/Unit";
import { DetailsCard } from "@/shared/ui/DetailsCard";
import { getFactionImage } from "@/entities/lookup/factions";
import { getLeaderById } from "@/entities/lookup/leaders";
import { getUnitData } from "@/entities/lookup/units";
import { getAbility } from "@/entities/lookup/abilities";
import { getColorAlias } from "@/entities/lookup/colors";
import { getTechData } from "@/entities/lookup/tech";
import { getPlanetData } from "@/entities/lookup/planets";
import { getBreakthroughData } from "@/entities/lookup/breakthroughs";
import { promissoryNotes as officialPromissoryNotes } from "@/entities/data/promissoryNotes";
import type {
  Ability as AbilityData,
  Breakthrough as BreakthroughData,
  LeaderData,
  Planet as PlanetData,
  PromissoryNote as PromissoryNoteData,
  Tech as TechData,
  Unit as UnitData,
} from "@/entities/data/types";
import {
  variantData,
  withVariant,
  type VariantCategory,
} from "@/entities/lookup/variantData";
import { PaxCardMark } from "@/shared/ui/PaxCardMark";
import { useDisclosure } from "@/hooks/useDisclosure";
import {
  deferredStartingTechNotice,
  hasDeferredStartingTech,
} from "./deferredTech";
import { breakthroughComponents } from "./breakthroughComponents";
import {
  type FactionComponent,
  factionComponentPlanets,
  factionComponents,
} from "./factionComponents";
import { assetUrl } from "@/shared/assets/resolveAsset";
import { CardLore } from "@/shared/ui/DetailsCard/CardLore";
import styles from "./FactionSummary.module.css";

/** Kolejność slotów liderów — jak w panelu gracza (agent → commander → hero). */
const LEADER_ORDER = ["agent", "commander", "hero"] as const;

/**
 * Lookup resolver for a faction's components. The default is the official
 * lookups (every existing caller stays unchanged); the Codex passes a
 * Discordant Stars catalog for a DS faction so DS ids resolve only on that
 * page and never through the global `entities/lookup/*` maps (T-0677).
 */
export interface FactionCatalog {
  getAbility(id: string): AbilityData | undefined;
  getLeader(id: string): LeaderData | undefined;
  getTech(id: string): TechData | undefined;
  getUnit(id: string): UnitData | undefined;
  getPlanet(id: string): PlanetData | undefined;
  getPromissoryNote(id: string): PromissoryNoteData | undefined;
  getBreakthrough(id: string): BreakthroughData | undefined;
}

const officialNotesByAlias = new Map(
  officialPromissoryNotes
    .filter((note) => !note.homebrewReplacesID)
    .map((note) => [note.alias, note]),
);

/** Official-only resolver: the default for every caller outside the DS Codex. */
export const officialFactionCatalog: FactionCatalog = {
  getAbility,
  getLeader: getLeaderById,
  getTech: getTechData,
  getUnit: getUnitData,
  getPlanet: getPlanetData,
  getPromissoryNote: (id) =>
    withVariant("promissory_notes", id, officialNotesByAlias.get(id)),
  getBreakthrough: getBreakthroughData,
};

/**
 * Mapa „frakcja → jej frakcja pochodna" (rozwinięcie, osobny komplet komponentów).
 * Jedyny przypadek: Firmament → Obsidian (Thunder's Edge). Obsidian nie jest wybieralny,
 * ale gracz może go podejrzeć. Rozszerzalna, gdyby doszły kolejne takie pary.
 */
const DERIVED_FACTION: Record<string, string> = {
  firmament: "obsidian",
};

/** Usuwa końcówkę poziomu z nazwy jednostki bazowej („Carrier I" → „Carrier"). */
function cleanUnitName(name: string): string {
  return name.replace(/\s+I$/i, "").trim();
}

/**
 * Rozwiązuje typ floty startowej (`base_type`, np. „flagship") na konkretną jednostkę
 * frakcji, jeśli frakcja ma swój wariant tego typu (np. Nomad „Memoria", Argent „Quetzecoatl").
 * Dzięki temu flota startowa pokazuje nazwę/sprite jednostki frakcyjnej zamiast
 * generycznego „Factionless Flagship".
 *
 * Dopasowanie po `baseType` wśród jednostek frakcyjnych (`faction.units`) — preferuje
 * wariant BAZOWY (bez `upgradesFromUnitId`), bo na starcie gracz ma pierwszy poziom.
 * Gdy frakcja nie ma własnego wariantu danego typu, zwraca generyczny `base_type`.
 */
function resolveFleetUnitId(
  baseType: string,
  factionUnitIds: string[],
  catalog: FactionCatalog,
): string {
  const candidates = factionUnitIds
    .map((id) => catalog.getUnit(id))
    .filter(
      (u) =>
        u !== undefined && u.faction !== undefined && u.baseType === baseType,
    );
  if (candidates.length === 0) return baseType;
  const base = candidates.find((u) => !u!.upgradesFromUnitId);
  return (base ?? candidates[0])!.id;
}

/** Pełna nazwa typu jednostki po `base_type` — wariant frakcyjny, jeśli istnieje. */
function unitTypeName(
  baseType: string,
  factionUnitIds: string[],
  catalog: FactionCatalog,
): string {
  const data = catalog.getUnit(
    resolveFleetUnitId(baseType, factionUnitIds, catalog),
  );
  return data ? cleanUnitName(data.name) : baseType;
}

/** Sekcja summary z nagłówkiem i treścią. */
function Section({
  title,
  children,
}: {
  title: string;
  children: React.ReactNode;
}) {
  return (
    <div className={styles.section}>
      <Text className={styles.sectionTitle}>{title}</Text>
      <div className={styles.sectionBody}>{children}</div>
    </div>
  );
}

/** An ability in one paragraph: what always holds, then "timing: effect". */
function abilityText(ability: AbilityData | undefined): string {
  return [
    ability?.permanentEffect,
    [ability?.window, ability?.windowEffect].filter(Boolean).join(" "),
  ]
    .filter(Boolean)
    .join("\n");
}

/** A chip with its rules text beside it (`withTexts`); the chip still opens the full card. */
function Fact({
  text,
  children,
}: {
  text?: string | null | false;
  children: React.ReactNode;
}) {
  if (!text) return children;
  return (
    <div className={styles.fact}>
      {children}
      <p className={styles.factText}>{text}</p>
    </div>
  );
}

/**
 * A faction component chip with the PAX mark pinned to its top-right corner when the PAX
 * content set changed that component (T-0183). The shared chips stay untouched, so the mark
 * shows only in the faction preview, where "what does PAX change for this faction" is the
 * question. Without a variant entry `PaxCardMark` renders nothing and the wrapper is inert.
 *
 * `data-detail` marks the chips whose detail the Components library keeps open across a
 * content-set change; the category and id are the component's identity in both sets.
 */
function PaxTagged({
  category,
  id,
  action,
  children,
}: {
  category: VariantCategory;
  id: string;
  /** The card lab's action under the chip (the library); absent in the setup wizard. */
  action?: React.ReactNode;
  children: React.ReactNode;
}) {
  return (
    <span
      className={styles.paxTagged}
      {...(isDetailCategory(category)
        ? { "data-detail": `${category}:${id}` }
        : {})}
    >
      {action ? (
        <Stack gap={4} align="center">
          {children}
          {action}
        </Stack>
      ) : (
        children
      )}
      <PaxCardMark category={category} id={id} className={styles.paxTag} />
    </span>
  );
}

/** Chip categories whose open detail the library can keep across a content-set change. */
type DetailCategory = "units" | "leaders" | "technologies" | "abilities";

const DETAIL_LOOKUPS: Record<
  DetailCategory,
  (id: string) => { name: string } | undefined
> = {
  units: (id) => getUnitData(id),
  leaders: (id) => getLeaderById(id),
  technologies: (id) => getTechData(id),
  abilities: (id) => getAbility(id),
};

function isDetailCategory(value: string): value is DetailCategory {
  return value in DETAIL_LOOKUPS;
}

/** A component detail open in the preview, kept by identity (category + id). */
type OpenDetail = { category: DetailCategory; id: string; name: string };

/** Props that let the library own a chip's popover, so it survives the PAX toggle. */
type DetailControl = {
  opened?: boolean;
  onOpenChange?: (opened: boolean) => void;
  keepOpen?: boolean;
};

/** Pojedyncza jednostka frakcyjna: sprite (neutralny kolor) + podgląd `UnitDetailsCard`. */
function FactionUnit({
  unitId,
  catalog = officialFactionCatalog,
  action,
  ...detail
}: {
  unitId: string;
  catalog?: FactionCatalog;
  action?: React.ReactNode;
} & DetailControl) {
  const disclosure = useDisclosure(false);
  const opened = detail.opened ?? disclosure.opened;
  const setOpened = detail.onOpenChange ?? disclosure.setOpened;
  const toggle = () => setOpened(!opened);
  const unitData = catalog.getUnit(unitId);
  if (!unitData) return null;

  const label = cleanUnitName(unitData.name || unitData.baseType);

  return (
    <PaxTagged category="units" id={unitId} action={action}>
      <SmoothPopover
        opened={opened}
        onChange={setOpened}
        closeOnClickOutside={!detail.keepOpen}
      >
        <SmoothPopover.Target>
          <button
            type="button"
            className={styles.unitChip}
            onClick={toggle}
            title={label}
          >
            <span className={styles.unitSprite}>
              <Unit
                unitType={unitData.asyncId}
                colorAlias={getColorAlias(undefined)}
                faction={unitData.faction}
                scaleSprite
                showFactionTokens={false}
              />
            </span>
            <span className={styles.unitName}>{label}</span>
          </button>
        </SmoothPopover.Target>
        <SmoothPopover.Dropdown p={0}>
          <UnitDetailsCard unitId={unitId} unit={unitData} />
        </SmoothPopover.Dropdown>
      </SmoothPopover>
    </PaxTagged>
  );
}

/**
 * Mała ikonka jednostki floty startowej (generyczny typ, neutralny kolor). Renderuje
 * ten sam sprite co lista jednostek frakcyjnych, ale w mniejszym, stałej wysokości boxie.
 * Gdy typ nie ma danych sprite'a, nie rysuje nic (nie psuje chipa).
 */
function FleetUnitIcon({
  unitId,
  catalog = officialFactionCatalog,
}: {
  unitId: string;
  catalog?: FactionCatalog;
}) {
  const unitData = catalog.getUnit(unitId);
  if (!unitData) return null;
  return (
    <span className={styles.fleetSprite} aria-hidden>
      <Unit
        unitType={unitData.asyncId}
        colorAlias={getColorAlias(undefined)}
        faction={unitData.faction}
        scaleSprite
        showFactionTokens={false}
      />
    </span>
  );
}

/** Ikona specjalnego komponentu: grafika żetonu, ikona karty albo znak w kółku. */
function ComponentIcon({ icon }: { icon: FactionComponent["icon"] }) {
  if (typeof icon === "object" && "card" in icon) {
    return (
      <span className={styles.componentIcon} aria-hidden>
        <IconCards size={20} stroke={1.6} />
      </span>
    );
  }
  if (typeof icon === "object") {
    return (
      <span
        className={`${styles.componentIcon} ${styles.componentGlyph}`}
        aria-hidden
      >
        {icon.glyph}
      </span>
    );
  }
  return (
    <span className={styles.componentIcon} aria-hidden>
      <img src={assetUrl(icon)} alt="" className={styles.componentImg} />
    </span>
  );
}

/** Chip specjalnego komponentu frakcji: liczba × ikona + nazwa (opis w tooltipie). */
function FactionComponentChip({ component }: { component: FactionComponent }) {
  const { opened, setOpened, toggle } = useDisclosure(false);
  return (
    <SmoothPopover opened={opened} onChange={setOpened}>
      <SmoothPopover.Target>
        <button type="button" className={styles.componentChip} onClick={toggle}>
          {!component.hideCount && (
            <span className={styles.fleetCount}>{component.count}</span>
          )}
          <ComponentIcon icon={component.icon} />
          <span className={styles.fleetName}>{component.name}</span>
        </button>
      </SmoothPopover.Target>
      <SmoothPopover.Dropdown p={0}>
        <DetailsCard width={320}>
          <DetailsCard.Title
            title={component.name}
            type={component.kind ?? "Faction component"}
            meta={component.hideCount ? [] : [`${component.count} in the box`]}
            icon={
              <DetailsCard.Icon
                shape="round"
                icon={<ComponentIcon icon={component.icon} />}
              />
            }
          />
          <DetailsCard.Section title="Role" content={component.description} />
          <CardLore kind={component.lore.kind} id={component.lore.id} />
        </DetailsCard>
      </SmoothPopover.Dropdown>
    </SmoothPopover>
  );
}

/**
 * Jedna planeta startowa — klikalny wiersz, który w popoverze pokazuje pełną kartę
 * planety (`PlanetDetailsCard`: nazwa, typ/„Faction homeworld", resources/influence,
 * tech-skip, opis). Ta sama karta co w grze (po kliknięciu w planetę na mapie).
 */
function PlanetItem({
  planetId,
  catalog = officialFactionCatalog,
}: {
  planetId: string;
  catalog?: FactionCatalog;
}) {
  const { opened, setOpened, toggle } = useDisclosure(false);
  const official = getPlanetData(planetId);
  const data = official ?? catalog.getPlanet(planetId);
  const name = data?.name ?? planetId;
  return (
    <li className={styles.planetItem}>
      <SmoothPopover opened={opened} onChange={setOpened}>
        <SmoothPopover.Target>
          <button
            type="button"
            className={styles.planetRow}
            onClick={toggle}
            title={`Show details for ${name}`}
          >
            <span className={styles.planetName}>{name}</span>
            <span className={styles.planetValues}>
              <span className={`${styles.pval} ${styles.pvalRes}`}>
                {data?.resources ?? "?"}
              </span>
              <span className={`${styles.pval} ${styles.pvalInf}`}>
                {data?.influence ?? "?"}
              </span>
            </span>
          </button>
        </SmoothPopover.Target>
        <SmoothPopover.Dropdown p={0}>
          {official ? (
            <PlanetDetailsCard planetId={planetId} />
          ) : data ? (
            <PlanetDetailsCard planetId={planetId} planet={data} />
          ) : null}
        </SmoothPopover.Dropdown>
      </SmoothPopover>
    </li>
  );
}

/** Lista planet startowych — każda klikalna, z kartą szczegółów w popoverze. */
function PlanetList({
  planetIds,
  catalog = officialFactionCatalog,
}: {
  planetIds: string[];
  catalog?: FactionCatalog;
}) {
  return (
    <ul className={styles.planetList}>
      {planetIds.map((id) => (
        <PlanetItem key={id} planetId={id} catalog={catalog} />
      ))}
    </ul>
  );
}

/**
 * Przełącznik wariantu frakcji (np. Keleres: Mentak/Xxcha/Argent). Gdy podany, panel
 * pokazuje dobrze widoczny przycisk, który cyklicznie przełącza wariant oglądanej
 * frakcji. Rodzina zajmuje jeden wpis na liście; TU wybiera się konkretny wariant.
 */
export interface VariantSwitch {
  /** Warianty rodziny (id + krótka etykieta, np. „Mentak"). */
  variants: { id: string; label: string }[];
  /** Id aktualnie oglądanego wariantu. */
  currentId: string;
  /** Wybiera konkretny wariant (podgląd + ew. zapis do slotu). */
  onSelect: (id: string) => void;
}

export interface FactionSummaryProps {
  faction: FactionInfo | null;
  /** Akcje pod summary (np. przycisk „Wybierz dla gracza N"). */
  footer?: React.ReactNode;
  /** Przełącznik wariantu frakcji (Keleres) — pokazywany w nagłówku, gdy podany. */
  variantSwitch?: VariantSwitch;
  /**
   * Zgłasza, KTÓRĄ frakcję pokazywać na scenie (portret + lore) — zmienia się przy
   * wejściu/wyjściu w podgląd pochodnej (Obsidian). `Step_Faction` renderuje warstwy.
   */
  onActiveFactionChange?: (faction: FactionInfo | null) => void;
  /** PAX game being created: shows the Black Spectrum plots (choice O keeps official cards). */
  pax?: boolean;
  /**
   * Components library: keep a component's open detail across a content-set change (the
   * parent owns the popover; outside clicks do not dismiss it). Off in the setup wizard.
   */
  keepDetailsOpen?: boolean;
  /**
   * Components library: the action under a component chip (the card lab's "Try it"), keyed by
   * the component's `category` and `id`. Absent in the setup wizard: no action is rendered.
   */
  componentAction?: (category: string, id: string) => React.ReactNode;
  /**
   * Hide the Leaders section (the codex page shows leaders in its own
   * big-art strip above the summary, so the chips would duplicate them).
   */
  hideLeaders?: boolean;
  /**
   * Print the rules text beside each ability, technology, breakthrough and note, and leave out
   * the name: the full-screen preview (T-0882) has the room and shows the name itself.
   */
  withTexts?: boolean;
  /**
   * Component lookup resolver. Absent = the official lookups (every existing
   * caller); the DS Codex passes a catalog that also resolves DS ids.
   */
  catalog?: FactionCatalog;
}

/**
 * Środkowy panel szczegółów frakcji (nazwa + umiejętności + dane). Zarządza podglądem
 * frakcji pochodnej (Firmament → Obsidian) i zgłasza aktywną frakcję w górę, by
 * `Step_Faction` pokazał jej portret/lore w prawej kolumnie.
 */
export function FactionSummary({
  faction,
  footer,
  variantSwitch,
  onActiveFactionChange,
  pax = false,
  keepDetailsOpen = false,
  componentAction,
  hideLeaders = false,
  withTexts = false,
  catalog = officialFactionCatalog,
}: FactionSummaryProps) {
  // Id frakcji pochodnej aktualnie oglądanej (np. "obsidian") albo null.
  const [derivedId, setDerivedId] = useState<string | null>(null);
  const derived = useFaction(derivedId);

  // Aktualnie pokazywana frakcja (bazowa albo pochodna). Zgłaszamy ją w górę, by
  // `Step_Faction` pokazał właściwą postać/lore w wysuwanej kolumnie.
  //
  // PAX may change a faction's own record. The memo reads the current variant payload as a
  // dependency so the object identity is stable between renders (the `onActiveFactionChange`
  // effect below would otherwise fire on every render and loop through `Step_Faction`).
  const factionVariants = variantData().entries.factions;
  const shownFaction = useMemo(
    () =>
      faction
        ? (withVariant("factions", faction.id, faction) ?? faction)
        : null,
    [faction, factionVariants],
  );
  const shownDerived = useMemo(
    () =>
      derived.data
        ? (withVariant("factions", derived.data.id, derived.data) ??
          derived.data)
        : null,
    [derived.data, factionVariants],
  );
  const activeFaction = derivedId ? shownDerived : shownFaction;
  const activeFactionId = activeFaction?.id ?? null;
  useEffect(() => {
    // Zależność po id (stabilne), nie po obiekcie `activeFaction`.
    onActiveFactionChange?.(activeFaction ?? null);
  }, [activeFactionId, activeFaction, onActiveFactionChange]);

  // Reset podglądu pochodnej, gdy zmieni się frakcja bazowa.
  useEffect(() => {
    setDerivedId(null);
  }, [faction?.id]);

  if (!faction) {
    return (
      <div className={styles.emptyState}>
        <Text c="dimmed" ta="center">
          Click a faction in the list to see its portrait, lore, abilities,
          technologies, leaders and units.
        </Text>
      </div>
    );
  }

  // Widok frakcji pochodnej (Obsidian) — bez footera/techów (nie jest wybieralna).
  if (derivedId) {
    return (
      <div className={styles.summary}>
        <Button
          variant="subtle"
          size="sm"
          leftSection={<IconArrowLeft size={16} />}
          onClick={() => setDerivedId(null)}
          className={styles.backButton}
        >
          Back to {shownFaction?.name ?? faction.name}
        </Button>
        {derived.isLoading && <Text c="dimmed">Loading…</Text>}
        {derived.isError && <Text c="red">Failed to load faction data.</Text>}
        {shownDerived && (
          <SummaryBody
            faction={shownDerived}
            pax={pax}
            keepDetailsOpen={keepDetailsOpen}
            componentAction={componentAction}
            hideLeaders={hideLeaders}
            withTexts={withTexts}
            catalog={catalog}
          />
        )}
      </div>
    );
  }

  const derivedFactionId = DERIVED_FACTION[faction.id] ?? null;

  return (
    <div className={styles.summary}>
      <SummaryBody
        faction={shownFaction ?? faction}
        variantSwitch={variantSwitch}
        derivedFactionId={derivedFactionId}
        onViewDerived={() => setDerivedId(derivedFactionId)}
        pax={pax}
        keepDetailsOpen={keepDetailsOpen}
        componentAction={componentAction}
        hideLeaders={hideLeaders}
        withTexts={withTexts}
        catalog={catalog}
      />
      {footer && <div className={styles.footer}>{footer}</div>}
    </div>
  );
}

/** Treść podglądu jednej frakcji (bez zarządzania stanem pochodnej). */
function SummaryBody({
  faction,
  variantSwitch,
  derivedFactionId,
  onViewDerived,
  pax = false,
  keepDetailsOpen = false,
  componentAction,
  hideLeaders = false,
  withTexts = false,
  catalog = officialFactionCatalog,
}: {
  faction: FactionInfo;
  variantSwitch?: VariantSwitch;
  derivedFactionId?: string | null;
  onViewDerived?: () => void;
  pax?: boolean;
  keepDetailsOpen?: boolean;
  componentAction?: FactionSummaryProps["componentAction"];
  hideLeaders?: boolean;
  withTexts?: boolean;
  catalog?: FactionCatalog;
}) {
  // The component detail the library keeps open across a content-set change, keyed by the
  // component's identity (the official id both versions share). Only the library controls it;
  // otherwise every chip runs its own popover exactly as in the setup wizard.
  const [openDetail, setOpenDetail] = useState<OpenDetail | null>(null);
  useEffect(() => {
    setOpenDetail(null);
  }, [faction.id]);

  const detailControl = (
    category: DetailCategory,
    id: string,
  ): DetailControl => {
    if (!keepDetailsOpen) return {};
    return {
      opened: openDetail?.category === category && openDetail.id === id,
      onOpenChange: (open) =>
        setOpenDetail((current) => {
          if (!open) {
            return current?.category === category && current.id === id
              ? null
              : current;
          }
          return {
            category,
            id,
            name: DETAIL_LOOKUPS[category](id)?.name ?? id,
          };
        }),
      // Clicking the PAX chip is an outside click; it must not close the detail.
      keepOpen: true,
    };
  };

  // The open component disappeared with the other content set: the panel stays, with a note.
  const missingDetail =
    openDetail && !DETAIL_LOOKUPS[openDetail.category](openDetail.id)
      ? openDetail
      : null;

  // Liderzy w kanonicznej kolejności (agent → commander → hero), reszta na końcu.
  const leadersByType = (type: string) =>
    faction.leaders.filter((id) => catalog.getLeader(id)?.type === type);
  const orderedLeaders = [
    ...LEADER_ORDER.flatMap((type) => leadersByType(type)),
    ...faction.leaders.filter(
      (id) => !LEADER_ORDER.includes(catalog.getLeader(id)?.type as never),
    ),
  ];

  // Komponent wprowadzany przez przełom: planeta (Muaat → Avernus, Keleres → Custodia
  // Vigilia) lub jednostka (Mentak → Corsair, Naaz-Rokha → Eidolon Maximum). NIE mieszamy
  // go z planetami domowymi ani z resztą jednostek — ma własną sekcję „Breakthrough
  // component", renderowaną tymi samymi klikalnymi kartami (planety / jednostki frakcyjnej).
  const btComponents = breakthroughComponents(faction.breakthrough);
  const btUnitIds = new Set(btComponents?.unitIds ?? []);

  // Jednostki frakcyjne = warianty specyficzne dla frakcji (mają pole `faction`), ale BEZ
  // jednostki z przełomu — tę pokazujemy osobno w sekcji „Breakthrough component".
  const factionUnits = faction.units.filter(
    (id) => catalog.getUnit(id)?.faction !== undefined && !btUnitIds.has(id),
  );

  // Specjalne żetony/karty frakcji (Sleepers, Plots, Breach, Void Tether...) — patrz
  // `factionComponents.ts`; puste dla frakcji bez własnych komponentów.
  // Ploty Black Spectrum only in a PAX game; an official game keeps the official cards.
  const components = factionComponents(faction.id, pax);
  const componentPlanets = factionComponentPlanets(faction.id);

  // Flota startowa z pełnymi nazwami; łączymy pozycje tego samego typu. Trzymamy jako
  // listę pozycji (liczba + nazwa) — renderowana jako „chipy", nie goły tekst.
  const fleetByType = new Map<string, number>();
  for (const u of faction.starting_units) {
    fleetByType.set(u.base_type, (fleetByType.get(u.base_type) ?? 0) + u.count);
  }
  const fleetItems = [...fleetByType.entries()].map(([baseType, count]) => ({
    baseType,
    count,
    name: unitTypeName(baseType, faction.units, catalog),
    // Konkretna jednostka do narysowania: wariant frakcyjny, jeśli frakcja go ma.
    unitId: resolveFleetUnitId(baseType, faction.units, catalog),
  }));

  // Frakcje z ODROCZONYM wyborem technologii (Keleres, Deepwrought) wybierają w grze,
  // nie w setupie — zamiast panelu wyboru pokazujemy komunikat. Ma pierwszeństwo przed
  // „requiresTechChoice", bo Deepwrought ma amount>0, ale i tak wybiera później.
  const deferredNotice = hasDeferredStartingTech(faction.id)
    ? deferredStartingTechNotice(faction.id)
    : null;
  // DS factions may carry a verbatim starting-tech sentence (Edyn, Blue Reverie);
  // it replaces the option chips.
  const startingTechText = (
    faction as FactionInfo & { startingTechText?: string }
  ).startingTechText;
  const requiresTechChoice =
    !deferredNotice && !startingTechText && faction.starting_tech_amount > 0;
  const breakthroughData = faction.breakthrough
    ? catalog.getBreakthrough(faction.breakthrough)
    : undefined;

  return (
    <>
      {/* Prosty nagłówek: lokalna ikona frakcji + nazwa + złożoność + akcje. */}
      <div className={`${styles.header} ${styles.fadeIn}`} key={faction.id}>
        {!withTexts && (
          <img
            src={getFactionImage(faction.id)}
            alt=""
            className={styles.headerIcon}
            onError={(e) => {
              e.currentTarget.style.visibility = "hidden";
            }}
          />
        )}
        <div className={styles.headerText}>
          {!withTexts && (
            <Text className={styles.factionName}>{faction.name}</Text>
          )}
          {faction.complexity && (
            <Text className={styles.complexity}>
              Complexity: {faction.complexity}
            </Text>
          )}
        </div>
        {derivedFactionId && onViewDerived && (
          <div className={styles.headerActions}>
            <Button
              variant="light"
              size="xs"
              rightSection={<IconChevronRight size={14} />}
              onClick={onViewDerived}
            >
              View Obsidian
            </Button>
          </div>
        )}
      </div>

      {/* Wybór wariantu (np. Keleres) — trzy duże, klikalne przyciski. Aktywny wariant
          jest wyróżniony; klik wybiera konkretny wariant (podgląd + ew. zapis do slotu). */}
      {variantSwitch && variantSwitch.variants.length > 1 && (
        <div
          className={styles.variantSwitch}
          role="group"
          aria-label="Choose faction variant"
        >
          {variantSwitch.variants.map((v) => {
            const active = v.id === variantSwitch.currentId;
            return (
              <button
                key={v.id}
                type="button"
                aria-pressed={active}
                className={`${styles.variantButton} ${
                  active ? styles.variantButtonActive : ""
                }`}
                onClick={() => variantSwitch.onSelect(v.id)}
              >
                {v.label}
              </button>
            );
          })}
        </div>
      )}

      {/* `key` odtwarza kaskadowe pojawianie się sekcji przy każdej zmianie frakcji. */}
      <Stack
        gap="md"
        className={`${styles.sections} ${withTexts ? styles.sectionsWide : ""}`}
        key={`sections-${faction.id}`}
      >
        {missingDetail && (
          <div className={styles.missingDetail} role="status">
            <Text className={styles.missingDetailName}>
              {missingDetail.name}
            </Text>
            <Text c="dimmed">Not in this content set.</Text>
          </div>
        )}
        {faction.abilities.length > 0 && (
          <Section title="Faction abilities">
            <div className={styles.chipRow}>
              {faction.abilities.map((id) => (
                <Fact
                  key={id}
                  text={withTexts && abilityText(catalog.getAbility(id))}
                >
                  <PaxTagged
                    category="abilities"
                    id={id}
                    action={componentAction?.("abilities", id)}
                  >
                    <Ability
                      id={id}
                      ability={catalog.getAbility(id)}
                      {...detailControl("abilities", id)}
                    />
                  </PaxTagged>
                </Fact>
              ))}
            </div>
          </Section>
        )}

        {faction.breakthrough && breakthroughData && (
          <Section title="Breakthrough">
            <div className={styles.chipRow}>
              <Fact text={withTexts && breakthroughData.text}>
                <PaxTagged
                  category="breakthroughs"
                  id={faction.breakthrough}
                  action={componentAction?.(
                    "breakthroughs",
                    faction.breakthrough,
                  )}
                >
                  <Breakthrough
                    breakthroughId={faction.breakthrough}
                    breakthrough={breakthroughData}
                    unlocked
                  />
                </PaxTagged>
              </Fact>
            </div>
          </Section>
        )}

        {btComponents &&
          (btComponents.planetIds.length > 0 ||
            btComponents.unitIds.length > 0) && (
            <Section title="Breakthrough component">
              {btComponents.unitIds.length > 0 && (
                <div className={styles.unitRow}>
                  {btComponents.unitIds.map((id) => (
                    <FactionUnit key={id} unitId={id} catalog={catalog} />
                  ))}
                </div>
              )}
              {btComponents.planetIds.length > 0 && (
                <PlanetList
                  planetIds={btComponents.planetIds}
                  catalog={catalog}
                />
              )}
            </Section>
          )}

        {faction.faction_tech.length > 0 && (
          <Section title="Faction technologies">
            <div className={styles.chipRow}>
              {faction.faction_tech.map((id) => (
                <Fact key={id} text={withTexts && catalog.getTech(id)?.text}>
                  <PaxTagged
                    category="technologies"
                    id={id}
                    action={componentAction?.("technologies", id)}
                  >
                    <Tech
                      techId={id}
                      tech={catalog.getTech(id)}
                      unresearched
                      {...detailControl("technologies", id)}
                    />
                  </PaxTagged>
                </Fact>
              ))}
            </div>
          </Section>
        )}

        {factionUnits.length > 0 && (
          <Section title="Faction units">
            <div className={styles.unitRow}>
              {factionUnits.map((id) => (
                <FactionUnit
                  key={id}
                  unitId={id}
                  catalog={catalog}
                  action={componentAction?.("units", id)}
                  {...detailControl("units", id)}
                />
              ))}
            </div>
          </Section>
        )}

        {(components.length > 0 || componentPlanets.length > 0) && (
          <Section title="Faction components">
            {components.length > 0 && (
              <div className={styles.fleetChips}>
                {components.map((c) => (
                  <FactionComponentChip key={c.id} component={c} />
                ))}
              </div>
            )}
            {componentPlanets.length > 0 && (
              <PlanetList planetIds={componentPlanets} catalog={catalog} />
            )}
          </Section>
        )}

        {!hideLeaders && orderedLeaders.length > 0 && (
          <Section title="Leaders">
            <div className={styles.leaderGrid}>
              {orderedLeaders.map((id) => {
                const data = catalog.getLeader(id);
                const type = (data?.type ?? "agent") as
                  "agent" | "commander" | "hero";
                return (
                  <PaxTagged
                    key={id}
                    category="leaders"
                    id={id}
                    action={componentAction?.("leaders", id)}
                  >
                    <LeaderChip
                      id={id}
                      leader={data}
                      type={type}
                      exhausted={false}
                      // W podglądzie frakcji (setup) pokazujemy WSZYSTKICH liderów jako
                      // odblokowanych. Blokada ma sens dopiero w grze (commander/hero
                      // odblokowuje się warunkami) — tutaj ma być widoczna pełna karta.
                      locked={false}
                      active={false}
                      {...detailControl("leaders", id)}
                    />
                  </PaxTagged>
                );
              })}
            </div>
          </Section>
        )}

        {faction.promissory_notes.length > 0 && (
          <Section title="Faction promissory note">
            <div className={styles.chipRow}>
              {faction.promissory_notes.map((id) => (
                <Fact
                  key={id}
                  text={
                    withTexts &&
                    catalog
                      .getPromissoryNote(id)
                      ?.text?.replaceAll("<color>", faction.name)
                  }
                >
                  <PaxTagged
                    category="promissory_notes"
                    id={id}
                    action={componentAction?.("promissory_notes", id)}
                  >
                    <PromissoryNote
                      promissoryNoteId={id}
                      promissoryNote={catalog.getPromissoryNote(id)}
                    />
                  </PaxTagged>
                </Fact>
              ))}
            </div>
          </Section>
        )}

        <Section title="Game start">
          <dl className={styles.startList}>
            {deferredNotice ? (
              <div className={styles.startRowFull}>
                <dt>Starting technologies</dt>
                <dd>
                  <p className={styles.deferredNotice}>{deferredNotice}</p>
                </dd>
              </div>
            ) : startingTechText ? (
              <div className={styles.startRowFull}>
                <dt>Starting technologies</dt>
                <dd>
                  <p className={styles.deferredNotice}>{startingTechText}</p>
                </dd>
              </div>
            ) : requiresTechChoice ? (
              <div className={styles.startRowFull}>
                <dt>Starting technologies</dt>
                <dd>
                  <Stack gap={6}>
                    <Text size="sm" c="dimmed">
                      Chooses {faction.starting_tech_amount} of these
                      technologies at the start of the game.
                    </Text>
                    <div className={styles.startChips}>
                      {faction.starting_tech_options.map((id) => (
                        <Tech key={id} techId={id} tech={catalog.getTech(id)} />
                      ))}
                    </div>
                  </Stack>
                </dd>
              </div>
            ) : (
              faction.starting_tech.length > 0 && (
                <div className={styles.startRowFull}>
                  <dt>Starting technologies</dt>
                  <dd className={styles.startChips}>
                    {faction.starting_tech.map((id) => (
                      <Tech key={id} techId={id} tech={catalog.getTech(id)} />
                    ))}
                  </dd>
                </div>
              )
            )}
            {faction.home_planets.length > 0 && (
              <div className={styles.startRowFull}>
                <dt>Planets</dt>
                <dd>
                  <PlanetList
                    planetIds={faction.home_planets}
                    catalog={catalog}
                  />
                </dd>
              </div>
            )}
            {fleetItems.length > 0 && (
              <div className={styles.startRowFull}>
                <dt>Starting fleet</dt>
                <dd className={styles.fleetChips}>
                  {fleetItems.map((item) => (
                    <span key={item.baseType} className={styles.fleetChip}>
                      <span className={styles.fleetCount}>{item.count}</span>
                      <FleetUnitIcon unitId={item.unitId} catalog={catalog} />
                      <span className={styles.fleetName}>{item.name}</span>
                    </span>
                  ))}
                </dd>
              </div>
            )}
            <div className={styles.startRowFull}>
              <dt>Commodities</dt>
              <dd>
                <span className={styles.commodityChip}>
                  <img
                    src="/comms.png"
                    alt=""
                    className={styles.commodityIcon}
                    aria-hidden
                  />
                  <span className={styles.commodityCount}>
                    {faction.commodities}
                  </span>
                </span>
              </dd>
            </div>
          </dl>
        </Section>
      </Stack>
    </>
  );
}

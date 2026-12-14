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
import { IconArrowLeft, IconCards, IconChevronRight } from "@tabler/icons-react";
import { type FactionInfo, useFaction } from "@/api/useNewGame";
import { SmoothPopover } from "@/shared/ui/SmoothPopover";
import { Ability } from "@/domains/player/components/Ability";
import { Tech } from "@/domains/player/components/Tech";
import { LeaderChip } from "@/domains/player/components/Leader/LeaderChip";
import { PromissoryNote } from "@/domains/player/components/PromissoryNote";
import { Breakthrough } from "@/domains/player/components/Breakthrough/Breakthrough";
import { UnitDetailsCard } from "@/domains/cards/components/UnitDetailsCard/UnitDetailsCard";
import { PlanetDetailsCard } from "@/domains/cards/components/PlanetDetailsCard";
import { TechCard } from "@/domains/cards/components/TechCard/TechCard";
import { Unit } from "@/shared/ui/Unit";
import { DetailsCard } from "@/shared/ui/DetailsCard";
import { getLeaderById } from "@/entities/lookup/leaders";
import { getUnitData } from "@/entities/lookup/units";
import { getAbility } from "@/entities/lookup/abilities";
import { getColorAlias } from "@/entities/lookup/colors";
import { getTechData } from "@/entities/lookup/tech";
import { getPlanetData } from "@/entities/lookup/planets";
import {
  variantData,
  withVariant,
  type VariantCategory,
} from "@/entities/lookup/variantData";
import { PaxCardMark } from "@/shared/ui/PaxCardMark";
import { useDisclosure } from "@/hooks/useDisclosure";
import { deferredStartingTechNotice, hasDeferredStartingTech } from "./deferredTech";
import { breakthroughComponents } from "./breakthroughComponents";
import {
  type FactionComponent,
  factionComponentPlanets,
  factionComponents,
} from "./factionComponents";
import { assetUrl } from "@/shared/assets/resolveAsset";
import styles from "./FactionSummary.module.css";

/** Kolejność slotów liderów — jak w panelu gracza (agent → commander → hero). */
const LEADER_ORDER = ["agent", "commander", "hero"] as const;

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
function resolveFleetUnitId(baseType: string, factionUnitIds: string[]): string {
  const candidates = factionUnitIds
    .map((id) => getUnitData(id))
    .filter((u) => u !== undefined && u.faction !== undefined && u.baseType === baseType);
  if (candidates.length === 0) return baseType;
  const base = candidates.find((u) => !u!.upgradesFromUnitId);
  return (base ?? candidates[0])!.id;
}

/** Pełna nazwa typu jednostki po `base_type` — wariant frakcyjny, jeśli istnieje. */
function unitTypeName(baseType: string, factionUnitIds: string[]): string {
  const data = getUnitData(resolveFleetUnitId(baseType, factionUnitIds));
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
      {...(isDetailCategory(category) ? { "data-detail": `${category}:${id}` } : {})}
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
  action,
  ...detail
}: { unitId: string; action?: React.ReactNode } & DetailControl) {
  const disclosure = useDisclosure(false);
  const opened = detail.opened ?? disclosure.opened;
  const setOpened = detail.onOpenChange ?? disclosure.setOpened;
  const toggle = () => setOpened(!opened);
  const unitData = getUnitData(unitId);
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
        <UnitDetailsCard unitId={unitId} />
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
function FleetUnitIcon({ unitId }: { unitId: string }) {
  const unitData = getUnitData(unitId);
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
      <span className={`${styles.componentIcon} ${styles.componentGlyph}`} aria-hidden>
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
        </DetailsCard>
      </SmoothPopover.Dropdown>
    </SmoothPopover>
  );
}

/**
 * Wbudowany wybór technologii startowych (zastępuje osobny krok kreatora). Każda opcja to
 * pełna karta technologii (`TechCard` — ta sama co po kliknięciu chipa `Tech` w grze), więc
 * gracz od razu widzi, co technologia robi; klik karty zaznacza/odznacza wybór. Po
 * przekroczeniu limitu wypada najstarszy wybór.
 */
function StartingTechChoice({
  faction,
  value,
  onChange,
}: {
  faction: FactionInfo;
  value: string[];
  onChange: (techs: string[]) => void;
}) {
  const amount = faction.starting_tech_amount;
  const toggle = (alias: string) => {
    if (value.includes(alias)) {
      onChange(value.filter((t) => t !== alias));
      return;
    }
    const next = [...value, alias];
    onChange(next.length > amount ? next.slice(next.length - amount) : next);
  };
  return (
    <Stack gap={6}>
      <Text size="xs" c={value.length === amount ? "dimmed" : "red"}>
        Choose {amount} — chosen {value.length} of {amount}. Click a card to pick it.
      </Text>
      <div className={styles.techOptions}>
        {faction.starting_tech_options.map((alias) => {
          const chosen = value.includes(alias);
          const name = getTechData(alias)?.name ?? alias;
          return (
            <button
              key={alias}
              type="button"
              aria-pressed={chosen}
              aria-label={`${chosen ? "Unpick" : "Pick"} ${name}`}
              className={`${styles.techOption} ${chosen ? styles.techOptionChosen : ""}`}
              onClick={() => toggle(alias)}
            >
              <TechCard techId={alias} fluid />
              {chosen && (
                <span className={styles.techOptionMark} aria-hidden>
                  ✓
                </span>
              )}
            </button>
          );
        })}
      </div>
    </Stack>
  );
}

/**
 * Jedna planeta startowa — klikalny wiersz, który w popoverze pokazuje pełną kartę
 * planety (`PlanetDetailsCard`: nazwa, typ/„Faction homeworld", resources/influence,
 * tech-skip, opis). Ta sama karta co w grze (po kliknięciu w planetę na mapie).
 */
function PlanetItem({ planetId }: { planetId: string }) {
  const { opened, setOpened, toggle } = useDisclosure(false);
  const data = getPlanetData(planetId);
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
          <PlanetDetailsCard planetId={planetId} />
        </SmoothPopover.Dropdown>
      </SmoothPopover>
    </li>
  );
}

/** Lista planet startowych — każda klikalna, z kartą szczegółów w popoverze. */
function PlanetList({ planetIds }: { planetIds: string[] }) {
  return (
    <ul className={styles.planetList}>
      {planetIds.map((id) => (
        <PlanetItem key={id} planetId={id} />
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
   * Wybór technologii startowych — pokazywany TYLKO gdy frakcja wymaga wyboru
   * i podana jest para value/onChange (frakcja przypisana aktywnemu graczowi).
   */
  startingTech?: {
    value: string[];
    onChange: (techs: string[]) => void;
  };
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
}

/**
 * Środkowy panel szczegółów frakcji (nazwa + umiejętności + dane). Zarządza podglądem
 * frakcji pochodnej (Firmament → Obsidian) i zgłasza aktywną frakcję w górę, by
 * `Step_Faction` pokazał jej portret/lore w prawej kolumnie.
 */
export function FactionSummary({
  faction,
  footer,
  startingTech,
  variantSwitch,
  onActiveFactionChange,
  pax = false,
  keepDetailsOpen = false,
  componentAction,
  hideLeaders = false,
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
    () => (faction ? withVariant("factions", faction.id, faction) ?? faction : null),
    [faction, factionVariants],
  );
  const shownDerived = useMemo(
    () =>
      derived.data
        ? withVariant("factions", derived.data.id, derived.data) ?? derived.data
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
        {derived.isError && (
          <Text c="red">Failed to load faction data.</Text>
        )}
        {shownDerived && (
          <SummaryBody
            faction={shownDerived}
            pax={pax}
            keepDetailsOpen={keepDetailsOpen}
            componentAction={componentAction}
            hideLeaders={hideLeaders}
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
        startingTech={startingTech}
        variantSwitch={variantSwitch}
        derivedFactionId={derivedFactionId}
        onViewDerived={() => setDerivedId(derivedFactionId)}
        pax={pax}
        keepDetailsOpen={keepDetailsOpen}
        componentAction={componentAction}
        hideLeaders={hideLeaders}
      />
      {footer && <div className={styles.footer}>{footer}</div>}
    </div>
  );
}

/** Treść podglądu jednej frakcji (bez zarządzania stanem pochodnej). */
function SummaryBody({
  faction,
  startingTech,
  variantSwitch,
  derivedFactionId,
  onViewDerived,
  pax = false,
  keepDetailsOpen = false,
  componentAction,
  hideLeaders = false,
}: {
  faction: FactionInfo;
  startingTech?: FactionSummaryProps["startingTech"];
  variantSwitch?: VariantSwitch;
  derivedFactionId?: string | null;
  onViewDerived?: () => void;
  pax?: boolean;
  keepDetailsOpen?: boolean;
  componentAction?: FactionSummaryProps["componentAction"];
  hideLeaders?: boolean;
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
      opened:
        openDetail?.category === category && openDetail.id === id,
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
    faction.leaders.filter((id) => getLeaderById(id)?.type === type);
  const orderedLeaders = [
    ...LEADER_ORDER.flatMap((type) => leadersByType(type)),
    ...faction.leaders.filter(
      (id) => !LEADER_ORDER.includes(getLeaderById(id)?.type as never),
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
    (id) => getUnitData(id)?.faction !== undefined && !btUnitIds.has(id),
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
    name: unitTypeName(baseType, faction.units),
    // Konkretna jednostka do narysowania: wariant frakcyjny, jeśli frakcja go ma.
    unitId: resolveFleetUnitId(baseType, faction.units),
  }));

  // Frakcje z ODROCZONYM wyborem technologii (Keleres, Deepwrought) wybierają w grze,
  // nie w setupie — zamiast panelu wyboru pokazujemy komunikat. Ma pierwszeństwo przed
  // „requiresTechChoice", bo Deepwrought ma amount>0, ale i tak wybiera później.
  const deferredNotice = hasDeferredStartingTech(faction.id)
    ? deferredStartingTechNotice(faction.id)
    : null;
  const requiresTechChoice = !deferredNotice && faction.starting_tech_amount > 0;

  return (
    <>
      {/* Prosty nagłówek: lokalna ikona frakcji + nazwa + złożoność + akcje. */}
      <div className={`${styles.header} ${styles.fadeIn}`} key={faction.id}>
        <img
          src={`/static/factions/${faction.id}.png`}
          alt=""
          className={styles.headerIcon}
          onError={(e) => {
            e.currentTarget.style.visibility = "hidden";
          }}
        />
        <div className={styles.headerText}>
          <Text className={styles.factionName}>{faction.name}</Text>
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
      <Stack gap="md" className={styles.sections} key={`sections-${faction.id}`}>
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
                <PaxTagged
                  key={id}
                  category="abilities"
                  id={id}
                  action={componentAction?.("abilities", id)}
                >
                  <Ability id={id} {...detailControl("abilities", id)} />
                </PaxTagged>
              ))}
            </div>
          </Section>
        )}

        {faction.breakthrough && (
          <Section title="Breakthrough">
            <div className={styles.chipRow}>
              <PaxTagged
                category="breakthroughs"
                id={faction.breakthrough}
                action={componentAction?.("breakthroughs", faction.breakthrough)}
              >
                <Breakthrough breakthroughId={faction.breakthrough} unlocked />
              </PaxTagged>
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
                    <FactionUnit key={id} unitId={id} />
                  ))}
                </div>
              )}
              {btComponents.planetIds.length > 0 && (
                <PlanetList planetIds={btComponents.planetIds} />
              )}
            </Section>
          )}

        {faction.faction_tech.length > 0 && (
          <Section title="Faction technologies">
            <div className={styles.chipRow}>
              {faction.faction_tech.map((id) => (
                <PaxTagged
                  key={id}
                  category="technologies"
                  id={id}
                  action={componentAction?.("technologies", id)}
                >
                  <Tech techId={id} unresearched {...detailControl("technologies", id)} />
                </PaxTagged>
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
              <PlanetList planetIds={componentPlanets} />
            )}
          </Section>
        )}

        {!hideLeaders && orderedLeaders.length > 0 && (
          <Section title="Leaders">
            <div className={styles.leaderGrid}>
              {orderedLeaders.map((id) => {
                const data = getLeaderById(id);
                const type = (data?.type ?? "agent") as
                  | "agent"
                  | "commander"
                  | "hero";
                return (
                  <PaxTagged
                    key={id}
                    category="leaders"
                    id={id}
                    action={componentAction?.("leaders", id)}
                  >
                    <LeaderChip
                      id={id}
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
                <PaxTagged
                  key={id}
                  category="promissory_notes"
                  id={id}
                  action={componentAction?.("promissory_notes", id)}
                >
                  <PromissoryNote promissoryNoteId={id} />
                </PaxTagged>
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
            ) : requiresTechChoice ? (
              <div className={styles.startRowFull}>
                <dt>Starting technologies</dt>
                <dd>
                  {startingTech ? (
                    <StartingTechChoice
                      faction={faction}
                      value={startingTech.value}
                      onChange={startingTech.onChange}
                    />
                  ) : (
                    <Text size="sm" c="dimmed">
                      This faction chooses {faction.starting_tech_amount} technologies.
                      Assign it to a player (button below) to choose.
                    </Text>
                  )}
                </dd>
              </div>
            ) : (
              faction.starting_tech.length > 0 && (
                <div className={styles.startRowFull}>
                  <dt>Starting technologies</dt>
                  <dd className={styles.startChips}>
                    {faction.starting_tech.map((id) => (
                      <Tech key={id} techId={id} />
                    ))}
                  </dd>
                </div>
              )
            )}
            {faction.home_planets.length > 0 && (
              <div className={styles.startRowFull}>
                <dt>Planets</dt>
                <dd>
                  <PlanetList planetIds={faction.home_planets} />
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
                      <FleetUnitIcon unitId={item.unitId} />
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

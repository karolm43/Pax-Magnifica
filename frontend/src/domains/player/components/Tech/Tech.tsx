import type { CSSProperties } from "react";
import cx from "clsx";
import styles from "./Tech.module.css";
import { searchKey } from "@/domains/search/searchKeys";
import type { Tech as TechData } from "@/entities/data/types";
import { getFactionImage } from "@/entities/lookup/factions";
import { TechCard } from "@/domains/cards/components/TechCard/TechCard";
import { SmoothPopover } from "@/shared/ui/SmoothPopover";
import { useDisclosure } from "@/hooks/useDisclosure";
import {
  getTechData,
  getTechLetter,
  getTechTier,
  TECH_PREREQ_ICON,
  TECH_TYPE_COLOR,
  type TechColor,
} from "@/entities/lookup/tech";
import {
  ObjectGlyph,
  ObjectLabel,
  ObjectShell,
} from "@/domains/player/components/silhouettes/ObjectShell";

type Props = {
  techId: string;
  /** Faction record override (Codex DS catalog; omitted = official lookups). */
  tech?: TechData;
  isExhausted?: boolean;
  synergy?: string[];
  breakthroughUnlocked?: boolean;
  /** A faction tech the player has not researched yet. */
  unresearched?: boolean;
  /** Draw it as a small card (name, prerequisites, start of the text) instead of a one-line chip. */
  card?: boolean;
  /** Właściciel — przyjmowany dla zgodności; menu prawego klawisza usunięte (stan obsługuje gra). */
  playerId?: string;
  /** Components library: the parent owns the popover so its detail survives a content-set change. */
  opened?: boolean;
  onOpenChange?: (opened: boolean) => void;
  keepOpen?: boolean;
};

const getTechColor = (techType: string): string =>
  TECH_TYPE_COLOR[techType] ?? "gray";

/**
 * The second accent colour for a breakthrough synergy: when the player's
 * breakthrough is unlocked and links this tech's colour to another, the edge
 * splits between the two.
 */
function getSynergyPartner(
  synergy: string[] | undefined,
  techColor: string,
): TechColor | undefined {
  if (!synergy) return undefined;
  const colors = synergy
    .map((s) => TECH_TYPE_COLOR[s])
    .filter((c): c is TechColor => Boolean(c));
  if (!colors.includes(techColor as TechColor)) return undefined;
  return colors.find((c) => c !== techColor);
}

function getTechIconSrc(
  faction: string | undefined,
  techType: string,
  color: string,
  techLetter: string | undefined,
): string | undefined {
  if (faction) return getFactionImage(faction);
  if (techLetter) return undefined;
  if (techType === "UNITUPGRADE") return "/UnitUpgradeTech.png";
  if (color === "gray") return undefined;
  return `/${color}.png`;
}

/** The rest of the card face: prerequisites beside the name, the first lines of the text under it. */
function CardBody({ requirements, text }: { requirements?: string; text?: string }) {
  const icons = [...(requirements ?? "")].map((c) => TECH_PREREQ_ICON[c]).filter(Boolean);
  return (
    <>
      <span className={styles.prereqs} aria-hidden="true">
        {icons.map((src, i) => (
          <img key={i} src={src} alt="" />
        ))}
      </span>
      <span className={styles.text}>{text}</span>
    </>
  );
}

/** Circuit module: accent edge, trace into the glyph, chamfer wedge, tier pips. */
export function Tech({
  techId,
  tech: techOverride,
  isExhausted = false,
  synergy,
  breakthroughUnlocked = false,
  unresearched = false,
  card = false,
  opened: controlledOpened,
  onOpenChange,
  keepOpen = false,
}: Props) {
  const disclosure = useDisclosure(false);
  const opened = controlledOpened ?? disclosure.opened;
  const setOpened = onOpenChange ?? disclosure.setOpened;
  const toggle = () => setOpened(!opened);
  const techData = techOverride ?? getTechData(techId);

  if (!techData) return null;

  const color = getTechColor(techData.types[0]);
  const tier = getTechTier(techData.requirements);
  const isFactionTech = !!techData.faction;
  const partner = breakthroughUnlocked
    ? getSynergyPartner(synergy, color)
    : undefined;
  const techLetter = getTechLetter(techData.name);
  const iconSrc = getTechIconSrc(techData.faction, techData.types[0], color, techLetter);
  const state = unresearched ? "locked" : isExhausted ? "exhausted" : undefined;
  const style = {
    "--k": `var(--gd-${color})`,
    ...(partner ? { "--k2": `var(--gd-${partner})` } : {}),
  } as CSSProperties;

  return (
    <SmoothPopover
      opened={opened}
      onChange={setOpened}
      closeOnClickOutside={!keepOpen}
    >
      <SmoothPopover.Target>
        <ObjectShell
          className={cx(styles.tech, card && styles.card)}
          state={state}
          label={unresearched ? `${techData.name} (not researched)` : techData.name}
          onClick={toggle}
          style={style}
          searchKey={searchKey("tech", techId)}
        >
          {techLetter && !iconSrc ? (
            <span className={styles.letter} aria-hidden="true">
              {techLetter}
            </span>
          ) : (
            <ObjectGlyph src={iconSrc} size={isFactionTech ? 16 : 15} />
          )}
          <ObjectLabel>{techData.name}</ObjectLabel>
          {card && <CardBody requirements={techData.requirements} text={techData.text} />}
          {!card && tier > 0 && (
            <span className={styles.pips} aria-hidden="true">
              {Array.from({ length: tier }, (_, i) => (
                <i key={i} />
              ))}
            </span>
          )}
        </ObjectShell>
      </SmoothPopover.Target>
      <SmoothPopover.Dropdown p={0}>
        <TechCard techId={techId} tech={techData} />
      </SmoothPopover.Dropdown>
    </SmoothPopover>
  );
}

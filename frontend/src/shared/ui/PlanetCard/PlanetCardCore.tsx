import { type CSSProperties, type ReactNode } from "react";
import cx from "clsx";
import { Image } from "@/ds";
import { getAttachmentData } from "@/entities/lookup/attachments";
import { lookupCardLore } from "@/entities/lore/lookupLore";
import { usePlanetAbilityExhausted } from "@/hooks/usePlanetAbilityExhausted";
import { assetUrl } from "@/shared/assets/resolveAsset";
import { onTokenArtError } from "@/shared/assets/tokenArt";
import { CircularFactionIcon } from "@/shared/ui/CircularFactionIcon";
import { DetailsCard } from "@/shared/ui/DetailsCard";
import InfluenceIcon from "@/shared/ui/InfluenceIcon";
import { lowPriorityImageProps } from "@/shared/ui/imageLoading";
import { TechSkipIcon, TECH_SKIP_IMAGES, type TechType } from "@/shared/ui/TechSkipIcon";
import styles from "./PlanetCardCore.module.css";
import type { PlanetCardModel } from "./planetCardModel";

/*
 * The shared planet card core. Every screen that shows a planet composes these
 * pieces, so the same planet always presents the same name, values, skips,
 * attachments, legendary ability and owner/exhausted state. Layout belongs to
 * the screen: the rack card stacks them into a narrow tile, the details sheet
 * hands them to `DetailsCard`, the invasion window puts them in a panel header.
 */

const STACKED_ICON_SIZE = 16;
const STACKED_ICON_GAP = 1;
const STACKED_ICON_PADDING = 1;

const LEGENDARY_ICON = assetUrl("/planet_cards/pc_legendary_rdy.png");

/** Stacks every icon vertically as layered backgrounds of a single element. */
function getStackedIconStyle(iconSources: string[]): CSSProperties {
  const count = iconSources.length;
  return {
    width: `${STACKED_ICON_SIZE + STACKED_ICON_PADDING * 2}px`,
    height: `${
      STACKED_ICON_PADDING * 2 +
      count * STACKED_ICON_SIZE +
      Math.max(0, count - 1) * STACKED_ICON_GAP
    }px`,
    backgroundImage: iconSources.map((src) => `url("${src}")`).join(", "),
    backgroundPosition: iconSources
      .map(
        (_, index) =>
          `center ${STACKED_ICON_PADDING + index * (STACKED_ICON_SIZE + STACKED_ICON_GAP)}px`,
      )
      .join(", "),
    backgroundSize: iconSources
      .map(() => `${STACKED_ICON_SIZE}px ${STACKED_ICON_SIZE}px`)
      .join(", "),
    backgroundRepeat: iconSources.map(() => "no-repeat").join(", "),
  };
}

function signed(value: number) {
  return `${value > 0 ? "+" : ""}${value}`;
}

function Bonus({ value }: { value: number }) {
  if (value === 0) return null;
  return <em>{signed(value)}</em>;
}

/* --- Mark ----------------------------------------------------------------- */

/** Faction flag, single trait icon or trait combo: the planet's own glyph. */
export function PlanetGlyph({
  model,
  size = 26,
}: {
  model: PlanetCardModel;
  size?: number;
}) {
  if (!model.planetIconSrc) return null;
  return (
    <Image
      {...lowPriorityImageProps}
      src={model.planetIconSrc}
      onError={onTokenArtError}
      alt={model.planetIconAlt}
      w={size}
      h={size}
    />
  );
}

/* --- Values --------------------------------------------------------------- */

export type PlanetValuesLayout = "stack" | "inline" | "facts";

/**
 * Resources and influence of the planet, attachment bonuses included (and the
 * tile's own numbers when the server computed them).
 *
 * - `stack`: the printed-card look of the rack — figures over their symbols.
 * - `inline`: a one-line summary for panel headers ("3 res · 2 inf").
 * - `facts`: the details sheet's glyph row, printed value plus its `+1`.
 */
export function PlanetValues({
  model,
  layout = "inline",
  className,
}: {
  model: PlanetCardModel;
  layout?: PlanetValuesLayout;
  /** Placement belongs to the screen; appearance lives here. */
  className?: string;
}) {
  if (layout === "stack") {
    return (
      <div
        className={cx(styles.values, className)}
        data-exhausted={model.isExhausted || undefined}
      >
        {model.skipIconSources.length > 0 && (
          <span
            className={styles.skipStack}
            style={getStackedIconStyle(model.skipIconSources)}
          />
        )}
        {!model.influenceOnly && (
          <span className={cx(styles.value, styles.resourceValue)}>
            {model.resources}
          </span>
        )}
        <span className={cx(styles.value, styles.influenceValue)}>
          {model.influence}
        </span>
      </div>
    );
  }

  if (layout === "facts") {
    const facts = [
      ...(!model.influenceOnly
        ? [
            {
              key: "res",
              icon: <Image src="/pa_resources.png" alt="" w={18} h={18} />,
              value: model.baseResources,
              bonus: <Bonus value={model.resourcesBonus} />,
              label: model.baseResources === 1 ? "resource" : "resources",
            },
          ]
        : []),
      {
        key: "inf",
        icon: <InfluenceIcon size={18} />,
        value: model.baseInfluence,
        bonus: <Bonus value={model.influenceBonus} />,
        label: "influence",
      },
      ...(model.skipIconSources.length > 0
        ? [
            {
              key: "skip",
              icon: <PlanetSkips model={model} size={16} />,
              label: "skip",
            },
          ]
        : []),
    ];
    return <DetailsCard.Facts facts={facts} />;
  }

  return (
    <span className={styles.inlineValues}>
      {model.influenceOnly ? `${model.influence} inf` : `${model.resources} res · ${model.influence} inf`}
    </span>
  );
}

/* --- Tech specialties ----------------------------------------------------- */

/** Printed and attachment-granted skips as a row of icons. */
export function PlanetSkips({
  model,
  size = 16,
}: {
  model: PlanetCardModel;
  size?: number;
}) {
  // Data markers like `NONUNITSKIP` have no printed colour to show.
  const skips = model.techSpecialties.filter(
    (specialty) => specialty.toLowerCase() in TECH_SKIP_IMAGES,
  );
  if (skips.length === 0) return null;
  return (
    <span className={styles.skips}>
      {skips.map((specialty, index) => (
        <TechSkipIcon
          key={`${specialty}-${index}`}
          techType={specialty.toLowerCase() as TechType}
          size={size}
        />
      ))}
    </span>
  );
}

/* --- Attachments ---------------------------------------------------------- */

function describeAttachment(attachmentId: string): string {
  const data = getAttachmentData(attachmentId);
  if (!data) return attachmentId;
  const mods = [
    data.resourcesModifier ? `+${data.resourcesModifier} resources` : null,
    data.influenceModifier ? `+${data.influenceModifier} influence` : null,
    data.techSpeciality?.length
      ? `${data.techSpeciality.join(", ").toLowerCase()} skip`
      : null,
  ].filter(Boolean);
  return mods.length > 0
    ? `${data.name || attachmentId} (${mods.join(", ")})`
    : data.name || attachmentId;
}

/**
 * The attachment tokens themselves. `sm` is the dense variant for panel
 * headers; the default size is the rack's spend-picker strip.
 */
export function PlanetAttachmentStrip({
  attachments,
  size = "md",
}: {
  attachments: string[];
  size?: "md" | "sm";
}) {
  if (attachments.length === 0) return null;
  const label = attachments.map(describeAttachment).join(" · ");
  return (
    <span
      className={styles.attachmentStrip}
      data-size={size === "sm" ? "sm" : undefined}
      role="img"
      aria-label={`Attachments: ${label}`}
      title={label}
    >
      {attachments.map((id, index) => {
        const data = getAttachmentData(id);
        return data ? (
          <img
            key={`${id}-${index}`}
            src={assetUrl(`/attachment_token/${data.imagePath}`)}
            alt=""
          />
        ) : null;
      })}
    </span>
  );
}

/** The folded corner marking attachments on the narrow rack card. */
export function PlanetAttachmentCorner({
  model,
}: {
  model: PlanetCardModel;
}) {
  if (model.attachments.length === 0) return null;
  return (
    <span
      className={styles.attachmentCorner}
      data-exhausted={model.isExhausted || undefined}
      role="img"
      aria-label="Has attachments"
      title="Has attachments"
    />
  );
}

function AttachmentRow({ attachmentId }: { attachmentId: string }) {
  const data = getAttachmentData(attachmentId);
  if (!data) return null;
  const lore = lookupCardLore("attachment", attachmentId);
  const skips = data.techSpeciality?.length
    ? data.techSpeciality.join(", ").toLowerCase()
    : null;

  return (
    <div className={styles.attachmentRow}>
      <img src={assetUrl(`/attachment_token/${data.imagePath}`)} alt="" />
      <span className={styles.attachmentName}>
        {data.name || attachmentId}
      </span>
      <span className={styles.attachmentMods}>
        {data.resourcesModifier ? (
          <span>
            <Image src="/pa_resources.png" alt="Resources" w={12} h={12} />+
            {data.resourcesModifier}
          </span>
        ) : null}
        {data.influenceModifier ? (
          <span>
            <InfluenceIcon size={12} />+{data.influenceModifier}
          </span>
        ) : null}
        {skips && <span>{skips} skip</span>}
      </span>
      {lore && <p className={styles.attachmentLore}>{lore}</p>}
    </div>
  );
}

/** Attachments as the details sheet lists them: token, modifiers, lore. */
export function PlanetAttachmentList({
  model,
}: {
  model: PlanetCardModel;
}) {
  if (model.attachments.length === 0) return null;
  return (
    <DetailsCard.Section
      title="Attachments"
      content={
        <div className={styles.attachmentsGrid}>
          {model.attachments.map((attachmentId, index) => (
            <AttachmentRow
              key={`${attachmentId}-${index}`}
              attachmentId={attachmentId}
            />
          ))}
        </div>
      }
    />
  );
}

/** Attachment tokens (`strip`) or the details sheet's rows (`list`). */
export function PlanetAttachments({
  model,
  variant = "strip",
  size = "md",
}: {
  model: PlanetCardModel;
  variant?: "strip" | "list";
  size?: "md" | "sm";
}) {
  if (variant === "list") return <PlanetAttachmentList model={model} />;
  return (
    <PlanetAttachmentStrip attachments={model.attachments} size={size} />
  );
}

/* --- Legendary ability ---------------------------------------------------- */

/**
 * The details sheet's legendary ability block. Panels mark a legendary planet
 * with the `Legendary` badge through `PlanetStatus` instead.
 */
export function PlanetLegendary({ model }: { model: PlanetCardModel }) {
  const exhausted = usePlanetAbilityExhausted(model.planetId);
  if (!model.legendaryAbilityText) return null;
  return (
    <DetailsCard.Section
      title={
        <span className={styles.legendaryTitle} data-exhausted={exhausted || undefined}>
          <Image src={LEGENDARY_ICON} alt="" w={14} h={14} />
          {model.legendaryAbilityName ?? "Legendary ability"}
          {exhausted && (
            <span className={styles.badge} data-tone="exhausted">
              Exhausted
            </span>
          )}
        </span>
      }
      content={model.legendaryAbilityText}
    />
  );
}

/* --- Owner / state -------------------------------------------------------- */

/**
 * Who holds the planet and whether it is spent. `owner` overrides the tile's
 * controller for screens that track it separately (the invasion window).
 */
export function PlanetStatus({
  model,
  owner,
  badgeClassName,
  ownerClassName,
}: {
  model: PlanetCardModel;
  owner?: string | null;
  /** Screens with their own badge skin (the invasion panel) pass it here. */
  badgeClassName?: string;
  ownerClassName?: string;
}) {
  const controller = owner === undefined ? model.controlledBy : owner;

  return (
    <>
      {controller ? (
        <span
          className={cx(styles.owner, ownerClassName)}
          title={`Controlled by ${controller}`}
        >
          <CircularFactionIcon faction={controller} size={20} />
        </span>
      ) : (
        <span className={cx(styles.badge, badgeClassName)}>Uncontrolled</span>
      )}
      {model.isExhausted && (
        <span className={cx(styles.badge, badgeClassName)} data-tone="exhausted">
          Exhausted
        </span>
      )}
      {model.isLegendary && (
        <span
          className={cx(styles.badge, badgeClassName)}
          data-tone="legendary"
        >
          <Image src={LEGENDARY_ICON} alt="" w={12} h={12} /> Legendary
        </span>
      )}
    </>
  );
}

/* --- Header identity ------------------------------------------------------ */

/**
 * A planet's header for panel-style screens: mark, name, values line, state.
 * `aside` takes screen-specific badges (planetary shield, space cannon,
 * contested) that have nothing to do with the card itself.
 */
export function PlanetCardCore({
  model,
  aside,
  glyphSize = 22,
  className,
  badgeClassName,
  ownerClassName,
  owner,
}: {
  model: PlanetCardModel;
  aside?: ReactNode;
  glyphSize?: number;
  className?: string;
  badgeClassName?: string;
  ownerClassName?: string;
  owner?: string | null;
}) {
  return (
    <div className={cx(styles.identity, className)}>
      <div className={styles.identityMain}>
        <PlanetGlyph model={model} size={glyphSize} />
        <div className={styles.identityText}>
          <b className={styles.identityName}>{model.name}</b>
          <small className={styles.identityMeta}>
            <PlanetValues model={model} layout="inline" />
            {model.planetType ? ` · ${model.typeLabel.toLowerCase()}` : ""}
          </small>
        </div>
      </div>
      <div className={styles.identityAside}>
        <PlanetStatus
          model={model}
          owner={owner}
          badgeClassName={badgeClassName}
          ownerClassName={ownerClassName}
        />
        {aside}
      </div>
    </div>
  );
}

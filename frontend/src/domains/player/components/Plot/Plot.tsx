import { Box, Text, Stack, Group } from "@/ds";
import { SmoothPopover } from "@/shared/ui/SmoothPopover";
import { useDisclosure } from "@/hooks/useDisclosure";
import type { ReactElement } from "react";
import styles from "./Plot.module.css";
import { Chip } from "@/shared/ui/primitives/Chip";
import { CircularFactionIcon } from "@/shared/ui/CircularFactionIcon";
import type { PlotCard } from "@/entities/data/types";
import { DetailsCard } from "@/shared/ui/DetailsCard";
import { variantEntry } from "@/entities/lookup/variantData";
import { lookupCardLore } from "@/entities/lore/lookupLore";
import { plotCardDescription } from "@/domains/setup/factionComponents";

/** Tekst karty Plot: errata modułu wariantu gry (np. Black Spectrum) albo wersja oficjalna. */
function plotText(alias: string): string | undefined {
  const entry = variantEntry("genericcards", alias.toLowerCase());
  return typeof entry?.text === "string" ? entry.text : plotCardDescription(alias, false);
}

type Props = {
  plotCard: PlotCard;
  faction?: string;
  compact?: boolean;
};

const MAX_PLOT_SLOTS = 4;

export function Plot({ plotCard, faction, compact = false }: Props) {
  const { opened, setOpened, toggle } = useDisclosure(false);

  /* A plot's name is public once revealed (The Blade's Orchestra); while it is facedown only
     its owner receives the id (RULES.md 62.30) - they see it, marked as hidden from others. */
  const faceUp =
    plotCard.revealed ?? (faction === "obsidian" || !!faction?.startsWith("franken"));
  const isRevealed = !!plotCard.plotAlias;
  const secretToOthers = isRevealed && !faceUp;
  const displayName = plotCard.plotAlias
    ? plotCard.plotAlias.charAt(0).toUpperCase() + plotCard.plotAlias.slice(1)
    : undefined;
  // Tekst efektu ujawnionego plotu — errata modułu wariantu gry albo wersja oficjalna.
  const effectText =
    isRevealed && plotCard.plotAlias ? plotText(plotCard.plotAlias) : undefined;

  // Lore karty (entities/lore/cardLore.ts) — widoczne tylko po ujawnieniu plotu.
  const plotLore =
    isRevealed && plotCard.plotAlias ? lookupCardLore("plot", plotCard.plotAlias.toLowerCase()) : null;

  const renderFactionSlots = (): ReactElement[] =>
    Array.from({ length: MAX_PLOT_SLOTS }, (_, i) =>
      i < plotCard.factions.length ? (
        <Box key={`faction-${i}`} display="flex" style={{ flexShrink: 0 }}>
          <CircularFactionIcon faction={plotCard.factions[i]} size={18} />
        </Box>
      ) : (
        <Box
          key={`empty-${i}`}
          w={18}
          h={18}
          display="flex"
          style={{ flexShrink: 0 }}
        >
          <Box className={styles.tokenSeat} />
        </Box>
      )
    );

  /*
   * The claim seats are what makes a plot a plot. Nothing else in the player
   * area is a fixed row of four, so the silhouette identifies the compartment
   * before any label does — and the count is real information: how many
   * factions have already signed on to this scheme.
   */
  const renderCompactSeats = (): ReactElement[] =>
    Array.from({ length: MAX_PLOT_SLOTS }, (_, i) => {
      const claimant = plotCard.factions[i];
      return claimant ? (
        <CircularFactionIcon key={`claim-${i}`} faction={claimant} size={13} />
      ) : (
        <Box key={`claim-${i}`} className={styles.tokenSeatSm} />
      );
    });

  const chipContent = compact ? (
    <Stack gap={3} align="center" className={styles.compactContent}>
      <Group gap={5} wrap="nowrap" align="center" justify="center">
        <Text size="xs" fw={700} className={styles.compactId}>
          #{plotCard.identifier}
        </Text>
        {isRevealed ? (
          <Text size="xs" fw={700} className={styles.compactName}>
            {displayName}
          </Text>
        ) : (
          /* Redacted rather than the word "Hidden": a column of plots then
             shows at a glance which ones have been cracked open. */
          <span
            className={styles.redaction}
            role="img"
            aria-label="Name not yet revealed"
          />
        )}
      </Group>
      <Group gap={6} wrap="nowrap" className={styles.compactSeats}>
        {renderCompactSeats()}
      </Group>
    </Stack>
  ) : (
    <Stack gap={2} align="center">
      <Group gap={2} justify="center" wrap="wrap">
        {renderFactionSlots()}
      </Group>
      {isRevealed ? (
        <>
          <Text
            size="xs"
            fw={600}
            ta="center"
            tt="uppercase"
            c="white"
            style={{
              letterSpacing: "0.3px",
              textShadow: "0 1px 1px rgba(0, 0, 0, 0.62)",
              lineHeight: 1.1,
            }}
          >
            {displayName}
          </Text>
          <Text
            size="xs"
            ff="mono"
            ta="center"
            style={{ letterSpacing: "0.3px", opacity: 0.7 }}
          >
            #{plotCard.identifier}
          </Text>
        </>
      ) : (
        <>
          <Text
            size="md"
            fw={700}
            ff="mono"
            ta="center"
            c="white"
            style={{
              letterSpacing: "0.5px",
              textShadow: "0 1px 1px rgba(0, 0, 0, 0.7)",
              lineHeight: 1.1,
            }}
          >
            #{plotCard.identifier}
          </Text>
          <Text
            size="xs"
            ta="center"
            c="dimmed"
            style={{ letterSpacing: "0.2px", opacity: 0.8 }}
          >
            Hidden Plot
          </Text>
        </>
      )}
    </Stack>
  );

  return (
    <SmoothPopover opened={opened} onChange={setOpened}>
      <SmoothPopover.Target>
        <Box miw={compact ? undefined : 60}>
          <Chip
            className={compact ? styles.plotCardCompact : styles.plotCard}
            accent="gray"
            onClick={toggle}
            strong={!compact}
            px="xs"
            py={compact ? 2 : 6}
          >
            {chipContent}
          </Chip>
        </Box>
      </SmoothPopover.Target>
      <SmoothPopover.Dropdown p={0}>
        <DetailsCard width={300} color="red">
          <Stack gap="md">
            <DetailsCard.Title
              title={
                isRevealed
                  ? `${displayName} (Plot #${plotCard.identifier})`
                  : `Hidden Plot Card #${plotCard.identifier}`
              }
              subtitle={`Plot Card #${plotCard.identifier}`}
            />
            {!isRevealed && (
              <Text size="sm" c="dimmed">
                This plot card has not been revealed yet. The plot name will be
                shown when the Firmament player becomes the Obsidian.
              </Text>
            )}
            {secretToOthers && (
              <Text size="sm" c="dimmed">
                Facedown - only you can see which plot this is. It is revealed when you
                become the Obsidian.
              </Text>
            )}
            {effectText && (
              <Text size="sm" style={{ whiteSpace: "pre-line" }}>
                {effectText}
              </Text>
            )}
            {plotLore && <DetailsCard.Flavor quiet>{plotLore}</DetailsCard.Flavor>}
            {plotCard.factions.length > 0 && (
              <Stack gap="xs">
                <Text size="sm" fw={600}>
                  Control Tokens:
                </Text>
                <Stack gap={8}>
                  {plotCard.factions.map((faction, index) => (
                    <Group key={index} gap="xs">
                      <CircularFactionIcon faction={faction} size={20} />
                      <Text size="sm">{faction}</Text>
                    </Group>
                  ))}
                </Stack>
              </Stack>
            )}
          </Stack>
        </DetailsCard>
      </SmoothPopover.Dropdown>
    </SmoothPopover>
  );
}

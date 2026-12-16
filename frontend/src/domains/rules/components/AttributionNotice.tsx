/**
 * Rules content attribution and license (Attribution_Notice, Req 8): one quiet line under the
 * topic index — the user removed the banner above the rules (2026-11-24).
 *
 * Based on `docs/rules_tirules/SOURCE.md`: rules text © Fantasy Flight Games; the dump comes
 * from the tirules repository (GPL-3.0), scraped from tirules2.com. Links open in a new tab.
 *
 * A page with PAX 1.0 rulings carries a second line (T-0188): the dump attribution is wrong
 * for our own PAX text, so the reader is told that the marked sections are ours.
 */

import { Box, Text, Anchor } from "@/ds";
import { PAX_VERSION_LABEL } from "@/entities/data/officialSources";

/** Rules source site (attribution link, opens in a new tab). */
const TIRULES_URL = "https://www.tirules2.com/";

export type AttributionNoticeProps = {
  /** `true` when the open topic shows PAX 1.0 rulings (merged page or PAX-only topic). */
  pax?: boolean;
};

/**
 * Renderuje trwały baner atrybucji z linkiem „tirules2.com" jako External_Link.
 *
 * Komponent jest czysto prezentacyjny i bezstanowy — montowany raz w układzie
 * strony (`RulesBrowserPage`, zadanie 10.1), aby był widoczny przez cały czas
 * korzystania z przeglądarki Zasad.
 */
export function AttributionNotice({ pax = false }: AttributionNoticeProps) {
  return (
    <Box
      role="contentinfo"
      aria-label="Rules content attribution and license"
      style={{ paddingTop: "var(--ds-space-xs)", opacity: 0.8 }}
    >
      <Text size="xs" style={{ color: "var(--ds-ink-lo)" }}>
        Rules © Fantasy Flight Games · via{" "}
        <Anchor href={TIRULES_URL} target="_blank" rel="noopener noreferrer">
          tirules2.com
        </Anchor>{" "}
        (
        <Anchor
          href="https://github.com/dangothemango/tirules"
          target="_blank"
          rel="noopener noreferrer"
        >
          GPL-3.0
        </Anchor>
        )
      </Text>
      {pax ? (
        <Text size="xs" style={{ color: "var(--ds-ink-lo)" }}>
          Sections marked with the PAX symbol are Custodian Engine&apos;s own{" "}
          {PAX_VERSION_LABEL} rulings.
        </Text>
      ) : null}
    </Box>
  );
}

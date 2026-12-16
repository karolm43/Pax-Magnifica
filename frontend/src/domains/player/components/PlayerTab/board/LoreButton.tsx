import { Fragment, useState } from "react";
import { IconBook2 } from "@tabler/icons-react";
import { Button } from "@/ds";
import { DS_FACTION_LORE } from "@/entities/lore/dsFactionLore";
import { getFactionLore, loreToBlocks } from "@/entities/lore/factionLore";
import { attribution, quoted } from "@/entities/lore/typography";
import { useLoreUnlock } from "@/entities/lore/useLoreUnlock";
import { AppModal } from "@/shared/ui/AppModal";
import { TUTORIAL_TARGETS, tutorialTarget } from "@/domains/tutorial/targets";
import styles from "./LoreButton.module.css";

/** The faction quote without pasted-in quotation marks or a leading dash (added on render). */
export function factionQuote(faction: string): { quote?: string; author?: string } {
  const lore = getFactionLore(faction) ?? DS_FACTION_LORE[faction];
  const quote = lore?.quote?.trim().replace(/^["“”„«»]+|["“”„«»]+$/g, "").trim() || undefined;
  const author = lore?.quoteAuthor?.trim().replace(/^[—–-]\s*/, "") || undefined;
  return { quote, author: quote ? author : undefined };
}

/** Full faction lore in a window - read mid-game without leaving the table. */
export function LoreButton({ faction, factionName }: { faction: string; factionName: string }) {
  const [opened, setOpened] = useState(false);
  const paywall = useLoreUnlock();
  const data = getFactionLore(faction) ?? DS_FACTION_LORE[faction];
  const blocks = loreToBlocks(data?.lore);
  if (blocks.length === 0) return null;
  const { quote, author } = factionQuote(faction);
  const firstRedactedIndex = blocks.findIndex((b) => b.redacted);

  return (
    <>
      <Button
        variant="subtle"
        size="xs"
        leftSection={<IconBook2 size={14} aria-hidden="true" />}
        onClick={() => setOpened(true)}
        {...tutorialTarget(TUTORIAL_TARGETS.loreButton)}
      >
        Lore
      </Button>
      <AppModal opened={opened} onClose={() => setOpened(false)} title={factionName} size="lg">
        <article className={styles.lore} lang="en">
          {quote && <blockquote className={styles.loreQuote}>{quoted(quote)}</blockquote>}
          {author && <p className={styles.loreAuthor}>{attribution(author)}</p>}
          {blocks.map((block, i) => {
            const text = block.redacted ? (
              <span
                className={styles.redactedText}
                data-redacted={paywall.unlocked ? "false" : "true"}
                data-authorizing={paywall.authorizing ? "true" : undefined}
                aria-hidden={!paywall.unlocked || undefined}
              >
                {block.text}
              </span>
            ) : (
              block.text
            );

            const banner =
              i === firstRedactedIndex ? (
                <div
                  className={`${styles.paywallBar} ${
                    paywall.unlocked ? styles.paywallBarUnlocked : ""
                  }`}
                >
                  <div className={styles.paywallCopy}>
                    <span className={styles.paywallBadge}>
                      {paywall.unlocked
                        ? "Subscriber clearance active"
                        : "Bentor Intelligence Ledger"}
                    </span>
                    {!paywall.unlocked && data?.paywallNotice && (
                      <p className={styles.paywallNotice}>{data.paywallNotice}</p>
                    )}
                  </div>
                  <button
                    type="button"
                    className={styles.unlockBtn}
                    disabled={paywall.authorizing}
                    onClick={paywall.toggle}
                  >
                    {paywall.authorizing
                      ? "Authorizing…"
                      : paywall.unlocked
                        ? "Lock preview"
                        : "Unlock"}
                  </button>
                </div>
              ) : null;

            return (
              <Fragment key={i}>
                {banner}
                {block.kind === "heading" ? (
                  <h3>{text}</h3>
                ) : block.kind === "quote" ? (
                  <blockquote className={styles.loreQuote}>{text}</blockquote>
                ) : (
                  <p data-tone={block.tone}>{text}</p>
                )}
              </Fragment>
            );
          })}
        </article>
      </AppModal>
    </>
  );
}

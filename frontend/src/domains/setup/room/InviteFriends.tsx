/* The host's invite links, on screen only while a seat is open (T-0474; own file T-0882). */
import { useState } from "react";
import { Button } from "@/ds";
import { copyLink } from "./copyLink";
import styles from "./InviteFriends.module.css";

export function InviteFriends({
  links,
  listed,
}: {
  links: readonly string[];
  listed: boolean;
}) {
  const [copied, setCopied] = useState<string | null>(null);

  const copy = async (link: string) => {
    if (await copyLink(link)) setCopied(link);
  };

  return (
    <section className={styles.invite} aria-label="Invite friends">
      <h2 className={styles.title}>Invite friends</h2>
      <p className={styles.hint}>
        {listed
          ? "Friends in your network see this lobby under Play. You can also send a link."
          : "This lobby is not listed. Send your friends a link."}
      </p>
      {links.length === 0 ? (
        <p className={styles.error}>
          No network address found. Is ZeroTier connected?
        </p>
      ) : (
        links.map((link) => (
          <div key={link} className={styles.row}>
            <code className={styles.link}>{link}</code>
            <Button
              variant="default"
              size="sm"
              aria-label={`Copy ${link}`}
              onClick={() => void copy(link)}
            >
              {copied === link ? "Copied" : "Copy"}
            </Button>
          </div>
        ))
      )}
    </section>
  );
}

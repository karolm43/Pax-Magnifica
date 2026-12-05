import { Image } from "@/ds";
import { SmoothPopover } from "@/shared/ui/SmoothPopover";
import { LeaderDetailsCard } from "@/domains/cards/components/LeaderDetailsCard";
import { getLeaderById } from "@/entities/lookup/leaders";
import styles from "./CompactLeader.module.css";
import { useDisclosure } from "@/hooks/useDisclosure";
import { lowPriorityImageProps } from "@/shared/ui/imageLoading";
import { searchKey, searchTarget } from "@/domains/search/searchKeys";

type Props = {
  id: string;
  exhausted: boolean;
  locked: boolean;
  /** Another faction's commander used through an alliance ability (Alliance, Yin Ascendant). */
  alliance?: boolean;
  /** Właściciel — przyjmowany dla zgodności; menu prawego klawisza usunięte (stan obsługuje gra). */
  playerId?: string;
};

export function CompactLeader({ id, exhausted, locked, alliance = false }: Props) {
  const { opened, setOpened, toggle } = useDisclosure(false);
  const shouldShowGreen = !exhausted && !locked;
  // Same wording as the dossier row (LeaderChip), so both layouts name a borrowed commander alike.
  const label = `${getLeaderById(id)?.name ?? id}${alliance ? " · alliance" : ""}`;

  return (
    <SmoothPopover opened={opened} onChange={setOpened}>
      <SmoothPopover.Target>
        <div
          className={`${styles.compact} ${shouldShowGreen ? styles.active : styles.inactive}`}
          onClick={toggle}
          role="button"
          tabIndex={0}
          aria-label={label}
          title={label}
          data-alliance={alliance || undefined}
          {...searchTarget(searchKey("leader", id))}
          onKeyDown={(e) => {
            if (e.key === "Enter" || e.key === " ") {
              e.preventDefault();
              toggle();
            }
          }}
        >
          <div className={styles.imageFrame}>
            <Image
              {...lowPriorityImageProps}
              src={`/leaders/${id}.webp`}
              className={styles.image}
            />
            {alliance && (
              <span className={styles.allianceTag} aria-hidden="true">
                ally
              </span>
            )}
          </div>
        </div>
      </SmoothPopover.Target>
      <SmoothPopover.Dropdown p={0}>
        <LeaderDetailsCard leaderId={id} />
      </SmoothPopover.Dropdown>
    </SmoothPopover>
  );
}

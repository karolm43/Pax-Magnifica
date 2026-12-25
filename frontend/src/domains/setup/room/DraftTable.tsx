/*
 * Draft table layout (T-0527): the lobby screen's structural grid, ready
 * for the Milty draft block to fill. Slots:
 * - `orderStrip` — pick-order strip on top (absent in Standard: not rendered);
 * - `seats` — narrow seat list on the left, each seat's picks shown;
 * - `tabs` — centre tabs (Factions today; Milty adds Slices/Positions).
 *   The tab list is hidden while there is only one tab;
 * - `map` — fixed map preview on the right;
 * - `side` - invites and chat under the map;
 * - `start` - the Start button with its reason, last in the right column, never hidden.
 * Keyboard and ARIA come from the DS Tabs. Visual design is T-0528; this
 * file owns only the grid.
 */
import { useEffect, useState, type ReactNode } from "react";
import { Tabs } from "@/ds";
import styles from "./DraftTable.module.css";

export interface DraftTableTab {
  id: string;
  label: string;
  content: ReactNode;
}

export function DraftTable({
  orderStrip,
  seats,
  tabs,
  map,
  side,
  start,
}: {
  orderStrip?: ReactNode;
  seats: ReactNode;
  tabs: DraftTableTab[];
  map: ReactNode;
  side: ReactNode;
  start?: ReactNode;
}) {
  const [activeTab, setActiveTab] = useState<string | null>(tabs[0]?.id ?? null);

  // A tab list that loses the active tab (dynamic tabs in later blocks)
  // falls back to its first tab.
  useEffect(() => {
    if (activeTab === null || !tabs.some((t) => t.id === activeTab)) {
      setActiveTab(tabs[0]?.id ?? null);
    }
  }, [tabs, activeTab]);

  return (
    <div className={`${styles.table} ${orderStrip ? styles.hasOrder : ""}`}>
      {orderStrip ? (
        <div className={styles.orderStrip} data-slot="order">
          {orderStrip}
        </div>
      ) : null}

      <aside className={styles.seats} data-slot="seats" aria-label="Seats">
        {seats}
      </aside>

      <section className={styles.centre} data-slot="centre" aria-label="Draft board">
        <Tabs value={activeTab ?? undefined} onChange={setActiveTab} className={styles.centreTabs}>
          {tabs.length > 1 ? (
            <Tabs.List aria-label="Draft sections">
              {tabs.map((tab) => (
                <Tabs.Tab key={tab.id} value={tab.id}>
                  {tab.label}
                </Tabs.Tab>
              ))}
            </Tabs.List>
          ) : null}
          {tabs.map((tab) => (
            <Tabs.Panel key={tab.id} value={tab.id} className={styles.panel}>
              {tab.content}
            </Tabs.Panel>
          ))}
        </Tabs>
      </section>

      <div className={styles.map} data-slot="map" aria-label="Map">
        {map}
      </div>

      <div className={styles.side} data-slot="side">
        {side}
      </div>

      {start ? (
        <div className={styles.start} data-slot="start">
          {start}
        </div>
      ) : null}
    </div>
  );
}

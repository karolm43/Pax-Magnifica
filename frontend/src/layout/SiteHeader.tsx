import type { ReactNode } from "react";
import { AppHeader } from "@/shared/ui/AppHeader";
import { GamesBar } from "@/layout/GamesBar";
import { WhoAmIBadge } from "@/domains/network/WhoAmIBadge";
import { LiveBadge } from "@/domains/network/LiveBadge";
import { TurnStatusChip } from "@/domains/network/TurnStatusChip";
import { TacticalTrail } from "@/domains/game-shell/components/TacticalTrail/TacticalTrail.tsx";
import mapClasses from "@/shared/ui/map/MapUI.module.css";

type SiteHeaderProps = {
  currentMapId?: string;
  children?: ReactNode;
};

export function SiteHeader({ currentMapId, children }: SiteHeaderProps) {
  return (
    <AppHeader groupProps={{ className: mapClasses.newHeaderGroup }}>
      <div style={{ flex: "0 1 auto", minWidth: 0, maxWidth: "calc(15vw / var(--ui-scale))" }}>
        <GamesBar currentMapId={currentMapId} />
      </div>
      {/* „Kim gram" — zawsze widoczne w rogu (gra sieciowa: moje miejsce z tokenu). */}
      <WhoAmIBadge />
      {/* Status tury gry sieciowej (Your move / Waiting for…) — element nagłówka, nie nakładka. */}
      <TurnStatusChip />
      {currentMapId && <TacticalTrail />}
      <LiveBadge />
      {children}
    </AppHeader>
  );
}

import type { CSSProperties, ReactNode } from "react";
import { Button, WindowControls } from "@/ds";
import { getPlanetData } from "@/entities/lookup/planets";
import { relicPlanetName } from "@/shared/ui/PlanetCard";
import { CommoditiesSwitch } from "@/domains/offers/CommoditiesSwitch";
import { PaymentTiles } from "@/domains/offers/PaymentTiles";
import { CommandPools } from "@/shared/ui/CommandPools/CommandPools";
import { autoPay } from "@/domains/technology/techModel";
import {
  splitTotal,
  type PoolSplit,
  type PromptPlayer,
} from "./strategyPrompt";
import styles from "./StrategyPrompt.module.css";
import { PHASE_WINDOW } from "@/hooks/useDecisionZone";
import { MilitarySupportPrompt } from "./cards/MilitarySupport";

/** Oprawa okna karty: nagłówek z kolorem karty, treść i stopka z akcjami. */
export function PromptShell({
  hue,
  initiative,
  title,
  badge,
  subtitle,
  children,
  footer,
}: {
  hue: string;
  initiative: number;
  title: string;
  badge: string;
  subtitle?: string;
  children: ReactNode;
  footer?: ReactNode;
}) {
  return (
    <div className={styles.shell} style={{ "--sc-hue": hue } as CSSProperties} {...PHASE_WINDOW}>
      <div className={styles.head}>
        <span className={styles.disc}>{initiative}</span>
        <span className={styles.headText}>
          <span className={styles.headTitle} role="heading" aria-level={2}>{title}</span>
          {subtitle ? <span className={styles.headSub}>{subtitle}</span> : null}
        </span>
        <span className={styles.badge}>{badge}</span>
        {/* Minimize / close of the enclosing window (AppModal, PromptDock) - in this row. */}
        <WindowControls />
      </div>
      {/* Military Support (PAX): the Sol player resolves this ability, so the note's holder may
          play it right here (the engine already gates playability on the reaction window). */}
      {badge === "Secondary" ? <MilitarySupportPrompt /> : null}
      {children}
      {footer ? <div className={styles.footer}>{footer}</div> : null}
    </div>
  );
}

export function Section({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className={styles.section}>
      <h4 className={styles.sectionTitle}>{title}</h4>
      {children}
    </section>
  );
}

export function Hint({ children }: { children: ReactNode }) {
  return <p className={styles.hint}>{children}</p>;
}

export type Payment = {
  planets: string[];
  tradeGoods: number;
  /** Opt-in: commodities spent as trade goods for this payment (RULES.md 62.25). */
  commodities?: boolean;
};

/**
 * Wybór płatności planetami (wyczerpanie karty) i trade goods — wspólny dla kart, które
 * każą coś wydać (Leadership: wpływ; Technology: zasoby). `values` = gotowe planety i ich
 * wartość z backendu; TG zastępują wpływ/zasób po `tradeGoodValue` (bazowo 1:1, R_trade_goods;
 * Mirror Computing 1:2 — RULES.md 62.8).
 */
export function PaymentPicker({
  values,
  tradeGoodsAvailable,
  commoditiesAvailable = 0,
  value,
  onChange,
  unit,
  busy,
  tradeGoodValue = 1,
  target,
}: {
  values: Record<string, number>;
  tradeGoodsAvailable: number;
  /** Commodities the player may opt in to spend as trade goods (0 = no toggle). */
  commoditiesAvailable?: number;
  tradeGoodValue?: number;
  value: Payment;
  onChange: (next: Payment) => void;
  unit: string;
  busy?: boolean;
  /** Kwota do zapłaty: przycisk „Auto” dobiera najtańszą płatność (planety, potem TG). */
  target?: number;
}) {
  const ids = Object.keys(values).sort((a, b) => values[b] - values[a] || a.localeCompare(b));
  const planets = ids.map((id) => ({
    id,
    value: id,
    label: getPlanetData(id)?.name ?? relicPlanetName(id) ?? id,
    meta: { planet: id, value: values[id], valueKind: unit },
  }));
  const tgMax = tradeGoodsAvailable + (value.commodities ? commoditiesAvailable : 0);
  const toggle = (id: string) =>
    onChange({
      ...value,
      planets: value.planets.includes(id)
        ? value.planets.filter((p) => p !== id)
        : [...value.planets, id],
    });
  return (
    <>
    <PaymentTiles
      unit={unit}
      planets={planets}
      picked={value.planets}
      onTogglePlanet={toggle}
      tradeGoods={value.tradeGoods}
      tradeGoodsMax={tgMax}
      tradeGoodValue={tradeGoodValue}
      onTradeGoods={(tradeGoods) => onChange({ ...value, tradeGoods })}
      onAuto={
        target !== undefined && target > 0
          ? () => onChange({ ...value, ...autoPay(values, [], tgMax, target, tradeGoodValue) })
          : undefined
      }
      disabled={busy}
    />
    <CommoditiesSwitch
      available={commoditiesAvailable}
      checked={value.commodities === true}
      disabled={busy}
      onChange={(commodities) =>
        onChange({
          ...value,
          commodities,
          tradeGoods: commodities
            ? value.tradeGoods
            : Math.min(value.tradeGoods, tradeGoodsAvailable),
        })
      }
    />
    </>
  );
}

/** Suma wartości wybranych planet + TG (``tgValue`` = wartość 1 TG; Mirror Computing: 2). */
export function paymentTotal(
  values: Record<string, number>,
  payment: Payment,
  tgValue = 1,
): number {
  return (
    payment.planets.reduce((sum, id) => sum + (values[id] ?? 0), 0) +
    payment.tradeGoods * tgValue
  );
}

/** Rozdział zdobytych żetonów dowodzenia po pulach (suma musi dać `total`); zawsze ręcznie. */
export function PoolDistributor({
  total,
  value,
  onChange,
  player,
  busy,
}: {
  total: number;
  value: PoolSplit;
  onChange: (next: PoolSplit) => void;
  player?: PromptPlayer;
  busy?: boolean;
}) {
  const used = splitTotal(value);
  return (
    <Section title="Place the command tokens in your pools">
      <CommandPools
        alloc={{ t: value.tactical, f: value.fleet, s: value.strategic }}
        total={total}
        disabled={busy}
        onChange={(next) => onChange({ tactical: next.t, fleet: next.f, strategic: next.s })}
        current={{ t: player?.tacticalCC, f: player?.fleetCC, s: player?.strategicCC }}
      />
      <div className={styles.total} data-ok={used === total || undefined} data-bad={used !== total || undefined}>
        Placed <b>{used}</b> of <b>{total}</b>
      </div>
    </Section>
  );
}

/** Przycisk potwierdzenia z ujednoliconą stopką. */
export function ConfirmButton({
  children,
  onClick,
  disabled,
  icon,
}: {
  children: ReactNode;
  onClick: () => void;
  disabled?: boolean;
  icon?: ReactNode;
}) {
  return (
    <Button disabled={disabled} leftSection={icon} onClick={onClick}>
      {children}
    </Button>
  );
}

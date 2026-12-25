import type { PromiseTermsData } from "@/entities/data/types";

export const EMPTY_TERMS: PromiseTermsData = { text: "", tg: 0, commodities: 0 };

/** The longest text the server takes (R47 47.9). */
export const MAX_PROMISE_TEXT = 500;

export const isEmptyPromise = (terms: PromiseTermsData): boolean =>
  !terms.text.trim() && terms.tg === 0 && terms.commodities === 0;

/** "2 trade goods and 1 commodity"; "" without debt. */
export function debtText({ tg, commodities }: { tg?: number; commodities?: number }): string {
  return [
    tg ? `${tg} trade good${tg === 1 ? "" : "s"}` : "",
    commodities ? `${commodities} commodit${commodities === 1 ? "y" : "ies"}` : "",
  ].filter(Boolean).join(" and ");
}

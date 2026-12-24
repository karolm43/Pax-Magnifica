/*
 * Automatic planet pick for a payment: the ready planets that lose the least (excess is lost).
 * Mirror of `src/core/payment.py: pick_planets` - same tie-breaks on both sides: smallest
 * surplus, then fewest planets, then the lexicographically smallest planet-id list (ids sorted
 * ascending). Zero-value planets never help and are never picked. When the positive planets
 * together cannot reach the cost, all of them are returned (trade goods cover the rest).
 * Exact by subset-sum DP over the total value - fast for ~20 ready planets, unlike a walk over
 * all subsets.
 */
export function pickPlanets(values: Record<string, number>, cost: number): string[] {
  const need = Math.ceil(cost);
  if (need <= 0) return [];
  const entries = Object.entries(values)
    .filter(([, value]) => value > 0)
    .sort(([a], [b]) => (a < b ? -1 : a > b ? 1 : 0));
  const total = entries.reduce((sum, [, value]) => sum + value, 0);
  if (total < need) return entries.map(([id]) => id);
  const better = (candidate: string[], current: string[] | undefined): boolean =>
    current === undefined ||
    candidate.length < current.length ||
    (candidate.length === current.length && lexLess(candidate, current));
  // dp[sum] = best subset (fewest planets, then lexicographically smallest) reaching sum.
  // Subtotals that already reach `need` are never extended: values are positive, so an extension
  // only reaches a larger total, and the answer is the smallest total >= `need`.
  const dp = new Map<number, string[]>([[0, []]]);
  for (const [id, value] of entries) {
    for (const [subtotal, subset] of [...dp]) {
      if (subtotal >= need) continue;
      const candidate = [...subset, id];
      if (better(candidate, dp.get(subtotal + value))) dp.set(subtotal + value, candidate);
    }
  }
  let bestTotal = Number.POSITIVE_INFINITY;
  for (const sum of dp.keys()) {
    if (sum >= need && sum < bestTotal) bestTotal = sum;
  }
  return dp.get(bestTotal) ?? [];
}

/**
 * Automatic payment (mirror of `src/core/payment.py: pick_payment`): planets losing the least,
 * then trade goods. While the positive planets cover the cost, no trade good is spent. When they
 * cannot, the smallest number of trade goods that closes the gap is spent (never more) and the
 * planets are re-picked for `cost - spent * tgValue` - with Mirror Computing (worth 2), planets
 * 5+2+1 against a cost of 9 pay 5+2 plus one trade good. When even all trade goods do not
 * suffice, everything is returned (all positive planets and all trade goods). `tgValue` is at
 * least 1 (the backend's `trade_good_value`).
 */
export function pickPayment(
  values: Record<string, number>,
  tradeGoods: number,
  cost: number,
  tgValue = 1,
): { planets: string[]; tradeGoods: number } {
  const need = Math.ceil(cost);
  const total = Object.values(values)
    .filter((value) => value > 0)
    .reduce((sum, value) => sum + value, 0);
  const gap = Math.max(0, need - total);
  const spent = Math.min(Math.ceil(gap / tgValue), Math.max(0, tradeGoods));
  return { planets: pickPlanets(values, need - spent * tgValue), tradeGoods: spent };
}

const lexLess = (a: string[], b: string[]): boolean => {
  for (let i = 0; i < Math.min(a.length, b.length); i += 1) {
    if (a[i] !== b[i]) return a[i] < b[i];
  }
  return a.length < b.length;
};

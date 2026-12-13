import type { MonthlyReturn } from "./api";

export type MonthTotal = MonthlyReturn & { total: number };

/** Adds up monthly returns, starting from a given total. */
export function runningTotal(returns: MonthlyReturn[], from = 0): MonthTotal[] {
  let sum = from;
  return returns.map((r) => ({ ...r, total: (sum += r.ret_pct) }));
}

/** Our rebuild starts later, so its total starts from where theirs had got to by then. */
export function rebuildTotal(rebuild: MonthlyReturn[], theirs: MonthTotal[]): MonthTotal[] {
  const earlier = theirs.filter((m) => m.month < rebuild[0].month);
  return runningTotal(rebuild, earlier.at(-1)?.total ?? 0);
}

export type Verdict = "alive" | "weakened" | "unclear" | "dead";

export type Factor = {
  slug: string;
  name: string;
  group: string;
  pub_year: number;
  before_avg: number;
  after_avg: number;
  kept: number;
  verdict: Verdict;
  reliability: "low" | "medium" | "high";
};

export type FactorList = {
  data_through: string | null;
  refreshed_at: string | null;
  factors: Factor[];
};

export type MonthlyReturn = { month: string; ret_pct: number };

export type FactorDetail = Factor & {
  summary: string;
  caveat: string | null;
  authors: string;
  journal: string;
  after_low: number;
  after_high: number;
  before_months: number;
  after_months: number;
  verdict_sentence: string;
  recent_avg: number | null; // the last 15 years, if the paper is that old
  faded_warning: string | null;
  missing_pct: number | null; // companies without prices, for rebuilds that use accounts
  reliability_note: string;
  returns: { ready_made: MonthlyReturn[]; rebuild?: MonthlyReturn[] };
};

export async function getFactors(): Promise<FactorList> {
  const response = await fetch("/api/factors");
  if (!response.ok) throw new Error(`GET /api/factors returned ${response.status}`);
  return response.json();
}

/** Null means there is no such factor. */
export async function getFactor(slug: string): Promise<FactorDetail | null> {
  const response = await fetch(`/api/factors/${slug}`);
  if (response.status === 404) return null;
  if (!response.ok) throw new Error(`GET /api/factors/${slug} returned ${response.status}`);
  return response.json();
}

export type ScoredFactor = {
  slug: string;
  name: string;
  group: string;
  used: boolean; // whether it counts towards the combined scores
  weight: number | null;
  left_out: string | null; // why, if it isn't used
  // What a stock's raw value is. Null if no stock has a score on this factor.
  figure: string | null;
  favours: "high" | "low" | null;
  unit: "percent" | "ratio" | "dollars" | null;
};

export type ScoredStock = {
  ticker: string;
  company: string;
  price: number;
  scores: Record<string, { raw_value: number; score: number }>; // by factor, if it has data
  combined: number | null;
  too_close: boolean;
};

export type Comparison = {
  price_date: string;
  stale: boolean;
  factors: ScoredFactor[];
  stocks: ScoredStock[];
};

/** If the stocks can't be compared, `problem` says why, and `scored` whether there are any scores. */
export async function getComparison(
  tickers: string,
): Promise<Comparison | { problem: string; scored: boolean }> {
  const response = await fetch(`/api/compare?tickers=${encodeURIComponent(tickers)}`);
  if (response.status === 409 || response.status === 422) {
    return { problem: (await response.json()).detail, scored: response.status === 422 };
  }
  if (!response.ok) throw new Error(`GET /api/compare returned ${response.status}`);
  return response.json();
}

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

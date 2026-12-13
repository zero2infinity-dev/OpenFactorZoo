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

export async function getFactors(): Promise<FactorList> {
  const response = await fetch("/api/factors");
  if (!response.ok) throw new Error(`GET /api/factors returned ${response.status}`);
  return response.json();
}

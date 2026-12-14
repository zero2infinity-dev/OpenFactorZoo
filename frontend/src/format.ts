/** 0.9055 -> "0.91%". Returns are already stored as percentages. */
export const percent = (value: number) => `${value.toFixed(2)}%`;

/** 1234.56 -> "1,234.6%". For running totals, which are too big to need two decimals. */
export const total = (value: number) =>
  `${value.toLocaleString("en-GB", { minimumFractionDigits: 1, maximumFractionDigits: 1 })}%`;

/** Rounded down, so a factor just under a verdict's cut-off never shows the cut-off itself. */
export const kept = (fraction: number) =>
  fraction <= 0 ? "Lost money" : `${Math.floor(fraction * 100)}%`;

/** "2025-12" -> "December 2025" */
export const monthName = (month: string) =>
  new Date(`${month}-01T00:00:00Z`).toLocaleDateString("en-GB", {
    month: "long",
    year: "numeric",
    timeZone: "UTC",
  });

export const capitalise = (word: string) => word[0].toUpperCase() + word.slice(1);

/** "2026-12-11" -> "11 December 2026" */
export const dayName = (day: string) =>
  new Date(`${day}T00:00:00Z`).toLocaleDateString("en-GB", { dateStyle: "long", timeZone: "UTC" });

/** 1234.5 -> "$1,234.50" */
export const price = (dollars: number) =>
  dollars.toLocaleString("en-US", { style: "currency", currency: "USD" });

/** A stock's own figure on a factor: "12.3%", "0.35" or "$3.1T". */
export function figure(value: number, unit: "percent" | "ratio" | "dollars" | null) {
  if (unit === "percent") return `${(value * 100).toFixed(1)}%`;
  if (unit === "ratio") return value.toFixed(2);
  return value.toLocaleString("en-US", {
    style: "currency",
    currency: "USD",
    notation: "compact",
    maximumFractionDigits: 1,
  });
}

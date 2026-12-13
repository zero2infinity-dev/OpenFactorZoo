import { expect, test } from "@playwright/test";

// The data comes from backend/tests/fixtures/made_up_source.py.
test("AC-6 scoreboard lists every factor in the default order", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("columnheader")).toHaveText([
    "Factor",
    "Group",
    "Paper year",
    "Before",
    "After",
    "Kept",
    "Verdict",
    "Reliability",
  ]);
  await expect(page.getByText("Data to December 2010")).toBeVisible();

  const rows = page.locator("tbody tr");
  await expect(rows).toHaveCount(50);
  // First in the catalogue, so it has the highest "after" average of all.
  await expect(rows.first().getByRole("cell")).toHaveText([
    "Book value vs price",
    "Value",
    "2000",
    "1.00%",
    "0.91%",
    "90%",
    "Alive",
    "Medium",
  ]);

  const rank = ["Alive", "Weakened", "Unclear", "Dead"];
  const verdicts = await rows.locator("td:nth-child(7)").allTextContents();
  const ranks = verdicts.map((v) => rank.indexOf(v));
  expect(ranks).toEqual([...ranks].sort((a, b) => a - b));
  expect(new Set(verdicts)).toEqual(new Set(rank));

  const kept = await rows.locator("td:nth-child(6)").allTextContents();
  const alive = kept.slice(0, 10).map(parseFloat);
  expect(alive).toEqual([...alive].sort((a, b) => b - a));
  await expect(rows.last().locator("td:nth-child(6)")).toHaveText("Lost money");
});

test("AC-7 before the first refresh the scoreboard says what to run", async ({ page }) => {
  // The same answer the API gives on an empty database; see test_factors_api.py.
  await page.route("**/api/factors", (route) =>
    route.fulfill({ json: { data_through: null, refreshed_at: null, factors: [] } }),
  );
  await page.goto("/");
  await expect(page.getByText("No results yet. Run make refresh.")).toBeVisible();
  await expect(page.getByRole("table")).toHaveCount(0);
});

test("scoreboard says so when the API can't be reached", async ({ page }) => {
  await page.route("**/api/factors", (route) => route.fulfill({ status: 500 }));
  await page.goto("/");
  await expect(page.getByRole("alert")).toHaveText("Couldn't load the results. Try again.");
});

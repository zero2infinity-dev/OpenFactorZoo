import { expect, test } from "@playwright/test";

// The data comes from backend/tests/fixtures/made_up_source.py: every paper's sample starts in 1990
// and every paper is published in 2000.
test("AC-10 a factor opens from the scoreboard and survives a reload", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("link", { name: "Book value vs price" }).click();
  await expect(page).toHaveURL(/\/factor\/BMdec$/);
  const heading = page.getByRole("heading", { level: 1 });
  await expect(heading).toHaveText("Book value vs price");
  await page.reload();
  await expect(heading).toHaveText("Book value vs price");
  await page.goBack();
  await expect(heading).toHaveText("OpenFactorZoo");
});

test("AC-10 an unknown factor says so and links to the scoreboard", async ({ page }) => {
  await page.goto("/factor/Nope");
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Factor not found");
  await page.getByRole("link", { name: "All factors" }).click();
  await expect(page.locator("tbody tr")).toHaveCount(50);
});

test("AC-11 chart shows the running total with the publication line", async ({ page }) => {
  await page.goto("/factor/BMdec");
  const chart = page.getByRole("img", { name: /running total/i });
  await expect(chart.getByText("Published 2000")).toBeVisible();

  const d = await chart.locator("path.series").getAttribute("d");
  const points = d!
    .slice(1)
    .split("L")
    .map((p) => p.split(",").map(Number));
  expect(points).toHaveLength(21 * 12);
  const december = (year: number) => points[(year - 1990) * 12 + 11];

  // The line sits after December 2000 and before January 2001.
  const x = Number(await chart.locator("line.published").getAttribute("x1"));
  expect(x).toBeGreaterThan(december(2000)[0]);
  expect(x).toBeLessThan(points[132][0]);

  // 1.00% a month before and 0.9055% after, so the total goes 72, 132, 240.66.
  const before = december(1995)[1] - december(2000)[1];
  const after = december(2000)[1] - december(2010)[1];
  expect(before / after).toBeCloseTo(60 / 108.66, 2);

  // The same numbers are there without the chart.
  await page.getByText("Show the numbers").click();
  await expect(page.getByRole("row", { name: /^2000 / }).getByRole("cell")).toHaveText([
    "2000",
    "12.0%",
    "132.0%",
  ]);
  await expect(
    page
      .getByRole("row", { name: /^2010 / })
      .getByRole("cell")
      .last(),
  ).toHaveText("240.7%");
});

test("AC-11 pointing at the chart shows that month", async ({ page }) => {
  await page.goto("/factor/BMdec");
  const chart = page.getByRole("img", { name: /running total/i });
  const line = await chart.locator("line.published").boundingBox();
  await page.mouse.move(line!.x - 1, line!.y + 60);
  await expect(page.getByRole("tooltip")).toContainText("December 2000");
  await expect(page.getByRole("tooltip")).toContainText("132.0%");
});

test("AC-12 before and after numbers", async ({ page }) => {
  await page.goto("/factor/BMdec");
  const row = (name: string) =>
    page.getByRole("row", { name: new RegExp(`^${name}`) }).getByRole("cell");
  await expect(row("Average a month")).toHaveText(["1.00%", "0.91%"]);
  await expect(row("Months")).toHaveText(["132", "120"]);
  await expect(row("Likely range")).toHaveText(["", "0.81% to 1.00%"]);
  await expect(row("Kept")).toHaveText(["", "90%"]);
});

for (const [after_avg, kept, shown] of [
  [0.248, 0.248, "24%"],
  [0, 0, "Lost money"],
  [-0.1, -0.1, "Lost money"],
] as const) {
  test(`AC-12 kept of ${kept} shows as ${shown}`, async ({ page }) => {
    await page.route("**/api/factors/BMdec", async (route) => {
      const json = await (await route.fetch()).json();
      await route.fulfill({ json: { ...json, after_avg, kept } });
    });
    await page.goto("/factor/BMdec");
    await expect(page.getByRole("row", { name: /^Kept/ }).getByRole("cell").last()).toHaveText(
      shown,
    );
  });
}

test("AC-13 each verdict has its own sentence, and the paper is named", async ({ page }) => {
  for (const [slug, start, after] of [
    ["BMdec", "Still alive.", "0.91%"],
    ["CF", "Weakened.", "0.40%"],
    ["EP", "Unclear.", "0.80%"],
    ["SP", "Dead.", "0.10%"],
  ]) {
    await page.goto(`/factor/${slug}`);
    const sentence = page.getByText(start);
    await expect(sentence).toContainText("2000");
    await expect(sentence).toContainText("1.00%");
    await expect(sentence).toContainText(after);
  }
  await page.goto("/factor/BMdec");
  await expect(page.getByText("Author 0, 2000. Journal of Finance.")).toBeVisible();
});

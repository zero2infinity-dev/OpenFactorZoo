import { expect, test } from "@playwright/test";

// In the made-up data our rebuild of Mom12m runs from January 2005 to December 2010 and earns
// 0.25% a month more than the ready-made returns.
test("AC-21 our rebuild is a second, labelled line from its first month", async ({ page }) => {
  await page.goto("/factor/Mom12m");
  const chart = page.getByRole("img", { name: /running total/i });
  const points = async (line: string) =>
    (await chart.locator(`path.${line}`).getAttribute("d"))!
      .slice(1)
      .split("L")
      .map((p) => p.split(",").map(Number));
  const theirs = await points("series");
  const ours = await points("rebuild");
  expect(ours).toHaveLength(72);
  // Both lines share January 2005 to December 2010 on the time axis.
  const january2005 = 15 * 12;
  expect(ours[0][0]).toBeCloseTo(theirs[january2005][0], 1);
  expect(ours[71][0]).toBeCloseTo(theirs[theirs.length - 1][0], 1);

  const legend = page.getByRole("list", { name: "Lines on the chart" });
  await expect(legend.getByRole("listitem")).toHaveText([
    "Chen and Zimmermann's returns",
    "Our rebuild, starting level with theirs in January 2005",
  ]);

  // 72 months at 0.25% is 18 points more than theirs by the end.
  await page.getByText("Show the numbers").click();
  await expect(page.getByRole("row", { name: /^2010 / }).getByRole("cell")).toHaveText([
    "2010",
    "1.2%",
    "143.7%",
    "161.7%",
  ]);
  await expect(
    page
      .getByRole("row", { name: /^2004 / })
      .getByRole("cell")
      .last(),
  ).toHaveText("");

  const box = (await chart.boundingBox())!;
  await page.mouse.move(box.x + ours[71][0], box.y + 100);
  await expect(page.getByRole("tooltip")).toContainText("143.7%");
  await expect(page.getByRole("tooltip")).toContainText("161.7%");
});

test("AC-21 the page gives the correlation, both averages and what is missing", async ({
  page,
}) => {
  await page.goto("/factor/Mom12m");
  const note = page.getByText("Medium reliability.");
  await expect(note).toContainText("correlation of 1.00");
  await expect(note).toContainText("0.35% a month against their 0.10%");
  await expect(note).toContainText("failed or were delisted");
});

test("AC-21 a factor we haven't rebuilt says so and has one line", async ({ page }) => {
  await page.goto("/factor/BMdec");
  await expect(page.getByText("Not rebuilt yet")).toBeVisible();
  await expect(page.locator("path.series")).toHaveCount(1);
  await expect(page.locator("path.rebuild")).toHaveCount(0);
  await expect(page.getByRole("list", { name: "Lines on the chart" })).toHaveCount(0);
});

test("AC-26 a factor that uses accounts shows how many companies are missing", async ({ page }) => {
  await page.goto("/factor/Size");
  await expect(page.getByText("reliability.")).toContainText(
    "We have no prices for 45% of the companies",
  );
  await page.goto("/factor/Mom12m");
  await expect(page.getByText("Medium reliability.")).not.toContainText("We have no prices for");
});

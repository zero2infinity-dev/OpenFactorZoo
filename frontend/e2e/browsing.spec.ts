import { expect, test, type Page } from "@playwright/test";

const column = (page: Page, n: number) =>
  page.locator(`tbody tr td:nth-child(${n})`).allTextContents();

const text = (a: string, b: string) => a.localeCompare(b);
const number = (a: string, b: string) => parseFloat(a) - parseFloat(b);
// "Lost money" is the lowest "kept" there is.
const keptOrder = (a: string, b: string) => (parseFloat(a) || -1) - (parseFloat(b) || -1);
const rank = (order: string[]) => (a: string, b: string) => order.indexOf(a) - order.indexOf(b);

test("AC-8 every column sorts, and clicking again reverses it", async ({ page }) => {
  await page.goto("/");
  await expect(page.locator("tbody tr")).toHaveCount(50);
  const columns: [string, (a: string, b: string) => number][] = [
    ["Factor", text],
    ["Group", text],
    ["Paper year", number],
    ["Before", number],
    ["After", number],
    ["Kept", keptOrder],
    ["Verdict", rank(["Dead", "Unclear", "Weakened", "Alive"])],
    ["Reliability", rank(["Low", "Medium", "High"])],
  ];
  for (const [i, [name, compare]] of columns.entries()) {
    const heading = page.getByRole("columnheader", { name });
    const sorted = async () => {
      const direction = await heading.getAttribute("aria-sort");
      const values = await column(page, i + 1);
      const expected = [...values].sort(compare);
      if (direction === "descending") expected.reverse();
      expect(values, `${name} ${direction}`).toEqual(expected);
      return direction;
    };
    await heading.getByRole("button").click();
    const first = await sorted();
    await heading.getByRole("button").click();
    const second = await sorted();
    expect([first, second].sort()).toEqual(["ascending", "descending"]);
  }
});

test("AC-8 a verdict count filters the table, and clicking it again shows all", async ({
  page,
}) => {
  await page.goto("/");
  const rows = page.locator("tbody tr");
  await expect(rows).toHaveCount(50);
  for (const [label, count] of [
    ["Alive", 10],
    ["Weakened", 10],
    ["Unclear", 10],
    ["Dead", 20],
  ] as const) {
    const button = page.getByRole("button", { name: `${count} ${label}` });
    await button.click();
    await expect(rows).toHaveCount(count);
    await expect(button).toHaveAttribute("aria-pressed", "true");
    expect(new Set(await column(page, 7))).toEqual(new Set([label]));
  }
  await page.getByRole("button", { name: "20 Dead" }).click();
  await expect(rows).toHaveCount(50);
});

test("AC-9 names and verdicts fit on a phone without scrolling sideways", async ({ page }) => {
  await page.setViewportSize({ width: 375, height: 800 });
  await page.goto("/");
  await expect(page.locator("tbody tr")).toHaveCount(50);
  for (const row of await page.locator("tbody tr").all()) {
    for (const cell of [row.locator("td").first(), row.locator(".verdict")]) {
      await expect(cell).toBeVisible();
      const box = (await cell.boundingBox())!;
      expect(box.x).toBeGreaterThanOrEqual(0);
      expect(box.x + box.width).toBeLessThanOrEqual(375);
    }
  }
  const scrolls = await page.evaluate(() =>
    [document.documentElement, document.querySelector(".table-wrap")!].some(
      (e) => e.scrollWidth > e.clientWidth,
    ),
  );
  expect(scrolls).toBe(false);
});

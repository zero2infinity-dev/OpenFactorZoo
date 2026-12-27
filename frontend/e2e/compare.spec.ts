import { expect, test, type Page } from "@playwright/test";

// Ten made-up stocks, scored by the real `make scores` on three factors with nearly equal weights.
// See score_stocks in backend/tests/fixtures/made_up_source.py. By hand, out of 100:
//          lottery   assets   accruals   combined
//   ASH      100      87.5       50        79.3
//   BAY       88.9    75         50        71.4
//   YEW-B      0       0         50        16.5
//   IVY       33.3   no accounts           none
const WARNING =
  "This is a tilt, not a prediction. Factors work on average across many stocks over many years, " +
  "and any one stock can do the opposite. We have not tested this combined score.";

const row = (page: Page, name: RegExp) => page.getByRole("row", { name });

test("AC-36 two tickers show side by side, and the address can be shared", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("link", { name: "Compare" }).click();
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Compare stocks");
  await expect(page.getByRole("table")).toHaveCount(0);
  await expect(page.getByRole("alert")).toHaveCount(0);

  await page.getByLabel("Tickers").fill("yew.b, ash");
  await page.getByRole("button", { name: "Compare" }).click();
  await expect(page).toHaveURL(/\/compare\?tickers=YEW\.B,ASH$/);

  const check = async () => {
    await expect(page.getByLabel("Tickers")).toHaveValue("YEW.B, ASH");
    await expect(page.getByText("Prices from 19 June 2013")).toBeVisible();
    const head = page.getByRole("columnheader");
    await expect(head.nth(0)).toHaveText(/ASH\s*Ash Inc\./);
    await expect(head.nth(1)).toHaveText(/YEW-B\s*Yew-B Inc\./);
    await expect(row(page, /^Price/).getByRole("cell")).toHaveText(["$100.00", "$109.00"]);
    await expect(row(page, /^Combined score/).getByRole("cell")).toHaveText(["79", "17"]);
    const lottery = row(page, /^Avoiding lottery stocks/);
    await expect(lottery.getByRole("rowheader")).toContainText("34% of the combined score");
    await expect(lottery.getByRole("cell")).toHaveText([/^100\s*0\.0%$/, /^0\s*9\.0%$/]);
    const assets = row(page, /^Low asset growth/);
    await expect(assets.getByRole("cell")).toHaveText([/^88\s*0\.0%$/, /^0\s*9\.0%$/]);
  };
  await check();
  await page.reload();
  await check();
});

test("AC-37 highest first, close ones marked, and nobody is called a winner", async ({ page }) => {
  await page.goto("/compare?tickers=YEW-B,BAY,ASH");
  await expect(page.getByRole("columnheader")).toHaveText([/^ASH/, /^BAY/, /^YEW-B/]);
  await expect(row(page, /^Combined score/).getByRole("cell")).toHaveText([
    "79",
    /^71\s*Too close to call$/,
    "17",
  ]);
  expect(await page.locator("main").innerText()).not.toMatch(/\b(winner|best|buys?|sells?)\b/i);
});

test("AC-33 missing data is shown, and too little of it means no combined score", async ({
  page,
}) => {
  await page.goto("/compare?tickers=IVY,ASH");
  await expect(page.getByText("Not enough shared data for a combined score")).toBeVisible();
  await expect(row(page, /^Low asset growth/).getByRole("cell")).toHaveText(["No data", /^88/]);
  await expect(row(page, /^Avoiding lottery stocks/).getByRole("cell")).toHaveText([/^33/, /^100/]);
  await expect(page.getByText("of the combined score")).toHaveCount(0);
  await expect(page.locator("main").getByRole("listitem").first()).toHaveText(
    "No data for IVY: Low asset growth, Low accruals.",
  );
});

test("a factor that none of the stocks has data for is listed as left out", async ({ page }) => {
  // Only IVY has no accounts, so take ASH's away too. See test_compare_api.py for the wording.
  await page.route("**/api/compare?*", async (route) => {
    const comparison = await (await route.fetch()).json();
    for (const stock of comparison.stocks) delete stock.scores.AssetGrowth;
    const growth = comparison.factors.find((f: { slug: string }) => f.slug === "AssetGrowth");
    growth.left_out = "No data for IVY or ASH";
    await route.fulfill({ json: comparison });
  });
  await page.goto("/compare?tickers=IVY,ASH");
  await expect(row(page, /^Avoiding lottery stocks/)).toBeVisible();
  await expect(row(page, /^Low asset growth/)).toHaveCount(0);
  await expect(page.locator("main").getByRole("listitem").first()).toHaveText(
    "No data for IVY or ASH: Low asset growth.",
  );
});

test("the page lists the factors it leaves out and why", async ({ page }) => {
  await page.goto("/compare?tickers=ASH,BAY");
  const reason = (text: string) => page.getByRole("listitem").filter({ hasText: text });
  await expect(reason("Not Alive")).toContainText("Low volatility");
  await expect(reason("we haven't rebuilt it yet")).toContainText("Book value vs price");
  await expect(reason("No data for")).toHaveCount(0);
});

test("AC-35 bad tickers are named and the box keeps them", async ({ page }) => {
  await page.goto("/compare?tickers=ASH,NOPE");
  await expect(page.getByRole("alert")).toContainText("We don't score NOPE.");
  await expect(page.getByLabel("Tickers")).toHaveValue("ASH, NOPE");
  await expect(page.getByRole("table")).toHaveCount(0);
  await page.getByLabel("Tickers").fill("ASH");
  await page.getByLabel("Tickers").press("Enter");
  await expect(page.getByRole("alert")).toHaveText("Enter at least two different tickers.");
  await page.goto("/compare?tickers=ASH,BAY,BOX,ELM,FIR,GUM");
  await expect(page.getByRole("alert")).toHaveText("Enter five tickers at most.");
});

for (const address of ["/compare", "/compare?tickers=ASH,BAY"]) {
  test(`AC-35 before the first run ${address} says what to run`, async ({ page }) => {
    // The same answer the API gives on an empty database; see test_compare_api.py.
    await page.route("**/api/compare?*", (route) =>
      route.fulfill({ status: 409, json: { detail: "No scores yet. Run make scores." } }),
    );
    await page.goto(address);
    await expect(page.getByText("No scores yet. Run make scores.")).toBeVisible();
    await expect(page.getByText(WARNING)).toBeVisible();
  });
}

test("AC-38 the warnings are always there", async ({ page }) => {
  for (const query of ["", "?tickers=ASH,BAY", "?tickers=ASH,IVY", "?tickers=NOPE,ASH"]) {
    await page.goto(`/compare${query}`);
    await expect(page.getByText(WARNING)).toBeVisible();
    const main = page.locator("main");
    await expect(main).toContainText("uses the market value at the latest price");
    await expect(main).toContainText("count back from the price date");
  }
});

test("AC-39 old prices come with a warning, and today's don't", async ({ page }) => {
  const old = page.getByText("These are not today's prices. Run make scores to update.");
  await page.goto("/compare?tickers=ASH,BAY");
  await expect(old).toBeVisible();

  await page.route("**/api/compare?*", async (route) => {
    const response = await route.fetch();
    await route.fulfill({ json: { ...(await response.json()), stale: false } });
  });
  await page.reload();
  await expect(page.getByText("Prices from 19 June 2013")).toBeVisible();
  await expect(old).toHaveCount(0);
});

test("the compare page has the same links and credit as the others", async ({ page }) => {
  for (const [name, address] of [
    ["All factors", "/"],
    ["Method", "/method"],
    ["Compare", "/compare"],
  ]) {
    for (const from of ["/", "/method", "/compare", "/factor/BMdec"]) {
      await page.goto(from);
      const link = page.getByRole("navigation").getByRole("link", { name });
      await expect(link).toHaveAttribute("href", address);
    }
  }
  await expect(page.getByRole("contentinfo")).toContainText("Research, not investment advice.");
});

test("five stocks fit on a phone, with only the table scrolling sideways", async ({ page }) => {
  await page.setViewportSize({ width: 375, height: 800 });
  await page.goto("/compare?tickers=ASH,BAY,BOX,ELM,FIR");
  await expect(page.getByRole("columnheader")).toHaveCount(5);
  const wide = await page.evaluate(
    () => document.documentElement.scrollWidth > document.documentElement.clientWidth,
  );
  expect(wide).toBe(false);
  // The factor's name stays in view while the stocks scroll past.
  await page.getByRole("columnheader").last().scrollIntoViewIfNeeded();
  const name = (await row(page, /^Low asset growth/)
    .getByRole("rowheader")
    .boundingBox())!;
  expect(name.x).toBeGreaterThanOrEqual(0);
});

test("the page says so when the API can't be reached", async ({ page }) => {
  await page.route("**/api/compare?*", (route) => route.fulfill({ status: 500 }));
  await page.goto("/compare?tickers=ASH,BAY");
  await expect(page.getByRole("alert")).toHaveText("Couldn't load the comparison. Try again.");
});

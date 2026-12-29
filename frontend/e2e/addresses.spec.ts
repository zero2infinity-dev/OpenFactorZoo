import { expect, test } from "@playwright/test";

test("an unknown API address is a 404, not a web page", async ({ request }) => {
  for (const address of ["/api", "/api/", "/api/nope", "/api/factors/Mom12m/nope"]) {
    const response = await request.get(address);
    expect(response.status(), address).toBe(404);
    expect(await response.json()).toEqual({ detail: "Not Found" });
  }
});

test("a mistyped address says so and links to the scoreboard", async ({ page }) => {
  for (const address of ["/methods", "/factor", "/factor/BMdec/nope"]) {
    await page.goto(address);
    await expect(page.getByRole("heading", { level: 1 })).toHaveText("Page not found");
  }
  await page.getByRole("link", { name: "All factors" }).click();
  await expect(page.locator("tbody tr")).toHaveCount(50);
});

test("a slash at the end of an address makes no difference", async ({ page }) => {
  for (const [address, heading] of [
    ["/method/", "Method"],
    ["/compare/?tickers=ASH,BAY", "Compare stocks"],
    ["/factor/BMdec/", "Book value vs price"],
  ]) {
    await page.goto(address);
    await expect(page.getByRole("heading", { level: 1 })).toHaveText(heading);
  }
  await page.goto("/compare/?tickers=ASH,BAY");
  await expect(page.getByRole("columnheader")).toHaveCount(2);
  const link = page.getByRole("navigation").getByRole("link", { name: "Compare" });
  await expect(link).toHaveAttribute("aria-current", "page");
});

import { expect, test } from "@playwright/test";

const CAVEAT =
  "The case for this factor is lower risk, not only higher returns. This verdict only tests returns.";

test("AC-15 factor page has a reliability note", async ({ page }) => {
  await page.goto("/factor/BMdec");
  const note = page.getByText("Medium reliability.");
  await expect(note).toContainText("before trading costs");
  await expect(note).toContainText("only the year the paper came out");
  await expect(note).toContainText("Not rebuilt yet");
});

test("AC-16 low-risk factors show the caveat and others don't", async ({ page }) => {
  for (const slug of ["RealizedVol", "IdioVol3F", "MaxRet", "ReturnSkew"]) {
    await page.goto(`/factor/${slug}`);
    await expect(page.getByText(CAVEAT)).toBeVisible();
  }
  await page.goto("/factor/BMdec");
  await expect(page.getByText("Medium reliability.")).toBeVisible();
  await expect(page.getByText(CAVEAT)).toHaveCount(0);
});

test("AC-17 method page states the rules, the picks and their limits", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("link", { name: "Method" }).click();
  await expect(page).toHaveURL(/\/method$/);
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Method");
  const main = page.locator("main");
  for (const words of [
    // Verdicts
    "below 25%",
    "below 50%",
    "two standard errors above zero",
    // Grades
    "below 0.5",
    "0.8 or more",
    "the two averages are close enough",
    // What our rebuild can't show
    "failed or were delisted",
    "$75 million",
    "the day after it was filed",
    "300%",
    "30 times",
    "50 times",
    "$1 million",
    "less than $1 million of them",
    "ended after the report was filed",
    // Luck
    "1 in 50",
    // How the 50 were picked, and which way that leans
    "138",
    "30%",
    "20%",
    "survivors",
    // Famous factors left out
    "52-week high",
    "CAPM beta",
    "Operating cash flow vs price",
    "Betting against beta",
  ]) {
    await expect(main).toContainText(words);
  }
});

test("AC-18 every page has the credit and links to the others", async ({ page }) => {
  for (const address of ["/", "/factor/BMdec", "/factor/Nope", "/method"]) {
    await page.goto(address);
    const footer = page.getByRole("contentinfo");
    await expect(footer).toContainText("Chen and Zimmermann (2022)");
    await expect(footer).toContainText("We calculated the verdicts from their data");
    await expect(footer).toContainText("Research, not investment advice.");
    await expect(footer.getByRole("link", { name: /returns/ })).toHaveAttribute(
      "href",
      "https://huggingface.co/datasets/OpenSourceAP/CrossSection",
    );
    await expect(footer.getByRole("link", { name: "CC BY 4.0" })).toHaveAttribute(
      "href",
      "https://creativecommons.org/licenses/by/4.0/",
    );
    const nav = page.getByRole("navigation");
    await expect(nav.getByRole("link", { name: "All factors" })).toHaveAttribute("href", "/");
    await expect(nav.getByRole("link", { name: "Method" })).toHaveAttribute("href", "/method");
  }
});

test("AC-40 a faded factor has a warning and keeps its verdict", async ({ page }) => {
  const recent = page.getByRole("row", { name: /^Last 15 years/ });

  await page.goto("/factor/IndMom");
  await expect(page.getByText("Still alive.")).toBeVisible();
  await expect(page.getByText("This factor has faded.")).toContainText("0.30% a month");
  await expect(recent.getByRole("cell")).toHaveText(["", "0.30%"]);

  // Earned the same throughout, so no warning.
  await page.goto("/factor/MaxRet");
  await expect(recent.getByRole("cell")).toHaveText(["", "0.89%"]);
  await expect(page.getByText("This factor has faded.")).toHaveCount(0);

  // The paper is only 10 years old in the made-up data.
  await page.goto("/factor/BMdec");
  await expect(page.getByRole("row", { name: /^Kept/ })).toBeVisible();
  await expect(recent).toHaveCount(0);

  await page.goto("/method");
  await expect(page.locator("main")).toContainText("last 15 years");
});

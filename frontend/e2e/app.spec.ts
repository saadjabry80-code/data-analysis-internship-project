import { expect, test } from "@playwright/test";
import path from "node:path";

const SAMPLE = path.resolve(__dirname, "../../sample_data/USvideos_demo.csv");

test.describe.configure({ mode: "serial" });

test("upload → process → dashboard → filter → report → export", async ({ page, isMobile }) => {
  test.skip(isMobile, "full flow runs on desktop; mobile covered by responsiveness test");

  // 1. Upload a dataset
  await page.goto("/settings");
  await page.getByTestId("file-input").setInputFiles(SAMPLE);
  await expect(page.getByText(/rows · csv/)).toBeVisible();
  await page.getByLabel("Source type").selectOption("demo");
  await page.getByRole("button", { name: /Import & process/ }).click();

  // 2. Processing finishes with row accounting
  await expect(page.getByText(/retained/)).toBeVisible({ timeout: 60_000 });
  await expect(page.getByText(/duplicate snapshot/)).toBeVisible();

  // 3. Dashboard shows results
  await page.getByRole("link", { name: "Overview" }).click();
  await expect(page.getByTestId("kpi-Videos analyzed")).not.toHaveText("—");
  await expect(page.getByText(/SYNTHETIC demo data/)).toBeVisible();
  const before = await page.getByTestId("kpi-Videos analyzed").innerText();

  // 4. Apply a filter (minimum views) and see KPIs change
  await page.getByLabel("Minimum views").fill("2000000");
  await expect(page.getByTestId("kpi-Videos analyzed")).not.toHaveText(before);
  await page.getByLabel("Minimum views").fill("");

  // 5. Generate a report
  await page.getByRole("link", { name: "Reports" }).click();
  await page.getByRole("button", { name: "Generate PDF" }).click();
  await expect(page.getByText("Report ready.")).toBeVisible({ timeout: 60_000 });
  const pdf = page.waitForEvent("download");
  await page.getByRole("link", { name: "Download PDF" }).click();
  expect((await pdf).suggestedFilename()).toMatch(/\.pdf$/);

  // 6. Export the cleaned dataset
  const csv = page.waitForEvent("download");
  await page.getByRole("link", { name: /Download cleaned/ }).first().click();
  expect((await csv).suggestedFilename()).toMatch(/cleaned_.*\.csv$/);
});

test("navigation covers all sections", async ({ page, isMobile }) => {
  test.skip(isMobile, "sidebar is a drawer on mobile");
  await page.goto("/");
  for (const name of ["Trending Videos", "Category Analytics", "Sentiment Intelligence", "Regional Comparison",
    "Trending Duration", "Time Analytics", "Data Explorer", "Reports", "Settings"]) {
    await page.getByRole("link", { name }).click();
    await expect(page.locator("h1")).toBeVisible();
  }
});

test("mobile layout uses a navigation drawer and stays within the viewport", async ({ page, isMobile }) => {
  test.skip(!isMobile, "mobile only");
  await page.goto("/");
  await page.getByRole("button", { name: "Open navigation" }).click();
  await page.getByRole("link", { name: "Data Explorer" }).click();
  await expect(page.locator("h1")).toHaveText("Data Explorer");
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
  expect(overflow).toBeLessThanOrEqual(1);
});

test("invalid upload is rejected with a message", async ({ page, isMobile }) => {
  test.skip(isMobile);
  await page.goto("/settings");
  await page.getByTestId("file-input").setInputFiles({ name: "bad.exe", mimeType: "application/octet-stream", buffer: Buffer.from("MZ") });
  await expect(page.getByRole("alert")).toContainText(/not allowed/);
});

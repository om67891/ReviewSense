import { test, expect } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";
import path from "path";

const SCREENSHOT_DIR = path.resolve(__dirname, "../../../docs/screenshots/final");

test.describe("ReviewSense Reference Consumer SaaS E2E & Accessibility", () => {
  test("Homepage, Results Donut & Bars, Reviews, Analyze, Compare, Dark Mode, 8 Responsive Widths & Axe", async ({
    page,
  }) => {
    const consoleErrors: string[] = [];
    const failedResponses: string[] = [];
    page.on("console", (msg) => {
      if (msg.type() === "error") consoleErrors.push(msg.text());
    });
    page.on("response", (res) => {
      if (res.status() >= 500) failedResponses.push(`${res.status()} ${res.url()}`);
    });

    // 1. Desktop Homepage (1440px) — Hero + Direct Product Analysis Above the Fold
    await page.setViewportSize({ width: 1440, height: 900 });
    await page.goto("/", { waitUntil: "networkidle" });
    await expect(page.getByRole("heading", { name: /Shop smarter/i })).toBeVisible();
    await expect(page.getByText("Where are you shopping?")).toBeVisible();
    for (const store of ["Amazon", "Flipkart", "Myntra", "Meesho"]) {
      await expect(page.getByRole("button", { name: store, exact: true })).toBeVisible();
    }
    await expect(page.getByLabel("Reviews to analyze")).toBeVisible();
    await expect(page.getByRole("button", { name: /Analyze product/i })).toBeVisible();
    await expect(page.locator("body")).not.toContainText("2.0");
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, "01-landing-desktop.png"), fullPage: true });

    const axeLanding = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa"]).analyze();
    expect(
      axeLanding.violations.filter((v) => v.impact === "critical" || v.impact === "serious"),
      JSON.stringify(axeLanding.violations, null, 2)
    ).toEqual([]);

    // 2. Results Screen — Donut Chart (incl. Neutral), Feature Bars, Collapsed Advanced Analytics
    await page.getByRole("link", { name: /View sample product report/i }).click();
    await expect(page.getByRole("heading", { name: "What customers think" })).toBeVisible();
    await expect(page.getByRole("heading", { name: "How does it perform?" })).toBeVisible();
    await expect(page.getByText(/Based on 30 analyzed reviews/i)).toBeVisible();
    await expect(page.getByRole("listitem").filter({ hasText: /^neutral/i })).toBeVisible();

    const advBtn = page.getByRole("button", { name: /Advanced Analytics/i });
    await expect(advBtn).toHaveAttribute("aria-expanded", "false");
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, "02-results-desktop.png"), fullPage: true });

    await advBtn.click();
    await expect(advBtn).toHaveAttribute("aria-expanded", "true");
    await expect(page.getByText(/Star Rating Breakdown/i)).toBeVisible();
    await page.getByRole("button", { name: /Camera/i }).first().click();
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, "02b-feature-analytics-expanded.png"), fullPage: true });

    const axeResults = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa"]).analyze();
    expect(
      axeResults.violations.filter((v) => v.impact === "critical" || v.impact === "serious"),
      JSON.stringify(axeResults.violations, null, 2)
    ).toEqual([]);

    // 3. Reviews Explorer & Search
    await page.getByRole("link", { name: "Reviews", exact: true }).click();
    await expect(page.getByRole("heading", { name: "Supporting Reviews" })).toBeVisible();
    await expect(page.getByText(/Showing .* of 30 reviews/i)).toBeVisible();
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, "03-reviews-desktop.png"), fullPage: true });

    // 4. Analyze Page & CSV Import -> Small-Sample Results
    await page.getByRole("link", { name: "Analyze", exact: true }).click();
    await expect(page.getByRole("heading", { name: "Analyze Product Reviews" })).toBeVisible();
    for (const preset of ["10", "50", "100", "500", "1,000", "Custom", "All available"]) {
      await expect(page.getByRole("button", { name: preset, exact: true })).toBeVisible();
    }
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, "04-analyze-desktop.png"), fullPage: true });

    // Capture live batch collection progress state (Myntra 50-review durable batching)
    await page.getByRole("button", { name: /Myntra/i }).click();
    await page.getByRole("button", { name: /Use sample Myntra link/i }).click();
    await page.getByRole("button", { name: "50", exact: true }).click();
    await page.getByRole("button", { name: /Start Review Analysis/i }).click();
    await expect(page.getByText(/Batch:|Analyzed:/i).first()).toBeVisible({ timeout: 15000 });
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, "04b-collection-progress.png"), fullPage: false });
    const pauseBtn = page.getByRole("button", { name: /^Pause$/i });
    if (await pauseBtn.isVisible().catch(() => false)) {
      await pauseBtn.click();
    } else {
      const cancelBtn = page.getByRole("button", { name: /^Cancel$/i });
      if (await cancelBtn.isVisible().catch(() => false)) {
        await cancelBtn.click();
      }
    }

    await page.getByRole("button", { name: /CSV \/ Paste Text/i }).click();
    await page.fill("#import-title", "Ref Test Kurti");
    await page.fill(
      "#import-paste",
      "rating,title,review\n5,Soft cotton,Pure cotton fabric and comfortable fit!\n2,Tight sleeves,Sleeves felt too tight."
    );
    await page.getByRole("button", { name: /Analyze Imported Reviews/i }).click();
    await expect(page.getByRole("heading", { name: "Ref Test Kurti" })).toBeVisible();
    await expect(page.getByText(/Very small sample/i).first()).toBeVisible();

    // 5. Compare Panel
    await page.getByRole("link", { name: "Compare", exact: true }).click();
    await expect(page.getByRole("heading", { name: "Compare Products" })).toBeVisible();
    await page.getByRole("button", { name: /Compare Selected/i }).click();
    await expect(page.getByText(/Important comparison notes/i)).toBeVisible();
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, "05-compare-desktop.png"), fullPage: true });

    // 6. Stale routes redirect cleanly
    await page.goto("/copilot", { waitUntil: "networkidle" });
    expect(page.url()).toContain("/workspace?tab=results");
    await page.goto("/settings", { waitUntil: "networkidle" });
    expect(page.url()).toContain("/workspace?tab=analyze");

    // 7. Dark Mode + Axe Contrast Verification
    await page.getByRole("button", { name: /Switch to dark mode/i }).click();
    await expect(page.locator("html")).toHaveClass(/dark/);
    const axeDark = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa"]).analyze();
    expect(
      axeDark.violations.filter((v) => v.impact === "critical" || v.impact === "serious"),
      JSON.stringify(axeDark.violations, null, 2)
    ).toEqual([]);
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, "06-analyze-dark.png"), fullPage: true });
    await page.getByRole("button", { name: /Switch to light mode/i }).click();

    // 8. Responsive Check Across All 8 Specified Widths (320, 360, 390, 430, 768, 1024, 1440, 1920)
    const widths = [320, 360, 390, 430, 768, 1024, 1440, 1920];
    for (const w of widths) {
      await page.setViewportSize({ width: w, height: 900 });
      await page.goto("/", { waitUntil: "networkidle" });
      await expect(page.getByText("Where are you shopping?")).toBeVisible();
      const homeOverflow = await page.evaluate(
        () => document.documentElement.scrollWidth > document.documentElement.clientWidth
      );
      expect(homeOverflow, `Home overflow at ${w}px`).toBe(false);
      if (w === 390) {
        await page.screenshot({ path: path.join(SCREENSHOT_DIR, "07-landing-mobile-390.png"), fullPage: true });
      }
      if (w === 1920) {
        await page.screenshot({ path: path.join(SCREENSHOT_DIR, "08-landing-1920.png"), fullPage: true });
      }

      // Check collapsible mobile nav drawer works cleanly on phones
      if (w < 768) {
        await page.getByRole("button", { name: /Open navigation menu/i }).click();
        await expect(page.getByRole("navigation", { name: "Mobile navigation" })).toBeVisible();
        await page.getByRole("button", { name: /Close navigation menu/i }).click();
      }

      await page.goto("/workspace?tab=results", { waitUntil: "networkidle" });
      await expect(page.getByRole("heading", { name: "What customers think" })).toBeVisible();
      const resOverflow = await page.evaluate(
        () => document.documentElement.scrollWidth > document.documentElement.clientWidth
      );
      expect(resOverflow, `Results overflow at ${w}px`).toBe(false);
      if (w === 390) {
        await page.screenshot({ path: path.join(SCREENSHOT_DIR, "09-results-mobile-390.png"), fullPage: true });
      }
      if (w === 768) {
        await page.screenshot({ path: path.join(SCREENSHOT_DIR, "10-results-tablet-768.png"), fullPage: true });
      }
    }

    expect(consoleErrors, `Console errors: ${consoleErrors.join(" | ")}`).toEqual([]);
    expect(failedResponses, `5xx responses: ${failedResponses.join(" | ")}`).toEqual([]);
  });
});

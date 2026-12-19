import { expect, test } from "@playwright/test";

test.describe("WatchDog E2E Journeys", () => {
  test("demo login, dashboard, simulation outage, and incident timeline", async ({ page }) => {
    await page.goto("/login");
    await page.getByRole("button", { name: /explore live demo/i }).click();

    await expect(page.getByRole("heading", { name: /command center/i })).toBeVisible();

    // Navigate to Simulation Lab and launch an outage scenario
    await page.getByRole("link", { name: /simulation lab/i }).click();
    await page.getByPlaceholder("Simulated Service Name").fill("E2E Sim API");
    await page.getByLabel("Simulation scenario").selectOption("outage");
    await page.getByRole("button", { name: /launch & probe/i }).click();

    await expect(page.getByText("E2E Sim API")).toBeVisible();

    // Verify incident created under Incidents
    await page.getByRole("link", { name: /^incidents$/i }).click();
    await expect(page.getByText(/E2E Sim API is down/i)).toBeVisible();
  });
});

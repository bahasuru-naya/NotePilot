import { expect, test } from "@playwright/test";

test.describe("NotePilot End-to-End Workspace", () => {
  test("registers a new user, creates a note, checks Settings AI Providers (Groq default), and navigates workspace", async ({
    page,
  }) => {
    const uniqueEmail = `e2e_${Date.now()}@notepilot.dev`;

    await page.goto("/register");
    await page.getByLabel("Full Name").fill("E2E Tester");
    await page.getByLabel("Email").fill(uniqueEmail);
    await page.getByLabel(/Password/i).fill("StrongPassword123!");
    await page.getByRole("button", { name: "Create Account" }).click();

    await expect(page.getByText(/Welcome back, E2E/i)).toBeVisible();
    await expect(page.getByText(/Default LLM: GROQ/i)).toBeVisible();

    // Quick Note Capture
    await page
      .getByPlaceholder(/Note title/i)
      .fill("Playwright Verified Note");
    await page
      .getByPlaceholder(/Paste unstructured notes/i)
      .fill("Original unstructured content preserved by NotePilot.");
    await page.getByRole("button", { name: /Create & Edit/i }).click();

    await expect(page).toHaveURL(/\/notes/);
    await expect(page.getByDisplayValue("Playwright Verified Note")).toBeVisible();

    // Navigate to Settings -> AI Providers
    await page.getByRole("link", { name: "Settings" }).click();
    await expect(page.getByText("Provider: Groq")).toBeVisible();
    const apiKeyField = page.getByLabel(/API Key/i);
    await expect(apiKeyField).toHaveAttribute("type", "password");

    // Verify no API key exists in localStorage or sessionStorage
    const storageDump = await page.evaluate(() => ({
      local: JSON.stringify(window.localStorage),
      session: JSON.stringify(window.sessionStorage),
    }));
    expect(storageDump.local).not.toContain("gsk_");
    expect(storageDump.session).not.toContain("gsk_");
  });
});

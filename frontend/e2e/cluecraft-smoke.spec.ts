import { expect, test } from "@playwright/test";

test.describe("ClueCraft AI Smoke Suite", () => {
  test("demo login and student dashboard load", async ({ page }) => {
    await page.goto("/");

    const demoBtn = page.getByRole("button", { name: /Grade 6|Grade 7/i }).first();
    await expect(demoBtn).toBeVisible();
    await demoBtn.click();

    await expect(page.getByText(/AMC 8 Math/i).first()).toBeVisible();
    await expect(page.getByText(/English Language Arts/i).first()).toBeVisible();
    await expect(page.getByText(/Science/i).first()).toBeVisible();
    await expect(page.getByText(/Social Studies/i).first()).toBeVisible();
  });

  test("amc math practice session with KaTeX and mocked Socratic clue", async ({
    page,
  }) => {
    await page.route("**/api/tutor/chat", async (route) => {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          reply_markdown:
            "Clue 1: Start by finding the prime factors of $12$.",
          hint_level: 1,
          hints_remaining: 2,
          step_verified: null,
        }),
      });
    });

    await page.goto("/");
    await page.getByRole("button", { name: /Grade 6|Grade 7/i }).first().click();

    await page.getByRole("button", { name: /AMC 8 Math/i }).first().click();
    await page.getByRole("button", { name: /Start Session/i }).click();

    await expect(page).toHaveURL(/\/session\/.+/);
    await expect(page.getByText(/Question 1 of/i)).toBeVisible();

    const clueInput = page.getByPlaceholder(/Ask for a clue|Ask ClueCraft/i);
    await clueInput.fill("I need a hint");
    await clueInput.press("Enter");

    await expect(
      page.getByText(/Clue 1: Start by finding the prime factors/i)
    ).toBeVisible();
    await expect(page.locator(".katex").first()).toBeVisible();
  });

  test("timed amc 8 mock exam launch and navigation", async ({ page }) => {
    await page.goto("/");
    await page.getByRole("button", { name: /Grade 6|Grade 7/i }).first().click();

    await page.getByRole("button", { name: /Start AMC 8 Mock Exam/i }).click();
    await expect(page).toHaveURL(/\/mock-exam\/.+/);

    await expect(page.getByText(/\d{2}:\d{2}/)).toBeVisible();
    await expect(page.getByRole("button", { name: "1", exact: true })).toBeVisible();
    await expect(page.getByRole("button", { name: "25", exact: true })).toBeVisible();

    const flagBtn = page.getByRole("button", { name: /Flag for Review/i });
    await expect(flagBtn).toBeVisible();
    await flagBtn.click();
  });

  test("parent and teacher insights page", async ({ page }) => {
    await page.goto("/");
    await page.getByRole("button", { name: /Grade 6|Grade 7/i }).first().click();

    await page
      .getByRole("link", { name: /Parent & Teacher Report/i })
      .first()
      .click();
    await expect(page).toHaveURL(/\/insights/);

    await expect(page.getByText(/Overall Accuracy/i)).toBeVisible();
    await expect(page.getByText(/Independent Solve Rate/i)).toBeVisible();
    await expect(
      page.getByRole("link", { name: /Download CSV Report/i })
    ).toBeVisible();
  });
});

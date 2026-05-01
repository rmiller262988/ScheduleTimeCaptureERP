import { expect, test } from "@playwright/test";

test("register, clock in/out, and logout", async ({ page }) => {
  let nextEntryId = 100;
  const entries: Array<{
    id: number;
    employee_id: string;
    clock_in: string | null;
    clock_out: string | null;
    approved: boolean;
  }> = [];

  await page.route("**/api/v1/auth/register", async (route) => {
    await route.fulfill({ status: 201, body: "{}", contentType: "application/json" });
  });

  await page.route("**/api/v1/auth/token", async (route) => {
    await route.fulfill({
      status: 200,
      body: JSON.stringify({ access_token: "employee-token" }),
      contentType: "application/json",
    });
  });

  await page.route("**/api/v1/auth/me", async (route) => {
    await route.fulfill({
      status: 200,
      body: JSON.stringify({ username: "alice", role: "employee" }),
      contentType: "application/json",
    });
  });

  await page.route("**/api/v1/time/me", async (route) => {
    await route.fulfill({
      status: 200,
      body: JSON.stringify({ entries }),
      contentType: "application/json",
    });
  });

  await page.route("**/api/v1/time/clock-in", async (route) => {
    entries.unshift({
      id: nextEntryId++,
      employee_id: "alice",
      clock_in: new Date().toISOString(),
      clock_out: null,
      approved: false,
    });
    await route.fulfill({ status: 200, body: "{}", contentType: "application/json" });
  });

  await page.route("**/api/v1/time/clock-out", async (route) => {
    const openEntry = entries.find((entry) => entry.clock_out === null);
    if (openEntry) {
      openEntry.clock_out = new Date().toISOString();
    }
    await route.fulfill({ status: 200, body: "{}", contentType: "application/json" });
  });

  await page.goto("/auth");

  await page.getByRole("button", { name: "Need an account? Register" }).click();
  await page.getByLabel("Username").fill("alice");
  await page.getByLabel("Password").fill("Password123!");
  await page.getByLabel("Role").selectOption("employee");
  await page.getByRole("button", { name: "Create account" }).click();

  await expect(page).toHaveURL(/\/employee$/);
  await expect(page.getByRole("heading", { name: "Shift Pulse" })).toBeVisible();

  await page.getByRole("button", { name: "Clock In" }).click();
  await expect(page.getByRole("status")).toContainText("Clock-in recorded");
  await expect(page.getByRole("table")).toContainText("Open");

  await page.getByRole("button", { name: "Clock Out" }).click();
  await expect(page.getByRole("status")).toContainText("Clock-out recorded");
  await expect(page.getByRole("table")).toContainText("Pending");

  await page.getByRole("button", { name: "Sign out" }).click();
  await expect(page).toHaveURL(/\/auth$/);
});

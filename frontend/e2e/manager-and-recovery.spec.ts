import { expect, test } from "@playwright/test";

test("manager approvals and payroll preview", async ({ page }) => {
  let schedules = [
    {
      id: 1,
      location: "WH-A",
      shift: "AM",
      created_by: "manager1",
      created_at: "2026-04-01T12:00:00Z",
    },
  ];

  const pendingEntries = [
    {
      id: 10,
      employee_id: "employee-01",
      clock_in: "2026-04-08T09:00:00Z",
      clock_out: "2026-04-08T17:00:00Z",
      approved: false,
    },
  ];

  await page.route("**/api/v1/auth/token", async (route) => {
    await route.fulfill({
      status: 200,
      body: JSON.stringify({ access_token: "manager-token" }),
      contentType: "application/json",
    });
  });

  await page.route("**/api/v1/auth/me", async (route) => {
    await route.fulfill({
      status: 200,
      body: JSON.stringify({ username: "manager1", role: "manager" }),
      contentType: "application/json",
    });
  });

  await page.route("**/api/v1/time/me", async (route) => {
    await route.fulfill({
      status: 200,
      body: JSON.stringify({ entries: [] }),
      contentType: "application/json",
    });
  });

  await page.route("**/api/v1/schedules/", async (route) => {
    const request = route.request();
    if (request.method() === "POST") {
      schedules = [
        {
          id: schedules.length + 1,
          location: "WH-B",
          shift: "PM",
          created_by: "manager1",
          created_at: new Date().toISOString(),
        },
        ...schedules,
      ];
      await route.fulfill({ status: 200, body: "{}", contentType: "application/json" });
      return;
    }

    await route.fulfill({
      status: 200,
      body: JSON.stringify({ schedules }),
      contentType: "application/json",
    });
  });

  await page.route("**/api/v1/payroll/preview**", async (route) => {
    await route.fulfill({
      status: 200,
      body: JSON.stringify({
        period: "2026-04",
        employees: [{ employee_id: "employee-01", hours: 8, gross_estimate: 240 }],
      }),
      contentType: "application/json",
    });
  });

  await page.route("**/api/v1/time/pending", async (route) => {
    await route.fulfill({
      status: 200,
      body: JSON.stringify({ entries: pendingEntries }),
      contentType: "application/json",
    });
  });

  await page.route("**/api/v1/time/10/approve", async (route) => {
    pendingEntries.splice(0, 1);
    await route.fulfill({ status: 200, body: "{}", contentType: "application/json" });
  });

  await page.route("**/api/v1/time/10/reject", async (route) => {
    pendingEntries.splice(0, 1);
    await route.fulfill({ status: 200, body: "{}", contentType: "application/json" });
  });

  await page.goto("/auth");
  await page.getByLabel("Username").fill("manager1");
  await page.getByLabel("Password").fill("Password123!");
  await page.getByRole("button", { name: "Sign in" }).click();

  await expect(page.getByRole("link", { name: "Manager Console" })).toBeVisible();
  await page.getByRole("link", { name: "Manager Console" }).click();

  await page.getByRole("button", { name: "Publish Schedule" }).click();
  await expect(page.getByRole("status")).toContainText("Schedule published");

  await page.getByRole("button", { name: "Load Preview" }).click();
  await expect(page.getByRole("status")).toContainText("Payroll preview loaded");

  await page.getByRole("link", { name: "Approval Queue" }).click();
  await expect(page.getByRole("heading", { name: "Approval Queue" })).toBeVisible();
  await page.getByRole("button", { name: /Approve time entry/ }).click();
  await expect(page.getByText("No shifts awaiting approval.")).toBeVisible();
});

test("forgot and reset password flow", async ({ page }) => {
  await page.route("**/api/v1/auth/password-reset/request", async (route) => {
    await route.fulfill({
      status: 200,
      body: JSON.stringify({ accepted: true, reset_token: "token-abc-123" }),
      contentType: "application/json",
    });
  });

  await page.route("**/api/v1/auth/password-reset/confirm", async (route) => {
    await route.fulfill({ status: 200, body: "{}", contentType: "application/json" });
  });

  await page.goto("/auth");
  await page.getByRole("link", { name: "Forgot password?" }).click();

  await page.getByLabel("Username").fill("alice");
  await page.getByRole("button", { name: "Send Reset Link" }).click();
  await expect(page.getByRole("status")).toContainText("Reset request accepted");

  await page.getByRole("link", { name: "Continue to reset password →" }).click();
  await page.locator("#rp-password").fill("Password123!");
  await page.locator("#rp-confirm").fill("Password123!");
  await page.getByRole("button", { name: "Reset Password" }).click();

  await expect(page).toHaveURL(/\/auth\?reset=ok$/);
  await expect(page.getByRole("status")).toContainText("Password reset successfully");
});

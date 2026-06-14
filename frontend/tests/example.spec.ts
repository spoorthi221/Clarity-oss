import { test, expect } from '@playwright/test';

// =============================================================================
// Clarity E2E Tests — Smoke tests for core pages and flows
// =============================================================================

test.describe('Public pages', () => {
  test('landing page loads with CTA', async ({ page }) => {
    await page.goto('/');
    await expect(page).toHaveTitle(/Clarity/i);
    // Should have a sign-in or get-started link
    const cta = page.getByRole('link', { name: /sign in|get started|login/i });
    await expect(cta).toBeVisible();
  });

  test('sign-in page renders form', async ({ page }) => {
    await page.goto('/signin');
    await expect(page.getByRole('textbox', { name: /email/i })).toBeVisible();
    await expect(page.getByRole('button', { name: /sign in|log in|continue/i })).toBeVisible();
  });

  test('register page renders form', async ({ page }) => {
    await page.goto('/register');
    await expect(page.getByRole('textbox', { name: /email/i })).toBeVisible();
  });

  test('forgot-password page loads', async ({ page }) => {
    await page.goto('/forgot-password');
    await expect(page.locator('body')).not.toBeEmpty();
  });

  test('404 page for unknown routes', async ({ page }) => {
    await page.goto('/this-does-not-exist');
    await expect(page.locator('body')).toContainText(/not found|404|page doesn/i);
  });
});

test.describe('Auth-protected pages redirect', () => {
  test('app home redirects to signin when not authenticated', async ({ page }) => {
    await page.goto('/app');
    // Should either redirect to /signin or show a login prompt
    await page.waitForTimeout(2000);
    const url = page.url();
    const hasAuthGate =
      url.includes('/signin') ||
      url.includes('/login') ||
      (await page.locator('text=/sign in|log in/i').count()) > 0;
    expect(hasAuthGate).toBeTruthy();
  });
});

test.describe('Navigation and routing', () => {
  test('landing page links to signin and register', async ({ page }) => {
    await page.goto('/');
    // Check that navigation to auth pages works
    const signinLink = page.getByRole('link', { name: /sign in|login/i });
    if ((await signinLink.count()) > 0) {
      await signinLink.click();
      await expect(page).toHaveURL(/signin/);
    }
  });
});

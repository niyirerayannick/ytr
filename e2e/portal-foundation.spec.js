const { test, expect } = require('playwright/test');
const { execFileSync } = require('child_process');
const fs = require('fs');
const path = require('path');

const fixtureRoot = 'test-results/portal-fixtures';
let fixtureRoutes;

test.beforeAll(() => {
  execFileSync(
    process.env.YTR_PYTHON || 'python',
    ['manage.py', 'shell', '-c', "from pathlib import Path; exec(Path('scripts/render-portal-qa.py').read_text(encoding='utf-8'))"],
    { stdio: 'pipe' },
  );
  fixtureRoutes = JSON.parse(fs.readFileSync(path.join(fixtureRoot, 'manifest.json'), 'utf8'));
});

test.beforeEach(async ({ page }) => {
  await page.route('http://127.0.0.1:8799/**', route => {
    const url = new URL(route.request().url());
    const fixture = fixtureRoutes[url.pathname];
    if (fixture) {
      return route.fulfill({
        contentType: 'text/html; charset=utf-8',
        body: fs.readFileSync(path.join(fixtureRoot, fixture)),
      });
    }
    return route.continue();
  });
});

for (const portal of [
  { name: 'member', path: '/dashboard/member/', heading: 'Welcome back' },
  { name: 'author', path: '/dashboard/author/', heading: 'My content' },
  { name: 'admin', path: '/dashboard/admin/', heading: 'Good' },
]) {
  test(`${portal.name} portal shell is usable on desktop and mobile`, async ({ page }) => {
    await page.setViewportSize({ width: 1440, height: 1000 });
    await page.goto(portal.path, { waitUntil: 'networkidle' });
    await expect(page.locator('.dash-shell')).toBeVisible();
    await expect(page.locator('.dash-topbar')).toBeVisible();
    await expect(page.locator('.dash-sidebar-search')).toBeVisible();
    await expect(page.locator('.dash-content h1')).toContainText(portal.heading);
    if (portal.name === 'author') {
      await expect(page.locator('.dash-topbar-title')).toHaveText('YTR Studio');
    }
    if (portal.name !== 'admin') {
      await expect(page.locator('.dash-sidebar a[href="/dashboard/author/"]')).toHaveText('YTR Studio');
    }
    await expect(page.locator('.dash-sidebar a[href="/dashboard/member/"]')).toHaveText('My Spiritual Journey');
    await page.screenshot({
      path: `test-results/phase1-${portal.name}-portal-desktop.png`,
      fullPage: true,
      animations: 'disabled',
    });

    await page.setViewportSize({ width: 390, height: 844 });
    await expect(page.locator('[data-dash-menu-button]')).toBeVisible();
    await expect(page.locator('.dash-global-search')).toBeHidden();
    await page.locator('[data-dash-menu-button]').click();
    await expect(page.locator('[data-dash-menu-button]')).toHaveAttribute('aria-expanded', 'true');
    await expect(page.locator('.dash-sidebar')).toHaveClass(/is-open/);
    await expect(page.locator('.dash-sidebar-search')).toBeVisible();
    await page.locator('[data-dash-menu-button]').click();
    await page.screenshot({
      path: `test-results/phase1-${portal.name}-portal-mobile.png`,
      fullPage: true,
      animations: 'disabled',
    });
    const widths = await page.evaluate(() => ({
      viewport: document.documentElement.clientWidth,
      content: document.documentElement.scrollWidth,
    }));
    expect(widths.content).toBeLessThanOrEqual(widths.viewport);
  });
}

test('profile page is self-service and responsive', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 1000 });
  await page.goto('/accounts/profile/', { waitUntil: 'networkidle' });
  await expect(page.locator('#profile-details-heading')).toHaveText('Personal details');
  await expect(page.locator('.dash-sidebar a[href="/accounts/profile/"]')).toHaveCount(1);
  await expect(page.locator('input[name="full_name"]')).toBeVisible();
  await expect(page.locator('input[name="phone_number"]')).toBeVisible();
  await expect(page.locator('select[name="preferred_language"]')).toBeVisible();
  await expect(page.locator('input[name="role"]')).toHaveCount(0);
  await page.screenshot({
    path: 'test-results/phase1-profile-desktop.png',
    fullPage: true,
    animations: 'disabled',
  });

  await page.setViewportSize({ width: 390, height: 844 });
  await expect(page.locator('.profile-form')).toBeVisible();
  await page.screenshot({
    path: 'test-results/phase1-profile-mobile.png',
    fullPage: true,
    animations: 'disabled',
  });
});

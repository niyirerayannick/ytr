const { test, expect } = require('playwright/test');
const fs = require('fs');
const path = require('path');

const pages = {
  home: '/', about: '/about/', articles: '/articles/',
  article: '/articles/not-in-the-masses/', devotions: '/devotions/',
  podcasts: '/podcasts/', library: '/library/', contact: '/contact/',
  login: '/accounts/login/', register: '/accounts/register/',
};
const widths = [320, 390, 768, 1024, 1440, 1920];
const output = path.join('test-results', 'prelaunch-visual');

test('public pages render across required widths without overflow or script errors', async ({ page }) => {
  test.setTimeout(240000);
  fs.mkdirSync(output, { recursive: true });
  const scriptErrors = [];
  page.on('pageerror', error => scriptErrors.push(String(error)));
  page.on('console', message => {
    if (message.type() === 'error' && !/fonts\.(googleapis|gstatic)\.com/.test(message.text())) {
      scriptErrors.push(message.text());
    }
  });
  for (const width of widths) {
    await page.setViewportSize({ width, height: 900 });
    for (const [name, url] of Object.entries(pages)) {
      const response = await page.goto(url, { waitUntil: 'domcontentloaded' });
      expect(response.status(), `${name} at ${width}px`).toBe(200);
      await expect(page.locator('main')).toBeVisible();
      const dimensions = await page.evaluate(() => ({ viewport: innerWidth, document: document.documentElement.scrollWidth }));
      expect(dimensions.document, `${name} overflows at ${width}px`).toBeLessThanOrEqual(dimensions.viewport + 1);
      if (width === 390 || width === 1440) {
        await page.screenshot({ path: path.join(output, `${name}-${width}.png`), fullPage: true, animations: 'disabled' });
      }
    }
  }
  expect((await page.goto('/videos/')).status()).toBe(404);
  await page.goto('/');
  await expect(page.locator('a[href="/videos/"]')).toHaveCount(0);
  expect(scriptErrors).toEqual([]);
});

test('each portal renders on mobile and desktop', async ({ page }) => {
  test.setTimeout(90000);
  fs.mkdirSync(output, { recursive: true });
  for (const role of ['member', 'author', 'admin']) {
    await page.goto('/accounts/login/');
    await page.fill('#id_username', `${role}_demo`);
    await page.fill('#id_password', 'demo-pass-123');
    await page.locator('button[type="submit"]').click();
    const url = role === 'admin' ? '/dashboard/admin/' : `/dashboard/${role}/home/`;
    for (const width of [390, 1440]) {
      await page.setViewportSize({ width, height: 900 });
      const response = await page.goto(url);
      expect(response.status(), `${role} at ${width}px`).toBe(200);
      await page.screenshot({ path: path.join(output, `${role}-portal-${width}.png`), fullPage: true, animations: 'disabled' });
    }
    await page.context().clearCookies();
  }
});

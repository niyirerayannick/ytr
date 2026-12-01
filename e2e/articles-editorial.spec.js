const { test, expect } = require('playwright/test');
const { execFileSync } = require('child_process');
const fs = require('fs');
const path = require('path');

test.use({ serviceWorkers: 'block', permissions: ['clipboard-read', 'clipboard-write'] });
test.beforeAll(() => {
  execFileSync(process.env.YTR_PYTHON || 'python', ['manage.py', 'shell', '-c', "from pathlib import Path; exec(Path('scripts/render-articles-qa.py').read_text(encoding='utf-8'))"], { stdio: 'pipe' });
});

async function editorialRoutes(page, scenario) {
  const root = 'test-results/article-fixtures';
  const manifest = JSON.parse(fs.readFileSync(path.join(root, 'manifest.json'), 'utf8'))[scenario];
  await page.route('http://127.0.0.1:8799/**', route => {
    const url = new URL(route.request().url());
    let entry = manifest.routes[url.pathname + url.search] || manifest.images[url.pathname];
    if (!entry) {
      const normalized = search => Array.from(search.entries()).sort().map(pair => JSON.stringify(pair)).join('|');
      const equivalent = Object.keys(manifest.routes).find(key => {
        const candidate = new URL(key, 'http://127.0.0.1:8799');
        return candidate.pathname === url.pathname && normalized(candidate.searchParams) === normalized(url.searchParams);
      });
      entry = manifest.routes[equivalent];
    }
    if (entry) return route.fulfill({ contentType: entry.type, body: fs.readFileSync(path.join(root, entry.file)) });
    if (url.pathname.startsWith('/articles/') && url.pathname.includes('/image/') || url.pathname.startsWith('/media/')) {
      return route.fulfill({ status: 404, body: 'Missing test image' });
    }
    return route.continue();
  });
}

async function language(page, lang) {
  await page.waitForLoadState('domcontentloaded');
  await page.locator(`[data-language="${lang}"]`).first().evaluate(button => button.click());
  await expect(page.locator('html')).toHaveAttribute('lang', lang);
}

async function noOverflow(page) {
  const metrics = await page.evaluate(() => ({ width: innerWidth, document: document.documentElement.scrollWidth }));
  expect(metrics.document).toBeLessThanOrEqual(metrics.width);
}

for (const width of [320, 390, 768, 1440]) {
  for (const scenario of ['zero', 'one', 'many']) {
    test(`editorial ${scenario} articles at ${width}px, both languages`, async ({ page }) => {
      test.setTimeout(90000);
      await page.setViewportSize({ width, height: 1000 });
      await editorialRoutes(page, scenario);
      const errors = [];
      page.on('pageerror', error => errors.push(String(error)));
      await page.goto('/', { waitUntil: 'networkidle' });
      for (const lang of ['en', 'rw']) {
        await language(page, lang);
        if (scenario === 'zero') {
          await expect(page.locator('.journal-home')).toHaveCount(0);
        } else {
          const section = page.locator('.journal-home');
          await expect(section).toBeVisible();
          await expect(section.locator('.journal-card')).toHaveCount(scenario === 'one' ? 0 : 3);
          await expect(section.locator('.journal-featured-home')).toHaveCount(scenario === 'one' ? 1 : 0);
          await section.screenshot({ path: `test-results/articles-home-${scenario}-${width}-${lang}.png`, style: 'header.site-nav {visibility:hidden!important}', animations: 'disabled' });
        }
        await noOverflow(page);
      }
      await page.goto('/articles/', { waitUntil: 'networkidle' });
      for (const lang of ['en', 'rw']) {
        await language(page, lang);
        await expect(page.locator('.journal-card')).toHaveCount(scenario === 'many' ? 8 : 0);
        await expect(page.locator('.journal-featured')).toHaveCount(scenario === 'zero' ? 0 : 1);
        if (scenario === 'many') {
          const columns = await page.locator('.journal-grid').evaluate(el => getComputedStyle(el).gridTemplateColumns.split(' ').length);
          expect(columns).toBe(width > 1000 ? 3 : width > 640 ? 2 : 1);
          await expect(page.locator('.journal-card img').first()).toHaveAttribute('srcset', /320w.*640w.*960w.*1440w/);
          await expect(page.locator('.journal-card .journal-image.is-fallback').first()).toBeVisible();
        }
        await noOverflow(page);
        await page.evaluate(() => scrollTo(0, 0));
        await page.screenshot({ path: `test-results/articles-list-${scenario}-${width}-${lang}.png`, fullPage: true, animations: 'disabled' });
      }
      expect(errors).toEqual([]);
    });
  }
}

test('search, pagination and clear navigation preserve results', async ({ page }) => {
  await editorialRoutes(page, 'many');
  await page.goto('/articles/');
  await page.locator('.journal-pagination a[rel="next"]').click();
  await expect(page).toHaveURL(/page=2/);
  await expect(page.locator('.journal-card')).toHaveCount(3);
  await expect(page.locator('.journal-featured')).toHaveCount(0);
  await page.goto('/articles/');
  await page.locator('#journal-query').fill('prayer');
  await page.locator('#journal-query').press('Enter');
  await expect(page).toHaveURL(/q=prayer/);
  await expect(page.locator('.journal-results')).toContainText('prayer');
  await expect(page.locator('.journal-card')).toHaveCount(9);
  await page.locator('.journal-pagination a[rel="next"]').click();
  await expect(page).toHaveURL(/q=prayer.*page=2/);
  await expect(page.locator('#journal-query')).toHaveValue('prayer');
  await page.locator('.journal-results a').click();
  await expect(page).toHaveURL('http://127.0.0.1:8799/articles/');
  await page.locator('#journal-query').fill('not-present-anywhere');
  await page.locator('#journal-query').press('Enter');
  await expect(page.locator('.journal-empty')).toContainText('No matching articles.');
  await expect(page.locator('.journal-card')).toHaveCount(0);
});

test('published categories filter articles and combine with search', async ({ page }) => {
  await editorialRoutes(page, 'many');
  await page.goto('/articles/');
  await expect(page.locator('.journal-categories a')).toHaveCount(3);
  await page.locator('.journal-categories a').filter({ hasText: 'Prayer' }).click();
  await expect(page).toHaveURL(/category=prayer/);
  await expect(page.locator('.journal-category .i18n-en')).not.toHaveCount(0);
  for (const category of await page.locator('.journal-category .i18n-en').allTextContents()) expect(category).toBe('Prayer');
  await expect(page.locator('input[name="category"]')).toHaveValue('prayer');
  await page.locator('#journal-query').fill('prayer');
  await page.locator('#journal-query').press('Enter');
  await expect(page).toHaveURL(/category=prayer.*q=prayer/);
  await expect(page.locator('.journal-results')).toContainText('prayer');
  await page.locator('.journal-results a').click();
  await expect(page).toHaveURL(/category=prayer/);
  await expect(page.locator('#journal-query')).toHaveValue('');
  await language(page, 'rw');
  await expect(page.locator('.journal-categories a[aria-current]')).toHaveText('PrayerIsengesho');
});

for (const width of [320, 390, 768, 1440]) {
  test(`long reading page, sharing and progress at ${width}px`, async ({ page }) => {
    test.setTimeout(90000);
    await page.setViewportSize({ width, height: 1000 });
    await editorialRoutes(page, 'long');
    await page.goto('/articles/qa-creation-of-man/', { waitUntil: 'networkidle' });
    for (const lang of ['en', 'rw']) {
      await language(page, lang);
      await expect(page.locator('.journal-reading h1')).toHaveCount(1);
      await expect(page.locator('.journal-author h2')).toHaveText('QA Author');
      await expect(page.locator('.journal-reading > .journal-image img')).toBeVisible();
      const readingWidth = await page.locator('.journal-reading').evaluate(el => el.getBoundingClientRect().width);
      expect(readingWidth).toBeLessThanOrEqual(720);
      await expect(page.locator('.journal-prose .i18nb-' + lang + ' h2').first()).toBeVisible();
      if (lang === 'en') {
        await expect(page.locator('.journal-prose table')).toBeVisible();
        await expect(page.locator('.journal-prose .i18nb-en ul')).toBeVisible();
        await expect(page.locator('.journal-prose img')).toHaveAttribute('loading', 'lazy');
      }
      await noOverflow(page);
      await page.evaluate(() => scrollTo(0, 0));
      await page.screenshot({ path: `test-results/articles-detail-${width}-${lang}.png`, fullPage: true, animations: 'disabled' });
    }
    await language(page, 'en');
    await page.locator('[data-copy-article]').click();
    await expect(page.locator('[data-copy-label="en"]')).toHaveText('Link copied');
    expect(await page.evaluate(() => navigator.clipboard.readText())).toBe('http://testserver/articles/qa-creation-of-man/');
    await expect(page.locator('[data-article-whatsapp]')).toHaveAttribute('href', /wa\.me/);
    await expect(page.locator('.journal-share a[aria-label="Share on Facebook"]')).toHaveAttribute('href', /facebook\.com\/sharer/);
    await page.locator('[data-reading-content]').evaluate(el => scrollTo(0, el.getBoundingClientRect().top + scrollY + el.offsetHeight / 2));
    await expect.poll(() => page.locator('[data-reading-progress]').evaluate(el => new DOMMatrix(getComputedStyle(el).transform).a)).toBeGreaterThan(0);
    await page.locator('.journal-back').scrollIntoViewIfNeeded();
    await expect.poll(() => page.locator('[data-reading-progress]').evaluate(el => new DOMMatrix(getComputedStyle(el).transform).a)).toBe(1);
    await expect(page.locator('.journal-related .journal-card')).toHaveCount(3);
    await page.goto('/articles/qa-creation-of-man/?signed-in=1');
    await expect(page.locator('.journal-save form')).toHaveCount(0);
    await expect(page.locator('form.journal-save input[name="csrfmiddlewaretoken"]')).toHaveCount(1);
    await expect(page.locator('form.journal-save button')).toHaveAttribute('aria-pressed', 'false');
  });
}

test('broken cover uses branded fallback and clipboard failure remains usable', async ({ page }) => {
  await editorialRoutes(page, 'broken');
  await page.addInitScript(() => Object.defineProperty(navigator, 'clipboard', { value: { writeText: () => Promise.reject(new Error('Clipboard unavailable')) } }));
  await page.goto('/articles/qa-creation-of-man/');
  await expect(page.locator('.journal-reading > .journal-image')).toHaveClass(/is-fallback/);
  await expect(page.locator('.journal-reading > .journal-image > img')).toBeHidden();
  await page.locator('[data-copy-article]').click();
  await expect(page.locator('[data-copy-fallback]')).toBeVisible();
  await expect(page.locator('[data-copy-fallback]')).toBeFocused();
  await expect(page.locator('[data-copy-fallback]')).toHaveValue('http://testserver/articles/qa-creation-of-man/');
});

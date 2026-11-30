const { test, expect } = require('playwright/test');
const { execFileSync } = require('child_process');
const fs = require('fs');

test.use({ serviceWorkers: 'block' });
test.beforeAll(() => {
  const python = process.env.YTR_PYTHON || (process.platform === 'win32' ? 'venv/Scripts/python.exe' : 'venv/bin/python');
  execFileSync(python, ['manage.py', 'shell', '-c', "from pathlib import Path; exec(Path('scripts/render-recurring-qa.py').read_text())"], { stdio: 'pipe' });
});

function fixture(state, variant) {
  return fs.readFileSync(`test-results/recurring-fixtures/${state}-${variant}.html`, 'utf8')
    .replace(/<link[^>]+href="https:\/\/fonts\.[^"]+"[^>]*>/g, '');
}

async function routes(page, getState, transform = value => value) {
  for (const [url, variant] of [['/', 'home'], ['/morning-devotions/', 'schedule'], ['/dashboard/member/', 'member']]) {
    await page.route(`http://127.0.0.1:8799${url}`, route => route.fulfill({
      contentType: 'text/html', body: transform(fixture(getState(), variant)),
    }));
  }
  await page.route('**/morning-devotions/live/status/**', route => {
    const requested = new URL(route.request().url()).searchParams.get('variant');
    const variant = requested === 'hero' ? 'hero' : requested === 'home' ? 'home-schedule' : 'card';
    return route.fulfill({ contentType: 'text/html', body: transform(fixture(getState(), variant)) });
  });
}

for (const width of [320, 390, 768, 1024, 1440]) {
  test(`recurring schedule and My YTR ${width}px`, async ({ page }) => {
    test.setTimeout(120000);
    await page.setViewportSize({ width, height: 1000 });
    await page.emulateMedia({ reducedMotion: 'reduce' });
    const errors = [];
    page.on('pageerror', error => errors.push(String(error)));
    page.on('console', message => { if (message.type() === 'error') errors.push(message.text()); });
    let state = 'upcoming';
    await routes(page, () => state);
    for (state of ['upcoming', 'starting_soon', 'live', 'finished']) {
      for (const [url, variant] of [['/', 'home'], ['/morning-devotions/', 'schedule'], ['/dashboard/member/', 'member']]) {
        await page.goto(url, { waitUntil: 'networkidle' });
        const card = page.locator('[data-recurring-devotion]').first();
        await expect(card).toContainText('Africa/Maputo');
        await expect(card).toContainText('5:00 AM');
        await expect(card).toContainText('6:20 AM');
        if (state === 'live') {
          await expect(card).toContainText(url === '/' ? 'LIVE NOW' : 'Devotion is live');
          const join = card.locator('[data-devotion-join]');
          await expect(join).toHaveAttribute('href', '/morning-devotions/live/join/');
          await expect(join).toHaveAttribute('target', '_blank');
          await expect(join).toHaveAttribute('rel', 'noopener noreferrer');
          await join.focus();
          await expect(join).toBeFocused();
        } else {
          await expect(page.locator('[data-devotion-join]')).toHaveCount(0);
          await expect(card.getByRole('link', { name: 'View Schedule' })).toBeVisible();
          await expect(card).toContainText(state === 'starting_soon' ? 'Starting Soon' : state === 'finished' ? 'has ended' : 'Next');
        }
        if (url === '/') {
          const invitation = page.locator('.home-prayer');
          await expect(invitation.locator('[data-mass-devotion-join]')).toHaveAttribute('href', 'https://meet.google.com/cae-pdzo-enp');
          await expect(invitation.locator('.home-prayer-schedule svg')).toHaveCount(3);
          await expect(invitation.locator('[data-mass-live-indicator]')).toHaveCount(state === 'live' ? 1 : 0);
          await expect(invitation.locator('[data-countdown-value="en"]')).toHaveCount(state === 'live' ? 0 : 1);
          await expect(invitation.locator('[data-calendar-download]')).toBeVisible();
          await page.locator('[data-language="rw"]').first().evaluate(button => button.click());
          await expect(invitation.locator('[data-mass-devotion-join]')).toHaveText('Twifatanye muri Mass Devotion', { useInnerText: true });
          await expect(invitation.locator('[data-calendar-download]')).toHaveAttribute('href', /lang=rw/);
          expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
          await page.locator('[data-language="en"]').first().evaluate(button => button.click());
          await invitation.screenshot({ path: `test-results/mass-devotion-${width}-${state}.png`, style: 'header.site-nav { visibility: hidden !important; }' });
        } else {
          expect(await page.content()).not.toContain('meet.google.com');
        }
        expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
        if (state === 'live' || state === 'finished') {
          await card.screenshot({ path: `test-results/recurring-${width}-${variant}-${state}.png` });
        }
      }
    }
    expect(errors).toEqual([]);
  });
}

test('server duration works with a wrong device clock and disables expired actions', async ({ page }) => {
  await page.clock.install({ time: new Date('2039-01-01T12:00:00Z') });
  let state = 'live';
  await routes(page, () => state, markup => markup.replace(/data-refresh-after="\d+"/g, 'data-refresh-after="3"'));
  await page.goto('/');
  await expect(page.locator('[data-devotion-join][href]')).toHaveCount(1);
  state = 'finished';
  await page.clock.fastForward(3100);
  await expect(page.locator('[data-devotion-join]')).toHaveCount(0);
  await expect(page.locator('[data-recurring-devotion]').first()).toContainText('has ended');
  await expect(page.locator('[data-mass-devotion-join]')).toHaveAttribute('href', 'https://meet.google.com/cae-pdzo-enp');
});

test('countdown uses server duration and updates at the scheduled start', async ({ page }) => {
  await page.clock.install({ time: new Date('2039-01-01T12:00:00Z') });
  let state = 'starting_soon';
  await routes(page, () => state, markup => markup
    .replace(/data-countdown-seconds="\d+"/g, 'data-countdown-seconds="65"')
    .replace(/data-refresh-after="\d+"/g, 'data-refresh-after="3"'));
  await page.goto('/');
  const countdown = page.locator('.home-prayer [data-countdown-value="en"]');
  await expect(countdown).toHaveText('0d 00h 01m 05s');
  await page.clock.fastForward(1100);
  await expect(countdown).toHaveText('0d 00h 01m 04s');
  state = 'live';
  await page.clock.fastForward(2100);
  await expect(page.locator('.home-prayer [data-mass-live-indicator]')).toContainText('Devotion is live');
  await expect(countdown).toHaveCount(0);
});

test('join opens the configured meeting in a new tab and calendar downloads a recurring event', async ({ page, context }) => {
  await routes(page, () => 'upcoming');
  await context.route('https://meet.google.com/cae-pdzo-enp', route => route.fulfill({ contentType: 'text/html', body: 'Meeting destination test' }));
  await page.goto('/');
  const popupPromise = page.waitForEvent('popup');
  await page.locator('[data-mass-devotion-join]').click();
  const popup = await popupPromise;
  await expect(popup).toHaveURL('https://meet.google.com/cae-pdzo-enp');
  await popup.close();
  for (const language of ['en', 'rw']) {
    await page.locator(`[data-language="${language}"]`).first().evaluate(button => button.click());
    const downloadPromise = page.waitForEvent('download');
    await page.locator('[data-calendar-download]').click();
    const download = await downloadPromise;
    expect(download.suggestedFilename()).toBe('youth-time-revival-mass-devotion.ics');
    const calendar = fs.readFileSync(await download.path(), 'utf8').replace(/\r\n /g, '');
    expect(calendar).toContain('RRULE:FREQ=WEEKLY;BYDAY=TU,FR');
    expect(calendar).toContain('TZID:Africa/Maputo');
    expect(calendar).toContain('URL:https://meet.google.com/cae-pdzo-enp');
    expect(calendar).toMatch(/DTSTART;TZID=Africa\/Maputo:\d{8}T050000/);
    expect(calendar).toMatch(/DTEND;TZID=Africa\/Maputo:\d{8}T062000/);
    expect(calendar).toContain(language === 'rw' ? 'Twifatanye' : 'Join Youth Time Revival');
  }
});

test('offline and restored pages recheck availability before allowing joins', async ({ page }) => {
  let state = 'live';
  let unavailable = false;
  await routes(page, () => state);
  await page.route('**/morning-devotions/live/status/**', route => {
    if (unavailable) return route.abort();
    const variant = new URL(route.request().url()).searchParams.get('variant') === 'hero' ? 'hero' : 'card';
    return route.fulfill({ contentType: 'text/html', body: fixture(state, variant) });
  });
  await page.goto('/dashboard/member/');
  await expect(page.locator('[data-devotion-join][href]')).toHaveCount(1);
  unavailable = true;
  await page.evaluate(() => window.dispatchEvent(new Event('offline')));
  await expect(page.locator('[data-devotion-join][href]')).toHaveCount(0);
  await page.evaluate(() => window.dispatchEvent(new PageTransitionEvent('pageshow', { persisted: true })));
  await expect(page.locator('[data-devotion-join]')).toHaveAttribute('aria-disabled', 'true');
  state = 'finished';
  unavailable = false;
  await page.evaluate(() => window.dispatchEvent(new Event('online')));
  await expect(page.locator('[data-devotion-join]')).toHaveCount(0);
  await expect(page.locator('[data-recurring-devotion]')).toContainText('has ended');
});

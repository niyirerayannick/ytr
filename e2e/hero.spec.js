const { test, expect } = require('playwright/test');
const fs = require('fs');
const path = require('path');
const { execFileSync } = require('child_process');

test.beforeAll(() => {
  const python = process.platform === 'win32' ? 'venv/Scripts/python.exe' : 'venv/bin/python';
  execFileSync(python, ['manage.py', 'shell', '-c', "from pathlib import Path; exec(Path('scripts/render-hero-qa.py').read_text())"], { stdio: 'pipe' });
});

for (const width of [320, 375, 390, 768, 1024, 1440]) {
  for (const reduced of [false, true]) {
    test(`spiritual hero ${width}px ${reduced ? 'reduced' : 'animated'}`, async ({ page }) => {
      test.setTimeout(60000);
      await page.setViewportSize({ width, height: 1000 });
      await page.emulateMedia({ reducedMotion: reduced ? 'reduce' : 'no-preference' });
      const errors = [];
      page.on('pageerror', error => errors.push(String(error)));
      page.on('console', message => { if (message.type() === 'error') errors.push(message.text()); });
      let state = 'live';
      await page.route('http://127.0.0.1:8799/', route => {
        const html = fs.readFileSync(path.join('test-results/hero-fixtures', state + '.html'), 'utf8')
          .replace(/<link[^>]+href="https:\/\/fonts\.[^"]+"[^>]*>/g, '');
        return route.fulfill({ status: 200, contentType: 'text/html', body: html });
      });
      await page.route('**/morning-devotions/live/status/**', route => {
        const requested = new URL(route.request().url()).searchParams.get('variant');
        const variant = requested === 'hero' ? 'hero' : requested === 'home' ? 'home-schedule' : 'card';
        return route.fulfill({ contentType: 'text/html', body: fs.readFileSync(`test-results/recurring-fixtures/${state}-${variant}.html`, 'utf8') });
      });
      for (state of ['live', 'upcoming', 'starting_soon', 'finished']) {
        await page.goto('/', { waitUntil: 'networkidle' });
        const hero = page.locator('.hero-spiritual');
        await expect(hero.locator('h1')).toContainText('An altar that shapes a generation.');
        await expect(hero.locator('.hero-spiritual-background')).toHaveAttribute('aria-hidden', 'true');
        const artwork = hero.locator('.hero-logo-art');
        await expect(artwork).toHaveAttribute('viewBox', '0 0 1080 1080');
        for (const layer of ['cross', 'bible', 'dove', 'africa', 'people', 'roots', 'fire', 'globe']) {
          await expect(artwork.locator('.logo-' + layer + ' path').first()).toHaveAttribute('d', /^M/);
        }
        const stage = await hero.locator('.hero-logo-stage').boundingBox();
        expect(stage.width / stage.height).toBeCloseTo(1, 2);
        const heading = await hero.locator('h1').boundingBox();
        expect(stage.x >= heading.x + heading.width || stage.y >= heading.y + heading.height).toBe(true);

        expect(await page.evaluate(() => document.documentElement.scrollWidth - innerWidth)).toBeLessThanOrEqual(0);
        if (state === 'live') await expect(hero.getByRole('link', { name: 'Join Mass Devotion' })).toBeVisible();
        if (state !== 'live') {
          await expect(hero.getByRole('link', { name: 'View Schedule' })).toBeVisible();
          await expect(hero.locator('[data-devotion-join]')).toHaveCount(0);
        }
        if (reduced) expect(await hero.evaluate(el => el.getAnimations({ subtree: true }).length)).toBe(0);
        else {
          expect(await hero.evaluate(el => el.getAnimations({ subtree: true }).length)).toBeGreaterThan(0);
          if (state === 'live') {
            const motion = await hero.evaluate(el => {
              const selectors = ['.logo-cross', '.logo-bible', '.logo-dove', '.logo-sweep-africa', '.logo-globe', '.logo-person', '.logo-flame', '.logo-sweep-roots', '.logo-source-stream', '.logo-page-light', '.logo-root-flow'];
              const animations = el.getAnimations({ subtree: true });
              animations.forEach(a => a.pause());
              const samples = selectors.map(() => new Set());
              for (const time of [0, 4500, 9000, 13500, 17000]) {
                animations.forEach(a => { a.currentTime = time; });
                selectors.forEach((selector, index) => {
                  const style = getComputedStyle(el.querySelector(selector));
                  samples[index].add([style.transform, style.opacity, style.filter, style.strokeDashoffset].join('|'));
                });
              }
              return selectors.map((selector, i) => ({ selector, phases: samples[i].size }));
            });
            for (const element of motion) expect(element.phases, element.selector + ' must visibly change across the story').toBeGreaterThan(1);
            await expect(hero.locator('.logo-person')).toHaveCount(6);
          }
          await hero.evaluate(el => el.getAnimations({ subtree: true }).forEach(a => { a.pause(); a.currentTime = 0; }));
          if (state === 'live') await hero.screenshot({ path: `test-results/hero-${width}-initial.png` });
          await hero.evaluate(el => el.getAnimations({ subtree: true }).forEach(a => { a.currentTime = a.effect.target.closest('.hero-inner') ? 1500 : 10000; }));
        }
        await hero.screenshot({ path: `test-results/hero-${width}-${state}-${reduced ? 'reduced' : 'mid'}.png` });
        const cta = hero.locator('.hero-ctas a').first();
        await cta.focus();
        await expect(cta).toBeFocused();
        const focus = await cta.evaluate(el => getComputedStyle(el).outlineStyle);
        expect(focus).not.toBe('none');
      }
      expect(errors).toEqual([]);
      await page.evaluate(() => window.scrollTo(0, document.body.scrollHeight));
      await expect(page.locator('.hero-spiritual')).toHaveClass(/hero-motion-paused/);
    });
  }
}

// Editorial QA must never invoke the legacy PWA runner's demo-content seeder.
const { defineConfig } = require('playwright/test');
const base = require('./playwright.config');

module.exports = defineConfig({
  ...base,
  testMatch: 'articles-editorial.spec.js',
  webServer: {
    ...base.webServer,
    command: 'node scripts/run-articles-e2e-server.js',
  },
});

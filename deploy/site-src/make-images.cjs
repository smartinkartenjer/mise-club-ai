// Renders the share image and PNG icons for ../site with Playwright.
const { chromium } = require('playwright');
const path = require('node:path');

const here = __dirname;
const site = path.join(here, '../site');
(async () => {
const browser = await chromium.launch();

const og = await browser.newPage({ viewport: { width: 1200, height: 630 } });
await og.goto('file://' + path.join(here, 'og.html'));
await og.evaluate(() => document.fonts.ready);
await og.screenshot({ path: path.join(site, 'og.png') });

for (const [name, size] of [['favicon.png', 32], ['apple-touch-icon.png', 180]]) {
  const p = await browser.newPage({ viewport: { width: size, height: size } });
  await p.goto('file://' + path.join(site, 'favicon.svg'));
  await p.screenshot({ path: path.join(site, name), omitBackground: true });
}
await browser.close();
})();

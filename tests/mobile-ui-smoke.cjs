const { chromium } = require('playwright');

(async () => {
  const browser = await chromium.launch({ headless: true, args: ['--no-sandbox'] });
  try {
    const page = await browser.newPage({
      viewport: { width: 390, height: 844 },
      deviceScaleFactor: 2,
      isMobile: true,
      hasTouch: true,
    });
    await page.goto('http://127.0.0.1:8765/web/index.html', { waitUntil: 'domcontentloaded' });
    await page.getByRole('heading', { name: 'NED CLIP AI' }).waitFor();
    await page.locator('.card').first().waitFor({ state: 'visible' });
    await page.getByRole('link', { name: /BUKA LOCAL AI EDITOR/i }).waitFor({ state: 'visible' });
    const layout = await page.evaluate(() => ({
      viewport: window.innerWidth,
      document: document.documentElement.scrollWidth,
      cardWidth: document.querySelector('.card').getBoundingClientRect().width,
      localEditorVisible: !!document.querySelector('a[href="./local-editor.html"]'),
    }));
    if (layout.document > layout.viewport + 1) {
      throw new Error('Mobile page has horizontal overflow: ' + JSON.stringify(layout));
    }
    if (layout.cardWidth < layout.viewport * 0.7 || !layout.localEditorVisible) {
      throw new Error('Mobile landing page controls are not laid out correctly: ' + JSON.stringify(layout));
    }
    await page.goto('http://127.0.0.1:8765/web/local-editor.html', { waitUntil: 'domcontentloaded' });
    await page.locator('#youtubeUrl').waitFor({ state: 'visible' });
    if (await page.locator('#video').count() !== 0) throw new Error('Phone video picker must not be present.');
    if (!(await page.locator('#run').isDisabled())) throw new Error('Processing must stay disabled until direct YouTube source processing exists.');
    process.stdout.write('Mobile viewport UI smoke test passed at 390x844 CSS pixels. This is browser emulation, not a physical Android test.\n');
  } finally {
    await browser.close();
  }
})().catch(error => {
  process.stderr.write((error.stack || error.message || String(error)) + '\n');
  process.exit(1);
});

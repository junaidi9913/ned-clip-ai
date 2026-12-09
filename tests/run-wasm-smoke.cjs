const { chromium } = require('playwright');

(async () => {
  const browser = await chromium.launch({ headless: true, args: ['--no-sandbox'] });
  try {
    const page = await browser.newPage();
    page.on('console', message => {
      if (message.type() === 'error') process.stderr.write('[browser] ' + message.text() + '\n');
    });
    page.on('pageerror', error => process.stderr.write('[pageerror] ' + error.message + '\n'));
    page.on('requestfailed', request => process.stderr.write('[requestfailed] ' + request.url() + ' — ' + request.failure()?.errorText + '\n'));
    await page.goto('http://127.0.0.1:8765/tests/wasm-smoke.html', { waitUntil: 'domcontentloaded' });
    await page.waitForFunction(() => window.__nedSmoke?.done === true, null, { timeout: 180000 });
    const result = await page.evaluate(() => window.__nedSmoke);
    if (!result.ok) throw new Error('FFmpeg WebAssembly browser smoke test failed: ' + result.error);
    process.stdout.write('FFmpeg WebAssembly browser MP4 overlay smoke test passed (' + result.bytes + ' bytes).\n');
  } finally {
    await browser.close();
  }
})().catch(error => {
  process.stderr.write((error.stack || error.message || String(error)) + '\n');
  process.exit(1);
});

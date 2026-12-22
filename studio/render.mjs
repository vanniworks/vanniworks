// Films a scene frame by frame in a headless browser. Every frame is the mean of many light samples.
// node studio/render.mjs <island|line|status> <width> <height> <seconds> <samples> <out> [shard/of]
import { chromium } from 'playwright-core';
import { mkdir, readFile } from 'node:fs/promises';
const [scene, w, h, seconds, samples, out, part = '1/1'] = process.argv.slice(2), [n, of] = part.split('/').map(Number), FPS = 30;
const total = Math.round(seconds * FPS), from = Math.floor((total * (n - 1)) / of), to = Math.floor((total * n) / of), gpu = process.platform === 'darwin';
const TYPES = { html: 'text/html', js: 'text/javascript', json: 'application/json', woff2: 'font/woff2' };
await mkdir(out, { recursive: true });
const browser = await chromium.launch({ channel: process.env.CHANNEL || 'chrome', args: gpu ? ['--use-angle=metal', '--enable-gpu'] : ['--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
const page = await browser.newPage({ viewport: { width: +w, height: +h }, timezoneId: 'UTC' }); page.setDefaultTimeout(180000);
page.on('pageerror', (e) => { console.error(e.message); process.exit(1); });
await page.route('http://studio.test/**', async (r) => { const p = new URL(r.request().url()).pathname, f = p.startsWith('/three/') ? `node_modules${p}` : `studio${p}`; r.fulfill({ body: await readFile(f), contentType: TYPES[f.split('.').pop()] }); });
await page.goto(`http://studio.test/scene.html?s=${scene}&n=${samples}`); await page.waitForFunction(() => window.ok);
const t0 = Date.now();
for (let i = from; i < to; i++) { await page.evaluate((t) => window.draw(t), i / FPS); await page.screenshot({ path: `${out}/${String(i).padStart(3, '0')}.png` }); }
console.log(`${scene} ${w}x${h}: frames ${from}-${to - 1}, ${Math.round((Date.now() - t0) / (to - from))} ms each`);
await browser.close();

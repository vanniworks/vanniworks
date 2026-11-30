// Renders the contributions panel's 3D city (scripts/studio/studio.js) in Chrome on the GPU
// and encodes it as WebP (assets/src/city.webp), which scripts/contrib.py embeds.
//
// usage: npm run studio                 # everything
//        npm run studio -- city 0       # preview -> $TMPDIR/city_0.png
// needs: npm i, and Python 3 with Pillow (PYTHON=... to pick one)
import { mkdtempSync, readFileSync, writeFileSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { spawnSync } from 'node:child_process';
import { chromium } from 'playwright-core';

const ROOT = new URL('..', import.meta.url).pathname;

export const JOBS = {
  // the contributions panel's city: one still, cropped, embedded by scripts/contrib.py
  // rendered at 2x the panel (sharp on retina); its box is written in panel pixels
  // frame 0 is the city, frame 1 the lava's glow (its own picture, so the panel can pulse it)
  city: { kind: 'city', w: 2560, h: 1080, scale: 2, n: 2, fps: 1, q: 90, ss: 2, crop: true,
          layers: ['assets/src/city.webp', 'assets/src/city-glow.webp'] },
};

const [only, frameArg] = process.argv.slice(2);
const names = only ? [only] : Object.keys(JOBS);

const browser = await chromium.launch({
  channel: 'chrome',
  args: ['--use-angle=metal', '--enable-gpu', '--ignore-gpu-blocklist'],
});
for (const name of names) {
  const job = JOBS[name];
  if (!job) throw new Error(`no job ${name}`);
  if (job.kind === 'city') {
    const py = spawnSync(process.env.PYTHON || 'python3', [join(ROOT, 'scripts', 'contrib.py'), 'grid'], { encoding: 'utf8' });
    job.city = JSON.parse(py.stdout);
    for (const k of ['f', 'cx', 'cy']) job.city.cam[k] *= job.scale;
  }
  const page = await browser.newPage({ viewport: { width: 400, height: 300 } });
  await page.route('http://studio.local/**', (route) => {
    const path = decodeURIComponent(new URL(route.request().url()).pathname);
    const type = path.endsWith('.html') ? 'text/html' : path.endsWith('.ttf') ? 'font/ttf' : 'text/javascript';
    route.fulfill({ body: readFileSync(`${ROOT}${path.slice(1)}`), contentType: type });
  });
  page.on('pageerror', (e) => console.error('page:', e.message));
  page.on('console', (m) => m.type() === 'error' && console.error('page:', m.text()));
  await page.goto(`http://studio.local/scripts/studio/studio.html?job=${encodeURIComponent(JSON.stringify(job))}`);
  const ready = await page.waitForFunction(() => window.ready, null, { timeout: 120000 }).then((h) => h.jsonValue());
  if (ready !== true) throw new Error(ready);

  const frames = frameArg !== undefined ? [Number(frameArg)] : [...Array(job.n).keys()];
  const dir = mkdtempSync(join(tmpdir(), `studio-${name}-`));
  const t0 = Date.now();
  for (const i of frames) {
    const url = await page.evaluate((i) => window.frame(i), i);
    writeFileSync(join(dir, `${String(i).padStart(4, '0')}.png`), Buffer.from(url.split(',')[1], 'base64'));
  }
  await page.close();
  if (frameArg !== undefined) {
    const out = join(process.env.TMPDIR || tmpdir(), `${name}_${frameArg}.png`);
    writeFileSync(out, readFileSync(join(dir, `${String(frames[0]).padStart(4, '0')}.png`)));
    console.log(out);
  } else {
    // one output per frame (layers), or one animation of all of them
    const outs = job.layers ?? [job.out ?? `assets/${name}.webp`];
    for (const [k, rel] of outs.entries()) {
      let src = dir;
      if (job.layers) {
        src = mkdtempSync(join(tmpdir(), `studio-${name}-${k}-`));
        writeFileSync(join(src, '0000.png'), readFileSync(join(dir, `${String(k).padStart(4, '0')}.png`)));
      }
      const out = join(ROOT, rel);
      const args = [join(ROOT, 'scripts', 'webp_anim.py'), src, out, String(job.fps), String(job.q ?? 72)];
      if (job.crop) args.push('crop');
      const py = spawnSync(process.env.PYTHON || 'python3', args, { stdio: 'inherit' });
      if (py.status !== 0) throw new Error('webp encode failed');
      if (job.crop && job.scale) {
        const boxFile = out.replace(/\.webp$/, '.json');
        const box = JSON.parse(readFileSync(boxFile, 'utf8'));
        for (const key of Object.keys(box)) box[key] /= job.scale;
        writeFileSync(boxFile, JSON.stringify(box));
      }
      if (job.layers) rmSync(src, { recursive: true, force: true });
    }
    console.log(`  rendered ${frames.length} frames in ${((Date.now() - t0) / 1000).toFixed(0)}s`);
  }
  if (process.env.KEEP_FRAMES) console.log('  frames kept in', dir);
  else rmSync(dir, { recursive: true, force: true });
}
await browser.close();

// Renders the scene frame-by-frame in headless Chromium and encodes an MP4.
// Usage: node render.mjs [out.mp4] [--scale 0.5] [--frames 0,60,120 --stills dir]
import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import { spawn } from 'node:child_process';
import { createRequire } from 'node:module';
const require = createRequire(import.meta.url);
let chromium;
try { ({ chromium } = require('playwright')); } catch { ({ chromium } = require('/opt/node22/lib/node_modules/playwright')); }

const ROOT = path.dirname(new URL(import.meta.url).pathname);
const args = process.argv.slice(2);
const opt = (k, d) => { const i = args.indexOf(k); return i >= 0 ? args[i + 1] : d; };
const OUT = args[0] && !args[0].startsWith('--') ? args[0] : path.join(ROOT, '..', 'out', 'braces_cgi_9x16.mp4');
const SCALE = opt('--scale', '1');
const FPS = 30, DUR = 9.0;
const STILLS = opt('--stills');
const FRAMES = opt('--frames');

const types = { '.html': 'text/html', '.js': 'text/javascript', '.mjs': 'text/javascript' };
const server = http.createServer((req, res) => {
  const p = path.join(ROOT, decodeURIComponent(req.url.split('?')[0]));
  fs.readFile(p, (e, d) => { if (e) { res.writeHead(404); res.end(); return; } res.writeHead(200, { 'Content-Type': types[path.extname(p)] || 'application/octet-stream' }); res.end(d); });
}).listen(0);
const port = server.address().port;

const browser = await chromium.launch({ args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist', '--enable-webgl'] });
const page = await browser.newPage();
page.on('console', (m) => console.log('[page]', m.text()));
page.on('pageerror', (e) => console.error('[pageerror]', e));
await page.goto(`http://localhost:${port}/index.html?scale=${SCALE}`);
await page.waitForFunction('window.READY === true', null, { timeout: 120000 });
const [W, H] = await page.evaluate('window.SIZE');

const grab = async (t) => {
  const b64 = await page.evaluate((t) => { window.renderFrame(t); return document.querySelector('canvas').toDataURL('image/png').split(',')[1]; }, t);
  return Buffer.from(b64, 'base64');
};

if (STILLS) {
  fs.mkdirSync(STILLS, { recursive: true });
  for (const f of FRAMES.split(',').map(Number)) {
    fs.writeFileSync(path.join(STILLS, `f${String(f).padStart(3, '0')}.png`), await grab(f / FPS));
    console.log('still', f);
  }
} else {
  const total = Math.round(FPS * DUR);
  const ff = spawn('ffmpeg', ['-y', '-loglevel', 'error', '-f', 'image2pipe', '-framerate', String(FPS), '-i', '-',
    '-vf', `scale=${1080}:${1920}:flags=lanczos,format=yuv420p`, '-c:v', 'libx264', '-preset', 'slow', '-crf', '14',
    '-profile:v', 'high', '-tune', 'film', '-movflags', '+faststart', OUT], { stdio: ['pipe', 'inherit', 'inherit'] });
  const t0 = Date.now();
  for (let f = 0; f < total; f++) {
    const png = await grab(f / FPS);
    if (!ff.stdin.write(png)) await new Promise((r) => ff.stdin.once('drain', r));
    if (f % 10 === 0) console.log(`frame ${f}/${total}  ${((Date.now() - t0) / 1000).toFixed(0)}s`);
  }
  ff.stdin.end();
  await new Promise((r) => ff.on('close', r));
  console.log('wrote', OUT, W + 'x' + H);
}
await browser.close();
server.close();

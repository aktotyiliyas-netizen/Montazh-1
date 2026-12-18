// Renders scene.html frame-by-frame in headless Chromium and encodes with ffmpeg.
//   node render.mjs                         -> ../out/braces_cgi.mp4 (1080x1920, 30 fps, 10 s)
//   node render.mjs --stills 0,2,4.5,7,9.9  -> frames/still_<t>.png previews
import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import { spawn } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import { chromium } from 'playwright';

const here = path.dirname(fileURLToPath(import.meta.url));
const args = process.argv.slice(2);
const opt = (k, d) => { const i = args.indexOf(k); return i >= 0 ? args[i + 1] : d; };
const FPS = +opt('--fps', 30), W = +opt('--w', 1080), H = +opt('--h', 1920);
const stills = opt('--stills', null);
const out = path.resolve(here, opt('--out', '../out/braces_cgi.mp4'));
const audio = opt('--audio', null);

const types = { '.html': 'text/html', '.js': 'text/javascript', '.mjs': 'text/javascript' };
const server = http.createServer((req, res) => {
  const p = path.join(here, decodeURIComponent(new URL(req.url, 'http://x').pathname));
  if (!p.startsWith(here) || !fs.existsSync(p) || fs.statSync(p).isDirectory()) { res.writeHead(404); return res.end(); }
  res.writeHead(200, { 'Content-Type': types[path.extname(p)] || 'application/octet-stream' });
  fs.createReadStream(p).pipe(res);
}).listen(0);
const port = server.address().port;

const browser = await chromium.launch({ args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] });
const page = await browser.newPage({ viewport: { width: W, height: H } });
page.on('console', m => { if (m.type() === 'error' || m.type() === 'warning') console.log('[page]', m.text()); });
page.on('pageerror', e => console.log('[pageerror]', e.message));
await page.goto(`http://localhost:${port}/scene.html?w=${W}&h=${H}`);
await page.waitForFunction(() => window.ready === true, null, { timeout: 180000 });
const duration = await page.evaluate(() => window.DURATION);
const canvas = await page.$('canvas');

if (stills) {
  fs.mkdirSync(path.join(here, 'frames'), { recursive: true });
  for (const t of stills.split(',').map(Number)) {
    await page.evaluate(t => window.renderAt(t), t);
    await canvas.screenshot({ path: path.join(here, 'frames', `still_${t}.png`) });
    console.log('still', t);
  }
} else {
  const frames = Math.round(duration * FPS);
  const ffArgs = ['-y', '-f', 'image2pipe', '-framerate', String(FPS), '-c:v', 'png', '-i', '-'];
  if (audio) ffArgs.push('-i', audio);
  ffArgs.push('-vf', `fade=t=in:st=0:d=0.45:color=white,format=yuv420p`,
    '-c:v', 'libx264', '-preset', 'slow', '-crf', '15', '-profile:v', 'high', '-movflags', '+faststart');
  if (audio) ffArgs.push('-c:a', 'aac', '-b:a', '192k', '-shortest');
  ffArgs.push(out);
  const ff = spawn('ffmpeg', ffArgs, { stdio: ['pipe', 'ignore', 'inherit'] });
  const t0 = Date.now();
  for (let i = 0; i < frames; i++) {
    await page.evaluate(t => window.renderAt(t), i / FPS);
    const buf = await canvas.screenshot({ type: 'png' });
    if (!ff.stdin.write(buf)) await new Promise(r => ff.stdin.once('drain', r));
    if (i % 15 === 0) console.log(`frame ${i}/${frames}  ${((Date.now() - t0) / 1000).toFixed(0)}s`);
  }
  ff.stdin.end();
  await new Promise(r => ff.on('close', r));
  console.log('wrote', out);
}
await browser.close();
server.close();

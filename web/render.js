// node render.js story.json out.mp4 [--fps 30] [--stills 3,9.5,20 --dir ./stills] [--from 0 --to 12]
const { chromium } = require('playwright');
const http = require('http'), fs = require('fs'), path = require('path'), { spawn } = require('child_process');

const args = process.argv.slice(2);
const storyPath = args[0], outPath = args[1];
const opt = (k, d) => { const i = args.indexOf('--' + k); return i >= 0 ? args[i + 1] : d; };
const FPS = +opt('fps', 30), stills = opt('stills', null), dir = opt('dir', '.');
const story = JSON.parse(fs.readFileSync(storyPath, 'utf8'));
const mime = { '.html': 'text/html', '.js': 'text/javascript', '.jpg': 'image/jpeg', '.ttf': 'font/ttf', '.json': 'application/json' };

const server = http.createServer((req, res) => {
  const f = path.join(__dirname, decodeURIComponent(req.url.split('?')[0]).replace(/^\/$/, '/index.html'));
  fs.readFile(f, (e, b) => { if (e) { res.writeHead(404); return res.end(); } res.writeHead(200, { 'Content-Type': mime[path.extname(f)] || 'application/octet-stream' }); res.end(b); });
}).listen(0, async () => {
  const port = server.address().port;
  const browser = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] });
  const page = await browser.newPage({ viewport: { width: 720, height: 1280 }, deviceScaleFactor: 1.5 });
  page.on('console', m => { if (m.type() === 'error') console.log('page:', m.text()); });
  page.on('pageerror', e => console.log('pageerror:', e.message));
  await page.goto(`http://localhost:${port}/index.html`);
  await page.evaluate(s => window.initStory(s), story);
  if (stills) {
    fs.mkdirSync(dir, { recursive: true });
    for (const t of stills.split(',').map(Number)) { await page.evaluate(x => window.renderAt(x), t); await page.screenshot({ path: path.join(dir, `s_${t}.png`) }); }
  } else {
    const t0 = +opt('from', 0), t1 = +opt('to', story.total), n = Math.floor((t1 - t0) * FPS);
    const ff = spawn('ffmpeg', ['-y', '-v', 'error', '-f', 'image2pipe', '-framerate', String(FPS), '-c:v', 'mjpeg', '-i', '-',
      '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '19', '-pix_fmt', 'yuv420p', '-r', String(FPS), outPath], { stdio: ['pipe', 'inherit', 'inherit'] });
    const t00 = Date.now();
    for (let i = 0; i < n; i++) {
      await page.evaluate(x => window.renderAt(x), t0 + i / FPS);
      const buf = await page.screenshot({ type: 'jpeg', quality: 93 });
      if (!ff.stdin.write(buf)) await new Promise(r => ff.stdin.once('drain', r));
      if (i % 60 === 0) console.log(`frame ${i}/${n}  ${((Date.now() - t00) / 1000).toFixed(0)}s`);
    }
    ff.stdin.end(); await new Promise(r => ff.on('close', r));
  }
  await browser.close(); server.close();
});

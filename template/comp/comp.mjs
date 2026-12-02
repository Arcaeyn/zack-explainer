// node comp/comp.mjs <id> <framesDir> <fps> <endcardStart> ["<tagline override>"]  -> out/<id>/<id>.silent.mp4
// Composites Zack-style captions + the brand end card (brand.json at the project root) over a rendered frame sequence.
import { chromium } from 'playwright';
import http from 'node:http'; import fs from 'node:fs'; import path from 'node:path';
import { spawn } from 'node:child_process'; import { fileURLToPath } from 'node:url';
const STUDIO = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.join(STUDIO, '..');
const brand = JSON.parse(fs.readFileSync(path.join(ROOT, 'brand.json')));
const [id, framesDir, fpsArg, ecArg, line] = process.argv.slice(2);
const fps = Number(fpsArg || 30), ecStart = Number(ecArg);
const types = { '.html': 'text/html', '.js': 'text/javascript', '.json': 'application/json', '.woff2': 'font/woff2', '.png': 'image/png' };
const server = http.createServer((req, res) => {
  const p = path.join(ROOT, decodeURIComponent(req.url.split('?')[0]));
  fs.readFile(p, (e, d) => { if (e) { res.writeHead(404); res.end(); return; } res.writeHead(200, { 'content-type': types[path.extname(p)] || 'application/octet-stream' }); res.end(d); });
}).listen(0);
const port = server.address().port;
// caption chunks: 1-4 words, break on punctuation, mostly lowercase (capital only at sentence start), punctuation dropped
const tl = JSON.parse(fs.readFileSync(path.join(ROOT, 'data', id, 'timeline.json')));
const chunks = [];
// split each line at punctuation into phrases, then split each phrase evenly into chunks of at most 4 words
for (const ln of tl.lines) {
  let phrase = [];
  const phrases = [];
  ln.words.forEach((w) => { phrase.push(w); if (/[.,?!…:;]$/.test(w.w)) { phrases.push(phrase); phrase = []; } });
  if (phrase.length) phrases.push(phrase);
  // merge a 1-word phrase into its neighbour so no caption is a lone word
  for (let i = 0; i < phrases.length; i++) {
    if (phrases[i].length === 1 && phrases.length > 1) {
      if (i > 0) { phrases[i - 1].push(...phrases[i]); phrases.splice(i, 1); i--; }
      else { phrases[1].unshift(...phrases[0]); phrases.splice(0, 1); i--; }
    }
  }
  for (const ph of phrases) {
    const n = Math.ceil(ph.length / 4);
    const size = Math.ceil(ph.length / n);
    for (let i = 0; i < ph.length; i += size) {
      let part = ph.slice(i, i + size);
      if (ph.length - (i + size) === 1) { part = ph.slice(i); i = ph.length; }
      chunks.push({ words: part, s: part[0].s, ph: chunks.length ? phrases.indexOf(ph) + 1000 * tl.lines.indexOf(ln) : 0 });
    }
  }
}
// never end a caption on a function word: push it to the start of the next chunk in the same phrase
const FN = new Set(['a', 'an', 'the', 'to', 'of', 'and', 'into', 'onto', 'up', 'at', 'that', 'you']);
for (let i = 0; i < chunks.length - 1; i++) {
  const c = chunks[i], nx = chunks[i + 1];
  while (c.words.length > 1 && FN.has(c.words[c.words.length - 1].w.toLowerCase()) && nx.ph === c.ph && nx.words.length < 4) {
    const w = c.words.pop(); nx.words.unshift(w); nx.s = w.s;
  }
}
chunks.forEach((c, i) => {
  const nx = chunks[i + 1];
  c.e = nx ? nx.s : ecStart;
  c.s = Math.max(0, c.s - 1 / fps);
  c.text = c.words.map((w) => w.w).join(' ').replace(/[.,?!…:;]/g, '').replace(/\bi\b/g, 'I');
});
const frames = fs.readdirSync(framesDir).filter((f) => f.endsWith('.png')).sort();
const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1080, height: 1920 } });
page.on('pageerror', (e) => console.log('[pageerror]', e.message));
await page.goto(`http://localhost:${port}/comp/comp.html`);
await page.evaluate(([c, e, b]) => window.setup(c, e, b), [chunks, ecStart, { ...brand, tagline: line || brand.tagline }]);
const out = path.join(ROOT, 'out', id, `${id}.silent.mp4`);
const ff = spawn('ffmpeg', ['-y', '-v', 'error', '-f', 'image2pipe', '-framerate', String(fps), '-c:v', 'png', '-i', '-', '-c:v', 'libx264', '-preset', 'slow', '-crf', '15', '-pix_fmt', 'yuv420p', out], { stdio: ['pipe', 'inherit', 'inherit'] });
const rel = path.relative(ROOT, framesDir).split(path.sep).map(encodeURIComponent).join('/');
for (let n = 0; n < frames.length; n++) {
  await page.evaluate(([s, t]) => window.frame(s, t), [`/${rel}/${frames[n]}`, n / fps]);
  const buf = await page.screenshot({ clip: { x: 0, y: 0, width: 1080, height: 1920 }, type: 'png' });
  if (!ff.stdin.write(buf)) await new Promise((r) => ff.stdin.once('drain', r));
}
ff.stdin.end(); await new Promise((r) => ff.on('close', r));
fs.writeFileSync(path.join(ROOT, 'out', id, 'captions.json'), JSON.stringify(chunks.map(({ text, s, e }) => ({ text, s, e })), null, 1));
console.log('silent ->', out, frames.length, 'frames');
await browser.close(); server.close();

// 声のファイルの頭が、livecap.mjs の録画の 何秒に 当たるかを出す（実験 33。livepanels.py の --audio-at に渡す）。
//   node partsgen/tools/ref/lipsync_at.mjs <声.wav> <録画フォルダ（--probe で録った物）>
// 録画の記録（probe.json の life.vol = 口に渡した声の大きさ）と、同じ声を ブラウザと同じ計算に通した値を、ずらしながら重ねて、
// いちばん よく重なる ずれを探す（0.005 秒きざみ）
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..', '..', '..');
const LS = await import(pathToFileURL(path.join(ROOT, 'js', 'lipsync.js')).href);
const [, , WAV, DIR] = process.argv;
if (!DIR) { console.log('使い方: lipsync_at.mjs <声.wav> <録画フォルダ>'); process.exit(1); }
const b = fs.readFileSync(WAV);
let o = 12, sr = 48000, ch = 1, data = null;
while (o < b.length) { const id = b.toString('ascii', o, o + 4), sz = b.readUInt32LE(o + 4); if (id === 'fmt ') { ch = b.readUInt16LE(o + 10); sr = b.readUInt32LE(o + 12); } if (id === 'data') { data = b.subarray(o + 8, o + 8 + sz); break; } o += 8 + sz + (sz & 1); }
const n = Math.floor(data.length / 2 / ch), x = new Float32Array(n);
for (let i = 0; i < n; i++) { let s = 0; for (let c = 0; c < ch; c++) s += data.readInt16LE((i * ch + c) * 2) / 32768; x[i] = s / ch; }
// 声のファイルの 時刻 → 口に渡す声の大きさ（applyVowels の kmVow.vol と同じ式）
const core = LS.createLipCore({ gate: 0.012, gain: 1, scale: 1.15, centers: null }, sr, 2048), off = [];
for (let t = 2048 / sr; t <= n / sr; t += 1 / 60) {
  const end = Math.floor(t * sr); for (let i = 0; i < 2048; i++) core.buf[i] = x[end - 2048 + i] || 0;
  const r = core.step(1 / 60); off.push([t, Math.pow(Math.max(r.vol, 0), 0.55) * (0.55 + 0.45 * r.voiced)]);
}
const probe = JSON.parse(fs.readFileSync(path.join(DIR, 'probe.json'), 'utf8')).filter((p) => p[1] && p[1].life).map((p) => [p[0], p[1].life.vol]);
const at = (arr, t) => { let lo = 0, hi = arr.length - 1; if (t <= arr[0][0]) return arr[0][1]; if (t >= arr[hi][0]) return arr[hi][1]; while (hi - lo > 1) { const m = (lo + hi) >> 1; if (arr[m][0] <= t) lo = m; else hi = m; } const u = (t - arr[lo][0]) / (arr[hi][0] - arr[lo][0]); return arr[lo][1] + (arr[hi][1] - arr[lo][1]) * u; };
let best = 0, bestErr = Infinity;
const t1 = probe[probe.length - 1][0];
for (let d = 0; d <= Math.max(0, t1 - 1); d += 0.005) {   // d = 声のファイルの頭の、録画の時刻
  let e = 0, c = 0;
  for (const [t, v] of off) { const tp = t + d; if (tp > t1) break; const pv = at(probe, tp); e += (pv - v) * (pv - v); c++; }
  if (c > 60 && e / c < bestErr) { bestErr = e / c; best = d; }
}
console.log(JSON.stringify({ audioAt: +best.toFixed(3), rmsErr: +Math.sqrt(bestErr).toFixed(3) }));

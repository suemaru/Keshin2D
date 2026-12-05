// 声のファイルを、ブラウザと同じ計算（js/lipsync.js → js/liplook.js → 口に渡す式）に通して、口の「見え方の数」を出す（実験 33）。
//   node partsgen/tools/ref/lipwav.mjs <声.wav> [<声.wav> …] [--tune "llVary=0.5&llPrior=0.3&llStrong=0.3"] [--ll "adapt=3&lag=0.05"]
//                                       [--demo "せりふ（ひらがな）"] [--gain 1] [--sens 1] [--frames 出力.json] [--first]
// 1 つの声ごとに、「今の作り」と「見え方の口パク」の 2 行を出す（--demo を付けると、口パクデモも 同じ物差しで 1 行）。
// 物差し:
//   crisp   はっきり度 = 見える 5 つの形のうち、いちばん強い形が 8 割以上の 時間の割合
//   change  形の変化の量（1 秒あたり）     share  見える いちばん強い形の 割合（%）    run  同じ形が続いた いちばん長い秒
//   open95  開ききり（最終の重み 0.95 以上）の 時間の割合   dips  見える開きの谷（0.1 以上）の 回数（1 秒あたり）
//   beats・fills  拍の合図・補った拍の 回数（1 秒あたり）   decRun  同じ形を 続けて選んだ いちばん長い 回数
//   bigA    「あ」が 大きく開いている（見える あ の重み 0.8 以上）時間の割合（作者: 「あ の口とか 大きく開きすぎに 感じる」）
//   openMean 話している間の 見える口の開きの 平均
//   lagMs   声（20 ミリ秒の 音の大きさ）に対する、見える口の開きの 遅れ（ミリ秒。相関が いちばん高い ずれ。録画の 道のりの 遅れは 入らない）
// 口に渡す式は js/avatar.js の applyVowels（kmVow.vol = vol^0.55 × (0.55〜1)）と keyMouthStep（v = kmVow.vol × 1.2、上限 1）・
// 口のキーの追いかけ（1 秒に 30）。口パクの整理（う → 小さく開いた口）・表情の口は 入れていない（ふだんの口・通常の表情の 見え方）
// --first: 声のファイルの 最初の声の時刻（秒）だけを出す（livepanels.py の --audio-at を 出すのに使う）
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..', '..', '..');
const LS = await import(pathToFileURL(path.join(ROOT, 'js', 'lipsync.js')).href);
const LL = await import(pathToFileURL(path.join(ROOT, 'js', 'liplook.js')).href);
const args = process.argv.slice(2);
const opt = (n, d) => { const i = args.indexOf(n); if (i < 0) return d; const v = args[i + 1]; args.splice(i, 2); return v; };
const flag = (n) => { const i = args.indexOf(n); if (i < 0) return false; args.splice(i, 1); return true; };
const TUNE = Object.fromEntries(new URLSearchParams(opt('--tune', '')).entries());
const LLQ = Object.fromEntries([...new URLSearchParams(opt('--ll', '')).entries()].map(([k, v]) => [k, +v]));
const DEMO = opt('--demo', ''), GAIN = +opt('--gain', '1'), SENS = +opt('--sens', '1'), FRAMES = opt('--frames', ''), FIRST = flag('--first');
const K = { vary: +(TUNE.llVary ?? 0), prior: +(TUNE.llPrior ?? 0), strong: +(TUNE.llStrong ?? 0.3), smooth: +(TUNE.llSmooth ?? 0.06), fast: +(TUNE.llFast ?? 1), delay: +(TUNE.llDelay ?? 0) };   // 初期値は js/avatar.js の TUNE と 同じ（実験 33b の 2 番）
const OPEN = +(TUNE.llOpen ?? 1);   // マイクの口パクの 口の開き（見え方の口パクの 行にだけ 掛ける）

function readWav(p) {
  const b = fs.readFileSync(p);
  let o = 12, fmt = null, data = null;
  while (o < b.length) {
    const id = b.toString('ascii', o, o + 4), sz = b.readUInt32LE(o + 4);
    if (id === 'fmt ') fmt = { tag: b.readUInt16LE(o + 8), ch: b.readUInt16LE(o + 10), sr: b.readUInt32LE(o + 12), bits: b.readUInt16LE(o + 22) };
    if (id === 'data') { data = b.subarray(o + 8, o + 8 + sz); break; }
    o += 8 + sz + (sz & 1);
  }
  const bps = fmt.bits / 8, n = Math.floor(data.length / bps / fmt.ch), x = new Float32Array(n);
  for (let i = 0; i < n; i++) {
    let s = 0;
    for (let c = 0; c < fmt.ch; c++) { const k = (i * fmt.ch + c) * bps; s += fmt.bits === 16 ? data.readInt16LE(k) / 32768 : fmt.tag === 3 ? data.readFloatLE(k) : data.readInt32LE(k) / 2147483648; }
    x[i] = (s / fmt.ch) * GAIN;
  }
  return { sr: fmt.sr, x };
}
const V = LS.VOWELS, DT = 1 / 60;
// 口に渡す式 → 見える 5 つの形の重み（合計 = 見える開き）
function mouth(open = 1, rate = 30) {
  const W = { a: 0, i: 0, u: 0, e: 0, o: 0 }, k = 1 - Math.exp(-rate * DT);
  return (w, vol, voiced) => {
    const kv = Math.pow(Math.max(vol, 0), 0.55) * (0.55 + 0.45 * voiced), v = Math.min(1, kv * 1.2) * open;
    const vs = V.reduce((p, q) => p + (w[q] || 0), 0);
    for (const q of V) W[q] += ((v > 0.01 && vs > 0.01 ? v * (w[q] || 0) / vs : 0) - W[q]) * k;
    return { W, v };
  };
}
function measure(name, frames, env) {   // frames: [{ W, v, beat, fill, decided, top }]
  let sp = 0, crisp = 0, change = 0, o95 = 0, bigA = 0, oSum = 0, dips = 0, runT = 0, runMax = 0, last = '', decRun = 0, decMax = 0, decLast = '', beats = 0, fills = 0;
  const share = { a: 0, i: 0, u: 0, e: 0, o: 0 }, open = frames.map((f) => V.reduce((p, q) => p + f.W[q], 0));
  let prev = null;
  frames.forEach((f, i) => {
    const tot = open[i];
    if (f.beat) beats++; if (f.fill) fills++;
    if (f.decided) { if (f.top === decLast) decRun++; else { decRun = 1; decLast = f.top; } decMax = Math.max(decMax, decRun); }
    if (tot <= 0.15) { prev = null; last = ''; runT = 0; return; }
    sp++;
    let top = 'a', tv = -1; for (const q of V) if (f.W[q] > tv) { tv = f.W[q]; top = q; }
    share[top]++;
    if (tv / tot >= 0.8) crisp++;
    if (prev) change += V.reduce((p, q) => p + Math.abs(f.W[q] / tot - prev[q]), 0);
    prev = Object.fromEntries(V.map((q) => [q, f.W[q] / tot]));
    if (f.v >= 0.95) o95++;
    if (f.W.a >= 0.8) bigA++;
    oSum += tot;
    if (top === last) runT += DT; else { runT = DT; last = top; } runMax = Math.max(runMax, runT);
    if (i >= 3 && i < frames.length - 3 && open[i] < open[i - 1] && open[i] <= open[i + 1] && Math.max(open[i - 3], open[i + 3]) - open[i] > 0.1) dips++;
  });
  const sec = sp * DT || 1;
  const r = { name, speakingSec: +sec.toFixed(2), crisp: +(crisp / (sp || 1)).toFixed(2), change: +(change / sec).toFixed(2),
    share: Object.fromEntries(V.map((q) => [q, Math.round(100 * share[q] / (sp || 1))])), run: +runMax.toFixed(2), open95: +(o95 / (sp || 1)).toFixed(2), bigA: +(bigA / (sp || 1)).toFixed(2), openMean: +(oSum / (sp || 1)).toFixed(2), dips: +(dips / sec).toFixed(2) };
  if (env) {   // 遅れ: 見える口の開き（t）と 声の大きさ（t − lag）の 相関が いちばん高い lag
    const z = (a) => { const m = a.reduce((p, q) => p + q, 0) / a.length, sd = Math.sqrt(a.reduce((p, q) => p + (q - m) ** 2, 0) / a.length) || 1; return a.map((q) => (q - m) / sd); };
    const mo = z(open), ev = z(env); let best = 0, bc = -9;
    for (let L = -12; L <= 18; L++) { let c = 0, n = 0; for (let i = Math.max(0, L); i < Math.min(mo.length, ev.length + L); i++) { c += mo[i] * ev[i - L]; n++; } c /= n || 1; if (c > bc) { bc = c; best = L; } }
    // 1/60 秒より 細かく: 山の 前後 3 点で 放物線
    const cc = (L) => { let c = 0, n = 0; for (let i = Math.max(0, L); i < Math.min(mo.length, ev.length + L); i++) { c += mo[i] * ev[i - L]; n++; } return c / (n || 1); };
    const c0 = cc(best - 1), c1 = cc(best), c2 = cc(best + 1), den = c0 - 2 * c1 + c2, frac = den < 0 ? 0.5 * (c0 - c2) / den : 0;
    r.lagMs = Math.round((best + frac) * DT * 1000);
  }
  if (frames.some((f) => f.decided)) Object.assign(r, { beats: +(beats / sec).toFixed(2), fills: +(fills / sec).toFixed(2), decRun: decMax });
  console.log(JSON.stringify(r));
  return r;
}
const dump = {};
for (const wav of args) {
  const { sr, x } = readWav(wav), nm = path.basename(wav);
  const core0 = LS.createLipCore({ gate: 0.012, gain: 1, scale: 1.15, centers: null, sens: SENS }, sr, 2048);   // --sens: マイクの感度（--gain は 声のファイルの 大きさ = マイクの 声の 大きさの 代わり）
  const core1 = LS.createLipCore({ gate: 0.012, gain: 1, scale: 1.15, centers: null, sens: SENS }, sr, 2048);
  const ll = LL.createLipLook(Object.assign({ scale: 1.15, seed: +(TUNE.seed ?? 1) }, LLQ));
  const m0 = mouth(), m1 = mouth(OPEN, 30 + 30 * Math.min(1, Math.max(0, K.fast))), f0 = [], f1 = [], env = [], unv = [];
  let first = null;
  for (let t = 2048 / sr; t <= x.length / sr; t += DT) {
    const end = Math.floor(t * sr);
    for (const c of [core0, core1]) for (let i = 0; i < 2048; i++) c.buf[i] = x[end - 2048 + i] || 0;
    const r0 = core0.step(DT);
    if (first === null && r0.vol > 0.1) first = t;
    const a = m0({ ...r0.w }, r0.vol, r0.voiced); f0.push({ W: { ...a.W }, v: a.v });
    { let q = 0; const w = Math.round(0.02 * sr); for (let i = end - w; i < end; i++) q += (x[i] || 0) ** 2; env.push(Math.log(Math.sqrt(q / w) + 1e-4)); }   // 声（20 ミリ秒）
    const r1 = core1.step(DT), o = ll.step(r1, K);
    const b = K.fast > 0 || K.delay > 0 ? m1(o.w, o.vol, o.voiced) : m1(o.w, r1.vol, r1.voiced);
    if (!r1.ok && r1.vol > 0.05) unv.push(V.reduce((p, q) => p + b.W[q], 0));   // 母音の 響きが 取れない（子音・息の音）コマの 見える開き
    f1.push({ W: { ...b.W }, v: b.v, beat: o.beat, fill: o.fill, decided: o.decided, top: o.top });
  }
  if (FIRST) { console.log(JSON.stringify({ wav: nm, firstVoice: +first.toFixed(3) })); continue; }
  measure(nm + ' 今', f0, env);
  const rr = measure(nm + ' 見え方', f1, env);
  console.log('  ↑ 子音・息の音の コマ（' + unv.length + '）の 見える開きの 平均: ' + (unv.reduce((p, q) => p + q, 0) / (unv.length || 1)).toFixed(2));
  if (FRAMES) dump[nm] = { now: f0.map((f) => f.W), look: f1.map((f) => ({ W: f.W, top: f.top, beat: f.beat, decided: f.decided })) };
}
if (DEMO) {   // 口パクデモ（js/avatar.js の buildLine・trackTalkDemo と 同じ式）
  const KANA_V = { a: 'あかさたなはまやらわがざだばぱゃぁ', i: 'いきしちにひみりぎじぢびぴぃ', u: 'うくすつぬふむゆるぐずづぶぷゅぅ', e: 'えけせてねへめれげぜでべぺぇ', o: 'おこそとのほもよろをごぞどぼぽょぉ' };
  const KANA_CLOSE = 'まみむめもばびぶべぼぱぴぷぺぽ', ss = (a, b, v) => { const t = Math.min(1, Math.max(0, (v - a) / (b - a))); return t * t * (3 - 2 * t); };
  const T = []; let t = 0, prev = 'a', n = 0;
  for (const ch of DEMO) {
    n++; const rnd = (k) => { const z = Math.sin(n * 12.9898 + k * 78.233) * 43758.5453; return z - Math.floor(z); };
    let v = null; for (const k in KANA_V) if (KANA_V[k].includes(ch)) v = k;
    if (v) { const d = 0.125 + 0.035 * rnd(1); T.push({ t0: t, t1: t + d, v, vol: 0.62 + 0.38 * rnd(2), close: KANA_CLOSE.includes(ch) }); t += d; prev = v; }
    else if (ch === 'ー' || ch === '〜') { T.push({ t0: t, t1: t + 0.2, v: prev, vol: 0.7, long: true }); t += 0.2; }
    else if (ch === 'ん') { T.push({ t0: t, t1: t + 0.12, v: 'u', vol: 0.12, long: true }); t += 0.12; }
    else if (ch === 'っ') t += 0.09;
    else if (ch === '、' || ch === ' ' || ch === '　') t += ch === '、' ? 0.28 : 0.1;
    else if (ch === '…') t += 0.3; else if (ch === '！' || ch === '？') t += 0.2; else if (ch === '。') t += 0.75;
  }
  const m = mouth(), fr = [], oh = { a: 0, i: 0, u: 0, e: 0, o: 0 };
  for (let tt = 0; tt < t + 0.4; tt += DT) {
    const s = T.find((q) => tt >= q.t0 && tt < q.t1);
    if (!s) { const a = m(oh, 0, 1); fr.push({ W: { ...a.W }, v: a.v }); continue; }
    for (const q of V) oh[q] = q === s.v ? 1 : 0;
    const xx = (tt - s.t0) / (s.t1 - s.t0); let e = s.long ? 1 : 0.55 + 0.45 * Math.sin(Math.PI * xx); if (s.close) e *= ss(0.15, 0.5, xx);
    const a = m(oh, s.vol * e, 1); fr.push({ W: { ...a.W }, v: a.v });
  }
  measure('口パクデモ', fr);
}
if (FRAMES) fs.writeFileSync(FRAMES, JSON.stringify(dump));

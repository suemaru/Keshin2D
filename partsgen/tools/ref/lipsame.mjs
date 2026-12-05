// 口パク（マイク）の計算が、変える前と同じかを確かめる（実験 33）。
//   node partsgen/tools/ref/lipsame.mjs <前の lipsync.js> <今の lipsync.js> <声.wav> [<声.wav> …]
// ブラウザの部品（マイク・AudioContext・時計）を まねた物を用意して、2 つの版の startLipSync().read() を、同じ声で 1/60 秒ごとに呼び、
// 今までの戻り値（vol・voiced・w・f1・f2）が 全コマ ぴったり 同じかを比べる。違えば、最初に違ったコマを出す。
// 前の版は `git show <コミット>:js/lipsync.js > 前.mjs` で取り出す（拡張子は .mjs に）
import fs from 'node:fs';
import { pathToFileURL } from 'node:url';
const [, , OLD, NEW, ...WAVS] = process.argv;
if (!WAVS.length) { console.log('使い方: lipsame.mjs <前の lipsync.js> <今の lipsync.js> <声.wav> …'); process.exit(1); }

export function readWav(p) {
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
    x[i] = s / fmt.ch;
  }
  return { sr: fmt.sr, x };
}

// ブラウザの まね: 時計（performance.now）・マイク・AudioContext・AnalyserNode
let now = 0, src = null, SR = 48000;
Object.defineProperty(globalThis, 'performance', { value: { now: () => now }, configurable: true, writable: true });
Object.defineProperty(globalThis, 'navigator', { value: { mediaDevices: { getUserMedia: async () => ({ getTracks: () => [] }) } }, configurable: true, writable: true });
globalThis.AudioContext = class {
  constructor() { this.sampleRate = SR; }
  createAnalyser() { return { fftSize: 2048, smoothingTimeConstant: 0, getFloatTimeDomainData(b) { const end = Math.floor((now / 1000) * SR); for (let i = 0; i < b.length; i++) b[i] = src[end - b.length + i] || 0; } }; }
  createMediaStreamSource() { return { connect() {} }; }
  close() {}
};
const A = await import(pathToFileURL(OLD).href), B = await import(pathToFileURL(NEW).href);
let allSame = true;
for (const wav of WAVS) {
  const w = readWav(wav); src = w.x; SR = w.sr;
  now = 0;
  const set = () => ({ gate: 0.012, gain: 1, scale: 1.15, centers: null });
  const la = await A.startLipSync(set()), lb = await B.startLipSync(set());
  let frames = 0, diff = null;
  const keys = ['vol', 'voiced', 'f1', 'f2'];
  for (let t = 2048 / SR; t <= src.length / SR; t += 1 / 60) {
    now = t * 1000;
    const ra = la.read(), rb = lb.read();
    frames++;
    for (const k of keys) if (ra[k] !== rb[k]) { diff = diff || { frame: frames, t: +t.toFixed(3), key: k, a: ra[k], b: rb[k] }; }
    for (const v of ['a', 'i', 'u', 'e', 'o']) if (ra.w[v] !== rb.w[v]) { diff = diff || { frame: frames, t: +t.toFixed(3), key: 'w.' + v, a: ra.w[v], b: rb.w[v] }; }
  }
  if (diff) allSame = false;
  console.log((diff ? 'NG ' : 'ok ') + wav.split(/[\\/]/).pop() + `  ${frames} コマ` + (diff ? '  最初に違ったコマ: ' + JSON.stringify(diff) : '  全コマ 同じ（vol・voiced・w・f1・f2）'));
}
process.exit(allSame ? 0 : 1);

// 台本（音声ファイルと表情の並び）から、キャラが話している絵を、1 コマずつ書き出す（動画の素材。背景は透過の PNG）。
//   node tools/render_talk.mjs <モデル名> <台本.json> <出力フォルダ> [--fps 30] [--width 1080] [--height 960] [--lip-lead 0.08] [--q "URL に足す指定"]
//
// 実際の時間では動かさない。ページを ?offline=1 で開き、1 コマずつ「その時刻へ進めて、描いて、絵を受け取る」ので、
// PC の速さに関係なく、決めたコマ数どおりの絵になり、音と口がずれない（口は、音声の波形の、その時刻の所を解析して動かす。js/lipsync.js）。
//
// 台本.json:
//   { "lead": 0.4,            最初の台詞の前の間（秒。省略で 0.4）
//     "gap": 0.25,            台詞と台詞の間（秒。省略で 0.25）
//     "tail": 0.8,            最後の台詞のあとの間（秒。省略で 0.8）
//     "lines": [ { "audio": "line-01.wav",   音声（台本.json のあるフォルダからの相対パス。WAV・mp3 など、ブラウザが読める物）
//                  "text": "字幕にする文",     そのまま timeline.json に写す（この道具は使わない）
//                  "exp": "にこ",             その台詞の間の表情（モデルにある表情の名前。省略で 通常）。
//                                             台詞の途中で替えるときは [[0, "通常"], [5.2, "笑顔"]]（台詞の頭からの秒, 表情）
//                  "look": [0.1, -0.05],      見る先（−1〜1。省略で、まん中）
//                  "phys": { "ahoge": [[0, 0], [1.2, 18]] },   揺れ物（モデルの physics の id）を、単独で動かす: 台詞の頭からの秒, 止まる向き（度。＋で時計回り）。
//                                             ばねが運ぶので、ぴょこんと弾んで向きが変わる。次の台詞で書かなければ、0 に戻る
//                  "kick": { "ahoge": [[0.4, 3], [2.0, -3]] } } ]   その時刻に、1 回はじく（ラジアン毎秒。ぴくっと動いて、もとへ戻る） }
//
// 出力: <出力フォルダ>/f00000.png …（透過の絵）と timeline.json（fps・コマ数・台詞ごとの開始と終了の秒）。
//       音声をつないだ 1 本（narration.wav）は、ffmpeg があれば作る（無ければ、作らずに知らせる）。
import { spawn, spawnSync } from 'node:child_process';
import { createServer } from 'node:http';
import { readFile, mkdir, writeFile, rm } from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { closeChrome, CHROME, profDir, CHROME_FLAGS, RENDER_FLAGS, lowPriority } from '../partsgen/tools/chromeclose.mjs';
lowPriority();

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const args = process.argv.slice(2);
const opt = (n, d) => { const i = args.indexOf(n); if (i < 0) return d; const v = args[i + 1]; args.splice(i, 2); return v; };
const FPS = +opt('--fps', 30), W = +opt('--width', 1080), H = +opt('--height', 960), extraQ = opt('--q', '');
// 口は、声より少し遅れて動く（解析の窓 43 ミリ秒と、値のならしのぶん。測ると、2〜3 コマ = 70〜100 ミリ秒）。そのぶん、音声を先読みして打ち消す
const LIP_LEAD = +opt('--lip-lead', 0.08);
const [model, scriptPath, outDir] = args;
if (!outDir) { console.log('使い方: node tools/render_talk.mjs <モデル名> <台本.json> <出力フォルダ> [--fps 30] [--width 1080] [--height 960] [--q "…"]'); process.exit(1); }
if (!CHROME) { console.log('NG Chrome / Edge が見つかりません'); process.exit(1); }
const script = JSON.parse(await readFile(scriptPath, 'utf8'));
const scriptDir = path.dirname(path.resolve(scriptPath));
const lead = script.lead ?? 0.4, gap = script.gap ?? 0.25, tail = script.tail ?? 0.8;
await rm(outDir, { recursive: true, force: true }); await mkdir(outDir, { recursive: true });
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

const TYPES = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript', '.mjs': 'text/javascript', '.json': 'application/json', '.png': 'image/png', '.wasm': 'application/wasm',
  '.wav': 'audio/wav', '.mp3': 'audio/mpeg', '.ogg': 'audio/ogg', '.opus': 'audio/ogg', '.m4a': 'audio/mp4' };
// リポジトリの中身と、台本のフォルダ（/__script/ の下）だけを配る
const server = createServer(async (req, res) => {
  try {
    const u = decodeURIComponent(new URL(req.url, 'http://x').pathname);
    const base = u.startsWith('/__script/') ? scriptDir : ROOT;
    const p = path.join(base, u.startsWith('/__script/') ? u.slice('/__script/'.length) : u);
    if (!p.startsWith(base)) throw new Error('outside');
    res.writeHead(200, { 'Content-Type': TYPES[path.extname(p)] || 'application/octet-stream', 'Cache-Control': 'no-store' }); res.end(await readFile(p));
  } catch (e) { res.writeHead(404); res.end(); }
});
await new Promise((r) => server.listen(0, '127.0.0.1', r));
const port = server.address().port;

const chrome = spawn(CHROME, ['--headless=new', ...CHROME_FLAGS, ...RENDER_FLAGS, '--hide-scrollbars', `--window-size=${W},${H}`,
  '--remote-debugging-port=0', '--user-data-dir=' + profDir('rendertalk'), 'about:blank'], { stdio: ['ignore', 'ignore', 'pipe'] });
let ws = null, browserWs = '';
const finish = async (code) => { try { if (ws) ws.close(); } catch (e) { /* 閉じられなくてもよい */ } server.close(); await closeChrome(chrome, browserWs); process.exit(code); };
const wsUrl = browserWs = await new Promise((resolve, reject) => {
  let buf = ''; const t = setTimeout(() => reject(new Error('Chrome が起動しません')), 20000);
  chrome.stderr.on('data', (d) => { buf += d; const m = buf.match(/DevTools listening on (ws:\/\/\S+)/); if (m) { clearTimeout(t); resolve(m[1]); } });
}).catch((e) => { console.log('NG ' + e.message); return null; });
if (!wsUrl) await finish(1);
const base = wsUrl.replace('ws://', 'http://').replace(/\/devtools\/.*/, '');
const tabs = await (await fetch(base + '/json')).json();
ws = new WebSocket(tabs.find((t) => t.type === 'page').webSocketDebuggerUrl);
await new Promise((r) => { ws.onopen = r; });
let seq = 0; const wait = new Map();
ws.onmessage = (ev) => { const m = JSON.parse(ev.data); if (m.id && wait.has(m.id)) { wait.get(m.id)(m); wait.delete(m.id); } };
const cdp = (method, params = {}) => new Promise((resolve, reject) => {
  const id = ++seq; const t = setTimeout(() => { wait.delete(id); reject(new Error('応答なし: ' + method)); }, 60000);
  wait.set(id, (m) => { clearTimeout(t); m.error ? reject(new Error(m.error.message)) : resolve(m.result); });
  ws.send(JSON.stringify({ id, method, params }));
});
const ev = async (expr) => {
  const r = await cdp('Runtime.evaluate', { expression: expr, returnByValue: true, awaitPromise: true });
  if (r.exceptionDetails) throw new Error((r.exceptionDetails.exception && r.exceptionDetails.exception.description) || r.exceptionDetails.text);
  return r.result.value;
};

try {
  await cdp('Page.enable'); await cdp('Runtime.enable');
  await cdp('Emulation.setDeviceMetricsOverride', { width: W, height: H, deviceScaleFactor: 1, mobile: false });
  await cdp('Page.navigate', { url: `http://127.0.0.1:${port}/index.html?model=${encodeURIComponent(model)}&ui=0&bg=transparent&mode=mouse&offline=1${extraQ ? '&' + extraQ : ''}` });
  for (let i = 0; i < 300 && !(await ev('!!(window.__ready && window.__offline)')); i++) await sleep(100);
  if (!(await ev('!!window.__offline'))) throw new Error('ページが、書き出しの入り口（?offline=1）を出しません');
  await sleep(800);   // 絵の読み込みを待つ

  // 台詞ごとの長さを、ページで読んで、時間割を作る
  const lines = [];
  let t = lead;
  for (const [i, l] of script.lines.entries()) {
    const dur = await ev(`window.__offline.audio(${JSON.stringify('/__script/' + l.audio)})`);
    lines.push({ i, audio: l.audio, text: l.text || '', exps: Array.isArray(l.exp) ? l.exp : [[0, l.exp || '通常']], look: l.look || [0, 0], phys: l.phys || {}, kick: l.kick || {}, start: +t.toFixed(4), end: +(t + dur).toFixed(4), dur: +dur.toFixed(4) });
    t += dur + gap;
  }
  const total = t - gap + tail, nFrames = Math.ceil(total * FPS);
  console.log(`台詞 ${lines.length} 行  全体 ${total.toFixed(2)} 秒  ${nFrames} コマ（${FPS} コマ/秒・${W}×${H}）`);

  // 最初の 1.5 秒ぶんを、絵を残さずに進める（ばね・まばたきを、落ち着いた所から始める）
  let ms = 0;
  const dt = 1 / FPS;
  for (let k = 0; k < Math.round(1.5 * FPS); k++) { ms += 1000 * dt; await ev(`(window.__offline.frame(${ms}, ${dt}), 0)`); }
  const ms0 = ms;
  let cur = -1, loaded = -1, curExp = '';
  const physIds = [...new Set(script.lines.flatMap((l) => [...Object.keys(l.phys || {}), ...Object.keys(l.kick || {})]))], physCur = {}, kicked = new Set();
  const t0 = Date.now();
  for (let f = 0; f < nFrames; f++) {
    const tt = f / FPS;
    // 今の台詞（始まりの少し前から、表情と視線を切り替える。口は、台詞の間だけ）
    let li = -1;
    for (const l of lines) if (tt >= l.start - 0.15) li = l.i;
    if (li !== cur && li >= 0) { cur = li; await ev(`window.__offline.look(${+lines[li].look[0]}, ${+lines[li].look[1]})`); }
    if (li >= 0) {
      // 表情: その台詞の中の時刻（秒）ごとに切り替えられる（"exp": [[0, "通常"], [5.2, "笑顔"]]）
      const l = lines[li];
      let want = l.exps[0][1];
      for (const [at, name] of l.exps) if (tt - l.start >= at) want = name;
      if (want !== curExp) {
        curExp = want;
        const got = await ev(`window.__offline.expr(${JSON.stringify(want)})`);
        if (got !== want) console.log(`注意: ${li + 1} 行目の表情「${want}」が、モデルにありません（「${got}」のまま）`);
      }
    }
    // 揺れ物を単独で動かす（"phys"・"kick"）
    for (const id of physIds) {
      let want = 0;
      if (li >= 0) for (const [at, deg] of lines[li].phys[id] || []) if (tt - lines[li].start >= at) want = deg;
      if (want !== (physCur[id] || 0)) {
        physCur[id] = want;
        if (!(await ev(`window.__offline.phys(${JSON.stringify(id)}, ${+want}, 0)`))) console.log(`注意: 揺れ物「${id}」が、モデルにありません`);
      }
      if (li >= 0) for (const [k, [at, v]] of (lines[li].kick[id] || []).entries()) {
        const key = li + ':' + id + ':' + k;
        if (tt - lines[li].start >= at && !kicked.has(key)) { kicked.add(key); await ev(`window.__offline.phys(${JSON.stringify(id)}, null, ${+v})`); }
      }
    }
    const l = li >= 0 ? lines[li] : null;
    if (l && loaded !== li && tt >= l.start - 0.05 - LIP_LEAD) { await ev(`window.__offline.audio(${JSON.stringify('/__script/' + l.audio)})`); loaded = li; }
    await ev(`window.__offline.at(${l && loaded === li ? (tt - l.start + LIP_LEAD).toFixed(4) : -1})`);
    ms = ms0 + 1000 * (f + 1) * dt;
    const url = await ev(`window.__offline.frame(${ms}, ${dt})`);
    await writeFile(path.join(outDir, 'f' + String(f).padStart(5, '0') + '.png'), Buffer.from(url.slice(url.indexOf(',') + 1), 'base64'));
    if (f % 150 === 149) console.log(`  ${f + 1} / ${nFrames} コマ（${((Date.now() - t0) / 1000).toFixed(0)} 秒）`);
  }
  await writeFile(path.join(outDir, 'timeline.json'), JSON.stringify({ model, fps: FPS, width: W, height: H, frames: nFrames, duration: +total.toFixed(4), lines }, null, 1));

  // 音声を、時間割どおりに 1 本につなぐ（ffmpeg があれば）
  const ff = spawnSync('ffmpeg', ['-version'], { stdio: 'ignore' });
  if (ff.status === 0) {
    const a = ['-v', 'error', '-y'];
    for (const l of lines) a.push('-i', path.join(scriptDir, l.audio));
    const fc = lines.map((l, i) => `[${i}:a]aresample=48000,aformat=channel_layouts=mono,adelay=${Math.round(l.start * 1000)}:all=1[a${i}]`).join(';')
      + ';' + lines.map((l, i) => `[a${i}]`).join('') + `amix=inputs=${lines.length}:normalize=0,apad=whole_dur=${total.toFixed(3)}[out]`;
    a.push('-filter_complex', fc, '-map', '[out]', '-ar', '48000', '-c:a', 'pcm_s16le', path.join(outDir, 'narration.wav'));
    const r = spawnSync('ffmpeg', a, { stdio: ['ignore', 'inherit', 'inherit'] });
    console.log(r.status === 0 ? '音声: ' + path.join(outDir, 'narration.wav') : 'NG 音声をつなげませんでした');
  } else console.log('ffmpeg が無いので、音声はつないでいません（timeline.json の start のとおりに並べてください）');
  console.log(`done: ${outDir}  ${nFrames} コマ  ${((Date.now() - t0) / 1000).toFixed(0)} 秒`);
  await finish(0);
} catch (e) {
  console.log('NG ' + (e && e.message ? e.message : e));
  await finish(1);
}

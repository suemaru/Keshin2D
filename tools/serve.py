# -*- coding: utf-8 -*-
"""Keshin2D をブラウザで開く（start.bat・start.sh が使う。Python 3.8 以上の標準ライブラリだけで動く）。

  python tools/serve.py [--model 名前] [--port 番号] [--no-browser] [--query "URL に足す指定"]

- このフォルダを http://127.0.0.1:<番号>/ で配り、ブラウザで index.html?model=<名前> を開く。
- 番号（既定 8770）が使われていれば、空いている番号を探す（最大 20 個先まで）。
- ブラウザは Google Chrome があれば Chrome、無ければ既定のブラウザ。
- ブラウザにキャッシュさせない（Cache-Control: no-store）。python -m http.server のままだと、
  エンジンの js を直しても、ブラウザが前の版を使い続けることがある。
- 止めるとき: この窓で Ctrl+C を押すか、窓を閉じる。
- 合図の入口: 配信中の画面（OBS のブラウザソースなど。URL に cue=1）へ、外から 手・演技・表情・歌を 送る。
    GET /cue?c=<合図>  … 合図を 1 つ送る（操作用のページ remote.html・ストリームデッキ・AI の道具から）。返事は「ok <届いた画面の数>」
    GET /events         … 画面（cue=1）が 聞き続ける（Server-Sent Events。ブラウザに 最初からある仕組み）
  合図の書き方: hand:wave・act:gekido・expr:笑顔・sing:on|off|toggle・tap・bpm:120（英数字・かな・漢字と : _ . - だけ。40 文字まで）
  --lan を付けると、同じ LAN の スマートフォンからも 開ける（このフォルダの中身を LAN に 配るので、家の中の ネットワークだけで 使う）
"""
import argparse, errno, functools, http.server, json, os, re, shutil, subprocess, sys, threading, urllib.parse, webbrowser

import socket

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ADDR_IN_USE = {errno.EADDRINUSE, 10013, 10048}   # 10048 / 10013: Windows の「使われている」「使えない」


class Server(http.server.ThreadingHTTPServer):
    # Windows の SO_REUSEADDR は、ほかの処理が使っているポートにも重ねて結び付けてしまう（空いている番号へ移れない）。
    # Windows では、そのポートを 1 つの処理だけが使う指定（SO_EXCLUSIVEADDRUSE）にする
    allow_reuse_address = sys.platform != "win32"
    daemon_threads = True

    def server_bind(self):
        if sys.platform == "win32" and hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()


# 合図の入口（実験 44）: 送られた合図を、聞いている画面（/events）へ 配る
CUE_OK = re.compile(r"^[0-9A-Za-z_:.\-\u3040-\u30ff\u4e00-\u9fff\u03c9]{1,40}$")   # \u03c9 = ω（表情の名前）


class Cues:
    def __init__(self):
        self.cv = threading.Condition()
        self.seq = 0
        self.last = []      # (番号, 合図) の 新しい 50 個
        self.listen = 0     # 聞いている画面の数

    def push(self, c):
        with self.cv:
            self.seq += 1
            self.last = (self.last + [(self.seq, c)])[-50:]
            self.cv.notify_all()
            return self.listen

    def wait(self, after, timeout):
        with self.cv:
            self.cv.wait_for(lambda: self.seq > after, timeout)
            return [x for x in self.last if x[0] > after]


CUES = Cues()


class NoStore(http.server.SimpleHTTPRequestHandler):
    extensions_map = {**http.server.SimpleHTTPRequestHandler.extensions_map,
                      ".js": "text/javascript", ".mjs": "text/javascript", ".json": "application/json",
                      ".wasm": "application/wasm", ".task": "application/octet-stream", ".map": "application/json",
                      ".webm": "video/webm", ".mp4": "video/mp4"}   # 実験 50: 演技「ひょこっ＋動画」の 動画（clips/）

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def do_GET(self):
        path, _, qs = self.path.partition("?")
        if path == "/cue":       # 合図を 1 つ受ける（実験 44）
            c = urllib.parse.parse_qs(qs).get("c", [""])[0].strip()
            if not CUE_OK.match(c):
                return self.reply(400, "合図の書き方が違います（例: hand:wave・act:gekido・expr:笑顔・sing:toggle）\n")
            n = CUES.push(c)
            print("合図: %s（届いた画面 %d）" % (c, n))
            return self.reply(200, "ok %d\n" % n)
        if path == "/events":    # 画面が 聞き続ける（Server-Sent Events）
            return self.events()
        # モデルの一覧（画面の、モデルを選ぶ欄が読む）は、models/ の中を見て、そのつど作る（自分で作ったモデルも、一覧に出る）
        if self.path.split("?", 1)[0] == "/models/index.json":
            body = json.dumps({"models": list_models()}, ensure_ascii=False).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        super().do_GET()

    def reply(self, code, text):
        body = text.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def events(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.end_headers()
        with CUES.cv:
            seen = CUES.seq   # 聞きはじめる前の 合図は 送らない
            CUES.listen += 1
        try:
            self.wfile.write(b"retry: 2000\n\n")
            self.wfile.flush()
            while True:
                got = CUES.wait(seen, 15)
                if got:
                    for n, c in got:
                        self.wfile.write(("id: %d\ndata: %s\n\n" % (n, c)).encode("utf-8"))
                    seen = got[-1][0]
                else:
                    self.wfile.write(b": ping\n\n")   # つながりを 保つ（15 秒ごと）
                self.wfile.flush()
        except OSError:   # 画面を 閉じた（BrokenPipe・ConnectionReset など）
            pass
        finally:
            with CUES.cv:
                CUES.listen -= 1

    def log_message(self, fmt, *args):   # 1 回ごとの記録は出さない（失敗だけ出す）
        if len(args) > 1 and str(args[1])[:1] in "45":
            sys.stderr.write("  %s %s\n" % (args[1], args[0]))


def list_models():
    """モデルの一覧 [{"name": フォルダ名, "label": 表示名}, …]。
    models/index.json（同梱のモデルの並びと表示名。このサーバーを使わない置き方 = GitHub Pages などでは、このファイルがそのまま読まれる）に、
    models/ の中にある、ほかのモデル（model.json のあるフォルダ）を、名前の順で足す"""
    models = os.path.join(ROOT, "models")
    have = lambda name: os.path.isfile(os.path.join(models, name, "model.json"))
    out = []
    try:
        with open(os.path.join(models, "index.json"), encoding="utf-8") as f:
            for m in json.load(f).get("models", []):
                if isinstance(m, dict) and isinstance(m.get("name"), str) and have(m["name"]):
                    out.append(m)
    except (OSError, ValueError, AttributeError):
        pass   # 一覧のファイルが無い・読めないときは、フォルダを見た結果だけ
    seen = {m["name"] for m in out}
    if os.path.isdir(models):
        out += [{"name": d} for d in sorted(os.listdir(models)) if d not in seen and have(d)]
    return out


def find_chrome():
    """Google Chrome の起動のしかた（見つからなければ None）"""
    if sys.platform == "win32":
        for base in (os.environ.get("ProgramFiles"), os.environ.get("ProgramFiles(x86)"), os.environ.get("LOCALAPPDATA")):
            if base:
                p = os.path.join(base, "Google", "Chrome", "Application", "chrome.exe")
                if os.path.isfile(p):
                    return [p]
    elif sys.platform == "darwin":
        if os.path.isdir("/Applications/Google Chrome.app"):
            return ["open", "-a", "Google Chrome"]
    else:
        for name in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser"):
            p = shutil.which(name)
            if p:
                return [p]
    return None


def open_browser(url):
    chrome = find_chrome()
    if chrome:
        try:
            subprocess.Popen(chrome + [url], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return "Google Chrome"
        except OSError:
            pass
    webbrowser.open(url)
    return "既定のブラウザ"


def bind(port, host="127.0.0.1"):
    handler = functools.partial(NoStore, directory=ROOT)
    for p in range(port, port + 21):
        try:
            return Server((host, p), handler)
        except OSError as e:
            if e.errno not in ADDR_IN_USE and getattr(e, "winerror", None) not in ADDR_IN_USE:
                raise
    sys.exit("ポート %d〜%d が、どれも使われています。--port で別の番号を指定してください。" % (port, port + 20))


def main():
    for f in (sys.stdout, sys.stderr):
        try:
            f.reconfigure(encoding="utf-8", line_buffering=True)   # 窓の外へ出したときも、すぐ・文字化けせずに出す
        except (AttributeError, ValueError):
            pass
    ap = argparse.ArgumentParser(description="Keshin2D をブラウザで開く")
    ap.add_argument("--model", default="kurage02", help="開くモデル（models/ の中のフォルダ名。既定 kurage02）")
    ap.add_argument("--port", type=int, default=8770, help="使うポートの番号（既定 8770。使われていれば次の番号）")
    ap.add_argument("--query", default="hair=1", help="URL に足す指定（既定 hair=1）")
    ap.add_argument("--no-browser", action="store_true", help="ブラウザを開かない")
    ap.add_argument("--lan", action="store_true", help="同じ LAN の スマートフォンからも 開けるようにする（合図の 操作用のページ remote.html を スマートフォンで 使うとき。家の中の ネットワークだけで）")
    o = ap.parse_args()

    models = os.path.join(ROOT, "models")
    if not os.path.isfile(os.path.join(models, o.model, "model.json")):
        have = sorted(d for d in os.listdir(models) if os.path.isfile(os.path.join(models, d, "model.json"))) if os.path.isdir(models) else []
        sys.exit("モデル「%s」がありません（models/%s/model.json）。あるモデル: %s" % (o.model, o.model, ", ".join(have) or "なし"))

    srv = bind(o.port, "0.0.0.0" if o.lan else "127.0.0.1")
    port = srv.server_address[1]
    url = "http://127.0.0.1:%d/index.html?model=%s%s" % (port, o.model, ("&" + o.query) if o.query else "")
    print("Keshin2D を配っています: " + url)
    if os.path.isfile(os.path.join(ROOT, "remote.html")):
        print("合図の 操作用のページ: http://127.0.0.1:%d/remote.html（画面の URL に cue=1 が あるとき、ボタンで 手・演技・表情・歌を 出せる）" % port)
    if o.lan:
        try:   # 自分の LAN の番号を 知るだけ（何も 送らない）
            s_ = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s_.connect(("192.0.2.1", 9))
            ip = s_.getsockname()[0]
            s_.close()
            print("  スマートフォンからは: http://%s:%d/remote.html（同じ LAN の中だけ）" % (ip, port))
        except OSError:
            pass
    if not o.no_browser:
        threading.Timer(0.3, lambda: print("  " + open_browser(url) + " で開きました")).start()
    print("止めるとき: この窓で Ctrl+C を押すか、窓を閉じてください。")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\n止めました。")
    finally:
        srv.server_close()


if __name__ == "__main__":
    main()

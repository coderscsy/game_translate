# -*- coding: utf-8 -*-
"""XUnity.AutoTranslator CustomTranslate -> 本地大模型(Mac) 适配器。
XUAT 以 GET /translate?from=en&to=zh-Hans&text=... 请求，仅需返回译文字符串。
本 shim 把 text 发给 Mac 的 OpenAI 兼容后端翻成简体中文并回传。纯标准库，任何 Python 可跑。

用法:  python xuat_llm_shim.py [port]      (默认端口 4404)
游戏运行时保持本窗口开启即可；译文会即时打印，并由 XUAT 写入可编辑缓存。
"""
import http.server, urllib.parse, urllib.request, json, sys, threading

import os
# 后端地址 / 模型 / 密钥通过环境变量配置，避免把私有地址写死进仓库。
BACKEND = os.environ.get("MODEL_BACKEND", "http://127.0.0.1:8000/v1/chat/completions")
MODEL   = os.environ.get("MODEL_NAME", "your-model-name")
KEY     = os.environ.get("MODEL_KEY", "no-key")
SYS = ("You are a video-game UI translator. Translate the user's text from English into "
       "Simplified Chinese. Output ONLY the translation - no quotes, no notes, no pinyin. "
       "Keep it concise and natural for an on-screen game UI. Preserve bracketed tokens like "
       "[x], placeholders, numbers and punctuation/symbols exactly.")

_cache = {}
_lock = threading.Lock()

def translate(text):
    with _lock:
        if text in _cache:
            return _cache[text]
    body = json.dumps({
        "model": MODEL, "temperature": 0.3,
        "messages": [{"role": "system", "content": SYS},
                     {"role": "user", "content": text}],
    }).encode("utf-8")
    req = urllib.request.Request(BACKEND, data=body,
            headers={"Content-Type": "application/json", "Authorization": "Bearer " + KEY})
    with urllib.request.urlopen(req, timeout=60) as r:
        out = json.load(r)["choices"][0]["message"]["content"].strip()
    # 去掉模型可能加的首尾引号
    if len(out) >= 2 and out[0] in "「\"'“" and out[-1] in "」\"'”":
        out = out[1:-1].strip()
    with _lock:
        _cache[text] = out
    return out

class H(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        u = urllib.parse.urlparse(self.path)
        if u.path != "/translate":
            self.send_error(404); return
        q = urllib.parse.parse_qs(u.query)
        text = (q.get("text") or [""])[0]
        if not text.strip():
            self._send(""); return
        try:
            t = translate(text)
            print(f"  {text!r} -> {t!r}", flush=True)
            self._send(t)
        except Exception as e:
            print(f"  ERROR translating {text!r}: {e}", flush=True)
            self.send_error(500)
    def _send(self, s):
        b = s.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)
    def log_message(self, *a):  # 静音默认访问日志
        pass

if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 4404
    print(f"[shim] XUAT->LLM on http://127.0.0.1:{port}/translate  model={MODEL}", flush=True)
    http.server.ThreadingHTTPServer(("127.0.0.1", port), H).serve_forever()

#!/usr/bin/env python3
"""打开本机 Edge，让你手动登录 ODDBA，登录成功后自动把 Cookie 存到本地。

用法:
  python scripts/oddba_login.py
  python scripts/oddba_login.py --timeout 600

登录成功后生成：
  data/oddba_cookie.txt        （一行 Cookie，勿外传）

之后抓取时带上：
  python scripts/fetch_oddba.py --cookie-file data/oddba_cookie.txt
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
COOKIE_FILE = DATA / "oddba_cookie.txt"
PROFILE = ROOT / "cache" / "edge-oddba-profile"
PORT = 9347
BASE = "https://sns.oddba.cn"

EDGE_CANDIDATES = [
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
]


def find_edge() -> str:
    for p in EDGE_CANDIDATES:
        if os.path.exists(p):
            return p
    raise SystemExit("找不到 Edge，请把 msedge.exe 路径写进脚本 EDGE_CANDIDATES")


def http_json(path: str) -> dict:
    with urllib.request.urlopen(f"http://127.0.0.1:{PORT}{path}", timeout=5) as r:
        return json.loads(r.read().decode())


def main() -> None:
    ap = argparse.ArgumentParser(description="登录 ODDBA 并导出 Cookie")
    ap.add_argument("--timeout", type=int, default=600, help="等待登录的秒数，默认 600")
    args = ap.parse_args()

    PROFILE.mkdir(parents=True, exist_ok=True)
    edge = find_edge()
    proc = subprocess.Popen([
        edge, f"--remote-debugging-port={PORT}",
        f"--user-data-dir={PROFILE}",
        "--window-size=1200,900", "--no-first-run",
        BASE + "/",
    ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    try:
        target = None
        for _ in range(40):
            try:
                pages = [t for t in http_json("/json/list") if t.get("type") == "page"]
                if pages:
                    target = pages[0]
                    break
            except Exception:
                time.sleep(0.5)
        if not target:
            print("无法连接到 Edge 调试端口，请重试"); return

        import websocket
        ws = websocket.create_connection(target["webSocketDebuggerUrl"], timeout=20)
        _id = [0]

        def cmd(method: str, params: dict | None = None) -> dict:
            _id[0] += 1
            ws.send(json.dumps({"id": _id[0], "method": method, "params": params or {}}))
            while True:
                msg = json.loads(ws.recv())
                if msg.get("id") == _id[0]:
                    return msg.get("result", {})

        print("浏览器已打开 https://sns.oddba.cn/")
        cmd("Network.enable")
        print("请在窗口里手动登录（扫码/账号密码均可），登录成功后脚本会自动继续……")

        deadline = time.time() + args.timeout
        logged_in = False
        while time.time() < deadline:
            time.sleep(2)
            r = cmd("Runtime.evaluate", {
                "expression": "fetch('/api/pc/header/index',{method:'POST',headers:{'Content-Type':'application/x-www-form-urlencoded'},body:''}).then(r=>r.json()).then(d=>!!(d&&d.data&&d.data.is_login)).catch(()=>false)",
                "awaitPromise": True,
                "returnByValue": True,
            })
            if (r.get("result") or {}).get("value"):
                logged_in = True
                break
        if not logged_in:
            print("等待超时，未检测到登录。可以重新运行本脚本。"); return

        cookies = cmd("Network.getAllCookies").get("cookies") or []
        picked = [c for c in cookies if "oddba.cn" in (c.get("domain") or "")]
        if not picked:
            print("登录成功但没拿到 Cookie，请重试"); return
        jar = "; ".join(f"{c['name']}={c['value']}" for c in picked)
        COOKIE_FILE.write_text(jar, encoding="utf-8")
        print(f"登录成功，Cookie 已保存：{COOKIE_FILE}（{len(picked)} 项）")
        print("下一步：python scripts\\fetch_oddba.py --cookie-file data\\oddba_cookie.txt")
    finally:
        try:
            ws.close()  # type: ignore[name-defined]
        except Exception:
            pass
        proc.terminate()


if __name__ == "__main__":
    main()

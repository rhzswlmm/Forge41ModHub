#!/usr/bin/env python3
"""Forge 4.1 Mod Hub 更新器（只用 Python 标准库，无需额外依赖）。

更新来源是 GitHub Releases：仓库里发布一个 tag（如 v1.0.1），并上传更新包
（默认 Forge41ModHub-update.zip）。本程序检查最新 release、下载并校验 sha256、
把程序文件替换掉，同时保留 data/、cache/（除 update 暂存）、downloads/、网站快照数据。

命令行用法：
    python updater.py --check                 只看有没有新版本（输出 JSON）
    python updater.py --apply                 检查→下载→校验→停服务→替换→重启服务
    python updater.py --apply-staged DIR      内部用：替换已下载并校验过的暂存目录

配置在 version.json：
    version   当前版本号（如 1.0.0）
    repo      GitHub 仓库，owner/name（留空则更新功能不可用）
    asset     更新包文件名（默认 Forge41ModHub-update.zip）
    api_base  GitHub API 地址，默认 https://api.github.com
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
VERSION_PATH = ROOT / "version.json"
CACHE = ROOT / "cache" / "update"
LOG_PATH = ROOT / "cache" / "update.log"
PORT = 8899
UA = "Forge41ModHub-Updater/1.0"

# 更新包允许包含的程序文件；用户数据（data/、cache/、downloads/、网站快照数据/）一律不碰
PROGRAM_FILES = {"server.py", "updater.py", "version.json", "LICENSE", "启动服务器.bat", "检查更新.bat"}

DEFAULT_CFG = {
    "version": "0.0.0",
    "repo": "",
    "asset": "Forge41ModHub-update.zip",
    "api_base": "https://api.github.com",
}


def log(msg: str) -> None:
    line = f"[{time.strftime('%m-%d %H:%M:%S')}] {msg}"
    print(line, flush=True)
    try:
        LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
        with open(LOG_PATH, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except OSError:
        pass


# ---------- 版本与配置 ----------

def load_cfg(root: Path = ROOT) -> dict:
    cfg = dict(DEFAULT_CFG)
    try:
        data = json.loads((root / "version.json").read_text(encoding="utf-8"))
        if isinstance(data, dict):
            cfg.update({k: v for k, v in data.items() if k in DEFAULT_CFG})
    except (OSError, json.JSONDecodeError):
        pass
    return cfg


def ver_tuple(s: str) -> tuple[int, ...]:
    nums = tuple(int(x) for x in re.findall(r"\d+", str(s)))
    return nums or (0,)


def is_newer(latest: str, current: str) -> bool:
    a, b = ver_tuple(latest), ver_tuple(current)
    n = max(len(a), len(b))
    return a + (0,) * (n - len(a)) > b + (0,) * (n - len(b))


# ---------- GitHub ----------

def _http(url: str, timeout: float = 20.0) -> bytes:
    req = urllib.request.Request(url, headers={
        "User-Agent": UA,
        "Accept": "application/vnd.github+json, application/octet-stream",
    })
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def check_latest(root: Path = ROOT) -> dict:
    """查询 GitHub 最新 release；返回给网页/命令行的结果，不修改任何文件。"""
    cfg = load_cfg(root)
    out = {
        "ok": True,
        "configured": bool(cfg["repo"]),
        "current": str(cfg["version"]),
        "latest": None,
        "tag": None,
        "update_available": False,
        "notes": "",
        "published_at": "",
        "asset": None,
        "message": "",
    }
    if not cfg["repo"]:
        out["message"] = "尚未配置更新仓库：请把 version.json 里的 repo 填成 GitHub 的 owner/name"
        return out

    api = cfg["api_base"].rstrip("/")
    try:
        raw = _http(f"{api}/repos/{cfg['repo']}/releases/latest")
        rel = json.loads(raw.decode("utf-8"))
    except urllib.error.HTTPError as e:
        if e.code == 404:
            out["message"] = "仓库已配置，但还没有发布 Release（先在 GitHub 建一个 tag 并上传更新包）"
            return out
        if e.code == 403:
            out["ok"] = False
            out["message"] = "GitHub 接口被限流（403），请稍后再试"
            return out
        out["ok"] = False
        out["message"] = f"GitHub 接口返回 HTTP {e.code}"
        return out
    except Exception as e:  # noqa: BLE001
        out["ok"] = False
        out["message"] = f"检查更新失败：{e}"
        return out

    tag = str(rel.get("tag_name") or "")
    latest = tag[1:] if tag[:1] in ("v", "V") else tag
    assets = rel.get("assets") or []
    wanted = str(cfg["asset"])
    asset = next((a for a in assets if a.get("name") == wanted), None)
    if asset is None:
        asset = next((a for a in assets if str(a.get("name", "")).lower().endswith(".zip")), None)
    sums = next((a for a in assets if str(a.get("name", "")).lower() in ("sha256sums.txt", "sha256.txt")), None)

    out.update({
        "latest": latest,
        "tag": tag,
        "update_available": bool(latest and is_newer(latest, cfg["version"])),
        "notes": str(rel.get("body") or "")[:4000],
        "published_at": str(rel.get("published_at") or ""),
        "asset": {
            "name": asset.get("name") if asset else "",
            "size": int(asset.get("size") or 0) if asset else 0,
            "url": asset.get("browser_download_url") if asset else "",
            "digest": str(asset.get("digest") or "") if asset else "",
        } if asset else None,
        "sums_url": sums.get("browser_download_url") if sums else "",
    })
    if not asset:
        out["message"] = f"Release {tag} 里没有找到更新包（{wanted}）"
    return out


def _expected_sha(res: dict) -> str:
    digest = (res.get("asset") or {}).get("digest") or ""
    if digest.lower().startswith("sha256:"):
        return digest.split(":", 1)[1].strip().lower()
    # 老仓库可能没有 digest，允许随包上传 SHA256SUMS.txt
    sums_url = res.get("sums_url")
    name = (res.get("asset") or {}).get("name") or ""
    if sums_url and name:
        try:
            text = _http(sums_url, timeout=20).decode("utf-8", "replace")
            for line in text.splitlines():
                parts = line.split()
                if len(parts) >= 2 and parts[-1].lstrip("*") == name:
                    return parts[0].strip().lower()
        except Exception:  # noqa: BLE001
            pass
    return ""


def download_and_stage(root: Path = ROOT) -> dict:
    """检查并下载最新更新包，安全解压到 cache/update/staged；返回暂存信息。"""
    res = check_latest(root)
    if not res.get("ok"):
        raise RuntimeError(res.get("message") or "检查更新失败")
    if not res.get("configured"):
        raise RuntimeError(res.get("message") or "尚未配置更新仓库")
    if not res.get("update_available"):
        raise RuntimeError(f"已经是最新版本（{res.get('current')}）")
    asset = res.get("asset") or {}
    if not asset.get("url"):
        raise RuntimeError(res.get("message") or "Release 里没有可用的更新包")

    CACHE.mkdir(parents=True, exist_ok=True)
    part = CACHE / "download.part"
    log(f"下载 {asset['name']}（{asset.get('size', 0)} 字节）")
    sha = hashlib.sha256()
    got = 0
    req = urllib.request.Request(asset["url"], headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=60) as resp, open(part, "wb") as f:
        while True:
            chunk = resp.read(1024 * 256)
            if not chunk:
                break
            f.write(chunk)
            sha.update(chunk)
            got += len(chunk)
    actual = sha.hexdigest()

    expect = _expected_sha(res)
    if expect and actual != expect:
        part.unlink(missing_ok=True)
        raise RuntimeError(f"校验失败：sha256 不一致（期望 {expect[:12]}…，实际 {actual[:12]}…）")
    if not expect:
        log(f"警告：Release 没提供 sha256（digest/SHA256SUMS.txt），只校验 zip 完整性；实际 {actual}")

    staged = CACHE / "staged"
    shutil.rmtree(staged, ignore_errors=True)
    staged.mkdir(parents=True)
    with zipfile.ZipFile(part) as z:
        bad = z.testzip()
        if bad:
            raise RuntimeError(f"更新包损坏（{bad}）")
        for info in z.infolist():
            if info.is_dir():
                continue
            rel = info.filename.replace("\\", "/")
            if not _allowed_program_path(rel):
                log(f"跳过更新包里不该有的文件：{rel}")
                continue
            target = staged / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            with z.open(info) as src, open(target, "wb") as out:
                shutil.copyfileobj(src, out, 1024 * 1024)
    part.unlink(missing_ok=True)

    staged_version = ""
    try:
        staged_version = str(json.loads((staged / "version.json").read_text(encoding="utf-8")).get("version") or "")
    except (OSError, json.JSONDecodeError):
        pass
    if not staged_version:
        staged_version = str(res.get("latest") or "")
    log(f"更新包已解压到 {staged}（版本 {staged_version}，{got} 字节）")
    return {"ok": True, "staged": str(staged), "version": staged_version,
            "size": got, "sha256": actual, "checked": bool(expect)}


def _allowed_program_path(rel: str) -> bool:
    if not rel or rel.startswith("/") or re.match(r"^[A-Za-z]:", rel):
        return False
    parts = Path(rel).parts
    if any(p in ("..", "") for p in parts):
        return False
    return rel in PROGRAM_FILES or (len(parts) > 1 and parts[0] == "app")


# ---------- 替换与重启 ----------

def _port_open(port: int, timeout: float = 1.0) -> bool:
    import socket
    s = socket.socket()
    s.settimeout(timeout)
    try:
        s.connect(("127.0.0.1", port))
        return True
    except OSError:
        return False
    finally:
        s.close()


def _wait_port(port: int, free: bool, timeout: float = 40.0) -> bool:
    import socket
    deadline = time.time() + timeout
    while time.time() < deadline:
        s = socket.socket()
        s.settimeout(1.0)
        try:
            s.connect(("127.0.0.1", port))
            opened = True
        except OSError:
            opened = False
        finally:
            s.close()
        if opened != free:
            return True
        time.sleep(0.4)
    return False


def stop_running_server(port: int = PORT, timeout: float = 30.0) -> bool:
    """让正在运行的服务优雅退出（没有运行就返回 False）。"""
    if not _port_open(port):
        log("服务当前没有运行，跳过退出步骤")
        return False
    try:
        req = urllib.request.Request(f"http://127.0.0.1:{port}/api/app/shutdown", data=b"{}", method="POST",
                                     headers={"Content-Type": "application/json"})
        urllib.request.urlopen(req, timeout=5).read()
        log("已请求旧服务退出")
    except Exception as e:  # noqa: BLE001
        log(f"请求旧服务退出失败：{e}")
    if not _wait_port(port, free=True, timeout=timeout):
        raise RuntimeError(f"端口 {port} 仍被占用，旧服务没有退出")
    time.sleep(0.8)  # 等 Windows 释放对 python 文件的占用
    return True


def apply_staged(staged: Path, root: Path = ROOT) -> dict:
    """把暂存目录里的程序文件替换到 root；先备份旧文件，用户数据不动。"""
    if not staged.is_dir():
        raise RuntimeError(f"暂存目录不存在：{staged}")
    ts = time.strftime("%Y%m%d-%H%M%S")
    backup = CACHE / f"backup-{ts}"
    replaced, backed = [], []
    for src in sorted(staged.rglob("*")):
        if not src.is_file():
            continue
        rel = src.relative_to(staged).as_posix()
        if not _allowed_program_path(rel):
            continue
        dst = root / rel
        if dst.exists() and dst.is_file():
            bdst = backup / rel
            bdst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(dst, bdst)
            backed.append(rel)
        dst.parent.mkdir(parents=True, exist_ok=True)
        tmp = dst.with_name(dst.name + ".new")
        shutil.copy2(src, tmp)
        os.replace(tmp, dst)
        replaced.append(rel)
    log(f"已替换 {len(replaced)} 个程序文件（备份 {len(backed)} 个到 {backup}）")
    return {"replaced": replaced, "backup": str(backup) if backed else ""}


def restart_server(root: Path = ROOT) -> None:
    flags = 0
    if os.name == "nt":
        flags = getattr(subprocess, "DETACHED_PROCESS", 0) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
    out = open(CACHE / "server-restart.log", "ab")
    subprocess.Popen([sys.executable, "server.py", "--no-browser"], cwd=str(root),
                     stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT,
                     creationflags=flags)
    log("已重新启动服务")


def apply_update(root: Path = ROOT, port: int = PORT) -> dict:
    staged_res = download_and_stage(root)
    stop_running_server(port)
    applied = apply_staged(Path(staged_res["staged"]), root)
    restart_server(root)
    return {"ok": True, "version": staged_res["version"], **applied}


# ---------- 命令行 ----------

def main() -> int:
    ap = argparse.ArgumentParser(description="Forge 4.1 Mod Hub 更新器")
    ap.add_argument("--check", action="store_true", help="只检查是否有新版本")
    ap.add_argument("--apply", action="store_true", help="检查并安装更新，然后重启服务")
    ap.add_argument("--apply-staged", metavar="DIR", help="替换已下载的暂存目录（服务退出后执行）")
    ap.add_argument("--port", type=int, default=PORT, help="服务端口（默认 8899）")
    ap.add_argument("--restart", action="store_true", help="替换后重启服务")
    ap.add_argument("--no-restart", action="store_true", help="替换后不重启服务")
    args = ap.parse_args()

    if args.check:
        print(json.dumps(check_latest(ROOT), ensure_ascii=False, indent=1))
        return 0
    if args.apply_staged:
        stop_running_server(args.port)
        res = apply_staged(Path(args.apply_staged), ROOT)
        if not args.no_restart:
            restart_server(ROOT)
        print(json.dumps(res, ensure_ascii=False, indent=1))
        return 0
    if args.apply:
        try:
            res = apply_update(ROOT, args.port)
        except Exception as e:  # noqa: BLE001
            log(f"更新失败：{e}")
            return 1
        print(json.dumps(res, ensure_ascii=False, indent=1))
        return 0
    ap.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())

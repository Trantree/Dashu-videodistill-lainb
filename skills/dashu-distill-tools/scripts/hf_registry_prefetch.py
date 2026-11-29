# -*- coding: utf-8 -*-
"""hf_registry_prefetch.py - HyperFrames registry 物料预取缓存（260929 P2-1 续）

为什么有这个脚本：260929 实测 raw.githubusercontent.com 间歇性超时——同一 URL 6 次探测
命中 1 次（22.0s），另 5 次 25s 超时（abort [23]）。而 api.github.com 同一仓同一时刻
0.8s 返回 200。hyperframes add 直接打 raw，所以单次网络抖动会被误判成「件坏了」。

用法：
  python hf_registry_prefetch.py --items a,b --kind block
退出码：0=全部件齐；1=有件缺。
"""
import os, sys, json, time, re, shutil, base64, argparse, urllib.request

# 260929 P0：✗/→ 等符号在 GBK 控制台会让 print 抛 UnicodeEncodeError，
# 整段重定向到 UTF-8（errors=replace 只在极端情况兜底），不依赖终端代码页。
import io
try:
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace')
except Exception:
    pass

REPO = "heygen-com/hyperframes"
REF = "main"
API = "https://api.github.com/repos/%s/contents/%s?ref=%s"
CACHE = os.environ.get("HF_REGISTRY_CACHE", r"S:\Others\./hf-registry-cache")
HDRS = {"User-Agent": "hf-registry-prefetch", "Accept": "application/vnd.github+json"}
RETRY = 4


def _get(url, timeout=25):
    last = ""
    for k in range(RETRY):
        t0 = time.time()
        try:
            req = urllib.request.Request(url, headers=HDRS)
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read()
        except Exception as e:
            last = "%s: %s" % (type(e).__name__, e)
            time.sleep(1.5 * (k + 1))
    raise RuntimeError("GET failed after %d tries -> %s" % (RETRY, last))


def _api(path):
    return json.loads(_get(API % (REPO, path, REF)).decode("utf-8"))


def fetch_tree(kind, name):
    """原子预取：先下到 staging，全成功才换到正式 cache 目录。
    260929 坑：api.github 未认证配额 60 次/小时，中途 403 会留下「半个」cache——
    notification-cascade 就是这么来的：3 个顶层文件在、assets/ 空，
    判定器照用不误，check 报 missing_local_asset，误判成件缺陷。
    半份 cache 比没有 cache 更坏，所以必须 staging + 原子替换。"""
    root = "registry/%ss/%s" % (kind, name)
    staging = os.path.join(CACHE, ".staging", kind + "s", name)
    if os.path.isdir(staging):
        shutil.rmtree(staging)
    os.makedirs(staging)
    stack = [root]
    written = []
    while stack:
        cur = stack.pop()
        for ent in _api(cur):
            if ent["type"] == "dir":
                stack.append(ent["path"])
                continue
            rel = ent["path"][len(root) + 1:]
            dst = os.path.join(staging, rel.replace("/", os.sep))
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            # 260929 实测：raw.githubusercontent 6 次中 5 次 25s 超时，api.github 8 次全绿
            # （798ms）。文件本体走 API 的 base64 内容端点，绕开 raw 慢端点。
            blob = _api(ent["path"])
            raw = base64.b64decode(blob["content"]) if blob.get("encoding") == "base64" else b""
            with open(dst, "wb") as f:
                f.write(raw)
            written.append(rel)
    final = os.path.join(CACHE, kind + "s", name)
    if os.path.isdir(final):
        shutil.rmtree(final)
    os.makedirs(os.path.dirname(final), exist_ok=True)
    shutil.move(staging, final)
    # 自校：件本体必须存在，且它引用的 assets/ 必须都在 cache 里
    html = os.path.join(final, name + ".html")
    if not os.path.isfile(html):
        raise RuntimeError("cache incomplete: %s missing" % (name + ".html"))
    src = open(html, encoding="utf-8", errors="replace").read()
    refs = set(re.findall(r'["\'(](assets/[^"\')]+)["\')]', src))
    miss = [r for r in refs if not os.path.isfile(os.path.join(final, r.replace("/", os.sep)))]
    if miss:
        raise RuntimeError("cache incomplete: missing assets %s" % ", ".join(sorted(miss)))
    return written, sorted(refs)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--items", required=True)
    ap.add_argument("--kind", default="block", choices=["block", "component"])
    a = ap.parse_args()
    os.makedirs(CACHE, exist_ok=True)
    ok, bad = [], []
    for name in [x.strip() for x in a.items.split(",") if x.strip()]:
        try:
            w, refs = fetch_tree(a.kind, name)
            ok.append(name)
            print("OK   %-26s %d files, %d asset refs verified" % (name, len(w), len(refs)))
        except Exception as e:
            bad.append(name)
            print("FAIL %-26s %s" % (name, e))
    print("cache=%s" % CACHE)
    print("zonghe %d OK %d FAIL %d" % (len(ok) + len(bad), len(ok), len(bad)))
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())

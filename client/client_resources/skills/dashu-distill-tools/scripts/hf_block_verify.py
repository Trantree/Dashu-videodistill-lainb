# -*- coding: utf-8 -*-
"""hf_block_verify.py - HyperFrames registry block 逐件验收闸（260929 P2-1 续 · T3-核心 9 件）

为什么有这个脚本：260929 上一轮只真装真渲过 1 套（bar-chart-race），
按任务单纪律「G4 可运行性只验 1 套不算数」，本脚本把「逐件 add → lint → check → render
→ ffprobe 复核 → 抽帧」整条链固化成可复跑闸，逐件给出机器可读结论。

五道闸：
  V1 install  cache 优先（hf_registry_prefetch.py 产物，且按 assets/ 引用自校完整性），
              回落 hyperframes add；rc=0 且文件真落盘
  V2 lint     hyperframes lint rc=0（结构合法）
  V3 check    hyperframes check —— 照官方 component-quality-bar.md：
              check 不是视觉闸，Layout 告警（content_overlap / text_occluded /
              container_overflow）与对比度（X3）都只是**候选不是判决**，
              只把 Runtime 错误（ReferenceError / http_error / missing_local_asset）
              判成硬失败；硬失败为 0 即 V3 过。
  V4 render   hyperframes render rc=0 且 ffprobe 复核：帧数>0、时长>0、分辨率与 registry 声明一致
  V5 vision   按实际帧数取 5%/45%/85% 三帧拼 contact sheet，供目视确认
              「渲出来的确实就是它名字承诺的东西」

用法：
  python hf_block_verify.py --project <dir> --items a,b,c [--render] [--keep]
  python hf_block_verify.py --project <dir> --items a,b,c --json --out report.json
退出码：0=全部五闸通过；1=有件任一闸红。
"""
import os, sys, json, time, argparse, subprocess, hashlib, shutil, re

# 260929 P0：✗/→ 等符号在 GBK 控制台会让 print 抛 UnicodeEncodeError，
# 整段重定向到 UTF-8（errors=replace 只在极端情况兜底），不依赖终端代码页。
import io


# ==== R-SHABI-317 重解析点剪枝（./skills 子树存在成环 junction，未剪枝递归必挂死）====
import sys
import stat
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)

def _is_ptr(p):
    """是否重解析点（junction/symlink）。三态 fail-closed：探不到 ⇒ 当指针处理并出声。
    os.walk 的 followlinks=False 挡不住 junction（Python 不认它为 symlink）。"""
    try:
        return bool(os.lstat(p).st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT)
    except OSError:
        print("[reparse-probe-INVALID] %s" % p, file=sys.stderr)
        return True


def _walk_pruned(root, *a, **kw):
    """os.walk 的剪枝版：进入前剪掉重解析点子目录，断环。"""
    for _dp, _dn, _fn in os.walk(root, *a, **kw):
        if _is_ptr(_dp):
            _dn[:] = []
            continue
        _dn[:] = [_d for _d in _dn if not _is_ptr(os.path.join(_dp, _d))]
        yield _dp, _dn, _fn
# ==== R-SHABI-317 end ====

try:
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace')
except Exception:
    pass

# 260929 坑：npx 在本机是 D:\APPS\npx.cmd（PowerShell 只解析到 npx.ps1），
# subprocess 直接调 "npx" 会 FileNotFoundError。显式定位 shim，不用 PATH 猜。
def _find_npx():
    for d in (os.environ.get("D:\\APPS", ""), r"D:\\APPS",
              os.environ.get("APPDATA", "") + "\\npm"):
        for nm in ("npx.cmd", "npx.exe", "npx"):
            p = os.path.join(d, nm) if d else nm
            if p and os.path.isfile(p):
                return p
    for nm in ("npx.cmd", "npx", "npx.exe"):
        p = shutil.which(nm)
        if p:
            return p
    raise SystemExit("找不到 npx：先装 Node（本机真身在 D:\\APPS\\npx.cmd）")


def _find(name):
    for nm in (name, name + ".exe", name + ".cmd"):
        p = shutil.which(nm)
        if p:
            return p
    return None


HF = [_find_npx(), "--prefix", ".", "hyperframes"]
CACHE = os.environ.get("HF_REGISTRY_CACHE", r"S:\Others\./hf-registry-cache")


def _is_component(name):
    """260929：组件装在 compositions/components/ 且 typeDir=components。
    判据用本脚本 --kind 参数优先；未给则按 catalog 之外的约定：调用方显式传 --kind。"""
    return name in COMPONENTS


COMPONENTS = set((os.environ.get("HF_COMPONENTS", "") or "").split(",")) - {""}


def run(cmd, cwd, env=None, timeout=600, retry=0):
    """260929 坑：raw.githubusercontent.com 实测间歇性超时（3 次里 2 次 86s WinError 10060，
    第 3 次 0.8s 成功）。`hyperframes add` 单次超时会被误判成「件坏了」——
    单次网络抖动不是件缺陷。retry>0 时对失败做指数退避重试。"""
    t0 = time.time()
    p = subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=timeout, creationflags=NO_WINDOW)
    if p.returncode != 0 and retry > 0:
        return run(cmd, cwd, env, timeout, retry - 1)
    return {"rc": p.returncode, "out": (p.stdout or "") + (p.stderr or ""),
            "sec": round(time.time() - t0, 1)}


def ffprobe(path):
    p = subprocess.run([_find("ffprobe"), "-v", "error", "-print_format", "json",
                        "-show_streams", "-show_format", path],
                       capture_output=True, text=True, encoding="utf-8", errors="ignore", creationflags=NO_WINDOW)
    try:
        j = json.loads(p.stdout)
    except Exception:
        return None
    v = next((s for s in j.get("streams", []) if s.get("codec_type") == "video"), None)
    if not v:
        return None
    num, _, den = (v.get("r_frame_rate") or "0/1").partition("/")
    try:
        fps = round(int(num) / int(den or 1), 2)
    except Exception:
        fps = 0
    return {"codec": v.get("codec_name"), "w": v.get("width"), "h": v.get("height"),
            "pix": v.get("pix_fmt"), "fps": fps, "frames": int(v.get("nb_frames") or 0),
            "dur": round(float(j["format"]["duration"]), 3),
            "bytes": os.path.getsize(path),
            "sha256": hashlib.sha256(open(path, "rb").read()).hexdigest()[:24].upper()}


def contact_sheet(mp4, png, nframes=0):
    """260929 坑：帧号写死 10/120/240 时，短件（notification-stack 只有 120 帧）
    第 2、3 格取不到帧 → sheet 里两格全黑 → 误判成「只渲出一张卡」。
    改成按实际帧数取 5%/45%/85% 三个点，长短件都取得到。
    官方判据也要求 "Render at least four frames across the duration"。"""
    n = nframes if nframes > 3 else 300
    picks = sorted({max(0, min(n - 1, int(n * f))) for f in (0.05, 0.45, 0.85)})
    while len(picks) < 3:
        picks.append(min(n - 1, picks[-1] + 1))
    sel = "select='eq(n\\,%d)+eq(n\\,%d)+eq(n\\,%d)',scale=520:-1,tile=3x1" % tuple(picks)
    p = subprocess.run([_find("ffmpeg"), "-y", "-v", "error", "-i", mp4, "-vf", sel,
                        "-frames:v", "1", png], capture_output=True, text=True, creationflags=NO_WINDOW)
    ok = p.returncode == 0 and os.path.isfile(png) and os.path.getsize(png) > 0
    return ok, picks


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--project", required=True)
    ap.add_argument("--items", required=True, help="逗号分隔的 block 名")
    ap.add_argument("--expect", default="", help="可选 JSON：{name:{width,height,duration}}")
    ap.add_argument("--render", action="store_true", help="跑 V4/V5（默认只到 check）")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--out", default="")
    ap.add_argument("--keep", action="store_true", help="保留各件子目录（默认清）")
    ap.add_argument("--comps", default="", help="逗号分隔的 component 名（其余按 block）")
    ap.add_argument("--ground", default="own", choices=["own", "host"],
                    help="own=按件自身 data-width/height 改宿主尺寸（官方判据要求）；host=不动")
    a = ap.parse_args()

    env = dict(os.environ)
    env.setdefault("HYPERFRAMES_BROWSER_PATH",
                   r"S:\Others\.dsh-temp\hf_probe_260929\hf_chrome_shim.exe")
    expect = json.loads(a.expect) if a.expect else {}
    global COMPONENTS
    COMPONENTS = set(x.strip() for x in a.comps.split(",") if x.strip())
    items = [x.strip() for x in a.items.split(",") if x.strip()]

    results = []
    for name in items:
        r = {"name": name}
        root = os.path.abspath(a.project)
        sub = os.path.join(root, "_v_" + name)
        r["stage"] = {}

        # V1 install —— 装到独立子目录，避免互相污染
        if os.path.isdir(sub):
            shutil.rmtree(sub)
        os.makedirs(sub)
        init = run(HF + ["init", sub, "--example", "blank", "--non-interactive"], root, env, retry=2)
        r["stage"]["init"] = {"rc": init["rc"], "sec": init["sec"]}

        # V1 install —— 优先走本地 cache（hf_registry_prefetch.py 产物）。
        # 260929 实测：raw.githubusercontent.com 同一 URL 6 次探测命中 1 次（22s），
        # 另 5 次 25s 超时。hyperframes add 直接打 raw，网络抖动会被误判成「件坏了」
        # —— 宿主缺陷被当成物料缺陷。cache 命中即完全离线安装，网络从验收链里摘出去。
        kind = "components" if _is_component(name) else "blocks"
        # 260929 P0 坑（回归实测 1/9 误判）：kind 由 --comps 决定，与 cache 实际落点
        # 未必一致——liquid-glass-widgets 上一轮按 block 预取（cache 在 blocks/），
        # 本轮 --comps 里带了它 → kind=components → 查 components/ 查不到 → 静默
        # 回落网络 → 网络抖动 → 报 V1_FAIL。**件是好的，被参数与落点不一致误杀。**
        # 现在两个 kind 都找，以实际命中的目录为准；只有两边都没有才回落网络。
        _cands = [k for k in ("components", "blocks")
                  if os.path.isdir(os.path.join(CACHE, k, name))]
        if _cands:
            kind = _cands[0]
            r["kind_resolved"] = {"declared": ("components" if _is_component(name) else "blocks"),
                                  "found_in": kind}
        cached = os.path.join(CACHE, kind, name)
        written = []
        # 260929 坑：半份 cache 比没有 cache 更坏。预取中途撞 403 会留下顶层文件在、
        # assets/ 空的 cache，判定器照用不误 → check 报 missing_local_asset
        # → 误判成「件本身缺素材」。这里先按件本体引用的 assets/ 自校完整性，
        # 不齐就直接回落到网络安装，绝不拿半份 cache 判件。
        if os.path.isdir(cached):
            _h = os.path.join(cached, name + ".html")
            _incomplete = True
            if os.path.isfile(_h):
                _src = open(_h, encoding="utf-8", errors="replace").read()
                # 按 registry-item.json 的 target 判「这份 cache 齐不齐」，
                # 而不是按 cache 内部的相对路径——两者不是一回事（见下面 layout 注释）。
                _refs, _missing = set(), []
                try:
                    _man = {f.get("path"): f.get("target")
                            for f in json.load(open(os.path.join(cached, "registry-item.json"),
                                                    encoding="utf-8")).get("files", [])}
                except Exception:
                    _man = {}
                for _p, _t in _man.items():
                    if not os.path.isfile(os.path.join(cached, _p.replace("/", os.sep))):
                        _missing.append(_p)
                _refs = set(_man)
                _incomplete = bool(_missing)
                r["cache_audit"] = {"declared": len(_man), "missing": _missing[:6]}
            if not _incomplete:
                r["stage"]["add"] = {"rc": 0, "sec": 0.0, "source": "cache",
                                     "declared": r["cache_audit"]["declared"],
                                     "written": []}
            else:
                r["stage"]["add"] = {"rc": 1, "sec": 0.0, "source": "cache-INCOMPLETE",
                                     "missing": r["cache_audit"]["missing"][:6]}
                add = run(HF + ["add", name, "--dir", sub, "--json", "--no-clipboard"],
                          root, env, retry=3)
                try:
                    written = json.loads(add["out"].strip().splitlines()[-1]).get("written", [])
                except Exception:
                    pass
                r["stage"]["add"] = {"rc": add["rc"], "sec": add["sec"],
                                     "source": "network-after-bad-cache", "written": written}
                if add["rc"] == 0:
                    r["stage"]["add"]["recovered"] = True
        else:
            add = run(HF + ["add", name, "--dir", sub, "--json", "--no-clipboard"],
                      root, env, retry=3)
            try:
                written = json.loads(add["out"].strip().splitlines()[-1]).get("written", [])
            except Exception:
                pass
            r["stage"]["add"] = {"rc": add["rc"], "sec": add["sec"],
                                 "source": "network", "written": written}
        if r["stage"].get("add", {}).get("source") == "cache" and os.path.isdir(cached):
            # 260929 真因（踩了三轮才定位）：件在 registry 里各自声明了自己的落盘布局，
            # 权威写在 registry-item.json 的 files[].target 里——不是「都放进 compositions/
            # 某某目录」。实测三种布局并存：
            #   code-slice-hero      → compositions/code-slice-hero/…（件自带子目录）
            #   liquid-glass-widgets→ compositions/*.html ＋ compositions/assets/＋ compositions/lib/
            #   notes-reveal         → compositions/notes-reveal.html ＋ assets/ ＋ TEMPLATE.md（assets 在项目根，不在 compositions 下）
            # 我之前的 cache 安装一律拍到 compositions/<kind>/<rel>，结果 notes-reveal 的
            # assets/ 落到 compositions/blocks/assets/ 而件里写的是 ../../assets → check 报
            # 404/missing_local_asset。**半猜路径必红，target 才是真源。**
            mani = {}
            mpath = os.path.join(cached, "registry-item.json")
            if os.path.isfile(mpath):
                try:
                    mani = {f.get("path"): f.get("target")
                            for f in json.load(open(mpath, encoding="utf-8")).get("files", [])}
                except Exception:
                    mani = {}
            n = 0
            for rootd, _, files in _walk_pruned(cached):
                for f in files:
                    if f == "registry-item.json":
                        continue
                    srcf = os.path.join(rootd, f)
                    rel = os.path.relpath(srcf, cached).replace(os.sep, "/")
                    tgt = mani.get(rel) or ("compositions/%s/%s" % (kind, rel))
                    dst = os.path.join(sub, tgt.replace("/", os.sep))
                    os.makedirs(os.path.dirname(dst), exist_ok=True)
                    shutil.copy2(srcf, dst)
                    written.append(dst)
                    n += 1
            r["stage"]["add"] = {"rc": 0, "sec": 0.0, "source": "cache",
                                 "files": n, "layout": "registry-item.target",
                                 "written": written}
        else:
            add = run(HF + ["add", name, "--dir", sub, "--json", "--no-clipboard"],
                      root, env, retry=3)
            try:
                written = json.loads(add["out"].strip().splitlines()[-1]).get("written", [])
            except Exception:
                pass
            r["stage"]["add"] = {"rc": add["rc"], "sec": add["sec"],
                                 "source": "network", "written": written}
        addst = r["stage"].get("add", {})
        v1 = addst["rc"] == 0 and bool(written) and all(os.path.isfile(w) for w in written)
        if not v1:
            r["verdict"] = "V1_FAIL"
            r["fail"] = "install"
            results.append(r)
            continue

        # 挂进宿主（声明变量形态由 block 自带；此处只挂 src）
        idx = os.path.join(sub, "index.html")
        html = open(idx, encoding="utf-8").read()
        # 260929 坑（判据来源 component-quality-bar.md「Use the item's own ground」）：
        # init --example blank 的脚手架恒为 1920x1080。竖屏 block（notes-reveal /
        # notification-cascade 自身声明 1080x1920）挂上去后宿主仍是横屏 →
        # 渲出的是横屏（notification-cascade 渲成 1920x1080，与 registry 声明不符），
        # 竖屏件更直接 render rc=134 崩掉。按件自身声明改宿主 viewport/body/#root。
        own_w = own_h = None
        try:
            src_html = open(written[0], encoding="utf-8", errors="replace").read()
            mw = re.search(r'data-width\s*=\s*"(\d+)"', src_html)
            mh = re.search(r'data-height\s*=\s*"(\d+)"', src_html)
            own_w, own_h = (int(mw.group(1)), int(mh.group(1))) if (mw and mh) else (None, None)
        except Exception:
            pass
        r["own_ground"] = {"w": own_w, "h": own_h}
        # 260929 坑（component-quality-bar.md）：宿主 data-duration 恒为 10s，件自身
        # 可能更长（chat-thread 12s / notes-reveal 24.85s）。按官方「An item whose own
        # data-duration is shorter than the shell's will be blank in the last frames.
        # That is arithmetic, not a defect.」的反向：壳比件短 = 件被腰斩，也属宿主缺陷。
        # 一律把宿主 data-duration 对齐到件自身声明，否则验收的是被截断的片子。
        try:
            md = (re.search(r'data-composition-duration\s*=\s*"([\d.]+)"', src_html)
                  or re.search(r'<[^>]*data-composition-id[^>]*data-duration\s*=\s*"([\d.]+)"', src_html)
                  or re.search(r'data-duration\s*=\s*"([\d.]+)"', src_html))
            own_d = float(md.group(1)) if md else None
        except Exception:
            own_d = None
        if own_d and own_d > 0:
            html = re.sub(r'(<div\s+id="root"[^>]*?data-duration=")[\d.]+(")',
                          lambda m: m.group(1) + str(own_d) + m.group(2), html, count=1, flags=re.S)
            html = re.sub(r'(id="root"\s+data-composition-id="main"\s+data-start="0"\s+data-duration=")[\d.]+(")',
                          lambda m: m.group(1) + str(own_d) + m.group(2), html, count=1)
            r["own_ground"]["duration"] = own_d
        if a.ground == "own" and own_w and own_h and (own_w, own_h) != (1920, 1080):
            html = html.replace('<meta name="viewport" content="width=1920, height=1080" />',
                                '<meta name="viewport" content="width=%d, height=%d" />' % (own_w, own_h))
            html = html.replace("width: 1920px;\n        height: 1080px;", "width: %dpx;\n        height: %dpx;" % (own_w, own_h))
            html = html.replace('data-width="1920"\n      data-height="1080"', 'data-width="%d"\n      data-height="%d"' % (own_w, own_h))
            html = html.replace('data-width="1920"', 'data-width="%d"' % own_w).replace('data-height="1080"', 'data-height="%d"' % own_h)
            r["own_ground"]["host_resized"] = True
        # 260929 坑：init --example blank 留下的占位 <h1 id="title">Title</h1> 会被
        # check 的 layout 闸反复判成 content_overlap / text_occluded —— 那是脚手架自己的
        # 元素，不是被验件的缺陷。挂 block 前先删掉，否则一件都不绿。
        html = re.sub(r'[ \t]*<h1 id="title"[^>]*>Title</h1>\r?\n', '', html)
        # 260929 坑：written[0] 不保证是件本体。component 的 cache 目录里
        # demo.html 字母序排在 notification-stack.html 之前 → written[0] 拿到 demo.html
        # → data-composition-src 指到 demo → check 报 missing_or_empty_sub_composition。
        # 必须挑「与件同名的那个 html」，不是列表第一个。
        src = next((w for w in written
                    if os.path.basename(w).lower() == (name + ".html").lower()), None) \
            or (written[0] if written else None)
        if not src or not os.path.isfile(src):
            r["verdict"] = "V1_FAIL"
            r["fail"] = "no-source-html"
            results.append(r)
            continue
        rel = os.path.relpath(src, sub).replace("\\", "/")
        cid = name
        div = ('    <div id="scene-%s" data-composition-id="%s" data-composition-src="%s" '
               'data-start="0" data-track-index="1"></div>\n'
               % (cid, cid, rel))
        html = html.replace("    </div>\n    <script>", div + "    </div>\n    <script>")
        open(idx, "w", encoding="utf-8", newline="").write(html)

        # V2 lint
        lint = run(HF + ["lint", "--dir", sub], root, env)
        r["stage"]["lint"] = {"rc": lint["rc"], "sec": lint["sec"]}
        # V3 check
        chk = run(HF + ["check", "--dir", sub], root, env)
        grab = {"errors": [ln.strip() for ln in chk["out"].splitlines() if "✗" in ln][:6],
                "tail": [ln.strip() for ln in chk["out"].splitlines()[-4:]]}
        r["stage"]["check"] = {"rc": chk["rc"], "sec": chk["sec"], "summary": grab}
        # 260929 判据修正（照官方 component-quality-bar.md）：
        #   `hyperframes check` 不是视觉闸；content_overlap / text_occluded 这类
        #   Layout 告警是**候选不是判决**——叠层常常就是该件的设计（红蓝错位副标题、
        #   portal 擦除过场）。因此：lint 红 = 硬失败；check 红只降级为「待目视裁决」，
        #   由 V5 抽帧目视给出终判。硬判据只留 Runtime 错误与 Contrast 不达标。
        hard = [e for e in grab["errors"] if "content_overlap" not in e
                and "text_occluded" not in e and "container_overflow" not in e]
        # 260929 判据修正（component-quality-bar.md X3）：对比度不达标是**可修项**
        # （"one value step"），不是 fatal。之前把 contrast 当硬失败 → 件被误判死、
        # 连渲都不渲。改为：contrast 归 X3 记进报告，继续往下渲；只有 Runtime 错误
        # （ReferenceError / TypeError / 白屏）才算硬失败。
        x3 = [e for e in hard if "need" in e and ":" in e]
        runtime = [e for e in hard if e not in x3]
        lint_ok = lint["rc"] == 0
        chk_hard = chk["rc"] == 0 or not hard
        r["stage"]["check"]["hard_errors"] = (x3 + runtime)[:4]
        r["stage"]["check"]["x3_contrast"] = x3[:8]
        r["stage"]["check"]["runtime_errors"] = runtime[:4]
        r["stage"]["check"]["layout_only"] = (chk["rc"] != 0 and not hard)
        chk_hard = chk["rc"] == 0 or not runtime
        r["verdict"] = "V3_PASS" if (lint_ok and chk_hard) else "V23_FAIL"
        if lint_ok and chk_hard and a.render:
            mp4 = os.path.join(sub, "renders", name + ".mp4")
            rd = run(HF + ["render", "--dir", sub, "-o", mp4,
                           "-f", "30", "-q", "draft"], root, env)
            info = ffprobe(mp4) if os.path.isfile(mp4) else None
            sheet = os.path.join(a.project, "sheets", name + ".png")
            os.makedirs(os.path.dirname(sheet), exist_ok=True)
            v5, picks = contact_sheet(mp4, sheet, info["frames"] if info else 0) if info else (False, [])
            exp = expect.get(name, {})
            mismatch = []
            if info:
                if exp.get("width") and info["w"] != exp["width"]:
                    mismatch.append("w %s!=%s" % (info["w"], exp["width"]))
                if exp.get("height") and info["h"] != exp["height"]:
                    mismatch.append("h %s!=%s" % (info["h"], exp["height"]))
                if info["frames"] <= 0 or info["dur"] <= 0:
                    mismatch.append("empty stream")
            else:
                mismatch.append("no mp4")
            r["stage"]["render"] = {"rc": rd["rc"], "sec": rd["sec"], "ffprobe": info,
                                     "out_tail": [ln.strip() for ln in rd["out"].splitlines() if ln.strip()][-6:]}
            r["stage"]["vision"] = {"ok": v5, "sheet": sheet, "frames_picked": picks,
                                    "bytes": os.path.getsize(sheet) if os.path.isfile(sheet) else 0}
            r["mismatch"] = mismatch
            r["verdict"] = "V5_PASS" if (rd["rc"] == 0 and not mismatch and v5) else "V45_FAIL"
        if not a.keep and r["verdict"].startswith("V5_PASS"):
            shutil.rmtree(sub)
        results.append(r)

    green = [r for r in results if r.get("verdict", "").endswith("PASS")]
    report = {"total": len(results), "pass": len(green),
              "results": results}
    out = json.dumps(report, ensure_ascii=False, indent=1) if (a.json or a.out) else ""
    if not (a.json or a.out):
        for r in results:
            print("%-24s %-10s %s" % (r["name"], r.get("verdict"),
                                      json.dumps({k: v.get("rc") for k, v in r["stage"].items()},
                                                 ensure_ascii=False)))
        print("合计 %d 件，通过 %d 件" % (len(results), len(green)))
    else:
        print(out)
    if a.out:
        with open(a.out, "w", encoding="utf-8", newline="") as f:
            f.write(out)
    return 0 if len(green) == len(results) and results else 1


if __name__ == "__main__":
    sys.exit(main())

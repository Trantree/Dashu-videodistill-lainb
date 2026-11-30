# 大树析研士 · 视频分析 —— 桌面客户端后端桥
#
# 单一入口：所有 Electron 侧调用都走本脚本的子命令，输出 JSON 到 stdout。
# 依赖：Python 3.10+、Pillow（竖屏出片）、ffmpeg（音视频处理，走 PATH）。

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
HERE = Path(__file__).resolve().parent
# 资源目录：打包态由 main.js 通过 DASHU_RES 传入（process.resourcesPath/client_resources）
# 开发态回落到 client/client_resources
RES = Path(os.environ.get("DASHU_RES") or (HERE.parent / "client_resources"))


def out(obj):
    sys.stdout.write("__JSON__" + json.dumps(obj, ensure_ascii=False) + "\n")
    sys.stdout.flush()


def find_skill_root():
    """定位技能根目录（打包后随包携带）。"""
    for cand in [RES / "skills", HERE / "skills", HERE.parent / "skills"]:
        if cand.is_dir():
            return cand
    return None


def find_scripts():
    root = find_skill_root()
    if not root:
        return None
    core = root / "dashu-videodistill-core" / "scripts"
    return core if core.is_dir() else None


def run(cmd, cwd=None, timeout=3600):
    p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=timeout,
                       creationflags=NO_WINDOW)
    return p.returncode, (p.stdout or ""), (p.stderr or "")


# ---------------- 环境自检 ----------------
def cmd_check_env(_a):
    info = {"python": sys.version.split()[0], "python_ok": sys.version_info >= (3, 10)}
    ff = shutil.which("ffmpeg")
    info["ffmpeg"] = ff or ""
    info["ffmpeg_ok"] = bool(ff)
    try:
        import PIL
        info["pillow"] = PIL.__version__
        info["pillow_ok"] = True
    except Exception as e:
        info["pillow"] = str(e)
        info["pillow_ok"] = False
    s = find_scripts()
    info["scripts_ok"] = bool(s)
    info["skills_root"] = str(find_skill_root() or "")
    info["core_scripts"] = str(s or "")
    info["ok"] = bool(info["python_ok"] and info["ffmpeg_ok"] and info["pillow_ok"] and info["scripts_ok"])
    out(info)


# ---------------- 视频蒸馏 ----------------
def cmd_distill(a):
    scripts = find_scripts()
    if not scripts:
        out({"ok": False, "error": "未找到技能脚本目录 dashu-videodistill-core/scripts"})
        return
    if not Path(a.input).is_file():
        out({"ok": False, "error": "输入视频不存在：" + a.input})
        return
    outdir = Path(a.output_dir).resolve()
    cmd = [sys.executable, str(scripts / "distill.py"),
           "--input", a.input, "--output-dir", str(outdir),
           "--depth", a.depth]
    if a.transcript:
        cmd += ["--transcript", a.transcript]
    rc, so, se = run(cmd, timeout=int(a.timeout))
    report = outdir / "蒸馏报告.md"
    out({"ok": rc == 0, "rc": rc, "stdout": so[-8000:], "stderr": se[-4000:],
         "output_dir": str(outdir), "report": str(report) if report.is_file() else ""})


# ---------------- 素材清单 ----------------
def cmd_list_outputs(a):
    d = Path(a.output_dir)
    items = []
    if d.is_dir():
        for p in sorted(d.rglob("*")):
            if p.is_file():
                items.append({"path": str(p), "rel": str(p.relative_to(d)),
                              "size": p.stat().st_size})
    out({"ok": True, "items": items, "count": len(items)})


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("check_env")
    p.set_defaults(func=cmd_check_env)

    p = sub.add_parser("distill")
    p.add_argument("--input", required=True)
    p.add_argument("--transcript", default="")
    p.add_argument("--output-dir", required=True)
    p.add_argument("--depth", default="quick")
    p.add_argument("--timeout", default="3600")
    p.set_defaults(func=cmd_distill)

    p = sub.add_parser("list_outputs")
    p.add_argument("--output-dir", required=True)
    p.set_defaults(func=cmd_list_outputs)

    a = ap.parse_args()
    try:
        a.func(a)
    except Exception as e:
        out({"ok": False, "error": repr(e)})


if __name__ == "__main__":
    main()

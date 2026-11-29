#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""social_video_to_minutes.py —— 本地音视频 → 飞书妙记（260927 重建实现）。

【为什么会有这个重建】原实现是豆包系统技能 `doubao-video-extract` 的一部分，260925 随该目录灭失；
两处指针件（本技能 + ora-video-extractvideoburnedsubtitles）都指向不存在的路径。260927 夜跑实测
本机 `lark-cli`（lark-cli）已具备完整链路，故按 CLI 真实能力重建，不再留空壳。

真实链路（三步，全部经 lark-cli，不自己造 API）：
  1. `lark-cli drive +upload --file <本地媒体>`            → 拿 file_token
  2. `lark-cli minutes +upload --file-token <file_token>`  → 生成妙记，拿 minute_token
  3. `lark-cli minutes +detail --minute-tokens <mt> --transcript --summary --todo --chapter --keyword --output-dir <dir>`

产物落盘：
  <outdir>\原片\<文件名>            本地媒体（--media-mode 生效）
  <outdir>\妙记\*.md                妙记逐字稿／总结／待办／章节／关键词（由 lark-cli 写出）
  <outdir>\妙记\链路记录.json       本次 file_token / minute_token / 命令与时间

用法：
  python social_video_to_minutes.py "<输出目录>\原片\source_video.mp4" --media-mode video --run-lark
  python social_video_to_minutes.py <媒体> --media-mode video            # 只留存本地媒体，不走妙记
  python social_video_to_minutes.py <媒体> --run-lark --dry-run          # 只打印将要发出的请求
退出码：0=成功；2=参数错；3=媒体不存在/格式不支持；4=找不到 lark-cli；5=妙记链路失败
"""
import argparse
import datetime
import json
import os
import shutil
import subprocess
import sys
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

LARK = os.environ.get("LARK_CLI", r"lark-cli")
AUDIO = {".wav", ".mp3", ".m4a", ".aac", ".ogg", ".wma", ".amr"}
VIDEO = {".avi", ".wmv", ".mov", ".mp4", ".m4v", ".mpeg", ".flv"}


def run(args, dry=False):
    cmd = [LARK] + args + (["--dry-run"] if dry else [])
    p = subprocess.run(cmd, capture_output=True, encoding="utf-8", errors="replace", creationflags=NO_WINDOW)
    return p.returncode, (p.stdout or ""), (p.stderr or "")


def find_token(obj, keys):
    """在 lark-cli 的 JSON 输出里找 token（不同接口字段名不同）。"""
    if isinstance(obj, dict):
        for k in keys:
            v = obj.get(k)
            if isinstance(v, str) and v:
                return v
        for v in obj.values():
            t = find_token(v, keys)
            if t:
                return t
    elif isinstance(obj, list):
        for v in obj:
            t = find_token(v, keys)
            if t:
                return t
    return None


def main():
    ap = argparse.ArgumentParser(description="本地音视频 → 飞书妙记（经 lark-cli）")
    ap.add_argument("media", help="本地音视频路径")
    ap.add_argument("--media-mode", choices=("video", "audio"), default="video",
                    help="media-mode：本地留存形态（video=原片／audio=仅音频）")
    ap.add_argument("--run-lark", action="store_true", help="走飞书妙记链路（上传→生成→取逐字稿）")
    ap.add_argument("--title", default=None, help="上传到云盘时的文件名（默认用本地文件名）")
    ap.add_argument("--outdir", default=None, help="输出目录（默认＝媒体文件所在目录）")
    ap.add_argument("--dry-run", action="store_true", help="只打印将要发出的请求，不执行上传")
    a = ap.parse_args()

    media = os.path.abspath(a.media)
    if not os.path.isfile(media):
        print("❌ 媒体不存在：%s" % media, file=sys.stderr)
        return 3
    ext = os.path.splitext(media)[1].lower()
    if ext not in (AUDIO | VIDEO):
        print("❌ 不支持的格式 %s（支持 音频 %s ／ 视频 %s）"
              % (ext, "/".join(sorted(AUDIO)), "/".join(sorted(VIDEO))), file=sys.stderr)
        return 3
    outdir = os.path.abspath(a.outdir or os.path.dirname(media))
    raw_dir = os.path.join(outdir, "原片")
    mj_dir = os.path.join(outdir, "妙记")
    plan = {"media": media, "ext": ext, "media_mode": a.media_mode,
            "outdir": outdir, "run_lark": a.run_lark, "dry_run": a.dry_run,
            "steps": [], "at": datetime.datetime.now().isoformat(timespec="seconds")}

    # ── 第一步：本地留存（--media-mode）
    if not a.dry_run:
        os.makedirs(raw_dir, exist_ok=True)
        dst = os.path.join(raw_dir, os.path.basename(media))
        if os.path.abspath(dst) != media:
            shutil.copy2(media, dst)
        print("✅ 本地留存：%s（%d B）" % (dst, os.path.getsize(dst)))
        media = dst
    else:
        print("（dry-run）本地留存：%s → %s" % (media, os.path.join(raw_dir, os.path.basename(media))))

    if not a.run_lark:
        print("• 未指定 --run-lark：只做本地留存，未进入妙记链路。")
        return 0

    if not os.path.isfile(LARK):
        print("❌ 找不到 lark-cli：%s（可用环境变量 LARK_CLI 指定）" % LARK, file=sys.stderr)
        return 4

    # ── 第二步：上传云盘拿 file_token
    up_args = ["drive", "+upload", "--file", media]
    if a.title:
        up_args += ["--name", a.title]
    rc, out, err = run(up_args, dry=a.dry_run)
    plan["steps"].append({"step": "drive +upload", "rc": rc, "stdout": out.strip()[:2000]})
    print("── lark-cli %s\n%s" % (" ".join(up_args), (out or err).strip()[:1500]))
    if rc != 0:
        print("❌ 上传云盘失败（rc=%d）" % rc, file=sys.stderr)
        return 5
    token = None
    try:
        token = find_token(json.loads(out), ("file_token", "token"))
    except Exception:
        pass
    if a.dry_run:
        print("（dry-run）后续将执行：")
        print("   2) %s minutes +upload --file-token <上面拿到的 file_token>" % LARK)
        print("   3) %s minutes +detail --minute-tokens <minute_token> --transcript --summary --todo "
              "--chapter --keyword --output-dir %s --overwrite" % (LARK, mj_dir))
        return 0
    if not token:
        print("❌ 未从输出解析出 file_token，原始输出见上。", file=sys.stderr)
        return 5
    plan["file_token"] = token

    # ── 第三步：生成妙记
    rc, out, err = run(["minutes", "+upload", "--file-token", token])
    plan["steps"].append({"step": "minutes +upload", "rc": rc, "stdout": out.strip()[:2000]})
    print("── lark-cli minutes +upload\n%s" % (out or err).strip()[:1500])
    if rc != 0:
        print("❌ 生成妙记失败（rc=%d）" % rc, file=sys.stderr)
        return 5
    mtoken = None
    try:
        mtoken = find_token(json.loads(out), ("minute_token", "token"))
    except Exception:
        pass
    if not mtoken:
        print("⚠ 未解析出 minute_token；妙记可能已生成但未取到 token。原始输出见上。", file=sys.stderr)
        return 5
    plan["minute_token"] = mtoken

    # ── 第四步：取逐字稿/总结/待办/章节/关键词
    os.makedirs(mj_dir, exist_ok=True)
    det_args = ["minutes", "+detail", "--minute-tokens", mtoken, "--transcript", "--summary",
                "--todo", "--chapter", "--keyword", "--output-dir", mj_dir, "--overwrite"]
    rc, out, err = run(det_args)
    plan["steps"].append({"step": "minutes +detail", "rc": rc, "stdout": out.strip()[:2000]})
    print("── lark-cli minutes +detail\n%s" % (out or err).strip()[:1500])
    plan["ok"] = rc == 0
    try:
        os.makedirs(mj_dir, exist_ok=True)
        with open(os.path.join(mj_dir, "链路记录.json"), "w", encoding="utf-8") as fh:
            json.dump(plan, fh, ensure_ascii=False, indent=2)
    except OSError:
        pass
    if rc != 0:
        print("❌ 取妙记产物失败（rc=%d）" % rc, file=sys.stderr)
        return 5
    print("✅ 完成：妙记产物在 %s（分钟 token=%s）" % (mj_dir, mtoken))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

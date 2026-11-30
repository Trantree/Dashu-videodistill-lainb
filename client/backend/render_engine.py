# -*- coding: utf-8 -*-
"""render_engine.py - 竖屏出片：文本 → 图片卡 → 静音竖屏视频（可选配音）

几何铁律：任何 resize 必须等比缩放 + 居中留白，禁止直接改画幅拉伸。
"""

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
try:
    from PIL import Image, ImageDraw, ImageFont
except Exception as e:  # pragma: no cover
    print(f"缺少 Pillow：{e}", file=sys.stderr)
    sys.exit(2)

W, H = 1080, 1920
BG = (17, 20, 26)
FG = (243, 245, 248)
ACCENT = (255, 176, 46)
FONT_CANDIDATES = [r"C:\Windows\Fonts\msyh.ttc", r"C:\Windows\Fonts\msyhl.ttc",
                   r"C:\Windows\Fonts\simhei.ttf"]


def pick_font(size):
    for p in FONT_CANDIDATES:
        if Path(p).is_file():
            try:
                f = ImageFont.truetype(p, size)
                if f.getbbox("测"):
                    return f, p
            except Exception:
                continue
    raise RuntimeError("未找到可加载的中文字体（需 msyh.ttc / simhei.ttf）")


def wrap(draw, text, font, max_w):
    lines, cur = [], ""
    for ch in text:
        t = cur + ch
        if draw.textbbox((0, 0), t, font=font)[2] <= max_w:
            cur = t
        else:
            if cur:
                lines.append(cur)
            cur = ch
    if cur:
        lines.append(cur)
    return lines


def fit_image(img, box_w, box_h):
    """等比缩放 + 居中留白（禁止非等比拉伸）。"""
    s = min(box_w / img.width, box_h / img.height)
    nw, nh = max(1, int(img.width * s)), max(1, int(img.height * s))
    return img.resize((nw, nh), Image.LANCZOS), (nw, nh)


def make_card(title, body, footer, out_png, font_title, font_body, font_foot, img_path=None):
    canvas = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(canvas)
    # 顶部色条
    d.rectangle([0, 0, W, 14], fill=ACCENT)
    margin = 90
    y = 150
    for ln in wrap(d, title, font_title, W - margin * 2):
        d.text((margin, y), ln, font=font_title, fill=FG)
        y += font_title.size + 18
    y += 30
    d.line([margin, y, W - margin, y], fill=(60, 66, 78), width=3)
    y += 50
    if img_path:
        try:
            im = Image.open(img_path).convert("RGB")
            im, (nw, nh) = fit_image(im, W - margin * 2, 900)
            canvas.paste(im, ((W - nw) // 2, y))
            y += nh + 50
        except Exception as e:
            d.text((margin, y), f"[图片载入失败] {e}", font=font_body, fill=(230, 120, 120))
            y += 120
    for ln in wrap(d, body, font_body, W - margin * 2):
        d.text((margin, y), ln, font=font_body, fill=(214, 219, 228))
        y += font_body.size + 16
    d.text((margin, H - 140), footer, font=font_foot, fill=(150, 157, 170))
    canvas.save(out_png)


def run(cmd, timeout=1800):
    p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                       errors="replace", timeout=timeout, creationflags=NO_WINDOW)
    return p.returncode, p.stdout or "", p.stderr or ""


def render(title, body, footer, outdir, image=None, seconds=6, fps=24, audio=None):
    outdir = Path(outdir).resolve()
    outdir.mkdir(parents=True, exist_ok=True)
    ft, fp = pick_font(66)
    fb, _ = pick_font(42)
    ff, _ = pick_font(32)
    png = outdir / "card.png"
    make_card(title, body, footer, png, ft, fb, ff, image)
    mp4 = outdir / "output.mp4"
    cmd = ["ffmpeg", "-y", "-loop", "1", "-i", str(png)]
    if audio:
        cmd += ["-i", str(audio)]
    else:
        cmd += ["-f", "lavfi", "-i", "anullsrc=channel_layout=stereo:sample_rate=44100"]
    cmd += ["-t", str(seconds), "-r", str(fps), "-c:v", "libx264", "-pix_fmt", "yuv420p"]
    cmd += ["-shortest", "-c:a", "aac", str(mp4)]
    rc, so, se = run(cmd)
    return {"png": str(png), "mp4": str(mp4), "rc": rc,
            "font": fp, "stderr": se[-2000:],
            "size": mp4.stat().st_size if mp4.is_file() else 0,
            "ok": rc == 0 and mp4.is_file()}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--title", required=True)
    ap.add_argument("--body", required=True)
    ap.add_argument("--footer", default="大树析研士 · 视频分析")
    ap.add_argument("--out", required=True)
    ap.add_argument("--image", default="")
    ap.add_argument("--seconds", type=int, default=6)
    ap.add_argument("--fps", type=int, default=24)
    ap.add_argument("--audio", default="")
    a = ap.parse_args()
    try:
        res = render(a.title, a.body, a.footer, a.out, a.image or None, a.seconds, a.fps, a.audio or None)
    except Exception as e:
        res = {"ok": False, "error": repr(e)}
    res["ok"] = bool(res.get("ok"))
    sys.stdout.write("__JSON__" + json.dumps(res, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()

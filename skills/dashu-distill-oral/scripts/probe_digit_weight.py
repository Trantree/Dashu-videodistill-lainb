#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""阿拉伯数字 → 口播等义字 权重实测（dashu-distill-oral）。

为什么需要：基线样本全部用汉字数字（三百七十六），而实际写稿常用阿拉伯数字（376）。
若只数汉字，`376` 会被算成 0 字，时长被系统性低估。本脚本用同一音色、同一语速
合成「汉字数字版 vs 阿拉伯数字版」对照，实测两者时长，反推每个阿拉伯数字等价多少汉字。

依赖：edge_tts（已在本机 Python 环境）、ffprobe（PATH 内）。
输出：assets/digit_probe_261107.jsonl，并在终端打印逐位权重。
退出码：0=正常，2=依赖缺失或合成失败。

注意：这是「重新测量」工具，不是每次校验都要跑；权重结果已写入
oral_lint.DIGIT_WEIGHT 与 speech_rate.count_chars。
"""

from __future__ import annotations

import argparse
import asyncio
import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SKILL_ROOT = HERE.parent
DEFAULT_OUT = SKILL_ROOT / "assets" / "digit_probe_261107.jsonl"
DEFAULT_TMP = Path(r"C:\Users\Administrator\AppData\Local\Temp\oral_digit_probe")

VOICE = "zh-CN-YunjianNeural"
RATE = "+8%"
CPS = 3.9683  # assets/speech_rate_baseline.json 的 median

PAIRS = [
    ("p1", "省十mock exam物理组：本科三百七十六，特控四百三十，二幺幺锚点五百一十六。",
             "省十mock exam物理组：本科376，特控430，211锚点516。"),
    ("p2", "mock exam五百分，换算exam约五百八十一，离二幺幺线差十六分。",
             "mock exam500分，换算exam约581，离211线差16分。"),
    ("p3", "都考四百二十分：省十mock exam换算约五百零三，A十联盟约四百六十四，差三十九分。",
             "都考420分：省十mock exam换算约503，A十联盟约464，差39分。"),
]


def cjk(text: str) -> int:
    return len(re.findall(r"[\u4e00-\u9fff]", text))


def digits(text: str) -> int:
    return len(re.findall(r"\d", text))


def duration(path: Path) -> float:
    r = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
        capture_output=True, text=True, check=True)
    return float(r.stdout.strip())


async def synth(text: str, path: Path) -> None:
    import edge_tts
    await edge_tts.Communicate(text, VOICE, rate=RATE).save(str(path))


async def run(out_path: Path, tmp: Path) -> int:
    try:
        import edge_tts  # noqa: F401
    except Exception:
        print("[FATAL] 缺 edge_tts，无法实测数字权重")
        return 2
    tmp.mkdir(parents=True, exist_ok=True)
    rows = []
    for pid, cn, ar in PAIRS:
        f_cn, f_ar = tmp / f"{pid}_cn.mp3", tmp / f"{pid}_ar.mp3"
        try:
            await synth(cn, f_cn)
            await synth(ar, f_ar)
        except Exception as exc:
            print(f"[FATAL] 合成失败（{pid}）：{exc}")
            return 2
        d_cn, d_ar = duration(f_cn), duration(f_ar)
        base = cjk(ar)
        dg = digits(ar)
        equiv = d_ar * CPS
        weight = (equiv - base) / dg if dg else 0.0
        row = {"pair": pid, "cn_text": cn, "ar_text": ar,
               "cn_seconds": round(d_cn, 3), "ar_seconds": round(d_ar, 3),
               "ar_cjk": base, "ar_digits": dg, "ar_equiv_chars": round(equiv, 3),
               "digit_weight": round(weight, 4),
               "cn_ref_seconds": round(cjk(cn) / CPS, 3)}
        rows.append(row)
        print(f"{pid}｜中文版 {d_cn:.3f}s｜阿拉伯版 {d_ar:.3f}s｜{base} 汉字 + {dg} 数字"
              f"｜等义 {equiv:.2f} 字｜逐位权重 {weight:.3f}")
    weights = [r["digit_weight"] for r in rows if r["ar_digits"]]
    mean = sum(weights) / len(weights)
    payload = {
        "schema": "dashu-distill-oral/digit-probe@1",
        "voice": VOICE, "rate": RATE, "cps_used": CPS,
        "method": "同音色同语速合成汉字数字版与阿拉伯数字版，ffprobe 取时长，按 cps 折算等义字数后反推逐位权重",
        "mean_weight": round(mean, 4),
        "min_weight": round(min(weights), 4),
        "max_weight": round(max(weights), 4),
        "rows": rows,
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    (out_path.parent / "digit_probe_261107_summary.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"均值 {mean:.3f}｜区间 {min(weights):.3f}–{max(weights):.3f}｜落盘 {out_path}")
    return 0


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    ap = argparse.ArgumentParser(description="阿拉伯数字口播等义权重实测")
    ap.add_argument("--out", default=str(DEFAULT_OUT))
    ap.add_argument("--tmp", default=str(DEFAULT_TMP))
    args = ap.parse_args()
    return asyncio.run(run(Path(args.out), Path(args.tmp)))


if __name__ == "__main__":
    raise SystemExit(main())

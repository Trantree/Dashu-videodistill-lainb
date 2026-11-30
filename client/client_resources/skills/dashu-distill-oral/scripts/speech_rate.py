#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""口播语速折算器（dashu-distill-oral）。

口径（与 dashu-distill-cliptips 统一，261107）：
  字数 = 汉字 1 计；阿拉伯数字逐位 1.2 计（实测权重，3 组同音色对照 1.06–1.31）；
         标点、空格、英文字母不计。
  秒数 = 音频实测时长（ffprobe format=duration），不是目标时长、不是感觉。

适用边界：本基线只覆盖 edge-tts zh-CN-YunjianNeural +8% 的朗读稿折算。
  真人播讲是另一套语速（dashu-distill-cliptips 基线 4.84 字/秒，n=69），两者不可互换。

三个子命令：
  measure   从样本 JSONL 复算语速基线（--write-baseline 落盘）
  estimate  字数 → 预估秒数
  budget    目标秒数 → 可用字数

退出码：0=正常，2=输入缺失或不可解析。
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
from pathlib import Path

SKILL_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_BASELINE = SKILL_ROOT / "assets" / "speech_rate_baseline.json"
DEFAULT_SAMPLES = SKILL_ROOT / "assets" / "rate_samples_261107.jsonl"
CJK = None  # 延迟编译，避免顶层 import re 浪费


def count_chars(text: str) -> int:
    """按基线口径计字：汉字 1 计；阿拉伯数字按实测权重 1.2 计（与 oral_lint 同口径）。"""
    import re
    cjk = len(re.findall(r"[\u4e00-\u9fff]", text))
    digits = len(re.findall(r"\d", text))
    return cjk + round(digits * 1.2)


def percentile(values: list[float], p: float) -> float:
    """线性插值分位数（与 numpy 默认口径一致）。"""
    if not values:
        raise ValueError("空样本无法计算分位数")
    s = sorted(values)
    if len(s) == 1:
        return s[0]
    pos = (len(s) - 1) * p
    lo = int(pos)
    hi = min(lo + 1, len(s) - 1)
    return s[lo] + (s[hi] - s[lo]) * (pos - lo)


def load_samples(path: Path) -> list[dict]:
    rows = []
    with path.open(encoding="utf-8") as fh:
        for lineno, line in enumerate(fh, 1):
            line = line.strip()
            if not line:
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError as exc:
                raise SystemExit(f"[FATAL] 样本第 {lineno} 行不是合法 JSON：{exc}")
            text = row.get("text", "")
            if "chars" not in row:
                row["chars"] = count_chars(text)
            if not row.get("seconds") or float(row["seconds"]) <= 0:
                raise SystemExit(f"[FATAL] 样本第 {lineno} 行 seconds 缺失或非正数")
            row["seconds"] = float(row["seconds"])
            if row["chars"] <= 0:
                raise SystemExit(f"[FATAL] 样本第 {lineno} 行 chars 为 0")
            rows.append(row)
    if not rows:
        raise SystemExit(f"[FATAL] 样本为空：{path}")
    return rows


def compute_stats(rows: list[dict], voice: str, rate: str) -> dict:
    cps_list = [r["chars"] / r["seconds"] for r in rows]
    chars = sum(r["chars"] for r in rows)
    seconds = sum(r["seconds"] for r in rows)
    weighted = chars / seconds
    median = statistics.median(cps_list)
    max_dev = max(abs(v - median) / median for v in cps_list)
    videos = sorted({r.get("video", "?") for r in rows})
    return {
        "schema": "dashu-distill-oral/speech-rate-baseline@1",
        "voice": voice,
        "rate": rate,
        "scope": "仅 edge-tts 朗读稿折算；真人播讲见 dashu-distill-cliptips 基线 4.84 字/秒（n=69），不可互换",
        "char_rule": "汉字 1 计；阿拉伯数字逐位 1.2 计（3 组同音色对照实测 1.06–1.31）；标点/空格/英文不计 —— 与 dashu-distill-cliptips:speech_chars 同口径",
        "seconds_rule": "ffprobe -show_entries format=duration，取每段配音 wav 实测时长",
        "samples": {
            "count": len(rows),
            "chars": chars,
            "seconds": round(seconds, 3),
            "videos": videos,
        },
        "cps": {
            "weighted": round(weighted, 4),
            "mean": round(statistics.mean(cps_list), 4),
            "median": round(median, 4),
            "p10": round(percentile(cps_list, 0.10), 4),
            "p90": round(percentile(cps_list, 0.90), 4),
            "min": round(min(cps_list), 4),
            "max": round(max(cps_list), 4),
            "max_abs_dev_from_median_pct": round(max_dev * 100, 1),
        },
        "cpm_median": round(median * 60, 1),
        "cps_at_0pct_linear": round(median / (1 + float(rate.strip('%')) / 100), 4),
        "tolerance_pct": 15,
        "tolerance_note": "单段相对中位 cps 的容差取 15%：由本基线 15 段实测的最大偏差向上取整得到，不是拍脑袋",
    }


def cmd_measure(args: argparse.Namespace) -> int:
    samples = Path(args.samples)
    if not samples.exists():
        print(f"[FATAL] 样本不存在：{samples}")
        return 2
    rows = load_samples(samples)
    stats = compute_stats(rows, args.voice, args.rate)
    if args.write_baseline:
        out = Path(args.write_baseline)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(stats, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"[OK] 基线已写入：{out}")
    print(f"样本 {stats['samples']['count']} 段｜{stats['samples']['chars']} 字｜{stats['samples']['seconds']} 秒｜来源 {','.join(stats['samples']['videos'])}")
    print(f"加权 cps {stats['cps']['weighted']}（{round(stats['cps']['weighted']*60,1)} 字/分）")
    print(f"中位 cps {stats['cps']['median']}；均值 {stats['cps']['mean']}；P10 {stats['cps']['p10']}；P90 {stats['cps']['p90']}")
    print(f"单段相对中位最大偏差 {stats['cps']['max_abs_dev_from_median_pct']}%（判据容差 {stats['tolerance_pct']}%）")
    print(f"折 +0% 线性近似 cps {stats['cps_at_0pct_linear']}")
    if args.json:
        print(json.dumps(stats, ensure_ascii=False, indent=2))
    return 0


def load_baseline(path: str | None) -> dict:
    p = Path(path) if path else DEFAULT_BASELINE
    if not p.exists():
        raise SystemExit(f"[FATAL] 基线不存在：{p}；先跑 measure --write-baseline")
    return json.loads(p.read_text(encoding="utf-8"))


def cmd_estimate(args: argparse.Namespace) -> int:
    base = load_baseline(args.baseline)
    cps = float(base["cps"]["median"])
    chars = args.chars if args.chars is not None else count_chars(args.text or "")
    if chars <= 0:
        print("[FATAL] 字数为 0（--chars 或 --text 至少给一个）")
        return 2
    seconds = chars / cps
    print(f"{chars} 字 ÷ {cps} 字/秒 = {seconds:.2f} 秒（语速基线：{base['voice']} {base['rate']}）")
    print(f"参考区间：{chars/float(base['cps']['p90']):.2f}–{chars/float(base['cps']['p10']):.2f} 秒（P90–P10 语速）")
    return 0


def cmd_budget(args: argparse.Namespace) -> int:
    base = load_baseline(args.baseline)
    cps = float(base["cps"]["median"])
    if args.duration <= 0:
        print("[FATAL] --duration 必须为正数")
        return 2
    speech = max(0.0, args.duration - args.overhead)
    chars = int(round(speech * cps))
    print(f"目标 {args.duration:g}s｜非口播开销 {args.overhead:g}s｜可用于口播 {speech:g}s")
    print(f"字数预算 {chars} 字（中位语速 {cps} 字/秒）")
    print(f"参考区间 {int(round(speech*float(base['cps']['median'])))} 字；快语速上限 {int(round(speech*float(base['cps']['p90'])))} 字，慢语速下限 {int(round(speech*float(base['cps']['p10'])))} 字")
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="口播语速折算器（实测基线）")
    sub = p.add_subparsers(dest="cmd", required=True)

    m = sub.add_parser("measure", help="从样本 JSONL 复算语速基线")
    m.add_argument("--samples", default=str(DEFAULT_SAMPLES))
    m.add_argument("--voice", default="edge-tts zh-CN-YunjianNeural")
    m.add_argument("--rate", default="+8%")
    m.add_argument("--write-baseline", default="")
    m.add_argument("--json", action="store_true")
    m.set_defaults(func=cmd_measure)

    e = sub.add_parser("estimate", help="字数 → 预估秒数")
    e.add_argument("--chars", type=int)
    e.add_argument("--text", default="")
    e.add_argument("--baseline", default=None)
    e.set_defaults(func=cmd_estimate)

    b = sub.add_parser("budget", help="目标秒数 → 字数预算")
    b.add_argument("--duration", type=float, required=True)
    b.add_argument("--overhead", type=float, default=4.0, help="片头片尾与段间静音合计秒数，默认 4.0")
    b.add_argument("--baseline", default=None)
    b.set_defaults(func=cmd_budget)
    return p


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    args = build_parser().parse_args()
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())

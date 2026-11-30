#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""口播改写器（dashu-distill-oral）。

两种模式：
  spoken    书面语 → 口语：按真源替换表逐行替换，输出对照表（行号/原词/改词/次数/原句）
  compress  长稿 → 短视频稿：按信息密度打分取舍，输出保留/删除理由表与折算时长

诚实边界：压缩只做「选句 + 排序保持」，不改写语义、不编造事实；产出是素材稿，
要变成能拍的口播稿，仍需补钩子与唯一 CTA，再过 oral_lint。

退出码：0=正常，1=有输入但没产出，2=输入缺失。
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import oral_lint  # noqa: E402

SKILL_ROOT = HERE.parent
DEFAULT_BASELINE = SKILL_ROOT / "assets" / "speech_rate_baseline.json"
DEFAULT_MAP = SKILL_ROOT / "assets" / "spoken_rewrite_map.json"

CONTRAST = ["别只", "先别", "不是", "反而", "其实", "白搭", "没意义", "不能直接", "误区", "错了", "越"]
ADDRESS = ["家长", "考生", "同学", "各位"]


def count_chars(text: str) -> int:
    return oral_lint.count_chars(text)


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8-sig")


def build_pattern(entries: list[dict]) -> tuple[re.Pattern, dict]:
    ordered = sorted(entries, key=lambda e: len(e["from"]), reverse=True)
    pattern = re.compile("|".join(re.escape(e["from"]) for e in ordered))
    return pattern, {e["from"]: e for e in ordered}


def spoken(text: str, entries: list[dict]) -> tuple[str, list[dict]]:
    pattern, lut = build_pattern(entries)
    out_lines = []
    hits: list[dict] = []
    for lineno, line in enumerate(text.splitlines(), 1):
        original = line

        def repl(m: re.Match) -> str:
            e = lut[m.group(0)]
            hits.append({"line": lineno, "from": e["from"], "to": e["to"],
                         "kind": e["kind"], "snippet": original.strip()[:36]})
            return e["to"]

        out_lines.append(pattern.sub(repl, line))
    return "\n".join(out_lines) + "\n", hits


def score_sentence(sentence: str, index: int, total: int) -> tuple[int, list[str]]:
    chars = count_chars(sentence)
    score = 0
    reasons = []
    if index == 0:
        score += 5
        reasons.append("开篇+5")
    if index == total - 1:
        score += 4
        reasons.append("收尾+4")
    if oral_lint.numeric_points(sentence):
        score += 3
        reasons.append("含数字+3")
    if any(k in sentence for k in CONTRAST):
        score += 2
        reasons.append("含反差+2")
    if "？" in sentence or "?" in sentence:
        score += 2
        reasons.append("含提问+2")
    if any(k in sentence for k in ADDRESS):
        score += 1
        reasons.append("含称呼+1")
    if 6 <= chars <= 20:
        score += 1
        reasons.append("句长适中+1")
    if chars > 35:
        score -= 2
        reasons.append("句长>35-2")
    return score, reasons


def extract_sentences(text: str) -> list[str]:
    m = re.match(r"^\s*---\s*\n.*?\n---\s*\n", text, re.S)
    if m:
        text = text[m.end():]
    lines = []
    for line in text.splitlines():
        s = line.strip()
        if not s:
            continue
        if s.startswith(("#", ">", "|")):
            continue
        if re.fullmatch(r"\*\*[^*]+\*\*", s):
            continue
        if re.match(r"^\d+[.、)]\s", s):
            continue
        s = re.sub(r"^[-*+]\s+", "", s).replace("**", "")
        if count_chars(s) < 6 and not re.search(r"[。！？!?]", s):
            continue
        head = re.split(r"[:：]", s, maxsplit=1)
        if len(head) > 1 and count_chars(head[0]) <= 4 and not re.search(r"[。！？!?]", s):
            continue
        lines.append(s)
    body = "".join(lines)
    raw = [p.strip() for p in re.split(r"(?<=[。！？!?；;])", body) if p.strip()]
    merged: list[str] = []
    buf = ""
    for p in raw:
        if count_chars(p) < 6:
            buf += p
            continue
        merged.append(buf + p)
        buf = ""
    if buf:
        if merged:
            merged[-1] += buf
        else:
            merged.append(buf)
    return [p for p in merged if count_chars(p) >= 4]


def compress(text: str, target_s: float, cps: float, overhead: float) -> tuple[str, list[dict], dict]:
    sentences = extract_sentences(text)
    if not sentences:
        raise ValueError("没有抽到可压缩的句子")
    total = len(sentences)
    budget = int(round(max(0.0, target_s - overhead) * cps))
    scored = []
    for i, s in enumerate(sentences):
        sc, why = score_sentence(s, i, total)
        scored.append({"index": i, "text": s, "chars": count_chars(s), "score": sc,
                       "reasons": why, "keep": False, "cut_reason": ""})
    must = {scored[0]["index"], scored[-1]["index"]}
    used = sum(scored[i]["chars"] for i in must)
    for item in scored:
        if item["index"] in must:
            item["keep"] = True
            item["cut_reason"] = "开篇/收尾必留"
    candidates = sorted((x for x in scored if x["index"] not in must),
                        key=lambda x: (-x["score"], x["index"]))
    for item in candidates:
        if item["score"] <= 0:
            item["cut_reason"] = "无信息加分项，不用来凑预算"
            continue
        if used + item["chars"] <= budget:
            item["keep"] = True
            item["cut_reason"] = "在预算内且分值靠前"
            used += item["chars"]
        else:
            item["cut_reason"] = f"超预算（已用 {used}/{budget} 字）"
    kept = [x for x in scored if x["keep"]]
    out = [f"# 压缩稿（目标 {target_s:g}s）", "",
           f"> 预算 {budget} 字｜实选 {used} 字｜句数 {len(kept)}/{total}｜"
           f"预估口播 {used/cps:.1f}s + 开销 {overhead:g}s = {used/cps+overhead:.1f}s", ""]
    for x in kept:
        out.append(x["text"])
        out.append("")
    stats = {"sentences": total, "kept": len(kept), "budget": budget, "chars": used,
             "pred_s": round(used / cps + overhead, 2),
             "orig_chars": sum(x["chars"] for x in scored),
             "ratio_pct": round(used / sum(x["chars"] for x in scored) * 100, 1)}
    return "\n".join(out) + "\n", scored, stats


def table_spoken(hits: list[dict]) -> str:
    out = ["# 书面语 → 口语 替换表", "",
           "> 依据：assets/spoken_rewrite_map.json（自建表，来源见该文件 note）", "",
           "| 行 | 类别 | 原词 | 改后 | 原句片段 |", "|---:|---|---|---|---|"]
    for h in hits:
        out.append(f"| {h['line']} | {h['kind']} | {h['from']} | {h['to'] or '（删除）'} | {h['snippet']} |")
    out.append("")
    out.append(f"合计 {len(hits)} 处。")
    return "\n".join(out) + "\n"


def table_compress(scored: list[dict]) -> str:
    out = ["# 压缩取舍表", "", "| # | 句（截断） | 字数 | 分值 | 决定 | 理由 |", "|---:|---|---:|---:|---|---|"]
    for x in scored:
        decision = "保留" if x["keep"] else "删除"
        text = x["text"][:34].replace("|", "／")
        out.append(f"| {x['index']+1} | {text} | {x['chars']} | {x['score']} | {decision} | {x['cut_reason']}；{'、'.join(x['reasons']) or '无加分项'} |")
    return "\n".join(out) + "\n"


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    ap = argparse.ArgumentParser(description="口播改写器（书面→口语 / 长稿→短视频稿）")
    ap.add_argument("--input", required=True)
    ap.add_argument("--mode", choices=["spoken", "compress", "all"], default="all")
    ap.add_argument("--target", type=float, default=45, help="压缩目标成片秒数")
    ap.add_argument("--overhead", type=float, default=4.0)
    ap.add_argument("--out-dir", default="")
    ap.add_argument("--map", default=str(DEFAULT_MAP))
    ap.add_argument("--baseline", default=str(DEFAULT_BASELINE))
    args = ap.parse_args()

    src = Path(args.input)
    if not src.exists():
        print(f"[FATAL] 输入不存在：{src}")
        return 2
    text = read_text(src)
    out_dir = Path(args.out_dir) if args.out_dir else src.parent
    out_dir.mkdir(parents=True, exist_ok=True)
    baseline = json.loads(Path(args.baseline).read_text(encoding="utf-8"))
    cps = float(baseline["cps"]["median"])
    produced = 0

    if args.mode in ("spoken", "all"):
        mapping = json.loads(Path(args.map).read_text(encoding="utf-8"))
        new_text, hits = spoken(text, mapping["entries"])
        p1 = out_dir / f"{src.stem}_口语版.md"
        p2 = out_dir / f"{src.stem}_替换表.md"
        p1.write_text(new_text, encoding="utf-8")
        p2.write_text(table_spoken(hits), encoding="utf-8")
        print(f"[OK] 口语版：{p1}｜替换 {len(hits)} 处")
        print(f"[OK] 替换表：{p2}")
        produced += 1

    if args.mode in ("compress", "all"):
        new_text, scored, stats = compress(text, args.target, cps, args.overhead)
        p1 = out_dir / f"{src.stem}_压缩版_{args.target:g}s.md"
        p2 = out_dir / f"{src.stem}_取舍表_{args.target:g}s.md"
        p1.write_text(new_text, encoding="utf-8")
        p2.write_text(table_compress(scored), encoding="utf-8")
        print(f"[OK] 压缩稿：{p1}")
        print(f"     原文 {stats['orig_chars']} 字 → 保留 {stats['chars']} 字（{stats['ratio_pct']}%）｜"
              f"{stats['kept']}/{stats['sentences']} 句｜预估 {stats['pred_s']}s / 目标 {args.target:g}s")
        print(f"[OK] 取舍表：{p2}")
        print("[!] 压缩稿是选句结果，不是成稿；补钩子与唯一 CTA 后跑 oral_lint 再拍")
        produced += 1

    return 0 if produced else 1


if __name__ == "__main__":
    raise SystemExit(main())

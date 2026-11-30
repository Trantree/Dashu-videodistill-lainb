#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""口播出稿器（dashu-distill-oral）。

输入主题 + 目标人群 + 时长 + 可核事实，输出带钩子/主体/CTA 的分段稿，
字数按实测语速基线折算，并在落盘后自动过一遍 oral_lint。

这不是「自动写好文案」——事实必须由调用方给，工具只负责：
  1. 按语速算字数预算并分配到三段
  2. 套用真源钩子公式
  3. 生成可被 oral_lint 直接校验的稿子
  4. 出稿即校验，不通过就红

退出码：0=出稿且校验 PASS，1=出稿但校验 FAIL，2=输入不足。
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

HOOK_TEMPLATES = {
    "contrast": "{topic}，别只看分数。{fact}",
    "question": "{topic}？{fact}",
    "number": "{fact}，{topic}就看这个。",
    "address": "各位{audience}，{topic}，{fact}",
}
ORDINALS = ["第一", "第二", "第三", "第四", "第五"]
DEFAULT_CTA = "想细算，把分数和选科打评论区，仅供参考。"


def count_chars(text: str) -> int:
    return oral_lint.count_chars(text)


def split_fact(fact: str) -> tuple[str, list[str]]:
    """把一条事实拆成「钩子可用短句 + 其余从句」，不丢信息。"""
    body = fact.strip().rstrip("。！？")
    parts = [p.strip() for p in re.split(r"[，,；;、]", body) if p.strip()]
    if not parts:
        return fact, []
    return parts[0], parts[1:]


def build_draft(args: argparse.Namespace, baseline: dict) -> tuple[str, dict]:
    cps = float(baseline["cps"]["median"])
    speech_s = max(0.0, args.duration - args.overhead)
    total_budget = int(round(speech_s * cps))
    hook_budget = int(round(total_budget * 0.15))
    cta_budget = int(round(total_budget * 0.15))
    body_budget = total_budget - hook_budget - cta_budget
    points = args.points or (2 if args.duration <= 40 else 3)
    facts = list(args.fact or [])
    if args.hook:
        hook_fact, extra = "", []
        body_facts = facts
    elif facts:
        hook_fact, extra = split_fact(facts[0])
        body_facts = extra + facts[1:]
    else:
        hook_fact, extra = "【补一条带数字的可核事实】", []
        body_facts = []
    # 用户给的事实不许丢：默认主体条数至少覆盖全部事实（上限 5 条）。
    if not args.points:
        points = min(len(ORDINALS), max(points, len(body_facts)))
    missing = max(0, points - len(body_facts))
    if not hook_fact.endswith(("。", "！", "？")):
        hook_fact += "。"
    if args.hook:
        hook = args.hook.strip()
        if not hook.endswith(("。", "！", "？")):
            hook += "。"
    else:
        hook = HOOK_TEMPLATES[args.hook_type].format(
            topic=args.topic.rstrip("。？！"), audience=args.audience, fact=hook_fact)
        # 钩子硬上限 24 字（约 6s，前 3 秒必须讲完主体信号）；超了就把事实退回主体，钩子只留设问。
        if hook_fact and count_chars(hook) > 24:
            body_facts.insert(0, hook_fact.rstrip("。！？"))
            if not args.points:
                points = min(len(ORDINALS), max(points, len(body_facts)))
            hook = args.topic.rstrip("。？！") + "？"
    body_lines = []
    for i in range(points):
        fact = body_facts[i] if i < len(body_facts) else f"【补第{i+1}条可核事实】"
        if not fact.endswith(("。", "！", "？")):
            fact += "。"
        body_lines.append(f"{ORDINALS[i]}，{fact}")
    cta = args.cta or DEFAULT_CTA
    if not cta.endswith(("。", "！", "？")):
        cta += "。"

    segs = {"hook": hook, "body": "\n".join(body_lines), "cta": cta}
    per = {
        "hook": {"budget": hook_budget, "chars": count_chars(hook)},
        "body": {"budget": body_budget, "chars": count_chars(segs["body"])},
        "cta": {"budget": cta_budget, "chars": count_chars(cta)},
    }
    for k in per:
        per[k]["pred_s"] = round(per[k]["chars"] / cps, 2)
    total_chars = sum(v["chars"] for v in per.values())
    pred_video = total_chars / cps + args.overhead

    md = []
    md.append(f"# {args.topic.strip()}")
    md.append("")
    md.append(f"> 目标时长：{args.duration:g}s ｜ 目标人群：{args.audience} ｜ "
              f"语速基线：{cps} 字/秒（{baseline.get('voice')} {baseline.get('rate')}）｜ 字数预算：{total_budget}")
    md.append("")
    md.append("## s1 钩子")
    md.append(hook)
    md.append("")
    for i, line in enumerate(body_lines, 2):
        md.append(f"## s{i} 主体")
        md.append(line)
        md.append("")
    md.append(f"## s{len(body_lines)+2} 行动")
    md.append(cta)
    md.append("")
    md.append("## 字数核算")
    md.append("")
    md.append("| 段 | 角色 | 预算字数 | 实际字数 | 预估秒 |")
    md.append("|---|---|---:|---:|---:|")
    md.append(f"| s1 | 钩子 | {hook_budget} | {per['hook']['chars']} | {per['hook']['pred_s']} |")
    md.append(f"| s2–s{len(body_lines)+1} | 主体合计 | {body_budget} | {per['body']['chars']} | {per['body']['pred_s']} |")
    md.append(f"| s{len(body_lines)+2} | 行动 | {cta_budget} | {per['cta']['chars']} | {per['cta']['pred_s']} |")
    md.append(f"| 合计 | — | {total_budget} | {total_chars} | {round(total_chars/cps,2)} |")
    md.append("")
    md.append(f"> 预估成片 {pred_video:.2f}s（含开销 {args.overhead:g}s）｜目标 {args.duration:g}s｜偏差 {(pred_video-args.duration)/args.duration*100:+.1f}%")
    stats = {"total_budget": total_budget, "total_chars": total_chars, "pred_video_s": round(pred_video, 2),
             "segments": per, "missing_facts": missing, "points": points, "cps": cps,
             "dropped_facts": max(0, len(body_facts) - points)}
    return "\n".join(md) + "\n", stats


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    ap = argparse.ArgumentParser(description="口播出稿器（出稿即校验）")
    ap.add_argument("--topic", required=True)
    ap.add_argument("--audience", default="安徽高三家长")
    ap.add_argument("--duration", type=float, required=True, help="成片目标时长（秒），30–60")
    ap.add_argument("--hook-type", choices=sorted(HOOK_TEMPLATES), default="contrast")
    ap.add_argument("--hook", default="", help="直接给成稿钩子（12–24 字），优先于模板")
    ap.add_argument("--fact", action="append", default=[], help="可核事实，按顺序用；至少 2 条")
    ap.add_argument("--cta", default="")
    ap.add_argument("--points", type=int, default=0, help="主体事实条数，默认 40s 内 2 条、以上 3 条")
    ap.add_argument("--overhead", type=float, default=4.0)
    ap.add_argument("--out", required=True)
    ap.add_argument("--baseline", default=str(DEFAULT_BASELINE))
    ap.add_argument("--no-lint", action="store_true")
    args = ap.parse_args()

    if not 25 <= args.duration <= 90:
        print("[FATAL] --duration 建议 30–60s（本件硬边界 25–90s）")
        return 2
    if args.points and not 1 <= args.points <= 5:
        print("[FATAL] --points 取 1–5")
        return 2
    bp = Path(args.baseline)
    if not bp.exists():
        print(f"[FATAL] 语速基线不存在：{bp}")
        return 2
    baseline = json.loads(bp.read_text(encoding="utf-8"))
    md, stats = build_draft(args, baseline)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(md, encoding="utf-8")
    print(f"[OK] 草稿：{out}")
    print(f"字数预算 {stats['total_budget']}｜实际 {stats['total_chars']}｜预估成片 {stats['pred_video_s']}s / 目标 {args.duration:g}s")
    gap = stats["total_chars"] - stats["total_budget"]
    if stats.get("dropped_facts"):
        print(f"[!] 有 {stats['dropped_facts']} 条事实未进稿（主体上限 {len(ORDINALS)} 条），"
              f"请拆成另一条视频或删减")
    if abs(gap) > stats["total_budget"] * 0.10:
        direction = "少" if gap < 0 else "多"
        print(f"[!] 与字数预算相差 {abs(gap)} 字（{direction}），约 {abs(gap)/stats['cps']:.1f}s；"
              f"请{'再给事实或加 --points' if gap < 0 else '压缩事实表述'}")
    if stats["missing_facts"]:
        print(f"[!] 缺 {stats['missing_facts']} 条可核事实，已留占位；补齐后重跑校验")
    if args.no_lint:
        return 0
    script = oral_lint.load_script(out)
    rules, rules_path = oral_lint.load_rules(None)
    report = oral_lint.lint(script, baseline, rules)
    report["rules_source"] = rules_path
    print(oral_lint.render(report))
    json_out = out.with_suffix(".lint.json")
    json_out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"[OK] 校验报告：{json_out}")
    return 0 if report["summary"]["verdict"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())

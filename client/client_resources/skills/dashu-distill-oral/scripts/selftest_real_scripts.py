#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""三条已出片真稿 + 反例的验收脚本（dashu-distill-oral）。

判据：
  正例：V1/V2/V3 三条分镜表喂进 oral_lint，必须全部 PASS（fail=0）。
  反例：自造一条「无钩子 + 超时长 + 多 CTA + 违禁词 + 超长段」的稿子，
        必须被检出指定的全部 fail 代码——检不出说明判据是橡皮图章。

任一条不满足，退出码 1。证据落 tests/自测_<日期>.json。
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import oral_lint  # noqa: E402

SKILL_ROOT = HERE.parent
DEFAULT_BASELINE = SKILL_ROOT / "assets" / "speech_rate_baseline.json"
DEFAULT_CASES = [
    Path(r".\./_trash\261113_内层命名整改\_日更_261107\01_分镜_V1_mock exam换算.md"),
    Path(r".\./_trash\261113_内层命名整改\_日更_261107\02_分镜_V2_两场mock exam差39分.md"),
    Path(r".\./_trash\261113_内层命名整改\_日更_261107\03_分镜_V3_mock exam出分三件事.md"),
]

BAD_TEXT = (
    "我们来讲一讲升学规划这件长期工作。"
    "这一行保证全网第一，保过，私信我领资料，点个关注，打评论区报分数。"
    "很多家长从高一问到高三，问了很多次还是没有弄清楚，原因是没有把位次、分数、专业三件事分开看，"
    "也没有把当年政策和往年数据分开看。"
)
EXPECTED_CODES = {"RATE_TARGET_FAR", "HOOK_NO_SIGNAL", "CTA_NOT_UNIQUE",
                  "COMPLIANCE_HARD", "SEG_TOO_LONG", "HOOK_TOO_LONG"}


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    ap = argparse.ArgumentParser(description="三条真稿 + 反例验收")
    ap.add_argument("--baseline", default=str(DEFAULT_BASELINE))
    ap.add_argument("--case", action="append", default=[])
    ap.add_argument("--out", default=str(SKILL_ROOT / "tests" / "自测_261107.json"))
    args = ap.parse_args()

    baseline = json.loads(Path(args.baseline).read_text(encoding="utf-8"))
    rules, rules_path = oral_lint.load_rules(None)
    cases = [Path(p) for p in args.case] if args.case else DEFAULT_CASES
    results = []
    all_pass = True

    print(f"语速基线：{baseline['voice']} {baseline['rate']}｜{baseline['cps']['median']} 字/秒｜样本 {baseline['samples']['count']} 段")
    print(f"合规真源：{rules_path}")
    print("")
    print("| 稿子 | 段 | 字 | 预估s | 实测s | fail | warn | 结论 |")
    print("|---|---:|---:|---:|---:|---:|---:|---|")
    for path in cases:
        if not path.exists():
            print(f"| {path.name} | - | - | - | - | - | - | 缺失 |")
            all_pass = False
            results.append({"file": str(path), "verdict": "MISSING"})
            continue
        script = oral_lint.load_script(path)
        report = oral_lint.lint(script, baseline, rules)
        report["rules_source"] = rules_path
        s = report["summary"]
        d = report["detail"]
        print(f"| {path.name} | {d['style']['segments']} | {d['rate']['chars']} | "
              f"{d['rate']['pred_speech_s']} | {d['rate']['measured_speech_s']} | {s['fail']} | {s['warn']} | {s['verdict']} |")
        for it in report["issues"]:
            if it["level"] == "fail":
                print(f"|   ✗ {it['code']} | {it['segment']} 第{it['sentence']}句 | {it['message']} | | | | | |")
        if s["verdict"] != "PASS":
            all_pass = False
        results.append({"file": str(path), "title": report["title"], "verdict": s["verdict"],
                        "segments": d["style"]["segments"], "chars": d["rate"]["chars"],
                        "pred_speech_s": d["rate"]["pred_speech_s"],
                        "measured_speech_s": d["rate"]["measured_speech_s"],
                        "fail": s["fail"], "warn": s["warn"], "issues": report["issues"]})

    negative = oral_lint.Script(
        title="反例·判据鉴别力", target_s=10,
        segments=[oral_lint.Segment(id="s1", role="body", text=BAD_TEXT)],
        source="<in-memory>", fmt="json")
    neg_report = oral_lint.lint(negative, baseline, rules)
    actual = sorted({i["code"] for i in neg_report["issues"] if i["level"] == "fail"})
    caught = EXPECTED_CODES.issubset(set(actual))
    print("")
    print(f"反例预期 fail 代码：{sorted(EXPECTED_CODES)}")
    print(f"反例实测 fail 代码：{actual}")
    print(f"反例鉴别力：{'通过（全部命中）' if caught else '不通过（有漏判）'}")
    if not caught:
        all_pass = False

    evidence = {
        "schema": "dashu-distill-oral/selftest@1",
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "baseline": {"source": str(Path(args.baseline)), "voice": baseline["voice"],
                     "rate": baseline["rate"], "cps_median": baseline["cps"]["median"],
                     "samples": baseline["samples"]["count"]},
        "rules_source": rules_path,
        "positive_cases": results,
        "negative_control": {"text": BAD_TEXT, "expected_fail_codes": sorted(EXPECTED_CODES),
                             "actual_fail_codes": actual, "caught_all": caught},
        "overall": "PASS" if all_pass else "FAIL",
    }
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(evidence, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("")
    print(f"证据：{out}")
    print(f"总判定：{evidence['overall']}")
    return 0 if all_pass else 1


if __name__ == "__main__":
    raise SystemExit(main())

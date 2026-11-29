#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""reverse_analysis_check.py —— 「神话的另一面」反面分析稿机械校验（260925 补全六段时新建）

用法：
  python reverse_analysis_check.py --title "<标题>" --draft "<文稿.md>" [--min-evidence 3]
退出码：0=全闸通过；1=有硬闸未过（逐条打印）；2=用法错误。
判据来源：可复用资产库/方法论_神话的另一面商业反面分析_知危.md + 坏猫404 判断层四问。
"""
import argparse, io, re, sys

GOOD_FIRST = ["先承认", "确实", "曾", "神话", "风光", "成功"]
BAD_WORDS = ["据说", "大概", "大量", "听说", "据了解"]
NUM_UNIT = r"(万|亿|千|%|家|人|元|天|年|季度|倍)"


def load(p):
    return io.open(p, encoding="utf-8-sig").read()


def check(title, draft, min_ev):
    res = []
    res.append(("标题含『的另一面』后缀", "的另一面" in title))
    res.append(("标题含具体数字", bool(re.search(r"\d+\s*" + NUM_UNIT, title)) or bool(re.search(r"[一二三四五六七八九十百千万亿]+\s*" + NUM_UNIT, title))))
    body = draft
    first = body[:400]
    res.append(("开头先扬（400 字内出现承认成功的措辞）", any(w in first for w in GOOD_FIRST)))
    nums = re.findall(r"\d[\d,\.]*\s*" + NUM_UNIT, body)
    res.append(("正文数字型证据 ≥3 处（实得 %d）" % len(nums), len(nums) >= 3))
    src = re.findall(r"(来源|出处|据.{0,12}报道|公告|财报|裁判文书|官网|记者|白皮书)", body)
    res.append(("证据有来源标注（实得 %d 处）" % len(src), len(src) >= min_ev))
    res.append(("含规律层段落（规律/逻辑/本质/意味着/说明）", bool(re.search(r"(规律|商业逻辑|本质|意味着|这说明)", body))))
    bad = [w for w in BAD_WORDS if w in body]
    res.append(("无模糊词『据说/大概/大量/听说』（实中 %d）" % len(bad), not bad))
    # 判断层四问（坏猫404）
    for q, pat in [("Q1 选型理由", r"(为什么选|之所以选|选它是因为)"),
                   ("Q2 判断阈值", r"(≥|>=|至少\s*\d|不少于\s*\d|\d+\s*条独立来源)"),
                   ("Q3 叫停条件", r"(叫停|停手|不做|撤回|停发|退回)")]:
        res.append(("判断层 " + q + " 已写", bool(re.search(pat, body))))
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--title", required=True)
    ap.add_argument("--draft", required=True)
    ap.add_argument("--min-evidence", type=int, default=3)
    a = ap.parse_args()
    try:
        draft = load(a.draft)
    except Exception as e:
        print("读不到文稿：", e); return 2
    res = check(a.title, draft, a.min_evidence)
    fail = [n for n, ok in res if not ok]
    for n, ok in res:
        print("%s %s" % ("PASS" if ok else "FAIL", n))
    print("-" * 52)
    print("硬闸 %d 项，未过 %d 项" % (len(res), len(fail)))
    if fail:
        print("判定：不合格 → 退回对应步骤，禁止出稿"); return 1
    print("判定：合格"); return 0


if __name__ == "__main__":
    sys.exit(main())

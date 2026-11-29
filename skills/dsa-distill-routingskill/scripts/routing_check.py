#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""routing_check.py —— 前置路由命中数机械判定（260925 补全六段时新建）

真源：派活地图 ./\skills\\miu-jineng-register\\router_index.json（l3_hubs → l4_skills 名单）
判据：逐个 执行件 的 SKILL.md frontmatter（description + 触发词）里抽中文关键词，与一句话需求求交。
阈值结论（写死在代码里，可 --max 调）：
  命中 0     → 停手，登记缺口（禁止硬塞给不相关 执行件）
  命中 > max → 回 screen 重切维度后再派（不要一次全派，会重复劳动）
  1..max     → 可派；交接卡必须写输入要求 + 验收标准
用法：
  python routing_check.py --need "<一句话需求>" [--max 2] [--top 8] [--json]
退出码：0=可派；1=需回 screen 或登记缺口；2=用法/数据错误。
"""
import argparse, io, json, os, re, sys

ROOT = r".\./skills"
ROUTER = os.path.join(ROOT, "miu-jineng-register", "router_index.json")
STOP = set("相关 任务 技能 使用 需要 可直 负责 统一 入口 执行 不属 以下 本技 该技 时使 用当 前缀 命令 场景 触发 一句话 事项 能力 完成 问题 未跑 未过 内容 数据 具体 明确 声明 禁止 必须 如果 未找 到时 与适 用场 不在 未提 及 部分 名称 描述 支持 目标 结果 未声".split())


def fm_of(skill):
    p = os.path.join(ROOT, skill, "SKILL.md")
    if not os.path.isfile(p):
        return ""
    t = io.open(p, encoding="utf-8-sig").read()
    m = re.match(r"(?s)^\uFEFF?---\s*\n(.*?)\n---", t)
    head = m.group(1) if m else t[:1200]
    keep = []
    for line in head.splitlines():
        if re.match(r"(?i)^\s*(description|display_name|title|triggers|触发词)\s*[:：]", line):
            keep.append(line)
    return "\n".join(keep) or head[:800]


def kws(text):
    out = set()
    for w in re.findall(r"[\u4e00-\u9fff]{2,8}", text):
        for n in (4, 3, 2):
            for i in range(0, max(0, len(w) - n + 1)):
                g = w[i:i + n]
                if n >= 3 and g not in STOP:
                    out.add(g)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--need", required=True)
    ap.add_argument("--max", type=int, default=2)
    ap.add_argument("--top", type=int, default=8)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    if not os.path.isfile(ROUTER):
        print("派活地图不存在：", ROUTER)
        return 2
    data = json.loads(io.open(ROUTER, encoding="utf-8-sig").read())
    hubs = data.get("l3_hubs") or {}
    need = a.need
    rows = []
    for hub, info in hubs.items():
        for skill in (info.get("l4_skills") or []):
            hit = sorted((w for w in kws(fm_of(skill)) if w in need), key=len, reverse=True)
            if hit:
                rows.append({"skill": skill, "hub": hub, "score": len(hit), "words": hit[:6]})
    rows.sort(key=lambda x: -x["score"])
    top = rows[:a.top]
    verdict = "缺口登记" if not rows else ("回screen重切维度" if len(rows) > a.max else "可派")
    if a.json:
        print(json.dumps({"need": need, "total_hits": len(rows), "verdict": verdict, "top": top}, ensure_ascii=False, indent=1))
    else:
        print("需求：", need)
        print("命中 执行件 总数 = %d（阈值 max=%d）" % (len(rows), a.max))
        for r in top:
            print("  %-40s %-24s 分%-3d 词:%s" % (r["skill"], r["hub"], r["score"], "/".join(r["words"])))
        print("-" * 66)
        if not rows:
            print("结论：命中 0 → 停手登记缺口，禁止硬塞给不相关 执行件")
        elif len(rows) > a.max:
            print("结论：命中 >%d → 回 screen 重切维度后再派（只取上面前 %d 名候选）" % (a.max, a.max))
        else:
            print("结论：可派；交接卡必须写清输入要求 + 验收标准")
    return 0 if rows and len(rows) <= a.max else 1


if __name__ == "__main__":
    sys.exit(main())

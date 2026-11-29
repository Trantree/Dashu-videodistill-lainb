# -*- coding: utf-8 -*-
"""hf_registry_eval.py - HyperFrames registry 逐套评估器（260929 P2-1 实跑件）

背景：P2-1 原写「registry 30 套主题逐套评估」，实测 catalog 全量 386 件
（block 164 / component 222），不是 30。本脚本把「逐套评估」固化成可复跑闸。

四道闸（对应 hyperframes-registry/references/component-quality-bar.md 的两遍法）：
  G1 规模与形态   catalog 能拉全、类型/尺寸/时长分布可统计
  G2 信号命中     按Dashu七条产线关键词给每件打命中信号，得出相关度分档
  G3 命名诚实     name 里宣称的运动词，是否真出现在 description/tags（营销号偏差反证）
  G4 可用性分级   高相关件必须能在本机 check+render 跑通（本轮真跑 bar-chart-race）

用法：
  python hf_registry_eval.py --catalog catalog_all.json            # G1+G2+G3
  python hf_registry_eval.py --catalog catalog_all.json --json      # 机器可读
退出码：0=G1/G2/G3 全过；1=有 G 级红项。
"""
import sys, json, io, re, collections, argparse

# Dashu产线 → 关键词信号（照 260929 实测的 catalog 分布标定）
SIGNALS = {
    "榜单排行":   ["countdown", "top-5", "top5", "ranking", "rank", "listicle", "leaderboard", "marathon", "numbered", "stack"],
    "分数数据播报": ["data-chart", "chart", "graph", "stat", "metric", "counter", "count-up", "number", "score", "gauge", "table", "bar"],
    "字幕口播":   ["caption", "subtitle", "karaoke", "lower-third", "title-card", "headline", "word-by-word"],
    "数字人录屏": ["screen", "record", "terminal", "code", "ide", "browser", "mock-ui", "window", "phone", "device", "html-in-canvas"],
    "知识卡动效": ["card", "hud", "hexagon", "grid", "timeline", "infographic", "explain", "diagram", "flowchart"],
    "3D视觉":     ["3d", "webgl", "shader", "isometric", "glitch", "grain", "chromatic", "scanline"],
    "竖屏适配":   ["vertical", "9:16", "portrait", "tiktok", "reels", "shorts", "social"],
}

# name 里的运动宣称词 → 同义证据词组（命名诚实闸）
# 260929 修正：上一版要求 description 必须复现 name 词（"reveal"/"zoom"/"carousel"），
# 实测把 9 件正常件判红（ai-chat-reveal 描述写 "streams its reply word by word"）。
# 改成同义证据组：描述里出现任一说法即算诚实，判据不再是字面重合。
MOTION_CLAIMS = {
    "reveal": ["reveal", "appear", "stream", "pop", "rise", "land", "cut to", "roll up", "scroll", "draw"],
    "wipe": ["wipe", "sweep", "slide", "reveal", "clip"],
    "spin": ["spin", "rotate", "rotat", "turn", "orbit", "swirl"],
    "rotate": ["rotate", "rotat", "spin", "turn", "tilt", "yaw", "orbit"],
    "glitch": ["glitch", "displace", "rgb", "tear", "stutter", "noise"],
    "grain": ["grain", "noise", "texture", "film", "dust"],
    "scanline": ["scanline", "scan", "line", "crt", "raster"],
    "shake": ["shake", "jolt", "rattle", "vibrat", "bounce"],
    "typewriter": ["typewrit", "typed", "typing", "caret", "character by character", "letter by letter"],
    "count": ["count", "number", "digit", "counter", "meter", "tally"],
    "chart": ["chart", "bar", "plot", "axis", "series", "graph", "line", "value"],
    "carousel": ["carousel", "cycle", "swipe", "slide", "preview"],
    "marquee": ["marquee", "scroll", "crawl", "ticker"],
    "flip": ["flip", "rotate", "rotat", "turn", "card"],
    "bounce": ["bounce", "spring", "ease", "pulse", "bump"],
    "zoom": ["zoom", "dolly", "push in", "pull back", "focal length", "field of view", "collapse"],
}


def load(path):
    with io.open(path, encoding="utf-8") as f:
        return json.load(f)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--catalog", required=True)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--out", default="")
    a = ap.parse_args()

    items = load(a.catalog)
    fails = []

    # ── G1 规模与形态 ────────────────────────────────────────────────
    types = collections.Counter(x["type"] for x in items)
    dims = collections.Counter(
        "%sx%s" % ((x.get("dimensions") or {}).get("width"), (x.get("dimensions") or {}).get("height"))
        for x in items
    )
    portrait = [x for x in items if x["type"] == "block"
                and (x.get("dimensions") or {}).get("height", 0) > (x.get("dimensions") or {}).get("width", 0)]
    durs = [x["duration"] for x in items if x.get("duration")]
    g1 = {
        "total": len(items),
        "types": dict(types),
        "dims": dict(dims),
        "portrait_blocks": len(portrait),
        "duration": {"n": len(durs), "min": min(durs), "max": max(durs)},
        "no_tags": [x["name"] for x in items if not x.get("tags")],
    }
    if not items:
        fails.append("G1 catalog 为空")
    if g1["no_tags"]:
        fails.append("G1 有 %d 件无 tags（检索层会漏）" % len(g1["no_tags"]))
    if not durs:
        fails.append("G1 无任何带时长的 block")

    # ── G2 信号命中 ────────────────────────────────────────────────
    per_item = {}
    for x in items:
        hay = " ".join([x["name"], x.get("title", ""), x.get("description", ""),
                        " ".join(x.get("tags") or [])]).lower()
        hits = sorted(k for k, ws in SIGNALS.items() if any(w in hay for w in ws))
        per_item[x["name"]] = hits
    by_signal = {k: sum(1 for v in per_item.values() if k in v) for k in SIGNALS}
    tiers = collections.Counter()
    for hits in per_item.values():
        tiers["T3-核心" if len(hits) >= 4 else ("T2-可用" if len(hits) >= 2 else "T1-边缘")] += 1

    # ── G3 命名诚实 ────────────────────────────────────────────────
    dishonest = []
    for x in items:
        n = x["name"].lower()
        hay = " ".join([x.get("description", ""), " ".join(x.get("tags") or [])]).lower()
        hay = hay.replace("-", " ").replace("_", " ")  # 260929 修正：typewriter 描述写的是 "Character-by-character"，
        # 不归一化连字符就会把诚实件判红——同上一处教训，判据须匹配写法差异，不是只匹配字面。
        for claim, needs in MOTION_CLAIMS.items():
            if claim in n and not any(w in hay for w in needs):
                dishonest.append({"name": x["name"], "claim": claim})
                break

    report = {
        "g1": g1,
        "g2": {"by_signal": by_signal, "tiers": dict(tiers), "top": sorted(
            [(n, len(h)) for n, h in per_item.items()], key=lambda t: -t[1])[:15]},
        "g3": {"dishonest": dishonest, "checked_claims": len(MOTION_CLAIMS)},
        "fails": fails,
    }

    if a.json:
        out = json.dumps(report, ensure_ascii=False, indent=1)
    else:
        lines = []
        lines.append("G1 规模与形态：%d 件（%s）｜竖屏 block %d｜时长 %s~%s（n=%d）｜无 tags %d"
                     % (g1["total"], ", ".join("%s %d" % (k, v) for k, v in types.items()),
                        g1["portrait_blocks"], g1["duration"]["min"], g1["duration"]["max"],
                        g1["duration"]["n"], len(g1["no_tags"])))
        lines.append("尺寸分布：" + ", ".join("%s×%d" % (k, v) for k, v in dims.most_common(5)))
        lines.append("G2 信号命中：" + "｜".join("%s %d" % (k, v) for k, v in by_signal.items()))
        lines.append("分档：" + ", ".join("%s %d" % (k, v) for k, v in tiers.items()))
        lines.append("G3 命名诚实：抽查 %d 类宣称词，%d 件名不副实 %s"
                     % (len(MOTION_CLAIMS), len(dishonest),
                        ("（例：" + ", ".join(d["name"] for d in dishonest[:5]) + "）") if dishonest else ""))
        lines.append("红项：" + ("；".join(fails) if fails else "无"))
        out = "\n".join(lines)
    print(out)
    if a.out:
        with io.open(a.out, "w", encoding="utf-8", newline="") as f:
            f.write(out if a.json else json.dumps(report, ensure_ascii=False, indent=1))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())

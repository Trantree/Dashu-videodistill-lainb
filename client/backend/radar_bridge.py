# -*- coding: utf-8 -*-
"""radar_bridge.py - 竞品对标分析（第5页）

纯本地、零联网、零登录：只读取用户在本机指定的对标数据文件
（json / csv / md / txt），解析成对标卡，按「定位匹配 × 数据信号 ×
可改编性」三维打分排序，并输出模板化的改编角度与选题卡。

隐私口径：本模块不携带任何真实账号数据、不curl、不调平台 API。
对标数据由使用者自己导出、自己选文件，运行时只读。
方法论来源于 ora-radar-hub / ora-radar-dispatch / ora-organic-topicflow
的通用打分与选题卡结构，已脱敏为通用模板。
"""

import argparse
import csv
import json
import re
import sys
from pathlib import Path

DIMENSIONS = {
    "fit": "定位匹配（与目标人群/账号定位的相关度）",
    "signal": "数据信号（互动/传播强度的可见信号）",
    "adapt": "可改编性（能否换成自己的案例重做）",
}

# 通用改编角度模板（不含任何真实账号/平台数据）
ANGLE_TEMPLATES = [
    "保留钩子结构，替换为本人真实案例重做",
    "沿用论证顺序，把结论换成目标人群关心的顺序问题",
    "抽取互动埋点（提问/清单/争议），嫁接到本账号选题",
    "压缩为三段式口播：结论→差异→行动",
    "只借开头反差，正文按本账号定位重写",
]

# 选题卡事件锚模板（脱敏自 ora-organic-topicflow 的一行四字段契约）
EVENT_ANCHOR_TEMPLATE = "- 事件锚：[事件名]｜[日期区间]｜表内事件行｜信源 A/B/C"


def out(obj):
    sys.stdout.write("__JSON__" + json.dumps(obj, ensure_ascii=False) + "\n")
    sys.stdout.flush()


def _read_file(path):
    p = Path(path)
    if not p.is_file():
        raise FileNotFoundError("对标文件不存在：" + str(p))
    return p.read_text(encoding="utf-8", errors="replace")


def _parse_text(text):
    """从 md/txt 提取候选行：以 - / * / 数字. 开头，或含 | 分隔的表格行。"""
    cards = []
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        m = re.match(r"^[-*]\s+(.+)$", line)
        if m:
            cards.append(m.group(1).strip())
            continue
        m = re.match(r"^\d+[\.、]\s*(.+)$", line)
        if m:
            cards.append(m.group(1).strip())
            continue
        if "|" in line and not line.startswith("|---"):
            parts = [c.strip() for c in line.strip("|").split("|")]
            if len(parts) >= 2 and any(parts):
                cards.append("｜".join(parts))
    return [c for c in cards if c]


def _parse_json(text):
    try:
        data = json.loads(text)
    except Exception:
        return []
    if isinstance(data, dict):
        data = data.get("items") or data.get("cards") or data.get("data") or []
    cards = []
    if isinstance(data, list):
        for it in data:
            if isinstance(it, str):
                cards.append(it)
            elif isinstance(it, dict):
                title = it.get("title") or it.get("标题") or it.get("name") or ""
                stat = it.get("stats") or it.get("数据") or ""
                tag = it.get("tags") or it.get("标签") or ""
                parts = [str(x) for x in (title, stat, tag) if x]
                cards.append("｜".join(parts) if parts else json.dumps(it, ensure_ascii=False))
    return cards


def _parse_csv(text):
    cards = []
    try:
        reader = csv.reader(text.splitlines())
        for row in reader:
            if not row or all(not c.strip() for c in row):
                continue
            cards.append("｜".join(c.strip() for c in row if c.strip()))
    except Exception:
        pass
    return cards


def _score(text, positioning):
    """三维打分：每维 0-5，基于命中关键词的确定性规则，不编造数据。"""
    fit = 0
    signal = 0
    adapt = 0
    if positioning:
        for kw in [k for k in re.split(r"[\s,，、/]+", positioning) if k]:
            if kw in text:
                fit += 1
    else:
        fit = 2  # 未提供定位时给中性基线，并在结果里标注
    if re.search(r"\d", text):
        signal += 2
    if re.search(r"(万|千|w|W|赞|评|转|藏|播放|观看)", text):
        signal += 2
    if re.search(r"(为什么|怎么|如何|清单|避坑|顺序|第一步)", text):
        adapt += 2
    if len(text) >= 12:
        adapt += 1
    fit = min(5, fit)
    signal = min(5, signal)
    adapt = min(5, adapt)
    total = round(fit * 0.4 + signal * 0.3 + adapt * 0.3, 2)
    return {"fit": fit, "signal": signal, "adapt": adapt, "total": total}


def analyze(path, positioning="", limit=20):
    raw = _read_file(path)
    ext = Path(path).suffix.lower()
    if ext == ".json":
        cards = _parse_json(raw)
    elif ext == ".csv":
        cards = _parse_csv(raw)
    else:
        cards = _parse_text(raw)
    if not cards:
        cards = _parse_text(raw)

    results = []
    for i, title in enumerate(cards[:limit]):
        sc = _score(title, positioning)
        angle = ANGLE_TEMPLATES[i % len(ANGLE_TEMPLATES)]
        results.append({
            "index": i + 1,
            "title": title[:300],
            "score": sc,
            "angle": angle,
        })
    results.sort(key=lambda x: -x["score"]["total"])

    return {
        "ok": True,
        "source": str(path),
        "positioning": positioning or "（未提供，定位匹配取中性基线）",
        "dimensions": DIMENSIONS,
        "count": len(results),
        "cards": results,
        "event_anchor_template": EVENT_ANCHOR_TEMPLATE,
        "disclaimer": "对标数据来自使用者本机文件，本工具不联网、不登录、不改写原始数据。",
    }


def template(topic=""):
    return {
        "ok": True,
        "topic": topic or "（待填）",
        "event_anchor": EVENT_ANCHOR_TEMPLATE,
        "card_fields": ["标题/主题", "平台（可选）", "可见数据信号", "标签", "适配度 0-5",
                        "改编角度", "原链接（可选）"],
        "workflow": ["导出本机对标数据为 json/csv/md/txt",
                     "在第5页选择该文件并填目标定位",
                     "分析后按总分排序，选前 3 条进第6页写稿线"],
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", nargs="?", default="analyze", choices=["analyze", "template"])
    ap.add_argument("--file", default="")
    ap.add_argument("--positioning", default="")
    ap.add_argument("--limit", type=int, default=20)
    ap.add_argument("--topic", default="")
    a = ap.parse_args()
    try:
        res = template(a.topic) if a.cmd == "template" else analyze(a.file, a.positioning, a.limit)
    except Exception as e:
        res = {"ok": False, "error": repr(e)}
    out(res)


if __name__ == "__main__":
    main()

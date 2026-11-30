# -*- coding: utf-8 -*-
"""copy_engine.py - 文案引擎：朋友圈文案 + 口播稿 + 公众号小文案

纯本地模板引擎，不依赖任何在线模型；输入=主题/人设/关键词，输出=可直接使用的稿件。
"""

import json
import re
import sys
from pathlib import Path

PROFILES = {
    "dashulaoshi": {
        "name": "大树老师",
        "tone": "专业、克制、有说服力，像一位经验丰富的升学规划老师",
        "forbid": ["夸张", "急切", "严厉", "压迫", "猛地", "紧锁", "百分百", "保过"],
        "hook_style": "反常识开场 + 数字锚点",
    },
    "yunlaoshi": {
        "name": "云老师",
        "tone": "亲和、清晰、有耐心，像一位善于陪伴的规划顾问",
        "forbid": ["夸张", "急切", "严厉", "压迫", "猛地", "紧锁", "百分百", "保过"],
        "hook_style": "共情开场 + 场景代入",
    },
}

HOOKS = {
    "dashulaoshi": [
        "先说结论：{topic}这件事，90% 的人第一步就做反了。",
        "有个数据很少有人注意——{topic}里，真正拉开差距的从来不是努力，而是顺序。",
        "{topic}这件事，错的不是不够努力，而是用力方向错了。",
    ],
    "yunlaoshi": [
        "很多家长问我：{topic}到底该怎么开始？答案比想象中简单。",
        "如果为了 {topic}焦虑了很久，先深呼吸，我们把它拆成三步来看。",
        "今天想认真聊聊 {topic}，希望你听完能睡个好觉。",
    ],
}

BODY = [
    "① 先定方向：{topic}要解决的核心问题只有一个，先把它写下来，再谈方法。",
    "② 再排顺序：把能立刻见效的部分放在前面，长的部分放在后面，别一上来就啃硬骨头。",
    "③ 最后留复盘：每做一轮就回看一次，记录有效动作和无效动作，下一轮只保留有效的。",
]

CTAS = {
    "dashulaoshi": ["需要完整方案的，评论区扣「方案」。", "如果还有疑问，评论区留言，一���一条回复。"],
    "yunlaoshi": ["有问题随时在评论区问我，我会一条条看。", "如果你正在经历同样的困惑，评论区聊聊，我们一起想办法。"],
}

MOMENT_TEMPLATES = [
    "{hook}\n\n{bodies}\n\n{cta}\n\n——{author}",
    "最近被问得最多的是：{topic}。\n\n{bodies}\n\n{cta}\n\n{author}",
    "记一笔：{topic}。\n\n{bodies}\n\n{cta}",
]

AUTHOR = {"dashulaoshi": "大树老师", "yunlaoshi": "云老师"}


def _pick(seq, seed):
    if not seq:
        return ""
    return seq[seed % len(seq)]


def _fill(template, values):
    out = template
    for k, v in values.items():
        out = out.replace("{" + k + "}", str(v))
    return out


def check_forbidden(text, profile):
    hits = [w for w in PROFILES[profile]["forbid"] if w in text]
    return hits


def make_moments(topic, profile="dashulaoshi", count=3, seed=0, extra=""):
    p = PROFILES.get(profile, PROFILES["dashulaoshi"])
    bodies = "\n".join(_fill(b, {"topic": topic}) for b in BODY)
    cta = _pick(CTAS.get(profile, CTAS["dashulaoshi"]), seed)
    author = AUTHOR.get(profile, "大树老师")
    items = []
    for i in range(count):
        tpl = _pick(MOMENT_TEMPLATES, seed + i)
        vals = {"topic": topic,
                "hook": _fill(_pick(HOOKS.get(profile, HOOKS["dashulaoshi"]), seed + i), {"topic": topic}),
                "bodies": bodies, "cta": cta, "author": author}
        text = _fill(tpl, vals)
        if extra:
            text = text.replace("\n\n——" + author, "\n\n" + extra + "\n\n——" + author)
        items.append({"index": i + 1, "text": text,
                      "forbidden_hits": check_forbidden(text, profile)})
    return {"kind": "朋友圈", "profile": p["name"], "tone": p["tone"],
            "items": items}


def make_oral(topic, profile="dashulaoshi", duration=60, seed=0, extra=""):
    p = PROFILES.get(profile, PROFILES["dashulaoshi"])
    hook = _pick(HOOKS.get(profile, HOOKS["dashulaoshi"]), seed)
    bodies = BODY[: max(2, duration // 30)]
    lines = [hook, ""]
    for b in bodies:
        lines.append(_fill(b, {"topic": topic}))
        lines.append("")
    lines.append(_pick(CTAS.get(profile, CTAS["dashulaoshi"]), seed))
    text = "\n".join(lines).strip()
    if extra:
        text += "\n\n" + extra
    return {"kind": "口播稿", "profile": p["name"], "tone": p["tone"],
            "estimated_seconds": duration,
            "items": [{"index": 1, "text": text,
                       "forbidden_hits": check_forbidden(text, profile)}]}


def make_article(topic, profile="dashulaoshi", count=3, seed=0, extra=""):
    p = PROFILES.get(profile, PROFILES["dashulaoshi"])
    items = []
    for i in range(count):
        title_tpls = [
            f"关于 {topic}，先讲清楚这一件事",
            f"{topic}：三个可落地的做法",
            f"做 {topic} 前，建议先看这份清单",
        ]
        t = _pick(title_tpls, seed + i)
        paras = [_fill(_pick(HOOKS.get(profile, HOOKS["dashulaoshi"]), seed + i), {"topic": topic}), ""]
        for b in BODY:
            paras.append(_fill(b, {"topic": topic}))
            paras.append("")
        paras.append(_pick(CTAS.get(profile, CTAS["dashulaoshi"]), seed + i))
        body = "\n".join(paras).strip()
        if extra:
            body += "\n\n" + extra
        items.append({"index": i + 1, "title": t, "text": body,
                      "forbidden_hits": check_forbidden(body, profile)})
    return {"kind": "公众号小文案", "profile": p["name"], "tone": p["tone"], "items": items}


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", required=True, choices=["moments", "oral", "article"])
    ap.add_argument("--topic", required=True)
    ap.add_argument("--profile", default="dashulaoshi")
    ap.add_argument("--count", type=int, default=3)
    ap.add_argument("--duration", type=int, default=60)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--extra", default="")
    a = ap.parse_args()
    if a.mode == "moments":
        res = make_moments(a.topic, a.profile, a.count, a.seed, a.extra)
    elif a.mode == "oral":
        res = make_oral(a.topic, a.profile, a.duration, a.seed, a.extra)
    else:
        res = make_article(a.topic, a.profile, a.count, a.seed, a.extra)
    res["ok"] = True
    sys.stdout.write("__JSON__" + json.dumps(res, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()

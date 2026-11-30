# -*- coding: utf-8 -*-
"""writing_engine.py - 写作骨架引擎（第6页）

把第5页对标卡/任一主题，按 ora-paper-writing 提炼的通用骨架，
生成「结构化骨架 + 去 AI 感口播稿 + 合规自检」。

脱敏口径：只携带通用行文结构与禁用词表，不含真实考生数据、
真实账号档案、内部台账或任何凭据。人设档案走第3页读取，结果是
可选引用，不作为必填依赖。
"""

import argparse
import json
import re
import sys

PROFILES = {
    "dashulaoshi": {"name": "大树老师", "tone": "专业、克制、有说服力"},
    "yunlaoshi": {"name": "云老师", "tone": "亲和、清晰、有耐心"},
}

# 通用禁用词表（脱敏自创作口径硬闸的公开词类，不含内部台账）
FORBIDDEN = [
    "百分百", "保过", "必上", "包过", "稳录", "内部指标", "花钱就能",
    "夸张", "猛地", "紧锁", "严厉", "压迫",
]

SKELETONS = {
    "oral": {
        "name": "口播稿（钩子→差异→行动）",
        "sections": ["第一句钩子：反常识/疑问/数字锚 三选一",
                     "差异：写清和常见做法的差别，至少 1 条判据",
                     "行动：给出 1 个今天就能做的动作",
                     "边界：说明本稿不承诺的结果"],
    },
    "moments": {
        "name": "朋友圈（事实→判断→留白）",
        "sections": ["记一笔：今天看到什么",
                     "判断：说明了什么",
                     "留白：把问题抛回评论区"],
    },
    "article": {
        "name": "公众号小文（结论→三条→复盘）",
        "sections": ["先给结论",
                     "三个支撑点，每点带 1 个判据或数字",
                     "复盘：什么条件下不适用"],
    },
    "topiccard": {
        "name": "选题卡（事件锚+四段）",
        "sections": ["事件锚：[事件名]｜[日期区间]｜表内事件行｜信源 A/B/C",
                     "背景一句话",
                     "争议点一句话",
                     "改编为本人案例的三个动作"],
    },
}

HOOKS = [
    "先说结论：{topic}这件事，多数人第一步就做反了。",
    "{topic}到底该怎么开始？把它拆成三步就清楚了。",
    "有个数字很少有人注意——{topic}里，真正拉开差距的是顺序。",
]


def out(obj):
    sys.stdout.write("__JSON__" + json.dumps(obj, ensure_ascii=False) + "\n")
    sys.stdout.flush()


def generate(topic, profile="dashulaoshi", kind="oral", source="", boundary=""):
    topic = (topic or "").strip()
    if not topic:
        return {"ok": False, "error": "主题不能为空"}
    p = PROFILES.get(profile, PROFILES["dashulaoshi"])
    sk = SKELETONS.get(kind, SKELETONS["oral"])
    sections = list(sk["sections"])
    if boundary:
        sections.append("边界（用户指定）：" + boundary)
    if source:
        sections.append("对标引用：来源文件 " + source + "（仅作结构参考，不照搬原文）")
    hook = HOOKS[0].replace("{topic}", topic)
    body = "\n".join("- " + s for s in sections)
    draft = hook + "\n\n" + body + "\n\n" + p["name"] + " · 方法仅供讨论，结果以本人核验为准。"
    hits = [w for w in FORBIDDEN if w in draft]
    return {
        "ok": True,
        "kind": kind,
        "kind_name": sk["name"],
        "profile": p["name"],
        "tone": p["tone"],
        "topic": topic,
        "skeleton": sections,
        "draft": draft,
        "forbidden_hits": hits,
        "hook_strength": {"反常识": 1 if "先说结论" in hook or "第一步就做反了" in hook else 0,
                          "提问": 1 if "？" in hook else 0,
                          "数字锚": 1 if re.search(r"\d", hook) else 0},
        "disclaimer": "结构模板来自公开方法论；无真实考生数据、无账号档案、无内部台账。",
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--topic", default="")
    ap.add_argument("--profile", default="dashulaoshi")
    ap.add_argument("--kind", default="oral", choices=list(SKELETONS.keys()))
    ap.add_argument("--source", default="")
    ap.add_argument("--boundary", default="")
    a = ap.parse_args()
    try:
        out(generate(a.topic, a.profile, a.kind, a.source, a.boundary))
    except Exception as e:
        out({"ok": False, "error": repr(e)})


if __name__ == "__main__":
    main()

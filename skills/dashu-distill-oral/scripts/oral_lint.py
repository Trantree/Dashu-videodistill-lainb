#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""口播稿校验器（dashu-distill-oral）。

判据全部可机械复算，不通过必须指到「第几段 · 第几句 · 第几字」。

输入三种形态：
  1. 分镜表 markdown（含 `| 时间轴 | 段落 | ... | 配音文案 |` 表头）——直接喂已出片的分镜
  2. 简洁稿 markdown（`## s1 钩子` / `## s2 主体` / `## s3 行动`）
  3. 契约 JSON（见 schema.json）

输出：人类可读报告 + `--json` 结构化结果；`--out` 落报告文件。
退出码：0=全部通过（允许 warn），1=存在 fail，2=输入缺失或不可解析。
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import asdict, dataclass
from pathlib import Path

SKILL_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_BASELINE = SKILL_ROOT / "assets" / "speech_rate_baseline.json"
DEFAULT_RULES = Path(r".\./skills/ora-research-compliance\rules\douyin.json")
FALLBACK_RULES = SKILL_ROOT / "assets" / "compliance_rules_douyin_snapshot.json"

CJK_RE = re.compile(r"[\u4e00-\u9fff]")
DIGIT_RE = re.compile(r"\d")
# 阿拉伯数字按「口播等义字」折算：261107 用 edge-tts 同音色合成 3 组「中文数字 vs 阿拉伯数字」
# 对照实测，逐位权重 1.06–1.31，取均值 1.2。取样与复算见 references/参数来源_语速与钩子_261107.md §4。
DIGIT_WEIGHT = 1.2
ARABIC_RE = re.compile(r"\d+(?:\.\d+)?")
CN_NUM_RE = re.compile(r"[零一二三四五六七八九十百千万亿两]{1,8}")
CN_UNITS = set("分名档件个位人年月日次倍条类所天周岁科场家省所")

BOOKISH = [
    "因此", "然而", "此外", "综上", "旨在", "致力于", "据悉", "与此同时", "鉴于",
    "基于", "从而", "进一步", "显著", "较为", "予以", "上述", "该政策", "截至",
    "尚未", "是否", "如何", "何时", "以及", "如需", "请联系", "获取", "前往",
    "务必", "敬请", "特此", "现就", "有关事项", "通知如下", "值得注意", "数据显示",
    "占比达到", "优先考虑", "进行",
]

CONTRAST = [
    "别只", "别急", "先别", "不是", "反而", "竟然", "其实", "白搭", "没意义",
    "不能直接", "误区", "错了", "越", "只看", "别盯", "差多少", "不看",
]
QUESTION = ["?", "？", "多少", "哪一档", "怎么办", "是不是", "能不能", "什么"]
ADDRESS = ["家长", "同学", "考生", "届", "各位"]
TIMEANCHOR = ["今天", "明天", "出分", "现在", "今年", "月", "号", "截止", "刚", "已经", "陆续"]

CTA_TYPES = {
    "comment": ["评论区", "打评论", "留言", "公屏"],
    "dm": ["私信"],
    "follow": ["关注"],
    "like": ["点赞"],
    "save": ["收藏"],
    "share": ["转发", "分享"],
    "group": ["进群", "加群"],
    "wechat": ["加微信", "微信", "vx", "wx", "VX"],
    "claim": ["领取", "扣1"],
    "click": ["点击", "主页"],
}
CTA_VERB_PREFIX = ["点个", "记得", "欢迎", "请", "建议", "先", "帮忙", "去", "来", "打", "留"]

MARKETING = [
    "买", "购", "下单", "优惠", "价", "抢", "课程", "报名", "学费", "报班",
    "咨询", "名额", "赠送", "福利", "限时", "团购", "折扣", "免费", "专家", "一对一",
]


@dataclass
class Segment:
    id: str
    role: str
    text: str
    start_s: float | None = None
    dur_s: float | None = None
    line: int = 0


@dataclass
class Script:
    title: str
    target_s: float | None
    segments: list
    source: str
    fmt: str


@dataclass
class Issue:
    code: str
    level: str
    segment: str
    sentence: int
    offset: int
    message: str
    evidence: str
    fix: str


def count_chars(text: str) -> int:
    """口播等义字数：汉字按 1 计，阿拉伯数字按实测权重 1.2 计，标点/空白/字母不计。"""
    return len(CJK_RE.findall(text)) + round(len(DIGIT_RE.findall(text)) * DIGIT_WEIGHT)


def split_sentences(text: str) -> list[dict]:
    out = []
    for m in re.finditer(r"[^。！？!?；;\n]+[。！？!?；;]?", text):
        s = m.group(0)
        if s.strip():
            out.append({"text": s, "start": m.start()})
    return out


def split_breaths(text: str) -> list[dict]:
    """按标点切气口：口播一口气的可承载单位。"""
    out = []
    for m in re.finditer(r"[^。！？!?；;，,、：:\n]+[。！？!?；;，,、：:]?", text):
        s = m.group(0)
        if s.strip():
            out.append({"text": s, "start": m.start()})
    return out


def numeric_points(text: str) -> list[tuple[int, str]]:
    pts: list[tuple[int, str]] = []
    seen: set[str] = set()
    for m in ARABIC_RE.finditer(text):
        if m.group() not in seen:
            seen.add(m.group())
            pts.append((m.start(), m.group()))
    for m in CN_NUM_RE.finditer(text):
        s = m.group()
        nxt = text[m.end():m.end() + 1]
        if any(ch in s for ch in "十百千万亿") or nxt in CN_UNITS:
            if s not in seen:
                seen.add(s)
                pts.append((m.start(), s))
    return pts


def _num_dash(value: float) -> str:
    return f"{value:.2f}".rstrip("0").rstrip(".")


def parse_storyboard(path: Path, text: str) -> Script:
    lines = text.splitlines()
    title = "未命名"
    target = None
    for line in lines[:12]:
        if line.startswith("# "):
            title = line[2:].strip()
        m = re.search(r"目标\s*(\d+(?:\.\d+)?)\s*s", line)
        if m:
            target = float(m.group(1))
    header_idx = None
    for i, line in enumerate(lines[:40]):
        if "配音文案" in line and line.strip().startswith("|"):
            header_idx = i
            break
    if header_idx is None:
        raise ValueError("分镜表未找到「配音文案」表头")
    segs: list[Segment] = []
    for i in range(header_idx + 1, len(lines)):
        raw = lines[i].strip()
        if not raw.startswith("|"):
            if segs:
                break
            continue
        cells = [c.strip() for c in raw.strip("|").split("|")]
        if len(cells) < 5:
            continue
        if set(cells[0]) <= set("-: "):
            continue
        timeline, role_cell, voice = cells[0], cells[1], cells[4]
        m = re.search(r"(\d+(?:\.\d+)?)\s*[–\-~—]\s*(\d+(?:\.\d+)?)", timeline)
        if not m:
            continue
        start, end = float(m.group(1)), float(m.group(2))
        voice = voice.strip()
        if not voice or voice in ("无", "无字幕", "—", "-", "／"):
            continue
        if any(k in role_cell for k in ("片头", "片尾")):
            continue
        role = "body"
        if "钩子" in role_cell:
            role = "hook"
        elif any(k in role_cell for k in ("互动", "行动", "CTA", "转化")):
            role = "cta"
        sid = re.match(r"(s\d+)", role_cell)
        segs.append(Segment(id=sid.group(1) if sid else f"s{len(segs)+1}", role=role,
                            text=voice, start_s=start, dur_s=round(end - start, 3), line=i + 1))
    if not segs:
        raise ValueError("分镜表没有解析到任何配音段")
    return Script(title=title, target_s=target, segments=segs, source=str(path), fmt="storyboard")


def _role_from_heading(heading: str) -> str:
    if "钩子" in heading or "开场" in heading:
        return "hook"
    if any(k in heading for k in ("行动", "互动", "转化", "CTA", "收口")):
        return "cta"
    return "body"


def parse_simple_md(path: Path, text: str) -> Script:
    title = path.stem
    target = None
    segs: list[Segment] = []
    cur_head = None
    buf: list[str] = []

    def flush() -> None:
        nonlocal cur_head, buf
        if cur_head is None:
            buf = []
            return
        voice = "".join(x.strip() for x in buf if x.strip())
        if voice:
            m = re.match(r"(s\d+)", cur_head)
            segs.append(Segment(id=m.group(1) if m else f"s{len(segs)+1}",
                                role=_role_from_heading(cur_head), text=voice))
        cur_head, buf = None, []

    for line in text.splitlines():
        if line.startswith("# ") and not line.startswith("## "):
            title = line[2:].strip()
            continue
        m = re.search(r"目标(?:时长)?\s*[:：]\s*(\d+(?:\.\d+)?)\s*s", line)
        if m and target is None:
            target = float(m.group(1))
        if line.startswith("## "):
            flush()
            heading = line[3:].strip()
            if re.match(r"^s\d+", heading) or any(
                    k in heading for k in ("钩子", "开场", "主体", "行动", "互动", "转化", "CTA", "收口")):
                cur_head = heading
            continue
        if line.startswith(">") or line.strip().startswith("|"):
            continue
        if cur_head is not None:
            buf.append(line)
    flush()
    if not segs:
        raise ValueError("简洁稿没有解析到任何正文段（需要 ## 段标题）")
    return Script(title=title, target_s=target, segments=segs, source=str(path), fmt="simple_md")


def parse_json_script(path: Path, text: str) -> Script:
    data = json.loads(text)
    segs = []
    for i, s in enumerate(data.get("segments", []), 1):
        voice = str(s.get("voice") or s.get("text") or "").strip()
        if not voice:
            continue
        segs.append(Segment(id=str(s.get("id") or f"s{i}"), role=str(s.get("role") or "body"),
                            text=voice, start_s=s.get("start_s"), dur_s=s.get("dur_s")))
    if not segs:
        raise ValueError("JSON 里没有非空 segments[].voice")
    return Script(title=str(data.get("title") or path.stem),
                  target_s=data.get("target_duration_s"), segments=segs,
                  source=str(path), fmt="json")


def load_script(path: Path, target_override: float | None = None) -> Script:
    text = path.read_text(encoding="utf-8-sig")
    if path.suffix.lower() == ".json":
        script = parse_json_script(path, text)
    elif "配音文案" in text and "| 时间轴" in text:
        script = parse_storyboard(path, text)
    elif re.search(r"^##\s+", text, re.M):
        script = parse_simple_md(path, text)
    else:
        lines = [ln for ln in text.splitlines() if ln.strip() and not ln.startswith("#")]
        segs = [Segment(id="s1", role="body", text="".join(lines))]
        title = next((ln[2:].strip() for ln in text.splitlines() if ln.startswith("# ")), path.stem)
        script = Script(title=title, target_s=None, segments=segs, source=str(path), fmt="plain")
    if target_override:
        script.target_s = target_override
    return script


def load_rules(path: str | None) -> tuple[dict, str]:
    p = Path(path) if path else DEFAULT_RULES
    if p.exists():
        return json.loads(p.read_text(encoding="utf-8")), str(p)
    if FALLBACK_RULES.exists():
        return json.loads(FALLBACK_RULES.read_text(encoding="utf-8")), str(FALLBACK_RULES)
    raise SystemExit("[FATAL] 找不到合规规则真源，也没有本地快照")


def _locate(seg: Segment, offset: int) -> tuple[int, int]:
    """返回（第几句, 句内偏移）。"""
    pos = 0
    for i, sen in enumerate(split_sentences(seg.text), 1):
        if pos <= offset < pos + len(sen["text"]):
            return i, offset - pos
        pos += len(sen["text"])
    return 1, offset


def _add(issues: list[Issue], code: str, level: str, seg: Segment, offset: int,
         message: str, evidence: str, fix: str) -> None:
    sentence, inner = _locate(seg, offset)
    issues.append(Issue(code=code, level=level, segment=seg.id, sentence=sentence,
                        offset=inner, message=message, evidence=evidence, fix=fix))


def check_rate(script: Script, cps: float, tolerance: float, issues: list[Issue]) -> dict:
    total_chars = sum(count_chars(s.text) for s in script.segments)
    pred_speech = total_chars / cps
    measured = sum(s.dur_s for s in script.segments if s.dur_s)
    detail = {"chars": total_chars, "pred_speech_s": round(pred_speech, 3),
              "measured_speech_s": round(measured, 3) if measured else None,
              "target_s": script.target_s}
    for seg in script.segments:
        if not seg.dur_s or seg.dur_s <= 0:
            continue
        chars = count_chars(seg.text)
        pred = chars / cps
        dev = (pred - seg.dur_s) / seg.dur_s
        detail.setdefault("per_segment", []).append(
            {"segment": seg.id, "chars": chars, "measured": seg.dur_s, "pred": round(pred, 3),
             "dev_pct": round(dev * 100, 1)})
        if abs(dev) > 0.30:
            _add(issues, "RATE_SEG_FAR", "fail", seg, 0,
                 f"本段字数与实测时长严重不匹配：{chars} 字预估 {pred:.2f}s，实测 {seg.dur_s:.2f}s，偏差 {dev*100:+.1f}%",
                 f"字/秒 = {chars/seg.dur_s:.2f}，基线 {cps:.2f}",
                 f"按 {cps:.2f} 字/秒改写：{seg.dur_s:.2f}s 对应约 {int(round(seg.dur_s*cps))} 字，当前 {chars} 字")
        elif abs(dev) > tolerance / 100:
            _add(issues, "RATE_SEG_DRIFT", "warn", seg, 0,
                 f"本段字数与实测时长偏差 {dev*100:+.1f}%，超出容差 {tolerance:g}%",
                 f"{chars} 字 / {seg.dur_s:.2f}s", "核对断句与多音字，或重配本段")
    if measured:
        dev = (pred_speech - measured) / measured
        detail["total_dev_pct"] = round(dev * 100, 1)
        if abs(dev) > 0.20:
            _add(issues, "RATE_TOTAL_FAR", "fail", script.segments[0], 0,
                 f"全稿字数与实测配音总长严重不匹配：预估 {pred_speech:.2f}s，实测 {measured:.2f}s，偏差 {dev*100:+.1f}%",
                 f"{total_chars} 字 / {measured:.2f}s", "按基线重算字数或重配")
        elif abs(dev) > 0.10:
            _add(issues, "RATE_TOTAL_DRIFT", "warn", script.segments[0], 0,
                 f"全稿字数与实测配音总长偏差 {dev*100:+.1f}%",
                 f"{total_chars} 字 / {measured:.2f}s", "核对是否漏句或多句")
    elif script.target_s:
        overhead = 4.0
        pred_video = pred_speech + overhead
        dev = (pred_video - script.target_s) / script.target_s
        detail["pred_video_s"] = round(pred_video, 3)
        detail["total_dev_pct"] = round(dev * 100, 1)
        if abs(dev) > 0.20:
            _add(issues, "RATE_TARGET_FAR", "fail", script.segments[0], 0,
                 f"字数折算成片长约 {pred_video:.1f}s（口播 {pred_speech:.1f}s + 开销 {overhead:.1f}s），与目标 {script.target_s:g}s 偏差 {dev*100:+.1f}%",
                 f"{total_chars} 字 ÷ {cps:.2f} 字/秒", f"目标 {script.target_s:g}s 建议 {int(round((script.target_s-overhead)*cps))} 字")
        elif abs(dev) > 0.10:
            _add(issues, "RATE_TARGET_DRIFT", "warn", script.segments[0], 0,
                 f"折算成片长约 {pred_video:.1f}s，与目标 {script.target_s:g}s 偏差 {dev*100:+.1f}%",
                 f"{total_chars} 字", "按预算字数微调")
    return detail


def check_hook(script: Script, issues: list[Issue]) -> dict:
    first = script.segments[0]
    detail = {"first_segment": first.id, "start_s": first.start_s}
    if first.start_s is not None and first.start_s > 3.0:
        _add(issues, "HOOK_LATE", "fail", first, 0,
             f"开口太晚：第一句在 {first.start_s:.2f}s 才出现，前 3 秒没有口播",
             first.text[:20], "压缩片头到 ≤3s，或把钩子句提到 0–3s")
    sentence = split_sentences(first.text)[0]["text"]
    detail["first_sentence"] = sentence
    fired = []
    if any(k in sentence for k in QUESTION):
        fired.append("question")
    if any(k in sentence for k in CONTRAST):
        fired.append("contrast")
    if any(k in sentence for k in ADDRESS):
        fired.append("address")
    if any(k in sentence for k in TIMEANCHOR):
        fired.append("time")
    if numeric_points(sentence):
        fired.append("number")
    detail["signals"] = fired
    if not fired:
        _add(issues, "HOOK_NO_SIGNAL", "fail", first, 0,
             "首句没有钩子信号：无提问、无反差、无称呼、无时间锚、无数字",
             sentence, "换成「确定日期/反差/提问/数字」任一钩子句式")
    hook_chars = count_chars(first.text)
    detail["hook_chars"] = hook_chars
    if hook_chars > 32:
        _add(issues, "HOOK_TOO_LONG", "fail", first, 0,
             f"钩子 {hook_chars} 字，约 {hook_chars/3.97:.1f}s，前 3 秒讲不完",
             first.text, "压到 12–24 字；把补充事实挪到主体")
    elif hook_chars > 24:
        _add(issues, "HOOK_LONG", "warn", first, 0,
             f"钩子 {hook_chars} 字偏长，约 {hook_chars/3.97:.1f}s", first.text,
             "压到 24 字以内，先给结论再补条件")
    return detail


def check_insight(script: Script, issues: list[Issue]) -> dict:
    nums = []
    contrast_hits = []
    for seg in script.segments:
        nums.extend(numeric_points(seg.text))
        for k in CONTRAST:
            if k in seg.text:
                contrast_hits.append((seg.id, k))
    detail = {"numeric_points": len(nums), "contrast_hits": len(contrast_hits),
              "sample_numbers": [n[1] for n in nums[:6]]}
    if len(nums) >= 2 and contrast_hits:
        return detail
    if len(nums) >= 2:
        _add(issues, "INSIGHT_THIN", "warn", script.segments[0], 0,
             f"有 {len(nums)} 个数字，但没有反常识/反差表述，缺「为什么值得听」",
             "、".join(n[1] for n in nums[:5]), "补一句「别看…其实…」或「不是…而是…」")
    elif contrast_hits:
        _add(issues, "INSIGHT_THIN", "warn", script.segments[0], 0,
             "有反差表述，但具体数字不足 2 个，缺可核对的事实支点",
             "、".join(k for _, k in contrast_hits[:5]), "补 2 个可核数字（带年份/口径）")
    else:
        _add(issues, "INSIGHT_MISSING", "fail", script.segments[0], 0,
             "既没有具体数字，也没有反常识点，整稿没有信息支点",
             script.segments[0].text[:30], "补数字或反差结论，二者至少一项")
    return detail


def _cta_hits(text: str) -> list[tuple[str, int, str]]:
    hits = []
    for kind, words in CTA_TYPES.items():
        spans: list[tuple[int, int]] = []
        for w in sorted(words, key=len, reverse=True):
            for m in re.finditer(re.escape(w), text):
                pos = m.start()
                if any(pos < e and s < m.end() for s, e in spans):
                    continue
                if w in ("关注", "收藏", "点赞", "转发", "分享"):
                    window = text[max(0, pos - 4):pos]
                    if not any(v in window for v in CTA_VERB_PREFIX):
                        continue
                if w == "微信" and "加微信" in text:
                    continue
                spans.append((pos, m.end()))
                hits.append((kind, pos, w))
    return sorted(hits, key=lambda x: x[1])


def check_cta(script: Script, issues: list[Issue]) -> dict:
    found: dict[str, list[tuple[str, int, str]]] = {}
    for seg in script.segments:
        for kind, pos, word in _cta_hits(seg.text):
            found.setdefault(kind, []).append((seg.id, pos, word))
    detail = {k: len(v) for k, v in found.items()}
    if not found:
        _add(issues, "CTA_MISSING", "fail", script.segments[-1], 0,
             "没有行动号召（CTA）", script.segments[-1].text[:30],
             "补一句唯一的站内 CTA：评论区报分/关注/收藏，任选其一")
        return detail
    if len(found) > 1:
        desc = "；".join(f"{k}:{v[0][2]}（{v[0][0]} 第{_locate(next(s for s in script.segments if s.id==v[0][0]), v[0][1])[0]}句）"
                        for k, v in found.items())
        _add(issues, "CTA_NOT_UNIQUE", "fail", script.segments[0], 0,
             f"CTA 不唯一：同时出现 {len(found)} 类动作（{', '.join(found)}）", desc,
             "只保留一个动作；要评论就不要叠关注/私信/加群")
    if any(k in found for k in ("dm", "group", "wechat", "claim", "click")):
        _add(issues, "CTA_OFFSITE_RISK", "fail", script.segments[0], 0,
             "CTA 含站外/导流动作（私信/加群/加微信/领取/主页），抖音口径零容忍",
             "、".join(k for k in found if k in ("dm", "group", "wechat", "claim", "click")),
             "改为站内动作：评论区互动、关注、收藏")
    return detail


def check_compliance(script: Script, rules: dict, issues: list[Issue]) -> dict:
    whitelist_phrases = []
    for group in rules.get("l3_whitelist", []):
        whitelist_phrases.extend(group.get("words", []))
    stats = {"hard": 0, "warn": 0, "note": 0, "source_id": rules.get("id"), "source_updated": rules.get("updated")}
    for seg in script.segments:
        text = seg.text
        for group in rules.get("l2", []):
            cat = group.get("category", "")
            severity = group.get("severity", "mid")
            sensitive = bool(group.get("context_sensitive"))
            for word in group.get("words", []):
                for m in re.finditer(re.escape(word), text):
                    pos = m.start()
                    if any(ph in text[max(0, pos - len(ph)):pos + len(word) + len(ph)] for ph in whitelist_phrases):
                        continue
                    if sensitive:
                        window = text[max(0, pos - 12):pos + len(word) + 12]
                        marketing = [w for w in MARKETING if w in window]
                        if marketing:
                            stats["hard"] += 1
                            _add(issues, "COMPLIANCE_HARD", "fail", seg, pos,
                                 f"违禁词（{cat}·营销语境）：{word}",
                                 f"上下文「{window}」含营销词 {marketing[0]}",
                                 "改中性表述，或删掉营销语境后确认是否仍需要该词")
                        else:
                            stats["note"] += 1
                            _add(issues, "COMPLIANCE_NOTE", "note", seg, pos,
                                 f"语境敏感词（{cat}）：{word}，未检出营销语境，降为提示",
                                 f"上下文「{window}」", "如为客观陈述（最低分/最高分）可保留；如为褒义营销请改")
                        continue
                    level = "fail" if severity == "high" else "warn"
                    stats["hard" if level == "fail" else "warn"] += 1
                    _add(issues, "COMPLIANCE_HARD" if level == "fail" else "COMPLIANCE_WARN",
                         level, seg, pos, f"违禁词（{cat}）：{word}",
                         f"类别严重度 {severity}", "按真源 replace 列改写")
        for redline in rules.get("qual_redlines", []):
            for trig in redline.get("trigger", []):
                for m in re.finditer(re.escape(trig), text):
                    stats["warn"] += 1
                    _add(issues, "COMPLIANCE_QUAL_REDLINE", "warn", seg, m.start(),
                         f"资质红线（{redline.get('field')}）：{trig}", redline.get("note", ""),
                         "无资质不得作承诺性表述，改为客观陈述")
    return stats


def check_style(script: Script, issues: list[Issue]) -> dict:
    detail = {"segments": len(script.segments), "max_segment_chars": 0, "bookish_hits": 0,
              "max_sentence_chars": 0}
    for seg in script.segments:
        chars = count_chars(seg.text)
        detail["max_segment_chars"] = max(detail["max_segment_chars"], chars)
        if chars > 70:
            _add(issues, "SEG_TOO_LONG", "fail", seg, 0,
                 f"单段 {chars} 字，一口气读不完（约 {chars/3.97:.1f}s）", seg.text[:24],
                 "拆成 2–3 段，每段 ≤45 字")
        elif chars > 45:
            _add(issues, "SEG_LONG", "warn", seg, 0,
                 f"单段 {chars} 字偏长，字幕一屏放不下", seg.text[:24], "拆段或删修饰")
        for i, sen in enumerate(split_breaths(seg.text), 1):
            n = count_chars(sen["text"])
            detail["max_sentence_chars"] = max(detail["max_sentence_chars"], n)
            if n > 30:
                _add(issues, "BREATH_TOO_LONG", "fail", seg, sen["start"],
                     f"第 {i} 个气口 {n} 字，一口气读不完", sen["text"], "在逗号处断句，拆到 ≤18 字")
            elif n > 18:
                _add(issues, "BREATH_LONG", "warn", seg, sen["start"],
                     f"第 {i} 个气口 {n} 字偏长", sen["text"], "加逗号断开，或删修饰词")
        for w in BOOKISH:
            for m in re.finditer(re.escape(w), seg.text):
                detail["bookish_hits"] += 1
                _add(issues, "BOOKISH", "warn", seg, m.start(),
                     f"书面腔：{w}", f"上下文「{seg.text[max(0,m.start()-8):m.start()+len(w)+8]}」",
                     "用 oral_rewrite.py --mode spoken 换口语")
    return detail


def check_disclaimer(script: Script, issues: list[Issue]) -> dict:
    whole = "".join(s.text for s in script.segments)
    triggers = [w for w in ("分数线", "录取", "换算", "位次", "投档", "mock exam") if w in whole]
    safe = [w for w in ("仅供参考", "以官方", "以当年", "以省考试院", "以考试院") if w in whole]
    if triggers and not safe:
        _add(issues, "DATA_DISCLAIMER_MISSING", "warn", script.segments[-1], 0,
             f"含数据类内容（{'、'.join(triggers)}），但全稿没有「仅供参考/以官方为准」兜底",
             whole[-40:], "在 CTA 或收口补 8–12 字免责声明")
    return {"triggers": triggers, "safe_phrase": safe}


def lint(script: Script, baseline: dict, rules: dict, tolerance_pct: float | None = None) -> dict:
    cps = float(baseline["cps"]["median"])
    tolerance = float(tolerance_pct if tolerance_pct is not None else baseline.get("tolerance_pct", 15))
    issues: list[Issue] = []
    detail = {}
    detail["rate"] = check_rate(script, cps, tolerance, issues)
    detail["hook"] = check_hook(script, issues)
    detail["insight"] = check_insight(script, issues)
    detail["cta"] = check_cta(script, issues)
    detail["compliance"] = check_compliance(script, rules, issues)
    detail["style"] = check_style(script, issues)
    detail["disclaimer"] = check_disclaimer(script, issues)
    fails = [i for i in issues if i.level == "fail"]
    warns = [i for i in issues if i.level == "warn"]
    notes = [i for i in issues if i.level == "note"]
    return {
        "schema": "dashu-distill-oral/lint-report@1",
        "source": script.source,
        "format": script.fmt,
        "title": script.title,
        "target_s": script.target_s,
        "baseline": {"voice": baseline.get("voice"), "rate": baseline.get("rate"),
                     "cps_median": cps, "tolerance_pct": tolerance},
        "detail": detail,
        "issues": [asdict(i) for i in issues],
        "summary": {"verdict": "PASS" if not fails else "FAIL",
                    "fail": len(fails), "warn": len(warns), "note": len(notes)},
    }


def render(report: dict) -> str:
    s = report["summary"]
    d = report["detail"]
    lines = []
    lines.append(f"■ {report['title']}｜{report['format']}｜{report['source']}")
    lines.append(f"  段数 {d['style']['segments']}｜字数 {d['rate']['chars']}｜"
                 f"预估口播 {d['rate']['pred_speech_s']}s｜实测 {d['rate']['measured_speech_s']}s｜目标 {report['target_s']}")
    lines.append(f"  钩子信号 {d['hook']['signals']}｜数字点 {d['insight']['numeric_points']}｜"
                 f"CTA {d['cta']}｜违禁 hard {d['compliance']['hard']}")
    lines.append(f"  结论 {s['verdict']}｜fail {s['fail']}｜warn {s['warn']}｜note {s['note']}")
    if report["issues"]:
        lines.append("  明细：")
        for it in report["issues"]:
            tag = {"fail": "✗", "warn": "!", "note": "·"}[it["level"]]
            lines.append(f"   {tag} [{it['code']}] {it['segment']} 第{it['sentence']}句 +{it['offset']}字："
                         f"{it['message']}")
            if it["fix"]:
                lines.append(f"      修：{it['fix']}")
    return "\n".join(lines)


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    ap = argparse.ArgumentParser(description="口播稿校验器")
    ap.add_argument("script", help="分镜表 / 简洁稿 / 契约 JSON")
    ap.add_argument("--baseline", default=None)
    ap.add_argument("--rules", default=None)
    ap.add_argument("--target", type=float, default=None, help="覆盖目标时长（秒）")
    ap.add_argument("--tolerance", type=float, default=None)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--out", default="")
    args = ap.parse_args()

    path = Path(args.script)
    if not path.exists():
        print(f"[FATAL] 稿件不存在：{path}")
        return 2
    try:
        script = load_script(path, args.target)
    except Exception as exc:
        print(f"[FATAL] 解析失败：{exc}")
        return 2
    bp = Path(args.baseline) if args.baseline else DEFAULT_BASELINE
    if not bp.exists():
        print(f"[FATAL] 语速基线不存在：{bp}")
        return 2
    baseline = json.loads(bp.read_text(encoding="utf-8"))
    rules, rules_path = load_rules(args.rules)
    report = lint(script, baseline, rules, args.tolerance)
    report["rules_source"] = rules_path
    print(render(report))
    if args.out:
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"[OK] 报告已写入：{out}")
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["summary"]["verdict"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())

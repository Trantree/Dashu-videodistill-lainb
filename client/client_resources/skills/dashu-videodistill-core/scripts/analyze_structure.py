#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
analyze_structure.py - 基于转写文本的视频结构分析

分析维度：
  1. 章节划分（开场/引入/分析/纠偏/建议/结尾）
  2. 开场类型识别（震撼结论/权威引用/灵魂拷问/数据反差/故事引入）
  3. 论证结构识别（对比/举例/排比/反常识/因果/递进）
  4. 互动埋点识别（公屏/弹幕/收藏/关注/点赞/评论）
  5. 数字锚与态度锚统计

用法：
    python analyze_structure.py --transcript transcript.txt --output structure_analysis.json
"""

import argparse
import json
import re
import os
from typing import List, Dict, Any, Tuple


class StructureAnalyzer:
    """视频结构分析器"""

    # 开场类型关键词
    OPENING_TYPES = {
        "震撼结论": ["竟然", "居然", "万万没想到", "颠覆认知", "你不知道", "真相是", "大错特错"],
        "权威引用": ["根据", "数据显示", "研究表明", "官方", "教育部", "考试院", "专家"],
        "灵魂拷问": ["你知道吗", "你有没有想过", "为什么", "凭什么", "难道", "是不是"],
        "数据反差": ["只有", "不到", "高达", "超过", "倍", "%", "差距", "对比"],
        "故事引入": ["我有一个朋友", "昨天", "今天", "有个家长", "案例", "事情是这样"],
    }

    # 论证结构关键词
    ARGUMENT_TYPES = {
        "对比": ["相比", "对比", "而", "但是", "然而", "区别", "不同", "一边...一边"],
        "举例": ["比如", "例如", "举个例子", "就像", "拿...来说", "以...为例"],
        "排比": ["第一", "第二", "第三", "首先", "其次", "最后", "一是", "二是", "三是"],
        "反常识": ["你以为", "其实", "实际上", "恰恰相反", "不是...而是", "误区"],
        "因果": ["因为", "所以", "因此", "导致", "造成", "原因是", "结果"],
        "递进": ["更重要的是", "不仅如此", "更进一步", "而且", "甚至", "关键在于"],
    }

    # 互动埋点关键词
    INTERACTION_TYPES = {
        "点赞": ["点赞", "点个赞", "双击"],
        "收藏": ["收藏", "保存", "转发"],
        "关注": ["关注", "订阅", "加个关注", "关注我"],
        "评论": ["评论", "留言", "打在公屏上", "弹幕", "告诉我"],
        "提问互动": ["你们觉得", "你怎么看", "同意吗", "对不对", "是不是"],
    }

    def __init__(self, transcript: str):
        self.transcript = transcript.strip()
        self.sentences = self._split_sentences(self.transcript)
        self.paragraphs = self._split_paragraphs(self.transcript)

    def analyze(self) -> Dict[str, Any]:
        """执行完整结构分析"""
        return {
            "基本信息": self._basic_info(),
            "章节划分": self._split_chapters(),
            "开场类型": self._detect_opening_type(),
            "论证结构": self._detect_argument_structure(),
            "互动埋点": self._detect_interactions(),
            "数字锚统计": self._extract_numbers(),
            "态度锚统计": self._extract_attitudes(),
            "金句提取": self._extract_quotes(),
        }

    def _basic_info(self) -> Dict[str, Any]:
        """基本信息"""
        char_count = len(self.transcript.replace(" ", "").replace("\n", ""))
        return {
            "总字数": char_count,
            "句子数": len(self.sentences),
            "段落数": len(self.paragraphs),
            "预估时长秒": round(char_count / 4.5, 1),  # 中文口播约4.5字/秒
            "平均句长字": round(char_count / max(len(self.sentences), 1), 1),
        }

    def _split_chapters(self) -> List[Dict[str, Any]]:
        """章节划分（基于语义关键词和位置）"""
        chapters = []
        total = len(self.sentences)

        # 简单的基于位置和关键词的章节划分
        chapter_defs = [
            ("开场钩子", 0, max(1, total // 10)),
            ("引入背景", max(1, total // 10), max(2, total // 5)),
            ("核心分析", max(2, total // 5), max(3, total * 2 // 3)),
            ("纠偏/建议", max(3, total * 2 // 3), max(4, total * 9 // 10)),
            ("结尾CTA", max(4, total * 9 // 10), total),
        ]

        for name, start, end in chapter_defs:
            if start >= total:
                continue
            end = min(end, total)
            chapter_text = "".join(self.sentences[start:end])
            chapters.append({
                "章节": name,
                "起始句": start + 1,
                "结束句": end,
                "字数": len(chapter_text.replace(" ", "")),
                "内容摘要": chapter_text[:80] + ("..." if len(chapter_text) > 80 else ""),
            })

        return chapters

    def _detect_opening_type(self) -> Dict[str, Any]:
        """开场类型识别（取前20%文本）"""
        opening_text = "".join(self.sentences[:max(1, len(self.sentences) // 5)])
        detected = []
        for otype, keywords in self.OPENING_TYPES.items():
            hits = [kw for kw in keywords if kw in opening_text]
            if hits:
                detected.append({
                    "类型": otype,
                    "命中关键词": hits,
                    "命中数": len(hits),
                })
        detected.sort(key=lambda x: x["命中数"], reverse=True)
        return {
            "开场文本": opening_text[:100],
            "识别结果": detected if detected else [{"类型": "未识别", "命中关键词": [], "命中数": 0}],
            "主类型": detected[0]["类型"] if detected else "未识别",
        }

    def _detect_argument_structure(self) -> Dict[str, Any]:
        """论证结构识别（全文）"""
        detected = []
        for atype, keywords in self.ARGUMENT_TYPES.items():
            hits = [kw for kw in keywords if kw in self.transcript]
            if hits:
                detected.append({
                    "结构": atype,
                    "命中关键词": hits[:5],
                    "命中数": len(hits),
                })
        detected.sort(key=lambda x: x["命中数"], reverse=True)
        return {
            "识别结果": detected,
            "主要结构": [d["结构"] for d in detected[:3]],
        }

    def _detect_interactions(self) -> Dict[str, Any]:
        """互动埋点识别"""
        detected = []
        for itype, keywords in self.INTERACTION_TYPES.items():
            hits = [kw for kw in keywords if kw in self.transcript]
            if hits:
                detected.append({
                    "类型": itype,
                    "命中关键词": hits,
                    "命中数": len(hits),
                })
        detected.sort(key=lambda x: x["命中数"], reverse=True)
        return {
            "识别结果": detected,
            "总埋点数": sum(d["命中数"] for d in detected),
        }

    def _extract_numbers(self) -> Dict[str, Any]:
        """数字锚提取"""
        # 匹配百分比、整数、小数
        patterns = [
            (r"\d+\.?\d*%", "百分比"),
            (r"\d+\.?\d*倍", "倍数"),
            (r"\d+\.?\d*(?:万|亿|千|百)", "数量级"),
            (r"\d{4}年", "年份"),
            (r"第[一二三四五六七八九十\d]+", "序数"),
        ]
        all_numbers = []
        for pattern, ntype in patterns:
            matches = re.findall(pattern, self.transcript)
            for m in matches:
                all_numbers.append({"类型": ntype, "值": m})
        return {
            "总数": len(all_numbers),
            "明细": all_numbers[:30],  # 最多显示30个
        }

    def _extract_attitudes(self) -> Dict[str, Any]:
        """态度锚提取（强烈情感词）"""
        positive = ["重要", "关键", "核心", "必须", "一定要", "千万", "绝对", "肯定", "最好"]
        negative = ["风险", "危险", "坑", "陷阱", "误区", "错误", "失败", "后悔", "来不及"]
        warning = ["注意", "提醒", "警惕", "小心", "别", "不要", "禁止", "切勿"]

        def count_words(words):
            return sum(self.transcript.count(w) for w in words)

        return {
            "强调词数": count_words(positive),
            "风险词数": count_words(negative),
            "警示词数": count_words(warning),
            "总态度锚数": count_words(positive) + count_words(negative) + count_words(warning),
        }

    def _extract_quotes(self) -> List[str]:
        """金句提取（短、有冲击力的句子）"""
        quotes = []
        for sent in self.sentences:
            sent_clean = sent.strip()
            # 金句特征：15-40字，包含态度词或对比结构
            if 10 <= len(sent_clean) <= 50:
                has_attitude = any(w in sent_clean for w in
                    ["不是", "而是", "才是", "就是", "必须", "千万", "绝对", "核心", "关键", "本质"])
                has_contrast = any(w in sent_clean for w in
                    ["相比", "而不是", "区别", "差距", "一边", "同样"])
                if has_attitude or has_contrast:
                    quotes.append(sent_clean)
        return quotes[:10]  # 最多10条

    def _split_sentences(self, text: str) -> List[str]:
        """按标点拆分句子"""
        # 先去掉多余空白
        text = re.sub(r"\s+", "", text)
        # 按句号、问号、感叹号、分号拆分
        sentences = re.split(r"(?<=[。？！；])", text)
        return [s.strip() for s in sentences if s.strip()]

    def _split_paragraphs(self, text: str) -> List[str]:
        """按换行拆分段落"""
        paragraphs = [p.strip() for p in text.split("\n") if p.strip()]
        return paragraphs if paragraphs else [text]


def main():
    parser = argparse.ArgumentParser(description="视频结构分析")
    parser.add_argument("--transcript", required=True, help="转写文本文件路径")
    parser.add_argument("--output", required=True, help="输出JSON路径")
    args = parser.parse_args()

    with open(args.transcript, "r", encoding="utf-8") as f:
        transcript = f.read()

    analyzer = StructureAnalyzer(transcript)
    result = analyzer.analyze()

    os.makedirs(os.path.dirname(os.path.abspath(args.output)), exist_ok=True)
    with open(args.output, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)

    print(f"结构分析完成: {args.output}")
    print(f"章节数: {len(result['章节划分'])}")
    print(f"开场类型: {result['开场类型']['主类型']}")
    print(f"主要论证结构: {result['论证结构']['主要结构']}")
    print(f"互动埋点数: {result['互动埋点']['总埋点数']}")
    print(f"数字锚数: {result['数字锚统计']['总数']}")
    print(f"金句数: {len(result['金句提取'])}")


if __name__ == "__main__":
    main()

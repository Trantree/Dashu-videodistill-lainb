#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
gen_skeleton.py - 从结构分析结果生成可复用的文案骨架模板

用法：
    python gen_skeleton.py --structure structure_analysis.json --transcript transcript.txt --output 文案骨架.md
"""

import argparse
import json
import os
from typing import Dict, Any, List


class SkeletonGenerator:
    """文案骨架生成器"""

    def __init__(self, structure: Dict[str, Any], transcript: str):
        self.structure = structure
        self.transcript = transcript.strip()

    def generate(self) -> str:
        """生成文案骨架Markdown"""
        sections = []

        # 标题
        sections.append(self._header())

        # 一、基本信息
        sections.append(self._basic_info())

        # 二、结构骨架（章节模板）
        sections.append(self._structure_skeleton())

        # 三、开场公式
        sections.append(self._opening_formula())

        # 四、论证结构模板
        sections.append(self._argument_templates())

        # 五、互动埋点模板
        sections.append(self._interaction_template())

        # 六、金句库
        sections.append(self._quotes_library())

        # 七、数字锚使用指南
        sections.append(self._numbers_guide())

        # 八、仿写检查清单
        sections.append(self._checklist())

        return "\n\n".join(sections)

    def _header(self) -> str:
        return """# 文案骨架模板（蒸馏产物）

> 本文件从竞品视频蒸馏生成，可复用结构、公式、模板，供原创文案参考。
> 注意：只学结构和方法，不搬运原文案、画面和账号资产。"""

    def _basic_info(self) -> str:
        info = self.structure.get("基本信息", {})
        opening = self.structure.get("开场类型", {})
        args = self.structure.get("论证结构", {})
        return f"""## 一、基本信息

| 维度 | 值 |
|------|-----|
| 总字数 | {info.get('总字数', 'N/A')} |
| 句子数 | {info.get('句子数', 'N/A')} |
| 预估时长 | {info.get('预估时长秒', 'N/A')}秒 |
| 平均句长 | {info.get('平均句长字', 'N/A')}字 |
| 开场类型 | {opening.get('主类型', 'N/A')} |
| 主要论证结构 | {'、'.join(args.get('主要结构', []))} |"""

    def _structure_skeleton(self) -> str:
        chapters = self.structure.get("章节划分", [])
        lines = ["## 二、结构骨架（章节模板）", ""]
        lines.append("| 章节 | 作用 | 字数占比参考 | 仿写要点 |")
        lines.append("|------|------|-------------|---------|")
        for ch in chapters:
            name = ch.get("章节", "")
            ratio = f"{ch.get('字数', 0) / max(self.structure.get('基本信息', {}).get('总字数', 1), 1) * 100:.0f}%"
            summary = ch.get("内容摘要", "")[:30]
            lines.append(f"| {name} | {self._chapter_purpose(name)} | {ratio} | {summary}... |")
        lines.append("")
        lines.append("### 仿写顺序：")
        lines.append("1. 先写开场钩子（1-2句，制造悬念/反差/震撼）")
        lines.append("2. 引入背景（为什么现在讲这个，数据/政策/事件支撑）")
        lines.append("3. 核心分析（分点拆解，每点一个论证结构）")
        lines.append("4. 纠偏/建议（纠正常见误区，给出可操作建议）")
        lines.append("5. 结尾CTA（互动引导+关注引导+下期预告）")
        return "\n".join(lines)

    def _chapter_purpose(self, name: str) -> str:
        purposes = {
            "开场钩子": "抓住注意力，制造继续看的理由",
            "引入背景": "建立语境，说明为什么这个话题现在重要",
            "核心分析": "主体内容，分点拆解，提供价值",
            "纠偏/建议": "纠正误区，给出可操作的行动建议",
            "结尾CTA": "引导互动、关注，留下记忆点",
        }
        return purposes.get(name, "承上启下")

    def _opening_formula(self) -> str:
        opening = self.structure.get("开场类型", {})
        otype = opening.get("主类型", "未识别")
        formulas = {
            "震撼结论": "【竟然/万万没想到】+【反常识结论】+【继续看的理由】",
            "权威引用": "【根据/数据显示】+【权威来源】+【关键数字】+【解读】",
            "灵魂拷问": "【你知道吗/你有没有想过】+【直击痛点的问题】+【答案预告】",
            "数据反差": "【只有/不到X%】vs【高达Y%】+【差距意味着什么】",
            "故事引入": "【我有一个朋友/昨天有个家长】+【具体场景】+【引出话题】",
        }
        formula = formulas.get(otype, "根据内容特点选择合适开场")
        hits = opening.get("识别结果", [{}])[0].get("命中关键词", [])
        return f"""## 三、开场公式

**识别到的开场类型：{otype}**

**可复用公式：**
> {formula}

**原文命中关键词：** {', '.join(hits) if hits else '无'}

**仿写要点：**
- 开场1-2句必须抓住注意力，不要铺垫
- 用数字、反差、提问、故事四种方式之一
- 开场最后一句要制造"继续看"的理由（悬念/预告/利益点）"""

    def _argument_templates(self) -> str:
        args = self.structure.get("论证结构", {})
        structures = args.get("识别结果", [])
        lines = ["## 四、论证结构模板", ""]
        lines.append("| 结构 | 命中数 | 可复用模板 |")
        lines.append("|------|--------|-----------|")
        templates = {
            "对比": "【A情况】vs【B情况】+【差距意味着什么】+【你应该选哪个】",
            "举例": "【比如/例如】+【具体案例/数据】+【说明什么道理】",
            "排比": "【第一...第二...第三...】+【每点一个论据】+【总结】",
            "反常识": "【你以为X】+【其实Y】+【为什么是Y】+【这意味着什么】",
            "因果": "【因为X】+【所以Y】+【这导致了Z】+【怎么办】",
            "递进": "【不仅X】+【更重要的是Y】+【关键在于Z】",
        }
        for s in structures:
            name = s.get("结构", "")
            count = s.get("命中数", 0)
            tmpl = templates.get(name, "根据内容特点组织")
            lines.append(f"| {name} | {count} | {tmpl} |")
        return "\n".join(lines)

    def _interaction_template(self) -> str:
        interactions = self.structure.get("互动埋点", {})
        detected = interactions.get("识别结果", [])
        lines = ["## 五、互动埋点模板", ""]
        lines.append(f"**总埋点数：{interactions.get('总埋点数', 0)}**")
        lines.append("")
        lines.append("| 类型 | 命中数 | 可复用句式 |")
        lines.append("|------|--------|-----------|")
        phrases = {
            "点赞": "觉得有用的话，点个赞支持一下",
            "收藏": "建议收藏，以后做升学规划的时候用得上",
            "关注": "关注Dashu，升学不迷路",
            "评论": "你家孩子选的哪个组合？评论区告诉我",
            "提问互动": "你们觉得这个变化大不大？同意吗？",
        }
        for d in detected:
            name = d.get("类型", "")
            count = d.get("命中数", 0)
            phrase = phrases.get(name, "根据内容设计互动")
            lines.append(f"| {name} | {count} | {phrase} |")
        lines.append("")
        lines.append("**埋点位置建议：**")
        lines.append("- 开场后10秒：第一次互动（提问/共鸣）")
        lines.append("- 核心分析中段：收藏引导（价值点出现时）")
        lines.append("- 结尾前：评论引导（开放式问题）")
        lines.append("- 最后一句：关注引导（固定话术）")
        return "\n".join(lines)

    def _quotes_library(self) -> str:
        quotes = self.structure.get("金句提取", [])
        lines = ["## 六、金句库（可复用句式）", ""]
        if quotes:
            for i, q in enumerate(quotes, 1):
                lines.append(f"{i}. {q}")
        else:
            lines.append("（未提取到明显金句）")
        lines.append("")
        lines.append("**金句仿写公式：**")
        lines.append("- 不是X，而是Y（反转结构）")
        lines.append("- X才是Y的关键/核心/本质（强调结构）")
        lines.append("- X和Y的区别，决定了Z（对比结构）")
        lines.append("- 千万不要X，否则Y（警示结构）")
        return "\n".join(lines)

    def _numbers_guide(self) -> str:
        numbers = self.structure.get("数字锚统计", {})
        details = numbers.get("明细", [])
        lines = ["## 七、数字锚使用指南", ""]
        lines.append(f"**总数字锚数：{numbers.get('总数', 0)}**")
        lines.append("")
        if details:
            lines.append("**原文数字锚示例：**")
            for n in details[:10]:
                lines.append(f"- [{n.get('类型', '')}] {n.get('值', '')}")
            lines.append("")
        lines.append("**数字锚使用原则：**")
        lines.append("1. 每个核心观点配1-2个数字锚，增强可信度")
        lines.append("2. 数字要有反差（96% vs 50%），比单一数字更有冲击力")
        lines.append("3. 数字后必须跟解读（这个数字意味着什么），不要只甩数字")
        lines.append("4. 关键数字可以重复出现（开场提一次，分析提一次，结尾再提一次）")
        return "\n".join(lines)

    def _checklist(self) -> str:
        return """## 八、仿写检查清单

写完文案后，逐项检查：

- [ ] 开场1-2句是否抓住注意力？有没有"继续看"的理由？
- [ ] 结构是否完整（开场→背景→分析→建议→CTA）？
- [ ] 每个核心观点是否有数字锚/案例支撑？
- [ ] 是否用了至少2种论证结构（对比/举例/排比/反常识）？
- [ ] 有没有金句？是否在关键位置出现？
- [ ] 互动埋点是否至少3处（提问/收藏/评论/关注）？
- [ ] 结尾是否有明确的CTA和记忆点？
- [ ] 总时长是否在目标范围内（口播约4.5字/秒）？
- [ ] 是否经过写作条线四道前置审（合规/IP/流量/爆款对标）？

---

*本骨架由 ora-dashuharness-distill 自动生成，仅供结构学习参考，不构成对原文案的搬运。*"""


def main():
    parser = argparse.ArgumentParser(description="生成文案骨架模板")
    parser.add_argument("--structure", required=True, help="结构分析JSON路径")
    parser.add_argument("--transcript", required=True, help="转写文本路径")
    parser.add_argument("--output", required=True, help="输出Markdown路径")
    args = parser.parse_args()

    with open(args.structure, "r", encoding="utf-8") as f:
        structure = json.load(f)
    with open(args.transcript, "r", encoding="utf-8") as f:
        transcript = f.read()

    generator = SkeletonGenerator(structure, transcript)
    skeleton = generator.generate()

    os.makedirs(os.path.dirname(os.path.abspath(args.output)), exist_ok=True)
    with open(args.output, "w", encoding="utf-8") as f:
        f.write(skeleton)

    print(f"文案骨架生成完成: {args.output}")
    print(f"章节数: {len(structure.get('章节划分', []))}")
    print(f"金句数: {len(structure.get('金句提取', []))}")


if __name__ == "__main__":
    main()

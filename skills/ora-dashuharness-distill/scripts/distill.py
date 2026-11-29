#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
distill.py - 竞品视频蒸馏主入口

全流程编排：
  1. 视频预检（时长/分辨率/编码）
  2. 音频提取（ffmpeg → MP3）
  3. 关键帧抽取（按间隔抽帧 + manifest）
  4. 结构分析（基于转写文本：章节/开场/论证/互动/数字锚/金句）
  5. 文案骨架生成（可复用模板）
  6. 蒸馏报告生成（汇总所有分析结果）

用法：
    python distill.py --input video.mp4 --transcript transcript.txt --output-dir 蒸馏输出/
    python distill.py --input video.mp4 --output-dir 蒸馏输出/  # 无转写文本时只做视听分析
"""

import argparse
import json
import os
import sys
from pathlib import Path
from datetime import datetime

# 导入子模块
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from extract_audio import extract_audio, get_audio_duration
from extract_frames import extract_frames, get_video_duration, get_video_fps
from analyze_structure import StructureAnalyzer
from gen_skeleton import SkeletonGenerator


class VideoDistiller:
    """视频蒸馏器"""

    def __init__(self, input_path: str, output_dir: str,
                 transcript_path: str = None,
                 frame_interval: float = 5.0,
                 depth: str = "standard"):
        self.input_path = os.path.abspath(input_path)
        self.output_dir = os.path.abspath(output_dir)
        self.transcript_path = os.path.abspath(transcript_path) if transcript_path else None
        self.frame_interval = frame_interval
        self.depth = depth  # quick / standard / deep

        # 深度配置（抽帧铁律：间隔不得低于2秒）
        self.depth_config = {
            "quick": {"frame_interval": 10.0, "max_frames": 20},
            "standard": {"frame_interval": 5.0, "max_frames": 60},
            "deep": {"frame_interval": 2.0, "max_frames": 120},
        }
        cfg = self.depth_config.get(depth, self.depth_config["standard"])
        if frame_interval == 5.0:  # 用户没显式指定时用深度默认值
            self.frame_interval = cfg["frame_interval"]

        # 抽帧铁律：间隔不得低于2秒
        if self.frame_interval < 2.0:
            print(f"[WARN] 抽帧间隔 {self.frame_interval}s 低于铁律下限 2s，已强制改为 2s")
            self.frame_interval = 2.0

        # 创建输出目录结构
        self._create_dirs()

        # 结果存储
        self.results = {
            "基本信息": {},
            "音频提取": {},
            "抽帧结果": {},
            "结构分析": {},
            "文案骨架": {},
            "蒸馏报告": {},
        }

    def _create_dirs(self):
        """创建输出目录结构"""
        dirs = [
            self.output_dir,
            os.path.join(self.output_dir, "原片"),
            os.path.join(self.output_dir, "音频"),
            os.path.join(self.output_dir, "抽帧"),
            os.path.join(self.output_dir, "分析"),
        ]
        for d in dirs:
            os.makedirs(d, exist_ok=True)

    def run(self) -> dict:
        """执行完整蒸馏流程"""
        print("=" * 60)
        print("  竞品视频蒸馏 · ora-dashuharness-distill")
        print("=" * 60)
        print(f"输入视频: {self.input_path}")
        print(f"输出目录: {self.output_dir}")
        print(f"蒸馏深度: {self.depth}")
        print(f"转写文本: {self.transcript_path or '（无，仅做视听分析）'}")
        print()

        # Step 1: 视频预检
        self._step_precheck()

        # Step 2: 音频提取
        self._step_extract_audio()

        # Step 3: 关键帧抽取
        self._step_extract_frames()

        # Step 4: 结构分析（需要转写文本）
        if self.transcript_path and os.path.exists(self.transcript_path):
            self._step_analyze_structure()
        else:
            print("[Step 4] 无转写文本，跳过结构分析")
            print("  提示：可先用飞书妙记转写音频，再用 --transcript 参数传入")

        # Step 5: 文案骨架生成
        if self.results["结构分析"]:
            self._step_gen_skeleton()
        else:
            print("[Step 5] 无结构分析结果，跳过文案骨架生成")

        # Step 6: 生成蒸馏报告
        self._step_gen_report()

        print()
        print("=" * 60)
        print("  蒸馏完成！")
        print("=" * 60)
        print(f"输出目录: {self.output_dir}")
        print(f"蒸馏报告: {os.path.join(self.output_dir, '蒸馏报告.md')}")
        if self.results["文案骨架"]:
            print(f"文案骨架: {os.path.join(self.output_dir, '文案骨架.md')}")
        print()

        return self.results

    def _step_precheck(self):
        """Step 1: 视频预检"""
        print("[Step 1] 视频预检...")
        if not os.path.exists(self.input_path):
            raise FileNotFoundError(f"输入视频不存在: {self.input_path}")

        duration = get_video_duration(self.input_path)
        fps = get_video_fps(self.input_path)
        size_mb = os.path.getsize(self.input_path) / (1024 * 1024)

        self.results["基本信息"] = {
            "源文件路径": self.input_path,
            "文件名": os.path.basename(self.input_path),
            "文件大小MB": round(size_mb, 2),
            "视频时长秒": round(duration, 2),
            "视频帧率": round(fps, 2),
            "蒸馏深度": self.depth,
            "蒸馏时间": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        }
        print(f"  时长: {duration:.1f}秒, 帧率: {fps:.1f}fps, 大小: {size_mb:.1f}MB")

    def _step_extract_audio(self):
        """Step 2: 音频提取"""
        print("[Step 2] 音频提取...")
        audio_path = os.path.join(self.output_dir, "音频", "原片音频.mp3")
        try:
            extract_audio(self.input_path, audio_path, bitrate=128)
            duration = get_audio_duration(audio_path)
            size_mb = os.path.getsize(audio_path) / (1024 * 1024)
            self.results["音频提取"] = {
                "音频路径": audio_path,
                "时长秒": round(duration, 2),
                "大小MB": round(size_mb, 2),
                "比特率": "128kbps",
                "状态": "成功",
            }
            print(f"  音频提取完成: {duration:.1f}秒, {size_mb:.1f}MB")
        except Exception as e:
            self.results["音频提取"] = {"状态": "失败", "错误": str(e)}
            print(f"  [WARN] 音频提取失败: {e}")

    def _step_extract_frames(self):
        """Step 3: 关键帧抽取"""
        print("[Step 3] 关键帧抽取...")
        frames_dir = os.path.join(self.output_dir, "抽帧")
        try:
            frames = extract_frames(
                self.input_path, frames_dir,
                interval=self.frame_interval, quality=92
            )
            self.results["抽帧结果"] = {
                "帧目录": frames_dir,
                "抽帧数量": len(frames),
                "抽帧间隔秒": self.frame_interval,
                "清单文件": os.path.join(frames_dir, "frames_manifest.json"),
                "状态": "成功",
            }
            print(f"  抽帧完成: {len(frames)}帧, 间隔{self.frame_interval}秒")
        except Exception as e:
            self.results["抽帧结果"] = {"状态": "失败", "错误": str(e)}
            print(f"  [WARN] 抽帧失败: {e}")

    def _step_analyze_structure(self):
        """Step 4: 结构分析"""
        print("[Step 4] 结构分析...")
        try:
            with open(self.transcript_path, "r", encoding="utf-8") as f:
                transcript = f.read()

            analyzer = StructureAnalyzer(transcript)
            structure = analyzer.analyze()

            # 保存结构分析JSON
            structure_path = os.path.join(self.output_dir, "分析", "structure_analysis.json")
            with open(structure_path, "w", encoding="utf-8") as f:
                json.dump(structure, f, ensure_ascii=False, indent=2)

            self.results["结构分析"] = structure
            print(f"  章节数: {len(structure['章节划分'])}")
            print(f"  开场类型: {structure['开场类型']['主类型']}")
            print(f"  主要论证结构: {'、'.join(structure['论证结构']['主要结构'])}")
            print(f"  互动埋点数: {structure['互动埋点']['总埋点数']}")
            print(f"  数字锚数: {structure['数字锚统计']['总数']}")
            print(f"  金句数: {len(structure['金句提取'])}")
        except Exception as e:
            self.results["结构分析"] = {}
            print(f"  [WARN] 结构分析失败: {e}")

    def _step_gen_skeleton(self):
        """Step 5: 文案骨架生成"""
        print("[Step 5] 文案骨架生成...")
        try:
            with open(self.transcript_path, "r", encoding="utf-8") as f:
                transcript = f.read()

            generator = SkeletonGenerator(self.results["结构分析"], transcript)
            skeleton = generator.generate()

            skeleton_path = os.path.join(self.output_dir, "文案骨架.md")
            with open(skeleton_path, "w", encoding="utf-8") as f:
                f.write(skeleton)

            self.results["文案骨架"] = {
                "骨架路径": skeleton_path,
                "章节数": len(self.results["结构分析"]["章节划分"]),
                "金句数": len(self.results["结构分析"]["金句提取"]),
                "状态": "成功",
            }
            print(f"  文案骨架生成完成: {skeleton_path}")
        except Exception as e:
            self.results["文案骨架"] = {"状态": "失败", "错误": str(e)}
            print(f"  [WARN] 文案骨架生成失败: {e}")

    def _step_gen_report(self):
        """Step 6: 生成蒸馏报告"""
        print("[Step 6] 生成蒸馏报告...")
        report = self._build_report()
        report_path = os.path.join(self.output_dir, "蒸馏报告.md")
        with open(report_path, "w", encoding="utf-8") as f:
            f.write(report)

        # 同时保存JSON格式的完整结果
        json_path = os.path.join(self.output_dir, "分析", "distill_results.json")
        with open(json_path, "w", encoding="utf-8") as f:
            json.dump(self.results, f, ensure_ascii=False, indent=2)

        self.results["蒸馏报告"] = {
            "报告路径": report_path,
            "JSON路径": json_path,
            "状态": "成功",
        }
        print(f"  蒸馏报告生成完成: {report_path}")

    def _build_report(self) -> str:
        """构建蒸馏报告Markdown"""
        info = self.results.get("基本信息", {})
        audio = self.results.get("音频提取", {})
        frames = self.results.get("抽帧结果", {})
        structure = self.results.get("结构分析", {})

        lines = [
            "# 竞品视频蒸馏报告",
            "",
            f"> 蒸馏时间：{info.get('蒸馏时间', 'N/A')}",
            f"> 蒸馏深度：{info.get('蒸馏深度', 'N/A')}",
            "",
            "## 一、基本信息",
            "",
            "| 项目 | 值 |",
            "|------|-----|",
            f"| 源文件 | {info.get('文件名', 'N/A')} |",
            f"| 时长 | {info.get('视频时长秒', 'N/A')}秒 |",
            f"| 帧率 | {info.get('视频帧率', 'N/A')}fps |",
            f"| 文件大小 | {info.get('文件大小MB', 'N/A')}MB |",
            "",
            "## 二、视听分析",
            "",
            f"- **音频提取**：{audio.get('状态', '未执行')}，{audio.get('时长秒', 'N/A')}秒，{audio.get('大小MB', 'N/A')}MB",
            f"- **关键帧抽取**：{frames.get('状态', '未执行')}，{frames.get('抽帧数量', 'N/A')}帧，间隔{frames.get('抽帧间隔秒', 'N/A')}秒",
            "",
        ]

        if structure:
            opening = structure.get("开场类型", {})
            args = structure.get("论证结构", {})
            interactions = structure.get("互动埋点", {})
            numbers = structure.get("数字锚统计", {})
            quotes = structure.get("金句提取", [])

            lines.extend([
                "## 三、结构分析",
                "",
                "### 3.1 章节划分",
                "",
                "| 章节 | 字数 | 内容摘要 |",
                "|------|------|---------|",
            ])
            for ch in structure.get("章节划分", []):
                lines.append(f"| {ch.get('章节', '')} | {ch.get('字数', '')} | {ch.get('内容摘要', '')[:40]} |")

            lines.extend([
                "",
                "### 3.2 开场类型",
                "",
                f"- **主类型**：{opening.get('主类型', 'N/A')}",
                f"- **开场文本**：{opening.get('开场文本', 'N/A')[:80]}",
                "",
                "### 3.3 论证结构",
                "",
                f"- **主要结构**：{'、'.join(args.get('主要结构', []))}",
                "",
                "| 结构 | 命中数 |",
                "|------|--------|",
            ])
            for s in args.get("识别结果", []):
                lines.append(f"| {s.get('结构', '')} | {s.get('命中数', 0)} |")

            lines.extend([
                "",
                "### 3.4 互动埋点",
                "",
                f"- **总埋点数**：{interactions.get('总埋点数', 0)}",
                "",
                "| 类型 | 命中数 |",
                "|------|--------|",
            ])
            for d in interactions.get("识别结果", []):
                lines.append(f"| {d.get('类型', '')} | {d.get('命中数', 0)} |")

            lines.extend([
                "",
                "### 3.5 数字锚与金句",
                "",
                f"- **数字锚总数**：{numbers.get('总数', 0)}",
                f"- **金句数**：{len(quotes)}",
                "",
            ])
            if quotes:
                lines.append("**金句摘录：**")
                lines.append("")
                for i, q in enumerate(quotes[:5], 1):
                    lines.append(f"{i}. {q}")
                lines.append("")

        lines.extend([
            "## 四、产出文件清单",
            "",
            "| 文件 | 说明 |",
            "|------|------|",
            f"| 音频/原片音频.mp3 | 提取的音频文件 |",
            f"| 抽帧/ | 关键帧目录 + frames_manifest.json |",
            f"| 分析/structure_analysis.json | 结构分析完整数据 |",
            f"| 分析/distill_results.json | 蒸馏全流程结果JSON |",
            f"| 文案骨架.md | 可复用文案骨架模板 |",
            f"| 蒸馏报告.md | 本报告 |",
            "",
            "## 五、回灌建议",
            "",
            "1. **文案层**：将文案骨架.md中的结构、公式、金句入库到 paper harness 的 skeletons/ 目录",
            "2. **画面层**：根据抽帧结果分析画面类型，将可复用的画面组件建议回灌到 video harness",
            "3. **产线层**：将本次蒸馏的选题角度、开场公式加入选题池，供 organic agent 后续选题参考",
            "",
            "---",
            "",
            "*本报告由 ora-dashuharness-distill 自动生成*",
        ])

        return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description="竞品视频蒸馏主入口")
    parser.add_argument("--input", required=True, help="输入视频路径")
    parser.add_argument("--transcript", help="转写文本路径（可选，无则只做视听分析）")
    parser.add_argument("--output-dir", required=True, help="输出目录")
    parser.add_argument("--frame-interval", type=float, default=5.0, help="抽帧间隔（秒），默认5，铁律不得低于2")
    parser.add_argument("--depth", default="standard", choices=["quick", "standard", "deep"],
                        help="蒸馏深度：quick(快速)/standard(标准)/deep(深度)")
    args = parser.parse_args()

    distiller = VideoDistiller(
        input_path=args.input,
        output_dir=args.output_dir,
        transcript_path=args.transcript,
        frame_interval=args.frame_interval,
        depth=args.depth,
    )
    distiller.run()


if __name__ == "__main__":
    main()

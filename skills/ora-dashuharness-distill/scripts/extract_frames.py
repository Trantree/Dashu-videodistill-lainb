#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
extract_frames.py - 从视频按间隔抽取关键帧

【抽帧铁律（260913 Dashu裁定）】
1. 最起码以 4-5 秒为一个界限抽帧，禁止逐帧或 1 秒多帧（无变化，浪费内存/token）
2. 默认间隔 5 秒；精细化分析时可加密到 2-3 秒，但不得低于 2 秒
3. 根据文案变化密度动态调整：
   - 文案变化快（画面切换多）→ 多抽帧（间隔 2-3 秒）
   - 文案没变化（同一页面停留）→ 少抽帧（间隔 5-10 秒）
4. 长视频（>5分钟）先按 10 秒粗抽定位章节，再在变化密集区加密抽帧

用法：
    python extract_frames.py --input video.mp4 --output-dir frames/ [--interval 5] [--quality 92]
"""

import argparse
import subprocess
import os
import json
from pathlib import Path
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)


def extract_frames(input_path: str, output_dir: str,
                   interval: float = 5.0, quality: int = 92) -> list:
    """
    从视频按间隔抽帧

    参数:
        input_path: 输入视频路径
        output_dir: 输出帧目录
        interval: 抽帧间隔（秒），默认5秒（抽帧铁律：不得低于2秒）
        quality: JPEG质量（1-100），默认92

    返回:
        抽帧文件列表（按时间排序）
    """
    # 抽帧铁律：间隔不得低于2秒
    if interval < 2.0:
        print(f"[WARN] 抽帧间隔 {interval}s 低于铁律下限 2s，已强制改为 2s")
        interval = 2.0
    if not os.path.exists(input_path):
        raise FileNotFoundError(f"输入视频不存在: {input_path}")

    os.makedirs(output_dir, exist_ok=True)

    # 获取视频时长
    duration = get_video_duration(input_path)
    fps = get_video_fps(input_path)

    # 计算抽帧数量
    num_frames = max(1, int(duration / interval))

    # 用ffmpeg按间隔抽帧
    # 使用select滤镜按时间间隔选择帧，避免seek导致的关键帧重复问题
    output_pattern = os.path.join(output_dir, "frame_%04d.jpg")

    # 方法：用fps滤镜控制输出帧率 = 1/interval
    output_fps = 1.0 / interval
    cmd = [
        "ffmpeg", "-y",
        "-i", input_path,
        "-vf", f"fps={output_fps}",
        "-q:v", str(max(1, min(100, 100 - quality))),  # ffmpeg的q:v是2-31，越小质量越高
        "-frames:v", str(num_frames),
        output_pattern
    ]

    result = subprocess.run(cmd, capture_output=True, text=True,
                            timeout=600, encoding="utf-8", errors="replace", creationflags=NO_WINDOW)
    if result.returncode != 0:
        # 回退方案：用select滤镜按帧号选择
        frame_interval = max(1, int(fps * interval))
        cmd2 = [
            "ffmpeg", "-y",
            "-i", input_path,
            "-vf", f"select=not(mod(n\\,{frame_interval}))",
            "-vsync", "vfr",
            "-q:v", "2",
            output_pattern
        ]
        result2 = subprocess.run(cmd2, capture_output=True, text=True,
                                 timeout=600, encoding="utf-8", errors="replace", creationflags=NO_WINDOW)
        if result2.returncode != 0:
            raise RuntimeError(f"抽帧失败: {result.stderr[-300:]}\n回退方案也失败: {result2.stderr[-300:]}")

    # 收集生成的帧文件
    frames = sorted(Path(output_dir).glob("frame_*.jpg"))
    frame_list = []
    for i, frame_path in enumerate(frames):
        timestamp = i * interval
        frame_list.append({
            "index": i + 1,
            "file": str(frame_path),
            "filename": frame_path.name,
            "timestamp_sec": round(timestamp, 2),
            "timestamp_fmt": format_timestamp(timestamp),
            "size_bytes": frame_path.stat().st_size
        })

    # 写manifest
    manifest = {
        "source_video": os.path.abspath(input_path),
        "video_duration_sec": round(duration, 2),
        "video_fps": round(fps, 2),
        "extract_interval_sec": interval,
        "jpeg_quality": quality,
        "total_frames": len(frame_list),
        "frames": frame_list
    }
    manifest_path = os.path.join(output_dir, "frames_manifest.json")
    with open(manifest_path, "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)

    return frame_list


def get_video_duration(video_path: str) -> float:
    """获取视频时长（秒）"""
    cmd = [
        "ffprobe", "-v", "error",
        "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1",
        video_path
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=30, creationflags=NO_WINDOW)
    try:
        return float(result.stdout.strip())
    except ValueError:
        return 0.0


def get_video_fps(video_path: str) -> float:
    """获取视频帧率"""
    cmd = [
        "ffprobe", "-v", "error",
        "-select_streams", "v:0",
        "-show_entries", "stream=r_frame_rate",
        "-of", "default=noprint_wrappers=1:nokey=1",
        video_path
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=30, creationflags=NO_WINDOW)
    try:
        rate = result.stdout.strip()
        if "/" in rate:
            num, den = rate.split("/")
            return float(num) / float(den)
        return float(rate)
    except (ValueError, ZeroDivisionError):
        return 30.0


def format_timestamp(seconds: float) -> str:
    """秒转 MM:SS 格式"""
    m = int(seconds // 60)
    s = int(seconds % 60)
    return f"{m:02d}:{s:02d}"


def main():
    parser = argparse.ArgumentParser(description="从视频抽取关键帧")
    parser.add_argument("--input", required=True, help="输入视频路径")
    parser.add_argument("--output-dir", required=True, help="输出帧目录")
    parser.add_argument("--interval", type=float, default=5.0, help="抽帧间隔（秒），默认5，铁律不得低于2")
    parser.add_argument("--quality", type=int, default=92, help="JPEG质量（1-100），默认92")
    args = parser.parse_args()

    frames = extract_frames(args.input, args.output_dir, args.interval, args.quality)
    print(f"抽帧完成: {len(frames)}帧")
    print(f"输出目录: {args.output_dir}")
    print(f"清单文件: {os.path.join(args.output_dir, 'frames_manifest.json')}")


if __name__ == "__main__":
    main()

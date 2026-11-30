#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
extract_audio.py - 从视频文件提取音频为MP3

用法：
    python extract_audio.py --input video.mp4 --output audio.mp3 [--bitrate 128]
"""

import argparse
import subprocess
import os
from pathlib import Path
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)


def extract_audio(input_path: str, output_path: str, bitrate: int = 128) -> str:
    """
    从视频提取音频

    参数:
        input_path: 输入视频路径
        output_path: 输出MP3路径
        bitrate: 音频比特率（kbps），默认128

    返回:
        输出音频路径
    """
    if not os.path.exists(input_path):
        raise FileNotFoundError(f"输入视频不存在: {input_path}")

    os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)

    cmd = [
        "ffmpeg", "-y",
        "-i", input_path,
        "-vn",  # 不要视频
        "-acodec", "libmp3lame",
        "-b:a", f"{bitrate}k",
        "-ar", "44100",
        "-ac", "2",
        output_path
    ]

    result = subprocess.run(cmd, capture_output=True, text=True,
                            timeout=300, encoding="utf-8", errors="replace", creationflags=NO_WINDOW)
    if result.returncode != 0:
        raise RuntimeError(f"音频提取失败: {result.stderr[-500:]}")

    if not os.path.exists(output_path):
        raise RuntimeError(f"音频提取后文件不存在: {output_path}")

    return output_path


def get_audio_duration(audio_path: str) -> float:
    """获取音频时长（秒）"""
    cmd = [
        "ffprobe", "-v", "error",
        "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1",
        audio_path
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=30, creationflags=NO_WINDOW)
    try:
        return float(result.stdout.strip())
    except ValueError:
        return 0.0


def main():
    parser = argparse.ArgumentParser(description="从视频提取音频")
    parser.add_argument("--input", required=True, help="输入视频路径")
    parser.add_argument("--output", required=True, help="输出MP3路径")
    parser.add_argument("--bitrate", type=int, default=128, help="音频比特率（kbps）")
    args = parser.parse_args()

    output = extract_audio(args.input, args.output, args.bitrate)
    duration = get_audio_duration(output)
    size_mb = os.path.getsize(output) / (1024 * 1024)
    print(f"音频提取完成: {output}")
    print(f"时长: {duration:.1f}秒, 大小: {size_mb:.2f}MB")


if __name__ == "__main__":
    main()

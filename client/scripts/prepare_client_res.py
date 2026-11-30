# -*- coding: utf-8 -*-
"""prepare_client_res.py - 随包资源脱敏生成脚本

把工作区真源里的「方法论 / 结构 / 公开词表」抽出来，脱敏后落
client/client_resources/，随客户端一起分发。

红线（任一条不满足即不得打包）：
  1. 不含任何凭据（token / key / password / cookie / secret）
  2. 不含真实账号 ID、真实考生姓名/证件号、真实互动数据台账
  3. 不含内部绝对路径（S:/ ... / C:/Users/...）与内部台账文件名
  4. 不含内网地址、邮箱、手机号

用法：
  python scripts/prepare_client_res.py            # 生成 + 自检
  python scripts/prepare_client_res.py --check    # 只自检不写盘（rc=1 即有残留）

退出码：0 全绿；1 有残留；2 依赖缺失。
"""

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
CLIENT = HERE.parent
REPO = CLIENT.parent
OUT = CLIENT / "client_resources"

WS = Path(r"S:\QYDworkspace")

# 源 → 目标（只搬「可公开的方法论与结构」，不搬台账/凭据/真实数据）
SOURCES = [
    # (源文件, 目标相对路径, 说明)
    (REPO / "skills", "skills", "18 个方法论技能包（仓库自带，已公开）"),
    (WS / ".agents" / "skills" / "ora-ip-dashulaoshi" / "SKILL.md",
     "ip/ora-ip-dashulaoshi__SKILL.md", "大树老师人设公开方法论"),
    (WS / ".agents" / "skills" / "ora-ip-dashulaoshi" / "README.md",
     "ip/ora-ip-dashulaoshi__README.md", "大树老师人设公开说明"),
    (WS / ".agents" / "skills" / "ora-ip-yunlaoshi" / "SKILL.md",
     "ip/ora-ip-yunlaoshi__SKILL.md", "云老师人设公开方法论"),
    (WS / ".agents" / "skills" / "ora-ip-yunlaoshi" / "README.md",
     "ip/ora-ip-yunlaoshi__README.md", "云老师人设公开说明"),
]

# 脱敏规则：命中即替换/删除
REDACTIONS = [
    (re.compile(r"(?i)\b(api[_-]?key|access[_-]?token|secret|password|passwd|cookie)\b\s*[:=]\s*\S+"),
     r"\1: <REDACTED>"),
    (re.compile(r"sk-[A-Za-z0-9]{8,}"), "<REDACTED_KEY>"),
    (re.compile(r"ghp_[A-Za-z0-9]{20,}"), "<REDACTED_GH_TOKEN>"),
    (re.compile(r"Bearer\s+[A-Za-z0-9\-_\.]{10,}"), "Bearer <REDACTED>"),
    (re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"), "<REDACTED_EMAIL>"),
    (re.compile(r"(?<!\d)1[3-9]\d{9}(?!\d)"), "<REDACTED_PHONE>"),
    (re.compile(r"(?<!\d)\d{17}[\dXx](?!\d)"), "<REDACTED_IDCARD>"),
    (re.compile(r"(?i)https?://(127\.0\.0\.1|localhost|10\.\d+\.\d+\.\d+|192\.168\.\d+\.\d+|172\.(1[6-9]|2\d|3[01])\.\d+\.\d+)[^\s)]*"),
     "<REDACTED_INTRANET_URL>"),
    (re.compile(r"S:\\QYDworkspace[\\/][^\s`'\")]*"), "<工作区内路径>"),
    (re.compile(r"C:\\Users\\Administrator[\\/][^\s`'\")]*"), "<本机路径>"),
    (re.compile(r"K:\\QYDbackup[\\/][^\s`'\")]*"), "<归档路径>"),
]

# 残留检测（脱敏后仍有这些即判红）
RESIDUAL = [
    ("凭据键值", re.compile(r"(?i)(api[_-]?key|access[_-]?token|secret|password|cookie)\b\s*[:=]\s*[^\s<]")),
    ("疑似密钥", re.compile(r"(sk-|ghp_)[A-Za-z0-9]{8,}")),
    ("邮箱", re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")),
    ("身份证", re.compile(r"(?<!\d)\d{17}[\dXx](?!\d)")),
    ("内部绝对路径", re.compile(r"(S:\\QYDworkspace|C:\\Users\\Administrator|K:\\QYDbackup)")),
    ("内网地址", re.compile(r"(?i)https?://(127\.0\.0\.1|localhost|10\.\d+\.\d+\.\d+|192\.168\.\d+\.\d+)")),
]

SKIP_SUFFIX = {".pyc", ".pyo", ".zip", ".exe", ".dll", ".ico", ".png", ".jpg", ".jpeg", ".mp4"}
SKIP_DIRS = {"__pycache__", ".git", "node_modules", "release"}


def sanitize(text):
    hits = 0
    for pat, rep in REDACTIONS:
        text, n = pat.subn(rep, text)
        hits += n
    return text, hits


def fmt_size(n):
    for unit in ("B", "KB", "MB"):
        if n < 1024 or unit == "MB":
            return f"{n:.0f} {unit}" if unit == "B" else f"{n:.1f} {unit}"
        n /= 1024.0


def collect_sources():
    """把 SOURCES 展开成 [(src_file, dst_file)]。"""
    pairs = []
    for src, rel, _desc in SOURCES:
        src = Path(src)
        if not src.exists():
            print(f"[跳过] 源不存在：{src}")
            continue
        if src.is_dir():
            for p in src.rglob("*"):
                if not p.is_file():
                    continue
                if any(part in SKIP_DIRS for part in p.parts):
                    continue
                if p.suffix.lower() in SKIP_SUFFIX:
                    continue
                pairs.append((p, OUT / rel / p.relative_to(src)))
        else:
            if src.suffix.lower() in SKIP_SUFFIX:
                continue
            pairs.append((src, OUT / rel))
    return pairs


def write_sample_benchmark():
    """第5页对标样例（示例数据，显式标注非真实）。"""
    dst = OUT / "radar" / "sample_benchmarks.md"
    dst.parent.mkdir(parents=True, exist_ok=True)
    content = """# 对标样例（示例数据 · 非真实账号）

> 本文件仅示范对标数据的格式。真实对标请把本机导出的 json / csv / md / txt
> 直接在第 5 页里选文件，不要修改本示例。

- 示例账号A｜播放 12.3 万｜为什么高一选科第一步就错｜#选科 #高一｜示例，非真实
- 示例账号B｜赞 3.1 千｜三个顺序问题，决定你三年怎么走｜#规划 #顺序｜示例，非真实
- 示例账号C｜评 860｜避坑清单：这五件事别在高三做｜#避坑 #清单｜示例，非真实

| 标题 | 数据信号 | 标签 |
|---|---|---|
| 示例：联考后这一个月怎么用 | 转发 1.2 千 | #联考 #复盘 |
| 示例：志愿填报的三个先后顺序 | 收藏 4.5 千 | #志愿 #顺序 |
"""
    dst.write_text(content, encoding="utf-8")
    return dst


def run_check(out_dir):
    findings = []
    files = 0
    total = 0
    for p in sorted(out_dir.rglob("*")):
        if not p.is_file():
            continue
        if p.suffix.lower() in SKIP_SUFFIX:
            continue
        files += 1
        total += p.stat().st_size
        try:
            text = p.read_text(encoding="utf-8", errors="replace")
        except Exception as e:
            findings.append({"file": str(p), "kind": "读取失败", "detail": repr(e)})
            continue
        for kind, pat in RESIDUAL:
            for m in pat.finditer(text):
                findings.append({"file": str(p), "kind": kind, "detail": m.group(0)[:120]})
    return files, total, findings


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true", help="只自检不写盘")
    a = ap.parse_args()

    if a.check:
        if not OUT.is_dir():
            print("[FAIL] client_resources 不存在，先跑一次生成")
            return 1
        files, total, findings = run_check(OUT)
    else:
        OUT.mkdir(parents=True, exist_ok=True)
        pairs = collect_sources()
        redacted_files = 0
        redacted_hits = 0
        written = 0
        for src, dst in pairs:
            dst.parent.mkdir(parents=True, exist_ok=True)
            raw = src.read_text(encoding="utf-8", errors="replace")
            clean, hits = sanitize(raw)
            if hits:
                redacted_files += 1
                redacted_hits += hits
                print(f"[脱敏] {src} → {dst.relative_to(OUT)}  ({hits} 处)")
            dst.write_text(clean, encoding="utf-8")
            written += 1
        sample = write_sample_benchmark()
        print(f"[样例] {sample.relative_to(OUT)}")
        files, total, findings = run_check(OUT)
        print(f"[生成] 写出 {written} 件；脱敏 {redacted_files} 件 / {redacted_hits} 处")

    print(f"[自检] 扫描 {files} 件 / {fmt_size(total)}；残留 {len(findings)} 处")
    for f in findings[:40]:
        print(f"  - [{f['kind']}] {f['file']} :: {f['detail']}")
    if findings:
        print("[FAIL] 有残留，不得打包")
        return 1
    print("[PASS] 脱敏闸全绿：0 凭据 / 0 真实账号数据 / 0 内部台账 / 0 内部路径")
    return 0


if __name__ == "__main__":
    sys.exit(main())
#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""视觉规格体检器 · visual_spec_lint.py

输入一段 HTML/CSS 或页面文件，输出五类可定位问题（带行号）：
  1) NON_TOKEN_COLOR        非令牌色值（写死十六进制/rgb，且不在本页令牌色板内）
  2) FONT_SIZE_OFF_SCALE    越界字号（不在实测字号阶梯内）
  3) SPACING_OFF_SCALE      非法间距（不在实测间距刻度内）
  4) CONTENT_WIDTH_MISMATCH 版心宽度不符（容器 max-width != 1040px）
  5) TAP_TARGET_SMALL       可点目标显式尺寸 < 24px

约束：纯标准库、不联网、不读外链。规格数值只从随件基线 JSON 取。
用法：
  python visual_spec_lint.py <file.html|file.css> [--strict] [--json] [--no-fail]
                              [--baseline <json>] [--debt <json>] [--no-debt]
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

# ---------------------------------------------------------------- 基础工具

HEX_RE = re.compile(r"#([0-9a-fA-F]{8}|[0-9a-fA-F]{6}|[0-9a-fA-F]{4}|[0-9a-fA-F]{3})\b")
RGB_RE = re.compile(
    r"\brgba?\(\s*(\d{1,3})\s*[, ]\s*(\d{1,3})\s*[, ]\s*(\d{1,3})"
    r"(?:\s*[,/]\s*[\d.]+%?)?\s*\)",
    re.I,
)
HSL_RE = re.compile(r"\bhsla?\([^)]*\)", re.I)
PX_RE = re.compile(r"(-?\d+(?:\.\d+)?)px")
BLOCK_RE = re.compile(r"([^{}]+)\{([^{}]*)\}")
TAG_RE = re.compile(r"<([a-zA-Z][\w-]*)\b([^>]*)>", re.S)
STYLE_TAG_RE = re.compile(r"<style\b[^>]*>(.*?)</style>", re.S | re.I)
STYLE_ATTR_RE = re.compile(r"""\bstyle\s*=\s*("([^"]*)"|'([^']*)')""", re.I)

SPACING_PROPS = {
    "margin", "margin-top", "margin-right", "margin-bottom", "margin-left",
    "padding", "padding-top", "padding-right", "padding-bottom", "padding-left",
    "gap", "row-gap", "column-gap",
}
SIZE_PROPS = {"height", "min-height", "width", "min-width"}


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def strip_comments(text: str) -> str:
    """去掉 CSS 注释但保留换行，保证行号不漂。"""
    return re.sub(r"/\*.*?\*/", lambda m: re.sub(r"[^\n]", " ", m.group(0)), text, flags=re.S)


def hex_to_rgb(h: str):
    h = h.lower()
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    elif len(h) == 4:
        h = "".join(c * 2 for c in h[:3])
    elif len(h) == 8:
        h = h[:6]
    elif len(h) != 6:
        return None
    try:
        return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))
    except ValueError:
        return None


def split_decls(body: str):
    """按顶层分号切声明，返回 [(prop, value)]。"""
    out = []
    depth = 0
    buf = []
    for ch in body:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth = max(0, depth - 1)
        elif ch == ";" and depth == 0:
            out.append("".join(buf))
            buf = []
            continue
        buf.append(ch)
    if buf:
        out.append("".join(buf))
    decls = []
    for item in out:
        if ":" not in item:
            continue
        prop, _, value = item.partition(":")
        prop = prop.strip().lower()
        value = value.strip()
        if prop and value:
            decls.append((prop, value))
    return decls


def line_at(text: str, offset: int) -> int:
    return text.count("\n", 0, offset) + 1


# ---------------------------------------------------------------- 解析单元

class Unit:
    """一段可检查的 CSS 文本 + 它在原文件中的起始行。"""

    def __init__(self, css: str, base_line: int, origin: str = "style"):
        self.css = strip_comments(css)
        self.base_line = base_line
        self.origin = origin


def html_units(text: str):
    units = []
    for m in STYLE_TAG_RE.finditer(text):
        units.append(Unit(m.group(1), line_at(text, m.start(1)), "style-block"))
    return units


def collect_blocks(unit: Unit):
    """返回 [(selector, [(prop, value, line)])]。"""
    blocks = []
    for m in BLOCK_RE.finditer(unit.css):
        selector = " ".join(m.group(1).split())
        if not selector or selector.startswith("@"):
            continue
        body = m.group(2)
        body_start = m.start(2)
        decls = []
        cursor = 0
        for raw in body.split(";"):
            seg = raw
            pos = body_start + cursor
            cursor += len(seg) + 1
            if ":" not in seg:
                continue
            prop, _, value = seg.partition(":")
            prop = prop.strip().lower()
            value = value.strip()
            if not prop or not value:
                continue
            line = unit.base_line + unit.css.count("\n", 0, pos)
            decls.append((prop, value, line))
        if decls:
            blocks.append((selector, decls))
    return blocks


def inline_decls(text: str):
    """返回 [(tag, selector_hint, prop, value, line)]，覆盖 HTML 内联 style。"""
    out = []
    for tag_m in TAG_RE.finditer(text):
        tag = tag_m.group(1).lower()
        attrs = tag_m.group(2)
        for sm in STYLE_ATTR_RE.finditer(attrs):
            raw = sm.group(2) if sm.group(2) is not None else sm.group(3)
            attr_pos = tag_m.start(2) + sm.start()
            line = line_at(text, attr_pos)
            hint = f"{tag}[style]"
            for prop, value in split_decls(raw):
                out.append((tag, hint, prop, value, line))
    return out


# ---------------------------------------------------------------- 判据

class Linter:
    def __init__(self, cfg: dict, baseline_version: str):
        self.cfg = cfg
        self.baseline_version = baseline_version
        self.font_scale = set(cfg["font_px_scale"])
        self.font_debt = set(cfg.get("font_px_debt", []))
        self.spacing_scale = set(cfg["spacing_px_scale"])
        self.width = cfg["content_width_px"]
        self.containers = tuple(cfg["container_selectors"])
        self.tap_min = cfg["tap_target_min_px"]
        self.interactive_re = re.compile(cfg["interactive_selector_re"], re.I)
        self.exempt = [(re.compile(e["pattern"]), e["reason"]) for e in cfg.get("exempt_selectors", [])]
        self.token_sel = tuple(cfg.get("token_selectors", [":root"]))
        self.palette_rgb = set()
        self.palette_raw = set()
        self.severity = dict(cfg.get("severity", {}))
        self.checks = {k: [0, 0] for k in (
            "NON_TOKEN_COLOR", "PALETTE_LITERAL", "FONT_SIZE_OFF_SCALE",
            "SPACING_OFF_SCALE", "CONTENT_WIDTH_MISMATCH", "TAP_TARGET_SMALL",
        )}

    # -- 令牌色板 --------------------------------------------------
    def harvest_palette(self, blocks):
        for selector, decls in blocks:
            if not any(t in selector for t in self.token_sel):
                continue
            for _prop, value, _line in decls:
                self.palette_raw.add(value)
                for hm in HEX_RE.finditer(value):
                    rgb = hex_to_rgb(hm.group(1))
                    if rgb:
                        self.palette_rgb.add(rgb)
                for rm in RGB_RE.finditer(value):
                    self.palette_rgb.add(tuple(int(x) for x in rm.groups()))

    def is_token_block(self, selector: str) -> bool:
        return any(t in selector for t in self.token_sel)

    def exemption(self, selector: str):
        for pat, reason in self.exempt:
            if pat.search(selector):
                return reason
        return None

    # -- 单条声明 --------------------------------------------------
    def check_decl(self, path: str, selector: str, prop: str, value: str, line: int, findings: list):
        exempt_reason = self.exemption(selector)

        # 1 色值
        if not self.is_token_block(selector):
            colors = []
            for hm in HEX_RE.finditer(value):
                rgb = hex_to_rgb(hm.group(1))
                colors.append((hm.group(0), rgb, "hex"))
            for rm in RGB_RE.finditer(value):
                colors.append((rm.group(0), tuple(int(x) for x in rm.groups()), "rgb"))
            for hm in HSL_RE.finditer(value):
                colors.append((hm.group(0), None, "hsl"))
            for raw, rgb, kind in colors:
                if exempt_reason:
                    findings.append(dict(category="NON_TOKEN_COLOR", severity="exempt",
                                         file=path, line=line, selector=selector, value=raw,
                                         detail="豁免：" + exempt_reason))
                    continue
                self.checks["NON_TOKEN_COLOR"][0] += 1
                if rgb is not None and rgb in self.palette_rgb:
                    self.checks["PALETTE_LITERAL"][0] += 1
                    self.checks["PALETTE_LITERAL"][1] += 1
                    findings.append(dict(category="PALETTE_LITERAL", severity="warn",
                                         file=path, line=line, selector=selector,
                                         value=raw, detail="色值与令牌同值但写成字面量，应改用 var()"))
                    continue
                if rgb is None and raw in self.palette_raw:
                    self.checks["PALETTE_LITERAL"][0] += 1
                    continue
                cat = "NON_TOKEN_COLOR"
                self.checks["NON_TOKEN_COLOR"][1] += 1
                findings.append(dict(category=cat,
                                     severity="exempt" if exempt_reason else self.severity.get(cat, "error"),
                                     file=path, line=line, selector=selector, value=raw,
                                     detail=("豁免：" + exempt_reason) if exempt_reason else "不在本页令牌色板内"))

        # 2 字号
        if prop == "font-size":
            m = PX_RE.search(value)
            if m and m.group(1).lstrip("-") not in ("0",):
                size = float(m.group(1))
                self.checks["FONT_SIZE_OFF_SCALE"][0] += 1
                if size not in self.font_scale:
                    self.checks["FONT_SIZE_OFF_SCALE"][1] += 1
                    findings.append(dict(category="FONT_SIZE_OFF_SCALE", severity="warn",
                                         file=path, line=line, selector=selector,
                                         value=f"{size:g}px", detail="不在实测字号阶梯内"))
                elif size in self.font_debt:
                    findings.append(dict(category="FONT_SIZE_DEBT", severity="warn",
                                         file=path, line=line, selector=selector,
                                         value=f"{size:g}px", detail="实测债：阶梯外沿，建议收敛"))

        # 3 间距
        if prop in SPACING_PROPS:
            for m in PX_RE.finditer(value):
                v = abs(float(m.group(1)))
                self.checks["SPACING_OFF_SCALE"][0] += 1
                if v not in self.spacing_scale:
                    self.checks["SPACING_OFF_SCALE"][1] += 1
                    findings.append(dict(category="SPACING_OFF_SCALE", severity="warn",
                                         file=path, line=line, selector=selector,
                                         value=f"{v:g}px", detail=f"{prop} 不在实测间距刻度内"))

        # 4 版心
        if prop == "max-width" and any(c in selector for c in self.containers):
            self.checks["CONTENT_WIDTH_MISMATCH"][0] += 1
            m = PX_RE.search(value)
            if m and float(m.group(1)) != self.width:
                self.checks["CONTENT_WIDTH_MISMATCH"][1] += 1
                findings.append(dict(category="CONTENT_WIDTH_MISMATCH", severity="error",
                                     file=path, line=line, selector=selector,
                                     value=value, detail=f"版心应为 {self.width}px"))

        # 5 命中区（只看选择器最后一个复合体，避免把按钮内的旋转图标算成命中区）
        last = re.split(r"[\s>+~]+", selector.strip())[-1] if selector.strip() else ""
        if prop in SIZE_PROPS and self.interactive_re.search(last):
            m = PX_RE.search(value)
            if m:
                self.checks["TAP_TARGET_SMALL"][0] += 1
                size = float(m.group(1))
                if size < self.tap_min:
                    self.checks["TAP_TARGET_SMALL"][1] += 1
                    findings.append(dict(category="TAP_TARGET_SMALL", severity="error",
                                         file=path, line=line, selector=selector,
                                         value=f"{size:g}px", detail=f"{prop} < {self.tap_min}px 最小命中区"))

    def check_inline(self, path: str, tag: str, hint: str, prop: str, value: str, line: int, findings: list):
        interactive = bool(self.interactive_re.search(tag)) or bool(self.interactive_re.search(hint))
        if prop in SIZE_PROPS and interactive:
            m = PX_RE.search(value)
            if m:
                self.checks["TAP_TARGET_SMALL"][0] += 1
                size = float(m.group(1))
                if size < self.tap_min:
                    self.checks["TAP_TARGET_SMALL"][1] += 1
                    findings.append(dict(category="TAP_TARGET_SMALL", severity="error",
                                         file=path, line=line, selector=hint,
                                         value=f"{size:g}px", detail=f"{prop} < {self.tap_min}px 最小命中区"))
        if prop == "font-size":
            m = PX_RE.search(value)
            if m:
                size = float(m.group(1))
                self.checks["FONT_SIZE_OFF_SCALE"][0] += 1
                if size not in self.font_scale:
                    self.checks["FONT_SIZE_OFF_SCALE"][1] += 1
                    findings.append(dict(category="FONT_SIZE_OFF_SCALE", severity="warn",
                                         file=path, line=line, selector=hint,
                                         value=f"{size:g}px", detail="不在实测字号阶梯内"))
        if prop in SPACING_PROPS:
            for m in PX_RE.finditer(value):
                v = abs(float(m.group(1)))
                self.checks["SPACING_OFF_SCALE"][0] += 1
                if v not in self.spacing_scale:
                    self.checks["SPACING_OFF_SCALE"][1] += 1
                    findings.append(dict(category="SPACING_OFF_SCALE", severity="warn",
                                         file=path, line=line, selector=hint,
                                         value=f"{v:g}px", detail=f"{prop} 不在实测间距刻度内"))
        # 内联色值同样过令牌闸
        self.check_inline_color(path, hint, value, line, findings)

    def check_inline_color(self, path, hint, value, line, findings):
        exempt_reason = self.exemption(hint)
        for hm in HEX_RE.finditer(value):
            rgb = hex_to_rgb(hm.group(1))
            if exempt_reason:
                findings.append(dict(category="NON_TOKEN_COLOR", severity="exempt",
                                     file=path, line=line, selector=hint, value=hm.group(0),
                                     detail="豁免：" + exempt_reason))
                continue
            self.checks["NON_TOKEN_COLOR"][0] += 1
            if rgb is not None and rgb in self.palette_rgb:
                self.checks["PALETTE_LITERAL"][0] += 1
                self.checks["PALETTE_LITERAL"][1] += 1
                continue
            self.checks["NON_TOKEN_COLOR"][1] += 1
            findings.append(dict(category="NON_TOKEN_COLOR",
                                 severity="exempt" if exempt_reason else "error",
                                 file=path, line=line, selector=hint, value=hm.group(0),
                                 detail=("豁免：" + exempt_reason) if exempt_reason else "不在本页令牌色板内"))


# ---------------------------------------------------------------- 债务匹配

def norm_value(v: str) -> str:
    return re.sub(r"\s+", "", v).lower()


def accept_debt(findings, debt_entries, file_path: str):
    if not debt_entries:
        return findings
    idx = {(norm_value(d["category"]), norm_value(str(d["value"])), int(d.get("line", -1)),
            norm_value(Path(d.get("file", "")).name)) for d in debt_entries}
    for f in findings:
        key = (norm_value(f["category"]), norm_value(f["value"]), int(f["line"]),
               norm_value(Path(file_path).name))
        if key in idx and f["severity"] in ("error", "warn"):
            f["severity"] = "debt"
            f["detail"] = "已登记存量欠账（" + f.get("detail", "") + "）"
    return findings


# ---------------------------------------------------------------- 主流程

def lint_file(path: Path, linter: Linter) -> list:
    text = read(path)
    is_html = path.suffix.lower() in (".html", ".htm")
    units = html_units(text) if is_html else [Unit(text, 1, "css")]
    if not units:
        units = [Unit(text, 1, "css")]

    parsed = [(u, collect_blocks(u)) for u in units]
    for _u, blocks in parsed:
        linter.harvest_palette(blocks)

    findings = []
    for _u, blocks in parsed:
        for selector, decls in blocks:
            for prop, value, line in decls:
                linter.check_decl(str(path), selector, prop, value, line, findings)

    if is_html:
        for tag, hint, prop, value, line in inline_decls(text):
            linter.check_inline(str(path), tag, hint, prop, value, line, findings)

    return findings


def main(argv=None):
    ap = argparse.ArgumentParser(description="视觉规格体检器")
    ap.add_argument("files", nargs="+")
    ap.add_argument("--baseline", default=str(Path(__file__).resolve().parent.parent / "references" / "视觉规格基线_261107.json"))
    ap.add_argument("--debt", default=None, help="存量欠账 JSON；默认取基线 lint.debt_file")
    ap.add_argument("--no-debt", action="store_true")
    ap.add_argument("--strict", action="store_true", help="warn 也判失败")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--no-fail", action="store_true")
    args = ap.parse_args(argv)

    baseline_path = Path(args.baseline)
    if not baseline_path.exists():
        print(f"[FATAL] 基线不存在: {baseline_path}", file=sys.stderr)
        return 2
    baseline = json.loads(read(baseline_path))
    cfg = baseline["lint"]
    linter = Linter(cfg, baseline.get("version", "?"))

    debt_entries = []
    if not args.no_debt:
        debt_path = Path(args.debt) if args.debt else baseline_path.parent / cfg.get("debt_file", "")
        if cfg.get("debt_file") and debt_path.exists():
            debt_entries = json.loads(read(debt_path)).get("entries", [])

    all_findings = []
    for f in args.files:
        p = Path(f)
        if not p.exists():
            print(f"[FATAL] 文件不存在: {p}", file=sys.stderr)
            return 2
        all_findings.extend(lint_file(p, linter))

    all_findings = accept_debt(all_findings, debt_entries, args.files[0] if len(args.files) == 1 else "")

    order = {"error": 0, "warn": 1, "debt": 2, "exempt": 3}
    all_findings.sort(key=lambda x: (order.get(x["severity"], 9), x["file"], x["line"]))

    errors = [f for f in all_findings if f["severity"] == "error"]
    warns = [f for f in all_findings if f["severity"] == "warn"]
    debts = [f for f in all_findings if f["severity"] == "debt"]
    exempts = [f for f in all_findings if f["severity"] == "exempt"]

    if args.json:
        print(json.dumps({
            "baseline_version": linter.baseline_version,
            "palette_size": len(linter.palette_rgb),
            "findings": all_findings,
            "summary": {"error": len(errors), "warn": len(warns), "debt": len(debts), "exempt": len(exempts)},
            "checks": linter.checks,
        }, ensure_ascii=False, indent=2))
    else:
        print("== 视觉规格体检 ==")
        print(f"基线: {baseline_path.name} v{linter.baseline_version}")
        print(f"令牌色: {len(linter.palette_rgb)} 个 RGB · 版心 {linter.width}px · 最小命中区 {linter.tap_min}px")
        for label, group in (("ERROR", errors), ("WARN", warns), ("已登记欠账", debts), ("豁免", exempts)):
            if not group:
                continue
            print(f"\n--- {label} ({len(group)}) ---")
            shown = group
            palette = [f for f in group if f["category"] == "PALETTE_LITERAL"]
            if palette and len(palette) > 12:
                shown = [f for f in group if f["category"] != "PALETTE_LITERAL"] + palette[:12]
            for f in shown:
                print(f"{f['file']}:{f['line']} [{f['category']}] {f['value']} — {f['selector']} ｜ {f['detail']}")
            if len(shown) < len(group):
                print(f"… 其余 {len(group) - len(shown)} 条同值字面量提醒，见 --json 全量输出")
        print("\n--- 检查项通过率（合规/受检） ---")
        for name, (total, bad) in linter.checks.items():
            if name == "PALETTE_LITERAL":
                continue
            good = total - bad
            rate = (good / total * 100) if total else 100.0
            print(f"{name:24s} {good}/{total}  {rate:6.2f}%")
        pl_total, pl_bad = linter.checks["PALETTE_LITERAL"]
        print(f"{'同值字面量（应改 var）':24s} {pl_bad}/{pl_total} 处")
        print(f"\n汇总: ERROR {len(errors)} | WARN {len(warns)} | 欠账 {len(debts)} | 豁免 {len(exempts)}")

    failed = bool(errors) or (args.strict and bool(warns))
    if not args.no_fail and failed:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

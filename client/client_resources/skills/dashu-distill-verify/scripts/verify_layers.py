#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""蒸馏五层验收机（dashu-distill-verify 的可执行件，260925 立）。

把 SKILL.md 里『五层验证体系』从一段 PowerShell 示例变成可重复跑的机器闸：

  L1 文件存在性  存在／>0 字节／实质内容占比 >50%（不是只剩标题）
  L2 内容可搜    关键词命中数／是否写进执行流程（不是只塞末尾参考段）
  条线层 命名规范    前缀＝所属家族（miu-/ora-/dsa-/sup-）、段名形状合法、非禁用写法
  执行件 junction    平台侧入口是重解析点、目标真源 SKILL.md 存在（实体副本即不通过）
  L5 版本更新    hub 版本号存在、被验技能挂进 执行件 列表、有 changelog 记录

用法：
  python verify_layers.py --skill <技能名> --keywords "词1,词2,词3"
      [--file <目标文件>]            默认＝该技能目录\\SKILL.md
      [--hub <hub 技能名>]           默认＝注册表 parent；用于 L5
      [--user-skills <平台入口路径>] 给了才跑 执行件
      [--layers 1,2,3,4,5]           选择要跑的层（默认全跑）
      [--json <文件>] [--quiet]
退出码：0＝所选层全部通过；1＝有不通过项（先修）；2＝参数/路径问题。
"""
import argparse, json, os, re, subprocess, sys, time
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)

W = r"."
R = os.path.join(W, "skills")
REG = os.path.join(W, "skill-registry.json")
FAM_PREFIX = ("miu-", "ora-", "dsa-", "sup-")
FORBIDDEN_NAME = re.compile(r"[A-Z]|__|\s|[\u4e00-\u9fff]")  # 技能目录名：小写连字符，无大写/双下划线/空格/中文
SECTION_BREAK = re.compile(r"^#{1,6}\s", re.M)
REFERENCE_TAIL = re.compile(r"^#{1,6}\s*(参考|附录|引用|references?|changelog|沿革|接入的资产)", re.M | re.I)


def registry():
    d = json.load(open(REG, encoding="utf-8-sig"))
    return d.get("skills", d)


def reparse(path):
    """返回 (is_link, target)。先看 os.path.islink（junction 在 py3.8+ 可见），再用 fsutil 兜底。"""
    if os.path.islink(path):
        return True, os.path.realpath(path)
    try:
        r = subprocess.run(["cmd", "/c", "fsutil", "reparse", "query", path],
                           capture_output=True, timeout=15, creationflags=NO_WINDOW)
        if r.returncode != 0:
            return False, ""
        out = r.stdout.decode("gbk", "replace")
        m = re.search(r"替代名称:\s*(.+)", out) or re.search(r"Substitute Name:\s*(.+)", out)
        tgt = m.group(1).strip().strip("\x00") if m else ""
        return True, tgt.replace("\\??\\", "")
    except Exception:
        return False, ""


def l1_file(path):
    res = {"layer": 1}
    if not os.path.isfile(path):
        res.update(pass_=False, reason="文件不存在")
        return res
    raw = open(path, "rb").read()
    text = raw.decode("utf-8", "replace")
    total = len(text.strip())
    headings = sum(len(l.strip()) for l in text.splitlines() if l.strip().startswith("#"))
    body = max(total - headings, 0)
    ratio = body / total if total else 0
    ok = len(raw) > 0 and ratio > 0.5
    res.update(pass_=ok, bytes=len(raw), substance_ratio=round(ratio, 2),
               reason="" if ok else f"实质内容占比 {ratio:.0%} ≤ 50%（疑似只剩标题/空壳）")
    return res


def l2_content(path, keywords):
    res = {"layer": 2, "asked": keywords}
    if not os.path.isfile(path):
        res.update(pass_=False, reason="目标文件不存在")
        return res
    text = open(path, encoding="utf-8", errors="replace").read()
    tail = REFERENCE_TAIL.search(text)
    exec_part = text[:tail.start()] if tail else text
    hits = [k for k in keywords if k and k in exec_part]
    in_tail_only = [k for k in keywords if k and k not in exec_part and k in text]
    ok = len(hits) >= min(3, len([k for k in keywords if k]))
    reason = ""
    if in_tail_only:
        reason = f"只出现在末尾参考章节、未进执行流程: {in_tail_only}"
    elif len(hits) < min(3, len([k for k in keywords if k])):
        reason = f"关键词命中 {len(hits)}/{len(keywords)}: {hits}"
    res.update(pass_=ok, hits=hits, tail_only=in_tail_only, reason=reason)
    return res


def l3_naming(skill):
    res = {"layer": 3}
    fam = next((p for p in FAM_PREFIX if skill.startswith(p)), None)
    ok_seg = re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", skill) is not None
    ok = bool(fam) and ok_seg and not FORBIDDEN_NAME.search(skill)
    reason = "" if ok else (f"前缀不属于 {FAM_PREFIX}" if not fam else "名字含大写/中文/空格/双下划线，不符合连字符命名法")
    res.update(pass_=ok, family=fam, reason=reason)
    return res


def l4_junction(user_skills_path):
    res = {"layer": 4, "entry": user_skills_path}
    if not os.path.exists(user_skills_path):
        res.update(pass_=False, reason="平台入口不存在")
        return res
    is_link, target = reparse(user_skills_path)
    if not is_link:
        res.update(pass_=False, reason="平台侧是实体目录（必须改为指向真源的 junction）")
        return res
    skill_md = os.path.join(target, "SKILL.md")
    ok = os.path.isfile(skill_md)
    res.update(pass_=ok, target=target,
               reason="" if ok else f"junction 目标真源缺 SKILL.md: {target}")
    return res


def l5_version(sk, skill, hub):
    res = {"layer": 5, "hub": hub}
    hub_dir = os.path.join(R, hub)
    hub_skill = os.path.join(hub_dir, "SKILL.md")
    if not os.path.isfile(hub_skill):
        res.update(pass_=False, reason=f"hub 文件不存在: {hub_skill}")
        return res
    text = open(hub_skill, encoding="utf-8", errors="replace").read()
    m = re.search(r"^version:\s*(\S+)", text, re.M)
    listed = skill in text
    changelog = re.search(r"(?im)changelog|更新记录|版本记录", text) is not None
    ok = bool(m) and listed and bool(changelog)
    reason = []
    if not m: reason.append("hub 缺 version")
    if not listed: reason.append(f"执行件 列表里找不到 {skill}")
    if not changelog: reason.append("缺 changelog/更新记录")
    res.update(pass_=ok, version=m.group(1) if m else "", listed=listed,
               changelog=bool(changelog), reason="；".join(reason))
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--skill", required=True)
    ap.add_argument("--keywords", default="")
    ap.add_argument("--file", default="")
    ap.add_argument("--hub", default="")
    ap.add_argument("--user-skills", default="")
    ap.add_argument("--layers", default="1,2,3,4,5")
    ap.add_argument("--json", default="")
    ap.add_argument("--quiet", action="store_true")
    a = ap.parse_args()
    sk = registry()
    row = sk.get(a.skill)
    if not isinstance(row, dict):
        print(f"注册表里找不到技能：{a.skill}", file=sys.stderr)
        return 2
    target = a.file or os.path.join(R, a.skill, "SKILL.md")
    hub = a.hub or str(row.get("parent") or "")
    keywords = [k.strip() for k in re.split(r"[,，|]", a.keywords) if k.strip()]
    wanted = {int(x) for x in a.layers.split(",") if x.strip().isdigit()}
    layers = []
    if 1 in wanted: layers.append(l1_file(target))
    if 2 in wanted:
        if not keywords:
            layers.append({"layer": 2, "pass_": False, "reason": "L2 必须用 --keywords 给≥3 个关键概念，否则不可验证"})
        else:
            layers.append(l2_content(target, keywords))
    if 3 in wanted: layers.append(l3_naming(a.skill))
    if 4 in wanted:
        if not a.user_skills:
            layers.append({"layer": 4, "pass_": False, "reason": "执行件 必须用 --user-skills 指平台入口，否则无法核对 junction"})
        else:
            layers.append(l4_junction(a.user_skills))
    if 5 in wanted:
        if not hub:
            layers.append({"layer": 5, "pass_": False, "reason": "注册表无 parent 且未给 --hub，无法核对版本"})
        else:
            layers.append(l5_version(sk, a.skill, hub))
    failed = [l for l in layers if not l.get("pass_")]
    if not a.quiet:
        for l in layers:
            mark = "✅" if l.get("pass_") else "❌"
            head = f"L{l['layer']} {mark}"
            extra = " ".join(f"{k}={v}" for k, v in l.items()
                             if k not in ("layer", "pass_", "reason", "asked", "entry") and v not in ("", [], False))
            print(f"{head}  {extra}")
            if l.get("reason"):
                print(f"     {l['reason']}")
        print(f"[verify_layers] 跑 {len(layers)} 层，失败 {len(failed)} 层")
    if a.json:
        json.dump({"skill": a.skill, "at": time.strftime("%F %T"), "layers": layers},
                  open(a.json, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())

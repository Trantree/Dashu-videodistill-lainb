# -*- coding: utf-8 -*-
"""IPC 链冒烟：完全复刻 client/main.js 里各 handler 拼的 argv，
直接对 backend/*.py 跑一遍，校验 __JSON__ 输出与关键字段。

不依赖 Electron GUI（本机 Electron 进程起不来，走这条等价的进程级验证）。
"""
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]          # client/
BACK = ROOT / "backend"
RES = ROOT / "client_resources"
ENV = {**os.environ, "PYTHONIOENCODING": "utf-8", "DASHU_RES": str(RES)}


def call(script, args):
    p = subprocess.run([sys.executable, str(BACK / script), *args],
                       capture_output=True, text=True, encoding="utf-8",
                       errors="replace", env=ENV)
    raw = p.stdout
    idx = raw.find("__JSON__")
    if idx < 0:
        return None, p
    return json.loads(raw[idx + 8:].strip()), p


def check(name, cond, detail=""):
    print(("  OK   " if cond else "  FAIL ") + name + (" :: " + detail if detail else ""))
    return 0 if cond else 1


def main():
    fails = 0
    print("[1] env:check")
    r, _ = call("bridge.py", ["check_env"])
    fails += check("python_ok", bool(r and r.get("python_ok")))
    fails += check("ffmpeg_ok", bool(r and r.get("ffmpeg_ok")))
    fails += check("pillow_ok", bool(r and r.get("pillow_ok")))
    fails += check("scripts_ok", bool(r and r.get("scripts_ok")))

    print("[2] ip:list / ip:read")
    r, _ = call("ip_profiles.py", ["list"])
    fails += check("ip list count>=1", bool(r and r.get("items")))
    first = (r or {}).get("items", [{}])[0].get("file", "")
    r2, _ = call("ip_profiles.py", ["read", first])
    fails += check("ip read ok", bool(r2 and r2.get("ok")), first)

    print("[3] copy:gen")
    r, _ = call("copy_engine.py", ["--mode", "moments", "--topic", "冒烟测试", "--profile", "dashulaoshi",
                                   "--count", "1", "--duration", "60", "--seed", "0", "--extra", ""])
    fails += check("copy ok", bool(r and r.get("ok")))
    fails += check("copy items=1", len((r or {}).get("items", [])) == 1)

    print("[4] radar:template")
    r, _ = call("radar_bridge.py", ["template", "--topic", "高一选科"])
    fails += check("template ok", bool(r and r.get("ok")))
    fails += check("template card_fields=7", len((r or {}).get("card_fields", [])) == 7)

    print("[5] radar:analyze (随包样例)")
    r, _ = call("radar_bridge.py", ["analyze", "--file", str(RES / "radar" / "sample_benchmarks.md"),
                                    "--positioning", "选科 高一 顺序", "--limit", "20"])
    fails += check("analyze ok", bool(r and r.get("ok")))
    fails += check("analyze count>0", (r or {}).get("count", 0) > 0, str((r or {}).get("count")))
    cards = (r or {}).get("cards", [])
    fails += check("sorted desc", all(cards[i]["score"]["total"] >= cards[i + 1]["score"]["total"]
                                      for i in range(len(cards) - 1)))
    fails += check("no trailing junk in angle", all(not c["angle"].endswith(("'", ",")) for c in cards))
    fails += check("has disclaimer", bool((r or {}).get("disclaimer")))

    print("[6] writing:gen")
    r, _ = call("writing_engine.py", ["--topic", "冒烟测试", "--profile", "dashulaoshi", "--kind", "oral",
                                      "--source", str(RES / "radar" / "sample_benchmarks.md"),
                                      "--boundary", "不承诺结果"])
    fails += check("writing ok", bool(r and r.get("ok")))
    fails += check("skeleton>=4", len((r or {}).get("skeleton", [])) >= 4)
    fails += check("draft non-empty", bool((r or {}).get("draft")))
    fails += check("forbidden_hits list", isinstance((r or {}).get("forbidden_hits"), list))

    print("[7] 空主题应被拒")
    r, _ = call("writing_engine.py", ["--topic", "  ", "--kind", "oral"])
    fails += check("empty topic rejected", bool(r) and not r.get("ok"))

    print("[8] 不存在的对标文件应报错而非崩")
    r, _ = call("radar_bridge.py", ["analyze", "--file", str(RES / "radar" / "__nope__.md")])
    fails += check("missing file -> ok:false", bool(r) and r.get("ok") is False)

    print("\n== 合计 FAIL = %d ==" % fails)
    return 0 if fails == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
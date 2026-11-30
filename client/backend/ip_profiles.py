# -*- coding: utf-8 -*-
"""ip_profiles.py - 读取随包携带的人设档案（IP dossier），供客户端展示与调用。"""

import json
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
RES = Path(os.environ.get("DASHU_RES") or (HERE.parent / "client_resources"))
IP_DIR = RES / "ip"


def load_profiles():
    items = []
    if IP_DIR.is_dir():
        for p in sorted(IP_DIR.glob("*.md")):
            try:
                text = p.read_text(encoding="utf-8")
            except Exception:
                text = ""
            head = ""
            for line in text.splitlines():
                if line.startswith("#"):
                    head = line.lstrip("# ").strip()
                    break
            items.append({"file": p.name, "title": head or p.stem,
                          "bytes": p.stat().st_size, "path": str(p)})
    return items


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "list"
    if cmd == "list":
        sys.stdout.write("__JSON__" + json.dumps(
            {"ok": True, "items": load_profiles(), "dir": str(IP_DIR)}, ensure_ascii=False) + "\n")
    elif cmd == "read":
        name = sys.argv[2]
        p = IP_DIR / name
        if not p.is_file():
            sys.stdout.write("__JSON__" + json.dumps({"ok": False, "error": "档案不存在"}, ensure_ascii=False) + "\n")
            return
        sys.stdout.write("__JSON__" + json.dumps(
            {"ok": True, "file": name, "text": p.read_text(encoding="utf-8")}, ensure_ascii=False) + "\n")
    else:
        sys.stdout.write("__JSON__" + json.dumps({"ok": False, "error": "未知命令"}, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()

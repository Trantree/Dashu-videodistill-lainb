# -*- coding: utf-8 -*-
"""tool_verify.py - 蒸馏口述工具包名的存在性与档位核验闸（260929 蒸馏回灌 · D3 实跑）

背景（为什么有这个脚本）：260929 两条素材口述了 `npx @anysearch/mcp-server-cli`，
npm 实测 HTTP 404。反证法若只写在 SKILL.md 文字里，下一个人照抄即错。
本脚本把「打存在性 → 取事实 → 标档位」三步固化成可跑闸。

用法：
  python tool_verify.py npm <pkg> [<pkg> ...]
  python tool_verify.py pypi <pkg> [<pkg> ...]
  python tool_verify.py github <owner/repo> [<owner/repo> ...]
  python tool_verify.py url <https://...> [<https://...> ...]
  python tool_verify.py --json npm <pkg> ...      # 机器可读
退出码：0=至少一条命中 D1/D2/D3；1=全部 D0/404；2=参数错。
"""
import sys, json, urllib.request, urllib.error, re

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) CodexToolVerify/260929"
TIMEOUT = 20

def http(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "*/*"})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
            return r.getcode(), r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()
    except Exception as e:
        return 0, str(e).encode("utf-8", "ignore")

def npm(pkg):
    url = "https://registry.npmjs.org/" + urllib.parse.quote(pkg, safe="@")
    code, body = http(url)
    if code != 200:
        return {"target": pkg, "kind": "npm", "status": code, "verdict": "D0", "reason": "registry HTTP %s（包名不存在或未收录）" % code}
    j = json.loads(body.decode("utf-8", "ignore"))
    latest = j.get("dist-tags", {}).get("latest", "?")
    lic = j.get("license", "?")
    desc = (j.get("description") or "")[:160]
    mt = j.get("time", {}).get(latest, "?")[:10]
    return {"target": pkg, "kind": "npm", "status": 200, "verdict": "D1",
            "name": j.get("name"), "latest": latest, "license": lic,
            "versions": len(j.get("versions", {})), "published": mt, "description": desc,
            "url": url}

def pypi(pkg):
    url = "https://pypi.org/pypi/%s/json" % pkg
    code, body = http(url)
    if code != 200:
        return {"target": pkg, "kind": "pypi", "status": code, "verdict": "D0", "reason": "PyPI HTTP %s" % code}
    j = json.loads(body.decode("utf-8", "ignore"))
    i = j.get("info", {})
    return {"target": pkg, "kind": "pypi", "status": 200, "verdict": "D1",
            "name": i.get("name"), "latest": i.get("version"),
            "license": (i.get("license") or "?")[:40], "summary": (i.get("summary") or "")[:160],
            "home": i.get("home_page") or i.get("project_url") or "", "url": url}

def github(repo):
    url = "https://api.github.com/repos/" + repo
    code, body = http(url)
    if code != 200:
        return {"target": repo, "kind": "github", "status": code, "verdict": "D0", "reason": "GitHub API HTTP %s" % code}
    j = json.loads(body.decode("utf-8", "ignore"))
    lic = (j.get("license") or {}).get("spdx_id", "?")
    return {"target": repo, "kind": "github", "status": 200, "verdict": "D1",
            "name": j.get("full_name"), "stars": j.get("stargazers_count"),
            "license": lic, "pushed": (j.get("pushed_at") or "")[:10],
            "desc": (j.get("description") or "")[:160], "archived": j.get("archived"),
            "url": j.get("html_url")}

def urlchk(u):
    code, body = http(u)
    txt = body.decode("utf-8", "ignore")
    title = ""
    m = re.search(r"<title[^>]*>(.*?)</title>", txt, re.I | re.S)
    if m:
        title = re.sub(r"\s+", " ", m.group(1)).strip()[:120]
    return {"target": u, "kind": "url", "status": code, "verdict": "D1" if code == 200 else "D0",
            "title": title, "bytes": len(body), "url": u}

HANDLERS = {"npm": npm, "pypi": pypi, "github": github, "url": urlchk}

def main(argv):
    as_json = False
    args = [a for a in argv[1:] if not (as_json or a == "--json")]
    if "--json" in argv:
        as_json = True
    if len(args) < 2 or args[0] not in HANDLERS:
        print(__doc__)
        return 2
    kind, targets = args[0], args[1:]
    results = [HANDLERS[kind](t) for t in targets]
    if as_json:
        print(json.dumps(results, ensure_ascii=False, indent=2))
    else:
        for r in results:
            print("[%s] %-34s HTTP %-4s 档位 %s" % (r["kind"], r["target"], r["status"], r["verdict"]))
            if r["verdict"] == "D0":
                print("    反证：%s" % r.get("reason", "打不开"))
            else:
                bits = []
                for k in ("latest", "license", "versions", "published", "stars", "pushed", "name", "archived"):
                    if r.get(k) not in (None, "", "?"):
                        bits.append("%s=%s" % (k, r[k]))
                if r.get("description"): bits.append("desc=%s" % r["description"])
                if r.get("summary"): bits.append("summary=%s" % r["summary"])
                if r.get("title"): bits.append("title=%s" % r["title"])
                print("    事实：%s" % " | ".join(bits))
                print("    引用：%s" % r.get("url", ""))
    return 0 if any(r["verdict"] != "D0" for r in results) else 1

if __name__ == "__main__":
    import urllib.parse
    sys.exit(main(sys.argv))

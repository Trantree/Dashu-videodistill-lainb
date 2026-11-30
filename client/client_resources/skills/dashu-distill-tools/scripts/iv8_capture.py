# -*- coding: utf-8 -*-
"""
iv8_capture.py — Dashu iv8 无浏览器采集模板（2026-10-06 纳入技术栈）
================================================================
用途：用 iv8（无浏览器运行时）替代 Playwright/headless 做轻量页面采集与数据快照。
能力：
  [默认]   requests 取页 → iv8 建 DOM → 提取 title/元素/正文头/关键数字
  --auth  lu985 域登录态采集（账号密码登录 → 构造会话 cookie → 取页）
  --inject 解析页面全部 JS → 下载 → page.load 注入 → 提取静态数据全局变量（SUPREMO_ASSETS 等自动识别）
依赖：pip install iv8 requests
许可：iv8 专有许可——内部测试/数据采集免费；集成进对客商业产品须购 Pro 授权
规避（0.1.4 实测）：
  1. page.load.resources 勿带 headers 数组（原生 0xC0000005 崩溃）
  2. 勿用 eventLoop.advance() 推进复杂模块宏任务（原生崩溃）；数据为同步全局变量时直接提取

用法：
  python iv8_capture.py --url https://example.com
  python iv8_capture.py --url https://dashuai.lu985.com/ --auth --inject --out dash.json
"""
import argparse, json, os, re, sys, time, urllib.parse

import requests

OUT = os.path.dirname(os.path.abspath(__file__))


def log(k, v):
    print(f"[{k}] {v}")


def lu985_login(session):
    """lu985 域登录：POST /api/public/web/auth/login → 构造 lu985_employee_session_v1 cookie"""
    auth = "https://lu985.com/api/public/web/auth/login"
    cred = None
    # 凭据读自 staff-accounts 台账（只读，不外泄）
    p = os.environ.get("IV8_PW_FILE", r"./credentials/staff-accounts.txt")  # 请自备凭据文件
    try:
        for line in open(p, encoding="utf-8"):
            m = re.match(r"ACCOUNT=(\S+)\s+ROLE=(\S+)\s+PASSWORD: <REDACTED> line.strip())
            if m and m.group(2) == "super":
                cred = (m.group(1), m.group(3))
                break
    except Exception as e:
        print(f"凭据读取失败: {e}")
        return False
    if not cred:
        print("台账无 super 账号")
        return False
    session.headers.update({"Origin": "https://lu985.com", "Referer": "https://lu985.com/open/login.html"})
    r = session.post(auth, json={"account": cred[0], "password": cred[1]}, timeout=20)
    d = (r.json().get("data") or {})
    sess = d.get("session") or {}
    if not (d.get("isEmployee") and sess):
        print("登录失败:", r.text[:120])
        return False
    ck = {
        "userId": sess.get("userId"), "id": sess.get("userId"),
        "username": sess.get("username"), "phone": sess.get("phone"),
        "displayName": sess.get("displayName"),
        "role": sess.get("role"), "permissions": sess.get("permissions") or [],
        "featureFlags": sess.get("featureFlags") or [], "teamIds": sess.get("teamIds") or [],
        "orgId": sess.get("orgId"), "title": sess.get("title"),
        "accessToken": sess.get("accessToken") or d.get("token"),
        "refreshToken": sess.get("refreshToken"),
        "expiresAt": sess.get("expiresAt"), "issuedAt": sess.get("issuedAt"),
    }
    session.headers["Cookie"] = "lu985_employee_session_v1=" + urllib.parse.quote(json.dumps(ck, ensure_ascii=False))
    print(f"[login] ok role={sess.get('role')}")
    return True


def fetch_resources(session, base, html):
    """解析 HTML 的 script src → 下载全部 JS（dashuai 域优先，失败试 lu985.com）"""
    scripts = re.findall(r'<script[^>]+src=["\']([^"\']+)["\']', html)
    resources = {}
    for src in scripts:
        url = src if src.startswith("http") else (base.rstrip("/") + "/" + src.lstrip("/"))
        rr = session.get(url, timeout=15)
        if rr.status_code != 200:
            rr = session.get("https://lu985.com/" + src.lstrip("/"), timeout=15)
        if rr.status_code == 200:
            resources[url] = {"body": rr.text, "status": 200}  # 勿加 headers 数组（崩溃规避）
    return resources


def main():
    ap = argparse.ArgumentParser(description="iv8 无浏览器采集模板")
    ap.add_argument("--url", required=True)
    ap.add_argument("--auth", action="store_true", help="lu985 域登录态采集")
    ap.add_argument("--inject", action="store_true", help="注入页面全部 JS 并提取数据全局变量")
    ap.add_argument("--out", default=None, help="结果 JSON 输出路径")
    args = ap.parse_args()

    import iv8

    s = requests.Session()
    s.headers.update({"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/124.0 Safari/537.36"})
    if args.auth:
        if not lu985_login(s):
            sys.exit(1)

    r = s.get(args.url, timeout=20)
    result = {"url": args.url, "status": r.status_code, "len": len(r.text)}
    print(f"[fetch] {r.status_code} {len(r.text)}B")

    if r.status_code != 200:
        print("[warn] 非 200，仍尝试注入提取 SSR 内容")

    with iv8.JSContext() as ctx:
        if args.inject:
            resources = fetch_resources(s, args.url, r.text)
            print(f"[resources] {len(resources)} 个 JS，{sum(len(v['body']) for v in resources.values())//1024}KB")
            t0 = time.perf_counter()
            ctx.eval("window.__iv8__.page.load({baseURL:%r, html:%r, resources:%r})" % (args.url, r.text, resources), devtools=False)
            result["page_load_ms"] = round((time.perf_counter() - t0) * 1000, 1)
            # 自动识别并提取常见数据全局变量
            for var in ("SUPREMO_ASSETS", "RESOURCE_DATA", "QYD_NEWSLINE", "SUPREMO_ORG"):
                try:
                    info = ctx.eval(f"(function(){{var o=window.{var};if(!o)return null;var k=Object.keys(o);return {{present:true, keys:k.slice(0,6), assetCount:(o.assets?o.assets.length:(o.projects?o.projects.length:null))}};}})()", to_py=True, devtools=False)
                    if info:
                        result[f"var_{var}"] = info
                        print(f"[var_{var}] {info}")
                except Exception:
                    pass
        else:
            t0 = time.perf_counter()
            ctx.eval("document.documentElement.innerHTML = %r" % r.text, devtools=False)
            result["innerHTML_ms"] = round((time.perf_counter() - t0) * 1000, 1)

        try:
            result["title"] = ctx.eval("document.title", devtools=False)[:80]
        except Exception:
            pass
        try:
            result["elems"] = ctx.eval("document.querySelectorAll('*').length", devtools=False)
        except Exception:
            pass
        try:
            body = ctx.eval("document.body.innerText", devtools=False)
            result["body_head"] = body[:300].replace("\n", " | ")
            nums = re.findall(r"(\d[\d,]*)\s*(?:条|个|项|记录|件)", body)
            result["key_numbers"] = nums[:15]
        except Exception:
            pass

    print("[title]", result.get("title"))
    print("[elems]", result.get("elems"))
    if args.out:
        with open(args.out, "w", encoding="utf-8") as f:
            json.dump(result, f, ensure_ascii=False, indent=1)
        print("[saved]", args.out)
    else:
        print(json.dumps(result, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""dim_coverage_check.py —— 蒸馏报告"全维必检·跳过必证"机械校验（260925 负责人 训令）

规矩：一条好视频值得学的绝不止一处。13 个维度每维必须有结论；
判 ❌ 必须附实测证据（数值/命令/取到的参数），"没看/没听/没测"就跳过＝打回。

用法：python dim_coverage_check.py --report <蒸馏报告.md> [--dims 13]
退出码：0=通过；1=有维度缺结论或❌无证据；2=用法错。
"""
import argparse, io, re, sys

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

DIMS = ['画面层', '配音层', '配乐层', '剪辑节奏层', '行文结构层', '封面标题层',
        '人设角色层', '知识内容层', '变现转化层', '工具', '方法论', '行业情报层', '判断层']
EVID = re.compile(r"(dB|%|字/秒|秒|帧|切点|赞|藏|评论|实测|命令|ffmpeg|Grep|record|接口|HTTP|退[出]码)")
SKIP = re.compile(r"(没看|没听|没测|未测|无信息量|不值学|不重要|学不了)")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--report', required=True)
    a = ap.parse_args()
    t = io.open(a.report, encoding='utf-8-sig').read()
    bad, miss = [], []
    # 260925 v2 修：只认"维度选取表"那一段连续表格，不再全文扫表。
    # 原实现会把报告后部任何提到维度名的对照表（如《补测记录》）当成判定行，造成假 FAIL。
    lines = t.split('\n')
    block = []
    cur = []
    for ln in lines:
        if ln.strip().startswith('|'):
            cur.append(ln)
        else:
            if cur:
                block.append(cur)
                cur = []
    if cur:
        block.append(cur)
    tab_rows = []
    for tb in block:
        joined = '\n'.join(tb)
        if sum(1 for d in DIMS if d in joined) >= 6:
            tab_rows = tb
            break
    rows_by_dim = {}
    for ln in tab_rows:
        # 容忍 `**✅ 深学**` 这类加粗写法：先剥 markdown 强调符再判标记
        cells = [c.strip().strip('*').strip() for c in ln.strip().strip('|').split('|')]
        joined = ' '.join(cells)
        hit = [d for d in DIMS if d in joined]
        if not hit:
            continue
        mark = next((c for c in cells if c[:1] in ('✅', '❌', '⚠') or c.startswith(('✅', '❌', '⚠'))), '')
        if not mark:
            continue
        ev = ' '.join(c for c in cells if c != mark)
        for d in hit:
            rows_by_dim.setdefault(d, []).append((mark, ev, ln.strip()))
    for d in DIMS:
        rows = [r[2] for r in rows_by_dim.get(d, [])]
        if not rows:
            miss.append(d); continue
        mark, cell, _ = rows_by_dim[d][-1]
        if '❌' in mark:
            if not EVID.search(cell):
                bad.append((d, '❌ 无实测证据（缺数值/命令/参数）'))
            if SKIP.search(cell):
                bad.append((d, '凭感觉跳过：' + cell[:48]))
    print('维度总数=%d 有结论=%d 缺结论=%d' % (len(DIMS), len(DIMS) - len(miss), len(miss)))
    for d in miss:
        print('  MISS 该维没有任何结论：', d)
    for d, ln in bad:
        print('  NOEV ❌ 无实测证据：', d, '::', ln)
    print('-' * 56)
    if miss or bad:
        print('判定：不合格（全维必检·跳过必证）→ 补测后重跑')
        return 1
    print('判定：13 维全覆盖，跳过项均带证据')
    return 0


if __name__ == '__main__':
    sys.exit(main())

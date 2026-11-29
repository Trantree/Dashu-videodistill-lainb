#!/usr/bin/env python3
"""扫描视觉蒸馏素材目录，输出按类型分组的清单 JSON。"""
import argparse, json, os, sys, datetime


# ==== R-SHABI-317 重解析点剪枝（./skills 子树存在成环 junction，未剪枝递归必挂死）====
import os
import sys
import stat

def _is_ptr(p):
    """是否重解析点（junction/symlink）。三态 fail-closed：探不到 ⇒ 当指针处理并出声。
    os.walk 的 followlinks=False 挡不住 junction（Python 不认它为 symlink）。"""
    try:
        return bool(os.lstat(p).st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT)
    except OSError:
        print("[reparse-probe-INVALID] %s" % p, file=sys.stderr)
        return True


def _walk_pruned(root, *a, **kw):
    """os.walk 的剪枝版：进入前剪掉重解析点子目录，断环。"""
    for _dp, _dn, _fn in os.walk(root, *a, **kw):
        if _is_ptr(_dp):
            _dn[:] = []
            continue
        _dn[:] = [_d for _d in _dn if not _is_ptr(os.path.join(_dp, _d))]
        yield _dp, _dn, _fn
# ==== R-SHABI-317 end ====

EXT = {'.mp4':'video', '.mov':'video', '.mkv':'video', '.avi':'video', '.png':'image', '.jpg':'image', '.jpeg':'image', '.webp':'image', '.gif':'image'}

def scan(root):
    out = {'root': os.path.abspath(root), 'generated_at': datetime.datetime.now().isoformat(timespec='seconds'), 'counts': {}, 'items': []}
    for dp, _, fns in _walk_pruned(root):
        for n in fns:
            ext = os.path.splitext(n)[1].lower()
            if ext not in EXT:
                continue
            p = os.path.join(dp, n)
            try:
                size = os.path.getsize(p)
            except OSError:
                size = 0
            kind = EXT[ext]
            out['items'].append({'type': kind, 'path': p, 'bytes': size})
            out['counts'][kind] = out['counts'].get(kind, 0) + 1
    return out

def main():
    p = argparse.ArgumentParser(description='visual distilling inventory')
    sub = p.add_subparsers(dest='cmd', required=True)
    s = sub.add_parser('scan'); s.add_argument('--root', required=True); s.add_argument('--out', required=True)
    a = p.parse_args()
    if not os.path.isdir(a.root):
        print('ERROR root_not_found ' + a.root); return 2
    data = scan(a.root)
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    with open(a.out, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    print(json.dumps(data['counts'], ensure_ascii=False)); return 0

if __name__ == '__main__':
    sys.exit(main())

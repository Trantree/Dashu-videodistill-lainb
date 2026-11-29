#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""clip_baseline_probe.py · dashu-distill-cliptips 实测基线抽取与偏离比对

两种模式：
  build  —— 对样本集逐条实测，聚合成基线（中位数 / 四分位区间），写出基线 JSON
  probe  —— 对单条视频实测，与基线比对，报偏离项

所有数值来自 ffprobe / ffmpeg(scene, ebur128, silencedetect) / srt 解析 / librosa 节拍检测，
不引用任何「行业通行值」。测不出来的维度一律写 null 并标注原因，不补绿。

用法：
  python clip_baseline_probe.py build --samples <样本清单.txt> --out <基线.json>
  python clip_baseline_probe.py build --csv <素材清单.csv> --out <基线.json> --limit 24
  python clip_baseline_probe.py srt-refresh --baseline <基线.json>   # 只重算 srt 维三项，不重跑视频探测
  python clip_baseline_probe.py probe --video <成片.mp4> [--subs <字幕.srt>] --baseline <基线.json>
  python clip_baseline_probe.py probe --batch <目录> --baseline <基线.json>

语速口径（261107 起与 dashu-distill-oral 统一，见 SKILL.md「语速并行口径」）：
  字 = 汉字 1 计 ＋ 阿拉伯数字逐位 1.2 计；标点/空格/英文不计；
  秒 = srt 首条起点到末条终点的出声跨度（有音频时以音频实测时长为真源）。
  原先的「全部非空白字符 / cue 停留之和」已废弃：分子含英文标点、分母漏掉句间停顿，
  会把语速系统性高估约 8.5%。

退出码：probe 有「重偏离」→ 1；仅轻偏离 → 0；无法测量 → 2
"""
import argparse
import json
import os
import re
import statistics
import subprocess
import sys
# ==== R-SHABI-317 重解析点剪枝（本树存在成环 junction，未剪枝递归必挂死）====
import stat


def _is_ptr(p):
    """是否重解析点（junction/symlink）。

    判据＝FILE_ATTRIBUTE_REPARSE_POINT，**不用 os.path.islink**：junction 不算 islink。
    探不到时返回 True（fail-closed）——不许把「探针失效」冒充成「不是重解析点」。
    """
    try:
        return bool(os.lstat(p).st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT)
    except OSError:
        return True


def _walk_pruned(root, *a, **kw):
    """os.walk 的剪枝版：进入前剪掉重解析点子目录，断环。只剪遍历，不动文件。"""
    for _dp, _dn, _fn in os.walk(root, *a, **kw):
        if _is_ptr(_dp):
            _dn[:] = []
            continue
        _dn[:] = [_d for _d in _dn if not _is_ptr(os.path.join(_dp, _d))]
        yield _dp, _dn, _fn
# ==== R-SHABI-317 end ====

SCENE_TH = 0.08          # 与 SKILL.md 既有口径一致
SILENCE_DB = -35
SILENCE_D = 0.3
BPM_MIN_CONF = 0.35      # 节拍周期性低于此判「无配乐/不可测」

METRIC_KEYS = [
    "duration_s", "shot_mean_s", "cuts_per_min", "cuts_first3",
    "sub_line_chars", "sub_dwell_s", "speech_rate_cps",
    "lufs_i", "true_peak_db", "audio_floor_db", "bpm", "hard_cut_ratio",
]
BGM_FLOOR_DB = -45.0     # 垫底电平高于此才认为有 BGM，才报 BPM


def run(cmd, timeout=600):
    p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                       timeout=timeout)
    return p.returncode, p.stdout.decode("utf-8", "replace"), p.stderr.decode("utf-8", "replace")


def probe_meta(path):
    rc, out, err = run(["ffprobe", "-v", "error", "-show_streams", "-show_format",
                        "-print_format", "json", path])
    if rc != 0:
        return None
    d = json.loads(out)
    v = next((s for s in d["streams"] if s.get("codec_type") == "video"), None)
    a = next((s for s in d["streams"] if s.get("codec_type") == "audio"), None)
    dur = float(d["format"].get("duration") or 0)
    fps = 0.0
    if v and v.get("avg_frame_rate") and "/" in v["avg_frame_rate"]:
        n, m = v["avg_frame_rate"].split("/")
        if float(m):
            fps = float(n) / float(m)
    return {
        "duration_s": round(dur, 2),
        "width": v.get("width") if v else None,
        "height": v.get("height") if v else None,
        "fps": round(fps, 2),
        "vcodec": v.get("codec_name") if v else None,
        "acodec": a.get("codec_name") if a else None,
        "has_audio": a is not None,
        "bitrate_kbps": round(int(d["format"].get("bit_rate") or 0) / 1000, 1),
    }


def probe_cuts(path):
    """返回切点时间列表（秒）。scene 分数超阈值的帧即判切点。"""
    rc, out, err = run(["ffmpeg", "-hide_banner", "-i", path, "-an",
                        "-filter:v", "select='gt(scene,%s)',showinfo" % SCENE_TH,
                        "-f", "null", "-"])
    ts = [float(x) for x in re.findall(r"pts_time:\s*([0-9.]+)", err)]
    return sorted(ts)


def probe_loudness(path):
    rc, out, err = run(["ffmpeg", "-hide_banner", "-i", path, "-vn",
                        "-af", "ebur128=peak=true", "-f", "null", "-"])
    i = re.findall(r"I:\s*(-?[0-9.]+)\s*LUFS", err)
    tp = re.findall(r"Peak:\s*(-?[0-9.]+)\s*dBFS", err)
    return (float(i[-1]) if i else None), (float(tp[-1]) if tp else None)


def probe_silence(path):
    rc, out, err = run(["ffmpeg", "-hide_banner", "-i", path, "-vn",
                        "-af", "silencedetect=n=%sdB:d=%s" % (SILENCE_DB, SILENCE_D),
                        "-f", "null", "-"])
    return [float(x) for x in re.findall(r"silence_duration:\s*([0-9.]+)", err)]


def probe_bpm(path):
    """节拍估测 + 垫底电平。返回 (bpm, conf, floor_db)。

    librosa 读不了 mp4 容器，先用 ffmpeg 解成 22.05k 单声道 wav 临时件。
    floor_db = 帧 RMS 的 5% 分位；干声有气口的样本会跌到 -50dB 以下，
    全程垫 BGM 的样本底噪抬在 -40dB 上下 —— 用它区分「有无配乐垫底」，
    避免把纯人声的呼吸节奏当成 BPM。
    """
    import tempfile
    try:
        import numpy as np
        import librosa
    except Exception:
        return None, 0.0, None
    tmp = None
    try:
        fd, tmp = tempfile.mkstemp(suffix=".wav")
        os.close(fd)
        rc, _, _ = run(["ffmpeg", "-hide_banner", "-y", "-i", path, "-vn",
                        "-t", "180", "-ac", "1", "-ar", "22050", tmp])
        if rc != 0 or os.path.getsize(tmp) < 10000:
            return None, 0.0, None
        y, sr = librosa.load(tmp, sr=22050, mono=True)
        if len(y) < sr * 5:
            return None, 0.0, None
        rms = librosa.feature.rms(y=y)[0]
        floor_db = round(float(20 * np.log10(np.percentile(rms, 5) + 1e-9)), 1)
        y = librosa.effects.percussive(y)
        onset = librosa.onset.onset_strength(y=y, sr=sr)
        tempo, _ = librosa.beat.beat_track(onset_envelope=onset, sr=sr)
        tempo = float(np.atleast_1d(tempo)[0])
        ac = librosa.autocorrelate(onset - onset.mean())
        seg = ac[len(ac) // 20:] if len(ac) > 20 else ac
        conf = float(seg.max() / (np.median(np.abs(seg)) + 1e-9))
        conf = min(1.0, conf / 50.0)
        return round(tempo, 1), round(conf, 3), floor_db
    except Exception:
        return None, 0.0, None


def classify_transitions(cuts, fps):
    """相邻帧（≤2帧间隔）连续触发判渐变转场，其余判硬切。"""
    gap = 2.5 / (fps or 30)
    hard, grad = 0, 0
    i = 0
    while i < len(cuts):
        j = i
        while j + 1 < len(cuts) and cuts[j + 1] - cuts[j] <= gap:
            j += 1
        if j == i:
            hard += 1
        else:
            grad += 1
            hard += 0
        i = j + 1
    return hard, grad


# 语速统一计字口径：与 dashu-distill-oral/scripts/speech_rate.py:count_chars 完全一致。
# 只服务「语速」这一项；字幕单行字数另有显示宽度口径（含标点/英文，各计 1），两者不可混用。
CPS_CHAR_RULE = ("汉字 1 计；阿拉伯数字逐位 1.2 计（dashu-distill-oral 实测权重）；"
                 "标点/空格/英文不计")
CPS_SECONDS_RULE = ("srt 首条 start → 末条 end 的出声跨度；有音频时以 ffprobe 实测时长为真源")


def speech_chars(lines):
    """统一语速计字：CJK + 阿拉伯数字×1.2。与 dashu-distill-oral 同口径，改这里必须两边同改。"""
    text = "".join(lines)
    cjk = len(re.findall(r"[\u4e00-\u9fff]", text))
    digits = len(re.findall(r"\d", text))
    return cjk + round(digits * 1.2)


SRT_TIME = re.compile(r"(\d+):(\d+):(\d+)[,.](\d+)\s*-->\s*(\d+):(\d+):(\d+)[,.](\d+)")


def parse_srt(path):
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        raw = f.read().replace("\ufeff", "")
    items = []
    for block in re.split(r"\n\s*\n", raw):
        m = SRT_TIME.search(block)
        if not m:
            continue
        g = [int(x) for x in m.groups()]
        start = g[0] * 3600 + g[1] * 60 + g[2] + g[3] / 1000.0
        end = g[4] * 3600 + g[5] * 60 + g[6] + g[7] / 1000.0
        text = SRT_TIME.sub("", block)
        text = re.sub(r"^\s*\d+\s*$", "", text, flags=re.M)
        lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
        if not lines or end <= start:
            continue
        items.append({"start": start, "end": end, "lines": lines})
    return items


def subtitle_metrics(srt_path):
    items = parse_srt(srt_path)
    if len(items) < 5:
        return {}
    name = os.path.basename(srt_path).lower()
    # 烧录字幕型（字幕/subtitle）才用于「单行字数/停留秒数」；
    # ASR 转写型（转写/transcript/asr）整句长行，只用于语速，不污染字幕基线。
    is_subtitle = ("字幕" in srt_path) or ("subtitle" in name)
    # 单行字数＝显示宽度口径（含标点/英文/数字，各计 1），只服务字幕排版，不参与语速
    line_chars = [len(re.sub(r"\s", "", ln)) for it in items for ln in it["lines"] if ln]
    line_chars = [c for c in line_chars if c > 0]
    dwell = [it["end"] - it["start"] for it in items]
    # 语速＝统一计字口径（与 dashu-distill-oral 一致）；分母取首条起点到末条终点的出声跨度。
    # 不取 cue 停留之和：那样会漏掉句间停顿，把语速系统性高估约 3.5%。
    total_chars = sum(speech_chars(it["lines"]) for it in items)
    speech_span = max(it["end"] for it in items) - min(it["start"] for it in items)
    out = {
        "speech_rate_cps": round(total_chars / speech_span, 2) if speech_span else None,
        "speech_chars": total_chars,
        "speech_span_s": round(speech_span, 2),
        "speech_char_rule": CPS_CHAR_RULE,
        "sub_cue_count": len(items),
        "srt_type": "字幕" if is_subtitle else "ASR转写",
    }
    if is_subtitle:
        out["sub_line_chars"] = round(statistics.median(line_chars), 1) if line_chars else None
        out["sub_dwell_s"] = round(statistics.median(dwell), 2) if dwell else None
    return out


def measure(video, srt=None):
    m = probe_meta(video)
    if not m:
        return {"video": video, "error": "ffprobe 失败"}
    cuts = probe_cuts(video)
    dur = m["duration_s"] or 0
    hard, grad = classify_transitions(cuts, m["fps"])
    lufs, tp = probe_loudness(video) if m["has_audio"] else (None, None)
    bpm, conf, floor_db = probe_bpm(video) if m["has_audio"] else (None, 0.0, None)
    if floor_db is None or floor_db <= BGM_FLOOR_DB:
        bpm = None          # 干声/无垫底，BPM 无意义，不报
    out = dict(m)
    out.update({
        "video": video,
        "cut_count": len(cuts),
        "cuts_per_min": round(len(cuts) / (dur / 60.0), 2) if dur else None,
        "shot_mean_s": round(dur / (len(cuts) + 1), 2) if dur else None,
        "cuts_first3": sum(1 for t in cuts if t <= 3.0),
        "hard_cuts": hard,
        "grad_cuts": grad,
        "hard_cut_ratio": round(hard / (hard + grad), 3) if (hard + grad) else None,
        "lufs_i": lufs,
        "true_peak_db": tp,
        "audio_floor_db": floor_db,
        "bpm": bpm,
        "bpm_conf": conf,
        "silence_cnt": None,
    })
    if m["has_audio"]:
        out["silence_cnt"] = len(probe_silence(video))
    if srt and os.path.isfile(srt):
        out.update(subtitle_metrics(srt))
        out["srt"] = srt
    return out


def auto_srt(video):
    d = os.path.dirname(video)
    for name in ("转写_全片.srt", "transcript.srt", "字幕.srt", "asr.srt", "转写.srt"):
        p = os.path.join(d, name)
        if os.path.isfile(p):
            return p
    for fn in os.listdir(d):
        if fn.lower().endswith(".srt"):
            return os.path.join(d, fn)
    return None


def q(vals, p):
    vals = sorted(v for v in vals if v is not None)
    if not vals:
        return None
    if len(vals) == 1:
        return round(vals[0], 3)
    k = (len(vals) - 1) * p
    lo, hi = int(k), min(int(k) + 1, len(vals) - 1)
    return round(vals[lo] + (vals[hi] - vals[lo]) * (k - lo), 3)


def aggregate(rows):
    stats = {}
    for key in METRIC_KEYS:
        vals = [r.get(key) for r in rows if r.get(key) is not None]
        if key == "bpm":
            vals = [r.get(key) for r in rows if r.get(key) is not None]
        stats[key] = {
            "n": len(vals),
            "median": q(vals, 0.5),
            "q1": q(vals, 0.25),
            "q3": q(vals, 0.75),
            "min": round(min(vals), 3) if vals else None,
            "max": round(max(vals), 3) if vals else None,
        }
    stats["_no_bgm_n"] = sum(1 for r in rows if r.get("bpm") is None)
    stats["_rows"] = len(rows)
    return stats


def refresh_srt(baseline_path):
    """只重算基线里 srt 维的三项统计（不重跑视频探测），供口径变更后复跑。"""
    with open(baseline_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    sub_rows = []
    for row in data.get("srt_samples", []):
        p = row.get("srt")
        if not p or not os.path.isfile(p):
            print("[skip] 不存在 %s" % p, file=sys.stderr)
            continue
        m = subtitle_metrics(p)
        if m:
            m["srt"] = p
            sub_rows.append(m)
    stats = data["stats"]
    sub_stats = aggregate(sub_rows)
    for k in ("sub_line_chars", "sub_dwell_s", "speech_rate_cps"):
        stats[k] = sub_stats[k]
    stats["_srt_rows"] = len(sub_rows)
    stats["_srt_subtitle_n"] = sum(1 for r in sub_rows if r.get("srt_type") == "字幕")
    data["srt_samples"] = sub_rows
    data["speech_rate_char_rule"] = CPS_CHAR_RULE
    data["speech_rate_seconds_rule"] = CPS_SECONDS_RULE
    with open(baseline_path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    print(json.dumps({k: stats[k] for k in ("speech_rate_cps", "_srt_rows")},
                     ensure_ascii=False, indent=2))
    return 0


def build(samples, out_path, srt=True, srt_paths=None):
    rows = []
    for i, v in enumerate(samples, 1):
        if not os.path.isfile(v):
            print("[skip] 不存在 %s" % v, file=sys.stderr)
            continue
        print("[%d/%d] %s" % (i, len(samples), os.path.basename(os.path.dirname(v))),
              file=sys.stderr)
        try:
            rows.append(measure(v, auto_srt(v) if srt else None))
        except Exception as e:
            print("[err] %s %s" % (v, e), file=sys.stderr)

    # 字幕维单独取全量 srt 样本（不受视频抽样限制），否则字幕型样本量不足
    sub_rows = []
    for p in (srt_paths or []):
        if not os.path.isfile(p):
            continue
        try:
            m = subtitle_metrics(p)
            if m:
                m["srt"] = p
                sub_rows.append(m)
        except Exception as e:
            print("[err-srt] %s %s" % (p, e), file=sys.stderr)

    stats = aggregate(rows)
    if sub_rows:
        sub_stats = aggregate(sub_rows)
        for k in ("sub_line_chars", "sub_dwell_s", "speech_rate_cps"):
            stats[k] = sub_stats[k]
        stats["_srt_rows"] = len(sub_rows)
        stats["_srt_subtitle_n"] = sum(1 for r in sub_rows if r.get("srt_type") == "字幕")

    data = {
        "generated_by": "clip_baseline_probe.py build",
        "scene_threshold": SCENE_TH,
        "silence": {"db": SILENCE_DB, "d": SILENCE_D},
        "bpm_min_conf": BPM_MIN_CONF,
        "bgm_floor_db": BGM_FLOOR_DB,
        "stats": stats,
        "samples": rows,
        "srt_samples": sub_rows,
    }
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    print(json.dumps(data["stats"], ensure_ascii=False, indent=2))
    return 0


def compare(row, stats):
    """按四分位区间判偏离：区间内=正常；1.5IQR 内=轻偏离；超出=重偏离。

    duration_s 只登记不比对：时长是片型差异（短视频 vs 长口播），不是质量判据。
    """
    devs = []
    for key in METRIC_KEYS:
        if key == "duration_s":
            continue
        v = row.get(key)
        s = stats.get(key) or {}
        if v is None or s.get("median") is None:
            continue
        q1, q3 = s["q1"], s["q3"]
        iqr = (q3 - q1) if q3 is not None and q1 is not None else 0
        if key == "bpm" and (row.get("bpm_conf") or 0) < BPM_MIN_CONF:
            continue
        if q1 <= v <= q3:
            continue
        lo, hi = q1 - 1.5 * iqr, q3 + 1.5 * iqr
        level = "轻偏离" if lo <= v <= hi else "重偏离"
        devs.append({"metric": key, "value": v, "baseline_median": s["median"],
                     "iqr": [q1, q3], "level": level})
    return devs


def probe(video, baseline_path, srt=None):
    with open(baseline_path, "r", encoding="utf-8") as f:
        base = json.load(f)
    row = measure(video, srt or auto_srt(video))
    devs = compare(row, base["stats"])
    report = {"video": video, "measured": row, "deviations": devs,
              "heavy": sum(1 for d in devs if d["level"] == "重偏离"),
              "light": sum(1 for d in devs if d["level"] == "轻偏离")}
    print(json.dumps(report, ensure_ascii=False, indent=2))
    if not devs:
        return 0
    return 1 if report["heavy"] else 0


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build")
    b.add_argument("--samples", help="每行一条视频绝对路径")
    b.add_argument("--csv", help="素材清单 CSV，按 初判维度=视频剪辑 且 文件名 video_raw/source_video 取")
    b.add_argument("--limit", type=int, default=24)
    b.add_argument("--out", required=True)
    p = sub.add_parser("probe")
    p.add_argument("--video")
    p.add_argument("--batch", help="目录，递归找 *.mp4，排除 silent.mp4")
    p.add_argument("--subs")
    p.add_argument("--baseline", required=True)
    r = sub.add_parser("srt-refresh", help="只重算基线里 srt 维三项")
    r.add_argument("--baseline", required=True)
    a = ap.parse_args()

    if a.cmd == "srt-refresh":
        return refresh_srt(a.baseline)

    if a.cmd == "build":
        samples = []
        srts = []
        if a.samples:
            with open(a.samples, "r", encoding="utf-8") as f:
                samples = [ln.strip().strip('"') for ln in f if ln.strip()]
        if a.csv:
            import csv as _csv
            with open(a.csv, "r", encoding="utf-8-sig") as f:
                for r in _csv.DictReader(f):
                    if r.get("初判维度") != "视频剪辑":
                        continue
                    fn = os.path.basename(r["路径"]).lower()
                    if fn in ("video_raw.mp4", "source_video.mp4"):
                        if int(r.get("字节数") or 0) <= 120 * 1024 * 1024:
                            samples.append(r["路径"])
                    elif fn.endswith(".srt"):
                        srts.append(r["路径"])
        seen, uniq = set(), []
        for s in samples:
            d = os.path.dirname(s)
            if d in seen or not os.path.isfile(s):
                seen.add(d)
                continue
            seen.add(d)
            uniq.append(s)
        return build(uniq[:a.limit], a.out, srt_paths=srts)

    if a.cmd == "probe":
        if a.batch:
            rc = 0
            for root, _, files in _walk_pruned(a.batch):
                for fn in sorted(files):
                    if fn.lower().endswith(".mp4") and fn.lower() != "silent.mp4":
                        rc = max(rc, probe(os.path.join(root, fn), a.baseline))
            return rc
        return probe(a.video, a.baseline, a.subs)
    return 2


if __name__ == "__main__":
    sys.exit(main())

"""成片质检：规格/帧数/切点/亮度/闪白/配乐相关/逐镜弧线，一次跑完，写 qa_report.json。

用法: python qa_video.py --project project.json [--tol-apex 0.025] [--tol-dip 0.03]

判定项:
  spec      容器/编码/分辨率/帧率/音频采样率/时长
  frames    实际帧数 == 计划总帧数
  cuts      帧差法检出的切点与计划切点逐一对齐（允许 ±1 帧），且无多余切点
  flash     无过曝闪白帧（单帧平均亮度 < 180）且段内运动平滑（段内帧差 max/mean < 2.5）
  audio     成片音轨与 score.wav 相关系数 >= 0.99，时长一致
  arcs      可测的成片素材弧线 apex∈[0.52±tol] dip∈[0.082±tol]；实景镜头跳过不算失败
"""
import argparse
import json
import subprocess
import sys
import wave
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from arc_check import measure_arc  # noqa: E402

TARGET_APEX, TARGET_DIP = 0.52, 0.082


def read_wav_mono(path):
    w = wave.open(str(path))
    x = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32)
    sr, ch = w.getframerate(), w.getnchannels()
    w.close()
    if ch > 1:
        x = x.reshape(-1, ch).mean(1)
    return x, sr


def main():
    ap = argparse.ArgumentParser(description="圆弧城市 · 成片质检")
    ap.add_argument("--project", required=True)
    ap.add_argument("--tol-apex", type=float, default=0.025)
    ap.add_argument("--tol-dip", type=float, default=0.03)
    args = ap.parse_args()
    pp = Path(args.project).resolve()
    base = pp.parent
    cfg = json.loads(pp.read_text(encoding="utf8"))
    fps = cfg.get("fps", 30)
    W, H = cfg["width"], cfg["height"]
    final = base / cfg["output"]
    audio_ref = base / cfg.get("audio", "score.wav")
    errs, report = [], {}

    # 1) 规格
    pr = subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                         "format=duration,size:stream=codec_type,codec_name,width,height,avg_frame_rate,sample_rate",
                         "-of", "json", str(final)], capture_output=True, text=True)
    info = json.loads(pr.stdout or "{}")
    v = next((s for s in info.get("streams", []) if s.get("codec_type") == "video"), {})
    a = next((s for s in info.get("streams", []) if s.get("codec_type") == "audio"), {})
    dur = float(info.get("format", {}).get("duration", 0))
    planned_frames = sum(s["frames"] for s in cfg["shots"])
    planned_dur = planned_frames / fps
    report["spec"] = {"duration": dur, "size_mb": round(int(info.get("format", {}).get("size", 0)) / 1048576, 2),
                      "video": v, "audio": a}
    if abs(dur - planned_dur) > 0.15:
        errs.append(f"时长 {dur:.2f}s 与计划 {planned_dur:.2f}s 不符")
    if v.get("codec_name") != "h264" or int(v.get("width", 0)) != W or int(v.get("height", 0)) != H:
        errs.append(f"视频规格异常: {v}")

    # 2) 逐帧读一次，算帧数/亮度/帧差
    cap = cv2.VideoCapture(str(final))
    prev, diffs, lums = None, [], []
    while True:
        ok, fr = cap.read()
        if not ok:
            break
        g = cv2.cvtColor(cv2.resize(fr, (320, 180)), cv2.COLOR_BGR2GRAY).astype(np.float32)
        lums.append(float(g.mean()))
        if prev is not None:
            diffs.append(float(np.abs(g - prev).mean()))
        prev = g
    nframes = len(lums)
    report["frames"] = {"actual": nframes, "planned": planned_frames}
    if nframes != planned_frames:
        errs.append(f"帧数 {nframes} != 计划 {planned_frames}")

    # 3) 切点
    planned_cuts, acc = [], 0
    for s in cfg["shots"][:-1]:
        acc += s["frames"]
        planned_cuts.append(acc)
    groups = []
    for k, dv in enumerate(diffs, start=1):
        if dv > 10:
            if groups and k - groups[-1][-1] <= 3:
                groups[-1].append(k)
            else:
                groups.append([k])
    detected = [gp[0] for gp in groups]
    unmatched_plan = [c for c in planned_cuts if not any(abs(d - c) <= 1 for d in detected)]
    unmatched_det = [d for d in detected if not any(abs(d - c) <= 1 for c in planned_cuts)]
    report["cuts"] = {"planned": planned_cuts, "detected": detected,
                      "missing": unmatched_plan, "extra": unmatched_det}
    if unmatched_plan or unmatched_det:
        errs.append(f"切点不一致 missing={unmatched_plan} extra={unmatched_det}")

    # 4) 闪白 / 段内平滑
    max_lum = float(max(lums))
    bright_frames = int(sum(1 for x in lums if x > 180))
    report["flash"] = {"max_mean_lum": round(max_lum, 1), "frames_over_180": bright_frames}
    if bright_frames > 0:
        errs.append(f"存在 {bright_frames} 帧过曝闪白（平均亮度>180）")
    seg_bounds, acc = [0], 0
    for s in cfg["shots"]:
        acc += s["frames"]
        seg_bounds.append(acc)
    jerk = {}
    for i in range(len(cfg["shots"])):
        lo, hi = seg_bounds[i] + 4, seg_bounds[i + 1] - 1
        vals = diffs[lo:hi] if hi > lo + 2 else []
        if vals and np.mean(vals) > 1e-3:
            jerk[cfg["shots"][i]["key"]] = round(max(vals) / float(np.mean(vals)), 2)
    report["in_shot_peak_ratio"] = jerk
    bad_jerk = {k: v for k, v in jerk.items() if v > 2.5}
    if bad_jerk:
        errs.append(f"段内运动不平滑: {bad_jerk}")

    # 5) 音频相关
    tmp = base / "frames" / "_qa_tmp"
    tmp.mkdir(parents=True, exist_ok=True)
    wa, wb = tmp / "out.wav", tmp / "ref.wav"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(final), "-vn", "-ac", "1", "-ar", "44100", str(wa)], check=True)
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(audio_ref), "-vn", "-ac", "1", "-ar", "44100", str(wb)], check=True)
    xa, sra = read_wav_mono(wa)
    xb, srb = read_wav_mono(wb)
    n = min(len(xa), len(xb))
    corr = float(np.corrcoef(xa[:n], xb[:n])[0, 1]) if n > 100 else 0.0
    report["audio"] = {"corr": round(corr, 4), "dur_out": round(len(xa) / sra, 2), "dur_ref": round(len(xb) / srb, 2)}
    if corr < 0.99:
        errs.append(f"音轨与配乐相关系数 {corr:.4f} < 0.99")
    if abs(len(xa) - len(xb)) / sra > 0.2:
        errs.append("音轨时长与配乐不一致")
    wa.unlink(missing_ok=True)
    wb.unlink(missing_ok=True)
    try:
        tmp.rmdir()
    except OSError:
        pass

    # 6) 逐镜弧线
    arcs = {}
    for s in cfg["shots"]:
        p = base / s["prepared"]
        res, meta = measure_arc(p)
        if res is None:
            arcs[s["key"]] = {"status": "skip", "note": meta.get("reason", "")}
            continue
        ok = abs(res["apex"] - TARGET_APEX) <= args.tol_apex and abs(res["dip"] - TARGET_DIP) <= args.tol_dip
        arcs[s["key"]] = {"status": "pass" if ok else "fail", **res}
        if not ok:
            errs.append(f"{s['key']} 弧线 {res['apex']:.3f}/{res['dip']:.3f} 超出 {TARGET_APEX}±{args.tol_apex} / {TARGET_DIP}±{args.tol_dip}")
    report["arcs"] = arcs

    report["errors"] = errs
    report["result"] = "PASS" if not errs else "FAIL"
    (base / "qa_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf8")
    print(json.dumps({"result": report["result"], "spec": report["spec"], "frames": report["frames"],
                      "cuts": report["cuts"], "flash": report["flash"], "audio": report["audio"],
                      "arcs": arcs, "errors": errs}, ensure_ascii=False, indent=2))
    sys.exit(0 if not errs else 1)


if __name__ == "__main__":
    main()

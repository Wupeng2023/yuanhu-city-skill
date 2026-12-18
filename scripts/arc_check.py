"""弧线体检：把画面里“球面顶边”拟合成抛物线 y = apex + dip*(2x-1)^2，判断是否符合“圆弧城市”标准。

用法:
  python arc_check.py <图片...> [--apex 0.52] [--dip 0.082] [--tol-apex 0.025] [--tol-dip 0.03] [--json out.json]

原理:
  1) 取上方 0-15% 的中位亮度当背景 bg，取 45-85% 的中位亮度当主体 obj；
  2) 若 |obj-bg| 过小（实景镜头、无球面留白），判定为不可测并跳过，不算失败；
  3) 否则取 (bg+obj)/2 为阈值，逐列从 y=18% 向下找第一次连续 4 行越界的位置当弧线；
  4) 鲁棒最小二乘拟合抛物线并剔除离群列，输出 apex / dip / 内点数 / rms。
复用: measure_arc(path) 供 align_arc.py / qa_video.py 导入。
"""
import argparse
import json
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

TARGET_APEX = 0.52
TARGET_DIP = 0.082


def measure_arc(path, thr=None, y_start=0.18, ncols=48):
    """返回 (result, meta)。result 为 None 表示不可测；否则 dict(apex,dip,inliers,rms,up,bg,obj)。"""
    a = np.asarray(Image.open(path).convert("RGB"), np.float32)
    h, w = a.shape[:2]
    lum = a @ np.array([0.299, 0.587, 0.114], np.float32)
    lum = cv2.GaussianBlur(lum, (0, 0), 2.5)
    bg = float(np.median(lum[: int(0.15 * h)]))
    obj = float(np.median(lum[int(0.45 * h): int(0.85 * h)]))
    if thr is None:
        if abs(obj - bg) < 6:
            return None, {"reason": f"背景/主体亮度差过小(bg={bg:.0f}, obj={obj:.0f})，按实景镜头跳过"}
        up = obj > bg
        thr = (bg + obj) / 2.0
    else:
        up = obj >= bg
    ys0 = int(y_start * h)
    xs, ys = [], []
    for c in np.linspace(0.03, 0.97, ncols):
        xi = int(round(c * w))
        col = lum[ys0:, xi]
        is_bg_at_start = (col[0] < thr) if up else (col[0] > thr)
        if not is_bg_at_start:
            continue  # 起始行已经不是背景（主体顶到更高处），该列不可用
        m = (col > thr) if up else (col < thr)
        run = 0
        hit = None
        for k, v in enumerate(m):
            run = run + 1 if v else 0
            if run >= 4:
                hit = k - 3
                break
        if hit is not None and hit > 2:
            xs.append(c)
            ys.append((ys0 + hit) / h)
    if len(xs) < 8:
        return None, {"reason": f"有效列不足({len(xs)})，无法拟合弧线"}
    xs = np.array(xs)
    ys = np.array(ys)
    coef = None
    for _ in range(6):
        A = np.vstack([np.ones_like(xs), (2 * xs - 1) ** 2]).T
        coef, *_ = np.linalg.lstsq(A, ys, rcond=None)
        res = np.abs(ys - A @ coef)
        keep = res < max(0.006, np.percentile(res, 72))
        if keep.sum() < 8:
            break
        xs, ys = xs[keep], ys[keep]
    apex, dip = float(coef[0]), float(coef[1])
    inl = len(xs)
    rms = float(np.sqrt(np.mean((ys - (apex + dip * (2 * xs - 1) ** 2)) ** 2)))
    # 球面弧合法区间：弧顶在中部偏下、明显弯曲（太平/贴顶的实景检测结果一律视作不可测）
    if inl < 12 or rms > 0.012 or not (0.36 <= apex <= 0.82) or not (0.02 <= dip <= 0.35):
        return None, {"reason": f"拟合不可靠或非球面弧(apex={apex:.3f} dip={dip:.3f} n={inl} rms={rms:.4f})，按实景/复杂镜头跳过"}
    return {"apex": round(apex, 3), "dip": round(dip, 3), "inliers": inl, "rms": round(rms, 4),
            "up": bool(up), "bg": round(bg, 1), "obj": round(obj, 1)}, {}


def check_one(path, apex_t=TARGET_APEX, dip_t=TARGET_DIP, tol_apex=0.025, tol_dip=0.03):
    res, meta = measure_arc(path)
    if res is None:
        return {"file": str(path), "status": "skip", "note": meta.get("reason", "")}
    ok = abs(res["apex"] - apex_t) <= tol_apex and abs(res["dip"] - dip_t) <= tol_dip
    return {"file": str(path), "status": "pass" if ok else "fail", "target_apex": apex_t,
            "target_dip": dip_t, **res}


def main():
    ap = argparse.ArgumentParser(description="圆弧城市 · 弧线体检")
    ap.add_argument("images", nargs="+")
    ap.add_argument("--apex", type=float, default=TARGET_APEX)
    ap.add_argument("--dip", type=float, default=TARGET_DIP)
    ap.add_argument("--tol-apex", type=float, default=0.025)
    ap.add_argument("--tol-dip", type=float, default=0.03)
    ap.add_argument("--json", default="")
    args = ap.parse_args()
    rows, bad = [], 0
    for p in args.images:
        r = check_one(p, args.apex, args.dip, args.tol_apex, args.tol_dip)
        rows.append(r)
        if r["status"] == "skip":
            print(f"[skip] {Path(p).name:24s} {r['note']}")
        else:
            print(f"[{r['status']:4s}] {Path(p).name:24s} apex={r['apex']:.3f} dip={r['dip']:.3f} "
                  f"n={r['inliers']:2d} rms={r['rms']:.4f}  target={args.apex:.3f}/{args.dip:.3f}")
            if r["status"] == "fail":
                bad += 1
    if args.json:
        Path(args.json).write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf8")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()

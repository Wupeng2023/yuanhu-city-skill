"""弧线对齐：用 remap 把球面镜头的弧线几何校正到目标抛物线（默认 apex=0.52, dip=0.082）。

用法:
  python align_arc.py --src in.png --dst out.png [--apex 0.52 --dip 0.082]
                      [--src-apex 0.46 --src-dip 0.11] [--mode band|rigid|uniform] [--band 0.30]

模式:
  band    (默认) 弧线上方平滑位移、底部 band 比例内位移归零，适合“弧度太鼓/太平”的校正，形变最小。
  rigid   上半部整体刚性平移、仅最底部 band 比例内纵向缓释；适合“弧线位置偏低、建筑群要整体上提”，
          地标主体(如塔、屋顶)比例不变形。band 默认 0.33。
  uniform 弧线上方线性压缩留白、下方整体纵向拉伸；适合小幅上下微调，幅度大时主体会被拉高/压扁。

要点:
  dy = y_src - y_tgt（正=内容上移），map_y = y + dy*w；位移场沿 x 做 41px 均值平滑防纵纹。
  源弧默认自动检测（arc_check.measure_arc），检测不可靠时必须手动传 --src-apex/--src-dip。
"""
import argparse
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
from arc_check import measure_arc  # noqa: E402


def build_map(h, w, a_s, d_s, a_t, d_t, mode="band", band=0.30):
    u = np.linspace(0, 1, w, dtype=np.float32)
    quad = (2 * u - 1) ** 2
    y_src = (a_s + d_s * quad) * h
    y_tgt = (a_t + d_t * quad) * h
    dy = (y_src - y_tgt).astype(np.float32)
    k = 41
    dy = np.convolve(np.pad(dy, (k // 2, k // 2), mode="edge"), np.ones(k) / k, mode="valid")
    yy = np.arange(h, dtype=np.float32)[:, None]
    if mode == "rigid":
        wgt = np.clip((h - 1.0 - yy) / max(band * h, 1.0), 0.0, 1.0)
    elif mode == "uniform":
        wt = np.clip(yy / np.maximum(y_tgt[None, :], 1.0), 0.0, 1.0)
        wl = np.clip((h - 1.0 - yy) / np.maximum(h - 1.0 - y_tgt[None, :], 1.0), 0.0, 1.0)
        wgt = np.where(yy < y_tgt[None, :], wt, wl)
    else:  # band
        wt = np.clip(yy / np.maximum(y_tgt[None, :], 1.0), 0.0, 1.0)
        wt = wt * wt * (3 - 2 * wt)
        wb = np.clip((h - 1.0 - yy) / max(band * h, 1.0), 0.0, 1.0)
        wb = wb * wb * (3 - 2 * wb)
        wgt = wt * wb
    my = np.clip(yy + dy[None, :] * wgt, 0, h - 1).astype(np.float32)
    mx = np.tile(np.arange(w, dtype=np.float32), (h, 1))
    return mx, my


def align(src, dst, a_t, d_t, a_s=None, d_s=None, mode="band", band=0.30, iters=2):
    cur = np.asarray(Image.open(src).convert("RGB"))
    h, w = cur.shape[:2]
    cur_a, cur_d = a_s, d_s
    for it in range(max(1, iters)):
        if cur_a is None or cur_d is None:
            tmp_path = str(Path(dst).with_suffix(".measure.png"))
            Image.fromarray(cur).save(tmp_path)
            res, meta = measure_arc(tmp_path)
            Path(tmp_path).unlink(missing_ok=True)
            if res is None:
                raise SystemExit(f"无法自动检测源弧：{meta.get('reason')}；请手动传 --src-apex/--src-dip")
            cur_a, cur_d = res["apex"], res["dip"]
        print(f"  pass{it + 1} source arc: apex={cur_a:.3f} dip={cur_d:.3f} ({mode}, band={band}) -> target {a_t:.3f}/{d_t:.3f}")
        if abs(cur_a - a_t) <= 0.008 and abs(cur_d - d_t) <= 0.008 and it > 0:
            break
        mx, my = build_map(h, w, cur_a, cur_d, a_t, d_t, mode, band)
        cur = cv2.remap(cur, mx, my, cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
        Path(dst).parent.mkdir(parents=True, exist_ok=True)
        Image.fromarray(cur).save(dst)
        res2, meta2 = measure_arc(dst)
        if res2 is None:
            print(f"  pass{it + 1} result arc: 跳过复测（{meta2.get('reason')}）")
            cur_a = cur_d = None
            break
        print(f"  pass{it + 1} result arc: apex={res2['apex']:.3f} dip={res2['dip']:.3f} (inliers={res2['inliers']})")
        cur_a, cur_d = res2["apex"], res2["dip"]
    print("  saved", dst)
    return None if cur_a is None else {"apex": cur_a, "dip": cur_d}


def main():
    ap = argparse.ArgumentParser(description="圆弧城市 · 弧线对齐")
    ap.add_argument("--src", required=True)
    ap.add_argument("--dst", required=True)
    ap.add_argument("--apex", type=float, default=0.52)
    ap.add_argument("--dip", type=float, default=0.082)
    ap.add_argument("--src-apex", type=float, default=None)
    ap.add_argument("--src-dip", type=float, default=None)
    ap.add_argument("--mode", choices=["band", "rigid", "uniform"], default="band")
    ap.add_argument("--band", type=float, default=None, help="默认 band 模式 0.30，rigid 模式 0.33")
    ap.add_argument("--iters", type=int, default=2, help="迭代校正次数，默认 2（逐次逼近目标弧）")
    args = ap.parse_args()
    band = args.band if args.band is not None else (0.33 if args.mode == "rigid" else 0.30)
    align(args.src, args.dst, args.apex, args.dip, args.src_apex, args.src_dip, args.mode, band, args.iters)


if __name__ == "__main__":
    main()

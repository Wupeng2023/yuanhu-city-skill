"""成片素材处理：统一 1920×1080、微锐化+细颗粒质感、可选明暗交替（上暗下亮 / 上亮下暗）。

读取 project.json 的 shots：source(对齐后的原图) -> prepared(成片素材)。
规则:
  - 尺寸: 等比放大到铺满后居中裁切到 W×H（不拉伸变形）。
  - 质感: UnsharpMask(1.1, 20%, 3) + 与亮度相关的细颗粒（种子固定，可复现）。
  - 明暗: 默认按素材“自然极性”保留（顶35%亮度>105 判为上亮下暗，否则上暗下亮）——
    “明暗交替”应由选图/生图阶段规划（相邻镜头亮天空与深色留白交替），不要靠后期硬翻极性。
    shot.bright = "dark"|"bright"|"auto"：auto=自然；bright=若顶暗则提亮顶部(原 Xuzhou式 lift)，
    若已亮只轻压底部(×0.94)；dark=保持上暗下亮。
    project.brightness_alternate=true 时才强制奇偶交替（对顶暗图会 lift 成亮顶，可能影响弧线可测性，慎用）。
输出: prepared/<key>.png + prepared/report.json
"""
import argparse
import json
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageFilter

BRIGHT_TOP_CUTOFF = 105.0


def cover_resize(im, W, H):
    w, h = im.size
    if (w, h) != (W, H):
        s = max(W / w, H / h)
        nw, nh = max(W, int(round(w * s))), max(H, int(round(h * s)))
        im = im.resize((nw, nh), Image.LANCZOS)
        x0, y0 = (nw - W) // 2, (nh - H) // 2
        im = im.crop((x0, y0, x0 + W, y0 + H))
    return im


def add_texture(im):
    im = im.filter(ImageFilter.UnsharpMask(radius=1.1, percent=20, threshold=3))
    a = np.asarray(im, np.float64)
    lum = a @ np.array([0.299, 0.587, 0.114])
    g = np.random.default_rng(7 + int(lum.mean()) % 97).normal(0, 0.55, a.shape[:2]).astype(np.float32)
    g = cv2.GaussianBlur(g, (0, 0), 0.7) * (0.6 + 0.5 * (1 - lum / 255.0))
    return np.clip(a + g[..., None], 0, 255).astype(np.uint8)


def brighten_top(arr, amt=95):
    _h, _w = arr.shape[:2]
    y = np.arange(_h)[:, None].astype(np.float32)
    wgt = np.clip(1.0 - y / (0.58 * _h), 0, 1) ** 0.8
    out = arr.astype(np.float32) + (amt * wgt)[..., None] * np.array([1.0, 0.96, 0.88], np.float32)
    out[(y > 0.60 * _h).repeat(_w, axis=1)] *= 0.88
    return np.clip(out, 0, 255).astype(np.uint8)


def darken_bottom(arr, k=0.93):
    _h, _w = arr.shape[:2]
    y = np.arange(_h)[:, None]
    out = arr.astype(np.float32)
    out[(y > 0.60 * _h).repeat(_w, axis=1)] *= k
    return np.clip(out, 0, 255).astype(np.uint8)


def main():
    ap = argparse.ArgumentParser(description="圆弧城市 · 成片素材处理")
    ap.add_argument("--project", required=True)
    args = ap.parse_args()
    pp = Path(args.project).resolve()
    base = pp.parent
    cfg = json.loads(pp.read_text(encoding="utf8"))
    W, H = cfg.get("width", 1920), cfg.get("height", 1080)
    alt = cfg.get("brightness_alternate", False)
    report = {}
    for i, sh in enumerate(cfg["shots"]):
        key = sh["key"]
        src = base / sh.get("source", f"aligned/{key}.png")
        dst = base / sh.get("prepared", f"prepared/{key}.png")
        dst.parent.mkdir(parents=True, exist_ok=True)
        im = cover_resize(Image.open(src).convert("RGB"), W, H)
        arr = add_texture(im)
        want = sh.get("bright", "auto")
        if alt and want == "auto":
            want = "bright" if i % 2 == 1 else "dark"
        top_mean = float((arr[: int(0.35 * H)] @ np.array([0.299, 0.587, 0.114])).mean())
        natural = "bright" if top_mean > BRIGHT_TOP_CUTOFF else "dark"
        if want == "auto":
            want = natural
        if want == "bright":
            if top_mean > BRIGHT_TOP_CUTOFF:
                arr = darken_bottom(arr, 0.94)
                mode = "上亮下暗(自然,压底)"
            else:
                arr = brighten_top(arr)
                mode = "上亮下暗(提亮顶部)"
        else:
            mode = "上暗下亮(自然)" if top_mean <= BRIGHT_TOP_CUTOFF else "上暗下亮(原图偏亮保持)"
        Image.fromarray(arr).save(dst)
        lum = arr @ np.array([0.299, 0.587, 0.114])
        up = float(lum[: int(0.40 * H)].mean())
        dn = float(lum[int(0.60 * H):].mean())
        report[key] = {"mode": mode, "top": round(up, 1), "bottom": round(dn, 1), "diff": round(up - dn, 1),
                       "prepared": str(dst)}
        print(f"{key:6s} {mode:20s} 上{up:5.1f} 下{dn:5.1f} 差{up-dn:+6.1f}")
    (base / "prepared" / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf8")
    print("done ->", base / "prepared")


if __name__ == "__main__":
    main()

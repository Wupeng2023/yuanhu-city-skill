"""成片渲染：读取 project.json，硬切+每镜平滑缓推+毛笔标题+程序化配乐，输出 mp4 与 0.5s 节拍总览图。

用法: python build_video.py --project project.json [--quick]

特性:
  - 1920×1080 / 30fps（可配），H.264 CRF15 + AAC 192k 48kHz，时长严格等于 project 总帧数。
  - 标题：中文毛笔楷书（Ma Shan Zheng，OFL）+ 衬线英文大写，加宽字距居中；按镜头上方 35% 亮度
    自动切浅字/深字（cutoff=105）；cy 默认 276px（弧顶 0.52H 上方留白中部），可按镜头单独指定。
  - 缓推：每镜 z 从 z0 线性到 z1，锚点固定在弧顶 (0.5W, apex*H)，弧顶与上方留白不漂移；dx 可做横移取景。
  - 转场：默认纯硬切（不闪白）；如需白闪，project 加 "flash": [[0.5,0.16]]。
  - 输出：project.output 视频 + project.overview 总览图（同时写 frames/ 抽帧快照可选）。
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

SCRIPT_DIR = Path(__file__).resolve().parent
SKILL_DIR = SCRIPT_DIR.parent


def resolve_font(path_str, fallbacks):
    for cand in [path_str] + fallbacks:
        if cand and Path(cand).exists():
            return str(cand)
    raise SystemExit(f"找不到字体: {path_str}")


def load_prepared(path, W, H):
    im = Image.open(path).convert("RGB")
    if im.size != (W, H):
        s = max(W / im.size[0], H / im.size[1])
        nw, nh = int(round(im.size[0] * s)), int(round(im.size[1] * s))
        im = im.resize((nw, nh), Image.LANCZOS).crop(((nw - W) // 2, (nh - H) // 2,
                                                     (nw - W) // 2 + W, (nh - H) // 2 + H))
    return np.asarray(im)


def add_texture(im):  # 仅当 prepared 不存在时兜底使用
    im = im.filter(ImageFilter.UnsharpMask(radius=1.1, percent=20, threshold=3))
    return np.asarray(im)


def _tracked_width(d, text, font, tracking):
    return sum(d.textlength(ch, font=font) for ch in text) + tracking * max(len(text) - 1, 0)


def make_title(cn, en, cy, bglum, W, H, tc):
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    col = tuple(tc["color_bright_bg"]) + (255,) if bglum > tc["bright_cutoff"] else tuple(tc["color_dark_bg"]) + (255,)
    f_cn = ImageFont.truetype(tc["font_cn"], tc["cn_size"])
    f_en = ImageFont.truetype(tc["font_serif"], tc["en_size"])
    if cn:
        ref_bb = d.textbbox((0, 0), "青", font=f_cn)
        x = (W - _tracked_width(d, cn, f_cn, tc["cn_tracking"])) / 2
        for ch in cn:
            d.text((x, cy - ref_bb[1]), ch, font=f_cn, fill=col)
            x += d.textlength(ch, font=f_cn) + tc["cn_tracking"]
    if en:
        x = (W - _tracked_width(d, en, f_en, tc["en_tracking"])) / 2
        for ch in en:
            d.text((x, cy + 86), ch, font=f_en, fill=col)
            x += d.textlength(ch, font=f_en) + tc["en_tracking"]
    return np.asarray(layer, np.float32), layer.getbbox()


def composite_title(arr, tarr, bb):
    if not bb:
        return
    x0, y0, x1, y1 = bb
    a = tarr[y0:y1, x0:x1, 3:4] / 255.0
    reg = arr[y0:y1, x0:x1].astype(np.float32)
    arr[y0:y1, x0:x1] = np.clip(reg * (1 - a) + tarr[y0:y1, x0:x1, :3] * a, 0, 255).astype(np.uint8)


def main():
    ap = argparse.ArgumentParser(description="圆弧城市 · 成片渲染")
    ap.add_argument("--project", required=True)
    ap.add_argument("--quick", action="store_true", help="只渲染 1 秒片段快速看标题/缓推效果")
    args = ap.parse_args()

    pp = Path(args.project).resolve()
    base = pp.parent
    cfg = json.loads(pp.read_text(encoding="utf8"))
    W, H, FPS = cfg.get("width", 1920), cfg.get("height", 1080), cfg.get("fps", 30)
    apex_y = float(cfg.get("arc", {}).get("apex", 0.52)) * H
    tc = cfg["title"]
    tc["font_cn"] = resolve_font(tc["font_cn"], [str(SKILL_DIR / "assets" / "fonts" / "MaShanZheng-Regular.ttf")])
    tc["font_serif"] = resolve_font(tc["font_serif"], ["C:/Windows/Fonts/times.ttf", "C:/Windows/Fonts/georgia.ttf",
                                                       "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf"])
    FLASH = cfg.get("flash", [])
    shots = cfg["shots"]
    total = sum(s["frames"] for s in shots)
    if args.quick:
        shots = shots[:1]
        total = 30

    print("loading prepared shots...")
    bases, bglum = {}, {}
    for s in shots:
        p = base / s["prepared"]
        if not p.exists():
            raise SystemExit(f"缺少处理后的素材 {p}，请先运行 prepare_shots.py --project {pp}")
        arr = load_prepared(p, W, H)
        bases[s["key"]] = arr
        bglum[s["key"]] = float((arr[: int(0.35 * H)] @ np.array([0.299, 0.587, 0.114])).mean())
    print("  top-35% lum:", {k: round(v, 1) for k, v in bglum.items()})

    titles = {}
    for s in shots:
        k = (s["key"], s["title_cn"], s["title_en"], s["cy"])
        if k not in titles:
            titles[k] = make_title(s["title_cn"], s["title_en"], s["cy"], bglum[s["key"]], W, H, tc)

    def zoom_frame(key, z, dx):
        sx = W / 2 + (np.arange(W, dtype=np.float32)[None, :] - W / 2) / z + dx
        sy = apex_y + (np.arange(H, dtype=np.float32)[:, None] - apex_y) / z
        mx = np.ascontiguousarray(np.broadcast_to(sx, (H, W)))
        my = np.ascontiguousarray(np.broadcast_to(sy, (H, W)))
        return cv2.remap(bases[key], mx, my, cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)

    out_dir = base / "frames"
    out_dir.mkdir(exist_ok=True)
    video = out_dir / "video_noaudio.mp4"
    cmd = ["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
           "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-an", "-c:v", "libx264",
           "-preset", "medium", "-crf", "15", "-pix_fmt", "yuv420p", str(video)]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)

    seg_starts, g = [], 0
    snap_every = max(1, int(round(0.5 * FPS)))
    snaps = {}
    for si, s in enumerate(shots):
        seg_starts.append(g)
        key = s["key"]
        tarr, tbb = titles[(key, s["title_cn"], s["title_en"], s["cy"])]
        z0, z1, dx, nf = float(s["z0"]), float(s["z1"]), float(s.get("dx", 0)), int(s["frames"])
        for idx in range(nf):
            lt = idx / max(nf - 1, 1)
            arr = zoom_frame(key, z0 + (z1 - z0) * lt, dx)
            composite_title(arr, tarr, tbb)
            if FLASH and si > 0 and idx < len(FLASH):
                inten = FLASH[idx]
                if inten > 0:
                    arr = np.clip(arr.astype(np.float32) * (1 - inten) + 255.0 * inten, 0, 255).astype(np.uint8)
            proc.stdin.write(arr.tobytes())
            if g % snap_every == 0:
                snaps[g] = arr.copy()
            g += 1
    proc.stdin.close()
    if proc.wait() != 0:
        raise SystemExit("ffmpeg 渲染失败")

    audio = base / cfg.get("audio", "score.wav")
    if not audio.exists():
        raise SystemExit(f"缺少配乐 {audio}，请先运行 compose_score.py")
    final = base / (cfg.get("output", f"out/{cfg.get('slug', 'city')}-yuanhu.mp4"))
    final.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(video), "-i", str(audio),
                    "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy", "-c:a", "aac",
                    "-b:a", "192k", "-t", f"{total / FPS:.3f}", "-movflags", "+faststart", str(final)], check=True)
    print("final:", final)
    print("seg starts:", [(f, round(f / FPS, 2)) for f in seg_starts])

    if not args.quick:
        # 0.5s 节拍总览
        cols = cfg.get("overview_cols", 8)
        n = len(snaps)
        rows = (n + cols - 1) // cols
        tw, th, lb = 240, 135, 16
        sheet = Image.new("RGB", (cols * tw, rows * (th + lb)), (14, 16, 20))
        d = ImageDraw.Draw(sheet)
        try:
            F = ImageFont.truetype("C:/Windows/Fonts/Deng.ttf", 13)
        except Exception:
            try:
                F = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 13)
            except Exception:
                F = ImageFont.load_default()
        for idx, t in enumerate(sorted(snaps)):
            x, y = (idx % cols) * tw, (idx // cols) * (th + lb)
            sheet.paste(Image.fromarray(snaps[t]).resize((tw, th), Image.LANCZOS), (x, y + lb))
            d.text((x + 4, y + 1), f"{t / FPS:4.1f}s", font=F, fill=(140, 230, 200))
        ov = base / cfg.get("overview", f"out/{cfg.get('slug', 'city')}-yuanhu-overview.png")
        ov.parent.mkdir(parents=True, exist_ok=True)
        sheet.save(ov)
        print("overview:", ov, sheet.size)


if __name__ == "__main__":
    main()

"""把 city_profile.json 变成可执行的时间线 project.json。

规则（“圆弧城市”节奏）:
  - 时长由 profile.duration_sec 决定（建议 20–40s），总帧数 = round(duration_sec * fps)。
  - 角色 role: opening(开场, 默认前2个) / body(主体) / ending(收尾, 默认最后1个)。
  - 开场镜 1.15s / 0.95s；收尾镜 4.0s；主体每镜均分剩余时长，每镜 2.0–3.0s 为宜。
  - 每镜一次平滑缓推：z 从 1.0 线性到 zoom_end（开场默认 1.03，主体默认 1.28，收尾默认 1.04），
    缩放锚点=弧顶 (0.5W, arc.apex*H)，弧顶位置不动、上方留白保留；全程硬切不闪白。
  - 标题：title_cn / title_en 画在 arc 上方留白中部（默认 cy=276px），亮度自适应深浅字；
    地标可单独给 cy（如塔尖高时把标题上移）。

用法: python make_timeline.py --profile city_profile.json --prepared prepared --out project.json
"""
import argparse
import json
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
FONT_CN = str(SCRIPT_DIR.parent / "assets" / "fonts" / "MaShanZheng-Regular.ttf")

SERIF_CANDIDATES = ["C:/Windows/Fonts/times.ttf", "C:/Windows/Fonts/georgia.ttf",
                    "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf",
                    "/usr/share/fonts/truetype/liberation/LiberationSerif-Regular.ttf",
                    "/System/Library/Fonts/Times.ttc"]
OPEN_FRAMES = [1.15, 0.95]   # 开场两镜秒数（依次）
END_SEC = 4.0
OP_ZOOM = 1.03
BODY_ZOOM = 1.28
END_ZOOM = 1.04


def first_existing(paths):
    for p in paths:
        if Path(p).exists():
            return p
    return paths[0]


def main():
    ap = argparse.ArgumentParser(description="圆弧城市 · 生成时间线 project.json")
    ap.add_argument("--profile", required=True)
    ap.add_argument("--prepared", default="prepared", help="成片素材目录（或 project.json 同级的相对名）")
    ap.add_argument("--out", required=True)
    ap.add_argument("--fps", type=int, default=30)
    args = ap.parse_args()

    prof_path = Path(args.profile).resolve()
    prof = json.loads(prof_path.read_text(encoding="utf8"))
    out_path = Path(args.out).resolve()
    base = out_path.parent
    lm = prof["landmarks"]
    if len(lm) < 3:
        raise SystemExit("landmarks 至少 3 个（开场 2 + 收尾 1，建议 6–12 个）")

    # 角色划分
    roles = [x.get("role") for x in lm]
    if any(roles):
        for i, r in enumerate(roles):
            if not r:
                roles[i] = "body"
    else:
        roles = ["opening", "opening"] + ["body"] * (len(lm) - 3) + ["ending"]
    n_open = min(2, sum(1 for r in roles if r == "opening"))
    open_idx = [i for i, r in enumerate(roles) if r == "opening"][:n_open]
    end_idx = [i for i, r in enumerate(roles) if r == "ending"][-1:]
    if not end_idx:
        end_idx = [len(lm) - 1]
        roles[-1] = "ending"
    body_idx = [i for i in range(len(lm)) if i not in open_idx and i not in end_idx]

    fps = args.fps
    dur = float(prof.get("duration_sec", 24))
    total = int(round(dur * fps))
    open_frames = [int(round(OPEN_FRAMES[k] * fps)) for k in range(n_open)]
    end_frames = int(round(END_SEC * fps))
    body_total = total - sum(open_frames) - end_frames
    if body_total < len(body_idx) * 30:
        raise SystemExit(f"时长不够：主体仅剩 {body_total} 帧给 {len(body_idx)} 个地标（每镜至少约 1.0s）")

    frames = {}
    for k, i in enumerate(open_idx):
        frames[i] = open_frames[k]
    frames[end_idx[0]] = end_frames
    q, r = divmod(body_total, max(len(body_idx), 1))
    for k, i in enumerate(body_idx):
        frames[i] = q + (1 if k < r else 0)

    shots = []
    for i, item in enumerate(lm):
        role = roles[i]
        if role == "opening":
            z1 = float(item.get("zoom_end", OP_ZOOM))
        elif role == "ending":
            z1 = float(item.get("zoom_end", END_ZOOM))
        else:
            z1 = float(item.get("zoom_end", BODY_ZOOM))
        key = item["key"]
        src = base / item.get("source", f"aligned/{key}.png")
        shots.append({
            "key": key,
            "source": str(src.relative_to(base)) if src.is_relative_to(base) else str(src),
            "prepared": f"prepared/{key}.png",
            "title_cn": item.get("title_cn") or item.get("cn") or key,
            "title_en": item.get("title_en") or item.get("en") or "",
            "role": role,
            "frames": frames[i],
            "z0": 1.0, "z1": z1, "dx": 0,
            "cy": item.get("cy", 276),
            "energy": item.get("energy", None),
            "bright": item.get("bright", "auto"),
        })

    arc = prof.get("arc", {})
    cyan = [s["frames"] for s in shots]
    proj = {
        "city": prof.get("city", ""),
        "slug": prof.get("slug", "city"),
        "fps": fps, "width": 1920, "height": 1080,
        "arc": {"apex": float(arc.get("apex", 0.52)), "dip": float(arc.get("dip", 0.082))},
        "title": {
            "font_cn": FONT_CN,
            "font_serif": first_existing(SERIF_CANDIDATES),
            "cn_size": 72, "cn_tracking": 18,
            "en_size": 30, "en_tracking": 6,
            "default_cy": 276, "bright_cutoff": 105,
            "color_dark_bg": [250, 247, 240],
            "color_bright_bg": [26, 24, 22],
        },
        "brightness_alternate": bool(prof.get("brightness_alternate", False)),
        "shots": shots,
        "audio": "score.wav",
        "output": f"out/{prof.get('slug', 'city')}-yuanhu.mp4",
        "overview": f"out/{prof.get('slug', 'city')}-yuanhu-overview.png",
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(proj, ensure_ascii=False, indent=2) + "\n", encoding="utf8")

    print(f"timeline: {len(shots)} shots, {sum(cyan)}f = {sum(cyan)/fps:.2f}s @ {fps}fps")
    t = 0.0
    for s in shots:
        print(f"  {t:5.2f}s  {s['key']:8s} {s['role']:8s} {s['frames']:3d}f  z 1.00->{s['z1']:.2f}  {s['title_cn']}")
        t += s["frames"] / fps
    print("saved", out_path)


if __name__ == "__main__":
    main()

"""初始化一个城市项目目录：python init_city.py --city 徐州 --slug xuzhou [--out <目录>] [--duration 20]

生成的目录结构:
  <out>/city_profile.json   城市档案（待填/待补全：地标、气质、色彩、音乐）
  <out>/refs/               生图原图（球面弧初稿，来自 Agent 生图工具 / gen_image.py）
  <out>/photos/             可选：用户已有实拍照片（直接可用）
  <out>/aligned/            对齐到 0.52/0.082 的 1920×1080 中间图
  <out>/prepared/           prepare_shots.py 输出的成片素材
  <out>/score.wav           compose_score.py 输出的原创配乐
  <out>/project.json        make_timeline.py 生成的时间线
  <out>/out/                最终 mp4 + overview
"""
import argparse
import json
from pathlib import Path


def main():
    ap = argparse.ArgumentParser(description="圆弧城市 · 新建城市项目")
    ap.add_argument("--city", required=True)
    ap.add_argument("--slug", required=True)
    ap.add_argument("--out", default="")
    ap.add_argument("--duration", type=float, default=24.0)
    args = ap.parse_args()
    out = Path(args.out).resolve() if args.out else (Path.cwd() / f"{args.slug}-yuanhu").resolve()
    for d in ["refs", "photos", "aligned", "prepared", "frames", "out"]:
        (out / d).mkdir(parents=True, exist_ok=True)
    prof = out / "city_profile.json"
    if not prof.exists():
        skeleton = {
            "city": args.city, "slug": args.slug, "duration_sec": args.duration,
            "arc": {"apex": 0.52, "dip": 0.082},
            "city_brief": "",
            "landmarks": [
                {"key": "地标1", "title_cn": "", "title_en": "", "role": "opening",
                 "visual": "", "prompt": "", "source": "refs/地标1.png", "zoom_end": 1.03, "energy": 0.42},
                {"key": "地标2", "title_cn": "", "title_en": "", "role": "opening",
                 "visual": "", "prompt": "", "source": "refs/地标2.png", "zoom_end": 1.03, "energy": 0.48},
                {"key": "地标3", "title_cn": "", "title_en": "", "role": "body",
                 "visual": "", "prompt": "", "source": "refs/地标3.png", "zoom_end": 1.28, "energy": 0.6},
                {"key": "地标4", "title_cn": "", "title_en": "", "role": "body",
                 "visual": "", "prompt": "", "source": "refs/地标4.png", "zoom_end": 1.28, "energy": 0.65},
                {"key": "地标5", "title_cn": "", "title_en": "", "role": "ending",
                 "visual": "", "prompt": "", "source": "refs/地标5.png", "zoom_end": 1.04, "energy": 0.9},
            ],
            "music": {"style": "guofeng", "mood": "", "intensity": 0.7},
        }
        prof.write_text(json.dumps(skeleton, ensure_ascii=False, indent=2) + "\n", encoding="utf8")
    print("project dir:", out)
    print("next: fill city_profile.json -> generate/collect images -> arc_check/align_arc -> prepare_shots")
    print("      -> make_timeline -> compose_score -> build_video -> qa_video")


if __name__ == "__main__":
    main()

"""可选：调用你自己配置的大模型 API，把一个城市名变成 city_profile.json（地标清单 + 生图提示词 + 音乐方向）。

不配置也能用：直接由 WorkBuddy 的模型按 references/city-research.md 写出 city_profile.json 即可。
配置方式（任意 OpenAI 兼容 /chat/completions 端点）:
  set LLM_API_KEY=sk-xxx            (必需)
  set LLM_BASE_URL=https://api.openai.com/v1   (可选，默认官方；也可填火山方舟/通义/DeepSeek/OpenRouter/本地网关)
  set LLM_MODEL=gpt-4o-mini         (可选)

用法: python plan_city.py --city 徐州 --slug xuzhou --out <项目目录>/city_profile.json [--duration 26]
"""
import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

STYLE_DOC = {
    "guofeng": "编钟古韵：历史/古都/汉唐气质（钟、埙、筝、鼓）",
    "imperial": "帝都威仪：宏伟庄严（钟、大鼓、弦乐、人声）",
    "jiangnan": "丝竹水乡：温婉灵秀（筝、箫、木鱼）",
    "coastal": "海风开阔：海滨/现代港口（弦乐、号角、海浪、铃）",
    "snow": "雪域空灵：高原/雪域/边塞（水晶铃、人声、弦乐）",
    "modern": "现代都会：摩登都市/科技（电子脉冲、拨弦、鼓）",
}

PROMPT = """你是城市宣传片策划。为“{city}”规划一支 16:9 的“圆弧城市”短视频（巨大球面/弧面只露顶部平缓弧，弧顶 apex=0.52、dip=0.082）。
要求：
1. 时长 {duration} 秒，30fps；观众只看到地标/材质球面与上方留白，不要完整圆球。
2. landmarks 顺序即镜头顺序：第1-2个 role=opening（开场空间/地标，舒缓），中间 role=body（标志性地标或器物，每镜约2.3s），最后1个 role=ending（夜景/全景收束）。总数 {nlm} 个左右。
3. 每个地标给出：
   - key：短英文/拼音文件名（不含空格与中文标点，如 yunlong_lake）
   - title_cn：镜头字幕中文（2-6字，如“云龙湖”“千年窑火”）；title_en：全大写英文
   - visual：一句话描述画面题材（材质、地标、光线、主色）
   - prompt：中文生图提示词。必须包含：忠于真实的{city}元素+局部的地标/器物细节；画面下方是巨大球面缓弧铺满下半屏（单一材质/建筑/器物球面），弧线平缓（顶端位于画面约52%高处），画面上方35-45%为干净的天空或纯深色留白（用于压字幕）；不要完整球体、不要人物正面、不要文字水印、写实摄影质感、8K超清。
   - role：opening/body/ending 之一
   - zoom_end：缓推终点倍率（opening 1.03，body 1.24-1.30，ending 1.04）
   - energy：0..1 情绪强度（开场 0.4-0.5，主体 0.55-0.8，收尾 0.9）
   - 视野极低或塔尖过高的地标可加 "cy": 140（标题上移避让），其余不写。
4. music：从 {styles} 中选最贴合城市气质的 style，给 mood（一句话）、intensity(0.55-0.9)，可选 root（C/D/E/F/G/A/B）与 tempo_bpm。
5. city_brief：40字内说清这座城市的气质与色彩基调。

只输出一个 JSON 对象，不要解释不要 markdown：
{{
  "city": "{city}", "slug": "{slug}", "duration_sec": {duration},
  "arc": {{"apex": 0.52, "dip": 0.082}},
  "city_brief": "...", "palette": ["#..", "#..", "#.."],
  "music": {{"style": "guofeng", "mood": "...", "intensity": 0.7, "root": "D", "tempo_bpm": 62}},
  "landmarks": [
    {{"key": "slug_en", "title_cn": "标题", "title_en": "TITLE", "visual": "...", "prompt": "...", "role": "opening", "source": "refs/slug_en.png", "zoom_end": 1.03, "energy": 0.42}}
  ]
}}"""


def call_llm(city, slug, duration, nlm):
    key = os.environ.get("LLM_API_KEY", "").strip()
    if not key:
        print("未配置 LLM_API_KEY。两条路：\n"
              "  A) 不调 API：由 WorkBuddy 当前模型直接按 references/city-research.md 写 city_profile.json；\n"
              "  B) 配置任意 OpenAI 兼容端点：set LLM_API_KEY=... [LLM_BASE_URL=...] [LLM_MODEL=...] 后重跑。")
        sys.exit(2)
    base = os.environ.get("LLM_BASE_URL", "https://api.openai.com/v1").rstrip("/")
    model = os.environ.get("LLM_MODEL", "gpt-4o-mini")
    prompt = PROMPT.format(city=city, slug=slug, duration=duration, nlm=nlm,
                           styles="；".join(f"{k}={v}" for k, v in STYLE_DOC.items()))
    body = json.dumps({
        "model": model,
        "temperature": 0.7,
        "messages": [{"role": "system", "content": "你是严谨的城市影像策划，只输出 JSON。"},
                     {"role": "user", "content": prompt}],
    }).encode("utf8")
    req = urllib.request.Request(f"{base}/chat/completions", data=body, method="POST",
                                 headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            data = json.loads(r.read().decode("utf8"))
    except urllib.error.HTTPError as e:
        print("LLM API 报错:", e.code, e.read().decode("utf8", "ignore")[:500])
        sys.exit(1)
    except Exception as e:
        print("LLM API 请求失败:", e)
        sys.exit(1)
    txt = data["choices"][0]["message"]["content"]
    m = re.search(r"\{[\s\S]*\}", txt)
    if not m:
        print("模型未返回 JSON:", txt[:300])
        sys.exit(1)
    return json.loads(m.group(0))


def main():
    ap = argparse.ArgumentParser(description="圆弧城市 · 城市档案生成（可选 LLM API）")
    ap.add_argument("--city", required=True)
    ap.add_argument("--slug", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--duration", type=float, default=26.0)
    ap.add_argument("--landmarks", type=int, default=0, help="地标数量，默认按时长自动: 7-12")
    args = ap.parse_args()
    nlm = args.landmarks or max(7, min(12, int(round(args.duration / 2.3)) + 2))
    prof = call_llm(args.city, args.slug, args.duration, nlm)
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text(json.dumps(prof, ensure_ascii=False, indent=2) + "\n", encoding="utf8")
    print("saved", args.out, "landmarks:", len(prof.get("landmarks", [])), "style:", prof.get("music", {}).get("style"))


if __name__ == "__main__":
    main()

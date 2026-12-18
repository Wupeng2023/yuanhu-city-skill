<div align="center">

![圆弧城市 · ARC CITY FILM](docs/hero.jpg)

# 🏙️ 圆弧城市 · yuanhu-city

**输入一个城市名，自动生成 20–40 秒「巨大球面只露顶部平缓弧」风格的城市宣传短片**

![Agent Skill](https://img.shields.io/badge/Agent%20Skill-any%20agent-8b5cf6?style=flat-square)
![Python](https://img.shields.io/badge/Python-3.9%2B-3776AB?style=flat-square&logo=python&logoColor=white)
![FFmpeg](https://img.shields.io/badge/FFmpeg-required-007808?style=flat-square&logo=ffmpeg&logoColor=white)
![Output](https://img.shields.io/badge/output-1080p%20%C2%B7%2030fps-0ea5e9?style=flat-square)
![Music](https://img.shields.io/badge/music-procedural%20original-f59e0b?style=flat-square)
![License](https://img.shields.io/badge/license-MIT-22c55e?style=flat-square)

[🎬 效果预览](#-效果预览) · [✨ 特点](#-特点) · [🔁 工作流程](#-工作流程) · [🚀 安装](#-安装) · [🔌 模型配置](#-模型配置可选) · [📁 目录结构](#-目录结构)

</div>

---

## 🎬 效果预览

![20 秒示例成片预览](docs/preview.gif)

> 🎥 示例成片《这里是徐州》：20 秒 · 9 镜 · 1920×1080 / 30fps（GIF 为压缩预览）

<table>
<tr>
<td width="50%">

**🖼️ 九镜画面**
![九镜示例](docs/gallery.jpg)

</td>
<td width="50%">

**🗺️ 时间线总览（每 0.5 秒一格）**
![时间线总览](docs/storyboard.jpg)

</td>
</tr>
</table>

## ✨ 特点

- 🎯 **只要一个城市名**：自动调研城市气质、代表色与地标，并按城市体量决定镜头数与总时长（**20–40s**，小城 20–24s、地级市 24–32s、省会/大都市 32–40s）。
- 🌀 **统一弧线语言**：每镜主体是巨大的球面/弧面，只露顶部一道平缓的弧；目标弧度 `apex = 0.52 / dip = 0.082`，上方 35–45% 留白压标题。
- ✍️ **统一版式**：中文毛笔楷书 72px + 衬线英文 30px，按背景亮暗自适应深/浅字；每个地标一镜一次**平滑缓推**（绕弧顶缩放，弧顶不动）；全程纯硬切不闪白；结尾 4s 收束。
- 🎵 **按城市气质生成原创配乐**：纯代码合成（古都 / 江南 / 海滨 / 高原 / 现代都会等风格），不调音乐 API、不用版权素材，编曲与情绪曲线跟随镜头时间线。
- 🧪 **自动质检**：规格、帧数、切点、闪白、段内平滑、音画相关、逐镜弧线，一次输出 `qa_report.json`。
- 🔌 **模型自由**：不配任何模型 API 也能完整出片（Agent 自带生图工具或已有照片）；想接自己的模型，支持任意 OpenAI 兼容端点。
- 🧩 **通用 Agent Skill**：不绑定客户端，任何能读写文件、执行命令、联网调研的 Agent 都能用；`scripts/` 也可单独作为 Python 工具链调用。

## 🔁 工作流程

```mermaid
flowchart LR
    A["🏙️ 城市名"] --> B["🔎 调研城市气质与地标"]
    B --> C["📋 city_profile.json"]
    C --> D["🖼️ 生图 / 已有照片"]
    D --> E["📐 弧线体检与对齐<br/>0.52 / 0.082"]
    E --> F["🎞️ 时间线<br/>一镜一缓推"]
    F --> G["🎵 程序化原创配乐"]
    G --> H["🎬 渲染 1080p 成片"]
    H --> I["✅ 自动质检"]
```

## 🚀 安装

把本仓库放到你所使用 Agent 的 **Skill / 技能目录**即可（目录命名为 `yuanhu-city`，保持 `SKILL.md` 在根目录；不同客户端的技能路径不同，按各自的目录约定放置）：

```bash
git clone https://github.com/Wupeng2023/yuanhu-city-skill.git yuanhu-city
```

重启或刷新 Agent 的技能列表后，在对话里说「用圆弧城市做个<城市>宣传片」即可触发。

> 💡 如果你的 Agent 没有技能目录机制：直接把 `SKILL.md` 交给它照做即可；或者只用 `scripts/` 里的脚本，按下面的命令自行编排。

## 🧰 环境要求

| 依赖 | 说明 |
|---|---|
| 🐍 Python 3.9+ | 需要 `numpy`、`opencv-python`、`Pillow` |
| 🎞️ ffmpeg / ffprobe | 需在 PATH 中（编码 mp4、混音、取帧、探针） |
| 🔤 字体 | 中文毛笔楷书已内置 `assets/fonts/MaShanZheng-Regular.ttf`（OFL 1.1）；英文用系统 Times New Roman / Georgia，非 Windows 会回退到默认衬线字体 |

```bash
pip install numpy opencv-python Pillow
python scripts/check_env.py      # 一键自检，缺什么会给出安装命令
```

## 🔌 模型配置（可选）

**不配置任何 API 也能完整出片**：策划由当前 Agent 模型直接写 `city_profile.json`，配图用 Agent 自带的生图工具或你已有的照片。

想接自己的模型，任意 OpenAI 兼容端点均可：

```bash
# 可选：城市策划（scripts/plan_city.py）
export LLM_API_KEY=sk-xxxx
export LLM_BASE_URL=https://api.openai.com/v1
export LLM_MODEL=gpt-4o

# 可选：生图（scripts/gen_image.py）
export IMAGE_API_KEY=sk-xxxx
export IMAGE_BASE_URL=https://api.openai.com/v1
export IMAGE_MODEL=gpt-image-1
```

兼容 OpenAI、火山方舟、阿里百炼/通义万相、硅基流动、DeepSeek、OpenRouter、OneAPI 或自建网关。Windows 下把 `export` 换成 `set` 即可。

## 🛠️ 脚本工具链（也可脱离 Agent 单独用）

```bash
python scripts/check_env.py
python scripts/init_city.py --city 徐州 --slug xuzhou --out projects/xuzhou --duration 20

# 1️⃣ 策划：写 projects/xuzhou/city_profile.json（可手写，或用 plan_city.py 调 LLM）
# 2️⃣ 素材：放 projects/xuzhou/refs/（生图）或 photos/（已有照片）
# 3️⃣ 弧线体检 & 对齐
python scripts/arc_check.py projects/xuzhou/refs/地标.png
python scripts/align_arc.py --src projects/xuzhou/refs/地标.png --dst projects/xuzhou/aligned/地标.png
# 4️⃣ 时间线 → 配乐 → 成片素材 → 渲染 → 质检
python scripts/make_timeline.py --profile projects/xuzhou/city_profile.json --out projects/xuzhou/project.json
python scripts/compose_score.py --profile projects/xuzhou/city_profile.json --project projects/xuzhou/project.json --out projects/xuzhou/score.wav
python scripts/prepare_shots.py --project projects/xuzhou/project.json
python scripts/build_video.py --project projects/xuzhou/project.json
python scripts/qa_video.py --project projects/xuzhou/project.json
```

完整流程、字段说明与硬性规范见 [`SKILL.md`](SKILL.md)。

## 📁 目录结构

```text
yuanhu-city/
├── SKILL.md                       # 📘 技能主文档：功能、流程、文件说明、硬性规范
├── README.md
├── scripts/
│   ├── check_env.py               # 🔍 环境自检
│   ├── init_city.py               # 📂 建城市项目目录
│   ├── plan_city.py               # 🧠 可选：LLM 生成城市档案
│   ├── gen_image.py               # 🎨 可选：调用 OpenAI 兼容生图 API
│   ├── arc_check.py               # 📐 弧线体检（拟合 apex / dip）
│   ├── align_arc.py               # 🌀 弧线几何对齐（band / rigid / uniform，迭代逼近）
│   ├── prepare_shots.py           # 🖼️ 成片素材处理（1080p 铺满裁切、锐化、颗粒、明暗）
│   ├── make_timeline.py           # 🎞️ 生成分镜时间线与推进参数
│   ├── compose_score.py           # 🎵 程序化合成原创配乐（6 种城市气质）
│   ├── build_video.py             # 🎬 渲染成片 + 时间线总览图
│   └── qa_video.py                # ✅ 成片质检
├── references/
│   ├── city-research.md           # 🔎 调研方法与时长/镜数决策
│   ├── prompt-templates.md        # ✍️ 逐镜生图提示词模板与返工
│   ├── music-guide.md             # 🎼 配乐风格与参数
│   ├── models-and-env.md          # 🧰 环境与模型配置
│   └── qa-checklist.md            # 📋 质检标准与修复
├── assets/
│   ├── fonts/MaShanZheng-Regular.ttf + OFL.txt
│   └── examples/city_profile.example.json   # 绍兴 6 镜示例
└── docs/                          # README 预览图
```

## 🖼️ 示例素材说明

README 中的预览画面来自用本技能流程制作的示例片《这里是徐州》（20s / 9 镜），仅作效果展示；生成新城市时会全部按该城市重新调研、出图与配乐。

## 📄 许可

- 代码与文档采用 [MIT License](LICENSE)，可自由使用、修改、分发。
- 内置字体 **Ma Shan Zheng** 为 SIL Open Font License 1.1（见 [`assets/fonts/OFL.txt`](assets/fonts/OFL.txt)）。

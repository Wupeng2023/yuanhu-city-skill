# 圆弧城市（弧底）· yuanhu-city

给一个城市名，自动生成一条 20–40 秒的「巨大球面只露顶部平缓弧」风格城市宣传短视频（1920×1080 / 30fps / 毛笔标题 / 硬切缓推 / 按城市气质程序化生成原创配乐）。

这是一个 WorkBuddy Agent Skill，遵循 `SKILL.md` 规范；也可以把里面的 `scripts/` 当独立 Python 工具链直接用。

## 特点

- **只要城市名**：调研城市气质、代表色与地标，按城市体量决定镜头数与时长（20–40s）。
- **统一弧线语言**：每镜主体是巨大球面/弧面只露顶部平缓弧，目标弧度 `apex=0.52 / dip=0.082`，上方留白压标题。
- **版式统一**：中文毛笔楷书 72px + 衬线英文 30px，按背景明暗自适应深/浅字；每地标一镜一次平滑缓推（绕弧顶缩放，弧顶不动）；纯硬切不闪白；结尾 4s 收束。
- **原创配乐**：按城市气质程序化合成（古都 / 江南 / 海滨 / 高原 / 现代都会等调式与配器），无音乐 API、无版权素材，结构与镜头时间线对齐。
- **自动质检**：规格、帧数、切点、闪白、段内平滑、音画相关、逐镜弧线，输出 `qa_report.json`。
- **模型可选**：不配置任何 API 也能用（用 WorkBuddy 内置生图工具或已有照片）；想接自己的模型，支持任意 OpenAI 兼容端点。

## 安装

把本仓库放到 WorkBuddy 的用户技能目录下（目录名 `yuanhu-city` 或 `yuanhu-city-skill` 均可，保持 `SKILL.md` 在根目录）：

```bash
git clone https://github.com/Wupeng2023/yuanhu-city-skill.git ~/.workbuddy/skills/yuanhu-city
```

（Windows 可把技能目录放在其他盘，再用目录联接指到 `C:\Users\<你>\.workbuddy\skills\yuanhu-city`。）

重启 WorkBuddy 后在对话里说「用圆弧城市做个<城市>宣传片」即可触发。

## 环境要求

- Python 3.9+，依赖：`numpy`、`opencv-python`、`Pillow`
- `ffmpeg`、`ffprobe` 在 PATH 中
- 字体已内置（`assets/fonts/MaShanZheng-Regular.ttf`，OFL 许可）；英文使用系统 Times New Roman/Georgia，Windows 以外会回退到默认衬线字体

自检：

```bash
python scripts/check_env.py
```

## 模型配置（可选）

不配任何 API 也可以完整跑通：策划由 WorkBuddy 当前模型直接写 `city_profile.json`，配图用内置生图工具或自己的照片。

想接自己的 OpenAI 兼容 API：

```bash
# 可选：城市策划（plan_city.py）
set LLM_API_KEY=sk-xxxx
set LLM_BASE_URL=https://api.openai.com/v1
set LLM_MODEL=gpt-4o

# 可选：生图（gen_image.py）
set IMAGE_API_KEY=sk-xxxx
set IMAGE_BASE_URL=https://api.openai.com/v1
set IMAGE_MODEL=gpt-image-1
```

## 目录结构

```
yuanhu-city/
├── SKILL.md                       # 技能主文档：功能、流程、文件说明、硬性规范
├── scripts/
│   ├── check_env.py               # 环境自检
│   ├── init_city.py               # 建城市项目目录
│   ├── plan_city.py               # 可选：LLM 生成城市档案
│   ├── gen_image.py               # 可选：调用 OpenAI 兼容生图 API
│   ├── arc_check.py               # 弧线体检（拟合 apex / dip）
│   ├── align_arc.py               # 弧线几何对齐（band / rigid / uniform，迭代逼近）
│   ├── prepare_shots.py           # 成片素材处理（1080p 铺满裁切、锐化、颗粒、明暗）
│   ├── make_timeline.py           # 生成分镜时间线
│   ├── compose_score.py           # 程序化合成配乐
│   ├── build_video.py             # 渲染成片 + 时间线总览图
│   └── qa_video.py                # 成片质检
├── references/
│   ├── city-research.md           # 调研方法与时长/镜数决策
│   ├── prompt-templates.md        # 逐镜生图提示词模板与返工
│   ├── music-guide.md             # 配乐风格与参数
│   ├── models-and-env.md          # 环境与模型配置
│   └── qa-checklist.md            # 质检标准与修复
└── assets/
    ├── fonts/MaShanZheng-Regular.ttf + OFL.txt
    └── examples/city_profile.example.json   # 绍兴 6 镜示例
```

## 许可

- 代码与文档可自由使用、修改、分发。
- 内置字体 Ma Shan Zheng 为 SIL Open Font License 1.1（见 `assets/fonts/OFL.txt`）。

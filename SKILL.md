---
name: yuanhu-city
description: 圆弧城市（又称“弧底”）：只要给一个城市名，就自动调研城市特点与地标，产出 20–40 秒的“巨大球面只露顶部平缓弧”风格城市宣传短视频（1920×1080 / 30fps / 毛笔标题 / 硬切缓推 / 按城市气质程序化生成原创配乐），图片张数与时长按城市情况自动决定。用户说“用圆弧城市/弧底做个<城市>宣传片”“给<城市>做一条城市宣传视频”“把<城市>做成抖音弧形球面那种视频”“帮我做个城市宣传片”时使用；支持不配置任何模型 API（用 WorkBuddy 内置生图工具或已有照片即可）。
agent_created: true
---

# 圆弧城市（弧底）· 城市宣传短视频生成

## 这个 Skill 能做什么

输入**一个城市名**（可选：时长、已有照片、指定地标、生图/大模型 API），输出一条可直接发布的城市宣传短视频：

- **自动策划**：调研城市的地理/历史/气质/代表色/标志性地标，决定镜头数（约 7–14 个地标镜）与总时长（**20–40 秒之间按城市体量定**：小城/县域 20–24s，地级市 24–32s，省会/大都市 32–40s；也可由用户指定）。
- **统一视觉语言（“圆弧城市”）**：每一镜主体是“巨大的球面/弧面，只露出顶部一道**平缓的弧**”——不出现完整圆球、看不到球边；弧线拟合标准 **apex = 0.52、dip = 0.082**（抛物线 `y = apex + dip·(2x−1)²`，y 向下、按画面高度归一化），弧顶固定在画面中部稍偏下，上方 35–45% 是干净天空或深色留白用于压标题。
- **标题**：中文毛笔楷书（Ma Shan Zheng，OFL 开源字体）+ 全大写衬线英文，加宽字距居中；按背景亮度自动切浅字/深字；特殊地标（塔尖、尖顶高）可单独把标题上移。
- **节奏**：开场 2 镜舒缓（约 1.15s / 0.95s）→ 主体每个地标**一镜一次连续平滑缓推**（约 2.0–3.0s，绕弧顶缩放，弧顶不动）→ 收尾大镜 4s。**全部硬切、不闪白**。镜头之间不重复同一画面。
- **配乐**：按城市气质（古都/江南/海滨/高原/现代都会…）用纯数学合成**原创背景音乐**（不调用任何音乐 API、无第三方素材与版权问题），风格、调式、配器、速度随城市变化，结构跟随镜头时间线起伏。
- **成片质检**：自动核对规格/帧数/切点/无闪白/段内平滑/音画相关/逐镜弧线，输出 `qa_report.json`。

## 环境与工具

| 必需 | 说明 |
|---|---|
| WorkBuddy（本 Agent） | 负责城市调研、策划、写 `city_profile.json`、调度脚本、交付 |
| Python 3.9+ 与依赖 | `numpy`、`opencv-python`、`Pillow`（`python scripts/check_env.py` 自检；缺则 `pip install numpy opencv-python Pillow`） |
| ffmpeg / ffprobe | 在 PATH 中；用于编码 mp4、混入音轨、取证 |
| 生图能力（三选一） | ① WorkBuddy 内置生图工具（无需任何配置，推荐）② 自配任意 OpenAI 兼容生图 API（见下）③ 用户已有照片放 `photos/` 直接用，不调任何生图 API |

可选：配置大模型 API 用于自动策划 `city_profile.json`（不配置时由当前 WorkBuddy 模型直接完成策划，效果更可控）。

## 模型配置（可自由配置，也可完全不配）

**不调任何 API 也能完整出片**：
- 策划 = 当前 WorkBuddy 模型按 `references/city-research.md` 直接写 `city_profile.json`。
- 生图 = WorkBuddy 内置生图工具（如 ImageGen，支持文生图/参考图生图）；或用户已有照片直接进流程。

**想接自己的模型 API**（任意 OpenAI 兼容端点，均为可选环境变量）：

| 用途 | 环境变量 | 默认 |
|---|---|---|
| 大模型（策划） | `LLM_API_KEY`（必需）/ `LLM_BASE_URL` / `LLM_MODEL` | `https://api.openai.com/v1` / `gpt-4o-mini` |
| 生图模型 | `IMAGE_API_KEY`（必需）/ `IMAGE_BASE_URL` / `IMAGE_MODEL` | `https://api.openai.com/v1` / `gpt-image-1` |

兼容火山方舟、通义/百炼、硅基流动、DeepSeek、OpenRouter、本地网关等，只要把 `*_BASE_URL` 指过去、`*_MODEL` 换成对应模型名。调用入口：`scripts/plan_city.py`、`scripts/gen_image.py`。详见 `references/models-and-env.md`。

## 工作流程（按顺序执行）

工作目录约定：每座城市一个项目目录（`init_city.py` 生成），下文 `$P` 指项目目录绝对路径，`$SKILL` 指本 skill 目录。

### 0. 环境自检与建项目
```bash
python "$SKILL/scripts/check_env.py"
python "$SKILL/scripts/init_city.py" --city 徐州 --slug xuzhou --out "$P" --duration 24
```
目录：`refs/`(生图原图) `photos/`(可选已有照片) `aligned/`(弧线对齐) `prepared/`(成片素材) `out/`。

### 1. 城市调研 → `$P/city_profile.json`
读 `references/city-research.md`，确定：总时长（20–40s）、地标清单（顺序=镜头顺序：2 个开场 + 多个主体 + 1 个收尾）、每镜画面题材与生图提示词、代表色、音乐风格。
- 可手动/由当前模型直接写 JSON；也可 `python scripts/plan_city.py --city 徐州 --slug xuzhou --out "$P/city_profile.json" --duration 24`（需 `LLM_API_KEY`）。
- Schema 样例：`assets/examples/city_profile.example.json`；每镜生图提示词模板见 `references/prompt-templates.md`。

### 2. 素材（三选一或混用）
- **A. 内置生图工具（推荐）**：按提示词逐镜生成 16:9、2K 图，存到 `$P/refs/<key>.png`。要求：球面缓弧占下半屏、弧顶约 52% 高、上方干净天空或深色留白、单一材质/地标、写实摄影、无文字无水印无完整圆球。后续可再用“图生图只提质感”（参考原图，保持构图题材弧线不变）微调，避免重生成改变题材。
- **B. 自配生图 API**：`python scripts/gen_image.py --prompt "$P/refs/<key>.txt" --out "$P/refs/<key>.png" [--ref 参考.jpg] [--aspect 16:9]`。
- **C. 已有照片**：把用户照片放 `$P/photos/`，转为 `refs/<key>.png`（1920×1080 或更高）。实景照片可用 `align_arc.py` 拉弧（或直接用，质检会按“实景镜头”跳过弧线项）。
> 若某张图题材不对/球面不像，换提示词重生该张即可；不要为了改质感而整张重画到内容全变。

### 3. 弧线体检与对齐（只对“球面/弧面”镜头）
```bash
python scripts/arc_check.py "$P"/refs/*.png          # 逐张量 apex / dip
python scripts/align_arc.py --src "$P/refs/a.png" --dst "$P/aligned/a.png" --mode band
```
- 目标 `apex=0.52, dip=0.082`，容差约 ±0.025 / ±0.03。
- 模式：`band` 默认（弧度太鼓/太平的几何校正，形变最小）；`rigid --band 0.33` 用于“弧线位置整体偏低、建筑群要上提”（如塔/屋顶，比例不变形）；`uniform` 小幅上下微调。
- 对齐默认迭代 2 次逼近目标（`--iters` 可调）；对齐后图放 `$P/aligned/<key>.png`，并把 `city_profile.json` 里对应 `source` 改成 `aligned/<key>.png`。实景镜头可跳过，直接放 `aligned/`（或 `refs/`）。

### 4. 生成 `project.json` 时间线与配乐
```bash
python scripts/make_timeline.py --profile "$P/city_profile.json" --prepared prepared --out "$P/project.json"
python scripts/compose_score.py --profile "$P/city_profile.json" --project "$P/project.json" --out "$P/score.wav"
```
`make_timeline.py` 自动分配每镜帧数（总帧数=round(时长×30)）、`z0→z1` 缓推终点、标题 cy。配乐风格由 `music.style` 决定（`guofeng / imperial / jiangnan / coastal / snow / modern`），可在 `music` 里覆盖 `root / scale / tempo_bpm / instruments / intensity / seed`，详见 `references/music-guide.md`。

### 5. 成片素材处理
```bash
python scripts/prepare_shots.py --project "$P/project.json"
```
统一 1920×1080（铺满裁切不变形）、轻锐化+细颗粒，并按素材自然极性保留明暗（顶 35% 亮>105 即“上亮下暗”，否则“上暗下亮”；亮顶只轻压底部不抬亮，防止过曝）。**明暗交替在选图/生图阶段规划**（相邻镜头亮天空与深色留白相间），默认不靠后期硬翻极性；需要强制可用 `bright` 字段或 `brightness_alternate:true`。结果在 `$P/prepared/`。

### 6. 渲染成片
```bash
python scripts/build_video.py --project "$P/project.json"          # 成片 mp4 + overview
python scripts/build_video.py --project "$P/project.json" --quick  # 只渲 1 秒先看标题/缓推
```
输出 `$P/out/<slug>-yuanhu.mp4` 与 `$P/out/<slug>-yuanhu-overview.png`（每 0.5s 一格时间线）。

### 7. 质检 → 交付
```bash
python scripts/qa_video.py --project "$P/project.json"
```
全部 PASS（或只剩可接受的“实景镜头跳过弧线”）后，用 `present_files` 交付 mp4 + overview，并说明：时长/镜数、各地标、配乐风格与生成方式、逐镜弧线体检结果、所用模型/素材来源。任何 FAIL 按 `references/qa-checklist.md` 定位修复后重跑对应步骤。

## 文件说明（每个文件的功能）

| 文件 | 功能 |
|---|---|
| `SKILL.md` | 总说明与工作流（本文件） |
| `scripts/init_city.py` | 新建城市项目目录与 `city_profile.json` 骨架 |
| `scripts/check_env.py` | 检查 Python 依赖与 ffmpeg/ffprobe，给出安装提示 |
| `scripts/plan_city.py` | 可选：调用 LLM API 生成 `city_profile.json`（不配 key 时打印替代方案） |
| `scripts/gen_image.py` | 可选：调用 OpenAI 兼容生图 API（文生图/带参考图改图），未配置时提示用内置生图或已有照片 |
| `scripts/arc_check.py` | 弧线体检：自适应阈值找球面弧线并鲁棒拟合 `apex/dip`，判 PASS/FAIL/skip；也被其它脚本导入 |
| `scripts/align_arc.py` | 弧线对齐：remap 几何校正到 0.52/0.082，默认迭代 2 次逼近（`band`/`rigid`/`uniform` 三种形变策略） |
| `scripts/prepare_shots.py` | 成片素材处理：1920×1080 铺满裁切、锐化细颗粒、按自然极性保留/增强明暗，写 `prepared/report.json` |
| `scripts/make_timeline.py` | 把 `city_profile.json` 变成 `project.json`：分镜时长、缓推终点、标题与输出路径 |
| `scripts/compose_score.py` | 按城市气质与镜头时间线程序化合成原创配乐 `score.wav`（48kHz 立体声） |
| `scripts/build_video.py` | 渲染成片：硬切+缓推+自适应深浅色毛笔标题+混音成 mp4，生成 0.5s 总览图 |
| `scripts/qa_video.py` | 成片质检：规格/帧数/切点/闪白/段内平滑/音画相关/逐镜弧线，写 `qa_report.json` |
| `assets/fonts/MaShanZheng-Regular.ttf` + `OFL.txt` | 中文毛笔楷书标题字体（SIL OFL 1.1 开源许可，可随片分发） |
| `assets/examples/city_profile.example.json` | 城市档案示例（绍兴，演示字段与写法） |
| `references/city-research.md` | 城市调研方法：时长/镜数决策、地标选取、视觉与音乐气质判断 |
| `references/prompt-templates.md` | 逐镜生图提示词模板与常见返工（质感、白天/傍晚、已亮背景注意） |
| `references/music-guide.md` | 配乐风格表、参数覆盖、情绪能量与镜头能量的对应关系 |
| `references/models-and-env.md` | 环境依赖清单、模型 API 配置与不配 API 的完整替代路径、故障排查 |
| `references/qa-checklist.md` | 质检项逐条判读标准与失败修复表 |

## 硬性规范（不可随意改）

1. **弧线**：球面镜头弧线 `apex≈0.52, dip≈0.082`（平缓弧，不是半球）；弧顶处上方留白须能放下标题（户部山类尖顶地标标题上移 `cy=140`，其余 `cy=276`）。
2. **单镜单一画面**：一个地标一个镜头，镜内只做缓慢连续推进（`z0=1.0 → z1`，线性），锚定弧顶不动；**不闪白、不叠化、不重复回看**。
3. **时长**：总帧数严格等于 `duration_sec × fps`，配乐与成片等长；20–40s，30fps，1920×1080，H.264 CRF15 + AAC 192k 48kHz。
4. **配乐**：只用 `compose_score.py` 程序化合成（按城市气质选风格），不引入未授权音乐；确需外部音乐时先向用户确认版权。
5. **文件位置**：用户机器上所有产物写入用户工作区/项目目录；本 skill 自身资源在 skill 目录内，不写 C 盘系统目录。

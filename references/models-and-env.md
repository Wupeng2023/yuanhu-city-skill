# 环境、工具与模型配置

## 1. 运行环境

| 项目 | 要求 | 检查/安装 |
|---|---|---|
| 宿主 Agent | 不限定客户端：任何能读写文件、执行命令、联网调研的 Agent 均可（自带生图工具更佳） | — |
| Python | 3.9 及以上 | `python --version` |
| Python 依赖 | `numpy`、`opencv-python`、`Pillow` | `python scripts/check_env.py`；缺：`pip install numpy opencv-python Pillow` |
| ffmpeg / ffprobe | 需在 PATH（编码 mp4、混音、取帧、探针） | `ffmpeg -version`；未装则装静态版并加 PATH |
| 字体 | 中文毛笔楷书已内置 `assets/fonts/MaShanZheng-Regular.ttf`（OFL 1.1，可再分发）；英文衬线用系统 Times New Roman / Georgia / Liberation Serif / DejaVu Serif 之一 | 内置字体缺失时从 Google Fonts（Ma Shan Zheng）补 |
| 磁盘 | 每城市项目约 100–250MB（素材+成片），建议放在用户工作区（如 E 盘） | — |
| 网络 | 仅“城市调研/联网找资料”和配置了 API 时需要；本地已有素材时可离线跑完全流程 | — |

## 2. 三条素材路径（生图 API 可配可不配）

| 路径 | 需要什么 | 怎么做 |
|---|---|---|
| **A. Agent 自带的生图工具**（推荐，零配置） | 无 API key | 由 Agent 按 `references/prompt-templates.md` 逐镜出图，保存到 `<项目>/refs/<key>.png`（16:9 / 2K） |
| **B. 自己配置生图模型 API** | `IMAGE_API_KEY`（必需）+ 可选 `IMAGE_BASE_URL`、`IMAGE_MODEL` | `python scripts/gen_image.py --prompt "<提示词或 .txt>" --out "$P/refs/<key>.png" [--ref 参考图] [--aspect 16:9]`，接口为 OpenAI 兼容 `/images/generations` 与 `/images/edits` |
| **C. 用户已有照片** | 无需任何模型/API | 照片放 `<项目>/photos/`，Agent 转 1920×1080/16:9 进 `refs/` 或 `aligned/`；实景可不拉弧 |

三条可混用：例如主体用内置生图，用户提供的地标老照片直接替代其中一张。

## 3. 模型 API 配置（全部可选，自由替换）

脚本读取环境变量（Windows 示例）：

```bat
set LLM_API_KEY=sk-xxxx
set LLM_BASE_URL=https://api.openai.com/v1
set LLM_MODEL=gpt-4o-mini
set IMAGE_API_KEY=sk-xxxx
set IMAGE_BASE_URL=https://api.openai.com/v1
set IMAGE_MODEL=gpt-image-1
```

- 只要服务提供 **OpenAI 兼容**的 `/chat/completions` 或 `/images/generations`（+ `/images/edits`），就能用：OpenAI、火山方舟（豆包 Seedream 等）、阿里百炼/通义万相兼容端点、硅基流动、DeepSeek、OpenRouter、OneAPI/自建网关、本地 vLLM 等。把 `*_BASE_URL` 改到该服务的 `/v1` 等价地址，`*_MODEL` 改成该服务的模型名。
- 不配置任何 key：`plan_city.py` / `gen_image.py` 会提示并退出码 2，Agent 改用「当前模型直接策划 + 内置生图工具 / 已有照片」，全流程照样能出片。
- 生图尺寸：默认 `--aspect 16:9` → `1536x1024`（gpt-image-1）。其他服务只支持特定尺寸时用 `--size 2688x1536`、`--size 1920x1080` 等显式指定；若返回方图/异形图，`prepare_shots.py` 会自动等比例铺满并居中裁切到 1920×1080（不拉伸）。
- 图生图/参考图：`gen_image.py --ref` 会自动把参考图压到 1600px、JPEG q88（避开 5MB 限制）；Agent 自带的生图/图生图工具同样支持参考图/编辑，把参考图也压到 1600px 以内更稳。

## 4. 常见故障排查

| 现象 | 原因/处理 |
|---|---|
| `No module named cv2` / `PIL` | `pip install opencv-python Pillow`（或 `python scripts/check_env.py` 看提示） |
| `ffmpeg not found` / 渲染失败 | 安装 ffmpeg 并确认 `ffmpeg -version`、`ffprobe -version` 可在终端执行 |
| 生图 API 400/401 | 查 `IMAGE_API_KEY`、`IMAGE_BASE_URL`（以 `/v1` 结尾通常）、`IMAGE_MODEL`、`--size` 是否被该服务支持；看脚本打印的响应正文 |
| 生图 API 返回 url 无 b64 | `gen_image.py` 两种都支持；若 url 带过期签名请立即下载（已内置） |
| 中文字体缺字/方块 | 确认 `assets/fonts/MaShanZheng-Regular.ttf` 存在；标题用字尽量常用汉字 |
| 成片标题压到塔尖 | 给该镜 `city_profile.json` 加 `"cy": 140` 后重跑 `make_timeline.py`/`build_video.py` |
| 弧线对齐后画面变形/条纹 | 源弧检测错了（用 `arc_check.py` 看原图实测 apex/dip），手动传 `--src-apex/--src-dip`；或改用 `--mode rigid`；过大位移改用重生成 |
| 成片比计划长/短 | 确认 `duration_sec × fps` 为整数帧；`make_timeline.py` 会按总帧数精确分配 |
| 音画不同步/配乐被截断 | `build_video.py` 用 `-t 总帧/fps` 对齐；配乐时长由 `project.shots` 求和得到，改镜头数后必须重跑 `compose_score.py` |
| 编码很慢 | 1920×1080/30fps/CRF15 约 1–3 分钟；先用 `build_video.py --quick` 看 1 秒样张 |

# 配乐指南（`compose_score.py`）

配乐完全由 `compose_score.py` 用 numpy 合成：**按城市气质选风格，按镜头时间线排结构**，48kHz 立体声、与成片等长，无外部素材、无版权问题。不调用任何音乐 API。

## 1. 运行

```bash
python scripts/compose_score.py --profile "$P/city_profile.json" --project "$P/project.json" --out "$P/score.wav"
```
读取：`city_profile.music`（风格/调式/速度/配器/强度/种子）与 `project.shots`（每镜时长 + energy）。
输出：`score.wav`，同时打印风格/速度/峰值等 JSON 摘要。

## 2. 六种风格预设

| style | 气质 | 默认配器 | 速度 | 调式/根音 | 主奏 |
|---|---|---|---|---|---|
| `guofeng` 编钟古韵 | 历史古城、汉唐、中原 | bell 编钟, xun 埙, pluck 筝, drum 鼓 | 60–66 | 五声大调 D | 埙 |
| `imperial` 帝都威仪 | 都城、庄严肃穆 | bell, drum, strings, choir | 54–62 | 五声大调 D | 弦乐 |
| `jiangnan` 丝竹水乡 | 江南、园林、水乡 | pluck, xun, strings, woodblock | 70–78 | 五声大调 G | 箫/埙 |
| `coastal` 海风开阔 | 海滨、港口、山海 | strings, bell, ocean, horn | 62–70 | 大调 A | 号角 |
| `snow` 雪域空灵 | 高原、雪域、边塞 | crystal, strings, choir, drum | 50–58 | 五声小调 E | 水晶铃 |
| `modern` 现代都会 | 都市、科技、青春 | synth, pluck, drum, bell | 90–104 | 五声小调 C | 电子脉冲 |

别写这些英文名时也识别中文别名：古风/国风/编钟→guofeng，帝都→imperial，江南/水乡→jiangnan，海/海滨→coastal，高原/雪域→snow，现代/都会→modern。

## 3. `music` 字段（都可选覆盖）

```json
"music": {
  "style": "guofeng",
  "mood": "古朴雄浑",          // 只做记录
  "intensity": 0.72,            // 0.55–0.9，整体响度与鼓点密度
  "root": "D",                  // C D E F G A B / C# Eb F# Ab Bb
  "scale": "penta_major",       // penta_major penta_minor minor major dorian
  "tempo_bpm": 64,              // 不写用预设
  "instruments": ["bell","xun","pluck","drum"],  // 不写用预设
  "lead": "xun",                // 主奏（须在 instruments 中）
  "seed": 2026                  // 固定随机种子，结果可复现；不写按 slug 自动
}
```
可用乐器：`bell`（编钟）、`xun`（埙/箫）、`drum`（大鼓）、`pluck`（筝/拨弦）、`strings`（弦乐铺底）、`choir`（人声铺底）、`synth`（电子脉冲）、`crystal`（水晶铃）、`ocean`（海浪/水声）、`woodblock`（木鱼）、`horn`（号角）。

## 4. 结构与情绪

- 自动按 `project.shots` 分段：**开场**（energy≈0.42，稀疏、留白）→ **主体**（0.55–0.75，逐段推进）→ **收尾**（0.9，全奏、钟磬齐鸣、尾部渐弱）。
- 每镜可单独写 `energy` 覆盖；数值高了会：加鼓点（隔拍→每拍→段末滚奏）、主旋律八分音符、铺底更厚。
- 收尾镜（4s）自动加弦/人声持续和弦 + 编钟高音点缀 + 淡出 1.4s。
- 全局：0.5s 淡入、多延迟简易混响、轻微立体声展宽、tanh 软限幅、归一化到 0.85 峰值。

## 5. 想微调时

- 想更庄重：换 `imperial` 或 `guofeng` 且 `tempo_bpm` 降 4–6、`intensity` 升到 0.8。
- 想更现代轻快：`modern`，`tempo_bpm` 96–104。
- 乐器太多太满：从 `instruments` 里删 1–2 个（如去掉 `drum` 留钟与埙）。
- 旋律不换：改 `seed` 即可得到同风格的另一个旋律/鼓点变体。
- 改完只需重跑 `compose_score.py` → `build_video.py` → `qa_video.py`。

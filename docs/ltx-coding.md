# LTX + AI Coding（工程边界）

把概率性的 LTX 扩散模型，用确定性的软件工程约束住：分镜契约、提示词编译、幂等缓存、机器预检、Remotion/FFmpeg 合成。

完整分期与差距矩阵见 **`docs/ltx-coding-plan.md`**。

本工具箱的实现入口：

| 层 | 路径 |
|----|------|
| 分镜契约 | `examples/ltx-storyboard/storyboard.json` + `tools/ltx_storyboard.py` |
| 提示词编译 | `lib/ltx/compile.py` ← `ltx_storyboard.py compile` |
| 提示词 / 几何 lint | `lib/ltx/prompt_lint.py`, `lib/ltx/constraints.py` |
| Job 状态机 | `tools/ltx_job.py`（`run --stage draft|final` / `status` / `approve`） |
| 定妆门禁 | `tools/ltx_still_gate.py` |
| scene_plan 桥 | `tools/ltx_to_scene_plan.py` → `artifacts/scene_plan.json` |
| 流水线定义 | `pipeline_defs/ltx-segment-film.yaml`（`init_pipeline --def ltx-segment-film`） |
| 幂等缓存 | `lib/ltx/cache.py` ← `ltx2.py --cache` |
| 无头渲染 | `tools/ltx2.py`（Modal LTX-2.3 / 可选 2.5） |
| 片段预检 | `tools/ltx_qc_clip.py`（条带 / 切点 / 波形 / 可选 ASR） |
| 局部止损 | `tools/ltx_retake.py`（`--native` 走 RetakePipeline；否则 I2V 拼接） |
| Guide / Layout | `ltx2 --guide-keyframe` / `--layout-video`；`tools/ltx_layout_export.py` |
| Agent 技能 | `.claude/skills/ltx2/`, `.cursor/skills/ltx-coding/` |

## 硬边界（不要跨越）

1. **LTX 只做 3–8 秒无字动态 + 环境拟音**。片名、字幕、图表、精确口型旁白 → Remotion / TTS / FFmpeg。
2. **不要让 Agent 动态拼装巨型 ComfyUI 节点图**。需要社区 LoRA/VFX 时，固化只读模板 + 参数注入；默认走 `ltx2.py` Python/Modal API。
3. **不要用多 Bot 聊天编排渲染**。用 `ltx_job` 状态机 + 哈希缓存；LLM 只出现在写 prompt / 看图打分。
4. **I2V 提示词不复述静帧外观**，只写运动、运镜、声音增量（`--i2v-mode` / storyboard `mode: i2v` / `brief`）。
5. **改一镜不重渲全片**：`--cache` 以 `sha256(prompt, seed, size, frames, input)` 复用；坏段优先 `ltx_retake`。

## 推荐流水线

```
storyboard.json（prompt 或 brief，stage: draft|final）
  → ltx_still_gate.py（I2V 定妆先审）
  → ltx_storyboard.py validate | compile
  → ltx_to_scene_plan.py → artifacts/scene_plan.json
  → ltx_job.py run --stage draft --out-dir …
  → 人工闸门 → ltx_job.py approve --shot …
  → ltx_job.py run --stage final（standard → *.final.mp4）
  → 坏窗 → ltx_retake.py --start --end
  → Remotion/FFmpeg 叠字混音 → qc.py / pipeline_gate
```

可控性从低到高：

`纯 T2V` → `散文规范` → `定妆仍帧 + I2V` → `guide_keyframes` → `layout_export + IC-LoRA（2.5）` → `Blender layout`

## 提示词规则（摘要）

对齐 [LTX-2.5-Agent-Prompt-Skill](https://github.com/benjiyaya/LTX-2.5-Agent-Prompt-Skill)：

- 单段连贯电影散文，约 200 词内；禁止 `Shot 1:` / JSON / Markdown 列表
- 每镜一个主动作；按约 2.5 秒预算密度（lint `action_density`）
- 情绪用身体线索，不用 “looks sad”
- Multishot：一个时间顺序段落 + `hard cut` / `match cut` 等命名转场，并重复身份短语
- 结构化字段走 `brief`，由 `compile` 生成散文，不要手写分镜编号

```bash
uv run tools/ltx_storyboard.py compile examples/ltx-storyboard/storyboard.json
uv run tools/ltx_storyboard.py compile --mode i2v \
  --action "hands press the map open" --camera "slow push-in" --audio "paper rustle"
uv run tools/ltx_storyboard.py lint-prompt --mode i2v \
  --text "Slow push-in as golden light blooms at the map seam, soft paper rustle."
```

## Job / QC / Retake

```bash
uv run tools/ltx_still_gate.py --storyboard examples/ltx-storyboard/storyboard.json
uv run tools/ltx_to_scene_plan.py --storyboard examples/ltx-storyboard/storyboard.json \
  --project examples/ltx-storyboard --force
uv run tools/ltx_job.py run examples/ltx-storyboard/storyboard.json \
  --out-dir examples/ltx-storyboard/out --stage draft --dry-run
uv run tools/init_pipeline.py --project projects/my-ltx-film --def ltx-segment-film
uv run tools/ltx_qc_clip.py --clip out/shot.mp4 --out-dir out/qc/shot
uv run tools/ltx_layout_export.py still --input still.png --out-dir out/layout/s01 --frames 73
uv run tools/ltx2.py --input still.png --prompt "Slow push-in..." \
  --guide-keyframe out/layout/s01/frames/f0036.png:36:0.75 --quality draft --i2v-mode --lint --cache --no-open
uv run tools/ltx_retake.py --input out/shot.mp4 --start 1.2 --end 3.0 \
  --prompt "Slow push-in, soft ambient room tone" --output out/shot.retake.mp4 --native --dry-run
```

Redeploy for worker hooks: `modal deploy docker/modal-ltx2/app.py`（native retake / IC-LoRA 需 `LTX2_VERSION=2.5`）。


## 几何约束

- 帧数：`(n-1) % 8 == 0`（25, 49, 73, 97, 121, …）
- 分辨率：宽高为 **64** 倍数（本仓库 Modal worker）
- 本地消费级卡：本机 RTX 3080 10GB **不够**官方 LTX-2.3；继续 Modal。见项目 `artifacts/cuda_status.md`。

## 花钱与交付物纪律

从 RunAPI skill 方法学来的约束（不依赖托管）：

1. **一次提交**：`ltx_job` 在调用 `ltx2` 前把 shot 标成 `render_submitted`；崩溃后续跑默认跳过，除非 `--force`。
2. **交付物校验**：写出的 `.mp4` 必须通过 `lib/ltx/deliverable.py`（非空 + 有视频流）；失败不算成功。
3. **Skill Conformance ≠ Task Outcome**：契约/流程走对了，云端仍可能失败；两者分开记。
4. **托管逃生舱**：仅当用户要求且有 `RUNAPI_API_KEY` 时用 `tools/ltx_runapi.py`（含 A2V）。默认仍 Modal。

```bash
# Hosted opt-in (HTTPS media URLs; resume same task id)
uv run tools/ltx_runapi.py t2v --prompt "Slow push-in over mist" --output out/clip.mp4 --dry-run
uv run tools/ltx_runapi.py a2v --prompt "Hands follow the rhythm" \
  --audio-url https://example.com/bed.mp3 --output out/a2v.mp4

# Storyboard mode a2v + provider runapi (see examples/ltx-storyboard/a2v.example.json)
uv run tools/ltx_storyboard.py validate examples/ltx-storyboard/a2v.example.json
uv run tools/ltx_job.py run examples/ltx-storyboard/a2v.example.json --out-dir out/a2v --dry-run
```

## Layout boxes handoff (geometry)

`tools/layout_boxes_export.py` writes `artifacts/layout_boxes.json` for `geometry_probe`.

```bash
# Live Remotion measure (Playwright qc_layout → normalized boxes)
uv run tools/layout_boxes_export.py remotion --project projects/<name> --probe

# Or convert a saved qc_layout dump / hand-measured JSON
uv run tools/layout_boxes_export.py from-qc-json --project projects/<name> --input artifacts/qc_layout.json --probe
uv run tools/layout_boxes_export.py from-json --project projects/<name> --input measured.json --probe

# Manim: record_box in ToolkitScene → <clip>.layout.json → project layout
uv run tools/layout_boxes_export.py from-manim --project projects/<name> --input out/flow.layout.json --merge --probe
uv run tools/layout_boxes_export.py manim-note

# Stub placeholders from scene_plan (fill before compose)
uv run tools/layout_boxes_export.py stub --project projects/<name>
```


## 与 Comfy / MCP 的关系

| 方案 | 本仓库态度 |
|------|------------|
| Lightricks/LTX-2 Python API | 首选无头（经 Modal 封装） |
| RunAPI LTX-2.5（托管） | Opt-in 逃生舱 + A2V；`ltx_runapi.py`；不 vendor skill 树 |
| ComfyUI-LTXVideo | 备选；仅固化模板，不让 Agent 生图 |
| comfy-mcp | 运维通道（队列/清显存），不作主编排 |
| LTX Director 时间轴 | 数据模型参考 → `prompt_windows` / `guide_keyframes` |

## 延伸阅读

- `docs/ltx-coding-plan.md` — 差距与 Phase A/B/C
- `docs/ltx2.md` — 部署与参数
- `.claude/skills/ltx2/SKILL.md` — 操作手册
- `.cursor/skills/ltx-coding/SKILL.md` — Cursor 编排约定

# AI Coding + LTX × agent-video-toolkit — 差距分析与开发方案

对照生态报告与本仓库现状，形成可执行路线。**原则**：AI Coding 只碰契约与确定性层；LTX 渲染固化为幂等接口。

## 1. 系统现状（已有）

| 报告要求 | 本仓库现状 | 成熟度 |
|----------|------------|--------|
| 无头 LTX API | `tools/ltx2.py` → Modal A100（2.3 默认 / 2.5 可选） | 生产可用 |
| 分段 I2V 剪辑 | 项目脚本（如 `qiqi-…/scripts/gen_clips.py`）+ FFmpeg | 已验证 |
| 分镜契约 | `lib/ltx/storyboard.py` + `examples/ltx-storyboard/` | **P0 已落地** |
| 提示词 lint | `lib/ltx/prompt_lint.py` + `prompt_rules.py` | **P0 已落地** |
| 哈希缓存 | `lib/ltx/cache.py` + `ltx2 --cache` | **P0 已落地** |
| 片段预检 | `tools/ltx_qc_clip.py`（条带/切点/音轨） | 部分 |
| 确定性合成 | Remotion 模板 + `qc.py` + HyperFrames bridge | 强 |
| Blender JSON | `blender_render.py`（粘土/产品） | 有，未接 IC-LoRA |
| 续段 | `ltx_extend.py` | 有 |
| 门禁流水线 | `pipeline_gate.py` / `scene_plan.json` | 有，**未专接 LTX storyboard** |

本机约束：RTX 3080 **10GB** → 官方 LTX-2.3 本地不可行；继续 **Modal** 作无头底座。

## 2. 差距矩阵（按报告共识）

| ID | 能力 | 报告依据 | 缺口 | 优先级 |
|----|------|----------|------|--------|
| G1 | 提示词**编译**（6 段散文 / I2V 运动增量） | Prompt-Skill / ONE PROMPT | 仅有 lint + 简易 `compile_i2v_motion` | **P1** |
| G2 | **状态机 Job**（校验→渲染→QC→漏镜补跑） | Maciej Runner 教训 | 仅有 `render-missing`，无统一 state | **P1** |
| G3 | **四维 QC**（条带+切点+波形+ASR） | ONE PROMPT AWAY | 缺波形图与 ASR 钩子 | **P1** |
| G4 | **Retake 时间窗**止损 | RetakePipeline | 无；只能整段重渲 | **P1** |
| G5 | Draft/Final 两档显式阶段 | Distilled vs DFR | **已落地** `stage` + `ltx_job --stage` | ~~P2~~ |
| G6 | Still gate（定妆先审） | T2I→I2V | **已落地** `ltx_still_gate` | ~~P2~~ |
| G7 | `storyboard` ↔ `scene_plan` / pipeline_gate | OpenMontage | **已落地** `ltx_to_scene_plan` + `ltx-segment-film` | ~~P2~~ |
| G8 | Prompt Relay / Guide Keyframes 真正进 worker | LTX Director / IC-LoRA | **钩子已进** `guide_keyframes` / retake / ic_lora | ~~P3~~ |
| G9 | Layout-to-Render（Blender 白模/depth） | Mikkel | **脚手架** `ltx_layout_export` | ~~P3~~ |
| G10 | Comfy 固化模板旁路 | Comfiest | 明确不做动态生图；可选后续 | P3 |
| G11 | GPU 温控守卫 | Mac 本地 | Modal 侧无必要 | — |

## 3. 目标架构（本仓库落地版）

```
人类 / Agent
  ├─ storyboard.json（+ optional brief 字段）
  ├─ Remotion TSX / FFmpeg 脚本
  └─ Blender spec（可选 layout）
        ↓
静态编译层
  ├─ ltx_storyboard validate
  ├─ ltx_prompt compile（G1）
  └─ cache key
        ↓
ltx_job 状态机（G2）
  ├─ draft: ltx2 --quality fast --lint --cache
  ├─ ltx_qc_clip 四维预检（G3）
  ├─ 人工闸门（审批字段）
  ├─ final: ltx2 --quality standard --seed 锁定
  └─ retake 时间窗（G4）
        ↓
合成层：项目 assemble / Remotion / qc.py --fix
```

**反模式禁令**（写入技能）：禁止 Agent 生成 Comfy 巨型图、多 Bot 聊天编排、LTX 烧字、无缓存全片重渲、纯自然语言微调像素坐标。

## 4. 分期交付

### Phase A（本次开发）— 编排闭环

1. `lib/ltx/compile.py`：从 `brief` / 字段编译 T2V 六段散文与 I2V 运动增量  
2. `tools/ltx_job.py`：`run|status|approve` 状态机 + `job_state.json`  
3. `ltx_qc_clip`：波形 PNG + 可选 Whisper ASR  
4. `tools/ltx_retake.py`：抽取坏段起点帧 → I2V → 时间窗拼接  
5. 文档 / registry / 技能同步；样例 storyboard 升级 `brief`

### Phase B（已落地 2026-12-09）

- `tools/ltx_still_gate.py`：定妆批审（分辨率/过曝启发式）  
- `tools/ltx_to_scene_plan.py`：storyboard → `artifacts/scene_plan.json`  
- pipeline def：`ltx-segment-film`  
- Draft/Final：storyboard `stage` + `ltx_job --stage draft|final`  

| 交付物 | 路径 |
|--------|------|
| 定妆门禁 | `lib/ltx/still_gate.py`, `tools/ltx_still_gate.py` |
| scene_plan 桥 | `lib/ltx/to_scene_plan.py`, `tools/ltx_to_scene_plan.py` |
| 流水线定义 | `pipeline_defs/ltx-segment-film.yaml` |
| draft/final | `ltx_job.py --stage`, storyboard `stage` 字段 |

### Phase C（已落地契约 + worker 钩子，2026-12-09）

| 交付物 | 说明 | 运行时依赖 |
|--------|------|------------|
| Guide keyframes | Modal `guide_keyframes[]` + `ltx2 --guide-keyframe` | 现有 TI2Vid（2.3/2.5）；**需 redeploy app.py** |
| Draft 档 | `quality=draft` → ≤8 steps | 同上 |
| Native Retake | `pipeline=retake` + `ltx_retake --native` | **LTX2_VERSION=2.5**；否则 splice 回退 |
| IC-LoRA | `video_conditioning` + `--layout-video` | 2.5 + `LTX_IC_LORA_PATH`；否则明确报错 |
| Layout 导出 | `tools/ltx_layout_export.py` still/blender | still 模式无 Blender；blender 需 doctor |

未做（算力/权重成本）：单独烘焙 Distilled **transformer** 端点、默认镜像内置 IC-LoRA 权重。

**Redeploy（2026-12-09）：** `uv run modal deploy --strategy recreate docker/modal-ltx2/app.py`（2.3）已上线。探针响应含 `quality=draft` / `pipeline=ti2vid` / `ltx2_version=2.3`。Native retake / IC-LoRA 仍需 `LTX2_VERSION=2.5`。

## 5. 验收标准（Phase A）

- `validate` + `compile` + `ltx_job run --dry-run` 对样例板退出 0  
- 故意坏 prompt（`Shot 1:`）被 lint 拦截  
- `ltx_qc_clip` 产出 `storyboard_strip.jpg` + `waveform.png`（有音轨时）+ `report.json`  
- `ltx_retake --dry-run` 路径清晰  
- 奇奇类项目可不改即可继续用 Modal；新能力为可选增强  

### Phase A 落地清单（2026-12-09）

| 交付物 | 路径 |
|--------|------|
| 提示词编译 | `lib/ltx/compile.py` |
| Job 状态机 | `tools/ltx_job.py` |
| 四维 QC | `tools/ltx_qc_clip.py`（+ waveform / `--asr`） |
| Retake 拼接 | `tools/ltx_retake.py` |
| 文档 / 技能 | `docs/ltx-coding.md`, `.cursor/skills/ltx-coding/` |

## 6. 与奇奇 60s 样片的关系

已验证路径：**定妆 Ideogram → Modal LTX I2V → FFmpeg 20 段剪辑**。  

迁移（已落地）：

```bash
uv run tools/ltx_from_edit_plan.py \
  --plan projects/qiqi-u01-blue-bay-60s/artifacts/segments/edit_plan.json \
  --i2v projects/qiqi-u01-blue-bay-60s/artifacts/prompts/i2v.json \
  --project projects/qiqi-u01-blue-bay-60s --force
uv run projects/qiqi-u01-blue-bay-60s/scripts/gen_clips.py --via-job --quality draft --dry-run
```

`edit_plan.json` 仍是剪辑真相；`artifacts/ltx_storyboard.json` 是 LTX 渲染契约（Blender c18 跳过）。

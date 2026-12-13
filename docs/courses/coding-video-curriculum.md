# Coding_video：可复用的 AI 视频工程流水线

> 课程方案（Curriculum）  
> 底座仓库：[agent-video-toolkit](https://github.com/digitalsamba/agent-video-toolkit)  
> 版本锚定：以本仓库文档与工具为准（`docs/`、`pipeline_defs/`、`tools/`）  
> **主叙事**：AI Coding 做视频 ≠ 一般 AI Video 做视频；**视频制作按软件项目来做**  
> 产出形态：可 diff、可门禁、可复用、可交给 Agent 续作的视频工程系统，而非单次「提示词碰运气出片」
---

## 1. 课程定位

### 1.1 一句话

学会用 **AI Coding**（代码 + 契约 + Agent 工具链）做视频创作：把每条片子当成**可维护的软件项目**来立项、迭代、过门禁与交付；并明确这与一般 **AI Video**（对话式 / 提示词端到端出片）的根本不同。
### 1.2 为什么先分清两条路

同一句「用 AI 做一条产品片」，现场往往混成两件事：

| | **一般 AI Video** | **AI Coding 视频（本课）** |
|--|-------------------|---------------------------|
| 人与 AI 的接口 | 聊天框 / 网页生成器 / 巨型提示词 | 仓库里的代码、JSON 契约、skills、CLI |
| 时间轴真相 | 模型「感觉上的」镜头顺序 | Remotion/TSX、scene_plan、FFmpeg 脚本等**可编译产物** |
| 改一处怎么改 | 再聊一轮，常整段重渲 | **diff 一处**（一镜、一词、一 spring），缓存与门禁保住其余 |
| 字与图谁负责 | 常指望一个视频模型顺便烧字、排版 | **可读字 / UI / 图表 → 代码层**；生成模型只做它擅长的运动板 |
| 成功标准 | 「这版好看吗」 | 契约校验 + `copy_lint` + `qc` + `pipeline_gate` + 审片记录 |
| 第二集成本 | 几乎从头再赌 | brand / kit / pipeline def / 模板继承 |
| Agent 角色 | 写更长 prompt、多 Bot 聊天催渲染 | 写/改确定性层；渲染走幂等 API（见 `docs/ltx-coding.md`） |
| 典型失败 | 字糊、角色漂移、无法系列化、费用不可控 | 契约不全、runtime 被静默改掉（本课专门练避免） |

**一句话对照**：一般 AI Video 把视频当成**生成结果**；AI Coding 把视频当成**可维护的软件制品**，生成模型只是流水线里的可选工人。

```text
一般 AI Video：  Brief ──prompt──► 端到端模型 ──► MP4（难复现）

AI Coding：      Brief → 路由 → 契约/代码 → [按需]生成引擎 → 确定性合成 → 门禁/QC → MP4
                      ↑______________ Agent 主要改这里 ______________↑
```

本仓库原则（贯穿全课）：**AI Coding 只碰契约与确定性层；概率渲染固化为幂等接口**（缓存、seed、draft/final、retake），而不是让 Agent 在像素上「自然语言微调坐标」。

### 1.3 本课主张（相对一般 AI Video 的四条）

| 一般 AI Video 习惯 | AI Coding 主张 |
|--------------------|----------------|
| 一条 prompt 直接出成片 | brief → 路由 → 契约 → 引擎 mix → 合成 → 门禁 → 成片 |
| 一个模型包办字、人、运动、BGM | 按镜头职责拆引擎（Remotion / LTX / Blender / Manim / FFmpeg…） |
| 好看靠多抽卡 | `design.md` + brand + `copy_lint` + render-review 证据化 |
| 做完即弃、下条重来 | 模板、品牌、kit、`pipeline_defs`、job 可复用 |

### 1.4 与「AI Video 提示词课 / 工具课」的边界

| 别的课常教 | 本课明确不主攻 / 或降级为子步骤 |
|------------|----------------------------------|
| 如何把 Runway / Kling / Luma 提示写得更长更「电影」 | 提示词由 **compile / lint** 从 brief 生成；人审契约而非堆形容词 |
| 在网页里点生成、肉眼挑片 | Studio / contact sheet / gate；发布级必须 loudnorm + review 哈希 |
| Comfy 手搭或 Agent 动态拼巨型图 | **禁止**；需要时只用固化模板 + 参数注入（`ltx-coding` 硬边界） |
| 多 Bot 聊天编排渲染进度 | **禁止**；用 `ltx_job` / `video_job` 状态机 |

本课教：在 Cursor / Claude Code / Codex 中，用本仓库的 **skills、commands、tools、pipeline_gate**，把需求变成**可重复生产系统**。生成式 AI Video 能力（如 LTX）是系统的一环，不是系统的全部。

### 1.5 学员课前自检（30 秒）

若你默认工作流更接近左边，本课就是来换轨道的：

- [ ] 改字幕 = 重新生成整段视频  
- [ ] 没有 Git 里的场景文件，只有聊天记录  
- [ ] 标题/数字也丢给视频大模型  
- [ ] 第二集无法继承第一集的品牌与时长规则  

右边才是本课毕业标准：改字改代码/文案文件；每镜有 `visual_mode`；过门禁再谈「完成」；项目能跨会话 resume。

### 1.6 把视频制作做成「软件开发项目」的价值（课核）

一般制作把成片当**交付物文件**；本课把片子当**带源码的产品**：源文件在 Git 里，状态在 `project.json`，质量靠门禁，协作靠 diff 与审片记录。价值不在「多一种酷炫工具」，而在下面这些**组织与个人复利**。

#### 对个人创作者 / 开发者

| 价值 | 软件项目类比 | 在视频里长什么样 |
|------|--------------|------------------|
| **可复现** | 同一 commit 可重建产物 | 同 seed / 同契约 / 同 runtime → 可重渲；不是「找不回那次聊天」 |
| **可局部改** | 修一个函数，不重写仓库 | 改一镜文案或 spring；LTX 用 cache / retake，不整片重烧 |
| **可跨会话续作** | issue + 分支状态 | `/video` resume：`phase`、场景表、缺什么一目了然（`lib/project`） |
| **可证明质量** | 测试 + CI 绿了再发版 | `copy_lint` / `qc` / `pipeline_gate` / render hash，而不是「我觉得还行」 |
| **技能可迁移** | 学会框架，下一项目更快 | brand、模板、skills、pipeline def 带走，第二集启动成本断崖下降 |

#### 对团队 / 内容工厂

| 价值 | 软件项目类比 | 在视频里长什么样 |
|------|--------------|------------------|
| **并行与分工** | 前后端按接口协作 | 编剧改脚本、动效改 Remotion、制作跑 job——契约（`scene_plan`）是接口 |
| **评审有对象** | Code Review 看 diff | 审的是契约 diff + contact sheet + findings，不是无上下文的 MP4 甩锅 |
| **知识不进私人硬盘** | README / ADR / 决策日志 | `design.md`、`decision_log.jsonl`、审片记录；新人可接手 |
| **品牌一致可强制** | lint / design tokens | brand + `copy_lint` + 色场按幕；风格漂移可机器拦一部分 |
| **成本与风险可控** | 预算、feature flag、金丝雀 | job `estimate` / 预算帽 / draft→final；坏镜 retake 止损 |
| **Agent 可接力** | CI bot / coding agent | 下一位（人或 Agent）读 `project.json` + skills 接着干，不靠口头复述 |

#### 对业务结果（为什么值得改流程）

```text
一般 AI Video 路径：  单条片「好看」概率 ↑，系列「稳定可运营」概率 ↓
软件项目化路径：      单条片有学习成本，系列吞吐、一致性、改版速度、协作成本 ↑↑
```

一句话：**把视频做成软件项目，买的是「第二集及以后」和「别人能接手」——这是提示词出片买不到的复利。**

#### 软件工程映射速查（课堂挂墙）

| 软件开发 | 本仓库视频工程 |
|----------|----------------|
| 仓库 / monorepo | toolkit + `projects/<name>/` + `brands/` |
| 需求 / ADR | `PLAN.md`、`design.md`、`decision_log.jsonl` |
| API 契约 | `artifacts/scene_plan.json`、LTX `storyboard.json` |
| 源码 | Remotion TSX、脚本、FFmpeg 图、模板配置 |
| 依赖锁定 | `render_runtime`、pipeline def、brand 引用 |
| 本地开发 | Remotion Studio / HyperFrames preview |
| 单元/静态检查 | `copy_lint`、prompt lint、storyboard validate |
| CI 门禁 | `pipeline_gate` compose / complete |
| 构建产物 | `out/*.mp4` + loudnorm master |
| Release 笔记 / QA | `render_review.json` + contact sheet |
| 包 / 设计系统 | templates、`lib/components`、kit |
| Coding Agent | Cursor / Claude Code + `.cursor/skills` + `uv run tools/...` |

---

## 2. 学习目标

学完后，学员应能独立完成以下事项：

0. **辩异（课魂）**：用自己的话说明 AI Coding 出片与一般 AI Video 出片在接口、时间轴真相、改动粒度、职责拆分上的差异，并各举一个适用 brief。  
0b. **项目化价值**：能向非技术同事说明「为什么要把片子当软件项目做」（至少点到：可复现、可局部改、可接手、可门禁、第二集成本）。  
1. **选型**：根据 brief 选择四车道之一，并说明 job 路线与 session 路线的取舍。  
2. **立项**：创建 `projects/<name>/`，写入 `design.md`、`VOICEOVER-SCRIPT.md`、`pipeline.yaml`，并锁定 `render_runtime`；用 Git 管理源文件而非只存 MP4。  
3. **契约**：编写/校验 `artifacts/scene_plan.json`（含 `delivery_promise`、`shot_intent`、`visual_mode`）。  
4. **AI Coding 工作法**：在 Agent IDE 中按 skills/rules 驱动；一回合一小改；会读 registry / 会调 `uv run tools/...`；知道 Agent 只改确定性层。  
5. **合成**：至少走通一条 Generate 车道（Remotion）与一条 Job 车道（`video_job.py`）。  
6. **音画**：用 toolkit 生成旁白，按词预算与 `sync_timing` 驱动时长。  
7. **质检**：`copy_lint` → `qc.py --project` → 渲染 → `qc.py --render --fix` → contact sheet → render-review。  
8. **门禁**：对 story/session 项目通过 `pipeline_gate --stage compose` 与 `--stage complete`。  
9. **复用与接力**：沉淀 brand / kit / 模板；写出「下一会话 / 下一 Agent 如何 resume」说明。
---

## 3. 受众与前置

### 3.1 目标学员

| 画像 | 动机 |
|------|------|
| 技术内容创作者 / 开发者关系 | 把产品、教程、发布说明做成系列片 |
| AI 应用工程师 | 把「视频」做成 Agent 可调用的产线能力 |
| 独立工作室 / 小团队制作人 | 用代码与门禁替代一次性剪辑台账 |
| 高校 / 训练营讲师 | 用真实开源流水线做项目课 |

### 3.2 前置要求

**必备**

- 能读写 Markdown；会用终端（Windows / macOS / Linux 任一）
- 了解 Git 基本操作；Node.js 22+ 可用
- 能用 Cursor 或同类 Agent IDE 打开本仓库并执行命令

**加分（非硬门槛）**

- 基础 React / TypeScript（Remotion 场景）
- 基础 Python（调用 `uv run tools/...`）
- 接触过 FFmpeg 或任意 NLE

### 3.3 环境清单（开课前检查）

```text
Node.js 22+
uv（Python 工具统一入口）
FFmpeg
本仓库 uv sync 成功
可选：Modal / ElevenLabs / Ideogram 等（按模块启用）
机器自检：uv run tools/cursor_ecosystem_doctor.py
```

最低可上课路径：**仅 Node** 即可渲染 `examples/hello-world`；完整产线建议完成 `uv sync` 与 `/setup` 等价配置。

---

## 4. 课程结构总览

### 4.1 学时建议

| 形态 | 建议时长 | 说明 |
|------|----------|------|
| 精讲工作坊 | 2.5–3 天（16–20h） | M0–M5 + MA/MB 精简 + 迷你成片 |
| 标准训练营 | 7 周（每周 1 次课 + 作业） | 全模块含 AI Coding 专章 + Capstone |
| 高校学期课 | 10–12 周 | 加选修引擎、Agent 产线、评图工坊 |

### 4.2 模块地图

```text
M0 【课魂】AI Coding vs 一般 AI Video + 仓库导航
M1 环境、品牌与第一次「代码可渲染」片
MA 【项目化】视频仓库即软件项目：Git、phase、协作价值
MB 【AI Coding】Agent / Skills / Rules / 迭代纪律 / 提示词编译
M2 词预算、旁白与时间轴契约（确定性层）
M3 Remotion：代码即时间轴（相对「整段再生」）
M4 Agent Job：规格驱动出片（相对「网页点生成」）
M5 项目门禁：scene_plan / pipeline_gate / complete（≈ CI）
M6 多引擎：生成模型只做工人，不接管整条片
M7 质检、发布与系列复用（第二集成本）
MC 【进阶 AI Coding】把产线暴露给 Agent（MCP / catalog / 无头）
Capstone 可复用软件化视频项目交付
```

### 4.3 能力螺旋（贯穿全课）

每模块都强制走同一闭环，只是深度递增；并在作业里写两句：

1. **这一步若用一般 AI Video 会怎么做、差在哪里**  
2. **这一步对应软件开发里的哪一类实践（契约 / lint / CI / code review / resume）**

```text
Brief → Lane 选择 → 契约/代码 → [按需]生成引擎 → 确定性合成 → QC → Review → 复用沉淀
         └── Agent 主战场：改这里，而不是在聊天里改像素 ──┘
```
---

## 5. 分模块方案

### M0｜课魂：AI Coding vs 一般 AI Video + 仓库导航（0.5–1 天 / 第 1 课）

**目标**：能稳定区分两条创作路径；能在仓库中找到「确定性层」入口。

**讲授要点**

- 用 §1.2 对照表开场：同一 brief 的两种做法（建议现场演「改一行字幕」：代码改 vs 整段重生成）
- 四车道：Generate｜Studio+templates｜Edit footage｜Timeline MCP（见 `docs/cursor-ecosystem.md`）——车道是 **AI Coding 生态选路**，不是「再找一个生成网站」
- Job vs Session：`video_job.py` 无人值守 vs 模板会话迭代
- 引擎 mix：默认 Remotion（代码时间轴）；LTX 等只在 `visual_mode` 需要运动板时引入
- 权威索引：`_internal/toolkit-registry.json`、`uv run tools/video_job.py catalog`
- 反模式（对照一般 AI Video）：无契约直接烧字给 LTX；多 Bot 催渲染；无门禁写空 `render_review`；静默改 `render_runtime`

**实训**

1. **辩异作业**：给定 3 个 brief，各判「更适合一般 AI Video / 更适合 AI Coding / 混合」，各写 ≤40 字理由（必须点到：时间轴真相或改动粒度或字图职责）  
2. 阅读 `skills/video-toolkit/SKILL.md` 路由表，再为另外 2 个 brief 选 job 或 session  
3. 跑 `uv run tools/video_job.py catalog`，挑出 3 个 demo，标注每个 demo 的「确定性层」是什么（Remotion / moviepy / job spec…）

**验收**

- 能口述：生成模型是工人，不是整条产线；本仓库是枢纽，旁白/品牌/QC 默认留在 toolkit  
- 能举出至少 2 条「一般 AI Video 做得到但系列化会崩」的例子

---

### M1｜环境、品牌与第一次可渲染片（第 1–2 课）

**目标**：本机可预览、可导出；理解 brand 作为复用单元（设计系统雏形）。

**讲授要点**

- `docs/getting-started.md`：hello-world 两分钟路径
- Cursor 适配：`uv run scripts/migrate_to_cursor.py --force`
- Brand：`brands/<name>/`（`brand.json`、`voice.json`、`copy.md`）——类比 design tokens
- 设计方向：`design` 工作流 → `design.md`；色场按「幕」变，不按「镜」乱变

**实训**

1. `examples/hello-world`：`npm install` → Studio → 改一处文案 → `npm run render`  
2. 复制或新建一个最小 brand，改主色与字体名，在示例中引用

**验收**

- 产出本地 MP4；brand 字段可被第二人复用

**参考**

- `docs/creating-brands.md`
- `.claude/commands/brand.md` / `.cursor/skills/brand`

---

### MA｜视频仓库即软件项目（第 2 课）

**目标**：把「片子」立项成「项目」：有状态、有历史、可协作、可 resume——吃透 §1.6 的价值。

**讲授要点**

- 为什么 MP4 不是源码：源码 = 脚本 + 场景代码 + 契约 + brand；MP4 是 build artifact  
- `projects/<name>/project.json`：phase 生命周期（planning → … → complete），类比发布阶段  
- 多会话：`/video` 扫描与 resume；`lib/project` 的意图 vs 文件系统对账  
- Git 纪律：提交契约与代码，大媒体按团队约定（LFS / 外置）；**禁止只交成片不交工程**  
- 协作评审：PR/变更说明写「改了哪一镜、为何、如何验证」（Studio / gate / sheet）  
- `decision_log.jsonl`：创意与 runtime 决策可追溯（轻量 ADR）

**实训**

1. 新建或复制一个 `projects/<name>/`，填写 `project.json` 最小字段，故意切到错误 phase 再纠正  
2. 对文案做一次「小改」，用 Git diff 展示给同伴审（模拟 Code Review）  
3. **价值陈述作业（≤150 字）**：写给虚构老板——「我们把视频当软件项目做，三个月后多得到什么」

**验收**

- 能指着目录说明：哪些是源、哪些是产物、phase 卡在哪、下一会话从哪继续  
- 价值陈述点到可复现 / 可接手 / 第二集成本中至少两项

**参考**

- `lib/project/README.md`
- `docs/project-pipeline.md`（文件表）
- `.claude/commands/video.md` / `.cursor/skills/video`

---

### MB｜AI Coding 工作法：Agent、Skills、Rules（第 2–3 课）

**目标**：会用 Agent **写视频工程**，而不是只用 Agent **聊出片**；建立可复制的人机协作纪律。

**讲授要点**

- **AI Coding 在本仓库的定义**：人提 brief → Agent 读 skills/rules → 改确定性文件 → 调 CLI 工具 → 人审 Studio/gate  
- 入口分层：  
  - always-on rules（如 `.cursor/rules/ai-coding-video.mdc`）  
  - command wrappers（`/video`、`/design`、`/generate-voiceover`…）  
  - domain skills（`.claude/skills/*`、bridge skills）  
  - registry：`_internal/toolkit-registry.json` / `video_job.py catalog`  
- **Agent 允许区 vs 禁区**（对照 `docs/ltx-coding.md`）：  
  - 允许：契约、脚本、Remotion、brief→compile、跑 doctor/gate  
  - 禁止：动态拼巨型 Comfy、多 Bot 催渲染、自然语言微调像素坐标、LTX 烧可读字  
- **迭代纪律（Coding 味）**：一回合只改一处运动 / 一个契约字段；先 lint 再花钱渲染  
- **提示词即编译产物**：`ltx_storyboard compile` / job expander——人维护 brief 字段，不堆散文  
- **给 Agent 的上下文怎么写**：指路径、指阶段、指验收命令（像写给同事的 ticket）

**实训**

1. 在 Cursor（或同等环境）打开本仓库，让 Agent **只改** hello-world 或自建项目中的一处文案/时长，要求输出 diff 说明；禁止「重写整个场景文件」  
2. 写一张「给 Agent 的任务卡」模板并实跑一次（含：lane、要改的文件、禁止事项、验收命令）  
3. 跑一次 `copy_lint` 或 storyboard `lint-prompt`，体验「静态检查先于生成」  
4. （选做）阅读一个 bridge skill，画出「Agent 应调用的工具顺序」三步图

**验收**

- 能口述 Agent 主战场在确定性层；能出示一次「小 diff」而非整文件重写  
- 任务卡含验收命令；至少一次 lint 先于渲染的操作记录

**参考**

- `.cursor/skills/ai-coding-video/SKILL.md`
- `docs/cursor.md`、`docs/ltx-coding.md`
- `.cursor/skills/openmontage-patterns/remotion-iteration-protocol.md`

---

### M2｜词预算、旁白与时间轴契约（第 3–4 课）
**目标**：用旁白驱动时长，而不是先画再硬塞字。

**讲授要点**

- 阅读语速约 2.4–2.5 词/秒；屏上字停留：0.5s + 0.3s/词（`motion-craft`）
- `VOICEOVER-SCRIPT.md` 写法；`copy_lint.py` 是公开文案第一道滤网
- `voiceover.py` / `/generate-voiceover`；`sync_timing.py --apply`
- 场景类型与旁白密度（见 `docs/timing.md`）

**实训**

1. 写 45–60 秒脚本（≤150 词），跑 `copy_lint` 直到通过  
2. 生成旁白（可用免费路径或课堂共用密钥），测量时长并回写配置

**验收**

- 脚本词数与目标时长匹配；无违禁 AI 套话；音轨时长可解释画面长度

---

### M3｜Remotion Generate 车道（第 3–4 课）

**目标**：把「代码即时间轴」练成默认出片方式——这是 AI Coding 相对一般 AI Video 最直观的体感差。

**与一般 AI Video 的对照（课内必讲）**

| 一般 AI Video | 本模块 AI Coding |
|---------------|------------------|
| 改标题 = 再生成一段 | 改 TSX/文案 → Studio 即时预览 → 同 seed 可复现渲染 |
| 运动靠模型「感觉」 | spring / ease / 帧数写在代码里，角色可审查 |
| 整片一次出 | 一回合只改一处运动（iteration protocol） |

**讲授要点**

- Lane 1 默认：`remotion-bridge`；Studio 短循环：一回合只改一处运动  
- `visual_mode`：`code_motion`｜`generated_plate`｜`hybrid`（生成板是插件，不是默认整片）  
- Remotion 媒体约束：`OffthreadVideo` / `Audio`，禁止裸 `<video>`  
- 组件偏好：`Stage`/`Cursor`、图表组件、硬 wipe 转场  
- 文档获取：`.md` URL / remotion-docs，不用已停的 Remotion MCP
**实训（二选一）**

| 轨道 | 模板/示例 | 交付 |
|------|-----------|------|
| A 产品说明 | `product-demo` 或 howto 片段 | 3–5 场景可 Studio 预览 |
| B 合成 UI | `synthetic-ui-demo` 方法 | 1 条可点击路径的重建界面 |

**验收**

- Studio 可预览；`visual_mode` 已标注；无裸 HTML video

**参考**

- `.cursor/skills/remotion-bridge`
- `.cursor/skills/openmontage-patterns/remotion-iteration-protocol.md`
- `docs/reference-cases/remotion-agent-medium.md`

---

### M4｜Agent Job：brief → QC 成片（第 4–5 课）

**目标**：掌握无人值守 job 路线；分清「规格驱动产线」与「网页点一下生成」不是一回事。

**与一般 AI Video 的对照（课内必讲）**

| 一般 AI Video 网页生成 | 本模块 Agent Job |
|------------------------|------------------|
| 黑盒；难估费用与步骤 | `estimate` / 预算帽 / `receipts.jsonl` |
| 失败常整单作废 | `resume`：已买资产跳过，从缺失步继续 |
| 字画常同一模型 | 规格里拆开：Ideogram 扛字、LTX 扛运动、合成与 QC 固定 |
| 结果难进系列仓库 | job 落盘到可 QC、可归档的工程目录 |

**讲授要点**

- `video_job.py`：`estimate` → `submit` → `status` → `result`  
- 规格驱动：`concept-explainer-short`；Ideogram 扛字、LTX 扛运动  
- 预算帽、`resume`、收据 `receipts.jsonl`  
- 何时不该用 job：需要读源码重建 UI、强品牌片、长故事片（应改 session / AI Coding 深迭代）
**实训**

1. 写一份 30s / 9:16 或 16:9 spec（可先 `estimate --dry` 思维）  
2. 提交 job（课堂可共用额度或只做到 estimate + 本地 silent build）  
3. 解读 job 日志：哪一步花钱、哪一步可跳过

**验收**

- 能解释 job 流水线各阶段；能说出 2 个「必须改用 session」的 brief

**参考**

- `docs/agent-video-jobs.md`
- `examples/sky-blue-short`（若在仓库中）/`examples/quick-spot`

---

### M5｜项目门禁与 scene_plan（第 5–6 课）

**目标**：把「感觉不错」变成可机器校验的阶段门——视频流水线里的 **CI / release gate**。

**软件项目类比（课内必讲）**：`scene_plan` ≈ API 契约；`pipeline_gate` ≈ CI；`render_review` + hash ≈ 发版签字；空 findings 过 complete ≈ 伪造测试通过。

**讲授要点**

- `init_pipeline.py` + `pipeline_defs/`（teacher-explainer / story-film / ltx-segment-film 等）  
- 关键物：`pipeline.yaml`、`artifacts/scene_plan.json`、`MOTION.md`、`decision_log.jsonl`  
- 阶段：`research → script → motion_md → … → compose → qc → complete`  
- `pipeline_gate.py --stage compose|complete`  
- complete 前必须真实审片并写 `artifacts/render_review.json`（禁止空 findings 先过门）

**实训**

1. 对既有或新建项目执行 `init_pipeline.py`  
2. 补齐 `scene_plan` 最小字段并跑 compose gate  
3. 故意制造一处缺失（如无 `delivery_promise`），观察 gate 失败信息并修复

**验收**

- compose 通过有 checkpoint；能说明 complete 与 render hash 绑定关系

**参考**

- `docs/project-pipeline.md`
- `.claude/skills/video-design/render-review.md`

---

### M6｜多引擎组合（选修加深 / 第 6–7 课）

**目标**：按镜头职责选型——生成模型是**工人**，不是「全片一个 AI Video 模型」。

**与一般 AI Video 的对照（课内必讲）**

| 一般 AI Video | AI Coding 多引擎 |
|---------------|------------------|
| 一个模型：运动 + 字幕 + UI | LTX 只做 3–8s 无字动态；字/UI/口型旁白回 Remotion/TTS/FFmpeg |
| 坏一镜常重渲全片 | `--cache` + `ltx_retake` 时间窗止损 |
| Agent 拼 Comfy / 多 Bot 催跑 | `ltx_job` 状态机；LLM 只写 prompt/看图打分 |

**讲授要点（按需选讲）**

| 引擎 | 职责 | 入口 |
|------|------|------|
| LTX | 运动板/I2V；禁止可读标题烧字 | `docs/ltx-coding.md`、`ltx_job`、storyboard 契约 |
| Blender | 3D 产品/角色/ident（可选安装） | `blender_render.py doctor` |
| Manim | 图解随旁白展开 | `manim_render.py` |
| HyperFrames | HTML 标题/版式运动 | `hyperframes-bridge` |
| OpenMotion 等 | Studio 精修车道 | `docs/cursor-ecosystem.md` |

**硬规则（课堂必背）**

- AI Coding 只碰契约与确定性层；生成渲染走幂等接口与缓存  
- LTX：storyboard validate → lint/cache → draft/final → QC；不让 Agent 手写巨型 Comfy 图  
- 多引擎成片用 FFmpeg concat / 项目 assemble，最终统一 `qc.py --fix`
**实训（选一）**

1. `examples/ltx-storyboard`：validate + dry-run job  
2. Manim 或 Blender doctor 通过后渲染 3–5s 透明/普通 clip，嵌进 Remotion  
3. 纪录片静帧路线：`documentary-stills` 的 research/asset_manifest 概念走查

**验收**

- 书面说明本片每个镜头的引擎与 `visual_mode`；无「可读字交给 LTX」

---

### M7｜质检、发布与系列复用（第 7–8 课）

**目标**：把单片做成可运营的系列资产——这是一般 AI Video 最弱、AI Coding 最强的一段。

**与一般 AI Video 的对照（课内必讲）**：抽卡成片难继承；本课用 brand / kit / loudnorm / cutdown 让「第二集」成为工程问题而非运气问题。

**讲授要点**

- `qc.py`：项目检 → 渲染检 → loudnorm（模板不自带响度归一）  
- `contact_sheet.py` + render-review 六维（视觉/节奏/文字/事实/品牌/音频）  
- 改版工具：`redub` / `cutdown` / `captions` / `addmusic`  
- 发布：`/publish`、`youtube_upload.py`；元数据同样过 `copy_lint`  
- 系列：`docs/series.md`、kit、共享 brand、episode 状态
**实训**

1. 对成片跑完整 QC + loudnorm  
2. 做一版 9:16 cutdown 或红配音  
3. 写下一集的「复用清单」：哪些文件可直接继承

**验收**

- 有 loudnorm master；有 contact sheet；有至少一项二次分发产物

---

### MC｜进阶 AI Coding：把产线暴露给 Agent（选修 / 第 7–8 课）

**目标**：让「做视频」变成 Agent 可调用的能力（API/CLI/MCP），而不仅是人在 IDE 里点一次。

**讲授要点**

- `video_job.py catalog` / MCP：`video_catalog`——Agent 先问「能做什么」再动手  
- `estimate → submit → status → result`：长任务异步化（类比 CI job / 队列）  
- `docs/agent-video-jobs.md`：预算帽、resume、收据——Agent 运行时的成本与幂等  
- 可选：`video_mcp.py`、四车道 sibling 的 bridge（只讲选型，不强制安装）  
- **人机分工**：Agent 跑产线；人做 lane 决策、品牌红线、最终审片签字  
- 反模式：把 Agent 当成「无限重试抽卡机」；不设 max-usd / 不写验收

**实训**

1. 写一份「Agent 可执行」的 brief→spec（或 `estimate`），附预算与成功标准  
2. 设计一张「无头出片」流程图：哪些步骤可自动、哪一步必须人工 approve  
3. （选做）用 catalog 回答一个虚构用户的「你能做什么」，列出 3 条带 demo 的路线

**验收**

- 流程图含人工闸门；spec/estimate 可被另一学员按步骤执行  
- 能说明 catalog 为何优于「凭记忆吹能力」

**参考**

- `docs/agent-video-jobs.md`、`skills/video-toolkit/SKILL.md`
- `docs/cursor-ecosystem.md`

---

## 6. Capstone｜可复用产线交付
### 6.1 题目（三选一）

| 题号 | 题目 | 主车道 | 必须门禁 |
|------|------|--------|----------|
| C1 | 产品/工具教程短片（howto 气质，≥2 章或 ≥60s） | Generate + Remotion | compose + complete |
| C2 | 概念短片 Job 产线（可提交或本地等价 silent 流水线） | Job | estimate/预算说明 + QC |
| C3 | 混合引擎故事或教学片（Remotion + LTX/Manim/Blender 至少其一） | Generate + 多引擎 | scene_plan + LTX/引擎契约 |

### 6.2 交付物清单（评分用）

```text
projects/<name>/
  project.json          # phase、render_runtime、brand
  design.md
  VOICEOVER-SCRIPT.md
  pipeline.yaml         # 适用项目必有
  artifacts/
    scene_plan.json
    render_review.json  # 真实审片，非空 findings 敷衍
    checkpoint_*.json
  out/
    *.loudnorm.mp4
    *.sheet.png
README-COURSE.md        # 必含：① AI Coding vs 一般 AI Video
                        #       ② 本片作为「软件项目」的价值（给老板看的一段）
                        #       ③ 下一会话/Agent 如何 resume
                        # 另含：路由理由、引擎 mix、复用说明、成本记录、Agent 任务卡样例
```

### 6.3 评分维度（建议 100 分）

| 维度 | 分值 | 看什么 |
|------|------|--------|
| 辩异与项目化价值 | 15 | 对照一般 AI Video；说清软件项目化收益；Lane / job·session 合理 |
| 契约与 AI Coding 过程 | 20 | scene_plan / 词预算 / visual_mode；有小 diff 与 Agent 任务卡痕迹 |
| 成片质量 | 20 | 节奏、可读性、品牌一致；无硬伤（黑场/不同步） |
| 工程门禁 | 20 | copy_lint、qc、pipeline_gate、review 哈希匹配 |
| 可复用与可接力 | 25 | brand/kit；下一集与 resume 说明；他人/Agent 可按文档续作 |

不及格红线：说不清 AI Coding vs AI Video 或项目化价值；只有 MP4 无工程；伪造 empty review；LTX 烧可读标题；未 loudnorm 却声称发布级。

---

## 7. 周课表示例（7 周训练营）

| 周 | 主题 | 课内 | 作业 |
|----|------|------|------|
| W1 | M0 + M1 | 辩异 + hello-world + brand | 个人 brand + 第一支静默片 |
| W2 | MA + MB | 软件项目化价值 + Agent/Skills 纪律 | 价值陈述 + Agent 任务卡 + 一次小 diff |
| W3 | M2 | 脚本、copy_lint、旁白、sync | 60s 脚本 + 音轨对齐 |
| W4 | M3 | Remotion Studio 迭代（一回合一改） | 3–5 场景可预览工程 |
| W5 | M4 + M5 | Job 与 pipeline_gate（CI 思维） | 立项 + compose 通过 |
| W6 | M6 + M7 | 多引擎 + QC/系列复用 | 非 Remotion clip 合入或 cutdown |
| W7 | MC（选）+ Capstone | Agent 产线 / 终审演示 | Capstone：工程 + 成片 + resume 说明 |

两天半工作坊压缩：D1 = M0–M1 + MA 价值 + MB 精简；D2 = M2–M3；D3 = M4–M5 + 迷你 Capstone（M6/MC 选修）。
---

## 8. 教法与课堂运营

### 8.1 教学原则

1. **先辩异再动手**：开课与结课都要能说清 AI Coding ≠ 一般 AI Video（§1.2）。  
2. **先讲项目化价值**：§1.6 挂墙；作业交工程不交「裸 MP4」。  
3. **先契约后像素**：没有 `scene_plan` / 词预算，不开放生成算力。  
4. **一回合一改**：Agent/Studio 迭代纪律，避免整文件重写或整段再生。  
5. **证据化验收**：gate 日志、contact sheet、render hash，不以口头「感觉好」结课。  
6. **成本可见**：job estimate、Modal/TTS 用量写进 README-COURSE。  
7. **公开文案过滤**：凡对人可见的字，先 `copy_lint`。  
8. **生成模型降级为工人**：字/UI/旁白默认不进视频大模型。  
9. **为下一任作者设计**：每个项目留下 resume 说明（人与 Agent 都能接着干）。

### 8.2 推荐课堂节奏（单次 2h）

```text
15' 概念地图（对照仓库真实路径）
25' 现场演示（讲师操作一条最短路径）
60' 学员实训（助教巡场）
15' 门禁抽检 + 常见失败复盘
5'  作业与下一课契约文件预告
```

### 8.3 失败案例库（建议课中展示）

- 屏上字未留够停留时间 → 观众读不完  
- 每场换色 → 视觉噪声（对照「按幕换色场」）  
- job 路线硬做产品 walkthrough → 应改 synthetic UI session  
- complete 前空 `findings: []` → gate 或人工评审拒绝  
- LTX 提示含 `Shot 1:` / 要求烧字 → prompt lint 拦截示范  
- 只交 MP4、工程目录缺失 → 对照 §1.6「没有源码的产品」  
- Agent 一轮重写整个 `src/` → 违反 MB 迭代纪律，当场回滚示范

---

## 9. 教材与仓库映射

| 课程模块 | 优先阅读 | 优先命令/工具 |
|----------|----------|----------------|
| M0 | `skills/video-toolkit/SKILL.md`、`docs/cursor-ecosystem.md` | `video_job.py catalog`、`cursor_ecosystem_doctor.py` |
| M1 | `docs/getting-started.md`、`docs/creating-brands.md` | hello-world、`/brand` |
| MA | `lib/project/README.md`、`docs/project-pipeline.md` | `/video`、Git diff、`project.json` |
| MB | `.cursor/skills/ai-coding-video`、`docs/cursor.md`、`docs/ltx-coding.md` | skills / rules、任务卡、lint 先于渲染 |
| M2 | `docs/timing.md`、`docs/voiceover.md` | `copy_lint.py`、`voiceover.py`、`sync_timing.py` |
| M3 | remotion-bridge、motion-craft、iteration-protocol | Studio、`npm run render` |
| M4 | `docs/agent-video-jobs.md` | `video_job.py` |
| M5 | `docs/project-pipeline.md` | `init_pipeline.py`、`pipeline_gate.py` |
| M6 | `docs/ltx-coding.md`、`docs/blender.md`、`docs/manim.md` | `ltx_job`、`blender_render`、`manim_render` |
| M7 | `docs/qc.md`、`docs/repurposing.md`、`docs/youtube-upload.md` | `qc.py`、`contact_sheet.py`、`/publish` |
| MC | `docs/agent-video-jobs.md`、`skills/video-toolkit` | catalog / estimate / MCP（可选） |

配套设计文档：`docs/ltx-coding-plan.md`（LTX 工程化差距与阶段，可选进阶阅读）。
---

## 10. 评估与认证建议

### 10.1 过程性

- 每周提交「契约 diff」：脚本 / scene_plan / design 增量，而非只交 MP4  
- 两次同伴审片：用 render-review 清单互评

### 10.2 终结性

- Capstone 现场 8 分钟：2 分钟讲「为何不是一般 AI Video + 软件项目化价值」+ 路由与 resume，6 分钟播片 + 答门禁问题  
- 通过标准：评分 ≥70 且无红线项；口头辩异或项目化价值说不清者补考后再授徽章

### 10.3 可选徽章

| 徽章 | 条件 |
|------|------|
| Pipeline Operator | compose + complete 真实通过 |
| Job Runner | 独立完成一次 job 或等价本地流水线 |
| AI Coding Operator | 有合规小 diff + Agent 任务卡 + lint-before-render 记录 |
| Multi-Engine | 成片含 ≥2 类引擎且职责说明正确 |
| Series Ready | brand + 第二集启动文档齐全 |
| Handoff Ready | 另一学员仅凭 README 能 resume 并改成功一处 |
---

## 11. 风险与合规（开课须知）

- API / GPU 费用：课堂统一预算帽；作业默认 draft / 本地 silent  
- 版权：素材进 `asset_manifest`；gate 只查声明，不替代法律审核  
- 品牌与人物：克隆音色、真人参考需授权；课程默认使用公开/自制素材  
- 许可证：引入 OpenMotion / Pireel 等 sibling 时遵守各项目许可，不擅自 vendoring AGPL 入主仓

---

## 12. 开课检查清单（讲师）

- [ ] 仓库可 clone；`examples/hello-world` 可 Studio / render  
- [ ] `uv sync` 在演示机完成；`copy_lint` / `qc.py --help` 可用  
- [ ] 演示用 brand 与示例项目已预热  
- [ ] 算力密钥与预算帽策略已定（或明确「本班只跑 dry-run」）  
- [ ] Capstone 评分表打印/在线表单就绪  
- [ ] 助教熟悉 `pipeline_gate` 常见失败信息

---

## 13. 课程演进路线（可选）

| 阶段 | 内容 |
|------|------|
| v1（本方案） | M0–M7 + MA/MB/MC + Capstone；课核=辩异 + 软件项目化价值 + AI Coding 工作法 |
| v2 | MC 加深：MCP 实装、无头 session、多 Agent 只读契约协作（仍禁多 Bot 催渲染） |
| v3 | 系列化内容工厂：Dramatron → MOTION → engines → 多集日历 |
| v4 | 与教学产品结合：teaching-explainer / OpenMAIC 课堂片专项 |
---

## 14. 附录 A：90 秒电梯稿（对外招生用）

> 市面上的 AI Video，多半是「提示词进、成片出」：改个字幕常常整段重来，第二集很难继承第一集，人也很难接手。  
> **Coding_video** 教你把视频制作**当成软件开发项目**：源码进 Git，状态进 `project.json`，质量靠门禁，协作靠 diff 与审片记录。  
> 再用 **AI Coding** 加速——在 Cursor 里让 Agent 改契约与代码，而不是在聊天里改像素；生成模型只当工人。  
> 你带走的不是一条偶然好看的片，而是可复现、可接力、能开第二集的产线。## 附录 B：最短课堂演示路径（30 分钟）

```bash
# 1) 静默可渲染
cd examples/hello-world && npm install && npm run studio

# 2) 工具链
cd ../..   # 回到 toolkit root
uv run tools/copy_lint.py --text "Ship the sprint demo today"
uv run tools/video_job.py catalog
uv run tools/cursor_ecosystem_doctor.py

# 3) 门禁概念（指向任一已 scaffold 项目）
uv run tools/pipeline_gate.py --project projects/<demo> --stage compose
```

## 附录 C：术语速查

| 术语 | 含义 |
|------|------|
| AI Video（一般） | 以提示词/网页生成为主、端到端出片；时间轴与改动难进仓库 |
| AI Coding（视频） | 以代码、契约、Agent 工具链为主；生成模型受约束地嵌入流水线 |
| 视频软件项目化 | 把片子当带源码的产品：Git、phase、契约、CI 式门禁、可 resume |
| 确定性层 | 可编译、可 diff、可门禁的部分：TSX、JSON、脚本、FFmpeg 图 |
| 概率渲染 | LTX 等扩散/生成步骤；须契约、缓存、draft/final、QC 约束 |
| Skill / Rule | 给 Agent 的标准作业程序与硬约束（本仓库 `.cursor` / `.claude`） |
| Agent 任务卡 | 写明 lane、文件、禁区、验收命令的短工单 |
| Lane | 四类生产方式之一 |
| Job | 规格驱动、可轮询的无人值守出片 |
| Session | 模板内迭代、需 Studio/审片的工作会话 |
| Resume | 跨会话按 `project.json` / 场景表继续，不靠口头复述 |
| scene_plan | 镜头级机器可读契约（≈ API contract） |
| visual_mode | 镜头画面来源：代码运动 / 生成板 / 混合 |
| pipeline_gate | 阶段门禁执行器（≈ CI） |
| render_runtime | 锁定的合成运行时，禁止静默更换 |
| copy_lint | 公开文案风格与禁词检查（≈ 静态检查） |
| loudnorm | 发布响度归一（通常 -14 LUFS 路径） |

---

## 文档维护

- 课程方案路径：`docs/courses/coding-video-curriculum.md`  
- 仓库能力变更时：同步更新「仓库映射」表与 Capstone 红线  
- 建议每个正式开班后追加一节「开班纪要」链到本文件末尾（日期、班型、调整项）

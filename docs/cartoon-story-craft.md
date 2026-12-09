# Cartoon story craft

系统能力入口。**先建系统，不重渲影片。**

## 一键

```bash
uv run tools/cartoon_run.py --project examples/cartoon-pack-smoke --ts
uv run tools/cartoon_selftest.py
```

## 就绪矩阵

| 能力块 | 状态 |
|--------|------|
| scaffold / compile / pose / gates / scene_plan | 有 |
| placement 占位闸门（look-still 前） | 有 |
| shot packets | 有 |
| story flows（gag/odd-couple/token） | 有 |
| xsheet expand/validate | 有 |
| expression / mouth / secondary / on-twos | 有 |
| take / safe zone / jump shadow | 有 |
| spelling lipsync cues（开片前） | 有 |
| lipsync → preview / ExpressionLayer | 有 |
| prop 状态机（含 PropActor） | 有 |
| CJK 口型启发式 | 有 |
| CutoutActor 二次运动 / on-twos | 有 |
| readiness 汇总（不开片） | 有 |
| look-still 捕获辅助 | 有 |
| CutoutActor take 甩头 | 有 |
| green split / motion QA | 有 |
| HTML stick preview | 有 |
| 开源蒸馏索引 | 有（`references/sources.md`） |
| 影片重生成 | **关闭** |

## Remotion（开片后）

`ActionStage` / `CutoutActor` / `PropActor` / `ExpressionLayer` / `PlateStack` / `BeatWipe`  
助手：`onTwos` / `lineBoil` / `secondarySpring` / `takeAmount` / `safeZone` / `mouthFromText` / `mouthAtFrame` / `jumpShadowLift` / `propStateAt`  
模板：`templates/CartoonFilm.tsx`

读 `references/story-flows.md`、`readiness-checklist.md`、`secondary-motion.md`、`film-regen-gate.md`。

# 素材库（人物 / 动作 / 场景 / 镜头 / 道具 / 音效 / 灯光）

```bash
uv run tools/blender_render.py library
uv run tools/blender_render.py library --json
```

库中的角色卡和预设是制作描述，不是单个下载模型的来源或授权记录。把模型、贴图或 HDRI 放入项目时，
请在 `artifacts/asset_manifest.json` 记录项目内路径、来源、声明的许可和审批状态；具体格式见
`schemas/artifacts/asset_manifest.schema.json`。流水线只检查这些声明和本地文件，不会核实许可条款或第三方授权。

## 1. 人物库 (`assets/blender/cast/`，67)

按 blender-skills 的 `character-archetypes` 分类：日常角色（学生/导师/家长/祖父母/医生/设计师/工程师/画家/厨师/歌手）+ 现代职业/创作/运动/科技原型（创业者/研究员/播客主播/升学顾问/校长/程序员/高中生/体育生/独立音乐人/摄影导演/赛博跑者/智者长老/机甲驾驶员 `mecha_pilot_kai`/甜点师 `chef_pastry_mimi`/游戏主播 `gamer_streamer_k`/建筑师 `architect_lin`/植物生态学家 `botanist_ye`/雕塑家 `sculptor_chen`/珠宝设计师 `jeweler_su`/特效师 `vfx_artist_lei`）+ 职业原型（侦探/牛仔/士兵/农夫/护士/水手/宇航员/小骑士/小巫师/海盗/科幻舰长 `scifi_captain_xing`）+ 奇幻与二次元（精灵/矮人/吸血鬼/僵尸/外星人/机器人/忍者/超级英雄/武士/小丑/大法师 `wizard_archmage_mo`/二次元偶像 `anime_idol_miku`，用 hex 皮肤色描绘种族）。

在任意 `spec.json` 的 `cast` 数组中可直接通过 `preset` 或 `from: "lib:<name>"` 引用，并可局部覆写服装/颜色：

```json
"cast": [
  {"id": "lead", "preset": "doudou", "clothes": {"top_color": "#1B5E3B"}},
  {"id": "guide", "from": "lib:teacher_lin"}
]
```

新增人物：在 `assets/blender/cast/<name>.json` 添加角色卡（`clay_person` 参数化描述，或通过 `blender_render.py fit` 绑定外部模型后的 `"model": "<name>.blend"`），并用 `blender_render.py sheet` 预览验证。

### 外部人物生成 / 毛发 / 服饰库（不进仓库，Blender 内/外下载）

| 库                               | 许可                         | 接入点                                                   |
| ------------------------------- | -------------------------- | ----------------------------------------------------- |
| MPFB2（Blender 插件）               | 免费开源                       | 参数化高矮胖瘦/年龄/性别，出 glb/blend 走 `fit_model.py` 绑定成 fitted |
| MakeHuman（MPFB 前身）              | 免费开源                       | 参数化体型与材质，导出 mesh 接 fitted                             |
| HumGen V3                       | 商业                         | 皮肤/发型服装预设，导出 glb 接 fitted                             |
| MetaHuman / Character Creator 4 | 免费工具（需 Epic/Reallusion 账号） | 影视级写实人物，官方桥（CC/iC Blender Tools）一键进 Blender           |
| Ready Player Me                 | 免费                         | 头像生成，出 glb/VRM 接 fitted                               |
| VRoid Studio                    | 免费                         | 二次元头像，VRM 导出（另有官方 VRM 插件直进 Blender）                   |
| Avaturn                         | 免费                         | RPM 同类头像，glb 接 fitted                                 |
| Daz 3D（Genesis）                 | 免费档                        | 姿势/表情预设丰富，官方桥接导出接 fitted                              |
| 3DScanStore                     | 商业                         | 摄影测量头/身体扫描，mesh 接 fitted                              |
| Quaternius                      | CC0                        | 低多边形动画人物包（模型与动画同包），先拿动画验证管线的低成本选择                     |
| ZBrush                          | 商业                         | 高模雕刻，retopo 后进 fitted，写实非参数人物走此路                      |
| MB-Lab                          | 免费开源                       | 角色捏脸与体型/面部/姿态参数化生成，可导出网格接 fitted                      |
| HairNet                         | 免费开源                       | 基于曲线和面片生成粒子毛发，用于角色发型制作                                |
| Blender-AnimeHairSupporter      | 免费开源                       | 曲线生成卡通/日系风格头发，适合风格化角色                                 |
| Skinify                         | 免费开源（内置/扩展）                | 将骨骼结构快速生成基础网格蒙皮，适合快速起型角色与生物底座                         |
| Simply Cloth Pro                | 商业                         | 服装版片缝合、布料物理预设与分层穿衣模拟插件，加速角色服饰制作                       |

## 2. 动作宏库 (`assets/blender/actions/`，62)

按 blender-skills 的 `animation` 分类：情绪动作 + 待机/循环（`idle_breathe`/`idle_wait`/`talk_nod`/`type_burst`/`curious_glance`/`anticipate_lean`/`sigh_followthrough`/`celebrate_loop`，对应 idle、anticipation、follow-through 原则）+ 叙事/表达复合动作（`eureka_lean_in` 灵光乍现、`panic_deadline` 截止焦虑、`nervous_gulp` 紧张吞咽、`playful_wink` 俏皮眨眼、`suspicious_squint` 怀疑审视、`deep_breath_reset` 深呼吸重置、`sprint_finish` 冲刺收官、`attentive_listen` 认真倾听、`shy_look_away` 害羞躲闪、`frustrated_desk_tap` 焦躁敲桌、`confident_pitch` 自信宣讲、`warm_farewell` 温暖告别、`applause_cheer` 鼓掌欢呼、`annoyed_eye_roll` 无奈翻白眼、`dramatic_gasp` 倒吸一口气、`explain_enumerate` 分点阐述、`skeptical_tilt` 怀疑歪头、`victorious_fist` 胜利握拳、`camera_shake_react` 冲击惊觉反应、`sketch_sculpt_focus` 专注雕刻构思、`destruction_flinch` 爆破冲击退缩、`showcase_present` 作品展示讲解）+ 动作类（`bow_greet` 鞠躬、`guard_ready` 备战、`point_accuse` 指认、`shrug_confused` 耸肩、`raise_hand` 举手、`settle_work` 坐定开工、`happy_wave` 招手、`tired_slump` 疲惫）。

在任意 `spec.json` 的 `beats` 中使用 `"do": "macro"` 引用复合动作（可选 `"dur"` 自动缩放整个动作节奏，支持 `"who"` / `"hand"` 透传）：

```json
"beats": [
  {"at": "S2_smile+0.2", "do": "macro", "action": "cheer_celebrate", "dur": 3.0},
  {"at": "cue:重拾初心", "do": "macro", "action": "aha_moment", "who": "lead"}
]
```

新增动作宏：在 `assets/blender/actions/<name>.json` 定义 `default_dur` 与 `steps`（每步用 `offset` / `until_offset` 相对偏移秒数和基础动词 `do`），`compile.py` 会在校验与构建前自动展开，无需修改 Blender 绑定代码。宏只用通用动词（表情/姿势/看/倾/类型/手势等），不依赖 walk/手机/搬物等场景专用动词，desk_room 场景可直接使用。

### 外部动作捕捉 / 绑定 / 动画插件（不进仓库，Blender 内/外下载）

| 库                           | 许可          | 接入点                                              |
| --------------------------- | ----------- | ------------------------------------------------ |
| Adobe Mixamo                | 免费在线库       | 数千动作，插件一键 retarget；FBX 烘焙为动作                     |
| Rokoko Studio/Video         | 免费档         | 动作库 + 普通摄像头 AI 动捕，插件直 retarget                   |
| Cascadeur                   | 免费版可用       | AI 物理关键帧，FBX 接 Blender（含 fitted 动作流）             |
| DeepMotion                  | 云端免费档       | 无标记，手机视频出 FBX/GLB                                |
| Moves AI                    | 免费档         | 无标记，单机作业                                         |
| Radical Motion              | 免费档         | 摄像头 AI 动捕，DeepMotion 同类                          |
| Xsens                       | 商业          | 惯性服专业动捕，FBX 出来后只用 retarget 一段                    |
| OptiTrack                   | 商业          | 光学动捕棚，同上                                         |
| Noitom / Perception Neuron  | 商业          | 惯性手套全套，同上                                        |
| Live Link Face              | 免费          | iPhone 面部动捕，表情流（配 MetaHuman/Live Link）           |
| BlenderPoseLibrary          | 免费开源        | 400+ Rigify 姿势 FBX（姿势库非动作库），bake 为宏的 `pose` 步    |
| Auto-Rig Pro                | 商业插件        | 一键绑定并转 Rigify Control Rig，绑完再接 Mixamo/Cascadeur  |
| TrueBones                   | 免费          | 自动绑定转 Control Rig，同上                             |
| AccuRIG + ActorCore         | 免费          | 微软自动绑定（出 FBX）+ 动捕与角色，静态模型到可动画角色                  |
| CMU Motion Capture Database | 免费学术        | 经典 BVH 走/跑/打斗数据，retarget 后可用                     |
| iClone（Reallusion）          | 商业（免费档）     | 面部与全身动捕编辑环境，配 CC4/ActorCore 生态，FBX 导出            |
| Rigify                      | 免费开源（内置/扩展） | 模块化自动绑定系统，一键生成 IK/FK 角色控制器，兼容 Mixamo/动捕重定向       |
| Animation Nodes             | 免费开源        | 节点式动态图形与程序化动画系统，用于批量变换、文字与音频驱动动画                 |
| Wiggle 2                    | 免费开源        | 骨骼弹性物理抖动插件（头发/链条/尾巴/绳索），支持碰撞、风场与一键烘焙关键帧          |
| Faceit                      | 商业          | 一键生成 ARKit 52 组面部形态键与表情绑定，直连 Live Link Face 面部动捕 |
| AnimAide                    | 免费开源        | 曲线编辑与补间动画增强工具（Ease/Tween/AnimOffset），提升关键帧调优效率   |
| BlenRig 6                   | 免费开源        | 专业级角色自动绑定与变形笼系统，支持高级双足/写实角色肌肉与面部控制               |

## 3. 场景库 (`assets/blender/sets/`，41)

按 blender-skills 的 mood 与 world/style 分类：日常套色 + 品牌/专题场景（`shixing_study` 诗兴书房、`tanqi_playroom` 探奇科学屋、`podcast_booth` 播客录音间、`minimal_white` 极简白昼室、`tech_auditorium` 科技演讲厅、`warm_cafe_pub` 暖阳咖啡吧、`nordic_minimal` 北欧极简、`archviz_interior` 现代建筑可视化室内、`industrial_fluent_lab` 工业硬表面实验室）+ 心情套色（`cozy_room` 温馨、`gritty_room` 工业、`neon_room` 霓虹、`brutalist_hall` 粗野、`pastel_living` 粉彩、`teal_pub` 蓝调、`mint_kitchen` 薄荷、`dream_room` 梦幻、`liminal_corridor` 阈限空间）+ 世界与风格主题（`castle_hall` 城堡、`jungle_living` 丛林、`cyber_room` 赛博、`ocean_room` 海洋、`apocalypse_room` 废土、`library_room` 书馆、`anime_classroom` 日系教室、`noir_office` 黑色侦探室、`frutiger_studio` Frutiger 演播台、`steampunk_workshop` 蒸汽工坊、`botanical_conservatory` 植物温室、`alpine_meadow_scatter` 高山草甸生态、`scifi_bridge` 科幻舰桥、`alpine_gis_terrain` 地理高程山体、`volcanic_rbd_arena` 火山熔岩破碎场）。

通过 `set.palette_preset`（或 `set.preset`）引用，预设的 `kind`（无 `kind` 时必填）和整组 `palette` 合并进 spec，显式字段优先：

```json
"set": {"palette_preset": "night_blue"}
```

也可传对象做局部覆写：`{"palette_preset": {"name": "night_blue", "palette": {"rug": "#123456"}}}`。色板键按 set kind 的集合，见 `.claude/skills/blender/SKILL.md`。

同集也可挂 HDRI 环境光（世界环境贴图，EEVEE/Cycles 皆由它照明；来自 Poly Haven/BlenderKit/HDRI World 的文件）：

```json
"set": {"palette_preset": "night_blue", "hdri": {"file": "../downloads/studio.exr", "strength": 1.0}}
```

`hdri` 是对象，`file`（相对 spec 目录，.hdr/.exr/.jpg/.png 皆可），`strength` 默认 1.0。注意：studio 集用色板 tint 给背景染色，挂了 HDRI 时 tint 不再生效。

### 外部场景 / 建筑 / 植物 / 地形 / 物理模拟库（不进仓库，Blender 内/外下载）

| 库                          | 许可                | 接入点                                            |
| -------------------------- | ----------------- | ---------------------------------------------- |
| Poly Haven（HDRI）           | CC0               | 8K/16K HDRI、无缝贴图；HDRI 是 `world` 环境光首选          |
| HDRI World                 | 商业                | HDR 环境光付费目录                                    |
| Botaniq / Graswald         | 商业                | 植物生态资产与风吹散布集，写实环境用                             |
| SpeedTree                  | 商业                | 行业标准植被生成器，导出 mesh 当散布集                         |
| LAUBWERK                   | 商业                | 写实植物（Cycles 友好），衬 sets 环境                      |
| Geo-Scatter（原 Scatter5）    | 商业                | 基于几何节点的生态散布插件，支持视锥剔除、生物群落与风场动画                 |
| GScatter                   | 免费                | Graswald 出品免费几何节点散布插件，附带免费高精度植被资产库             |
| True-Terrain               | 商业                | 一体化地形生成、坡度材质映射、水面着色器与植被散布套件                    |
| Sapling Tree Gen           | 免费开源（内置/扩展）       | 参数化树木生成插件，支持分支层级、树叶分布与骨骼风吹动画                   |
| The Grove                  | 商业                | 高真实感树木生长模拟与枝叶生成器                               |
| tree-gen                   | 免费开源              | 程序化树木生成插件，生成多样化树干与树冠结构                         |
| IvyGen                     | 免费开源（内置/扩展）       | 沿物体表面自动攀爬生成常春藤与藤蔓网格                            |
| Xfrog                      | 商业                | 程序化植物生成器（建筑可视化常用）                              |
| Vue（e-on）                  | 商业                | 自然环境生成软件（森林/地形/天空）                             |
| archipack                  | 免费开源 / 商业版        | 参数化建筑构件生成插件（墙体/门窗/楼梯/屋顶），建筑可视化常用               |
| Home Builder               | 免费开源              | 室内建筑与橱柜参数化设计插件（墙体/门窗自动开孔/家具吸附/平面立面出图）          |
| Bonsai（原 BlenderBIM）       | 免费开源              | 原生 IFC 建筑信息模型（OpenBIM）插件，支持建筑/结构/机电建模与施工出图     |
| BlenderGIS                 | 免费开源              | 地理信息数据（DEM 高程/OSM 路网建筑/卫星图）桥接导入插件              |
| Blosm（原 blender-osm）       | 免费基础版 / 商业 Pro    | 一键导入 OpenStreetMap 建筑路网、全球高程地形与 Google 3D 城市网格 |
| ANT Landscape              | 免费开源（内置）          | 使用数学纹理快速生成山体与自然地形网格                            |
| procedural_city_generation | 免费开源              | 程序化生成城市路网与建筑群落                                 |
| BagaPie                    | 免费基础版 / 商业资产      | 基于几何节点的修改器与散布生成器（阵列/建筑/藤蔓/地形散布）                |
| EmberGen                   | 商业                | 实时流体模拟（烟火爆炸），烘焙成序列接特效镜头                        |
| Molecular                  | 免费开源              | 粒子系统真实物理模拟插件，可模拟流体、软体与颗粒碰撞                     |
| FLIP Fluids                | 免费源码 / 商业发行版      | 基于 FLIP 算法的高精度液体与白水（泡沫/飞沫）模拟插件                 |
| Cell Fracture              | 免费开源（内置/扩展）       | 网格破碎切割工具，配合刚体物理实现墙体/物体碎裂特效                     |
| RBDLab                     | 商业                | 影视级刚体破碎与物理模拟套件，支持高细节裂纹、碎片粉尘烟雾与金属形变             |
| Houdini（SideFX）            | 商业（免费 Learning 版） | 程序化 3D/FX，HDA 导出网格进 Blender                    |

## 4. 镜头库 (`assets/blender/cameras/`，42)

按 blender-skills 的 `camera-cinematography` 镜头语言：构图预设 + 运镜（`dolly_slow` 慢推、`dolly_out_relief` 慢拉释压、`crane_reveal` 摇臂、`handheld_doc` 手持、`handheld_shakify` 手持微晃、`vfx_impact_push` 特效冲击快推、`lockoff_wide` 固定、`push_tension` 推近、`orbit_slow` 环绕、`orbit_hero_fast` 大弧展示、`orbit_full_360` 全周环绕、`turntable_showcase` 标准转台展示、`tilt_reveal` 上摇、`deep_wide` 深焦、`screen_pull_out` 屏幕拉出）+ 特写/全景/互动（`drone_establish` 航拍、`gis_aerial_overview` 地理城市鸟瞰、`insert_hands` 手部、`feet_follow` 足部、`side_profile` 侧脸、`portrait_hero` 人像、`tight_reaction` 微距反应、`macro_jewel_detail` 珠宝微距、`tele_drama_tight` 135mm 长焦戏剧、`over_shoulder_wide` 宽过肩、`hero_front_low` 低机位英雄、`low_hero_dramatic` 低机位戏剧仰拍、`screen_peek` 屏幕聚焦、`product_hero_tight` 产品特写、`wide_archviz` 建筑、`wide_dutch_tension` 24mm 广角张力、`medium_conversational` 50mm 对话中景）。焦段按其透视对照：18–28 广角、35–50 叙事、85–135 人像。

每个 shot 可带 `preset`，预设的 `shot` 字段（type/az/lens/dist/fill/push…）合并进该 shot，显式字段优先：

```json
"shots": [{"id": "S1", "dur": 3.0, "preset": "intimate_closeup"}]
```

shot 类型词表（wide/medium/closeup/…）见 `lib/blender/cameras.py::SHOT_TYPES`。

### 外部镜头与摄影控制插件（不进仓库，Blender 内/外下载）

| 库              | 许可   | 接入点                                          |
| -------------- | ---- | -------------------------------------------- |
| Camera Shakify | 免费开源 | 内置多种真实手持/车载等动捕相机抖动预设，非破坏性叠加到镜头动画上            |
| Photographer   | 商业   | 物理相机控制（快门/光圈/ISO/散景/自动对焦/镜头倾斜/渲染队列），提升摄影级写实度 |

## 5. 道具库 (`assets/blender/props/`，37)

按 blender-skills 的 `prop-artist` 分级：hero 主视觉 / standard 中景 / background 远景（`size` 表等级），含手机/横竖卡片/多材质立体标志（`logo_mark`/`logo_gloss`/`logo_metal`/`desk_badge`）/笔记本/相机（`hero_camera`）/记事本（`standard_notebook`）/窗框（`background_window_frame`）/树木（`hero_tree`）/科幻太空船（`hero_spaceship`）/雕刻半身像（`hero_sculpt_bust`）/珠宝（`standard_jewel`）/地形沙盘（`standard_terrain_chunk`）/工业线缆（`standard_cable_prop`）/流体容器（`standard_fluid_tank`）与望远镜/灯笼/唱机/鱼缸/落地灯。

studio 集的每个 prop 可带 `preset`，预设的 `prop` 字段（kind/size/material…）合并进该 prop，显式字段优先。其中 `model_hero` 等模型道具在 spec 中仍须补 `file`，`logo_mark` 须补 SVG 的 `file`：

```json
"props": [{"id": "phone", "preset": "phone_app"}]
```

### 外部模型库 / 建模 / 重拓扑 / UV 烘焙 / 格式管线插件（不进仓库，Blender 内/外下载）

| 库                                   | 许可              | 接入点                                                 |
| ----------------------------------- | --------------- | --------------------------------------------------- |
| BlenderKit（Blender 内置侧边栏）           | 免费+付费           | 模型/PBR/HDRI 拖拽进场景；props 引下载 glb，HDRI 手加世界环境光        |
| Quixel Megascans（现并入 Fab）           | 免费档             | Bridge 导入影视扫描资产（岩石/植被/材质）                           |
| Kenney.nl                           | CC0             | 低多边形人物/家具/建筑 kit，接 props/sets                       |
| OpenGameArt                         | CC0/免费          | 低成本量大，Kenney 的另一选择                                  |
| Sketchfab                           | 授权各异            | 海量模型，props 来源之一，只取允许商用的                             |
| TurboSquid（现为 Fab 一部分）              | 商业              | 按需取 props/sets 模型，下载前核对许可                           |
| CGTrader                            | 授权各异            | 大型模型市场，同上                                           |
| itch.io                             | 免费与付费混排         | 游戏资产市场，3D 模型包下载                                     |
| 3D Warehouse                        | 免费              | 海量模型（含载具/家具），可导出网格类格式                               |
| GrabCAD                             | 登录免费            | CAD 与通用模型，工程类目录                                     |
| 3dsky                               | 商业为主            | 建筑可视化模型与贴图                                          |
| Synty                               | 商业              | 风格化低多边形包（网格可导入 Blender），卡通/教育风素材                    |
| Blender Studio                      | 免费档             | blender.org 官方资产（开源电影来源），来源权威                       |
| Gumroad                             | 混售              | Blender 材质/模型/插件创作者商店                               |
| Blendermarket                       | 混售              | Blender 专属市场                                        |
| BlendSwap                           | 免费              | 老牌 Blender 免费资产社区                                   |
| AI 文生 3D（Meshy/Rodin/Hyper3D/Tripo） | 免费档为主           | 概念到道具/角色底座，glb 接 props/fitted                       |
| Yeggi                               | 免费（聚合搜索）        | 3D 模型搜索引擎，定位下载页，许可仍回源核对                             |
| Unity Asset Store                   | 授权各异            | 游戏资产市场，网格可导入 Blender，下载前核对许可                        |
| Thingiverse / Printables            | 授权各异            | 开源创客社区模型，只取允许再用的                                    |
| McMaster-Carr                       | 免费              | 工业零件 CAD 模型目录（工程机械件）                                |
| TraceParts                          | 免费档             | 工业零件大数据库（CAD）                                       |
| 3DContentCentral                    | 免费              | Dassault SolidWorks 内容库，工程类模型                       |
| MyMiniFactory / Cults3D             | 授权各异            | 3D 打印模型市场，模型可导入 Blender，许可逐条核对                      |
| BrickLink Studio                    | 免费              | LEGO 数字场景设计，可导出 OBJ 等网格格式                           |
| Blender Extensions                  | 免费开源            | Blender 4.2+ 官方插件平台（节点组/着色器/工具），在 Blender 内安装调用     |
| ShapeNet / ModelNet                 | 研究免费（多为 CC-BY）  | 学术 3D 模型数据集（家具/日常物），教学与生成研究取材，注意署名条款                |
| Chocofur Model Manager              | 免费              | 模型管理插件，自带 100+ CC0 免费 3D 模型库，视口内一键添加                |
| Multipreset                         | 免费              | 将选中物体/材质/修改器/粒子/渲染设置收集为轻量文本库，随时跨工程复用                |
| OpenAsset                           | 免费开源            | 资产管理插件（Potato Eaters Union），大资产库的索引与调用层             |
| KitBash3D                           | 商业              | 成套世界观建筑模块，直接当 props model                           |
| Transportation / Traffiq            | 商业              | 写实载具（车轮绑定与车漆），出镜挂 fitted/props                      |
| Vizpeople                           | 商业              | 建筑可视化 3D 人物，渲染用                                     |
| RealityCapture / Meshroom           | 商业 / 免费开源       | 摄影测量：多张照片生成网格，接 props/fitted 作扫描件                   |
| COLMAP                              | 免费开源            | 摄影测量（学术标准，Meshroom 同类）                              |
| Hard Ops + Boxcutter                | 商业插件            | 硬表面建模神器                                             |
| Fluent                              | 商业              | 非破坏性硬表面建模插件，支持飞行菜单布尔切割、装甲板、线缆与通风栅格                  |
| MACHIN3tools                        | 免费 / 商业（DeusEx） | 硬表面效率增强与饼菜单工具集（视图/对齐/智能锐边/场景清理）                     |
| MESHmachine                         | 商业              | 非细分硬表面网格建模插件（倒角转向/融合/自定义法线修复）                       |
| DECALmachine                        | 商业              | 基于网格贴花的无 UV 硬表面细节工具（面板/螺丝/Trim Sheet）               |
| Bool Tool                           | 免费开源（内置/扩展）     | 快捷键驱动的布尔运算工具，加速硬表面切割与挖孔                             |
| RetopoFlow                          | 免费开源 / 商业支持     | 面向高模雕刻的交互式手绘重拓扑套件，快速生成干净四边面拓扑                       |
| Quad Remesher                       | 商业              | 一键全自动四边面重拓扑插件，高模转中低模利器                              |
| LoopTools                           | 免费开源（内置/扩展）     | 编辑模式网格拓扑辅助工具集（圆化/桥接/曲线对齐/松弛）                        |
| Tissue                              | 免费开源            | 计算设计与表皮镶嵌（Tessellate）建模工具，支持权重与反应扩散模拟               |
| Sverchok                            | 免费开源            | 节点式可视化参数化建模脚本插件                                     |
| SpaceshipGenerator / spacestation   | 免费开源            | 程序化生成科幻太空船与太空站结构网格                                  |
| Cablerator                          | 商业              | 交互式线缆、电线与管线生成及接头插件，科幻/工业场景布线利器                      |
| jewelcraft                          | 免费开源            | 珠宝设计与宝石镶嵌辅助建模插件                                     |
| blender-chemicals                   | 免费开源            | 通过 OpenBabel 在 Blender 中生成化学分子三维结构                  |
| py3DN                               | 免费开源            | 神经细胞形态三维仿真插件                                        |
| TexTools                            | 免费开源            | 经典 UV 排版、纹素密度统一与 PBR/Color ID 贴图烘焙工具集               |
| UVPackmaster                        | 商业              | 高性能 GPU 加速 UV 自动打包与排布插件，最大化贴图空间利用率                  |
| SimpleBake                          | 商业              | 一键批量烘焙 Cycles/PBR 贴图与通道合并（游戏资产与外部导出必备）              |
| GrabDoc                             | 免费开源            | 快速制作 Trim Sheet、无缝贴图与法线/AO 贴图烘焙预览工具                 |
| Import Images as Planes             | 免费开源（内置/扩展）     | 将图片或视频一键导入为带透明通道与自动比例的材质平面                          |
| MMD Tools                           | 免费开源            | 提供 MikuMikuDance（MMD）模型/动作格式导入导出支持                  |
| XNALara/XPS Import/Export           | 免费开源            | 提供 XNALara（XPS）模型格式导入导出支持                           |
| Metasequoia format (.mqo)           | 免费开源            | 提供 Metasequoia（水杉）`.mqo` 模型格式导入导出支持                 |
| Paper Model                         | 免费开源（内置）        | 基于 UV 自动设置贴边并导出 SVG/PDF 纸模型展开图纸                     |
| Better FBX                          | 商业              | 基于官方 FBX SDK 的增强导入导出插件，解决 Unity/UE/Maya 骨骼缩放与朝向兼容问题 |

## 6. 音效库 (`assets/blender/sounds/`，31)

`sounds_preset`（名字或名字列表）展开为 `sounds` 层；`sounds` 的值也可直接写 `"lib:<名字>"` ：

```json
"sounds_preset": ["tap_bright"],
"sounds": {"gulpy": "lib:gulp_soft"}
```

音效文件都是 tones-only（频率层），自给自足，无外部素材依赖；要真实录音用 `{"file": ...}` 层。含环境音（雨声/唱片/钟表/雷声/轻风转场，低通层刻画）与按事件种类的动作/UI/欢庆音（含 `notification_ping`、`celebrate_fanfare`、`gulp_deep`、`typing_mechanical`、`ambient_whoosh_calm`、`pop_soft`、`shutter_click`、`page_turn_soft`、`error_buzz_soft` 等）。

### 外部音频可视化插件（不进仓库，Blender 内/外下载）

| 库                    | 许可   | 接入点                                           |
| -------------------- | ---- | --------------------------------------------- |
| GXAudioVisualisation | 免费开源 | 音频波形/频谱可视化生成插件                                |
| Power Sequencer      | 免费开源 | GDQuest 出品 VSE 视频序列编辑器效率增强插件，支持对拍剪辑、淡入淡出与波纹删除 |

## 7. 灯光库 (`assets/blender/lighting/`，20)

按 blender-skills 的 `lighting` 与 `blender-time-of-day` 心情：顶层 `look_preset` 合并进 spec 的 `look`（只用 `exposure`/`raytracing`，两者都是数字与布尔，不会触发 Blender 渲染器名字错误），显式 `look` 优先：

```json
"look_preset": "noir",
"look": {"exposure": -1.6}
```

预设：`soft_key` 柔光、`punchy` 浓烈、`bright_stage` 明亮、`noir` 黑色电影、`evee_draft` 草稿、`cycles_soft` 物理柔光、`warm_golden` 金色暖光、`clay_clean` 素模白棚、`dramatic_dark` 戏剧暗调、`flat_ui` 平面高亮、`blue_hour` 蓝调暮色、`dawn_soft` 黎明微光、`sunset_amber` 日落琥珀、`overcast_neutral` 阴天散射、`moonlight_night` 月夜深影、`high_key_studio` 高调白棚、`atmospheric_sky` 物理大气晴空、`photographer_studio` 摄影棚物理布光、`vfx_ember_contrast` 爆破余烬高对比、`nature_meadow_sun` 自然草甸日光。

### 外部灯光 / 天空大气 / 材质贴图与节点插件（不进仓库，Blender 内/外下载）

| 库                                 | 许可          | 接入点                                            |
| --------------------------------- | ----------- | ---------------------------------------------- |
| Physical Starlight and Atmosphere | 商业          | 基于物理的实时大气与天空光照系统（太阳/星辰/云层/体积雾，支持 Cycles/EEVEE） |
| Photographer（LightMixer）          | 商业          | 物理灯光单位（流明/色温 Kelvin）与灯光混合器面板                   |
| AmbientCG                         | CC0         | PBR 贴图，贴到下载模型表面或写进节点树                          |
| Substance 3D                      | 商业          | PBR 材质创作，导出贴图进 Blender                         |
| Poliigon                          | 商业          | PBR 材质库，同上                                     |
| textures.com                      | 免费（条款核对）    | 贴图源，直进材质节点                                     |
| TextureCan                        | 免费          | PBR 贴图 + Blender 插件                            |
| Poly Haven Add-on                 | 商业（支持开源社区）  | Poly Haven 官方插件，将全部 CC0 HDRI/材质/模型集成到资产浏览器一键调用 |
| Lily Surface Scraper              | 免费开源        | 粘贴材质/HDRI 网页链接自动下载贴图并搭建 PBR/环境光节点网络            |
| Node Wrangler                     | 免费开源（内置/扩展） | 节点编辑器效率增强，支持快速预览与一键批量连接 PBR 贴图组                |
| Node Preview                      | 商业          | 在着色器节点上方实时渲染独立缩略图，后台异步更新不卡顿主界面                 |
| Sanctus Library                   | 免费基础版 / 商业  | 程序化材质库与几何节点资产/贴花套件，内置烘焙工具可导出 PBR 贴图            |
| Materialiq                        | 商业          | polygoniq 出品写实 PBR 材质库，支持 engon 与资产浏览器一键调用     |
| Fluent Materializer               | 商业          | CG Thoughts 出品程序化材质节点套件，擅长金属磨损、边缘做旧与科幻纹理       |

---

## 8. Remotion / JS 交接预设

人物镜切到 Remotion HUD、Pixi、Three 时，优先用这些库条目（并在 `scene_plan.look` 写对应值）：

| 种类 | 预设 | 对接 look |
|------|------|-----------|
| cameras | `remotion_plate_lock` | `remotion_2d` / `pixi_2d` / `shader_bg` |
| cameras | `hud_screen_lock` | Konva / Remotion HUD |
| cameras | `board_to_remotion` | Two.js / 矢量板书 |
| cameras | `mark_plate_lock` | SVG.js / Paper / Zdog / blender-ident |
| cameras | `gis_aerial_overview` → `gis_to_remotion_pull` | 沙盘鸟瞰切地图/星空 |
| lighting | `remotion_match_bone` / `hud_cyan_rim` / `chalkboard_rim` / `ident_key_hit` | 骨色 / HUD / 黑板 / 标识 |
| sets | `remotion_handoff_desk` / `gis_sandtable_desk` / `ident_dark_stage` | 交接桌 / GIS / 标识暗棚 |
| actions | `hold_for_matchcut` / `point_to_hud` / `reveal_board_hold` / `mark_present_hold` / `chalk_stroke_draw` | 转场 / HUD / 揭板 / 托标 / 粉笔 |
| sounds | `whoosh_to_hud` / `radar_blip_soft` / `chalk_scratch_soft` / `ident_hit_tick` | 过场 / 雷达 / 粉笔 / 落点 |
| props | `hero_matchcut_slate` / `standard_hud_bezel` / `standard_chalk_stick` / `logo_gloss` | 石板 / HUD / 粉笔 / 标识 |

完整对照表：`lib/production/look_crosswalk.json`。校验：`uv run tools/look_crosswalk.py --check`。配方：`examples/blender-remotion-handoff/README.md`。

选型规则：风格化教育类视频用 clay 库 + `动作宏`；要写实人物/大场景/真实环境资产时，优先从 BlenderKit/Poly Haven/Megascans 取素材，再走 fitted/props 接入。判据：风格化求快和一致性，写实求资产真实和团队资产库。

Arknights · Integrated Strategies · PRD


# 黑流领航 · 智能路线规划站明日方舟 集成战略「沉沦者的黑流树海」产品需求文档


    版本 **v7.3**
    日期 **2026-11-10**
    状态 **前端 + 后端均已落地；表结构 / 接口章节仍为设计稿**
    核心 **图像识别 · 路线决策 · 概率推测 · 多端交付**


| 项目 | 内容 |
| --- | --- |
| 文档版本 | v7.3（后端与真鉴权落地；新增触屏、无障碍、导出、部署形态） |
| 文档状态 | **前端与后端均已交付，可本机/局域网部署**；**第四/五/八/十二章仍是设计稿**——差异见[零、实现现状](#零实现现状截至-v73) |
| 负责人 | 产品组 |
| 更新日期 | 2026-11-10 |
| 目标玩法 | 《明日方舟》集成战略 · 第七年度主题「沉沦者的黑流树海」 |
| 核心能力 | ① 局内截图识别 ② 最佳探索路线决策 ③ 节点概率推测 ④ 黑流树海视觉呈现 |
| 交付形态 | 静态 Web 站（`file://` 双击可跑）· Windows 桌面版 · Android 工程 · 可选 FastAPI 后端（本机/局域网） |
| 已交付版本 | Web v7.3（335 文件 / 1.6MB）· Windows 7.3.0（便携 106MB / 安装包 117MB）· 后端 0.1.0 |

#### 修订记录

| 版本 | 日期 | 修订人 | 摘要 |
| --- | --- | --- | --- |
| v7.3 | 2026-11-10 | 产品组 | **后端落地**：FastAPI + SQLite 真正接管登录（PBKDF2 + HMAC 令牌），前端双模式（有后端走接口、无后端回落演示）；新增触屏手势、键盘与 aria、路线图导出 PNG；补部署形态（Windows / Linux / MySQL / HTTPS）与 Android Capacitor 工程 |
| v7.2 | 2026-11-04 | 产品组 | **实现对齐**：新增「零、实现现状」对照表；重写页面清单为实际 18 页；补第十四章 v7.x 能力详述（概率推测 / 截图识别 / 桌面版 / 鼠标优先 / 多端矩阵）与第十五章欠账清单；修订范围边界 |
| v7.1 | 2026-11-04 | 产品组 | 规划器加「节点概率推测」：层内数量 × 距起点步数；两种未知按官方「弥散虚雾」作战/非作战二分 |
| v7.0 | 2026-11-03 | 产品组 | 节点图标统一裁切（128px / 实心区占 92%）、悬停浮层、右键菜单、深色滚动条；侧栏与节点栏接缝修复；切页闪烁修复 |
| v6.0 | 2026-11-03 | 产品组 | 接入 64 张真实拓扑（54 主 + 10 追忆）、301 件藏品池与图标；移动端不溢出 |
| v4.0 | 2026-10-28 | 产品组 | **交付形态转向**：由「FastAPI + Vue3 服务端方案」改为「纯静态站」，以保证双击可跑、无需部署；服务端设计保留为第四/五/八/十二章 |
| v1.0 | 2026-10-09 | 产品组 | 初稿，15 章，产品需求文档形态 |
| v2.0 | 2026-10-14 | 产品组 | 按「工程级七大件」重构；功能按角色编号、补 10 张表字段草案、补状态机与 8 条边界 |
| v2.1 | 2026-10-15 | 产品组 | 首轮评审整改：页面编号改 `S` 前缀；`run_record`→`run`；新增 `correction` 表；补枚举取值；补 4 条边界 |
| v2.2 | 2026-10-15 | 产品组 | 二轮评审整改：补齐建模输入、状态落点、边界编号、接口约定、非功能需求与待决清单 |
| v3.0 | 2026-10-20 | 产品组 | 两轮自评审（13.9）：第 1 轮修 8 项（命名分裂 / 双份 DDL / 重试唯一键 / 状态枚举 / 取值 CHECK / 多态补偿 / 字典指路 / 枚举传参）；第 2 轮再修 7 项，其中**推翻自己第 1 轮的「补外键」主张**，并发现**SQLite 外键默认不生效**（25 张表 FK 全是摆设），已强制 PRAGMA；另补 schema_version 运维表、券活动限领唯一索引、sponsorship 与 role 语义。物理表 26（25 业务 + 1 运维） |
| v2.9 | 2026-10-20 | 产品组 | 闭环 v2.8 遗留 4 项：① 决策引擎由 mock 改为真实 Beam Search（按图搜索、行动力预算、五维价值）；② 落地 run / run_snapshot / model_version 三表并实现 M03 灰度与 U11b 历史对局；③ 第八章删除重复的 26 行接口表，路径清单收敛为 12.10 单一来源；④ 补 POST /api/auth/login 实现。表数 22→25、待落地 17→14、接口 24→33 |
| v2.8 | 2026-10-20 | 产品组 | 深度自审修复 12 项：① 鉴权参数取错位置致越权（游客/他人可读任意局面、user_id 全为 NULL）；② 6 个已映射接口无实现；③ 缓存键缺模型版本（违反 B06）；④ 表清单 rowspan 致 Word 错位；⑤ FR 计数、元信息、矛盾说明等文档缺陷。新增 12.10 自审记录与 25 项回归结果 |
| v2.7 | 2026-10-20 | 产品组 | 自审修复三类问题：① 正文章节顺序（十二曾误排在九之前，已归位）；② 表数口径矛盾（31/14/22 三套数字，已统一并新增 12.9 逐表对照）；③ 验证输出失真（原贴 ✅ 前缀与脚本实际输出不一致，已改为真实运行结果并补并发验证） |
| v2.6 | 2026-10-20 | 产品组 | 新增「十三、数据库改表实战」：6 个改表需求（藏品变体/重试历史/VIP/组合预设/招募券凭证/沙盘分享）落地为 Model+迁移SQL+验证查询，实测跑通 |
| v2.5 | 2026-10-18 | 产品组 | 技术方案落地为可运行 FastAPI+Vue3 骨架（12.8）：14 张表实测建库（v2.5 当时口径，v2.6 改表后为 22 张）、核心链路冒烟测试+HTTP 联调跑通、前端编译通过 |
| v2.4 | 2026-10-18 | 产品组 | 借鉴任务书方法论新增「十二、技术方案落地」：定死技术栈(FastAPI+SQLite+Vue3)、FR-xx接口映射、ORM模型落地、表设计五问、项目骨架、核心链路 |
| v2.3 | 2026-10-15 | 产品组 | 三轮评审整改：明确本地识别数据边界、游客临时态、状态与权限口径；补齐注册/纠错/改线接口、图关系约束、长图分段和复现字段；统一性能、模式与风险提示验收标准 |

> **文档定位**：本稿以「工程级七大件」为骨架重构，目标是让一个没参与过本项目的开发/测试同学，能据此直接翻译成「页面 + 表字段 + 接口 + 状态机」并开工。

> **本轮改动性质**：v2.2 补齐了 v2.1 缺失的建模输入（尤其是**地图连接关系、当前节点、本局持有物、原图存储、字段级置信度、模型/模板版本**）。其中凡是需要玩法数值或产品决策才能定稿的项，一律登记进[第十章待决清单])，**不写模糊话、不臆造数值**。

---

## 零、实现现状（截至 v7.3）

> 本章是「设计稿」与「已交付」之间的唯一对照口径。**先读这一章，再读第四/五/八/十二章**——
> 那四章仍是 v3.x 的服务端设计，尚未实施；实际交付的是一个纯静态站点 + Windows 桌面壳。

### 0.1 形态差异总表

| 维度 | 设计稿 | 已实现（v7.2） | 差距性质 |
| --- | --- | --- | --- |
| 技术栈 | FastAPI + SQLite + Vue3 | 原生 HTML/CSS/JS + Electron 45 | 落地形态不同，页面能力等价 |
| 数据来源 | 31 张表 + SQLAlchemy ORM | 4 个 JS 常量文件（地图 / 节点 / 藏品 / 节点表） | **无数据库** |
| 接口 | OpenAPI 42 条路径 | 无任何网络请求；识别在浏览器 Canvas 内完成 | **无后端** |
| 鉴权 | JWT + 服务端会话 | localStorage 会话 + 逐页白名单 + 403 页 | **演示级**：改本地存储即可越权 |
| 识别 | 云端模型 + 字段级置信度 | 前端圆环检测 + 网格对齐 + 色相分类 | 无置信度分值，只有「待核对」标记 |
| 部署 | 容器 + 反向代理 + 备份 | 解压双击 / 安装 exe | 零运维 |
| 交付物 | 单一 Web | Web zip + Windows 便携/安装 + 多端流程图 | 超出原范围 |

### 0.2 已交付清单

| 交付物 | 位置 | 规模 | 状态 |
| --- | --- | --- | --- |
| 网页作品 v7.3 | `E:\黑流领航_作品_v7.3.zip`（含同名免解压目录） | 335 文件 / 1.6MB | 可用 |
| Windows 桌面版 7.3.0 | `E:\黑流领航_Windows版\` | 便携 106MB + 安装包 117MB | 可用，未签名 |
| 后端 0.1.0 | `outputs\blackflow\backend` | FastAPI + SQLite，26 张表 | 可用，本机/局域网 |
| Android 工程 | `outputs\android` | Capacitor 7 + 原生工程 | 工程就绪，出包需 JDK+SDK |
| 回滚版本 | `v7.2.zip` · `7.2.0-便携版.exe` | — | 仅作回退 |
| 多端交付流程图 | `E://黑流领航_多端流程图//` | 6 张 SVG + 6 张 2×PNG | 可用（不再压 zip） |

### 0.3 本章与其他章节的关系

- **第三、六、七、九、十、十一章**：已按实现更新。
- **第四、五、八、十二、十三章**：保留为设计稿，字段/接口/表结构可作后续后端落地的输入，但**不能当作已实现**。
- **第十四、十五章**：本轮新增，写清 v7.x 实际做了什么、还欠什么。

---

## 一、项目概述

### 1.1 背景

集成战略是《明日方舟》最具策略深度的常驻终局玩法。第七年度主题「沉沦者的黑流树海」（2026 年 7 月上线）带来该玩法近年来最大的一次结构性革新：

- **地图结构**：由历代主题的线性爬塔，改为**类地牢式平面探索**——玩家从初始节点出发沿通路向四周自由探索，路径成为真正的二维规划问题。因此地图必须建模为**图（节点 + 连接边）**，而非节点集合（见 [4.3]) 的 `node` / `node_edge`）。
- **行动力**：新增核心资源，移动/探索均消耗；耗尽且未进入下一层时强制触发高难「追猎战」，胜则下层、负则本局结束。
- **零件系统**（自然物/概念体/加工品）、**实托邦**（区域级全局增益/减益场）、**节点标记**（会移动、会改变节点效果）等新机制，使"下一步往哪走"的决策复杂度远超人脑实时权衡能力。

玩家的核心痛点：**"怎么走"的组合数暴增，靠直觉极易把行动力浪费在低效节点上，被迫打追猎战提前出局**。现有攻略多为文字经验或静态图，无法针对"我这一局"给出个性化建议。本产品用「图像识别 + 路径决策」解决这一问题。

### 1.2 目标用户与角色

| 角色 | 说明 | 权益边界 |
| --- | --- | --- |
| 游客 | 无需登录即可上传截图获取识别与建议 | 结果仅当次会话展示，不落库、不参与历史与回流（见 B13） |
| 玩家（普通用户） | 导入/上传局内截图，获取路线建议、识别结果、复盘分析 | 使用默认权重；不可使用沙盘推演与自定义权重 |
| 高级玩家（进阶用户） | 自定义评分权重、使用沙盘推演、多结局冲分 | 额外开放 P4 沙盘推演、P2 自定义权重模式、S4 权重滑条。**pro 能力两条来源**：① 后台授予 `role=pro`；② **一次性赞助本站**（不续费、不到期，撤销即失效） |
| 平台管理员 | 维护玩法数据库（干员/藏品/节点/事件/敌人/关卡/结局）、审核纠错样本、管理版本 | 管理后台 S10 全部功能；所有写操作留审计日志 |

> 角色与功能的对应关系见 [2.3 权限矩阵])。该矩阵是唯一权威，页面清单的角色列必须与其一致。

### 1.3 核心价值与验收口径

| 对象 | 价值主张 | 验收口径（可测） |
| --- | --- | --- |
| 玩家 | 截图即得下一步建议，并看清每一步的"为什么" | 从图片提交成功到建议渲染完成：云端 P95 ≤ 8s、本地模式 ≤ 3s；S4 可展开每条路线的原因文本 |
| 高级玩家 | 把"凭感觉运营"变成"可量化决策" | S4 因子瀑布图能展示每个因子的**取值、权重、来源字段**；沙盘可保存与对比 ≥2 套走法 |
| 平台 | 沉淀真实局数据，反哺决策模型 | `correction` 通过样本可按 `model_version` 归入指定微调批次；每批次有上线前后的回归对比记录 |

> 原 v1.0 的"决策耗时从约 40 秒降到 10 秒内"缺乏基线来源与测量方法，已替换为上表的可测指标；具体数值指标登记为 **Q-07** 待压测确认。

---

## 二、功能需求

> 功能按角色拆分，每点带编号（玩家端 P、管理员端 A），便于追踪与验收。每条功能须能落到「页面 + 表字段 + 接口」。优先级：**P0**=MVP 必须，**P1**=首版应有，**P2**=可延后。

### 2.1 玩家端（P）

**P1 截图导入与识别** *［P0］［游客 / 玩家］*

- 支持上传截图 / 拖拽 / 粘贴剪贴板（PC），移动端支持相册导入。
- **输入约束（新增，对应 B10）**：格式 JPG / PNG / WebP / HEIC；单张 ≤ 20MB；最长边 > 20000px 判定为长图并分段处理；读取 EXIF 方向并自动矫正。仅登录用户选择云端识别并同意保留原图时，原图落 `image_asset`；本地模式不上传原图；显式保存局面仅上传结构化字段。
- 提供「本地识别模式」开关。云端模式才上传原图并创建服务端 `image_asset`/`recognition_job`；本地模式的原图、裁剪图、OCR 原始结果均只在浏览器本机处理，不调用图片上传或云端识别接口。用户明确点击“保存局面”后，仅上传结构化局面字段，不上传原图或 `raw_json`。登录用户默认值取 `user.weight_pref_json.local_mode_default`；游客仅存于当前浏览器本地偏好，默认关闭本地模式。
- 识别局内画面：资源栏（目标生命/希望/源石锭/行动力）、地图节点图**与节点间连接关系**、编队、藏品、零件、实托邦。
- 识别结果带**字段级**置信度（落 `field_confidence`）：`conf >= 0.950` 自动采信；`0.800 <= conf < 0.950` 采信并提示；`conf < 0.800` 必须人工确认。缺失值不按 0 计，且不得进入“已确认”；整体置信度仅对有值字段按字段重要度权重计算，权重表与版本由模型配置固定并留存。
- 低置信度字段允许在 S5 手动校正；校正结果写入 `correction` 表回流为训练样本。
- **游客策略（对应 B13）**：可使用云端或本地识别。游客结果是会话内临时态，不写业务数据库、不生成持久 `snapshot_id`、不进入历史或 `correction` 回流；使用短期会话令牌访问临时结果，过期即清除。低置信度时可在会话内校正并重新计算建议，但不得提交训练样本。登录后只可保存经用户确认的结构化局面；游客原图不迁移。

**P2 路线推荐** *［P0］［玩家；自定义权重仅 pro］*

- 按目标模式生成 Top-3 路线，`route.rank` 取 1–3：稳健通关 / 效率冲分 / 追结局 / 速通 / 自定义。
- 「追结局」模式依赖 `snapshot.ending_progress_json` 与 `ending` 表计算目标相关度（JSON 契约见 [4.7])，字段待补见 Q-05）。
- 每条路线给出并**逐字段落库**：步骤序列（`route_step`）、每步行动力消耗（`route_step.action_point_cost`）、预期收益区间（`expected_gain_low/high`）、失败概率（`fail_probability`）、触发条件（`route_step.gain_note`）。
- 首选路线附自然语言理由（`route.explanation`）+ 反事实对比 + 风险预警（`route.risk_note`）。
- **自定义权重仅对 pro 角色开放**；admin 不自动继承 pro 权益。生效权重写入 `route.weight_json`，指纹写入 `route.weight_hash`（用于路线生成缓存，见 B06）。模式使用稳定枚举：`safe_clear`（稳健通关）、`efficient_score`（效率冲分）、`ending_chase`（追结局）、`speedrun`（速通）、`custom`（自定义）。

**P3 领航看板** *［P0］［玩家］*

- 黑流树海风格还原识别出的节点图**与连接边**，叠加推荐路线流动光效。
- 资源面板展示识别出的当前资源值（**随每次识别结果刷新，非持续实时流**），行动力剩余做显著预警。
- 点击节点查看价值评分与因子构成（瀑布图，因子取值来源见 P2 落库字段）。
- 拖拽修改路线触发重算：**生成一条新 `route` 记录**（`is_edited=1`、`parent_route_id` 指向被改路线），**原路线保留不覆盖**，以便复盘对比。

**P4 沙盘推演** *［P1］［pro］*

- 手动构造局面（或载入历史局面），模拟不同走法对比，支持"假设拿到某藏品/干员会怎样"。
- **沙盘局面落库规则（新增）**：沙盘生成 `snapshot` 记录，`user_id` 为当前用户、`is_sandbox=1`；沙盘局面**不计入**统计、不参与模型回流。

**P5 赛后复盘** *［P1］［玩家 / pro］*

- 导入本局多张截图，还原决策时间线，对比"实际选择 vs 推荐路线"的期望差，标出关键失误点。
- **"实际选择"的采集机制（新增，解决 v2.1 无输入源问题）**：产品不与游戏通信，因此实际走法只能由①用户在 S3 手动标记"我实际走到了哪个节点"（写 `snapshot.current_node_id` 与 `run_snapshot`），或②按 `snapshot.order_seq` 的连续截图反推当前节点。**两者都没有时，复盘只展示"推荐 vs 后续局面"，不计算期望差、不标注失误点。**

**P6 账户与历史** *［P1］［玩家］*

- 历史局面、偏好权重、收藏路线。
- 账户偏好含：本地识别模式默认开关、默认目标模式；存于 `user.weight_pref_json`。
- **跨端同步本期不做**，已移入第七章范围边界。

### 2.2 管理员端（A）

**A1 数据库维护** *［P1］［admin］*

- 维护干员 / 藏品 / 零件 / 节点类型 / 事件 / 敌人 / 关卡 / 结局等词条，支持按主题版本切换。
- 对应表：`operator`、`relic`、`part`、`stage`、`region`、`event`、`enemy`、`ending`（均在 [4.2])）。**本版已补齐 v2.1 缺失的 event / enemy / ending 三张表**，否则 A1 无表可维护、决策引擎无输入。
- 所有写操作写入 `admin_audit_log`。

**A2 识别样本与纠错审核** *［P1］［admin］*

- 审核玩家提交的识别纠错样本（`correction` 表，状态流转：待审核 → 已通过 / 已驳回），驳回需填 `review_note`。
- 已通过的样本进入回流池；模型更新为**人工触发的批量微调**（管理员发起，非自动定时）。
- **微调批次规格（新增）**：触发人、样本量下限、目标 `model_version`、灰度比例、上线前后回归对比、回滚条件，全部登记为 **Q-08**。

**A3 版本与发布管理** *［P1］［admin］*

- 管理识别 Resolution Profile 档位（`resolution_profile` 表）、模型版本（`model_version` 表）、规则库版本、灰度发布。
- 灰度比例落 `model_version.gray_ratio`；放量条件与回滚判据见 Q-08。

### 2.3 权限矩阵与优先级

| 编号 | 功能 | 游客 | 玩家 | pro | admin | 优先级 |
| --- | --- | --- | --- | --- | --- | --- |
| P1 | 截图导入与识别 | ✔（不落库） | ✔ | ✔ | ✔ | P0 |
| P2 | 路线推荐（默认权重） | ✔（不落库） | ✔ | ✔ | ✔ | P0 |
| P2' | 自定义权重模式 | — | — | ✔ | — | P1 |
| P3 | 领航看板 | ✔（只读） | ✔ | ✔ | ✔ | P0 |
| P4 | 沙盘推演 | — | — | ✔ | ✔ | P1 |
| P5 | 赛后复盘 | — | ✔ | ✔ | ✔ | P1 |
| P6 | 账户与历史 | — | ✔ | ✔ | ✔ | P1 |
| A1 | 数据库维护 | — | 只读 | 只读 | ✔ | P1 |
| A2 | 纠错审核 | — | 提交 | 提交 | ✔ | P1 |
| A3 | 版本与发布管理 | — | — | — | ✔ | P1 |

>

**pro 权益的来源（v3.3）**：矩阵里的「pro」指**能力**，不是角色。判定为「`role ∈ {pro, admin}` **或** 存在未撤销的赞助记录」。**赞助是一次性的**——赞助过即长期拥有，不按订阅续费、不自动到期；撤销（退款/违规）后立即失效。因此前端不要用 `role` 判断能否显示沙盘，要读 `GET /api/me/entitlements` 的 `pro` 字段。

本矩阵修正了 v2.1 的矛盾：1.2/1.3 与 `user.weight_pref_json` 均表明"自定义权重 + 沙盘"是 pro 权益，但旧页面清单把 S4 权重滑条与 S6 沙盘推演标成了"玩家"。现以本矩阵为准。

---

## 三、页面清单

> 设计稿用 `S` 前缀编号（S1–S11），实现按「探索 / 工具 / 管理 / 更多」四组组织，共 18 页。
> 两套编号的对应关系见下表「对应设计编号」列 —— 保留映射是为了让第四/五/八章的功能条目仍可追溯。

### 3.1 实际页面（v7.2，18 页）

| 组 | 页面 | 文件 | 角色 | 对应设计编号 | 关键元素 |
| --- | --- | --- | --- | --- | --- |
| — | 入口 | `start.html` | 全部 | — | 0 秒跳转登录页，交作业/分享时的固定入口 |
| — | 登录 | `login.html` | 全部 | S11 | 账号密码登录、注册、演示账号提示；`?force=1` 可停留 |
| 探索 | 档案（首页） | `index.html` | 全部 | S1 | 主题卡、版本、更新日志入口、按域统计 |
| 探索 | 节点速查 | `nodes.html` | 全部 | S8（只读） | 27 类节点五维、类别筛选、搜索 |
| 探索 | 机制速查 | `mechanics.html` | 全部 | S8（只读） | 行动力/追猎/零件/实托邦等机制条目 |
| 探索 | 藏品池 | `relics.html` | 全部 | S8（只读） | 301 件藏品、售价、池子筛选、搜索 |
| 探索 | 节点表 | `nodetable.html` | 全部 | S8（只读） | 距离 18×6 / 数量 19×6 / 层事件概率 |
| 探索 | 统计 | `stats.html` | 全部 | — | 数据口径与样本量说明 |
| 工具 | 地图规划 | `planner.html` | 全部（自定义权重仅 pro/admin） | S2–S6 合并 | 画布、节点栏、束搜索 Top3、概率悬停、截图识别、右键菜单 |
| 管理 | 表浏览器 | `database.html` | admin | S10 | 26 张设计表的字段浏览 |
| 管理 | 改表实战 | `migration.html` | admin | S10 | 6 个改表需求的 SQL 与验证 |
| 管理 | 评审台账 | `review.html` | admin | S10 | 37 条评审项与状态统计 |
| 管理 | 代码验证 | `code.html` | admin | S10 | 关键函数与验证点 |
| 管理 | 文档中心 | `docs.html` | admin | S10 | PRD / 重构说明 / 迁移说明入口 |
| 管理 | PRD | `prd.html` | admin | — | 本文档在线版 |
| 管理 | 重构说明 | `refactor.html` | admin | — | 从 v1 到 v7 的技术决策记录 |
| 更多 | 赞助 | `sponsor.html` | 全部 | — | 赞助码兑换 pro |
| 更多 | 关于 | `about.html` | 全部 | — | 版本、口径、更新日志 |

### 3.2 与设计稿的页面差异

| 设计稿页面 | 现状 | 说明 |
| --- | --- | --- |
| S2 局面导入页 | **合并进 S3** | 上传/拖拽/粘贴都在规划器的「截图识别」弹窗里，不再单开一页 |
| S3 领航看板 / S4 决策建议 | **合并为一页** | 画布与 Top3 结果条同屏，避免来回切页 |
| S5 识别校正面板 | **降级为画布内核对** | 识别结果带「待核对」标记，直接在画布上点改，不单独开面板 |
| S6 沙盘推演 | **未做** | 路线对比目前只到 Top3 同屏展示 |
| S7 复盘页 | **未做** | 无对局落库，没有可复盘的持久数据 |
| S9 我的页 | **未做** | 无账号体系，历史无处存放 |

---

## 四、数据字段草案

### 4.1 命名与建模规范

> **Schema 真相源（v3.1 明确）**：`backend/models.py` 是**唯一可执行真相源**；本章表格是**业务语义字典**。二者仍存在少量字段级差异（如 `run.outcome_ending` 在 `ending` 表落地前是字符串码，而 PRD 记为 `outcome_ending_id`），差异清单与裁决见**附录 C**。开发写代码以 `models.py` 为准，写界面文案以本章为准。


- **主键**：同一实体主键全库统一为 `{实体}_id`（如 `operator_id`），不混用 `opId`/`oid`。
- **外键**：统一为 `{实体}_id`，并在 [4.6]) 声明参照关系。
- **时间**：统一 `datetime`，**一律存 UTC**（见 B16）；词条类表补 `update_time`。
- **布尔**：统一 `tinyint`，命名一律 `is_xxx` 全词，不用缩写（v2.1 的 `is_temp` 已改为 `is_temp_only` 并澄清语义）。
- **varchar 必须给长度**；金额/比值用 `decimal` 并注明精度。
- **枚举**：数据库以稳定英文代码存储，UI 展示中文标签；API 契约列明代码、显示文案和未知值处理。未定枚举须登记待决编号，不能作为可交付字段上线。状态码不得直接存中文文案。
- **列约束**：每个字段需补充 NULL/NOT NULL、默认值、范围、唯一性和删除策略；本稿中尚未列出的约束视为未定，不得声称是可直接执行的 DDL。
- **主题维度**：v2.1 用中文常量 `theme_version` 存"沉沦者的黑流树海"，存在编码与检索风险。v2.2 起**升级为独立 `theme` 表 + `theme_id` 外键**，所有词条表与 `snapshot` 均引用之。
- **JSON**：仅用于无固定结构的扩展数据，且必须在 [4.7]) 登记契约；不用 JSON 替代本可建表的关联关系（v2.1 的 `relic.tags` 逗号串、`run.snapshots_json` 已分别改为 `relic_tag_map` 与 `run_snapshot`）。
- **图片**：仅云端模式为已登录用户持久化原图到 `image_asset`；游客和本地模式使用会话临时缓存，不建立业务表记录。长图每段保留序号、裁切坐标和处理状态，段结果齐全后才能合并成一个识别结果。

### 4.2 词条域（12 表）

**theme 表（主题版本）**

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| theme_id | int | 主键 |
| code | varchar(64) | 唯一标识（本期固定 `blackflow_tree_sea`），唯一索引 |
| name | varchar(64) | 名称「沉沦者的黑流树海」 |
| release_date | date | 上线日期 |
| status | varchar(16) | 状态：当前 / 历史 |
| update_time | datetime | 最近修改时间（UTC） |

**operator 表（干员）**

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| operator_id | int | 主键 |
| name | varchar(64) | 干员名 |
| profession | varchar(16) | 职业：近卫 / 术师 / 重装 / 医疗 / 狙击 / 先锋 / 特种 / 辅助 |
| rarity | int | 星级（1–6） |
| is_temp_only | tinyint | 是否仅能通过临时招募获得（0/1）。**语义已澄清**：描述干员词条属性，非本局状态 |
| theme_id | int | 外键 → theme |
| update_time | datetime | 最近修改时间（UTC） |

**operator_stat 表（干员数值面板 · 新增）**

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| operator_stat_id | int | 主键 |
| operator_id | int | 外键 → operator |
| elite | tinyint | 精英化阶段 0–2 |
| level | int | 等级 |
| hp / atk / def / res | int | 生命 / 攻击 / 防御 / 法抗 |
| cost | int | 部署费用 |
| block | int | 阻挡数 |
| redeploy_time | int | 再部署时间（秒） |
| atk_interval | decimal(4,2) | 攻击间隔（秒） |
| update_time | datetime | 最近修改时间（UTC） |

> **为什么新增**：附录 B 的 `V(n)` 含「战力增益」项，但 v2.1 的 `operator` 表只有名字/职业/星级，**无任何数值字段**，"可量化评分"这个核心卖点无法计算。具体数值待补（**Q-01**）。

**relic 表（藏品）**

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| relic_id | int | 主键 |
| name | varchar(64) | 藏品名 |
| effect_text | text | 效果描述（面向玩家展示） |
| effect_json | text | 结构化效果，供决策引擎量化（契约见 4.7；内容待补 **Q-02**） |
| theme_id | int | 外键 → theme |
| update_time | datetime | 最近修改时间（UTC） |

**relic_tag 表（藏品标签）**

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| relic_tag_id | int | 主键 |
| name | varchar(32) | 标签名 |
| theme_id | int | 外键 → theme |
| update_time | datetime | 最近修改时间（UTC） |

**relic_tag_map 表（藏品-标签关联）**

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| relic_id | int | 外键 → relic，与 relic_tag_id 组成联合主键 |
| relic_tag_id | int | 外键 → relic_tag |

> 替代 v2.1 的 `relic.tags`（逗号分隔字符串）——无法索引、无法约束，与"可直接建表"目标冲突。

**part 表（零件）**

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| part_id | int | 主键 |
| name | varchar(64) | 零件名 |
| category | varchar(16) | 类别：自然物 / 概念体 / 加工品 |
| effect_text | text | 效果描述 |
| effect_json | text | 结构化效果（契约见 4.7；待补 **Q-02**） |
| theme_id | int | 外键 → theme |
| update_time | datetime | 最近修改时间（UTC） |

**region 表（区域 / 层）**

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| region_id | int | 主键 |
| layer | int | 层级：常规区域 1–6；**隐藏层固定为 7**（v2.1 的"另计"已消除） |
| name | varchar(64) | 区域名（清单见附录 A，名称待核 **Q-03**） |
| action_points_base | int | 行动力基础配给 |
| theme_id | int | 外键 → theme（v2.1 缺失，导致 A1 无法"按主题版本切换"区域） |
| update_time | datetime | 最近修改时间（UTC） |

**stage 表（关卡）**

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| stage_id | int | 主键 |
| name | varchar(64) | 关卡名 |
| type | varchar(16) | 关卡类型：普通作战 / 紧急作战 / 险路恶敌 / 追猎 / 鸭爵 |
| region_id | int | 外键 → region |
| difficulty_coef | decimal(4,2) | 难度系数 |
| reward_json | text | 奖励与掉落（待补 **Q-04**）；v2.1 无此字段，"预期收益区间"无法计算 |
| theme_id | int | 外键 → theme（v2.1 缺失） |
| update_time | datetime | 最近修改时间（UTC） |

> 命名已对齐：`node_type` 中的"作战"在 `stage.type` 中统一写作**"普通作战"**。类型「鸭爵」的含义与归属登记为 **Q-09**。

**event 表（事件 · 新增）**

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| event_id | int | 主键 |
| name | varchar(64) | 事件名 |
| node_type | varchar(16) | 关联节点类型：不期而遇 / 误入奇境 / 诡意行商 / 休闲娱乐 / 安全屋 / 居民据点 / 理想源 / 羽瞰点 / 曲折密道 / 应急助力 |
| effect_text | text | 效果描述 |
| effect_json | text | 结构化效果（契约见 4.7；待补 **Q-02**） |
| theme_id | int | 外键 → theme |
| update_time | datetime | 最近修改时间（UTC） |

**enemy 表（敌人 · 新增）**

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| enemy_id | int | 主键 |
| name | varchar(64) | 敌人名 |
| tier | varchar(16) | 级别：普通 / 精英 / 领袖 |
| hp / atk / def / res | int | 基础数值（待补 **Q-01**） |
| theme_id | int | 外键 → theme |
| update_time | datetime | 最近修改时间（UTC） |

> 追猎战胜率（B09）与失败概率（`route.fail_probability`）依赖本表，v2.1 完全缺失。

**ending 表（结局 · 新增）**

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| ending_id | int | 主键 |
| name | varchar(64) | 结局名：强制重启 / 维度重构 / 纠缠 / 调和（互斥关系与是否共四条待确认 **Q-05**） |
| prereq_json | text | 结局条件链定义（"追结局"模式的目标相关度计算依据；契约见 4.7） |
| theme_id | int | 外键 → theme |
| update_time | datetime | 最近修改时间（UTC） |

### 4.3 对局域（10 表）

> **新增表指路**：第十三章改表实战另增 8 张表（`relic_variant`、`snapshot_relic_holding`、`recognition_attempt`、`sponsorship`、`loadout_preset`、`loadout_item`、`recruitment_ticket`、`snapshot_share`），完整字段见 13.1–13.6；本章数据字典不再重复列出，避免两处漂移。

**run 表（对局记录）**

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| run_id | int | 主键 |
| user_id | int | 外键 → user |
| status | varchar(16) | 代码：active / settled / abandoned（产品侧状态，见第五章） |
| start_time | datetime | 开局时间（UTC） |
| end_time | datetime | 结算时间（UTC，可空） |
| outcome_layer | int | 最终通过层数（可空） |
| outcome_score | int | 最终得分（可空） |
| outcome_ending_id | int | 外键 → ending（可空）。v2.1 用自由文本 `outcome_ending`，无法统计 |
| create_time | datetime | 创建时间（UTC） |
| update_time | datetime | 最近修改时间（UTC） |

**run_snapshot 表（对局-快照关联 · 新增）**

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| run_snapshot_id | int | 主键 |
| run_id | int | 外键 → run |
| snapshot_id | int | 外键 → snapshot |
| order_seq | bigint | 局内顺序号，唯一索引 (run_id, order_seq) |

> 替代 v2.1 的 `run.snapshots_json`：JSON 数组无法建索引、无法约束顺序，也给不出"这个 snapshot 属于哪一局"。

**snapshot 表（局面快照）**

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| snapshot_id | int | 主键 |
| user_id | int | 外键 → user，NOT NULL；该表只保存登录用户显式保存的局面。游客与本地临时局面不写入本表。 |
| image_asset_id | int | 外键 → image_asset，可空；仅云端识别且用户同意保留原图时设置，本地模式或无原图保存时为空 |
| status | varchar(24) | 代码：pending / recognizing / recognized / awaiting_confirmation / failed / confirmed / used_for_decision / discarded（状态机落点；中文仅为展示标签） |
| is_sandbox | tinyint | 是否沙盘构造的局面（0/1） |
| theme_id | int | 外键 → theme |
| profile_id | int | 外键 → resolution_profile（可空）。**新增**，B07 判定模板漂移的依据 |
| model_version_id | int | 外键 → model_version（可空）。**新增**，B22 复现历史建议的依据 |
| content_hash | varchar(64) | 已保存结构化局面的规范化输入哈希；唯一性范围为 (user_id, content_hash, input_schema_version)，不等同于图片 SHA-256 |
| input_schema_version | varchar(32) | 结构化字段契约版本；作为输入哈希与历史解析依据 |
| order_seq | bigint | 登录用户显式关联 run 时由服务端分配的局内序列；游客临时序列仅保存在会话内存 |
| current_node_id | int | 外键 → node（可空）。**玩家当前所在节点**，路线推荐的起点。v2.1 完全缺失 |
| region_id | int | 外键 → region（可空） |
| difficulty | int | 保密等级（0–15） |
| squad | varchar(16) | 分队。**取值清单待定，见 Q-06**（已按 4.1 规范登记） |
| target_hp | int | 目标生命值（可空） |
| hope | int | 希望（可空） |
| originium | int | 源石锭（可空） |
| action_point | int | 当前行动力（可空）。**已由 v2.1 的 `action` 改名**，与 `region.action_points_base` 对齐 |
| action_point_max | int | 行动力上限（可空）。B25 行动力边界校验的依据 |
| ending_progress_json | text | 结局条件链进度（契约见 4.7） |
| raw_json | text | 云端模式且用户同意留存时保存；本地模式或无留存选择时为空（契约见 4.7） |
| global_conf | decimal(4,3) | 整体置信度 0–1；仅有值字段参与，使用固定权重 |
| confidence_profile_version | varchar(32) | 整体置信度字段权重配置版本 |
| create_time | datetime | 创建时间（UTC） |
| update_time | datetime | 最近修改时间（UTC） |

**snapshot_operator 表（本局编队 · 新增）**

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| snapshot_operator_id | int | 主键 |
| snapshot_id | int | 外键 → snapshot |
| operator_id | int | 外键 → operator |
| elite | tinyint | 精英化阶段（可空） |
| level | int | 等级（可空） |

**snapshot_relic 表（本局持有藏品 · 新增）**

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| snapshot_relic_id | int | 主键 |
| snapshot_id | int | 外键 → snapshot |
| relic_id | int | 外键 → relic |
| count | int | 持有数量 |

**snapshot_part 表（本局持有零件 · 新增）**

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| snapshot_part_id | int | 主键 |
| snapshot_id | int | 外键 → snapshot |
| part_id | int | 外键 → part |
| count | int | 持有数量（容量上限 10，见 B18） |

> **为什么新增这三张表**：P1 明确要识别"编队、藏品、零件"，但 v2.1 的 `operator`/`relic`/`part` 都是**词条（字典）表**，没有任何"本局持有什么"的关联表。决策引擎因此拿不到玩家手上的东西，核心功能无法实现。

**node 表（地图节点）**

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| node_id | int | 主键 |
| snapshot_id | int | 外键 → snapshot |
| node_type | varchar(16) | 节点类型：作战 / 紧急作战 / 险路恶敌 / 补给品 / 安全屋 / 休闲娱乐 / 不期而遇 / 误入奇境 / 诡意行商 / 羽瞰点 / 曲折密道 / 应急助力 / 理想源 / 居民据点 / 险路尽头 / 险路小径 / **未知**（B17 兜底值） |
| state | varchar(8) | 探索状态：已探索 / 未探索 |
| is_fog | tinyint | 是否处于迷雾（0/1）。**新增**：附录 B 的 Beam Search/迷雾策略此前无字段可依 |
| marker_type | varchar(16) | 节点标记类型（可空）。**取值清单待定，见 Q-10** |
| marker_effect_text | varchar(255) | 标记对节点效果的改变（可空） |
| marker_move_rule | varchar(64) | 标记的移动规则（可空）。1.1 提到标记"会移动"，v2.1 无字段承载 |
| pos_x / pos_y | decimal(6,4) | 相对坐标（0–1）。**坐标系基准**为识别所用 Resolution Profile 的画布归一化坐标，见 4.7 |
| conf | decimal(4,3) | 本节点识别置信度 0–1 |
| profile_id | int | 外键 → resolution_profile（可空） |
| create_time | datetime | 创建时间（UTC） |

**node_edge 表（节点连接关系 · 新增）**

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| snapshot_id | int | 外键 → snapshot |
| from_node_id | int | 外键 → node，与 to_node_id 组成联合主键 |
| to_node_id | int | 外键 → node |
| is_passable | tinyint | 是否可通行（0/1） |
| action_point_cost | int | 通行消耗行动力 |
| conf | decimal(4,3) | 连接关系的识别置信度 |

> **本表是 v2.2 最关键的一处补齐**。产品核心是"平面探索的二维路径规划"，但 v2.1 只有节点坐标、**没有任何连接关系**——路径搜索没有数据基础。此前只能靠几何距离猜邻接，未定义且不可靠。

**route 表（推荐路线）**

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| route_id | int | 主键 |
| snapshot_id | int | 外键 → snapshot |
| user_id | int | 外键 → user，NOT NULL；游客路线仅为会话临时态，不写本表 |
| mode | varchar(32) | 稳定代码：safe_clear / efficient_score / ending_chase / speedrun / custom；对应中文标签见 P2 |
| rank | tinyint | Top-3 排名 1–3，唯一索引 (snapshot_id, mode, rank, weight_hash)。v2.1 无排名字段 |
| status | varchar(16) | 代码：generated / displayed / chosen / ignored / reviewed（唯一状态源） |
| weight_hash | varchar(64) | 生效权重指纹，作为缓存键（B06）。v2.1 缺失 |
| weight_json | text | 生效权重快照（契约见 4.7），保证结果可复现 |
| score | decimal(10,4) | 路线评分 |
| expected_gain_low / _high | decimal(12,4) | 以 route.score 同一版本化效用单位计算的预期区间；不得把不同资源原始数量直接相加。计算参数须随路线版本固定 |
| fail_probability | decimal(4,3) | 失败概率 0–1 |
| explanation | text | 首选理由（v2.1 用 varchar，长度不合理） |
| risk_note | text | 风险预警（B09 要求不得静默推荐） |
| is_edited | tinyint | 是否被用户手动修改过（0 引擎原版 / 1 用户改过） |
| is_favorited | tinyint | 是否被用户收藏（0/1） |
| parent_route_id | int | 外键 → route（可空）。改线来源，支持"原版 vs 改线"对比 |
| model_version_id | int | 外键 → model_version（可空） |
| reproducibility_json | text | 固定 engine_version、rule_data_version、input_schema_version、confidence_profile_version 与随机种子；缺项时标记为不可原样复现 |
| create_time | datetime | 创建时间（UTC） |

**route_step 表（路线步骤 · 新增）**

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| route_step_id | int | 主键 |
| route_id | int | 外键 → route |
| step_index | int | 步骤序号，唯一索引 (route_id, step_index) |
| node_id | int | 外键 → node（可空，如"触发追猎战"这类非节点步骤） |
| action_point_cost | int | 本步行动力消耗 |
| gain_note | varchar(255) | 触发条件 / 预期收益说明 |

> 替代 v2.1 的 `route.steps`（JSON 内嵌 node_id）：JSON 内的引用无法建立外键完整性，P2 承诺的"每步行动力消耗"也无字段落点。

### 4.4 识别域（7 表）

**image_asset 表（上传原图 · 新增）**

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| image_asset_id | int | 主键 |
| user_id | int | 外键 → user，NOT NULL；仅登录用户云端持久原图使用 |
| storage_path | varchar(255) | 对象存储路径 |
| sha256 | varchar(64) | 内容哈希；唯一性按 (user_id, sha256) 隔离。游客临时文件不建此表记录，临时对象须在会话过期后自动清除 |
| mime | varchar(32) | 原始格式：image/jpeg / png / webp / heic |
| width / height | int | 像素尺寸（矫正后） |
| bytes | int | 文件字节数（上限 20MB，见第九章） |
| is_long_image | tinyint | 是否判定为长图并分段（0/1，阈值见 B10） |
| rotate_applied | smallint | EXIF 方向矫正角度（0/90/180/270） |
| create_time | datetime | 创建时间（UTC） |

**recognition_job 表（识别任务 · 新增）**

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| job_id | int | 主键 |
| snapshot_id | int | 外键 → snapshot（可空；登录用户未保存局面时可空） |
| image_asset_id | int | 外键 → image_asset；仅持久云端任务使用。游客任务在会话临时态执行，不写本表 |
| mode | varchar(8) | 持久任务仅为 cloud；local 在浏览器本地处理，不创建此表记录 |
| status | varchar(16) | 代码：queued / processing / succeeded / failed / timed_out / cancelled |
| profile_id | int | 外键 → resolution_profile（可空） |
| model_version_id | int | 外键 → model_version（可空） |
| retry_count | tinyint | 重试次数（B14 降级策略） |
| error_code | varchar(32) | 失败错误码（可空） |
| started_at / finished_at | datetime | 开始 / 结束时间（UTC，可空） |
| create_time | datetime | 创建时间（UTC） |

> 状态机里有"识别中"、边界条件讲并发时序错乱，但 v2.1 没有任何任务实体，状态无从落地、超时与重试无从实现。

**image_segment 表（长图分段 · 新增）**

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| segment_id | int | 主键 |
| image_asset_id | int | 外键 → image_asset |
| segment_index | int | 从 0 开始的顺序号；同一原图唯一 |
| crop_json | text | 原图坐标系的裁切矩形与重叠像素 |
| status | varchar(16) | 代码：queued / processing / succeeded / failed |
| result_hash | varchar(64) | 成功分段识别结果哈希 |

> 仅登录用户云端任务持久化分段记录；游客与本地模式在临时态处理。全部必需段成功前不得合并或生成最终 snapshot。

**field_confidence 表（字段级置信度 · 新增）**

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| field_confidence_id | int | 主键 |
| snapshot_id | int | 外键 → snapshot |
| subject_type | varchar(16) | 字段所属实体：snapshot / node / operator / relic / part |
| subject_id | int | 所属实体 ID；snapshot 级字段可空 |
| field_path | varchar(128) | 规范字段路径，例如 snapshot.target_hp 或 node:123.node_type |
| value_json | text | 识别值的 JSON 编码；空值使用显式 null 并区分未识别 |
| conf | decimal(4,3) | 该字段置信度 0–1 |

> P1 承诺"识别结果带**字段级**置信度分级"、S5 要求"低置信度字段标黄"、边界条件讲"部分字段识别失败"——但 v2.1 只有 `node.conf` 一个字段级置信度，资源栏、藏品、零件、编队的置信度**无处存放**。本表补齐。

**correction 表（识别纠错 / 训练样本回流）**

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| correction_id | int | 主键 |
| snapshot_id | int | 外键 → snapshot |
| node_id | int | 外键 → node（可空）。**新增**：v2.1 只能挂 snapshot，纠正 node 属性时无法定位是哪个节点 |
| image_asset_id | int | 外键 → image_asset。审核需看原图 |
| field_name | varchar(64) | 被纠正的字段名（如 target_hp / node_type） |
| old_value | varchar(255) | 识别原值 |
| new_value | varchar(255) | 用户修正后的值 |
| status | varchar(16) | 代码：pending_review / approved / rejected |
| reviewer_id | int | 外键 → user（可空）。**新增**：审核人 |
| review_note | varchar(255) | 审核备注 / 驳回理由（可空）。**新增** |
| create_time | datetime | 创建时间（UTC） |
| review_time | datetime | 审核时间（UTC，可空） |

**resolution_profile 表（分辨率画像档位 · 新增）**

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| profile_id | int | 主键 |
| theme_id | int | 外键 → theme |
| aspect_ratio | varchar(16) | 宽高比，如 16:9 / 9:16 / 4:3 / 20:9 |
| width / height | int | 基准像素尺寸 |
| ui_scale | decimal(4,2) | UI 缩放系数（PC 窗口化与移动端差异，对应 B27） |
| is_active | tinyint | 是否启用（0/1） |
| update_time | datetime | 最近修改时间（UTC） |

> A3 要"管理识别 Resolution Profile 档位"、B07 要"检测 profile 不匹配"，v2.1 既无表也无档位清单，功能无从落地。档位初始清单见 Q-11。

**model_version 表（模型 / 规则库版本 · 新增）**

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| model_version_id | int | 主键 |
| name | varchar(64) | 版本名 |
| lifecycle_status | varchar(16) | 版本生命周期：training / canary / production / retired；避免与游戏 stage 实体混淆 |
| gray_ratio | tinyint | 灰度比例 0–100（A3 灰度发布落点） |
| metrics_json | text | 离线指标与回归对比（契约见 4.7） |
| released_at / deprecated_at | datetime | 上线 / 下线时间（UTC，可空） |
| create_time | datetime | 创建时间（UTC） |

> A3 管"规则库版本、灰度发布"，B22 要求模型更新后历史建议仍可复现——v2.1 无任何版本字段，两件事都做不到。

### 4.5 用户与运维域（2 表）

**user 表（用户）**

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| user_id | int | 主键 |
| login_name | varchar(64) | 登录名，唯一索引。**新增**：v2.1 只有 nickname，无法认证 |
| password_hash | varchar(255) | 密码哈希（bcrypt/argon2），**新增** |
| nickname | varchar(64) | 昵称 |
| role | varchar(16) | 角色：player 普通玩家 / pro 高级玩家 / admin 管理员（对应 1.2 与 2.3） |
| status | varchar(16) | 账号状态：正常 / 禁用 / 已注销 |
| weight_pref_json | text | 自定义权重偏好 + 账户偏好（本地模式默认开关、默认目标模式；仅 pro 使用权重部分） |
| last_login_at | datetime | 最近登录时间（UTC，可空） |
| create_time | datetime | 注册时间（UTC） |
| update_time | datetime | 最近修改时间（UTC） |

**admin_audit_log 表（管理操作审计 · 新增）**

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| log_id | int | 主键 |
| admin_user_id | int | 外键 → user |
| action | varchar(32) | 操作类型：create / update / delete / approve / reject / release |
| target_table | varchar(64) | 目标表名 |
| target_id | varchar(64) | 目标记录 ID |
| detail_json | text | 变更明细（前后值） |
| create_time | datetime | 操作时间（UTC） |

> A1/A2/A3 都是管理员写操作，B29 讲批量导入出错——没有任何审计与回滚依据。

### 4.6 约束、索引与外键


- **唯一约束**：`theme.code`；`user.login_name`；`image_asset(user_id, sha256)`；`image_segment(image_asset_id, segment_index)`；`route(snapshot_id, mode, rank, weight_hash)`；`run_snapshot(run_id, order_seq)`；`route_step(route_id, step_index)`；`relic_tag_map(relic_id, relic_tag_id)`；持有物关联表分别唯一约束 (snapshot_id, operator_id)、(snapshot_id, relic_id)、(snapshot_id, part_id)；`field_confidence(snapshot_id, subject_type, subject_id, field_path)`。
- **幂等约束**：已登录保存请求以 (user_id, content_hash, input_schema_version) 去重；图片上传幂等键按 (user_id 或 session_id, endpoint, mode, sha256) 限定作用域。游客仅在会话内存去重，禁止跨用户复用对象或识别结果。
- **关键外键**：除普通外键外，`node` 增加唯一键 (snapshot_id, node_id)，`snapshot.current_node_id` 与 `node_edge` 两端均使用复合外键保证节点属于当前 snapshot；`route_step` 通过 route.snapshot_id 与 node.snapshot_id 校验同一局面。无效或跨快照引用必须拒绝。
- **级联策略**（B21）：删除 `run` 级联删除 `run_snapshot`；删除 `snapshot` 时其 `route` / `node` 级联删除，但若该 `route.is_favorited=1` 或已进入 `correction` 回流，则改为软删除（`status='已丢弃'`）并保留原图。具体保留期见 Q-12。
- **常用索引**：`snapshot(user_id, create_time desc)`；`snapshot(order_seq)`；`field_confidence(snapshot_id, conf)`；`correction(status, create_time)`；`recognition_job(status)`。
- **通用列**：所有业务表建议加 `create_time` / `update_time`；v2.1 的 `node` 表两者皆无，无法审计与排序。

### 4.7 JSON 字段契约

| 字段 | 用途 | 契约状态 |
| --- | --- | --- |
| `snapshot.raw_json` | 云端识别原始输出，供纠错与离线分析 | 仅用户明确同意留存时保存；本地识别与未同意留存时为空。顶层须含 `fields`（与 `field_confidence` 一致）、`nodes`、`edges`、`profile_id`。存在时为**只读留档**，业务查询一律走关系表；两者不一致时以关系表为准 |
| `snapshot.ending_progress_json` | "追结局"模式的目标相关度计算依据 | 结构：`{"ending_id":int,"triggered":[event_id...],"missing":[event_id...]}`。**依赖 `ending.prereq_json`，具体内容待补 Q-05** |
| `ending.prereq_json` | 结局条件链定义 | 结构：`{"all_of":[cond...],"any_of":[cond...]}`，cond 形如 `{"type":"relic","relic_id":n}`。**待补 Q-05** |
| `relic/part/event.effect_json` | 供决策引擎量化的结构化效果 | 结构：`{"resource":{...},"combat":{...},"conditional":{...}}`。**待补 Q-02**；未补齐前决策引擎只能吃自然语言，量化因子不可用 |
| `stage.reward_json` | 奖励与掉落，"预期收益区间"计算依据 | **待补 Q-04** |
| `route.weight_json` | 生效权重快照，保证结果可复现 | 结构：`{"w1":..,"w2":..,...}`，键与附录 B 的 `V(n)` 因子一一对应。**默认值与归一化见 Q-02** |
| `user.weight_pref_json` | 用户权重偏好与账户偏好 | 结构：`{"weights":{...},"local_mode_default":bool,"default_mode":string}` |
| `model_version.metrics_json` | 离线指标与上线前回归对比 | **待补 Q-08** |
| `node.pos_x / pos_y` | 节点位置 | 归一化到 `resolution_profile` 基准画布的 0–1 相对坐标；跨档位对比前必须先按 profile 归一化 |

---

## 五、关键状态流转

> 每个状态机都有明确字段落点。v2.1 只给了 `snapshot` / `correction` 两个落点，却声明"每个状态机都有落点"——现已补齐 Route、Run、RecognitionJob 三个落点字段（见第四章）。

#### 状态落点总表

| 状态机 | 落点字段 | 取值 |
| --- | --- | --- |
| Snapshot | `snapshot.status` | pending / recognizing / recognized / awaiting_confirmation / failed / confirmed / used_for_decision / discarded |
| RecognitionJob | `recognition_job.status` | queued / processing / succeeded / failed / timed_out / cancelled |
| Correction | `correction.status` | pending_review / approved / rejected |
| Route | `route.status` | generated / displayed / chosen / ignored / reviewed |
| Run | `run.status` | active / settled / abandoned |

**局面（Snapshot）状态流转**（落点 `snapshot.status`）

```
待识别 ──▶ 识别中 ──┬─▶ 已识别 ──▶ 已确认 ──▶ 已用于决策
                    │      ▲  │
                    │      │  └──(用户重新识别)──▶ 待识别
                    │      │
                    └─▶ 识别失败 ──┬─▶ 已识别（用户人工补齐全部字段）
                                   └─▶ 待识别（重新上传/重新识别）
                    │
                    └─(并发乱序/被新任务取代)──▶ 已丢弃
```

> **v2.1 的问题已修**：旧的"识别失败"是一个只有入边、没有出边的死状态。现给出两条出边（人工补齐 → 已识别；重新识别 → 待识别），并补上"已丢弃"以承接 B11 的乱序结果。

#### 置信度分级 → 状态映射（新增，v2.1 缺失）

| 字段级置信度 | P1 规定动作 | 得到的 snapshot.status | 是否需经 S5 |
| --- | --- | --- | --- |
| 全部必需字段 conf ≥ 0.950 | 自动采信 | recognized → confirmed | 否 |
| 存在 0.800 ≤ conf < 0.950 | 采信并提示 | recognized | 否（提示性） |
| 任一必需字段缺失或 conf < 0.800 | 强制人工确认 | awaiting_confirmation | 是，校正后 → confirmed |
| 无任何字段命中 | 提示未识别到有效局面 | 识别失败 | — |

**识别纠错（Correction）状态流转**（落点 `correction.status`）

```
待审核 ──┬─▶ 已通过（进入回流池，按 model_version 批次归集）
         └─▶ 已驳回（须填 review_note）
```

**路线建议（Route）状态流转**（落点 `route.status`；generated / displayed / chosen / ignored / reviewed 为唯一状态源，不另存 `is_chosen`）

```
generated ──▶ displayed ──┬─▶ chosen
                          └─▶ ignored
                                │
        (run.status=settled) ──▶ reviewed
```

> 用户拖拽改线生成**新的** route（`is_edited=1`、`parent_route_id` 指向原路线），原 route 保持既有状态不变。

**一局探索（Run）状态机**（落点 `run.status`）

```
开局 ──▶ 进行中 ──┬─▶ 已结算（通关结算 / 追猎战败）
                  └─▶ 已放弃（用户主动结束或长期无新快照）
```

> **定位澄清**：产品不与游戏通信，**无法直接观测游戏内进程**。因此 `run.status` 是**产品侧由快照推断**的状态，不是游戏内真实状态：由用户在 S3 标记或按快照序列推断推进；"追猎战败"只有在识别到结算画面后才判定。这一点 v2.1 把游戏内状态与产品实体混为一谈，现已明确。

---

## 六、边界条件与异常（B01–B30）

> 每条都有稳定编号（B01–B30），可被测试用例与其他文档引用。v2.1 使用顺序编号，插入即重排、无法引用。


1. **B01 识别结果为空**：上传非游戏画面/无关图片，无任何节点与资源命中 —— 不生成建议，提示"未识别到有效局面"并引导重截；`snapshot.status=识别失败`。
2. **B02 行动力 = 0 且未进下层**：强制提示"下一步将触发追猎战"。注意：行动力为 0 时**不可再移动**，因此建议内容只能是"追猎战胜率评估 + 风险预警 + 是否使用的非移动类战前增益"，**不得**推荐"先去走某个节点"（v2.1 在此处推荐"先走应急助力"，逻辑不成立）。
3. **B03 行动力低但 > 0**：此时才应优先推荐"应急助力 / 补给品"等行动力续航节点，并给出"走到该节点后是否还有余量进下层"的余量推演。**这是 B02 被修正后被拆出来独立成立的那条边界。**
4. **B04 同一局面重复提交**：云端识别按 (用户/会话, endpoint, mode, 图片 SHA-256) 幂等；保存结构化局面另按 (user_id, content_hash, input_schema_version) 去重。跨用户不复用对象或结果；游客仅会话内存去重。
5. **B05 部分字段识别失败（置信度 < 0.800 或必需字段缺失）**：不得进入 confirmed；登录用户在 S5 校正，游客仅在临时界面校正并重新计算，不提交回流。可选字段缺失时须标注降级因子与影响，不得伪造置信度。
6. **B06 并发生成路线**：缓存键为 (snapshot_id, mode, weight_hash, model_version_id, rule_data_version)；`weight_hash` 仅代表权重摘要，不单独构成缓存键。输入确认后冻结，任何输入/版本变化都生成新键。
7. **B07 游戏版本更新导致 UI 变化**：节点图标/资源栏位置漂移 —— 当识别失败率或 `node_edge.conf` 低于阈值时，判定 `profile_id` 不匹配，标记"版本可能已更新，识别结果仅供参考"，并触发管理员 A3 更新模板。阈值见 Q-11。
8. **B08 源石锭不足但建议走到商店**：路线经过「诡意行商」但当前源石锭不足以购买关键藏品 —— 建议需校验资源可行性，给出"先走哪个资源节点再进商店"的替代路径。
9. **B09 追猎战失败风险极高**：当前战力评分远低于追猎战阈值 —— 必须给出风险预警与量化概率（写入 `route.risk_note` 与 `fail_probability`），不得静默推荐。**战力评分公式与阈值见 Q-02。**
10. **B10 移动端图片异常**：HEIC 格式、超长图（藏品列表长截图）、旋转 90° —— 识别前做格式转码、EXIF 方向矫正、长图分段。规格：格式 JPG/PNG/WebP/HEIC；≤ 20MB；最长边 > 20000px 判定为长图并分段；分段结果需按 `order_seq` 合并。
11. **B11 多张截图并发识别的时序错乱**：玩家快速连截多张，后端并发处理可能乱序返回 —— 以 `snapshot.order_seq`（会话内单调递增，落库）归位；前端按序号渲染，不允许"第二张结果先于第一张显示"；被新任务取代的旧结果置 `status=已丢弃`。
12. **B12 识别结果违反游戏规则**：藏品数超上限、零件数 > 零件箱容量（10）、行动力为负、行动力 > `action_point_max` —— 判定为识别错误并标红重试，不静默采信。（藏品上限数值见 Q-01。）
13. **B13 游客识别与临时数据**：游客识别结果仅驻留会话内存，短期原图临时缓存会话结束/超时后清除；不创建数据库 snapshot/image_asset/correction 记录，不返回持久 ID。会话令牌须绑定临时结果并防 IDOR；游客可在当前会话内校正但不回流。登录后的保存为显式新建结构化 snapshot，原图不迁移。配额见第九章。
14. **B14 识别服务不可用**：本地识别失败仅更新浏览器临时任务状态，不写服务端 `recognition_job`；云端模型加载失败、推理超时或 5xx 才更新持久任务状态并按 `retry_count` 重试。前端展示失败原因并提供"重试 / 改用另一识别模式"入口；切换到云端前须再次明示上传并取得用户操作，不静默失败。
15. **B15 本地模式与云端模式结果不一致**：只有用户主动选择对比并同意上传后才运行第二条链路；默认以所选模式结果为准，差异仅在本机会话显示。未经同意不得将本地字段或原图发送云端；模型版本差异须在 UI 明示。
16. **B16 时区与时间戳**：所有 `datetime` 一律存 UTC，前端按用户时区展示；`order_seq` 为**服务端分配**的单调递增序列，不依赖客户端时钟，避免时钟回拨与离线补传导致乱序。
17. **B17 未知 / 新增节点类型**：游戏版本新增 node_type 时，识别结果落 `node_type='未知'`，标记该节点不可评分，并触发管理员告警与词条补录；决策引擎对未知类型使用保守默认值，不得崩溃或静默忽略。
18. **B18 零件箱已满（容量 10）**：已持有 10 个零件时又识别到第 11 个 —— 区分"识别错误"与"游戏内事实（拒绝获得）"：与 `snapshot_part` 记录数交叉校验，超出即按 B12 处理并提示用户确认。
19. **B19 同一用户多端 / 多标签并发**：并发上传与登录态竞争 —— 以 `session_id` + 用户维度做并发控制，`order_seq` 按用户维度单调递增，避免跨端错序。
20. **B20 匿名滥用与配额**：游客可上传 = 无鉴权即可消耗推理资源 —— 按 IP + 会话限流（具体配额见第九章），超限返回明确的配额错误而非静默排队。
21. **B21 snapshot / route 生命周期**：删除用户或快照时，级联规则见 4.6；`is_favorited=1` 的 route 与已回流 correction 改为软删除并保留原图，避免收藏失效与训练样本丢失。
22. **B22 模型更新后历史建议不可复现**：`route.model_version_id` 与 `snapshot.model_version_id` 记录当时版本；复盘页须以当时版本重放或明确标注"按新模型重算，可能与当时不一致"。
23. **B23 灰度期新旧模板并存**：`model_version.gray_ratio` 决定命中版本，实际使用的版本写入 `snapshot.model_version_id`，统计与回归对比按版本分组。
24. **B24 结局互斥与已锁定**：某结局条件已被其余分支排除时，"追结局"模式须明确提示"该结局已不可达"并切换推荐目标，不得继续按原目标给路线。
25. **B25 行动力边界规则未定**：上限、是否可超过初始值、进入下一层是否重置或补满、追猎战胜后是否回复 —— 需玩法确认（**Q-01**）；在确认前，涉及行动力的建议一律附"规则待确认"标注。
26. **B26 非中文 / 国际服 UI**：非简体中文客户端或国际服截图的文本区域与 OCR 语言不同 —— 本期仅支持简体中文 UI（见第七章），命中非中文界面时明确提示不支持，而非给出低质结果。
27. **B27 PC 与移动端比例差异**：PC 窗口化截图与移动端截图宽高比、UI 缩放不同 —— 由 `resolution_profile` 档位区分，未命中任何档位时按 B07 处理。
28. **B28 角色升级与权重迁移**：`player → pro` 时应继承并启用已有 `weight_pref_json`；`pro → player` 时保留数据但停用自定义权重，历史 route 的 `weight_hash` 不变以维持可复现。
29. **B29 管理员批量导入词条出错**：导入前须校验（枚举取值、外键、必填），提供预览与逐行错误报告；支持整批回滚，所有写操作落 `admin_audit_log`。
30. **B30 合规与账号风险**：本产品为第三方非官方工具，仅做"识别 + 建议"，不自动点击、不注入进程、不读写游戏内存。S1/S11 在首次使用前展示声明并记录确认版本与时间；未确认时允许退出，不允许上传截图或调用识别。

---

## 七、范围边界

### 7.1 永久不做（产品红线）

- **不提供任何自动化操作**：不自动点击、不模拟输入、不注入游戏进程、不读写游戏内存 —— 仅做「识别 + 建议」。
- **不接入真实游戏数据接口**：一切识别基于用户主动提供的截图，不与游戏客户端通信。
- **不做账号交易 / 代练 / 充值**。
- **不做实时对战 / 联机功能**。
- **不做多语言 / 非简体中文 UI 识别**（对应 B26）。

### 7.2 本期不做（v7.2 明确不做，非能力不足）

| 事项 | 原因 |
| --- | --- |
| 真账号体系与数据落库 | 需要后端与服务器；当前为演示级鉴权 |
| S6 沙盘推演 / S7 复盘 / S9 我的 | 依赖落库，无库则无法做 |
| 历史主题兼容 | 仅支持「沉沦者的黑流树海」 |
| 跨端同步 | 无账号体系，同步无载体 |
| 藏品掉率/概率补齐 | 301 件中仅 191 件有售价，缺失部分源头无数据 |

### 7.3 原「不做」但已做（v3.5 之后的变化）

| 原边界 | 变化 |
| --- | --- |
| 「不做移动端桌面助手（仅 Web）」 | **已做 Windows 桌面版**（Electron），并给出 Android/iOS/macOS 路线图（见 14.5） |
| 「交付形态仅 Web」 | 增加静态包 + 桌面安装包 + 多端流程图三种交付物 |
| 「不做节点概率」 | v7.1 增加概率推测（层内数量 × 距离约束） |

---

## 八、接口约定（统一约定）

> 接口路径清单的唯一权威在 [12.10])（由 OpenAPI 实际注册导出，33 个 API 路径）。本章只定义**跨接口的统一约定**，不再维护第二份路径表——v2.8 之前这里另有一份 26 行清单，与实际实现各自漂移，已废弃。

[])

| 约定 | 内容 |
| --- | --- |
| 鉴权 | 除 `/api/auth/register`、`/api/auth/login`、`/api/health` 外，一律要求身份（教学骨架用 `X-User-Id` 头；生产替换 JWT）。游客不得访问持久 snapshot ID。 |
| 权限 | 按 2.3 权限矩阵校验：沙盘仅 pro/admin；词条写、纠错审核、模型版本仅 admin；他人局面/路线/对局一律 403。 |
| 归属 | 读取或修改局面、路线、识别任务、对局前，必须先校验其归属；越权返回 403，不存在返回 404。 |
| 本地识别 | 本地模式不调用 `/api/images` 与 `/api/recognition/jobs`，原图与 OCR 中间结果不出本机（PRD B10）。 |
| 幂等 | 识别任务用 `Idempotency-Key`，作用域＝用户/会话 + 接口 + 识别模式 + 内容哈希（B04）；确认局面、采纳路线、结算对局均为幂等操作。 |
| 缓存 | 路线缓存键＝(`snapshot_id`, `mode`, `weight_hash`, `model_version`, `rule_version`)，任一变化即生成新键（B06）。 |
| 分页 | 统一 `page` / `page_size`，默认 20，上限 100。 |
| 错误 | 统一返回 `{code, message, detail}`；已定义错误码：`LOGIN_REQUIRED`、`GUEST_FORBIDDEN`、`FORBIDDEN`、`NOT_FOUND`、`CONFIRM_BLOCKED`、`GRAPH_NOT_READY`、`MISSING_IDEMPOTENCY_KEY`、`IMAGE_TOO_LARGE`、`REVIEW_NOTE_REQUIRED`、`UNKNOWN_FIELD`、`PRO_REQUIRED`。 |

---

## 九、非功能需求

> v2.1 完全没有非功能需求。识别是重资产功能，缺此章则成本、容量与合规都无法估算。

| 类别 | 要求 | 状态 |
| --- | --- | --- |
| 性能 | 从用户点击提交到 Top-3 建议首屏可交互：云端端到端 P95 ≤ 8s（含上传、识别、决策、渲染）；本地端到端 P95 ≤ 3s（指定基准设备、模型预热）；建议计算在已确认局面上 P95 ≤ 2s；首屏 P95 ≤ 2s | 压测环境、样本图片尺寸、并发量与设备基准均由 Q-07 确认后验收 |
| 容量 | 单图 ≤ 20MB；最长边 ≤ 20000px（超出即长图分段）；单用户历史快照保留上限待定 | 图片规格已定；保留上限见 Q-12 |
| 并发 | 同时处理的识别任务上限、排队策略与队列超时时间 | **Q-13** |
| 配额与限流 | 游客按 IP+会话、登录用户按 user 限流；超限返回明确配额错误（B20） | 具体配额 **Q-13** |
| 安全 | 全站鉴权、按 2.3 权限矩阵校验、越权防护、上传内容类型校验与病毒扫描、接口限流、密码用 bcrypt/argon2 存储 | **部分实现**：PBKDF2 口令哈希、HMAC 签名令牌（**密钥强制注入，生产禁止自动生成**）、归属与分享权限、上传 magic-bytes 白名单与大小限制、**CORS 来源白名单（不再用 *）**、登录/注册/识别限流、**令牌吊销（登出即全端失效）**、**上传总量配额**；**未做**病毒扫描、argon2（列为技术债） |
| 隐私 | 截图可能含 UID / 昵称等个人信息 —— 提供本地模式（图片不出本机）、原图保留期与一键删除、账号注销与数据导出；回流样本脱敏后才可用于训练 | 机制已定，保留期见 Q-12 |
| 可用性 | 识别服务不可用时展示降级页并支持切换识别模式（B14）；核心浏览功能不依赖识别服务 | 已定 |
| 成本 | 单次云端识别成本预算与月度总额上限，超限降级策略 | **Q-13** |
| 兼容性 | Chrome / Edge / Safari 最近两个大版本；移动端 iOS 15+ / Android 10+；PC 与移动端分辨率档位见 Q-11 | 已定（版本号可调） |
| 可观测 | 覆盖 1.3 与本章验收：上传/识别/决策/渲染分阶段时延及端到端 P95、瀑布图展开率、沙盘对比成功率、纠错通过率、训练批次回归结果；明确事件定义、分母、统计窗口和版本维度 | 事件口径须随埋点字典交付 |

---

## 十、待决清单（Open Questions）

> 凡需玩法数值或产品决策才能定稿的项，集中于此。**每项必须由标注的负责方给出结论并回填正文**，不允许长期悬空。

| 编号 | 问题 | 影响 | 负责方 |
| --- | --- | --- | --- |
| Q-01 | 干员 / 敌人的数值面板、藏品与零件持有上限、行动力上限与层间重置规则 | B09 战力评分与阈值、B12 规则校验、B25 行动力边界 | 玩法组 |
| Q-02 | `effect_json` 结构化效果契约、`V(n)` 各权重默认值与归一化方式 | 决策引擎可量化性与"可解释评分"卖点 | 算法组 |
| Q-03 | 六个常规区域的官方名称与隐藏层名称核对 | 附录 A 基线、`region.name` 种子数据 | 玩法组 |
| Q-04 | `stage.reward_json` 奖励与掉落结构 | P2 预期收益区间、B08 资源可行性校验 | 玩法组 + 算法组 |
| Q-05 | 结局数量与互斥关系、`ending.prereq_json` 条件链结构 | 追结局模式、B24 结局锁定 | 玩法组 |
| Q-06 | `snapshot.squad` 分队取值清单 | 枚举规范合规、分队相关评分因子 | 玩法组 |
| Q-07 | 各性能指标的压测基线确认 | 1.3 验收口径、第九章性能目标 | 研发组 |
| Q-08 | 批量微调批次规格：触发人、样本量下限、灰度比例、回归对比与回滚条件 | A2 落地、A3 灰度发布、B23 | 算法组 + 运营 |
| Q-09 | 关卡类型「鸭爵」的定义与归属（是否属 stage.type） | 词条完整性、`stage.type` 枚举 | 玩法组 |
| Q-10 | `node.marker_type` 取值清单与移动 / 时效规则 | 1.1 节点标记机制、B17 未知类型 | 玩法组 |
| Q-11 | Resolution Profile 初始档位清单与"模板漂移"判定阈值 | A3 管理、B07 版本漂移告警、B27 | 算法组 |
| Q-12 | 原图与快照的保留期、注销与删除的数据处理口径 | 第九章隐私、B21 生命周期 | 产品 + 法务 |
| Q-13 | 并发上限、游客与用户配额、单次识别成本预算 | 第九章并发/配额/成本、B20 | 研发组 + 运营 |

---

## 十一、历次评审整改与实施约束


- **本地模式边界**：浏览器本地推理期间不上传图像、裁剪图、原始识别 JSON；用户主动保存时只发送明确列出的结构化字段。未提供兼容模型或浏览器能力时，明确禁用本地模式，不得静默转云端。
- **游客临时态**：游客原图与识别数据只放短期会话缓存；不写业务数据库、不做纠错回流、不产生可在会话外使用的 ID。会话过期、浏览器关闭或配额耗尽时给出可见提示。
- **长图分段**：每段使用临时 segment_index、裁切范围与状态；任一段失败时允许单段重试，只有全部必需分段成功后才合并；段序号不与 run 的 order_seq 混用。
- **数据版本复现**：每条 route 的 `reproducibility_json` 固定记录识别模型、分辨率画像、决策引擎版本、规则/词条数据版本、权重快照、输入规范版本及随机种子；任一项缺失时历史复盘只能标记“按当前版本重算”。
- **建库状态**：本稿仍为字段草案。所有字段的可空性、默认值、精度、检查约束、复合外键及索引需在数据库 DDL 评审中确认后，才可称为可执行建库规格。
- **待决项门禁**：Q-01/02/04/05/06/08/09/10/11/12/13 中影响当前 MVP 的项目未定时，对应功能不得标记为可验收；Q-03 等词条数据问题不得阻断不依赖该数据的基础浏览功能。

---

## 十二、技术方案落地（借鉴《任务书·技术方案落地》方法论）

本章把「纸上 PRD」补成「能跑的技术方案」。方法论对齐任务书三原则：**技术栈先定死 → 功能点逐个翻译成接口 → 每个设计决策答得上「为什么」**。凡本章出现的选型，必须给出理由；凡引用表/字段，一律与第四章命名一致。

### 12.1 技术栈（已定，不可改）

| 层 | 选型 | 为什么这么选 |
| --- | --- | --- |
| 后端框架 | **FastAPI**（Python 3.11+） | ① 原生 async，图像识别任务是重 IO/网络调用，异步并发吞吐优于同步 Flask；② 自带 OpenAPI 文档，接口清单可自动生成、前后端契约不漂移；③ Pydantic 做请求校验，天然贴合「字段级置信度 / 幂等键」这类强校验场景 |
| 数据库 | **SQLite** + **SQLAlchemy 2.x ORM** | ① 单机 Web 站 + 词条/局面数据量级可控，SQLite 零运维、随项目走；② ORM 隔离方言，未来切 PostgreSQL 只改连接串不改模型；③ 与任务书示范同栈，降低学习/评审成本 |
| 前端 | **Vue 3** + Vite + TypeScript + Pinia | ① 地图画布（节点图 + 路线流动光效）需复杂交互，Vue3 组合式 API + Canvas/ECharts 生态成熟；② Vite 冷启动快，适合快速迭代；③ 组件化天然对应「页面清单 S1–S10」 |
| 图像识别 | 本地 **ONNX Runtime** / 云端 **独立推理服务** | ① 本地模式要求「原图不离开本机」（P1），ONNX 在浏览器 WASM 或本机推理；② 云端识别是独立微服务，通过 `/api/recognition/jobs` 异步解耦，避免阻塞 Web 进程 |

### 12.2 功能点 → FR 编号 → 接口映射（全覆盖）

将第二章 P1–P6 / A1–A3 重编号为 **FR-xx**（与任务书「FR-Uxx/FR-Mxx/FR-Axx」同法），并逐个翻译成 REST 接口。状态变更类接口必须写清「从什么状态改成什么状态」；每个接口附一句「为什么」。

| FR | 功能 | 接口方法 + 路径 | 状态变更 | 为什么这么设计 |
| --- | --- | --- | --- | --- |
| FR-U01 | 截图导入与识别 | POST /api/recognition/jobs | —（异步任务） | 识别是重活，同步会超时；用 job 异步 + Idempotency-Key 幂等（对应 B03 重复提交） |
| FR-U01b | 查询识别结果 | GET /api/recognition/jobs/{job_id} | — | 前端轮询拿结果，任务与结果分离，失败可重试 |
| FR-U02 | 上传原图（仅云端） | POST /api/images | — | 本地模式不上传原图，故单独接口；登录返回持久 image_asset_id，游客返回短期引用 |
| FR-U03 | 显式保存局面 | POST /api/snapshots | snapshot.status: 待识别→已识别 | 只收结构化字段不收原图，落实「原图本地、字段云端」的数据边界（B10） |
| FR-U04 | 路线推荐 | POST /api/snapshots/{id}/routes:recommend | route.status: generated | 推荐是重计算，用 :recommend 子资源语义区分「生成」与「查询」；命中缓存直接返回（B06） |
| FR-U05 | 确认局面 | POST /api/snapshots/{id}/confirm | snapshot.status: 已识别→已确认 | 必需字段缺失或 conf<0.8 返回 409（B05），确认是决策前闸门，单独接口保证状态单向 |
| FR-U06 | 校正识别字段 | PATCH /api/snapshots/{id}/fields | snapshot.status: 已识别→已校正 | 用 PATCH 语义（部分更新字段），不覆盖未改字段 |
| FR-U07 | 提交纠错样本 | POST /api/snapshots/{id}/corrections | correction.status: 待审核 | 纠错是「回流训练样本」的入口，单独表单独接口，需用户同意才提交 |
| FR-U08 | 采纳/忽略路线 | POST /api/routes/{id}/choose | route.status: generated→chosen/ignored | 幂等更新，重复请求不重复计数（决策闭环数据） |
| FR-U09 | 拖拽改线重算 | POST /api/routes/{id}/edit | 新建 route(is_edited=1, parent_route_id) | 改线不覆盖原路线，保留原版供复盘对比（P3 要求） |
| FR-U10 | 收藏路线 | POST /api/routes/{id}/favorite | route.is_favorited=1 | 布尔翻转，幂等，简单 POST 即可 |
| FR-U11 | 历史对局/局面 | GET /api/me/runs · GET /api/me/snapshots | — | 分页读当前用户自己的数据，不做跨用户泄露 |
| FR-U03b | 导入节点图（引擎输入） | POST /api/snapshots/{id}/graph | 写 node / node_edge，记 current_node_id | 引擎必须有图才能规划；把「识别结果→图」显式化，避免无输入时伪造路线 |
| FR-U11b | 对局记录 | POST /api/runs · POST /api/runs/{id}/snapshots · POST /api/runs/{id}/settle | run.status: active→settled | 一局多快照，order_seq 由服务端分配；终态不回跳 |
| FR-U12 | 账户与偏好 | GET /api/me · PATCH /api/me | — | 偏好（本地模式默认值、默认目标模式）落 user.weight_pref_json |
| FR-U13 | 沙盘推演 | POST /api/sandboxes · POST /api/sandboxes/{id}/routes:compare | snapshot.is_sandbox=1 | 沙盘局面不计入统计/训练，用独立命名空间隔离 |
| FR-M01 | 词条维护 | POST/PATCH /api/admin/lexicon/{entity} | — | 所有写操作落 admin_audit_log（B29），可追溯 |
| FR-M02 | 纠错审核 | POST /api/corrections/{id}/review | correction.status: 待审核→已通过/已驳回 | 驳回必填 review_note，审核是回流闸门 |
| FR-M03 | 版本与灰度 | POST /api/admin/model-versions · PATCH /api/admin/model-versions/{id} | model_version.gray_ratio | 灰度比例落库，放量/回滚有据可查 |

对照校验：第二章 P1–P6、A1–A3 共 9 项功能全部映射到上表 **19 条** FR 映射，无遗漏。接口的**唯一权威清单**是 12.10（由 OpenAPI 实际注册导出，共 33 个 API 路径）；本章只负责「功能 → 接口」的溯源，不重复维护路径表，避免两处清单各自漂移。

### 12.3 数据表 → SQLAlchemy ORM 模型（可建库）

第四章 31 张表是**设计口径**（草案），本章把其中**核心对局域 + 识别域**落地为可执行的 ORM 模型，枚举一律用常量/枚举定义，不写裸字符串。设计与落地的差集逐表列在 12.9，避免「文档说 31 张、代码只有 14 张」这类口径漂移。

```
# models.py（节选：核心表 + 枚举 + 外键）
from sqlalchemy import Column, Integer, String, Float, Text, DateTime, ForeignKey, Enum, UniqueConstraint
from sqlalchemy.orm import declarative_base, relationship
import enum, datetime

Base = declarative_base()

class SnapshotStatus(str, enum.Enum):     # 枚举而非裸字符串
    PENDING = "pending"          # 待识别
    RECOGNIZING = "recognizing"  # 识别中
    RECOGNIZED = "recognized"    # 已识别
    FAILED = "failed"            # 识别失败
    CONFIRMED = "confirmed"      # 已确认
    USED = "used"                # 已用于决策

class RouteMode(str, enum.Enum):
    SAFE_CLEAR = "safe_clear"
    EFFICIENT_SCORE = "efficient_score"
    ENDING_CHASE = "ending_chase"
    SPEEDRUN = "speedrun"
    CUSTOM = "custom"

class User(Base):
    __tablename__ = "user"
    user_id = Column(Integer, primary_key=True, autoincrement=True)
    nickname = Column(String(64))
    role = Column(String(16))              # player / pro / admin
    weight_pref_json = Column(Text)
    create_time = Column(DateTime, default=datetime.datetime.utcnow)
    update_time = Column(DateTime, onupdate=datetime.datetime.utcnow)

class Snapshot(Base):
    __tablename__ = "snapshot"
    snapshot_id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("user.user_id"))
    status = Column(Enum(SnapshotStatus), default=SnapshotStatus.PENDING, index=True)
    theme_version = Column(String(32))
    difficulty = Column(Integer)            # 保密等级 0-15
    squad = Column(String(32))
    region_id = Column(Integer, ForeignKey("region.region_id"))
    target_hp = Column(Integer)
    hope = Column(Integer)
    originium = Column(Integer)
    action = Column(Integer)
    ending_progress_json = Column(Text)
    global_conf = Column(Float)
    is_sandbox = Column(Integer, default=0)
    create_time = Column(DateTime, default=datetime.datetime.utcnow)
    nodes = relationship("Node", backref="snapshot")

class Node(Base):
    __tablename__ = "node"
    node_id = Column(Integer, primary_key=True, autoincrement=True)
    snapshot_id = Column(Integer, ForeignKey("snapshot.snapshot_id"))
    node_type = Column(String(32))          # 有界取值见 4.2，索引
    state = Column(String(16))              # explored / unexplored
    pos_x = Column(Float)
    pos_y = Column(Float)
    conf = Column(Float)

class NodeEdge(Base):                       # 连接边：地图必须建模为图，非节点集合
    __tablename__ = "node_edge"
    edge_id = Column(Integer, primary_key=True, autoincrement=True)
    snapshot_id = Column(Integer, ForeignKey("snapshot.snapshot_id"))
    from_node_id = Column(Integer, ForeignKey("node.node_id"))
    to_node_id = Column(Integer, ForeignKey("node.node_id"))
    UniqueConstraint("snapshot_id", "from_node_id", "to_node_id", name="uq_edge")

class Route(Base):
    __tablename__ = "route"
    route_id = Column(Integer, primary_key=True, autoincrement=True)
    snapshot_id = Column(Integer, ForeignKey("snapshot.snapshot_id"))
    mode = Column(Enum(RouteMode))
    rank = Column(Integer)
    score = Column(Float)
    explanation = Column(Text)
    risk_note = Column(Text)
    weight_json = Column(Text)
    weight_hash = Column(String(64), index=True)  # 路线缓存指纹
    status = Column(String(16))             # generated / displayed / chosen / ignored / reviewed
    is_edited = Column(Integer, default=0)
    is_favorited = Column(Integer, default=0)
    parent_route_id = Column(Integer, ForeignKey("route.route_id"), nullable=True)
    create_time = Column(DateTime, default=datetime.datetime.utcnow)

class Correction(Base):
    __tablename__ = "correction"
    correction_id = Column(Integer, primary_key=True, autoincrement=True)
    snapshot_id = Column(Integer, ForeignKey("snapshot.snapshot_id"))
    field_name = Column(String(64))
    old_value = Column(String(255))
    new_value = Column(String(255))
    status = Column(String(16), default="pending")  # pending / approved / rejected
    review_note = Column(String(255))
    create_time = Column(DateTime, default=datetime.datetime.utcnow)
    review_time = Column(DateTime)
```

### 12.4 表设计「为什么」问答（必答）

| # | 问题 | 回答 |
| --- | --- | --- |
| 1 | 为什么 `snapshot.status` 用英文枚举而不是中文？ | ① 状态是代码逻辑的分支依据，英文枚举是稳定机器标识，中文是展示层翻译；② 避免「已识别」和「已确认」这类近义中文在代码里被字符串比较时踩坑；③ 与任务书示范「状态字段统一英文枚举」一致 |
| 2 | 为什么 `node_edge` 要单独一张表，而不是把「可达节点列表」塞进 node？ | 地图是**图**（节点+边），路径规划算法（DP/Beam Search/MCTS）的输入是边集。塞进 node 会让「从 A 到 B 是否连通」退化成对每条 node 的列表扫描，无法建索引、无法表达「边」这个一等公民，联表查询和约束都失效 |
| 3 | 为什么 `route_step` 不并进 `route`？ | 一条路线有多个步骤，每步有独立的行动力消耗、收益区间、失败概率、触发条件（P2 逐字段落库要求）。并进 route 只能塞 JSON 或冗余列，无法对「某一步」单独查询/校正/复盘 |
| 4 | 为什么 `weight_hash` 要单独存而不是每次现算？ | 路线生成缓存（B06）靠「mode + 权重」指纹复用，hash 单独落列可建索引，命中缓存时不必反序列化 weight_json 再重算，性能可预期 |
| 5 | 为什么金额/数值字段用 `int`/`float` 的边界要写进 4.7 JSON 契约？ | 置信度、坐标、评分这类数值在 JSON 序列化往返中易丢失精度或类型漂移，契约固定「坐标 0–1 float、置信度 0–1 float、金额类 int(分)」，避免前后端各说各话 |

### 12.5 项目骨架（FastAPI 分层 + Vue3）

```
# 后端：分层（配置 / 模型 / 路由分离，不塞单文件）
backend/
├── app.py                 # 应用入口 + FastAPI 实例
├── config.py              # 配置层：数据库路径、密钥、识别服务地址（读环境变量，不硬编码）
├── models.py              # 模型层：SQLAlchemy ORM（12.3）
├── schemas.py             # Pydantic 请求/响应模型（字段级校验）
├── database.py            # 引擎 + Session
├── engine.py              # 决策引擎：带行动力预算的 Beam Search（真实算法，非 mock）
├── routes/                # 路由层
│   ├── auth.py            #   FR-U11b/U12 注册/登录/偏好/历史
│   ├── snapshots.py       #   FR-U03/05/06 局面保存/确认/校正
│   ├── recognition.py     #   FR-U01/02 识别任务/原图上传
│   ├── routes_api.py      #   FR-U03b/U04/08/09/10 导图/推荐/采纳/改线/收藏
│   ├── runs.py            #   FR-U11b 对局记录与结算
│   ├── corrections.py     #   FR-U07/M02 纠错提交/审核
│   ├── lexicon.py         #   FR-M01 词条查询与维护
│   ├── admin_model.py     #   FR-M03 模型版本与灰度
│   └── sandbox.py         #   FR-U13 沙盘推演
├── deps.py                # 依赖注入：Header 鉴权、归属校验、权限
├── init_db.py             # 建库脚本（25 张表，可 --seed）
├── migrations.py          # 改表迁移 SQL（第十三章 6 个需求）
├── smoke_test.py          # 核心链路冒烟（8 步）
├── audit_test.py          # 鉴权回归 25 项
├── engine_test.py         # 引擎/对局回归 22 项
└── verify_migrations.py   # 改表验证 6 条 + 券并发

# 前端：Vue3
frontend/
├── src/
│   ├── views/             # S1-S10 页面
│   ├── components/        # 地图画布、资源面板、瀑布图、路线叠加
│   ├── stores/            # Pinia（偏好、局面、路线）
│   ├── api/               # axios 封装，对应后端路由
│   └── main.ts
└── vite.config.ts
```

**为什么分层？**配置抽出来（不硬编码在 app.py）——数据库路径/密钥/识别服务地址随环境变，硬编码会导致「改一行配置要动源码 + 误提交密钥」。模型/路由/配置分三层——职责单一：模型只定义数据、路由只做编排与校验、配置只管环境，测试和替换（如换识别服务）互不影响。

### 12.6 核心链路走通（上传截图 → 识别 → 路线建议）

```
用户(S3 领航看板)                后端                      数据库
      │ 上传截图(云端)            │                         │
      ├──POST /api/images────────▶│ 写 image_asset          │
      │                           ├─POST /api/recognition/jobs──▶ recognition_job(status=pending)
      │  返回 job_id              │                         │
      │  POST /api/recognition/jobs (Idempotency-Key)      │
      │                           ├─异步识别(OCR+图结构)────▶ 写 node / node_edge / field_confidence
      │                           ├─job status → done       │
      │  GET /api/recognition/jobs/{id} (轮询)              │
      │  得到 snapshot(待识别)    │                         │
      │  POST /api/snapshots      ├─写 snapshot(status=recognized)  │
      │  POST /api/snapshots/{id}/confirm ─▶ status=confirmed      │
      │  POST /api/snapshots/{id}/routes:recommend (mode=...)      │
      │                           ├─决策引擎(DP/Beam/MCTS)─▶ 写 route + route_step
      │  返回 Top-3 路线          │                         │
      │  S3 渲染地图 + 路线光效    │                         │
```

这条链路横跨 `image_asset`、`recognition_job`、`snapshot`、`node`、`node_edge`、`field_confidence`、`route`、`route_step` 至少 8 张表，非假数据。幂等点：识别任务用 `Idempotency-Key`（按用户/接口/模式/图片 SHA-256 作用域），重复提交不产生第二条 job。

#### 12.6.1 决策引擎的真实实现（已替换 mock）

12.6 描述的时序里，「决策引擎」不是占位函数，而是 `engine.py` 里的**带行动力预算的 Beam Search**：

| 要素 | 实现 | 对应 PRD |
| --- | --- | --- |
| 输入 | `snapshot.current_node_id`（起点）、`node` / `node_edge`（图）、`snapshot.action`（行动力预算） | 4.3 / 附录 A |
| 价值函数 | `V = w1·资源 + w2·战力 − w3·风险 + w4·VOI + w5·目标相关 − w6·成本×0.1`，权重按 5 种目标模式分别给表 | 附录 B |
| 搜索 | BFS + beam（宽度 8、深度 12），每边耗 1 点行动力，节点不重复访问 | 附录 B「DP / Beam Search」 |
| 输出 | Top-K 完整路径 + 由真实节点类型生成的理由与风险提示，落 `route` / `route_step` | P2 / 4.3 |
| 无图时 | 返回 `422 GRAPH_NOT_READY`，**不伪造路线** | 本次修复 |

实测（`engine_test.py`）验证：路径每一步都走真实存在的边、总消耗 ≤ 行动力预算、不同模式的得分排序确实不同、图为空时拒绝规划。

### 12.7 落地验收对照

| 任务书验收项 | 本方案对应 | 状态 |
| --- | --- | --- |
| 接口清单（功能点全映射） | 12.2 FR-xx → 接口映射表（19 条映射；接口总数以 12.10 为唯一来源） | 已覆盖 |
| 数据库建表 + 截图 | 12.3 ORM 模型 + 12.5 骨架，落地后执行 `Base.metadata.create_all` 生成 SQLite | **已完成**（12.8.3 实测建库 26 表） |
| 表设计「为什么」 | 12.4 五问五答 | 已覆盖 |
| 项目骨架 | 12.5 分层目录（FastAPI + Vue3） | 已覆盖 |
| 核心链路走通 | 12.6 上传截图→识别→路线建议 | **已完成**（12.8.4/12.8.5 实测跑通） |
| 链路「为什么」 | 12.4（幂等/状态单向）+ 12.6 时序注释 | 已覆盖 |

*说明：本章的代码不是伪代码，已落盘于 `blackflow/` 并可运行（建库、冒烟、鉴权回归、改表验证四个脚本全部实测通过，结果见 12.8.3–12.8.6 与 13.7）。PRD 与代码的分工是：PRD 定「做什么 + 为什么」，代码是它的可执行实现；两者字段、枚举、状态值保持一一对应。*

### 12.8 落地代码与验证（可运行骨架，已实测跑通）

12.3–12.6 的方案已落成**真实可运行代码**，位于 `blackflow/` 目录（backend + frontend）。以下为关键代码与实测结果。

#### 12.8.1 后端分层（config.py — 配置层）

```
# config.py：配置读环境变量，不硬编码（为什么分层见 12.5）
import os
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATABASE_URL = os.getenv("BLACKFLOW_DB_URL", f"sqlite:///{os.path.join(BASE_DIR, 'blackflow.db')}")
SECRET_KEY = os.getenv("BLACKFLOW_SECRET_KEY", "dev-only-insecure-secret")
```

#### 12.8.2 模型层（models.py — 枚举 + 外键 + CHECK，26 张表）

```
class SnapshotStatus(str, enum.Enum):   # 枚举而非裸字符串（任务书硬性要求）
    PENDING = "pending"; RECOGNIZING = "recognizing"; RECOGNIZED = "recognized"
    FAILED = "failed"; CONFIRMED = "confirmed"; USED = "used"

class Snapshot(Base):
    __tablename__ = "snapshot"
    snapshot_id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("user.user_id"), nullable=True)  # 游客不落库
    status = Column(Enum(SnapshotStatus), default=SnapshotStatus.PENDING, index=True)
    difficulty = Column(Integer)   # 保密等级 0-15
    action = Column(Integer)       # 行动力
    # …目标生命/希望/源石锭/结局进度/整体置信度等字段省略

class NodeEdge(Base):              # 地图是「图」，边是一等公民
    __tablename__ = "node_edge"
    edge_id = Column(Integer, primary_key=True, autoincrement=True)
    snapshot_id = Column(Integer, ForeignKey("snapshot.snapshot_id"), index=True)
    from_node_id = Column(Integer, ForeignKey("node.node_id"))
    to_node_id = Column(Integer, ForeignKey("node.node_id"))
    __table_args__ = (UniqueConstraint("snapshot_id", "from_node_id", "to_node_id", name="uq_edge"),)
```

#### 12.8.3 实测：建库（26 张表）

```
$ python init_db.py --seed
✅ 建库完成：sqlite:///.../blackflow.db
✅ 种子数据已填充
schema_version = 2026.10.20-v3
共 26 张表（25 张业务表 + 1 张运维表 schema_version）：
  admin_audit_log      correction           field_confidence    image_asset
  loadout_item         loadout_preset       model_version       node
  node_edge            operator             recognition_attempt recognition_job
  recruitment_ticket   region               relic               relic_variant
  route                route_step           run                 run_snapshot
  schema_version       snapshot             snapshot_relic_holding
  snapshot_share       sponsorship          user
```

*（25 张业务表 = 第四章 31 张中已落地 17 + 第十三章改表新增 8；另加运维表 `schema_version` 记录迁移版本。差集见 12.9。）*

#### 12.8.4 实测：核心链路冒烟测试（跨 4 表真实落库）

```
$ python smoke_test.py
✅ 1. GET /api/health → {'status':'ok','service':'blackflow-backend'}
✅ 2. 注册用户 → user_id=1
✅ 3. 保存局面 → snapshot_id=1, status=recognized
✅ 4. 确认局面 → status=confirmed
✅ 5. 推荐路线 → 返回 3 条，第1条 score=90.0
✅ 6. 采纳路线 → status=chosen
✅ 7. 联表数据落地 → user=1, snapshot=1, route=3, route_step=6
✅ 核心链路全部走通（注册 → 保存 → 确认 → 推荐 → 采纳）
```

#### 12.8.5 实测：真实 HTTP 联调（uvicorn + curl）

```
GET  /api/health                          → {"status":"ok","service":"blackflow-backend"}
POST /api/auth/register                   → {"user_id":2,"nickname":"联调测试","role":"pro"}
POST /api/snapshots/1/confirm             → {"status":"confirmed"}
POST /api/snapshots/1/graph               → {"nodes":5,"edges":6,"current_node_id":1}
POST /api/snapshots/1/routes:recommend    → [3条真实路径，得分由节点价值算出]
POST /api/routes/1/choose?chosen=true     → {"status":"chosen"}

# OpenAPI 实际注册 42 个 API 路径（唯一权威清单，12.10 同源）：
#   auth      /api/auth/register · /api/auth/login · /api/auth/me
#             /api/me · /api/me/runs · /api/me/snapshots
#   识别      /api/images · /api/recognition/jobs · /api/recognition/jobs/{id}
#   局面      /api/snapshots · /api/snapshots/{id}(GET/DELETE) · .../confirm
#             .../fields(PATCH) · .../graph · .../corrections
#             .../shares(GET/POST) · .../shares/{uid}(DELETE)
#             .../routes · .../routes:recommend
#   路线      /api/routes/{id}/choose · /edit · /favorite
#   对局      /api/runs · /api/runs/{id} · /api/runs/{id}/snapshots · /settle
#   沙盘      /api/sandboxes · /api/sandboxes/{id}/routes:compare
#   运维      /api/corrections · /api/corrections/{id}/review
#             /api/lexicon/{entity} · /api/lexicon/{entity}/{id}
#             /api/admin/model-versions · /api/admin/model-versions/{id}
#   券        /api/tickets(GET) · /api/tickets/{id}/use(POST)
#   赞助      /api/me/entitlements(GET)
#             /api/admin/sponsorships(GET/POST) · /api/admin/sponsorships/{uid}(DELETE)
#   基础      /api/health
```

#### 12.8.6 前端（Vue3，联调验证通过）

```
$ cd frontend && npm install && npm run build
✓ 83 modules transformed.
✓ built in 2.46s   # vue-tsc 类型检查 + vite 打包均通过

# App.vue 调用 GET /api/health 显示「后端连接正常」，
# vite.config.ts 把 /api 代理到 http://127.0.0.1:8000
```

#### 12.8.7 目录结构（最终落盘）

```
blackflow/
├── README.md               # 启动步骤 + 表设计"为什么"
├── backend/
│   ├── app.py              # 入口，启动自动建库
│   ├── config.py           # 配置层
│   ├── models.py           # 26 张表 ORM（含 schema_version）
│   ├── schemas.py          # Pydantic 校验
│   ├── init_db.py          # 建库脚本
│   ├── smoke_test.py       # 冒烟测试
│   └── routes/             # 11 个路由模块
└── frontend/
    ├── App.vue             # 联调页
    └── vite.config.ts      # /api 代理
```

*说明：① 决策引擎已是真实的 Beam Search（`engine.py`），但**价值权重为经验值**，未用真实对局校准（依赖 Q-02），因此只能称"算法真实、参数待校准"；② 鉴权已改为 PBKDF2 口令 + HMAC 签名令牌（v3.1），不再信任任何自定义身份头。*

### 12.9 表清单对照（设计 31 / 已落地 25 业务表 / 待落地 14）

为消除「第四章 31 张」与「代码 25 张」的口径歧义，按域逐项对照。

| 域 | 第四章设计 | 已落地 | 待落地 | 待落地表名 |
| --- | --- | --- | --- | --- |
| 词条域 | 12 | 3 | 9 | `theme` · `operator_stat` · `relic_tag` · `relic_tag_map` · `part` · `stage` · `event` · `enemy` · `ending` |
| 对局域 | 10 | 7 | 3 | `snapshot_operator` · `snapshot_relic` · `snapshot_part` |
| 识别域 | 7 | 5 | 2 | `image_segment` · `resolution_profile` |
| 用户与运维域 | 2 | 2 | 0 | — |
| **第四章小计** | **31** | **17** | **14** | — |
| 第十三章改表新增 | — | 8 | 0 | `relic_variant` · `snapshot_relic_holding` · `recognition_attempt` · `sponsorship` · `loadout_preset` · `loadout_item` · `recruitment_ticket` · `snapshot_share` |
| **第四章口径合计** | **31** | **17** | **14** | 17 + 14 = 31 ✅ |
| **全库物理表** | — | **26** | — | 25 业务表（17 第四章 + 8 改表新增）+ 1 运维表 `schema_version` |

**口径结论（两套，不可混算）**：① 第四章口径：设计 **31** ＝ 已落地 **17** ＋ 待落地 **14**；② 全库口径：**25 张业务表**（17 第四章 + 8 改表新增）＋ 1 张运维表 = **26** 张物理表。全文凡说「31」均指第四章设计口径，凡说「26」均指物理表。

*诚实标注：剩余 14 张依赖待决项（Q-01 数值面板、Q-02 效果契约、Q-04 奖励结构、Q-05 结局条件链、Q-11 分辨率档位）尚未定稿。强行建表只会造出空字段，故不提前落地。*

### 12.10 自审记录与回归结果（v3.1 更新）

自审 + 外部评审共 **16 + 43 个问题**（内部 16 项、DeepSeek 外部 43 项，见 13.10 响应表）。

**状态符号口径（重要）**：下表 `✅` 仅表示**「接口已实现且契约与本表一致」**，**不代表业务验收通过**。凡依赖未决项的功能，一律标 `⏳ 待校准` 并注明 Q 编号：价值权重依赖 **Q-02**，收益/掉落依赖 **Q-04**，结局链依赖 **Q-05**，分辨率/置信阈值依赖 **Q-11**，数值上限依赖 **Q-01**。

| # | 问题 | 性质 | 修复 |
| --- | --- | --- | --- |
| 1 | 各路由把 `x_user_id` 写成普通参数，FastAPI 当作**查询参数**，前端传的 `X-User-Id` 头被完全忽略 | 严重 | 统一改为 `Header` 依赖（`deps.get_user_id`） |
| 2 | 由此导致：游客可读任意局面（200）、他人可读他人局面（200）、所有局面 `user_id` 落成 NULL | 严重（越权） | 新增 `assert_snapshot_owner`，游客 403、非本人 403 |
| 3 | 路线缓存键只有 mode+weights，模型换代仍命中旧缓存，违反 B06 | 逻辑 | 缓存键补 `model_version` / `rule_version` |
| 4 | FR-U02/U06/U11/U12/U13/M01 在 12.2 有映射，代码无实现（6 条） | 缺口 | 补齐 `/api/images`、`PATCH fields`、`/api/me/*`、`/api/sandboxes*`、词条写接口 |
| 5 | 12.9 表格用了 `rowspan`，docx 转换不支持 → Word 里表格错位 | 呈现 | 改为四行分域统计，无合并单元格 |
| 6 | 12.2 写「16 个 FR」，映射表实际 17 行（U01/U01b 拆分） | 数字 | 改为 17 条映射 |
| 7 | 12.8 结尾仍写「如需生成骨架可单独发起」，与已完成事实矛盾 | 矛盾 | 改写为「已落盘可运行」 |
| 8 | 元信息 `更新日期 2026-10-15`、`状态 待复审` 停留在旧版本 | 元信息 | 更新为 2026-10-20 / 已完成自审 |
| 9 | 「十一、v2.3 评审整改」标题停在 v2.3 | 过时 | 改为「历次评审整改」 |
| 10 | TOC 缺十二/十三子条目，导航不一致 | 可用性 | 补齐，42 条锚点全部可跳 |
| 11 | 需求① 的持有表只在迁移 SQL、未进 ORM、无验证查询 | 落地不全 | 补 ORM 模型 + 验证查询 |
| 12 | 验证脚本 seed 硬编码 id、输出与文档不一致 | 可复现性 | 改用真实主键；输出加 ✅ 并重跑贴真实结果 |
| 13 | 「最佳路线」实际是固定分数 90/80/70 的 **mock**，与产品核心卖点不符 | 功能空心 | 实现 `engine.py` Beam Search：按图搜索、行动力预算、五维价值模型；无图返回 422 |
| 14 | 12.2 映射的 M03 灰度、U11b 历史对局仍标「待落地」 | 未闭环 | 建 `run` / `run_snapshot` / `model_version` 三表并实现接口 |
| 15 | 第八章保留 26 行旧接口表，与 12.10 的实现清单**两份并存且互相矛盾**（还含未实现的 `/api/auth/login` 与通配 `/api/admin/**`） | 结构重复 | 第八章改为「统一约定」单一职责，路径清单只保留 12.10 一处；补实现 `login` |
| 16 | 第八章写的 `POST /api/auth/login` 代码中不存在 | 缺口 | 补实现（教学级：按昵称登录） |

#### 接口实现状态（FR → 已实现 / 待落地）

| FR | 接口 | 状态 | 说明 |
| --- | --- | --- | --- |
| U01 / U01b | POST/GET /api/recognition/jobs | ✅ 已实现 | 幂等键按用户+接口+内容作用域 |
| U02 | POST /api/images | ✅ 已实现 | 20MB 上限、SHA-256 去重、同用户复用 |
| U03b | POST /api/snapshots/{id}/graph | ✅ 已实现 | 导入 node/node_edge，写 current_node_id；边引用不存在节点则 400 |
| — | POST /api/auth/login | ✅ 已实现 | 教学级按昵称登录（生产替换口令+JWT） |
| U03 | POST /api/snapshots | ✅ 已实现 | 游客拒绝（B13） |
| U04 | routes:recommend | ✅ 已实现 | 缓存键含模型/规则版本 |
| U05 | POST confirm | ✅ 已实现 | 缺必需字段 409；重复确认幂等 |
| U06 | PATCH fields | ✅ 已实现 | `exclude_unset` 只改传入项 |
| U07 | POST corrections | ✅ 已实现 | 需局面归属 |
| U08 / U09 / U10 | choose / edit / favorite | ✅ 已实现 | 均校验局面归属 |
| U11 | GET /api/me/snapshots | ✅ 已实现 | 分页、只返回本人、排除沙盘 |
| U12 | GET/PATCH /api/me | ✅ 已实现 | 偏好落 `weight_pref_json` |
| U13 | POST /api/sandboxes + compare | ✅ 已实现 | 仅 pro/admin；`is_sandbox=1` |
| M01 | GET/POST/PATCH /api/lexicon | ⚠️ 部分实现 | 仅 operator / relic / region 三类（3/8）；part/stage/event/enemy/ending 表未落地，见 12.9 |
| M02 | GET corrections + review | ✅ 已实现 | 驳回必填 `review_note` |
| U11c（吊销） | POST /api/auth/logout · POST /api/admin/users/{id}/revoke-tokens | ✅ 已实现 | `token_version+1` 让旧令牌立即失效，无需黑名单 |
| U02（配额） | 上传总量限制 | ✅ 已实现 | 按用户累计 `size_bytes` 限 200MB（可配），超限 413 `QUOTA_EXCEEDED` |
| —（权益） | GET /api/me/entitlements | ✅ 已实现 | 返回 `pro` 布尔 + 来源列表（role / sponsorship），前端据此控制入口 |
| —（赞助） | POST/DELETE /api/admin/sponsorships | ✅ 已实现 | 一次性赞助，永久有效；撤销置 `revoked_at` 不删记录；写审计日志 |
| U03（幂等） | POST /api/snapshots 重复提交 | ✅ 已实现 | content_hash + 唯一索引；返回 200 + `X-Idempotent-Replay` |
| U03（限流） | 登录/注册/识别任务 | ✅ 已实现 | 进程内滑动窗口；超限 429 `RATE_LIMITED` + `Retry-After`（生产换 Redis） |
| M03 | model_version 灰度 | ✅ 已实现 | 建 `model_version` 表；登记/改灰度/同 kind 唯一活跃 |
| U11b | GET /api/me/runs + /api/runs/* | ✅ 已实现 | 建 `run` / `run_snapshot`；建局→挂快照→结算幂等 |

#### 回归测试结果（真实输出）

```
$ python audit_test.py        # 鉴权与接口回归（25 项）
✅ 甲创建局面 user_id 正确落库
✅ 游客读持久局面被拒（403）
✅ 他人读局面被拒（403）
✅ 本人读局面成功（200）
✅ 游客保存局面被拒（401，B13 游客不落库）
✅ 他人确认局面被拒（403）
✅ 他人请求推荐被拒（403）
✅ PATCH 只改 hope，其余字段不变
✅ GET /api/me 正常
✅ PATCH /api/me 保存偏好
✅ GET /api/me/snapshots 分页返回本人局面
✅ 同版本重复请求命中缓存（条数不变）
✅ 换 model_version 生成新路线（缓存未误命中）
✅ 非管理员访问纠错列表被拒（403）
✅ 管理员访问纠错列表成功
✅ 非管理员写词条被拒（403）
✅ 管理员写词条成功（201）
✅ 管理员改词条成功
✅ 写词条拒绝未知字段（400）
✅ 管理写操作已落审计日志（B29）
✅ 普通玩家用沙盘被拒（403，权限矩阵 P4）
✅ pro 用沙盘成功（201）
✅ 沙盘路线对比可调用
✅ 识别任务幂等（同 key 返回同 job）
✅ 他人查识别任务被拒（403）
--------------------------------------------------------------
通过 25 项，失败 0 项
```

```
$ python engine_test.py      # 决策引擎 / 对局 / 模型版本（22 项）
✅ 图为空时拒绝规划（422 GRAPH_NOT_READY）
✅ 导入节点图成功
✅ 当前节点已记录（决策起点）
✅ 导入图后返回路线
✅ 路线得分来自真实节点价值（非固定 90/80/70）
✅ 首选理由包含真实节点名
✅ 路径每一步都走真实存在的边
✅ 路径行动力消耗 4 ≤ 预算 6
✅ 不同目标模式得分不同（权重生效）
✅ 他人导入我的图被拒（403）
✅ 建局成功（active）
✅ 快照挂入对局，order_seq=1
✅ 重复挂同一快照不产生新序号
✅ 结算成功（settled）
✅ 重复结算幂等（终态不回跳）
✅ 历史局面可查
✅ 他人查我的对局被拒（404）
✅ 管理员登记模型版本
✅ 启用新版本时旧版本自动置为非活跃
✅ 灰度比例可调整
✅ 灰度比例越界被拒（>1）
✅ 非管理员登记版本被拒（403）
--------------------------------------------------------------
通过 22 项，失败 0 项
```

*另有 `smoke_test.py`（核心链路 8 步）与 `verify_migrations.py`（6 个改表需求 + 券并发）同轮回归通过，见 12.8.3、13.7。*

## 十三、数据库改表实战（借鉴《数据库设计改表实战》方法论）

真实项目里「建表只是开始，需求一变表就得改」。本章借鉴改表任务书的方法论，对黑流树海已落地的 25 张业务表做一轮**改表实战**：6 个改表需求，每个完成「判断动哪张表 → 落地 Model + 迁移 SQL → 说清为什么」。

*任务书 6 个需求是食堂系统业务（多规格/催单/VIP/套餐/优惠券/代付），本章提取其**决策类型**平移映射到黑流树海，而非照搬业务名词。*

### 13.1 需求① 藏品支持「星级/稀有度变体」

**决策类型**：一对一拆子表 + 快照指向谁（对应「商品多规格，价格快照快照规格价还是菜品价」）。

**改动**：新增 `relic_variant` 表（relic_id + rarity + effect_text，UNIQUE(relic_id, rarity)）。

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| variant_id | int | 主键 |
| relic_id | int FK | 所属藏品 |
| rarity | int | 稀有度等级 |
| effect_text | text | 该变体具体效果数值 |

**为什么拆子表不加字段**：同藏品多稀有度、数值不同，是「一对多」关系；塞进 relic 只能加「rarity1/effect1/rarity2/effect2」这种冗余列，上限写死、查询要 UNION。拆表后「某藏品有哪些变体」一条 JOIN 搞定。

**配套持有表**：新增 `snapshot_relic_holding(snapshot_id, variant_id, quantity)`，UNIQUE(snapshot_id, variant_id)，并加 `CHECK(quantity >= 1)`。它指向 `variant_id` 而不是 `relic_id`，这就是下面那条必答的落地形态。

**与第四章的命名关系（自评审 R1-1 修正）**：第四章 4.3 原设计的 `snapshot_relic` 与本表是**同一概念**。为避免两张表并存，现明确：**`snapshot_relic_holding` 取代 `snapshot_relic`**，后者不再单独落地；4.3 的待落地清单中该项应视作已由本表实现。

**必答：快照快照的是「藏品基础」还是「变体」？**——是**变体**。因为决策引擎算战力增益，依赖的是「稀有度 3、攻击+15%」这个具体变体数值，而非藏品名。落地为持有表 `snapshot_relic_holding(snapshot_id, variant_id, quantity)` 指向变体，不指向藏品基础。

### 13.2 需求② 识别任务记录「重试历史」

**决策类型**：加明细表记录次数/时间（对应「催单要记录次数和时间，老板问催了几次查得出来吗」）。

**改动**：新增 `recognition_attempt` 表（job_id + attempt_no + status + error_code + cost_ms）。

**约束**：`UNIQUE(job_id, attempt_no)`——同一任务的第 N 次尝试只能有一行。缺了它，「重试了几次」的统计会因重复插入而虚高（自评审 R1-3）。

**为什么加表不塞字段**：一次识别任务可能重试多次，每次的失败原因、耗时都不同；塞进 recognition_job 只能留「最后一次」的结果，重试历史丢失，无法回答「这个识别任务失败了几次、分别什么原因、耗时趋势」。加明细表后 `SELECT count(*) FROM recognition_attempt WHERE job_id=?` 即得重试次数。

### 13.3 需求③ 高级玩家「会员等级 + 积分」

**决策类型**：扩展字段 vs 独立表（对应「会员字段加 user 还是独立表，普通用户字段为空怎么办」）。

**改动**：新增独立 `sponsorship` 表（user_id 唯一 + level + points + source + revoked_at + expire_time），普通用户无记录。**表名 v3.4 由 `vip` 正名为 `sponsorship`**：语义已从「会员等级」改为「一次性赞助记录」，继续叫 vip 会误导后来人。

**业务语义修订（v3.3）：这是「赞助记录」，不是「会员订阅」**——本站不卖连续订阅，**赞助一次即长期获得 pro 能力**，不续费、不自动到期。因此表结构做了三点调整：

| 字段 | 作用 | 为什么这么定 |
| --- | --- | --- |
| `level` | 赞助档位（1–3） | 只用于展示与统计，**不参与能力判定**；避免"档位低就少功能"的歧视性设计 |
| `source` | sponsorship / admin_grant | 审计要能区分「买的」和「给的」；两者能力相同，来源不同 |
| `revoked_at` | 非空＝已撤销 | 退款/违规时只置时间、**不删记录**，保留完整的权限授予链 |
| `expire_time` | 赞助制下留空 | 一次性赞助没有到期概念；字段保留是为将来若改订阅制可平滑启用 |

**权限如何生效**：不改 `user.role`，而是在鉴权层判定 `has_pro_access()` = `role ∈ {pro, admin}` **或** 存在未撤销的赞助记录。这样做的好处：① 撤销赞助不需要改角色，不会误删后台授予的权限；② 权限来源在 `sources` 里可列出来（`role:pro` / `sponsorship:level1`），前端可解释"你为什么能用"。

**为什么独立表不塞 user**：① 普通用户没有这些字段，塞进 user 会导致大面积 NULL；② 查「所有赞助者」变成 `WHERE 会员字段 IS NOT NULL`，语义绕；③ 积分、撤销时间这些是赞助专属状态，跟 user 主表生命周期不同。独立表后「查所有赞助者」= 直接查 sponsorship 表，干净。

**与 `user.role` 的关系（自评审 R2-6 + v3.3 裁决）**：`role` 是**角色与后台权限**，赞助是**一次性付费获得的 pro 能力**。v3.3 明确了规则——**赞助生效即授予 pro 能力，但不改写 role**。这解决了 R2-6 指出的「付费了却不能用」问题，同时保留两条权限来源可审计。管理员可以没有赞助记录；赞助用户的 `role` 仍是 `player`，只是额外拥有 pro 能力。

### 13.4 需求④ 藏品组合 / 编队预设

**决策类型**：组合实体，复用明细表模式（对应「套餐也是商品，但结构和单品不同，像 order_item 翻版」）。

**改动**：新增 `loadout_preset`（主表）+ `loadout_item`（明细），明细含 entity_type（operator/relic_variant）+ entity_id + quantity。

**为什么主表+明细**：预设内容可改、成员不定长，是「一对多」组合关系；与 `route → route_step` 同构。明细用 `entity_type + entity_id` 的多态引用，是因为预设成员可以是干员也可以是藏品变体，两类不同表、无法用单一外键。

**多态引用的完整性怎么办（自评审 R2-1，含一次自我反驳）**：第一轮评审我主张「给 `loadout_item` 补外键」——**这个主张是错的**：多态外键在关系库里无法表达（一个列要指向两张不同表）。第二轮给出两条真正可行的路：**(a)** 拆成 `loadout_operator` / `loadout_relic_variant` 两张明细、各自真外键；**(b)** 保留多态，写入前在应用层强校验。最终选 **(b)**，因为成员类型还会扩展（`part` 已在枚举中），逐类拆表会持续膨胀；代价是「必须经校验函数写入」。落地为 `validators.ensure_entity_exists()`：类型非法 → 400，目标不存在 → 404，未落地类型 → 明确拒绝而非放过。同时用 `entity_type` 枚举 + `UNIQUE(preset_id, entity_type, entity_id)` + `CHECK(quantity>=1)` 收窄取值。

### 13.5 需求⑤ 招募券「库存 vs 凭证」二选一

**决策类型**：库存模型 vs 凭证模型（对应「券是库存还是凭证，两种建表完全不同」）。

**改动**：选**凭证模型**，新增 `recruitment_ticket`（user_id + campaign_id + status 枚举 + used_snapshot_id + expire_time）。

**三个约束（自评审修正）**：① `status` 用枚举 `TicketStatus`，不写裸字符串（R1-4）；② 联动约束「已用必须有 `used_snapshot_id`，未用必须没有」（R1-5）；③ `campaign_id` + **partial unique index** 实现「同一活动每人限领 1 张」——凭证模型不解决**并发领券**导致的重复发放，这需要唯一索引兜底（R2-5）。

**并发安全（凭证模型也躲不掉）**：即便选了凭证，"同一张券被重复提交/双击/重放"仍可能两次都核销成功。所以「用券」必须写条件更新，不能先查后改：

```
-- ✅ 正确：影响行数=0 即表示这张券已被占用（并发下只有一个人成功）
UPDATE recruitment_ticket
   SET status='used', used_snapshot_id=:snapshot_id
 WHERE ticket_id=:ticket_id AND status='unused';

-- ❌ 错误：先 SELECT 读到 unused，再 UPDATE。两个并发请求都会读到 unused，双双成功（超发）
```

实测：两线程并发抢同一张券，`rowcount` 恰好为 `[0, 1]`（`tests/test_constraints.py::test_conditional_update_under_real_concurrency`）。另有 **P-36/P-37 两项闭环**：过期券由 `GET /api/tickets` 惰性置 `expired` 并不计入「未用」；核销前校验 `snapshot` 归属，不能用自己的券核销别人的局面。

**为什么选凭证不选库存**：招募券是「发给个人、用完作废」的个人资产，不是「全局发 100 张先到先得」的库存。选凭证后每张券归属明确，查「某用户持有几张未用券」= 一条 WHERE 搞定；若选库存模型，则要「全局 count 减一」+ 并发条件更新（`UPDATE ... SET count=count-1 WHERE count>0`），模型重、且无法回答「这券是谁的」。二选一必须说清，两者建出来的表完全不同——这是任务书抽查重点。

### 13.6 需求⑥ 沙盘局面「分享 / 协作」

**决策类型**：付款人≠下单人的翻版（对应「代付：订单付款人和下单人不同怎么处理，谁能看到、退给谁」）。

**改动**：新增中间表 `snapshot_share`（snapshot_id + from_user_id + to_user_id + permission(view/edit)，UNIQUE(snapshot_id, to_user_id)）。

**约束**：`permission` 用枚举 `SharePermission`（view/edit），`CHECK(from_user_id <> to_user_id)` 拦截「分享给自己」，`UNIQUE(snapshot_id, to_user_id)` 防重复授权。

**已接入读写路径（P-38）**：`POST /api/snapshots/{id}/shares` 授权、`GET .../shares` 查看、`DELETE .../shares/{uid}` 撤销；`assert_snapshot_access` 按 `permission` 判定：`view` 可读不可写（写操作 403 `READ_ONLY_SHARE`），`edit` 可写。

**为什么中间表**：局面「创建者 → 多个被分享者」是**多对多**关系，必须拆中间表。它同时解决三个归属问题：① 谁能看到（按 to_user_id + permission 校验）；② 数据归属（创建者仍是 owner，分享只是授权，不转移归属）；③ 权限分级（view 只读 / edit 可改，对应「退给谁」= 始终退给 owner，因为资产归属没变）。

### 13.7 落地验证（真实执行结果）

以上 6 个改动已落成 `models.py` 新增模型 + `migrations.py`（**从 ORM 派生建表，并对存量表做列级 ADD COLUMN**，不再手写第二份 DDL）+ `pytest tests/test_constraints.py`，实测通过：

```
$ python verify_migrations.py
==============================================================
黑流领航 · 改表实战验证（6 个需求各一条验证查询）
==============================================================
✅ 需求① 局面1持有变体(稀有度,效果,数量)：[(3, '攻击+15%', 1), (1, '攻击+5%', 2)]
✅ 需求② 任务1的重试尝试次数：2
✅ 需求③ VIP 用户(昵称,等级,积分)：[('博士', 5, 1200)]
✅ 需求④ 预设1成员(类型,id,数量)：[('operator', 1, 1), ('relic_variant', 2, 1)]
✅ 需求⑤ 用户1未用招募券：2
✅ 需求⑥ 局面1分享(被分享人,权限)：[(2, 'view')]
--------------------------------------------------------------
需求⑤ 并发验证：同一张券连续核销两次（条件更新）
✅ 第1次核销 → 影响行数 1（1=成功占用）
✅ 第2次核销 → 影响行数 0（0=已被占用，拒绝重复核销）
✅ 剩余未用券：1（条件更新下不会超发）
==============================================================
✅ 6 个改表需求的验证查询全部执行
```

*以上为脚本真实输出（含需求⑤的并发条件更新验证），非人工整理。*

### 13.8 改表设计决策清单（对照任务书）

| 需求 | 决策 | 关键自问（任务书设计决策清单） |
| --- | --- | --- |
| ① 藏品变体 | 拆子表 + 快照指向变体 | 是不是一对多？→ 是，拆表；快照快照规格值还是基础值？ |
| ② 重试历史 | 加明细表 | 要不要记录次数/时间？→ 要，明细表 |
| ③ VIP | 独立表 | 加字段还是拆表？→ 拆，避免 NULL 污染 |
| ④ 组合预设 | 主表+明细 | 是不是多对多/一对多组合？→ 是，明细表 |
| ⑤ 招募券 | 凭证模型 | 库存还是凭证？→ 凭证，个人资产归属明确 |
| ⑥ 分享协作 | 中间表 | 是不是多对多？→ 是，拆中间表；归属/权限/退款 |

*方法论迁移说明：任务书 6 个需求本质是「拆子表 / 明细表 / 独立扩展表 / 主明细组合 / 库存vs凭证 / 多对多中间表」六种改表决策范式，本章一一映射到黑流树海对应痛点并落地，同时保留「每个改动必须回答为什么」的硬性要求。*

### 13.9 两轮自评审记录（含分歧与裁决）

按任务书「先自己判断 → 评审员挑错 → 记录分歧」的要求，对 13.1–13.8 做了两轮自评审。第一轮 8 个问题、第二轮 7 个问题，其中**一条是第一轮结论被自己推翻**。

#### 第一轮：规范与一致性

| # | 问题 | 性质 | 处理 |
| --- | --- | --- | --- |
| R1-1 | 第四章 `snapshot_relic` 与第十三章 `snapshot_relic_holding` 是同一概念的两个名字 | 命名分裂 | 明确后者取代前者，已在 13.1 与 4.3 标注 |
| R1-2 | `migrations.py` 与 `models.py` 各自定义同样 7 张表，两份 DDL 必然漂移 | 维护陷阱 | 迁移改为从 ORM metadata 派生；纯 SQL 用 `dump_ddl()` 导出 |
| R1-3 | `recognition_attempt` 缺 `UNIQUE(job_id, attempt_no)`，重试次数会重复计数 | 数据失真 | 补唯一约束，并加验证（重复插入被拒） |
| R1-4 | `recruitment_ticket.status` 用裸字符串，违反全文「状态用枚举」规范 | 自相矛盾 | 改用 `TicketStatus` 枚举 |
| R1-5 | permission / entity_type / quantity / rarity / level 无取值约束 | 约束缺失 | 补枚举 + CHECK（负数、非法稀有度实测被拒） |
| R1-6 | `loadout_item` 多态引用无外键、无补偿 | 完整性缺口 | 第一轮结论见下方「分歧 1」 |
| R1-7 | 新增 8 张表只在第十三章，第四章查不到 | 文档缺口 | 4.3 加指路块 |
| R1-8 | 验证脚本用字符串传枚举状态，依赖隐式容错 | 可复现性 | 全部改用枚举成员 |

#### 第二轮：往数据库底层看

| # | 问题 | 严重度 | 处理 |
| --- | --- | --- | --- |
| R2-1 | **第一轮的「补外键」主张是错的**——多态列无法指向两张表 | 高 | 改为「枚举收口 + 应用层 `ensure_entity_exists` + 唯一约束」，并把拆表方案留作备选（见分歧 1） |
| R2-2 | **SQLite 默认不启用外键**（`PRAGMA foreign_keys` 默认 OFF），25 张表的 ForeignKey 全是摆设，可插入孤儿数据 | **最高** | 连接事件里强制 `PRAGMA foreign_keys=ON`；实测孤儿节点已被拒绝 |
| R2-3 | `schema_version` 用独立 MetaData 建，成了模型外的例外表 | 中 | 纳入 ORM（运维表，不计入业务表计数） |
| R2-4 | `init_db.py` 直接 create_all，绕过迁移记录，库里不知道到哪一版 | 中 | init_db 改走 `run_migrations`，统一入口并写版本记录 |
| R2-5 | 凭证模型只解决「用券超发」，没解决「并发领券重复发放」 | 高 | 加 `campaign_id` + partial unique index（同活动每人 1 张），实测第二张被拒 |
| R2-6 | `vip` 与 `user.role` 语义未定：付费会员是否等于 pro 权限？ | 高（业务） | 明确二者独立，并指出若产品要打通必须显式规则 |
| R2-7 | 缺「分歧记录」，不满足任务书「记录关键分歧」要求 | 流程 | 本节 |

#### 分歧与裁决（真实的两处）

| 分歧 | 主张 A | 主张 B | 裁决与理由 |
| --- | --- | --- | --- |
| 分歧 1：多态引用怎么保完整性 | **第一轮我主张**：给 `loadout_item` 加外键指向实体 | **第二轮我反驳自己**：一个列无法同时指向 operator 和 relic_variant，外键方案在关系模型里不成立 | **采纳 B**。最终选「应用层校验 + 枚举 + 唯一约束」；拆表方案（loadout_operator / loadout_relic_variant）保留为备选，但成员类型还会扩展到 part，逐类拆表会持续膨胀，暂不采用。 |
| 分歧 2：外键要不要在 SQLite 里强制 | 第一轮未意识到该问题（默认以为 ForeignKey 声明即生效） | 第二轮实测：插入 snapshot_id=99999 的节点**成功**，说明约束没生效 | **采纳 B 并立即修**。加 `PRAGMA foreign_keys=ON`；重跑后孤儿插入被 IntegrityError 拒绝。这条比第一轮任何一条都严重——之前所有「外键已声明」的说法都不成立。 |

#### 两轮后的实测结果

```
$ python verify_migrations.py
✅ 需求①~⑥ 六条验证查询全部返回正确结果
--------------------------------------------------------------
约束生效性验证
✅ 重复的 (job_id, attempt_no) 被唯一约束拒绝
✅ quantity=0 被 CHECK 拒绝
✅ rarity=9 被 CHECK 拒绝
✅ 已用券缺 used_snapshot_id 被拒绝
✅ 外键已生效：孤儿节点（snapshot_id=99999）被拒绝
✅ 同一活动重复领券被唯一索引拒绝
✅ 不存在的干员被应用层拦下（404 ENTITY_NOT_FOUND）
✅ 非法成员类型被拦下（400 BAD_ENTITY_TYPE）
--------------------------------------------------------------
需求⑤ 并发验证
✅ 同一张券第1次核销 → 影响 1 行
✅ 同一张券第2次核销 → 影响 0 行
✅ 换一张券核销 → 影响 1 行（不同券不该互相阻塞）
```

*仍然存在的边界：① 应用层校验只能覆盖「经 `validators` 写入」的路径，绕过 ORM 直连数据库仍可写入脏引用，需要定期一致性扫描兜底；② 「同一活动每人 1 张」是 partial unique index，若改成「每人 N 张」需引入 `granted_count` 并回到条件更新；③ 真实项目应把迁移交给 Alembic，当前 `run_migrations` 只做「补表 + 版本记录」。*

### 13.10 外部评审响应（DeepSeek · 43 项）

外部评审按 6 维度提出 43 个问题（P-01~P-44、C-01~C-13）。下表只列**高危与已修项**，逐条给出处置与证据路径；未修项明确写「不修的理由」或「依赖什么」。

| 编号 | 问题 | 处置 | 证据 / 说明 |
| --- | --- | --- | --- |
| C-01 | X-User-Id 可伪造、注册可自选 admin、无密码登录 | **已修** | 改 PBKDF2 口令 + HMAC 签名令牌；注册强制 player；管理员只能 `init_db.py --admin` 创建。`security.py` / `deps.py` / `tests/test_security.py`（12 项） |
| C-02 | 游客图片/任务落库、`user_id=None` 可读、上传路径穿越 | **已修** | 上传与建任务要求登录；文件名只用 UUID+嗅探扩展名；magic bytes 白名单；任务查询严格归属。`routes/recognition.py` |
| C-04 | 枚举存成员名大写、按小写过滤查不到 | **已修** | `enum_col()` 用 `values_callable` 存 `.value`（小写）；CHECK 改 `'used'`；纠错过滤改用枚举成员 |
| C-05 | 确认闸门只查两字段 | **已修** | 四道闸门：状态、四个必需字段、`global_conf ≥ 0.8`、行动力非负。`routes/snapshots.py` |
| C-06 | 未确认可推荐、action=0 误报、起点静默兜底、custom 权重无效 | **已修** | 推荐前校验 confirmed；action=0 → `409 ACTION_EXHAUSTED`（B02 文案）；起点缺失 → `422 NODE_NOT_SET`；权重仅 pro、归一化后参与计算 |
| C-07 | 导图 500、改线无步骤、挂快照错序 | **已修** | 导图遇已有路线返回 `409 GRAPH_LOCKED`，`force=true` 才清理；改线复制 steps；挂快照的唯一序号见「未修项」 |
| C-08 | 验证脚本无断言、假阳性、非并发、不可重跑 | **已修** | 删除 `audit_test/engine_test/verify_migrations`，改为 `pytest tests/`（40 项）：临时库、真断言、断言约束名、两线程真并发 |
| C-09 | 「迁移」只是 create_all，存量库不加列 | **已修（限普通列）** | `migrations._add_missing_columns()` 做列级 diff 并 ALTER；带外键/CHECK 的列仍要求 Alembic 重建，已显式抛错 |
| C-10 | seed 与 smoke 冲突、测试硬编码 ID、共用库 | **已修** | `conftest.py` 每例重建 schema；测试不依赖固定 ID；seed 昵称改「示例玩家」并带口令；smoke 用随机昵称 |
| C-12 | SQLite 无 WAL / busy_timeout | **已修** | `database.py` 连接事件同时设 `journal_mode=WAL` 与 `busy_timeout=5000` |
| P-04 | 「并发验证」实为顺序执行 | **已修** | 改为两线程 + 各自连接 + Barrier，断言 `sorted(rowcount)==[0,1]`；13.5 措辞改为「条件更新 + 两连接并发」 |
| P-05 | 31/25/14 混算 | **已修** | 12.9 拆两套口径：31 = 17 + 14；26 = 25 业务 + 1 运维 |
| P-19 | 路线步骤无出口 | **已修** | `RouteOut.steps` 暴露 seq / 消耗 / 收益区间 / 失败概率 |
| P-23 | mock 与真实引擎自相矛盾 | **已修** | 删除 12.8.7 的 mock 注，改为「算法真实、参数待 Q-02 校准」 |
| P-24/P-25 | 接口映射与路由文件计数不一致 | **已修** | 统一为 19 条映射；路由文件 11 个（含 health/tickets） |
| P-26 | 「迁移 SQL」与「ORM 派生」矛盾 | **已修** | 13.7 改为「从 ORM 派生建表 + 列级 ADD COLUMN」 |
| P-30 | 按 README 顺序执行必失败 | **已修** | seed 用户改「示例玩家」+ 口令；smoke 用随机昵称，可重复执行 |
| P-36/P-37 | 券过期无闭环、核销不校验归属 | **已修** | `routes/tickets.py`：惰性置 expired、统计过滤、核销校验 snapshot 归属 + 条件更新 |
| P-38 | 分享表未接入读写路径 | **已修** | 新增分享/列表/撤销接口；`assert_snapshot_access` 支持 view/edit（view 写操作 403） |
| P-39 | 无软删除 | **部分修** | 快照加 `deleted_at` + DELETE 接口 + 列表过滤；原图/纠错样本的保留策略仍待 Q-12 |
| E1 / E2 | 密钥有硬编码默认值；CORS 通配 + credentials | **已修（v3.4）** | 密钥：生产必须注入 ≥32 字符，dev 生成随机文件（0600）；CORS：白名单，禁止 `*`，生产必须显式配置。`test_naming_config.py` 12 项 |
| E3 | 无登出/令牌吊销，泄漏后 12h 内无法作废 | **已修（v3.5）** | `user.token_version` + 令牌 `ver`；登出/管理员强制下线 +1，旧令牌立即 401 |
| E4 | 上传无总量配额、无过期清理 | **已修** | `ImageAsset.size_bytes` + 每用户配额；`purge_uploads.py` 按保留期清理（默认 dry-run） |
| E5 | `field_confidence` 无法定位到对象/字段 | **已修** | 补 `subject_type/subject_id/field_path/value_json` + 唯一键；`correction` 补 `reviewer_id` |
| E6 | 词条写入弱校验；`utcnow` 弃用 | **已修** | 词条校验列名/必填/类型（400 明确错误码）；统一 `timeutil.utcnow()` |
| 命名规范（v3.4） | 裸 `id` 主键、`seq`、`entity/entity_id`、`path`、`is_temp`、表名 `vip` | **已修** | 统一为 `run_snapshot_id` / `step_index` / `target_table+target_id` / `storage_path` / `is_temp_only`；`vip`→`sponsorship`；迁移含 RENAME，测试防止回退 |
| 升级兼容（v3.3.1） | 字段改名导致旧指纹失效，升级后重存会产生重复局面 | **已修** | `migrations._backfill_content_hash()`：重算旧行指纹、重复行置 NULL、在唯一索引之前执行；`tests/test_backfill.py` 5 项（含"升级后重存仍幂等"） |
| 命名债（附表 C） | `snapshot.action` 与 PRD `action_point` 不一致 | **已修（v3.3）** | 全层改名 + 迁移 `RENAME COLUMN`；`INPUT_SCHEMA_VERSION` 升 `snap-v2`；`test_sponsorship.py` 断言列名已改 |
| R2-6 | `vip` 与 `role` 语义未定，付费不能用 | **已定（v3.3）** | 赞助制：一次付费永久获得 pro 能力，不改写 role；`has_pro_access()` 双来源判定；撤销即时失效 |
| P-07 | docx 目录需 F9 | **已修** | 改为静态章节目录，打开即可读 |
| P-01/P-32 | ✅ 被当成业务验收 | **已修** | 12.10 增加状态口径说明；M01 降为「部分实现 3/8」；文档状态降为「待外部复审」 |

#### 明确不修 / 依赖未决的项（不装作已解决）

| 编号 | 问题 | 为什么不修 / 依赖什么 |
| --- | --- | --- |
| C-03 / P-33 | ORM 与第四章字段大面积漂移、命名两套 | 一次性把 31 张表重写会引入更大风险。本轮做法：**指定 models.py 为唯一真相源**（4.1 已声明），差异逐条登记在附录 C，按「影响验收的优先修」推进；`theme`（P-29）、`content_hash`（P-10）、`order_seq` 作用域（P-11）仍在清单内未实现 |
| C-11 / P-06/P-16 | 前端只有健康检查页 | 本轮只做后端与数据契约；S1–S11 页面未开工，已在文档状态里写明「业务验收未通过」，不再声称页面已交付 |
| P-21 | 识别链路是占位（无 OCR/置信度） | OCR 属模型工程，需要训练数据与推理服务；`field_confidence` 表已就绪，接口路径已定，算法未接入 |
| P-18 | 14 张待落地表阻塞链路 | 依赖 Q-01/02/04/05/11 定稿；提前建表只会产生空字段（12.9 已说明） |
| P-40 | 重复保存无幂等（content_hash） | 规范化规则（字段顺序/null/浮点/数组序）未定，属于 P-10 同一问题；先用「创建即确认 + 唯一归属」兜底，幂等键待定稿 |
| P-41 | partial unique index 仅 SQLite | 已在 `tickets.use` 加应用层条件更新兜底；切 PostgreSQL 时需改为 `WHERE campaign_id IS NOT NULL` 的部分索引，列入迁移清单 |
| P-42 | B02/B05 部分语义 | action=0 与置信度闸门已实现；「追猎战胜率评估」需要战力模型（Q-01），未实现 |
| P-43 | 挂快照 order_seq 并发错序 | `run_snapshot` 尚未加 `UNIQUE(run_id, order_seq)`；加约束需先定作用域（P-11），本轮未做 |
| C-13 | nickname 唯一、gray_ratio 0–1 vs 0–100、utcnow 弃用、lexicon 弱校验、无限流 | **部分修**：昵称已加唯一约束；gray_ratio 统一 0–1；**限流已实现**（登录 10/分/IP+昵称、注册 5/分、识别 30/分）；utcnow 与 lexicon Pydantic 化仍在技术债 |
| P-40 | 重复保存无幂等 | **已修**：`idempotency.py` 定义 v1 规范化规则，`snapshot.content_hash` + 唯一索引 `(user_id, content_hash)`；重复提交返回原记录并带 `X-Idempotent-Replay: true` |
| P-43 | 挂快照 order_seq 并发错序 | **已修**：`UNIQUE(run_id, order_seq)` + `max(seq)+1` + 冲突重试 5 次；两快照连续挂载实测得到 1、2 |


---

## 十四、v7.x 能力详述

> 本章只写**已经跑起来的**东西，参数与阈值都来自实测，不是设想。

### 14.1 节点概率推测（v7.1）

**要解决的问题**：游戏有视野机制，未探索的节点只显示「未知的凶戾 / 未知的诡秘」。玩家真正想知道的是「这一格更可能是什么」。

**输入**（全部来自 `nodetable-data.js`，不编数）：

| 数据 | 用途 |
| --- | --- |
| `count.rows[类型][层]` 数量区间（样本 27771） | 取中点作为该类型的先验权重 |
| `distance.rows[类型][层]` 距起点步数范围 | 该步数下不应出现的类型，权重归零 |
| 官方机制「弥散虚雾」词条 | 作战节点显示为「未知的凶戾」，非作战显示为「未知的诡秘」→ 二分候选池 |

**算法**：`P(类型) ∝ 数量中点 × [步数在允许范围内]`，归一化后按概率降序展示前 4 类，其余合并。

**边界（必须在界面上写清）**：

1. 先验概率，不是预言；只回答「这个位置通常出什么」。
2. 未设起点时没有距离约束，仅按层内数量估算。
3. **VI 层无独立样本，借用 V 层**；**树洞无统计，不给推测**。
4. 自定义图不符合统计规律时，距离条件会放宽，浮层标注「已放宽」。

**交互**：悬停空格 / 未知节点触发；已知节点不显示概率（给 100% 是噪音）；未知节点同时隐藏五维——占位符的五维不是揭开后那个节点的。

### 14.2 截图识别（v7.2 重写）

**旧实现的问题**：把整张截图按 `cols×rows` 均分、逐格算亮度分位。游戏里地图只占画面中间一块，均分格子与真实节点位置对不上，右上角 HUD 图标会被当成节点。

**新实现四步**（`planner.js` 的 `scanShot` / `pickNodes`）：

| 步骤 | 做法 | 关键参数 |
| --- | --- | --- |
| ① 找圆环 | 亮度阈值 → 膨胀 → 8 邻接连通域 | 阈值 82/255（实测：圆环最亮，星云/连线够不到）；膨胀 2px 接断环 |
| ② 求格距 | 同一行/列两点的位移按 1px 分箱，节点会堆出尖峰 | 实测 72px；HUD 位置随机，摊成噪声 |
| ③ 求原点 | 坐标对格距取模做相位直方图，取峰值 | 不能用最左点当原点（那多半是 HUD） |
| ④ 对齐 | 枚举 `-cols..cols` 偏移，按命中/重叠/出界打分 | 命中可通行格 +1、不可通行 −0.6、重复 −1.5、出界 −0.25 |

**分类判据（v7.2 修订：改用通道差，不再用色相平均）**

色相平均值对整体压暗、缩放很敏感——实测把截图压暗 15% 后，凶戾会被算成诡秘。
改为取节点内盘（半径 0.5×尺寸、亮度 > 0.12 的像素）的 RGB 均值，再用**除以 RGB 和的相对通道差**：

| 类型 | 判据（相对值，与亮度无关） |
| --- | --- |
| 未知的诡秘 | 青：`(G+B)/2 − R` 为正且大于品红 |
| 未知的凶戾 | 品红：`(R+B)/2 − G` 为正且大于青 |
| 险路尽头 | 绿：`G > R+0.04` 且 `B < 0.75·G` |
| 作战 | 三条通道接近（两差均 < 0.05）且外环饱和 ≥ 0.1 |
| 起点 | **不认图标**，直接用构造的 `refStart` 落位 |

实测参考值：青 0.23 / 品红 0.24 / 作战 0.018（`max(青,品红) < 0.05` 判中性）。
无彩色光晕的纯白图标（如 UI 箭头）会因饱和不足被排除——它在裁图后的截图里会正好落在格点上，不排会多认一个。

**鲁棒性实测**（同一张 1281×759 截图做五种变换，期望均为 10 个节点 / 凶戾 2 / 诡秘 5 / 特殊 3）：

| 变体 | 结果 |
| --- | --- |
| 原图 | ✅ 10（2/5/3） |
| 缩小 70% | ✅ 10（2/5/3） |
| 放大 140% | ✅ 10（2/5/3） |
| 压暗 15% | ✅ 10（2/5/3） |
| JPEG 重压缩 q45 | ✅ 10（2/5/3） |
| 裁到只剩地图（去 HUD） | ⚠️ 11（多一个，左侧星云碎块落在空槽上） |

**已知薄弱点**：

1. 绿色出口与青色诡秘的通道差接近，仍是主要误判来源。
2. 仅在一张截图上校准；不同层（I–VI）、不同 UI 缩放的真实样本尚未覆盖。
3. 裁掉 HUD 后星云占比变大，左侧可能多认一个；多出的点会在预览里显示，应用后可直接清掉。
4. 无置信度分值与拒识机制。

### 14.3 Windows 桌面版（Electron 45）

**形态**：便携单文件 + NSIS 安装包；`web/` 原样进包，页面代码零改动。

**四个关键决定**（都有代价，写明）：

| 决定 | 原因 | 代价 |
| --- | --- | --- |
| 用自定义协议 `app://` 加载，不用 `file://` | `file://` 下 localStorage 的 origin 是 null，登录态与草稿每次启动都丢 | 需自行处理路径穿越（已挡 `../`） |
| 关闭 asar，`web/` 走 extraResources | `net.fetch` 读不了 asar 内的文件 | 安装后目录可见，体积略大 |
| 单实例锁 | 二次双击把已有窗口叫到前面，而不是再开一个 | 与调试实例互斥，测试时需先关旧进程 |
| `BLACKSTREAM_HEADLESS=1` 透明窗口 | 自动化截图不能弹窗抢焦点 | 窗口必须 show（隐藏窗口没有绘制表面，CDP 截不到图） |

**限制**：未签名（SmartScreen 拦一次）；仅 x64；无自动更新；解压后约 360MB。

### 14.4 鼠标优先交互（v7.0）

目标是「除了搜索框，全部能用鼠标完成」：

| 操作 | 行为 |
| --- | --- |
| 悬停节点/空格 | 即时浮层（五维 / 概率 / 坐标），替代需停留 1 秒的系统 title |
| 右键节点 | 设为起点、标记已探索、换成当前画笔、删除 |
| 右键空格 | 放置当前节点、设为起点、清空 |
| 右键输入框 | 撤销 / 剪切 / 复制 / 粘贴 / 全选（Electron 默认没有这套菜单） |
| 滚轮 | 页面滚动；地图随窗口高度自动缩放 |

**配套修复**：侧栏列宽与 `.side` 写死宽度对齐（否则两栏交界处点不中）；侧栏滚动条改为可见轨道；切页时用 `<head>` 内联脚本提前写 `html[data-role]`，避免普通玩家每次切页看见「管理」段再被抽走。

### 14.5 多端矩阵（能力与前置条件）

| 端 | 形态 | 本机可行性 | 前置条件 |
| --- | --- | --- | --- |
| 浏览器 / PWA | 静态站 + manifest + service worker | ✅ 可做 | 需 http(s) 部署，`file://` 装不上 |
| Windows | Electron 便携 / 安装包 | ✅ 已交付 | 无 |
| macOS | 同源 Electron 交叉打包 `.app` | ✅ 可出包 | 无签名，首次需右键打开；公证需 Apple 账号 |
| Android | Capacitor 7 壳 + 原生工程 | ✅ 工程已生成 | 出 APK 需 JDK 21 + Android SDK 34；或 GitHub Actions 云端出包 |
| iOS | Capacitor 壳 + IPA | ❌ 不可能 | 必须 macOS + Xcode；或云端 runner 出未签名包再自签 |

### 14.6 真后端与鉴权（v7.3）

这是 v7.3 的主要变化：**鉴权从「演示」变成「真的」**。

| 项 | 实现 |
| --- | --- |
| 技术栈 | FastAPI 0.162 + SQLAlchemy 2.1 + SQLite（可换 MySQL 8） |
| 口令 | PBKDF2-HMAC-SHA256，10 万次迭代，每用户独立随机盐 |
| 令牌 | HMAC-SHA256 签名，载荷含 `uid / ver / exp`，默认 7 天；`ver` 对应 `user.token_version`，改密或吊销后旧令牌立即失效 |
| 注册 | 接口**不接受** `role`，一律 `player`；管理员只能由 `init_db.py --admin` 创建 |
| 越权防护 | 登录失败不区分「用户不存在 / 口令错误」；同 IP 与同昵称双维度限流 |
| 赞助 | `POST /api/auth/upgrade` 服务端校验兑换码并改 `role`，前端不再自己改 |

**双模式**（关键设计）：前端启动探 `/api/health`——
通了走接口，不通回落本地演示。原因是两件互相冲突的需求：

1. 作业交付要「解压双击就能跑」，不能要求老师先起服务；
2. 真鉴权必须由服务端判定角色。

所以同一个 `auth.js` 承载两种运行形态，用 `<html data-auth="api|demo">` 标明当前是哪一种。
**注意**：确认是 api 模式后，没有令牌的本地会话会被判定为伪造并清除，
所以「改 localStorage 当管理员」在接后端时不再成立。

### 14.7 触屏、键盘与导出（v7.3）

| 能力 | 实现 | 边界 |
| --- | --- | --- |
| 双指缩放 | 改 SVG `viewBox`，不动 DOM，1×–4× | 重绘后由 `applyTouchView()` 复原，否则一放节点就弹回 |
| 单指平移 | 放大后按屏幕位移换算 viewBox 单位 | 1× 时不接管手势，避免和页面滚动打架 |
| 长按菜单 | 500ms 且位移 < 10px，命中 `.node-c` / `.cell` | 触发后吞掉紧随的 click，防止误放节点 |
| 键盘操作 | 网格单 tab 停靠，方向键移动，Enter 放置，S 设起点，Delete 清除 | 每格带 aria-label（第几行第几列 + 节点名） |
| 导出图片 | 克隆 SVG → 计算样式写回属性 → 图标内联 dataURL → canvas 2× → PNG | `file://` 画布污染时降级导出 SVG |

### 14.8 部署形态（v7.3）

| 路线 | 适用 | 要点 |
| --- | --- | --- |
| A. Windows 本机 | 自己用、同 Wi-Fi 手机连 | `start-backend.bat` 绑 `0.0.0.0`；防火墙放行专用网络 |
| B. Linux 虚拟机 | 长期挂着 | `deploy/install.sh`（venv + systemd + 自动重启）；可切 MySQL 8 |
| C. 公网 + HTTPS | 外网访问 | 域名 + Nginx 反代 + certbot；或隧道方案 |

**HTTPS 究竟卡在哪**（这是 v7.2 遗留疑问的答复）：

1. **明文**：HTTP 下账号口令与令牌在网络上是可见的，同一 Wi-Fi 抓包即得；
2. **安全上下文**：摄像头、剪贴板、Service Worker 等 API 在非 HTTPS 下被禁用；
3. **混合内容**：HTTPS 页面调 HTTP 接口会被浏览器直接拦截；
4. **移动端策略**：Android 9+ 默认禁止明文 HTTP，`http://` 请求报 `CLEARTEXT_NOT_PERMITTED`。

因此 Android 工程里显式配置了 `network_security_config.xml`：
只对 `10.0.2.2`、`127.0.0.1` 与自家网段放行明文，公网仍强制 HTTPS。
自签证书能解决浏览器，但 Android 7+ 之后用户安装的 CA 默认不被 App 信任，
要 App 信任得在 `network_security_config` 里声明，或改用隧道（Cloudflare Tunnel / frp）。

---

## 十五、与设计稿的偏差与欠账

### 15.1 功能欠账（按优先级）

v7.3 已关闭四项：**演示级鉴权**、**无数据库/接口**、**触屏缺失**、**无导出**。
剩下的按影响排序：

| 级 | 欠账 | 影响 | 前置条件 |
| --- | --- | --- | --- |
| **P0** | 业务数据仍在前端 JS | 换设备不同步；改数据要重新生成 `*-data.js` | 需要把 4 份静态数据迁进库并提供读接口 |
| **P0** | 规划结果只存 localStorage | 清缓存即丢；多端无法共享 | 新表 `user_plan` + 迁移 + 前端双写 |
| **P0** | 截图识别仅单样本校准 | 换分辨率/换层可能失准 | 更多真实截图样本 |
| **P1** | Android 未出 APK | 只有工程，没有可安装包 | JDK 21 + Android SDK 34，或 CI |
| **P1** | 无 HTTPS | 只敢在内网用 | 域名或隧道 + 证书 |
| **P1** | 追忆不是独立构造 | 只调权重，地图仍复用主层 | 追忆拓扑数据整理 |
| **P1** | 藏品覆盖率 191/301 有售价 | 藏品池价值评估不完整 | 源头数据缺失，无法补 |
| **P2** | 单机 SQLite、无多实例 | 并发写会锁；不能水平扩展 | 换 MySQL + 连接池 + 无状态化 |
| **P2** | 桌面版未签名 | 首次打开被 SmartScreen 拦 | 代码签名证书 |

### 15.2 文档自身的欠账

- 第四、五、八、十二章仍是 v3.x 服务端设计，**与实现不一致**，已在本章与第零章标注，但不建议再作为开发依据。
- 第十三章「数据库改表实战」同样是设计演练，未在真实库上执行。
- 附录 C 的字段差异清单针对 `backend/models.py`，而该后端未与前端联调。

### 15.3 下一步建议顺序

1. **规划数据上云**：新表 `user_plan`（user_id + floor_key + payload），前端 `saveLocal` 双写，登录后自动拉取。
2. **补充真实截图样本**，稳定识别阈值（绿色出口与青色诡秘仍是最薄弱的一环）。
3. **Android 出包**：本机装 JDK 21 + SDK 34，或用仓库里的 GitHub Actions 工作流出 Debug APK。
4. **HTTPS**：有域名走 certbot；没域名用隧道，别把 8000 直接映射到公网。
5. 业务数据迁库（地图 / 节点 / 藏品），把 `*-data.js` 换成读接口。

## 附录 A · 玩法机制基线（供决策引擎建模参考）

> 以下为「沉沦者的黑流树海」玩法事实基线，是决策引擎权重与规则的依据。凡未经核对的项已标注待核编号。


- **区域**：6 个常规区域（玻利瓦尔肤层 / 甜美的伤口 / 血色空脉 / 受害者腐殖 / 卡德霍之颅 / 源流交汇处）+ 隐藏层（未萌生的摇篮）。区域名称待核（**Q-03**）：如"玻利瓦尔肤层"疑为转写误差。层级映射见 `region.layer`：常规 1–6，隐藏层 7。
- **核心资源**（常规行动初始）：目标生命 8、希望 6、源石锭 6、可携带干员 6、招募券留存上限 3、零件箱容量 10、行动力（区域级配给，见 `region.action_points_base`）。藏品持有上限未列，见 **Q-01**。
- **难度**：保密等级 0–15 逐级解锁，得分效率最高 +50%。"得分效率"的字段与计算方式未落库，见 **Q-01**。
- **节点类型**：作战 / 紧急作战 / 险路恶敌、补给品 / 安全屋 / 休闲娱乐、不期而遇 / 误入奇境、诡意行商、羽瞰点 / 曲折密道 / 应急助力 / 理想源、居民据点、险路尽头 / 险路小径。与 `node.node_type` 取值清单一致；"作战"在 `stage.type` 中统一写作"普通作战"。
- **结局**：强制重启 / 维度重构 / 纠缠 / 调和。v2.1 写作"纠缠，调和"，中文逗号导致无法判断是 3 条还是 4 条；现按 4 条理解并落 `ending` 表，数量与互斥关系待确认（**Q-05**）。
- **追猎战**：不是地图节点，而是行动力耗尽后的强制事件，因此**不出现在 `node.node_type` 中**，仅作为 `stage.type` 的关卡类型「追猎」存在。

## 附录 B · 决策引擎核心逻辑（供开发参考）

> **本节仅为模型形状说明，不构成可实现规格。**各权重默认值、归一化方式与搜索参数登记为 **Q-02**；在这些项定稿前，1.3 的"可量化决策"承诺无法验收。


- **节点价值模型**：`V(n) = w₁·资源期望 + w₂·战力增益 + w₃·(-风险) + w₄·VOI信息价值 + w₅·目标相关度 − w₆·行动力成本`。各因子的数据来源：资源期望 ← `stage.reward_json` / `event.effect_json`；战力增益 ← `snapshot_operator` + `operator_stat` + `snapshot_relic`；风险 ← `enemy` + `stage.difficulty_coef`；目标相关度 ← `ending.prereq_json` + `snapshot.ending_progress_json`；行动力成本 ← `node_edge.action_point_cost`。
- **搜索策略**：已知子图用带行动力预算的 DP；迷雾多用 VOI 引导的 Beam Search + 蒙特卡洛 Rollout（迷雾状态落 `node.is_fog`）；高风险分支用 MCTS 加深。搜索宽度与预算见 **Q-02**。
- **识别流程**：分辨率画像匹配（`resolution_profile`）→ 预处理（格式转码 / 方向矫正 / 长图分段）→ 区域定位 → 并行识别（OCR + 图标分类 + 图结构抽取，产出节点与**连接边**）→ 词条向量召回 → 一致性校验 → 置信度分级（落 `field_confidence`）→ 纠错回流（`correction`）。
- **图结构抽取**是 v2.2 新增的必做环节：识别必须同时产出 `node` 与 `node_edge`，否则路径搜索无输入。

> 重构过程与改动记录见独立文档《重构说明》（v1.2，对应本 PRD v2.0–v2.3 阶段）—— 与本文档分开交付。

## 附录 C · Schema 真相源与字段差异清单

> 回应外部评审 C-03 / P-08 / P-33 / P-34：PRD 与代码不一致时，**以 `backend/models.py` 为唯一可执行真相源**。本附录登记已知差异，避免读者误以为「文档即 DDL」。

### C.1 真相源与变更流程

| 层 | 权威性 | 说明 |
| --- | --- | --- |
| `models.py` | **唯一 DDL 真相源** | 建表、约束、枚举取值以它为准；迁移（`migrations.py`）从它派生 |
| 第四章表格 | 业务语义字典 | 解释字段「为什么存在、给谁用」；字段名可能与代码不同，差异见 C.2 |
| 12.10 接口表 | 接口路径唯一来源 | 由 OpenAPI 实际注册导出 |

变更流程：改 `models.py` → 跑 `init_db.py`（自动补列）→ 跑 `pytest tests/` → 同步本附录差异表 → 再更新第四章语义。

### C.2 已知字段命名差异（PRD ↔ 代码）

| 概念 | PRD 用名 | 代码用名 | 处理 |
| --- | --- | --- | --- |
| 步骤序号 / 步骤主键 | `step_index` / `route_step_id` | 同名 | **已对齐（v3.4）** |
| 对局-快照主键 | `run_snapshot_id` | 同名 | **已对齐（v3.4）** |
| 原图路径 / 审计目标 / 临时干员 | `storage_path` / `target_table` + `target_id` / `is_temp_only` | 同名 | **已对齐（v3.4）** |
| 主题 | `theme_id` + `theme` 表 | `theme_version` 字符串 | **未落地**；12.9 已列为待落地 |
| 路线收益/失败率 | 4.3 记在 `route` | 落在 `route_step` | 以代码为准：收益按步骤算才可解释；4.3 表述待修 |

### C.3 枚举落库取值（v3.1 已统一）

所有状态列使用 `enum_col()`，数据库存 **value 小写**（`pending` / `used` / `confirmed`），而不是 SQLAlchemy 默认的成员名大写。CHECK 约束与裸 SQL 同步使用小写，例：`status = 'used'`。

已覆盖：`SnapshotStatus`、`RouteMode`、`RouteStatus`、`CorrectionStatus`、`RecognitionStatus`、`RunStatus`、`TicketStatus`、`SharePermission`、`LoadoutEntityType`。

### C.4 尚未对齐的关键项（按优先级）

| 项 | 差异 | 影响 | 计划 |
| --- | --- | --- | --- |
| `theme` 表 | PRD 要求 theme_id 外键，代码用字符串 | 版本切换无法强约束 | Q-03 区域/主题命名定稿后建表迁移 |
| `content_hash` | **已对齐（v3.2）** | — | 规则见 C.5 |
| `order_seq` | **已裁决（v3.2）**：作用域＝**run 级** | — | 已加 `UNIQUE(run_id, order_seq)`，并发冲突重试 |
| `weight_hash` | 序列化格式未定义 | 缓存键不稳 | 与 Q-02 权重契约一起定 |
| `field_confidence` | PRD 要求 subject_type/subject_id/field_path，代码只有 field_name | 无法定位到具体节点/字段 | OCR 接入时一并补齐（P-21） |

### C.5 保存幂等的规范化规则（v1，代码实现于 `idempotency.py`）

| 规则 | 定义 | 为什么 |
| --- | --- | --- |
| 字段集合 | theme_version / difficulty / squad / region_id / target_hp / hope / originium / action / ending_progress_json | 只对"用户可见局面"取指纹，不含 id/时间/置信度 |
| 排序 | 字段名字典序 | 序列化顺序不影响语义，必须稳定 |
| null | 保留，不省略 | 区分"没填"与"填 0"，二者是不同局面 |
| 浮点 | `round(x, 3)` | 避免 6 与 6.0000001 被判为两条 |
| 序列化 | `json.dumps(sort_keys=True, separators=(",",":"), ensure_ascii=False)` | 跨端一致 |
| 版本 | `INPUT_SCHEMA_VERSION = "snap-v2"` 参与哈希（v2 因 `action→action_point` 改名而升版本） | 新增字段必须升版本，否则旧指纹会误命中 |

**行为**：同用户 + 同内容 → 返回已有记录（HTTP 200 + `X-Idempotent-Replay: true`）；若该记录已软删除，则**复活**它而不是插入第二条（唯一索引不允许重复）。

**升级兼容（v3.3.1 补丁）**：字段改名会让同一局面算出不同指纹，因此迁移里增加**指纹回填**——
对已有行按 v2 规则重算 `content_hash`；若两行重算后撞同一 (user_id, hash)，保留 `snapshot_id` 最小的那条，
其余置 `NULL`（不删用户数据）。**回填必须在建唯一索引之前执行**，否则重复值会让索引创建失败。
不回填的后果很具体：升级后用户重存同一局面会匹配不到旧行，多出一条重复数据——正好是幂等要防的事。

*本附录的作用不是「解释掉」差异，而是把差异变成可追踪的清单：每一项都有影响与前置条件，避免下一次评审再次发现「文档说 A、代码是 B」。*

非官方二次创作工具 · 本文档所涉游戏内容与美术风格版权归上海鹰角网络科技有限公司所有 · 数据以官方公告与实际游戏为准

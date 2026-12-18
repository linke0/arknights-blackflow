# 黑流领航 · 明日方舟集成战略智能路线规划站

> 「上传截图 → 识别 → 路线建议」的后端服务（对应 PRD）。
> **状态**：前后端已完整落地——26 个前端页面、18 个路由模块、111 个 REST 接口、37 张数据表，pytest 117 项全部通过，已用 Docker + Nginx 部署至公网运行。
> 更完整的项目介绍见仓库根目录的 [README](../README.md)。

## 技术栈

| 层 | 选型 | 为什么 |
| --- | --- | --- |
| 后端 | FastAPI | 原生 async；自带 OpenAPI；Pydantic 强校验 |
| 数据库 | SQLite + SQLAlchemy 2.x | 零运维；ORM 隔离方言，可切 PostgreSQL |
| 前端 | 原生多页（HTML / CSS / JS） | 初版 Vue3 + Vite + TS 已重构为原生多页架构（见 `../web`），支持双击离线运行与多端封装 |
| 决策 | Beam Search（自研，engine.py） | 按图搜索 + 行动力预算 + 五维价值；权重待 Q-02 校准 |

## 目录

```
backend/
├── app.py                 # 入口：路由注册 + 启动建库
├── config.py              # 配置（读环境变量）
├── database.py            # 引擎 + Session（SQLite: FK ON / WAL / busy_timeout）
├── models.py               # 37 张表 ORM（含运维 schema_version）
├── schemas.py             # Pydantic 契约
├── security.py            # PBKDF2 口令哈希 + HMAC 签名令牌
├── deps.py                # Bearer 鉴权 / 权限 / 归属与分享校验
├── engine.py              # 决策引擎（Beam Search）
├── validators.py          # 多态引用完整性校验（loadout_item）
├── idempotency.py         # 保存幂等：content_hash 规范化规则 v1
├── ratelimit.py           # 接口限流：进程内滑动窗口（登录/注册/识别）
├── routes/sponsorship.py  # 赞助与 pro 权益（一次性赞助，永久有效）
├── migrations.py          # 以 ORM 为真相源：补表 + 存量表补列 + 版本记录
├── init_db.py             # 建库脚本（--seed / --admin 昵称 口令）
├── smoke_test.py          # 链路演示（注册→登录→建局面→确认→导图→推荐→采纳）
├── conftest.py            # pytest：每个测试独立临时库
├── tests/                 # 117 项回归（安全 / 状态机 / 约束 / 引擎 / 幂等限流 / 赞助 / 回填 / 社区 / AI）
└── routes/                # 18 个路由模块
```

## 怎么跑

### 1. 后端

```bash
cd backend
pip install -r requirements.txt

python init_db.py --seed               # 建库 37 张表 + 词条种子 + 示例玩家
python init_db.py --admin 管理员 口令   # 可选：创建管理员（注册接口不开放 admin）

pytest tests/ -q                       # 117 项回归（独立临时库，可重复执行）
python smoke_test.py                   # 链路演示（随机昵称，可重复跑）

uvicorn app:app --reload               # http://127.0.0.1:8000/docs
```

### 2. 前端

前端是仓库根目录的 `web/` 静态站（原生多页架构，无需构建），由后端同源托管：
启动后端后直接访问 <http://127.0.0.1:8000/> 即可。

## 环境变量（生产必读）

| 变量 | 默认 | 说明 |
| --- | --- | --- |
| `BLACKFLOW_ENV` | `dev` | `dev` / `test` / `production`；production 会强制校验密钥与 CORS |
| `BLACKFLOW_SECRET_KEY` | 无 | 令牌签名密钥，**≥32 字符**；production 未设置直接启动失败；dev 自动生成 `.blackflow_secret`（0600） |
| `BLACKFLOW_CORS_ORIGINS` | 本地 5173 | 逗号分隔白名单；**禁止 `*`**；production 未设置启动失败 |
| `BLACKFLOW_DB_URL` | 本地 sqlite | 数据库连接串 |
| `BLACKFLOW_RECOGNITION_URL` | `http://127.0.0.1:8001` | 云端识别服务地址 |
| `BLACKFLOW_UPLOAD_QUOTA_MB` | `200` | 单用户上传总量上限 |
| `BLACKFLOW_UPLOAD_RETENTION_DAYS` | `30` | 原图保留天数（供 `purge_uploads.py` 使用） |
| `BLACKFLOW_PUBLIC_BASE_URL` | 空（按请求推断） | 邮件里链接的站点地址，如 `http://175.24.207.162:9035` |
| `BLACKFLOW_SMTP_HOST` / `_PORT` / `_SECURITY` / `_USER` / `_PASSWORD` | 无 | SMTP 发信（QQ 邮箱：`smtp.qq.com`、465、`ssl`，密码填 16 位授权码） |
| `BLACKFLOW_SERVERCHAN_KEY` | 无 | Server酱 SendKey：找回密码待办 / 举报 / 申诉 / 纠错推送到管理员微信 |
| `BLACKFLOW_DEEPSEEK_API_KEY` | 无 | DeepSeek Key：AI 客服「米格鲁」；为空时 `/api/support/chat` 返回 503 |
| `BLACKFLOW_DEEPSEEK_MODEL` | `deepseek-flash` | 米格鲁使用的模型 |
| `BLACKFLOW_DEEPSEEK_BASE_URL` | `https://api.deepseek.com` | 上游地址（OpenAI 兼容接口） |

> 已移除硬编码弱密钥默认值（E1）与通配 CORS（E2）。

## 命名规范（v3.4 全库统一）

| 规则 | 正确 | 禁止 |
| --- | --- | --- |
| 主键 | `{实体}_id`（`run_snapshot_id`、`route_step_id`） | 裸 `id`、`seq` |
| 外键 | 与目标主键同名 | `xxxId`、`oid` |
| 状态列 | 枚举 + 小写 value（`pending`/`used`） | 裸字符串、大写成员名 |
| 审计列 | `target_table` / `target_id` | `entity` / `entity_id` |
| 表名 | 语义化单数（`sponsorship` 而非 `vip`） | 缩写、历史叫法 |

`tests/test_naming_config.py` 会扫描全库，出现裸 `id`、主键不合规、`vip` 表都会失败。

## 鉴权（v3.1 重做）

| 项 | 实现 |
| --- | --- |
| 口令 | PBKDF2-HMAC-SHA256 + 随机盐（`security.py`），生产建议换 argon2id |
| 令牌 | `base64url(payload).HMAC-SHA256`，含 `exp`，12 小时有效 |
| 传递 | `Authorization: Bearer <token>`；**不再读取 `X-User-Id`** |
| 注册 | 只接受昵称 + 口令，**角色强制 player** |
| 管理员 | 仅 `init_db.py --admin` 可创建 |
| 越权 | 游客 403；他人 403；分享只读用户写操作 403 `READ_ONLY_SHARE` |
| 登出/吊销 | `POST /api/auth/logout` 或管理员 `revoke-tokens` → `token_version+1`，旧令牌立即 401 |
| pro 权益 | 两条来源：`role ∈ {pro, admin}` **或** 一次性赞助（永久、不续费）；撤销即失效 |
| 权益查询 | `GET /api/me/entitlements` 返回 `pro` 与来源列表，前端不要用 `role` 判断 |

## 数据完整性

| 机制 | 说明 |
| --- | --- |
| 外键 | SQLite 默认 OFF，`database.py` 每连接执行 `PRAGMA foreign_keys=ON` |
| 并发 | `journal_mode=WAL` + `busy_timeout=5000` |
| 枚举 | `enum_col()` 让 DB 存**小写 value**（`pending`/`used`），CHECK 同步小写 |
| 约束 | 重试唯一 `(job_id, attempt_no)`、数量 ≥1、稀有度 1–6、券状态与快照联动 |
| 限领 | `recruitment_ticket(campaign_id)` partial unique index（同活动每人 1 张） |
| 多态 | `loadout_item` 无法建外键 → `validators.ensure_entity_exists()` 写入前校验 |
| 上传配额 | 按用户累计 `size_bytes` 限 200MB，超限 413；`purge_uploads.py --days 30 [--yes]` 清理过期原图（默认 dry-run） |
| 迁移 | `run_migrations()`：补缺失表 → 列改名 → `ADD COLUMN` → **指纹回填** → 补唯一索引 → 写 `schema_version`（当前 v5） |
| 升级兼容 | 字段改名后旧 `content_hash` 会失效，迁移按新规则重算；重复行置 NULL 保留最早，不删用户数据 |
| 保存幂等 | `content_hash`（规则见 PRD 附录 C.5）+ 唯一索引 `(user_id, content_hash)`；重复提交返回 200 + `X-Idempotent-Replay: true` |
| 对局序号 | `UNIQUE(run_id, order_seq)` + `max(seq)+1` + 冲突重试，避免多端挂载错序 |
| 限流 | 登录 10/分（IP + 昵称）、注册 5/分、识别 30/分；超限 429 `RATE_LIMITED` |

## 决策引擎

- 输入：`snapshot.current_node_id` + `node`/`node_edge` + `snapshot.action_point`
- 价值：`w1·资源 + w2·战力 − w3·风险 + w4·VOI + w5·目标 − w6·成本`，5 模式各一套权重
- 自定义权重：仅 pro/admin，JSON（`resource/power/risk/voi/goal/cost`，0–1），**归一化后真正参与计算**
- 输出：Top-K 路径，`RouteOut.steps` 暴露每步消耗/收益/失败率
- 拒绝：未确认 409；行动力 0 → 409 `ACTION_EXHAUSTED`（B02）；缺图 422；缺起点 422 `NODE_NOT_SET`

## 接口

111 个 REST 接口（方法 + 路径去重），权威清单见 PRD 与 `/docs`（OpenAPI）。核心：

```
POST /api/auth/register|login        → 返回 token
POST /api/snapshots                  → 建局面（登录）
POST /api/snapshots/{id}/confirm     → 四道闸门后确认
POST /api/snapshots/{id}/graph       → 导图（已有路线需 force=true）
POST /api/snapshots/{id}/routes:recommend → 真实路径搜索
POST /api/routes/{id}/choose|edit|favorite
POST /api/snapshots/{id}/shares      → 分享（view/edit）
DELETE /api/snapshots/{id}           → 软删除
GET  /api/tickets · POST /api/tickets/{id}/use  → 券查询与条件更新核销
GET  /api/me/entitlements                       → pro 能力与来源
POST /api/admin/sponsorships                    → 登记赞助（admin）
```

## 已知限制

1. **价值权重是经验值**：五维权重尚未用大量真实对局数据校准
2. **单实例部署**：默认 SQLite + 进程内限流；多实例需切换 MySQL 并把限流换成 Redis
3. **未做 HTTPS**：线上以 `IP:端口` 的 HTTP 方式运行，正式域名部署时可前置 Nginx + 证书
4. **未做**：病毒扫描、argon2（当前为 PBKDF2 60 万次迭代）、PostgreSQL 方言适配、数据导出/注销

---

## v7.3 实际运行方式（已接前端）

上面是 v3.5 的设计稿与测试状态。从 v7.3 起，这套后端**真的接管了前端的登录**，
不再是「前端假登录 + 后端空转」。

### 怎么跑

```bat
双击 start-backend.bat
```

或者手动：

```bat
cd backend
pip install -r requirements.txt
python init_db.py --admin admin <你的密码>
python -m uvicorn app:app --host 127.0.0.1 --port 8000
```

打开 <http://127.0.0.1:8000/> 就是完整网站，接口文档在 `/docs`。

### 接线方式

- `app.py` 末尾把 `../web` 挂在根路径，前端与 API **同源**，不需要 CORS 白名单，
  也不用再单独起一个静态服务。
- 前端 `js/auth.js` 启动时探一次 `/api/health`：
  - 通了 → api 模式，登录 / 注册 / 退出 / 兑换全部走后端；
  - 不通（file:// 双击、或没有后端）→ demo 模式，回落成本地账号表。
  当前跑在哪种模式，看 `<html data-auth="api|demo">`。
- 管理页的角色判定以服务端 `/api/auth/me` 为准：本地伪造一个 `{role:"admin"}`
  但没有令牌的会话，会被清掉并踢回登录页。

### 已经验过的

| 项 | 结果 |
| --- | --- |
| `/api/health` | `{"status":"ok"}` |
| 登录（错误口令） | 401，且不区分「用户不存在 / 口令错」 |
| 登录（正确） | 返回 `user_id / nickname / role / token` |
| `/api/auth/me` 无令牌 | 401 |
| 注册 | 强制 `role=player`，不接受客户端传 role |
| 兑换赞助码 | `POST /api/auth/upgrade`，服务端改角色并落库 |
| 静态站 | 同源托管，18 个页面全部 200 |

### 说明

- 以上为 v7.3 上线时的接线记录；后续版本已补齐社区、识别、路线、门票、AI 客服、推送等接口与页面，当前接口清单以 `/docs` 为准。
- 仍是单机 SQLite 部署，没有多实例与 HTTPS。

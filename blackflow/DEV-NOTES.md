# 开发踩坑与模块约定

记录那些「会重复踩」的问题，以及几个业务口径必须在前后端保持一致的地方。

---

## 一、两个隐蔽的坑

### 坑 A：给表加字段，旧库直接 500

**现象**：服务能启动，但登录、列表全部 500，日志报
`sqlite3.OperationalError: no such column: xxx`。

**原因**：启动时只调了 `init_db(engine)`，它内部是 `Base.metadata.create_all()`——
**只建缺失的表，不会给已存在的表加列**。模型加了字段，ORM 生成的 SELECT 带上它，
旧库没有这一列就报错。

**修法**：启动时调用 `run_migrations(engine)`（`app.py` 已改）。
它会逐表 diff 列并执行 `ALTER TABLE ADD COLUMN`，容器重启、旧库升级都能自愈，
不必再手动跑 `init_db.py`。

**加字段的硬约束**：新列必须能给出**字面默认值**。
- ✅ `Column(Integer, nullable=False, default=1)` → `ALTER ... ADD COLUMN is_active INTEGER DEFAULT 1`
- ❌ `Boolean` → 生成 `DEFAULT True`，SQLite 上不可靠
- ❌ 外键列 → SQLite 不能在线加外键，必须走 Alembic 重建表

### 坑 B：页面明明有后端，却被当成演示模式

**现象**：页面显示「演示模式下没有真实账号数据」，但 `/api/health` 是 200。

**原因**：`Auth.mode()` 依赖一次异步探测（`probe()` 打 `/api/health`）才能确定
`api` 还是 `demo`。探测没回来之前，它一直返回 `"demo"`。页面脚本在
`DOMContentLoaded` 就判断模式，必然误判。

**修法**：`probe` 已从 `Auth` 导出，页面启动时先 `await Auth.probe()` 再判断：

```js
async function start() {
  try { await Auth.probe(); } catch (e) {}
  if (Auth.mode() === "demo") { /* 降级提示 */ return; }
  // 正常初始化
}
```

凡是要「首屏就决定走真接口还是演示」的新页面，都照这个写。

---

## 二、用户管理模块的口径约定

前后端必须一致，改一处就要改另一处：

| 项 | 约定 |
|---|---|
| 角色值 | 库里存 `player` / `pro` / `admin`；界面显示「普通玩家 / VIP / 管理员」 |
| 角色标签 | 只在前端 `ROLE_TEXT`、后端 `ROLE_LABEL` 两处维护，别散落 |
| 最后登录 | 只记录**成功**登录。失败尝试不写，避免被用来探测账号是否存在 |
| 禁用 | `is_active=0`。登录返回 403 `ACCOUNT_DISABLED`，已签发令牌立即失效 |
| 改角色/禁用 | 同时 `token_version + 1`，把已登录会话全部踢下线 |
| 删除 | 名下有任何业务数据就拒绝，返回各表条数；审计日志保留但外键置空 |
| 批量操作 | 逐条校验，单条失败不影响其他；响应里 `ok` / `failed` 分开返回 |
| 清理不活跃 | 排除管理员；从未登录过的按**注册时间**算；有数据的跳过并列出原因 |
| 操作留痕 | 所有写操作写 `admin_audit_log`，页面底部「最近操作」直接读这张表 |

### 为什么清理口径要「从未登录按注册时间算」

否则新注册但一次都没登录的账号永远不算「不活跃」，清理脚本就永远清不掉真正该清的空号。

### 为什么删除门槛这么高

`user` 被 11 张表外键引用（局面/对局/路线/截图/纠错/赞助/预设/招募券/分享×2/审计）。
硬删会破坏外键或丢数据，所以默认「有数据就拒绝」，让管理员改用「禁用」。

---

## 三、性能相关的三个开关

1. **gzip**：`GZipMiddleware(minimum_size=512)`。`app.css` 20KB → 7.7KB（-62%），
   `auth.js` 17.6KB → 6.9KB。中转带宽是瓶颈时，这一步对首屏最有效。
2. **静态缓存头**：`CachedStatic` 给 HTML 发 `no-cache`（改完立刻生效），
   给 css/js/图片发 `public, max-age=600`（文件名没版本号，不能设 immutable）。
3. **接口分页**：用户列表默认 20 条、上限 200；审计默认 8/50 条。

排查顺序：先看 `/api/health` 稳不稳（不稳是服务器/隧道），
再看单个静态资源的 `time_total`（忽快忽慢是中转抖动），最后才怀疑应用代码。

---

## 删除与恢复（2026-11-24）

### 问题

用户、帖子、评论、私聊的删除都是 `DELETE` 硬删除，删了就没了。此前只有一道
「有业务数据就不让删」的前置拦截，**删掉之后没有任何回退手段**，`data/` 里也没有备份。

### 现在的三层保护

| 层 | 何时触发 | 在哪 | 保留 |
|---|---|---|---|
| **删除前快照** | 删用户 / 删帖 / 删评论 / 批量删 / 批量清理，**每次操作前** | `data/backups/before-*.db` | 最近 40 份 |
| **每日备份** | 每天 04:30（宿主 crontab） | `data/backups/daily-*.db` | 7 天 |
| **手动备份** | 管理端「账号清理 → 立即备份」 | `data/backups/manual-*.db` | 同上 |

实现：`backend/backup.py` 的 `snapshot(reason)`，用 SQLite 的 `VACUUM INTO`
做事务级一致的热备份（WAL 模式下 `cp` 会拿到半截文件，这点很关键）。
备份失败只记日志、不阻塞业务 —— 宁可少一份快照，也不能让管理端因磁盘问题不可用。

调用点（都在 delete 之前）：
- `routes/admin_users.py`：`delete_user` / `batch(delete)` / `purge_inactive`
- `routes/admin_social.py`：`delete_post` / `delete_comment`
- `routes/community.py`：`delete_post` / `delete_comment`

接口：`GET /api/admin/users/backups`（列表）、`POST`（手动打一份）。

### 恢复操作

服务器上有 `~/myapp/restore.sh`：

```bash
ssh -p 2222 s24103160154@175.24.207.162
~/myapp/restore.sh before-delete-post-20261124-200323.db
```

它会：停容器 → 备份当前库 → **删掉 WAL/SHM**（不删的话旧 WAL 会把恢复的库又盖回删除后的状态）
→ 覆盖 → 重启 → 探活。

### 局限（必须知道）

**整库回退**：快照是那一刻的完整数据库，恢复后「快照之后」的新数据会消失。
比如 10:00 删了帖子，10:30 又有人注册，回退到 10:00 会丢掉 10:30 的注册。

要「只恢复被删的那一条、不影响其他数据」，得做**回收站（软删除）**：
posts/comments 加 `deleted_at`，删除只打标记，管理端「回收站」页可直接恢复。
这是下一步，还没做。

### 两个坑

1. **`data/backups` 权限**：容器内是 uid 10001，宿主 cron 建目录是 755，
   容器 `VACUUM INTO` 直接报 `unable to open database`。
   解法：`backup.sh` 建目录后 `chmod 777`，`backup.py` 的 `_ensure_dir` 也尝试 chmod。
2. **时区**：容器 TZ=UTC，宿主机是 +8，两边的快照文件名会差 8 小时并排显示。
   `backup.py` 统一按 UTC+8 生成文件名和列表时间（db 里仍存 UTC，不受影响）。

---

## 回收站（2026-11-24 晚，第四批）

删除不再物理执行，改为打标记，可随时撤销。

### 数据与接口

| 操作 | 接口 | 行为 |
|---|---|---|
| 删帖 | `DELETE /api/community/posts/{id}` | 帖子 + 其下评论一起 `deleted_at`，返回 `recoverable` |
| 恢复帖 | `POST /api/community/posts/{id}/restore` | 回 `published`，连带评论一起回来 |
| 彻底删 | `DELETE /api/community/posts/{id}/hard` | 物理删除，**删前 snapshot()** |
| 删评论 | `DELETE /api/community/comments/{id}` | 软删，`comment_count -1` |
| 恢复评论 | `POST /api/community/comments/{id}/restore` | 回 `published`，`comment_count +1` |
| 回收站 | `GET /api/community/trash?scope=mine\|all` | 普通用户强制只看自己 |

表结构：`post` / `comment` 各加 `deleted_at`、`deleted_by`，启动时自动补列（v9）。

### 前端
- 删除后提示变成「已移到回收站 + 撤销」，7 秒内可点。`toast()` 第三个参数是 action。
- 详情页删帖跳回 `community.html?undo=<id>`，版区页继续给一次撤销机会。
- `trash.html`：帖子/评论分区，恢复 + 彻底删除，管理员可切「全站」。

### 三个设计决定
1. **恢复统一回 published**：原来可能是 hidden/rejected，若原样恢复会出现"恢复了还是看不见"。
2. **评论跟着帖子走**：删帖时连带标记评论，恢复时一起回来；单独恢复一条评论而其帖子还在回收站 → 409。
3. **不做定时清理**：30 天自动删听起来省事，但会"悄悄消失"。回收站里手动彻底删除更可控。

### 和「整库快照」的分工

| 场景 | 用哪个 |
|---|---|
| 刚删错一条，想马上撤回 | 回收站（秒级、精确、不影响其他数据） |
| 整批误删 / 数据被改坏 / 库损坏 | 快照回退（整库，会丢掉快照之后的新数据） |

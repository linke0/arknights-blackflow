# 黑流领航 · 明日方舟「沉沦者的黑流树海」路线规划与玩家社区

面向《明日方舟》集成战略「沉沦者的黑流树海」的**路线规划工具 + 玩家社区**：
上传对局截图即可识别局面地图，内置决策引擎按行动力预算与五维节点价值计算 Top‑K 路线；
同时提供账号体系、广场发帖评论、好友聊天、审核申诉、赞助与管理后台等完整功能。

> 个人全栈项目：前端页面、后端接口、数据库设计、算法、测试、Docker 部署上线均由本人独立完成。

![布局规划界面](docs/screenshots/feature-7.2-applied.png)

| 入口页 | 截图识别 · 对照放置 |
| --- | --- |
| ![入口页](docs/screenshots/_entry_fresh_local_small.jpg) | ![截图识别](docs/screenshots/feature-7.2-ocr.png) |

---

## 功能一览

- **路线规划**：手动 / 识别建图 → 决策引擎计算 Top‑K 路线 → 采纳、编辑、收藏；支持 64 张构造图与同层变体。
- **截图识别**：本地识别节点圆环并按真实格距对齐，结果交由用户确认后再落库（`web/planner.html` + `routes/recognition.py`）。
- **决策引擎**：自研 Beam Search（宽 8 × 深 12）+ 行动力预算 + 五维节点价值模型（资源 / 战力 / 风险 / VOI / 目标）+ 5 种目标权重；无可行路线返回 422，不伪造结果。
- **玩家社区**：广场发帖、评论、点赞、好友与私信、举报与申诉、通知中心。
- **账号与安全**：PBKDF2‑HMAC‑SHA256（60 万次迭代）口令哈希、HMAC 签名令牌、登录失败锁定、滑动窗口限流、越权校验、操作审计、CSP。
- **运营后台**：用户 / 内容 / 纠错 / 工单 / 赞助码管理，数据表浏览器与接口文档。

## 技术栈

| 层 | 选型 |
| --- | --- |
| 前端 | 原生多页架构（HTML / CSS / JavaScript，ES6+），21 个 JS 模块、26 个页面；初版为 Vue3 + Vite + TypeScript + Pinia，为支持「双击即用」的离线运行与多端封装重构为原生多页，并实现 API 优先、本地演示自动回落的双模式 |
| 后端 | Python · FastAPI · SQLAlchemy 2.x · Pydantic · Uvicorn |
| 数据库 | SQLite（默认）/ MySQL，37 张表，含迁移脚本与幂等设计 |
| 算法 | 自研 Beam Search 决策引擎（`blackflow/backend/engine.py`） |
| 部署 | Docker / Docker Compose + Nginx，兼容 systemd；另有 PyInstaller 启动器、Electron 桌面端与 Capacitor Android 工程 |
| 测试 | pytest（117 项全部通过）、Postman / Apifox、Chrome DevTools |

## 项目数据

| 指标 | 数值 |
| --- | --- |
| 前端页面 / JS 模块 | 26 页 / 21 个模块（约 1.75 万行 HTML/CSS/JS） |
| 后端路由模块 / REST 接口 | 18 个 / 111 个（方法 + 路径去重，124 个路由处理函数） |
| 数据表 | 37 张 |
| 后端代码 | 51 个 Python 文件，约 8300 行 |
| 自动化测试 | pytest 117 项，全部通过 |

## 目录结构

```
.
├── web/                     # 前端静态站（26 个页面 + js / css / assets）
├── blackflow/
│   ├── backend/             # FastAPI 后端：路由、模型、引擎、迁移、测试
│   ├── deploy/              # systemd / Nginx / 安装脚本 / 环境变量示例
│   ├── README.md            # 后端说明（鉴权、数据完整性、接口清单）
│   └── DEV-NOTES.md         # 开发踩坑与前后端约定
├── docker/                  # Dockerfile、docker-compose.yml、部署说明
├── docs/
│   ├── PRD.md               # 产品需求文档
│   ├── 重构说明.md           # Vue3 → 原生多页架构的重构记录
│   └── screenshots/         # 界面截图
└── README.md
```

## 快速开始

### 本地运行（Python 3.11+）

```bash
cd blackflow/backend
pip install -r requirements.txt

python init_db.py --seed                  # 建库 37 张表 + 种子数据 + 示例玩家
python init_db.py --admin admin 你的密码   # 可选：创建管理员

python -m uvicorn app:app --host 127.0.0.1 --port 8000
```

打开 <http://127.0.0.1:8000/> 即为完整网站，接口文档在 <http://127.0.0.1:8000/docs>。
后端同时同源托管 `web/` 静态站，无需单独启动前端服务。

### 运行测试

```bash
cd blackflow/backend
pip install -r requirements-dev.txt
pytest tests/ -q        # 117 passed
```

### Docker 部署

```bash
cd docker
cp .env.example .env    # 填写 BLACKFLOW_SECRET_KEY、端口等
docker compose up -d --build
```

详细步骤见 [`docker/README.md`](docker/README.md) 与 [`blackflow/deploy/README.md`](blackflow/deploy/README.md)。

## 文档

- [产品需求文档（PRD）](docs/PRD.md)
- [重构说明：从 Vue3 工程到原生多页架构](docs/重构说明.md)
- [后端说明：鉴权、数据完整性、决策引擎、接口](blackflow/README.md)
- [开发踩坑与模块约定](blackflow/DEV-NOTES.md)

## 说明

- 非官方同人作品，仅供学习交流；《明日方舟》及相关游戏素材版权归上海鹰角网络所有。
- 仓库不包含任何线上环境的密钥、数据库或用户数据；`docker/.env.example` 与 `blackflow/deploy/env.example` 仅为配置示例。

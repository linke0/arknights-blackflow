# 容器化部署（对应《学生部署手册》）

给课程服务器用的打包方式：**一个容器 = 静态站 + API + SQLite**，对外只占学校分配的那一个端口。

## 为什么是「一个容器」

手册第四节说得很清楚：一个专属端口要能承载完整应用。我们的 `app.py` 本来就把 `../web`
挂在根路径、接口在 `/api/*`，所以不需要 nginx，也不需要单独的数据库容器 —— 一个进程全包了。

## 目录要求（别改）

构建上下文是 `outputs/`，因为后端要找三级上级的 `web/`：

```
/app/
├─ blackflow/backend/app.py     →  Base_dir 上三级 = /app
└─ web/                          →  静态站被挂在 /
```

容器里的路径已经固定写成 `/app/blackflow/backend` 和 `/app/web`，Dockerfile 里对应
`COPY blackflow/backend` 与 `COPY web`。**少拷一个，首页就是 404。**

## 跑起来

```bash
cd outputs/docker
cp .env.example .env
nano .env                       # 改 STUDENT_ID / APP_PORT / PUBLIC_URL / SECRET_KEY
docker compose up -d --build
```

第一次要建管理员（接口不允许注册成管理员）：

```bash
docker compose exec web python init_db.py --admin admin 你的密码
```

然后验证：

```bash
curl http://127.0.0.1:9001/api/health      # 换成你的端口
```

浏览器打开 `http://175.24.207.162:9001`。

## 数据在哪，为什么不会丢

| 内容 | 容器内路径 | 实际落在 |
|---|---|---|
| 数据库 | `/data/blackflow.db` | `docker/data/blackflow.db` |
| 上传原图 | `/data/uploads` | `docker/data/uploads` |
| 密钥 | 环境变量注入，不落盘 | `.env` |

`docker compose down` 不会删 `./data`；**只有 `down -v` 或手动 `rm -rf data` 才会**。

这一点是整套配置里最要紧的：不挂卷的话，`docker compose up --build` 重建一次容器，
所有账号就没了 —— 因为 SQLite 存在可写层里，随容器一起销毁。

## 环境变量

| 变量 | 作用 | 不填会怎样 |
|---|---|---|
| `BLACKFLOW_SECRET_KEY` | 令牌签名密钥，≥32 字符 | **启动直接失败**（production 模式故意的） |
| `BLACKFLOW_ENV` | `production` 时强制检查密钥与 CORS | 默认 dev，会自己生成密钥并写文件 |
| `BLACKFLOW_DB_URL` | 数据库地址 | 默认落到代码目录，容器重建即丢 |
| `BLACKFLOW_UPLOAD_DIR` | 原图目录 | 同上 |
| `BLACKFLOW_CORS_ORIGINS` | 允许跨域的来源，禁用 `*` | 只有 vite 5173，App 连不上 |

## 更新代码

```bash
git pull                     # 或重新上传源码
docker compose up -d --build # 重建镜像，数据卷不动
```

## 排错

| 现象 | 原因 |
|---|---|
| 首页 404，`/api/health` 正常 | `web/` 没打进镜像，或目录层级不对 |
| 启动即退出，日志报 SECRET_KEY | `.env` 没填或不足 32 字符 |
| 端口冲突 | 别人的端口/自己的旧容器，`docker ps` 看一眼，`docker compose down` 再起 |
| 容器名冲突 | `STUDENT_ID` 没改，撞了同学的容器名 |
| 重启后账号没了 | `./data` 没挂上，或用了 `down -v` |
| 外网打不开、服务器上能开 | 端口没对，或中转隧道没通（找老师） |

## 和另一条路线的关系

`../blackflow/deploy/` 是「装在自己的 Linux 机器上」用的（systemd + venv，不走容器）。
两条路线用的是同一份代码，区别只在进程怎么托管：

- 自己的机器 / 长期挂 → systemd
- 学校服务器、一人一端口 → 就是本目录

## 学校共享服务器（1119 版手册 · stu-deploy）

1119 起 docker 直连权限被收回，统一用 `sudo stu-*`。共享环境有几个坑，都是实测踩出来的：

| 现象 | 原因 | 处理 |
|---|---|---|
| `[安全拦截] compose 文件尝试映射端口 1000` | 校验脚本用正则找 `数字:数字`，把 `user: "1000:1000"` 当成端口 | 别写 `uid:gid`；要么只写 uid，要么干脆不写 `user:` |
| `all predefined address pools have been fully subnetted` | 全班几十个 compose 项目把 docker 网段池用光了，新建 network 失败 | `network_mode: bridge`，不建项目网络，端口映射照常生效 |
| `failed to resolve ... registry-1.docker.io` | 服务器直连 docker.io 超时 | 构建参数 `BASE_IMAGE=docker.1panel.live/library/python:3.11-slim`（实测 200；`dockerproxy.net/python` 是 404） |
| 注册/写入报 500，DB 文件 mtime 不变 | 容器内 uid 10001 写不了宿主 uid 1259 的目录 | `chmod -R a+rwX ./data` |
| 容器跑一会儿自己没了 | 别人的项目也叫 `myapp`，一次 `--remove-orphans` 连带清掉 | 顶层写 `name: blackstream-<学号>` 做项目名隔离 |

线上实际使用的 compose（`~/myapp/docker-compose.yml`）：

```yaml
name: blackstream-24103160154
services:
  web:
    build:
      context: .
      dockerfile: docker/Dockerfile
      args:
        PIP_INDEX: https://pypi.tuna.tsinghua.edu.cn/simple
        BASE_IMAGE: docker.1panel.live/library/python:3.11-slim
    network_mode: bridge
    ports:
      - "9035:8000"
    restart: unless-stopped
    environment:
      BLACKFLOW_ENV: production
      BLACKFLOW_SECRET_KEY: ${BLACKFLOW_SECRET_KEY}
      BLACKFLOW_CORS_ORIGINS: http://175.24.207.162:9035
    volumes:
      - ./data:/data
```

日常运维：`sudo stu-status` / `sudo stu-logs -f` / `sudo stu-restart` / `sudo stu-stop`。
改代码后在 `~/myapp` 里 `sudo stu-deploy` 即可，数据卷不动。


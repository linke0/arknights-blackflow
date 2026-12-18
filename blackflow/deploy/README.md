# 部署说明

先回答一个常见误解：**这个服务本来就是「本机部署」**。
`start-backend.bat` 跑在你自己电脑上，数据存本机 SQLite，没有任何外部依赖。
区别只在于「谁能访问到它」——绑定 `127.0.0.1` 就只有本机能访问，
绑定 `0.0.0.0` 后，同一个局域网里的手机、别的电脑、虚拟机都能访问。

三条路线由浅到深，按需要选：

---

## 路线 A：Windows 本机（现在就能用）

```bat
start-backend.bat
```

- 监听 `0.0.0.0:8000`，同网段设备访问 `http://<你的IP>:8000/`
- 查 IP：`ipconfig`，找「无线局域网适配器 WLAN → IPv4 地址」
- 数据在 `backend/blackflow.db`
- 防火墙：第一次启动 Windows 会弹「是否允许 Python 访问网络」，选**专用网络**放行；
  没弹或点了取消，就去「Windows 防火墙 → 允许应用通过防火墙」手动勾上 Python

⚠️ 这种模式适合自己和朋友在同一个 Wi-Fi 下用，**不要**把 8000 端口直接映射到公网。

---

## 路线 B：Linux 虚拟机（推荐长期跑）

你机器上有 VMware，装个 Ubuntu Server 22.04 就行，2C2G 足够。

```bash
# 1. 把 outputs/ 整个目录拷进虚拟机（VMware 共享文件夹 / scp / U 盘都行）
# 2. 进到 blackflow/deploy
sudo bash install.sh
# 3. 建管理员
cd /opt/blackflow/backend
sudo -u blackflow /opt/blackflow/venv/bin/python init_db.py --admin 你的账号 你的密码
sudo systemctl restart blackflow
```

装完访问 `http://<虚拟机IP>:8000/`。

服务由 systemd 托管：开机自启、崩溃自动拉起。

```bash
systemctl status blackflow      # 状态
journalctl -u blackflow -f      # 实时日志
```

### 换成 MySQL

SQLite 单文件、零运维，一个人用完全够。要多人同时写、或者你本来就想要 MySQL：

```bash
sudo apt install -y mysql-server
sudo mysql -e "CREATE DATABASE blackflow CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
               CREATE USER 'blackflow'@'localhost' IDENTIFIED BY '换成强密码';
               GRANT ALL ON blackflow.* TO 'blackflow'@'localhost';"

sudo /opt/blackflow/venv/bin/pip install pymysql cryptography
sudo nano /etc/blackflow/env      # 取消 BLACKFLOW_DB_URL 那行注释，填 mysql+pymysql://...
sudo -u blackflow /opt/blackflow/venv/bin/python /opt/blackflow/backend/init_db.py
sudo systemctl restart blackflow
```

迁移脚本的标识符引号已按方言处理（SQLite 用 `"x"`，MySQL 用 `` `x` ``），
新库直接建表即可；但 `RENAME COLUMN` 需要 **MySQL 8.0+**，5.7 跑不动。

---

## 路线 B+：容器（学校服务器 / 一人一端口）

如果目标不是自己的机器，而是课程那台共享服务器（每人数一个端口），
用 `outputs/docker/`：一个容器同时装静态站、API 和 SQLite，只暴露一个端口。

```bash
cd outputs/docker && cp .env.example .env && docker compose up -d --build
```

数据靠 `./data` 卷持久化（数据库、上传原图），密钥走环境变量。
细节见 `outputs/docker/README.md`。

和本目录（systemd 路线）的区别只在进程怎么托管，代码完全一样。

---

## 路线 C：公网 + HTTPS

要让外网访问（比如手机在外面用 4G 连），才需要这一步。

### HTTPS 到底是什么问题

不是「代码不支持」，而是**传输内容和身份认证**两件事：

1. **明文**：HTTP 下，账号密码、令牌在网络上是裸奔的。同一个 Wi-Fi 里抓包就能看到。
2. **浏览器会降级**：`getUserMedia`（摄像头）、`Clipboard`、Service Worker、
   部分 `fetch` 行为在非安全上下文里被禁用或受限。你现在用不到，但一加就卡住。
3. **混合内容**：如果页面是 HTTPS 而接口是 HTTP，浏览器直接拦掉请求。
4. **移动端**：Android 9+ 默认禁止明文 HTTP（`cleartextTrafficPermitted=false`），
   App 里连 `http://192.168.x.x:8000` 会被系统拒绝——这正是 Android 那边要处理的点。

所以「HTTPS 报错」通常不是证书语法，而是上面四种之一。

### 三种做法

| 做法 | 适用 | 代价 |
| --- | --- | --- |
| **自签证书** | 自己/小圈子，浏览器点一次「继续访问」 | 免费；每个设备都要手动信任，安卓 App 还要额外配置 |
| **Let's Encrypt** | 有域名、要给别人用 | 免费；需要域名 + 80 端口可达，90 天自动续期 |
| **内网穿透 / 隧道** | 家里宽带没公网 IP | Cloudflare Tunnel、frp、tailscale 之类；不用开端口 |

有域名就走这条：

```bash
sudo apt install -y certbot python3-certbot-nginx
sudo certbot --nginx -d blackflow.example.com
```

证书和续期 certbot 会自动处理，Nginx 配置见 `nginx-blackflow.conf`。

没域名、只想让手机信任自签证书：用 `mkcert` 生成本地 CA，
把 CA 装到手机里，再给服务签一张 `192.168.x.x` 的证书。
安卓 7.0+ 之后**用户装的 CA 默认不被 App 信任**（只对浏览器生效），
要在 App 里信任得在 `network_security_config.xml` 里显式声明，或者干脆用隧道方案。

---

## 一句话结论

- 只在自己电脑上用 → **路线 A，什么都不用改**
- 想手机/平板连、或长期挂着 → **路线 B**，HTTPS 可以先不做（内网）
- 要给外网用 → **路线 C**，且必须有域名或隧道

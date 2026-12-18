#!/usr/bin/env bash
# =============================================================================
# 黑流领航后端 · Linux 一键部署（Debian / Ubuntu）
# -----------------------------------------------------------------------------
# 用法（在本文件所在目录执行）：
#     sudo bash install.sh
#
# 它会做这些事：
#   1. 装 python3-venv（缺的话）
#   2. 把 backend 整个复制到 /opt/blackflow/backend
#   3. 建虚拟环境、装依赖
#   4. 首次运行建库（不建管理员，管理员单独跑，见输出提示）
#   5. 装 systemd 服务并启动
#
# 数据库默认用 SQLite（/opt/blackflow/backend/blackflow.db）。
# 要用 MySQL，先装好库并建表空间，然后改 /etc/blackflow/env 里的
# BLACKFLOW_DB_URL（见 env.example），再 systemctl restart blackflow。
# =============================================================================
set -euo pipefail

APP_DIR=/opt/blackflow
SRC_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"   # blackflow/
SERVICE_USER=${SERVICE_USER:-blackflow}

echo "== 1/5 依赖：python3-venv"
if ! python3 -c "import venv" 2>/dev/null; then
  apt-get update -qq
  apt-get install -y python3-venv python3-pip
fi

echo "== 2/5 复制文件到 $APP_DIR"
# 服务以独立系统用户运行，不给登录 shell
if ! id -u "$SERVICE_USER" >/dev/null 2>&1; then
  useradd --system --no-create-home --shell /usr/sbin/nologin "$SERVICE_USER"
fi
mkdir -p "$APP_DIR"
cp -r "$SRC_DIR/backend" "$APP_DIR/"
cp -r "$SRC_DIR/../web" "$APP_DIR/web"

echo "== 3/5 虚拟环境 + 依赖"
python3 -m venv "$APP_DIR/venv"
"$APP_DIR/venv/bin/pip" install -q --upgrade pip
"$APP_DIR/venv/bin/pip" install -q -r "$APP_DIR/backend/requirements.txt"
# 想用 MySQL 就把下面这行取消注释
# "$APP_DIR/venv/bin/pip" install -q pymysql cryptography

echo "== 4/5 建库"
cd "$APP_DIR/backend"
"$APP_DIR/venv/bin/python" init_db.py

echo "== 5/5 systemd 服务"
install -m 644 "$(dirname "${BASH_SOURCE[0]}")/blackflow.service" /etc/systemd/system/blackflow.service
mkdir -p /etc/blackflow
if [ ! -f /etc/blackflow/env ]; then
  install -m 600 "$(dirname "${BASH_SOURCE[0]}")/env.example" /etc/blackflow/env
  echo "   ! 已生成 /etc/blackflow/env，生产环境请改掉里面的密钥和 CORS"
fi
# 数据库和密钥文件要可写，其余只读
chown -R "$SERVICE_USER":"$SERVICE_USER" "$APP_DIR"
chmod -R u+rwX,go-rwx "$APP_DIR/backend"

systemctl daemon-reload
systemctl enable --now blackflow

echo
echo "============================================================"
echo " 服务已启动：http://<这台机器的IP>:8000/"
echo
echo " 还需要你做一步：建管理员（服务不会自动建）"
echo "   cd $APP_DIR/backend"
echo "   $APP_DIR/venv/bin/python init_db.py --admin 账号 密码"
echo "   systemctl restart blackflow"
echo
echo " 查看状态：systemctl status blackflow"
echo " 查看日志：journalctl -u blackflow -f"
echo "============================================================"

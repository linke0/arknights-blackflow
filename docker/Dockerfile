# 黑流领航 · 容器镜像
#
# 构建上下文是 outputs/（不是 backend/），因为 app.py 需要 ../web 才能托管静态站：
#   WEB_DIR = Path(__file__).parent.parent.parent / "web"
#   容器里 = /app/blackflow/backend/app.py → 三级上级 /app → /app/web
#
# 所以目录必须复制成这个样子：
#   /app/blackflow/backend/   ← 后端代码
#   /app/web/                 ← 网页产物
#
# 构建： cd outputs && docker build -f docker/Dockerfile -t blackstream:7.3 .

# 基础镜像。默认官方源；国内服务器拉不动 docker.io 时用构建参数覆盖：
#   docker build --build-arg BASE_IMAGE=dockerproxy.net/python:3.11-slim ...
# （学校服务器实测 registry-1.docker.io 直连超时，dockerproxy.net 可达）
ARG BASE_IMAGE=python:3.11-slim
FROM ${BASE_IMAGE}

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# 先单独装依赖，改代码时不会让这一层失效。
# 服务器走不动 PyPI 时，用 --build-arg PIP_INDEX=https://pypi.tuna.tsinghua.edu.cn/simple 换源
ARG PIP_INDEX=https://pypi.org/simple
COPY blackflow/backend/requirements.txt /app/blackflow/backend/requirements.txt
RUN pip install --index-url "$PIP_INDEX" -r /app/blackflow/backend/requirements.txt

COPY blackflow/backend /app/blackflow/backend
COPY web /app/web

# 数据目录由外部卷挂进来（数据库、密钥、上传的原图）
# 用非 root 跑，容器被攻破时影响面小一点
RUN useradd --system --uid 10001 --home /data app \
    && mkdir -p /data/uploads \
    && chown -R app:app /data

# 这三个是容器里必须改的默认值：
#   DB  → 挂载卷，重建容器数据还在
#   上传 → 同上
#   环境 → production，强制要求显式注入密钥与 CORS，避免「忘了配就上线」
ENV BLACKFLOW_ENV=production \
    BLACKFLOW_DB_URL=sqlite:////data/blackflow.db \
    BLACKFLOW_UPLOAD_DIR=/data/uploads

USER app
WORKDIR /app/blackflow/backend
EXPOSE 8000

# slim 镜像没有 curl，用 python 自带的东西探活
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD python -c "import urllib.request,sys;sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/api/health',timeout=3).status==200 else 1)"

CMD ["python", "-m", "uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8000"]

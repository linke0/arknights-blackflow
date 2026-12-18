"""应用入口：FastAPI 实例 + 路由注册 + 启动时建库 + 托管静态站。

启动：uvicorn app:app --reload
启动时自动 Base.metadata.create_all 建出 SQLite 库（25 张表）。

静态站托管（v7.3 新增）：
    把 ../web 挂在根路径上，前端和 API 同源。这样浏览器直接访问
    http://127.0.0.1:8000/ 就是完整网站，登录走真接口、Cookie/令牌不受跨域限制，
    也不用再维护一份 CORS 白名单。
    挂载写在所有 include_router 之后：FastAPI 按注册顺序匹配，/api/* 先命中路由，
    剩下的一律交给静态文件，不会把接口请求吃掉。
"""
import os
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.staticfiles import StaticFiles

from config import CORS_ORIGINS, ENV
from database import engine, SessionLocal
from models import init_db
from migrations import run_migrations
from routes import (health, auth, snapshots, routes_api, recognition,
                    corrections, lexicon, sandbox, runs, admin_model, tickets, sponsorship,
                    admin_users, community, social, admin_social, profile, support)

# 启动时建库
init_db(engine)
# 再补列/补索引：init_db 只建缺失的表，不会给已有表加字段。
# 放在启动时做，部署后不必再手动跑 init_db.py，容器与旧库都能自愈。
run_migrations(engine, note="app-startup")

# 顺手清一次「删了很久」的帖子和评论（默认 30 天）。
# 放启动时做：容器每次重启都会跑，频率刚好，也不会拖慢任何请求。
try:
    from trash_cleanup import purge_trashed, purge_old_audit
    with SessionLocal() as _db:
        _stat = purge_trashed(_db)
        _old_audit = purge_old_audit(_db)
    if _stat["posts"] or _stat["comments"]:
        print(f"  已清理回收站：{_stat['posts']} 帖 / {_stat['comments']} 评论")
    if _old_audit:
        print(f"  已清理过期审计：{_old_audit} 条")
except Exception as _e:      # 清理失败绝不能挡住启动
    print(f"  回收站清理跳过：{_e}")

# 生产环境关掉 /docs、/redoc、/openapi.json：
# 这些接口文档等于把管理端路径和参数结构直接交给扫描器。
_DOC_KW = {} if ENV != "production" else {"docs_url": None, "redoc_url": None, "openapi_url": None}

app = FastAPI(
    title="黑流领航 · 明日方舟集成战略智能路线规划站 API",
    version="0.1.0",
    description="「上传截图 → 识别 → 路线建议」核心链路后端（教学级骨架）",
    **_DOC_KW,
)

# 404：浏览器直接访问不存在的页面时给一张能看的页，而不是裸 JSON。
# API 请求（Accept 不含 text/html）仍返回 JSON，便于前端统一处理。
_NOT_FOUND_HTML = """<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>页面不存在 · 黑流领航</title>
<style>
  body{margin:0;background:#05080D;color:#DCE6E1;font-family:system-ui,-apple-system,"Segoe UI",sans-serif;
       display:flex;min-height:100vh;align-items:center;justify-content:center}
  .box{max-width:520px;padding:0 24px;text-align:center}
  .k{font-family:ui-monospace,monospace;font-size:11px;letter-spacing:.22em;color:#3E6B52}
  h1{font-size:26px;margin:14px 0 10px;font-weight:600}
  p{color:#7E9188;font-size:14px;line-height:1.8;margin:0}
  a{color:#3FE0C8;text-decoration:none}
  .links{margin-top:22px;font-size:13px}
</style></head>
<body><div class="box">
  <div class="k">404 / NOT FOUND</div>
  <h1>这个页面不存在</h1>
  <p>可能是链接打错了，或者内容已经被删除。</p>
  <div class="links"><a href="/index.html">回工作台</a> · <a href="/community.html">去广场</a></div>
</div></body></html>"""


@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(request: Request, exc: StarletteHTTPException):
    wants_html = "text/html" in (request.headers.get("accept") or "")
    if exc.status_code == 404 and wants_html:
        return HTMLResponse(_NOT_FOUND_HTML, status_code=404)
    detail = exc.detail if isinstance(exc.detail, (dict, list, str)) else str(exc.detail)
    return JSONResponse({"detail": detail}, status_code=exc.status_code,
                        headers=getattr(exc, "headers", None))


# ---------------------------------------------------------------- 安全响应头
# 这些头不能防住所有攻击，但能把「一次 XSS」限制成「一次 XSS」：
# 没有 nosniff，浏览器可能把 .png 当 HTML 执行；没有 frame-ancestors，
# 别人可以用 iframe 套住登录页做点击劫持；没有 CSP，注入的 <script src=外域> 能跑。
_CSP = (
    "default-src 'self'; "
    # 页面里有 role-boot 等内联脚本、大量内联样式，必须放行 inline，
    # 但外域脚本一律拒绝 —— 这是 XSS 之后「偷数据」最常用的一步。
    "script-src 'self' 'unsafe-inline'; "
    "style-src 'self' 'unsafe-inline'; "
    "img-src 'self' data: blob:; "
    "font-src 'self' data:; "
    "connect-src 'self'; "
    "object-src 'none'; "
    "base-uri 'self'; "
    "form-action 'self'; "
    "frame-ancestors 'none'"
)


@app.middleware("http")
async def security_headers(request: Request, call_next):
    resp = await call_next(request)
    h = resp.headers
    h.setdefault("X-Content-Type-Options", "nosniff")
    h.setdefault("X-Frame-Options", "DENY")
    h.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    h.setdefault("Permissions-Policy", "geolocation=(), microphone=(), camera=()")
    h.setdefault("Content-Security-Policy", _CSP)
    h.setdefault("Cross-Origin-Opener-Policy", "same-origin")
    # 去掉会泄露技术栈的默认头（MutableHeaders 没有 pop，只能 try/del；
    # uvicorn 在协议层还会再加一条 server，部署时用 --no-server-header 关）
    try:
        del h["server"]
    except KeyError:
        pass
    return resp


# CORS：允许前端 dev server 跨域
# CORS：只允许白名单来源（生产用 BLACKFLOW_CORS_ORIGINS 注入，不再用 "*"）
app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 压缩：app.css 20KB、auth.js 17KB，gzip 后约 1/4。
# 学校中转带宽是瓶颈时，这一步对首屏最有效。
app.add_middleware(GZipMiddleware, minimum_size=512)

# 注册路由
app.include_router(health.router)
app.include_router(auth.router)
app.include_router(snapshots.router)
app.include_router(routes_api.router)
app.include_router(recognition.router)
app.include_router(corrections.router)
app.include_router(lexicon.router)
app.include_router(sandbox.router)
app.include_router(runs.router)
app.include_router(admin_model.router)
app.include_router(tickets.router)
app.include_router(sponsorship.router)
app.include_router(admin_users.router)   # 用户管理（列表/改角色/启停/重置口令/删除）
app.include_router(community.router)     # 社区：帖子 / 评论
app.include_router(social.router)        # 好友 / 私聊
app.include_router(admin_social.router)  # 社区管理：审核 / 禁言
app.include_router(profile.router)       # 用户主页 / 通知 / 拉黑
app.include_router(support.router)       # AI 客服「米格鲁」：DeepSeek 流式对话


@app.get("/api")
def root():
    return {"service": "blackflow", "docs": "/docs", "health": "/api/health"}


# ---------------------------------------------------------------------------
# 静态站托管：必须放在最后。
# 根路径被 StaticFiles 占掉之后，未匹配的请求会返回 404 而不是 JSON，
# 所以把原来的 "/" 接口挪到了 "/api"。
# ---------------------------------------------------------------------------
WEB_DIR = Path(__file__).resolve().parent.parent.parent / "web"


class CachedStatic(StaticFiles):
    """静态资源加缓存头。

    分级策略（按「改完之后多久必须生效」来决定）：

    - HTML 一律 no-cache：页面刚改完就要能立刻看到，不能被浏览器缓存拖住
    - css / js 缓存 30 天：引用它们的 <link>/<script> 都带 ?v=<内容哈希>，
      内容一变哈希就变，URL 就是新的，不依赖缓存过期。这一条是导航提速的关键 ——
      原先只有 10 分钟，用户切几次页就要重新下载一遍样式和脚本
    - 图片 / 图标缓存 7 天：引用分散在脚本里，没法统一加版本号，留短一些做兜底
    """

    async def get_response(self, path, scope):
        resp = await super().get_response(path, scope)
        ctype = resp.headers.get("content-type", "")
        if "text/html" in ctype:
            resp.headers["Cache-Control"] = "no-cache"
        elif path.endswith((".css", ".js")):
            resp.headers["Cache-Control"] = "public, max-age=2592000"
        else:
            resp.headers["Cache-Control"] = "public, max-age=604800"
        return resp


# 社区图片：只暴露 uploads/posts，不暴露识别原图目录
from storage import UPLOAD_DIR                      # noqa: E402
MEDIA_DIR = os.path.join(UPLOAD_DIR, "posts")
os.makedirs(MEDIA_DIR, exist_ok=True)
app.mount("/media/posts", StaticFiles(directory=MEDIA_DIR), name="media-posts")

if WEB_DIR.is_dir():
    app.mount("/", CachedStatic(directory=str(WEB_DIR), html=True), name="web")

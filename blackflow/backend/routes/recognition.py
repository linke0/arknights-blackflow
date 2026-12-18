"""路由：识别任务（FR-U01）+ 原图上传（FR-U02）

v3.1 安全修正（自评审 C-02）：
- 上传与建任务**要求登录**（游客走本地模式，不落库，对应 B13）；
- 文件名只取 basename + UUID + 白名单扩展名，杜绝 `../` 路径穿越；
- 校验文件头 magic bytes（仅 PNG/JPEG/WebP），不信任 Content-Type；
- 任务查询严格按归属，不再对 `user_id IS NULL` 放行。
"""
import hashlib
import os
import uuid

from fastapi import APIRouter, Depends, Header, HTTPException, UploadFile, File, Request
from sqlalchemy import func
from sqlalchemy.orm import Session

from config import BASE_DIR
import config
from database import get_db
from deps import require_login
from models import RecognitionJob, RecognitionStatus, ImageAsset, User
from schemas import RecognitionJobOut
import ratelimit

router = APIRouter(prefix="/api", tags=["recognition"])

UPLOAD_DIR = os.path.join(BASE_DIR, "uploads")
MAX_IMAGE_BYTES = 20 * 1024 * 1024

# 允许的图片类型：magic bytes 前缀 → 扩展名
MAGIC = [
    (b"\x89PNG\r\n\x1a\n", ".png"),
    (b"\xff\xd8\xff", ".jpg"),
    (b"RIFF", ".webp"),  # 进一步校验第 8-12 字节
]


def _sniff_ext(head: bytes) -> str | None:
    for magic, ext in MAGIC:
        if head.startswith(magic):
            if ext == ".webp" and head[8:12] != b"WEBP":
                continue
            return ext
    return None


@router.post("/images", status_code=201)
async def upload_image(
    file: UploadFile = File(...),
    user: User = Depends(require_login),
    db: Session = Depends(get_db),
):
    """上传原图（FR-U02）。仅登录用户；游客请用本地识别模式（B13）。"""
    data = await file.read()
    if len(data) > MAX_IMAGE_BYTES:
        raise HTTPException(413, detail={"code": "IMAGE_TOO_LARGE", "message": "单图不得超过 20MB"})
    if not data:
        raise HTTPException(400, detail={"code": "EMPTY_FILE", "message": "文件为空"})

    ext = _sniff_ext(data[:16])
    if ext is None:
        raise HTTPException(415, detail={"code": "UNSUPPORTED_MEDIA",
                                         "message": "仅支持 PNG / JPEG / WebP"})

    # 配额（E4）：按用户累计体积限制，避免磁盘被写满
    used = db.query(func.coalesce(func.sum(ImageAsset.size_bytes), 0)).filter(
        ImageAsset.user_id == user.user_id).scalar() or 0
    quota = config.UPLOAD_QUOTA_MB * 1024 * 1024
    if used + len(data) > quota:
        raise HTTPException(413, detail={
            "code": "QUOTA_EXCEEDED",
            "message": f"上传空间不足：已用 {used // 1024 // 1024}MB / 上限 {config.UPLOAD_QUOTA_MB}MB",
        })

    sha = hashlib.sha256(data).hexdigest()
    exists = db.query(ImageAsset).filter(
        ImageAsset.sha256 == sha, ImageAsset.user_id == user.user_id).first()
    if exists:
        return {"image_asset_id": exists.image_asset_id, "sha256": sha, "reused": True}

    os.makedirs(UPLOAD_DIR, exist_ok=True)
    # 只用 UUID + 嗅探出的扩展名，完全丢弃客户端文件名（防路径穿越）
    name = f"{uuid.uuid4().hex}{ext}"
    with open(os.path.join(UPLOAD_DIR, name), "wb") as f:
        f.write(data)

    asset = ImageAsset(user_id=user.user_id, sha256=sha, storage_path=name,
                       size_bytes=len(data))
    db.add(asset)
    db.commit()
    db.refresh(asset)
    return {"image_asset_id": asset.image_asset_id, "sha256": sha, "reused": False}


@router.post("/recognition/jobs", response_model=RecognitionJobOut, status_code=202)
def create_job(
    request: Request,
    user: User = Depends(require_login),
    idempotency_key: str = Header(default="", alias="Idempotency-Key"),
    db: Session = Depends(get_db),
):
    """创建识别任务（FR-U01）。幂等键按「用户 + 接口 + 客户端键」作用域。限流 30/分钟/IP。"""
    ratelimit.limit_recognition(request)
    if not idempotency_key:
        raise HTTPException(400, detail={"code": "MISSING_IDEMPOTENCY_KEY", "message": "缺少幂等键"})

    scope = hashlib.sha256(f"{user.user_id}:recognition:{idempotency_key}".encode()).hexdigest()
    existing = db.query(RecognitionJob).filter(RecognitionJob.idempotency_key == scope).first()
    if existing:
        return existing

    # 识别服务尚未接入：明确返回 503，不再伪造一条「已完成但没有结果」的任务。
    # 规划页的截图识别走浏览器内的本地启发式（planner.js），不依赖这个接口。
    raise HTTPException(503, detail={
        "code": "RECOGNITION_UNAVAILABLE",
        "message": "云端截图识别服务尚未接入；请使用规划页内的本地截图识别",
    })


@router.get("/recognition/jobs/{job_id}", response_model=RecognitionJobOut)
def get_job(
    job_id: int,
    user: User = Depends(require_login),
    db: Session = Depends(get_db),
):
    """查询任务状态（FR-U01b）。严格按归属，任务必须属于当前用户。"""
    job = db.get(RecognitionJob, job_id)
    if job is None or job.user_id != user.user_id:
        raise HTTPException(404, detail={"code": "NOT_FOUND", "message": "任务不存在"})
    return job

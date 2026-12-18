"""路由：健康检查（前端联调用）"""
from fastapi import APIRouter

router = APIRouter(prefix="/api", tags=["health"])


@router.get("/health")
def health():
    """前端 Vue 空页面调这个接口验证前后端联调走通"""
    return {"status": "ok", "service": "blackflow-backend"}

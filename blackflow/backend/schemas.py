"""Pydantic 请求/响应模型：字段级校验，前后端契约不漂移"""
from typing import Optional, List
from pydantic import BaseModel, Field

from models import SnapshotStatus, RouteMode, RouteStatus, CorrectionStatus, SharePermission


# ---------- 用户 ----------
class UserCreate(BaseModel):
    """注册入参：不含 role（C-01：注册一律 player，管理员只能后台创建）。"""
    nickname: str = Field(..., min_length=1, max_length=64)
    password: str = Field(..., min_length=8, max_length=128)


class UserOut(BaseModel):
    user_id: int
    nickname: str
    role: str
    is_super: int = 0          # 1 = 超级管理员（能建号/删号/任免管理员）
    pro: bool = False          # 是否有 pro 权益（role 授予 OR 有效赞助记录）
    email: Optional[str] = None
    email_verified: bool = False

    class Config:
        from_attributes = True


# ---------- 局面 ----------
class SnapshotCreate(BaseModel):
    """显式保存结构化局面（不收原图、不收 raw_json）"""
    theme_version: str
    difficulty: Optional[int] = Field(None, ge=0, le=15)
    squad: Optional[str] = None
    region_id: Optional[int] = None
    target_hp: Optional[int] = None
    hope: Optional[int] = None
    originium: Optional[int] = None
    action_point: Optional[int] = None
    ending_progress_json: Optional[str] = None


class SnapshotFieldsPatch(BaseModel):
    """校正识别字段（FR-U06）：全部可选，只更新传入的字段。

    用 exclude_unset 区分「没传」与「传了 null」，避免 PATCH 误清空。
    """
    difficulty: Optional[int] = Field(None, ge=0, le=15)
    squad: Optional[str] = None
    region_id: Optional[int] = None
    target_hp: Optional[int] = None
    hope: Optional[int] = None
    originium: Optional[int] = None
    action_point: Optional[int] = None
    ending_progress_json: Optional[str] = None


class UserPrefPatch(BaseModel):
    """账户偏好（FR-U12）：本地模式默认值、默认目标模式等"""
    # 有上限：这个字段是客户端可写的裸字符串，不限长等于给了用户一个
    # 「往库里塞任意大文本」的入口。
    weight_pref_json: Optional[str] = Field(default=None, max_length=20000)


class SnapshotOut(BaseModel):
    snapshot_id: int
    status: SnapshotStatus
    theme_version: str
    difficulty: Optional[int]
    squad: Optional[str]
    target_hp: Optional[int]
    hope: Optional[int]
    originium: Optional[int]
    action_point: Optional[int]
    global_conf: Optional[float]

    class Config:
        from_attributes = True


# ---------- 识别 ----------
class RecognitionJobOut(BaseModel):
    job_id: int
    status: str
    snapshot_id: Optional[int]
    error_code: Optional[str]


# ---------- 路线 ----------
class RouteRecommendIn(BaseModel):
    mode: RouteMode
    weights: Optional[str] = None  # JSON 字符串，自定义权重仅 pro


class RouteStepOut(BaseModel):
    step_index: int
    node_id: Optional[int]
    action_point_cost: int
    expected_gain_low: Optional[float]
    expected_gain_high: Optional[float]
    fail_probability: Optional[float]
    gain_note: Optional[str]

    class Config:
        from_attributes = True


class RouteOut(BaseModel):
    route_id: int
    mode: RouteMode
    rank: Optional[int]
    score: Optional[float]
    explanation: Optional[str]
    risk_note: Optional[str]
    status: RouteStatus
    is_edited: int
    is_favorited: int
    steps: List[RouteStepOut] = []   # P-19：步骤必须能出口，前端才能画瀑布图

    class Config:
        from_attributes = True


# ---------- 纠错 ----------
class CorrectionCreate(BaseModel):
    field_path: str
    old_value: str
    new_value: str


class CorrectionReviewIn(BaseModel):
    approve: bool
    review_note: Optional[str] = None


class ShareIn(BaseModel):
    to_user_id: int
    permission: SharePermission = SharePermission.VIEW


# ---------- 图导入（决策引擎输入） ----------
class GraphNodeIn(BaseModel):
    key: str = Field(..., description="客户端临时 key，用于连线引用")
    node_type: str
    state: str = "unexplored"          # explored / unexplored
    marker_type: Optional[str] = None
    pos_x: float = 0.0
    pos_y: float = 0.0
    conf: float = 0.9


class GraphEdgeIn(BaseModel):
    from_key: str
    to_key: str


class GraphIn(BaseModel):
    nodes: List[GraphNodeIn] = Field(..., min_length=1)
    edges: List[GraphEdgeIn] = []
    current_key: Optional[str] = None   # 玩家当前所在节点


# ---------- 对局 ----------
class RunCreate(BaseModel):
    pass


class ModelVersionIn(BaseModel):
    name: str
    kind: str = "recognition"
    gray_ratio: float = Field(0.0, ge=0.0, le=1.0)
    is_active: int = 0
    note: Optional[str] = None


class ModelVersionPatch(BaseModel):
    gray_ratio: Optional[float] = Field(None, ge=0.0, le=1.0)
    is_active: Optional[int] = None
    note: Optional[str] = None


# ---------- 通用 ----------
class ErrorOut(BaseModel):
    code: str
    message: str
    detail: Optional[str] = None

"""模型层：SQLAlchemy ORM。

对应 PRD 第四章「数据字段草案」的核心表。设计要点：
1. 状态/模式字段用 enum.Enum 定义，不写裸字符串（任务书硬性要求）；
2. 外键一律 ForeignKey 声明；
3. 地图必须建模为「图」：node 存节点，node_edge 存连接边，而非把可达列表塞进 node。
"""
import enum
import datetime

from sqlalchemy import (
    Column, Integer, String, Float, Text, DateTime, ForeignKey,
    Enum, UniqueConstraint, CheckConstraint, Index, text,
)

from timeutil import utcnow
from sqlalchemy.orm import declarative_base, relationship

Base = declarative_base()


def enum_col(enum_cls, **kw):
    """枚举列：DB 存 .value（小写稳定代码），而不是成员名。

    自评审 C-04：SQLAlchemy Enum 默认存成员名（PENDING/USED），
    与 PRD「状态存英文小写代码」相反，导致按 'pending' 过滤查不到。
    """
    return Enum(enum_cls, values_callable=lambda x: [e.value for e in x], **kw)


# ---------- 枚举（英文枚举，前端展示层再翻译成中文） ----------
class SnapshotStatus(str, enum.Enum):
    """局面状态机（PRD 第五章）"""
    PENDING = "pending"            # 待识别
    RECOGNIZING = "recognizing"    # 识别中
    RECOGNIZED = "recognized"      # 已识别（可校正）
    FAILED = "failed"              # 识别失败（部分字段未识别，可人工补齐）
    CONFIRMED = "confirmed"        # 已确认
    USED = "used"                  # 已用于决策


class RouteMode(str, enum.Enum):
    """路线目标模式（PRD P2）"""
    SAFE_CLEAR = "safe_clear"            # 稳健通关
    EFFICIENT_SCORE = "efficient_score"  # 效率冲分
    ENDING_CHASE = "ending_chase"        # 追结局
    SPEEDRUN = "speedrun"                # 速通
    CUSTOM = "custom"                    # 自定义


class RouteStatus(str, enum.Enum):
    """路线状态（PRD 第五章 Route 状态机）"""
    GENERATED = "generated"
    DISPLAYED = "displayed"
    CHOSEN = "chosen"
    IGNORED = "ignored"
    REVIEWED = "reviewed"


class CorrectionStatus(str, enum.Enum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"


class RecognitionStatus(str, enum.Enum):
    PENDING = "pending"
    PROCESSING = "processing"
    DONE = "done"
    FAILED = "failed"


class TicketStatus(str, enum.Enum):
    """招募券状态（凭证模型）"""
    UNUSED = "unused"
    USED = "used"
    EXPIRED = "expired"


class SharePermission(str, enum.Enum):
    """沙盘分享权限"""
    VIEW = "view"
    EDIT = "edit"


class LoadoutEntityType(str, enum.Enum):
    """编队预设成员类型（多态引用，见 13.4）"""
    OPERATOR = "operator"
    RELIC_VARIANT = "relic_variant"
    PART = "part"


# ---------- 用户与偏好 ----------
class User(Base):
    __tablename__ = "user"
    user_id = Column(Integer, primary_key=True, autoincrement=True)
    nickname = Column(String(64), nullable=False, unique=True)
    password_hash = Column(String(255), nullable=False, default="")
    role = Column(String(16), default="player")   # player / pro / admin，仅后台可授予
    # 超级管理员标记（在 role=admin 的基础上再高一档）。
    # 为什么不用 role="super"：全站有几十处 role == "admin" 判断，
    # 加一个新角色值会漏改；加一个布尔标记则所有既有 admin 判断都继续生效。
    # 用 Integer 而非 Boolean：SQLite 的 ADD COLUMN 需要字面默认值（DEFAULT 0）。
    is_super = Column(Integer, nullable=False, default=0)
    token_version = Column(Integer, default=0, nullable=False)  # 登出/改密时 +1，旧令牌立即失效
    # 启用状态：1=正常 0=禁用。用 Integer 而不是 Boolean：SQLite 的
    # ALTER TABLE ADD COLUMN 需要字面默认值（DEFAULT 1），Boolean 会生成 DEFAULT True。
    # 禁用后：登录被拒，已签发令牌立即失效（get_user_id 视作游客）。
    is_active = Column(Integer, nullable=False, default=1)
    # 最后一次登录成功的时间（UTC）。只记录成功登录，失败尝试不写，
    # 避免被用来看「这个昵称存不存在」。
    last_login_at = Column(DateTime, nullable=True)
    # 禁言到期时间：NULL 或已过期 = 不禁言。发帖/评论/私聊前统一校验。
    muted_until = Column(DateTime, nullable=True)
    weight_pref_json = Column(Text)               # 自定义权重偏好（JSON，仅 pro 使用）
    # 邮箱（自助找回密码用）：可空；仅验证过的邮箱才允许发重置链接。
    # 不存明文验证码/令牌，验证码哈希与重置令牌都在独立表里。
    email = Column(String(254), nullable=True, index=True)
    email_verified_at = Column(DateTime, nullable=True)
    create_time = Column(DateTime, default=utcnow)
    update_time = Column(DateTime, default=utcnow,
                         onupdate=utcnow)


# ---------- 词条域（供决策引擎输入，管理员 A1 维护） ----------
class Region(Base):
    __tablename__ = "region"
    region_id = Column(Integer, primary_key=True, autoincrement=True)
    layer = Column(Integer)                       # 层级 1-6，隐藏层另计
    name = Column(String(64))
    action_points_base = Column(Integer)          # 行动力基础配给
    update_time = Column(DateTime, default=utcnow,
                         onupdate=utcnow)


class Operator(Base):
    __tablename__ = "operator"
    operator_id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(64))
    profession = Column(String(32))               # 近卫/术师/重装/医疗/狙击/先锋/特种/辅助
    rarity = Column(Integer)                      # 星级 1-6
    is_temp_only = Column(Integer, default=0)
    theme_version = Column(String(32))
    update_time = Column(DateTime, default=utcnow,
                         onupdate=utcnow)


class Relic(Base):
    __tablename__ = "relic"
    relic_id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(64))
    effect_text = Column(Text)
    tags = Column(String(255))
    theme_version = Column(String(32))
    update_time = Column(DateTime, default=utcnow,
                         onupdate=utcnow)


# ---------- 对局域 ----------
class Snapshot(Base):
    """局面快照：一次识别结果的结构化字段落库"""
    __tablename__ = "snapshot"
    snapshot_id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("user.user_id"), nullable=False)  # 游客不落库，落库必属登录用户
    status = Column(enum_col(SnapshotStatus), default=SnapshotStatus.PENDING, index=True)
    theme_version = Column(String(32))
    difficulty = Column(Integer)                  # 保密等级 0-15
    squad = Column(String(32))
    region_id = Column(Integer, ForeignKey("region.region_id"), nullable=True)
    target_hp = Column(Integer)
    hope = Column(Integer)
    originium = Column(Integer)
    action_point = Column(Integer)              # 行动力（PRD 4.3 命名）
    ending_progress_json = Column(Text)           # 结局条件链进度（JSON）
    global_conf = Column(Float)                   # 整体置信度（字段级加权平均）
    current_node_id = Column(Integer, nullable=True)  # 玩家当前所在节点（决策起点，PRD 4.3）
    deleted_at = Column(DateTime, nullable=True)      # 软删除（B21），非空即已删
    content_hash = Column(String(64), nullable=True, index=True)  # 保存幂等指纹（B04）
    is_sandbox = Column(Integer, default=0)       # 沙盘局面不计入统计/训练
    create_time = Column(DateTime, default=utcnow)

    # 同一用户、同一内容只允许一条（B04 幂等）。历史数据 content_hash 为 NULL 不受约束。
    __table_args__ = (UniqueConstraint("user_id", "content_hash", name="uq_snapshot_content"),)

    nodes = relationship("Node", backref="snapshot", cascade="all, delete-orphan")
    edges = relationship("NodeEdge", backref="snapshot", cascade="all, delete-orphan")
    routes = relationship("Route", backref="snapshot", cascade="all, delete-orphan")


# ---------- 对局记录（FR-U11b 数据源） ----------
class RunStatus(str, enum.Enum):
    ACTIVE = "active"
    SETTLED = "settled"
    ABANDONED = "abandoned"


class Run(Base):
    """一局探索（PRD 5 章 Run 状态机落点）"""
    __tablename__ = "run"
    run_id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("user.user_id"), index=True)
    status = Column(enum_col(RunStatus), default=RunStatus.ACTIVE, index=True)
    outcome_layer = Column(Integer, nullable=True)   # 最终通过层数
    outcome_score = Column(Integer, nullable=True)   # 最终得分
    outcome_ending = Column(String(64), nullable=True)
    create_time = Column(DateTime, default=utcnow)
    update_time = Column(DateTime, default=utcnow,
                         onupdate=utcnow)


class RunSnapshot(Base):
    """对局-快照关联（一局多个快照，按 order_seq 排序）"""
    __tablename__ = "run_snapshot"
    run_snapshot_id = Column(Integer, primary_key=True, autoincrement=True)
    run_id = Column(Integer, ForeignKey("run.run_id"), index=True)
    snapshot_id = Column(Integer, ForeignKey("snapshot.snapshot_id"), index=True)
    order_seq = Column(Integer)                      # 本局内第几帧
    __table_args__ = (
        UniqueConstraint("run_id", "snapshot_id", name="uq_run_snapshot"),
        UniqueConstraint("run_id", "order_seq", name="uq_run_order"),
    )


class ModelVersion(Base):
    """识别/决策模型版本 + 灰度比例（FR-M03 / PRD B07、B29）"""
    __tablename__ = "model_version"
    model_version_id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(64), unique=True)           # 如 rec-v1 / rec-v2
    kind = Column(String(16), default="recognition")  # recognition / decision
    gray_ratio = Column(Float, default=0.0)          # 灰度比例 0–1
    is_active = Column(Integer, default=0)
    note = Column(String(255), nullable=True)
    create_time = Column(DateTime, default=utcnow)
    update_time = Column(DateTime, default=utcnow,
                         onupdate=utcnow)


class Node(Base):
    """地图节点（PRD 4.3）"""
    __tablename__ = "node"
    node_id = Column(Integer, primary_key=True, autoincrement=True)
    snapshot_id = Column(Integer, ForeignKey("snapshot.snapshot_id"), index=True)
    node_type = Column(String(32), index=True)    # 有界取值见 PRD 4.2
    state = Column(String(16), default="unexplored")  # explored / unexplored
    marker_type = Column(String(32), nullable=True)
    pos_x = Column(Float)                         # 相对坐标 0-1
    pos_y = Column(Float)
    conf = Column(Float)                          # 识别置信度


class NodeEdge(Base):
    """节点连接边：地图是图（节点+边），边是一等公民"""
    __tablename__ = "node_edge"
    edge_id = Column(Integer, primary_key=True, autoincrement=True)
    snapshot_id = Column(Integer, ForeignKey("snapshot.snapshot_id"), index=True)
    from_node_id = Column(Integer, ForeignKey("node.node_id"))
    to_node_id = Column(Integer, ForeignKey("node.node_id"))
    __table_args__ = (
        UniqueConstraint("snapshot_id", "from_node_id", "to_node_id", name="uq_edge"),
    )


class Route(Base):
    """推荐路线（PRD 4.3）"""
    __tablename__ = "route"
    route_id = Column(Integer, primary_key=True, autoincrement=True)
    snapshot_id = Column(Integer, ForeignKey("snapshot.snapshot_id"), index=True)
    user_id = Column(Integer, ForeignKey("user.user_id"), nullable=False, index=True)
    mode = Column(enum_col(RouteMode))
    rank = Column(Integer)                        # Top-3 排名 1-3
    score = Column(Float)                         # 路线评分
    explanation = Column(Text)                    # 首选理由
    risk_note = Column(Text)                      # 风险预警
    weight_json = Column(Text)                    # 生效权重
    weight_hash = Column(String(64), index=True)  # 路线缓存指纹（B06）
    status = Column(enum_col(RouteStatus), default=RouteStatus.GENERATED)
    is_edited = Column(Integer, default=0)        # 0 引擎原版 / 1 用户改过
    is_favorited = Column(Integer, default=0)
    parent_route_id = Column(Integer, ForeignKey("route.route_id"), nullable=True)
    create_time = Column(DateTime, default=utcnow)

    steps = relationship("RouteStep", backref="route", cascade="all, delete-orphan")


class RouteStep(Base):
    """路线步骤：每步独立落库（行动力消耗/收益区间/失败概率）"""
    __tablename__ = "route_step"
    route_step_id = Column(Integer, primary_key=True, autoincrement=True)
    route_id = Column(Integer, ForeignKey("route.route_id"), index=True)
    node_id = Column(Integer, ForeignKey("node.node_id"), nullable=True)
    step_index = Column(Integer)                  # 路线内第几步（PRD 4.3）
    action_point_cost = Column(Integer)           # 每步行动力消耗
    expected_gain_low = Column(Float)             # 预期收益区间下界
    expected_gain_high = Column(Float)
    fail_probability = Column(Float)              # 失败概率
    gain_note = Column(String(255))               # 触发条件


# ---------- 识别域 ----------
class ImageAsset(Base):
    """原图（仅云端模式，登录用户持久 / 游客短期）"""
    __tablename__ = "image_asset"
    image_asset_id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("user.user_id"), nullable=True)
    sha256 = Column(String(64), index=True)
    storage_path = Column(String(255))
    size_bytes = Column(Integer, default=0)
    create_time = Column(DateTime, default=utcnow)


class RecognitionJob(Base):
    """识别任务（异步，幂等键作用域见 PRD B03）"""
    __tablename__ = "recognition_job"
    job_id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("user.user_id"), nullable=True)
    idempotency_key = Column(String(128), unique=True, index=True)
    status = Column(enum_col(RecognitionStatus), default=RecognitionStatus.PENDING, index=True)
    image_asset_id = Column(Integer, ForeignKey("image_asset.image_asset_id"), nullable=True)
    snapshot_id = Column(Integer, ForeignKey("snapshot.snapshot_id"), nullable=True)
    error_code = Column(String(64), nullable=True)
    create_time = Column(DateTime, default=utcnow)


class FieldConfidence(Base):
    """字段级置信度（PRD P1 置信度分级落点）"""
    __tablename__ = "field_confidence"
    field_conf_id = Column(Integer, primary_key=True, autoincrement=True)
    snapshot_id = Column(Integer, ForeignKey("snapshot.snapshot_id"), index=True)
    # 定位到「哪个对象的哪个字段」：subject 可以是 node / operand / resource 等
    subject_type = Column(String(32), nullable=True)   # node / operator / relic / resource
    subject_id = Column(Integer, nullable=True)        # 对应对象的 id（node_id 等）
    field_path = Column(String(64))                    # 如 action_point / target_hp
    value_json = Column(Text, nullable=True)           # 识别出的原始值（JSON）
    conf = Column(Float)
    __table_args__ = (
        UniqueConstraint("snapshot_id", "subject_type", "subject_id", "field_path",
                         name="uq_field_conf"),
    )


# ---------- 纠错与运维 ----------
class Correction(Base):
    __tablename__ = "correction"
    correction_id = Column(Integer, primary_key=True, autoincrement=True)
    snapshot_id = Column(Integer, ForeignKey("snapshot.snapshot_id"), index=True)
    field_path = Column(String(64))
    old_value = Column(String(255))
    new_value = Column(String(255))
    status = Column(enum_col(CorrectionStatus), default=CorrectionStatus.PENDING, index=True)
    review_note = Column(String(255), nullable=True)
    reviewer_id = Column(Integer, ForeignKey("user.user_id"), nullable=True)
    create_time = Column(DateTime, default=utcnow)
    review_time = Column(DateTime, nullable=True)


class AdminAuditLog(Base):
    """管理员写操作审计（PRD B29）"""
    __tablename__ = "admin_audit_log"
    log_id = Column(Integer, primary_key=True, autoincrement=True)
    admin_user_id = Column(Integer, ForeignKey("user.user_id"), nullable=True)
    action = Column(String(64))
    target_table = Column(String(64))
    target_id = Column(String(64))
    detail_json = Column(Text)
    create_time = Column(DateTime, default=utcnow)


# ============================================================
# 改表实战新增（对应《数据库设计改表实战》6 个需求，PRD 十三章）
# ============================================================

# 需求①：藏品支持「星级/稀有度变体」
# 决策：拆子表 relic_variant（一对多）。同藏品可有多个稀有度，不同稀有度数值不同。
class RelicVariant(Base):
    """藏品变体：同藏品不同稀有度。快照持有的是「变体」而非「藏品基础」。"""
    __tablename__ = "relic_variant"
    variant_id = Column(Integer, primary_key=True, autoincrement=True)
    relic_id = Column(Integer, ForeignKey("relic.relic_id"), index=True)
    rarity = Column(Integer)                      # 稀有度等级
    effect_text = Column(Text)                    # 该变体的具体效果数值
    update_time = Column(DateTime, default=utcnow,
                         onupdate=utcnow)
    __table_args__ = (
        UniqueConstraint("relic_id", "rarity", name="uq_relic_variant"),
        CheckConstraint("rarity >= 1 AND rarity <= 6", name="ck_variant_rarity"),
    )


class SnapshotRelicHolding(Base):
    """局面持有的藏品「变体」（不是藏品基础）。

    这是需求①的必答点落地：快照记录的是具体变体（稀有度 3、攻击+15%），
    因为决策引擎算战力增益依赖变体数值，而非藏品名。
    """
    __tablename__ = "snapshot_relic_holding"
    holding_id = Column(Integer, primary_key=True, autoincrement=True)
    snapshot_id = Column(Integer, ForeignKey("snapshot.snapshot_id"), index=True)
    variant_id = Column(Integer, ForeignKey("relic_variant.variant_id"))
    quantity = Column(Integer, default=1)
    __table_args__ = (
        UniqueConstraint("snapshot_id", "variant_id", name="uq_holding"),
        CheckConstraint("quantity >= 1", name="ck_holding_qty"),
    )


# 需求②：识别任务记录「重试历史」
# 决策：加明细表 recognition_attempt。老板问「识别失败了几次、每次耗时多少」查得出来。
class RecognitionAttempt(Base):
    """识别尝试记录：一次识别任务可能重试多次，每次尝试独立一行。"""
    __tablename__ = "recognition_attempt"
    attempt_id = Column(Integer, primary_key=True, autoincrement=True)
    job_id = Column(Integer, ForeignKey("recognition_job.job_id"), index=True)
    attempt_no = Column(Integer)                  # 第几次尝试（1 起）
    status = Column(enum_col(RecognitionStatus), default=RecognitionStatus.PENDING)
    error_code = Column(String(64), nullable=True)
    cost_ms = Column(Integer, nullable=True)      # 本次耗时（毫秒）
    create_time = Column(DateTime, default=utcnow)
    # 同一任务的第 N 次尝试只能有一行，否则"重试了几次"会重复计数
    __table_args__ = (UniqueConstraint("job_id", "attempt_no", name="uq_attempt_no"),)


# 需求③：高级玩家「会员等级 + 积分」
# 决策：独立 vip 表（0..1 关系）。普通用户无 vip 记录，查「所有 VIP」直接查 vip 表，
#      避免在 user 表加可空字段导致空值污染 + 查询要过滤 is_vip。
class Sponsorship(Base):
    """赞助者记录：**一次性赞助本站即获得 pro 能力，不按订阅续费、不自动到期**。

    设计要点（v3.3）：
    - `source` 区分「有偿赞助」与「后台赠送」，便于审计权限来源；
    - `revoked_at` 非空即撤销（退款/违规），撤销后立即失去 pro 能力；
    - `expire_time` 在赞助制下留空（永久），改订阅制时再用。
    """
    __tablename__ = "sponsorship"
    vip_id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("user.user_id"), unique=True)  # 一人一条
    level = Column(Integer, default=1)            # 会员等级
    points = Column(Integer, default=0)           # 积分
    source = Column(String(16), default="sponsorship")  # sponsorship / admin_grant
    revoked_at = Column(DateTime, nullable=True)        # 非空=已撤销
    expire_time = Column(DateTime, nullable=True)       # 赞助制下留空（永久有效）
    create_time = Column(DateTime, default=utcnow)
    __table_args__ = (
        CheckConstraint("level >= 1", name="ck_vip_level"),
        CheckConstraint("points >= 0", name="ck_vip_points"),
    )


# 需求④：藏品组合 / 编队预设（复用「明细表」模式）
# 决策：loadout_preset（主）+ loadout_item（明细）。预设本身是「组合实体」，
#      内容可改，明细表模式与 route→route_step 同构。
class LoadoutPreset(Base):
    """编队/藏品组合预设：套餐本身也是「组合」，主表存套餐元信息。"""
    __tablename__ = "loadout_preset"
    preset_id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("user.user_id"), index=True)
    name = Column(String(64))
    description = Column(String(255), nullable=True)
    create_time = Column(DateTime, default=utcnow)


class LoadoutItem(Base):
    """预设明细：套餐内容可改，明细单独表（同 route_step / order_item 模式）。"""
    __tablename__ = "loadout_item"
    item_id = Column(Integer, primary_key=True, autoincrement=True)
    preset_id = Column(Integer, ForeignKey("loadout_preset.preset_id"), index=True)
    entity_type = Column(enum_col(LoadoutEntityType))  # 有界取值，不再裸字符串
    entity_id = Column(Integer)                    # 指向对应实体的 id（多态，无外键）
    quantity = Column(Integer, default=1)
    # 多态引用无法建单外键，改为：类型枚举收口 + 数量正数 + 同预设同成员唯一
    __table_args__ = (
        CheckConstraint("quantity >= 1", name="ck_loadout_qty"),
        UniqueConstraint("preset_id", "entity_type", "entity_id", name="uq_loadout_member"),
    )


# 需求⑤：招募券「库存 vs 凭证」二选一
# 决策：选「凭证」模型（每个用户各持有几张），因为招募券是发给个人、用完作废的个人资产，
#      不是全局库存。若选「库存」模型（全局发 100 张用完即止）则并发扣减需条件更新。
#      这里明确选凭证，但保留 user_id 索引以支持「查某用户持有券」。
class RecruitmentTicket(Base):
    """招募券（凭证模型）：每张券归属一个用户，用完作废，不是全局库存。"""
    __tablename__ = "recruitment_ticket"
    ticket_id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("user.user_id"), index=True)
    campaign_id = Column(Integer, nullable=True)   # 所属发券活动（NULL=系统赠送）
    status = Column(enum_col(TicketStatus), default=TicketStatus.UNUSED, index=True)
    used_snapshot_id = Column(Integer, ForeignKey("snapshot.snapshot_id"), nullable=True)
    expire_time = Column(DateTime, nullable=True)
    create_time = Column(DateTime, default=utcnow)
    # 已用必须关联快照；未用不得带快照。防止状态与核销记录脱节。
    __table_args__ = (
        CheckConstraint(
            "(status = 'used' AND used_snapshot_id IS NOT NULL) "
            "OR (status <> 'used' AND used_snapshot_id IS NULL)",
            name="ck_ticket_status_snapshot",
        ),
        # 同一活动每人限领 1 张：partial unique index（campaign_id 为 NULL 时不约束）
        Index("uq_ticket_campaign", "user_id", "campaign_id", unique=True,
              sqlite_where=text("campaign_id IS NOT NULL")),
    )


# 需求⑥：沙盘局面「分享 / 协作」（付款人≠下单人的翻版：创建者≠使用者）
# 决策：加中间表 snapshot_share，记录创建者把局面分享给谁、给什么权限。
#      关键：谁能看到、谁能改、数据归属如何，都要落到这张表。
class SnapshotShare(Base):
    """沙盘/局面分享：创建者（owner）分享给他人，权限可控，退款/归属可追溯。"""
    __tablename__ = "snapshot_share"
    share_id = Column(Integer, primary_key=True, autoincrement=True)
    snapshot_id = Column(Integer, ForeignKey("snapshot.snapshot_id"), index=True)
    from_user_id = Column(Integer, ForeignKey("user.user_id"))  # 分享者
    to_user_id = Column(Integer, ForeignKey("user.user_id"))    # 被分享者
    permission = Column(enum_col(SharePermission), default=SharePermission.VIEW)
    create_time = Column(DateTime, default=utcnow)
    __table_args__ = (
        UniqueConstraint("snapshot_id", "to_user_id", name="uq_share"),
        CheckConstraint("from_user_id <> to_user_id", name="ck_share_not_self"),
    )


# ============================================================
# 社区：帖子 / 评论 / 好友 / 私聊
# ============================================================

class Post(Base):
    """版区帖子。先发后审：默认 published，管理员可改 hidden/rejected。

    图片只存**相对路径**（如 posts/202611/xxx.jpg），实际文件在 uploads 卷里，
    这样换域名/搬迁只要拷一个目录，不用改库。
    """
    __tablename__ = "post"
    post_id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("user.user_id"), nullable=False, index=True)
    content = Column(Text, nullable=False)
    image_path = Column(String(255), nullable=True)
    status = Column(String(16), nullable=False, default="published")  # published/hidden/rejected/deleted
    reject_reason = Column(String(255), nullable=True)
    # 回收站：删除只打标记，不真删。deleted_at 非空即视为在回收站里。
    # 单独存时间而不是只靠 status，是为了按时间排序、以及以后按天数自动清理。
    deleted_at = Column(DateTime, nullable=True)
    deleted_by = Column(Integer, nullable=True)       # 谁删的：作者本人或管理员
    # 申诉：帖子被管理员删掉后，作者可以申请恢复。none/pending/approved/rejected。
    # 用 nullable + 应用层默认值，避免 SQLite 补列时因 DEFAULT 字符串出问题。
    appeal_status = Column(String(16), nullable=True)
    appeal_reason = Column(String(500), nullable=True)
    appeal_time = Column(DateTime, nullable=True)
    comment_count = Column(Integer, nullable=False, default=0)        # 冗余计数，列表页免 count(*)
    create_time = Column(DateTime, default=utcnow)
    update_time = Column(DateTime, default=utcnow, onupdate=utcnow)


class Comment(Base):
    """帖子评论。不做二级回复（一层足够，避免无限嵌套与分页地狱）。"""
    __tablename__ = "comment"
    comment_id = Column(Integer, primary_key=True, autoincrement=True)
    post_id = Column(Integer, ForeignKey("post.post_id"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("user.user_id"), nullable=False, index=True)
    content = Column(Text, nullable=False)
    status = Column(String(16), nullable=False, default="published")  # published/hidden/deleted
    # 回收站标记，语义同 Post.deleted_at
    deleted_at = Column(DateTime, nullable=True)
    deleted_by = Column(Integer, nullable=True)
    create_time = Column(DateTime, default=utcnow)


class ProCode(Base):
    """赞助兑换码：**一码一用**。

    为什么要有这张表：之前兑换码只比对环境变量里的固定字符串，
    同一个码给多少人都行。用户以为是「一人一码」，实际是「一个万能码」，
    码一旦外流就全都白嫖。这里记下谁用过，第二次直接拒绝。

    码本身由超管在后台生成（随机串），不再写死在环境变量里。
    """
    __tablename__ = "pro_code"
    code_id = Column(Integer, primary_key=True, autoincrement=True)
    code = Column(String(64), nullable=False, unique=True, index=True)
    used_by = Column(Integer, nullable=True)      # 使用者 user_id；NULL = 未使用
    used_at = Column(DateTime, nullable=True)
    note = Column(String(128), nullable=True)     # 备注（比如发给谁了）
    create_time = Column(DateTime, default=utcnow)


class PostReport(Base):
    """帖子举报。用户看到违规内容可以举手，管理员在内容管理页处理。"""
    __tablename__ = "post_report"
    report_id = Column(Integer, primary_key=True, autoincrement=True)
    post_id = Column(Integer, ForeignKey("post.post_id"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("user.user_id"), nullable=False, index=True)
    reason = Column(String(300), nullable=False)
    status = Column(String(16), nullable=False, default="new")   # new / handled
    create_time = Column(DateTime, default=utcnow)


class Friendship(Base):
    """好友关系。一行代表一条边，status=pending 表示 A 申请了 B。

    accepted 之后仍只存一条（user_id=发起方），查询时双向 or 匹配，
    避免「双方各存一行然后不一致」这种经典坑。
    """
    __tablename__ = "friendship"
    friendship_id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("user.user_id"), nullable=False, index=True)
    friend_id = Column(Integer, ForeignKey("user.user_id"), nullable=False, index=True)
    status = Column(String(16), nullable=False, default="pending")   # pending/accepted/rejected
    create_time = Column(DateTime, default=utcnow)
    update_time = Column(DateTime, default=utcnow, onupdate=utcnow)
    __table_args__ = (
        UniqueConstraint("user_id", "friend_id", name="uq_friendship_pair"),
        CheckConstraint("user_id <> friend_id", name="ck_friendship_not_self"),
    )


class Message(Base):
    """私聊消息。read_at 为空 = 未读，未读数直接 count，不需要额外的会话表。"""
    __tablename__ = "message"
    message_id = Column(Integer, primary_key=True, autoincrement=True)
    from_user_id = Column(Integer, ForeignKey("user.user_id"), nullable=False, index=True)
    to_user_id = Column(Integer, ForeignKey("user.user_id"), nullable=False, index=True)
    content = Column(Text, nullable=False)
    read_at = Column(DateTime, nullable=True)
    # 撤回：非空即视为已撤回，双方都不再显示（不做「已撤回」占位，
    # 私聊里留一个空壳反而让人反复追问「你撤了什么」）
    deleted_at = Column(DateTime, nullable=True)
    create_time = Column(DateTime, default=utcnow)


class Notification(Base):
    """站内通知：有人评论我、加我好友、我的申诉有结果时，落到这里。

    为什么把文案也存下来：通知是「当时发生了什么」的快照，
    帖子后来被删了、用户改名了，历史通知不该跟着变形或 500。
    """
    __tablename__ = "notification"
    notification_id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("user.user_id"), nullable=False, index=True)  # 接收者
    type = Column(String(24), nullable=False)     # comment / friend_request / friend_accept / appeal / post_removed
    ref_id = Column(Integer, nullable=True)       # 关联对象（帖子/申请/用户）
    text = Column(String(200), nullable=False)    # 展示文案快照
    read_at = Column(DateTime, nullable=True)
    create_time = Column(DateTime, default=utcnow)


class Block(Base):
    """拉黑：blocker 不想再看到 / 被 blocked 打扰。

    只做「单向屏蔽」，不做「互相拉黑」的复杂状态：
    A 拉黑 B 后，A 看不到 B 的帖子与评论，B 也发不了好友申请和私聊给 A。
    B 那边不会有任何提示 —— 拉黑不该变成一次通知。
    """
    __tablename__ = "block"
    block_id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("user.user_id"), nullable=False, index=True)      # 谁拉黑
    blocked_id = Column(Integer, ForeignKey("user.user_id"), nullable=False, index=True)  # 被拉黑
    create_time = Column(DateTime, default=utcnow)
    __table_args__ = (UniqueConstraint("user_id", "blocked_id", name="uq_block_pair"),)


class PasswordResetRequest(Base):
    """密码重置申请：登录页「忘记密码」提交，管理员在后台处理。

    为什么单独一张表而不是塞进审计日志：
    审计日志记的是「已经发生的事」，这条是「等人处理的事项」，需要状态流转
    （pending / done / ignored）和「别重复提交」的判断，混在一起语义就脏了。

    user_id 允许为空：用户可能把昵称打错，或者账号已被删除。
    这种情况下仍然留档，管理员能看到「有人报了这个昵称」而不是静默丢弃。
    """
    __tablename__ = "password_reset_request"
    request_id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("user.user_id"), nullable=True, index=True)
    nickname = Column(String(64), nullable=False)          # 用户填的账号
    contact = Column(String(128), nullable=True)           # 可选：微信/邮箱，方便回话
    note = Column(String(255), nullable=True)
    status = Column(String(16), default="pending", nullable=False)  # pending/done/ignored
    handled_by = Column(Integer, ForeignKey("user.user_id"), nullable=True)
    handled_at = Column(DateTime, nullable=True)
    create_time = Column(DateTime, default=utcnow, index=True)


class PasswordResetToken(Base):
    """一次性密码重置令牌（自助改密码）。

    只存 sha256(token)，明文只在邮件链接里出现一次。
    30 分钟过期、单次使用；新申请会把同一用户之前的未用令牌全部作废。
    """
    __tablename__ = "password_reset_token"
    token_id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("user.user_id"), nullable=False, index=True)
    token_hash = Column(String(64), nullable=False, unique=True, index=True)
    expire_at = Column(DateTime, nullable=False)
    used_at = Column(DateTime, nullable=True)
    request_ip = Column(String(64), nullable=True)
    create_time = Column(DateTime, default=utcnow, index=True)


class EmailVerification(Base):
    """邮箱绑定验证码（6 位数字，哈希存储，15 分钟过期）。"""
    __tablename__ = "email_verification"
    verify_id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("user.user_id"), nullable=False, index=True)
    email = Column(String(254), nullable=False)
    code_hash = Column(String(64), nullable=False)
    expire_at = Column(DateTime, nullable=False)
    used_at = Column(DateTime, nullable=True)
    create_time = Column(DateTime, default=utcnow)


class SchemaVersion(Base):
    """迁移版本记录（运维表，不计入业务表数量口径）

    自评审 R2-3：此前该表在 migrations.py 里用独立 MetaData 建，属于模型外例外；
    现在纳入 ORM，create_all 与迁移共用同一真相源。
    """
    __tablename__ = "schema_version"
    version_id = Column(Integer, primary_key=True, autoincrement=True)
    version = Column(String(32), nullable=False)
    applied_at = Column(DateTime, default=utcnow)
    note = Column(String(255), nullable=True)


def init_db(engine):
    """建库：Base.metadata.create_all(engine)"""
    Base.metadata.create_all(bind=engine)

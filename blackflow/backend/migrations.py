"""改表迁移：以 ORM metadata 为唯一真相源。

⚠️ 设计修正（v3.0，自评审 R1-2）：
原实现用 CREATE TABLE 再手写一遍 7 张表，与 models.py 形成**两份定义**，
改一处就会漂移。现在改为：

1. `run_migrations(engine)` —— 直接 `Base.metadata.create_all(engine)`，
   只为缺失的表建表（幂等），DDL 由 SQLAlchemy 从模型生成；
2. `dump_ddl()` —— 需要纯 SQL 时（交付文档、DBA 审阅）从同一份模型导出，
   保证「文档里的 DDL」与「代码里的模型」永远一致；
3. 存量库的**字段变更**（ALTER）SQLite 支持有限，生产请用 Alembic，
   本文件只负责「新表补齐」与演进记录。

同时补 schema_version 表，记录每次迁移的时间与结果，避免"不知道库到哪一版"。
"""
import datetime

from sqlalchemy import inspect, text
from sqlalchemy.schema import CreateTable

from models import Base

# 迁移版本号：每次结构性变更 +1
SCHEMA_VERSION = "2026.12.15-v16"


def _record_version(engine, note: str):
    """写入一条版本记录（表由 ORM 创建，不再自建 MetaData）。"""
    from models import SchemaVersion
    from sqlalchemy.orm import Session
    with Session(engine) as ses:
        ses.add(SchemaVersion(version=SCHEMA_VERSION, note=note))
        ses.commit()


# 存量库需要补的唯一索引（新建表已由 ORM 约束自带，这里保证旧库也能加上）
UNIQUE_INDEXES = [
    ("uq_snapshot_content", "snapshot", "user_id, content_hash"),
    ("uq_run_order", "run_snapshot", "run_id, order_seq"),
    ("uq_field_conf", "field_confidence",
     "snapshot_id, subject_type, subject_id, field_path"),
    # v16：邮箱唯一（NULL 在 SQLite 唯一索引里互不冲突，老用户未绑邮箱不受影响）
    ("uq_user_email", "user", "email"),
]


def _backfill_content_hash(engine) -> dict:
    """把旧版（snap-v1）指纹按新规则（snap-v2）重算一遍。

    为什么需要：`content_hash` 的输入包含**字段名**，`action→action_point` 改名后
    同一局面算出的指纹会变。不回填的话，升级后用户重存同一局面会匹配不到旧行，
    于是多出一条重复数据——正好是幂等要防的事。

    重复处理：若两行重算后撞同一个 (user_id, content_hash)，保留 snapshot_id 最小的那条，
    其余置 NULL（SQLite 唯一索引允许多个 NULL），并计数上报；不静默删用户数据。
    """
    from sqlalchemy import MetaData, Table, select
    from idempotency import content_hash as calc

    md = MetaData()
    try:
        t = Table("snapshot", md, autoload_with=engine)
    except Exception:
        return {}
    cols = set(t.c.keys())
    need = {"snapshot_id", "user_id", "content_hash", "theme_version", "difficulty",
            "squad", "region_id", "target_hp", "hope", "originium",
            "action_point", "ending_progress_json"}
    if not need <= cols:
        return {}

    updated = cleared = 0
    seen: dict[tuple, int] = {}
    with engine.begin() as conn:
        rows = conn.execute(
            select(t.c.snapshot_id, t.c.user_id, t.c.content_hash, t.c.theme_version,
                   t.c.difficulty, t.c.squad, t.c.region_id, t.c.target_hp, t.c.hope,
                   t.c.originium, t.c.action_point, t.c.ending_progress_json)
            .where(t.c.content_hash.isnot(None))
            .order_by(t.c.snapshot_id)
        ).all()
        for r in rows:
            payload = {
                "theme_version": r.theme_version, "difficulty": r.difficulty,
                "squad": r.squad, "region_id": r.region_id, "target_hp": r.target_hp,
                "hope": r.hope, "originium": r.originium,
                "action_point": r.action_point,
                "ending_progress_json": r.ending_progress_json,
            }
            new_hash = calc(payload)
            key = (r.user_id, new_hash)
            if key in seen:
                conn.execute(t.update().where(t.c.snapshot_id == r.snapshot_id)
                             .values(content_hash=None))
                cleared += 1
                continue
            seen[key] = r.snapshot_id
            if new_hash != r.content_hash:
                conn.execute(t.update().where(t.c.snapshot_id == r.snapshot_id)
                             .values(content_hash=new_hash))
                updated += 1
    return {"updated": updated, "cleared_duplicates": cleared} if (updated or cleared) else {}


def _ensure_unique_indexes(engine) -> list:
    """为存量表补唯一索引。若已有重复数据导致失败，明确报错而不是悄悄跳过。"""
    added = []
    for name, table, cols in UNIQUE_INDEXES:
        try:
            with engine.begin() as conn:
                conn.exec_driver_sql(
                    f'CREATE UNIQUE INDEX IF NOT EXISTS "{name}" ON "{table}" ({cols})'
                )
            added.append(name)
        except Exception as e:
            raise RuntimeError(
                f"创建唯一索引 {name} 失败（可能已有重复数据）：{e}；"
                f"请先清理 {table} 中 ({cols}) 的重复记录"
            ) from e
    return added


# 旧库列改名（v3.3：snapshot.action → action_point，与 PRD 4.3 对齐）
RENAMES = [
    ("snapshot", "action", "action_point"),
    # v3.4 命名规范化：主键统一 {实体}_id、语义化列名
    ("run_snapshot", "id", "run_snapshot_id"),
    ("route_step", "step_id", "route_step_id"),
    ("route_step", "seq", "step_index"),
    ("image_asset", "path", "storage_path"),
    ("admin_audit_log", "entity", "target_table"),
    ("admin_audit_log", "entity_id", "target_id"),
    ("operator", "is_temp", "is_temp_only"),
    ("correction", "field_name", "field_path"),
    ("field_confidence", "field_name", "field_path"),
]

# 表改名：vip → sponsorship（语义已从"会员"改为"赞助记录"）
TABLE_RENAMES = [("vip", "sponsorship")]


def _q(conn, name: str) -> str:
    """按当前方言给标识符加引号。

    SQLite 用双引号 `"x"`，MySQL 默认不认双引号（得开 ANSI_QUOTES），
    必须用反引号。写死一种引号，换库就报语法错 —— 这里交给 SQLAlchemy
    的 identifier_preparer 按方言决定。
    """
    return conn.dialect.identifier_preparer.quote(name)


def _rename_legacy_tables(engine) -> list:
    """改表名（SQLite / MySQL 语法一致，标识符引号按方言取）。"""
    insp = inspect(engine)
    tables = set(insp.get_table_names())
    renamed = []
    for old, new in TABLE_RENAMES:
        if old in tables and new not in tables:
            with engine.begin() as conn:
                conn.exec_driver_sql(
                    f"ALTER TABLE {_q(conn, old)} RENAME TO {_q(conn, new)}"
                )
            renamed.append(f"{old}→{new}")
    return renamed


def _rename_legacy_columns(engine) -> list:
    """把旧列名改成新列名（SQLite 3.25+ / MySQL 8.0+ 支持 RENAME COLUMN）。"""
    insp = inspect(engine)
    tables = set(insp.get_table_names())
    renamed = []
    for table, old, new in RENAMES:
        if table not in tables:
            continue
        cols = {c["name"] for c in insp.get_columns(table)}
        if old in cols and new not in cols:
            with engine.begin() as conn:
                conn.exec_driver_sql(
                    f"ALTER TABLE {_q(conn, table)} RENAME COLUMN "
                    f"{_q(conn, old)} TO {_q(conn, new)}"
                )
            renamed.append(f"{table}.{old}→{new}")
    return renamed


def _add_missing_columns(engine) -> dict:
    """对已存在的表补齐缺失列。返回 {表名: [新列]}。

    限制（诚实标注）：SQLite 的 ADD COLUMN **不能**加带 CHECK 的列、也不能补外键；
    MySQL 可以加外键但要表里已有数据就别违规。这类变更必须走「建新表 → 拷数据 → 改名」
    的重建流程（Alembic 会做）。
    这里只处理可安全在线添加的普通列，其余抛错要求人工介入。
    """
    insp = inspect(engine)
    existing_tables = set(insp.get_table_names())
    changed = {}
    for table in Base.metadata.sorted_tables:
        if table.name not in existing_tables:
            continue
        have = {c["name"] for c in insp.get_columns(table.name)}
        missing = [c for c in table.columns if c.name not in have]
        if not missing:
            continue
        with engine.begin() as conn:
            for col in missing:
                if col.foreign_keys:
                    raise RuntimeError(
                        f"表 {table.name} 缺少外键列 {col.name}，SQLite 无法在线添加；"
                        "请用 Alembic 做表重建迁移"
                    )
                ddl_type = col.type.compile(engine.dialect)
                default = ""
                if col.default is not None and getattr(col.default, "arg", None) is not None:
                    arg = col.default.arg
                    if isinstance(arg, str):
                        default = f" DEFAULT '{arg}'"
                    elif isinstance(arg, (int, float)):
                        default = f" DEFAULT {arg}"
                conn.exec_driver_sql(
                    f"ALTER TABLE {_q(conn, table.name)} ADD COLUMN "
                    f"{_q(conn, col.name)} {ddl_type}{default}"
                )
                changed.setdefault(table.name, []).append(col.name)
    return changed


def _promote_first_super(engine) -> int | None:
    """保证「有且只有一个」超级管理员，升级时自动兜一个。

    两条规则：
    1. 一个都没有 → 把最早的管理员提上去（否则新权限上线后谁都不能建号，后台锁死）；
    2. 有多个（历史数据/手工改过）→ 只留 user_id 最小的，其余降回普通管理员并踢下线。

    幂等：正常库里恒为 1 个时什么都不做。
    """
    insp = inspect(engine)
    if "user" not in set(insp.get_table_names()):
        return None
    cols = {c["name"] for c in insp.get_columns("user")}
    if "is_super" not in cols:
        return None

    with engine.begin() as conn:
        rows = conn.execute(text(
            "SELECT user_id FROM user WHERE is_super = 1 ORDER BY user_id ASC"
        )).fetchall()
        if len(rows) > 1:
            keep = int(rows[0][0])
            extra = [int(r[0]) for r in rows[1:]]
            conn.execute(text(
                "UPDATE user SET is_super = 0, token_version = token_version + 1 "
                "WHERE is_super = 1 AND user_id <> :keep"
            ), {"keep": keep})
            print(f"  超级管理员去重：保留 user_id={keep}，降级 {extra}")
            return None
        if rows:
            return None

        row = conn.execute(text(
            "SELECT user_id FROM user WHERE role = 'admin' "
            "ORDER BY user_id ASC LIMIT 1"
        )).fetchone()
        if not row:
            return None
        uid = int(row[0])
        conn.execute(text("UPDATE user SET is_super = 1 WHERE user_id = :uid"),
                     {"uid": uid})
    return uid


def run_migrations(engine, note: str = "auto"):
    """补齐缺失表（幂等），并写入一条版本记录。"""
    before = set(inspect(engine).get_table_names())
    Base.metadata.create_all(engine)
    after = set(inspect(engine).get_table_names())
    created = sorted(after - before)

    # 自评审 C-09：create_all 不会给**已存在的表**补列。
    # 这里做列级 diff，对缺失列执行 ALTER TABLE ADD COLUMN（SQLite 支持）。
    renamed_tables = _rename_legacy_tables(engine)
    renamed = _rename_legacy_columns(engine)
    altered = _add_missing_columns(engine)
    # 回填必须在建唯一索引之前：否则重算出的重复值会让索引创建失败
    backfilled = _backfill_content_hash(engine)
    _ensure_unique_indexes(engine)
    # 老库第一次加上 is_super 列时，若一个超管都没有，把最早的管理员提为超管。
    # 幂等：只要已经存在超管就跳过，不会影响后来手动任命的超管。
    promoted = _promote_first_super(engine)
    # 老的固定兑换码导入表里，否则升级后收到码的人兑换不了
    try:
        from procode import seed_from_env
        seeded = seed_from_env(engine)
        if seeded:
            print(f"  兑换码导入：{seeded} 个")
    except Exception as _e:
        print(f"  兑换码导入跳过：{_e}")

    _record_version(engine, note)

    print(f"  schema_version = {SCHEMA_VERSION}")
    if created:
        print(f"  新建 {len(created)} 张表：{', '.join(created)}")
    if renamed_tables:
        print(f"  表改名：{', '.join(renamed_tables)}")
    if renamed:
        print(f"  列改名：{', '.join(renamed)}")
    if backfilled:
        print(f"  指纹回填：更新 {backfilled.get('updated', 0)} 条"
              f"，重复置空 {backfilled.get('cleared_duplicates', 0)} 条")
    if altered:
        for t, cols in altered.items():
            print(f"  补列 {t}: {', '.join(cols)}")
    if promoted:
        print(f"  已将 user_id={promoted} 设为超级管理员（首个管理员）")
    if not created and not altered:
        print("  无新表/新列，模型与库一致")
    return created


def dump_ddl() -> str:
    """从 ORM 模型导出 CREATE TABLE 语句（供文档/审阅），与模型同一真相源。"""
    return "\n\n".join(
        str(CreateTable(t).compile(dialect=None)).strip()
        for t in Base.metadata.sorted_tables
    )


if __name__ == "__main__":
    from database import engine
    print("执行迁移（以 ORM 模型为准）：")
    run_migrations(engine, note="manual-run")
    print("\n如需纯 SQL，可调用 dump_ddl()")

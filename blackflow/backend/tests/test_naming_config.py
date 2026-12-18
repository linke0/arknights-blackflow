"""命名规范回归 + 配置安全（v3.4：E1/E2 + 命名统一）。"""
import pytest
from sqlalchemy import inspect

import config
from database import engine


# ---------- 命名规范 ----------
def test_no_column_named_id():
    """主键必须叫 {实体}_id，禁止裸 id。"""
    insp = inspect(engine)
    offenders = []
    for table in insp.get_table_names():
        for col in insp.get_columns(table):
            if col["name"] == "id":
                offenders.append(table)
    assert offenders == [], f"这些表仍有裸 id 列：{offenders}"


def test_primary_keys_follow_convention():
    insp = inspect(engine)
    bad = []
    for table in insp.get_table_names():
        if table == "schema_version":
            continue
        pk = insp.get_pk_constraint(table).get("constrained_columns") or []
        if len(pk) == 1 and not pk[0].endswith("_id"):
            bad.append(f"{table}.{pk[0]}")
    assert bad == [], f"主键命名不符合 {table}_id：{bad}"


def test_audit_log_uses_target_columns():
    cols = {c["name"] for c in inspect(engine).get_columns("admin_audit_log")}
    assert {"target_table", "target_id"} <= cols
    assert not ({"entity", "entity_id"} & cols), "审计表仍用旧命名 entity/entity_id"


def test_semantic_columns_renamed():
    checks = {
        "route_step": {"route_step_id", "step_index"},
        "run_snapshot": {"run_snapshot_id"},
        "image_asset": {"storage_path"},
        "operator": {"is_temp_only"},
        "snapshot": {"action_point"},
    }
    insp = inspect(engine)
    for table, expected in checks.items():
        cols = {c["name"] for c in insp.get_columns(table)}
        missing = expected - cols
        assert not missing, f"{table} 缺列：{missing}"


def test_sponsorship_table_renamed():
    tables = set(inspect(engine).get_table_names())
    assert "sponsorship" in tables
    assert "vip" not in tables, "vip 应已正名为 sponsorship"


# ---------- 配置安全：密钥 ----------
def test_secret_key_required_in_production(monkeypatch):
    monkeypatch.delenv("BLACKFLOW_SECRET_KEY", raising=False)
    with pytest.raises(RuntimeError, match="BLACKFLOW_SECRET_KEY"):
        config._load_secret_key(env="production", key_path="/tmp/never-used")


def test_short_secret_rejected(monkeypatch):
    monkeypatch.setenv("BLACKFLOW_SECRET_KEY", "too-short")
    with pytest.raises(RuntimeError, match="至少"):
        config._load_secret_key(env="dev")


def test_dev_generates_and_reuses_key_file(monkeypatch, tmp_path):
    monkeypatch.delenv("BLACKFLOW_SECRET_KEY", raising=False)
    key_path = str(tmp_path / "secret")
    first = config._load_secret_key(env="dev", key_path=key_path)
    assert len(first) >= config.MIN_SECRET_LEN
    assert config._load_secret_key(env="dev", key_path=key_path) == first, "应复用文件里的密钥"


def test_no_hardcoded_default_secret():
    assert config.SECRET_KEY != "dev-only-insecure-secret"
    assert len(config.SECRET_KEY) >= config.MIN_SECRET_LEN


# ---------- 配置安全：CORS ----------
def test_cors_rejects_wildcard(monkeypatch):
    monkeypatch.setenv("BLACKFLOW_CORS_ORIGINS", "https://a.com,*")
    with pytest.raises(RuntimeError, match="不允许"):
        config._load_cors_origins(env="dev")


def test_cors_required_in_production(monkeypatch):
    monkeypatch.delenv("BLACKFLOW_CORS_ORIGINS", raising=False)
    with pytest.raises(RuntimeError, match="BLACKFLOW_CORS_ORIGINS"):
        config._load_cors_origins(env="production")


def test_cors_parses_whitelist(monkeypatch):
    monkeypatch.setenv("BLACKFLOW_CORS_ORIGINS", "https://a.com/, https://b.com")
    assert config._load_cors_origins(env="production") == ["https://a.com", "https://b.com"]

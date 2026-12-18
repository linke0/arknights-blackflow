"""指纹回填（v3.3.1）：旧库升级后不产生重复局面。"""
import hashlib
import json

from conftest import make_user, auth_headers
from idempotency import content_hash as new_hash, INPUT_SCHEMA_VERSION
from migrations import _backfill_content_hash
from models import Snapshot, SnapshotStatus

FIELDS = {"theme_version": "t", "difficulty": None, "squad": None, "region_id": None,
          "target_hp": 8, "hope": 6, "originium": 6, "action_point": 6,
          "ending_progress_json": None}

PAYLOAD = {"theme_version": "t", "target_hp": 8, "hope": 6, "originium": 6, "action_point": 6}


def _legacy_hash() -> str:
    """按旧版（snap-v1，字段名还叫 action）算指纹，模拟升级前的数据。"""
    canon = {k: v for k, v in sorted({"theme_version": "t", "difficulty": None, "squad": None,
                                      "region_id": None, "target_hp": 8, "hope": 6,
                                      "originium": 6, "action": 6,
                                      "ending_progress_json": None}.items())}
    blob = json.dumps({"v": "snap-v1", "d": canon}, sort_keys=True,
                      separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()


def test_new_and_legacy_hash_differ():
    """前提验证：不升版本、不改名的话，同一局面会有两个指纹。"""
    assert _legacy_hash() != new_hash(FIELDS)
    assert INPUT_SCHEMA_VERSION == "snap-v2"


def test_backfill_rewrites_legacy_hash(db):
    u = make_user(db)
    row = Snapshot(user_id=u.user_id, status=SnapshotStatus.RECOGNIZED,
                   content_hash=_legacy_hash(), global_conf=1.0, **FIELDS)
    db.add(row); db.commit()
    sid = row.snapshot_id

    result = _backfill_content_hash(db.get_bind())
    assert result.get("updated") == 1

    db.expire_all()
    after = db.get(Snapshot, sid)
    assert after.content_hash == new_hash(FIELDS), "必须重算成 v2 指纹"


def test_backfill_is_idempotent(db):
    u = make_user(db)
    db.add(Snapshot(user_id=u.user_id, status=SnapshotStatus.RECOGNIZED,
                    content_hash=_legacy_hash(), global_conf=1.0, **FIELDS))
    db.commit()
    _backfill_content_hash(db.get_bind())
    assert _backfill_content_hash(db.get_bind()) == {}, "第二次应无改动"


def test_backfill_clears_duplicates_keeping_earliest(db):
    u = make_user(db)
    first = Snapshot(user_id=u.user_id, status=SnapshotStatus.RECOGNIZED,
                     content_hash="aaa", global_conf=1.0, **FIELDS)
    second = Snapshot(user_id=u.user_id, status=SnapshotStatus.RECOGNIZED,
                      content_hash="bbb", global_conf=1.0, **FIELDS)
    db.add_all([first, second]); db.commit()

    result = _backfill_content_hash(db.get_bind())
    assert result.get("cleared_duplicates") == 1

    db.expire_all()
    keep, drop = db.get(Snapshot, first.snapshot_id), db.get(Snapshot, second.snapshot_id)
    assert keep.content_hash == new_hash(FIELDS), "最早那条保留指纹"
    assert drop.content_hash is None, "重复行置 NULL，不删用户数据"


def test_upgrade_then_resave_is_idempotent(client, db):
    """最关键的一条：升级 + 回填后，重存同一局面不会再产生第二条。"""
    u = make_user(db)
    db.add(Snapshot(user_id=u.user_id, status=SnapshotStatus.RECOGNIZED,
                    content_hash=_legacy_hash(), global_conf=1.0, **FIELDS))
    db.commit()
    _backfill_content_hash(db.get_bind())

    before = db.query(Snapshot).count()
    r = client.post("/api/snapshots", json=PAYLOAD, headers=auth_headers(u))
    assert r.status_code == 200, "应命中已存在的局面"
    assert r.headers.get("X-Idempotent-Replay") == "true"
    assert db.query(Snapshot).count() == before, "不得新增重复行"

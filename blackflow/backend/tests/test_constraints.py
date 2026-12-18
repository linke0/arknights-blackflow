"""约束 / 并发 / 券闭环（对应 C-08、P-04、P-36、P-37、P-41）。"""
import datetime
import threading

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from conftest import make_user, auth_headers
from database import SessionLocal
from models import (Snapshot, SnapshotStatus, Relic, RelicVariant, RecognitionJob,
                    RecognitionStatus, RecognitionAttempt, LoadoutPreset, LoadoutItem,
                    LoadoutEntityType, RecruitmentTicket, TicketStatus, Node)


def _base(db):
    u = make_user(db)
    snap = Snapshot(user_id=u.user_id, status=SnapshotStatus.CONFIRMED,
                    theme_version="t", target_hp=8, action_point=6)
    db.add(snap); db.flush()
    job = RecognitionJob(user_id=u.user_id, idempotency_key="k1", status=RecognitionStatus.DONE)
    db.add(job); db.flush()
    relic = Relic(name="r", effect_text="e", tags="t", theme_version="t")
    db.add(relic); db.flush()
    preset = LoadoutPreset(user_id=u.user_id, name="p")
    db.add(preset); db.flush()
    db.commit()
    return u, snap, job, relic, preset


def test_unique_attempt_no(db):
    u, snap, job, relic, preset = _base(db)
    db.add(RecognitionAttempt(job_id=job.job_id, attempt_no=1, status=RecognitionStatus.DONE))
    db.commit()
    db.add(RecognitionAttempt(job_id=job.job_id, attempt_no=1, status=RecognitionStatus.FAILED))
    with pytest.raises(IntegrityError) as ei:
        db.commit()
    db.rollback()
    assert "uq_attempt_no" in str(ei.value).lower() or "unique" in str(ei.value).lower()


def test_check_quantity_and_rarity(db):
    u, snap, job, relic, preset = _base(db)
    db.add(LoadoutItem(preset_id=preset.preset_id, entity_type=LoadoutEntityType.PART,
                       entity_id=1, quantity=0))
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()

    db.add(RelicVariant(relic_id=relic.relic_id, rarity=9, effect_text="x"))
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()


def test_foreign_key_enforced(db):
    db.add(Node(snapshot_id=999999, node_type="作战"))
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()


def test_ticket_status_snapshot_consistency(db):
    u, *_ = _base(db)
    db.add(RecruitmentTicket(user_id=u.user_id, status=TicketStatus.USED))  # 缺 snapshot
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()


def test_ticket_campaign_limit(db):
    u, *_ = _base(db)
    db.add(RecruitmentTicket(user_id=u.user_id, status=TicketStatus.UNUSED, campaign_id=5))
    db.commit()
    db.add(RecruitmentTicket(user_id=u.user_id, status=TicketStatus.UNUSED, campaign_id=5))
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()


def test_conditional_update_under_real_concurrency(db):
    """两个独立连接真并发抢同一张券：必须只有一个成功（P-04）。"""
    u, snap, *_ = _base(db)
    ticket = RecruitmentTicket(user_id=u.user_id, status=TicketStatus.UNUSED)
    db.add(ticket); db.commit()
    tid = ticket.ticket_id

    barrier = threading.Barrier(2)
    results = []
    errors = []

    def worker():
        s = SessionLocal()
        try:
            # 超时给足：冷启动/CI 负载高时 5s 会偶发 BrokenBarrierError
            barrier.wait(timeout=20)
            r = s.execute(text("""
                UPDATE recruitment_ticket SET status='used', used_snapshot_id=:snap
                 WHERE ticket_id=:tid AND status='unused'
            """), {"snap": snap.snapshot_id, "tid": tid})
            s.commit()
            results.append(r.rowcount)
        except Exception as e:  # noqa: BLE001
            errors.append(repr(e))
        finally:
            s.close()

    threads = [threading.Thread(target=worker) for _ in range(2)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert not errors, f"并发线程异常：{errors}"
    assert len(results) == 2, f"两个线程都应返回 rowcount，实际 {results}"
    assert sorted(results) == [0, 1], f"并发下应恰好一个成功，实际 rowcount={results}"


def test_expired_ticket_not_counted(client, db):
    u = make_user(db)
    db.add(RecruitmentTicket(user_id=u.user_id, status=TicketStatus.UNUSED,
                             expire_time=datetime.datetime.utcnow() - datetime.timedelta(days=1)))
    db.commit()
    body = client.get("/api/tickets", headers=auth_headers(u)).json()
    assert body["counts"]["expired"] == 1
    assert body["counts"]["unused"] == 0


def test_ticket_use_checks_snapshot_ownership(client, db):
    owner, other = make_user(db), make_user(db)
    snap = Snapshot(user_id=owner.user_id, status=SnapshotStatus.CONFIRMED,
                    theme_version="t", target_hp=8, action_point=6)
    db.add(snap)
    t = RecruitmentTicket(user_id=other.user_id, status=TicketStatus.UNUSED)
    db.add(t); db.commit()

    r = client.post(f"/api/tickets/{t.ticket_id}/use?snapshot_id={snap.snapshot_id}",
                    headers=auth_headers(other))
    assert r.status_code == 403, "不能用自己的券核销别人的局面"

    r = client.post(f"/api/tickets/{t.ticket_id}/use?snapshot_id={snap.snapshot_id}",
                    headers=auth_headers(owner))
    assert r.status_code == 404, "不是自己的券"

    mine = RecruitmentTicket(user_id=owner.user_id, status=TicketStatus.UNUSED)
    db.add(mine); db.commit()
    r = client.post(f"/api/tickets/{mine.ticket_id}/use?snapshot_id={snap.snapshot_id}",
                    headers=auth_headers(owner))
    assert r.status_code == 200
    r = client.post(f"/api/tickets/{mine.ticket_id}/use?snapshot_id={snap.snapshot_id}",
                    headers=auth_headers(owner))
    assert r.status_code == 409 and r.json()["detail"]["code"] == "TICKET_UNAVAILABLE"

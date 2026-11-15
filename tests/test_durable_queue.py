"""Integration tests for durable SQLite-backed queue, atomic claiming, leasing, and recovery."""

from __future__ import annotations

import asyncio
import hashlib
import hmac
import json
import subprocess
import sys
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from auditor.api.app import create_app
from auditor.api.processor import IAuditProcessor
from auditor.api.webhooks import set_audit_processor, set_session_provider
from auditor.api.worker import AuditQueueWorker, set_queue_worker
from auditor.db.models import Base
from auditor.db.repository import AuditRepository
from auditor.db.session import get_db
from auditor.models.finding import (
    ConfidenceLevel,
    DetectionLayer,
    PredictedFinding,
    SeverityLevel,
)

TEST_SECRET = "queue-test-secret-key-1234"


def compute_signature(payload_bytes: bytes, secret: str = TEST_SECRET) -> str:
    digest = hmac.new(secret.encode("utf-8"), payload_bytes, hashlib.sha256).hexdigest()
    return f"sha256={digest}"


class MockQueueAuditProcessor(IAuditProcessor):
    """Predictable audit processor for testing queue operations and failures."""

    def __init__(self, should_fail: bool = False, delay_seconds: float = 0.0):
        self.should_fail = should_fail
        self.delay_seconds = delay_seconds
        self.processed_ids: list[str] = []
        self.attempt_counts: dict[str, int] = {}

    def process_audit(
        self,
        audit_id: str,
        session,
        claim_token: str | None = None,
        worker_id: str | None = None,
    ) -> None:
        self.processed_ids.append(audit_id)
        self.attempt_counts[audit_id] = self.attempt_counts.get(audit_id, 0) + 1

        if self.delay_seconds > 0:
            time.sleep(self.delay_seconds)

        repo = AuditRepository(session)
        if self.should_fail:
            repo.update_audit_status(
                audit_id=audit_id,
                status="failed",
                error_message="Simulated execution error",
                duration_seconds=0.1,
                claim_token=claim_token,
                worker_id=worker_id,
            )
            session.commit()
            raise RuntimeError("Simulated processor execution failure")

        repo.update_audit_status(
            audit_id=audit_id,
            status="completed",
            duration_seconds=0.25,
            provenance={"worker_test": True},
            claim_token=claim_token,
            worker_id=worker_id,
        )
        session.commit()


@pytest.fixture
def queue_test_setup(monkeypatch, tmp_path):
    """Sets up a physical temporary SQLite WAL database and isolated worker environment."""
    monkeypatch.setenv("GITHUB_WEBHOOK_SECRET", TEST_SECRET)
    monkeypatch.setenv("AUDITOR_DISABLE_WORKER", "1")  # Disable automatic lifespan worker in fixture

    db_path = tmp_path / "durable_queue_test.db"
    db_url = f"sqlite:///{db_path}"

    engine = create_engine(db_url, connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    session_factory = sessionmaker(bind=engine, autocommit=False, autoflush=False)

    def override_get_db():
        session = session_factory()
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    mock_proc = MockQueueAuditProcessor()
    set_audit_processor(mock_proc)
    set_session_provider(override_get_db)

    app = create_app()
    app.dependency_overrides[get_db] = override_get_db

    client = TestClient(app)

    yield {
        "client": client,
        "engine": engine,
        "session_factory": session_factory,
        "processor": mock_proc,
        "db_path": db_path,
        "override_get_db": override_get_db,
    }

    engine.dispose()
    set_audit_processor(None)
    set_session_provider(get_db)
    set_queue_worker(None)


def test_webhook_acceptance_persists_pending_job_before_return(queue_test_setup):
    """1. Webhook acceptance persists an audit job with status 'pending' before returning HTTP 202."""
    client = queue_test_setup["client"]
    session_factory = queue_test_setup["session_factory"]

    payload = {
        "action": "opened",
        "number": 101,
        "repository": {"full_name": "thesis/sample-repo", "html_url": "https://github.com/thesis/sample-repo"},
        "pull_request": {"number": 101, "head": {"sha": "1" * 40}, "base": {"sha": "0" * 40}},
    }
    body = json.dumps(payload).encode("utf-8")
    sig = compute_signature(body)

    resp = client.post(
        "/api/v1/webhooks/github",
        content=body,
        headers={"X-GitHub-Event": "pull_request", "X-Hub-Signature-256": sig, "Content-Type": "application/json"},
    )
    assert resp.status_code == 202
    data = resp.json()
    assert data["status"] == "pending"
    audit_id = data["audit_id"]

    # Verify persisted in physical database
    with session_factory() as session:
        repo = AuditRepository(session)
        audit = repo.get_audit(audit_id)
        assert audit is not None
        assert audit.status == "pending"
        assert audit.retry_count == 0
        assert audit.locked_by is None


def test_duplicate_github_delivery_idempotency(queue_test_setup):
    """2. Duplicate GitHub delivery (same delivery_id) does not create another job."""
    client = queue_test_setup["client"]
    session_factory = queue_test_setup["session_factory"]

    payload = {
        "action": "opened",
        "number": 102,
        "repository": {"full_name": "thesis/idempotent-repo"},
        "pull_request": {"number": 102, "head": {"sha": "2" * 40}},
    }
    body = json.dumps(payload).encode("utf-8")
    sig = compute_signature(body)
    delivery_id = "delivery-unique-12345"

    resp1 = client.post(
        "/api/v1/webhooks/github",
        content=body,
        headers={
            "X-GitHub-Event": "pull_request",
            "X-Hub-Signature-256": sig,
            "X-GitHub-Delivery": delivery_id,
            "Content-Type": "application/json",
        },
    )
    assert resp1.status_code == 202
    audit_id1 = resp1.json()["audit_id"]

    # Second request with identical delivery_id
    resp2 = client.post(
        "/api/v1/webhooks/github",
        content=body,
        headers={
            "X-GitHub-Event": "pull_request",
            "X-Hub-Signature-256": sig,
            "X-GitHub-Delivery": delivery_id,
            "Content-Type": "application/json",
        },
    )
    assert resp2.status_code == 202
    data2 = resp2.json()
    assert data2["audit_id"] == audit_id1
    assert "Duplicate delivery" in data2["message"]

    with session_factory() as session:
        repo = AuditRepository(session)
        # Verify only 1 audit exists for delivery_id
        a = repo.get_audit_by_delivery_id(delivery_id)
        assert a is not None
        assert a.id == audit_id1


def test_pending_job_discovered_without_original_request(queue_test_setup):
    """3. A pending job is discovered and processed by a worker independently of the HTTP request."""
    session_factory = queue_test_setup["session_factory"]
    processor = queue_test_setup["processor"]

    # Insert a job directly into database as pending (simulating process restart)
    with session_factory() as session:
        repo = AuditRepository(session)
        r = repo.get_or_create_repository("thesis/offline-repo")
        audit = repo.create_audit(
            repository_id=r.id,
            request_id="offline-req-001",
            head_commit="3" * 40,
            configuration="D",
        )
        audit_id = audit.id
        session.commit()

    # Worker starts up fresh and processes one job
    worker = AuditQueueWorker(
        session_factory=queue_test_setup["override_get_db"],
        processor=processor,
        worker_id="worker-discovery-test",
    )
    did_claim = worker.process_one_job()
    assert did_claim is True
    assert audit_id in processor.processed_ids

    # Verify audit marked completed and lock released
    with session_factory() as session:
        repo = AuditRepository(session)
        completed = repo.get_audit(audit_id)
        assert completed.status == "completed"
        assert completed.locked_by is None
        assert completed.retry_count == 1


def test_competing_workers_cannot_claim_same_job(queue_test_setup):
    """5. Two competing workers cannot claim the same pending job simultaneously."""
    session_factory = queue_test_setup["session_factory"]

    # Insert exactly one pending job
    with session_factory() as session:
        repo = AuditRepository(session)
        r = repo.get_or_create_repository("thesis/competing-workers-repo")
        audit = repo.create_audit(
            repository_id=r.id,
            request_id="competing-req-001",
            head_commit="4" * 40,
        )
        audit_id = audit.id
        session.commit()

    with session_factory() as s_a, session_factory() as s_b:
        repo_a = AuditRepository(s_a)
        repo_b = AuditRepository(s_b)

        claimed_a = repo_a.claim_next_job("worker-A")
        assert claimed_a is not None
        claimed_a_id = claimed_a.id
        claimed_a_worker = claimed_a.locked_by
        s_a.commit()

        # Worker B tries to claim after Worker A claimed
        claimed_b = repo_b.claim_next_job("worker-B")
        s_b.commit()

    assert claimed_a_id == audit_id
    assert claimed_a_worker == "worker-A"
    assert claimed_b is None  # Second worker gets None!


def test_interrupted_job_recovered_after_lease_expires(queue_test_setup):
    """6. An interrupted/crashed job is safely recovered after its lease expires."""
    session_factory = queue_test_setup["session_factory"]
    processor = queue_test_setup["processor"]

    # Simulate a crashed job in 'running' status with an expired lease
    with session_factory() as session:
        repo = AuditRepository(session)
        r = repo.get_or_create_repository("thesis/crashed-job-repo")
        audit = repo.create_audit(
            repository_id=r.id,
            request_id="crashed-req-001",
            head_commit="5" * 40,
        )
        audit.status = "running"
        audit.locked_by = "dead-worker-pid-999"
        # Lease expired 10 minutes ago
        ten_mins_ago = datetime.now(UTC) - timedelta(minutes=10)
        audit.locked_at = ten_mins_ago
        audit.last_heartbeat_at = ten_mins_ago
        audit.retry_count = 1
        audit_id = audit.id
        session.commit()

    # Recovery worker starts up
    recovery_worker = AuditQueueWorker(
        session_factory=queue_test_setup["override_get_db"],
        processor=processor,
        worker_id="recovery-worker",
        lease_seconds=60,
    )
    did_claim = recovery_worker.process_one_job()
    assert did_claim is True
    assert audit_id in processor.processed_ids

    with session_factory() as session:
        repo = AuditRepository(session)
        recovered = repo.get_audit(audit_id)
        assert recovered.status == "completed"
        assert recovered.retry_count == 2
        assert recovered.locked_by is None


def test_healthy_job_not_reclaimed_while_heartbeat_active(queue_test_setup):
    """7. A healthy job is NOT reclaimed while its lease is renewed via heartbeat."""
    session_factory = queue_test_setup["session_factory"]

    with session_factory() as session:
        repo = AuditRepository(session)
        r = repo.get_or_create_repository("thesis/healthy-job-repo")
        audit = repo.create_audit(
            repository_id=r.id,
            request_id="healthy-req-001",
            head_commit="6" * 40,
        )
        audit.status = "running"
        audit.locked_by = "active-worker-1"
        audit.locked_at = datetime.now(UTC) - timedelta(seconds=200)
        # Heartbeat renewed just now!
        audit.last_heartbeat_at = datetime.now(UTC) - timedelta(seconds=2)
        audit.retry_count = 1
        audit_id = audit.id
        session.commit()

    # Another worker tries to claim with lease_seconds=60
    with session_factory() as session:
        repo = AuditRepository(session)
        attempt_claim = repo.claim_next_job(worker_id="active-worker-2", lease_seconds=60)
        session.commit()

    # Job must NOT be stolen because last_heartbeat_at is fresh (2s ago < 60s lease)
    assert attempt_claim is None

    with session_factory() as session:
        repo = AuditRepository(session)
        current = repo.get_audit(audit_id)
        assert current.status == "running"
        assert current.locked_by == "active-worker-1"


def test_retry_limits_enforced_and_terminal_failure_persisted(queue_test_setup):
    """8 & 9. Retry limits are strictly enforced; exhausted jobs become permanently 'failed'."""
    session_factory = queue_test_setup["session_factory"]

    with session_factory() as session:
        repo = AuditRepository(session)
        r = repo.get_or_create_repository("thesis/retry-limit-repo")
        audit = repo.create_audit(
            repository_id=r.id,
            request_id="exhausted-req-001",
            head_commit="7" * 40,
        )
        audit.status = "running"
        audit.locked_by = "abandoned-worker"
        expired_time = datetime.now(UTC) - timedelta(hours=1)
        audit.locked_at = expired_time
        audit.last_heartbeat_at = expired_time
        audit.retry_count = 3  # Max retries reached!
        audit.max_retries = 3
        audit_id = audit.id
        session.commit()

    # Worker tries to claim
    with session_factory() as session:
        repo = AuditRepository(session)
        claimed = repo.claim_next_job(worker_id="sweep-worker", lease_seconds=60)
        session.commit()

    # Job was NOT reclaimed; it was transitioned to 'failed'
    assert claimed is None

    with session_factory() as session:
        repo = AuditRepository(session)
        failed_audit = repo.get_audit(audit_id)
        assert failed_audit.status == "failed"
        assert "exceeded max retries" in failed_audit.error_message
        assert failed_audit.locked_by is None
        assert failed_audit.completed_at is not None


def test_completed_jobs_not_executed_again(queue_test_setup):
    """10. Completed jobs are never claimed or executed again."""
    session_factory = queue_test_setup["session_factory"]

    with session_factory() as session:
        repo = AuditRepository(session)
        r = repo.get_or_create_repository("thesis/done-repo")
        audit = repo.create_audit(
            repository_id=r.id,
            request_id="done-req-001",
            head_commit="8" * 40,
        )
        audit.status = "completed"
        audit.completed_at = datetime.now(UTC)
        session.commit()

    with session_factory() as session:
        repo = AuditRepository(session)
        claimed = repo.claim_next_job("worker-check")
        session.commit()

    assert claimed is None


def test_application_shutdown_preserves_persisted_job(queue_test_setup):
    """11. Application shutdown preserves pending jobs without silent discarding."""
    session_factory = queue_test_setup["session_factory"]

    # Insert pending job
    with session_factory() as session:
        repo = AuditRepository(session)
        r = repo.get_or_create_repository("thesis/shutdown-test-repo")
        audit = repo.create_audit(
            repository_id=r.id,
            request_id="shutdown-req-001",
            head_commit="9" * 40,
        )
        audit_id = audit.id
        session.commit()

    # Start worker and stop it before it executes (or gracefully stop)
    worker = AuditQueueWorker(session_factory=queue_test_setup["override_get_db"])

    async def run_stop_cycle():
        worker.start()
        await worker.stop()

    asyncio.run(run_stop_cycle())

    # Job is still in database and can be claimed by next worker instance
    with session_factory() as session:
        repo = AuditRepository(session)
        audit_after_stop = repo.get_audit(audit_id)
        assert audit_after_stop is not None
        assert audit_after_stop.status == "pending"


def test_fencing_stale_worker_updates_rejected(queue_test_setup):
    """P1 Queue Fencing: Stale worker with expired claim token cannot update, release, or persist findings."""
    session_factory = queue_test_setup["session_factory"]

    # 1. Enqueue job
    with session_factory() as session:
        repo = AuditRepository(session)
        r = repo.get_or_create_repository("thesis/fencing-repo")
        audit = repo.create_audit(
            repository_id=r.id,
            request_id="fence-req-001",
            head_commit="f" * 40,
        )
        audit_id = audit.id
        session.commit()

    # 2. Worker A claims the job
    with session_factory() as session:
        repo = AuditRepository(session)
        claimed_a = repo.claim_next_job(worker_id="worker-A", lease_seconds=60)
        assert claimed_a is not None
        claim_token_a = claimed_a.claim_token
        assert claim_token_a is not None
        session.commit()

    # 3. Simulate Worker A lease expiring (10 minutes ago)
    with session_factory() as session:
        repo = AuditRepository(session)
        a = repo.get_audit(audit_id)
        expired_ts = datetime.now(UTC) - timedelta(minutes=10)
        a.locked_at = expired_ts
        a.last_heartbeat_at = expired_ts
        session.commit()

    # 4. Worker B claims the job
    with session_factory() as session:
        repo = AuditRepository(session)
        claimed_b = repo.claim_next_job(worker_id="worker-B", lease_seconds=60)
        assert claimed_b is not None
        claim_token_b = claimed_b.claim_token
        assert claim_token_b is not None
        # Verify per-attempt claim token uniqueness
        assert claim_token_b != claim_token_a
        session.commit()

    # 5. Stale Worker A attempts operations with obsolete credentials -> ALL REJECTED
    dummy_finding = PredictedFinding(
        finding_id="STALE-001",
        detection_layer=DetectionLayer.HEURISTIC_LLM,
        tool_name="stale-tool",
        category_id=1,
        primary_cwe="CWE-79",
        file_path="app.py",
        start_line=1,
        end_line=2,
        severity=SeverityLevel.HIGH,
        confidence=ConfidenceLevel.HIGH,
        title="Stale Finding",
        description="Should never persist",
    )

    with session_factory() as session:
        repo = AuditRepository(session)

        # 5a. Heartbeat with stale token rejected
        hb_res = repo.heartbeat_audit(audit_id, worker_id="worker-A", claim_token=claim_token_a)
        assert hb_res is False

        # 5b. Status update with stale token rejected
        status_res = repo.update_audit_status(
            audit_id,
            status="completed",
            claim_token=claim_token_a,
            worker_id="worker-A",
        )
        assert status_res is None

        # 5c. Release with stale token rejected
        rel_res = repo.release_job(
            audit_id,
            worker_id="worker-A",
            final_status="pending",
            claim_token=claim_token_a,
        )
        assert rel_res is None

        # 5d. Persist findings with stale token rejected
        findings_res = repo.persist_findings(
            audit_id,
            [dummy_finding],
            claim_token=claim_token_a,
            worker_id="worker-A",
        )
        assert findings_res == []

        session.commit()

    # 6. Verify Worker B still holds valid exclusive lease and no findings were written
    with session_factory() as session:
        repo = AuditRepository(session)
        current = repo.get_audit(audit_id)
        assert current.status == "running"
        assert current.locked_by == "worker-B"
        assert current.claim_token == claim_token_b
        assert repo.get_findings_for_audit(audit_id) == []

        # 7. Worker B completes successfully
        completed = repo.update_audit_status(
            audit_id,
            status="completed",
            claim_token=claim_token_b,
            worker_id="worker-B",
        )
        assert completed is not None
        assert completed.status == "completed"
        session.commit()


def test_graceful_shutdown_waits_for_active_job_execution(queue_test_setup):
    """P1 Worker Lifecycle: Graceful shutdown waits for in-flight execution to complete without cancelling mid-write."""
    session_factory = queue_test_setup["session_factory"]

    class SlowProcessor(IAuditProcessor):
        def __init__(self):
            self.started_event = asyncio.Event()

        def process_audit(self, audit_id, session, claim_token=None, worker_id=None):
            time.sleep(0.3)
            repo = AuditRepository(session)
            repo.update_audit_status(audit_id, status="completed", claim_token=claim_token, worker_id=worker_id)
            session.commit()

    slow_proc = SlowProcessor()

    # Enqueue a job
    with session_factory() as session:
        repo = AuditRepository(session)
        r = repo.get_or_create_repository("thesis/shutdown-wait-repo")
        audit = repo.create_audit(
            repository_id=r.id,
            request_id="shutdown-wait-req-001",
            head_commit="e" * 40,
        )
        audit_id = audit.id
        session.commit()

    worker = AuditQueueWorker(
        session_factory=queue_test_setup["override_get_db"],
        processor=slow_proc,
        poll_interval_seconds=0.05,
    )

    async def run_test():
        worker.start()
        # Wait until worker has claimed the job
        for _ in range(50):
            if worker._current_job_id == audit_id:
                break
            await asyncio.sleep(0.02)
        # Stop worker while processing is active
        await worker.stop(timeout=2.0)

    asyncio.run(run_test())

    # Verify that in-flight job was allowed to complete cleanly
    with session_factory() as session:
        repo = AuditRepository(session)
        final_audit = repo.get_audit(audit_id)
        assert final_audit.status == "completed"
        assert final_audit.locked_by is None


def test_subprocess_process_death_and_recovery(tmp_path: Path):
    """P2 Process-Level Crash Recovery: Worker process abruptly killed via SIGKILL is recovered by fresh worker."""
    db_file = tmp_path / "proc_crash.db"
    db_url = f"sqlite:///{db_file.resolve()}"
    engine = create_engine(db_url)
    Base.metadata.create_all(engine)
    sm = sessionmaker(bind=engine)

    # 1. Enqueue job
    with sm() as session:
        repo = AuditRepository(session)
        r = repo.get_or_create_repository("thesis/subprocess-repo")
        audit = repo.create_audit(
            repository_id=r.id,
            request_id="subproc-crash-req-001",
            head_commit="c" * 40,
        )
        audit_id = audit.id
        session.commit()

    flag_file = tmp_path / "worker_claimed.flag"

    # Script for external worker process: claims job, writes flag, sleeps
    worker_script = f"""
import sys, time
from pathlib import Path
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from auditor.db.models import Base
from auditor.db.repository import AuditRepository
from auditor.api.worker import AuditQueueWorker
from auditor.api.processor import IAuditProcessor

class SlowProc(IAuditProcessor):
    def process_audit(self, audit_id, session, claim_token=None, worker_id=None):
        Path(r"{flag_file}").write_text("claimed", encoding="utf-8")
        time.sleep(10.0)

engine = create_engine(r"{db_url}")
sm = sessionmaker(bind=engine)

def get_db():
    s = sm()
    try:
        yield s
    finally:
        s.close()

worker = AuditQueueWorker(session_factory=get_db, processor=SlowProc(), worker_id="crashed-worker-proc", lease_seconds=2)
worker.process_one_job()
"""

    # 2. Spawn worker subprocess
    proc = subprocess.Popen([sys.executable, "-c", worker_script])
    try:
        # Wait for worker to claim and write flag
        for _ in range(100):
            if flag_file.exists():
                break
            time.sleep(0.05)
        assert flag_file.exists(), "Subprocess did not claim job within timeout"

        # Verify job is 'running' under crashed-worker-proc
        with sm() as session:
            repo = AuditRepository(session)
            a = repo.get_audit(audit_id)
            assert a.status == "running"
            assert a.locked_by == "crashed-worker-proc"

        # 3. Abruptly kill the worker process (SIGKILL / TerminateProcess)
        proc.kill()
        proc.wait(timeout=5.0)

        # 4. Simulate lease expiry on abandoned job
        with sm() as session:
            repo = AuditRepository(session)
            a = repo.get_audit(audit_id)
            past_time = datetime.now(UTC) - timedelta(seconds=10)
            a.locked_at = past_time
            a.last_heartbeat_at = past_time
            session.commit()

        # 5. Start a fresh recovery worker on the same physical database
        class RecoveryProcessor(IAuditProcessor):
            def process_audit(self, a_id, session, claim_token=None, worker_id=None):
                repo = AuditRepository(session)
                repo.update_audit_status(a_id, status="completed", claim_token=claim_token, worker_id=worker_id)
                session.commit()

        def get_db_recovery():
            s = sm()
            try:
                yield s
            finally:
                s.close()

        recovery_worker = AuditQueueWorker(
            session_factory=get_db_recovery,
            processor=RecoveryProcessor(),
            worker_id="recovery-clean-worker",
            lease_seconds=5,
        )
        did_claim = recovery_worker.process_one_job()
        assert did_claim is True

        # 6. Verify job reached 'completed' status exactly once
        with sm() as session:
            repo = AuditRepository(session)
            final_audit = repo.get_audit(audit_id)
            assert final_audit.status == "completed"
            assert final_audit.retry_count == 2
            assert final_audit.locked_by is None

    finally:
        if proc.poll() is None:
            proc.kill()
        engine.dispose()


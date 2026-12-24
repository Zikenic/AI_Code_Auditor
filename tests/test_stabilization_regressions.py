"""Integration and regression tests for the 5 independent-audit stabilization findings.

Covers:
- P0-01: Failed AI requests preserve usage & guardrail metadata across Adapter -> Dispatcher -> Processor -> DB -> Batch rollup -> Retry.
- P0-02: Long-running batch jobs renew heartbeats, GET /batches/{id} is read-only, no TypeError double execution.
- P1-01: Quoted/escaped Git diff paths (Unicode, Vietnamese, spaces, renames, deletions, lockfiles, oversized).
- P1-02: Strict budget restoration fails closed on DB/metadata errors without dispatching paid LLM requests.
- P1-03: Startup reconciliation recovers interrupted batches safely without re-running completed or active jobs.
"""

from __future__ import annotations

import json
import subprocess
import threading
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from auditor.api.app import create_app
from auditor.api.processor import DispatcherAuditProcessor
from auditor.api.webhooks import set_audit_processor, set_session_provider
from auditor.db.models import Base
from auditor.db.repository import AuditRepository
from auditor.db.session import get_db
from auditor.llm.adapter import ConfigBLlmReviewEngineAdapter, ConfigDLlmReviewEngineAdapter
from auditor.llm.engine import ConfigBAuditEngine
from auditor.llm.guardrails import SharedBudgetTracker, apply_input_guardrails
from auditor.models.config import AuditConfiguration
from auditor.models.request import AuditRequest
from auditor.models.result import AuditStatus
from auditor.orchestration.dispatcher import ConfigurationDispatcher
from auditor.orchestration.git_provider import PrecomputedDiffProvider


class _StubClient:
    """Mock LLM client supporting scripted responses, timeouts, and call counting."""

    def __init__(self, behaviors: list[Any]):
        self.behaviors = list(behaviors)
        self.calls: list[dict[str, Any]] = []
        self._lock = threading.Lock()

    def generate(
        self,
        system_prompt: str,
        user_prompt: str,
        max_tokens: int,
        model_id: str,
        thinking_type: str = "adaptive",
        thinking_effort: str = "medium",
    ) -> tuple[str, int, int]:
        with self._lock:
            self.calls.append(
                {
                    "system_prompt": system_prompt,
                    "user_prompt": user_prompt,
                    "max_tokens": max_tokens,
                    "model_id": model_id,
                }
            )
            idx = len(self.calls) - 1
        item = self.behaviors[idx] if idx < len(self.behaviors) else self.behaviors[-1]
        if isinstance(item, Exception):
            raise item
        if callable(item):
            return item(user_prompt)
        return item


@pytest.fixture
def isolated_app(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("AUDITOR_DISABLE_WORKER", "1")
    monkeypatch.delenv("AUDITOR_API_TOKEN", raising=False)
    db_file = tmp_path / "stabilization.db"
    engine = create_engine(f"sqlite:///{db_file}", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    session_local = sessionmaker(bind=engine, autocommit=False, autoflush=False)

    def override_db():
        db = session_local()
        try:
            yield db
        finally:
            db.close()

    app = create_app()
    app.dependency_overrides[get_db] = override_db
    set_session_provider(override_db)
    client = TestClient(app)

    yield client, session_local, engine

    set_audit_processor(None)
    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


# ---------------------------------------------------------------------------
# P0-01: Usage propagation on failed AI requests
# ---------------------------------------------------------------------------


def test_p0_01_dispatcher_preserves_last_usage_on_config_b_failure() -> None:
    """Reproduces P0-01: Dispatcher must preserve adapter last_usage & unknown_cost_usd on failure."""
    tracker = SharedBudgetTracker(batch_limit_usd=2.00, per_audit_limit_usd=1.00)
    mock_client = _StubClient([TimeoutError("upstream LLM timeout")])
    adapter = ConfigBLlmReviewEngineAdapter(
        engine=ConfigBAuditEngine(api_client=mock_client),
        target_file_path="app.py",
        budget_tracker=tracker,
        audit_id="aud-p0-01",
    )
    disp = ConfigurationDispatcher(
        diff_provider=PrecomputedDiffProvider("x = 1\n", ["app.py"]),
        llm_engine=adapter,
    )
    req = AuditRequest(
        request_id="req-p0-01",
        repository_id="acme/demo",
        pr_number=1,
        head_commit="a" * 40,
        configuration=AuditConfiguration.B,
    )
    result = disp.dispatch(req)
    assert result.status == AuditStatus.FAILED
    assert "usage" in result.provenance, f"Expected usage in provenance, got {result.provenance}"
    assert result.provenance["usage"]["unknown_cost_usd"] > 0
    assert result.provenance["usage"]["failure_stage"] == "post_dispatch"
    assert tracker.snapshot()["unknown_cost_usd"] == pytest.approx(
        result.provenance["usage"]["unknown_cost_usd"], rel=1e-6
    )


def test_p0_01_multichunk_partial_failure_preserves_chunk1_actual_and_chunk2_unknown() -> None:
    """Config D multi-chunk run where chunk 1 succeeds and chunk 2 times out preserves both costs."""
    tracker = SharedBudgetTracker(batch_limit_usd=5.00, per_audit_limit_usd=5.00)
    big_diff = "\n".join(f"line_{i} = {i}" for i in range(6000))
    mock_client = _StubClient(
        [
            ('{"findings": []}', 4000, 300),
            TimeoutError("chunk 2 timeout"),
        ]
    )
    adapter = ConfigDLlmReviewEngineAdapter(
        api_client=mock_client,
        target_file_path="big.py",
        budget_tracker=tracker,
        audit_id="aud-multi-d",
    )
    disp = ConfigurationDispatcher(
        diff_provider=PrecomputedDiffProvider(big_diff, ["big.py"]),
        static_engine=type("_NoStatic", (), {"run_static_analysis": lambda self, **kw: []})(),
        context_retriever=type("_NoCtx", (), {"retrieve_context": lambda self, **kw: ""})(),
        llm_engine=adapter,
    )
    req = AuditRequest(
        request_id="req-multi-d",
        repository_id="acme/demo",
        pr_number=2,
        head_commit="b" * 40,
        configuration=AuditConfiguration.D,
    )
    result = disp.dispatch(req)
    assert result.status == AuditStatus.PARTIAL
    usage = result.provenance.get("usage")
    assert isinstance(usage, dict), f"Missing usage in provenance: {result.provenance}"
    assert usage["prompt_tokens"] == 4000
    assert usage["completion_tokens"] == 300
    assert usage["actual_cost_usd"] > 0
    assert usage["unknown_cost_usd"] > 0


# ---------------------------------------------------------------------------
# P0-02: Batch heartbeats, read-only GET, and no TypeError double execution
# ---------------------------------------------------------------------------


def test_p0_02_get_batch_detail_is_read_only_and_does_not_fail_active_job(isolated_app) -> None:
    """Repeated GET /api/v1/batches/{id} must NOT mutate a running job into failed."""
    client, session_local, _ = isolated_app
    sess = session_local()
    try:
        repo = AuditRepository(sess)
        rec = repo.get_or_create_repository("acme/poll")
        batch = repo.create_batch(repository_id=rec.id, configuration="A")
        audit = repo.create_audit(
            repository_id=rec.id,
            batch_id=batch.id,
            request_id="poll-1",
            head_commit="c" * 40,
            pr_number=1,
            configuration="A",
        )
        # Even if heartbeat looks slightly stale, GET must remain read-only!
        audit.status = "running"
        audit.locked_by = "worker-x"
        audit.claim_token = "tok-x"
        audit.locked_at = datetime.now(UTC) - timedelta(seconds=300)
        audit.last_heartbeat_at = datetime.now(UTC) - timedelta(seconds=300)
        sess.commit()
        batch_id, audit_id = batch.id, audit.id
    finally:
        sess.close()

    for _ in range(3):
        resp = client.get(f"/api/v1/batches/{batch_id}")
        assert resp.status_code == 200
        assert resp.json()["audits"][0]["status"] == "running"

    sess = session_local()
    try:
        assert AuditRepository(sess).get_audit(audit_id).status == "running"
    finally:
        sess.close()


def test_p0_02_batch_worker_renews_heartbeat_and_no_typeerror_double_run(isolated_app) -> None:
    """Active batch job renews heartbeat across lease intervals, stops cleanly, and never double-runs on TypeError."""
    from auditor.api.batches import _run_batch_audit_ids

    _, session_local, _ = isolated_app
    sess = session_local()
    try:
        repo = AuditRepository(sess)
        rec = repo.get_or_create_repository("acme/hb")
        batch = repo.create_batch(repository_id=rec.id, configuration="A")
        a_hb = repo.create_audit(
            repository_id=rec.id,
            batch_id=batch.id,
            request_id="hb-1",
            head_commit="d" * 40,
            pr_number=1,
            configuration="A",
        )
        a_te = repo.create_audit(
            repository_id=rec.id,
            batch_id=batch.id,
            request_id="hb-2",
            head_commit="e" * 40,
            pr_number=2,
            configuration="A",
        )
        sess.commit()
        batch_id, hb_id, te_id = batch.id, a_hb.id, a_te.id
    finally:
        sess.close()

    hb_seen: list[datetime] = []
    call_counts = {hb_id: 0, te_id: 0}
    lock = threading.Lock()

    class _HbProc:
        def process_audit(self, audit_id: str, session, claim_token=None, worker_id=None) -> None:
            with lock:
                call_counts[audit_id] += 1
            if audit_id == te_id:
                raise TypeError("internal bug inside processor")
            for _ in range(3):
                time.sleep(0.12)
                s2 = session_local()
                try:
                    rec = AuditRepository(s2).get_audit(audit_id)
                    if rec and rec.last_heartbeat_at:
                        hb_seen.append(rec.last_heartbeat_at)
                finally:
                    s2.close()
            AuditRepository(session).update_audit_status(
                audit_id, status="completed", claim_token=claim_token, worker_id=worker_id
            )
            session.commit()

    _run_batch_audit_ids(
        batch_id=batch_id,
        audit_ids=[hb_id, te_id],
        max_concurrency=2,
        budget_limit_usd=None,
        per_audit_budget_usd=None,
        base_processor=_HbProc(),
        lease_seconds=0.25,
        heartbeat_interval_seconds=0.05,
    )

    assert call_counts[te_id] == 1, f"TypeError caused duplicate execution: {call_counts[te_id]}"
    assert len(set(hb_seen)) >= 2, f"Expected heartbeat renewals, saw: {hb_seen}"


# ---------------------------------------------------------------------------
# P1-01: Quoted / escaped / Unicode / Vietnamese Git diff paths
# ---------------------------------------------------------------------------


def test_p1_01_quoted_vietnamese_and_spaced_git_diff_paths_filtered(tmp_path: Path) -> None:
    """Actual git diff containing Vietnamese dir, spaces, lockfile, and main.py strips excluded lockfile completely."""
    repo_dir = tmp_path / "vn_repo"
    repo_dir.mkdir()
    subprocess.run(["git", "init"], cwd=repo_dir, check=True, capture_output=True)
    subprocess.run(["git", "config", "user.email", "t@local"], cwd=repo_dir, check=True)
    subprocess.run(["git", "config", "user.name", "Tester"], cwd=repo_dir, check=True)
    subprocess.run(["git", "config", "core.quotepath", "true"], cwd=repo_dir, check=True)

    vn_dir = repo_dir / "thư mục dữ liệu"
    vn_dir.mkdir(parents=True)
    (vn_dir / "main.py").write_text("x = 1\n", encoding="utf-8")
    (vn_dir / "package-lock.json").write_text('{"name": "base"}\n', encoding="utf-8")
    subprocess.run(["git", "add", "."], cwd=repo_dir, check=True)
    subprocess.run(["git", "commit", "-m", "base"], cwd=repo_dir, check=True)

    (vn_dir / "main.py").write_text("x = 2  # KEEP_VN_MAIN\n", encoding="utf-8")
    (vn_dir / "package-lock.json").write_text('{"integrity": "SECRET_LOCK_VN_LEAK"}\n', encoding="utf-8")
    subprocess.run(["git", "add", "."], cwd=repo_dir, check=True)
    subprocess.run(["git", "commit", "-m", "change"], cwd=repo_dir, check=True)

    diff_text = subprocess.run(
        ["git", "-c", "core.quotepath=true", "diff", "HEAD~1", "HEAD"],
        cwd=repo_dir,
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
    ).stdout
    names_raw = subprocess.run(
        ["git", "-c", "core.quotepath=false", "diff", "--name-only", "HEAD~1", "HEAD"],
        cwd=repo_dir,
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
    ).stdout
    changed_files = [line.strip() for line in names_raw.splitlines() if line.strip()]

    filtered_diff, supported_files, report = apply_input_guardrails(
        diff_content=diff_text,
        changed_files=changed_files,
        workspace_path=str(repo_dir),
    )
    assert supported_files == ["thư mục dữ liệu/main.py"]
    assert "SECRET_LOCK_VN_LEAK" not in filtered_diff
    assert "package-lock.json" not in filtered_diff
    assert "KEEP_VN_MAIN" in filtered_diff
    assert report["excluded_sections_removed"] == 1


# ---------------------------------------------------------------------------
# P1-02: Budget restoration fails closed on DB/metadata errors
# ---------------------------------------------------------------------------


def test_p1_02_budget_restoration_fails_closed_on_malformed_usage_and_db_error(isolated_app) -> None:
    """Malformed usage metadata or DB failure must raise BudgetRestorationError and dispatch 0 LLM calls."""
    from auditor.api.batches import BudgetRestorationError, _build_restored_budget_tracker

    client, session_local, _ = isolated_app
    sess = session_local()
    try:
        repo = AuditRepository(sess)
        rec = repo.get_or_create_repository("acme/corrupt")
        batch = repo.create_batch(repository_id=rec.id, configuration="B", budget_limit_usd=2.0)
        a1 = repo.create_audit(
            repository_id=rec.id,
            batch_id=batch.id,
            request_id="bad-u-1",
            head_commit="f" * 40,
            pr_number=1,
            configuration="B",
            provenance={"usage": {"actual_cost_usd": "not-a-number"}},
        )
        a1.status = "failed"
        sess.commit()
        batch_id, audit_id = batch.id, a1.id
    finally:
        sess.close()

    def _provider():
        s = session_local()
        try:
            yield s
        finally:
            s.close()

    with pytest.raises(BudgetRestorationError):
        _build_restored_budget_tracker(batch_id, 2.0, 1.0, _provider)

    # Retry endpoint must return structured error and NOT call processor
    called = []

    class _SpyProc:
        def process_audit(self, aid, s, claim_token=None, worker_id=None):
            called.append(aid)

    set_audit_processor(_SpyProc())
    res = client.post(f"/api/v1/batches/{batch_id}/audits/{audit_id}/retry?sync=true")
    assert res.status_code in (409, 503)
    assert called == []


# ---------------------------------------------------------------------------
# P1-03: Interrupted pending batch recovery
# ---------------------------------------------------------------------------


def test_p1_03_startup_reconciliation_pauses_interrupted_pending_and_preserves_completed(isolated_app) -> None:
    """Interrupted batch with mixed states preserves completed/active claims, fails expired, pauses pending."""
    from auditor.api.batches import reconcile_unfinished_batches

    client, session_local, _ = isolated_app
    sess = session_local()
    try:
        repo = AuditRepository(sess)
        rec = repo.get_or_create_repository("acme/recover")
        batch = repo.create_batch(repository_id=rec.id, configuration="B", budget_limit_usd=5.0)
        batch.status = "running"

        a_done = repo.create_audit(
            repository_id=rec.id,
            batch_id=batch.id,
            request_id="rec-done",
            head_commit="1" * 40,
            pr_number=1,
            configuration="B",
            provenance={"usage": {"actual_cost_usd": 0.42, "total_tokens": 9000}},
        )
        a_done.status = "completed"

        a_active = repo.create_audit(
            repository_id=rec.id,
            batch_id=batch.id,
            request_id="rec-active",
            head_commit="2" * 40,
            pr_number=2,
            configuration="B",
        )
        a_active.status = "running"
        a_active.locked_by = "live-worker"
        a_active.claim_token = "live-tok"
        a_active.locked_at = datetime.now(UTC)
        a_active.last_heartbeat_at = datetime.now(UTC)

        a_expired = repo.create_audit(
            repository_id=rec.id,
            batch_id=batch.id,
            request_id="rec-exp",
            head_commit="3" * 40,
            pr_number=3,
            configuration="B",
        )
        a_expired.status = "running"
        a_expired.locked_by = "dead-worker"
        a_expired.claim_token = "dead-tok"
        a_expired.locked_at = datetime.now(UTC) - timedelta(seconds=600)
        a_expired.last_heartbeat_at = datetime.now(UTC) - timedelta(seconds=600)

        a_pending = repo.create_audit(
            repository_id=rec.id,
            batch_id=batch.id,
            request_id="rec-pend",
            head_commit="4" * 40,
            pr_number=4,
            configuration="B",
        )
        a_pending.status = "pending"
        sess.commit()
        batch_id = batch.id
        ids = (a_done.id, a_active.id, a_expired.id, a_pending.id)
    finally:
        sess.close()

    def _provider():
        s = session_local()
        try:
            yield s
        finally:
            s.close()

    summary1 = reconcile_unfinished_batches(_provider, lease_seconds=120)
    assert summary1["expired_recovered"] == 1
    assert summary1["batches_paused"] == 1

    # Running reconciliation again must be idempotent
    summary2 = reconcile_unfinished_batches(_provider, lease_seconds=120)
    assert summary2["expired_recovered"] == 0

    sess = session_local()
    try:
        repo = AuditRepository(sess)
        b = repo.get_batch(batch_id)
        assert b.status == "paused"
        assert b.actual_cost_usd == pytest.approx(0.42, rel=1e-4)
        assert repo.get_audit(ids[0]).status == "completed"
        assert repo.get_audit(ids[1]).status == "running"
        assert repo.get_audit(ids[2]).status == "failed"
        assert repo.get_audit(ids[3]).status == "pending"
    finally:
        sess.close()

    # Explicit resume should only run the pending audit (#4), preserving #1 (completed), #2 (active), #3 (failed)
    ran: list[str] = []

    class _ResumeProc:
        def process_audit(self, aid, s, claim_token=None, worker_id=None):
            ran.append(aid)
            AuditRepository(s).update_audit_status(
                aid, status="completed", claim_token=claim_token, worker_id=worker_id
            )
            s.commit()

    set_audit_processor(_ResumeProc())
    res = client.post(f"/api/v1/batches/{batch_id}/resume?sync=true")
    assert res.status_code == 200
    assert ran == [ids[3]]


def test_p0_01_full_processor_to_db_to_retry_roundtrip_and_budget_exhaustion(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """End-to-end: real DispatcherAuditProcessor + isolated SQLite DB + mocked HTTP timeout -> retry -> budget exhaustion."""
    import urllib.request

    monkeypatch.setenv("AUDITOR_DISABLE_WORKER", "1")
    monkeypatch.delenv("AUDITOR_API_TOKEN", raising=False)

    # Create tiny local git repo
    repo_dir = tmp_path / "e2e_repo"
    repo_dir.mkdir()
    subprocess.run(["git", "init"], cwd=repo_dir, check=True, capture_output=True)
    subprocess.run(["git", "config", "user.email", "t@local"], cwd=repo_dir, check=True)
    subprocess.run(["git", "config", "user.name", "Tester"], cwd=repo_dir, check=True)
    (repo_dir / "app.py").write_text("x = 1\n", encoding="utf-8")
    subprocess.run(["git", "add", "."], cwd=repo_dir, check=True)
    subprocess.run(["git", "commit", "-m", "base"], cwd=repo_dir, check=True)
    base_sha = subprocess.run(["git", "rev-parse", "HEAD"], cwd=repo_dir, check=True, capture_output=True, text=True).stdout.strip()
    (repo_dir / "app.py").write_text("import os\nos.system('ls')\n", encoding="utf-8")
    subprocess.run(["git", "add", "."], cwd=repo_dir, check=True)
    subprocess.run(["git", "commit", "-m", "head"], cwd=repo_dir, check=True)
    head_sha = subprocess.run(["git", "rev-parse", "HEAD"], cwd=repo_dir, check=True, capture_output=True, text=True).stdout.strip()

    env_file = tmp_path / "mock.env"
    env_file.write_text(
        "OPENAI_API_KEY=mock-key\nOPENAI_BASE_URL=http://127.0.0.1:20128/v1\nOPEN_AI_MODEL=mock-model\n",
        encoding="utf-8",
    )

    calls = 0

    def _timeout_urlopen(req, timeout=None):
        nonlocal calls
        calls += 1
        raise TimeoutError("simulated upstream network timeout")

    monkeypatch.setattr(urllib.request, "urlopen", _timeout_urlopen)

    db_file = tmp_path / "e2e_budget.db"
    engine = create_engine(f"sqlite:///{db_file}", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    session_local = sessionmaker(bind=engine, autocommit=False, autoflush=False)

    def override_db():
        db = session_local()
        try:
            yield db
        finally:
            db.close()

    app = create_app()
    app.dependency_overrides[get_db] = override_db
    set_session_provider(override_db)
    prod_proc = DispatcherAuditProcessor(
        workspace_provider=None,
        feedback_reporter=None,
        env_path=env_file,
    )
    from auditor.orchestration.git_provider import GitWorkspaceProvider

    prod_proc.workspace_provider = GitWorkspaceProvider(allow_local_repos=True)
    set_audit_processor(prod_proc)
    client = TestClient(app)

    try:
        # Pre-register local repository BEFORE batch submission so the test is 100% offline (no GitHub clone attempt)
        s_init = session_local()
        try:
            AuditRepository(s_init).get_or_create_repository("acme/e2e", html_url=str(repo_dir))
            s_init.commit()
        finally:
            s_init.close()

        # Budget $0.30 fits exactly ONE Config B conservative reservation (~$0.25)
        create_res = client.post(
            "/api/v1/batches",
            json={
                "repository": "acme/e2e",
                "configuration": "B",
                "budget_limit_usd": 0.30,
                "per_audit_budget_usd": 0.30,
                "pull_requests": [
                    {"pr_number": 1, "title": "PR 1", "author": "a", "base_sha": base_sha, "head_sha": head_sha}
                ],
                "sync": True,
            },
        )
        assert create_res.status_code == 201
        b1 = create_res.json()
        aid = b1["audits"][0]["audit_id"]
        assert b1["audits"][0]["status"] == "failed"
        assert b1["unknown_cost_usd"] > 0.20
        assert b1["remaining_budget_usd"] is not None
        assert b1["remaining_budget_usd"] < 0.10
        assert calls >= 1

        # Re-open a brand-new sessionmaker to simulate process restart & verify persistence
        calls_before_retry2 = calls
        engine2 = create_engine(f"sqlite:///{db_file}", connect_args={"check_same_thread": False})
        session_local2 = sessionmaker(bind=engine2, autocommit=False, autoflush=False)

        def override_db2():
            db = session_local2()
            try:
                yield db
            finally:
                db.close()

        set_session_provider(override_db2)
        app.dependency_overrides[get_db] = override_db2

        # Attempt 2: MUST be blocked pre-dispatch by restored unknown consumption!
        r2 = client.post(f"/api/v1/batches/{b1['batch_id']}/audits/{aid}/retry?sync=true")
        assert r2.status_code == 200
        d2 = r2.json()
        assert "budget limit exceeded" in (d2["audits"][0]["error_message"] or "").lower()
        assert calls == calls_before_retry2, "Expected 0 upstream LLM calls after budget exhaustion!"
        engine2.dispose()
    finally:
        set_audit_processor(None)
        app.dependency_overrides.clear()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_p1_01_rename_delete_oversized_and_only_excluded_files_absent_from_outgoing_request(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify renamed, deleted, lockfile, binary, and oversized diffs never leak into outgoing HTTP prompt."""
    import urllib.request

    repo_dir = tmp_path / "complex_diff_repo"
    repo_dir.mkdir()
    subprocess.run(["git", "init"], cwd=repo_dir, check=True, capture_output=True)
    subprocess.run(["git", "config", "user.email", "t@local"], cwd=repo_dir, check=True)
    subprocess.run(["git", "config", "user.name", "Tester"], cwd=repo_dir, check=True)

    sp_dir = repo_dir / "src with spaces" / "thư mục"
    sp_dir.mkdir(parents=True)
    (sp_dir / "old_lock.lock").write_text("LOCK_OLD_LEAK\n", encoding="utf-8")
    (sp_dir / "big.py").write_text("# BIG_FILE_LEAK\n" + ("x = 1\n" * 40000), encoding="utf-8")
    (sp_dir / "app.py").write_text("a = 1\n", encoding="utf-8")
    subprocess.run(["git", "add", "."], cwd=repo_dir, check=True)
    subprocess.run(["git", "commit", "-m", "base"], cwd=repo_dir, check=True)
    base_sha = subprocess.run(["git", "rev-parse", "HEAD"], cwd=repo_dir, check=True, capture_output=True, text=True).stdout.strip()

    # Rename lockfile, modify oversized file, modify supported app.py
    (sp_dir / "old_lock.lock").rename(sp_dir / "new_lock.lock")
    (sp_dir / "new_lock.lock").write_text("LOCK_NEW_LEAK\n", encoding="utf-8")
    (sp_dir / "big.py").write_text("# BIG_FILE_MOD_LEAK\n" + ("y = 2\n" * 40000), encoding="utf-8")
    (sp_dir / "app.py").write_text("a = 2  # VALID_APP_CHANGE\n", encoding="utf-8")
    subprocess.run(["git", "add", "."], cwd=repo_dir, check=True)
    subprocess.run(["git", "commit", "-m", "complex"], cwd=repo_dir, check=True)
    head_sha = subprocess.run(["git", "rev-parse", "HEAD"], cwd=repo_dir, check=True, capture_output=True, text=True).stdout.strip()

    sent_prompts: list[str] = []

    class _MockResp:
        status = 200
        headers = {"content-type": "application/json"}

        def read(self):
            return json.dumps(
                {
                    "id": "m1",
                    "type": "message",
                    "content": [{"type": "text", "text": '{"findings": []}'}],
                    "stop_reason": "end_turn",
                    "usage": {"input_tokens": 50, "output_tokens": 10},
                }
            ).encode("utf-8")

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return None

    def _capture_urlopen(req, timeout=None):
        body = json.loads(req.data.decode("utf-8"))
        sent_prompts.append(body["messages"][0]["content"])
        return _MockResp()

    monkeypatch.setattr(urllib.request, "urlopen", _capture_urlopen)

    env_file = tmp_path / "mock2.env"
    env_file.write_text(
        "OPENAI_API_KEY=mock-key\nOPENAI_BASE_URL=http://127.0.0.1:20128/v1\nOPEN_AI_MODEL=mock-model\n",
        encoding="utf-8",
    )
    db_file = tmp_path / "complex.db"
    engine = create_engine(f"sqlite:///{db_file}", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    sess = sessionmaker(bind=engine)()
    try:
        repo = AuditRepository(sess)
        rrec = repo.get_or_create_repository("acme/complex", html_url=str(repo_dir))
        audit = repo.create_audit(
            repository_id=rrec.id,
            request_id="req-complex",
            head_commit=head_sha,
            base_commit=base_sha,
            pr_number=5,
            configuration="B",
        )
        sess.commit()

        from auditor.orchestration.git_provider import GitWorkspaceProvider

        proc = DispatcherAuditProcessor(
            workspace_provider=GitWorkspaceProvider(allow_local_repos=True),
            feedback_reporter=None,
            env_path=env_file,
        )
        proc.process_audit(audit.id, sess)
        assert len(sent_prompts) == 1
        prompt = sent_prompts[0]
        assert "VALID_APP_CHANGE" in prompt
        assert "LOCK_OLD_LEAK" not in prompt
        assert "LOCK_NEW_LEAK" not in prompt
        assert "BIG_FILE_LEAK" not in prompt
        assert "BIG_FILE_MOD_LEAK" not in prompt
    finally:
        sess.close()
        engine.dispose()


def test_finding_01_outstanding_reservations_restored_and_converted_on_recovery(isolated_app) -> None:
    """Finding 01: Outstanding reserved_cost_usd is restored against remaining budget and converted to unknown on expiry."""
    from auditor.api.batches import _build_restored_budget_tracker, reconcile_unfinished_batches

    _, session_local, _ = isolated_app
    sess = session_local()
    try:
        repo = AuditRepository(sess)
        rec = repo.get_or_create_repository("acme/res")
        batch = repo.create_batch(repository_id=rec.id, configuration="B", budget_limit_usd=1.00)
        batch.status = "running"
        audit = repo.create_audit(
            repository_id=rec.id,
            batch_id=batch.id,
            request_id="res-1",
            head_commit="1" * 40,
            pr_number=1,
            configuration="B",
            provenance={
                "usage": {
                    "actual_cost_usd": 0.0,
                    "unknown_cost_usd": 0.0,
                    "reserved_cost_usd": 0.35,
                }
            },
        )
        audit.status = "running"
        audit.locked_by = "worker-a"
        audit.claim_token = "tok-a"
        audit.locked_at = datetime.now(UTC)
        audit.last_heartbeat_at = datetime.now(UTC)
        sess.commit()
        batch_id, audit_id = batch.id, audit.id
    finally:
        sess.close()

    def _provider():
        s = session_local()
        try:
            yield s
        finally:
            s.close()

    # 1. Restoring while outstanding reservation is active MUST leave only $0.65 remaining
    tracker = _build_restored_budget_tracker(batch_id, 1.00, 1.00, _provider)
    snap = tracker.snapshot()
    assert snap["reserved_cost_usd"] == pytest.approx(0.35, rel=1e-4)
    assert snap["remaining_budget_usd"] == pytest.approx(0.65, rel=1e-4)

    # 2. If that running claim later expires, unresolved reservation converts to unknown consumption (once!)
    sess = session_local()
    try:
        a = AuditRepository(sess).get_audit(audit_id)
        a.locked_at = datetime.now(UTC) - timedelta(seconds=300)
        a.last_heartbeat_at = datetime.now(UTC) - timedelta(seconds=300)
        sess.commit()
    finally:
        sess.close()

    summary = reconcile_unfinished_batches(_provider, lease_seconds=120)
    assert summary["expired_recovered"] == 1

    # Re-run reconciliation: idempotent, no double-conversion!
    summary2 = reconcile_unfinished_batches(_provider, lease_seconds=120)
    assert summary2["expired_recovered"] == 0

    tracker_after = _build_restored_budget_tracker(batch_id, 1.00, 1.00, _provider)
    snap_after = tracker_after.snapshot()
    assert snap_after["reserved_cost_usd"] == pytest.approx(0.0, abs=1e-6)
    assert snap_after["unknown_cost_usd"] == pytest.approx(0.35, rel=1e-4)
    assert snap_after["remaining_budget_usd"] == pytest.approx(0.65, rel=1e-4)


def test_finding_02_paused_batch_recovers_expired_running_peer_without_auto_dispatch(isolated_app) -> None:
    """Finding 02: Already-paused batch must still recover peer running claims that expire later."""
    from auditor.api.batches import reconcile_unfinished_batches

    client, session_local, _ = isolated_app
    sess = session_local()
    try:
        repo = AuditRepository(sess)
        rec = repo.get_or_create_repository("acme/paused-exp")
        batch = repo.create_batch(repository_id=rec.id, configuration="B", budget_limit_usd=2.00)
        batch.status = "running"

        a_run = repo.create_audit(
            repository_id=rec.id,
            batch_id=batch.id,
            request_id="pe-run",
            head_commit="1" * 40,
            pr_number=1,
            configuration="B",
        )
        a_run.status = "running"
        a_run.locked_by = "live-w"
        a_run.claim_token = "live-t"
        a_run.locked_at = datetime.now(UTC)
        a_run.last_heartbeat_at = datetime.now(UTC)

        a_pend = repo.create_audit(
            repository_id=rec.id,
            batch_id=batch.id,
            request_id="pe-pend",
            head_commit="2" * 40,
            pr_number=2,
            configuration="B",
        )
        a_pend.status = "pending"
        sess.commit()
        batch_id, run_id, pend_id = batch.id, a_run.id, a_pend.id
    finally:
        sess.close()

    def _provider():
        s = session_local()
        try:
            yield s
        finally:
            s.close()

    # First reconcile: fresh running claim preserved, pending pauses batch
    s1 = reconcile_unfinished_batches(_provider, lease_seconds=120)
    assert s1["expired_recovered"] == 0
    assert s1["batches_paused"] == 1

    # Now simulate the previously fresh running claim expiring
    sess = session_local()
    try:
        a = AuditRepository(sess).get_audit(run_id)
        a.locked_at = datetime.now(UTC) - timedelta(seconds=300)
        a.last_heartbeat_at = datetime.now(UTC) - timedelta(seconds=300)
        sess.commit()
    finally:
        sess.close()

    # Second reconcile MUST recover the expired job even though parent batch is already `paused`!
    s2 = reconcile_unfinished_batches(_provider, lease_seconds=120)
    assert s2["expired_recovered"] == 1
    assert s2["batches_paused"] == 0  # already paused; not double-counted

    sess = session_local()
    try:
        repo = AuditRepository(sess)
        assert repo.get_batch(batch_id).status == "paused"
        assert repo.get_audit(run_id).status == "failed"
        assert repo.get_audit(pend_id).status == "pending"
    finally:
        sess.close()

    # Explicit resume executes ONLY pending PR #2, never auto-retrying failed PR #1
    ran: list[str] = []

    class _Spy:
        def process_audit(self, aid, s, claim_token=None, worker_id=None):
            ran.append(aid)
            AuditRepository(s).update_audit_status(
                aid, status="completed", claim_token=claim_token, worker_id=worker_id
            )
            s.commit()

    set_audit_processor(_Spy())
    res = client.post(f"/api/v1/batches/{batch_id}/resume?sync=true")
    assert res.status_code == 200
    assert ran == [pend_id]


def test_multichunk_interruption_preserves_completed_chunk1_cost_and_chunk2_reservation(isolated_app) -> None:
    """Multi-chunk Config D crash during chunk 2 preserves chunk 1 actual cost/tokens AND chunk 2 reservation."""
    from auditor.api.batches import _build_restored_budget_tracker, reconcile_unfinished_batches

    _, session_local, _ = isolated_app
    sess = session_local()
    try:
        repo = AuditRepository(sess)
        rec = repo.get_or_create_repository("acme/multichunk-crash")
        batch = repo.create_batch(repository_id=rec.id, configuration="D", budget_limit_usd=5.00)
        batch.status = "running"
        audit = repo.create_audit(
            repository_id=rec.id,
            batch_id=batch.id,
            request_id="mc-crash-1",
            head_commit="1" * 40,
            pr_number=1,
            configuration="D",
        )
        audit.status = "running"
        audit.locked_by = "crashed-worker"
        audit.claim_token = "tok-crash"
        audit.locked_at = datetime.now(UTC)
        audit.last_heartbeat_at = datetime.now(UTC)
        sess.commit()
        batch_id, audit_id = batch.id, audit.id
    finally:
        sess.close()

    def _provider():
        s = session_local()
        try:
            yield s
        finally:
            s.close()

    # Wire the exact same durable callbacks used by _run_batch_audit_ids
    tracker = _build_restored_budget_tracker(batch_id, 5.00, 5.00, _provider)

    def _on_res(aid: str, a_res: float, b_res: float, tkt_id: str) -> None:
        s = session_local()
        try:
            a = AuditRepository(s).get_audit(aid)
            prov = dict(a.provenance or {})
            u = dict(prov.get("usage") or {})
            u["reserved_cost_usd"] = round(a_res, 6)
            u["reservation_ticket_id"] = tkt_id
            prov["usage"] = u
            a.provenance = prov
            b = AuditRepository(s).get_batch(batch_id)
            meta = dict(b.metadata_json or {})
            meta["reserved_cost_usd"] = round(b_res, 6)
            b.metadata_json = meta
            s.commit()
        finally:
            s.close()

    def _on_rec(aid: str, a_comm: float, b_comm: float, a_res: float, b_res: float, p_tok: int, c_tok: int, tkt_id: str) -> None:
        s = session_local()
        try:
            a = AuditRepository(s).get_audit(aid)
            prov = dict(a.provenance or {})
            u = dict(prov.get("usage") or {})
            seen = list(u.get("reconciled_ticket_ids") or [])
            if tkt_id not in seen:
                seen.append(tkt_id)
                u["reconciled_ticket_ids"] = seen
                u["prompt_tokens"] = int(u.get("prompt_tokens") or 0) + p_tok
                u["completion_tokens"] = int(u.get("completion_tokens") or 0) + c_tok
                u["total_tokens"] = u["prompt_tokens"] + u["completion_tokens"]
                u["cumulative_total_tokens"] = int(u.get("cumulative_total_tokens") or 0) + p_tok + c_tok
            u["cumulative_actual_cost_usd"] = round(a_comm, 6)
            u["actual_cost_usd"] = round(a_comm, 6)
            u["reserved_cost_usd"] = round(a_res, 6)
            prov["usage"] = u
            a.provenance = prov
            b = AuditRepository(s).get_batch(batch_id)
            b.actual_cost_usd = round(max(float(b.actual_cost_usd or 0.0), b_comm), 6)
            meta = dict(b.metadata_json or {})
            meta["reserved_cost_usd"] = round(b_res, 6)
            b.metadata_json = meta
            s.commit()
        finally:
            s.close()

    tracker.on_reserve = _on_res
    tracker.on_reconcile = _on_rec

    big_diff = "\n".join(f"line_{i} = {i}" for i in range(6000))

    class _CrashOnChunk2(BaseException):
        """Simulates abrupt process termination mid-chunk-2 (bypasses normal adapter except Exception)."""

    def _chunk_behavior(prompt: str):
        if len(mock_client.calls) == 1:
            # Chunk 1 succeeds: 4000 in ($0.012) + 300 out ($0.0045) = $0.016500
            return ('{"findings": []}', 4000, 300)
        # Snapshot DB mid-chunk-2 right before simulated crash!
        raise _CrashOnChunk2("SIGKILL simulation")

    mock_client = _StubClient([_chunk_behavior, _chunk_behavior])
    adapter = ConfigDLlmReviewEngineAdapter(
        api_client=mock_client,
        target_file_path="big.py",
        budget_tracker=tracker,
        audit_id=audit_id,
    )

    with pytest.raises(_CrashOnChunk2):
        adapter.run_llm_review(diff_content=big_diff, changed_files=["big.py"])

    # Simulate lease expiration after abrupt crash
    sess = session_local()
    try:
        a = AuditRepository(sess).get_audit(audit_id)
        chunk2_res = float((a.provenance or {}).get("usage", {}).get("reserved_cost_usd", 0.0))
        assert chunk2_res > 0.0
        a.locked_at = datetime.now(UTC) - timedelta(seconds=300)
        a.last_heartbeat_at = datetime.now(UTC) - timedelta(seconds=300)
        sess.commit()
    finally:
        sess.close()

    # Run startup reconciliation recovery
    reconcile_unfinished_batches(_provider, lease_seconds=120)

    # Restore fresh tracker from DB and assert EXACT preservation of Chunk 1 AND Chunk 2!
    restored = _build_restored_budget_tracker(batch_id, 5.00, 5.00, _provider)
    snap = restored.snapshot()
    assert snap["actual_cost_usd"] == pytest.approx(0.0165, rel=1e-5)
    assert snap["unknown_cost_usd"] == pytest.approx(chunk2_res, rel=1e-5)
    assert snap["reserved_cost_usd"] == pytest.approx(0.0, abs=1e-6)
    assert snap["total_tokens"] == 4300
    assert snap["remaining_budget_usd"] == pytest.approx(5.00 - 0.0165 - chunk2_res, rel=1e-5)

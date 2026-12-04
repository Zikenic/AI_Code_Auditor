"""Tests for Week 10 MVP features: caching, commit superseding, history/feedback/repo APIs, and CI CLI."""

from __future__ import annotations

import hashlib
import hmac
import json
import sys
import time
from pathlib import Path
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from auditor.api.app import create_app
from auditor.api.processor import DispatcherAuditProcessor, IAuditProcessor
from auditor.api.webhooks import get_audit_processor, set_audit_processor, set_session_provider
from auditor.db.models import Base
from auditor.db.repository import AuditRepository
from auditor.db.session import get_db
from auditor.models.config import AuditConfiguration
from auditor.models.finding import ConfidenceLevel, DetectionLayer, PredictedFinding, SeverityLevel
from auditor.models.result import AuditRunResult, AuditStatus

TEST_SECRET = "week10-test-secret"


def _sign(body: bytes) -> str:
    digest = hmac.new(TEST_SECRET.encode("utf-8"), body, hashlib.sha256).hexdigest()
    return f"sha256={digest}"


class _PersistOneFindingProcessor(IAuditProcessor):
    """Test processor that persists one finding and marks the audit completed."""

    def __init__(self):
        self.calls: list[str] = []

    def process_audit(self, audit_id: str, session, claim_token=None, worker_id=None) -> None:
        self.calls.append(audit_id)
        repo = AuditRepository(session)
        finding = PredictedFinding(
            finding_id=f"{audit_id}-f1",
            detection_layer=DetectionLayer.DETERMINISTIC_STATIC,
            tool_name="ruff",
            category_id=5,
            primary_cwe="CWE-798",
            file_path="app/auth.py",
            start_line=12,
            end_line=12,
            severity=SeverityLevel.HIGH,
            confidence=ConfidenceLevel.HIGH,
            title="Hardcoded credential",
            description="Password literal assigned directly.",
            suggestion="Load from environment variable.",
        )
        repo.persist_findings(audit_id, [finding])
        repo.update_audit_status(audit_id, status="completed", duration_seconds=0.25)
        session.commit()


@pytest.fixture
def api_client(monkeypatch, tmp_path):
    monkeypatch.setenv("GITHUB_WEBHOOK_SECRET", TEST_SECRET)

    db_file = tmp_path / "week10.db"
    engine = create_engine(f"sqlite:///{db_file}", connect_args={"check_same_thread": False})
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

    proc = _PersistOneFindingProcessor()
    set_audit_processor(proc)
    set_session_provider(override_get_db)

    app = create_app()
    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_audit_processor] = lambda: proc

    with TestClient(app) as client:
        client.mock_proc = proc
        client.session_factory = session_factory
        yield client

    Base.metadata.drop_all(bind=engine)
    set_audit_processor(None)
    set_session_provider(get_db)


def test_supersede_older_pr_audits_and_suppress_feedback(api_client, tmp_path):
    session = api_client.session_factory()
    repo = AuditRepository(session)
    r = repo.get_or_create_repository("acme/webapp")

    old_pending = repo.create_audit(
        repository_id=r.id,
        request_id="req-old-pending",
        head_commit="1" * 40,
        pr_number=7,
        configuration="A",
    )
    old_running = repo.create_audit(
        repository_id=r.id,
        request_id="req-old-running",
        head_commit="2" * 40,
        pr_number=7,
        configuration="A",
        provenance={"workspace_path": str(tmp_path)},
    )
    repo.update_audit_status(old_running.id, status="running")

    # Supersede old_pending before execution
    mid_audit = repo.create_audit(
        repository_id=r.id,
        request_id="req-mid",
        head_commit="2" * 40,
        pr_number=7,
        configuration="A",
    )
    count = repo.supersede_older_pr_audits(r.id, 7, "2" * 40, mid_audit.id)
    session.commit()

    assert count == 1
    assert repo.get_audit(old_pending.id).status == "superseded"
    assert repo.get_audit(old_pending.id).superseded_by_audit_id == mid_audit.id

    # Supersede old_running mid-run during dispatcher.dispatch
    def _dispatch_and_supersede(req):
        newer = repo.create_audit(
            repository_id=r.id,
            request_id="req-new",
            head_commit="3" * 40,
            pr_number=7,
            configuration="A",
        )
        repo.supersede_older_pr_audits(r.id, 7, "3" * 40, newer.id)
        session.commit()
        return AuditRunResult(
            run_id="run-sup",
            request_id=old_running.request_id,
            configuration=AuditConfiguration.A,
            status=AuditStatus.SUCCESS,
            findings=[],
        )

    mock_dispatcher = MagicMock()
    mock_dispatcher.dispatch.side_effect = _dispatch_and_supersede
    mock_reporter = MagicMock()
    processor = DispatcherAuditProcessor(
        dispatcher=mock_dispatcher,
        feedback_reporter=mock_reporter,
    )
    processor.process_audit(old_running.id, session)

    assert repo.is_audit_superseded(old_running.id) is True
    mock_reporter.publish_audit_feedback.assert_not_called()
    refreshed = repo.get_audit(old_running.id)
    assert refreshed.provenance.get("feedback_suppressed_reason") == "superseded_by_newer_commit"
    session.close()


def test_webhook_cache_hit_reuses_completed_audit(api_client):
    payload = {
        "action": "opened",
        "number": 12,
        "repository": {"full_name": "acme/cache-repo", "html_url": "https://github.com/acme/cache-repo"},
        "pull_request": {
            "number": 12,
            "head": {"sha": "a" * 40},
            "base": {"sha": "b" * 40},
        },
    }
    body = json.dumps(payload).encode("utf-8")
    sig = _sign(body)

    # First delivery runs processor and completes
    r1 = api_client.post(
        "/api/v1/webhooks/github",
        content=body,
        headers={
            "X-GitHub-Event": "pull_request",
            "X-Hub-Signature-256": sig,
            "X-GitHub-Delivery": "deliv-cache-1",
            "Content-Type": "application/json",
        },
    )
    assert r1.status_code == 202
    first_id = r1.json()["audit_id"]
    for _ in range(40):
        if api_client.get(f"/api/v1/audits/{first_id}").json()["status"] == "completed":
            break
        time.sleep(0.05)
    assert api_client.get(f"/api/v1/audits/{first_id}").json()["status"] == "completed"
    assert len(api_client.mock_proc.calls) == 1

    # Different delivery for exact same (repo, head_commit, configuration) hits cache
    r2 = api_client.post(
        "/api/v1/webhooks/github",
        content=body,
        headers={
            "X-GitHub-Event": "pull_request",
            "X-Hub-Signature-256": sig,
            "X-GitHub-Delivery": "deliv-cache-2",
            "Content-Type": "application/json",
        },
    )
    assert r2.status_code == 202
    d2 = r2.json()
    assert d2["status"] == "completed"
    assert "Cache hit" in d2["message"]
    assert d2["audit_id"] != first_id
    # Processor must NOT have been invoked a second time
    assert len(api_client.mock_proc.calls) == 1

    detail = api_client.get(f"/api/v1/audits/{d2['audit_id']}").json()
    assert detail["cache_hit_from_audit_id"] == first_id
    assert detail["finding_count"] == 1
    assert detail["findings"][0]["primary_cwe"] == "CWE-798"


def test_list_audits_and_finding_feedback_endpoints(api_client):
    session = api_client.session_factory()
    repo = AuditRepository(session)
    r1 = repo.get_or_create_repository("org/alpha")
    r2 = repo.get_or_create_repository("org/beta")

    a1 = repo.create_audit(r1.id, "req-1", "1" * 40, pr_number=1, configuration="A")
    repo.persist_findings(
        a1.id,
        [
            PredictedFinding(
                finding_id="f-alpha-1",
                detection_layer=DetectionLayer.DETERMINISTIC_STATIC,
                tool_name="ruff",
                category_id=5,
                primary_cwe="CWE-798",
                file_path="a.py",
                start_line=5,
                end_line=5,
                severity=SeverityLevel.HIGH,
                confidence=ConfidenceLevel.HIGH,
                title="Hardcoded secret",
                description="Literal secret",
            )
        ],
    )
    repo.update_audit_status(a1.id, status="completed", duration_seconds=1.1)

    a2 = repo.create_audit(r2.id, "req-2", "2" * 40, pr_number=2, configuration="D")
    repo.update_audit_status(a2.id, status="failed", error_message="boom")
    a1_id = a1.id
    session.commit()
    session.close()

    # List all
    res_all = api_client.get("/api/v1/audits")
    assert res_all.status_code == 200
    assert res_all.json()["total"] == 2

    # Filter by repository and status
    res_filtered = api_client.get("/api/v1/audits", params={"repository": "org/alpha", "status": "completed"})
    assert res_filtered.status_code == 200
    assert res_filtered.json()["total"] == 1
    assert res_filtered.json()["items"][0]["audit_id"] == a1_id

    # Pagination
    res_page = api_client.get("/api/v1/audits", params={"limit": 1, "offset": 1})
    assert res_page.status_code == 200
    assert res_page.json()["total"] == 2
    assert len(res_page.json()["items"]) == 1

    # Valid finding feedback
    fb_res = api_client.patch(
        "/api/v1/findings/f-alpha-1/feedback",
        json={
            "verification_status": "false_positive",
            "feedback_note": "Test fixture only",
            "feedback_by": "khai",
        },
    )
    assert fb_res.status_code == 200
    fb_data = fb_res.json()
    assert fb_data["verification_status"] == "false_positive"
    assert fb_data["feedback_note"] == "Test fixture only"
    assert fb_data["feedback_by"] == "khai"
    assert fb_data["feedback_at"] is not None

    # Invalid status -> 422
    bad_fb = api_client.patch(
        "/api/v1/findings/f-alpha-1/feedback",
        json={"verification_status": "invalid_state"},
    )
    assert bad_fb.status_code == 422

    # Unknown finding -> 404
    missing_fb = api_client.patch(
        "/api/v1/findings/does-not-exist/feedback",
        json={"verification_status": "confirmed"},
    )
    assert missing_fb.status_code == 404


def test_repository_config_endpoints(api_client):
    put_res = api_client.put(
        "/api/v1/repositories/acme/service/config",
        json={
            "default_configuration": "D",
            "config": {"min_severity": "medium", "max_api_cost_usd": 1.5},
        },
    )
    assert put_res.status_code == 200
    data = put_res.json()
    assert data["full_name"] == "acme/service"
    assert data["default_configuration"] == "D"
    assert data["config"]["min_severity"] == "medium"

    list_res = api_client.get("/api/v1/repositories")
    assert list_res.status_code == 200
    assert len(list_res.json()) == 1

    get_res = api_client.get("/api/v1/repositories/acme/service/config")
    assert get_res.status_code == 200
    assert get_res.json()["default_configuration"] == "D"

    missing_res = api_client.get("/api/v1/repositories/acme/missing/config")
    assert missing_res.status_code == 404


def test_run_ci_audit_cli(tmp_path: Path):
    tools_dir = Path(__file__).resolve().parents[1] / "tools"
    if str(tools_dir) not in sys.path:
        sys.path.insert(0, str(tools_dir))
    import run_ci_audit

    vuln_file = tmp_path / "settings.py"
    vuln_file.write_text('API_SECRET = "hardcoded_secret_value_12345"\n', encoding="utf-8")

    out_json = tmp_path / "out" / "audit-report.json"
    out_md = tmp_path / "out" / "audit-report.md"

    rc = run_ci_audit.main(
        [
            "--workspace",
            str(tmp_path),
            "--repo",
            "acme/demo",
            "--head-commit",
            "a" * 40,
            "--config",
            "A",
            "--output-json",
            str(out_json),
            "--output-markdown",
            str(out_md),
        ]
    )
    assert rc == 0
    assert out_json.is_file()
    assert out_md.is_file()

    report = json.loads(out_json.read_text(encoding="utf-8"))
    assert report["configuration"] == "A"
    assert report["status"] == "success"
    assert report["finding_count"] >= 1

    md_text = out_md.read_text(encoding="utf-8")
    assert "AI Code Auditor" in md_text
    assert "| File:Line | Severity | CWE | Title | Suggestion |" in md_text


def test_run_ci_audit_config_d_with_mock_llm(tmp_path: Path, monkeypatch):
    """Finding 1 regression: Config D must pass repo_context via dedicated adapter without degrading to PARTIAL."""
    tools_dir = Path(__file__).resolve().parents[1] / "tools"
    if str(tools_dir) not in sys.path:
        sys.path.insert(0, str(tools_dir))
    import run_ci_audit

    (tmp_path / "helper.py").write_text(
        "def sanitize_query(val: str) -> str:\n    return val\n",
        encoding="utf-8",
    )
    (tmp_path / "app.py").write_text(
        "from helper import sanitize_query\n\ndef run(user_input: str) -> str:\n    return sanitize_query(user_input)\n",
        encoding="utf-8",
    )

    from auditor.llm.prompt_builder import get_system_prompt

    captured_system_prompts: list[str] = []
    captured_prompts: list[str] = []

    class _FakeApiClient:
        def __init__(self, credentials=None, timeout=180.0, max_retries=3):
            self.credentials = credentials

        def generate(self, system_prompt, user_prompt, max_tokens, model_id, **kwargs):
            captured_system_prompts.append(system_prompt)
            captured_prompts.append(user_prompt)
            payload = {
                "findings": [
                    {
                        "file_path": "app.py",
                        "start_line": 4,
                        "end_line": 4,
                        "category_id": 2,
                        "primary_cwe": "CWE-20",
                        "alternative_cwes": [],
                        "severity": "medium",
                        "confidence": "high",
                        "title": "Unsanitized pass-through helper",
                        "description": "sanitize_query returns input unchanged.",
                        "suggestion": "Validate or escape user_input.",
                    }
                ],
            }
            return json.dumps(payload), 120, 45

    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-ci-key")
    monkeypatch.setattr("auditor.llm.anthropic_client.AnthropicApiClient", _FakeApiClient)

    out_json = tmp_path / "out" / "config-d.json"
    out_md = tmp_path / "out" / "config-d.md"

    rc = run_ci_audit.main(
        [
            "--workspace",
            str(tmp_path),
            "--repo",
            "acme/demo",
            "--head-commit",
            "a" * 40,
            "--config",
            "D",
            "--output-json",
            str(out_json),
            "--output-markdown",
            str(out_md),
        ]
    )
    assert rc == 0
    report = json.loads(out_json.read_text(encoding="utf-8"))
    assert report["configuration"] == "D"
    assert report["status"] == "success"
    assert report["finding_count"] >= 1
    assert len(captured_prompts) == 1
    assert captured_system_prompts[0] == get_system_prompt(config="D")
    assert "sanitize_query" in captured_prompts[0]


def test_database_url_env_var_and_fallback(monkeypatch):
    """Finding 2 regression: get_database_url prefers DATABASE_URL, falls back to AUDITOR_DATABASE_URL."""
    from auditor.db.session import DEFAULT_SQLITE_URL, get_database_url

    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("AUDITOR_DATABASE_URL", raising=False)
    assert get_database_url() == DEFAULT_SQLITE_URL

    monkeypatch.setenv("AUDITOR_DATABASE_URL", "sqlite:///./fallback.db")
    assert get_database_url() == "sqlite:///./fallback.db"

    monkeypatch.setenv("DATABASE_URL", "sqlite:///./primary.db")
    assert get_database_url() == "sqlite:///./primary.db"


def test_webhook_coalesces_inflight_duplicate_commit(api_client):
    """Finding 4 regression: concurrent webhooks for same (repo, commit, config) coalesce on active audit."""
    session = api_client.session_factory()
    repo = AuditRepository(session)
    r = repo.get_or_create_repository("acme/coalesce")
    existing = repo.create_audit(
        repository_id=r.id,
        request_id="req-inflight-1",
        head_commit="c" * 40,
        pr_number=55,
        configuration="A",
        delivery_id="deliv-inflight-1",
    )
    existing_id = existing.id
    session.commit()
    session.close()

    payload = {
        "action": "opened",
        "number": 55,
        "repository": {"full_name": "acme/coalesce", "html_url": "https://github.com/acme/coalesce"},
        "pull_request": {
            "number": 55,
            "head": {"sha": "c" * 40},
            "base": {"sha": "d" * 40},
        },
    }
    body = json.dumps(payload).encode("utf-8")
    resp = api_client.post(
        "/api/v1/webhooks/github",
        content=body,
        headers={
            "X-GitHub-Event": "pull_request",
            "X-Hub-Signature-256": _sign(body),
            "X-GitHub-Delivery": "deliv-inflight-2",
            "Content-Type": "application/json",
        },
    )
    assert resp.status_code == 202
    data = resp.json()
    assert data["audit_id"] == existing_id
    assert "Coalesced" in data["message"]
    assert len(api_client.mock_proc.calls) == 0


def test_processor_aborts_early_when_superseded_before_dispatch(api_client, tmp_path):
    """Finding 4 regression: processor skips dispatcher.dispatch if audit is already superseded."""
    session = api_client.session_factory()
    repo = AuditRepository(session)
    r = repo.get_or_create_repository("acme/early-abort")
    old_audit = repo.create_audit(
        repository_id=r.id,
        request_id="req-old-abort",
        head_commit="1" * 40,
        pr_number=21,
        configuration="A",
        provenance={"workspace_path": str(tmp_path)},
    )
    new_audit = repo.create_audit(
        repository_id=r.id,
        request_id="req-new-abort",
        head_commit="2" * 40,
        pr_number=21,
        configuration="A",
    )
    repo.supersede_older_pr_audits(r.id, 21, "2" * 40, new_audit.id)
    old_id = old_audit.id
    session.commit()

    mock_dispatcher = MagicMock()
    mock_reporter = MagicMock()
    proc = DispatcherAuditProcessor(dispatcher=mock_dispatcher, feedback_reporter=mock_reporter)
    proc.process_audit(old_id, session)

    mock_dispatcher.dispatch.assert_not_called()
    mock_reporter.publish_audit_feedback.assert_not_called()
    refreshed = repo.get_audit(old_id)
    assert refreshed.status == "superseded"
    session.close()


def test_webhook_cache_hit_publishes_pr_feedback_once(api_client):
    """Finding 4 regression: cache-hit webhook publishes PR feedback once if not already commented."""
    mock_reporter = MagicMock()

    def _mark_published(audit_id, sess):
        AuditRepository(sess).record_feedback_result(audit_id, "published", comment_id=9001)
        sess.commit()

    mock_reporter.publish_audit_feedback.side_effect = _mark_published
    api_client.mock_proc.feedback_reporter = mock_reporter

    # Seed a completed audit that has NOT published PR feedback yet (e.g., direct API or different PR)
    session = api_client.session_factory()
    repo = AuditRepository(session)
    r = repo.get_or_create_repository("acme/cache-fb")
    cached = repo.create_audit(
        repository_id=r.id,
        request_id="req-direct-cached",
        head_commit="e" * 40,
        pr_number=None,
        configuration="A",
    )
    repo.update_audit_status(cached.id, status="completed", duration_seconds=0.3)
    session.commit()
    session.close()

    payload = {
        "action": "opened",
        "number": 33,
        "repository": {"full_name": "acme/cache-fb", "html_url": "https://github.com/acme/cache-fb"},
        "pull_request": {
            "number": 33,
            "head": {"sha": "e" * 40},
            "base": {"sha": "f" * 40},
        },
    }
    body = json.dumps(payload).encode("utf-8")

    r1 = api_client.post(
        "/api/v1/webhooks/github",
        content=body,
        headers={
            "X-GitHub-Event": "pull_request",
            "X-Hub-Signature-256": _sign(body),
            "X-GitHub-Delivery": "deliv-cache-fb-1",
            "Content-Type": "application/json",
        },
    )
    assert r1.status_code == 202
    assert r1.json()["status"] == "completed"
    assert mock_reporter.publish_audit_feedback.call_count == 1

    # Second cache hit on same PR & commit must NOT post a duplicate PR comment
    r2 = api_client.post(
        "/api/v1/webhooks/github",
        content=body,
        headers={
            "X-GitHub-Event": "pull_request",
            "X-Hub-Signature-256": _sign(body),
            "X-GitHub-Delivery": "deliv-cache-fb-2",
            "Content-Type": "application/json",
        },
    )
    assert r2.status_code == 202
    assert mock_reporter.publish_audit_feedback.call_count == 1


def test_failed_newer_audit_posts_failure_notice_and_never_publishes_stale(api_client, tmp_path):
    """Finding 4 regression: failed newer audit posts its own failure notice while superseded older audit stays silent."""
    session = api_client.session_factory()
    repo = AuditRepository(session)
    r = repo.get_or_create_repository("acme/fail-newer")
    old_audit = repo.create_audit(
        repository_id=r.id,
        request_id="req-old-fn",
        head_commit="1" * 40,
        pr_number=44,
        configuration="A",
        provenance={"workspace_path": str(tmp_path)},
    )
    new_audit = repo.create_audit(
        repository_id=r.id,
        request_id="req-new-fn",
        head_commit="2" * 40,
        pr_number=44,
        configuration="A",
    )
    repo.supersede_older_pr_audits(r.id, 44, "2" * 40, new_audit.id)
    old_id, new_id = old_audit.id, new_audit.id
    session.commit()

    mock_reporter = MagicMock()
    proc = DispatcherAuditProcessor(feedback_reporter=mock_reporter)

    # Older audit runs -> aborted, never publishes
    proc.process_audit(old_id, session)
    mock_reporter.publish_audit_feedback.assert_not_called()

    # Newer audit fails (no workspace / no git remote) -> publishes failure notice for new_id
    proc.process_audit(new_id, session)
    mock_reporter.publish_audit_feedback.assert_called_once_with(new_id, session)
    assert repo.get_audit(new_id).status == "failed"
    session.close()


def test_api_token_auth_enforced_when_configured(api_client, monkeypatch):
    """Finding 3 regression: AUDITOR_API_TOKEN enforces auth on read & write routes while allowing /health."""
    session = api_client.session_factory()
    repo = AuditRepository(session)
    r = repo.get_or_create_repository("acme/auth")
    a = repo.create_audit(r.id, "req-auth-1", "a" * 40, pr_number=1, configuration="A")
    repo.persist_findings(
        a.id,
        [
            PredictedFinding(
                finding_id="f-auth-1",
                detection_layer=DetectionLayer.DETERMINISTIC_STATIC,
                tool_name="ruff",
                category_id=5,
                primary_cwe="CWE-798",
                file_path="x.py",
                start_line=1,
                end_line=1,
                severity=SeverityLevel.HIGH,
                confidence=ConfidenceLevel.HIGH,
                title="Secret",
                description="Secret",
            )
        ],
    )
    session.commit()
    session.close()

    monkeypatch.setenv("AUDITOR_API_TOKEN", "top-secret-token")

    # Health remains public
    assert api_client.get("/api/v1/health").status_code == 200

    # Unauthenticated calls rejected with 401
    assert api_client.get("/api/v1/audits").status_code == 401
    assert api_client.post(
        "/api/v1/audits",
        json={"repository": "acme/auth", "head_commit": "b" * 40, "configuration": "A"},
    ).status_code == 401
    assert api_client.patch(
        "/api/v1/findings/f-auth-1/feedback",
        json={"verification_status": "confirmed"},
    ).status_code == 401
    assert api_client.get("/api/v1/repositories").status_code == 401
    assert api_client.put(
        "/api/v1/repositories/acme/auth/config",
        json={"default_configuration": "A"},
    ).status_code == 401

    # Wrong token rejected with 401
    assert api_client.get("/api/v1/audits", headers={"Authorization": "Bearer wrong"}).status_code == 401

    # Valid Bearer and X-API-Key accepted
    assert api_client.get("/api/v1/audits", headers={"Authorization": "Bearer top-secret-token"}).status_code == 200
    assert api_client.get("/api/v1/repositories", headers={"X-API-Key": "top-secret-token"}).status_code == 200
    assert (
        api_client.patch(
            "/api/v1/findings/f-auth-1/feedback",
            json={"verification_status": "confirmed"},
            headers={"Authorization": "Bearer top-secret-token"},
        ).status_code
        == 200
    )
    assert (
        api_client.put(
            "/api/v1/repositories/acme/auth/config",
            json={"default_configuration": "D"},
            headers={"X-API-Key": "top-secret-token"},
        ).status_code
        == 200
    )


def test_webhook_cache_miss_on_different_configuration(api_client):
    """Finding 10: completed audit for Config A must NOT be reused for Config D."""
    session = api_client.session_factory()
    repo = AuditRepository(session)
    r = repo.get_or_create_repository("acme/diff-cfg")
    a = repo.create_audit(r.id, "req-cfg-a", "a" * 40, pr_number=5, configuration="A")
    repo.update_audit_status(a.id, status="completed", duration_seconds=0.1)
    first_id = a.id
    session.commit()
    session.close()

    payload = {
        "action": "opened",
        "number": 5,
        "configuration": "D",
        "repository": {"full_name": "acme/diff-cfg"},
        "pull_request": {"number": 5, "head": {"sha": "a" * 40}, "base": {"sha": "b" * 40}},
    }
    body = json.dumps(payload).encode("utf-8")
    resp = api_client.post(
        "/api/v1/webhooks/github",
        content=body,
        headers={
            "X-GitHub-Event": "pull_request",
            "X-Hub-Signature-256": _sign(body),
            "X-GitHub-Delivery": "deliv-diff-cfg-1",
            "Content-Type": "application/json",
        },
    )
    assert resp.status_code == 202
    data = resp.json()
    assert data["audit_id"] != first_id
    assert "Cache hit" not in data["message"]
    assert len(api_client.mock_proc.calls) == 1


def test_webhook_cache_miss_on_non_completed_audits(api_client):
    """Finding 10: failed and partial audits must never be reused by webhook cache."""
    session = api_client.session_factory()
    repo = AuditRepository(session)
    r = repo.get_or_create_repository("acme/non-complete")
    a_fail = repo.create_audit(r.id, "req-fail-1", "f" * 40, pr_number=1, configuration="A")
    repo.update_audit_status(a_fail.id, status="failed", error_message="err")
    a_part = repo.create_audit(r.id, "req-part-1", "e" * 40, pr_number=2, configuration="A")
    repo.update_audit_status(a_part.id, status="partial", error_message="partial")
    session.commit()
    session.close()

    for idx, sha in enumerate(["f" * 40, "e" * 40], start=1):
        payload = {
            "action": "opened",
            "number": idx,
            "repository": {"full_name": "acme/non-complete"},
            "pull_request": {"number": idx, "head": {"sha": sha}},
        }
        body = json.dumps(payload).encode("utf-8")
        resp = api_client.post(
            "/api/v1/webhooks/github",
            content=body,
            headers={
                "X-GitHub-Event": "pull_request",
                "X-Hub-Signature-256": _sign(body),
                "X-GitHub-Delivery": f"deliv-nc-{idx}",
                "Content-Type": "application/json",
            },
        )
        assert resp.status_code == 202
        assert "Cache hit" not in resp.json()["message"]

    assert len(api_client.mock_proc.calls) == 2


def test_supersede_isolation_across_prs_and_repos(api_client):
    """Finding 10: superseding PR #7 on repoA must not affect PR #8 on repoA or PR #7 on repoB."""
    session = api_client.session_factory()
    repo = AuditRepository(session)
    repo_a = repo.get_or_create_repository("acme/repo-a")
    repo_b = repo.get_or_create_repository("acme/repo-b")

    a_pr7_old = repo.create_audit(repo_a.id, "req-a7-old", "1" * 40, pr_number=7, configuration="A")
    a_pr8 = repo.create_audit(repo_a.id, "req-a8", "1" * 40, pr_number=8, configuration="A")
    b_pr7 = repo.create_audit(repo_b.id, "req-b7", "1" * 40, pr_number=7, configuration="A")
    a_pr7_new = repo.create_audit(repo_a.id, "req-a7-new", "2" * 40, pr_number=7, configuration="A")

    count = repo.supersede_older_pr_audits(repo_a.id, 7, "2" * 40, a_pr7_new.id)
    session.commit()

    assert count == 1
    assert repo.get_audit(a_pr7_old.id).status == "superseded"
    assert repo.get_audit(a_pr8.id).status == "pending"
    assert repo.get_audit(a_pr8.id).superseded_by_audit_id is None
    assert repo.get_audit(b_pr7.id).status == "pending"
    assert repo.get_audit(b_pr7.id).superseded_by_audit_id is None
    session.close()


def test_list_audits_pagination_bounds_and_substring_filter(api_client):
    """Finding 10 & 11: pagination bounds return 422 and repository filter supports substring match."""
    session = api_client.session_factory()
    repo = AuditRepository(session)
    r = repo.get_or_create_repository("acme/widget-service")
    repo.create_audit(r.id, "req-sub-1", "1" * 40, pr_number=1, configuration="A")
    session.commit()
    session.close()

    assert api_client.get("/api/v1/audits", params={"limit": 0}).status_code == 422
    assert api_client.get("/api/v1/audits", params={"limit": 201}).status_code == 422
    assert api_client.get("/api/v1/audits", params={"offset": -1}).status_code == 422

    sub_res = api_client.get("/api/v1/audits", params={"repository": "widget"})
    assert sub_res.status_code == 200
    assert sub_res.json()["total"] == 1
    assert sub_res.json()["items"][0]["repository"] == "acme/widget-service"


def test_repository_and_webhook_validation_and_legacy_row_safety(api_client):
    """Finding 5 & 10: strict repo policy config, repo name validation, webhook config validation, legacy row safety."""
    # Invalid default_configuration -> 422
    assert (
        api_client.put(
            "/api/v1/repositories/acme/sec/config",
            json={"default_configuration": "Z"},
        ).status_code
        == 422
    )

    # Arbitrary/secret key in config -> 422 (extra='forbid')
    assert (
        api_client.put(
            "/api/v1/repositories/acme/sec/config",
            json={"default_configuration": "A", "config": {"api_token": "secret"}},
        ).status_code
        == 422
    )

    # Invalid owner/repo -> 400
    assert (
        api_client.put(
            "/api/v1/repositories/acme$bad/sec/config",
            json={"default_configuration": "A"},
        ).status_code
        == 400
    )

    # Legacy DB row with arbitrary keys reads safely without leaking extra keys
    session = api_client.session_factory()
    repo = AuditRepository(session)
    rec = repo.get_or_create_repository("acme/legacy")
    rec.config = {"min_severity": "high", "api_token": "legacy-secret", "unknown_field": 123}
    session.commit()
    session.close()

    legacy_get = api_client.get("/api/v1/repositories/acme/legacy/config")
    assert legacy_get.status_code == 200
    assert legacy_get.json()["config"] == {"min_severity": "high"}

    # Invalid webhook configuration (query & payload) -> 422
    payload = {
        "action": "opened",
        "number": 1,
        "repository": {"full_name": "acme/sec"},
        "pull_request": {"number": 1, "head": {"sha": "1" * 40}},
    }
    body = json.dumps(payload).encode("utf-8")
    assert (
        api_client.post(
            "/api/v1/webhooks/github?configuration=Z",
            content=body,
            headers={"X-GitHub-Event": "pull_request", "X-Hub-Signature-256": _sign(body)},
        ).status_code
        == 422
    )

    bad_payload = {**payload, "configuration": "X"}
    bad_body = json.dumps(bad_payload).encode("utf-8")
    assert (
        api_client.post(
            "/api/v1/webhooks/github",
            content=bad_body,
            headers={"X-GitHub-Event": "pull_request", "X-Hub-Signature-256": _sign(bad_body)},
        ).status_code
        == 422
    )


def test_concurrent_webhooks_atomic_coalescing_20x(tmp_path: Path, monkeypatch):
    """Item 2 stress test: 6 simultaneous webhooks across 20 runs produce 1 audit, 1 dispatch, 1 comment."""
    import threading
    from concurrent.futures import ThreadPoolExecutor

    from auditor.api.worker import AuditQueueWorker, set_queue_worker
    from auditor.db.models import AuditRecord
    from auditor.db.session import create_db_engine

    monkeypatch.setenv("GITHUB_WEBHOOK_SECRET", TEST_SECRET)
    monkeypatch.setenv("AUDITOR_DISABLE_WORKER", "1")

    db_file = tmp_path / "concurrent_stress.db"
    engine = create_db_engine(f"sqlite:///{db_file.as_posix()}")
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

    dispatch_commits: list[str] = []
    comment_commits: list[str] = []
    lock = threading.Lock()

    mock_dispatcher = MagicMock()

    def _fake_dispatch(req):
        with lock:
            dispatch_commits.append(req.head_commit)
        return AuditRunResult(
            run_id=f"run-{req.head_commit[:8]}",
            request_id=req.request_id,
            configuration=AuditConfiguration.A,
            status=AuditStatus.SUCCESS,
            findings=[],
        )

    mock_dispatcher.dispatch.side_effect = _fake_dispatch

    mock_reporter = MagicMock()

    def _fake_publish(audit_id, sess):
        a = AuditRepository(sess).get_audit(audit_id)
        with lock:
            comment_commits.append(a.head_commit)
        AuditRepository(sess).record_feedback_result(audit_id, "published", comment_id=101)
        sess.commit()

    mock_reporter.publish_audit_feedback.side_effect = _fake_publish

    processor = DispatcherAuditProcessor(dispatcher=mock_dispatcher, feedback_reporter=mock_reporter)
    set_audit_processor(processor)
    set_session_provider(override_get_db)

    app = create_app()
    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_audit_processor] = lambda: processor

    worker = AuditQueueWorker(session_factory=override_get_db, processor=processor)

    try:
        with TestClient(app) as client:
            for iteration in range(20):
                sha = f"{iteration:040x}"
                ws_dir = tmp_path / f"ws_{iteration}"
                ws_dir.mkdir(exist_ok=True)
                payload = {
                    "action": "opened",
                    "number": 100 + iteration,
                    "repository": {"full_name": "acme/concurrent"},
                    "pull_request": {
                        "number": 100 + iteration,
                        "head": {"sha": sha},
                        "base": {"sha": "0" * 40},
                    },
                }
                body = json.dumps(payload).encode("utf-8")
                sig = _sign(body)

                n_threads = 6
                barrier = threading.Barrier(n_threads)

                def _send_webhook(thread_idx: int, _body=body, _sig=sig, _sha=sha, _it=iteration, _b=barrier):
                    _b.wait()
                    return client.post(
                        "/api/v1/webhooks/github",
                        content=_body,
                        headers={
                            "X-GitHub-Event": "pull_request",
                            "X-Hub-Signature-256": _sig,
                            "X-GitHub-Delivery": f"stress-{_it}-{thread_idx}",
                            "Content-Type": "application/json",
                        },
                    )

                with ThreadPoolExecutor(max_workers=n_threads) as pool:
                    responses = list(pool.map(_send_webhook, range(n_threads)))

                assert all(r.status_code == 202 for r in responses), [r.text for r in responses]
                returned_ids = {r.json()["audit_id"] for r in responses}
                assert len(returned_ids) == 1, f"Iteration {iteration}: got multiple audit IDs {returned_ids}"

                # Attach local workspace_path so DispatcherAuditProcessor doesn't hit github.com
                with session_factory() as s:
                    rows = s.query(AuditRecord).filter(AuditRecord.head_commit == sha).all()
                    assert len(rows) == 1, f"Iteration {iteration}: expected 1 DB row, got {len(rows)}"
                    rows[0].provenance = {**(rows[0].provenance or {}), "workspace_path": str(ws_dir)}
                    s.commit()

                drained = 0
                while worker.process_one_job():
                    drained += 1
                assert drained == 1, f"Iteration {iteration}: expected 1 drained job, got {drained}"

                assert dispatch_commits.count(sha) == 1
                assert comment_commits.count(sha) == 1
    finally:
        engine.dispose()
        set_audit_processor(None)
        set_session_provider(get_db)
        set_queue_worker(None)

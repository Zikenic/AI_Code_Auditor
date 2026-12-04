"""Mocked-HTTP integration tests for production DispatcherAuditProcessor wiring (Configs A-D)."""

from __future__ import annotations

import json
import logging
import subprocess
import urllib.request
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

import auditor.llm.prompt_builder as prompt_builder_mod
from auditor.api.app import create_app
from auditor.api.processor import DispatcherAuditProcessor
from auditor.db.models import Base
from auditor.db.repository import AuditRepository
from auditor.llm.adapter import annotate_unified_diff_with_line_numbers, resolve_diff_line_bounds
from auditor.orchestration.git_provider import GitWorkspaceProvider


class _MockHttpResponse:
    """Minimal context-manager HTTP response mimicking urllib.request.urlopen."""

    def __init__(self, payload: dict[str, Any], status: int = 200):
        self._body = json.dumps(payload).encode("utf-8")
        self.status = status
        self.headers = {"content-type": "application/json"}

    def read(self) -> bytes:
        return self._body

    def __enter__(self) -> _MockHttpResponse:
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        return None


@pytest.fixture
def db_session_factory(tmp_path: Path):
    """Isolated SQLite database and session factory per test."""
    db_file = tmp_path / "prod_wiring.db"
    engine = create_engine(f"sqlite:///{db_file}", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    factory = sessionmaker(bind=engine, autocommit=False, autoflush=False)
    yield factory
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


@pytest.fixture
def two_file_git_repo(tmp_path: Path) -> dict[str, Any]:
    """Create a 2-file local git repo so static analysis and Config D AST retrieval both fire."""
    repo_dir = tmp_path / "two_file_repo"
    repo_dir.mkdir()

    subprocess.run(["git", "init"], cwd=repo_dir, check=True, capture_output=True)
    subprocess.run(["git", "config", "user.email", "test@auditor.local"], cwd=repo_dir, check=True)
    subprocess.run(["git", "config", "user.name", "Auditor Test"], cwd=repo_dir, check=True)

    helper = repo_dir / "helper.py"
    helper.write_text(
        'def execute_raw_sql(conn, user_query: str) -> list:\n'
        '    """Execute SQL directly without parameterization."""\n'
        '    return conn.execute(user_query)\n',
        encoding="utf-8",
    )
    handler = repo_dir / "handler.py"
    handler.write_text(
        "def handle_ping() -> str:\n"
        '    return "ok"\n',
        encoding="utf-8",
    )
    subprocess.run(["git", "add", "."], cwd=repo_dir, check=True)
    subprocess.run(["git", "commit", "-m", "Base commit"], cwd=repo_dir, check=True)
    base_sha = (
        subprocess.run(["git", "rev-parse", "HEAD"], cwd=repo_dir, check=True, capture_output=True, text=True)
        .stdout.strip()
    )

    handler.write_text(
        "import os\n"
        "from helper import execute_raw_sql\n\n"
        "def handle_request(conn, user_cmd: str, user_id: str) -> list:\n"
        "    os.system(user_cmd)\n"
        '    query = f"SELECT * FROM users WHERE id = {user_id}"\n'
        "    return execute_raw_sql(conn, query)\n",
        encoding="utf-8",
    )
    subprocess.run(["git", "add", "."], cwd=repo_dir, check=True)
    subprocess.run(["git", "commit", "-m", "Add risky handler"], cwd=repo_dir, check=True)
    head_sha = (
        subprocess.run(["git", "rev-parse", "HEAD"], cwd=repo_dir, check=True, capture_output=True, text=True)
        .stdout.strip()
    )

    return {"path": repo_dir, "base_sha": base_sha, "head_sha": head_sha}


@pytest.fixture
def gateway_env_file(tmp_path: Path) -> Path:
    """Temporary env file with normalized /v1 gateway URL and mock model."""
    env_file = tmp_path / "gateway.env"
    env_file.write_text(
        "OPENAI_API_KEY=mock-gateway-key\n"
        "OPENAI_BASE_URL=http://127.0.0.1:20128/v1\n"
        "OPEN_AI_MODEL=cx/mock-gateway-model\n",
        encoding="utf-8",
    )
    return env_file


def _anthropic_message_envelope(text: str) -> dict[str, Any]:
    return {
        "id": "msg_mock_001",
        "type": "message",
        "role": "assistant",
        "model": "cx/mock-gateway-model",
        "content": [{"type": "text", "text": text}],
        "stop_reason": "end_turn",
        "usage": {"input_tokens": 120, "output_tokens": 45},
    }


def _create_audit_record(
    session,
    repo_dir: Path,
    head_sha: str,
    base_sha: str,
    config: str,
    request_id: str,
    provenance: dict[str, Any] | None = None,
) -> str:
    repo = AuditRepository(session)
    repo_rec = repo.get_or_create_repository(
        full_name="thesis/two-file-demo",
        html_url=str(repo_dir),
    )
    audit = repo.create_audit(
        repository_id=repo_rec.id,
        request_id=request_id,
        head_commit=head_sha,
        base_commit=base_sha,
        pr_number=7,
        configuration=config,
        provenance=provenance,
    )
    session.commit()
    return audit.id


def test_production_wiring_configs_a_b_c_d_mocked_http(
    monkeypatch: pytest.MonkeyPatch,
    db_session_factory,
    two_file_git_repo: dict[str, Any],
    gateway_env_file: Path,
) -> None:
    """Real DispatcherAuditProcessor runs Configs A/B/C/D end-to-end against mocked HTTP."""
    captured_requests: list[dict[str, Any]] = []

    def _fake_urlopen(req, timeout=None):
        body = json.loads(req.data.decode("utf-8"))
        captured_requests.append(
            {
                "url": req.full_url,
                "headers": dict(req.header_items()),
                "body": body,
            }
        )
        system_prompt = body.get("system", "")
        user_prompt = body["messages"][0]["content"]

        if "TRIAGE CRITERIA" in system_prompt:
            # Config C hybrid triage response
            response_json = {
                "triage_decisions": [],
                "additional_findings": [
                    {
                        "file_path": "handler.py",
                        "start_line": 6,
                        "end_line": 7,
                        "category_id": 3,
                        "primary_cwe": "CWE-89",
                        "alternative_cwes": [],
                        "severity": "high",
                        "confidence": "high",
                        "title": "Unsanitized SQL query passed to execute_raw_sql",
                        "description": "String interpolation constructs a SQL query with untrusted user_id.",
                        "suggestion": "Use parameterized SQL queries.",
                        "category_1_impact": None,
                    }
                ],
            }
        else:
            # Config B or Config D response
            response_json = {
                "findings": [
                    {
                        "file_path": "handler.py",
                        "start_line": 6,
                        "end_line": 7,
                        "category_id": 3,
                        "primary_cwe": "CWE-89",
                        "alternative_cwes": [],
                        "severity": "high",
                        "confidence": "high",
                        "title": "SQL injection in handle_request",
                        "description": "Interpolated user_id flows into execute_raw_sql.",
                        "suggestion": "Bind user_id as a SQL parameter.",
                    }
                ]
            }
        # Echo back system/user markers in captured_requests; return valid envelope
        assert user_prompt
        return _MockHttpResponse(_anthropic_message_envelope(json.dumps(response_json)))

    monkeypatch.setattr(urllib.request, "urlopen", _fake_urlopen)

    proc = DispatcherAuditProcessor(
        workspace_provider=GitWorkspaceProvider(allow_local_repos=True),
        feedback_reporter=None,
        env_path=gateway_env_file,
    )

    session = db_session_factory()
    try:
        repo = AuditRepository(session)
        repo_dir = two_file_git_repo["path"]
        base_sha = two_file_git_repo["base_sha"]
        head_sha = two_file_git_repo["head_sha"]

        # 1. Config A (static only, 0 HTTP calls)
        aid_a = _create_audit_record(session, repo_dir, head_sha, base_sha, "A", "req-cfg-a")
        proc.process_audit(aid_a, session)
        res_a = repo.get_audit(aid_a)
        assert res_a.status == "completed"
        assert res_a.error_message is None
        assert len(res_a.findings) >= 1
        assert len(captured_requests) == 0

        # 2. Config B (LLM only via mocked HTTP)
        aid_b = _create_audit_record(session, repo_dir, head_sha, base_sha, "B", "req-cfg-b")
        proc.process_audit(aid_b, session)
        res_b = repo.get_audit(aid_b)
        assert res_b.status == "completed", res_b.error_message
        assert res_b.error_message is None
        assert any(f.primary_cwe == "CWE-89" for f in res_b.findings)
        assert len(captured_requests) == 1
        assert captured_requests[0]["url"] == "http://127.0.0.1:20128/v1/messages"
        assert captured_requests[0]["body"]["model"] == "cx/mock-gateway-model"

        # 3. Config C (Hybrid static + LLM triage)
        aid_c = _create_audit_record(session, repo_dir, head_sha, base_sha, "C", "req-cfg-c")
        proc.process_audit(aid_c, session)
        res_c = repo.get_audit(aid_c)
        assert res_c.status == "completed", res_c.error_message
        assert res_c.error_message is None
        assert any(f.detection_layer == "deterministic_static" for f in res_c.findings)
        assert any(f.detection_layer == "heuristic_llm" for f in res_c.findings)
        assert len(captured_requests) == 2

        # 4. Config D (Static + AST RepoContextRetriever + LLM) via materialized git checkout
        aid_d = _create_audit_record(session, repo_dir, head_sha, base_sha, "D", "req-cfg-d")
        proc.process_audit(aid_d, session)
        res_d = repo.get_audit(aid_d)
        assert res_d.status == "completed", res_d.error_message
        assert res_d.error_message is None
        assert res_d.provenance.get("stage") == "hybrid_with_repo_context"
        assert any(f.detection_layer == "deterministic_static" for f in res_d.findings)
        assert any(f.detection_layer == "heuristic_llm" for f in res_d.findings)
        assert len(captured_requests) == 3

        d_prompt = captured_requests[2]["body"]["messages"][0]["content"]
        assert "REPOSITORY CONTEXT EXCERPTS" in d_prompt
        assert "execute_raw_sql" in d_prompt

        # 5. Config D via direct existing_ws workspace_path (frontend-style local workspace)
        aid_d_ws = _create_audit_record(
            session,
            repo_dir,
            head_sha,
            base_sha,
            "D",
            "req-cfg-d-ws",
            provenance={"workspace_path": str(repo_dir)},
        )
        proc.process_audit(aid_d_ws, session)
        res_d_ws = repo.get_audit(aid_d_ws)
        assert res_d_ws.status == "completed", res_d_ws.error_message
        assert len(captured_requests) == 4
        assert "execute_raw_sql" in captured_requests[3]["body"]["messages"][0]["content"]
    finally:
        session.close()


def test_missing_credentials_allows_startup_and_config_a_but_fails_b_c_d_cleanly(
    monkeypatch: pytest.MonkeyPatch,
    db_session_factory,
    two_file_git_repo: dict[str, Any],
    tmp_path: Path,
) -> None:
    """Without LLM credentials, app startup and Config A succeed; B/C/D report clear config errors."""
    for var in ("OPENAI_API_KEY", "OPENAI_BASE_URL", "OPEN_AI_MODEL", "ANTHROPIC_API_KEY", "AUDITOR_LLM_BASE_URL"):
        monkeypatch.delenv(var, raising=False)

    # App factory startup succeeds with zero LLM credentials
    app = create_app()
    assert app.title == "AI Code Auditor API"

    missing_env = tmp_path / "does_not_exist.env"
    proc = DispatcherAuditProcessor(
        workspace_provider=GitWorkspaceProvider(allow_local_repos=True),
        feedback_reporter=None,
        env_path=missing_env,
    )

    session = db_session_factory()
    try:
        repo = AuditRepository(session)
        repo_dir = two_file_git_repo["path"]
        base_sha = two_file_git_repo["base_sha"]
        head_sha = two_file_git_repo["head_sha"]

        # Config A succeeds
        aid_a = _create_audit_record(session, repo_dir, head_sha, base_sha, "A", "req-nocred-a")
        proc.process_audit(aid_a, session)
        res_a = repo.get_audit(aid_a)
        assert res_a.status == "completed", res_a.error_message

        # Configs B, C, D fail with structured LLM configuration error, never Unimplemented* stubs
        for cfg in ("B", "C", "D"):
            aid = _create_audit_record(session, repo_dir, head_sha, base_sha, cfg, f"req-nocred-{cfg}")
            proc.process_audit(aid, session)
            res = repo.get_audit(aid)
            assert res.status == "failed"
            assert res.error_message is not None
            assert f"LLM configuration error for Config {cfg}" in res.error_message
            assert "Unimplemented" not in res.error_message
            assert "not yet implemented" not in res.error_message
            assert res.provenance.get("error_code") == "LLM_CONFIGURATION_ERROR"
    finally:
        session.close()


def test_resolve_diff_line_bounds_multi_file_hunk_fallback() -> None:
    """Fallback without workspace_path resolves per-file max hunk end lines across multi-file diffs."""
    multi_diff = (
        "diff --git a/first.py b/first.py\n"
        "--- a/first.py\n"
        "+++ b/first.py\n"
        "@@ -1,2 +1,3 @@\n"
        " x = 1\n"
        "+y = 2\n"
        "diff --git a/second.py b/second.py\n"
        "--- a/second.py\n"
        "+++ b/second.py\n"
        "@@ -428,7 +428,8 @@\n"
        "-old()\n"
        "+new()\n"
    )
    bounds, max_bound = resolve_diff_line_bounds(
        diff_content=multi_diff,
        workspace_path=None,
        changed_files=["first.py", "second.py"],
    )
    assert bounds["first.py"] == 3
    assert bounds["second.py"] == 435
    assert max_bound == 435


def test_diff_hunk_line_432_not_dropped_for_configs_b_c_d(
    monkeypatch: pytest.MonkeyPatch,
    db_session_factory,
    tmp_path: Path,
    gateway_env_file: Path,
) -> None:
    """Short diff hunks around line 428 retain start_line=432 findings across Configs B, C, and D."""
    repo_dir = tmp_path / "large_file_repo"
    repo_dir.mkdir()
    subprocess.run(["git", "init"], cwd=repo_dir, check=True, capture_output=True)
    subprocess.run(["git", "config", "user.email", "test@auditor.local"], cwd=repo_dir, check=True)
    subprocess.run(["git", "config", "user.name", "Auditor Test"], cwd=repo_dir, check=True)

    target_rel = Path("app/api/action/route.ts")
    target_file = repo_dir / target_rel
    target_file.parent.mkdir(parents=True, exist_ok=True)

    lines = ["// MARKER_LINE_1_SHOULD_NOT_BE_DUMPED"] + [f"export const line_{i} = {i};" for i in range(2, 461)]
    lines[431] = 'const q = queryOne("SELECT id FROM memberships WHERE customer_id=?", customerId);'
    target_file.write_text("\n".join(lines) + "\n", encoding="utf-8")
    subprocess.run(["git", "add", "."], cwd=repo_dir, check=True)
    subprocess.run(["git", "commit", "-m", "Base 460-line file"], cwd=repo_dir, check=True)
    base_sha = subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=repo_dir, check=True, capture_output=True, text=True
    ).stdout.strip()

    lines[431] = "const q = queryOne(`SELECT id FROM memberships WHERE customer_id='${customerId}'`);"
    target_file.write_text("\n".join(lines) + "\n", encoding="utf-8")
    subprocess.run(["git", "add", "."], cwd=repo_dir, check=True)
    subprocess.run(["git", "commit", "-m", "Introduce SQLi at line 432"], cwd=repo_dir, check=True)
    head_sha = subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=repo_dir, check=True, capture_output=True, text=True
    ).stdout.strip()

    prompts_sent: list[str] = []

    def _fake_urlopen(req, timeout=None):
        body = json.loads(req.data.decode("utf-8"))
        system_prompt = body.get("system", "")
        user_prompt = body["messages"][0]["content"]
        prompts_sent.append(user_prompt)

        if "TRIAGE CRITERIA" in system_prompt:
            payload = {
                "triage_decisions": [],
                "additional_findings": [
                    {
                        "file_path": "app/api/action/route.ts",
                        "start_line": 432,
                        "end_line": 432,
                        "category_id": 3,
                        "primary_cwe": "CWE-89",
                        "alternative_cwes": [],
                        "severity": "critical",
                        "confidence": "high",
                        "title": "SQL Injection via template literal",
                        "description": "customerId is interpolated directly into SQL query.",
                        "suggestion": "Use bound parameters.",
                        "category_1_impact": None,
                    }
                ],
            }
        else:
            payload = {
                "findings": [
                    {
                        "file_path": "app/api/action/route.ts",
                        "start_line": 432,
                        "end_line": 432,
                        "category_id": 3,
                        "primary_cwe": "CWE-89",
                        "alternative_cwes": [],
                        "severity": "critical",
                        "confidence": "high",
                        "title": "SQL Injection via template literal",
                        "description": "customerId is interpolated directly into SQL query.",
                        "suggestion": "Use bound parameters.",
                    }
                ]
            }
        return _MockHttpResponse(_anthropic_message_envelope(json.dumps(payload)))

    monkeypatch.setattr(urllib.request, "urlopen", _fake_urlopen)

    proc = DispatcherAuditProcessor(
        workspace_provider=GitWorkspaceProvider(allow_local_repos=True),
        feedback_reporter=None,
        env_path=gateway_env_file,
    )

    session = db_session_factory()
    try:
        repo = AuditRepository(session)
        for cfg in ("B", "C", "D"):
            aid = _create_audit_record(
                session, repo_dir, head_sha, base_sha, cfg, f"req-hunk432-{cfg}"
            )
            proc.process_audit(aid, session)
            res = repo.get_audit(aid)
            assert res.status == "completed", f"Config {cfg} failed: {res.error_message}"
            assert len(res.findings) == 1, f"Config {cfg} dropped finding at line 432"
            assert res.findings[0].file_path == "app/api/action/route.ts"
            assert res.findings[0].start_line == 432
            assert res.findings[0].primary_cwe == "CWE-89"

        assert len(prompts_sent) == 3
        for prompt in prompts_sent:
            assert "432: +const q = queryOne(" in prompt
            assert "10: +const q = queryOne(" not in prompt
            assert "11: +const q = queryOne(" not in prompt
            assert "MARKER_LINE_1_SHOULD_NOT_BE_DUMPED" not in prompt
    finally:
        session.close()


def test_system_prompts_load_real_schema_and_warn_on_fallback(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    tmp_path: Path,
) -> None:
    """Real prompt specs include schema fields; fallback emits explicit WARNING log."""
    for cfg in ("B", "C", "D"):
        prompt = prompt_builder_mod.get_system_prompt(cfg)
        assert "start_line" in prompt
        assert "category_id" in prompt

    missing_prompt = tmp_path / "missing_prompt.md"
    monkeypatch.setattr(prompt_builder_mod, "CONFIG_D_SYSTEM_PROMPT_PATH", missing_prompt)
    with caplog.at_level(logging.WARNING, logger="auditor.llm.prompt_builder"):
        fallback = prompt_builder_mod.get_system_prompt("D")

    assert "locked 6 categories" in fallback
    assert any(
        rec.levelno == logging.WARNING and "falling back" in rec.message
        for rec in caplog.records
    )


def test_annotate_unified_diff_with_line_numbers() -> None:
    """Unified diff hunks annotate target-file line numbers and leave deleted/header lines unnumbered."""
    diff = (
        "diff --git a/app/api/action/route.ts b/app/api/action/route.ts\n"
        "--- a/app/api/action/route.ts\n"
        "+++ b/app/api/action/route.ts\n"
        "@@ -428,7 +428,8 @@ export async function POST() {\n"
        "         const a = 1;\n"
        "         const b = 2;\n"
        "         const c = 3;\n"
        "-        const old = safe();\n"
        "+        // comment\n"
        "+        const bad = unsafe();\n"
    )
    annotated, has_hunks = annotate_unified_diff_with_line_numbers(diff)
    assert has_hunks is True
    assert "--- a/app/api/action/route.ts\n" in annotated
    assert "428:          const a = 1;" in annotated
    assert "    -        const old = safe();" in annotated
    assert "431: +        // comment" in annotated
    assert "432: +        const bad = unsafe();" in annotated

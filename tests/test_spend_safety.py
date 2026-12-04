"""Regression tests proving pytest spend-safety and outbound-network guardrails."""

from __future__ import annotations

import os
import socket
from pathlib import Path

import pytest

import auditor.llm.credentials as credentials_mod
from auditor.evaluation.manifest import BenchmarkManifest, ManifestCase
from auditor.evaluation.runner import EvaluationRunner
from auditor.llm.anthropic_client import AnthropicApiClient
from auditor.llm.credentials import load_gateway_credentials


def test_credential_file_fallback_is_blocked_during_pytest() -> None:
    """Implicit .env/.env.* credential lookup must fail closed for direct client and runner construction."""
    with pytest.raises(RuntimeError, match="Blocked \\.env"):
        credentials_mod.load_gateway_credentials()

    with pytest.raises((RuntimeError, FileNotFoundError)):
        load_gateway_credentials()

    with pytest.raises(RuntimeError, match="Blocked \\.env"):
        AnthropicApiClient()

    manifest = BenchmarkManifest(
        schema_version="1.0",
        description="spend-safety dummy manifest",
        cases=[
            ManifestCase(
                case_id="SAFE-0001",
                is_buggy=False,
                repository="local/clean-controls",
                commit_hash="0" * 40,
                target_file="app.py",
                category_id=1,
            )
        ],
    )
    with pytest.raises(RuntimeError, match="Blocked \\.env"):
        EvaluationRunner(manifest=manifest, mode="live")


def test_credential_loader_still_supports_explicit_temp_env_file(tmp_path: Path) -> None:
    """Explicitly supplied temp env files still work for unit-testing load_gateway_credentials itself."""
    env_file = tmp_path / "test.env"
    env_file.write_text(
        "OPENAI_API_KEY=dummy-test-key\nOPENAI_BASE_URL=http://127.0.0.1:20128/v1\n",
        encoding="utf-8",
    )
    creds = load_gateway_credentials(env_path=env_file)
    assert creds.api_key == "dummy-test-key"
    assert creds.base_url == "http://127.0.0.1:20128"


def test_non_loopback_outbound_connections_are_blocked() -> None:
    """Outbound TCP connects to external IPs and hostnames must raise before leaving the process."""
    with pytest.raises(RuntimeError, match="Blocked outbound non-loopback"):
        socket.create_connection(("1.1.1.1", 443), timeout=0.5)

    with pytest.raises(RuntimeError, match="Blocked outbound non-loopback"):
        socket.create_connection(("api.anthropic.com", 443), timeout=0.5)

    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        with pytest.raises(RuntimeError, match="Blocked outbound non-loopback"):
            sock.connect(("93.184.216.34", 80))
        with pytest.raises(RuntimeError, match="Blocked outbound non-loopback"):
            sock.connect_ex(("93.184.216.34", 80))
    finally:
        sock.close()


def test_loopback_connections_and_semgrep_metrics_off_work() -> None:
    """Loopback sockets remain allowed and Semgrep telemetry is explicitly disabled."""
    assert os.environ.get("SEMGREP_SEND_METRICS") == "off"

    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as server:
        server.bind(("127.0.0.1", 0))
        server.listen(1)
        _, port = server.getsockname()
        with socket.create_connection(("127.0.0.1", port), timeout=1.0) as client:
            conn, _ = server.accept()
            conn.close()
            assert client.getsockname()[0] == "127.0.0.1"

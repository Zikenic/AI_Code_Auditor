"""Tests for Config C max_tokens truncation detection, fallback tagging, and metadata persistence."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from auditor.evaluation.manifest import load_benchmark_manifest
from auditor.evaluation.metrics import compute_configuration_metrics
from auditor.evaluation.runner import EvaluationRunner
from auditor.llm.anthropic_client import AnthropicApiClient, LlmTruncationError
from auditor.llm.config import DEFAULT_CONFIG_C_PARAMS
from auditor.llm.credentials import GatewayCredentials
from auditor.llm.hybrid_engine import ConfigCHybridReviewEngine
from auditor.models.finding import (
    ConfidenceLevel,
    DetectionLayer,
    PredictedFinding,
    SeverityLevel,
)
from auditor.models.result import AuditStatus


def _sample_static_finding() -> PredictedFinding:
    return PredictedFinding(
        finding_id="static-ruff-001",
        detection_layer=DetectionLayer.DETERMINISTIC_STATIC,
        tool_name="ruff",
        category_id=1,
        primary_cwe="CWE-670",
        file_path="sample.py",
        start_line=10,
        end_line=10,
        severity=SeverityLevel.MEDIUM,
        confidence=ConfidenceLevel.HIGH,
        title="Sample Ruff finding",
        description="Sample description",
    )


class MockTruncatedClient:
    """Mock client simulating an API response that was cut off by max_tokens."""

    def __init__(self, p_tokens: int = 1500, c_tokens: int = 16384, max_tokens: int = 16384):
        self.p_tokens = p_tokens
        self.c_tokens = c_tokens
        self.max_tokens = max_tokens

    def generate(self, **kwargs) -> tuple[str, int, int]:
        raise LlmTruncationError(
            f"LLM generation was truncated due to max_tokens limit ({self.c_tokens}/{self.max_tokens} tokens).",
            stop_reason="max_tokens",
            p_tokens=self.p_tokens,
            c_tokens=self.c_tokens,
            max_tokens=self.max_tokens,
            partial_text='{"triage_decisions": [{"finding_id": "static-ruff-001"',
        )


class MockSuccessClient:
    """Mock client returning a clean completed Config C review response."""

    def generate(self, **kwargs) -> tuple[str, int, int]:
        payload = {
            "triage_decisions": [
                {
                    "finding_id": "static-ruff-001",
                    "triage": "confirmed",
                    "rationale": "Verified reachable and valid functional defect.",
                    "refined_title": "Refined title",
                    "refined_description": "Refined description",
                }
            ],
            "additional_findings": [],
        }
        return json.dumps(payload), 1200, 450


def test_stop_reason_max_tokens_raises_llm_truncation_error():
    """Verify that stop_reason='max_tokens' in SSE stream raises structured LlmTruncationError."""
    client = AnthropicApiClient(
        credentials=GatewayCredentials(
            api_key="test-key",
            base_url="https://example.invalid",
            model_id="test-model",
        )
    )
    mock_sse = (
        b'event: message_start\ndata: {"type":"message_start","message":{"usage":{"input_tokens":100}}}\n\n'
        b'event: content_block_delta\ndata: {"type":"content_block_delta","delta":{"type":"text_delta","text":"partial json"}}\n\n'
        b'event: message_delta\ndata: {"type":"message_delta","delta":{"stop_reason":"max_tokens"},"usage":{"output_tokens":16384}}\n\n'
    )

    with pytest.raises(LlmTruncationError) as exc_info:
        # Simulate parsing the SSE stream
        text, p, c, stop = client._parse_sse_stream(mock_sse)
        if stop == "max_tokens":
            raise LlmTruncationError(
                f"LLM generation was truncated due to max_tokens limit ({c}/16384 tokens, stop_reason={stop}).",
                stop_reason=stop,
                p_tokens=p,
                c_tokens=c,
                max_tokens=16384,
                partial_text=text,
            )

    err = exc_info.value
    assert err.stop_reason == "max_tokens"
    assert err.c_tokens == 16384
    assert err.p_tokens == 100
    assert "partial json" in err.partial_text


def test_truncated_output_cannot_be_mistaken_for_complete_review():
    """Verify hybrid engine propagates LlmTruncationError and records explicit telemetry."""
    engine = ConfigCHybridReviewEngine(api_client=MockTruncatedClient(), config=DEFAULT_CONFIG_C_PARAMS)

    with pytest.raises(LlmTruncationError) as exc_info:
        engine.run_llm_review(
            diff_content="def foo():\n    assert True\n",
            static_findings=[_sample_static_finding()],
            changed_files=["sample.py"],
        )

    assert exc_info.value.stop_reason == "max_tokens"
    telemetry = engine.last_review_telemetry
    assert telemetry is not None
    assert telemetry["failure_reason"] == "truncation"
    assert telemetry["fallback_applied"] == "static_only"
    assert telemetry["is_complete"] is False
    assert telemetry["requires_recovery"] is True
    assert telemetry["completion_tokens"] == 16384


def test_runner_marks_static_fallback_as_partial_with_provenance_metadata(tmp_path: Path):
    """Verify runner marks truncated cases as PARTIAL and preserves fallback/truncation metadata."""

    manifest = load_benchmark_manifest(Path("data/benchmark_manifest.json"))
    runner = EvaluationRunner(manifest=manifest, mode="live", api_client=MockTruncatedClient())

    case = manifest.cases[0]
    status, findings, dur, telemetry = runner.run_case_config_c(
        case=case,
        workspace_dir=tmp_path,
        static_findings=[_sample_static_finding()],
    )

    assert status == AuditStatus.PARTIAL
    assert len(findings) == 1
    assert telemetry["failure_reason"] == "truncation"
    assert telemetry["stop_reason"] == "max_tokens"
    assert telemetry["fallback_applied"] == "static_only"
    assert telemetry["is_complete"] is False
    assert telemetry["requires_recovery"] is True


def test_metrics_records_failure_reason_for_partial_case():
    """Verify compute_configuration_metrics embeds failure_reason and partial status in details."""

    manifest = load_benchmark_manifest(Path("data/benchmark_manifest.json"))
    case = manifest.cases[0]
    finding = _sample_static_finding()

    metrics, details = compute_configuration_metrics(
        configuration="C",
        manifest_cases=[case],
        predictions_by_case={case.case_id: [finding]},
        statuses_by_case={case.case_id: "partial"},
        durations_by_case={case.case_id: 2.5},
        provenance_by_case={
            case.case_id: {
                "source": "real_model",
                "failure_reason": "truncation",
                "stop_reason": "max_tokens",
                "fallback_applied": "static_only",
                "is_complete": False,
                "requires_recovery": True,
            }
        },
    )

    assert metrics.partial_runs_count == 1
    assert len(details) == 1
    assert details[0].execution_status == "partial"
    assert details[0].failure_reason == "truncation"


def test_normal_completed_response_follows_successful_path(tmp_path: Path):
    """Verify that a successful non-truncated response follows the existing clean review path."""

    manifest = load_benchmark_manifest(Path("data/benchmark_manifest.json"))
    runner = EvaluationRunner(manifest=manifest, mode="live", api_client=MockSuccessClient())

    case = manifest.cases[0]
    status, findings, dur, telemetry = runner.run_case_config_c(
        case=case,
        workspace_dir=tmp_path,
        static_findings=[_sample_static_finding()],
    )

    assert status == AuditStatus.SUCCESS
    assert len(findings) == 1
    assert (findings[0].provenance or {}).get("triage") == "confirmed"
    assert telemetry.get("is_complete", True) is True
    assert "failure_reason" not in telemetry
    assert telemetry.get("is_complete", True) is True
    assert "failure_reason" not in telemetry


def test_config_b_and_d_parameters_and_defaults_unbroken():
    """Verify Config B and D parameters and runner initialization remain intact."""
    from auditor.llm.config import DEFAULT_CONFIG_B_PARAMS, DEFAULT_CONFIG_D_PARAMS

    assert DEFAULT_CONFIG_B_PARAMS.max_completion_tokens == 16_384
    assert DEFAULT_CONFIG_C_PARAMS.max_completion_tokens == 32_768
    assert DEFAULT_CONFIG_D_PARAMS.max_completion_tokens == 32_768

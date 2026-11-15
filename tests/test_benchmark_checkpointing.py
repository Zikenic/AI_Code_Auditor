"""Tests for incremental configuration checkpointing and atomic persistence in evaluate_configs."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from auditor.evaluation.runner import ConfigurationRunOutput
from auditor.models.finding import (
    ConfidenceLevel,
    DetectionLayer,
    PredictedFinding,
    SeverityLevel,
)
from tools.evaluate_configs import (
    _atomic_write_json,
    deserialize_configuration_run_output,
    serialize_configuration_run_output,
)


def _sample_predicted_finding() -> PredictedFinding:
    return PredictedFinding(
        finding_id="sample-find-001",
        detection_layer=DetectionLayer.DETERMINISTIC_STATIC,
        tool_name="ruff",
        category_id=1,
        primary_cwe="CWE-670",
        file_path="sample.py",
        start_line=10,
        end_line=10,
        severity=SeverityLevel.MEDIUM,
        confidence=ConfidenceLevel.HIGH,
        title="Sample finding",
        description="Sample description",
    )


def test_serialize_and_deserialize_configuration_run_output():
    """Verify round-trip serialization of ConfigurationRunOutput."""
    finding = _sample_predicted_finding()
    original = ConfigurationRunOutput(
        configuration="C",
        run_id="test-run-123",
        mode="offline",
        predictions_by_case={"CAND-0001": [finding]},
        statuses_by_case={"CAND-0001": "success"},
        durations_by_case={"CAND-0001": 1.23},
        provenance_by_case={
            "CAND-0001": {
                "source": "mock",
                "status": "success",
                "model": "claude-sonnet-4-6",
            }
        },
        cost_usd=0.05,
        metadata={"extra": "info"},
    )

    serialized = serialize_configuration_run_output(original)
    assert serialized["configuration"] == "C"
    assert serialized["run_id"] == "test-run-123"
    assert "CAND-0001" in serialized["predictions_by_case"]

    deserialized = deserialize_configuration_run_output(serialized)
    assert deserialized.configuration == original.configuration
    assert deserialized.run_id == original.run_id
    assert deserialized.cost_usd == original.cost_usd
    assert len(deserialized.predictions_by_case["CAND-0001"]) == 1
    assert deserialized.predictions_by_case["CAND-0001"][0].finding_id == "sample-find-001"


def test_atomic_write_json(tmp_path: Path):
    """Verify _atomic_write_json writes valid JSON atomically without temporary leftovers."""
    target_file = tmp_path / "test_artifact.json"
    data = {"run_id": "test", "cases": [1, 2, 3]}

    _atomic_write_json(target_file, data)
    assert target_file.exists()

    with open(target_file, encoding="utf-8") as f:
        loaded = json.load(f)
    assert loaded == data

    # Verify no .tmp files remain in directory
    tmp_files = list(tmp_path.glob("*.tmp*"))
    assert len(tmp_files) == 0


class CountingMockClient:
    """Mock LLM client tracking exact call count and payload arguments."""

    def __init__(self, response_text: str | None = None, model_id: str = "claude-sonnet-4-6"):
        self.call_count = 0
        self.calls: list[dict[str, Any]] = []
        self.model_id = model_id
        self.credentials = type("Creds", (), {"model_id": model_id, "base_url": "mock"})()
        self.response_text = response_text or json.dumps({
            "findings": [],
            "triage_decisions": [
                {
                    "finding_id": "static-ruff-491595140e",
                    "triage_status": "likely_false_positive",
                    "reasoning": "Standard assert in library code",
                    "adjusted_severity": "low",
                    "adjusted_confidence": "low",
                }
            ],
            "additional_findings": [],
        })

    def generate(
        self,
        system_prompt: str,
        user_prompt: str,
        max_tokens: int,
        model_id: str,
        thinking_type: str = "adaptive",
        thinking_effort: str = "medium",
    ) -> tuple[str, int, int]:
        self.call_count += 1
        self.calls.append({
            "system_prompt": system_prompt,
            "user_prompt": user_prompt,
            "max_tokens": max_tokens,
            "model_id": model_id,
        })
        return self.response_text, 1200, 450


def test_config_c_unit_persisted_immediately(tmp_path: Path):
    """Verify successful Config C response is persisted as an inference unit immediately."""
    from auditor.evaluation.budget_guard import BenchmarkBudgetGuard
    from auditor.evaluation.manifest import load_benchmark_manifest
    from auditor.evaluation.runner import EvaluationRunner
    from auditor.evaluation.unit_store import InferenceUnitStore

    manifest = load_benchmark_manifest()
    unit_store = InferenceUnitStore(store_dir=tmp_path / "units")
    budget_guard = BenchmarkBudgetGuard(
        authorized_ceiling_usd=100.0,
        hard_stop_threshold_usd=95.0,
        prior_historical_spend_usd=5.75,
        ledger_path=tmp_path / "ledger.json",
    )
    mock_client = CountingMockClient()

    runner = EvaluationRunner(
        manifest=manifest,
        mode="live",
        api_client=mock_client,
        unit_store=unit_store,
        budget_guard=budget_guard,
        run_id="test-run-c-persist",
    )

    out = runner.run_configuration(config="C", case_ids=["CAND-0001"])
    assert out.statuses_by_case["CAND-0001"] == "success"
    assert mock_client.call_count == 1

    unit_file = tmp_path / "units" / "C_CAND-0001_single.json"
    assert unit_file.exists()

    with open(unit_file, encoding="utf-8") as f:
        data = json.load(f)

    assert data["unit_id"] == "C_CAND-0001_single"
    assert data["status"] == "success"
    assert data["is_complete"] is True
    assert data["prompt_tokens"] == 1200
    assert data["completion_tokens"] == 450
    assert data["cost_usd"] > 0.0


def test_config_d_unit_reused_after_interruption(tmp_path: Path):
    """Verify successful Config D response is reused without re-querying the API on resume."""
    from auditor.evaluation.budget_guard import BenchmarkBudgetGuard
    from auditor.evaluation.manifest import load_benchmark_manifest
    from auditor.evaluation.runner import EvaluationRunner
    from auditor.evaluation.unit_store import InferenceUnitStore

    manifest = load_benchmark_manifest()
    unit_store = InferenceUnitStore(store_dir=tmp_path / "units")
    budget_guard = BenchmarkBudgetGuard(
        authorized_ceiling_usd=100.0,
        hard_stop_threshold_usd=95.0,
        prior_historical_spend_usd=5.75,
        ledger_path=tmp_path / "ledger.json",
    )

    # Initial execution
    client_1 = CountingMockClient()
    runner_1 = EvaluationRunner(
        manifest=manifest,
        mode="live",
        api_client=client_1,
        unit_store=unit_store,
        budget_guard=budget_guard,
        run_id="run-1",
    )
    out_1 = runner_1.run_configuration(config="D", case_ids=["CAND-0001"])
    assert out_1.statuses_by_case["CAND-0001"] == "success"
    first_run_calls = client_1.call_count
    assert first_run_calls >= 1

    # Simulated resume
    client_2 = CountingMockClient()
    runner_2 = EvaluationRunner(
        manifest=manifest,
        mode="live",
        api_client=client_2,
        unit_store=unit_store,
        budget_guard=budget_guard,
        run_id="run-2",
    )
    out_2 = runner_2.run_configuration(config="D", case_ids=["CAND-0001"])
    assert out_2.statuses_by_case["CAND-0001"] == "success"
    # Zero calls made to client_2 because all units were reused!
    assert client_2.call_count == 0


def test_config_b_chunk_reused_after_interruption_within_case(tmp_path: Path):
    """Verify Config B chunk units are reused after interruption within a case."""
    from auditor.evaluation.budget_guard import BenchmarkBudgetGuard
    from auditor.evaluation.manifest import load_benchmark_manifest
    from auditor.evaluation.runner import EvaluationRunner
    from auditor.evaluation.unit_store import InferenceUnitStore

    manifest = load_benchmark_manifest()
    unit_store = InferenceUnitStore(store_dir=tmp_path / "units")
    budget_guard = BenchmarkBudgetGuard(
        authorized_ceiling_usd=100.0,
        hard_stop_threshold_usd=95.0,
        prior_historical_spend_usd=5.75,
        ledger_path=tmp_path / "ledger.json",
    )

    client_1 = CountingMockClient()
    runner_1 = EvaluationRunner(
        manifest=manifest,
        mode="live",
        api_client=client_1,
        unit_store=unit_store,
        budget_guard=budget_guard,
        run_id="run-b-1",
    )
    out_1 = runner_1.run_configuration(config="B", case_ids=["CAND-0001"])
    assert out_1.statuses_by_case["CAND-0001"] == "success"
    calls_1 = client_1.call_count
    assert calls_1 >= 1

    # Resume run: assert 0 new calls
    client_2 = CountingMockClient()
    runner_2 = EvaluationRunner(
        manifest=manifest,
        mode="live",
        api_client=client_2,
        unit_store=unit_store,
        budget_guard=budget_guard,
        run_id="run-b-2",
    )
    out_2 = runner_2.run_configuration(config="B", case_ids=["CAND-0001"])
    assert out_2.statuses_by_case["CAND-0001"] == "success"
    assert client_2.call_count == 0


def test_fault_injection_resume_zero_additional_calls_for_completed_units(tmp_path: Path):
    """Deterministic fault injection: simulate crash after Case 1; on resume, assert Case 1 receives 0 calls."""
    from auditor.evaluation.budget_guard import BenchmarkBudgetGuard
    from auditor.evaluation.manifest import load_benchmark_manifest
    from auditor.evaluation.runner import EvaluationRunner
    from auditor.evaluation.unit_store import InferenceUnitStore

    manifest = load_benchmark_manifest()
    unit_store = InferenceUnitStore(store_dir=tmp_path / "units")
    budget_guard = BenchmarkBudgetGuard(
        authorized_ceiling_usd=100.0,
        hard_stop_threshold_usd=95.0,
        prior_historical_spend_usd=5.75,
        ledger_path=tmp_path / "ledger.json",
    )

    # First session: only run CAND-0001 (simulating process stopping before CAND-0002)
    client_session_1 = CountingMockClient()
    runner_1 = EvaluationRunner(
        manifest=manifest,
        mode="live",
        api_client=client_session_1,
        unit_store=unit_store,
        budget_guard=budget_guard,
        run_id="session-1",
    )
    runner_1.run_configuration(config="C", case_ids=["CAND-0001"])
    assert client_session_1.call_count == 1

    # Second session (resume on full set CAND-0001, CAND-0002)
    client_session_2 = CountingMockClient()
    runner_2 = EvaluationRunner(
        manifest=manifest,
        mode="live",
        api_client=client_session_2,
        unit_store=unit_store,
        budget_guard=budget_guard,
        run_id="session-2",
    )
    out_2 = runner_2.run_configuration(config="C", case_ids=["CAND-0001", "CAND-0002"])

    # MUST make exactly 1 call (for CAND-0002), and ZERO additional calls for CAND-0001!
    assert client_session_2.call_count == 1
    assert "CAND-0001" in out_2.statuses_by_case
    assert "CAND-0002" in out_2.statuses_by_case
    assert out_2.statuses_by_case["CAND-0001"] == "success"
    assert out_2.statuses_by_case["CAND-0002"] == "success"


def test_truncated_responses_not_reused_as_successful(tmp_path: Path):
    """Verify truncated or incomplete inference units are rejected by the store on resume."""
    from auditor.evaluation.unit_store import InferenceUnitRecord, InferenceUnitStore

    store = InferenceUnitStore(store_dir=tmp_path / "units")
    truncated_rec = InferenceUnitRecord(
        unit_id="C_CAND-0001_single",
        run_id="run-trunc",
        configuration="C",
        case_id="CAND-0001",
        chunk_index=None,
        model_id="claude-sonnet-4-6",
        manifest_sha256="abc",
        prompt_hash="xyz",
        status="truncated",
        is_complete=False,
        raw_response="partial text",
        prompt_tokens=1000,
        completion_tokens=16384,
        cost_usd=0.25,
        duration_seconds=30.0,
        completed_at="2026-11-13T00:00:00Z",
        failure_reason="truncation",
    )
    store.save(truncated_rec)

    # Attempt to retrieve
    res = store.get(
        unit_id="C_CAND-0001_single",
        model_id="claude-sonnet-4-6",
        prompt_hash="xyz",
        manifest_sha256="abc",
    )
    assert res is None  # Must reject truncated unit!


def test_model_or_prompt_or_manifest_mismatch_prevents_unsafe_cache_reuse(tmp_path: Path):
    """Verify cache reuse is rejected when model, prompt, or manifest hashes differ."""
    from auditor.evaluation.unit_store import InferenceUnitRecord, InferenceUnitStore

    store = InferenceUnitStore(store_dir=tmp_path / "units")
    valid_rec = InferenceUnitRecord(
        unit_id="B_CAND-0001_chunk_1",
        run_id="run-valid",
        configuration="B",
        case_id="CAND-0001",
        chunk_index=1,
        model_id="claude-sonnet-4-6",
        manifest_sha256="manifest_hash_1",
        prompt_hash="prompt_hash_1",
        status="success",
        is_complete=True,
        raw_response='{"findings": []}',
        prompt_tokens=500,
        completion_tokens=100,
        cost_usd=0.003,
        duration_seconds=5.0,
        completed_at="2026-11-13T00:00:00Z",
    )
    store.save(valid_rec)

    # 1. Exact match works
    assert store.get("B_CAND-0001_chunk_1", "claude-sonnet-4-6", "prompt_hash_1", "manifest_hash_1") is not None

    # 2. Model mismatch fails
    assert store.get("B_CAND-0001_chunk_1", "gpt-4o", "prompt_hash_1", "manifest_hash_1") is None

    # 3. Prompt hash mismatch fails
    assert store.get("B_CAND-0001_chunk_1", "claude-sonnet-4-6", "prompt_hash_2", "manifest_hash_1") is None

    # 4. Manifest mismatch fails
    assert store.get("B_CAND-0001_chunk_1", "claude-sonnet-4-6", "prompt_hash_1", "manifest_hash_2") is None


def test_corrupt_or_partial_unit_record_detected_safely(tmp_path: Path):
    """Verify corrupt or unparseable JSON files in the unit store are safely ignored."""
    from auditor.evaluation.unit_store import InferenceUnitStore

    store = InferenceUnitStore(store_dir=tmp_path / "units")
    bad_file = tmp_path / "units" / "C_CAND-0001_single.json"
    bad_file.write_text("{corrupted json non-parseable...", encoding="utf-8")

    res = store.get("C_CAND-0001_single", "claude-sonnet-4-6", "any", "any")
    assert res is None


def test_budget_guard_threshold_calculations_and_stop(tmp_path: Path):
    """Verify budget guard halts when projected expenditure exceeds $95.00 safety threshold."""
    from auditor.evaluation.budget_guard import BenchmarkBudgetGuard, BudgetCeilingExceededError

    # Prior spend: $94.50. Limit: $95.00.
    guard = BenchmarkBudgetGuard(
        authorized_ceiling_usd=100.0,
        hard_stop_threshold_usd=95.0,
        prior_historical_spend_usd=94.50,
        ledger_path=tmp_path / "ledger.json",
    )

    # Large request: 20k prompt ($0.06), 32k completion ($0.48) -> $0.54 total.
    # $94.50 + $0.54 = $95.04 > $95.00 hard stop threshold!
    with pytest.raises(BudgetCeilingExceededError, match="exceed safety threshold"):
        guard.reserve_inference(reserved_prompt_tokens=20_000, max_completion_tokens=32_768)


def test_budget_guard_ledger_persistence_and_reconciliation(tmp_path: Path):
    """Verify budget guard reserves, reconciles actual tokens, and updates ledger atomically."""
    from auditor.evaluation.budget_guard import BenchmarkBudgetGuard

    ledger_path = tmp_path / "ledger.json"
    guard = BenchmarkBudgetGuard(
        authorized_ceiling_usd=100.0,
        hard_stop_threshold_usd=95.0,
        prior_historical_spend_usd=5.75,
        ledger_path=ledger_path,
    )

    reserved = guard.reserve_inference(reserved_prompt_tokens=5_000, max_completion_tokens=4_000)
    assert guard.active_reservations_usd > 0.0

    actual_cost = guard.reconcile_inference(
        reserved_amount=reserved,
        actual_prompt_tokens=4_000,
        actual_completion_tokens=2_000,
        unit_id="unit-1",
        configuration="C",
        case_id="CAND-0001",
        chunk_index=None,
        run_id="run-ledger",
        is_reused=False,
    )
    # Expected cost: 4000 * 3e-6 + 2000 * 15e-6 = 0.012 + 0.030 = 0.042
    assert round(actual_cost, 4) == 0.042
    assert guard.active_reservations_usd == 0.0
    assert guard.current_run_actual_spend_usd == actual_cost
    assert round(guard.current_cumulative_cost(), 4) == round(5.75 + 0.042, 4)

    # Verify persistent ledger file
    assert ledger_path.exists()
    with open(ledger_path, encoding="utf-8") as f:
        ledger_data = json.load(f)
    assert ledger_data["total_records"] >= 1
    assert ledger_data["records"][-1]["unit_id"] == "unit-1"
    assert ledger_data["records"][-1]["cost_usd"] == 0.042


def test_reconstructed_metrics_match_uninterrupted_execution(tmp_path: Path):
    """Verify that metrics calculated from a resumed run exactly match an uninterrupted run."""
    from auditor.evaluation.budget_guard import BenchmarkBudgetGuard
    from auditor.evaluation.manifest import load_benchmark_manifest
    from auditor.evaluation.metrics import compute_configuration_metrics
    from auditor.evaluation.runner import EvaluationRunner
    from auditor.evaluation.unit_store import InferenceUnitStore

    manifest = load_benchmark_manifest()
    cases = [manifest.get_case("CAND-0001")]

    # 1. Uninterrupted run
    client_uninterrupted = CountingMockClient()
    runner_uninterrupted = EvaluationRunner(
        manifest=manifest,
        mode="live",
        api_client=client_uninterrupted,
        unit_store=InferenceUnitStore(store_dir=tmp_path / "store_a"),
        budget_guard=BenchmarkBudgetGuard(
            baseline_historical_spend_usd=0.0,
            ledger_path=tmp_path / "ledger_a.json",
        ),
        run_id="run-uninterrupted",
    )
    out_a = runner_uninterrupted.run_configuration(config="C", case_ids=["CAND-0001"])
    metrics_a, _ = compute_configuration_metrics(
        configuration="C",
        manifest_cases=cases,
        predictions_by_case=out_a.predictions_by_case,
        statuses_by_case=out_a.statuses_by_case,
        durations_by_case=out_a.durations_by_case,
        provenance_by_case=out_a.provenance_by_case,
        cost_usd=out_a.cost_usd,
    )

    # 2. Resumed run
    store_b = InferenceUnitStore(store_dir=tmp_path / "store_b")
    client_interrupted = CountingMockClient()
    runner_interrupted = EvaluationRunner(
        manifest=manifest,
        mode="live",
        api_client=client_interrupted,
        unit_store=store_b,
        budget_guard=BenchmarkBudgetGuard(
            baseline_historical_spend_usd=0.0,
            ledger_path=tmp_path / "ledger_b.json",
        ),
        run_id="run-resumed",
    )
    # Step 1: Initial run
    runner_interrupted.run_configuration(config="C", case_ids=["CAND-0001"])
    # Step 2: Resume run
    client_resumed = CountingMockClient()
    runner_resumed = EvaluationRunner(
        manifest=manifest,
        mode="live",
        api_client=client_resumed,
        unit_store=store_b,
        budget_guard=BenchmarkBudgetGuard(
            baseline_historical_spend_usd=0.0,
            ledger_path=tmp_path / "ledger_b.json",
        ),
        run_id="run-resumed",
    )
    out_b = runner_resumed.run_configuration(config="C", case_ids=["CAND-0001"])
    metrics_b, _ = compute_configuration_metrics(
        configuration="C",
        manifest_cases=cases,
        predictions_by_case=out_b.predictions_by_case,
        statuses_by_case=out_b.statuses_by_case,
        durations_by_case=out_b.durations_by_case,
        provenance_by_case=out_b.provenance_by_case,
        cost_usd=out_b.cost_usd,
    )

    # Reconstructed metrics must be identical
    assert metrics_a.true_positives == metrics_b.true_positives
    assert metrics_a.false_positives == metrics_b.false_positives
    assert metrics_a.recall == metrics_b.recall
    assert metrics_a.f1_score == metrics_b.f1_score
    assert client_resumed.call_count == 0


def test_tokens_and_costs_not_double_counted_after_resume(tmp_path: Path):
    """Verify that resumed units do not add additional spend to current run actual spend."""
    from auditor.evaluation.budget_guard import BenchmarkBudgetGuard
    from auditor.evaluation.manifest import load_benchmark_manifest
    from auditor.evaluation.runner import EvaluationRunner
    from auditor.evaluation.unit_store import InferenceUnitStore

    manifest = load_benchmark_manifest()
    store = InferenceUnitStore(store_dir=tmp_path / "units")
    guard = BenchmarkBudgetGuard(
        authorized_ceiling_usd=100.0,
        hard_stop_threshold_usd=95.0,
        prior_historical_spend_usd=5.75,
        ledger_path=tmp_path / "ledger.json",
    )

    # Run 1: CAND-0001
    client_1 = CountingMockClient()
    runner_1 = EvaluationRunner(
        manifest=manifest,
        mode="live",
        api_client=client_1,
        unit_store=store,
        budget_guard=guard,
        run_id="run-1",
    )
    runner_1.run_configuration(config="C", case_ids=["CAND-0001"])
    run_1_spend = guard.current_run_actual_spend_usd
    assert run_1_spend > 0.0

    # Run 2: Resume on CAND-0001 with new guard instance
    guard_2 = BenchmarkBudgetGuard(
        authorized_ceiling_usd=100.0,
        hard_stop_threshold_usd=95.0,
        prior_historical_spend_usd=5.75 + run_1_spend,
        ledger_path=tmp_path / "ledger_2.json",
    )
    client_2 = CountingMockClient()
    runner_2 = EvaluationRunner(
        manifest=manifest,
        mode="live",
        api_client=client_2,
        unit_store=store,
        budget_guard=guard_2,
        run_id="run-2",
    )
    runner_2.run_configuration(config="C", case_ids=["CAND-0001"])

    # Current run spend in session 2 MUST be 0.0 because it was reused!
    assert guard_2.current_run_actual_spend_usd == 0.0
    assert client_2.call_count == 0


def test_cli_guard_permits_resume_on_existing_directory(tmp_path: Path):
    """Verify that passing --resume allows pointing to an existing non-empty directory."""
    import subprocess
    import sys

    out_dir = tmp_path / "eval_run"
    out_dir.mkdir()
    (out_dir / "some_previous_file.txt").write_text("existing", encoding="utf-8")

    # Without --resume, CLI rejects non-empty directory (exit code 2)
    cmd_fail = [
        sys.executable,
        "tools/evaluate_configs.py",
        "--configs", "A",
        "--cases", "CAND-0001",
        "--mode", "offline",
        "--output-dir", str(out_dir),
        "--ledger-path", str(tmp_path / "ledger.json"),
    ]
    res_fail = subprocess.run(cmd_fail, capture_output=True, text=True)
    assert res_fail.returncode == 2
    assert "DESTINATION ERROR" in res_fail.stderr

    # With --resume, CLI accepts existing directory and proceeds
    cmd_resume = [
        sys.executable,
        "tools/evaluate_configs.py",
        "--configs", "A",
        "--cases", "CAND-0001",
        "--mode", "offline",
        "--output-dir", str(out_dir),
        "--ledger-path", str(tmp_path / "ledger.json"),
        "--resume",
    ]
    res_resume = subprocess.run(cmd_resume, capture_output=True, text=True)
    assert res_resume.returncode == 0


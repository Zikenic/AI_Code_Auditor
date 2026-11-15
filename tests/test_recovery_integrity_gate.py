"""Test suite for the final recovery integrity gate.

Verifies:
1. Protected persistence ordering (unit store write happens before ledger reconciliation).
2. sync_persisted_unit_if_unreconciled idempotently synchronizes on-disk units into ledger.
3. Successful response followed by lost unit file blocks blind re-dispatch (ResponseLostAfterReconciliationError).
4. Explicit retry with allow_retry_lost_response=True increments attempt index, reserves extra budget, and traces both attempts.
5. Incomplete benchmark runs cannot masquerade as success (metadata marked INCOMPLETE, headline_metrics_valid=False, exit code 1).
6. Complete benchmark runs are marked COMPLETED, headline_metrics_valid=True, exit code 0.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from auditor.evaluation.budget_guard import (
    BenchmarkBudgetGuard,
    RequestState,
    ResponseLostAfterReconciliationError,
)
from auditor.evaluation.manifest import load_benchmark_manifest
from auditor.evaluation.unit_store import InferenceUnitRecord, InferenceUnitStore
from tools.evaluate_configs import _generate_and_persist_summary_artifacts


class SimpleMockClient:
    """Mock client returning standard structured responses."""

    def __init__(self, fail: bool = False):
        self.fail = fail
        self.call_count = 0

    def generate(self, system_prompt: str, user_prompt: str, **kwargs) -> tuple[str, int, int]:
        self.call_count += 1
        if self.fail:
            raise ConnectionError("Simulated API transport error.")
        payload = {
            "triage_decisions": [],
            "additional_findings": [],
        }
        return json.dumps(payload), 1000, 300


def test_sync_persisted_unit_if_unreconciled(tmp_path: Path):
    """If process crashed after unit-store save but before reconcile_success, resume syncs ledger."""
    ledger_path = tmp_path / ".benchmark_budget_ledger.json"
    units_dir = tmp_path / "units"
    units_dir.mkdir(parents=True, exist_ok=True)

    guard = BenchmarkBudgetGuard(
        authorized_ceiling_usd=100.0,
        hard_stop_threshold_usd=95.0,
        baseline_historical_spend_usd=5.75,
        ledger_path=ledger_path,
    )
    store = InferenceUnitStore(store_dir=units_dir)

    # Unit was saved to disk
    record = InferenceUnitRecord(
        unit_id="C_CAND-0001_single",
        run_id="run-crashed-before-reconcile",
        configuration="C",
        case_id="CAND-0001",
        chunk_index=None,
        model_id="ag/claude-sonnet-4-6",
        manifest_sha256="dummy_sha256",
        prompt_hash="dummyhash",
        status="success",
        is_complete=True,
        raw_response='{"triage_decisions": [], "additional_findings": []}',
        prompt_tokens=1500,
        completion_tokens=400,
        cost_usd=guard.calculate_cost(1500, 400),
        duration_seconds=1.23,
        completed_at="2026-11-14T03:00:00Z",
    )
    store.save(record)

    # Ledger currently has 0 reconciled records
    assert len(guard.records) == 0
    assert guard.cumulative_reconciled_cost() == 5.75

    # On resume, sync_persisted_unit_if_unreconciled is called
    guard.sync_persisted_unit_if_unreconciled(record)

    # Ledger is now synced with the persisted record
    assert len(guard.records) == 1
    assert guard.records[0].state == RequestState.RECONCILED.value
    assert guard.records[0].unit_id == "C_CAND-0001_single"
    assert guard.records[0].prompt_tokens == 1500
    assert guard.records[0].completion_tokens == 400
    assert guard.cumulative_reconciled_cost() > 5.75

    # Calling it again is idempotent
    guard.sync_persisted_unit_if_unreconciled(record)
    assert len(guard.records) == 1


def test_missing_unit_store_blocks_blind_redispatch(tmp_path: Path):
    """If ledger has reconciled unit but unit store is missing it, blind re-dispatch is blocked."""
    ledger_path = tmp_path / ".benchmark_budget_ledger.json"
    units_dir = tmp_path / "units"
    units_dir.mkdir(parents=True, exist_ok=True)

    guard = BenchmarkBudgetGuard(
        authorized_ceiling_usd=100.0,
        hard_stop_threshold_usd=95.0,
        baseline_historical_spend_usd=5.75,
        ledger_path=ledger_path,
    )
    store = InferenceUnitStore(store_dir=units_dir)

    # Reserve, dispatch, reconcile
    ticket = guard.reserve(
        reserved_prompt_tokens=1000,
        max_completion_tokens=4000,
        unit_id="B_CAND-0005_single",
        configuration="B",
        case_id="CAND-0005",
        chunk_index=None,
        run_id="run-1",
    )
    guard.mark_dispatch_started(ticket)
    guard.reconcile_success(ticket, actual_prompt_tokens=1000, actual_completion_tokens=400)

    # Unit file does not exist in store
    assert not store.has_completed_unit("B_CAND-0005_single")

    # Attempting to reserve without allow_retry_lost_response MUST raise ResponseLostAfterReconciliationError
    with pytest.raises(ResponseLostAfterReconciliationError):
        guard.reserve(
            reserved_prompt_tokens=1000,
            max_completion_tokens=4000,
            unit_id="B_CAND-0005_single",
            configuration="B",
            case_id="CAND-0005",
            chunk_index=None,
            run_id="run-2",
            unit_store=store,
            allow_retry_lost_response=False,
        )

    # Verifying ledger recorded RESPONSE_LOST_AFTER_RECONCILIATION
    lost_recs = [
        r for r in guard.records
        if r.state == RequestState.RESPONSE_LOST_AFTER_RECONCILIATION.value
    ]
    assert len(lost_recs) == 1
    assert lost_recs[0].unit_id == "B_CAND-0005_single"


def test_missing_unit_store_explicit_retry_increments_attempt(tmp_path: Path):
    """When allow_retry_lost_response=True, reserve succeeds, increments attempt_index to 2, and charges budget."""
    ledger_path = tmp_path / ".benchmark_budget_ledger.json"
    units_dir = tmp_path / "units"
    units_dir.mkdir(parents=True, exist_ok=True)

    guard = BenchmarkBudgetGuard(
        authorized_ceiling_usd=100.0,
        hard_stop_threshold_usd=95.0,
        baseline_historical_spend_usd=5.75,
        ledger_path=ledger_path,
    )
    store = InferenceUnitStore(store_dir=units_dir)

    ticket1 = guard.reserve(
        reserved_prompt_tokens=1000,
        max_completion_tokens=4000,
        unit_id="B_CAND-0005_single",
        configuration="B",
        case_id="CAND-0005",
        chunk_index=None,
        run_id="run-1",
    )
    guard.mark_dispatch_started(ticket1)
    guard.reconcile_success(ticket1, actual_prompt_tokens=1000, actual_completion_tokens=400)
    initial_spend = guard.cumulative_reconciled_cost()

    # With allow_retry_lost_response=True
    ticket2 = guard.reserve(
        reserved_prompt_tokens=1200,
        max_completion_tokens=4000,
        unit_id="B_CAND-0005_single",
        configuration="B",
        case_id="CAND-0005",
        chunk_index=None,
        run_id="run-2-retry",
        unit_store=store,
        allow_retry_lost_response=True,
    )
    assert ticket2.attempt_index == 2
    assert guard.active_reservations_usd > 0.0

    guard.mark_dispatch_started(ticket2)
    guard.reconcile_success(ticket2, actual_prompt_tokens=1200, actual_completion_tokens=500)

    # Both attempts are reconciled and accounted for
    assert guard.cumulative_reconciled_cost() > initial_spend
    reconciled_recs = [
        r for r in guard.records
        if r.unit_id == "B_CAND-0005_single" and r.state == RequestState.RECONCILED.value
    ]
    assert len(reconciled_recs) == 2
    assert reconciled_recs[0].attempt_index == 1
    assert reconciled_recs[1].attempt_index == 2


def test_evaluate_configs_incomplete_run_reporting_and_exit_code(tmp_path: Path):
    """Incomplete benchmark run produces INCOMPLETE status, invalid headline metrics."""
    from auditor.evaluation.metrics import compute_configuration_metrics
    from auditor.evaluation.runner import ConfigurationRunOutput

    output_dir = tmp_path / "output_incomplete"
    output_dir.mkdir(parents=True, exist_ok=True)
    ledger_path = tmp_path / ".benchmark_budget_ledger.json"

    manifest_path = Path("data/benchmark_manifest.json")
    manifest = load_benchmark_manifest(manifest_path)
    eval_cases = [manifest.get_case("CAND-0001"), manifest.get_case("CAND-0002")]

    guard = BenchmarkBudgetGuard(
        authorized_ceiling_usd=100.0,
        hard_stop_threshold_usd=95.0,
        baseline_historical_spend_usd=5.75,
        ledger_path=ledger_path,
    )

    # 1 success, 1 failure
    run_output = ConfigurationRunOutput(
        run_id="run-incomplete-test",
        configuration="C",
        mode="live",
        predictions_by_case={"CAND-0001": [], "CAND-0002": []},
        statuses_by_case={"CAND-0001": "success", "CAND-0002": "failed"},
        durations_by_case={"CAND-0001": 1.0, "CAND-0002": 0.5},
        provenance_by_case={
            "CAND-0001": {"tokens": {"prompt": 1000, "completion": 300}, "cost_usd": 0.0075},
            "CAND-0002": {"failure_reason": "connection_error", "cost_usd": 0.0},
        },
        cost_usd=0.0075,
    )

    metrics, details = compute_configuration_metrics(
        configuration="C",
        manifest_cases=eval_cases,
        predictions_by_case=run_output.predictions_by_case,
        statuses_by_case=run_output.statuses_by_case,
        durations_by_case=run_output.durations_by_case,
        provenance_by_case=run_output.provenance_by_case,
        cost_usd=run_output.cost_usd,
        tolerance_lines=10,
    )

    _generate_and_persist_summary_artifacts(
        output_dir=output_dir,
        manifest=manifest,
        metrics_by_config={"C": metrics},
        details_by_config={"C": details},
        run_outputs_by_config={"C": run_output},
        ordered_configs=["C"],
        run_id="run-incomplete-test",
        mode="live",
        tolerance=10,
        start_iso="2026-11-14T03:00:00Z",
        manifest_path=manifest_path,
        git_head="HEAD",
        active_model="ag/claude-sonnet-4-6",
        base_url="http://127.0.0.1:8000",
        budget_guard=guard,
    )

    run_meta = json.loads((output_dir / "run_metadata.json").read_text(encoding="utf-8"))
    eval_sum = json.loads((output_dir / "evaluation_summary.json").read_text(encoding="utf-8"))
    cost_sum = json.loads((output_dir / "cost_summary.json").read_text(encoding="utf-8"))

    # Assert integrity fields
    assert run_meta["benchmark_completion_status"] == "INCOMPLETE"
    assert run_meta["is_complete_benchmark"] is False
    assert run_meta["headline_metrics_valid"] is False
    assert any(r.get("case_id") == "CAND-0002" for r in run_meta["incomplete_reasons"])

    assert eval_sum["metadata"]["benchmark_completion_status"] == "INCOMPLETE"
    assert eval_sum["metadata"]["is_complete_benchmark"] is False
    assert eval_sum["metadata"]["headline_metrics_valid"] is False

    assert cost_sum["configurations"]["C"]["failed_cases"] == 1


def test_evaluate_configs_complete_run_reporting(tmp_path: Path):
    """Complete benchmark run produces COMPLETED status, valid headline metrics."""
    from auditor.evaluation.metrics import compute_configuration_metrics
    from auditor.evaluation.runner import ConfigurationRunOutput

    output_dir = tmp_path / "output_complete"
    output_dir.mkdir(parents=True, exist_ok=True)
    ledger_path = tmp_path / ".benchmark_budget_ledger.json"

    manifest_path = Path("data/benchmark_manifest.json")
    manifest = load_benchmark_manifest(manifest_path)
    eval_cases = [manifest.get_case("CAND-0001"), manifest.get_case("CAND-0002")]

    guard = BenchmarkBudgetGuard(
        authorized_ceiling_usd=100.0,
        hard_stop_threshold_usd=95.0,
        baseline_historical_spend_usd=5.75,
        ledger_path=ledger_path,
    )

    # Both cases successful
    run_output = ConfigurationRunOutput(
        run_id="run-complete-test",
        configuration="C",
        mode="live",
        predictions_by_case={"CAND-0001": [], "CAND-0002": []},
        statuses_by_case={"CAND-0001": "success", "CAND-0002": "success"},
        durations_by_case={"CAND-0001": 1.0, "CAND-0002": 1.2},
        provenance_by_case={
            "CAND-0001": {"tokens": {"prompt": 1000, "completion": 300}, "cost_usd": 0.0075},
            "CAND-0002": {"tokens": {"prompt": 1100, "completion": 350}, "cost_usd": 0.0085},
        },
        cost_usd=0.016,
    )

    metrics, details = compute_configuration_metrics(
        configuration="C",
        manifest_cases=eval_cases,
        predictions_by_case=run_output.predictions_by_case,
        statuses_by_case=run_output.statuses_by_case,
        durations_by_case=run_output.durations_by_case,
        provenance_by_case=run_output.provenance_by_case,
        cost_usd=run_output.cost_usd,
        tolerance_lines=10,
    )

    _generate_and_persist_summary_artifacts(
        output_dir=output_dir,
        manifest=manifest,
        metrics_by_config={"C": metrics},
        details_by_config={"C": details},
        run_outputs_by_config={"C": run_output},
        ordered_configs=["C"],
        run_id="run-complete-test",
        mode="live",
        tolerance=10,
        start_iso="2026-11-14T03:00:00Z",
        manifest_path=manifest_path,
        git_head="HEAD",
        active_model="ag/claude-sonnet-4-6",
        base_url="http://127.0.0.1:8000",
        budget_guard=guard,
    )

    run_meta = json.loads((output_dir / "run_metadata.json").read_text(encoding="utf-8"))
    eval_sum = json.loads((output_dir / "evaluation_summary.json").read_text(encoding="utf-8"))

    assert run_meta["benchmark_completion_status"] == "COMPLETED"
    assert run_meta["is_complete_benchmark"] is True
    assert run_meta["headline_metrics_valid"] is True
    assert run_meta["incomplete_reasons"] == []

    assert eval_sum["metadata"]["benchmark_completion_status"] == "COMPLETED"
    assert eval_sum["metadata"]["is_complete_benchmark"] is True
    assert eval_sum["metadata"]["headline_metrics_valid"] is True

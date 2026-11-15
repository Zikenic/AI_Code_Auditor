"""Regression test suite for budget ledger lifecycle, administrative resolution, and decoupled integrity gate.

Tests:
1. Reconciled retry superseding a historical response-loss marker.
2. Prompt-hash or model mismatch preventing recovery classification.
3. Orphaned DISPATCH_STARTED conversion into an auditable uncertain terminal state.
4. Effective spending remaining unchanged during that conversion.
5. Idempotent administrative resolution.
6. Historical ledger records remaining immutable.
7. Uncertain expenditure remaining budget-accounted after retry authorization.
8. Dataset completion remaining independent of historical financial uncertainty.
9. Genuine incomplete checkpoints still producing failure.
10. Budget ceiling violations still producing failure.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from auditor.evaluation.budget_guard import (
    BenchmarkBudgetGuard,
    BudgetCeilingExceededError,
    BudgetLedgerRecord,
    FileLock,
    RequestState,
)
from auditor.evaluation.manifest import load_benchmark_manifest
from auditor.evaluation.metrics import compute_configuration_metrics
from auditor.evaluation.runner import ConfigurationRunOutput
from auditor.evaluation.unit_store import InferenceUnitRecord, InferenceUnitStore
from tools.evaluate_configs import _generate_and_persist_summary_artifacts


def test_reconciled_retry_supersedes_response_loss_marker(tmp_path: Path):
    """Test 1: An authorized, reconciled retry with valid persisted unit artifact supersedes response loss."""
    ledger_path = tmp_path / ".benchmark_budget_ledger.json"
    units_dir = tmp_path / "units"
    units_dir.mkdir(parents=True, exist_ok=True)

    guard = BenchmarkBudgetGuard(ledger_path=ledger_path)
    store = InferenceUnitStore(store_dir=units_dir, manifest_sha256="test_sha256")

    unit_id = "B_CAND-0001_chunk_1"
    model_id = "cx/gpt-6-luna"
    prompt_hash = "valid_prompt_hash_123"

    # Attempt 1: Reconciled, then lost
    tkt1 = guard.reserve(
        reserved_prompt_tokens=1000,
        max_completion_tokens=500,
        unit_id=unit_id,
        configuration="B",
        case_id="CAND-0001",
        chunk_index=1,
        run_id="run-1",
        attempt_index=1,
    )
    guard.mark_dispatch_started(tkt1)
    guard.reconcile_success(tkt1, 800, 200)

    # Simulate response loss record
    rec_lost = BudgetLedgerRecord(
        timestamp="2026-11-14T01:00:00Z",
        run_id="run-2",
        unit_id=unit_id,
        ticket_id=None,
        configuration="B",
        case_id="CAND-0001",
        chunk_index=1,
        state=RequestState.RESPONSE_LOST_AFTER_RECONCILIATION.value,
        prompt_tokens=0,
        completion_tokens=0,
        cost_usd=0.0,
        reserved_cost_usd=0.0,
        uncertain_cost_usd=0.0,
        cumulative_reconciled_usd=guard.cumulative_reconciled_cost(),
        cumulative_effective_usd=guard.cumulative_effective_cost(),
        is_reused=False,
        error_message="Unit artifact missing.",
        attempt_index=1,
    )
    with FileLock(guard.lock_path):
        guard.records.append(rec_lost)
        guard._save_ledger_locked()

    # Before Attempt 2: Unit is marked unresolved lost
    assert guard.get_unresolved_lost_responses(store, expected_model=model_id, expected_manifest_sha256="test_sha256") == [unit_id]
    assert guard.get_recovered_lost_responses(store, expected_model=model_id, expected_manifest_sha256="test_sha256") == []

    # Attempt 2: Authorized retry runs and persists unit record
    tkt2 = guard.reserve(
        reserved_prompt_tokens=1000,
        max_completion_tokens=500,
        unit_id=unit_id,
        configuration="B",
        case_id="CAND-0001",
        chunk_index=1,
        run_id="run-3",
        allow_retry_lost_response=True,
        attempt_index=2,
    )
    guard.mark_dispatch_started(tkt2)

    persisted = InferenceUnitRecord(
        unit_id=unit_id,
        run_id="run-3",
        configuration="B",
        case_id="CAND-0001",
        chunk_index=1,
        model_id=model_id,
        manifest_sha256="test_sha256",
        prompt_hash=prompt_hash,
        status="success",
        is_complete=True,
        raw_response='{"findings": []}',
        prompt_tokens=850,
        completion_tokens=220,
        cost_usd=guard.calculate_cost(850, 220),
        duration_seconds=2.5,
        completed_at="2026-11-14T02:00:00Z",
    )
    store.save(persisted)
    guard.reconcile_success(tkt2, 850, 220)

    # After Attempt 2: Unit is recognized as recovered, unresolved list is empty
    assert guard.get_unresolved_lost_responses(store, expected_model=model_id, expected_manifest_sha256="test_sha256") == []
    assert guard.get_recovered_lost_responses(store, expected_model=model_id, expected_manifest_sha256="test_sha256") == [unit_id]


def test_recovery_rejected_on_model_or_prompt_mismatch(tmp_path: Path):
    """Test 2: A mismatch in model_id or prompt_hash prevents classifying a lost unit as recovered."""
    ledger_path = tmp_path / ".benchmark_budget_ledger.json"
    units_dir = tmp_path / "units"
    units_dir.mkdir(parents=True, exist_ok=True)

    guard = BenchmarkBudgetGuard(ledger_path=ledger_path)
    store = InferenceUnitStore(store_dir=units_dir, manifest_sha256="test_sha256")

    unit_id = "B_CAND-0001_chunk_1"

    # Attempt 1: Lost marker
    tkt1 = guard.reserve(1000, 500, unit_id, "B", "CAND-0001", 1, "run-1", attempt_index=1)
    guard.mark_dispatch_started(tkt1)
    guard.reconcile_success(tkt1, 800, 200)

    with FileLock(guard.lock_path):
        guard.records.append(BudgetLedgerRecord(
            timestamp="2026-11-14T01:00:00Z",
            run_id="run-2",
            unit_id=unit_id,
            ticket_id=None,
            configuration="B",
            case_id="CAND-0001",
            chunk_index=1,
            state=RequestState.RESPONSE_LOST_AFTER_RECONCILIATION.value,
            prompt_tokens=0,
            completion_tokens=0,
            cost_usd=0.0,
            reserved_cost_usd=0.0,
            uncertain_cost_usd=0.0,
            cumulative_reconciled_usd=guard.cumulative_reconciled_cost(),
            cumulative_effective_usd=guard.cumulative_effective_cost(),
            is_reused=False,
            error_message="Unit artifact missing.",
            attempt_index=1,
        ))
        guard._save_ledger_locked()

    # Attempt 2 reconciled, BUT artifact has wrong model_id ("legacy-model" vs "cx/gpt-6-luna")
    tkt2 = guard.reserve(1000, 500, unit_id, "B", "CAND-0001", 1, "run-3", allow_retry_lost_response=True, attempt_index=2)
    guard.mark_dispatch_started(tkt2)
    guard.reconcile_success(tkt2, 850, 220)

    persisted_mismatch = InferenceUnitRecord(
        unit_id=unit_id,
        run_id="run-3",
        configuration="B",
        case_id="CAND-0001",
        chunk_index=1,
        model_id="legacy-model",
        manifest_sha256="test_sha256",
        prompt_hash="dummyhash",
        status="success",
        is_complete=True,
        raw_response='{"findings": []}',
        prompt_tokens=850,
        completion_tokens=220,
        cost_usd=0.01,
        duration_seconds=2.5,
        completed_at="2026-11-14T02:00:00Z",
    )
    store.save(persisted_mismatch)

    # When checking against expected model "cx/gpt-6-luna", recovery is rejected
    unresolved = guard.get_unresolved_lost_responses(store, expected_model="cx/gpt-6-luna", expected_manifest_sha256="test_sha256")
    assert unresolved == [unit_id]


def test_orphaned_dispatch_started_administrative_resolution(tmp_path: Path):
    """Test 3: An orphaned DISPATCH_STARTED record is administratively resolved into OUTCOME_UNKNOWN."""
    ledger_path = tmp_path / ".benchmark_budget_ledger.json"
    guard = BenchmarkBudgetGuard(ledger_path=ledger_path)

    unit_id = "B_CAND-0008_chunk_1"
    tkt = guard.reserve(1000, 500, unit_id, "B", "CAND-0008", 1, "run-crash", attempt_index=1)
    guard.mark_dispatch_started(tkt)

    assert guard.active_reservations_usd > 0.0
    assert guard.total_uncertain_usd == 0.0

    # Administrative resolution
    resolved = guard.administratively_resolve_stale_dispatch_started(tkt.ticket_id)
    assert resolved is True

    # Exposure transitioned from active reservations to uncertain expenditure
    assert guard.active_reservations_usd == 0.0
    assert guard.total_uncertain_usd == tkt.reserved_amount_usd
    assert guard.records[-1].state == RequestState.OUTCOME_UNKNOWN.value
    assert guard.records[-1].uncertain_cost_usd == tkt.reserved_amount_usd


def test_effective_spending_unchanged_during_conversion(tmp_path: Path):
    """Test 4: Cumulative effective spending remains strictly unchanged during conversion."""
    ledger_path = tmp_path / ".benchmark_budget_ledger.json"
    guard = BenchmarkBudgetGuard(ledger_path=ledger_path)

    tkt = guard.reserve(2000, 1000, "B_CAND-0008_chunk_1", "B", "CAND-0008", 1, "run-crash", attempt_index=1)
    guard.mark_dispatch_started(tkt)

    eff_before = guard.cumulative_effective_cost()
    guard.administratively_resolve_stale_dispatch_started(tkt.ticket_id)
    eff_after = guard.cumulative_effective_cost()

    assert eff_before == eff_after


def test_administrative_resolution_is_idempotent(tmp_path: Path):
    """Test 5: Administrative resolution is strictly idempotent (subsequent calls return False and do not alter state)."""
    ledger_path = tmp_path / ".benchmark_budget_ledger.json"
    guard = BenchmarkBudgetGuard(ledger_path=ledger_path)

    tkt = guard.reserve(1000, 500, "B_CAND-0008_chunk_1", "B", "CAND-0008", 1, "run-crash", attempt_index=1)
    guard.mark_dispatch_started(tkt)

    first_call = guard.administratively_resolve_stale_dispatch_started(tkt.ticket_id)
    assert first_call is True
    records_count_after_first = len(guard.records)

    # Second call must be a no-op
    second_call = guard.administratively_resolve_stale_dispatch_started(tkt.ticket_id)
    assert second_call is False
    assert len(guard.records) == records_count_after_first


def test_historical_ledger_records_remain_immutable(tmp_path: Path):
    """Test 6: Historical ledger records are never rewritten or altered during administrative resolution."""
    ledger_path = tmp_path / ".benchmark_budget_ledger.json"
    guard = BenchmarkBudgetGuard(ledger_path=ledger_path)

    tkt = guard.reserve(1000, 500, "B_CAND-0008_chunk_1", "B", "CAND-0008", 1, "run-crash", attempt_index=1)
    guard.mark_dispatch_started(tkt)

    historical_snapshot = [json.loads(json.dumps(r.__dict__)) for r in guard.records]

    guard.administratively_resolve_stale_dispatch_started(tkt.ticket_id)

    # First N records must match historical snapshot exactly
    for i, orig in enumerate(historical_snapshot):
        current = guard.records[i].__dict__
        for k, v in orig.items():
            assert current[k] == v, f"Field {k} of historical record {i} was mutated!"


def test_uncertain_expenditure_retained_after_retry_authorization(tmp_path: Path):
    """Test 7: Uncertain expenditure remains accounted for against budget ceiling even after authorized retry."""
    ledger_path = tmp_path / ".benchmark_budget_ledger.json"
    guard = BenchmarkBudgetGuard(ledger_path=ledger_path)

    unit_id = "B_CAND-0006_chunk_1"
    tkt1 = guard.reserve(1000, 500, unit_id, "B", "CAND-0006", 1, "run-1", attempt_index=1)
    guard.mark_dispatch_started(tkt1)
    guard.record_outcome_unknown(tkt1, error_message="Read timed out")

    uncertain_amount = guard.total_uncertain_usd
    assert uncertain_amount > 0.0

    # Authorized retry
    tkt2 = guard.reserve(1000, 500, unit_id, "B", "CAND-0006", 1, "run-2", allow_retry_uncertain=True, attempt_index=2)
    guard.mark_dispatch_started(tkt2)
    retry_cost = guard.reconcile_success(tkt2, 500, 100)

    # Uncertain expenditure from Attempt 1 is NOT erased or reduced by Attempt 2!
    assert guard.total_uncertain_usd == uncertain_amount
    assert guard.total_reconciled_usd == retry_cost


def test_dataset_completion_independent_of_historical_uncertainty(tmp_path: Path):
    """Test 8: Benchmark dataset completion is decoupled from historical financial uncertainty."""
    output_dir = tmp_path / "results"
    output_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = Path(__file__).resolve().parents[1] / "data" / "benchmark_manifest.json"
    manifest = load_benchmark_manifest(manifest_path)

    ledger_path = tmp_path / ".benchmark_budget_ledger.json"
    guard = BenchmarkBudgetGuard(ledger_path=ledger_path)

    # Inject historical uncertain expenditure
    tkt = guard.reserve(1000, 500, "HISTORICAL_UNIT", "B", "CAND-0006", 1, "prior-run")
    guard.mark_dispatch_started(tkt)
    guard.record_outcome_unknown(tkt, "Historical timeout")
    assert guard.has_uncertain_expenditure() is True

    # Complete evaluation for 1 case in Config A
    c1 = manifest.cases[0]
    ro = ConfigurationRunOutput(
        run_id="run-test",
        configuration="A",
        mode="offline",
        predictions_by_case={c1.case_id: []},
        statuses_by_case={c1.case_id: "success"},
        durations_by_case={c1.case_id: 1.0},
        provenance_by_case={c1.case_id: {"source": "static", "status": "success", "cost_usd": 0.0}},
        cost_usd=0.0,
    )
    sub_manifest = manifest.model_copy(update={"cases": [c1]})
    m, d = compute_configuration_metrics("A", [c1], ro.predictions_by_case, ro.statuses_by_case, ro.durations_by_case, ro.provenance_by_case, 0.0, 10)

    is_complete, status, incomplete_reasons = _generate_and_persist_summary_artifacts(
        output_dir=output_dir,
        manifest=sub_manifest,
        metrics_by_config={"A": m},
        details_by_config={"A": d},
        run_outputs_by_config={"A": ro},
        ordered_configs=["A"],
        run_id="run-test",
        mode="offline",
        tolerance=10,
        start_iso="2026-11-14T00:00:00Z",
        manifest_path=manifest_path,
        git_head="HEAD",
        active_model="static",
        base_url="none",
        budget_guard=guard,
    )

    eval_sum = json.loads((output_dir / "evaluation_summary.json").read_text(encoding="utf-8"))

    # The dataset IS complete, but financial uncertainty is explicitly warned
    assert is_complete is True
    assert status == "COMPLETED"
    assert eval_sum["metadata"]["dataset_completeness_status"] == "COMPLETE"
    assert eval_sum["metadata"]["financial_reconciliation_status"] == "CONSERVATIVE_UNCERTAINTY"
    assert len(eval_sum["metadata"]["financial_warnings"]) > 0


def test_genuine_incomplete_checkpoint_produces_failure(tmp_path: Path):
    """Test 9: A checkpoint with missing or failed cases produces non-success status."""
    output_dir = tmp_path / "results"
    manifest_path = Path(__file__).resolve().parents[1] / "data" / "benchmark_manifest.json"
    manifest = load_benchmark_manifest(manifest_path)

    c1, c2 = manifest.cases[0], manifest.cases[1]
    sub_manifest = manifest.model_copy(update={"cases": [c1, c2]})

    # Case 2 failed
    ro = ConfigurationRunOutput(
        run_id="run-failed",
        configuration="B",
        mode="live",
        predictions_by_case={c1.case_id: [], c2.case_id: []},
        statuses_by_case={c1.case_id: "success", c2.case_id: "failed"},
        durations_by_case={c1.case_id: 1.0, c2.case_id: 0.5},
        provenance_by_case={c1.case_id: {"cost_usd": 0.01}, c2.case_id: {"error": "API error"}},
        cost_usd=0.01,
    )
    m, d = compute_configuration_metrics("B", [c1, c2], ro.predictions_by_case, ro.statuses_by_case, ro.durations_by_case, ro.provenance_by_case, 0.01, 10)

    is_complete, status, reasons = _generate_and_persist_summary_artifacts(
        output_dir=output_dir,
        manifest=sub_manifest,
        metrics_by_config={"B": m},
        details_by_config={"B": d},
        run_outputs_by_config={"B": ro},
        ordered_configs=["B"],
        run_id="run-failed",
        mode="live",
        tolerance=10,
        start_iso="2026-11-14T00:00:00Z",
        manifest_path=manifest_path,
        git_head="HEAD",
        active_model="cx/gpt-6-luna",
        base_url="none",
    )

    assert is_complete is False
    assert status == "INCOMPLETE"
    assert any(r.get("case_id") == c2.case_id for r in reasons)


def test_budget_ceiling_violations_produce_failure(tmp_path: Path):
    """Test 10: Projected cost exceeding hard stop threshold ($95.00) raises BudgetCeilingExceededError."""
    ledger_path = tmp_path / ".benchmark_budget_ledger.json"
    guard = BenchmarkBudgetGuard(
        authorized_ceiling_usd=100.0,
        hard_stop_threshold_usd=95.0,
        baseline_historical_spend_usd=94.50,  # near limit
        ledger_path=ledger_path,
    )

    # A request costing $1.00 pushes effective total to $95.50 > $95.00
    with pytest.raises(BudgetCeilingExceededError, match="exceed safety threshold"):
        guard.reserve(
            reserved_prompt_tokens=100_000,
            max_completion_tokens=50_000,
            unit_id="EXPENSIVE_UNIT",
            configuration="B",
            case_id="CAND-0001",
            chunk_index=1,
            run_id="run-expensive",
        )

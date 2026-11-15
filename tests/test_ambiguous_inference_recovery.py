"""Focused offline verification for ambiguous inference recovery and post-dispatch safety.

Tests verify:
1. Connection drops after DISPATCH_STARTED record OUTCOME_UNKNOWN.
2. Terminated process restarted with --resume rejects automatic re-dispatch of uncertain units.
3. Resume continues unrelated, safe inference units.
4. Uncertain unit requires explicit reconciliation or explicitly authorized retry.
5. Authorized retry receives a new attempt identity, reserves additional budget, and both attempts remain traceable.
6. Termination immediately after API success but before unit-store write recovers safely without under-counting spend.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from auditor.evaluation.budget_guard import (
    BenchmarkBudgetGuard,
    RequestState,
)
from auditor.evaluation.manifest import load_benchmark_manifest
from auditor.evaluation.runner import EvaluationRunner
from auditor.evaluation.unit_store import InferenceUnitStore


class FaultInjectingMockClient:
    """Mock API client capable of simulating dropped connections and failures."""

    def __init__(self, fail_first_n_calls: int = 0):
        self.fail_first_n_calls = fail_first_n_calls
        self.call_history: list[dict[str, str]] = []

    def generate(self, system_prompt: str, user_prompt: str, **kwargs) -> tuple[str, int, int]:
        self.call_history.append({"user_prompt_snippet": user_prompt[:100]})
        if len(self.call_history) <= self.fail_first_n_calls:
            raise ConnectionResetError("Simulated connection reset by peer after dispatch started.")

        payload = {
            "triage_decisions": [],
            "additional_findings": [],
        }
        return json.dumps(payload), 1200, 450


def test_ambiguous_inference_dropped_connection_and_resume_safety(tmp_path: Path):
    """Verify sequence: DISPATCH_STARTED -> Drop -> OUTCOME_UNKNOWN -> Terminate -> Resume."""
    ledger_path = tmp_path / ".benchmark_budget_ledger.json"
    units_dir = tmp_path / "units"
    manifest_path = Path("data/benchmark_manifest.json")
    manifest = load_benchmark_manifest(manifest_path)

    # 1. Run 1: CAND-0001 suffers a dropped connection after dispatch started
    client_run1 = FaultInjectingMockClient(fail_first_n_calls=1)
    guard_run1 = BenchmarkBudgetGuard(
        authorized_ceiling_usd=100.0,
        hard_stop_threshold_usd=95.0,
        baseline_historical_spend_usd=5.75,
        ledger_path=ledger_path,
    )
    store_run1 = InferenceUnitStore(store_dir=units_dir)

    runner_run1 = EvaluationRunner(
        manifest=manifest,
        mode="live",
        api_client=client_run1,
        unit_store=store_run1,
        budget_guard=guard_run1,
        run_id="run-1",
    )

    out1 = runner_run1.run_configuration(config="C", case_ids=["CAND-0001"])
    assert out1.statuses_by_case["CAND-0001"] in ("failed", "partial")

    # Verify post-termination state:
    # A. The original unit is NOT in unit-store as successfully completed
    unit_record = store_run1.get(
        unit_id="C_CAND-0001_single",
        model_id="ag/claude-sonnet-4-6",
        prompt_hash="dummy",
    )
    assert unit_record is None

    # B. Its possible cost remains accounted for in guard as uncertain expenditure
    assert guard_run1.has_uncertain_expenditure() is True
    assert guard_run1.total_uncertain_usd > 0.0
    initial_uncertain = guard_run1.total_uncertain_usd
    assert guard_run1.cumulative_effective_cost() == pytest.approx(5.75 + initial_uncertain)

    # Verify OUTCOME_UNKNOWN is logged in the ledger
    ledger_data = json.loads(ledger_path.read_text(encoding="utf-8"))
    unknown_records = [
        r for r in ledger_data["records"]
        if r["unit_id"] == "C_CAND-0001_single" and r["state"] == RequestState.OUTCOME_UNKNOWN.value
    ]
    assert len(unknown_records) == 1
    assert unknown_records[0]["uncertain_cost_usd"] == initial_uncertain

    # 2. Run 2: Process restarts with --resume without explicit retry authorization
    # It must NOT automatically dispatch CAND-0001 again, but MUST continue unrelated safe case CAND-0002
    client_run2 = FaultInjectingMockClient(fail_first_n_calls=0)
    guard_run2 = BenchmarkBudgetGuard(
        authorized_ceiling_usd=100.0,
        hard_stop_threshold_usd=95.0,
        baseline_historical_spend_usd=5.75,
        ledger_path=ledger_path,
    )
    store_run2 = InferenceUnitStore(store_dir=units_dir)

    runner_run2 = EvaluationRunner(
        manifest=manifest,
        mode="live",
        api_client=client_run2,
        unit_store=store_run2,
        budget_guard=guard_run2,
        run_id="run-2-resumed",
        allow_retry_uncertain=False,  # default
    )

    out2 = runner_run2.run_configuration(config="C", case_ids=["CAND-0001", "CAND-0002"])

    # CAND-0001 was blocked from blind re-dispatch and marked as unresolved ambiguous inference
    assert out2.statuses_by_case["CAND-0001"] == "failed"
    assert out2.provenance_by_case["CAND-0001"]["failure_reason"] == "unresolved_ambiguous_inference"
    # Client made exactly 1 call in Run 2 (for CAND-0002, 0 calls for CAND-0001)!
    assert len(client_run2.call_history) == 1

    # Safe unrelated case CAND-0002 executed successfully and was persisted
    assert out2.statuses_by_case["CAND-0002"] == "success"
    cand2_file = units_dir / "C_CAND-0002_single.json"
    assert cand2_file.exists()

    # 3. Explicit reconciliation path: gateway confirms request was never processed upstream
    # Operator reconciles with was_processed=False
    guard_run2.reconcile_uncertain_unit("C_CAND-0001_single", was_processed=False, resolution_note="Confirmed unbilled by gateway")
    assert guard_run2.total_uncertain_usd == 0.0

    # 4. Authorized retry path: Now unit can be dispatched as attempt 2 with explicit authorization
    client_run3 = FaultInjectingMockClient(fail_first_n_calls=0)
    guard_run3 = BenchmarkBudgetGuard(
        authorized_ceiling_usd=100.0,
        hard_stop_threshold_usd=95.0,
        baseline_historical_spend_usd=5.75,
        ledger_path=ledger_path,
    )
    runner_run3 = EvaluationRunner(
        manifest=manifest,
        mode="live",
        api_client=client_run3,
        unit_store=store_run2,
        budget_guard=guard_run3,
        run_id="run-3-retry",
        allow_retry_uncertain=True,
    )

    out3 = runner_run3.run_configuration(config="C", case_ids=["CAND-0001"])
    assert out3.statuses_by_case["CAND-0001"] == "success"

    # Both attempts are present and traceable in the ledger
    ledger_after_retry = json.loads(ledger_path.read_text(encoding="utf-8"))
    c1_records = [r for r in ledger_after_retry["records"] if r["unit_id"] == "C_CAND-0001_single"]

    states = [r["state"] for r in c1_records]
    assert RequestState.OUTCOME_UNKNOWN.value in states
    assert "RELEASED_AFTER_INVESTIGATION" in states
    assert RequestState.RESERVED.value in states
    assert RequestState.RECONCILED.value in states

    # Attempt indices are properly recorded
    retry_records = [r for r in c1_records if r.get("attempt_index") == 2]
    assert len(retry_records) >= 1


def test_termination_after_api_success_before_unit_store_atomic_write(tmp_path: Path):
    """Verify recovery when process terminates after API success but before unit-store atomic write."""
    ledger_path = tmp_path / ".benchmark_budget_ledger.json"
    units_dir = tmp_path / "units"
    manifest_path = Path("data/benchmark_manifest.json")
    manifest = load_benchmark_manifest(manifest_path)

    guard = BenchmarkBudgetGuard(
        authorized_ceiling_usd=100.0,
        hard_stop_threshold_usd=95.0,
        baseline_historical_spend_usd=5.75,
        ledger_path=ledger_path,
    )
    store = InferenceUnitStore(store_dir=units_dir)

    # Simulate: Call succeeds and is reconciled in ledger, but process crashes before store.save()
    ticket = guard.reserve(
        reserved_prompt_tokens=1000,
        max_completion_tokens=16000,
        unit_id="C_CAND-0001_single",
        configuration="C",
        case_id="CAND-0001",
        chunk_index=None,
        run_id="run-crash-before-save",
    )
    guard.mark_dispatch_started(ticket)
    # API call returned 1,000 prompt / 500 completion tokens
    guard.reconcile_success(ticket, actual_prompt_tokens=1000, actual_completion_tokens=500)

    # Process simulated termination: target file was NEVER saved to units_dir!
    target_path = units_dir / "C_CAND-0001_single.json"
    assert not target_path.exists()

    # Restart with --resume WITHOUT explicit lost-response retry authorization:
    client_resumed = FaultInjectingMockClient()
    guard_resumed = BenchmarkBudgetGuard(
        authorized_ceiling_usd=100.0,
        hard_stop_threshold_usd=95.0,
        baseline_historical_spend_usd=5.75,
        ledger_path=ledger_path,
    )
    runner_resumed = EvaluationRunner(
        manifest=manifest,
        mode="live",
        api_client=client_resumed,
        unit_store=store,
        budget_guard=guard_resumed,
        run_id="run-resumed",
        allow_retry_lost_response=False,  # default
    )

    out = runner_resumed.run_configuration(config="C", case_ids=["CAND-0001"])
    # 1. Automatic duplicate re-dispatch is blocked
    assert out.statuses_by_case["CAND-0001"] == "failed"
    assert out.provenance_by_case["CAND-0001"]["failure_reason"] == "response_lost_after_reconciliation"
    assert len(client_resumed.call_history) == 0  # No API call was made!

    # 2. Ledger records RESPONSE_LOST_AFTER_RECONCILIATION and preserves original cost
    ledger_data1 = json.loads(ledger_path.read_text(encoding="utf-8"))
    lost_records = [
        r for r in ledger_data1["records"]
        if r["unit_id"] == "C_CAND-0001_single" and r["state"] == RequestState.RESPONSE_LOST_AFTER_RECONCILIATION.value
    ]
    assert len(lost_records) == 1
    reconciled_c1_initial = [
        r for r in ledger_data1["records"]
        if r["unit_id"] == "C_CAND-0001_single" and r["state"] == RequestState.RECONCILED.value
    ]
    assert len(reconciled_c1_initial) == 1
    assert guard_resumed.cumulative_reconciled_cost() > 5.75

    # 3. Authorized retry with allow_retry_lost_response=True
    client_retry = FaultInjectingMockClient()
    guard_retry = BenchmarkBudgetGuard(
        authorized_ceiling_usd=100.0,
        hard_stop_threshold_usd=95.0,
        baseline_historical_spend_usd=5.75,
        ledger_path=ledger_path,
    )
    runner_retry = EvaluationRunner(
        manifest=manifest,
        mode="live",
        api_client=client_retry,
        unit_store=store,
        budget_guard=guard_retry,
        run_id="run-retry",
        allow_retry_lost_response=True,
    )

    out_retry = runner_retry.run_configuration(config="C", case_ids=["CAND-0001"])
    assert out_retry.statuses_by_case["CAND-0001"] == "success"
    assert len(client_retry.call_history) == 1

    # 4. Both attempts are accounted for and traceable in the ledger
    ledger_data2 = json.loads(ledger_path.read_text(encoding="utf-8"))
    reconciled_c1_final = [
        r for r in ledger_data2["records"]
        if r["unit_id"] == "C_CAND-0001_single" and r["state"] == RequestState.RECONCILED.value
    ]
    assert len(reconciled_c1_final) == 2  # Both calls accounted for
    retry_records = [
        r for r in ledger_data2["records"]
        if r["unit_id"] == "C_CAND-0001_single" and r.get("attempt_index") == 2
    ]
    assert len(retry_records) >= 1

    # Target unit file is now safely persisted on disk
    assert target_path.exists()

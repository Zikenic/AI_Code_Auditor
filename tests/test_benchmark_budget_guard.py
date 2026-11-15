"""Focused offline test suite for project-wide budget guard, request lifecycle, and concurrency."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from auditor.evaluation.budget_guard import (
    BenchmarkBudgetGuard,
    BudgetCeilingExceededError,
    BudgetLedgerCorruptionError,
    RequestState,
)


def test_different_output_directory_retains_project_expenditure(tmp_path: Path):
    """Verify that starting a second run in a different directory retains project expenditure."""
    ledger_file = tmp_path / ".benchmark_budget_ledger.json"

    # Run 1 in output_dir_1
    guard_run_1 = BenchmarkBudgetGuard(
        authorized_ceiling_usd=100.0,
        hard_stop_threshold_usd=95.0,
        baseline_historical_spend_usd=5.75,
        ledger_path=ledger_file,
    )
    t1 = guard_run_1.reserve(
        reserved_prompt_tokens=1000,
        max_completion_tokens=500,
        unit_id="unit-1",
        configuration="C",
        case_id="CAND-0001",
        chunk_index=None,
        run_id="run-1",
    )
    guard_run_1.mark_dispatch_started(t1)
    # Actual tokens: 1000 prompt ($0.003) + 200 completion ($0.003) = $0.006
    guard_run_1.reconcile_success(t1, actual_prompt_tokens=1000, actual_completion_tokens=200)

    assert round(guard_run_1.total_reconciled_usd, 4) == 0.006
    assert round(guard_run_1.cumulative_reconciled_cost(), 4) == round(5.75 + 0.006, 4)

    # Run 2 in output_dir_2 (pointing to authoritative project ledger)
    guard_run_2 = BenchmarkBudgetGuard(
        authorized_ceiling_usd=100.0,
        hard_stop_threshold_usd=95.0,
        baseline_historical_spend_usd=5.75,
        ledger_path=ledger_file,
    )

    # Must retain Run 1's expenditure!
    assert round(guard_run_2.total_reconciled_usd, 4) == 0.006
    assert round(guard_run_2.cumulative_reconciled_cost(), 4) == round(5.75 + 0.006, 4)

    t2 = guard_run_2.reserve(
        reserved_prompt_tokens=2000,
        max_completion_tokens=1000,
        unit_id="unit-2",
        configuration="C",
        case_id="CAND-0002",
        chunk_index=None,
        run_id="run-2",
    )
    guard_run_2.mark_dispatch_started(t2)
    # Actual tokens: 2000 prompt ($0.006) + 400 completion ($0.006) = $0.012
    guard_run_2.reconcile_success(t2, actual_prompt_tokens=2000, actual_completion_tokens=400)

    # Cumulative spend now includes baseline + run 1 + run 2
    expected_total = round(5.75 + 0.006 + 0.012, 4)
    assert round(guard_run_2.cumulative_reconciled_cost(), 4) == expected_total


def test_resuming_run_does_not_double_count_reconciled(tmp_path: Path):
    """Verify that logging reused units does not increment reconciled expenditure."""
    ledger_file = tmp_path / ".benchmark_budget_ledger.json"
    guard = BenchmarkBudgetGuard(
        authorized_ceiling_usd=100.0,
        hard_stop_threshold_usd=95.0,
        baseline_historical_spend_usd=5.75,
        ledger_path=ledger_file,
    )

    # Initial execution of unit-1
    t1 = guard.reserve(1000, 500, "unit-1", "B", "CAND-0001", 1, "session-1")
    guard.mark_dispatch_started(t1)
    cost1 = guard.reconcile_success(t1, 1000, 200)
    assert cost1 > 0.0
    initial_reconciled = guard.total_reconciled_usd

    # Resume session: unit-1 is reused from cache
    guard.record_reused("unit-1", "B", "CAND-0001", 1, "session-2")

    # Expenditure must not increase on reuse
    assert guard.total_reconciled_usd == initial_reconciled
    assert guard.cumulative_reconciled_cost() == round(5.75 + initial_reconciled, 6)


def test_failure_before_dispatch_releases_reservation(tmp_path: Path):
    """Verify that errors positively known to occur before dispatch release the reservation."""
    ledger_file = tmp_path / ".benchmark_budget_ledger.json"
    guard = BenchmarkBudgetGuard(
        authorized_ceiling_usd=100.0,
        hard_stop_threshold_usd=95.0,
        baseline_historical_spend_usd=5.75,
        ledger_path=ledger_file,
    )

    ticket = guard.reserve(10000, 2000, "unit-fail", "C", "CAND-0001", None, "run-fail")
    assert guard.active_reservations_usd > 0.0

    # Failure before wire call (e.g. prompt template syntax error, validation error)
    guard.release_failed_before_dispatch(ticket, reason="Template syntax error")

    assert guard.active_reservations_usd == 0.0
    assert guard.total_reconciled_usd == 0.0
    assert guard.total_uncertain_usd == 0.0
    assert ticket.state == RequestState.FAILED_BEFORE_DISPATCH


def test_timeout_after_dispatch_retains_uncertain_reservation(tmp_path: Path):
    """Verify that post-dispatch timeouts retain the reservation as uncertain expenditure."""
    ledger_file = tmp_path / ".benchmark_budget_ledger.json"
    guard = BenchmarkBudgetGuard(
        authorized_ceiling_usd=100.0,
        hard_stop_threshold_usd=95.0,
        baseline_historical_spend_usd=5.75,
        ledger_path=ledger_file,
    )

    ticket = guard.reserve(10000, 2000, "unit-timeout", "C", "CAND-0001", None, "run-timeout")
    reserved_val = ticket.reserved_amount_usd
    guard.mark_dispatch_started(ticket)

    # Ambiguous failure after wire call (e.g. ReadTimeout after 120s)
    guard.record_outcome_unknown(ticket, error_message="ReadTimeout after 120.0s")

    assert guard.active_reservations_usd == 0.0
    assert guard.total_reconciled_usd == 0.0
    assert guard.total_uncertain_usd == reserved_val
    assert guard.has_uncertain_expenditure() is True
    # The uncertain amount is retained in cumulative effective cost!
    assert guard.cumulative_effective_cost() == round(5.75 + reserved_val, 6)
    assert ticket.state == RequestState.OUTCOME_UNKNOWN


def test_ambiguous_request_cannot_silently_become_zero_cost(tmp_path: Path):
    """Verify that an ambiguous request cannot be treated as $0 when calculating available budget."""
    ledger_file = tmp_path / ".benchmark_budget_ledger.json"
    guard = BenchmarkBudgetGuard(
        authorized_ceiling_usd=100.0,
        hard_stop_threshold_usd=95.0,
        baseline_historical_spend_usd=94.60,
        ledger_path=ledger_file,
    )

    ticket = guard.reserve(1000, 500, "unit-ambig", "C", "CAND-0001", None, "run-ambig")
    guard.mark_dispatch_started(ticket)
    # Fails ambiguously after wire call
    guard.record_outcome_unknown(ticket, error_message="Connection reset by peer")

    # Budget effective spend is now $94.00 + reserved amount (~$0.0105)
    # An impending request of $1.50 would push total over $95.00 safety threshold
    with pytest.raises(BudgetCeilingExceededError, match="exceed safety threshold"):
        guard.reserve(20000, 32768, "unit-impending", "C", "CAND-0002", None, "run-ambig")


def test_successful_reconciliation_replaces_reservation_with_actual_cost_exactly_once(tmp_path: Path):
    """Verify that reconciliation settles the ticket and updates reconciled cost exactly once."""
    ledger_file = tmp_path / ".benchmark_budget_ledger.json"
    guard = BenchmarkBudgetGuard(
        authorized_ceiling_usd=100.0,
        hard_stop_threshold_usd=95.0,
        baseline_historical_spend_usd=5.75,
        ledger_path=ledger_file,
    )

    ticket = guard.reserve(5000, 4000, "unit-exact", "C", "CAND-0001", None, "run-exact")
    assert guard.active_reservations_usd == ticket.reserved_amount_usd

    guard.mark_dispatch_started(ticket)
    # Actual tokens: 2000 prompt ($0.006) + 1000 completion ($0.015) = $0.021
    actual_cost = guard.reconcile_success(ticket, actual_prompt_tokens=2000, actual_completion_tokens=1000)

    assert round(actual_cost, 4) == 0.021
    assert guard.active_reservations_usd == 0.0
    assert guard.total_reconciled_usd == actual_cost
    assert ticket.state == RequestState.RECONCILED


def test_duplicate_reconciliation_cannot_double_count(tmp_path: Path):
    """Verify that calling reconcile_success twice on the same ticket ignores the second call."""
    ledger_file = tmp_path / ".benchmark_budget_ledger.json"
    guard = BenchmarkBudgetGuard(
        authorized_ceiling_usd=100.0,
        hard_stop_threshold_usd=95.0,
        baseline_historical_spend_usd=5.75,
        ledger_path=ledger_file,
    )

    ticket = guard.reserve(5000, 2000, "unit-dup", "C", "CAND-0001", None, "run-dup")
    guard.mark_dispatch_started(ticket)

    cost_1 = guard.reconcile_success(ticket, 2000, 1000)
    assert cost_1 > 0.0
    reconciled_after_1 = guard.total_reconciled_usd

    # Second call on same ticket
    cost_2 = guard.reconcile_success(ticket, 2000, 1000)
    assert cost_2 == 0.0
    assert guard.total_reconciled_usd == reconciled_after_1


def test_concurrent_reservations_cannot_exceed_safety_threshold(tmp_path: Path):
    """Verify that multiple concurrent reservation attempts cannot breach the safety limit."""
    import concurrent.futures

    ledger_file = tmp_path / ".benchmark_budget_ledger.json"
    # Initialize ledger near threshold: $94.60. Limit is $95.00 (margin: $0.40)
    BenchmarkBudgetGuard(
        authorized_ceiling_usd=100.0,
        hard_stop_threshold_usd=95.0,
        baseline_historical_spend_usd=94.60,
        ledger_path=ledger_file,
    )

    # Each reservation attempts 10,000 prompt ($0.03) + 16,000 completion ($0.24) = $0.27
    # One can succeed ($94.60 + $0.27 = $94.87 <= $95.00).
    # Two would be $95.14 > $95.00!
    def attempt_reservation(idx: int) -> bool:
        g = BenchmarkBudgetGuard(
            authorized_ceiling_usd=100.0,
            hard_stop_threshold_usd=95.0,
            baseline_historical_spend_usd=94.60,
            ledger_path=ledger_file,
        )
        try:
            g.reserve(10000, 16000, f"unit-conc-{idx}", "C", f"CAND-000{idx}", None, "conc-run")
            return True
        except BudgetCeilingExceededError:
            return False

    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as executor:
        futures = [executor.submit(attempt_reservation, i) for i in range(4)]
        results = [f.result() for f in futures]

    # Exactly one must succeed, the rest must be blocked
    success_count = sum(1 for r in results if r)
    assert success_count == 1
    assert results.count(False) == 3


def test_corrupted_existing_ledger_rejected_safely(tmp_path: Path):
    """Verify that corrupted or schema-invalid ledger files raise BudgetLedgerCorruptionError."""
    ledger_file = tmp_path / ".benchmark_budget_ledger.json"

    # Case 1: Corrupted unparseable JSON
    ledger_file.write_text("{malformed: json...", encoding="utf-8")
    with pytest.raises(BudgetLedgerCorruptionError, match="malformed JSON"):
        BenchmarkBudgetGuard(ledger_path=ledger_file)

    # Case 2: Schema missing required keys
    ledger_file.write_text(json.dumps({"unexpected_key": 123}), encoding="utf-8")
    with pytest.raises(BudgetLedgerCorruptionError, match="missing required schema keys"):
        BenchmarkBudgetGuard(ledger_path=ledger_file)


def test_95_stop_calculated_against_cumulative_project_balance(tmp_path: Path):
    """Verify that the $95 safety stop halts before reaching the authorized $100 ceiling."""
    ledger_file = tmp_path / ".benchmark_budget_ledger.json"
    guard = BenchmarkBudgetGuard(
        authorized_ceiling_usd=100.0,
        hard_stop_threshold_usd=95.0,
        baseline_historical_spend_usd=5.75,
        ledger_path=ledger_file,
    )

    # Try an excessively large reservation that pushes cumulative spend over $95.00
    # $5.75 baseline + (20,000,000 tokens * $15/M = $300) > $95.00
    with pytest.raises(BudgetCeilingExceededError, match="would exceed safety threshold"):
        guard.reserve(
            reserved_prompt_tokens=1_000_000,
            max_completion_tokens=20_000_000,
            unit_id="unit-huge",
            configuration="C",
            case_id="CAND-0001",
            chunk_index=None,
            run_id="run-huge",
        )

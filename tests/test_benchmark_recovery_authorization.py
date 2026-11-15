"""Tests for Benchmark Recovery Authorization and Safe Resume Harness.

Validates:
1. Both authorization flags disabled by default in CLI and runner.
2. Lost-response retry authorization (`--allow-retry-lost-response`).
3. Uncertain-outcome retry authorization (`--allow-retry-uncertain`).
4. Strict independent authorization behavior (one flag does not satisfy the other).
5. Resume with completed units (reuse via prompt-hash validation at $0 cost).
6. Preservation of previous attempts, attempt_index increment, and immutable accounting ledger.
7. Safe, non-destructive recovery preflight inspection tool.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from auditor.evaluation.budget_guard import (
    BenchmarkBudgetGuard,
    RequestState,
    ResponseLostAfterReconciliationError,
    UnresolvedAmbiguousInferenceError,
)
from auditor.evaluation.manifest import BenchmarkManifest, ManifestCase
from auditor.evaluation.runner import EvaluationRunner
from auditor.evaluation.unit_store import (
    InferenceUnitRecord,
    InferenceUnitStore,
)
from auditor.llm.engine import ILlmApiClient
from tools.evaluate_configs import parse_args
from tools.preflight_recovery import inspect_recovery_state


class MockTestLlmClient(ILlmApiClient):
    """Deterministic mock client that tracks calls and returns canned responses."""

    def __init__(self, responses: list[str] | None = None):
        self.responses = responses or ["Mock LLM finding text"]
        self.call_history: list[dict[str, Any]] = []

    def generate(
        self,
        system_prompt: str,
        user_prompt: str,
        max_tokens: int = 4096,
        model_id: str | None = None,
        thinking_type: str | None = None,
        thinking_effort: str | None = None,
    ) -> tuple[str, int, int]:
        self.call_history.append({
            "system_prompt": system_prompt,
            "user_prompt": user_prompt,
            "max_tokens": max_tokens,
            "model_id": model_id,
        })
        resp = self.responses[min(len(self.call_history) - 1, len(self.responses) - 1)]
        return resp, 500, 200

    def get_supported_models(self) -> list[str]:
        return ["mock-model-v1"]


@pytest.fixture
def test_manifest(tmp_path: Path) -> BenchmarkManifest:
    code_file = tmp_path / "vulnerable.py"
    code_file.write_text("def test_func():\n    eval('1+1')\n", encoding="utf-8")
    return BenchmarkManifest(
        description="Test benchmark manifest",
        cases=[
            ManifestCase(
                case_id="CAND-0001",
                commit_hash="abcdef1234567890",
                target_file=str(code_file.name),
                repository="test/repo",
                is_buggy=True,
            ),
            ManifestCase(
                case_id="CAND-0002",
                commit_hash="bcdef1234567890a",
                target_file=str(code_file.name),
                repository="test/repo",
                is_buggy=False,
            ),
        ]
    )


class TestBenchmarkRecoveryAuthorization:
    """Rigorous validation of recovery authorization flags, independent behavior, and resume safety."""

    def test_cli_flags_default_to_disabled(self) -> None:
        """Verify that CLI flags default to False when omitted."""
        import sys
        test_args = ["evaluate_configs.py", "--configs", "B", "--cases", "CAND-0001", "--mode", "offline"]
        sys_argv_backup = sys.argv
        try:
            sys.argv = test_args
            args = parse_args()
            assert args.allow_retry_lost_response is False
            assert args.allow_retry_uncertain is False
            assert args.preflight_recovery is False
        finally:
            sys.argv = sys_argv_backup

    def test_runner_authorization_defaults_to_disabled(self, test_manifest: BenchmarkManifest) -> None:
        """Verify that EvaluationRunner defaults authorization flags to False."""
        runner = EvaluationRunner(manifest=test_manifest, mode="offline")
        assert runner.allow_retry_lost_response is False
        assert runner.allow_retry_uncertain is False

    def test_both_authorization_flags_disabled_blocks_lost_response(self, tmp_path: Path) -> None:
        """Verify that with authorization disabled, a unit whose response was lost after reconciliation is blocked."""
        ledger_path = tmp_path / "ledger.json"
        guard = BenchmarkBudgetGuard(ledger_path=ledger_path)
        store = InferenceUnitStore(store_dir=tmp_path / "units")

        unit_id = "B_CAND-0001_chunk_1"

        # Simulate prior run that reserved, started dispatch, and reconciled
        tkt = guard.reserve(
            reserved_prompt_tokens=1000,
            max_completion_tokens=1000,
            unit_id=unit_id,
            configuration="B",
            case_id="CAND-0001",
            chunk_index=1,
            run_id="run-prior",
        )
        guard.mark_dispatch_started(tkt)
        guard.reconcile_success(tkt, actual_prompt_tokens=1000, actual_completion_tokens=500)

        # Artifact was lost (missing from unit store)
        assert not store.has_completed_unit(unit_id)

        # Attempt to reserve with flags disabled MUST raise ResponseLostAfterReconciliationError
        with pytest.raises(ResponseLostAfterReconciliationError) as exc_info:
            guard.reserve(
                reserved_prompt_tokens=1000,
                max_completion_tokens=1000,
                unit_id=unit_id,
                configuration="B",
                case_id="CAND-0001",
                chunk_index=1,
                run_id="run-resumed",
                unit_store=store,
                allow_retry_lost_response=False,
                allow_retry_uncertain=False,
            )
        assert "was reconciled in a prior execution, but its completed record is missing" in str(exc_info.value)

    def test_both_authorization_flags_disabled_blocks_uncertain_outcome(self, tmp_path: Path) -> None:
        """Verify that with authorization disabled, a unit with ambiguous OUTCOME_UNKNOWN is blocked."""
        ledger_path = tmp_path / "ledger.json"
        guard = BenchmarkBudgetGuard(ledger_path=ledger_path)
        store = InferenceUnitStore(store_dir=tmp_path / "units")

        unit_id = "B_CAND-0006_chunk_1"

        # Simulate prior run that encountered a timeout post-dispatch
        tkt = guard.reserve(
            reserved_prompt_tokens=1000,
            max_completion_tokens=1000,
            unit_id=unit_id,
            configuration="B",
            case_id="CAND-0006",
            chunk_index=1,
            run_id="run-prior",
        )
        guard.mark_dispatch_started(tkt)
        guard.record_outcome_unknown(tkt, error_message="Upstream API Gateway timeout after 120s")

        # Attempt to reserve with flags disabled MUST raise UnresolvedAmbiguousInferenceError
        with pytest.raises(UnresolvedAmbiguousInferenceError) as exc_info:
            guard.reserve(
                reserved_prompt_tokens=1000,
                max_completion_tokens=1000,
                unit_id=unit_id,
                configuration="B",
                case_id="CAND-0006",
                chunk_index=1,
                run_id="run-resumed",
                unit_store=store,
                allow_retry_lost_response=False,
                allow_retry_uncertain=False,
            )
        assert "has an unresolved ambiguous outcome (OUTCOME_UNKNOWN)" in str(exc_info.value)

    def test_lost_response_retry_authorization_succeeds_and_increments_attempt(self, tmp_path: Path) -> None:
        """Verify that allow_retry_lost_response=True authorizes retry and records attempt_index=2."""
        ledger_path = tmp_path / "ledger.json"
        guard = BenchmarkBudgetGuard(ledger_path=ledger_path)
        store = InferenceUnitStore(store_dir=tmp_path / "units")

        unit_id = "B_CAND-0001_chunk_1"

        # Attempt 1: Reconciled then lost
        tkt1 = guard.reserve(
            reserved_prompt_tokens=1000,
            max_completion_tokens=1000,
            unit_id=unit_id,
            configuration="B",
            case_id="CAND-0001",
            chunk_index=1,
            run_id="run-1",
        )
        assert tkt1.attempt_index == 1
        guard.mark_dispatch_started(tkt1)
        cost1 = guard.reconcile_success(tkt1, actual_prompt_tokens=1000, actual_completion_tokens=500)

        # Attempt 2: Explicitly authorized retry
        tkt2 = guard.reserve(
            reserved_prompt_tokens=1000,
            max_completion_tokens=1000,
            unit_id=unit_id,
            configuration="B",
            case_id="CAND-0001",
            chunk_index=1,
            run_id="run-2-recovery",
            unit_store=store,
            allow_retry_lost_response=True,
            allow_retry_uncertain=False,
        )
        assert tkt2.attempt_index == 2
        guard.mark_dispatch_started(tkt2)
        cost2 = guard.reconcile_success(tkt2, actual_prompt_tokens=1000, actual_completion_tokens=600)

        # Verify ledger accounting integrity: Both attempts preserved
        with open(ledger_path, encoding="utf-8") as f:
            ledger_data = json.load(f)

        reconciled_records = [
            r for r in ledger_data["records"]
            if r["unit_id"] == unit_id and r["state"] == RequestState.RECONCILED.value
        ]
        assert len(reconciled_records) == 2
        assert reconciled_records[0]["attempt_index"] == 1
        assert reconciled_records[0]["cost_usd"] == cost1
        assert reconciled_records[1]["attempt_index"] == 2
        assert reconciled_records[1]["cost_usd"] == cost2

    def test_uncertain_outcome_retry_authorization_succeeds(self, tmp_path: Path) -> None:
        """Verify that allow_retry_uncertain=True authorizes retry for OUTCOME_UNKNOWN units."""
        ledger_path = tmp_path / "ledger.json"
        guard = BenchmarkBudgetGuard(ledger_path=ledger_path)
        store = InferenceUnitStore(store_dir=tmp_path / "units")

        unit_id = "B_CAND-0006_chunk_1"

        # Attempt 1: Outcome Unknown
        tkt1 = guard.reserve(
            reserved_prompt_tokens=1200,
            max_completion_tokens=1000,
            unit_id=unit_id,
            configuration="B",
            case_id="CAND-0006",
            chunk_index=1,
            run_id="run-1",
        )
        assert tkt1.attempt_index == 1
        guard.mark_dispatch_started(tkt1)
        guard.record_outcome_unknown(tkt1, error_message="Timeout")

        # Attempt 2: Explicitly authorized retry
        tkt2 = guard.reserve(
            reserved_prompt_tokens=1200,
            max_completion_tokens=1000,
            unit_id=unit_id,
            configuration="B",
            case_id="CAND-0006",
            chunk_index=1,
            run_id="run-2-recovery",
            unit_store=store,
            allow_retry_lost_response=False,
            allow_retry_uncertain=True,
        )
        assert tkt2.attempt_index == 2
        guard.mark_dispatch_started(tkt2)
        guard.reconcile_success(tkt2, actual_prompt_tokens=1200, actual_completion_tokens=400)

        # Verify ledger accounting: Original OUTCOME_UNKNOWN preserved, new RECONCILED added
        with open(ledger_path, encoding="utf-8") as f:
            ledger_data = json.load(f)

        records = [r for r in ledger_data["records"] if r["unit_id"] == unit_id]
        states = [r["state"] for r in records]
        assert RequestState.OUTCOME_UNKNOWN.value in states
        assert RequestState.RECONCILED.value in states

    def test_strict_independent_authorization_behavior(self, tmp_path: Path) -> None:
        """Verify that allow_retry_uncertain does NOT authorize lost-response retries, and vice-versa."""
        ledger_path = tmp_path / "ledger.json"
        guard = BenchmarkBudgetGuard(ledger_path=ledger_path)
        store = InferenceUnitStore(store_dir=tmp_path / "units")

        lost_unit = "B_LOST_001"
        uncertain_unit = "B_UNCERTAIN_001"
        orphaned_unit = "B_ORPHANED_001"

        # 1. Setup lost unit
        tkt_lost = guard.reserve(1000, 1000, lost_unit, "B", "CAND-0001", 1, "run-1")
        guard.mark_dispatch_started(tkt_lost)
        guard.reconcile_success(tkt_lost, 1000, 500)

        # 2. Setup uncertain unit
        tkt_unc = guard.reserve(1000, 1000, uncertain_unit, "B", "CAND-0002", 1, "run-1")
        guard.mark_dispatch_started(tkt_unc)
        guard.record_outcome_unknown(tkt_unc, "Network error")

        # 3. Setup orphaned dispatch unit
        tkt_orph = guard.reserve(1000, 1000, orphaned_unit, "B", "CAND-0003", 1, "run-1")
        guard.mark_dispatch_started(tkt_orph)

        # Assertion A: Passing ONLY allow_retry_uncertain=True MUST NOT authorize lost unit retry
        with pytest.raises(ResponseLostAfterReconciliationError):
            guard.reserve(
                reserved_prompt_tokens=1000,
                max_completion_tokens=1000,
                unit_id=lost_unit,
                configuration="B",
                case_id="CAND-0001",
                chunk_index=1,
                run_id="run-test",
                unit_store=store,
                allow_retry_lost_response=False,  # False!
                allow_retry_uncertain=True,       # True!
            )

        # Assertion B: Passing ONLY allow_retry_lost_response=True MUST NOT authorize uncertain unit retry
        with pytest.raises(UnresolvedAmbiguousInferenceError):
            guard.reserve(
                reserved_prompt_tokens=1000,
                max_completion_tokens=1000,
                unit_id=uncertain_unit,
                configuration="B",
                case_id="CAND-0002",
                chunk_index=1,
                run_id="run-test",
                unit_store=store,
                allow_retry_lost_response=True,   # True!
                allow_retry_uncertain=False,      # False!
            )

        # Assertion C: Passing ONLY allow_retry_lost_response=True MUST NOT authorize orphaned dispatch unit retry
        with pytest.raises(UnresolvedAmbiguousInferenceError) as exc_orph:
            guard.reserve(
                reserved_prompt_tokens=1000,
                max_completion_tokens=1000,
                unit_id=orphaned_unit,
                configuration="B",
                case_id="CAND-0003",
                chunk_index=1,
                run_id="run-test",
                unit_store=store,
                allow_retry_lost_response=True,   # True!
                allow_retry_uncertain=False,      # False!
            )
        assert "orphaned DISPATCH_STARTED" in str(exc_orph.value)

    def test_orphaned_dispatch_started_blocks_by_default(self, tmp_path: Path) -> None:
        """Verify that DISPATCH_STARTED without a terminal record blocks by default."""
        ledger_path = tmp_path / "ledger.json"
        guard = BenchmarkBudgetGuard(ledger_path=ledger_path)
        store = InferenceUnitStore(store_dir=tmp_path / "units")

        unit_id = "B_CAND-0008_chunk_1"

        tkt = guard.reserve(1000, 1000, unit_id, "B", "CAND-0008", 1, "run-1")
        guard.mark_dispatch_started(tkt)

        assert guard.has_orphaned_dispatch_started(unit_id) is True

        with pytest.raises(UnresolvedAmbiguousInferenceError) as exc_info:
            guard.reserve(
                reserved_prompt_tokens=1000,
                max_completion_tokens=1000,
                unit_id=unit_id,
                configuration="B",
                case_id="CAND-0008",
                chunk_index=1,
                run_id="run-2",
                unit_store=store,
                allow_retry_uncertain=False,
                allow_retry_lost_response=False,
            )
        assert "orphaned DISPATCH_STARTED" in str(exc_info.value)
        assert "allow_retry_uncertain=True" in str(exc_info.value)

    def test_orphaned_dispatch_started_permitted_with_allow_retry_uncertain(self, tmp_path: Path) -> None:
        """Verify that allow_retry_uncertain=True permits retrying an orphaned dispatch, increments attempt_index to 2, and preserves prior records."""
        ledger_path = tmp_path / "ledger.json"
        guard = BenchmarkBudgetGuard(ledger_path=ledger_path)
        store = InferenceUnitStore(store_dir=tmp_path / "units")

        unit_id = "B_CAND-0008_chunk_1"

        # Attempt 1: Started dispatch but aborted before terminal outcome
        tkt1 = guard.reserve(1000, 1000, unit_id, "B", "CAND-0008", 1, "run-1")
        assert tkt1.attempt_index == 1
        guard.mark_dispatch_started(tkt1)

        # Attempt 2: Explicitly authorized retry
        tkt2 = guard.reserve(
            reserved_prompt_tokens=1000,
            max_completion_tokens=1000,
            unit_id=unit_id,
            configuration="B",
            case_id="CAND-0008",
            chunk_index=1,
            run_id="run-2-recovery",
            unit_store=store,
            allow_retry_uncertain=True,
            allow_retry_lost_response=False,
        )
        assert tkt2.attempt_index == 2
        guard.mark_dispatch_started(tkt2)
        guard.reconcile_success(tkt2, actual_prompt_tokens=1000, actual_completion_tokens=500)

        # Verify historical records in ledger: All records preserved
        with open(ledger_path, encoding="utf-8") as f:
            ledger_data = json.load(f)

        unit_records = [r for r in ledger_data["records"] if r["unit_id"] == unit_id]
        assert len(unit_records) == 5
        # Attempt 1: RESERVED -> DISPATCH_STARTED
        assert unit_records[0]["state"] == RequestState.RESERVED.value
        assert unit_records[0]["attempt_index"] == 1
        assert unit_records[1]["state"] == RequestState.DISPATCH_STARTED.value
        assert unit_records[1]["attempt_index"] == 1
        # Attempt 2: RESERVED -> DISPATCH_STARTED -> RECONCILED
        assert unit_records[2]["state"] == RequestState.RESERVED.value
        assert unit_records[2]["attempt_index"] == 2
        assert unit_records[3]["state"] == RequestState.DISPATCH_STARTED.value
        assert unit_records[3]["attempt_index"] == 2
        assert unit_records[4]["state"] == RequestState.RECONCILED.value
        assert unit_records[4]["attempt_index"] == 2

    def test_subsequent_reconciled_prevents_dispatch_from_being_unresolved(self, tmp_path: Path) -> None:
        """Verify that a subsequent RECONCILED record prevents a prior orphaned dispatch from being treated as unresolved."""
        ledger_path = tmp_path / "ledger.json"
        guard = BenchmarkBudgetGuard(ledger_path=ledger_path)
        unit_id = "B_CAND-0008_chunk_1"

        # Attempt 1: Orphaned dispatch
        tkt1 = guard.reserve(1000, 1000, unit_id, "B", "CAND-0008", 1, "run-1")
        guard.mark_dispatch_started(tkt1)
        assert guard.has_orphaned_dispatch_started(unit_id) is True

        # Attempt 2: Reconciled
        tkt2 = guard.reserve(1000, 1000, unit_id, "B", "CAND-0008", 1, "run-2", allow_retry_uncertain=True)
        guard.mark_dispatch_started(tkt2)
        guard.reconcile_success(tkt2, 1000, 500)

        # After attempt 2 reconciled, unit is no longer considered to have an orphaned dispatch
        assert guard.has_orphaned_dispatch_started(unit_id) is False

    def test_resume_reuses_completed_units_without_redispatch(
        self, tmp_path: Path, test_manifest: BenchmarkManifest
    ) -> None:
        """Verify that existing completed units are reused via prompt-hash validation at $0 additional cost."""
        ledger_path = tmp_path / "ledger.json"
        units_dir = tmp_path / "units"
        store = InferenceUnitStore(store_dir=units_dir, manifest_sha256="test-sha256")
        guard = BenchmarkBudgetGuard(ledger_path=ledger_path)

        unit_id = "B_CAND-0001_chunk_1"

        # Materialize an existing completed unit in the store
        prompt_hash = "mock_prompt_hash"
        rec = InferenceUnitRecord(
            unit_id=unit_id,
            configuration="B",
            case_id="CAND-0001",
            chunk_index=1,
            model_id="mock-model-v1",
            prompt_hash=prompt_hash,
            raw_response="Existing cached analysis",
            cost_usd=0.15,
            prompt_tokens=1000,
            completion_tokens=500,
            duration_seconds=1.2,
            is_complete=True,
            status="success",
            manifest_sha256="test-sha256",
            run_id="run-1",
            completed_at="2026-11-14T12:00:00Z",
        )
        store.save(rec)

        # Ensure unit is retrievable
        cached = store.get(unit_id=unit_id, model_id="mock-model-v1", prompt_hash=prompt_hash, manifest_sha256="test-sha256")
        assert cached is not None

        # Record reuse in budget guard
        guard.record_reused(
            unit_id=unit_id,
            configuration="B",
            case_id="CAND-0001",
            chunk_index=1,
            run_id="run-resumed",
        )

        # Spend for resumed run must be $0.00
        assert guard.current_run_actual_spend_usd == 0.0

    def test_preflight_recovery_inspection(self, tmp_path: Path) -> None:
        """Verify that inspect_recovery_state produces an accurate, read-only diagnostic report."""
        out_dir = tmp_path / "eval_run"
        units_dir = out_dir / "units"
        units_dir.mkdir(parents=True)
        ledger_path = tmp_path / "ledger.json"

        # 1. Write completed Config A checkpoint (100 cases)
        ckpt_a = {
            "configuration": "A",
            "statuses_by_case": {f"CASE-{i:04d}": "success" for i in range(100)},
        }
        (out_dir / "checkpoint_config_a.json").write_text(json.dumps(ckpt_a), encoding="utf-8")

        # 2. Write 1 completed unit to units_dir
        unit_b2 = {
            "unit_id": "B_CAND-0002_chunk_1",
            "configuration": "B",
            "case_id": "CAND-0002",
            "chunk_index": 1,
            "cost_usd": 0.1578,
            "prompt_tokens": 14000,
            "completion_tokens": 7000,
            "is_complete": True,
            "status": "success",
        }
        (units_dir / "B_CAND-0002_chunk_1.json").write_text(json.dumps(unit_b2), encoding="utf-8")

        # 3. Setup ledger with 1 lost response, 1 completed, 1 uncertain, 1 in-flight
        guard = BenchmarkBudgetGuard(ledger_path=ledger_path)

        # B_CAND-0001: Lost response
        tkt1 = guard.reserve(1000, 1000, "B_CAND-0001_chunk_1", "B", "CAND-0001", 1, "run-1")
        guard.mark_dispatch_started(tkt1)
        guard.reconcile_success(tkt1, 1000, 500)

        # B_CAND-0002: Completed
        tkt2 = guard.reserve(1000, 1000, "B_CAND-0002_chunk_1", "B", "CAND-0002", 1, "run-1")
        guard.mark_dispatch_started(tkt2)
        guard.reconcile_success(tkt2, 14000, 7000)

        # B_CAND-0006: Uncertain
        tkt6 = guard.reserve(1000, 1000, "B_CAND-0006_chunk_1", "B", "CAND-0006", 1, "run-1")
        guard.mark_dispatch_started(tkt6)
        guard.record_outcome_unknown(tkt6, "Timeout")

        # B_CAND-0008: In-flight
        tkt8 = guard.reserve(1000, 1000, "B_CAND-0008_chunk_1", "B", "CAND-0008", 1, "run-1")
        guard.mark_dispatch_started(tkt8)

        # Run preflight inspection
        report = inspect_recovery_state(
            output_dir=out_dir,
            ledger_path=ledger_path,
        )

        assert report.config_a_checkpoint_complete is True
        assert len(report.reusable_completed_units) == 1
        assert report.reusable_completed_units[0].unit_id == "B_CAND-0002_chunk_1"

        assert len(report.reconciled_missing_artifacts) == 1
        assert report.reconciled_missing_artifacts[0].unit_id == "B_CAND-0001_chunk_1"

        assert len(report.outcome_unknown_units) == 1
        assert report.outcome_unknown_units[0].unit_id == "B_CAND-0006_chunk_1"

        assert len(report.dispatch_started_units) == 1
        assert report.dispatch_started_units[0].unit_id == "B_CAND-0008_chunk_1"
        assert len(report.orphaned_dispatch_started_units) == 1
        assert report.orphaned_dispatch_started_units[0].unit_id == "B_CAND-0008_chunk_1"
        assert report.orphaned_dispatch_started_units[0].state == "ORPHANED_DISPATCH_STARTED"

        assert "B_CAND-0001_chunk_1" in report.units_requiring_lost_response_auth
        assert "B_CAND-0006_chunk_1" in report.units_requiring_uncertain_auth
        assert "B_CAND-0008_chunk_1" in report.units_requiring_uncertain_auth
        assert report.is_safe_to_resume is True
        assert "--resume" in report.recommended_cli_flags
        assert "--allow-retry-lost-response" in report.recommended_cli_flags
        assert "--allow-retry-uncertain" in report.recommended_cli_flags

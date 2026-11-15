"""AI Code Auditor — Benchmark Recovery Preflight Tool.

Inspects an existing benchmark output directory and global budget ledger to evaluate
resume safety, identify reusable completed units, missing artifacts, ambiguous
outcomes, interrupted dispatches, and authorization requirements across Configurations A, B, C, and D.

STRICT INVARIANT:
Read-only inspection. Zero inference requests dispatched. Zero data mutated.
"""

from __future__ import annotations

import argparse
import json
import logging
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from auditor.evaluation.budget_guard import (
    DEFAULT_PROJECT_LEDGER_PATH,
    RequestState,
)
from auditor.evaluation.manifest import load_benchmark_manifest

logger = logging.getLogger("auditor.evaluation.preflight")


@dataclass
class UnitSummary:
    unit_id: str
    configuration: str
    case_id: str
    chunk_index: int | None
    state: str
    cost_usd: float = 0.0
    reserved_usd: float = 0.0
    uncertain_usd: float = 0.0
    prompt_tokens: int = 0
    completion_tokens: int = 0
    note: str = ""


@dataclass
class RecoveryPreflightReport:
    output_dir: str
    ledger_path: str
    total_manifest_cases: int
    config_a_checkpoint_complete: bool
    config_a_checkpoint_cases: int
    reusable_completed_units: list[UnitSummary] = field(default_factory=list)
    reconciled_missing_artifacts: list[UnitSummary] = field(default_factory=list)
    outcome_unknown_units: list[UnitSummary] = field(default_factory=list)
    orphaned_dispatch_started_units: list[UnitSummary] = field(default_factory=list)
    active_or_unresolved_reservations: list[UnitSummary] = field(default_factory=list)
    dispatch_started_units: list[UnitSummary] = field(default_factory=list)  # backward-compatibility alias
    units_requiring_lost_response_auth: list[str] = field(default_factory=list)
    units_requiring_uncertain_auth: list[str] = field(default_factory=list)
    conflicts_by_config: dict[str, list[str]] = field(default_factory=dict)
    budget_summary: dict[str, Any] = field(default_factory=dict)
    is_safe_to_resume: bool = False
    recommended_cli_flags: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def inspect_recovery_state(
    output_dir: Path,
    ledger_path: Path | None = None,
    manifest_path: Path | None = None,
) -> RecoveryPreflightReport:
    """Inspect benchmark output directory and budget ledger without side effects."""
    resolved_ledger = Path(ledger_path) if ledger_path else DEFAULT_PROJECT_LEDGER_PATH
    manifest = load_benchmark_manifest(manifest_path)
    total_cases = len(manifest.cases)

    # 1. Inspect Checkpoint for Config A
    ckpt_a_path = output_dir / "checkpoint_config_a.json"
    ckpt_a_complete = False
    ckpt_a_cases = 0
    if ckpt_a_path.exists():
        try:
            with open(ckpt_a_path, encoding="utf-8") as f:
                data = json.load(f)
            statuses = data.get("statuses_by_case", {})
            ckpt_a_cases = len(statuses)
            if ckpt_a_cases == total_cases and all(st in ("success", "completed") for st in statuses.values()):
                ckpt_a_complete = True
        except Exception as e:
            logger.warning("Could not read checkpoint_config_a.json: %s", e)

    # 2. Inspect InferenceUnitStore in output directory
    unit_store_dir = output_dir / "units"
    persisted_units: dict[str, Any] = {}
    if unit_store_dir.exists():
        for p in unit_store_dir.glob("*.json"):
            try:
                with open(p, encoding="utf-8") as f:
                    u_data = json.load(f)
                persisted_units[p.stem] = u_data
            except Exception as e:
                logger.warning("Corrupt unit file %s: %s", p, e)

    # 3. Inspect Budget Ledger
    ledger_records: list[dict[str, Any]] = []
    budget_stats: dict[str, Any] = {
        "baseline_historical_spend_usd": 5.75,
        "total_reconciled_usd": 0.0,
        "total_uncertain_usd": 0.0,
        "active_reservations_usd": 0.0,
        "cumulative_effective_usd": 5.75,
        "authorized_ceiling_usd": 100.0,
        "hard_stop_threshold_usd": 95.0,
    }
    if resolved_ledger.exists():
        try:
            with open(resolved_ledger, encoding="utf-8") as f:
                ledger_data = json.load(f)
            ledger_records = ledger_data.get("records", [])
            for k in budget_stats:
                if k in ledger_data:
                    budget_stats[k] = ledger_data[k]
        except Exception as e:
            logger.error("Failed to read budget ledger %s: %s", resolved_ledger, e)

    # Group ledger records by unit_id
    records_by_unit: dict[str, list[dict[str, Any]]] = {}
    for r in ledger_records:
        uid = r.get("unit_id")
        if uid:
            records_by_unit.setdefault(uid, []).append(r)

    reusable_completed: list[UnitSummary] = []
    reconciled_missing: list[UnitSummary] = []
    outcome_unknown: list[UnitSummary] = []
    orphaned_dispatch_started: list[UnitSummary] = []
    active_unresolved_reservations: list[UnitSummary] = []
    req_lost_response_auth: list[str] = []
    req_uncertain_auth: list[str] = []

    # Analyze units found in unit_store
    for uid, udata in sorted(persisted_units.items()):
        is_complete = bool(udata.get("is_complete") and udata.get("status") == "success")
        if is_complete:
            reusable_completed.append(
                UnitSummary(
                    unit_id=uid,
                    configuration=udata.get("configuration", ""),
                    case_id=udata.get("case_id", ""),
                    chunk_index=udata.get("chunk_index"),
                    state="COMPLETED_AND_REUSABLE",
                    cost_usd=float(udata.get("cost_usd", 0.0)),
                    prompt_tokens=int(udata.get("prompt_tokens", 0)),
                    completion_tokens=int(udata.get("completion_tokens", 0)),
                    note="Verified completed unit. Reusable on resume ($0 incremental cost).",
                )
            )

    terminal_states = {
        RequestState.RECONCILED.value,
        RequestState.FAILED_BEFORE_DISPATCH.value,
        RequestState.OUTCOME_UNKNOWN.value,
        "RELEASED_AFTER_INVESTIGATION",
    }

    # Analyze ledger records for divergences and states
    for uid, recs in sorted(records_by_unit.items()):
        latest_rec = recs[-1]

        has_reconciled = any(r.get("state") == RequestState.RECONCILED.value for r in recs)
        has_uncertain = any(r.get("state") == RequestState.OUTCOME_UNKNOWN.value for r in recs)
        is_in_store = uid in persisted_units and bool(
            persisted_units[uid].get("is_complete") and persisted_units[uid].get("status") == "success"
        )

        # Check for reconciled units missing artifacts
        if has_reconciled and not is_in_store:
            rec_cost = next(
                (float(r.get("cost_usd", 0.0)) for r in reversed(recs) if r.get("state") == RequestState.RECONCILED.value),
                0.0,
            )
            reconciled_missing.append(
                UnitSummary(
                    unit_id=uid,
                    configuration=latest_rec.get("configuration", ""),
                    case_id=latest_rec.get("case_id", ""),
                    chunk_index=latest_rec.get("chunk_index"),
                    state="RECONCILED_MISSING_ARTIFACT",
                    cost_usd=rec_cost,
                    note="Reconciled in prior run but missing from units/. Requires --allow-retry-lost-response to re-dispatch.",
                )
            )
            req_lost_response_auth.append(uid)

        # Check for OUTCOME_UNKNOWN units
        if has_uncertain:
            resolved = any(
                r.get("state") in (RequestState.RECONCILED.value, "RELEASED_AFTER_INVESTIGATION")
                for r in recs[recs.index(next(r for r in recs if r.get("state") == RequestState.OUTCOME_UNKNOWN.value)) :]
            )
            if not resolved:
                uncertain_amount = next(
                    (float(r.get("uncertain_cost_usd", 0.0)) for r in reversed(recs) if r.get("state") == RequestState.OUTCOME_UNKNOWN.value),
                    0.0,
                )
                outcome_unknown.append(
                    UnitSummary(
                        unit_id=uid,
                        configuration=latest_rec.get("configuration", ""),
                        case_id=latest_rec.get("case_id", ""),
                        chunk_index=latest_rec.get("chunk_index"),
                        state=RequestState.OUTCOME_UNKNOWN.value,
                        uncertain_usd=uncertain_amount,
                        note="Ambiguous outcome recorded in ledger. Requires --allow-retry-uncertain to re-dispatch.",
                    )
                )
                if uid not in req_uncertain_auth:
                    req_uncertain_auth.append(uid)

        # Check for ORPHANED_DISPATCH_STARTED units (recorded DISPATCH_STARTED without terminal record)
        unit_has_orphaned_dispatch = False
        for idx, r in enumerate(recs):
            if r.get("state") == RequestState.DISPATCH_STARTED.value:
                t_id = r.get("ticket_id")
                a_idx = r.get("attempt_index")
                ticket_terminal = any(
                    other.get("state") in terminal_states
                    and (
                        (t_id and other.get("ticket_id") == t_id)
                        or (a_idx is not None and other.get("attempt_index") == a_idx)
                    )
                    for other in recs
                )
                if not ticket_terminal:
                    subsequent_reconciled = any(
                        other.get("state") == RequestState.RECONCILED.value
                        for other in recs[idx + 1 :]
                    )
                    if not subsequent_reconciled:
                        unit_has_orphaned_dispatch = True
                        orphaned_dispatch_started.append(
                            UnitSummary(
                                unit_id=uid,
                                configuration=r.get("configuration", ""),
                                case_id=r.get("case_id", ""),
                                chunk_index=r.get("chunk_index"),
                                state="ORPHANED_DISPATCH_STARTED",
                                reserved_usd=float(r.get("reserved_cost_usd", 0.0)),
                                note="Orphaned dispatch started without terminal outcome. Requires --allow-retry-uncertain to re-dispatch.",
                            )
                        )
                        if uid not in req_uncertain_auth:
                            req_uncertain_auth.append(uid)
                        break

        # Check for ACTIVE OR UNRESOLVED RESERVATIONS (reserved but never dispatched and no terminal record)
        if not unit_has_orphaned_dispatch:
            for idx, r in enumerate(recs):
                if r.get("state") == RequestState.RESERVED.value:
                    t_id = r.get("ticket_id")
                    a_idx = r.get("attempt_index")
                    has_dispatch = any(
                        other.get("state") == RequestState.DISPATCH_STARTED.value
                        and (
                            (t_id and other.get("ticket_id") == t_id)
                            or (a_idx is not None and other.get("attempt_index") == a_idx)
                        )
                        for other in recs
                    )
                    if not has_dispatch:
                        ticket_terminal = any(
                            other.get("state") in terminal_states
                            and (
                                (t_id and other.get("ticket_id") == t_id)
                                or (a_idx is not None and other.get("attempt_index") == a_idx)
                            )
                            for other in recs
                        )
                        if not ticket_terminal:
                            subsequent_reconciled = any(
                                other.get("state") == RequestState.RECONCILED.value
                                for other in recs[idx + 1 :]
                            )
                            if not subsequent_reconciled:
                                active_unresolved_reservations.append(
                                    UnitSummary(
                                        unit_id=uid,
                                        configuration=r.get("configuration", ""),
                                        case_id=r.get("case_id", ""),
                                        chunk_index=r.get("chunk_index"),
                                        state="ACTIVE_OR_UNRESOLVED_RESERVATIONS",
                                        reserved_usd=float(r.get("reserved_cost_usd", 0.0)),
                                        note="Active reservation without dispatch start or terminal outcome.",
                                    )
                                )
                                break

    # 4. Assess potential conflicts affecting Configurations B, C, and D
    conflicts_by_config: dict[str, list[str]] = {"A": [], "B": [], "C": [], "D": []}

    # Config A
    if ckpt_a_complete:
        conflicts_by_config["A"].append("Checkpoint verified complete (100/100). Safe to skip on --resume.")
    else:
        conflicts_by_config["A"].append(f"Checkpoint incomplete ({ckpt_a_cases}/{total_cases}).")

    # Config B
    if req_lost_response_auth:
        conflicts_by_config["B"].append(
            f"{len(req_lost_response_auth)} unit(s) have lost responses after prior reconciliation: "
            f"{req_lost_response_auth}. Will block execution unless --allow-retry-lost-response is specified."
        )
    if req_uncertain_auth:
        conflicts_by_config["B"].append(
            f"{len(req_uncertain_auth)} unit(s) have unresolved uncertain / ambiguous states "
            f"(OUTCOME_UNKNOWN or ORPHANED_DISPATCH_STARTED): {req_uncertain_auth}. "
            "Will block execution unless --allow-retry-uncertain is specified."
        )
    if orphaned_dispatch_started:
        conflicts_by_config["B"].append(
            f"{len(orphaned_dispatch_started)} unit(s) have orphaned DISPATCH_STARTED records: "
            f"{[u.unit_id for u in orphaned_dispatch_started]}. Requires --allow-retry-uncertain."
        )
    if reusable_completed:
        conflicts_by_config["B"].append(
            f"{len(reusable_completed)} completed unit(s) present in unit store. "
            "Will be reused with $0 additional inference cost."
        )

    # Config C & D
    c_records = [r for r in ledger_records if r.get("configuration") == "C"]
    d_records = [r for r in ledger_records if r.get("configuration") == "D"]
    if not c_records:
        conflicts_by_config["C"].append("Zero prior inference recorded. No conflicts detected. Clean execution.")
    else:
        conflicts_by_config["C"].append(f"{len(c_records)} prior ledger records detected for Config C.")

    if not d_records:
        conflicts_by_config["D"].append("Zero prior inference recorded. No conflicts detected. Clean execution.")
    else:
        conflicts_by_config["D"].append(f"{len(d_records)} prior ledger records detected for Config D.")

    recommended_flags: list[str] = ["--resume"]
    if req_lost_response_auth:
        recommended_flags.append("--allow-retry-lost-response")
    if req_uncertain_auth:
        recommended_flags.append("--allow-retry-uncertain")

    is_safe = (
        ckpt_a_complete
        and budget_stats["cumulative_effective_usd"] < budget_stats["hard_stop_threshold_usd"]
    )

    return RecoveryPreflightReport(
        output_dir=str(output_dir),
        ledger_path=str(resolved_ledger),
        total_manifest_cases=total_cases,
        config_a_checkpoint_complete=ckpt_a_complete,
        config_a_checkpoint_cases=ckpt_a_cases,
        reusable_completed_units=reusable_completed,
        reconciled_missing_artifacts=reconciled_missing,
        outcome_unknown_units=outcome_unknown,
        orphaned_dispatch_started_units=orphaned_dispatch_started,
        active_or_unresolved_reservations=active_unresolved_reservations,
        dispatch_started_units=orphaned_dispatch_started,  # alias for backward-compatibility
        units_requiring_lost_response_auth=req_lost_response_auth,
        units_requiring_uncertain_auth=req_uncertain_auth,
        conflicts_by_config=conflicts_by_config,
        budget_summary=budget_stats,
        is_safe_to_resume=is_safe,
        recommended_cli_flags=recommended_flags,
    )


def print_preflight_report(report: RecoveryPreflightReport) -> None:
    """Print beautifully formatted recovery preflight report."""
    sep = "=" * 90
    sub_sep = "-" * 90

    print("\n" + sep)
    print("AI CODE AUDITOR — BENCHMARK RECOVERY PREFLIGHT REPORT")
    print(sep)
    print(f"Target Output Directory : {report.output_dir}")
    print(f"Budget Ledger Path      : {report.ledger_path}")
    print(f"Benchmark Manifest Cases: {report.total_manifest_cases}")
    print(f"Config A Checkpoint     : {'VERIFIED COMPLETE (100/100 cases)' if report.config_a_checkpoint_complete else 'INCOMPLETE'}")
    print(sub_sep)

    print("1. COMPLETED AND REUSABLE UNITS (STORED ON DISK):")
    if report.reusable_completed_units:
        for u in report.reusable_completed_units:
            print(f"  [REUSABLE] {u.unit_id:<25} | {u.cost_usd:.4f} USD | {u.prompt_tokens} in / {u.completion_tokens} out | {u.note}")
    else:
        print("  (None found)")

    print("\n2. RECONCILED UNITS MISSING COMPLETED ARTIFACTS:")
    if report.reconciled_missing_artifacts:
        for u in report.reconciled_missing_artifacts:
            print(f"  [MISSING]  {u.unit_id:<25} | Prior billed: {u.cost_usd:.4f} USD | {u.note}")
    else:
        print("  (None found)")

    print("\n3. OUTCOME_UNKNOWN UNITS (AMBIGUOUS TIMEOUT / NETWORK FAILURE):")
    if report.outcome_unknown_units:
        for u in report.outcome_unknown_units:
            print(f"  [UNCERTAIN] {u.unit_id:<24} | Uncertain spend: {u.uncertain_usd:.4f} USD | {u.note}")
    else:
        print("  (None found)")

    print("\n4. ORPHANED DISPATCH_STARTED UNITS (DISPATCHED WITHOUT TERMINAL OUTCOME):")
    if report.orphaned_dispatch_started_units:
        for u in report.orphaned_dispatch_started_units:
            print(f"  [ORPHANED] {u.unit_id:<24} | Active reservation: {u.reserved_usd:.4f} USD | {u.note}")
    else:
        print("  (None found)")

    print("\n5. ACTIVE OR UNRESOLVED RESERVATIONS (WHERE DISTINGUISHABLE):")
    if report.active_or_unresolved_reservations:
        for u in report.active_or_unresolved_reservations:
            print(f"  [RESERVED] {u.unit_id:<24} | Reserved: {u.reserved_usd:.4f} USD | {u.note}")
    else:
        print("  (None found)")

    print("\n6. UNITS REQUIRING EXPLICIT CLI AUTHORIZATION:")
    if report.units_requiring_lost_response_auth:
        print(f"  Requires --allow-retry-lost-response : {', '.join(report.units_requiring_lost_response_auth)}")
    else:
        print("  Requires --allow-retry-lost-response : None")

    if report.units_requiring_uncertain_auth:
        print(f"  Requires --allow-retry-uncertain     : {', '.join(report.units_requiring_uncertain_auth)}")
    else:
        print("  Requires --allow-retry-uncertain     : None")

    print("\n7. POTENTIAL CONFLICTS BY CONFIGURATION:")
    for cfg in ("A", "B", "C", "D"):
        print(f"  Configuration {cfg}:")
        for item in report.conflicts_by_config.get(cfg, []):
            print(f"    - {item}")

    print("\n8. BUDGET LEDGER STATUS & REMAINING HEADROOM:")
    bs = report.budget_summary
    eff = bs.get("cumulative_effective_usd", 0.0)
    hard_stop = bs.get("hard_stop_threshold_usd", 95.0)
    headroom = max(0.0, hard_stop - eff)
    print(f"  Historical Baseline Spend : ${bs.get('baseline_historical_spend_usd', 0.0):.2f} USD")
    print(f"  Project Reconciled Spend  : ${bs.get('total_reconciled_usd', 0.0):.4f} USD")
    print(f"  Retained Uncertain Spend  : ${bs.get('total_uncertain_usd', 0.0):.4f} USD")
    print(f"  Active In-Flight Reserv.  : ${bs.get('active_reservations_usd', 0.0):.4f} USD")
    print(f"  Cumulative Effective Spend: ${eff:.4f} USD")
    print(f"  Hard Stop Safety Threshold: ${hard_stop:.2f} USD")
    print(f"  Available Budget Headroom : ${headroom:.4f} USD")

    print(sub_sep)
    print("RECOVERY FEASIBILITY & RECOMMENDED RESUME FLAGS:")
    print(f"  Resume Feasible           : {'YES' if report.is_safe_to_resume else 'NO (Budget limit or missing state)'}")
    print(f"  Recommended Flags         : {' '.join(report.recommended_cli_flags)}")
    print(sep + "\n")


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Safe preflight inspection for interrupted benchmark recovery.",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        required=True,
        help="Path to existing benchmark output directory.",
    )
    parser.add_argument(
        "--ledger-path",
        type=Path,
        default=None,
        help="Path to project-wide budget ledger file.",
    )
    parser.add_argument(
        "--manifest",
        type=Path,
        default=None,
        help="Path to benchmark manifest JSON.",
    )
    args = parser.parse_args()

    report = inspect_recovery_state(
        output_dir=args.output_dir,
        ledger_path=args.ledger_path,
        manifest_path=args.manifest,
    )
    print_preflight_report(report)
    return 0


if __name__ == "__main__":
    import sys
    sys.exit(main())

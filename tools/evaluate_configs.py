#!/usr/bin/env python3
"""Reproducible Evaluation CLI for AI Code Auditor Benchmark Configurations (A/B/C/D).

Usage examples:
    # Run offline comparison across all 4 configurations on the 18 pilot cases
    python tools/evaluate_configs.py --configs A B C D --mode offline

    # Run single-case evaluation for Config C
    python tools/evaluate_configs.py --configs C --cases CAND-0001 --mode offline

    # Run bounded live model smoke test (requires authorized local gateway)
    python tools/evaluate_configs.py --configs C --cases CAND-0001 --mode live --smoke-test
"""

from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import logging
import os
import shutil
import subprocess
import sys
import uuid
from dataclasses import replace
from pathlib import Path
from typing import Any

# Add project root and src to sys.path
REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))
sys.path.insert(0, str(REPO_ROOT / "src"))

from auditor.evaluation.budget_guard import (  # noqa: E402
    BenchmarkBudgetGuard,
    RequestState,
)
from auditor.evaluation.manifest import load_benchmark_manifest  # noqa: E402
from auditor.evaluation.metrics import ConfigurationMetrics, compute_configuration_metrics  # noqa: E402
from auditor.evaluation.report_generator import EvaluationReportGenerator  # noqa: E402
from auditor.evaluation.runner import ConfigurationRunOutput, EvaluationRunner  # noqa: E402
from auditor.evaluation.unit_store import InferenceUnitStore  # noqa: E402
from auditor.llm.anthropic_client import AnthropicApiClient  # noqa: E402
from auditor.llm.credentials import load_gateway_credentials  # noqa: E402
from auditor.models.finding import PredictedFinding  # noqa: E402

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("evaluate_configs")


def _atomic_write_json(path: Path, payload: Any) -> None:
    """Atomically write JSON data to target path using a unique temporary file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_suffix(f".tmp-{uuid.uuid4().hex[:6]}")
    with open(tmp_path, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, ensure_ascii=False)
    os.replace(tmp_path, path)


def serialize_configuration_run_output(ro: ConfigurationRunOutput) -> dict[str, Any]:
    """Serialize a ConfigurationRunOutput object into a JSON-compatible dict."""
    return {
        "configuration": ro.configuration,
        "run_id": ro.run_id,
        "mode": ro.mode,
        "predictions_by_case": {
            cid: [f.model_dump() for f in findings]
            for cid, findings in ro.predictions_by_case.items()
        },
        "statuses_by_case": ro.statuses_by_case,
        "durations_by_case": ro.durations_by_case,
        "provenance_by_case": ro.provenance_by_case or {},
        "cost_usd": ro.cost_usd,
        "metadata": ro.metadata or {},
    }


def deserialize_configuration_run_output(data: dict[str, Any]) -> ConfigurationRunOutput:
    """Deserialize a dictionary back into a ConfigurationRunOutput object."""
    return ConfigurationRunOutput(
        configuration=data["configuration"],
        run_id=data["run_id"],
        mode=data["mode"],
        predictions_by_case={
            cid: [PredictedFinding(**f) for f in findings]
            for cid, findings in data.get("predictions_by_case", {}).items()
        },
        statuses_by_case=data.get("statuses_by_case", {}),
        durations_by_case=data.get("durations_by_case", {}),
        provenance_by_case=data.get("provenance_by_case", {}),
        cost_usd=data.get("cost_usd"),
        metadata=data.get("metadata"),
    )


def _generate_and_persist_summary_artifacts(
    output_dir: Path,
    manifest: Any,
    metrics_by_config: dict[str, ConfigurationMetrics],
    details_by_config: dict[str, list[Any]],
    run_outputs_by_config: dict[str, Any],
    ordered_configs: list[str],
    run_id: str,
    mode: str,
    tolerance: int,
    start_iso: str,
    manifest_path: Path,
    git_head: str,
    active_model: str,
    base_url: str,
    budget_guard: BenchmarkBudgetGuard | None = None,
    unit_store: InferenceUnitStore | None = None,
    authorized_ceiling_usd: float = 100.00,
    unpriced_cost: bool = False,
) -> tuple[bool, str, list[dict[str, Any]]]:
    """Generate and atomically persist evaluation reports, metadata, and cost summaries.

    Separates audited dimensions:
    A. Dataset completeness: all cases successfully evaluated without unhandled truncation or failure.
    B. Inference integrity: required unit artifacts durably persisted and verified; 0 unresolved lost responses.
    C. Financial reconciliation: conservative accounting of historical uncertain expenditure and active reservations.
    D. Budget safety: cumulative effective expenditure remains within safety threshold.

    Returns (is_complete_benchmark, benchmark_status, incomplete_reasons).
    """
    output_dir.mkdir(parents=True, exist_ok=True)

    manifest_bytes = manifest_path.read_bytes()
    manifest_sha256 = hashlib.sha256(manifest_bytes).hexdigest()

    # Fallback to output_dir / "units" if unit_store not explicitly passed
    resolved_unit_store = unit_store
    if resolved_unit_store is None and (output_dir / "units").exists():
        resolved_unit_store = InferenceUnitStore(
            store_dir=output_dir / "units",
            manifest_sha256=manifest_sha256,
        )

    # Assess benchmark completeness
    incomplete_reasons: list[dict[str, Any]] = []
    financial_warnings: list[dict[str, Any]] = []
    config_completeness: dict[str, Any] = {}
    total_expected_cases = len(manifest.cases)

    for cfg in ordered_configs:
        cfg_upper = cfg.upper()
        if cfg_upper not in run_outputs_by_config:
            incomplete_reasons.append({"config": cfg_upper, "reason": "configuration_not_executed"})
            config_completeness[cfg_upper] = {"status": "NOT_EXECUTED", "completed_cases": 0, "incomplete_cases": total_expected_cases}
            continue

        ro = run_outputs_by_config[cfg_upper]
        m = metrics_by_config.get(cfg_upper)
        completed_count = sum(1 for st in ro.statuses_by_case.values() if st in ("success", "completed"))
        incomplete_cids = [cid for cid, st in ro.statuses_by_case.items() if st not in ("success", "completed")]

        failed_count = m.failed_runs_count if m else len(incomplete_cids)
        partial_count = m.partial_runs_count if m else 0

        cfg_status = "COMPLETE" if (completed_count == len(ro.statuses_by_case) and failed_count == 0 and partial_count == 0) else "INCOMPLETE"
        if cfg_status == "INCOMPLETE":
            for cid in incomplete_cids:
                prov = (ro.provenance_by_case or {}).get(cid, {})
                reason = prov.get("failure_reason") or prov.get("error") or "execution_failed"
                incomplete_reasons.append({"config": cfg_upper, "case_id": cid, "reason": str(reason)})
            if partial_count > 0:
                incomplete_reasons.append({"config": cfg_upper, "reason": f"{partial_count} cases encountered truncation fallback"})

        config_completeness[cfg_upper] = {
            "status": cfg_status,
            "completed_cases": completed_count,
            "incomplete_cases": len(incomplete_cids),
            "incomplete_case_ids": incomplete_cids,
        }

    # Separated Dimension A: Dataset Completeness
    is_dataset_complete = (len(incomplete_reasons) == 0) and all(c["status"] == "COMPLETE" for c in config_completeness.values())
    dataset_completeness_status = "COMPLETE" if is_dataset_complete else "INCOMPLETE"

    # Separated Dimension B: Inference Integrity (Artifact Persistence & Recovery Validation)
    unresolved_lost_responses: list[str] = []
    recovered_lost_responses: list[str] = []
    if budget_guard and resolved_unit_store:
        unresolved_lost_responses = budget_guard.get_unresolved_lost_responses(
            unit_store=resolved_unit_store,
            expected_model=active_model if mode == "live" else None,
            expected_manifest_sha256=manifest_sha256,
        )
        recovered_lost_responses = budget_guard.get_recovered_lost_responses(
            unit_store=resolved_unit_store,
            expected_model=active_model if mode == "live" else None,
            expected_manifest_sha256=manifest_sha256,
        )
    elif budget_guard:
        unresolved_lost_responses = [
            r.unit_id for r in budget_guard.records
            if r.state == RequestState.RESPONSE_LOST_AFTER_RECONCILIATION.value
        ]

    if unresolved_lost_responses:
        incomplete_reasons.append({
            "scope": "inference_integrity",
            "reason": f"unresolved responses lost after reconciliation: {unresolved_lost_responses}",
        })

    is_inference_integral = len(unresolved_lost_responses) == 0
    inference_integrity_status = "INTEGRAL" if is_inference_integral else "DEGRADED"

    # Separated Dimension C: Financial Reconciliation & Retained Uncertainty
    if budget_guard and budget_guard.has_uncertain_expenditure():
        financial_warnings.append({
            "scope": "budget_guard",
            "category": "retained_uncertain_expenditure",
            "amount_usd": round(budget_guard.total_uncertain_usd, 6),
            "warning": f"Retained uncertain expenditure from ambiguous outcomes: ${budget_guard.total_uncertain_usd:.4f} USD",
        })

    if budget_guard and budget_guard.active_reservations_usd > 0.0:
        financial_warnings.append({
            "scope": "budget_guard",
            "category": "active_unclosed_reservations",
            "amount_usd": round(budget_guard.active_reservations_usd, 6),
            "warning": f"Active unclosed reservations: ${budget_guard.active_reservations_usd:.4f} USD",
        })

    if budget_guard:
        if budget_guard.active_reservations_usd > 0.0:
            financial_reconciliation_status = "UNRESOLVED_RESERVATIONS"
        elif budget_guard.has_uncertain_expenditure():
            financial_reconciliation_status = "CONSERVATIVE_UNCERTAINTY"
        else:
            financial_reconciliation_status = "RECONCILED"
    else:
        financial_reconciliation_status = "UNKNOWN"

    # Separated Dimension D: Budget Safety
    is_budget_safe = True
    if budget_guard and budget_guard.cumulative_effective_cost() > budget_guard.hard_stop_threshold_usd:
        is_budget_safe = False
        incomplete_reasons.append({
            "scope": "budget_safety",
            "reason": (
                f"Spending ceiling breached: ${budget_guard.cumulative_effective_cost():.4f} USD "
                f"exceeds safety threshold ${budget_guard.hard_stop_threshold_usd:.2f} USD"
            ),
        })
    budget_safety_status = "SAFE" if is_budget_safe else "BREACHED"

    # Overall Benchmark Completion Status
    is_complete_benchmark = is_dataset_complete and is_inference_integral and is_budget_safe
    benchmark_status = "COMPLETED" if is_complete_benchmark else "INCOMPLETE"
    headline_metrics_valid = is_complete_benchmark

    if financial_warnings:
        logger.warning("Financial Reconciliation Notice: %d warnings detected.", len(financial_warnings))
        for fw in financial_warnings:
            logger.warning("  - [%s] %s", fw["category"], fw["warning"])

    if recovered_lost_responses:
        logger.info(
            "Audit Notice: %d historical response-loss markers recovered and verified: %s",
            len(recovered_lost_responses),
            recovered_lost_responses,
        )

    report_gen = EvaluationReportGenerator(
        manifest=manifest,
        metrics_by_config=metrics_by_config,
        details_by_config=details_by_config,
        run_metadata={"run_id": run_id, "mode": mode, "tolerance": tolerance},
    )

    # 1. Summary JSON artifact
    payload = {
        "metadata": {
            "generated_at": report_gen.generated_at,
            "dataset_description": report_gen.manifest.description,
            "total_cases": len(report_gen.manifest.cases),
            "verified_cases": len(report_gen.manifest.get_verified_buggy_cases()),
            "clean_cases": len(report_gen.manifest.get_clean_cases()),
            "unknown_cases": len(report_gen.manifest.get_unknown_cases()),
            "benchmark_completion_status": benchmark_status,
            "is_complete_benchmark": is_complete_benchmark,
            "headline_metrics_valid": headline_metrics_valid,
            "dataset_completeness_status": dataset_completeness_status,
            "inference_integrity_status": inference_integrity_status,
            "financial_reconciliation_status": financial_reconciliation_status,
            "budget_safety_status": budget_safety_status,
            "incomplete_reasons": incomplete_reasons,
            "financial_warnings": financial_warnings,
            "recovered_lost_responses": recovered_lost_responses,
            "configuration_completeness": config_completeness,
            **report_gen.run_metadata,
        },
        "configurations": {
            cfg: metrics.model_dump() for cfg, metrics in report_gen.metrics_by_config.items()
        },
        "case_level_details": {
            cfg: [d.model_dump() for d in details] for cfg, details in report_gen.details_by_config.items()
        },
    }
    _atomic_write_json(output_dir / "evaluation_summary.json", payload)

    # 2. Markdown and CSV reports
    report_gen.generate_csv_summary(output_dir / "evaluation_summary.csv")
    report_gen.generate_markdown_report(output_dir / "evaluation_report.md")
    report_gen.generate_markdown_report(output_dir / "evaluation_comparison_report.md")

    # 3. Run Metadata & Cost Summary
    run_metadata_payload = {
        "run_id": run_id,
        "mode": mode,
        "timestamp_start": start_iso,
        "timestamp_end": datetime.datetime.now(datetime.UTC).isoformat(),
        "git_commit": git_head,
        "manifest_path": str(manifest_path),
        "manifest_sha256": manifest_sha256,
        "total_cases": len(manifest.cases),
        "defective_cases": len(manifest.get_verified_buggy_cases()),
        "clean_cases": len(manifest.get_clean_cases()),
        "configurations_evaluated": list(metrics_by_config.keys()),
        "model_id": active_model,
        "base_url": base_url,
        "benchmark_completion_status": benchmark_status,
        "is_complete_benchmark": is_complete_benchmark,
        "headline_metrics_valid": headline_metrics_valid,
        "dataset_completeness_status": dataset_completeness_status,
        "inference_integrity_status": inference_integrity_status,
        "financial_reconciliation_status": financial_reconciliation_status,
        "budget_safety_status": budget_safety_status,
        "incomplete_reasons": incomplete_reasons,
        "financial_warnings": financial_warnings,
        "recovered_lost_responses": recovered_lost_responses,
        "configuration_completeness": config_completeness,
        "pricing": (
            "unknown/unpriced"
            if unpriced_cost
            else {
                "prompt_per_million_usd": 3.0,
                "completion_per_million_usd": 15.0,
            }
        ),
        "authorized_spending_limit_usd": authorized_ceiling_usd,
    }
    _atomic_write_json(output_dir / "run_metadata.json", run_metadata_payload)

    hard_stop_usd = round(authorized_ceiling_usd * 0.95, 2)
    prior_spend = budget_guard.baseline_historical_spend_usd if budget_guard else 5.75
    cum_eff = budget_guard.cumulative_effective_cost() if budget_guard else prior_spend
    cost_summary_payload: dict[str, Any] = {
        "run_id": run_id,
        "mode": mode,
        "disclaimer": (
            "Exact token counts logged; cost is unpriced for this model."
            if unpriced_cost
            else "Token-based application expenditure estimate. Not actual upstream provider billing."
        ),
        "authorized_ceiling_usd": authorized_ceiling_usd,
        "hard_stop_threshold_usd": hard_stop_usd,
        "baseline_historical_spend_usd": prior_spend,
        "historical_prior_spend_usd": prior_spend,
        "project_reconciled_spend_usd": "unknown/unpriced" if unpriced_cost else (budget_guard.total_reconciled_usd if budget_guard else 0.0),
        "project_uncertain_spend_usd": "unknown/unpriced" if unpriced_cost else (budget_guard.total_uncertain_usd if budget_guard else 0.0),
        "project_active_reservations_usd": "unknown/unpriced" if unpriced_cost else (budget_guard.active_reservations_usd if budget_guard else 0.0),
        "cumulative_effective_project_spend_usd": "unknown/unpriced" if unpriced_cost else cum_eff,
        "remaining_safety_margin_usd": "unknown/unpriced" if unpriced_cost else round(hard_stop_usd - cum_eff, 4),
        "has_uncertain_expenditure": budget_guard.has_uncertain_expenditure() if budget_guard else False,
        "configurations": {},
        "totals": {
            "llm_calls": 0,
            "prompt_tokens": 0,
            "completion_tokens": 0,
            "total_tokens": 0,
            "cost_usd_this_run": "unknown/unpriced" if unpriced_cost else 0.0,
            "cumulative_total_spend_usd": "unknown/unpriced" if unpriced_cost else 0.0,
            "remaining_authorized_budget_usd": "unknown/unpriced" if unpriced_cost else authorized_ceiling_usd,
            "budget_ceiling_breached": False,
        },
    }

    for cfg in ordered_configs:
        cfg_upper = cfg.upper()
        if cfg_upper not in run_outputs_by_config:
            continue
        ro = run_outputs_by_config[cfg_upper]
        cfg_calls = 0
        cfg_p_tok = 0
        cfg_c_tok = 0
        cfg_cost = 0.0
        cfg_duration = sum(ro.durations_by_case.values())
        for _cid, prov in (ro.provenance_by_case or {}).items():
            if isinstance(prov, dict):
                toks = prov.get("tokens", {})
                if toks:
                    cfg_calls += 1
                    cfg_p_tok += toks.get("prompt", 0)
                    cfg_c_tok += toks.get("completion", 0)
                if "cost_usd" in prov:
                    cfg_cost += prov["cost_usd"]
        if cfg_cost == 0.0 and ro.cost_usd:
            cfg_cost = ro.cost_usd

        cost_summary_payload["configurations"][cfg_upper] = {
            "evaluated_cases": len(ro.statuses_by_case),
            "successful_cases": sum(1 for st in ro.statuses_by_case.values() if st in ("success", "completed")),
            "failed_cases": sum(1 for st in ro.statuses_by_case.values() if st not in ("success", "completed")),
            "llm_calls": cfg_calls,
            "prompt_tokens": cfg_p_tok,
            "completion_tokens": cfg_c_tok,
            "total_tokens": cfg_p_tok + cfg_c_tok,
            "cost_usd": "unknown/unpriced" if unpriced_cost else round(cfg_cost, 4),
            "total_duration_seconds": round(cfg_duration, 2),
            "mean_latency_seconds": round(cfg_duration / max(len(ro.durations_by_case), 1), 3),
        }
        cost_summary_payload["totals"]["llm_calls"] += cfg_calls
        cost_summary_payload["totals"]["prompt_tokens"] += cfg_p_tok
        cost_summary_payload["totals"]["completion_tokens"] += cfg_c_tok
        cost_summary_payload["totals"]["total_tokens"] += (cfg_p_tok + cfg_c_tok)
        if not unpriced_cost:
            cost_summary_payload["totals"]["cost_usd_this_run"] += cfg_cost

    if not unpriced_cost:
        run_cost = round(float(cost_summary_payload["totals"]["cost_usd_this_run"]), 4)
        total_cum_cost = round(prior_spend + run_cost, 4)

        cost_summary_payload["totals"]["cost_usd_this_run"] = run_cost
        cost_summary_payload["totals"]["cumulative_total_spend_usd"] = total_cum_cost
        cost_summary_payload["totals"]["remaining_authorized_budget_usd"] = round(authorized_ceiling_usd - total_cum_cost, 4)
        cost_summary_payload["totals"]["budget_ceiling_breached"] = total_cum_cost > authorized_ceiling_usd

    _atomic_write_json(output_dir / "cost_summary.json", cost_summary_payload)
    return is_complete_benchmark, benchmark_status, incomplete_reasons


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Reproducible Benchmark Evaluation Harness for AI Code Auditor (Config A/B/C/D)"
    )
    parser.add_argument(
        "--configs",
        nargs="+",
        default=["A", "B", "C", "D"],
        help="List of configurations to evaluate (default: A B C D).",
    )
    parser.add_argument(
        "--cases",
        type=str,
        default="all",
        help="Comma-separated case IDs to evaluate (e.g. 'CAND-0001,CAND-0002') or 'all' (default: all).",
    )
    default_manifest = REPO_ROOT / "data" / "benchmark_manifest.json"
    if not default_manifest.exists():
        default_manifest = REPO_ROOT / "data" / "pilot_cases.json"

    parser.add_argument(
        "--manifest",
        type=Path,
        default=default_manifest,
        help="Path to machine-readable benchmark manifest (default: data/benchmark_manifest.json if available).",
    )
    parser.add_argument(
        "--mode",
        choices=["offline", "dry-run", "live"],
        default="offline",
        help="Execution mode: 'offline' (deterministic fixtures/mock), 'dry-run', or 'live' (local gateway).",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=None,
        help="Output directory for generated evaluation artifacts (default: data/results in offline mode, isolated subfolder in live mode).",
    )
    parser.add_argument(
        "--tolerance",
        type=int,
        default=10,
        help="Matching line coordinate tolerance in lines (default: 10 per ADR-10).",
    )
    parser.add_argument(
        "--run-id",
        type=str,
        default=None,
        help="Explicit run identifier (default: auto-generated timestamp/uuid).",
    )
    parser.add_argument(
        "--smoke-test",
        action="store_true",
        help="Run a bounded single-case live model smoke test (refuses large runs on live mode).",
    )
    parser.add_argument(
        "--allow-clean-controls-live",
        action="store_true",
        help="Explicitly authorize running real-model live inference across clean-control fixtures (max 18 cases, 54 calls).",
    )
    parser.add_argument(
        "--allow-full-benchmark-live",
        action="store_true",
        help="Explicitly authorize running full real-model live inference across all 100 benchmark cases for Configurations A/B/C/D.",
    )
    parser.add_argument(
        "--resume",
        action="store_true",
        help="Resume an interrupted run from existing configuration checkpoints in the destination directory.",
    )
    parser.add_argument(
        "--ledger-path",
        type=Path,
        default=None,
        help="Path to project-wide budget ledger file (default: data/results/.benchmark_budget_ledger.json).",
    )
    parser.add_argument(
        "--allow-retry-lost-response",
        action="store_true",
        default=False,
        help="Explicitly authorize retrying inference units whose responses were lost after prior reconciliation.",
    )
    parser.add_argument(
        "--allow-retry-uncertain",
        action="store_true",
        default=False,
        help="Explicitly authorize retrying inference units with unresolved ambiguous outcomes (OUTCOME_UNKNOWN).",
    )
    parser.add_argument(
        "--preflight-recovery",
        action="store_true",
        default=False,
        help="Perform non-destructive preflight recovery inspection of destination directory and budget ledger without executing inference.",
    )
    parser.add_argument(
        "--env-path",
        type=Path,
        default=None,
        help="Explicit .env file path for GatewayCredentials (bypasses implicit fallback).",
    )
    parser.add_argument(
        "--model",
        type=str,
        default=None,
        help="Explicit gateway model identifier override (e.g. cx/gpt-6-luna).",
    )
    parser.add_argument(
        "--budget-ceiling",
        type=float,
        default=100.00,
        help="Authorized cumulative budget ceiling in USD (default: 100.00).",
    )
    parser.add_argument(
        "--baseline-spend",
        type=float,
        default=5.75,
        help="Baseline historical spend USD for fresh ledgers (default: 5.75).",
    )
    parser.add_argument(
        "--max-retries",
        type=int,
        default=3,
        help="Maximum bounded HTTP retries per LLM request (default: 3).",
    )
    parser.add_argument(
        "--token-log",
        type=Path,
        default=None,
        help="Optional JSONL path to log per-request LLM token usage and HTTP metadata.",
    )
    parser.add_argument(
        "--unpriced-cost",
        action="store_true",
        default=False,
        help="Mark pricing and dollar totals as 'unknown/unpriced' while keeping exact token counts.",
    )
    parser.add_argument(
        "--reuse-config-a-checkpoint",
        type=Path,
        default=None,
        help="Copy an existing deterministic checkpoint_config_a.json into output_dir before execution.",
    )
    parser.add_argument(
        "--allow-pilot-live",
        action="store_true",
        default=False,
        help="Explicitly authorize bounded pilot live runs (<= 6 cases).",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    start_iso = datetime.datetime.now(datetime.UTC).isoformat()
    mode = "offline" if args.mode in ("offline", "dry-run") else "live"
    run_id = args.run_id or f"eval-run-{uuid.uuid4().hex[:8]}"

    logger.info("=== AI Code Auditor — Benchmark Evaluation Harness ===")
    logger.info("Run ID: %s | Mode: %s | Configurations: %s", run_id, mode, args.configs)

    # 1. Load Manifest
    try:
        manifest = load_benchmark_manifest(args.manifest)
        logger.info(
            "Loaded manifest: %d cases (%d verified defective, %d clean, %d unknown)",
            len(manifest.cases),
            len(manifest.get_verified_buggy_cases()),
            len(manifest.get_clean_cases()),
            len(manifest.get_unknown_cases()),
        )
    except Exception as e:
        logger.error("Failed to load benchmark manifest: %s", e)
        return 1

    # 2. Case Selection
    selected_case_ids: list[str] | None = None
    if args.cases.lower() == "clean":
        selected_case_ids = [c.case_id for c in manifest.get_clean_cases()]
        logger.info("Selected all %d clean-control cases for evaluation: %s", len(selected_case_ids), selected_case_ids)
    elif args.cases.lower() != "all":
        selected_case_ids = [c.strip().upper() for c in args.cases.split(",") if c.strip()]
        logger.info("Selected %d cases for evaluation: %s", len(selected_case_ids), selected_case_ids)

    # Resolve output directory
    output_dir = args.output_dir
    if output_dir is None:
        if mode == "live":
            output_dir = REPO_ROOT / "data" / "results" / f"full_benchmark_100_live_{run_id}"
        else:
            output_dir = REPO_ROOT / "data" / "results"

    if args.preflight_recovery:
        from tools.preflight_recovery import inspect_recovery_state, print_preflight_report

        report = inspect_recovery_state(
            output_dir=output_dir,
            ledger_path=args.ledger_path,
            manifest_path=args.manifest,
        )
        print_preflight_report(report)
        return 0

    # Guard against accidental overwrite of baseline historical directory in live mode
    if mode == "live" and output_dir.resolve() == (REPO_ROOT / "data" / "results").resolve():
        logger.error(
            "LIVE INFERENCE SAFETY GUARD: Cannot output live benchmark results directly into historical baseline directory 'data/results'. "
            "Specify a dedicated isolated directory with --output-dir (e.g. data/results/full_benchmark_100_live_<run_id>)."
        )
        return 2

    # Guard against overwriting non-empty destination directories
    if output_dir.exists() and any(output_dir.iterdir()) and not args.resume:
        logger.error(
            "DESTINATION ERROR: Output directory '%s' exists and is not empty. "
            "To prevent accidental overwrite of experimental artifacts, specify an empty or non-existent directory, "
            "or use --resume to continue from existing checkpoints.",
            output_dir,
        )
        return 2

    # Strict Authorization Guard for Full Live Benchmark
    if args.allow_full_benchmark_live:
        if mode != "live":
            logger.error("INVALID OPTION COMBINATION: --allow-full-benchmark-live is strictly reserved for --mode live.")
            return 2

        if args.smoke_test or args.allow_clean_controls_live:
            logger.error(
                "INVALID OPTION COMBINATION: --allow-full-benchmark-live cannot be combined with --smoke-test or --allow-clean-controls-live."
            )
            return 2

        requested_configs = {c.upper() for c in args.configs}
        if requested_configs != {"A", "B", "C", "D"}:
            logger.error(
                "INVALID CONFIGURATION SELECTION: --allow-full-benchmark-live requires evaluating all four configurations exactly: A, B, C, and D. Received: %s",
                args.configs,
            )
            return 2

        if len(manifest.cases) != 100 or len(manifest.get_verified_buggy_cases()) != 50 or len(manifest.get_clean_cases()) != 50:
            logger.error(
                "CANONICAL MANIFEST INTEGRITY ERROR: Full live benchmark requires the canonical 100-case manifest (50 defective, 50 clean). "
                "Current manifest contains %d cases (%d defective, %d clean).",
                len(manifest.cases),
                len(manifest.get_verified_buggy_cases()),
                len(manifest.get_clean_cases()),
            )
            return 2

        if selected_case_ids is not None and len(selected_case_ids) != len(manifest.cases):
            logger.error(
                "INVALID OPTION COMBINATION: --allow-full-benchmark-live requires all 100 benchmark cases. Received subset: %d cases.",
                len(selected_case_ids),
            )
            return 2

    # Safety Guard on Live Mode
    is_authorized_clean_run = (
        args.allow_clean_controls_live
        and selected_case_ids
        and all(c.startswith("CTRL-") for c in selected_case_ids)
        and len(selected_case_ids) <= 18
    )

    is_authorized_pilot_run = (
        args.allow_pilot_live
        and selected_case_ids is not None
        and len(selected_case_ids) <= 6
    )

    is_authorized_full_run = (
        args.allow_full_benchmark_live
        and (selected_case_ids is None or len(selected_case_ids) == len(manifest.cases))
    )

    if (
        mode == "live"
        and not args.smoke_test
        and not is_authorized_pilot_run
        and not is_authorized_clean_run
        and not is_authorized_full_run
        and (not selected_case_ids or len(selected_case_ids) > 2)
    ):
        logger.error(
            "LIVE INFERENCE SAFETY GUARD: Running live mode requires --smoke-test (for <= 2 cases), "
            "--allow-pilot-live (for <= 6 cases), --allow-clean-controls-live (for <= 18 clean controls), "
            "or --allow-full-benchmark-live (for all 100 cases with A B C D)."
        )
        logger.error("To run full benchmark evaluation, specify: --configs A B C D --cases all --mode live --allow-full-benchmark-live")
        return 2

    if args.allow_full_benchmark_live and selected_case_ids and len(selected_case_ids) < len(manifest.cases):
        logger.error(
            "INVALID OPTION COMBINATION: --allow-full-benchmark-live is strictly reserved for full benchmark runs across all manifest cases. "
            f"Received subset of {len(selected_case_ids)} cases. For small runs, use --smoke-test or offline mode."
        )
        return 2

    # 3. Instantiate Runner, Unit Store, and Budget Guard
    manifest_bytes = args.manifest.read_bytes()
    manifest_sha256 = hashlib.sha256(manifest_bytes).hexdigest()

    output_dir.mkdir(parents=True, exist_ok=True)
    if args.reuse_config_a_checkpoint is not None:
        dest_ckpt_a = output_dir / "checkpoint_config_a.json"
        if not dest_ckpt_a.exists():
            shutil.copy2(args.reuse_config_a_checkpoint, dest_ckpt_a)
            logger.info("Reused deterministic Config A checkpoint: %s -> %s", args.reuse_config_a_checkpoint, dest_ckpt_a)

    unit_store = InferenceUnitStore(
        store_dir=output_dir / "units",
        manifest_sha256=manifest_sha256,
    )
    budget_guard = BenchmarkBudgetGuard(
        authorized_ceiling_usd=args.budget_ceiling,
        hard_stop_threshold_usd=round(args.budget_ceiling * 0.95, 2),
        baseline_historical_spend_usd=args.baseline_spend,
        ledger_path=args.ledger_path,
    )

    try:
        explicit_client = None
        if mode == "live" and (args.env_path is not None or args.model is not None or args.token_log is not None or args.max_retries != 1):
            creds = load_gateway_credentials(env_path=args.env_path)
            if args.model:
                creds = replace(creds, model_id=args.model)
            explicit_client = AnthropicApiClient(
                credentials=creds,
                timeout=180.0,
                max_retries=args.max_retries,
                token_log_path=args.token_log,
            )

        runner = EvaluationRunner(
            manifest=manifest,
            mode=mode,
            api_client=explicit_client,
            unit_store=unit_store,
            budget_guard=budget_guard,
            manifest_sha256=manifest_sha256,
            run_id=run_id,
            allow_retry_uncertain=args.allow_retry_uncertain,
            allow_retry_lost_response=args.allow_retry_lost_response,
            budget_ceiling_usd=args.budget_ceiling if args.budget_ceiling != 100.00 else None,
        )
    except Exception as e:
        logger.error("Failed to initialize EvaluationRunner: %s", e)
        return 1

    # 4. Execute Configurations
    metrics_by_config: dict[str, ConfigurationMetrics] = {}
    details_by_config: dict[str, list[Any]] = {}
    run_outputs_by_config: dict[str, Any] = {}
    config_c_baseline: ConfigurationMetrics | None = None

    # Sort configs so C runs before D for delta calculation
    ordered_configs = sorted(args.configs, key=lambda c: (c != "A", c != "B", c != "C", c != "D"))

    try:
        git_head = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    except Exception:
        git_head = "unknown"

    active_model = (
        getattr(getattr(runner.api_client, "credentials", None), "model_id", "claude-sonnet-4-6")
        if mode == "live"
        else "mock"
    )
    base_url = (
        getattr(getattr(runner.api_client, "credentials", None), "base_url", "https://ninerouter-ggmo.onrender.com")
        if mode == "live"
        else "mock"
    )

    for cfg in ordered_configs:
        cfg_upper = cfg.upper()
        checkpoint_path = output_dir / f"checkpoint_config_{cfg_upper.lower()}.json"

        # Check if verified complete checkpoint exists when resuming
        if args.resume and checkpoint_path.exists():
            try:
                with open(checkpoint_path, encoding="utf-8") as f:
                    ckpt_data = json.load(f)
                expected_case_set = set(selected_case_ids) if selected_case_ids else {c.case_id for c in manifest.cases}
                ckpt_cases = set(ckpt_data.get("statuses_by_case", {}).keys())
                if expected_case_set.issubset(ckpt_cases):
                    logger.info("Resuming: Loaded verified checkpoint for Config %s (%d cases) from %s", cfg_upper, len(ckpt_cases), checkpoint_path)
                    run_output = deserialize_configuration_run_output(ckpt_data)
                    run_outputs_by_config[cfg_upper] = run_output
                    continue
                else:
                    logger.warning("Checkpoint for Config %s is incomplete (%d/%d cases). Re-evaluating...", cfg_upper, len(ckpt_cases), len(expected_case_set))
            except Exception as e:
                logger.warning("Could not read checkpoint %s: %s. Re-evaluating...", checkpoint_path, e)

        logger.info("Executing Configuration %s...", cfg_upper)
        run_output = runner.run_configuration(config=cfg_upper, case_ids=selected_case_ids, run_id=run_id)
        run_outputs_by_config[cfg_upper] = run_output

        # Persist configuration checkpoint immediately with atomic write
        _atomic_write_json(checkpoint_path, serialize_configuration_run_output(run_output))
        logger.info("Persisted configuration checkpoint: %s", checkpoint_path)

        # Update interim metrics and summary artifacts on disk immediately
        eval_cases = manifest.cases
        if selected_case_ids:
            eval_cases = [c for c in eval_cases if c.case_id.upper() in selected_case_ids]

        m, d = compute_configuration_metrics(
            configuration=cfg_upper,
            manifest_cases=eval_cases,
            predictions_by_case=run_output.predictions_by_case,
            statuses_by_case=run_output.statuses_by_case,
            durations_by_case=run_output.durations_by_case,
            provenance_by_case=run_output.provenance_by_case,
            cost_usd=run_output.cost_usd,
            tolerance_lines=args.tolerance,
            config_c_baseline=config_c_baseline if cfg_upper == "D" else None,
            common_case_ids=None,
        )
        if cfg_upper == "C":
            config_c_baseline = m
        metrics_by_config[cfg_upper] = m
        details_by_config[cfg_upper] = d

        _generate_and_persist_summary_artifacts(
            output_dir=output_dir,
            manifest=manifest,
            metrics_by_config=metrics_by_config,
            details_by_config=details_by_config,
            run_outputs_by_config=run_outputs_by_config,
            ordered_configs=ordered_configs,
            run_id=run_id,
            mode=mode,
            tolerance=args.tolerance,
            start_iso=start_iso,
            manifest_path=args.manifest,
            git_head=git_head,
            active_model=active_model,
            base_url=base_url,
            budget_guard=budget_guard,
            unit_store=unit_store,
            authorized_ceiling_usd=args.budget_ceiling,
            unpriced_cost=args.unpriced_cost,
        )

        # Hard spending ceiling safety check
        current_cumulative_cost = budget_guard.current_cumulative_cost()
        if current_cumulative_cost >= budget_guard.hard_stop_threshold_usd:
            logger.critical(
                "SPENDING CEILING REACHED: Cumulative cost has reached $%.2f USD (threshold: $%.2f USD, ceiling: $%.2f USD). "
                "Halting further inference to protect authorized budget.",
                current_cumulative_cost,
                budget_guard.hard_stop_threshold_usd,
                budget_guard.authorized_ceiling_usd,
            )
            break

    # Find common successfully evaluated cases across all executed configurations
    common_case_ids: set[str] | None = None
    if len(ordered_configs) > 1:
        success_sets = []
        for cfg in ordered_configs:
            ro = run_outputs_by_config[cfg.upper()]
            s_set = {cid for cid, st in ro.statuses_by_case.items() if st in ("success", "completed")}
            success_sets.append(s_set)
        if success_sets:
            common_case_ids = set.intersection(*success_sets)
            logger.info("Identified %d common successfully evaluated cases across configurations.", len(common_case_ids))

    # Compute metrics per configuration
    for cfg in ordered_configs:
        cfg_upper = cfg.upper()
        run_output = run_outputs_by_config[cfg_upper]

        # Filter manifest cases for metrics computation
        eval_cases = manifest.cases
        if selected_case_ids:
            eval_cases = [c for c in eval_cases if c.case_id.upper() in selected_case_ids]

        metrics, details = compute_configuration_metrics(
            configuration=cfg_upper,
            manifest_cases=eval_cases,
            predictions_by_case=run_output.predictions_by_case,
            statuses_by_case=run_output.statuses_by_case,
            durations_by_case=run_output.durations_by_case,
            provenance_by_case=run_output.provenance_by_case,
            cost_usd=run_output.cost_usd,
            tolerance_lines=args.tolerance,
            config_c_baseline=config_c_baseline if cfg_upper == "D" else None,
            common_case_ids=common_case_ids,
        )

        if cfg_upper == "C":
            config_c_baseline = metrics

        metrics_by_config[cfg_upper] = metrics
        details_by_config[cfg_upper] = details

    # 5. Output Summary Table
    print("\n" + "=" * 90)
    print("AI CODE AUDITOR — BENCHMARK EVALUATION SUMMARY")
    print("=" * 90)
    print(
        f"{'Config':<10} | {'Cases':<6} | {'TP':<4} | {'Conf FP':<7} | {'Unadj':<5} | {'FN':<4} | {'Clean FPR':<12} | {'Recall':<8} | {'Status'}"
    )
    print("-" * 90)
    for cfg, m in sorted(metrics_by_config.items()):
        rec_str = f"{m.recall * 100:.2f}%" if m.recall is not None else "N/A"
        if m.clean_case_fpr_status == "unavailable_mock":
            clean_fpr_str = "N/A (mock)"
        elif m.clean_case_false_positive_rate is not None:
            tag = "real" if (not m.is_mock_evaluation and cfg != "A") else "det"
            clean_fpr_str = f"{m.clean_case_false_positive_rate * 100:.2f}% ({tag})"
        else:
            clean_fpr_str = "N/A"
        status_str = f"{m.failed_runs_count}F/{m.partial_runs_count}P" if (m.failed_runs_count or m.partial_runs_count) else "OK"
        print(
            f"Config {cfg:<3} | {m.total_cases_evaluated:<6} | {m.true_positives:<4} | {m.confirmed_false_positives:<7} | {m.unadjudicated_predictions:<5} | {m.false_negatives:<4} | {clean_fpr_str:<12} | {rec_str:<8} | {status_str}"
        )
    print("=" * 90 + "\n")

    # 6. Generate Final Artifacts
    is_complete_benchmark, benchmark_status, incomplete_reasons = _generate_and_persist_summary_artifacts(
        output_dir=output_dir,
        manifest=manifest,
        metrics_by_config=metrics_by_config,
        details_by_config=details_by_config,
        run_outputs_by_config=run_outputs_by_config,
        ordered_configs=ordered_configs,
        run_id=run_id,
        mode=mode,
        tolerance=args.tolerance,
        start_iso=start_iso,
        manifest_path=args.manifest,
        git_head=git_head,
        active_model=active_model,
        base_url=base_url,
        budget_guard=budget_guard,
        unit_store=unit_store,
        authorized_ceiling_usd=args.budget_ceiling,
        unpriced_cost=args.unpriced_cost,
    )

    # Only update Project Documents comparison report if running offline on default baseline data/results
    if mode == "offline" and output_dir.resolve() == (REPO_ROOT / "data" / "results").resolve():
        report_gen = EvaluationReportGenerator(
            manifest=manifest,
            metrics_by_config=metrics_by_config,
            details_by_config=details_by_config,
            run_metadata={"run_id": run_id, "mode": mode, "tolerance": args.tolerance},
        )
        report_gen.generate_markdown_report(REPO_ROOT / "Project Documents" / "reports" / "evaluation_comparison_report.md")

    logger.info("Generated JSON artifact: %s", output_dir / "evaluation_summary.json")
    logger.info("Generated CSV artifact:  %s", output_dir / "evaluation_summary.csv")
    logger.info("Generated Markdown report: %s", output_dir / "evaluation_report.md")
    logger.info("Generated Comparison report: %s", output_dir / "evaluation_comparison_report.md")
    logger.info("Generated Run Metadata:   %s", output_dir / "run_metadata.json")
    logger.info("Generated Cost Summary:   %s", output_dir / "cost_summary.json")

    # Prominent display of financial warnings (uncertain spend, unclosed reservations)
    if budget_guard and (budget_guard.has_uncertain_expenditure() or budget_guard.active_reservations_usd > 0.0):
        print("\n" + "*" * 90)
        print("FINANCIAL AUDIT NOTICE / WARNINGS:")
        if budget_guard.has_uncertain_expenditure():
            print(f"  - [retained_uncertain_expenditure] Retained uncertain expenditure from ambiguous outcomes: ${budget_guard.total_uncertain_usd:.4f} USD")
        if budget_guard.active_reservations_usd > 0.0:
            print(f"  - [active_unclosed_reservations] Active unclosed reservations: ${budget_guard.active_reservations_usd:.4f} USD")
        print("*" * 90 + "\n")

    if not is_complete_benchmark:
        logger.warning(
            "BENCHMARK STATUS: %s. %d unresolved issues detected. "
            "Returning non-success exit code to prevent incomplete run from appearing successful.",
            benchmark_status,
            len(incomplete_reasons),
        )
        print("\n" + "!" * 90)
        print(f"BENCHMARK STATUS: {benchmark_status} (NON-SUCCESS EXIT)")
        print(f"Detected {len(incomplete_reasons)} incomplete/unresolved issues:")
        for issue in incomplete_reasons[:5]:
            print(f"  - {issue}")
        if len(incomplete_reasons) > 5:
            print(f"  ... and {len(incomplete_reasons) - 5} more.")
        print("!" * 90 + "\n")
        return 1

    logger.info("Evaluation completed successfully. Benchmark status: COMPLETED.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

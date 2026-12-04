#!/usr/bin/env python3
"""Generate Week 11-12 extended evaluation metrics (zero API cost) from official benchmark artifacts."""

from __future__ import annotations

import argparse
import json
import math
import random
import re
import statistics
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))
sys.path.insert(0, str(REPO_ROOT / "src"))

from auditor.evaluation.manifest import ManifestCase, load_benchmark_manifest  # noqa: E402
from auditor.evaluation.metrics import ConfigurationMetrics, compute_configuration_metrics  # noqa: E402
from auditor.models.finding import PredictedFinding  # noqa: E402

OFFICIAL_RUN_DIR = REPO_ROOT / "data" / "results" / "full_benchmark_100_live_official_20261114_1420"
REPEAT_RUN_DIR = REPO_ROOT / "data" / "results" / "full_benchmark_100_live_luna_20261201_193102"
DEFAULT_MANIFEST = REPO_ROOT / "data" / "benchmark_manifest.json"

PILOT_EXPOSED_CASE_IDS = frozenset({
    "CAND-0001", "CAND-0002", "CAND-0006", "CAND-0007", "CAND-0008", "CAND-0009",
    "CAND-0014", "CAND-0015", "CAND-0017", "CAND-0019", "CAND-0020", "CAND-0021",
    "CAND-0025", "CAND-0026", "CAND-0027", "CAND-0031", "CAND-0032", "CAND-0033",
    *(f"CTRL-{i:04d}" for i in range(1, 19)),
})


def _percentile(sorted_vals: list[float], pct: float) -> float:
    if not sorted_vals:
        return 0.0
    if len(sorted_vals) == 1:
        return sorted_vals[0]
    pos = (pct / 100.0) * (len(sorted_vals) - 1)
    lo = int(math.floor(pos))
    hi = int(math.ceil(pos))
    if lo == hi:
        return sorted_vals[lo]
    return sorted_vals[lo] + (pos - lo) * (sorted_vals[hi] - sorted_vals[lo])


def _load_checkpoint(path: Path) -> dict[str, Any]:
    data = json.loads(path.read_text(encoding="utf-8"))
    preds: dict[str, list[PredictedFinding]] = {
        cid: [PredictedFinding(**item) for item in items]
        for cid, items in data.get("predictions_by_case", {}).items()
    }
    return {
        "configuration": data["configuration"],
        "run_id": data["run_id"],
        "predictions_by_case": preds,
        "statuses_by_case": data.get("statuses_by_case", {}),
        "durations_by_case": data.get("durations_by_case", {}),
        "provenance_by_case": data.get("provenance_by_case", {}),
        "cost_usd": data.get("cost_usd"),
    }


def _wilson_ci95(k: int, n: int) -> tuple[float, float] | None:
    """Compute a 95% Wilson score interval (in percent, rounded to 2 decimals)."""
    if n <= 0:
        return None
    z = 1.959963984540054
    z2 = z * z
    p = k / n
    denom = 1.0 + z2 / n
    center = (p + z2 / (2.0 * n)) / denom
    half = (z * math.sqrt((p * (1.0 - p) + z2 / (4.0 * n)) / n)) / denom
    lo = max(0.0, (center - half) * 100.0)
    hi = min(100.0, (center + half) * 100.0)
    return round(lo, 2), round(hi, 2)


def _metrics_summary(m: ConfigurationMetrics) -> dict[str, Any]:
    recall_n = m.true_positives + m.false_negatives
    prec_n = m.true_positives + m.false_positives
    recall_ci = _wilson_ci95(m.true_positives, recall_n)
    prec_ci = _wilson_ci95(m.true_positives, prec_n)
    return {
        "cases": m.total_cases_evaluated,
        "buggy_cases": m.buggy_cases_evaluated,
        "clean_cases": m.clean_cases_evaluated,
        "ground_truth_defects": m.total_ground_truth_defects,
        "tp": m.true_positives,
        "fp": m.false_positives,
        "fn": m.false_negatives,
        "recall_n": recall_n,
        "recall_pct": round((m.recall or 0.0) * 100.0, 2) if m.recall is not None else None,
        "recall_ci95_low_pct": recall_ci[0] if recall_ci else None,
        "recall_ci95_high_pct": recall_ci[1] if recall_ci else None,
        "naive_precision_n": prec_n,
        "naive_precision_pct": round((m.precision or 0.0) * 100.0, 2) if m.precision is not None else None,
        "naive_precision_ci95_low_pct": prec_ci[0] if prec_ci else None,
        "naive_precision_ci95_high_pct": prec_ci[1] if prec_ci else None,
        "naive_f1_pct": round((m.f1_score or 0.0) * 100.0, 2) if m.f1_score is not None else None,
        "clean_fpr_pct": (
            round(m.clean_case_false_positive_rate * 100.0, 2)
            if m.clean_case_false_positive_rate is not None
            else None
        ),
    }


def _compute_latency_efficiency(
    cases: list[ManifestCase],
    ckpt: dict[str, Any],
) -> dict[str, Any]:
    durations: list[float] = []
    prompt_tokens: list[int] = []
    completion_tokens: list[int] = []
    costs: list[float] = []

    dur_map = ckpt["durations_by_case"]
    prov_map = ckpt["provenance_by_case"]

    for c in cases:
        cid = c.case_id
        prov = prov_map.get(cid, {})
        dur = dur_map.get(cid)
        if dur is None:
            dur = prov.get("duration_seconds")
        if dur is not None:
            durations.append(float(dur))

        tokens = prov.get("tokens") or {}
        prompt_tokens.append(int(tokens.get("prompt", 0)))
        completion_tokens.append(int(tokens.get("completion", 0)))
        costs.append(float(prov.get("cost_usd", 0.0) or 0.0))

    d_sorted = sorted(durations)
    n = len(cases) or 1
    return {
        "cases_measured": len(d_sorted),
        "mean_latency_s": round(statistics.mean(d_sorted), 3) if d_sorted else 0.0,
        "median_latency_p50_s": round(statistics.median(d_sorted), 3) if d_sorted else 0.0,
        "p95_latency_s": round(_percentile(d_sorted, 95.0), 3) if d_sorted else 0.0,
        "min_latency_s": round(d_sorted[0], 3) if d_sorted else 0.0,
        "max_latency_s": round(d_sorted[-1], 3) if d_sorted else 0.0,
        "mean_prompt_tokens_per_case": round(sum(prompt_tokens) / n, 1),
        "mean_completion_tokens_per_case": round(sum(completion_tokens) / n, 1),
        "mean_cost_usd_per_case": round(sum(costs) / n, 6),
        "total_cost_usd": round(sum(costs), 6),
    }


def _synthetic_family_id(case: ManifestCase) -> str:
    """Extract canonical paired fixture family stem from synthetic target_file."""
    stem = Path(case.target_file).stem if case.target_file else case.case_id.lower()
    return re.sub(r"^(cand|ctrl)_\d+_", "", stem)


def _assign_grouped_subset_split(
    cases: list[ManifestCase],
    seed: int = 20261130,
) -> dict[str, Any]:
    """Deterministically build a balanced, leak-free 30/70 grouped post-hoc split (Subset 30 & Subset 70).

    - Real upstream cases (18 buggy across 15 repositories) are grouped intact by repository.
    - Synthetic paired buggy/clean cases (32 pairs = 64 cases) are grouped intact by fixture family stem
      so each buggy fixture and its paired clean control stay in the same subset.
    - Unpaired clean controls (CTRL-0001..CTRL-0018) are stratified by category into Subset 30 / Subset 70
      to keep 50/50 buggy/clean balance across Subset 30 (15+15=30) and Subset 70 (35+35=70).
    """
    rng = random.Random(seed)
    synthetic_repos = {"local/buggy-cases", "local/clean-controls"}

    upstream_by_repo: dict[str, list[ManifestCase]] = {}
    paired_by_family: dict[str, list[ManifestCase]] = {}
    unpaired_clean: list[ManifestCase] = []

    for c in cases:
        if c.repository not in synthetic_repos:
            upstream_by_repo.setdefault(c.repository, []).append(c)
        else:
            fam = _synthetic_family_id(c)
            paired_by_family.setdefault(fam, []).append(c)

    # Separate true paired synthetic families (1 buggy + 1 clean) from unpaired clean controls
    paired_families: dict[str, list[ManifestCase]] = {}
    for fam, group in paired_by_family.items():
        if len(group) == 2 and any(x.is_buggy for x in group) and any(not x.is_buggy for x in group):
            paired_families[fam] = group
        else:
            unpaired_clean.extend(group)

    # 1. Assign real upstream repos deterministically (target 5 buggy cases in Subset 30, 13 in Subset 70)
    repo_names = sorted(upstream_by_repo.keys())
    rng.shuffle(repo_names)
    subset_30_cases: list[ManifestCase] = []
    subset_70_cases: list[ManifestCase] = []
    subset_30_upstream_repos: list[str] = []
    subset_70_upstream_repos: list[str] = []
    subset_30_upstream_buggy = 0
    for rname in repo_names:
        grp = upstream_by_repo[rname]
        if subset_30_upstream_buggy + len(grp) <= 5:
            subset_30_cases.extend(grp)
            subset_30_upstream_repos.append(rname)
            subset_30_upstream_buggy += len(grp)
        else:
            subset_70_cases.extend(grp)
            subset_70_upstream_repos.append(rname)

    # 2. Assign paired synthetic families intact (target 10 pairs = 10 buggy + 10 clean in Subset 30)
    fam_names = sorted(paired_families.keys())
    rng.shuffle(fam_names)
    subset_30_fam_count = 15 - subset_30_upstream_buggy
    subset_30_families: list[str] = []
    subset_70_families: list[str] = []
    for fam in fam_names:
        grp = paired_families[fam]
        if len(subset_30_families) < subset_30_fam_count:
            subset_30_cases.extend(grp)
            subset_30_families.append(fam)
        else:
            subset_70_cases.extend(grp)
            subset_70_families.append(fam)

    # 3. Assign remaining unpaired clean controls so Subset 30 reaches 15 clean (total 30) & Subset 70 reaches 35 clean (total 70)
    unpaired_clean.sort(key=lambda c: (c.category_id, c.case_id))
    rng.shuffle(unpaired_clean)
    subset_30_clean_needed = 15 - sum(1 for c in subset_30_cases if not c.is_buggy)
    subset_30_cases.extend(unpaired_clean[:subset_30_clean_needed])
    subset_70_cases.extend(unpaired_clean[subset_30_clean_needed:])

    # Strict zero-leakage and balance assertions
    assert set(subset_30_upstream_repos) & set(subset_70_upstream_repos) == set(), "Upstream repo leakage!"
    assert set(subset_30_families) & set(subset_70_families) == set(), "Synthetic fixture family leakage!"
    assert {c.case_id for c in subset_30_cases} & {c.case_id for c in subset_70_cases} == set(), "Case ID overlap!"
    assert len(subset_30_cases) + len(subset_70_cases) == len(cases), "Split lost or duplicated cases!"

    return {
        "subset_30_cases": subset_30_cases,
        "subset_70_cases": subset_70_cases,
        "subset_30_upstream_repos": sorted(subset_30_upstream_repos),
        "subset_70_upstream_repos": sorted(subset_70_upstream_repos),
        "subset_30_synthetic_families": sorted(subset_30_families),
        "subset_70_synthetic_families": sorted(subset_70_families),
    }


def _eval_subset(
    cfg: str,
    subset_cases: list[ManifestCase],
    ckpt: dict[str, Any],
) -> dict[str, Any]:
    m, _ = compute_configuration_metrics(
        configuration=cfg,
        manifest_cases=subset_cases,
        predictions_by_case=ckpt["predictions_by_case"],
        statuses_by_case=ckpt["statuses_by_case"],
        durations_by_case=ckpt["durations_by_case"],
        provenance_by_case=ckpt["provenance_by_case"],
        cost_usd=ckpt["cost_usd"],
        tolerance_lines=10,
    )
    return _metrics_summary(m)


def _finding_signature(finding: PredictedFinding) -> tuple[str, int, int, str, str, str]:
    return (
        finding.file_path or "",
        finding.start_line or 0,
        finding.end_line or 0,
        finding.primary_cwe or "",
        finding.tool_name or "",
        finding.detection_layer or "",
    )


def _compute_repeat_run_comparison(
    cases: list[ManifestCase],
    real_upstream_cases: list[ManifestCase],
    synthetic_cases: list[ManifestCase],
    official_ckpts: dict[str, dict[str, Any]],
    repeat_run_dir: Path,
) -> dict[str, Any]:
    configs = ("A", "B", "C", "D")
    rep_ckpts = {
        cfg: _load_checkpoint(repeat_run_dir / f"checkpoint_config_{cfg.lower()}.json")
        for cfg in configs
    }

    token_summary_path = repeat_run_dir / "token_log_summary.json"
    token_summary = (
        json.loads(token_summary_path.read_text(encoding="utf-8"))
        if token_summary_path.exists()
        else None
    )
    meta_path = repeat_run_dir / "run_metadata.json"
    meta = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.exists() else {}

    observed_models: set[str] = set()
    if token_summary:
        for cfg_stats in token_summary.get("messages_per_config", {}).values():
            observed_models.update(cfg_stats.get("response_models", {}).keys())

    per_config: dict[str, Any] = {}
    for cfg in configs:
        off_ckpt = official_ckpts[cfg]
        rep_ckpt = rep_ckpts[cfg]

        _, off_per_case = compute_configuration_metrics(
            configuration=cfg,
            manifest_cases=cases,
            predictions_by_case=off_ckpt["predictions_by_case"],
            statuses_by_case=off_ckpt["statuses_by_case"],
            durations_by_case=off_ckpt["durations_by_case"],
            provenance_by_case=off_ckpt["provenance_by_case"],
            cost_usd=off_ckpt["cost_usd"],
            tolerance_lines=10,
        )
        _, rep_per_case = compute_configuration_metrics(
            configuration=cfg,
            manifest_cases=cases,
            predictions_by_case=rep_ckpt["predictions_by_case"],
            statuses_by_case=rep_ckpt["statuses_by_case"],
            durations_by_case=rep_ckpt["durations_by_case"],
            provenance_by_case=rep_ckpt["provenance_by_case"],
            cost_usd=rep_ckpt["cost_usd"],
            tolerance_lines=10,
        )

        statuses = rep_ckpt["statuses_by_case"]
        provs = rep_ckpt["provenance_by_case"]
        non_ok_cases = sum(1 for v in statuses.values() if str(v).lower() not in ("ok", "success"))
        truncated_cases = sum(1 for p in provs.values() if p.get("truncated") or p.get("truncation_detected"))
        fallback_cases = sum(1 for p in provs.values() if p.get("fallback_to_static") or p.get("static_only_fallback"))

        off_by_cid = {r.case_id: r for r in off_per_case}
        rep_by_cid = {r.case_id: r for r in rep_per_case}
        exact_set = 0
        off_tp_to_rep_fn = 0
        off_fn_to_rep_tp = 0
        fp_diff_cases = 0
        clean_fp_flips = 0
        for case in cases:
            cid = case.case_id
            oset = sorted(_finding_signature(f) for f in off_ckpt["predictions_by_case"].get(cid, []))
            rset = sorted(_finding_signature(f) for f in rep_ckpt["predictions_by_case"].get(cid, []))
            if oset == rset:
                exact_set += 1
            orow = off_by_cid[cid]
            rrow = rep_by_cid[cid]
            if orow.true_positives > rrow.true_positives:
                off_tp_to_rep_fn += orow.true_positives - rrow.true_positives
            elif rrow.true_positives > orow.true_positives:
                off_fn_to_rep_tp += rrow.true_positives - orow.true_positives
            if orow.false_positives != rrow.false_positives:
                fp_diff_cases += 1
            if (not case.is_buggy) and ((orow.false_positives > 0) != (rrow.false_positives > 0)):
                clean_fp_flips += 1

        per_config[cfg] = {
            "run_id": rep_ckpt["run_id"],
            "overall": _eval_subset(cfg, cases, rep_ckpt),
            "real_upstream": _eval_subset(cfg, real_upstream_cases, rep_ckpt),
            "synthetic_fixtures": _eval_subset(cfg, synthetic_cases, rep_ckpt),
            "integrity": {
                "non_ok_cases": non_ok_cases,
                "truncated_cases": truncated_cases,
                "fallback_cases": fallback_cases,
            },
            "agreement_vs_official": {
                "exact_finding_set_cases": exact_set,
                "official_tp_to_repeat_fn": off_tp_to_rep_fn,
                "official_fn_to_repeat_tp": off_fn_to_rep_tp,
                "fp_count_diff_cases": fp_diff_cases,
                "clean_control_fp_flips": clean_fp_flips,
            },
        }

    return {
        "run_dir": str(repeat_run_dir),
        "run_id": meta.get("run_id", rep_ckpts["D"]["run_id"]),
        "config_a_run_id": rep_ckpts["A"]["run_id"],
        "gateway": token_summary.get("gateway", "localhost:20128") if token_summary else "localhost:20128",
        "requested_model": meta.get("model_id", "cx/gpt-6-luna"),
        "observed_response_model": ", ".join(sorted(observed_models)) if observed_models else "gpt-6-luna",
        "utc_window": token_summary.get("time_window_utc") if token_summary else None,
        "utc7_window": token_summary.get("time_window_utc_plus_7") if token_summary else None,
        "token_log_summary": token_summary,
        "caveat": (
            "Repeat run used the identical model ID (cx/gpt-6-luna) on a different local router "
            "(localhost:20128 vs. official https://ninerouter-ggmo.onrender.com), and each run is a single pass "
            "(N=1). Differences reflect run-to-run variance, router/upstream behavior, and run date. Overlapping "
            "95% Wilson CIs indicate neither run or configuration is shown better where intervals overlap: on "
            "the 36 real upstream + control cases no LLM config beats Config A outside 95% CIs, and Config D "
            "does not beat Config B outside 95% CIs anywhere."
        ),
        "configs": per_config,
    }


def generate_extended_metrics(
    run_dir: Path,
    manifest_path: Path,
    repeat_run_dir: Path | None = None,
) -> dict[str, Any]:
    manifest = load_benchmark_manifest(manifest_path)
    cases = list(manifest.cases)

    configs = ["A", "B", "C", "D"]
    ckpts = {
        cfg: _load_checkpoint(run_dir / f"checkpoint_config_{cfg.lower()}.json")
        for cfg in configs
    }

    overall = {cfg: _eval_subset(cfg, cases, ckpts[cfg]) for cfg in configs}
    latency_efficiency = {cfg: _compute_latency_efficiency(cases, ckpts[cfg]) for cfg in configs}

    # Per-category breakdown on buggy cases (Categories 1-6)
    buggy_cases = [c for c in cases if c.is_buggy]
    categories = sorted({c.category_id for c in buggy_cases})
    per_category: dict[str, dict[str, Any]] = {}
    for cat_id in categories:
        cat_cases = [c for c in buggy_cases if c.category_id == cat_id]
        per_category[str(cat_id)] = {
            cfg: _eval_subset(cfg, cat_cases, ckpts[cfg])
            for cfg in configs
        }

    # Single-file vs Cross-file breakdown on defective cases
    single_file_cases = [c for c in buggy_cases if len(c.contextual_files) == 0]
    cross_file_cases = [c for c in buggy_cases if len(c.contextual_files) > 0]
    single_vs_cross = {
        "single_file": {
            "case_count": len(single_file_cases),
            "C": _eval_subset("C", single_file_cases, ckpts["C"]),
            "D": _eval_subset("D", single_file_cases, ckpts["D"]),
        },
        "cross_file": {
            "case_count": len(cross_file_cases),
            "C": _eval_subset("C", cross_file_cases, ckpts["C"]),
            "D": _eval_subset("D", cross_file_cases, ckpts["D"]),
        },
    }

    # Grouped 30/70 post-hoc stratified breakdown (upstream repos grouped by repo; synthetic pairs grouped by family)
    split_info = _assign_grouped_subset_split(cases, seed=20261130)
    subset_30_cases = split_info["subset_30_cases"]
    subset_70_cases = split_info["subset_70_cases"]
    subset_split = {
        "seed": 20261130,
        "grouping_policy": (
            "Real upstream cases grouped by repository; paired synthetic buggy/clean fixtures "
            "(CAND-0003..CAND-0050 and CTRL-0019..CTRL-0050) grouped by fixture family stem; "
            "unpaired clean controls (CTRL-0001..CTRL-0018) allocated to maintain 50/50 class balance."
        ),
        "post_hoc_note": (
            "All configurations were run on all 100 cases before the split, so this is a post-hoc "
            "stratified breakdown and not a held-out evaluation."
        ),
        "subset_30_case_count": len(subset_30_cases),
        "subset_30_buggy_count": sum(1 for c in subset_30_cases if c.is_buggy),
        "subset_30_clean_count": sum(1 for c in subset_30_cases if not c.is_buggy),
        "subset_70_case_count": len(subset_70_cases),
        "subset_70_buggy_count": sum(1 for c in subset_70_cases if c.is_buggy),
        "subset_70_clean_count": sum(1 for c in subset_70_cases if not c.is_buggy),
        "subset_30_repositories": split_info["subset_30_upstream_repos"],
        "subset_70_repositories": split_info["subset_70_upstream_repos"],
        "subset_30_synthetic_families": split_info["subset_30_synthetic_families"],
        "subset_70_synthetic_families": split_info["subset_70_synthetic_families"],
        "subset_30_metrics": {cfg: _eval_subset(cfg, subset_30_cases, ckpts[cfg]) for cfg in configs},
        "subset_70_metrics": {cfg: _eval_subset(cfg, subset_70_cases, ckpts[cfg]) for cfg in configs},
    }

    real_upstream_cases = [c for c in cases if c.case_id in PILOT_EXPOSED_CASE_IDS]
    synthetic_cases = [c for c in cases if c.case_id not in PILOT_EXPOSED_CASE_IDS]
    real_vs_synthetic_split = {
        "confounding_note": (
            "Confounding & exposure caveat: Every case in the 36-case real upstream + unpaired-control "
            "subset appeared in completed pilot runs, whereas all 64 paired synthetic fixtures were not in "
            "any completed pilot (A/B were seen in an aborted full run on 2026-11-13) and were authored "
            "after the pilots (2026-10-24, commit 64c1a5d). Because pilot exposure is completely confounded "
            "with real-upstream vs. synthetic origin, this split cannot separate tuning from case difficulty."
        ),
        "summary_sentence": (
            "Almost all of the LLM gain comes from the synthetic fixtures (31 of 32 defects found by "
            "Configs B, C, and D), whereas on the 36 real upstream + control cases Configs B, C, and D are "
            "within 1-2 TPs of Config A and of each other (TP = 3, 2, 4, 3 for A, B, C, D)."
        ),
        "real_upstream": {
            "label": "Real upstream + unpaired clean controls (pilot-exposed)",
            "case_count": len(real_upstream_cases),
            "buggy_count": sum(1 for c in real_upstream_cases if c.is_buggy),
            "clean_count": sum(1 for c in real_upstream_cases if not c.is_buggy),
            "metrics": {cfg: _eval_subset(cfg, real_upstream_cases, ckpts[cfg]) for cfg in configs},
        },
        "synthetic_fixtures": {
            "label": "Synthetic paired fixtures (not in any completed pilot; A/B seen in aborted 2026-11-13 run)",
            "case_count": len(synthetic_cases),
            "buggy_count": sum(1 for c in synthetic_cases if c.is_buggy),
            "clean_count": sum(1 for c in synthetic_cases if not c.is_buggy),
            "metrics": {cfg: _eval_subset(cfg, synthetic_cases, ckpts[cfg]) for cfg in configs},
        },
    }

    payload = {
        "run_dir": str(run_dir),
        "manifest_path": str(manifest_path),
        "overall": overall,
        "staleness_note": (
            "Staleness note: Current code differs from the at-run snapshot (snapshot_20261114_official, "
            "2026-11-14T07:15:09Z) that produced eval-run-a553c204 and eval-run-d0372ce4 in three files "
            "on/near the benchmark path: tools/evaluate_configs.py (post-run 4-dimension completeness reporting), "
            "src/auditor/evaluation/budget_guard.py (orphaned-dispatch recovery helpers), and CI-only "
            "src/auditor/llm/adapter.py (not called by EvaluationRunner). All 32 other benchmark-path "
            "inference, static-analysis, matching, and metrics files are byte-identical."
        ),
        "optimism_limitation_note": (
            "Optimism & tuning limitation: Between earlier runs on these cases and the official 100-case "
            "evaluation, both code changes and dataset changes occurred. Code changes: raising "
            "max_completion_tokens from 16,384 to 32,768 for Config C and Config D after observing truncation "
            "on CAND-0001/CAND-0002/CAND-0006 in live_20261113_1805, and wiring tokenizer-backed token "
            "counting into SourceChunker/RepositoryContextRetriever (64c1a5d/ffbbe76/360dab6). Dataset changes: "
            "Phase 3A replaced CAND-0003 (cookiecutter/generate.py:85) with CAND-0006 (scrapy/utils/datatypes.py) "
            "for CWE/domain fit and missing binaryornot; 2026-10-23 (0cae2d8) added 18 clean controls; "
            "2026-10-24 (64c1a5d) expanded the manifest from 36 to 100 cases (64 synthetic fixtures); "
            "2026-10-24 (ffbbe76) normalized impact=None on 27 synthetic defects and added synthetic/provenance "
            "fields; 2026-10-24 (360dab6) added source_type/fixture_path/provenance metadata. Undocumented "
            "history (UNKNOWN items): the pre-ledger $5.75 historical spend baseline and the 58 empty "
            "full_benchmark_100_live_eval-run-* directories prior to snapshot_20261114_official have no "
            "per-run logs or checkpoints, so tuning optimism on these 100 cases cannot be ruled out."
        ),
        "latency_and_efficiency": latency_efficiency,
        "per_category_buggy": per_category,
        "single_vs_cross_file": single_vs_cross,
        "real_vs_synthetic_split": real_vs_synthetic_split,
        "grouped_subset_split": subset_split,
        "methodological_note": (
            "Per-config run provenance: Config A checkpoint records run_id eval-run-a553c204 "
            "(2026-11-14T07:26:27Z, deterministic Ruff 0.16.10 + Semgrep CE 1.180.0, reused across resume and "
            "identical under eval-run-d0372ce4); Configs B, C, and D ran under eval-run-d0372ce4 "
            "(2026-11-14T08:56:57Z to 09:47:30Z); final reconciliation metadata records eval-run-3d91bf36 "
            "(2026-11-14T12:00:34Z). The official evaluation is a single pass (N=1) across 100 cases "
            "(400 configuration-case evaluations); three-pass repeated variance runs are deferred to preserve "
            "API budget governance. CI Config D reviews PR diffs (plus AST context), whereas benchmark Config D "
            "reviewed whole target files, so benchmark metrics do not directly describe CI behavior."
        ),
    }

    if repeat_run_dir is not None and (repeat_run_dir / "checkpoint_config_d.json").exists():
        payload["repeat_run_2026_12_02"] = _compute_repeat_run_comparison(
            cases=cases,
            real_upstream_cases=real_upstream_cases,
            synthetic_cases=synthetic_cases,
            official_ckpts=ckpts,
            repeat_run_dir=repeat_run_dir,
        )

    (run_dir / "extended_metrics.json").write_text(
        json.dumps(payload, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    (run_dir / "extended_metrics_report.md").write_text(
        _render_markdown(payload),
        encoding="utf-8",
    )
    return payload


def _fmt_pct(val: float | None) -> str:
    return f"{val:.2f}%" if val is not None else "N/A"


def _fmt_rate_ci(pct: float | None, n: int, lo: float | None, hi: float | None) -> str:
    if pct is None or lo is None or hi is None or n <= 0:
        return "N/A"
    return f"{pct:.2f}% (n={n}, 95% CI [{lo:.2f}%, {hi:.2f}%])"


def _render_markdown(data: dict[str, Any]) -> str:
    lines: list[str] = [
        "# Week 11–12 Extended Benchmark Metrics Report",
        "",
        "Derived directly from `checkpoint_config_{a,b,c,d}.json` and `data/benchmark_manifest.json` (zero additional API calls). Intervals are 95% Wilson score confidence intervals.",
        "",
        "## 1. Overall Verification Totals (100 Cases)",
        "",
        "| Config | TP | FP | FN | Recall (n, 95% Wilson CI) | Naive Precision (n, 95% Wilson CI) | Naive F1 | Clean FPR |",
        "| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |",
    ]
    for cfg, s in data["overall"].items():
        rec = _fmt_rate_ci(s["recall_pct"], s["recall_n"], s["recall_ci95_low_pct"], s["recall_ci95_high_pct"])
        prec = _fmt_rate_ci(
            s["naive_precision_pct"],
            s["naive_precision_n"],
            s["naive_precision_ci95_low_pct"],
            s["naive_precision_ci95_high_pct"],
        )
        lines.append(
            f"| Config {cfg} | {s['tp']} | {s['fp']} | {s['fn']} | {rec} | "
            f"{prec} | {_fmt_pct(s['naive_f1_pct'])} | {_fmt_pct(s['clean_fpr_pct'])} |"
        )
    lines.extend([
        "",
        f"> **{data['staleness_note']}**",
        "",
        f"> **{data['optimism_limitation_note']}**",
    ])

    lines.extend([
        "",
        "## 2. Latency & Token Efficiency Distribution (100 Cases)",
        "",
        "| Config | Mean (s) | Median P50 (s) | P95 (s) | Min (s) | Max (s) | Mean Prompt Tok | Mean Compl Tok | Mean Cost/Case |",
        "| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |",
    ])
    for cfg, lat in data["latency_and_efficiency"].items():
        lines.append(
            f"| Config {cfg} | {lat['mean_latency_s']:.3f} | {lat['median_latency_p50_s']:.3f} | "
            f"{lat['p95_latency_s']:.3f} | {lat['min_latency_s']:.3f} | {lat['max_latency_s']:.3f} | "
            f"{lat['mean_prompt_tokens_per_case']:.1f} | {lat['mean_completion_tokens_per_case']:.1f} | "
            f"${lat['mean_cost_usd_per_case']:.6f} |"
        )

    lines.extend([
        "",
        "## 3. Per-Category Breakdown (Defective Cases, Categories 1–6)",
        "",
        "| Category | Config | Cases | GT Defects | TP | Naive FP | FN | Recall | Naive Precision | Naive F1 |",
        "| :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |",
    ])
    for cat_id, cfg_map in data["per_category_buggy"].items():
        for cfg, s in cfg_map.items():
            rec = _fmt_rate_ci(s["recall_pct"], s["recall_n"], s["recall_ci95_low_pct"], s["recall_ci95_high_pct"])
            prec = _fmt_rate_ci(
                s["naive_precision_pct"],
                s["naive_precision_n"],
                s["naive_precision_ci95_low_pct"],
                s["naive_precision_ci95_high_pct"],
            )
            lines.append(
                f"| Cat {cat_id} | {cfg} | {s['cases']} | {s['ground_truth_defects']} | {s['tp']} | "
                f"{s['fp']} | {s['fn']} | {rec} | {prec} | "
                f"{_fmt_pct(s['naive_f1_pct'])} |"
            )

    lines.extend([
        "",
        "## 4. Single-File vs Cross-File Breakdown (Config C vs Config D)",
        "",
        "| Scope | Cases | Config | TP | Naive FP | FN | Recall (n, 95% Wilson CI) | Naive Precision (n, 95% Wilson CI) | Naive F1 |",
        "| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |",
    ])
    for scope_key, label in [("single_file", "Single-File (contextual_files == 0)"), ("cross_file", "Cross-File (contextual_files > 0)")]:
        scope = data["single_vs_cross_file"][scope_key]
        for cfg in ("C", "D"):
            s = scope[cfg]
            rec = _fmt_rate_ci(s["recall_pct"], s["recall_n"], s["recall_ci95_low_pct"], s["recall_ci95_high_pct"])
            prec = _fmt_rate_ci(
                s["naive_precision_pct"],
                s["naive_precision_n"],
                s["naive_precision_ci95_low_pct"],
                s["naive_precision_ci95_high_pct"],
            )
            lines.append(
                f"| {label} | {scope['case_count']} | {cfg} | {s['tp']} | {s['fp']} | {s['fn']} | "
                f"{rec} | {prec} | {_fmt_pct(s['naive_f1_pct'])} |"
            )

    exp = data["real_vs_synthetic_split"]
    lines.extend([
        "",
        "## 5. Real Upstream vs. Synthetic Fixtures (36 vs. 64 Cases)",
        "",
        f"> **Summary:** {exp['summary_sentence']}",
        "",
        f"> **Confounding & Pilot-Exposure Caveat:** {exp['confounding_note']}",
        "",
        f"- **Real Upstream ({exp['real_upstream']['case_count']} cases):** {exp['real_upstream']['buggy_count']} upstream buggy + {exp['real_upstream']['clean_count']} clean controls *(pilot-exposed)*",
        f"- **Synthetic Fixtures ({exp['synthetic_fixtures']['case_count']} cases):** {exp['synthetic_fixtures']['buggy_count']} synthetic buggy + {exp['synthetic_fixtures']['clean_count']} paired clean controls *(not in any completed pilot; A/B were seen in an aborted full run on 2026-11-13)*",
        "",
        "| Cohort / Config | Cases | TP | FP | FN | Recall (n, 95% Wilson CI) | Naive Precision (n, 95% Wilson CI) | Naive F1 | Clean FPR |",
        "| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |",
    ])
    for cohort_label, cohort_key in [
        ("Real Upstream (36; pilot-exposed)", "real_upstream"),
        ("Synthetic Fixtures (64; not in any completed pilot; A/B aborted 2026-11-13)", "synthetic_fixtures"),
    ]:
        for cfg, s in exp[cohort_key]["metrics"].items():
            rec = _fmt_rate_ci(s["recall_pct"], s["recall_n"], s["recall_ci95_low_pct"], s["recall_ci95_high_pct"])
            prec = _fmt_rate_ci(
                s["naive_precision_pct"],
                s["naive_precision_n"],
                s["naive_precision_ci95_low_pct"],
                s["naive_precision_ci95_high_pct"],
            )
            lines.append(
                f"| {cohort_label} — Config {cfg} | {s['cases']} | {s['tp']} | {s['fp']} | {s['fn']} | "
                f"{rec} | {prec} | "
                f"{_fmt_pct(s['naive_f1_pct'])} | {_fmt_pct(s['clean_fpr_pct'])} |"
            )

    split = data["grouped_subset_split"]
    lines.extend([
        "",
        "## 6. Secondary: Grouped 30/70 Post-Hoc Stratified Breakdown (Subset 30 & Subset 70)",
        "",
        f"> **Note:** {split['post_hoc_note']}",
        "",
        f"- **Policy:** {split['grouping_policy']}",
        f"- **Subset 30:** {split['subset_30_case_count']} cases ({split['subset_30_buggy_count']} buggy, {split['subset_30_clean_count']} clean) | Upstream repos: `{', '.join(split['subset_30_repositories'])}`",
        f"- **Subset 70:** {split['subset_70_case_count']} cases ({split['subset_70_buggy_count']} buggy, {split['subset_70_clean_count']} clean) across {len(split['subset_70_repositories'])} upstream repos + {len(split['subset_70_synthetic_families'])} synthetic fixture families",
        "",
        "| Subset / Config | Cases | TP | FP | FN | Recall (n, 95% Wilson CI) | Naive Precision (n, 95% Wilson CI) | Naive F1 | Clean FPR |",
        "| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |",
    ])
    for split_label, metrics_key in [("Subset 30", "subset_30_metrics"), ("Subset 70", "subset_70_metrics")]:
        for cfg, s in split[metrics_key].items():
            rec = _fmt_rate_ci(s["recall_pct"], s["recall_n"], s["recall_ci95_low_pct"], s["recall_ci95_high_pct"])
            prec = _fmt_rate_ci(
                s["naive_precision_pct"],
                s["naive_precision_n"],
                s["naive_precision_ci95_low_pct"],
                s["naive_precision_ci95_high_pct"],
            )
            lines.append(
                f"| {split_label} — Config {cfg} | {s['cases']} | {s['tp']} | {s['fp']} | {s['fn']} | "
                f"{rec} | {prec} | "
                f"{_fmt_pct(s['naive_f1_pct'])} | {_fmt_pct(s['clean_fpr_pct'])} |"
            )

    lines.extend([
        "",
        "## 7. Methodological Note",
        "",
        data["methodological_note"],
        "",
    ])

    rep = data.get("repeat_run_2026_12_02")
    if rep:
        utc7 = rep.get("utc7_window") or {}
        tok = rep.get("token_log_summary") or {}
        msgs_total = tok.get("messages_grand_total") or {}
        cnt_tok = tok.get("count_tokens_calls") or {}
        lines.extend([
            "## 8. Repeat Run (cx/gpt-6-luna, local router, 2026-12-02)",
            "",
            (
                f"> **Provenance:** Run ID `{rep['run_id']}` (Config A reused `{rep['config_a_run_id']}`), "
                f"gateway `{rep['gateway']}` (vs. official `https://ninerouter-ggmo.onrender.com`), "
                f"requested model `{rep['requested_model']}`, observed response model `{rep['observed_response_model']}`"
                + (
                    f", UTC+7 window `{utc7.get('start')}` to `{utc7.get('end')}`"
                    if utc7
                    else ""
                )
                + (
                    f", `/v1/messages` total: {msgs_total.get('requests')} requests ({msgs_total.get('http_200')} HTTP 200, "
                    f"{msgs_total.get('errors')} errors, {msgs_total.get('input_tokens')} input / "
                    f"{msgs_total.get('output_tokens')} output tokens); "
                    f"`/v1/messages/count_tokens`: {cnt_tok.get('requests')} request ({cnt_tok.get('input_tokens')} input tokens)."
                    if msgs_total
                    else "."
                )
            ),
            "",
            f"> **Caveat:** {rep['caveat']}",
            "",
            "### 8.1 Overall 100 Cases: Official vs. Repeat",
            "",
            "| Config | Run | TP | FP | FN | Recall (n, 95% Wilson CI) | Naive Precision (n, 95% Wilson CI) | Naive F1 | Clean FPR | Integrity (non-ok/trunc/fallback) |",
            "| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |",
        ])
        for cfg in ("A", "B", "C", "D"):
            o = data["overall"][cfg]
            o_rec = _fmt_rate_ci(o["recall_pct"], o["recall_n"], o["recall_ci95_low_pct"], o["recall_ci95_high_pct"])
            o_prec = _fmt_rate_ci(
                o["naive_precision_pct"],
                o["naive_precision_n"],
                o["naive_precision_ci95_low_pct"],
                o["naive_precision_ci95_high_pct"],
            )
            lines.append(
                f"| Config {cfg} | Official | {o['tp']} | {o['fp']} | {o['fn']} | {o_rec} | {o_prec} | "
                f"{_fmt_pct(o['naive_f1_pct'])} | {_fmt_pct(o['clean_fpr_pct'])} | 0/0/0 |"
            )
            rc = rep["configs"][cfg]
            r = rc["overall"]
            integ = rc["integrity"]
            r_rec = _fmt_rate_ci(r["recall_pct"], r["recall_n"], r["recall_ci95_low_pct"], r["recall_ci95_high_pct"])
            r_prec = _fmt_rate_ci(
                r["naive_precision_pct"],
                r["naive_precision_n"],
                r["naive_precision_ci95_low_pct"],
                r["naive_precision_ci95_high_pct"],
            )
            lines.append(
                f"| Config {cfg} | Repeat | {r['tp']} | {r['fp']} | {r['fn']} | {r_rec} | {r_prec} | "
                f"{_fmt_pct(r['naive_f1_pct'])} | {_fmt_pct(r['clean_fpr_pct'])} | "
                f"{integ['non_ok_cases']}/{integ['truncated_cases']}/{integ['fallback_cases']} |"
            )

        lines.extend([
            "",
            "### 8.2 Repeat Run: Real Upstream (36) vs. Synthetic Fixtures (64)",
            "",
            "| Cohort / Config | Cases | TP | FP | FN | Recall (n, 95% Wilson CI) | Naive Precision (n, 95% Wilson CI) | Naive F1 | Clean FPR |",
            "| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |",
        ])
        for cohort_label, cohort_key in [
            ("Real Upstream (36; pilot-exposed)", "real_upstream"),
            ("Synthetic Fixtures (64; not in any completed pilot)", "synthetic_fixtures"),
        ]:
            for cfg in ("A", "B", "C", "D"):
                s = rep["configs"][cfg][cohort_key]
                rec = _fmt_rate_ci(s["recall_pct"], s["recall_n"], s["recall_ci95_low_pct"], s["recall_ci95_high_pct"])
                prec = _fmt_rate_ci(
                    s["naive_precision_pct"],
                    s["naive_precision_n"],
                    s["naive_precision_ci95_low_pct"],
                    s["naive_precision_ci95_high_pct"],
                )
                lines.append(
                    f"| {cohort_label} — Config {cfg} | {s['cases']} | {s['tp']} | {s['fp']} | {s['fn']} | "
                    f"{rec} | {prec} | {_fmt_pct(s['naive_f1_pct'])} | {_fmt_pct(s['clean_fpr_pct'])} |"
                )

        lines.extend([
            "",
            "### 8.3 Per-Case Agreement vs. Official (`eval-run-d0372ce4`)",
            "",
            "| Config | Exact Finding-Set Cases (/100) | Official TP -> Repeat FN | Official FN -> Repeat TP | Cases with Different FP Count | Clean-Control FP Flips |",
            "| :--- | :---: | :---: | :---: | :---: | :---: |",
        ])
        for cfg in ("A", "B", "C", "D"):
            ag = rep["configs"][cfg]["agreement_vs_official"]
            lines.append(
                f"| Config {cfg} | {ag['exact_finding_set_cases']}/100 | {ag['official_tp_to_repeat_fn']} | "
                f"{ag['official_fn_to_repeat_tp']} | {ag['fp_count_diff_cases']} | {ag['clean_control_fp_flips']} |"
            )
        lines.append("")

    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate Week 11-12 extended benchmark metrics.")
    parser.add_argument("--run-dir", default=str(OFFICIAL_RUN_DIR), help="Official benchmark run directory.")
    parser.add_argument("--manifest", default=str(DEFAULT_MANIFEST), help="Benchmark manifest JSON path.")
    parser.add_argument(
        "--repeat-run-dir",
        default=str(REPEAT_RUN_DIR),
        help="Optional repeat benchmark run directory (included when present).",
    )
    args = parser.parse_args()

    payload = generate_extended_metrics(
        Path(args.run_dir),
        Path(args.manifest),
        repeat_run_dir=Path(args.repeat_run_dir) if args.repeat_run_dir else None,
    )
    for cfg in ("A", "B", "C", "D"):
        s = payload["overall"][cfg]
        print(f"Config {cfg}: TP={s['tp']}, FP={s['fp']}, FN={s['fn']}, Recall={s['recall_pct']}%")
    return 0


if __name__ == "__main__":
    sys.exit(main())

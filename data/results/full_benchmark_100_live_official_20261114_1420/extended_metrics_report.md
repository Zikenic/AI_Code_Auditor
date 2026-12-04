# Week 11–12 Extended Benchmark Metrics Report

Derived directly from `checkpoint_config_{a,b,c,d}.json` and `data/benchmark_manifest.json` (zero additional API calls). Intervals are 95% Wilson score confidence intervals.

## 1. Overall Verification Totals (100 Cases)

| Config | TP | FP | FN | Recall (n, 95% Wilson CI) | Naive Precision (n, 95% Wilson CI) | Naive F1 | Clean FPR |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| Config A | 14 | 137 | 41 | 25.45% (n=55, 95% CI [15.81%, 38.30%]) | 9.27% (n=151, 95% CI [5.60%, 14.96%]) | 13.59% | 10.00% |
| Config B | 33 | 33 | 22 | 60.00% (n=55, 95% CI [46.81%, 71.88%]) | 50.00% (n=66, 95% CI [38.27%, 61.73%]) | 54.55% | 18.00% |
| Config C | 35 | 150 | 20 | 63.64% (n=55, 95% CI [50.42%, 75.07%]) | 18.92% (n=185, 95% CI [13.93%, 25.17%]) | 29.17% | 18.00% |
| Config D | 34 | 31 | 21 | 61.82% (n=55, 95% CI [48.61%, 73.48%]) | 52.31% (n=65, 95% CI [40.38%, 63.98%]) | 56.67% | 20.00% |

> **Staleness note: Current code differs from the at-run snapshot (snapshot_20261114_official, 2026-11-14T07:15:09Z) that produced eval-run-a553c204 and eval-run-d0372ce4 in three files on/near the benchmark path: tools/evaluate_configs.py (post-run 4-dimension completeness reporting), src/auditor/evaluation/budget_guard.py (orphaned-dispatch recovery helpers), and CI-only src/auditor/llm/adapter.py (not called by EvaluationRunner). All 32 other benchmark-path inference, static-analysis, matching, and metrics files are byte-identical.**

> **Optimism & tuning limitation: Between earlier runs on these cases and the official 100-case evaluation, both code changes and dataset changes occurred. Code changes: raising max_completion_tokens from 16,384 to 32,768 for Config C and Config D after observing truncation on CAND-0001/CAND-0002/CAND-0006 in live_20261113_1805, and wiring tokenizer-backed token counting into SourceChunker/RepositoryContextRetriever (64c1a5d/ffbbe76/360dab6). Dataset changes: Phase 3A replaced CAND-0003 (cookiecutter/generate.py:85) with CAND-0006 (scrapy/utils/datatypes.py) for CWE/domain fit and missing binaryornot; 2026-10-23 (0cae2d8) added 18 clean controls; 2026-10-24 (64c1a5d) expanded the manifest from 36 to 100 cases (64 synthetic fixtures); 2026-10-24 (ffbbe76) normalized impact=None on 27 synthetic defects and added synthetic/provenance fields; 2026-10-24 (360dab6) added source_type/fixture_path/provenance metadata. Undocumented history (UNKNOWN items): the pre-ledger $5.75 historical spend baseline and the 58 empty full_benchmark_100_live_eval-run-* directories prior to snapshot_20261114_official have no per-run logs or checkpoints, so tuning optimism on these 100 cases cannot be ruled out.**

## 2. Latency & Token Efficiency Distribution (100 Cases)

| Config | Mean (s) | Median P50 (s) | P95 (s) | Min (s) | Max (s) | Mean Prompt Tok | Mean Compl Tok | Mean Cost/Case |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| Config A | 4.379 | 4.337 | 4.938 | 4.078 | 5.891 | 0.0 | 0.0 | $0.000000 |
| Config B | 6.770 | 6.203 | 14.404 | 3.265 | 29.109 | 2776.9 | 173.4 | $0.010932 |
| Config C | 9.014 | 6.820 | 30.171 | 3.437 | 41.312 | 3017.1 | 297.1 | $0.013507 |
| Config D | 7.289 | 6.469 | 16.392 | 3.296 | 29.297 | 3505.9 | 188.9 | $0.013351 |

## 3. Per-Category Breakdown (Defective Cases, Categories 1–6)

| Category | Config | Cases | GT Defects | TP | Naive FP | FN | Recall | Naive Precision | Naive F1 |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| Cat 1 | A | 8 | 8 | 1 | 33 | 7 | 12.50% (n=8, 95% CI [2.24%, 47.09%]) | 2.94% (n=34, 95% CI [0.52%, 14.92%]) | 4.76% |
| Cat 1 | B | 8 | 8 | 6 | 2 | 2 | 75.00% (n=8, 95% CI [40.93%, 92.85%]) | 75.00% (n=8, 95% CI [40.93%, 92.85%]) | 75.00% |
| Cat 1 | C | 8 | 8 | 5 | 34 | 3 | 62.50% (n=8, 95% CI [30.57%, 86.32%]) | 12.82% (n=39, 95% CI [5.60%, 26.71%]) | 21.28% |
| Cat 1 | D | 8 | 8 | 6 | 3 | 2 | 75.00% (n=8, 95% CI [40.93%, 92.85%]) | 66.67% (n=9, 95% CI [35.42%, 87.94%]) | 70.59% |
| Cat 2 | A | 9 | 10 | 5 | 41 | 5 | 50.00% (n=10, 95% CI [23.66%, 76.34%]) | 10.87% (n=46, 95% CI [4.73%, 23.04%]) | 17.86% |
| Cat 2 | B | 9 | 10 | 5 | 7 | 5 | 50.00% (n=10, 95% CI [23.66%, 76.34%]) | 41.67% (n=12, 95% CI [19.33%, 68.05%]) | 45.45% |
| Cat 2 | C | 9 | 10 | 7 | 43 | 3 | 70.00% (n=10, 95% CI [39.68%, 89.22%]) | 14.00% (n=50, 95% CI [6.95%, 26.19%]) | 23.33% |
| Cat 2 | D | 9 | 10 | 5 | 9 | 5 | 50.00% (n=10, 95% CI [23.66%, 76.34%]) | 35.71% (n=14, 95% CI [16.34%, 61.24%]) | 41.67% |
| Cat 3 | A | 8 | 9 | 5 | 1 | 4 | 55.56% (n=9, 95% CI [26.67%, 81.12%]) | 83.33% (n=6, 95% CI [43.65%, 96.99%]) | 66.67% |
| Cat 3 | B | 8 | 9 | 6 | 0 | 3 | 66.67% (n=9, 95% CI [35.42%, 87.94%]) | 100.00% (n=6, 95% CI [60.97%, 100.00%]) | 80.00% |
| Cat 3 | C | 8 | 9 | 6 | 1 | 3 | 66.67% (n=9, 95% CI [35.42%, 87.94%]) | 85.71% (n=7, 95% CI [48.69%, 97.43%]) | 75.00% |
| Cat 3 | D | 8 | 9 | 6 | 0 | 3 | 66.67% (n=9, 95% CI [35.42%, 87.94%]) | 100.00% (n=6, 95% CI [60.97%, 100.00%]) | 80.00% |
| Cat 4 | A | 8 | 9 | 1 | 21 | 8 | 11.11% (n=9, 95% CI [1.99%, 43.50%]) | 4.55% (n=22, 95% CI [0.81%, 21.80%]) | 6.45% |
| Cat 4 | B | 8 | 9 | 5 | 4 | 4 | 55.56% (n=9, 95% CI [26.67%, 81.12%]) | 55.56% (n=9, 95% CI [26.67%, 81.12%]) | 55.56% |
| Cat 4 | C | 8 | 9 | 6 | 23 | 3 | 66.67% (n=9, 95% CI [35.42%, 87.94%]) | 20.69% (n=29, 95% CI [9.85%, 38.39%]) | 31.58% |
| Cat 4 | D | 8 | 9 | 6 | 4 | 3 | 66.67% (n=9, 95% CI [35.42%, 87.94%]) | 60.00% (n=10, 95% CI [31.27%, 83.18%]) | 63.16% |
| Cat 5 | A | 8 | 8 | 2 | 11 | 6 | 25.00% (n=8, 95% CI [7.15%, 59.07%]) | 15.38% (n=13, 95% CI [4.33%, 42.23%]) | 19.05% |
| Cat 5 | B | 8 | 8 | 5 | 3 | 3 | 62.50% (n=8, 95% CI [30.57%, 86.32%]) | 62.50% (n=8, 95% CI [30.57%, 86.32%]) | 62.50% |
| Cat 5 | C | 8 | 8 | 5 | 12 | 3 | 62.50% (n=8, 95% CI [30.57%, 86.32%]) | 29.41% (n=17, 95% CI [13.28%, 53.13%]) | 40.00% |
| Cat 5 | D | 8 | 8 | 5 | 1 | 3 | 62.50% (n=8, 95% CI [30.57%, 86.32%]) | 83.33% (n=6, 95% CI [43.65%, 96.99%]) | 71.43% |
| Cat 6 | A | 9 | 11 | 0 | 22 | 11 | 0.00% (n=11, 95% CI [0.00%, 25.88%]) | 0.00% (n=22, 95% CI [0.00%, 14.87%]) | N/A |
| Cat 6 | B | 9 | 11 | 6 | 3 | 5 | 54.55% (n=11, 95% CI [28.01%, 78.73%]) | 66.67% (n=9, 95% CI [35.42%, 87.94%]) | 60.00% |
| Cat 6 | C | 9 | 11 | 6 | 22 | 5 | 54.55% (n=11, 95% CI [28.01%, 78.73%]) | 21.43% (n=28, 95% CI [10.21%, 39.54%]) | 30.77% |
| Cat 6 | D | 9 | 11 | 6 | 3 | 5 | 54.55% (n=11, 95% CI [28.01%, 78.73%]) | 66.67% (n=9, 95% CI [35.42%, 87.94%]) | 60.00% |

## 4. Single-File vs Cross-File Breakdown (Config C vs Config D)

| Scope | Cases | Config | TP | Naive FP | FN | Recall (n, 95% Wilson CI) | Naive Precision (n, 95% Wilson CI) | Naive F1 |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| Single-File (contextual_files == 0) | 49 | C | 35 | 127 | 19 | 64.81% (n=54, 95% CI [51.48%, 76.18%]) | 21.60% (n=162, 95% CI [15.96%, 28.56%]) | 32.41% |
| Single-File (contextual_files == 0) | 49 | D | 34 | 20 | 20 | 62.96% (n=54, 95% CI [49.63%, 74.58%]) | 62.96% (n=54, 95% CI [49.63%, 74.58%]) | 62.96% |
| Cross-File (contextual_files > 0) | 1 | C | 0 | 8 | 1 | 0.00% (n=1, 95% CI [0.00%, 79.35%]) | 0.00% (n=8, 95% CI [0.00%, 32.44%]) | N/A |
| Cross-File (contextual_files > 0) | 1 | D | 0 | 0 | 1 | 0.00% (n=1, 95% CI [0.00%, 79.35%]) | N/A | N/A |

## 5. Real Upstream vs. Synthetic Fixtures (36 vs. 64 Cases)

> **Summary:** Almost all of the LLM gain comes from the synthetic fixtures (31 of 32 defects found by Configs B, C, and D), whereas on the 36 real upstream + control cases Configs B, C, and D are within 1-2 TPs of Config A and of each other (TP = 3, 2, 4, 3 for A, B, C, D).

> **Confounding & Pilot-Exposure Caveat:** Confounding & exposure caveat: Every case in the 36-case real upstream + unpaired-control subset appeared in completed pilot runs, whereas all 64 paired synthetic fixtures were not in any completed pilot (A/B were seen in an aborted full run on 2026-11-13) and were authored after the pilots (2026-10-24, commit 64c1a5d). Because pilot exposure is completely confounded with real-upstream vs. synthetic origin, this split cannot separate tuning from case difficulty.

- **Real Upstream (36 cases):** 18 upstream buggy + 18 clean controls *(pilot-exposed)*
- **Synthetic Fixtures (64 cases):** 32 synthetic buggy + 32 paired clean controls *(not in any completed pilot; A/B were seen in an aborted full run on 2026-11-13)*

| Cohort / Config | Cases | TP | FP | FN | Recall (n, 95% Wilson CI) | Naive Precision (n, 95% Wilson CI) | Naive F1 | Clean FPR |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| Real Upstream (36; pilot-exposed) — Config A | 36 | 3 | 126 | 20 | 13.04% (n=23, 95% CI [4.54%, 32.13%]) | 2.33% (n=129, 95% CI [0.79%, 6.61%]) | 3.95% | 0.00% |
| Real Upstream (36; pilot-exposed) — Config B | 36 | 2 | 26 | 21 | 8.70% (n=23, 95% CI [2.42%, 26.80%]) | 7.14% (n=28, 95% CI [1.98%, 22.65%]) | 7.84% | 22.22% |
| Real Upstream (36; pilot-exposed) — Config C | 36 | 4 | 135 | 19 | 17.39% (n=23, 95% CI [6.98%, 37.14%]) | 2.88% (n=139, 95% CI [1.12%, 7.17%]) | 4.94% | 11.11% |
| Real Upstream (36; pilot-exposed) — Config D | 36 | 3 | 24 | 20 | 13.04% (n=23, 95% CI [4.54%, 32.13%]) | 11.11% (n=27, 95% CI [3.85%, 28.06%]) | 12.00% | 16.67% |
| Synthetic Fixtures (64; not in any completed pilot; A/B aborted 2026-11-13) — Config A | 64 | 11 | 11 | 21 | 34.38% (n=32, 95% CI [20.41%, 51.69%]) | 50.00% (n=22, 95% CI [30.72%, 69.28%]) | 40.74% | 15.62% |
| Synthetic Fixtures (64; not in any completed pilot; A/B aborted 2026-11-13) — Config B | 64 | 31 | 7 | 1 | 96.88% (n=32, 95% CI [84.26%, 99.45%]) | 81.58% (n=38, 95% CI [66.58%, 90.78%]) | 88.57% | 15.62% |
| Synthetic Fixtures (64; not in any completed pilot; A/B aborted 2026-11-13) — Config C | 64 | 31 | 15 | 1 | 96.88% (n=32, 95% CI [84.26%, 99.45%]) | 67.39% (n=46, 95% CI [52.97%, 79.13%]) | 79.49% | 21.88% |
| Synthetic Fixtures (64; not in any completed pilot; A/B aborted 2026-11-13) — Config D | 64 | 31 | 7 | 1 | 96.88% (n=32, 95% CI [84.26%, 99.45%]) | 81.58% (n=38, 95% CI [66.58%, 90.78%]) | 88.57% | 21.88% |

## 6. Secondary: Grouped 30/70 Post-Hoc Stratified Breakdown (Subset 30 & Subset 70)

> **Note:** All configurations were run on all 100 cases before the split, so this is a post-hoc stratified breakdown and not a held-out evaluation.

- **Policy:** Real upstream cases grouped by repository; paired synthetic buggy/clean fixtures (CAND-0003..CAND-0050 and CTRL-0019..CTRL-0050) grouped by fixture family stem; unpaired clean controls (CTRL-0001..CTRL-0018) allocated to maintain 50/50 class balance.
- **Subset 30:** 30 cases (15 buggy, 15 clean) | Upstream repos: `encode/starlette, pallets/werkzeug, tiangolo/fastapi, tortoise/tortoise-orm`
- **Subset 70:** 70 cases (35 buggy, 35 clean) across 11 upstream repos + 22 synthetic fixture families

| Subset / Config | Cases | TP | FP | FN | Recall (n, 95% Wilson CI) | Naive Precision (n, 95% Wilson CI) | Naive F1 | Clean FPR |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| Subset 30 — Config A | 30 | 5 | 53 | 10 | 33.33% (n=15, 95% CI [15.18%, 58.29%]) | 8.62% (n=58, 95% CI [3.74%, 18.64%]) | 13.70% | 6.67% |
| Subset 30 — Config B | 30 | 10 | 7 | 5 | 66.67% (n=15, 95% CI [41.71%, 84.82%]) | 58.82% (n=17, 95% CI [36.01%, 78.39%]) | 62.50% | 20.00% |
| Subset 30 — Config C | 30 | 11 | 55 | 4 | 73.33% (n=15, 95% CI [48.05%, 89.10%]) | 16.67% (n=66, 95% CI [9.57%, 27.43%]) | 27.16% | 13.33% |
| Subset 30 — Config D | 30 | 11 | 3 | 4 | 73.33% (n=15, 95% CI [48.05%, 89.10%]) | 78.57% (n=14, 95% CI [52.41%, 92.43%]) | 75.86% | 13.33% |
| Subset 70 — Config A | 70 | 9 | 84 | 31 | 22.50% (n=40, 95% CI [12.32%, 37.50%]) | 9.68% (n=93, 95% CI [5.18%, 17.38%]) | 13.53% | 11.43% |
| Subset 70 — Config B | 70 | 23 | 26 | 17 | 57.50% (n=40, 95% CI [42.20%, 71.49%]) | 46.94% (n=49, 95% CI [33.70%, 60.62%]) | 51.69% | 17.14% |
| Subset 70 — Config C | 70 | 24 | 95 | 16 | 60.00% (n=40, 95% CI [44.60%, 73.65%]) | 20.17% (n=119, 95% CI [13.94%, 28.26%]) | 30.19% | 20.00% |
| Subset 70 — Config D | 70 | 23 | 28 | 17 | 57.50% (n=40, 95% CI [42.20%, 71.49%]) | 45.10% (n=51, 95% CI [32.27%, 58.62%]) | 50.55% | 22.86% |

## 7. Methodological Note

Per-config run provenance: Config A checkpoint records run_id eval-run-a553c204 (2026-11-14T07:26:27Z, deterministic Ruff 0.16.10 + Semgrep CE 1.180.0, reused across resume and identical under eval-run-d0372ce4); Configs B, C, and D ran under eval-run-d0372ce4 (2026-11-14T08:56:57Z to 09:47:30Z); final reconciliation metadata records eval-run-3d91bf36 (2026-11-14T12:00:34Z). The official evaluation is a single pass (N=1) across 100 cases (400 configuration-case evaluations); three-pass repeated variance runs are deferred to preserve API budget governance. CI Config D reviews PR diffs (plus AST context), whereas benchmark Config D reviewed whole target files, so benchmark metrics do not directly describe CI behavior.

## 8. Repeat Run (cx/gpt-6-luna, local router, 2026-12-02)

> **Provenance:** Run ID `eval-run-7601cbae` (Config A reused `eval-run-a553c204`), gateway `localhost:20128` (vs. official `https://ninerouter-ggmo.onrender.com`), requested model `cx/gpt-6-luna`, observed response model `gpt-6-luna`, UTC+7 window `2026-12-02T02:31:05.074750+07:00` to `2026-12-02T03:30:50.088943+07:00`, `/v1/messages` total: 313 requests (313 HTTP 200, 0 errors, 931509 input / 64301 output tokens); `/v1/messages/count_tokens`: 1 request (14 input tokens).

> **Caveat:** Repeat run used the identical model ID (cx/gpt-6-luna) on a different local router (localhost:20128 vs. official https://ninerouter-ggmo.onrender.com), and each run is a single pass (N=1). Differences reflect run-to-run variance, router/upstream behavior, and run date. Overlapping 95% Wilson CIs indicate neither run or configuration is shown better where intervals overlap: on the 36 real upstream + control cases no LLM config beats Config A outside 95% CIs, and Config D does not beat Config B outside 95% CIs anywhere.

### 8.1 Overall 100 Cases: Official vs. Repeat

| Config | Run | TP | FP | FN | Recall (n, 95% Wilson CI) | Naive Precision (n, 95% Wilson CI) | Naive F1 | Clean FPR | Integrity (non-ok/trunc/fallback) |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| Config A | Official | 14 | 137 | 41 | 25.45% (n=55, 95% CI [15.81%, 38.30%]) | 9.27% (n=151, 95% CI [5.60%, 14.96%]) | 13.59% | 10.00% | 0/0/0 |
| Config A | Repeat | 14 | 137 | 41 | 25.45% (n=55, 95% CI [15.81%, 38.30%]) | 9.27% (n=151, 95% CI [5.60%, 14.96%]) | 13.59% | 10.00% | 0/0/0 |
| Config B | Official | 33 | 33 | 22 | 60.00% (n=55, 95% CI [46.81%, 71.88%]) | 50.00% (n=66, 95% CI [38.27%, 61.73%]) | 54.55% | 18.00% | 0/0/0 |
| Config B | Repeat | 31 | 38 | 24 | 56.36% (n=55, 95% CI [43.27%, 68.63%]) | 44.93% (n=69, 95% CI [33.77%, 56.62%]) | 50.00% | 18.00% | 0/0/0 |
| Config C | Official | 35 | 150 | 20 | 63.64% (n=55, 95% CI [50.42%, 75.07%]) | 18.92% (n=185, 95% CI [13.93%, 25.17%]) | 29.17% | 18.00% | 0/0/0 |
| Config C | Repeat | 35 | 150 | 20 | 63.64% (n=55, 95% CI [50.42%, 75.07%]) | 18.92% (n=185, 95% CI [13.93%, 25.17%]) | 29.17% | 20.00% | 0/0/0 |
| Config D | Official | 34 | 31 | 21 | 61.82% (n=55, 95% CI [48.61%, 73.48%]) | 52.31% (n=65, 95% CI [40.38%, 63.98%]) | 56.67% | 20.00% | 0/0/0 |
| Config D | Repeat | 34 | 27 | 21 | 61.82% (n=55, 95% CI [48.61%, 73.48%]) | 55.74% (n=61, 95% CI [43.30%, 67.49%]) | 58.62% | 20.00% | 0/0/0 |

### 8.2 Repeat Run: Real Upstream (36) vs. Synthetic Fixtures (64)

| Cohort / Config | Cases | TP | FP | FN | Recall (n, 95% Wilson CI) | Naive Precision (n, 95% Wilson CI) | Naive F1 | Clean FPR |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| Real Upstream (36; pilot-exposed) — Config A | 36 | 3 | 126 | 20 | 13.04% (n=23, 95% CI [4.54%, 32.13%]) | 2.33% (n=129, 95% CI [0.79%, 6.61%]) | 3.95% | 0.00% |
| Real Upstream (36; pilot-exposed) — Config B | 36 | 1 | 32 | 22 | 4.35% (n=23, 95% CI [0.77%, 20.99%]) | 3.03% (n=33, 95% CI [0.54%, 15.32%]) | 3.57% | 27.78% |
| Real Upstream (36; pilot-exposed) — Config C | 36 | 4 | 133 | 19 | 17.39% (n=23, 95% CI [6.98%, 37.14%]) | 2.92% (n=137, 95% CI [1.14%, 7.27%]) | 5.00% | 11.11% |
| Real Upstream (36; pilot-exposed) — Config D | 36 | 2 | 19 | 21 | 8.70% (n=23, 95% CI [2.42%, 26.80%]) | 9.52% (n=21, 95% CI [2.65%, 28.91%]) | 9.09% | 22.22% |
| Synthetic Fixtures (64; not in any completed pilot) — Config A | 64 | 11 | 11 | 21 | 34.38% (n=32, 95% CI [20.41%, 51.69%]) | 50.00% (n=22, 95% CI [30.72%, 69.28%]) | 40.74% | 15.62% |
| Synthetic Fixtures (64; not in any completed pilot) — Config B | 64 | 30 | 6 | 2 | 93.75% (n=32, 95% CI [79.85%, 98.27%]) | 83.33% (n=36, 95% CI [68.11%, 92.13%]) | 88.24% | 12.50% |
| Synthetic Fixtures (64; not in any completed pilot) — Config C | 64 | 31 | 17 | 1 | 96.88% (n=32, 95% CI [84.26%, 99.45%]) | 64.58% (n=48, 95% CI [50.44%, 76.57%]) | 77.50% | 25.00% |
| Synthetic Fixtures (64; not in any completed pilot) — Config D | 64 | 32 | 8 | 0 | 100.00% (n=32, 95% CI [89.28%, 100.00%]) | 80.00% (n=40, 95% CI [65.24%, 89.50%]) | 88.89% | 18.75% |

### 8.3 Per-Case Agreement vs. Official (`eval-run-d0372ce4`)

| Config | Exact Finding-Set Cases (/100) | Official TP -> Repeat FN | Official FN -> Repeat TP | Cases with Different FP Count | Clean-Control FP Flips |
| :--- | :---: | :---: | :---: | :---: | :---: |
| Config A | 100/100 | 0 | 0 | 0 | 0 |
| Config B | 72/100 | 2 | 0 | 16 | 6 |
| Config C | 80/100 | 1 | 1 | 12 | 3 |
| Config D | 72/100 | 1 | 1 | 17 | 8 |

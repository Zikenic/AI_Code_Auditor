# AI Code Auditor — Stabilization and Verification Report

## 1. Scope & Summary

This stabilization sprint resolved all five engineering findings from the second independent audit, added end-to-end integration tests that reproduce and guard against each defect, executed real browser-based QA across all 6 screens and 3 viewport sizes against an isolated local stack, and documented thesis versioning clearly.

No existing benchmark datasets, ground truth, or historical evaluation results were modified. No real AI charges or GitHub comments were issued.

## 2. Finding-by-Finding Summary

| Finding | Root Cause | Correction | Status |
| :--- | :--- | :--- | :--- |
| **P0-01** Failed AI usage persistence | `ConfigurationDispatcher` returned empty/degraded `provenance` on exception in Configs B/C/D without copying `last_usage`/`last_guardrail_report`; `ConfigBAuditEngine` omitted `chunk_telemetry` on chunk failure. | Added `_attach_llm_telemetry()` across success & failure paths in `dispatcher.py`; preserved `chunk_telemetry` in `engine.py`; differentiated `pre_dispatch` vs `post_dispatch` in `adapter.py` (Configs B/C/D) so partial multi-chunk actual cost and remaining `unknown_cost_usd` persist through DB, batch rollup, and retries. | RESOLVED AND VERIFIED |
| **P0-02** Long-running batch lease expiration | Batch workers lacked periodic heartbeat renewal; `GET /api/v1/batches/{batch_id}` mutated running jobs via `recover_stale_batch_jobs`; broad `except TypeError:` could trigger duplicate execution. | Added dedicated-session periodic heartbeat thread with guaranteed `Event.set()` + `join()` cleanup; made `GET /api/v1/batches/{batch_id}` strictly read-only; replaced all `except TypeError:` fallbacks with `inspect.signature` checks in `batches.py` and `dispatcher.py`. | RESOLVED AND VERIFIED |
| **P1-01** Quoted Git diff paths | `_DIFF_GIT_HEADER_RE` failed on C-quoted/escaped Git headers (`core.quotepath=true`); `git diff --name-only` also returned quoted paths so `filter_supported_files` missed oversized/lockfile disk checks. | Implemented `unquote_git_path()` (octal UTF-8 + C escapes) and `_tokenize_diff_git_header()` in `guardrails.py`, passed `-c core.quotepath=false` in `git_provider.py` and `processor.py`, applied `unquote_git_path()` inside `filter_supported_files()`, handled renames/deletions/`/dev/null`, and conservatively dropped unparseable sections when exclusions apply. | RESOLVED AND VERIFIED |
| **P1-02** Budget restoration failure | `_build_restored_budget_tracker()` caught exceptions and returned an empty tracker silently. | Added `BudgetRestorationError`; failed closed (HTTP `409`/`503`, 0 LLM requests dispatched) on DB errors, missing batches, or malformed/negative/non-numeric usage metadata; preserved Config A usability without budget requirements; added per-batch lock preventing simultaneous retry races; persisted conservative batch/audit max totals. | RESOLVED AND VERIFIED |
| **P1-03** Interrupted pending batch recovery | Global worker skips `batch_id IS NOT NULL` audits, leaving pending batch jobs stuck after restart. | Added idempotent `reconcile_unfinished_batches()` (invoked on startup lifespan + `POST /api/v1/batches/reconcile`), recovering expired claims to `failed`, preserving completed and fresh active claims, pausing batches with interrupted pending jobs (no silent paid auto-restart), and added `POST /api/v1/batches/{batch_id}/resume` + UI **Resume Pending** control. | RESOLVED AND VERIFIED |

## 3. Affected Source Files

- `src/auditor/llm/engine.py` — preserves `chunk_telemetry` and `failure_stage` on chunk failures.
- `src/auditor/llm/adapter.py` — differentiates `pre_dispatch` vs `post_dispatch`, preserves multi-chunk actual + unknown costs across Configs B/C/D.
- `src/auditor/orchestration/dispatcher.py` — `_attach_llm_telemetry()` on all paths + `inspect.signature` invocation (no `TypeError` double-run).
- `src/auditor/llm/guardrails.py` — `unquote_git_path()`, `_tokenize_diff_git_header()`, rename/delete/quoted/Vietnamese/spaced diff filtering, defensive unquoting in `filter_supported_files()`.
- `src/auditor/orchestration/git_provider.py` — `-c core.quotepath=false` for `--name-only` diff queries.
- `src/auditor/api/processor.py` — `-c core.quotepath=false` + UTF-8 decoding in `_collect_workspace_diff_and_files()`.
- `src/auditor/api/batches.py` — `BudgetRestorationError`, strict validation, per-batch lock, dedicated-session heartbeat thread, read-only GET detail, `reconcile_unfinished_batches()`, `/resume` and `/reconcile` endpoints, `inspect.signature` invocation.
- `src/auditor/api/app.py` — calls `reconcile_unfinished_batches()` during startup lifespan.
- `frontend/src/api.ts`, `frontend/src/components/BatchReviewsPage.tsx`, `frontend/src/components/OverviewPage.tsx`, `frontend/src/components/PullRequestsPage.tsx`, `frontend/src/components/AuditHistoryPage.tsx`, `frontend/src/styles.css` — Resume button, `paused` badge, balanced `3×2` / `4×2` KPI grids, separated `Unknown Cost` & `Remaining Budget` cards, `nowrap` IDs/costs, native `<form onSubmit>` on Pull Requests.
- `tests/test_stabilization_regressions.py` — 9 targeted regression & end-to-end tests covering all 5 findings.

## 4. Verification Summary

| Verification | Result |
| :--- | :--- |
| Full pytest regression suite | **414 passed, 0 failed**, 10 pre-existing Starlette/FastAPI deprecation warnings (`120.12s`) |
| `tests/test_stabilization_regressions.py` (before fixes) | **7 failed** (reproduced P0-01, P0-02, P1-01, P1-02, P1-03) |
| `tests/test_stabilization_regressions.py` (after fixes) | **9 passed, 0 failed** (`4.91s`) |
| `ruff check src tests` | **All checks passed** |
| Frontend `tsc && vite build` | **Passed** |
| Alembic `upgrade head` → `downgrade -1` → `upgrade head` | **Passed** (`exit=0`) |
| `docker compose config --quiet` | **Passed** (`exit=0`) |
| Browser QA (`1366×768`, `1920×1080`, `390×844`) | **0 console errors, 0 page-level horizontal overflow** across all 6 screens; minor layout polish items applied and rebuilt afterward |

## 5. Experimental Integrity & Thesis Reproducibility

- **Production-only changes**: Bulk PR discovery/batches, heartbeat renewal, startup reconciliation, `BudgetRestorationError`, frontend 6-view dashboard.
- **Potentially behavior-affecting changes**: Strict file-path rejection (`parser.py`, `hybrid_engine.py`), quoted/excluded diff filtering (`guardrails.py`), static tool failure surfacing (`engine.py`, `dispatcher.py`).
- **Benchmark versioning recommendation**: Treat the published 100-case benchmark artifacts as **Experimental Baseline** and the current working tree as **Enhanced Implementation**. Do not claim identical benchmark metrics until a controlled rerun is performed and authorized.

## 6. Completed Controlled 100-Case Rerun (`eval-run-e49ed31f`)

A controlled live rerun against the Enhanced Implementation (`031166f`) was completed on `2026-12-25` in the isolated directory `data/results/full_benchmark_100_live_enhanced_20261225/` (leaving all historical benchmark artifacts and `.benchmark_budget_ledger.json` untouched).

- **Scope:** 100/100 cases (`50` defective + `50` clean) × Configs `A`, `B`, `C`, `D`, model `cx/gpt-6-luna` via `http://localhost:20128/v1`, **0 errors / 0 truncations** across 312 requests (`929,997` prompt + `124,941` completion = `1,054,938` tokens; `unknown/unpriced`).
- **Config A parity:** Identical to both historical baselines (`TP=14`, `FN=41`, `Clean Alert Rate=10.00%`, `Recall=25.45%`, `Naive F1=13.59%`).
- **Prompt parity:** `B=277,689` (0 diff), `D=350,594` (0 diff), `C=301,714` vs `301,689` (+25 tokens).
- **Model output shift vs. Dec 1 Luna Baseline:** Completion tokens nearly doubled (`64,085` → `124,941`, +95%). Config B recall rose `56.36%` → `65.45%` (`+5 TP`, `0` lost), while clean-control alert rates increased across all LLM configs (`B: 18%→38%`, `C: 20%→38%`, `D: 20%→30%`). Config C static FP refutation stayed identical (`127/131`).
- **Full report:** See `docs/enhanced_benchmark_comparison_20261225.md`.

## 7. Remaining Limitations

- Live GitHub REST API requests were not executed during verification (no GitHub comments published). Live LLM verification was performed solely via the controlled local gateway benchmark rerun (`eval-run-e49ed31f`) — API/batch guardrail paths remain mock-tested.
- Batch execution locks (`_batch_locks`) and active runner tracking (`_active_batch_ids`) are **process-local**; this matches a single-process local thesis deployment and does not coordinate across multiple independent API server processes.
- Automatic startup batch reconciliation runs inside `lifespan()` only when `AUDITOR_DISABLE_WORKER` is not enabled (in worker-disabled mode, invoke `POST /api/v1/batches/reconcile` explicitly).
- In-process batch executor relies on restart reconciliation (`paused` → explicit user **Resume**) rather than an external distributed broker (no Redis/Celery).
- 10 pre-existing Starlette/FastAPI deprecation warnings remain (`HTTP_422_UNPROCESSABLE_ENTITY`, `httpx` in `TestClient`).

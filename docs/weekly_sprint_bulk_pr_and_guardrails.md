# Weekly Development Sprint — Bulk PR Review, AI Guardrails & UI Modernization

## 1. Scope & Motivation

This sprint improves usability, reliability, AI governance, and local-demo practicality while preserving the A/B/C/D configuration structure, benchmark dataset, and existing result files.

> **Thesis Versioning & Reproducibility Note:**
> - **Experimental Baseline**: the prior implementation used to generate the published 100-case benchmark results.
> - **Enhanced Implementation**: the current working tree adding bulk PR review, strict file-path/excluded-diff guardrails, persistent budget tracking, and static-tool status differentiation. Because stricter output rejection and diff filtering can change runtime findings, original benchmark metrics should **not** be presented as verified measurements of the enhanced implementation until comparability is re-verified.

## 2. Key Changes

### P0 Correctness & Attribution
- **Strict file-path attribution** (`src/auditor/llm/parser.py`, `src/auditor/llm/hybrid_engine.py`):
  Unrecognized LLM-emitted `file_path` values are no longer silently reassigned to `expected_file_path`. They are rejected with explicit guardrail reasons (`unrecognized_file_path`, `ambiguous_file_path`, `missing_file_path`).
- **PR merge-base diff** (`src/auditor/orchestration/git_provider.py`, `src/auditor/api/processor.py`):
  Uses three-dot merge-base diff (`base...head`) so unrelated commits merged onto the base branch after PR creation do not pollute PR audits. Falls back to two-dot (`base..head`) only when merge-base is unavailable (e.g., shallow clones).
- **Production wiring regression** (`tests/test_processor_production_wiring.py`):
  Passed 6/6 in `.venv` with `uv` on PATH.

### Webhook-Independent Bulk PR Review
- **Database schema & migration**: `src/auditor/db/migrations/versions/3c4d5e6f7a8b_add_batch_reviews_table.py` adds `audit_batches` and nullable `audits.batch_id`.
- **GitHub REST discovery client**: `src/auditor/orchestration/github_client.py` fetches paginated PR metadata (`number`, `title`, `author`, `base_sha`, `head_sha`, `html_url`, labels) and handles 401/403/404/429 rate limits and timeouts with token redaction.
- **Batch orchestration**: `src/auditor/api/batches.py` uses Python's `ThreadPoolExecutor` (bounded concurrency 1–5, default 2; no Redis/Celery needed), prevents accidental duplicate submissions (supports `force_rescan`), tracks batch rollups, isolates partial failures, and supports retrying only failed jobs.
- **Safe publication default**: `publish_github_comments` defaults to `false` for bulk reviews; external comment publication requires explicit user approval via `POST /api/v1/audits/{audit_id}/publish-feedback`.

### AI Guardrails (`src/auditor/llm/guardrails.py`)
- **Input guardrails**: Binary/lockfile/oversized file filtering, secret/token redaction before LLM submission, heuristic prompt-injection signal warnings, explicit data boundary wrapping, and input character/token truncation limits.
- **Output guardrails**: Strict taxonomy/severity/line-bound/file-path validation, duplicate consolidation, explicit distinction between `valid_empty` and `malformed_json`/`invalid_schema`, and structured rejection explanations recorded in `audit.provenance["guardrails"]`.
- **Cost guardrails**: Thread-safe `SharedBudgetTracker` enforcing per-audit and shared batch USD limits across concurrent workers (wired into Configs B, C, and D). Estimated and actual token/cost consumption are stored and displayed separately.
- **Limitation note**: Guardrails reduce common leakage, attribution, and cost failures, but they do **not** eliminate hallucinations or guarantee correctness. All AI findings remain subject to human verification.

### Frontend UI Modernization (`frontend/src/`)
Refactored the single-file dashboard into modular components covering 6 views:
1. **Overview**: Live DB-aggregated KPIs, findings by severity, human feedback breakdown, recent activity, metered AI usage/cost.
2. **Pull Requests**: Repository selector, manual PR fetch & pagination, search, multi-select + select-all, Config A–D selector, workload/cost preview, budget limits, comment opt-in (off by default).
3. **Batch Reviews**: Overall progress bar, status counts, estimated vs actual cost, individual PR audit list, retry failed jobs.
4. **Audit History**: Pagination (20/page), repo/config/status filters, sorting, batch badge, 3s auto-refresh while jobs are pending/running.
5. **Audit Details**: Severity/CWE/category/layer badges, human feedback controls, token/cost breakdown, guardrail decisions & rejected findings table, explicit "Approve & Publish to GitHub" gate.
6. **Settings**: Repository policy settings + non-secret runtime guardrail/integration status.

## 3. New API Endpoints

| Method | Path | Purpose |
| :--- | :--- | :--- |
| `GET` | `/api/v1/repositories/{owner}/{repo}/pulls` | Manual paginated PR discovery via GitHub REST API |
| `POST` | `/api/v1/batches/preview` | Workload, duplicate detection & estimated AI consumption preview |
| `POST` | `/api/v1/batches` | Create & run bulk PR review batch (bounded concurrency, shared budget) |
| `GET` | `/api/v1/batches` | List batches with progress summary |
| `GET` | `/api/v1/batches/{batch_id}` | Batch detail with individual PR statuses and warnings |
| `POST` | `/api/v1/batches/{batch_id}/retry-failed` | Independently retry failed audits in a batch |
| `GET` | `/api/v1/overview` | Live DB-aggregated dashboard metrics |
| `GET` | `/api/v1/settings/runtime` | Non-secret runtime guardrail and integration status |
| `POST` | `/api/v1/audits/{audit_id}/publish-feedback` | Explicit human-approved GitHub PR comment publication |

Enhanced existing endpoint:
- `GET /api/v1/audits`: Added `configuration`, `batch_id`, `sort_by`, and `sort_order` query parameters (backward compatible).

## 4. Environment Variables

| Variable | Default | Description |
| :--- | :--- | :--- |
| `AUDITOR_MAX_BATCH_SIZE` | `10` | Maximum PRs per bulk review batch |
| `AUDITOR_BATCH_MAX_CONCURRENCY` | `2` | Default concurrent workers per batch |
| `AUDITOR_MAX_AUDIT_COST_USD` | `1.50` | Default per-audit LLM spending limit |
| `AUDITOR_MAX_BATCH_COST_USD` | `5.00` | Default shared batch LLM spending limit |
| `AUDITOR_MAX_INPUT_CHARS` | `120000` | Maximum input diff characters sent to LLM |
| `AUDITOR_MAX_INPUT_TOKENS` | `30000` | Maximum estimated input tokens sent to LLM |
| `AUDITOR_MAX_FILE_BYTES` | `200000` | Maximum source file size for review |
| `GITHUB_TOKEN` | _(unset)_ | Optional GitHub PAT for higher rate limits / private repos / approved PR comments |
| `GITHUB_FEEDBACK_ENABLED` | `false` | Enables automatic webhook feedback when `true` (bulk reviews still default to `false`) |

## 5. Running & Demonstrating Locally (Windows / Docker)

```powershell
# 1. Apply DB migrations
.venv\Scripts\python.exe -m alembic upgrade head

# 2. Run backend API (PowerShell)
.venv\Scripts\python.exe -m uvicorn auditor.api.app:create_app --factory --host 127.0.0.1 --port 8000

# 3. Run frontend dev server (separate terminal)
cd frontend
npm run dev
```

Or via Docker Compose:
```powershell
docker compose up --build
```
Then open `http://127.0.0.1:3000` (Docker) or `http://127.0.0.1:5173` (Vite dev server).

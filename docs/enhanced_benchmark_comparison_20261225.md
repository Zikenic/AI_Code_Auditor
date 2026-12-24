# Controlled 100-Case Benchmark Rerun — Baseline vs. Enhanced Implementation

**Run ID:** `eval-run-e49ed31f`  
**Executed:** `2026-12-24T18:08:25Z` – `2026-12-24T19:24:25Z` (`2026-12-25 01:08–02:24 +07:00`)  
**Code commit:** `031166fc1ff5d1e110106b5eefb94bfee435af00`  
**Dataset manifest:** `data/benchmark_manifest.json` (`sha256: 3025b933ff0fe33575d6ab70cfe96f2b21fa0d94fab2934702d21bccbb0b21cf`) — 100 cases (50 defective pilot + 50 clean controls), ADR-10 ±10-line matching tolerance  
**Gateway & Model:** `http://localhost:20128/v1` (`cx/gpt-6-luna`; all 312 responses reported `response_model: gpt-6-luna`, `HTTP 200`, `stop_reason: end_turn`)  
**Pricing:** `unknown/unpriced` (exact token counts logged in `token_log.jsonl`, matching the Dec 1 Luna baseline methodology)  
**Artifact directory:** `data/results/full_benchmark_100_live_enhanced_20261225/`  
**Historical artifacts modified:** None (`full_benchmark_100_live_official_20261114_1420`, `full_benchmark_100_live_luna_20261201_193102`, and `data/results/.benchmark_budget_ledger.json` remain untouched).

---

## 1. Completion & Execution Integrity

| Check | Result |
| :--- | :--- |
| Cases evaluated | **100 / 100** across all 4 configs (`A`, `B`, `C`, `D`) |
| Benchmark status | `COMPLETED` (`COMPLETE` / `INTEGRAL` / `RECONCILED` / `SAFE`) |
| Failed / partial cases | **0 failed / 0 partial** |
| HTTP / gateway errors | **0 errors** across **312 requests** (`B: 106`, `C: 100`, `D: 106`) |
| Truncations (`max_tokens`) | **0** (all 312 ended with `end_turn`) |
| GitHub comments published | **0** |

---

## 2. Aggregate Metrics Comparison (All 3 Full 100-Case Live Runs)

| Config | Run | TP | FN | Clean Flagged | Clean Findings | Unadj. Pilot | Recall | Clean Alert Rate | Naive Precision* | Naive F1* | Prompt Tokens | Completion Tokens | Duration |
| :--- | :--- | ---: | ---: | :---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **A (Static)** | Official 2026-11-14 | 14 | 41 | 5/50 | 11 | 126 | 25.45% | 10.00% | 9.27% | 13.59% | 0 | 0 | 437.9s |
| **A (Static)** | Luna Baseline 2026-12-01 | 14 | 41 | 5/50 | 11 | 126 | 25.45% | 10.00% | 9.27% | 13.59% | 0 | 0 | 437.9s |
| **A (Static)** | **Enhanced 2026-12-25** | **14** | **41** | **5/50** | **11** | **126** | **25.45%** | **10.00%** | **9.27%** | **13.59%** | **0** | **0** | **504.0s** |
| **B (LLM Only)** | Official 2026-11-14 | 33 | 22 | 9/50 | 15 | 18 | 60.00% | 18.00% | 50.00% | 54.55% | 277,689 | 17,343 | 677.0s |
| **B (LLM Only)** | Luna Baseline 2026-12-01 | 31 | 24 | 9/50 | 13 | 25 | 56.36% | 18.00% | 44.93% | 50.00% | 277,689 | 18,776 | 627.3s |
| **B (LLM Only)** | **Enhanced 2026-12-25** | **36** | **19** | **19/50** | **28** | **31** | **65.45%** | **38.00%** | **37.89%** | **48.00%** | **277,689** | **42,118** | **1087.3s** |
| **C (Hybrid)** | Official 2026-11-14 | 35 | 20 | 9/50 | 18 | 132 | 63.64% | 18.00% | 18.92% | 29.17% | 301,707 | 29,705 | 901.4s |
| **C (Hybrid)** | Luna Baseline 2026-12-01 | 35 | 20 | 10/50 | 20 | 130 | 63.64% | 20.00% | 18.92% | 29.17% | 301,689 | 28,625 | 1338.0s |
| **C (Hybrid)** | **Enhanced 2026-12-25** | **34** | **21** | **19/50** | **36** | **134** | **61.82%** | **38.00%** | **16.67%** | **26.25%** | **301,714** | **47,047** | **1162.9s** |
| **D (Context)** | Official 2026-11-14 | 34 | 21 | 10/50 | 11 | 20 | 61.82% | 20.00% | 52.31% | 56.67% | 350,594 | 18,890 | 728.9s |
| **D (Context)** | Luna Baseline 2026-12-01 | 34 | 21 | 10/50 | 15 | 12 | 61.82% | 20.00% | 55.74% | 58.62% | 350,594 | 16,684 | 613.7s |
| **D (Context)** | **Enhanced 2026-12-25** | **33** | **22** | **15/50** | **26** | **26** | **60.00%** | **30.00%** | **38.82%** | **47.14%** | **350,594** | **35,776** | **978.7s** |

*\*Pilot ground truth annotation completeness is `partial`; confirmed Precision is strictly reported as Unavailable. Naive Precision/F1 are proxy metrics matching historical tables.*

**Grand Totals:**
- Dec 1 Luna Baseline: `300` billed logical calls (`313` raw model requests), `929,972` prompt + `64,085` completion = **`994,057` tokens**.
- Dec 25 Enhanced: `300` billed logical calls (`312` raw model requests), `929,997` prompt + `124,941` completion = **`1,054,938` tokens**.

---

## 3. Config C Static-Finding Triage Comparison

| Metric | Luna Baseline (2026-12-01) | Enhanced (2026-12-25) |
| :--- | ---: | ---: |
| Static findings preserved | 151 | 151 |
| Confirmed by LLM | 18 | 19 |
| Triaged likely false positives | 131 | 131 |
| Inconclusive | 2 | 1 |
| Correct FP refutations | 127 | 127 |
| Additional LLM candidates | 34 | 53 |

---

## 4. Case-Level Diffs (Enhanced vs. Luna Baseline 2026-12-01)

- **Config A**: `tp_gain=[]`, `tp_loss=[]`, `clean_more_alerts=0`, `clean_fewer_alerts=0` — **100% deterministic parity**.
- **Config B**: `tp_gain=['CAND-0006', 'CAND-0009', 'CAND-0013', 'CAND-0017', 'CAND-0021']`, `tp_loss=[]`; clean controls: `12` gained alerts, `3` reduced.
- **Config C**: `tp_gain=[]`, `tp_loss=['CAND-0015']`; clean controls: `15` gained alerts, `2` reduced.
- **Config D**: `tp_gain=['CAND-0002', 'CAND-0015', 'CAND-0017']`, `tp_loss=['CAND-0006', 'CAND-0018', 'CAND-0036', 'CAND-0043']`; clean controls: `8` gained alerts, `3` reduced.

---

## 5. Interpretation & Scientific Caveats

1. **Deterministic & input parity confirmed:** Config A is identical across all three runs. Prompt construction is unchanged (confirmed by `git diff 0940b98..031166f -- src/auditor/llm/prompt_builder.py` and exact prompt token match: `B=277,689`, `D=350,594`, `C=301,714` vs `301,689`, only +25 tokens).
2. **No request-parameter or truncation shift:** `anthropic_client.py` kept identical request payloads; raising `max_completion_tokens` (`16,384` → `32,768` for C/D) was never triggered because **0** requests hit `max_tokens`.
3. **Observed metric shift is driven by upstream model verbosity / non-determinism:** Although the gateway alias and response model both report `cx/gpt-6-luna` / `gpt-6-luna`, completion tokens nearly **doubled** (`64,085` → `124,941`, +95%) alongside more aggressive flagging on clean controls (`18–20%` → `30–38%`) and higher recall on Config B (`56.36%` → `65.45%`). This confirms **historical metrics cannot be assumed equivalent across time without re-measurement**, even with unchanged prompts.
4. **Hardcoded metadata label note:** Individual triage provenance records inside Config C checkpoints still carry the legacy default alias string `triaged_by: "claude-sonnet-4-6"`; the authoritative model identity is recorded in `run_metadata.json` and `token_log.jsonl` (`cx/gpt-6-luna` / `gpt-6-luna`).
5. **Guardrail wrapper scope note:** The benchmark harness (`EvaluationRunner`) invokes `ConfigBAuditEngine`, `ConfigCHybridReviewEngine`, and `ConfigBResponseParser` directly on single benchmark files, bypassing the production `DispatcherAuditProcessor` diff-filtering/redaction/budget wrapper (`src/auditor/llm/guardrails.py`). Therefore `guardrail_rejected=0` in these checkpoints reflects the raw evaluation path, while `guardrails.py` is exercised and verified in the API/batch pipeline regression suite (`22/22` passed).

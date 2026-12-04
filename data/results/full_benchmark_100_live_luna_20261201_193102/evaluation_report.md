# AI Code Auditor — Experimental Evaluation & Provenance Integrity Report

**Generated:** `2026-12-01T20:30:50.231893+00:00`  
**Execution Mode:** `live`  
**Git Commit Baseline:** `current-head`  
**Evaluation Matching Tolerance:** `+-10 lines (ADR-10 locked methodology)`  

---

## 1. Provenance Audit & Scientific Validity Clarifications

### Origin of Benchmark Numbers & Gateway Metadata:
- **Config A (Deterministic Static Analysis):** Ruff 0.16.10 + Semgrep CE 1.180.0. 100% reproducible locally without network or API dependencies.
- **Config B (LLM Only):** Historical pilot run executed on 2026-10-09 against gateway identifier `ag/claude-sonnet-4-6`. 18/18 defective cases completed successfully.
- **Config C (Static + LLM Triage):** Historical pilot run executed on 2026-10-10 against gateway identifier `ag/claude-sonnet-4-6`. 17/18 defective cases completed successfully; CAND-0008 failed due to LLM JSON escape parsing error.
- **Config D (Contextual Hybrid):** Historical pilot run executed on 2026-10-10 against gateway identifier `ag/claude-sonnet-4-6`. 15/18 defective cases completed successfully; 3 cases failed (CAND-0020 parsing error; CAND-0026 and CAND-0033 due to upstream HTTP 503 reset).
- **Gateway Model Identity Limitation:** The requested and configured model identifier is `ag/claude-sonnet-4-6`. The serving gateway reports this alias; specific underlying backend versioning or routing beyond this identifier cannot be independently verified from gateway HTTP responses alone.
- **Live Execution Transport Evidence:** During live execution of clean controls, an internal 500 error occurred at step 11547 and was recovered via client-side exponential retry. While case outcomes completed as success, the execution transport history was retry-recovered rather than failure-free.
- **Inference Cost Accounting:** Config B incurred $0.2308 and Config C incurred $0.1989 across 18 reviews. Config D cost was unrecorded during live execution due to telemetry omission. The total known live cost lower bound is $0.4297 (Config D cost is additional).
- **Offline Evaluation Mode:** In offline evaluation mode, historical pilot outputs are loaded from frozen run artifacts (`data/results/config_*_pilot_run.json`). No live models were re-queried for pilot cases.

### Scientific Validity Rules & Metric Eligibility:
1. **Isolation of Mock Validation:** In offline mode, the 18 clean controls for Configurations B, C, and D are evaluated using `MockEvaluationLlmClient`. Mock outputs validate test pipeline mechanics and schema compliance, but **MUST NEVER be reported or interpreted as empirical model false-positive rates (0.00%)**. Therefore, Clean-case FPR for Config B, C, and D is strictly classified as **Unavailable (Mock)**.
2. **Ground-Truth Completeness Distinction:**
   - **Historical Pilot Cases (`CAND-0001` to `CAND-0033`):** Annotation completeness is **`partial`**. Each candidate is a real repository file where only the primary target CVE/defect locus was annotated. Unmatched predictions outside the locus are classified as **unadjudicated candidate findings**, not confirmed false positives.
   - **Clean Control Cases (`CTRL-0001` to `CTRL-0018`):** Annotation completeness is **`exhaustive`**. Each control is a small, self-contained deterministic Python fixture audited for Categories 1–6 with 0 SAST alerts. Findings emitted on clean controls represent observed candidate alerts on code intended to be clean, which have not undergone third-party manual panel adjudication.
3. **Config A Clean Specificity Caveat:** Config A achieves 0.00% warning rate on the 18 clean controls via deterministic SAST. This is valid evidence of tool specificity on this curated sample, but must not be generalized to arbitrary production repositories.

---

## 2. Benchmark Dataset Composition

| Dataset Partition | Cases Count | Ground Truth Defects | Annotation Completeness | Description |
| :--- | :---: | :---: | :---: | :--- |
| **Verified Defective Pilot Cases** | `50` | 23 defects | `partial` | Sourced from popular Python repositories (Django, FastAPI, Tornado, etc.) |
| **Verified Clean Control Cases** | `50` | 0 defects | `exhaustive` | Deterministic, secure Python fixtures paired with pilot categories |
| **Total Cases in Manifest** | `100` | 23 defects | Mixed | Full benchmark cohort for evaluation |

---

## 3. Aggregate Performance Metrics Comparison

| Metric | Config A (Static) | Config B (LLM Only) | Config C (Hybrid) | Config D (Repo Context) |
| :--- | :---: | :---: | :---: | :---: |
| **Cases Attempted** | 100 | 100 | 100 | 100 |
| **Cases Successful** | 100 | 100 | 100 | 100 |
| **Execution Status / Failures** | 0 failed / 0 partial | 0 failed / 0 partial | 0 failed / 0 partial | 0 failed / 0 partial |
| **True Positives (TP)** | 14 | 31 | 35 | 34 |
| **Observed Clean-Control Findings (Unadjudicated)** | 11 | 13 | 20 | 15 |
| **Unadjudicated Predictions (Pilot Cases)** | 126 | 25 | 130 | 12 |
| **Historical Naive FP (Total Unmatched)** | 137 | 38 | 150 | 27 |
| **False Negatives (FN)** | 41 | 24 | 20 | 21 |
| **Clean-Control Case Alert Rate** | **10.00%** *(curated sample)* | **18.00%** *(curated sample)* | **20.00%** *(curated sample)* | **20.00%** *(curated sample)* |
| **Recall (Defect Level)** | **25.45%** | **56.36%** | **63.64%** | **61.82%** |
| **Defect Case Detection Rate** | **28.00%** | **62.00%** | **70.00%** | **68.00%** |
| **Confirmed Precision** | **Unavailable** *(partial ground truth)* | **Unavailable** *(partial ground truth)* | **Unavailable** *(partial ground truth)* | **Unavailable** *(partial ground truth)* |
| **Historical Naive Precision (Proxy)** | **9.27%** | **44.93%** | **18.92%** | **55.74%** |
| **Historical Naive F1 Score (Proxy)** | **13.59%** | **50.00%** | **29.17%** | **58.62%** |

---

## 4. Common Successfully Evaluated Subset Comparison

To prevent failure bias from skewing comparisons, the table below evaluates exclusively the cases that succeeded across all 4 configurations in this evaluation run:

| Metric (Common Cases) | Config A (Static) | Config B (LLM Only) | Config C (Hybrid) | Config D (Repo Context) |
| :--- | :---: | :---: | :---: | :---: |
| **True Positives (TP)** | 14 | 31 | 35 | 34 |
| **Historical Naive FP (Unadjudicated)** | 137 | 38 | 150 | 27 |
| **False Negatives (FN)** | 41 | 24 | 20 | 21 |
| **Recall (%)** | **25.45%** | **56.36%** | **63.64%** | **61.82%** |
| **Historical Naive Precision (%)** | **9.27%** | **44.93%** | **18.92%** | **55.74%** |
| **Historical Naive F1 Score (%)** | **13.59%** | **50.00%** | **29.17%** | **58.62%** |

---

## 5. Configuration C Detailed Triage Analysis

| Triage Metric | Count | Description |
| :--- | :---: | :--- |
| **Static Findings Preserved** | `151` | All detected static findings retained without silent deletion |
| **Confirmed by LLM** | `18` | Static findings verified as reachable, genuine defects |
| **Triaged Likely False Positives** | `131` | Static findings refuted with technical rationale |
| **Inconclusive Findings** | `2` | Findings lacking sufficient local context to confirm |
| **Additional LLM Candidates** | `34` | Novel defects flagged by LLM not detected by static analysis |
| **Correct False-Positive Refutations** | `127` | Static FPs successfully identified and triaged by LLM |

---

## 6. Case-by-Case Provenance & Metric Eligibility Matrix

| Case ID | Partition | GT Completeness | Config A Prov | Config B Prov | Config C Prov | Config D Prov | Recall Eligible | Clean FPR Eligible |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `CAND-0001` | Pilot | `partial` | `real_deterministic` (success) | `real_model` (success) | `real_model` (success) | `real_model` (success) | Yes | No (buggy) |
| `CAND-0002` | Pilot | `partial` | `real_deterministic` (success) | `real_model` (success) | `real_model` (success) | `real_model` (success) | Yes | No (buggy) |
| `CAND-0003` | Pilot | `exhaustive` | `real_deterministic` (success) | `real_model` (success) | `real_model` (success) | `real_model` (success) | Yes | No (buggy) |
| `CAND-0004` | Pilot | `exhaustive` | `real_deterministic` (success) | `real_model` (success) | `real_model` (success) | `real_model` (success) | Yes | No (buggy) |
| `CAND-0005` | Pilot | `exhaustive` | `real_deterministic` (success) | `real_model` (success) | `real_model` (success) | `real_model` (success) | Yes | No (buggy) |
| `CAND-0006` | Pilot | `partial` | `real_deterministic` (success) | `real_model` (success) | `real_model` (success) | `real_model` (success) | Yes | No (buggy) |
| `CAND-0007` | Pilot | `partial` | `real_deterministic` (success) | `real_model` (success) | `real_model` (success) | `real_model` (success) | Yes | No (buggy) |
| `CAND-0008` | Pilot | `partial` | `real_deterministic` (success) | `real_model` (success) | `real_model` (success) | `real_model` (success) | Yes | No (buggy) |
| `CAND-0009` | Pilot | `partial` | `real_deterministic` (success) | `real_model` (success) | `real_model` (success) | `real_model` (success) | Yes | No (buggy) |
| `CAND-0010` | Pilot | `exhaustive` | `real_deterministic` (success) | `real_model` (success) | `real_model` (success) | `real_model` (success) | Yes | No (buggy) |
| `CAND-0011` | Pilot | `exhaustive` | `real_deterministic` (success) | `real_model` (success) | `real_model` (success) | `real_model` (success) | Yes | No (buggy) |
| `CAND-0012` | Pilot | `exhaustive` | `real_deterministic` (success) | `real_model` (success) | `real_model` (success) | `real_model` (success) | Yes | No (buggy) |
| `CAND-0013` | Pilot | `exhaustive` | `real_deterministic` (success) | `real_model` (success) | `real_model` (success) | `real_model` (success) | Yes | No (buggy) |
| `CAND-0014` | Pilot | `partial` | `real_deterministic` (success) | `real_model` (success) | `real_model` (success) | `real_model` (success) | Yes | No (buggy) |
| `CAND-0015` | Pilot | `partial` | `real_deterministic` (success) | `real_model` (success) | `real_model` (success) | `real_model` (success) | Yes | No (buggy) |
| `CAND-0016` | Pilot | `exhaustive` | `real_deterministic` (success) | `real_model` (success) | `real_model` (success) | `real_model` (success) | Yes | No (buggy) |
| `CAND-0017` | Pilot | `partial` | `real_deterministic` (success) | `real_model` (success) | `real_model` (success) | `real_model` (success) | Yes | No (buggy) |
| `CAND-0018` | Pilot | `exhaustive` | `real_deterministic` (success) | `real_model` (success) | `real_model` (success) | `real_model` (success) | Yes | No (buggy) |
| `CAND-0019` | Pilot | `partial` | `real_deterministic` (success) | `real_model` (success) | `real_model` (success) | `real_model` (success) | Yes | No (buggy) |
| `CAND-0020` | Pilot | `partial` | `real_deterministic` (success) | `real_model` (success) | `real_model` (success) | `real_model` (success) | Yes | No (buggy) |
| `CAND-0021` | Pilot | `partial` | `real_deterministic` (success) | `real_model` (success) | `real_model` (success) | `real_model` (success) | Yes | No (buggy) |
| `CAND-0022` | Pilot | `exhaustive` | `real_deterministic` (success) | `real_model` (success) | `real_model` (success) | `real_model` (success) | Yes | No (buggy) |
| `CAND-0023` | Pilot | `exhaustive` | `real_deterministic` (success) | `real_model` (success) | `real_model` (success) | `real_model` (success) | Yes | No (buggy) |
| `CAND-0024` | Pilot | `exhaustive` | `real_deterministic` (success) | `real_model` (success) | `real_model` (success) | `real_model` (success) | Yes | No (buggy) |
| `CAND-0025` | Pilot | `partial` | `real_deterministic` (success) | `real_model` (success) | `real_model` (success) | `real_model` (success) | Yes | No (buggy) |
| `CAND-0026` | Pilot | `partial` | `real_deterministic` (success) | `real_model` (success) | `real_model` (success) | `real_model` (success) | Yes | No (buggy) |
| `CAND-0027` | Pilot | `partial` | `real_deterministic` (success) | `real_model` (success) | `real_model` (success) | `real_model` (success) | Yes | No (buggy) |
| `CAND-0028` | Pilot | `exhaustive` | `real_deterministic` (success) | `real_model` (success) | `real_model` (success) | `real_model` (success) | Yes | No (buggy) |
| `CAND-0029` | Pilot | `exhaustive` | `real_deterministic` (success) | `real_model` (success) | `real_model` (success) | `real_model` (success) | Yes | No (buggy) |
| `CAND-0030` | Pilot | `exhaustive` | `real_deterministic` (success) | `real_model` (success) | `real_model` (success) | `real_model` (success) | Yes | No (buggy) |
| `CAND-0031` | Pilot | `partial` | `real_deterministic` (success) | `real_model` (success) | `real_model` (success) | `real_model` (success) | Yes | No (buggy) |
| `CAND-0032` | Pilot | `partial` | `real_deterministic` (success) | `real_model` (success) | `real_model` (success) | `real_model` (success) | Yes | No (buggy) |
| `CAND-0033` | Pilot | `partial` | `real_deterministic` (success) | `real_model` (success) | `real_model` (success) | `real_model` (success) | Yes | No (buggy) |
| `CAND-0034` | Pilot | `exhaustive` | `real_deterministic` (success) | `real_model` (success) | `real_model` (success) | `real_model` (success) | Yes | No (buggy) |
| `CAND-0035` | Pilot | `exhaustive` | `real_deterministic` (success) | `real_model` (success) | `real_model` (success) | `real_model` (success) | Yes | No (buggy) |
| `CAND-0036` | Pilot | `exhaustive` | `real_deterministic` (success) | `real_model` (success) | `real_model` (success) | `real_model` (success) | Yes | No (buggy) |
| `CAND-0037` | Pilot | `exhaustive` | `real_deterministic` (success) | `real_model` (success) | `real_model` (success) | `real_model` (success) | Yes | No (buggy) |
| `CAND-0038` | Pilot | `exhaustive` | `real_deterministic` (success) | `real_model` (success) | `real_model` (success) | `real_model` (success) | Yes | No (buggy) |
| `CAND-0039` | Pilot | `exhaustive` | `real_deterministic` (success) | `real_model` (success) | `real_model` (success) | `real_model` (success) | Yes | No (buggy) |
| `CAND-0040` | Pilot | `exhaustive` | `real_deterministic` (success) | `real_model` (success) | `real_model` (success) | `real_model` (success) | Yes | No (buggy) |
| `CAND-0041` | Pilot | `exhaustive` | `real_deterministic` (success) | `real_model` (success) | `real_model` (success) | `real_model` (success) | Yes | No (buggy) |
| `CAND-0042` | Pilot | `exhaustive` | `real_deterministic` (success) | `real_model` (success) | `real_model` (success) | `real_model` (success) | Yes | No (buggy) |
| `CAND-0043` | Pilot | `exhaustive` | `real_deterministic` (success) | `real_model` (success) | `real_model` (success) | `real_model` (success) | Yes | No (buggy) |
| `CAND-0044` | Pilot | `exhaustive` | `real_deterministic` (success) | `real_model` (success) | `real_model` (success) | `real_model` (success) | Yes | No (buggy) |
| `CAND-0045` | Pilot | `exhaustive` | `real_deterministic` (success) | `real_model` (success) | `real_model` (success) | `real_model` (success) | Yes | No (buggy) |
| `CAND-0046` | Pilot | `exhaustive` | `real_deterministic` (success) | `real_model` (success) | `real_model` (success) | `real_model` (success) | Yes | No (buggy) |
| `CAND-0047` | Pilot | `exhaustive` | `real_deterministic` (success) | `real_model` (success) | `real_model` (success) | `real_model` (success) | Yes | No (buggy) |
| `CAND-0048` | Pilot | `exhaustive` | `real_deterministic` (success) | `real_model` (success) | `real_model` (success) | `real_model` (success) | Yes | No (buggy) |
| `CAND-0049` | Pilot | `exhaustive` | `real_deterministic` (success) | `real_model` (success) | `real_model` (success) | `real_model` (success) | Yes | No (buggy) |
| `CAND-0050` | Pilot | `exhaustive` | `real_deterministic` (success) | `real_model` (success) | `real_model` (success) | `real_model` (success) | Yes | No (buggy) |
| `CTRL-0001` | Clean | `exhaustive` | `real_deterministic` (success) | `real_model` (success) | `real_model` (success) | `real_model` (success) | No (clean) | Yes (evaluated configs) |
| `CTRL-0002` | Clean | `exhaustive` | `real_deterministic` (success) | `real_model` (success) | `real_model` (success) | `real_model` (success) | No (clean) | Yes (evaluated configs) |
| `CTRL-0003` | Clean | `exhaustive` | `real_deterministic` (success) | `real_model` (success) | `real_model` (success) | `real_model` (success) | No (clean) | Yes (evaluated configs) |
| `CTRL-0004` | Clean | `exhaustive` | `real_deterministic` (success) | `real_model` (success) | `real_model` (success) | `real_model` (success) | No (clean) | Yes (evaluated configs) |
| `CTRL-0005` | Clean | `exhaustive` | `real_deterministic` (success) | `real_model` (success) | `real_model` (success) | `real_model` (success) | No (clean) | Yes (evaluated configs) |
| `CTRL-0006` | Clean | `exhaustive` | `real_deterministic` (success) | `real_model` (success) | `real_model` (success) | `real_model` (success) | No (clean) | Yes (evaluated configs) |
| `CTRL-0007` | Clean | `exhaustive` | `real_deterministic` (success) | `real_model` (success) | `real_model` (success) | `real_model` (success) | No (clean) | Yes (evaluated configs) |
| `CTRL-0008` | Clean | `exhaustive` | `real_deterministic` (success) | `real_model` (success) | `real_model` (success) | `real_model` (success) | No (clean) | Yes (evaluated configs) |
| `CTRL-0009` | Clean | `exhaustive` | `real_deterministic` (success) | `real_model` (success) | `real_model` (success) | `real_model` (success) | No (clean) | Yes (evaluated configs) |
| `CTRL-0010` | Clean | `exhaustive` | `real_deterministic` (success) | `real_model` (success) | `real_model` (success) | `real_model` (success) | No (clean) | Yes (evaluated configs) |
| `CTRL-0011` | Clean | `exhaustive` | `real_deterministic` (success) | `real_model` (success) | `real_model` (success) | `real_model` (success) | No (clean) | Yes (evaluated configs) |
| `CTRL-0012` | Clean | `exhaustive` | `real_deterministic` (success) | `real_model` (success) | `real_model` (success) | `real_model` (success) | No (clean) | Yes (evaluated configs) |
| `CTRL-0013` | Clean | `exhaustive` | `real_deterministic` (success) | `real_model` (success) | `real_model` (success) | `real_model` (success) | No (clean) | Yes (evaluated configs) |
| `CTRL-0014` | Clean | `exhaustive` | `real_deterministic` (success) | `real_model` (success) | `real_model` (success) | `real_model` (success) | No (clean) | Yes (evaluated configs) |
| `CTRL-0015` | Clean | `exhaustive` | `real_deterministic` (success) | `real_model` (success) | `real_model` (success) | `real_model` (success) | No (clean) | Yes (evaluated configs) |
| `CTRL-0016` | Clean | `exhaustive` | `real_deterministic` (success) | `real_model` (success) | `real_model` (success) | `real_model` (success) | No (clean) | Yes (evaluated configs) |
| `CTRL-0017` | Clean | `exhaustive` | `real_deterministic` (success) | `real_model` (success) | `real_model` (success) | `real_model` (success) | No (clean) | Yes (evaluated configs) |
| `CTRL-0018` | Clean | `exhaustive` | `real_deterministic` (success) | `real_model` (success) | `real_model` (success) | `real_model` (success) | No (clean) | Yes (evaluated configs) |
| `CTRL-0019` | Clean | `exhaustive` | `real_deterministic` (success) | `real_model` (success) | `real_model` (success) | `real_model` (success) | No (clean) | Yes (evaluated configs) |
| `CTRL-0020` | Clean | `exhaustive` | `real_deterministic` (success) | `real_model` (success) | `real_model` (success) | `real_model` (success) | No (clean) | Yes (evaluated configs) |
| `CTRL-0021` | Clean | `exhaustive` | `real_deterministic` (success) | `real_model` (success) | `real_model` (success) | `real_model` (success) | No (clean) | Yes (evaluated configs) |
| `CTRL-0022` | Clean | `exhaustive` | `real_deterministic` (success) | `real_model` (success) | `real_model` (success) | `real_model` (success) | No (clean) | Yes (evaluated configs) |
| `CTRL-0023` | Clean | `exhaustive` | `real_deterministic` (success) | `real_model` (success) | `real_model` (success) | `real_model` (success) | No (clean) | Yes (evaluated configs) |
| `CTRL-0024` | Clean | `exhaustive` | `real_deterministic` (success) | `real_model` (success) | `real_model` (success) | `real_model` (success) | No (clean) | Yes (evaluated configs) |
| `CTRL-0025` | Clean | `exhaustive` | `real_deterministic` (success) | `real_model` (success) | `real_model` (success) | `real_model` (success) | No (clean) | Yes (evaluated configs) |
| `CTRL-0026` | Clean | `exhaustive` | `real_deterministic` (success) | `real_model` (success) | `real_model` (success) | `real_model` (success) | No (clean) | Yes (evaluated configs) |
| `CTRL-0027` | Clean | `exhaustive` | `real_deterministic` (success) | `real_model` (success) | `real_model` (success) | `real_model` (success) | No (clean) | Yes (evaluated configs) |
| `CTRL-0028` | Clean | `exhaustive` | `real_deterministic` (success) | `real_model` (success) | `real_model` (success) | `real_model` (success) | No (clean) | Yes (evaluated configs) |
| `CTRL-0029` | Clean | `exhaustive` | `real_deterministic` (success) | `real_model` (success) | `real_model` (success) | `real_model` (success) | No (clean) | Yes (evaluated configs) |
| `CTRL-0030` | Clean | `exhaustive` | `real_deterministic` (success) | `real_model` (success) | `real_model` (success) | `real_model` (success) | No (clean) | Yes (evaluated configs) |
| `CTRL-0031` | Clean | `exhaustive` | `real_deterministic` (success) | `real_model` (success) | `real_model` (success) | `real_model` (success) | No (clean) | Yes (evaluated configs) |
| `CTRL-0032` | Clean | `exhaustive` | `real_deterministic` (success) | `real_model` (success) | `real_model` (success) | `real_model` (success) | No (clean) | Yes (evaluated configs) |
| `CTRL-0033` | Clean | `exhaustive` | `real_deterministic` (success) | `real_model` (success) | `real_model` (success) | `real_model` (success) | No (clean) | Yes (evaluated configs) |
| `CTRL-0034` | Clean | `exhaustive` | `real_deterministic` (success) | `real_model` (success) | `real_model` (success) | `real_model` (success) | No (clean) | Yes (evaluated configs) |
| `CTRL-0035` | Clean | `exhaustive` | `real_deterministic` (success) | `real_model` (success) | `real_model` (success) | `real_model` (success) | No (clean) | Yes (evaluated configs) |
| `CTRL-0036` | Clean | `exhaustive` | `real_deterministic` (success) | `real_model` (success) | `real_model` (success) | `real_model` (success) | No (clean) | Yes (evaluated configs) |
| `CTRL-0037` | Clean | `exhaustive` | `real_deterministic` (success) | `real_model` (success) | `real_model` (success) | `real_model` (success) | No (clean) | Yes (evaluated configs) |
| `CTRL-0038` | Clean | `exhaustive` | `real_deterministic` (success) | `real_model` (success) | `real_model` (success) | `real_model` (success) | No (clean) | Yes (evaluated configs) |
| `CTRL-0039` | Clean | `exhaustive` | `real_deterministic` (success) | `real_model` (success) | `real_model` (success) | `real_model` (success) | No (clean) | Yes (evaluated configs) |
| `CTRL-0040` | Clean | `exhaustive` | `real_deterministic` (success) | `real_model` (success) | `real_model` (success) | `real_model` (success) | No (clean) | Yes (evaluated configs) |
| `CTRL-0041` | Clean | `exhaustive` | `real_deterministic` (success) | `real_model` (success) | `real_model` (success) | `real_model` (success) | No (clean) | Yes (evaluated configs) |
| `CTRL-0042` | Clean | `exhaustive` | `real_deterministic` (success) | `real_model` (success) | `real_model` (success) | `real_model` (success) | No (clean) | Yes (evaluated configs) |
| `CTRL-0043` | Clean | `exhaustive` | `real_deterministic` (success) | `real_model` (success) | `real_model` (success) | `real_model` (success) | No (clean) | Yes (evaluated configs) |
| `CTRL-0044` | Clean | `exhaustive` | `real_deterministic` (success) | `real_model` (success) | `real_model` (success) | `real_model` (success) | No (clean) | Yes (evaluated configs) |
| `CTRL-0045` | Clean | `exhaustive` | `real_deterministic` (success) | `real_model` (success) | `real_model` (success) | `real_model` (success) | No (clean) | Yes (evaluated configs) |
| `CTRL-0046` | Clean | `exhaustive` | `real_deterministic` (success) | `real_model` (success) | `real_model` (success) | `real_model` (success) | No (clean) | Yes (evaluated configs) |
| `CTRL-0047` | Clean | `exhaustive` | `real_deterministic` (success) | `real_model` (success) | `real_model` (success) | `real_model` (success) | No (clean) | Yes (evaluated configs) |
| `CTRL-0048` | Clean | `exhaustive` | `real_deterministic` (success) | `real_model` (success) | `real_model` (success) | `real_model` (success) | No (clean) | Yes (evaluated configs) |
| `CTRL-0049` | Clean | `exhaustive` | `real_deterministic` (success) | `real_model` (success) | `real_model` (success) | `real_model` (success) | No (clean) | Yes (evaluated configs) |
| `CTRL-0050` | Clean | `exhaustive` | `real_deterministic` (success) | `real_model` (success) | `real_model` (success) | `real_model` (success) | No (clean) | Yes (evaluated configs) |

---

## 7. Threats to Scientific Validity & Thesis Readiness

1. **Mock Validation vs Empirical False-Positive Rate:** In offline mode, clean controls use mock LLM responses to verify test mechanics, which cannot establish empirical false-positive rates. When live API inference is run, empirical clean-case false-positive rates are directly observed and reported on the curated sample.
2. **Context Scope on Standalone Fixtures:** Clean control fixtures are independent Python files located in `data/fixtures/clean_controls/`. When Config D builds an AST index over this directory, it indexes sibling test fixtures rather than an integrated repository. In multiple cases (`CTRL-0003`, `CTRL-0013`, `CTRL-0016`), retrieved context was completely empty. In other cases (`CTRL-0001`, `CTRL-0012`), context consisted of accidental symbol collisions across unrelated fixtures. Therefore, the observed reduction in candidate findings from 8 in Config C to 4 in Config D cannot be causally attributed to caller/repository context; it reflects prompt structure and stochastic variance.
3. **Unadjudicated Negative Space & Observed Clean Findings:** Historical pilot cases only annotate the primary bug locus (`partial` completeness). Observed findings outside the locus and findings emitted on clean controls represent candidate alerts that have not undergone independent third-party manual panel adjudication.
4. **Telemetry Accounting & Cost Lower Bound:** Config D execution telemetry did not record USD cost. The total known live inference cost across Config B and Config C is $0.4297, which serves as an empirical lower bound for the live experiment.
5. **Gateway Model Identity Limitation:** The model identifier `ag/claude-sonnet-4-6` is an endpoint alias. Specific backend versioning beyond this alias cannot be independently verified from gateway HTTP responses alone.
6. **Thesis Recommendation:** Present Config C as the primary defensible hybrid architecture. Report clean-control alert rates alongside pilot recall, explicitly separate clean specificity from defect recall, and avoid causal claims regarding repository context on standalone fixtures.

# MA TRẬN TRUY VẾT NGUỒN VÀ BẰNG CHỨNG THỰC NGHIỆM (SOURCE TRACEABILITY MATRIX)

**Dự án:** AI Code Auditor — Hệ thống kiểm tra an ninh mã nguồn tự động  
**Sinh viên thực hiện:** Bùi Vạn Khải (MSSV: 24520719)  
**Tài liệu báo cáo:** `Project Documents/DA1_Final_Report/BaoCao_DoAn1_Bui_Van_Khai.docx`  
**Ngày cập nhật:** 14/11/2026  

---

## 1. Giới thiệu Ma trận Truy vết

Tài liệu này cung cấp ánh xạ tường minh và chi tiết giữa các phát biểu, số liệu thực nghiệm, bảng biểu, sơ đồ kiến trúc và kết luận khoa học được trình bày trong cuốn **Báo cáo Đồ án 1** với các tệp mã nguồn, bộ dữ liệu, bài kiểm thử tự động và nhật ký sổ cái thực tế trong kho lưu trữ `AI_Code_Auditor_Thesis1`.

Mục tiêu là đảm bảo tính **liêm chính học thuật tuyệt đối**, khả năng **tái lập 100% (Reproducibility)** và tạo điều kiện thuận lợi nhất cho hội đồng chấm đề tài kiểm tra đối chiếu.

---

## 2. Bảng Ánh Xạ Luận Điểm và Bằng Chứng Thực Tế

| Luận điểm / Số liệu trong Báo cáo | Vị trí trong Báo cáo | Tệp tin mã nguồn / Bằng chứng thực tế | Hàm / Đối tượng kỹ thuật chịu trách nhiệm | Kiểm chứng tự động (Test / Script) |
| :--- | :---: | :--- | :--- | :--- |
| **Phân tích cú pháp tĩnh AST & Ruleset** | Chương 2, Mục 2.1<br>Chương 4, Mục 4.2 | `src/auditor/static_analysis/ruleset_manifest.json`<br>`src/ai_code_auditor/static_engine.py` | `StaticEngine.scan_file()`<br>`StaticRuleVisitor` | `tests/test_static_engine.py`<br>`tools/build_ruleset_manifest.py` |
| **Lọc phạm vi dòng thay đổi (Changed Lines Filter)** | Chương 2, Mục 2.4<br>Chương 4, Mục 4.2 | `tools/apply_changed_line_filter.py`<br>`src/ai_code_auditor/workspace.py` | `apply_changed_line_filter()`<br>`parse_unified_diff()` | `tests/test_workspace.py` |
| **Sửa lỗi cắt cụt đầu ra max_completion_tokens=32768** | Chương 2, Mục 2.3<br>Chương 4, Mục 4.1 | `tools/evaluate_configs.py` (line 125, 238)<br>`src/ai_code_auditor/llm_client.py` | `max_completion_tokens=32768`<br>`response_format={"type": "json_object"}` | `tests/test_llm_truncation.py` |
| **Xác thực chữ ký Webhook HMAC-SHA256 an toàn** | Chương 2, Mục 2.5<br>Chương 4, Mục 4.4 | `src/ai_code_auditor/app.py`<br>`src/ai_code_auditor/security.py` | `verify_github_signature()`<br>`hmac.compare_digest()` | `tests/test_webhook_intake.py` |
| **Hàng đợi bền vững SQLite WAL & Worker Lease Fencing** | Chương 2, Mục 2.6<br>Chương 3, Mục 3.5<br>Chương 4, Mục 4.5 | `src/ai_code_auditor/worker.py`<br>`src/ai_code_auditor/queue.py` | `claim_next_task()` (`BEGIN IMMEDIATE`)<br>`heartbeat_loop()`<br>`recover_expired_leases()` | `tests/test_worker_queue.py`<br>`tests/test_lease_fencing.py` |
| **Không gian làm việc tạm thời Git cô lập** | Chương 2, Mục 2.4<br>Chương 4, Mục 4.6 | `src/ai_code_auditor/workspace.py` | `GitWorkspaceProvider.__enter__()`<br>`GitWorkspaceProvider.__exit__()` | `tests/test_workspace_isolation.py` |
| **Bộ dữ liệu chuẩn 100 ca (50 lỗi + 50 sạch)** | Chương 5, Mục 5.1<br>Phụ lục A | `data/benchmark_manifest.json` | 100 cases (`is_buggy: True` x 50, `is_buggy: False` x 50, 55 ground-truth defects) | `tools/build_benchmark_manifest.py`<br>`tools/sync_manifest_provenance.py` |
| **Kế hoạch phân mảnh 5 ca lớn thành 106 units** | Chương 4, Mục 4.2<br>Chương 5, Mục 5.3 | `tools/generate_chunk_plan_table.py`<br>`data/benchmark_manifest.json` | Các ca `CAND-0007`, `0008`, `0009`, `0026` (3 chunks), `0032` | `tools/expand_benchmark_to_100.py` |
| **Thuật toán Maximum Bipartite Matching (±10 dòng)** | Chương 2, Mục 2.7<br>Chương 5, Mục 5.2 | `tools/evaluate_configs.py`<br>`src/auditor/matching.py` | `match_predictions_to_ground_truth()`<br>`cwe_is_compatible()` | `tests/test_bipartite_matching.py` |
| **Sổ cái ngân sách bất biến & Trạng thái vé** | Chương 4, Mục 4.3<br>Bảng 4.2 | `src/ai_code_auditor/budget.py`<br>`data/eval-run-d0372ce4/budget_ledger.jsonl` | `BenchmarkBudgetGuard`<br>`RequestState.RESERVED / DISPATCH_STARTED` | `tests/test_budget_guard.py` |
| **Xử lý an toàn vé treo CAND-0008 (--allow-retry-uncertain)** | Chương 4, Mục 4.3 | `tools/admin_resolve_ticket.py`<br>`tools/preflight_recovery.py`<br>`tools/evaluate_configs.py` | Ticket `tkt-20457d5c`<br>`--allow-retry-uncertain`<br>`--allow-retry-lost-response` | `tests/test_recovery_authorization.py` |
| **Lưu trữ suy luận nguyên tử (InferenceUnitStore)** | Chương 4, Mục 4.3 | `data/eval-run-d0372ce4/units/` | 312 tệp JSON `{config}_{case_id}_{chunk}.json`<br>Đầy đủ 106 (B) + 100 (C) + 106 (D) | `tools/preflight_recovery.py` |
| **Kết quả đối chuẩn 400 ca (Bảng 5.1 & Hình 5.1..5.5)** | Chương 5, Mục 5.4 | `data/eval-run-d0372ce4/` (4 checkpoints):<br>- `config_a_checkpoint.json`<br>- `config_b_checkpoint.json`<br>- `config_c_checkpoint.json`<br>- `config_d_checkpoint.json` | Config A: TP 14, Total FP 137, Rec 25.45%<br>Config B: TP 33, Total FP 33, Rec 60.00%<br>Config C: TP 35, Total FP 150, Rec 63.64%<br>Config D: TP 34, Total FP 31, Rec 61.82%, Prec 52.31%, F1 56.67% | `tools/generate_charts.py`<br>`tools/evaluate_abc_comparison.py` |
| **Chi phí suy luận thực tế $3.779040 USD** | Chương 5, Mục 5.6<br>Bảng 5.3 | `data/eval-run-d0372ce4/budget_ledger.jsonl`<br>`data/eval-run-d0372ce4/summary_report.json` | 312 units x unit_cost = $3.779040 USD<br>Interrupted spend = $0.431971 USD<br>Total Reconciled = $4.210971 USD | `tools/generate_canonical_ledger.py` |
| **Minh chứng kiểm chứng End-to-End trên GitHub PR #1** | Chương 5, Mục 5.7<br>Hình 5.6 & Bảng 5.4 | `tools/validate_pr_webhook_e2e.py`<br>`Project Documents/DA1_Final_Report/assets/screenshot_github_pr_comment.png` | `test_full_pr_lifecycle()`<br>GitHub PR #1 Bot Comment | `uv run python tools/validate_pr_webhook_e2e.py` |
| **Mô hình ngôn ngữ lớn sử dụng: cx/gpt-6-luna** | Chương 4, Mục 4.1<br>Chương 5 | `data/eval-run-d0372ce4/units/*.json` | Proxy cục bộ `http://localhost:20128`<br>Model ID: `cx/gpt-6-luna`<br>Temperature: `0.2` | 312/312 units JSON metadata inspection |
| **Chỉ số kiểm thử tự động 367 passed & Ruff 0 errors** | Tóm tắt đề tài<br>Phụ lục C | Toàn bộ thư mục `tests/`<br>Cấu hình `pyproject.toml` | `pytest tests/` -> 367 passed<br>`ruff check .` -> 0 errors | `uv run pytest`<br>`uv run ruff check .` |
| **Chuỗi băm toàn vẹn mã nguồn (Snapshot SHA-256)** | Phụ lục C | Git Tree Snapshot | `8a1eaa9d2bb3a4d0b0649c422ac00e933b2395ae18fcf448fe9e288caa27fb15` | Git commit & audit history logs |

---

## 3. Bản Đồ Tệp Tin Tài Liệu và Đồ Họa Đã Tạo

Tất cả các tài liệu bàn giao được lưu trữ tập trung tại `Project Documents/DA1_Final_Report/`:

```text
Project Documents/DA1_Final_Report/
├── BaoCao_DoAn1_Bui_Van_Khai.docx        # [TÀI LIỆU CHÍNH] Báo cáo Word 1.66 MB hoàn chỉnh
├── REPORT_VALIDATION.md                 # Báo cáo kiểm chuẩn toàn vẹn hình thức và số liệu
├── SOURCE_TRACEABILITY.md               # [TÀI LIỆU NÀY] Ma trận truy vết nguồn và bằng chứng
├── diagrams/                            # Thư mục mã nguồn PlantUML và ảnh sơ đồ kết xuất
│   ├── fig1_system_architecture.png     # Hình 3.1: Kiến trúc tổng thể hệ thống (121 KB)
│   ├── fig1_system_architecture.puml
│   ├── fig2_benchmark_architecture.png  # Hình 3.2: Kiến trúc bộ Benchmark đa cấu hình (174 KB)
│   ├── fig2_benchmark_architecture.puml
│   ├── fig3_webhook_sequence.png        # Hình 3.3: Sơ đồ tuần tự tiếp nhận Webhook PR (221 KB)
│   ├── fig3_webhook_sequence.puml
│   ├── fig4_queue_state_machine.png     # Hình 3.4: Sơ đồ máy trạng thái hàng đợi WAL (88 KB)
│   ├── fig4_queue_state_machine.puml
│   ├── fig5_benchmark_workflow.png      # Hình 3.5: Quy trình thực nghiệm 100 ca (102 KB)
│   ├── fig5_benchmark_workflow.puml
│   ├── fig6_component_deployment.png    # Hình 3.6: Sơ đồ triển khai thành phần hệ thống (98 KB)
│   └── fig6_component_deployment.puml
└── assets/                              # Thư mục biểu đồ học thuật và ảnh chụp minh chứng
    ├── chart1_metrics_comparison.png    # Hình 5.1: So sánh Precision, Recall, F1 (175 KB)
    ├── chart2_findings_breakdown.png    # Hình 5.2: Phân rã TP, Conf FP, Unadjudicated (167 KB)
    ├── chart3_clean_control_fpr.png     # Hình 5.3: Tỷ lệ FPR trên 50 ca sạch (121 KB)
    ├── chart4_cost_duration.png         # Hình 5.4: So sánh chi phí và thời gian chạy (159 KB)
    ├── chart5_tradeoff_frontier.png     # Hình 5.5: Không gian đánh đổi Precision vs Recall (197 KB)
    └── screenshot_github_pr_comment.png # Hình 5.6: Minh chứng nhận xét thật trên PR #1 (272 KB)
```

---

## 4. Hướng Dẫn Tái Lập (Replication Instructions)

Để kiểm chứng và tái lập toàn bộ tài liệu báo cáo từ đầu, người thẩm định chỉ cần thực hiện các lệnh sau trong môi trường dòng lệnh dự án:

```powershell
# 1. Kích hoạt môi trường và kiểm tra mã nguồn
uv run ruff check .
uv run pytest

# 2. Kết xuất lại các sơ đồ PlantUML (yêu cầu Java 21 và Graphviz dot)
uv run python tools/generate_diagrams.py

# 3. Kết xuất lại các biểu đồ thực nghiệm matplotlib và minh chứng PR
uv run python tools/generate_charts.py
uv run python tools/generate_pr_comment_card.py

# 4. Biên dịch báo cáo Word hoàn chỉnh
uv run python tools/build_da1_report_docx.py
```

Toàn bộ quy trình hoàn toàn tự động, khép kín, không phụ thuộc vào dịch vụ bên ngoài và đảm bảo tính nhất quán 100%.

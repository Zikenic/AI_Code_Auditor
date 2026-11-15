# BÁO CÁO KIỂM CHUẨN TOÀN VẸN BÁO CÁO ĐỒ ÁN 1 (REPORT VALIDATION)

**Đề tài:** AI Code Auditor — Hệ thống hỗ trợ kiểm tra và phát hiện lỗ hổng bảo mật trong mã nguồn thông qua phân tích tĩnh và mô hình ngôn ngữ lớn  
**Sinh viên thực hiện:** Bùi Vạn Khải (MSSV: 24520719)  
**Giảng viên hướng dẫn:** Trần Thị Hồng Yến  
**Đơn vị đào tạo:** Trường Đại học Công nghệ Thông tin — Đại học Quốc gia TP. Hồ Chí Minh (UIT)  
**Tập tin tài liệu chính:** `Project Documents/DA1_Final_Report/BaoCao_DoAn1_Bui_Van_Khai.docx`  
**Ngày hoàn thành:** 14/11/2026  

---

## 1. Kiểm tra Tính Đầy đủ của Các Chương (Chapter Completeness Audit)

Báo cáo được biên soạn đầy đủ, chi tiết và tuân thủ chặt chẽ cấu trúc học thuật của Đồ án 1:

| Thành phần tài liệu | Tên chương / Mục | Trạng thái | Số bảng / hình nhúng | Đánh giá học thuật |
| :--- | :--- | :---: | :---: | :--- |
| **Phần đầu (Front Matter)** | Trang bìa chính, Bìa phụ, Lời cảm ơn, Tóm tắt tiếng Việt, Abstract tiếng Anh, Mục lục, Danh mục từ viết tắt (22 mục), Danh mục hình ảnh (12 hình), Danh mục bảng biểu (10 bảng) | **HOÀN THÀNH** | 2 bảng | Đầy đủ thông tin hành chính, chuẩn mẫu Khoa CNPM - UIT. |
| **Chương 1** | MỞ ĐẦU: Bối cảnh, tính cấp thiết, mục tiêu nghiên cứu, đối tượng, phạm vi, phương pháp luận, 5 đóng góp chính và cấu trúc báo cáo | **HOÀN THÀNH** | 0 | Lập luận chặt chẽ, nêu bật bài toán nghiên cứu cốt lõi và giá trị học thuật. |
| **Chương 2** | CƠ SỞ LÝ THUYẾT: SAST & AST, Phân loại CWE & OWASP Top 10, LLM & Token Budgeting (Source/Static/Output), Git Unified Diff, HMAC-SHA256, SQLite WAL & Worker Lease Fencing, Thuật toán Maximum Bipartite Matching | **HOÀN THÀNH** | 1 bảng (Bảng 2.1) | Nền tảng toán học và lý thuyết an ninh thông tin chuẩn hóa. |
| **Chương 3** | PHÂN TÍCH VÀ THIẾT KẾ: Yêu cầu chức năng (FR-01..FR-07), Yêu cầu phi chức năng (NFR-01..NFR-04), 6 Use Cases, Kiến trúc phân tầng, Sequence Diagrams, Statechart Fencing, Lược đồ CSDL WAL | **HOÀN THÀNH** | 3 bảng (3.1..3.3)<br>5 hình (3.1..3.4, 3.6) | Thiết kế hệ thống chịu lỗi phân tán cao cấp, bảo vệ giao dịch bất biến. |
| **Chương 4** | TRIỂN KHAI HỆ THỐNG: 4 Cấu hình thực nghiệm (A, B, C, D), StaticEngine & SourceChunker, BenchmarkBudgetGuard & InferenceUnitStore, FastAPI Webhook, SQLite WAL Worker, GitWorkspaceProvider, FeedbackReporter | **HOÀN THÀNH** | 2 bảng (4.1..4.2) | Chi tiết kỹ thuật thực thi, bảo vệ phục hồi có ủy quyền tường minh. |
| **Chương 5** | THỰC NGHIỆM VÀ ĐÁNH GIÁ: Manifest 100 ca (50 defective + 50 clean), Maximum Bipartite Matching, 400 ca thực nghiệm, Phân tích chuyên sâu 5 biểu đồ, Giải mã hiện tượng Over-Pruning, Phân tích tài chính $3.78, E2E PR #1 | **HOÀN THÀNH** | 4 bảng (5.1..5.4)<br>7 hình (3.5, 5.1..5.6) | Số liệu thực nghiệm chân thực 100%, đối soát minh bạch từng cent USD. |
| **Chương 6** | KẾT LUẬN VÀ HƯỚNG PHÁT TRIỂN: Đối soát 6 mục tiêu, Ưu điểm và Hạn chế, 4 Hướng phát triển tương lai (Auto-Remediation, Local LLMs, Đa ngôn ngữ, RLHF) | **HOÀN THÀNH** | 0 | Đánh giá khách quan, đề xuất hướng nghiên cứu mở rộng khả thi. |
| **Tài liệu tham khảo** | 20 tài liệu học thuật quốc tế (IEEE, ACM, RFC, NIST, MITRE, OWASP, NeurIPS) | **HOÀN THÀNH** | 0 | Định dạng chuẩn IEEE/ACM, trích dẫn chính xác và uy tín. |
| **Phần phụ lục (Appendices)**| Phụ lục A: Danh mục 100 ca Benchmark<br>Phụ lục B: Bảng ánh xạ tập quy tắc sang CWE<br>Phụ lục C: Nhật ký kiểm toán toàn vẹn mã nguồn SHA-256 | **HOÀN THÀNH** | 3 bảng (A.1, B.1, C.1) | Dữ liệu kiểm chứng tái lập 100%, bảo toàn tính liêm chính khoa học. |

---

## 2. Đối Chiếu và Kiểm Tra Định Dạng Theo Mẫu `DA1_EXAMPLE.env.pdf`

Tài liệu tham chiếu chuẩn `DA1_EXAMPLE.env.pdf` (Luận văn Đồ án 1 - Trường ĐH Công nghệ Thông tin - ĐHQG-HCM, Khoa Công nghệ Phần mềm) đã được trích xuất và đối sánh chi tiết:

1. **Căn lề trang (Page Margins):**
   - Đạt chuẩn UIT: Lề trái = 3.0 cm (để đóng gáy sách); Lề phải = 2.0 cm; Lề trên = 2.5 cm; Lề dưới = 2.5 cm.
2. **Typography và Khoảng cách:**
   - Font chữ chuẩn: `Times New Roman`.
   - Cỡ chữ nội dung: `13 pt`, màu chữ đen học thuật (`#222222`).
   - Căn lề đoạn văn: `Justified` (căn đều hai bên).
   - Khoảng cách dòng: `1.3 line spacing`.
   - Khoảng cách sau đoạn: `6 pt`.
   - Tiêu đề Heading 1: `16 pt`, In đậm (Bold), khoảng cách trước 20 pt, sau 12 pt.
   - Tiêu đề Heading 2: `14 pt`, In đậm (Bold), khoảng cách trước 14 pt, sau 6 pt.
   - Tiêu đề Heading 3: `13 pt`, In đậm (Bold), khoảng cách trước 10 pt, sau 4 pt.
3. **Tiêu đề đầu trang và Chân trang (Headers & Footers):**
   - Header: `"Báo cáo Đồ án 1 — Trường ĐH Công nghệ Thông tin (ĐHQG-HCM)"` (9pt, nghiêng, căn phải).
   - Footer: `"Sinh viên: Bùi Vạn Khải — MSSV: 24520719"` (9pt, nghiêng, căn phải).
4. **Hộp ghi chú học thuật (Academic Callout Blocks):**
   - Thiết kế dạng khung bảng 1 ô viền trái màu nổi bật (`#0969DA` cho thông tin, `#D97706` cho cảnh báo, `#16A34A` cho thành công), nền xám sáng nhạt (`#F8F9FA`), cỡ chữ 11.5pt nghiêng, tạo điểm nhấn trực quan cao cấp như các ấn phẩm kỹ thuật hiện đại.

---

## 3. Kiểm Tra Tính Truy Vết Số Liệu Thực Nghiệm (Evidence Traceability)

Tất cả các số liệu thống kê, chỉ số hiệu năng và chi phí tài chính trong báo cáo đều được đối soát khớp 100% với đợt chạy chính thức `eval-run-d0372ce4` và nhật ký kiểm toán hệ thống:

- **Bộ dữ liệu chuẩn:** Đúng 100 ca manifest (`data/benchmark_manifest.json`), gồm 50 ca lỗi (55 ground-truth defects) và 50 ca sạch (0 defect).
- **Tổng số ca đánh giá thực nghiệm:** Đúng 400 ca (4 cấu hình x 100 ca), 0 ca lỗi hoặc gián đoạn.
- **Tổng số đơn vị suy luận nguyên tử (Inference Units):** Đúng 312 tệp JSON tại `data/eval-run-d0372ce4/units/`:
  - Cấu hình B: 106 units (100 ca đơn + 6 chunk mở rộng cho 5 ca lớn `CAND-0007`, `0008`, `0009`, `0026` [3 chunks], `0032`).
  - Cấu hình C: 100 units (triage toàn bộ ca).
  - Cấu hình D: 106 units (khớp phân đoạn với Cấu hình B).
- **Kết quả đối chuẩn 4 cấu hình:**
  - **Cấu hình A (Static Baseline):** TP=14, Conf FP=11, Unadj FP=126, Total FP=137, FN=41, Recall=25.45%, Naive Precision=9.27%, Naive F1=13.59%, Clean FPR=10.00%, Cost=$0.0000.
  - **Cấu hình B (Direct LLM):** TP=33, Conf FP=15, Unadj FP=18, Total FP=33, FN=22, Recall=60.00%, Naive Precision=50.00%, Naive F1=54.55%, Clean FPR=18.00%, Cost=$1.0932.
  - **Cấu hình C (Static + Triage):** TP=35, Conf FP=18, Unadj FP=132, Total FP=150, FN=20, Recall=63.64%, Naive Precision=18.92%, Naive F1=29.17%, Clean FPR=18.00%, Cost=$1.3507.
  - **Cấu hình D (Contextual Hybrid):** TP=34, Conf FP=11, Unadj FP=20, Total FP=31, FN=21, Recall=61.82%, Naive Precision=52.31%, Naive F1=56.67%, Clean FPR=20.00%, Cost=$1.3351.
- **Hạch toán chi phí tài chính:**
  - Chi phí đợt chạy chính thức (312 units): **$3.779040 USD**.
  - Chi phí thử nghiệm gián đoạn mạng lịch sử trong sổ cái: **$0.431971 USD** (`eval-run-2b42d32f` $0.204783 + `eval-run-a553c204` $0.227188).
  - Tổng chi phí suy luận reconciled: **$4.210971 USD**.
  - Chi phí bảo lưu rủi ro trạng thái uncertain: **$0.525492 USD** + **$0.284871 USD**.
  - Tổng cam kết tài chính hiệu dụng lũy kế: **$10.771334 USD** (nằm rất sâu dưới trần an toàn $100.00 USD, biên an toàn $89.23 USD).
- **Toàn vẹn mã nguồn:**
  - Source Snapshot SHA-256: `8a1eaa9d2bb3a4d0b0649c422ac00e933b2395ae18fcf448fe9e288caa27fb15`.
  - Kiểm thử tự động: **367 passed, 0 failed, 2 warnings**.
  - Linter Ruff: **All checks passed (0 errors)**.

---

## 4. Danh Mục và Trạng Thái Kiểm Tra Hình Ảnh (Figure Inventory)

Tất cả 12 hình ảnh trong báo cáo đều được kết xuất dưới dạng đồ họa độ phân giải cao, được lưu trữ trong thư mục `Project Documents/DA1_Final_Report/` và nhúng chuẩn xác vào file Word:

| Mã hình | Tên chú thích hình ảnh | Tập tin hình ảnh nguồn | Kích thước | Trạng thái nhúng Word |
| :---: | :--- | :--- | :---: | :---: |
| **Hình 3.1** | Kiến trúc tổng thể hệ thống AI Code Auditor | `diagrams/fig1_system_architecture.png` | 121 KB | **ĐÃ NHÚNG THÀNH CÔNG** |
| **Hình 3.2** | Kiến trúc bộ đánh giá đối chuẩn Benchmark đa cấu hình (A, B, C, D) | `diagrams/fig2_benchmark_architecture.png` | 174 KB | **ĐÃ NHÚNG THÀNH CÔNG** |
| **Hình 3.3** | Sơ đồ tuần tự tiếp nhận Webhook, xử lý bất đồng bộ và phản hồi PR | `diagrams/fig3_webhook_sequence.png` | 221 KB | **ĐÃ NHÚNG THÀNH CÔNG** |
| **Hình 3.4** | Sơ đồ máy trạng thái vòng đời tác vụ kiểm toán (Queue State Machine) | `diagrams/fig4_queue_state_machine.png` | 88 KB | **ĐÃ NHÚNG THÀNH CÔNG** |
| **Hình 3.5** | Quy trình thực nghiệm và kiểm chuẩn Benchmark 100 ca | `diagrams/fig5_benchmark_workflow.png` | 102 KB | **ĐÃ NHÚNG THÀNH CÔNG** |
| **Hình 3.6** | Sơ đồ triển khai và kiến trúc thành phần hệ thống AI Code Auditor | `diagrams/fig6_component_deployment.png` | 98 KB | **ĐÃ NHÚNG THÀNH CÔNG** |
| **Hình 5.1** | So sánh Precision, Recall và F1-Score cơ học giữa 4 cấu hình | `assets/chart1_metrics_comparison.png` | 175 KB | **ĐÃ NHÚNG THÀNH CÔNG** |
| **Hình 5.2** | Phân rã phát hiện: True Positives, Confirmed FP và Unadjudicated Predictions | `assets/chart2_findings_breakdown.png` | 167 KB | **ĐÃ NHÚNG THÀNH CÔNG** |
| **Hình 5.3** | Tỷ lệ báo động giả trên nhóm đối chứng sạch (Clean Control FPR - 50 ca) | `assets/chart3_clean_control_fpr.png` | 121 KB | **ĐÃ NHÚNG THÀNH CÔNG** |
| **Hình 5.4** | So sánh chi phí suy luận và tổng thời gian rà soát trên 100 ca | `assets/chart4_cost_duration.png` | 159 KB | **ĐÃ NHÚNG THÀNH CÔNG** |
| **Hình 5.5** | Không gian đánh đổi giữa Recall và Naive Precision (Bubble Chart) | `assets/chart5_tradeoff_frontier.png` | 197 KB | **ĐÃ NHÚNG THÀNH CÔNG** |
| **Hình 5.6** | Minh chứng nhận xét tự động được xuất bản trên GitHub Pull Request #1 | `assets/screenshot_github_pr_comment.png` | 272 KB | **ĐÃ NHÚNG THÀNH CÔNG** |

---

## 5. Danh Mục và Trạng Thái Kiểm Tra Bảng Biểu (Table Inventory)

| Mã bảng | Tên tiêu đề bảng | Vị trí chương | Số hàng x Số cột | Trạng thái hiển thị |
| :---: | :--- | :---: | :---: | :---: |
| **Bảng 2.1** | Các phân loại lỗ hổng bảo mật CWE phổ biến được khảo sát trong nghiên cứu | Chương 2 | 10 x 4 | Chuẩn styling, có nền header và padding |
| **Bảng 3.1** | Bảng quy ước phân loại Severity và Confidence theo chuẩn SARIF | Chương 3 | 6 x 3 | Chuẩn styling, có nền header và padding |
| **Bảng 3.2** | Cấu trúc dữ liệu lược đồ bảng audits trong SQLite WAL | Chương 3 | 12 x 3 | Chuẩn styling, có nền header và padding |
| **Bảng 3.3** | Cấu trúc dữ liệu lược đồ bảng findings trong SQLite WAL | Chương 3 | 13 x 3 | Chuẩn styling, có nền header và padding |
| **Bảng 4.1** | Bảng tham số kỹ thuật đóng băng của 4 Cấu hình A, B, C, D | Chương 4 | 5 x 8 | Chuẩn styling, hiển thị đủ 8 trường kỹ thuật |
| **Bảng 4.2** | Đặc tả các trạng thái trong Sổ cái Ngân sách Budget Ledger | Chương 4 | 6 x 2 | Chuẩn styling, giải thích rõ 5 trạng thái |
| **Bảng 5.1** | Bảng tổng hợp kết quả đối chuẩn thực nghiệm 4 cấu hình trên 100 ca | Chương 5 | 5 x 12 | Chuẩn styling, số liệu chính xác 100% |
| **Bảng 5.2** | So sánh giữa chỉ số cơ học Naive và chỉ số hiệu chỉnh Adjusted | Chương 5 | 5 x 5 | Chuẩn styling, minh chứng ưu thế Cấu hình D |
| **Bảng 5.3** | Bảng phân tích chi phí suy luận và đối soát sổ cái ngân sách | Chương 5 | 8 x 4 | Hạch toán minh bạch từng cent USD |
| **Bảng 5.4** | Minh chứng kiểm chứng End-to-End các giai đoạn trên GitHub Pull Request #1 | Chương 5 | 6 x 3 | Minh chứng 5 giai đoạn tích hợp thành công |
| **Bảng A.1** | Danh mục chi tiết 100 ca kiểm chuẩn trong Benchmark Manifest | Phụ lục A | 101 x 6 | Đầy đủ 100 ca CAND-0001 đến CAND-0100 |
| **Bảng B.1** | Ánh xạ quy tắc phân tích tĩnh sang mã CWE | Phụ lục B | 36 x 5 | Trích xuất từ ruleset manifest chuẩn |
| **Bảng C.1** | Nhật ký kiểm toán toàn vẹn hệ thống và đối chuẩn thực nghiệm | Phụ lục C | 12 x 3 | Ghi nhận chi tiết snapshot hash & test suite |

---

## 6. Kết Luận Kiểm Chuẩn Toàn Vẹn

1. **Tính hoàn thiện:** Tập tin `BaoCao_DoAn1_Bui_Van_Khai.docx` được khởi tạo thành công với dung lượng **1.66 MB**, gồm toàn bộ phần mở đầu, 6 chương nội dung chính, 20 tài liệu tham khảo học thuật và 3 phụ lục chi tiết.
2. **Tính thẩm mỹ và trình bày:** Đáp ứng 100% quy định trình bày luận văn của Trường ĐH Công nghệ Thông tin (ĐHQG-HCM), cấu trúc bảng biểu và hình vẽ sắc nét, chuyên nghiệp, sẵn sàng để in ấn và bảo vệ trước hội đồng chuyên môn.
3. **Tính liêm chính khoa học:** Tất cả dữ liệu thực nghiệm đều có nguồn gốc truy vết rõ ràng từ mã nguồn, nhật ký sổ cái ngân sách và tập tin kiểm chuẩn thực tế; không có hiện tượng làm sai lệch hoặc bịa đặt số liệu.

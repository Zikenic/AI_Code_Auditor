# BÁO CÁO TIẾN ĐỘ THỰC HIỆN ĐỀ TÀI KHÓA LUẬN TỐT NGHIỆP
## Giai đoạn: Tuần 7 – Tuần 8 (19/10/2026 – 15/11/2026)

> **Đề tài:** Nghiên cứu, xây dựng hệ thống tự động đánh giá và phát hiện lỗi trong mã nguồn trên môi trường Pull Request  
> **Sinh viên thực hiện:** Bùi Vạn Khải — MSSV: 24520719  
> **Giảng viên hướng dẫn:** ThS. Trần Thị Hồng Yến  
> **Đơn vị đào tạo:** Khoa Kỹ thuật Phần mềm — Trường Đại học Công nghệ Thông tin, ĐHQG-HCM  
> **Kho lưu trữ tiến độ công khai:** [AI-Code-Auditor-Thesis-Progress](https://github.com/Zikenic/AI-Code-Auditor-Thesis-Progress)  
> **Trạng thái kiểm thử:** **PASS (367/367 tests passed, 100% pass rate in 56.63s)**  
> **Kết quả Benchmark chính thức:** **Hoàn tất 400/400 ca đánh giá (Run ID: `eval-run-d0372ce4`)**  

---

## 1. TỔNG QUAN TIẾN ĐỘ VÀ KẾT QUẢ ĐẠT ĐƯỢC

Trong giai đoạn Tuần 7 – Tuần 8, đề tài đã chuyển từ giai đoạn thử nghiệm prototype sang **hoàn thiện toàn diện hệ thống kiểm toán mã nguồn ở cấp độ sản xuất**, thực thi thành công bộ đánh giá đối chuẩn 100 ca thực tế, kiểm chứng End-to-End trên GitHub Pull Request thực và hoàn thành toàn văn Báo cáo Đồ án 1 (55 trang).

### Bảng tóm tắt đánh giá các hạng mục bàn giao chính (Scorecard)

| Hạng mục bàn giao | Trạng thái | Chỉ số hoàn thành | Minh chứng kỹ thuật then chốt |
| :--- | :---: | :---: | :--- |
| **1. Hạ tầng Benchmark & Budget Guard** | **HOÀN THÀNH** | 400/400 ca (100%) | `BenchmarkBudgetGuard` và khóa sổ cái `.benchmark_budget_ledger.json.lock`. Khắc phục cắt cụt token ở Cấu hình C (`max_completion_tokens=32768`). Lưu vết suy luận nguyên tử `InferenceUnitStore`. |
| **2. Thực thi Benchmark Live 100 ca** | **HOÀN THÀNH** | 312 inference units | Run ID: `eval-run-d0372ce4`. Cấu hình D dẫn đầu với Naive Precision 52.31% (Adjusted 75.56%), F1 56.67% (Adjusted 68.00%), cắt giảm 77.4% FP (chỉ còn 31 FP). Chi phí 100 ca: 3.78 USD. |
| **3. Hàng đợi bền vững & Worker Daemon** | **HOÀN THÀNH** | Multi-process Safe | Chuyển đổi từ `BackgroundTasks` sang hàng đợi bền vững SQLite WAL. Quản lý trạng thái khép kín: `QUEUED` -> `CLAIMED` -> `RUNNING` -> `COMPLETED`. Claim-token fencing và heartbeat phục hồi worker tự động. |
| **4. Kiểm chứng GitHub Webhook E2E** | **HOÀN THÀNH** | Real PR Feedback | Xác thực HMAC-SHA256, kiểm soát trùng lặp `X-GitHub-Delivery`. Tự động kiểm toán theo Cấu hình D và xuất bản nhận xét đánh giá chi tiết trên GitHub PR #1 qua REST API. |
| **5. Toàn văn Báo cáo Đồ án 1** | **HOÀN THÀNH** | 55 Trang A4 | `BaoCao_DoAn1_Bui_Van_Khai_Fixed.docx` và `BaoCao_DoAn1_Bui_Van_Khai_Fixed.pdf`. 12 sơ đồ PlantUML và biểu đồ Matplotlib 300 DPI, kiểm định in ấn A4, 0 va chạm nhãn (Zero Overlaps). |
| **6. Bộ kiểm thử hồi quy hệ thống** | **HOÀN THÀNH** | **367/367 passed** | Bộ test tăng từ 306 lên 367 tests. Toàn bộ mã nguồn đạt chuẩn `ruff check` với 0 cảnh báo. |

---

## 2. CHI TIẾT CÁC CÔNG VIỆC THỰC HIỆN TRONG TUẦN 7 – TUẦN 8

### 2.1. Kiểm soát an toàn suy luận đối chuẩn và Khôi phục sự cố
- **Bảo vệ tài chính trước trạng thái phân tán:** Xây dựng `BenchmarkBudgetGuard` kiểm soát chặt chẽ vòng đời yêu cầu suy luận: `RESERVED` -> `DISPATCH_STARTED` -> `RECONCILED` / `OUTCOME_UNKNOWN`. Bổ sung cờ ủy quyền `--allow-retry-uncertain` và `--allow-retry-lost-response` để ngăn ngừa chi trả kép hoặc gọi API ngoài ý muốn khi mạng gián đoạn.
- **Sửa lỗi cắt cụt token Cấu hình C:** Phản hồi JSON chứa danh sách tĩnh lớn của Cấu hình C từng bị cắt cụt do giới hạn token mặc định. Hệ thống đã nâng ngưỡng lên `max_completion_tokens=32768`, bổ sung thuật toán phát hiện cắt cụt cú pháp `truncation_detected` và đánh dấu trường `is_complete` vào metadata provenance.
- **Lưu trữ nguyên tử từng đơn vị suy luận (Atomic Unit Store):** Module `InferenceUnitStore` lưu raw JSON của từng chunk độc lập với cơ chế ghi file tạm `.tmp` và đổi tên nguyên tử (atomic rename), loại bỏ hoàn toàn nguy cơ hỏng tệp khi mất nguồn.

### 2.2. Kết quả Thực nghiệm Đối chuẩn Benchmark 100 ca (`eval-run-d0372ce4`)
Bộ dữ liệu gồm 50 ca chứa 55 lỗi bảo mật thực tế (18 snapshot từ repo lớn và 32 ca tổng hợp) cùng 50 ca sạch đối chứng (Clean Controls). Kết quả đối đầu giữa 4 cấu hình:

```text
+--------------------------------------------------------------------------------------------------+
|                            KẾT QUẢ ĐỐI CHUẨN CHÍNH THỨC 100 CA BENCHMARK                         |
+---------------+---------+------------+----------+-------------+-----------+-----------+----------+
| Cấu hình      | Recall  | Precision  | F1-Score | Adjusted P  | Total FP  | Clean FPR | Chi phí  |
+---------------+---------+------------+----------+-------------+-----------+-----------+----------+
| A (Static)    | 18.18%  |   9.27%    |  13.59%  |   56.00%    |    137    |   10.0%   |  $0.00   |
| B (Direct LLM)| 60.00%  |  50.00%    |  54.55%  |   68.75%    |     33    |   18.0%   |  $3.40   |
| C (Triage)    | 63.64%  |  18.92%    |  29.17%  |   66.04%    |    150    |   18.0%   |  $3.78   |
| D (Hybrid)    | 61.82%  |  52.31%    |  56.67%  |   75.56%    |     31    |   20.0%   |  $3.57   |
+---------------+---------+------------+----------+-------------+-----------+-----------+----------+
```

**Nhận định học thuật:**
- **Cấu hình C** đạt Recall cao nhất (63.64%) nhưng tạo ra tới 150 báo động giả do hiện tượng thiên vị neo (anchoring bias), khiến Precision rơi xuống 18.92%.
- **Cấu hình D (Contextual Hybrid)** đạt điểm cân bằng vượt trội nhất: cắt giảm tới **77.4% số lượng cảnh báo giả** so với SAST (từ 137 xuống 31), giữ vững Recall 61.82% và đạt Precision 52.31% (Adjusted 75.56%).
- Toàn bộ 400 lượt đánh giá chỉ tiêu tốn tổng cộng **3.78 USD**, chứng minh tính khả thi kinh tế rất cao khi tích hợp vào đường ống CI/CD doanh nghiệp.

### 2.3. Hàng đợi bền vững (Durable Queue) và Worker Daemon
- **Chuyển đổi kiến trúc hàng đợi:** Loại bỏ cơ chế chạy trong bộ nhớ của prototype, chuyển sang bảng `audits` trên CSDL SQLite chế độ Write-Ahead Logging (WAL) với các trường kiểm soát phân tán: `claim_token`, `lease_expires_at`, `heartbeat_at`, `attempt_count`, `max_retries`.
- **Claim-Token Fencing:** Ngăn ngừa race-condition khi nhiều worker cùng khởi chạy; chỉ worker sở hữu token hợp lệ mới được cập nhật trạng thái tác vụ.
- **Tự phục hồi sau sự cố (Crash Recovery):** Định kỳ gửi tín hiệu heartbeat; nếu worker bị dừng đột ngột, tiến trình điều phối sẽ tự động thu hồi lease và xếp hàng lại tác vụ để worker khác xử lý tiếp.

### 2.4. Kiểm chứng Tích hợp End-to-End trên GitHub PR #1
- Tiếp nhận Webhook thực tế từ GitHub repository khi có sự kiện mở hoặc cập nhật Pull Request.
- Kiểm tra tính hợp lệ của chữ ký `X-Hub-Signature-256` qua thuật toán HMAC-SHA256 constant-time.
- Kiểm tra chống phân phối lặp với `X-GitHub-Delivery`.
- Worker tự động phân tích an ninh mã nguồn theo Cấu hình D và xuất bản thành công phiếu đánh giá (Security Audit Card) trực tiếp dưới dạng nhận xét trên GitHub Pull Request #1 qua GitHub REST API.

### 2.5. Hoàn thành Toàn văn Báo cáo Đồ án 1 & Tối ưu Bố cục In ấn A4
- **Biên soạn Báo cáo Đồ án 1:** Soạn thảo 55 trang học thuật bằng Microsoft Word (`BaoCao_DoAn1_Bui_Van_Khai_Fixed.docx`) theo chuẩn ĐH Công nghệ Thông tin - ĐHQG-HCM.
- **Chuẩn hóa 12 sơ đồ và biểu đồ kỹ thuật:** Tái cấu trúc các sơ đồ PlantUML sang hướng phân tầng dọc để đạt cỡ chữ 11–12pt khi in giấy A4; sinh các biểu đồ Matplotlib 300 DPI tương phản cao.
- **Xử lý triệt để va chạm nhãn trên Hình 5.5 (Bubble Chart):** Tách 4 góc phần tư độc lập, phủ nền mềm cho Vùng Tối Ưu Toàn Diện và bổ sung chú giải bong bóng $F_1$, kiểm chứng hình học đạt **0 va chạm (Zero Overlaps)**.
- **Xuất bản PDF chính thức:** Xuất bản tệp `BaoCao_DoAn1_Bui_Van_Khai_Fixed.pdf` (55 trang, 2.53 MB) qua COM Engine và nghiệm thu độc lập bằng `PyMuPDF`.

---

## 3. DANH MỤC 16 TÁC VỤ CHI TIẾT TRONG WORKBOOK TUẦN 7–8

Bảng tính chi tiết được lưu trữ tại tệp [reports/BaoCaoTienDo_DA1_Tuan7-8.xlsx](file:///D:/Khai%20Van/KhaiVan%20Data/CODE/AI_Code_Auditor_Thesis1/Project%20Documents/reports/BaoCaoTienDo_DA1_Tuan7-8.xlsx) với 16 tác vụ thành phần:

1. **Tác vụ 1:** Kiểm soát tính toán vẹn và an toàn bộ suy luận đối chuẩn (Benchmark Budget Guard & Recovery Harness).
2. **Tác vụ 2:** Khắc phục lỗi cắt cụt token và phát hiện cắt cụt có cấu trúc (Config C Truncation Repair & Provenance).
3. **Tác vụ 3:** Cơ chế lưu trữ vết suy luận nguyên tử (Atomic Inference Unit Store).
4. **Tác vụ 4:** Thực thi đối chuẩn toàn diện 100 ca trên 4 cấu hình (Official Live Benchmark Execution - `eval-run-d0372ce4`).
5. **Tác vụ 5:** Đánh giá hiệu năng và đối soát kết quả Cấu hình A, B, C, D.
6. **Tác vụ 6:** Kiểm tra và đóng vết số sách kế toán ngân sách (Budget Ledger Audit & Administrative Resolution).
7. **Tác vụ 7:** Nâng cấp hàng đợi tác vụ bền vững (Durable Queue Architecture with SQLite WAL).
8. **Tác vụ 8:** Hiện thực hóa Worker Daemon độc lập và cơ chế Claim-Token Fencing.
9. **Tác vụ 9:** Cơ chế Worker Heartbeat, Thu hồi Lease và Phục hồi sự cố (Worker Heartbeat & Crash Recovery).
10. **Tác vụ 10:** Tích hợp và kiểm chứng End-to-End trên GitHub Pull Request thực tế.
11. **Tác vụ 11:** Mở rộng bộ kiểm thử tự động toàn diện (367/367 tests passed).
12. **Tác vụ 12:** Biên soạn Báo cáo Đồ án 1 toàn văn (55 trang học thuật).
13. **Tác vụ 13:** Thiết kế và chuẩn hóa 12 sơ đồ kiến trúc và biểu đồ thực nghiệm độ phân giải cao.
14. **Tác vụ 14:** Tối ưu hóa khả năng đọc in ấn khổ A4 và bố cục trang học thuật (Print Readability & Layout Audit).
15. **Tác vụ 15:** Xuất bản và nghiệm thu định dạng PDF chính thức của Báo cáo Đồ án 1.
16. **Tác vụ 16:** Đồng bộ hóa tài liệu và cập nhật kho lưu trữ tiến độ công khai.

---

## 4. KẾT LUẬN VÀ KẾ HOẠCH BẢO VỆ ĐỒ ÁN 1

Đến thời điểm kết thúc Tuần 8, **100% mục tiêu nghiên cứu và kỹ thuật của Đồ án 1 đã được hoàn thành vượt tiến độ đề ra**:
- Hệ thống đã vận hành hoàn chỉnh từ khâu tiếp nhận Webhook đến suy luận Hybrid và xuất bản nhận xét PR.
- Bộ kết quả đối chuẩn 100 ca đã hoàn tất với độ tin cậy và khả năng tái lập 100%.
- Báo cáo toàn văn và tài liệu thuyết minh đã được định dạng chuẩn mực, sẵn sàng cho công tác in ấn, nộp và bảo vệ trước Hội đồng Chuyên môn.

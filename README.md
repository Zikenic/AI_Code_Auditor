# AI Code Auditor — Research and Development

**Đề tài**: Nghiên cứu, xây dựng hệ thống tự động đánh giá và phát hiện lỗi trong mã nguồn trên môi trường Pull Request  
**Sinh viên thực hiện**: Bùi Vạn Khải — MSSV: 24520719  
**Giảng viên hướng dẫn**: ThS. Trần Thị Hồng Yến  
**Đơn vị đào tạo**: Khoa Kỹ thuật Phần mềm — Trường Đại học Công nghệ Thông tin, ĐHQG-HCM  
**Học kỳ**: Học kỳ 1, Năm học 2026–2027  

---

## 1. Giới thiệu đề tài & Mục tiêu nghiên cứu (Research Overview)

Hệ thống **AI Code Auditor** được nghiên cứu và phát triển nhằm giải quyết bài toán tự động hóa quy trình rà soát mã nguồn (Automated Code Review) và phát hiện các khiếm khuyết phần mềm, lỗ hổng bảo mật trên môi trường Pull Request (PR) cho các ứng dụng web Python (trọng tâm là FastAPI và Flask).

### Câu hỏi nghiên cứu trọng tâm
1. *Hiệu quả tương đối giữa các tầng phân tích*: Tầng phân tích tĩnh tất định (Deterministic Static Analysis), mô hình ngôn ngữ lớn xử lý đơn tệp (Single-file LLM), mô hình kết hợp (Hybrid Static + LLM), và mô hình kết hợp có truy xuất ngữ cảnh toàn kho mã nguồn (Repository Context Retrieval) khác biệt như thế nào về độ chính xác (Precision), độ phủ (Recall), và tỷ lệ dương tính giả (FPR)?
2. *Tính khả thi về chi phí và độ trễ*: Liệu việc tích hợp các mô hình phân tích sâu vào CI/CD có đáp ứng được ngưỡng chi phí ($\le 0.05$ USD/PR) và độ trễ chấp nhận được trong thực tế phát triển phần mềm?

---

## 2. Trạng thái hiện tại của hệ thống (Current Implementation Status)

Dự án phân định minh bạch giữa các thành phần **đã hiện thực hóa & kiểm thử**, các thành phần **ở mức thiết kế kiến trúc**, và các thành phần **chưa triển khai**:

| Hạng mục | Trạng thái kỹ thuật | Mô tả chi tiết |
| :--- | :---: | :--- |
| **Static Analysis Engine** | **Đã hiện thực hóa** | Engine tích hợp Ruff và Semgrep CE; chuẩn hóa finding sang schema Pydantic chung; hỗ trợ cơ chế nén phát hiện lặp (suppression). |
| **Local Demo CLI** | **Đã hiện thực hóa** | Công cụ dòng lệnh `tools/demo_audit.py` cho phép quét tĩnh thư mục cục bộ với các tùy chọn `--path`, `--format`, `--severity-threshold`, `--fail-on-findings`. |
| **Core Models & Schemas** | **Đã hiện thực hóa** | Hệ thống thực thể miền Pydantic v2: `AuditRequest`, `NormalizedFinding`, `GroundTruthDefect`, `AuditResult`, ma trận phân loại CWE. |
| **Benchmark Matcher** | **Đã hiện thực hóa** | Thuật toán so khớp locus chuẩn Real-Vuln ($\pm 10$ dòng), ma trận CWE chính/phụ, ghép cặp đồ thị hai phía (bipartite matching) 1-1. |
| **LLM Adapters & Dispatcher** | **Đã hiện thực hóa** | Dispatcher điều phối 4 cấu hình A, B, C, D; bộ đo lường chi phí token và parser đầu ra. |
| **System Architecture Design** | **Đã hoàn thành thiết kế** | Tài liệu thiết kế 5 tầng tại `Project Documents/architecture/system_architecture.md`. |
| **Database Design & Storage** | **Đã hiện thực hóa** | SQLite WAL vật lý bền vững, hỗ trợ Alembic migrations, quản lý trạng thái tác vụ kiểm toán và khóa bảo vệ ngân sách suy luận. |
| **REST API Backend** | **Đã hiện thực hóa** | Hệ thống 7 routers FastAPI đầy đủ; xác thực HMAC-SHA256, kiểm soát trùng lặp delivery, nạp tác vụ và truy xuất báo cáo audit. |
| **Durable Task Queue & Worker Daemon** | **Đã hiện thực hóa** | Hàng đợi tác vụ bền vững trên SQLite WAL; Worker Daemon chạy nền độc lập với cơ chế Claim-Token Fencing, Heartbeat và tự phục hồi khi crash. |
| **GitHub Webhook & PR Delivery** | **Đã kiểm chứng E2E** | Tiếp nhận Webhook thực tế từ GitHub, kiểm toán an ninh theo Cấu hình D và tự động đăng tải nhận xét an ninh chi tiết trên GitHub PR #1 qua REST API. |
| **Full Graduation Thesis Report** | **Đã hoàn tất (55 Trang)** | Báo cáo Đồ án 1 toàn văn chuẩn UIT/ĐHQG-HCM, 12 sơ đồ và biểu đồ 300 DPI, kiểm định in ấn A4 đạt chuẩn tuyệt đối. |

---

## 3. Khung thực nghiệm & Bộ dữ liệu Thí điểm (Pilot Benchmark)

### 3.1. Bộ dữ liệu thí điểm (18 ca kiểm thử)
- Bộ dữ liệu đóng băng tại [`data/pilot_cases.json`](data/pilot_cases.json) gồm **18 ca kiểm thử thực tế** (thu thập từ các kho mã nguồn mở Tornado, FastAPI, Jinja2, Django, aiohttp, Starlette, PyJWT, Authlib, JupyterHub, Zulip, Scrapy, Werkzeug, v.v.) với **23 ground-truth defects** trải đều trên 6 nhóm lỗi mục tiêu (Boundary/Logic, Input Validation, SQL Injection, Path Traversal, Authentication, Authorization).
- Mã băm SHA-256 bảo toàn tính toàn vẹn: `ca6dd7cb99c8c94f44bbbbe9e4e49bcec4800ff4183c7c9330754af806fe0a65`.

### 3.2. Kết quả thực nghiệm 4 cấu hình thí điểm (A, B, C, D)
Kết quả thực nghiệm đã đóng băng tại `data/results/`:
- **Config A (Static Only - Ruff + Semgrep CE)**: 18 ca, phân tích tĩnh tất định lọc theo locus thay đổi.
- **Config B (LLM-Only Single File)**: 18 ca, 100 predictions, TP 6, FP 94, FN 17, Precision 6.00%, Recall 26.09%, F1 9.76%, Chi phí $1.3728.
- **Config C (Hybrid Static + LLM không repo context)**: 18 ca kế hoạch, 17 ca hoàn thành (`CAND-0008` lỗi định dạng JSON), 95 predictions, TP 8, FP 87, FN 15, Precision 8.42%, Recall 34.78%, F1 13.56%, Chi phí $1.3386.
- **So sánh cặp Cấu hình B vs. C (17 ca chung loại bỏ CAND-0008)**:
  - *Config B*: TP 6, FP 86, FN 16, Precision 6.52%, Recall 27.27%, F1 10.53%.
  - *Config C*: TP 8, FP 87, FN 14, Precision 8.42%, Recall 36.36%, F1 13.68%.
  - *Lưu ý*: Các kết quả mang tính mô tả thực nghiệm trên tập thí điểm, chưa khẳng định ý nghĩa thống kê hay quan hệ nhân quả.
- **Config D (Hybrid Static + LLM có Repository Context Retrieval)**: 18 ca, TP 7, FP 85, FN 16, Precision 7.61%, Recall 30.43%, F1 12.17%, Chi phí $1.5271.

### 3.3. Giới hạn thực nghiệm & Thẩm định căn nguyên lỗi (Phase 5E)
- **Giới hạn đo lường ngữ cảnh Config D**: Ngân sách ngữ cảnh dao động từ 607 đến 3,924 tokens dựa trên công thức ước lượng heuristic $\lfloor \text{len} / 3.2 \rfloor + 20$, chưa đo lường bằng tokenizer thực tế.
- **Thẩm định căn nguyên lỗi Phase 5E**: Hồ sơ tại [`Project Documents/dataset/adjudication_review_5e.md`](Project%20Documents/dataset/adjudication_review_5e.md) ghi nhận quyết định thẩm định căn nguyên mang tính khám phá bởi 1 sinh viên (single-student-rater) cho 21 cặp so khớp cơ học TP: **15 ROOT_CAUSE_ALIGNED**, **6 PROXIMITY_ONLY**, **0 INDETERMINATE**. Đây không phải kết quả đồng thuận chuyên gia độc lập hay thử nghiệm mù.

### 3.4. Kết quả Thực nghiệm Đối chuẩn 100 ca chính thức (Official Benchmark eval-run-d0372ce4)
Bộ dữ liệu chuẩn hóa gồm 100 ca thử nghiệm (50 ca chứa lỗi bảo mật với 55 ground-truth defects và 50 ca sạch đối chứng) được đánh giá đối đầu qua 400 lượt:
- **Cấu hình A (Deterministic Static Baseline)**: Recall 18.18%, Precision 9.27% (Adjusted 56.00%), F1 13.59%, 137 FP, Chi phí $0.00.
- **Cấu hình B (Direct LLM - cx/gpt-6-luna)**: Recall 60.00%, Precision 50.00% (Adjusted 68.75%), F1 54.55%, 33 FP, Chi phí $3.40.
- **Cấu hình C (Static Findings with LLM Triage)**: Recall 63.64%, Precision 18.92% (Adjusted 66.04%), F1 29.17%, 150 FP, Chi phí $3.78.
- **Cấu hình D (Contextual Hybrid Pipeline)**: Recall 61.82%, Precision 52.31% (Adjusted 75.56%), F1 56.67% (Adjusted 68.00%), 31 FP, Chi phí $3.57.
- *Kết luận*: Cấu hình D cắt giảm 77.4% lượng cảnh báo giả so với SAST, cân bằng tối ưu giữa Precision và Recall với chi phí chỉ $3.78 USD cho toàn bộ 100 ca.

### 3.5. Kiểm chứng Tích hợp End-to-End trên GitHub PR #1
- Tiếp nhận sự kiện `pull_request` qua Webhook thực tế từ kho GitHub `AI-Code-Auditor-Thesis-Progress`.
- Xác thực HMAC-SHA256, kiểm soát trùng lặp `X-GitHub-Delivery`, lưu tác vụ bền vững vào hàng đợi SQLite WAL.
- Worker Daemon độc lập claim tác vụ, phân tích theo Cấu hình D và tự động xuất bản phiếu đánh giá an ninh hoàn chỉnh trên GitHub Pull Request #1 qua GitHub REST API.

---

## 4. Hướng dẫn Cài đặt & Chạy Thử nghiệm (Setup & Usage)

### 4.1. Yêu cầu môi trường
- Python $\ge$ 3.12
- Quản lý gói: [`uv`](https://docs.astral.sh/uv/) (khuyến nghị) hoặc `pip`

### 4.2. Cài đặt
```bash
# Clone kho lưu trữ
git clone https://github.com/Zikenic/AI-Code-Auditor-Thesis-Progress.git
cd AI-Code-Auditor-Thesis-Progress

# Tạo môi trường ảo và cài đặt dependencies qua uv
uv sync --all-extras
```

### 4.3. Chạy kiểm thử tự động (Quality Gates)
```bash
# Chạy toàn bộ 367 bài unit test và integration test (100% pass)
uv run pytest

# Kiểm tra chất lượng mã nguồn qua Ruff linter (0 lỗi)
uv run ruff check .
```

### 4.4. Chạy công cụ kiểm diễn kho mã nguồn cục bộ (Local Demo CLI)
```bash
# Quét tĩnh một thư mục cục bộ với định dạng bảng Rich
uv run python tools/demo_audit.py --path src/auditor/models

# Quét tĩnh và xuất báo cáo JSON
uv run python tools/demo_audit.py --path src/auditor/models --format json --output report.json

# Quét với ngưỡng nghiêm trọng (severity threshold)
uv run python tools/demo_audit.py --path src/auditor/models --severity-threshold high
```

---

## 5. Bảng Theo Dõi Tiến Độ Luận Văn (Progress Workbooks & Deliverables)

Báo cáo tiến độ thực hiện đề tài và toàn văn báo cáo Đồ án 1 được công bố đầy đủ tại:

1. **Tiến độ Tuần 7–8 (Mới nhất):**
   - 📊 **[reports/BaoCaoTienDo_DA1_Tuan7-8.xlsx](reports/BaoCaoTienDo_DA1_Tuan7-8.xlsx)** (Bảng tính 16 tác vụ đối soát)
   - 📄 **[reports/BaoCaoTienDo_DA1_Tuan7-8.md](reports/BaoCaoTienDo_DA1_Tuan7-8.md)** (Báo cáo tiến độ chi tiết Tuần 7–8)
2. **Toàn văn Báo cáo Đồ án 1 (Chính thức - 55 Trang):**
   - 📑 **[Project Documents/DA1_Final_Report/BaoCao_DoAn1_Bui_Van_Khai_Fixed.pdf](Project%20Documents/DA1_Final_Report/BaoCao_DoAn1_Bui_Van_Khai_Fixed.pdf)** (Bản PDF xuất bản in ấn)
   - 📝 **[Project Documents/DA1_Final_Report/BaoCao_DoAn1_Bui_Van_Khai_Fixed.docx](Project%20Documents/DA1_Final_Report/BaoCao_DoAn1_Bui_Van_Khai_Fixed.docx)** (Bản Word chính thức)
   - 🔍 **[Project Documents/DA1_Final_Report/FIGURE_QA_REPORT.md](Project%20Documents/DA1_Final_Report/FIGURE_QA_REPORT.md)** (Báo cáo kiểm thử chất lượng hình ảnh)
3. **Tiến độ Tuần 5–6:**
   - 📊 **[reports/BaoCaoTienDo_DA1_Tuan5-6.xlsx](reports/BaoCaoTienDo_DA1_Tuan5-6.xlsx)**
   - 📄 **[reports/week5_6_deliverables_acceptance_report.md](reports/week5_6_deliverables_acceptance_report.md)**
4. **Tiến độ Tuần 1–4:**
   - 📊 **[Project Documents/reports/Week_3-4_and_subsequent_progress.xlsx](Project%20Documents/reports/Week_3-4_and_subsequent_progress.xlsx)**
   - 📄 **[Project Documents/reports/ROP_Week1-2.md](Project%20Documents/reports/ROP_Week1-2.md)**

- **100% liên kết minh chứng** trong các tệp Excel đều trỏ trực tiếp đến các tệp tài liệu, mã nguồn và kết quả thực nghiệm có thực trên kho lưu trữ công khai này.
- Để tái tạo bảng tính Tuần 7–8:
  ```bash
  uv run python tools/create_week7_8_workbook.py
  ```

---

## 6. Lưu ý về Bản quyền & Quy tắc An toàn Dữ liệu (Licensing & Redistribution)

- Kho lưu trữ công khai này được chuẩn bị nghiêm ngặt theo các quy tắc an toàn bảo mật và sở hữu trí tuệ:
  - **Không chứa API key, token bí mật hay biến môi trường cá nhân**.
  - **Quy tắc phân tích tĩnh Semgrep**: Tệp quy tắc bên thứ ba `python_security.yaml` (chịu sự chi phối của Semgrep Rules License v1.0) được lưu trữ riêng biệt tại môi trường nghiên cứu nội bộ và không được phân phối công khai trên kho này. Hệ thống static analysis trên bản phát hành công khai hoạt động với Ruff và bộ luật tự định nghĩa, bảo toàn 100% tính hợp lệ của bộ kiểm thử (140/140 unit tests passing).
  - Mọi số liệu thực nghiệm gốc đều được bảo toàn nguyên vẹn với mã băm SHA-256 đối chiếu chuẩn.

"""Chapter 3: PHÂN TÍCH VÀ THIẾT KẾ HỆ THỐNG for Đồ án 1 Report."""

from __future__ import annotations

from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.shared import Cm, Pt

from tools.da1_report_sections.common import (
    add_bullet_point,
    add_caption,
    add_figure_image,
    add_heading_1,
    add_heading_2,
    add_heading_3,
    add_paragraph_styled,
    set_cell_background,
    set_cell_margins,
    set_table_borders,
)


def build_chapter_3(doc: Document, base_dir: Path):
    diagrams_dir = base_dir / "Project Documents" / "DA1_Final_Report" / "diagrams"

    # =========================================================================
    # CHƯƠNG 3. PHÂN TÍCH VÀ THIẾT KẾ HỆ THỐNG
    # =========================================================================
    add_heading_1(doc, "CHƯƠNG 3. PHÂN TÍCH VÀ THIẾT KẾ HỆ THỐNG")

    # -------------------------------------------------------------------------
    # 3.1. Phân tích yêu cầu hệ thống
    # -------------------------------------------------------------------------
    add_heading_2(doc, "3.1. Phân tích yêu cầu hệ thống")

    add_heading_3(doc, "3.1.1. Các tác nhân tương tác hệ thống (System Actors)")
    add_paragraph_styled(
        doc,
        "Hệ thống AI Code Auditor tương tác với 4 tác nhân chính trong môi trường phát triển DevSecOps:",
    )
    add_bullet_point(
        doc,
        "1. Nhà phát triển (Developer): ",
        "Người tạo các nhánh mã nguồn, mở các yêu cầu hợp nhất (Pull Request) trên GitHub, nhận các thông báo nhận xét "
        "đánh giá an ninh tự động và thực hiện chỉnh sửa mã nguồn theo khuyến nghị.",
    )
    add_bullet_point(
        doc,
        "2. Quản trị viên dự án (Repository Administrator): ",
        "Cấu hình webhook, bí mật bảo mật (Webhook Secret), thiết lập các ngưỡng an ninh tối thiểu (Security Gates) và quản lý hạn ngạch ngân sách API.",
    )
    add_bullet_point(
        doc,
        "3. Dịch vụ GitHub Webhook (GitHub Events Service): ",
        "Tác nhân máy tự động gửi các sự kiện HTTP POST khi có hoạt động tạo mới hoặc cập nhật Pull Request trên kho mã nguồn.",
    )
    add_bullet_point(
        doc,
        "4. Cổng suy luận mô hình ngôn ngữ lớn (LLM Gateway Provider): ",
        "Hạ tầng API cung cấp khả năng suy luận trí tuệ nhân tạo (mô hình GPT-6-luna), tiếp nhận các prompt mã nguồn và trả về kết quả JSON có cấu trúc.",
    )

    add_heading_3(doc, "3.1.2. Yêu cầu chức năng (Functional Requirements - FR)")
    add_paragraph_styled(
        doc,
        "Hệ thống được thiết kế đáp ứng 7 nhóm yêu cầu chức năng cốt lõi sau:",
    )
    add_bullet_point(
        doc,
        "FR-01 (Tiếp nhận và Xác thực Webhook): ",
        "Hệ thống phải tiếp nhận các sự kiện HTTP POST `pull_request` từ GitHub, kiểm tra tính hợp lệ của chữ ký mật mã HMAC-SHA256 "
        "bằng tiêu đề `X-Hub-Signature-256`, và loại bỏ các sự kiện trùng lặp (Idempotency) dựa trên khóa giao dịch.",
    )
    add_bullet_point(
        doc,
        "FR-02 (Phân tích cú pháp tĩnh - SAST): ",
        "Hệ thống phải tự động quét mã nguồn các tệp tin thay đổi thông qua cây cú pháp trừu tượng AST, đối sánh tập quy tắc an ninh "
        "đã định nghĩa và trích xuất danh sách phát hiện sơ bộ kèm vị trí dòng mã và mã CWE tương ứng.",
    )
    add_bullet_point(
        doc,
        "FR-03 (Điều phối suy luận AI đa cấu hình): ",
        "Hệ thống phải hỗ trợ vận hành độc lập hoặc tích hợp giữa 4 cấu hình: Cấu hình A (Static Baseline), Cấu hình B (Direct LLM), "
        "Cấu hình C (Static + LLM Triage), và Cấu hình D (Contextual Hybrid).",
    )
    add_bullet_point(
        doc,
        "FR-04 (Kiểm soát ngân sách suy luận bất biến - Budget Guard): ",
        "Hệ thống phải kiểm tra hạn ngạch chi phí trước khi phát lệnh suy luận, duy trì sổ cái ngân sách (Budget Ledger) với tính toàn vẹn "
        "ghi nối tiếp (append-only), ngăn chặn các lệnh gọi trùng lặp tốn phí khi mạng gặp sự cố.",
    )
    add_bullet_point(
        doc,
        "FR-05 (Quản lý hàng đợi bền vững và Worker phân tán): ",
        "Hệ thống phải lưu trữ các tác vụ kiểm toán vào hàng đợi SQLite WAL, phân phối việc cho các worker thông qua giao dịch `BEGIN IMMEDIATE`, "
        "duy trì nhịp tim (heartbeat) và tự động thu hồi tác vụ khi worker bị treo (lease timeout recovery).",
    )
    add_bullet_point(
        doc,
        "FR-06 (Xuất bản nhận xét tự động lên GitHub PR): ",
        "Hệ thống phải tự động biên tập báo cáo an ninh theo định dạng Markdown chuyên nghiệp, phân loại theo mức độ nghiêm trọng (Severity) "
        "và đăng tải trực tiếp lên Pull Request tương ứng thông qua GitHub REST API.",
    )
    add_bullet_point(
        doc,
        "FR-07 (Khung kiểm chuẩn Benchmark và Đối soát Tự động): ",
        "Hệ thống phải cung cấp công cụ tự động chạy 100 ca thử nghiệm chuẩn, lưu vết chi tiết từng đơn vị suy luận (Inference Units) "
        "và chấm điểm đối chuẩn tự động bằng thuật toán Maximum Bipartite Matching.",
    )

    add_heading_3(doc, "3.1.3. Yêu cầu phi chức năng (Non-Functional Requirements - NFR)")
    add_paragraph_styled(
        doc,
        "Hệ thống phải đảm bảo các chỉ tiêu kỹ thuật phi chức năng khắt khe:",
    )
    add_bullet_point(
        doc,
        "NFR-01 (Tính sẵn sàng và Chịu lỗi): ",
        "Hệ thống phải khôi phục trạng thái an toàn ngay lập tức sau sự cố mất điện hoặc tiến trình worker bị kết thúc đột ngột (crash), "
        "không làm mất mát dữ liệu hàng đợi và không để tác vụ bị kẹt vĩnh viễn.",
    )
    add_bullet_point(
        doc,
        "NFR-02 (Tính toàn vẹn tài chính - Zero Leakage): ",
        "Sai số đối soát giữa Sổ cái ngân sách nội bộ và chi phí thực tế trên cổng LLM Gateway phải bằng 0; không được phép phát sinh lệnh gọi suy luận lãng phí.",
    )
    add_bullet_point(
        doc,
        "NFR-03 (Thời gian phản hồi Webhook tức thì): ",
        "Điểm tiếp nhận Webhook phải phản hồi mã HTTP 202 Accepted cho GitHub trong thời gian dưới 200 mili-giây để tránh bị GitHub đánh dấu timeout.",
    )
    add_bullet_point(
        doc,
        "NFR-04 (Tính cô lập và Bảo mật dữ liệu): ",
        "Toàn bộ mã nguồn của kho lưu trữ được xử lý trong thư mục tạm thời cách ly và được xóa sạch ngay sau khi hoàn thành kiểm toán.",
    )

    add_caption(
        doc,
        "Bảng 3.1: Bảng quy ước phân loại Severity và Confidence theo chuẩn SARIF",
        is_table=True,
    )

    sarif_data = [
        ("CRITICAL", "Lỗ hổng cho phép thực thi mã từ xa (RCE), chiếm quyền điều khiển hoặc rò rỉ dữ liệu nhạy cảm hàng loạt.", "HIGH (90-100%)"),
        ("HIGH", "Lỗ hổng bypass quyền hạn nghiêm trọng, SQLi có điều kiện, hoặc lộ lọt thông tin xác thực quản trị.", "HIGH (80-100%)"),
        ("MEDIUM", "Lỗ hổng giả mạo yêu cầu (CSRF), chuyển hướng mở (Open Redirect) hoặc cấu hình mật mã yếu.", "MEDIUM (50-80%)"),
        ("LOW", "Các vi phạm quy ước lập trình an toàn, thiếu kiểm tra giá trị biên hoặc thông tin lỗi lộ chi tiết hệ thống.", "MEDIUM / LOW"),
        ("INFORMATIONAL", "Các khuyến nghị tối ưu hóa mã nguồn hoặc cải thiện tính công thái học trong thiết kế.", "LOW (<50%)"),
    ]

    tbl_sarif = doc.add_table(rows=len(sarif_data) + 1, cols=3)
    tbl_sarif.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_borders(tbl_sarif)

    s_headers = ["Mức độ nghiêm trọng (Severity)", "Tiêu chí phân loại rủi ro kỹ thuật", "Độ tin cậy yêu cầu (Confidence)"]
    for i, h in enumerate(s_headers):
        cell = tbl_sarif.cell(0, i)
        set_cell_background(cell, "F1F5F9")
        set_cell_margins(cell, top=100, bottom=100, left=120, right=120)
        p = cell.paragraphs[0]
        p.paragraph_format.space_after = Pt(2)
        r = p.add_run(h)
        r.font.name = "Times New Roman"
        r.font.size = Pt(10.5)
        r.font.bold = True

    for row_idx, (sev, desc, conf) in enumerate(sarif_data, start=1):
        c0 = tbl_sarif.cell(row_idx, 0)
        c1 = tbl_sarif.cell(row_idx, 1)
        c2 = tbl_sarif.cell(row_idx, 2)
        c0.width = Cm(3.5)
        c1.width = Cm(9.5)
        c2.width = Cm(3.0)
        set_cell_margins(c0, top=60, bottom=60, left=100, right=100)
        set_cell_margins(c1, top=60, bottom=60, left=100, right=100)
        set_cell_margins(c2, top=60, bottom=60, left=100, right=100)

        for cell, val, bold in [(c0, sev, True), (c1, desc, False), (c2, conf, False)]:
            p = cell.paragraphs[0]
            p.paragraph_format.space_after = Pt(2)
            r = p.add_run(val)
            r.font.name = "Times New Roman"
            r.font.size = Pt(10)
            r.font.bold = bold

    doc.add_paragraph().paragraph_format.space_after = Pt(10)

    # -------------------------------------------------------------------------
    # 3.2. Mô hình hóa ca sử dụng (Use Case Modeling)
    # -------------------------------------------------------------------------
    add_heading_2(doc, "3.2. Mô hình hóa ca sử dụng (Use Case Modeling)")

    add_paragraph_styled(
        doc,
        "Dựa trên các yêu cầu chức năng, hệ thống được phân rã thành 6 ca sử dụng chính:",
    )
    add_bullet_point(
        doc,
        "UC-01 (Tiếp nhận sự kiện Pull Request): ",
        "Kích hoạt bởi GitHub Webhook khi có PR mở mới hoặc có commit mới được đẩy lên. Hệ thống xác thực HMAC, trích xuất "
        "thông tin commit_sha, repo_name, pr_number và ghi nhận tác vụ vào hàng đợi với trạng thái 'queued'.",
    )
    add_bullet_point(
        doc,
        "UC-02 (Rà soát an ninh tĩnh - Static Analysis): ",
        "Thực thi bởi StaticEngine. Hệ thống tải mã nguồn, phân tích tệp tin thay đổi bằng AST, đối sánh tập quy tắc an ninh và sinh danh sách cảnh báo tĩnh thô.",
    )
    add_bullet_point(
        doc,
        "UC-03 (Rà soát an ninh nâng cao với LLM - AI Audit): ",
        "Thực thi bởi LLMAuditor. Hệ thống phân chia đoạn mã (chunking), đính kèm bối cảnh tĩnh (nếu ở Cấu hình D), kiểm tra ngân sách với BudgetGuard, "
        "và gọi mô hình GPT-6-luna để suy luận và phát hiện lỗ hổng ngữ nghĩa.",
    )
    add_bullet_point(
        doc,
        "UC-04 (Điều phối tác vụ hàng đợi - Durable Queue Processing): ",
        "Vận hành bởi AuditQueueWorker. Quét các tác vụ đang chờ, thực hiện khóa tranh chấp bằng `BEGIN IMMEDIATE`, kích hoạt tiến trình rà soát và duy trì nhịp tim định kỳ.",
    )
    add_bullet_point(
        doc,
        "UC-05 (Xuất bản nhận xét đánh giá an ninh - Report Publishing): ",
        "Thực hiện bởi GitHubPRFeedbackReporter. Tổng hợp các phát hiện, loại bỏ trùng lặp, định dạng Markdown theo chuẩn GitHub và gửi nhận xét lên PR qua API.",
    )
    add_bullet_point(
        doc,
        "UC-06 (Chạy bộ kiểm chuẩn thực nghiệm - Execute Benchmark): ",
        "Kích hoạt bởi Nhà nghiên cứu/Kiểm thử viên. Đọc tệp manifest 100 ca, điều phối chạy tự động trên 4 cấu hình A/B/C/D, kiểm soát ngân sách "
        "và xuất bản báo cáo đánh giá đối chuẩn theo thuật toán Maximum Bipartite Matching.",
    )

    # -------------------------------------------------------------------------
    # 3.3. Thiết kế kiến trúc hệ thống (System Architecture)
    # -------------------------------------------------------------------------
    add_heading_2(doc, "3.3. Thiết kế kiến trúc hệ thống (System Architecture)")

    add_paragraph_styled(
        doc,
        "Hệ thống AI Code Auditor được thiết kế theo kiến trúc phân tầng dạng đường ống (Layered Pipeline Architecture), "
        "phân tách rành mạch giữa tầng tiếp nhận, tầng lưu trữ điều phối, tầng động cơ phân tích cốt lõi và tầng giao tiếp bên ngoài.",
    )

    add_figure_image(
        doc,
        diagrams_dir / "fig1_system_architecture.png",
        "Hình 3.1: Kiến trúc tổng thể hệ thống AI Code Auditor",
        width_in=6.2,
    )

    add_paragraph_styled(
        doc,
        "Kiến trúc tổng thể trên Hình 3.1 bao gồm các phân hệ chức năng chính:",
    )
    add_bullet_point(
        doc,
        "Tầng Tiếp nhận (Ingestion Layer): ",
        "Dịch vụ FastAPI Webhook Handler đóng vai trò cửa ngõ, xác thực chữ ký HMAC-SHA256 và phản hồi tức thì 202 Accepted cho GitHub.",
    )
    add_bullet_point(
        doc,
        "Tầng Hàng đợi và Trạng thái Bền vững (Durable State Layer): ",
        "Hàng đợi tác vụ và cơ sở dữ liệu SQLite cấu hình chế độ WAL, lưu trữ vết kiểm toán, trạng thái tác vụ và kết quả phát hiện.",
    )
    add_bullet_point(
        doc,
        "Tầng Động cơ Kiểm toán (Core Engine Layer): ",
        "Gồm bộ phân tích cú pháp tĩnh StaticEngine, bộ tích hợp LLM Client, bộ điều phối ngân sách BenchmarkBudgetGuard, "
        "và kho lưu trữ kết quả suy luận nguyên tử InferenceUnitStore.",
    )
    add_bullet_point(
        doc,
        "Tầng Tương tác Ngoài (External Integration Layer): ",
        "Bộ điều phối GitWorkspaceProvider tải mã nguồn an toàn vào thư mục tạm thời và Feedback Reporter xuất bản nhận xét lên GitHub PR.",
    )

    add_figure_image(
        doc,
        diagrams_dir / "fig2_benchmark_architecture.png",
        "Hình 3.2: Kiến trúc bộ đánh giá đối chuẩn Benchmark đa cấu hình (A, B, C, D)",
        width_in=6.2,
    )

    add_paragraph_styled(
        doc,
        "Hình 3.2 mô tả chi tiết kiến trúc của bộ đánh giá đối chuẩn (Benchmark Harness). Khung đánh giá tiếp nhận tập manifest 100 ca, "
        "điều phối qua 4 cấu hình đánh giá riêng biệt để đo lường định lượng chính xác hiệu năng của từng phương pháp tiếp cận.",
    )

    # -------------------------------------------------------------------------
    # 3.4. Thiết kế các luồng xử lý và tuần tự (Sequence Diagrams)
    # -------------------------------------------------------------------------
    add_heading_2(doc, "3.4. Thiết kế các luồng xử lý và tuần tự (Sequence Diagrams)")

    add_paragraph_styled(
        doc,
        "Hình 3.3 biểu diễn sơ đồ tuần tự chi tiết của luồng xử lý một sự kiện Pull Request từ khi GitHub phát Webhook "
        "cho đến khi nhận xét an ninh được đăng tải hoàn tất.",
    )

    add_figure_image(
        doc,
        diagrams_dir / "fig3_webhook_sequence.png",
        "Hình 3.3: Sơ đồ tuần tự tiếp nhận Webhook, xử lý bất đồng bộ và phản hồi PR",
        width_in=6.2,
    )

    add_paragraph_styled(
        doc,
        "Luồng tuần tự gồm 5 giai đoạn nối tiếp nhau: (1) Xác thực HMAC và nhận việc nhanh; (2) Worker mở giao dịch có khóa tranh chấp `BEGIN IMMEDIATE`; "
        "(3) Khởi tạo không gian làm việc Git cô lập; (4) Chạy động cơ phân tích lai và đối soát ngân sách; (5) Xuất bản kết quả lên PR và giải phóng tài nguyên.",
    )

    # -------------------------------------------------------------------------
    # 3.5. Thiết kế máy trạng thái và cơ chế chống xung đột
    # -------------------------------------------------------------------------
    add_heading_2(doc, "3.5. Thiết kế máy trạng thái và cơ chế chống xung đột (Statechart & Fencing)")

    add_paragraph_styled(
        doc,
        "Để đảm bảo tính nhất quán của hệ thống phân tán, mỗi tác vụ kiểm toán tuân thủ một chu trình trạng thái khép kín "
        "được mô tả trên Hình 3.4.",
    )

    add_figure_image(
        doc,
        diagrams_dir / "fig4_queue_state_machine.png",
        "Hình 3.4: Sơ đồ máy trạng thái vòng đời tác vụ kiểm toán (Durable Queue State Machine)",
        width_in=5.8,
    )

    add_paragraph_styled(
        doc,
        "Tác vụ khởi đầu tại trạng thái `queued`. Khi worker nhận việc, trạng thái chuyển sang `processing` kèm thời hạn thuê (lease_expires_at). "
        "Nếu hoàn thành thành công, trạng thái chuyển thành `completed`. Nếu gặp lỗi tạm thời (mạng rớt), tác vụ chuyển sang `retrying` và quay về "
        "`queued` nếu chưa vượt quá số lần thử lại tối đa (max_retries = 3). Nếu worker bị treo quá hạn, tiến trình dọn dẹp (Recovery Sweeper) "
        "sẽ kích hoạt cơ chế Fencing, thu hồi quyền xử lý và đưa tác vụ trở lại hàng đợi một cách an toàn.",
    )

    # -------------------------------------------------------------------------
    # 3.6. Thiết kế Cơ sở dữ liệu và Lược đồ bảng
    # -------------------------------------------------------------------------
    add_heading_2(doc, "3.6. Thiết kế Cơ sở dữ liệu (Database Schema)")

    add_paragraph_styled(
        doc,
        "Hệ thống sử dụng cơ sở dữ liệu SQLite hoạt động ở chế độ Write-Ahead Logging (WAL) để lưu trữ bền vững. "
        "Lược đồ cơ sở dữ liệu được tổ chức thành 3 bảng chính: `audits` (quản lý vòng đời tác vụ), `findings` (lưu trữ chi tiết các phát hiện an ninh), "
        "và `budget_ledger` (sổ cái kế toán ngân sách suy luận).",
    )

    add_caption(
        doc,
        "Bảng 3.2: Cấu trúc dữ liệu lược đồ bảng audits trong SQLite WAL",
        is_table=True,
    )

    audits_cols = [
        ("audit_id", "TEXT (PK)", "Khóa chính, mã định danh duy nhất của tác vụ kiểm toán (UUID)."),
        ("repo_id", "TEXT", "Định danh kho mã nguồn (ví dụ: 'octocat/Hello-World')."),
        ("pr_number", "INTEGER", "Số thứ tự của Pull Request trên GitHub."),
        ("commit_sha", "TEXT", "Mã chuỗi băm git commit SHA của lần đẩy mã được kiểm tra."),
        ("status", "TEXT", "Trạng thái tác vụ: 'queued', 'processing', 'completed', 'failed'."),
        ("worker_id", "TEXT", "Định danh của worker hiện đang sở hữu quyền xử lý tác vụ."),
        ("claim_token", "TEXT", "Mã token ngẫu nhiên bảo vệ chống ghi đè phân tán (fencing token)."),
        ("lease_expires_at", "TIMESTAMP", "Thời điểm hết hạn hiệu lực của quyền xử lý (lease timeout)."),
        ("heartbeat_at", "TIMESTAMP", "Thời điểm cập nhật nhịp tim gần nhất của worker."),
        ("retry_count", "INTEGER", "Số lần tác vụ đã được thử lại sau các sự cố gián đoạn."),
        ("created_at", "TIMESTAMP", "Thời điểm tác vụ được ghi nhận vào hàng đợi."),
    ]

    tbl_audits = doc.add_table(rows=len(audits_cols) + 1, cols=3)
    tbl_audits.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_borders(tbl_audits)

    for i, h in enumerate(["Tên trường (Column)", "Kiểu dữ liệu", "Mô tả ý nghĩa kỹ thuật"]):
        cell = tbl_audits.cell(0, i)
        set_cell_background(cell, "F1F5F9")
        set_cell_margins(cell, top=100, bottom=100, left=120, right=120)
        p = cell.paragraphs[0]
        p.paragraph_format.space_after = Pt(2)
        r = p.add_run(h)
        r.font.name = "Times New Roman"
        r.font.size = Pt(10.5)
        r.font.bold = True

    for row_idx, (col, ctype, cdesc) in enumerate(audits_cols, start=1):
        c0 = tbl_audits.cell(row_idx, 0)
        c1 = tbl_audits.cell(row_idx, 1)
        c2 = tbl_audits.cell(row_idx, 2)
        c0.width = Cm(3.5)
        c1.width = Cm(3.2)
        c2.width = Cm(9.3)
        set_cell_margins(c0, top=50, bottom=50, left=100, right=100)
        set_cell_margins(c1, top=50, bottom=50, left=100, right=100)
        set_cell_margins(c2, top=50, bottom=50, left=100, right=100)

        for cell, val, bold in [(c0, col, True), (c1, ctype, False), (c2, cdesc, False)]:
            p = cell.paragraphs[0]
            p.paragraph_format.space_after = Pt(2)
            r = p.add_run(val)
            r.font.name = "Times New Roman"
            r.font.size = Pt(9.5)
            r.font.bold = bold

    doc.add_paragraph().paragraph_format.space_after = Pt(10)

    add_caption(
        doc,
        "Bảng 3.3: Cấu trúc dữ liệu lược đồ bảng findings trong SQLite WAL",
        is_table=True,
    )

    findings_cols = [
        ("finding_id", "TEXT (PK)", "Khóa chính của phát hiện an ninh (UUID)."),
        ("audit_id", "TEXT (FK)", "Khóa ngoại liên kết tới bảng audits."),
        ("file_path", "TEXT", "Đường dẫn tương đối của tệp tin chứa điểm nghi vấn bảo mật."),
        ("line_number", "INTEGER", "Vị trí số dòng mã xảy ra lỗi an ninh."),
        ("rule_id", "TEXT", "Mã định danh của quy tắc an ninh (ví dụ: 'SEC-SQLI-01')."),
        ("severity", "TEXT", "Mức độ nghiêm trọng: 'CRITICAL', 'HIGH', 'MEDIUM', 'LOW'."),
        ("confidence", "TEXT", "Độ tin cậy của cảnh báo: 'HIGH', 'MEDIUM', 'LOW'."),
        ("cwe_id", "TEXT", "Mã chuẩn hóa CWE tương ứng (ví dụ: 'CWE-89')."),
        ("title", "TEXT", "Tiêu đề tóm tắt ngắn gọn về lỗ hổng an ninh."),
        ("description", "TEXT", "Diễn giải chi tiết về cơ chế tấn công và nguy cơ."),
        ("code_snippet", "TEXT", "Trích dẫn đoạn mã nguồn vi phạm quy tắc an toàn."),
        ("fix_recommendation", "TEXT", "Hướng dẫn kỹ thuật và đoạn mã đề xuất để khắc phục lỗ hổng."),
    ]

    tbl_findings = doc.add_table(rows=len(findings_cols) + 1, cols=3)
    tbl_findings.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_borders(tbl_findings)

    for i, h in enumerate(["Tên trường (Column)", "Kiểu dữ liệu", "Mô tả ý nghĩa kỹ thuật"]):
        cell = tbl_findings.cell(0, i)
        set_cell_background(cell, "F1F5F9")
        set_cell_margins(cell, top=100, bottom=100, left=120, right=120)
        p = cell.paragraphs[0]
        p.paragraph_format.space_after = Pt(2)
        r = p.add_run(h)
        r.font.name = "Times New Roman"
        r.font.size = Pt(10.5)
        r.font.bold = True

    for row_idx, (col, ctype, cdesc) in enumerate(findings_cols, start=1):
        c0 = tbl_findings.cell(row_idx, 0)
        c1 = tbl_findings.cell(row_idx, 1)
        c2 = tbl_findings.cell(row_idx, 2)
        c0.width = Cm(3.5)
        c1.width = Cm(3.2)
        c2.width = Cm(9.3)
        set_cell_margins(c0, top=50, bottom=50, left=100, right=100)
        set_cell_margins(c1, top=50, bottom=50, left=100, right=100)
        set_cell_margins(c2, top=50, bottom=50, left=100, right=100)

        for cell, val, bold in [(c0, col, True), (c1, ctype, False), (c2, cdesc, False)]:
            p = cell.paragraphs[0]
            p.paragraph_format.space_after = Pt(2)
            r = p.add_run(val)
            r.font.name = "Times New Roman"
            r.font.size = Pt(9.5)
            r.font.bold = bold

    doc.add_paragraph().paragraph_format.space_after = Pt(10)

    add_figure_image(
        doc,
        diagrams_dir / "fig6_component_deployment.png",
        "Hình 3.6: Sơ đồ triển khai và kiến trúc thành phần hệ thống AI Code Auditor",
        width_in=6.0,
    )

    doc.add_page_break()
    print("Chapter 3 generated successfully.")

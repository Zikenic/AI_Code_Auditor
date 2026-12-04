"""Chapter 4: TRIỂN KHAI HỆ THỐNG for Đồ án 1 Report."""

from __future__ import annotations

from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.shared import Cm, Pt

from tools.da1_report_sections.common import (
    add_bullet_point,
    add_callout,
    add_caption,
    add_heading_1,
    add_heading_2,
    add_paragraph_styled,
    set_cell_background,
    set_cell_margins,
    set_table_borders,
)


def build_chapter_4(doc: Document, base_dir: Path):
    # =========================================================================
    # CHƯƠNG 4. TRIỂN KHAI HỆ THỐNG
    # =========================================================================
    add_heading_1(doc, "CHƯƠNG 4. TRIỂN KHAI HỆ THỐNG")

    # -------------------------------------------------------------------------
    # 4.1. Kiến trúc phân tách 4 cấu hình thực nghiệm (A, B, C, D)
    # -------------------------------------------------------------------------
    add_heading_2(doc, "4.1. Kiến trúc phân tách 4 cấu hình thực nghiệm (A, B, C, D)")

    add_paragraph_styled(
        doc,
        "Một trong những đóng góp học thuật quan trọng của đề tài là việc thiết kế và đóng băng 4 cấu hình "
        "kiểm toán riêng biệt (Configurations A, B, C, D) nhằm đánh giá định lượng, bóc tách chính xác ưu thế "
        "và giới hạn của từng phương pháp tiếp cận trong rà soát an ninh mã nguồn:",
    )

    add_bullet_point(
        doc,
        "Cấu hình A (Deterministic Static Baseline): ",
        "Đóng vai trò là mốc kiểm soát cơ sở (Baseline). Cấu hình này chỉ sử dụng động cơ phân tích tĩnh StaticEngine thuần túy, "
        "quét cú pháp mã nguồn bằng cây AST và đối sánh các quy tắc an ninh đã lập trình sẵn. Cấu hình A hoạt động hoàn toàn ngoại tuyến (offline), "
        "không sử dụng LLM, chi phí suy luận bằng 0 USD và thời gian chạy gần như tức thời.",
    )

    add_bullet_point(
        doc,
        "Cấu hình B (Direct LLM): ",
        "Phương pháp tiếp cận dựa hoàn toàn vào trí tuệ nhân tạo tạo sinh. Toàn bộ mã nguồn thay đổi được chia nhỏ thành các đoạn (chunks) "
        "và đưa trực tiếp vào prompt của mô hình ngôn ngữ lớn (GPT-6-luna) mà không kèm theo bất kỳ thông tin gợi ý nào từ phân tích tĩnh. "
        "Mô hình phải tự suy luận toàn bộ ngữ nghĩa và tìm kiếm lỗ hổng từ đầu.",
    )

    add_bullet_point(
        doc,
        "Cấu hình C (Static + LLM Triage): ",
        "Mô hình lọc kết hợp hai pha (Two-phase Triage). Pha 1: Động cơ tĩnh phân tích toàn bộ mã nguồn để sinh ra danh sách cảnh báo thô. "
        "Pha 2: Toàn bộ danh sách cảnh báo thô này được chuyển cho LLM làm nhiệm vụ thẩm định (Triage). Mô hình chỉ được phép giữ lại (Keep) "
        "các cảnh báo mà nó cho là đúng và loại bỏ (Drop) các cảnh báo sai; mô hình không được phép tự do sinh thêm lỗ hổng mới nằm ngoài danh sách tĩnh.",
    )

    add_bullet_point(
        doc,
        "Cấu hình D (Contextual Hybrid): ",
        "Kiến trúc lai ngữ cảnh đầy đủ tối ưu. Động cơ tĩnh quét mã nguồn và sinh cảnh báo thô. Tuy nhiên, thay vì giới hạn LLM vào vai trò lọc thô, "
        "hệ thống đưa cả đoạn mã nguồn gốc và danh sách cảnh báo tĩnh thô vào prompt của LLM dưới dạng bối cảnh bổ sung (Auxiliary Context). "
        "LLM đóng vai trò chuyên gia an ninh cấp cao: vừa kiểm tra và làm sạch các cảnh báo tĩnh, vừa tự do phát hiện thêm các lỗ hổng logic nghiệp vụ "
        "phức tạp mà bộ phân tích tĩnh đã bỏ sót.",
    )

    add_caption(
        doc,
        "Bảng 4.1: Bảng tham số kỹ thuật đóng băng của 4 Cấu hình A, B, C, D",
        is_table=True,
    )

    configs_meta = [
        ("Cấu hình A", "Deterministic Static", "Mã nguồn AST", "Không", "Không sử dụng", "N/A", "N/A", "N/A (Tĩnh)"),
        ("Cấu hình B", "Direct LLM", "Mã nguồn chia chunk", "Không", "cx/gpt-6-luna", "0.2", "32,768", "106 units"),
        ("Cấu hình C", "Static + LLM Triage", "Danh sách tĩnh thô + Mã", "Có (Bắt buộc)", "cx/gpt-6-luna", "0.2", "32,768", "100 units"),
        ("Cấu hình D", "Contextual Hybrid", "Mã chunk + Ngữ cảnh tĩnh", "Có (Bổ trợ)", "cx/gpt-6-luna", "0.2", "32,768", "106 units"),
    ]

    tbl_cfg = doc.add_table(rows=len(configs_meta) + 1, cols=8)
    tbl_cfg.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_borders(tbl_cfg)

    cfg_headers = ["Cấu hình", "Tên cơ chế", "Dữ liệu đầu vào Prompt", "Ngữ cảnh tĩnh", "Mô hình LLM", "Nhiệt độ (Temp)", "Max Tokens", "Đơn vị suy luận"]
    for i, h in enumerate(cfg_headers):
        cell = tbl_cfg.cell(0, i)
        set_cell_background(cell, "F1F5F9")
        set_cell_margins(cell, top=80, bottom=80, left=60, right=60)
        p = cell.paragraphs[0]
        p.paragraph_format.space_after = Pt(2)
        r = p.add_run(h)
        r.font.name = "Times New Roman"
        r.font.size = Pt(9.5)
        r.font.bold = True

    for row_idx, row_vals in enumerate(configs_meta, start=1):
        for col_idx, val in enumerate(row_vals):
            c = tbl_cfg.cell(row_idx, col_idx)
            set_cell_margins(c, top=50, bottom=50, left=60, right=60)
            p = c.paragraphs[0]
            p.paragraph_format.space_after = Pt(2)
            r = p.add_run(val)
            r.font.name = "Times New Roman"
            r.font.size = Pt(9)
            if col_idx in (0, 1):
                r.font.bold = True

    doc.add_paragraph().paragraph_format.space_after = Pt(10)

    # -------------------------------------------------------------------------
    # 4.2. Triển khai đường ống phân tích tĩnh và tiền xử lý mã nguồn
    # -------------------------------------------------------------------------
    add_heading_2(doc, "4.2. Triển khai đường ống phân tích tĩnh và tiền xử lý mã nguồn")

    add_paragraph_styled(
        doc,
        "Đường ống phân tích tĩnh của hệ thống được hiện thực hóa qua lớp StaticEngine tại mô đun `src/ai_code_auditor/static_engine.py`. "
        "Động cơ phân tích hoạt động trên nền tảng thư viện phân tích cú pháp chuẩn của Python (`ast`), triển khai các bộ kiểm tra "
        "dựa trên mẫu hành vi (Visitor Pattern).",
    )

    add_paragraph_styled(
        doc,
        "Để đảm bảo khả năng xử lý linh hoạt các tệp tin mã nguồn có kích thước lớn, lớp SourceChunker thực hiện phân chia mã nguồn "
        "thành các đoạn phân tích độc lập (Inference Units). Mỗi đoạn chứa từ 800 đến 1,200 dòng mã kết hợp các dòng ngữ cảnh gối đầu (overlap) "
        "để không làm đứt đoạn logic giữa các hàm liên tiếp. Trong tập kiểm chuẩn 100 ca thực nghiệm, có 5 trường hợp tập tin mã nguồn lớn "
        "(gồm `CAND-0007`, `CAND-0008`, `CAND-0009`, `CAND-0026` [3 chunks] và `CAND-0032`) đã được phân mảnh thành công, tạo nên 106 đơn vị "
        "suy luận độc lập ở Cấu hình B và Cấu hình D.",
    )

    add_paragraph_styled(
        doc,
        "Sau khi quét toàn bộ tệp, hàm `apply_changed_line_filter()` sẽ đối chiếu vị trí số dòng của các cảnh báo với danh sách các dòng "
        "thay đổi trong Git Unified Diff. Những cảnh báo nằm ngoài phạm vi thay đổi của Pull Request sẽ được loại trừ tự động, "
        "giúp hệ thống hoàn toàn tập trung vào mã nguồn mới hoặc mã nguồn bị sửa đổi.",
    )

    # -------------------------------------------------------------------------
    # 4.3. Tích hợp cổng LLM và Kiểm soát ngân sách
    # -------------------------------------------------------------------------
    add_heading_2(doc, "4.3. Tích hợp cổng LLM và Kiểm soát ngân sách (Budget Guard & Unit Store)")

    add_paragraph_styled(
        doc,
        "Việc tích hợp mô hình ngôn ngữ lớn thương mại tiềm ẩn nguy cơ thất thoát tài chính nghiêm trọng nếu không có cơ chế quản lý "
        "ngân sách chặt chẽ. Hệ thống triển khai lớp BenchmarkBudgetGuard và cơ chế Sổ cái ngân sách (Budget Ledger) tại `src/ai_code_auditor/budget.py` "
        "đáp ứng các nguyên tắc kế toán bất biến (Append-only Ledger).",
    )

    add_caption(
        doc,
        "Bảng 4.2: Đặc tả các trạng thái trong Sổ cái Ngân sách Budget Ledger",
        is_table=True,
    )

    ledger_states = [
        ("RESERVED", "Hệ thống tạm giữ một khoản ngân sách dự phòng ước tính trước khi thực hiện gọi API LLM."),
        ("DISPATCH_STARTED", "Yêu cầu HTTP thực sự đã được gửi tới cổng suy luận LLM Gateway nhưng chưa nhận phản hồi."),
        ("RECONCILED", "Đã nhận thành công phản hồi hợp lệ từ LLM, lưu vết chi phí thực tế dựa trên số token tiêu thụ."),
        ("RELEASED", "Lệnh gọi bị hủy hoặc gặp lỗi trước khi gửi yêu cầu, số tiền tạm giữ được hoàn trả vào ngân sách khả dụng."),
        ("OUTCOME_UNKNOWN", "Mạng bị đứt đoạn hoặc hết thời gian chờ sau khi đã gửi yêu cầu; kết quả không xác định."),
    ]

    tbl_led = doc.add_table(rows=len(ledger_states) + 1, cols=2)
    tbl_led.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_borders(tbl_led)

    for i, h in enumerate(["Trạng thái Sổ cái (Ledger State)", "Ý nghĩa và Quy tắc kế toán an toàn"]):
        cell = tbl_led.cell(0, i)
        set_cell_background(cell, "F1F5F9")
        set_cell_margins(cell, top=100, bottom=100, left=120, right=120)
        p = cell.paragraphs[0]
        p.paragraph_format.space_after = Pt(2)
        r = p.add_run(h)
        r.font.name = "Times New Roman"
        r.font.size = Pt(10.5)
        r.font.bold = True

    for row_idx, (st, desc) in enumerate(ledger_states, start=1):
        c0 = tbl_led.cell(row_idx, 0)
        c1 = tbl_led.cell(row_idx, 1)
        c0.width = Cm(4.5)
        c1.width = Cm(11.5)
        set_cell_margins(c0, top=60, bottom=60, left=100, right=100)
        set_cell_margins(c1, top=60, bottom=60, left=100, right=100)

        for cell, val, bold in [(c0, st, True), (c1, desc, False)]:
            p = cell.paragraphs[0]
            p.paragraph_format.space_after = Pt(2)
            r = p.add_run(val)
            r.font.name = "Times New Roman"
            r.font.size = Pt(10)
            r.font.bold = bold

    doc.add_paragraph().paragraph_format.space_after = Pt(10)

    add_callout(
        doc,
        "Cơ chế Khôi phục An toàn có Ủy quyền Tường minh (Explicit Authorization Flags): Trong quá trình rà soát Cấu hình B, "
        "đơn vị suy luận `B_CAND-0008_chunk_1` (mã vé `tkt-20457d5c`) từng bị gián đoạn mạng ở trạng thái `DISPATCH_STARTED`. "
        "Để bảo vệ tuyệt đối tính an toàn tài chính, BenchmarkBudgetGuard mặc định chặn mọi hành vi tự ý gọi lại (re-dispatch) "
        "khi chưa rõ liệu cổng LLM đã tính tiền lần gọi trước hay chưa. Hệ thống yêu cầu người vận hành phải cung cấp cờ CLI ủy quyền "
        "tường minh `--allow-retry-uncertain` và `--allow-retry-lost-response`. Khi có cờ này, hệ thống sẽ bảo lưu toàn bộ lịch sử vé cũ "
        "trong sổ cái, ghi nhận vé mới với chỉ số attempt_index được tăng tiến và tiếp tục thực thi an toàn mà không làm rách lưới ngân sách.",
        title="BẢO VỆ GIAO DỊCH VÀ KHÔI PHỤC NGÂN SÁCH AN TOÀN",
        box_type="warning",
    )

    add_paragraph_styled(
        doc,
        "Đồng thời, lớp InferenceUnitStore quản lý việc lưu trữ các tệp kết quả suy luận nguyên tử (JSON) tại thư mục `units/`. "
        "Mỗi tệp được định danh theo khóa `{config}_{case_id}_{chunk_id}.json`. Trước khi thực hiện bất kỳ lệnh gọi API trả phí nào, "
        "hệ thống luôn kiểm tra trong InferenceUnitStore. Nếu kết quả đã tồn tại và hợp lệ, hệ thống sẽ nạp lại ngay lập tức mà không "
        "phát sinh thêm bất kỳ chi phí nào.",
    )

    # -------------------------------------------------------------------------
    # 4.4. Xây dựng dịch vụ Backend FastAPI và Webhook Intake
    # -------------------------------------------------------------------------
    add_heading_2(doc, "4.4. Xây dựng dịch vụ Backend FastAPI và Webhook Intake")

    add_paragraph_styled(
        doc,
        "Dịch vụ Backend được xây dựng bằng nền tảng FastAPI hiệu năng cao tại `src/ai_code_auditor/app.py`. "
        "Hệ thống cung cấp điểm cuối `POST /webhook/github` chuyên trách tiếp nhận các sự kiện từ GitHub. "
        "Quy trình xử lý tại điểm cuối này tuân thủ nguyên tắc xử lý nhanh:",
    )

    add_bullet_point(
        doc,
        "1. Trích xuất tiêu đề xác thực: ",
        "Đọc tiêu đề `X-Hub-Signature-256` và `X-GitHub-Delivery` từ yêu cầu HTTP.",
    )

    add_bullet_point(
        doc,
        "2. Kiểm tra chữ ký mật mã an toàn: ",
        "Tính toán HMAC-SHA256 trên nội dung thô `await request.body()` bằng khóa bí mật đã cấu hình. Sử dụng hàm `hmac.compare_digest` "
        "để so sánh an toàn thời gian hằng số. Nếu chữ ký không khớp, lập tức trả về mã HTTP 401 Unauthorized.",
    )

    add_bullet_point(
        doc,
        "3. Kiểm tra tính lũy đọng (Idempotency): ",
        "Kiểm tra xem mã giao nhận `X-GitHub-Delivery` đã từng được tiếp nhận chưa. Nếu trùng lặp, trả về mã 200 OK với thông báo bỏ qua.",
    )

    add_bullet_point(
        doc,
        "4. Đẩy tác vụ vào hàng đợi và phản hồi nhanh: ",
        "Ghi nhận tác vụ mới vào bảng `audits` ở trạng thái `queued` và trả về ngay mã HTTP 202 Accepted cho GitHub với thời gian xử lý dưới 50 mili-giây.",
    )

    # -------------------------------------------------------------------------
    # 4.5. Triển khai Hàng đợi bền vững và Worker phân tán
    # -------------------------------------------------------------------------
    add_heading_2(doc, "4.5. Triển khai Hàng đợi bền vững và Worker phân tán")

    add_paragraph_styled(
        doc,
        "Thành phần xử lý nền AuditQueueWorker tại `src/ai_code_auditor/worker.py` vận hành theo mô hình chu trình khép kín:",
    )

    add_bullet_point(
        doc,
        "Nhận việc nguyên tử (Atomic Claiming): ",
        "Worker sử dụng câu truy vấn `SELECT audit_id FROM audits WHERE status='queued' ORDER BY created_at LIMIT 1` "
        "trong khối giao dịch `BEGIN IMMEDIATE` của SQLite. Ngay sau khi chọn được bản ghi, worker cập nhật trạng thái sang `processing`, "
        "gán `worker_id=os.getpid()`, sinh mã bảo vệ ngẫu nhiên `claim_token=uuid4()`, và thiết lập thời hạn thuê `lease_expires_at = now + 300s`.",
    )

    add_bullet_point(
        doc,
        "Duy trì nhịp tim (Heartbeat Thread): ",
        "Trong suốt thời gian thực thi phân tích mã và gọi LLM, một tiểu trình nền độc lập định kỳ gửi tín hiệu nhịp tim mỗi 30 giây, "
        "gia hạn thời điểm `lease_expires_at` để thông báo cho hệ thống biết worker vẫn đang hoạt động bình thường.",
    )

    add_bullet_point(
        doc,
        "Tiến trình dọn dẹp và cứu tác vụ (Recovery Sweeper): ",
        "Nếu một worker bị sập nguồn đột ngột, tiến trình dọn dẹp định kỳ phát hiện các tác vụ có trạng thái `processing` nhưng `lease_expires_at < now`. "
        "Hệ thống sẽ tự động thu hồi quyền, tăng `retry_count` lên 1 và chuyển trạng thái trở lại `queued` nếu chưa vượt quá 3 lần thử.",
    )

    # -------------------------------------------------------------------------
    # 4.6. Bộ điều phối không gian làm việc Git (GitWorkspaceProvider)
    # -------------------------------------------------------------------------
    add_heading_2(doc, "4.6. Bộ điều phối không gian làm việc Git (GitWorkspaceProvider)")

    add_paragraph_styled(
        doc,
        "Để đảm bảo an toàn tuyệt đối và tính toàn vẹn dữ liệu cho máy chủ, lớp GitWorkspaceProvider tại `src/ai_code_auditor/workspace.py` "
        "quản lý việc nạp mã nguồn theo mô hình vòng đời ngữ cảnh (Context Manager):",
    )

    add_bullet_point(
        doc,
        "Khởi tạo thư mục tạm thời: ",
        "Sử dụng `tempfile.TemporaryDirectory` tạo thư mục làm việc cô lập trên đĩa cứng.",
    )

    add_bullet_point(
        doc,
        "Xác thực an toàn khi tải mã nguồn: ",
        "Tiêm mã truy cập GitHub Token động vào URL tải mã dưới dạng `https://x-access-token:{token}@github.com/{repo}.git`, "
        "ngăn chặn việc lộ lọt token vào nhật ký hệ thống (log masking).",
    )

    add_bullet_point(
        doc,
        "Định vị chính xác nhánh commit: ",
        "Thực hiện lệnh `git checkout {commit_sha}` để đảm bảo mã nguồn được phân tích khớp chính xác 100% với trạng thái lập trình viên vừa đẩy lên.",
    )

    add_bullet_point(
        doc,
        "Dọn dẹp tự động: ",
        "Khi khối lệnh kết thúc (hoặc xảy ra ngoại lệ), toàn bộ thư mục tạm thời cùng mã nguồn được giải phóng và xóa sạch khỏi đĩa cứng.",
    )

    # -------------------------------------------------------------------------
    # 4.7. Hệ thống xuất bản phản hồi GitHub PR (Feedback Reporter)
    # -------------------------------------------------------------------------
    add_heading_2(doc, "4.7. Hệ thống xuất bản phản hồi GitHub PR (Feedback Reporter)")

    add_paragraph_styled(
        doc,
        "Sau khi hoàn tất quá trình rà soát an ninh, mô đun GitHubPRFeedbackReporter tại `src/ai_code_auditor/reporter.py` "
        "chịu trách nhiệm tổng hợp các phát hiện và xuất bản kết quả lên giao diện Pull Request:",
    )

    add_bullet_point(
        doc,
        "Biên tập báo cáo Markdown trực quan: ",
        "Báo cáo được cấu trúc thành các thẻ gập (collapsible sections), hiển thị huy hiệu thống kê tổng số lỗi theo từng cấp độ "
        "(CRITICAL, HIGH, MEDIUM, LOW), trích xuất đoạn mã có lỗi kèm số dòng, và cung cấp đoạn mã sửa đổi mẫu (fix code block).",
    )

    add_bullet_point(
        doc,
        "Đăng tải qua GitHub REST API: ",
        "Gửi yêu cầu HTTP POST tới `https://api.github.com/repos/{owner}/{repo}/issues/{pr_number}/comments` bằng GitHub Token có quyền `pull_requests:write`.",
    )

    add_bullet_point(
        doc,
        "Chống trùng lặp nhận xét (Idempotent Reporting): ",
        "Hệ thống đính kèm một mã băm ẩn (Hidden HTML Signature Comment) trong nội dung nhận xét. Trước khi đăng mới, hệ thống kiểm tra "
        "nếu nhận xét cho commit đó đã tồn tại thì sẽ thực hiện cập nhật (PATCH) thay vì gửi nhiều nhận xét gây phiền toái cho lập trình viên.",
    )

    doc.add_page_break()
    print("Chapter 4 generated successfully.")

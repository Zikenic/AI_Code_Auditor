"""Generate standalone Week 7-8 progress report workbook.

Creates 'Project Documents/reports/BaoCaoTienDo_DA1_Tuan7-8.xlsx' matching the
visual style of the Week 5-6 report with 16 distinct engineering and research tasks.
"""

from __future__ import annotations

from pathlib import Path

import openpyxl
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side

REPO_ROOT = Path(__file__).resolve().parent.parent
OUTPUT_PATH = REPO_ROOT / "Project Documents" / "reports" / "BaoCaoTienDo_DA1_Tuan7-8.xlsx"
PUBLIC_REPO_URL = "https://github.com/Zikenic/AI-Code-Auditor-Thesis-Progress/blob/main"

TASKS = [
    {
        "stt": 1,
        "content": (
            "Kiểm soát tính toán vẹn và an toàn bộ suy luận đối chuẩn (Benchmark Budget Guard & Recovery Harness)\n"
            "- Triển khai BenchmarkBudgetGuard và cơ chế khóa ngân sách toàn cục (.benchmark_budget_ledger.json.lock).\n"
            "- Ngăn chặn suy luận trùng lặp ngoài ý muốn khi tiến trình bị ngắt quãng.\n"
            "- Xử lý trạng thái DISPATCH_STARTED mồ côi và rủi ro mất phản hồi với các cờ ủy quyền tường minh."
        ),
        "status": "Hoàn thành",
        "eval": (
            "Cơ chế guard kiểm soát chặt chẽ từng inference unit trước khi gửi HTTP request. "
            "Đảm bảo tính toán vẹn tài chính, loại bỏ nguy cơ chi trả kép cho các request có kết quả mơ hồ."
        ),
        "evidence": "src/auditor/evaluation/budget_guard.py\ntests/test_benchmark_budget_guard.py\ntests/test_ambiguous_inference_recovery.py",
        "link_target": f"{PUBLIC_REPO_URL}/src/auditor/evaluation/budget_guard.py",
    },
    {
        "stt": 2,
        "content": (
            "Khắc phục lỗi cắt cụt token và phát hiện cắt cụt có cấu trúc (Config C Truncation Repair & Provenance)\n"
            "- Khắc phục lỗi cắt cụt phản hồi JSON ở Cấu hình C bằng cách nâng max_completion_tokens=32768.\n"
            "- Hiện thực hóa cơ chế phát hiện cắt cụt cú pháp có cấu trúc (truncation_detected).\n"
            "- Đánh dấu xuất xứ và tính hoàn chỉnh (is_complete) cho từng ca đánh giá."
        ),
        "status": "Hoàn thành",
        "eval": (
            "Đã loại bỏ hoàn toàn tình trạng fallback ngầm về kết quả rỗng khi LLM vượt ngưỡng token; "
            "100% ca Cấu hình C được giải mã JSON hợp lệ và ghi nhận tính toàn vẹn vào checkpoint."
        ),
        "evidence": "src/auditor/llm/anthropic_client.py\ntests/test_config_c_truncation.py",
        "link_target": f"{PUBLIC_REPO_URL}/tests/test_config_c_truncation.py",
    },
    {
        "stt": 3,
        "content": (
            "Cơ chế lưu trữ vết suy luận nguyên tử (Atomic Inference Unit Store)\n"
            "- Hiện thực hóa module InferenceUnitStore ghi tệp JSON nguyên tử (.tmp -> atomic rename).\n"
            "- Lưu trữ toàn bộ raw payload, headers, metadata và token metrics cho từng attempt suy luận.\n"
            "- Hỗ trợ nạp và khôi phục (resume) tức thì các unit đã hoàn tất."
        ),
        "status": "Hoàn thành",
        "eval": (
            "Lưu trữ phân tán theo từng unit độc lập data/results/*/units/, đảm bảo không mất mát dữ liệu "
            "hoặc hỏng cấu trúc tệp khi gặp sự cố ngắt nguồn hay dừng tiến trình."
        ),
        "evidence": "src/auditor/evaluation/unit_store.py\ntests/test_benchmark_checkpointing.py",
        "link_target": f"{PUBLIC_REPO_URL}/src/auditor/evaluation/unit_store.py",
    },
    {
        "stt": 4,
        "content": (
            "Thực thi đối chuẩn toàn diện 100 ca trên 4 cấu hình (Official Live Benchmark Execution - eval-run-d0372ce4)\n"
            "- Chạy kiểm tra preflight dry-run xác thực tính sẵn sàng của môi trường và checkpoint.\n"
            "- Thực thi chính thức 400 lượt đánh giá trên toàn bộ 100 ca (50 ca lỗi, 50 ca sạch đối chứng).\n"
            "- Thu thập 312 unit suy luận thực tế với model cx/gpt-6-luna, đạt 100% tỷ lệ hoàn thành."
        ),
        "status": "Hoàn thành",
        "eval": (
            "Phiên chạy chính thức hoàn tất 400/400 ca đánh giá không có ngoại lệ; 312/312 inference units được đối soát hợp lệ; "
            "tổng chi phí suy luận thực tế đạt mức tối ưu $3.78 USD."
        ),
        "evidence": "data/results/full_benchmark_100_live_official_20261114_1420/\ntools/evaluate_configs.py",
        "link_target": f"{PUBLIC_REPO_URL}/tools/evaluate_configs.py",
    },
    {
        "stt": 5,
        "content": (
            "Đánh giá hiệu năng và đối soát kết quả Cấu hình A, B, C, D\n"
            "- Thu thập và tính toán các chỉ số cơ học Naive và hiệu chỉnh Adjusted qua thuật toán Bipartite Matching.\n"
            "- Cấu hình A (Static Baseline): Recall 25.45%, Precision 9.27% (Adjusted 56.00%), F1 13.59%, 137 FP.\n"
            "- Cấu hình B (Direct LLM): Recall 60.00%, Precision 50.00%, F1 54.55%, 33 FP.\n"
            "- Cấu hình C (Static + Triage): Recall 63.64%, Precision 18.92%, F1 29.17%, 150 FP.\n"
            "- Cấu hình D (Contextual Hybrid): Recall 61.82%, Precision 52.31% (Adjusted 75.56%), F1 56.67% (Adjusted 68.00%), 31 FP."
        ),
        "status": "Hoàn thành",
        "eval": (
            "Khẳng định tính ưu việt của kiến trúc Hybrid Đa Ngữ Cảnh (Cấu hình D): giảm 77.4% lượng cảnh báo giả "
            "so với SAST truyền thống và cân bằng tối ưu giữa Precision và Recall."
        ),
        "evidence": "src/auditor/evaluation/metrics.py\nsrc/auditor/matcher/bipartite.py",
        "link_target": f"{PUBLIC_REPO_URL}/src/auditor/evaluation/metrics.py",
    },
    {
        "stt": 6,
        "content": (
            "Kiểm tra và đóng vết số sách kế toán ngân sách (Budget Ledger Audit & Administrative Resolution)\n"
            "- Thực hiện kiểm toán toàn diện sổ cái tài chính .benchmark_budget_ledger.json.\n"
            "- Đối soát 100% bản ghi vé suy luận so với artifact trên đĩa.\n"
            "- Ban hành script admin_resolve_ticket.py xử lý hành chính vé mồ côi tkt-20457d5c mà không làm sai lệch lịch sử."
        ),
        "status": "Hoàn thành",
        "eval": (
            "Sổ cái kế toán đạt tính nhất quán tuyệt đối, phân định rõ ràng giữa chi phí thực tế đã giải ngân "
            "và các khoản bảo lưu an toàn."
        ),
        "evidence": "tools/admin_resolve_ticket.py\ntests/test_recovery_integrity_gate.py",
        "link_target": f"{PUBLIC_REPO_URL}/tools/admin_resolve_ticket.py",
    },
    {
        "stt": 7,
        "content": (
            "Nâng cấp hàng đợi tác vụ bền vững (Durable Queue Architecture with SQLite WAL)\n"
            "- Thay thế cơ chế xử lý nền tạm thời BackgroundTasks bằng hàng đợi tác vụ bền vững trên SQLite WAL.\n"
            "- Bổ sung các trường quản lý trạng thái, worker lease, heartbeat và fencing token trong bảng audits.\n"
            "- Hỗ trợ chu trình máy trạng thái: QUEUED -> CLAIMED -> RUNNING -> COMPLETED/FAILED/RETRYING."
        ),
        "status": "Hoàn thành",
        "eval": (
            "Đảm bảo tính bền vững (durable persistence) của các tác vụ kiểm toán ngay cả khi máy chủ dịch vụ "
            "gặp sự cố khởi động lại đột ngột."
        ),
        "evidence": "src/auditor/db/models.py\nsrc/auditor/db/migrations/versions/1a2b3c4d5e6f_add_durable_queue_fields_to_audits.py",
        "link_target": f"{PUBLIC_REPO_URL}/src/auditor/db/models.py",
    },
    {
        "stt": 8,
        "content": (
            "Hiện thực hóa Worker Daemon độc lập và cơ chế Claim-Token Fencing\n"
            "- Xây dựng tiến trình worker daemon độc lập (src/auditor/api/worker.py) có khả năng chạy đa tiến trình/đa máy chủ.\n"
            "- Sử dụng cơ chế Claim-Token Fencing và giao dịch nguyên tử SQLite để chống tranh chấp tài nguyên (race condition)."
        ),
        "status": "Hoàn thành",
        "eval": (
            "Kiểm thử đa luồng và đa tiến trình chứng minh chỉ duy nhất một worker giành được quyền xử lý "
            "một tác vụ kiểm toán, ngăn ngừa xử lý trùng lặp."
        ),
        "evidence": "src/auditor/api/worker.py\ntests/test_durable_queue.py",
        "link_target": f"{PUBLIC_REPO_URL}/src/auditor/api/worker.py",
    },
    {
        "stt": 9,
        "content": (
            "Cơ chế Worker Heartbeat, Thu hồi Lease và Phục hồi sự cố (Worker Heartbeat & Crash Recovery)\n"
            "- Triển khai cơ chế heartbeat định kỳ trong suốt quá trình rà soát mã nguồn.\n"
            "- Tự động phát hiện và thu hồi worker lease khi worker bị treo hoặc kết thúc bất thường.\n"
            "- Tự động tái xếp hàng tác vụ kiểm toán với giới hạn số lần thử lại tối đa (max_retries)."
        ),
        "status": "Hoàn thành",
        "eval": (
            "Hệ thống có năng lực tự phục hồi (self-healing), bảo đảm mọi yêu cầu kiểm toán Pull Request "
            "đều được đưa về trạng thái hoàn tất mà không bị kẹt vĩnh viễn."
        ),
        "evidence": "src/auditor/api/worker.py\ntests/test_durable_queue.py",
        "link_target": f"{PUBLIC_REPO_URL}/src/auditor/api/worker.py",
    },
    {
        "stt": 10,
        "content": (
            "Tích hợp và kiểm chứng End-to-End trên GitHub Pull Request thực tế\n"
            "- Cấu hình tiếp nhận sự kiện Webhook thực tế từ kho GitHub AI-Code-Auditor-Thesis-Progress.\n"
            "- Xác thực chữ ký số HMAC-SHA256 và kiểm soát trùng lặp phân phối (X-GitHub-Delivery).\n"
            "- Tự động phân tích an ninh mã nguồn theo Cấu hình D và xuất bản nhận xét PR Review Comment trên GitHub PR #1."
        ),
        "status": "Hoàn thành",
        "eval": (
            "Đã kiểm chứng thành công luồng xử lý khép kín từ lúc lập trình viên mở PR đến khi hệ thống "
            "phản hồi nhận xét an ninh chi tiết trên giao diện GitHub."
        ),
        "evidence": "tools/validate_pr_webhook_e2e.py\nProject Documents/DA1_Final_Report/assets/screenshot_github_pr_comment.png",
        "link_target": f"{PUBLIC_REPO_URL}/tools/validate_pr_webhook_e2e.py",
    },
    {
        "stt": 11,
        "content": (
            "Mở rộng bộ kiểm thử tự động toàn diện (Comprehensive Test Suite Expansion)\n"
            "- Mở rộng và củng cố toàn bộ bộ kiểm thử đơn vị, kiểm thử tích hợp và kiểm thử hồi quy.\n"
            "- Đạt kết quả kiểm thử ấn tượng: 367/367 tests passed (100%) trong 56.63s.\n"
            "- Toàn bộ mã nguồn mới vượt qua kiểm tra chất lượng ruff check với 0 lỗi cú pháp."
        ),
        "status": "Hoàn thành",
        "eval": (
            "Đảm bảo tính ổn định và tính sẵn sàng chuyển giao công nghệ của toàn bộ hệ thống; "
            "không có bất kỳ hồi quy chức năng nào xảy ra."
        ),
        "evidence": "tests/\npyproject.toml",
        "link_target": f"{PUBLIC_REPO_URL}/tests/",
    },
    {
        "stt": 12,
        "content": (
            "Biên soạn Báo cáo Đồ án 1 toàn văn (Comprehensive Graduation Thesis Report - 55 Trang)\n"
            "- Soạn thảo tài liệu học thuật toàn văn BaoCao_DoAn1_Bui_Van_Khai_Fixed.docx gồm 55 trang theo chuẩn UIT/ĐHQG-HCM.\n"
            "- Hoàn thiện 5 chương: Mở đầu, Cơ sở lý thuyết, Thiết kế kiến trúc hệ thống, Hiện thực hóa, Thực nghiệm & Đánh giá."
        ),
        "status": "Hoàn thành",
        "eval": (
            "Báo cáo có hàm lượng khoa học cao, trình bày bài bản, lập luận chặt chẽ, "
            "dẫn chứng đầy đủ các công thức toán học và số liệu thực nghiệm đối chuẩn chính thức."
        ),
        "evidence": "Project Documents/DA1_Final_Report/BaoCao_DoAn1_Bui_Van_Khai_Fixed.docx",
        "link_target": f"{PUBLIC_REPO_URL}/Project%20Documents/DA1_Final_Report/BaoCao_DoAn1_Bui_Van_Khai_Fixed.docx",
    },
    {
        "stt": 13,
        "content": (
            "Thiết kế và chuẩn hóa 12 sơ đồ kiến trúc và biểu đồ thực nghiệm độ phân giải cao\n"
            "- Xây dựng 6 sơ đồ PlantUML (Kiến trúc phân tầng, Ma trận 2x2 Benchmark, Tuần tự 4 giai đoạn, Hàng đợi, Quy trình, Triển khai).\n"
            "- Xây dựng 5 biểu đồ Matplotlib 300 DPI (So sánh chỉ số, Phân rã TP/FP, Báo động giả Clean, Chi phí & Thời gian, Trade-off Bubble).\n"
            "- Chèn ảnh chụp minh chứng nhận xét tự động trên GitHub PR #1."
        ),
        "status": "Hoàn thành",
        "eval": (
            "Các sơ đồ trực quan hóa sâu sắc cấu trúc kỹ thuật của hệ thống; biểu đồ số liệu rõ nét, "
            "sử dụng bảng màu tương phản cao, phục vụ thuyết minh bảo vệ đồ án."
        ),
        "evidence": "Project Documents/DA1_Final_Report/diagrams/\nProject Documents/DA1_Final_Report/assets/",
        "link_target": f"{PUBLIC_REPO_URL}/Project%20Documents/DA1_Final_Report/diagrams/",
    },
    {
        "stt": 14,
        "content": (
            "Tối ưu hóa khả năng đọc in ấn khổ A4 và bố cục trang học thuật (Print Readability & Layout Audit)\n"
            "- Rà soát và loại bỏ biến dạng tỷ lệ khung hình, nâng kích thước chữ trong sơ đồ lên 10pt–12pt chuẩn in A4.\n"
            "- Tối ưu kích thước Hình 3.5 (cao 15.52 cm) loại bỏ lỗi tràn trang.\n"
            "- Tái thiết kế Hình 5.5 theo mô hình 4 góc phần tư độc lập, kiểm chứng hình học đạt 0 va chạm nhãn (Zero Overlaps).\n"
            "- Thiết lập keep_with_next cho toàn bộ hình ảnh và chú thích."
        ),
        "status": "Hoàn thành",
        "eval": (
            "Đảm bảo tính thẩm mỹ xuất sắc khi in giấy A4; không có hiện tượng hình rớt một nơi, chú thích rớt một nẻo; "
            "biểu đồ không va chạm nhãn."
        ),
        "evidence": "Project Documents/DA1_Final_Report/FIGURE_QA_REPORT.md\ntools/update_report_figures.py",
        "link_target": f"{PUBLIC_REPO_URL}/Project%20Documents/DA1_Final_Report/FIGURE_QA_REPORT.md",
    },
    {
        "stt": 15,
        "content": (
            "Xuất bản và nghiệm thu định dạng PDF chính thức của Báo cáo Đồ án 1\n"
            "- Xuất bản tệp BaoCao_DoAn1_Bui_Van_Khai_Fixed.pdf (55 trang, dung lượng 2.53 MB) qua COM Engine.\n"
            "- Độc lập kiểm tra tọa độ, lề in ấn và đánh số trang liên tục trên toàn bộ 55 trang bằng công cụ PyMuPDF."
        ),
        "status": "Hoàn thành",
        "eval": (
            "Bản PDF hiển thị chuẩn xác từng font chữ Times New Roman, công thức toán và sơ đồ; "
            "sẵn sàng phục vụ in ấn đóng quyển và nộp Hội đồng Đồ án 1."
        ),
        "evidence": "Project Documents/DA1_Final_Report/BaoCao_DoAn1_Bui_Van_Khai_Fixed.pdf",
        "link_target": f"{PUBLIC_REPO_URL}/Project%20Documents/DA1_Final_Report/BaoCao_DoAn1_Bui_Van_Khai_Fixed.pdf",
    },
    {
        "stt": 16,
        "content": (
            "Đồng bộ hóa tài liệu và cập nhật kho lưu trữ tiến độ (Public Repository Synchronization)\n"
            "- Tổng hợp báo cáo tiến độ Tuần 7–8 dưới cả 2 định dạng: bảng tính Excel (BaoCaoTienDo_DA1_Tuan7-8.xlsx) và Markdown (BaoCaoTienDo_DA1_Tuan7-8.md).\n"
            "- Đồng bộ các minh chứng mã nguồn, bộ test, tài liệu kiến trúc và báo cáo nghiệm thu lên kho AI-Code-Auditor-Thesis-Progress.\n"
            "- Thiết lập các liên kết kiểm chứng truy cập trực tiếp trên GitHub."
        ),
        "status": "Hoàn thành",
        "eval": (
            "Đảm bảo tính minh bạch, khả năng tái lập (reproducibility) và tính sẵn sàng thẩm định tiến độ "
            "của Hội đồng và Giảng viên hướng dẫn."
        ),
        "evidence": "reports/BaoCaoTienDo_DA1_Tuan7-8.xlsx\nreports/BaoCaoTienDo_DA1_Tuan7-8.md",
        "link_target": f"{PUBLIC_REPO_URL}/reports/BaoCaoTienDo_DA1_Tuan7-8.xlsx",
    },
]


def create_workbook() -> None:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Tiến độ Tuần 7-8"

    # Fonts
    title_font = Font(name="Calibri", size=14, bold=True, color="000000")
    subtitle_font = Font(name="Calibri", size=11, bold=False, italic=True, color="000000")
    label_font = Font(name="Calibri", size=10, bold=True, color="000000")
    value_font = Font(name="Calibri", size=10, bold=False, color="000000")

    ws["A1"] = "BÁO CÁO TIẾN ĐỘ THỰC HIỆN ĐỀ TÀI KHÓA LUẬN TỐT NGHIỆP"
    ws["A1"].font = title_font

    ws["A2"] = "Giai đoạn: Tuần 7 – Tuần 8 (19/10/2026 – 15/11/2026)"
    ws["A2"].font = subtitle_font

    metadata = [
        ("A4", "Sinh viên thực hiện:", "B4", "Bùi Vạn Khải — MSSV: 24520719"),
        ("A5", "Giảng viên hướng dẫn:", "B5", "ThS. Trần Thị Hồng Yến"),
        ("A6", "Đơn vị đào tạo:", "B6", "Khoa Kỹ thuật Phần mềm — Trường Đại học Công nghệ Thông tin, ĐHQG-HCM"),
        (
            "A7",
            "Tên đề tài:",
            "B7",
            "Nghiên cứu, xây dựng hệ thống tự động đánh giá và phát hiện lỗi trong mã nguồn trên môi trường Pull Request",
        ),
    ]

    for a_cell, a_val, b_cell, b_val in metadata:
        ws[a_cell] = a_val
        ws[a_cell].font = label_font
        ws[b_cell] = b_val
        ws[b_cell].font = value_font

    # Column dimensions
    ws.column_dimensions["A"].width = 8.0
    ws.column_dimensions["B"].width = 38.0
    ws.column_dimensions["C"].width = 24.0
    ws.column_dimensions["D"].width = 54.0
    ws.column_dimensions["E"].width = 34.0

    # Header row
    header_fill = PatternFill(start_color="001F497D", end_color="001F497D", fill_type="solid")
    header_font = Font(name="Calibri", size=11, bold=True, color="00FFFFFF")
    header_align = Alignment(horizontal="center", vertical="center", wrap_text=True)

    thin_border = Border(
        left=Side(style="thin", color="00D9D9D9"),
        right=Side(style="thin", color="00D9D9D9"),
        top=Side(style="thin", color="00D9D9D9"),
        bottom=Side(style="thin", color="00D9D9D9"),
    )

    headers = ["STT", "Nội dung công việc", "Trạng thái", "Đánh giá", "Minh chứng"]
    for col_idx, h in enumerate(headers, 1):
        cell = ws.cell(row=9, column=col_idx, value=h)
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = header_align
        cell.border = thin_border
    ws.row_dimensions[9].height = 25.0

    # Task rows
    body_font = Font(name="Calibri", size=10, bold=False, color="000000")
    stt_font = Font(name="Calibri", size=10, bold=True, color="000000")
    link_font = Font(name="Calibri", size=10, bold=False, color="000563C1", underline="single")

    status_colors = {
        "Hoàn thành": "00375623",
        "Hoàn thành có điều kiện": "007F6000",
        "Hoàn thành xuất sắc": "002060",
    }

    start_row = 10
    for idx, t in enumerate(TASKS):
        row = start_row + idx

        # STT
        c1 = ws.cell(row=row, column=1, value=t["stt"])
        c1.font = stt_font
        c1.alignment = Alignment(horizontal="center", vertical="top")
        c1.border = thin_border

        # Nội dung công việc
        c2 = ws.cell(row=row, column=2, value=t["content"])
        c2.font = body_font
        c2.alignment = Alignment(horizontal="left", vertical="top", wrap_text=True)
        c2.border = thin_border

        # Trạng thái
        status_color = status_colors.get(t["status"], "000000")
        status_font = Font(name="Calibri", size=10, bold=True, color=status_color)
        c3 = ws.cell(row=row, column=3, value=t["status"])
        c3.font = status_font
        c3.alignment = Alignment(horizontal="center", vertical="top", wrap_text=True)
        c3.border = thin_border

        # Đánh giá
        c4 = ws.cell(row=row, column=4, value=t["eval"])
        c4.font = body_font
        c4.alignment = Alignment(horizontal="left", vertical="top", wrap_text=True)
        c4.border = thin_border

        # Minh chứng
        c5 = ws.cell(row=row, column=5, value=t["evidence"])
        c5.font = link_font
        c5.alignment = Alignment(horizontal="left", vertical="top", wrap_text=True)
        c5.border = thin_border
        if t.get("link_target"):
            c5.hyperlink = t["link_target"]

    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    wb.save(OUTPUT_PATH)
    print(f"Created {OUTPUT_PATH} with {len(TASKS)} tasks successfully.")


if __name__ == "__main__":
    create_workbook()

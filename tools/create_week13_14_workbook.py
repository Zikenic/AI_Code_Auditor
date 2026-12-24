"""Generate Week 13-14 progress report workbook matching Week 11-12 layout and styling.

Creates:
- Project Documents/reports/BaoCaoTienDo_DA1_Tuan13-14.xlsx
- reports/BaoCaoTienDo_DA1_Tuan13-14.xlsx
"""

from __future__ import annotations

from pathlib import Path

import openpyxl
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side

REPO_ROOT = Path(__file__).resolve().parent.parent
OUTPUT_PATHS = [
    REPO_ROOT / "Project Documents" / "reports" / "BaoCaoTienDo_DA1_Tuan13-14.xlsx",
    REPO_ROOT / "reports" / "BaoCaoTienDo_DA1_Tuan13-14.xlsx",
]
PUBLIC_REPO_URL = "https://github.com/Zikenic/AI_Code_Auditor/blob/main"

TASKS = [
    {
        "stt": 1,
        "content": (
            "Sửa lỗi gán nhầm đường dẫn file & chuẩn hóa diff PR theo merge-base\n"
            "- Loại bỏ hành vi tự động gán file_path không hợp lệ về expected_file_path trong parser.py và hybrid_engine.py; từ chối kèm lý do rõ ràng (unrecognized/ambiguous/missing_file_path).\n"
            "- Chuyển tính diff PR từ two-dot (base..head) sang three-dot merge-base (base...head) trong git_provider.py và processor.py để tránh nhiễu từ các commit mới trên nhánh nền."
        ),
        "status": "Hoàn thành",
        "eval": (
            "Ngăn chặn sai lệch quy kết file khi LLM phát sinh đường dẫn ảo; đảm bảo phạm vi diff PR phản ánh "
            "đúng các thay đổi do Pull Request tạo ra."
        ),
        "evidence": (
            "src/auditor/llm/parser.py\n"
            "src/auditor/llm/hybrid_engine.py\n"
            "src/auditor/orchestration/git_provider.py\n"
            "src/auditor/api/processor.py"
        ),
        "link_target": f"{PUBLIC_REPO_URL}/src/auditor/llm/parser.py",
    },
    {
        "stt": 2,
        "content": (
            "Triển khai quy trình review hàng loạt PR không phụ thuộc Webhook\n"
            "- Bổ sung bảng audit_batches và migration Alembic 3c4d5e6f7a8b (thêm audits.batch_id nullable).\n"
            "- Xây dựng GitHubPullRequestClient (httpx) lấy danh sách PR mở có phân trang và xử lý lỗi 401/403/404/429/timeout có che giấu token.\n"
            "- Triển khai router /api/v1/batches: xem trước khối lượng & ước lượng token/chi phí, chống gửi trùng (hỗ trợ force_rescan), thực thi song song có giới hạn (ThreadPoolExecutor, tối đa 10 PR/batch), cô lập lỗi từng PR, thử lại toàn bộ hoặc từng PR lỗi riêng lẻ, tắt mặc định tự động bình luận GitHub."
        ),
        "status": "Hoàn thành",
        "eval": (
            "Cho phép demo và sử dụng trực tiếp trên máy cục bộ mà không cần webhook hay public tunnel; "
            "giữ nguyên luồng webhook hiện có và không phát sinh hạ tầng Redis/Celery."
        ),
        "evidence": (
            "src/auditor/orchestration/github_client.py\n"
            "src/auditor/api/batches.py\n"
            "src/auditor/db/models.py\n"
            "src/auditor/db/migrations/versions/3c4d5e6f7a8b_add_batch_reviews_table.py"
        ),
        "link_target": f"{PUBLIC_REPO_URL}/src/auditor/api/batches.py",
    },
    {
        "stt": 3,
        "content": (
            "Xây dựng tầng AI Guardrails (Input, Output & Ngân sách chia sẻ)\n"
            "- Input: lọc file nhị phân/lockfile/quá lớn và cắt bỏ đúng section diff (kể cả đường dẫn Git C-quoted, tiếng Việt có dấu, khoảng trắng, đổi tên/xóa với core.quotepath=false), che giấu secret/token trước khi gửi LLM, phát hiện tín hiệu prompt-injection (cảnh báo) và giới hạn token/dung lượng đầu vào.\n"
            "- Output: kiểm tra taxonomy/severity/line-bounds/file_path, gộp trùng lặp, phân biệt valid_empty với malformed_json/invalid_schema, ghi rõ danh sách finding bị từ chối và lý do.\n"
            "- Chi phí: SharedBudgetTracker thread-safe đặt cọc bảo thủ theo max_completion_tokens thực tế cho cả Config B/C/D."
        ),
        "status": "Hoàn thành",
        "eval": (
            "Giảm thiểu rủi ro rò rỉ bí mật, gửi thừa dữ liệu lockfile/file quá lớn và sai lệch quy kết finding; "
            "bảo vệ hạn mức chi phí khi chạy đồng thời nhiều PR."
        ),
        "evidence": (
            "src/auditor/llm/guardrails.py\n"
            "src/auditor/llm/adapter.py\n"
            "src/auditor/llm/engine.py\n"
            "src/auditor/orchestration/dispatcher.py"
        ),
        "link_target": f"{PUBLIC_REPO_URL}/src/auditor/llm/guardrails.py",
    },
    {
        "stt": 4,
        "content": (
            "Ổn định hóa bảo toàn chi phí khi lỗi, đặt cọc bền vững và khôi phục batch gián đoạn\n"
            "- Bảo toàn usage/guardrails từ Adapter -> Dispatcher -> Processor -> DB -> Batch rollup -> Retry trên cả luồng lỗi và multi-chunk lỗi giữa chừng (P0-01).\n"
            "- Bổ sung callback bền vững on_reserve / on_reconcile / on_unknown để lưu ngay cả chi phí chunk đã xong và đặt cọc chunk đang chạy xuống SQLite; chuyển đổi đặt cọc treo thành unknown_cost_usd khi hết hạn lease (P0-02/Finding 01).\n"
            "- Bổ sung khôi phục ngân sách theo hướng fail-closed (BudgetRestorationError, HTTP 409/503) và giữ Config A hoạt động bình thường.\n"
            "- Bổ sung luồng gia hạn heartbeat bằng session riêng, chuyển GET /api/v1/batches/{id} sang read-only, bỏ except TypeError chạy lặp, thêm reconcile_unfinished_batches() (bao gồm cả batch paused) và nút Resume Pending."
        ),
        "status": "Hoàn thành",
        "eval": (
            "Đóng toàn bộ 5 phát hiện ổn định hóa và 2 edge-case khôi phục từ các đợt kiểm toán độc lập; "
            "không làm mất chi phí chunk đã chạy hay tự động gọi lại LLM tốn phí khi restart."
        ),
        "evidence": (
            "src/auditor/api/batches.py\n"
            "src/auditor/llm/guardrails.py\n"
            "src/auditor/db/repository.py\n"
            "src/auditor/api/app.py"
        ),
        "link_target": f"{PUBLIC_REPO_URL}/src/auditor/api/batches.py",
    },
    {
        "stt": 5,
        "content": (
            "Phân biệt rõ lỗi công cụ phân tích tĩnh với kết quả rỗng hợp lệ\n"
            "- Bổ sung last_run_report trong StaticAnalysisEngine phân tách trạng thái ok, skipped, unavailable, timeout, invalid_output và failed cho từng công cụ (Ruff, Semgrep).\n"
            "- Cập nhật ConfigurationDispatcher trả về FAILED/PARTIAL kèm provenance[\"static_analysis\"] khi công cụ gặp sự cố thay vì âm thầm trả về 0 finding."
        ),
        "status": "Hoàn thành",
        "eval": (
            "Loại bỏ nguy cơ nhầm lẫn giữa mã nguồn sạch và môi trường thiếu công cụ SAST — yếu tố quan trọng "
            "cho tính chính xác học thuật khi đánh giá thực nghiệm."
        ),
        "evidence": (
            "src/auditor/static_analysis/engine.py\n"
            "src/auditor/orchestration/dispatcher.py"
        ),
        "link_target": f"{PUBLIC_REPO_URL}/src/auditor/static_analysis/engine.py",
    },
    {
        "stt": 6,
        "content": (
            "Tái cấu trúc & nâng cấp giao diện Web Reviewer Dashboard (6 màn hình)\n"
            "- Tách module frontend/src/App.tsx thành: OverviewPage, PullRequestsPage, BatchReviewsPage, AuditHistoryPage, AuditDetailPage, SettingsPage và types.ts.\n"
            "- Bổ sung KPI thực từ CSDL, tìm kiếm/chọn nhiều PR & xem trước ước lượng chi phí, theo dõi tiến trình batch (tách bạch Estimated / Reserved / Actual / Unknown / Remaining), retry từng PR lỗi, nút Resume Pending, phân trang/lọc/sắp xếp & auto-polling lịch sử audit, bảng giải thích finding bị từ chối và nút duyệt đăng bình luận GitHub."
        ),
        "status": "Hoàn thành",
        "eval": (
            "Hoàn thiện trải nghiệm sản phẩm phục vụ trình diễn đồ án; không sử dụng số liệu giả lập; "
            "tất cả 6 màn hình hoạt động sạch ở cả desktop và mobile."
        ),
        "evidence": (
            "frontend/src/App.tsx\n"
            "frontend/src/components/\n"
            "frontend/src/api.ts\n"
            "frontend/src/types.ts\n"
            "frontend/src/styles.css"
        ),
        "link_target": f"{PUBLIC_REPO_URL}/frontend/src/App.tsx",
    },
    {
        "stt": 7,
        "content": (
            "Kiểm thử tự động tích hợp, hồi quy, migration, Docker và Browser QA\n"
            "- Bổ sung tests/test_bulk_pr_and_guardrails.py (10 tests) và tests/test_stabilization_regressions.py (12 tests) chạy 100% offline bằng mock/SQLite cô lập.\n"
            "- Chạy bộ hồi quy đầy đủ (414 passed tại mốc trước sửa Finding 01/02; 22/22 tests mục tiêu passed sau sửa multi-chunk), ruff check 0 lỗi, frontend tsc && vite build thành công, Alembic upgrade/downgrade/upgrade và docker compose config hợp lệ.\n"
            "- Kiểm thử trình duyệt trực quan trên 6 màn hình ở 3 kích thước (1366x768, 1920x1080, 390x844): 0 lỗi console, 0 tràn ngang cấp trang; tinh chỉnh lưới KPI 3x2 / 4x2 và form Fetch PRs rồi build lại."
        ),
        "status": "Hoàn thành",
        "eval": (
            "Bằng chứng xác minh đa tầng (unit, integration, end-to-end mocked HTTP, DB recovery, browser QA) "
            "đảm bảo hệ thống ổn định cho buổi demo có kiểm soát."
        ),
        "evidence": (
            "tests/test_bulk_pr_and_guardrails.py\n"
            "tests/test_stabilization_regressions.py\n"
            "docs/stabilization_and_verification_report.md"
        ),
        "link_target": f"{PUBLIC_REPO_URL}/tests/test_stabilization_regressions.py",
    },
    {
        "stt": 8,
        "content": (
            "Cập nhật tài liệu kỹ thuật, phân định phiên bản thực nghiệm & báo cáo Đồ án 1 (bản v2)\n"
            "- Biên soạn docs/weekly_sprint_bulk_pr_and_guardrails.md và docs/stabilization_and_verification_report.md.\n"
            "- Tạo bản báo cáo Word mới BaoCao_DoAn1_Bui_Van_Khai_Fixed_v2_Tuan13-14.docx (giữ nguyên bản gốc) bổ sung chương/mục cập nhật Tuần 13-14.\n"
            "- Tách bạch rõ Experimental Baseline (kết quả benchmark 100 ca cũ) và Enhanced Implementation (phiên bản mở rộng hiện tại) để đảm bảo trung thực học thuật."
        ),
        "status": "Hoàn thành",
        "eval": (
            "Đảm bảo tính truy xuất và trung thực khoa học: không ghi đè dữ liệu chuẩn hay kết quả benchmark cũ, "
            "công bố rõ chênh lệch khi chạy lại đối chứng."
        ),
        "evidence": (
            "docs/weekly_sprint_bulk_pr_and_guardrails.md\n"
            "docs/stabilization_and_verification_report.md\n"
            "Project Documents/DA1_Final_Report/BaoCao_DoAn1_Bui_Van_Khai_Fixed_v2_Tuan13-14.docx"
        ),
        "link_target": f"{PUBLIC_REPO_URL}/docs/stabilization_and_verification_report.md",
    },
    {
        "stt": 9,
        "content": (
            "Chạy lại đối chứng benchmark 100 ca (live) trên phiên bản Enhanced Implementation (eval-run-e49ed31f)\n"
            "- Chạy cô lập đủ 4 cấu hình A/B/C/D x 100 ca (cx/gpt-6-luna qua http://localhost:20128/v1) vào thư mục mới data/results/full_benchmark_100_live_enhanced_20261225/ (giữ nguyên artifact lịch sử): 100/100 thành công, 0 lỗi/0 truncation trên 312 request, 1.054.938 token (929.997 in + 124.941 out).\n"
            "- Config A trùng khớp 100% (TP=14, FN=41, Clean=10.00%, Recall=25.45%). Prompt token trùng khớp (B=277.689, D=350.594, C=+25 token).\n"
            "- So với Luna Baseline 01/12/2026: completion token tăng gần gấp đôi (+95%), Recall B tăng 56.36% -> 65.45% (C: 63.64% -> 61.82%, D: 61.82% -> 60.00%), tỷ lệ cảnh báo clean-control tăng (B: 18%->38%, C: 20%->38%, D: 20%->30%), triaging loại FP tĩnh của C giữ nguyên 127/131."
        ),
        "status": "Hoàn thành",
        "eval": (
            "Chứng minh tính xác định của Config A và prompt đầu vào, đồng thời lượng hóa rõ độ biến thiên "
            "của mô hình nền theo thời gian. Lưu ý: EvaluationRunner gọi engine trực tiếp nên không kích hoạt "
            "lớp lọc diff/redaction của DispatcherAuditProcessor (lớp đó được kiểm thử qua 22 tests tích hợp)."
        ),
        "evidence": (
            "docs/enhanced_benchmark_comparison_20261225.md\n"
            "data/results/full_benchmark_100_live_enhanced_20261225/evaluation_comparison_report.md\n"
            "data/results/full_benchmark_100_live_enhanced_20261225/run_metadata.json\n"
            "data/results/full_benchmark_100_live_enhanced_20261225/cost_summary.json"
        ),
        "link_target": f"{PUBLIC_REPO_URL}/docs/enhanced_benchmark_comparison_20261225.md",
    },
]


def _build_workbook() -> openpyxl.Workbook:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Tiến độ Tuần 13-14"

    title_font = Font(name="Calibri", size=14, bold=True, color="000000")
    subtitle_font = Font(name="Calibri", size=11, bold=False, italic=True, color="000000")
    label_font = Font(name="Calibri", size=10, bold=True, color="000000")
    value_font = Font(name="Calibri", size=10, bold=False, color="000000")

    ws["A1"] = "BÁO CÁO TIẾN ĐỘ THỰC HIỆN ĐỀ TÀI KHÓA LUẬN TỐT NGHIỆP"
    ws["A1"].font = title_font

    ws["A2"] = "Giai đoạn: Tuần 13 – Tuần 14 (05/12/2026 – 25/12/2026) — Bulk PR Review, AI Guardrails, UI & Stabilization"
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

    ws.column_dimensions["A"].width = 8.0
    ws.column_dimensions["B"].width = 48.0
    ws.column_dimensions["C"].width = 22.0
    ws.column_dimensions["D"].width = 46.0
    ws.column_dimensions["E"].width = 38.0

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
    for col_idx, header_text in enumerate(headers, 1):
        cell = ws.cell(row=9, column=col_idx, value=header_text)
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = header_align
        cell.border = thin_border
    ws.row_dimensions[9].height = 25.0

    body_font = Font(name="Calibri", size=10, bold=False, color="000000")
    stt_font = Font(name="Calibri", size=10, bold=True, color="000000")
    link_font = Font(name="Calibri", size=10, bold=False, color="000563C1", underline="single")

    for idx, task in enumerate(TASKS):
        row = 10 + idx

        c1 = ws.cell(row=row, column=1, value=task["stt"])
        c1.font = stt_font
        c1.alignment = Alignment(horizontal="center", vertical="top")
        c1.border = thin_border

        c2 = ws.cell(row=row, column=2, value=task["content"])
        c2.font = body_font
        c2.alignment = Alignment(horizontal="left", vertical="top", wrap_text=True)
        c2.border = thin_border

        c3 = ws.cell(row=row, column=3, value=task["status"])
        c3.font = Font(name="Calibri", size=10, bold=True, color="00375623")
        c3.alignment = Alignment(horizontal="center", vertical="top", wrap_text=True)
        c3.border = thin_border

        c4 = ws.cell(row=row, column=4, value=task["eval"])
        c4.font = body_font
        c4.alignment = Alignment(horizontal="left", vertical="top", wrap_text=True)
        c4.border = thin_border

        c5 = ws.cell(row=row, column=5, value=task["evidence"])
        c5.font = link_font
        c5.alignment = Alignment(horizontal="left", vertical="top", wrap_text=True)
        c5.border = thin_border
        if task.get("link_target"):
            c5.hyperlink = task["link_target"]

    # Summary note row
    note_row = 10 + len(TASKS) + 1
    ws.merge_cells(start_row=note_row, start_column=1, end_row=note_row, end_column=5)
    note_cell = ws.cell(
        row=note_row,
        column=1,
        value=(
            "Ghi chú học thuật: Đã hoàn tất chạy lại đối chứng 100 ca (eval-run-e49ed31f, 25/12/2026) trên phiên bản "
            "Enhanced Implementation ở thư mục cô lập, giữ nguyên toàn bộ kết quả Experimental Baseline cũ. "
            "Config A và prompt token đầu vào trùng khớp tuyệt đối; biến thiên ở B/C/D đến từ độ dài sinh của mô hình "
            "cx/gpt-6-luna (+95% completion token). Không có bình luận GitHub thật nào được đăng trong giai đoạn này."
        ),
    )
    note_cell.font = Font(name="Calibri", size=9.5, italic=True, color="00555555")
    note_cell.alignment = Alignment(horizontal="left", vertical="top", wrap_text=True)
    ws.row_dimensions[note_row].height = 38.0

    return wb


def create_workbook() -> None:
    wb = _build_workbook()
    for output_path in OUTPUT_PATHS:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        wb.save(output_path)
        print(f"Created {output_path} with {len(TASKS)} tasks.")


if __name__ == "__main__":
    create_workbook()

"""Generate standalone Week 11-12 progress report workbook.

Creates 'Project Documents/reports/BaoCaoTienDo_DA1_Tuan11-12.xlsx' and
'reports/BaoCaoTienDo_DA1_Tuan11-12.xlsx' matching the visual style and
metadata layout of BaoCaoTienDo_DA1_Tuan7-8_OG_TRUE.xlsx.
"""

from __future__ import annotations

from pathlib import Path

import openpyxl
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side

REPO_ROOT = Path(__file__).resolve().parent.parent
OUTPUT_PATHS = [
    REPO_ROOT / "Project Documents" / "reports" / "BaoCaoTienDo_DA1_Tuan11-12.xlsx",
    REPO_ROOT / "reports" / "BaoCaoTienDo_DA1_Tuan11-12.xlsx",
]
PUBLIC_REPO_URL = "https://github.com/Zikenic/AI_Code_Auditor/blob/main"

TASKS = [
    {
        "stt": 1,
        "content": (
            "Mở rộng CSDL & bộ REST API MVP, Commit Caching và PR Superseding\n"
            "- Bổ sung migration 2b3c4d5e6f7a thêm các trường cấu hình repository, commit_sha và trạng thái superseding.\n"
            "- Xây dựng các router REST API MVP: repositories, audits, findings và cơ chế xác thực X-API-Key.\n"
            "- Hiện thực hóa cache kết quả kiểm toán theo commit SHA và tự động supersede các tác vụ PR cũ hơn."
        ),
        "status": "Hoàn thành",
        "eval": (
            "Đáp ứng đầy đủ luồng quản trị kho mã nguồn qua API; loại bỏ suy luận trùng lặp cho cùng commit SHA "
            "và ngăn bình luận lỗi thời ghi đè khi lập trình viên đẩy commit mới."
        ),
        "evidence": (
            "src/auditor/api/repositories.py\n"
            "src/auditor/api/audits.py\n"
            "src/auditor/api/findings.py\n"
            "src/auditor/db/migrations/versions/2b3c4d5e6f7a_add_week10_mvp_fields.py"
        ),
        "link_target": f"{PUBLIC_REPO_URL}/src/auditor/api/repositories.py",
    },
    {
        "stt": 2,
        "content": (
            "Xây dựng Giao diện Web Reviewer Dashboard bằng React 18 + TypeScript + Vite\n"
            "- Thiết kế SPA Reviewer Dashboard hiển thị hàng đợi tác vụ kiểm toán, chi tiết findings và lịch sử chạy.\n"
            "- Xây dựng biểu mẫu cấu hình repository (chọn Config A/B/C/D, minimum_severity, max_api_cost, include/exclude globs).\n"
            "- Bổ sung thông báo toast xanh 'Config saved' trong 1 giây khi người dùng lưu cấu hình."
        ),
        "status": "Hoàn thành",
        "eval": (
            "Giao diện trực quan, phản hồi nhanh, hỗ trợ lọc phát hiện và tùy chỉnh trực tiếp cấu hình kiểm toán "
            "cho từng repository mà không cần can thiệp vào CSDL."
        ),
        "evidence": (
            "frontend/src/App.tsx\n"
            "frontend/src/api.ts\n"
            "frontend/src/styles.css\n"
            "frontend/package.json"
        ),
        "link_target": f"{PUBLIC_REPO_URL}/frontend/src/App.tsx",
    },
    {
        "stt": 3,
        "content": (
            "Bảo mật Nginx API Key Proxy & Đóng gói Docker Compose cục bộ\n"
            "- Thiết lập frontend/nginx.conf.template tiêm header X-API-Key phía server cho mọi đường dẫn /api/, không lộ secret ra trình duyệt.\n"
            "- Viết Dockerfile (backend), frontend/Dockerfile (multi-stage build), .dockerignore và docker-compose.yml.\n"
            "- Cấu hình extra_hosts host.docker.internal và đóng gói thư mục Project Documents/prompts/ vào Docker image."
        ),
        "status": "Hoàn thành",
        "eval": (
            "Triển khai toàn bộ stack (backend + worker + frontend proxy) chỉ bằng một lệnh docker compose up --build; "
            "loại bỏ rủi ro lộ API token trên client bundle."
        ),
        "evidence": (
            "docker-compose.yml\n"
            "Dockerfile\n"
            "frontend/nginx.conf.template\n"
            ".dockerignore"
        ),
        "link_target": f"{PUBLIC_REPO_URL}/docker-compose.yml",
    },
    {
        "stt": 4,
        "content": (
            "Tích hợp GitHub Actions CI và Bộ chạy kiểm toán Config D CI\n"
            "- Xây dựng tools/run_ci_audit.py thực thi rà soát tự động Pull Request diff bằng Cấu hình D trong quy trình CI.\n"
            "- Thiết lập workflow .github/workflows/ai-code-auditor.yml hỗ trợ cổng kiểm soát chất lượng bảo mật tự động trên GitHub PR."
        ),
        "status": "Hoàn thành",
        "eval": (
            "Cho phép tích hợp AI Code Auditor như một bước kiểm tra bắt buộc (CI check) song song với mô hình "
            "Webhook + Durable Worker độc lập."
        ),
        "evidence": (
            "tools/run_ci_audit.py\n"
            ".github/workflows/ai-code-auditor.yml"
        ),
        "link_target": f"{PUBLIC_REPO_URL}/tools/run_ci_audit.py",
    },
    {
        "stt": 5,
        "content": (
            "Đấu nối động cơ sản xuất đa cấu hình (A/B/C/D) & Truy xuất ngữ cảnh AST\n"
            "- Hiện thực hóa build_production_dispatcher và _collect_workspace_diff_and_files trong src/auditor/api/processor.py.\n"
            "- Triển khai AstWorkspaceContextRetriever trong src/auditor/llm/adapter.py phục vụ truy xuất ngữ cảnh cho Cấu hình D.\n"
            "- Bổ sung cơ chế fallback biến môi trường trong credentials.py cho môi trường Docker không gắn tệp .env."
        ),
        "status": "Hoàn thành",
        "eval": (
            "Hoàn thiện thực thi sản xuất cho cả 4 cấu hình A, B, C, D trong worker Docker; "
            "giải quyết triệt để lỗi tìm nạp prompt và cấu hình LLM endpoint qua host.docker.internal."
        ),
        "evidence": (
            "src/auditor/api/processor.py\n"
            "src/auditor/llm/adapter.py\n"
            "src/auditor/llm/credentials.py"
        ),
        "link_target": f"{PUBLIC_REPO_URL}/src/auditor/api/processor.py",
    },
    {
        "stt": 6,
        "content": (
            "Chuẩn hóa tọa độ dòng mã Unified Diff cho Cấu hình B, C, D\n"
            "- Xây dựng resolve_diff_line_bounds và annotate_unified_diff_with_line_numbers trong src/auditor/llm/adapter.py.\n"
            "- Cập nhật chunker.py, engine.py, parser.py, prompt_builder.py và dispatcher.py hỗ trợ tham số add_line_numbers, file_line_bounds và total_file_lines_override.\n"
            "- Giữ nguyên hành vi đường ống benchmark (evaluate_configs.py / runner.py) không bị ảnh hưởng."
        ),
        "status": "Hoàn thành",
        "eval": (
            "Khắc phục triệt để lỗi LLM trả về số dòng tương đối của diff hunk bị parser từ chối do vượt quá "
            "số dòng đoạn diff (ví dụ dòng 432 > 12); bảo toàn ánh xạ chính xác lên dòng tệp gốc."
        ),
        "evidence": (
            "src/auditor/llm/adapter.py\n"
            "src/auditor/llm/chunker.py\n"
            "src/auditor/llm/parser.py\n"
            "src/auditor/orchestration/dispatcher.py"
        ),
        "link_target": f"{PUBLIC_REPO_URL}/src/auditor/llm/adapter.py",
    },
    {
        "stt": 7,
        "content": (
            "Kiểm chứng trực tiếp End-to-End trên nhiều Pull Request thực tế (Zikenic/bidaflow-review-cases)\n"
            "- Thực nghiệm đa PR qua webhook tunnel trên kho kiểm thử độc lập với nhiều cấu hình A, B, C, D.\n"
            "- Ghi nhận phát hiện đúng vị trí: PR #31 (CWE-89 tại dòng 432), PR #9 (CWE-862 tại dòng 514), PR #12 (CWE-330), PR #10 (CWE-918 tại dòng 57–63).\n"
            "- Kiểm chứng nhóm đối chứng sạch PR #28 đạt 0 cảnh báo giả (0 FP)."
        ),
        "status": "Hoàn thành",
        "eval": (
            "Xác nhận pipeline sản xuất (GitHub Webhook -> Ngrok -> FastAPI -> Durable Worker -> LLM -> PR Comment) "
            "hoạt động ổn định và định vị chính xác lỗ hổng trên PR thực tế."
        ),
        "evidence": (
            "src/auditor/api/webhooks.py\n"
            "src/auditor/feedback/reporter.py\n"
            "tests/test_processor_production_wiring.py"
        ),
        "link_target": f"{PUBLIC_REPO_URL}/src/auditor/api/webhooks.py",
    },
    {
        "stt": 8,
        "content": (
            "Thực thi đợt đánh giá lặp lại 100 ca trên cổng cục bộ (eval-run-7601cbae)\n"
            "- Chạy lại toàn bộ 100 ca benchmark (400 lượt đánh giá) với model cx/gpt-6-luna qua gateway cục bộ ngày 02/12/2026.\n"
            "- Ghi nhận 313 HTTP 200 (/v1/messages), 995,810 tổng tokens (931,509 input / 64,301 output), 0 lỗi và 0 cắt cụt.\n"
            "- Cấu hình D đạt Naive F1 58.62%, Precision 55.74%, Recall 61.82%, 27 FP (giảm 4 FP so với đợt chính thức)."
        ),
        "status": "Hoàn thành",
        "eval": (
            "Khẳng định khả năng tái lập thực nghiệm trên cổng cục bộ; không xảy ra rơi rụng hay cắt cụt phản hồi "
            "trên toàn bộ 313 yêu cầu suy luận."
        ),
        "evidence": (
            "data/results/full_benchmark_100_live_luna_20261201_193102/evaluation_summary.json\n"
            "data/results/full_benchmark_100_live_luna_20261201_193102/cost_summary.json\n"
            "data/results/full_benchmark_100_live_luna_20261201_193102/run_metadata.json"
        ),
        "link_target": f"{PUBLIC_REPO_URL}/data/results/full_benchmark_100_live_luna_20261201_193102/evaluation_summary.json",
    },
    {
        "stt": 9,
        "content": (
            "Phân tích thống kê mở rộng (Wilson 95% CI, Real vs Synthetic, 30/70 & Độ đồng thuận)\n"
            "- Xây dựng tools/generate_week11_12_metrics.py tính khoảng tin cậy 95% Wilson Score cho mọi chỉ số.\n"
            "- Phân tách Real Upstream (36 ca) vs Synthetic Fixtures (64 ca), phân tầng hậu kiểm 30/70 và đối chiếu độ đồng thuận từng ca giữa 2 đợt chạy.\n"
            "- Xuất bản báo cáo extended_metrics_report.md và extended_metrics.json (không phát sinh chi phí API)."
        ),
        "status": "Hoàn thành",
        "eval": (
            "Cung cấp bằng chứng thống kê trung thực về phương sai giữa hai đợt chạy (72–80/100 ca giữ nguyên tập phát hiện) "
            "và ranh giới tổng quát hóa giữa mã nguồn thật và mẫu tổng hợp."
        ),
        "evidence": (
            "tools/generate_week11_12_metrics.py\n"
            "data/results/full_benchmark_100_live_official_20261114_1420/extended_metrics_report.md"
        ),
        "link_target": f"{PUBLIC_REPO_URL}/tools/generate_week11_12_metrics.py",
    },
    {
        "stt": 10,
        "content": (
            "Tăng cường bảo vệ ngân sách và mở rộng bộ kiểm thử tự động lên 395/395 tests passed\n"
            "- Bổ sung tests/conftest.py, tests/test_spend_safety.py, tests/test_week10_mvp_features.py và tests/test_processor_production_wiring.py.\n"
            "- Bảo đảm mọi kiểm thử mặc định chạy cô lập, không bao giờ gửi yêu cầu LLM tốn phí thật.\n"
            "- Toàn bộ 395/395 bài kiểm thử pytest đạt 100% và ruff check đạt 0 lỗi."
        ),
        "status": "Hoàn thành",
        "eval": (
            "Bảo vệ tuyệt đối trước nguy cơ hồi quy trên cả lớp API MVP, hàng đợi bền vững, đấu nối Cấu hình A–D "
            "và cơ chế kiểm soát ngân sách."
        ),
        "evidence": (
            "tests/test_processor_production_wiring.py\n"
            "tests/test_week10_mvp_features.py\n"
            "tests/test_spend_safety.py\n"
            "tests/conftest.py"
        ),
        "link_target": f"{PUBLIC_REPO_URL}/tests/test_processor_production_wiring.py",
    },
    {
        "stt": 11,
        "content": (
            "Bổ sung tuân thủ bản quyền mã nguồn mở (Third-Party License Notices)\n"
            "- Biên soạn THIRD_PARTY_NOTICES.md ghi nhận đầy đủ nguồn gốc và giấy phép các kho mã nguồn tham chiếu.\n"
            "- Lưu trữ đồng bộ các tệp LICENSE / COPYING trong data/fixtures/upstream_snapshots/CAND-*/."
        ),
        "status": "Hoàn thành",
        "eval": (
            "Đảm bảo tuân thủ bản quyền học thuật và pháp lý mã nguồn mở đối với toàn bộ 18 kho nguồn thực tế "
            "trong bộ dữ liệu benchmark."
        ),
        "evidence": (
            "THIRD_PARTY_NOTICES.md\n"
            "data/fixtures/upstream_snapshots/"
        ),
        "link_target": f"{PUBLIC_REPO_URL}/THIRD_PARTY_NOTICES.md",
    },
    {
        "stt": 12,
        "content": (
            "Cập nhật Báo cáo Đồ án 1 toàn văn theo cấu trúc chuẩn và hiện trạng mã nguồn\n"
            "- Cập nhật in-place tệp BaoCao_DoAn1_Bui_Van_Khai_Fixed.docx giữ nguyên bố cục A4 và sơ đồ landscape.\n"
            "- Bổ sung kiến trúc Web UI (React + TypeScript + Nginx proxy), Docker Compose, GitHub Actions CI, số liệu lặp lại eval-run-7601cbae và Wilson 95% CI.\n"
            "- Chuẩn hóa đường dẫn mô đun (src/auditor/*), mã ca đối chứng (CTRL-0001..0050) và kết quả 395/395 tests."
        ),
        "status": "Hoàn thành",
        "eval": (
            "Báo cáo toàn văn phản ánh chính xác 100% kiến trúc và hiện trạng thực tế của sản phẩm phần mềm, "
            "đáp ứng chuẩn cấu trúc tham khảo DA1_EXAMPLE."
        ),
        "evidence": "Project Documents/DA1_Final_Report/BaoCao_DoAn1_Bui_Van_Khai_Fixed.docx",
        "link_target": f"{PUBLIC_REPO_URL}/Project%20Documents/DA1_Final_Report/BaoCao_DoAn1_Bui_Van_Khai_Fixed.docx",
    },
]


def _build_workbook() -> openpyxl.Workbook:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Tiến độ Tuần 11-12"

    title_font = Font(name="Calibri", size=14, bold=True, color="000000")
    subtitle_font = Font(name="Calibri", size=11, bold=False, italic=True, color="000000")
    label_font = Font(name="Calibri", size=10, bold=True, color="000000")
    value_font = Font(name="Calibri", size=10, bold=False, color="000000")

    ws["A1"] = "BÁO CÁO TIẾN ĐỘ THỰC HIỆN ĐỀ TÀI KHÓA LUẬN TỐT NGHIỆP"
    ws["A1"].font = title_font

    ws["A2"] = "Giai đoạn: Tuần 11 – Tuần 12 (16/11/2026 – 04/12/2026)"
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
    ws.column_dimensions["B"].width = 38.0
    ws.column_dimensions["C"].width = 24.0
    ws.column_dimensions["D"].width = 54.0
    ws.column_dimensions["E"].width = 34.0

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

    status_colors = {
        "Hoàn thành": "00375623",
        "Hoàn thành có điều kiện": "007F6000",
        "Hoàn thành xuất sắc": "002060",
    }

    start_row = 10
    for idx, task in enumerate(TASKS):
        row = start_row + idx

        c1 = ws.cell(row=row, column=1, value=task["stt"])
        c1.font = stt_font
        c1.alignment = Alignment(horizontal="center", vertical="top")
        c1.border = thin_border

        c2 = ws.cell(row=row, column=2, value=task["content"])
        c2.font = body_font
        c2.alignment = Alignment(horizontal="left", vertical="top", wrap_text=True)
        c2.border = thin_border

        status_color = status_colors.get(task["status"], "000000")
        status_font = Font(name="Calibri", size=10, bold=True, color=status_color)
        c3 = ws.cell(row=row, column=3, value=task["status"])
        c3.font = status_font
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

    return wb


def create_workbook() -> None:
    wb = _build_workbook()
    for output_path in OUTPUT_PATHS:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        wb.save(output_path)
        print(f"Created {output_path} with {len(TASKS)} tasks successfully.")


if __name__ == "__main__":
    create_workbook()

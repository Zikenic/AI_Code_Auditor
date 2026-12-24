"""Create a new versioned copy of the DA1 final report DOCX with Week 13-14 updates.

Leaves BaoCao_DoAn1_Bui_Van_Khai_Fixed.docx untouched and writes:
  Project Documents/DA1_Final_Report/BaoCao_DoAn1_Bui_Van_Khai_Fixed_v2_Tuan13-14.docx
"""

from __future__ import annotations

import shutil
from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import parse_xml
from docx.oxml.ns import nsdecls
from docx.shared import Pt, RGBColor

REPO_ROOT = Path(__file__).resolve().parent.parent
SRC_DOCX = REPO_ROOT / "Project Documents" / "DA1_Final_Report" / "BaoCao_DoAn1_Bui_Van_Khai_Fixed.docx"
DST_DOCX = REPO_ROOT / "Project Documents" / "DA1_Final_Report" / "BaoCao_DoAn1_Bui_Van_Khai_Fixed_v2_Tuan13-14.docx"


def _add_heading(doc: Document, text: str, level: int = 2, page_break: bool = False):
    p = doc.add_paragraph()
    if page_break:
        p.paragraph_format.page_break_before = True
    p.paragraph_format.keep_with_next = True
    p.paragraph_format.space_before = Pt(14 if level == 1 else 10)
    p.paragraph_format.space_after = Pt(6 if level == 1 else 4)
    r = p.add_run(text)
    r.font.name = "Times New Roman"
    r.font.size = Pt(15 if level == 1 else 13)
    r.font.bold = True
    r.font.color.rgb = RGBColor(0x0F, 0x17, 0x2A) if level == 1 else RGBColor(0x1E, 0x29, 0x3B)
    return p


def _add_para(doc: Document, text: str, *, bold_prefix: str | None = None, italic: bool = False):
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(5)
    p.paragraph_format.line_spacing = 1.25
    p.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    if bold_prefix:
        r0 = p.add_run(bold_prefix)
        r0.font.name = "Times New Roman"
        r0.font.size = Pt(12.5)
        r0.font.bold = True
    r = p.add_run(text)
    r.font.name = "Times New Roman"
    r.font.size = Pt(12.5)
    r.font.italic = italic
    return p


def _add_bullet(doc: Document, bold_prefix: str, text: str):
    p = doc.add_paragraph(style="List Bullet")
    p.paragraph_format.space_after = Pt(3)
    p.paragraph_format.line_spacing = 1.2
    p.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    if bold_prefix:
        r0 = p.add_run(bold_prefix)
        r0.font.name = "Times New Roman"
        r0.font.size = Pt(12)
        r0.font.bold = True
    r = p.add_run(text)
    r.font.name = "Times New Roman"
    r.font.size = Pt(12)
    return p


def _add_table(doc: Document, headers: list[str], rows: list[list[str]]):
    table = doc.add_table(rows=1 + len(rows), cols=len(headers))
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.style = "Table Grid"
    for j, h in enumerate(headers):
        cell = table.rows[0].cells[j]
        cell.text = ""
        shading = parse_xml(f'<w:shd {nsdecls("w")} w:fill="1F497D"/>')
        cell._tc.get_or_add_tcPr().append(shading)
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = p.add_run(h)
        r.font.name = "Times New Roman"
        r.font.size = Pt(10.5)
        r.font.bold = True
        r.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
    for i, row_vals in enumerate(rows, start=1):
        for j, val in enumerate(row_vals):
            cell = table.rows[i].cells[j]
            cell.text = ""
            p = cell.paragraphs[0]
            r = p.add_run(val)
            r.font.name = "Times New Roman"
            r.font.size = Pt(10)
    return table


def build_v2_docx() -> None:
    if not SRC_DOCX.exists():
        raise FileNotFoundError(f"Source DOCX not found: {SRC_DOCX}")
    shutil.copy2(SRC_DOCX, DST_DOCX)
    doc = Document(str(DST_DOCX))

    _add_heading(
        doc,
        "PHỤ LỤC CẬP NHẬT TUẦN 13-14 — REVIEW HÀNG LOẠT PR, AI GUARDRAILS & ỔN ĐỊNH HÓA HỆ THỐNG",
        level=1,
        page_break=True,
    )
    _add_para(
        doc,
        "Phụ lục này tổng hợp các cải tiến kỹ thuật và kết quả xác minh bổ sung trong giai đoạn Tuần 13 – Tuần 14 "
        "(05/12/2026 – 25/12/2026), phát triển trên nền tảng kiến trúc sẵn có mà không làm thay đổi dữ liệu "
        "benchmark 100 ca, nhãn chuẩn (ground truth) hoặc kết quả đánh giá lịch sử.",
    )
    _add_para(
        doc,
        "Kết quả benchmark 100 ca trước đây thuộc phiên bản Experimental Baseline. Phiên bản trong phụ lục này "
        "được gắn nhãn Enhanced Implementation do bổ sung cơ chế từ chối đường dẫn ảo, lọc file loại trừ và phân tách "
        "lỗi công cụ phân tích tĩnh. Không khẳng định tương đương trực tiếp các chỉ số Precision, Recall, F1 khi chưa "
        "thực hiện đợt đánh giá đối chứng có kiểm soát mới.",
        bold_prefix="Lưu ý tái lập thực nghiệm: ",
        italic=True,
    )

    _add_heading(doc, "1. Đánh giá hàng loạt Pull Request không phụ thuộc Webhook", level=2)
    _add_bullet(
        doc,
        "Khám phá PR thủ công (GitHub REST API): ",
        "Tích hợp GitHubPullRequestClient (httpx) trong src/auditor/orchestration/github_client.py, hỗ trợ phân trang "
        "và xử lý lỗi 401/403/404/429/timeout với cơ chế che giấu token.",
    )
    _add_bullet(
        doc,
        "Lưu trữ & quản lý batch: ",
        "Bổ sung bảng audit_batches và cột audits.batch_id (migration Alembic 3c4d5e6f7a8b), giữ tương thích ngược "
        "hoàn toàn với các audit webhook và direct API hiện có.",
    )
    _add_bullet(
        doc,
        "Thực thi an toàn & kiểm soát con người: ",
        "Hàng đợi batch dùng ThreadPoolExecutor có giới hạn (mặc định tối đa 10 PR/batch, concurrency 1–5), "
        "chống gửi trùng (hỗ trợ force_rescan), cô lập lỗi từng PR, thử lại toàn bộ hoặc từng PR lỗi riêng lẻ, "
        "và tắt mặc định việc tự động đăng bình luận GitHub (yêu cầu phê duyệt thủ công qua POST /api/v1/audits/{id}/publish-feedback).",
    )
    _add_bullet(
        doc,
        "Độ chính xác diff PR: ",
        "Chuyển tính toán diff sang three-dot merge-base (base...head) và bật -c core.quotepath=false khi truy vấn "
        "danh sách file nhằm tránh lẫn commit mới trên nhánh nền và lỗi trích dẫn đường dẫn tiếng Việt/Unicode.",
    )

    _add_heading(doc, "2. Tăng cường AI Guardrails và quản trị chi phí", level=2)
    _add_bullet(
        doc,
        "Input Guardrails: ",
        "Lọc bỏ file nhị phân, lockfile và file quá lớn kèm xóa hẳn nội dung section tương ứng trong unified diff "
        "(hỗ trợ đường dẫn C-quoted UTF-8, tiếng Việt có dấu, dấu cách, rename/delete); che giấu secret/token "
        "trước khi gửi LLM; phát hiện dấu hiệu prompt-injection (cảnh báo) và giới hạn token/dung lượng đầu vào.",
    )
    _add_bullet(
        doc,
        "Output Guardrails: ",
        "Loại bỏ hoàn toàn hành vi tự động gán đường dẫn không hợp lệ về file mặc định trong parser.py và hybrid_engine.py; "
        "kiểm tra taxonomy, severity và line bounds; gộp trùng lặp; phân biệt rõ valid_empty với malformed_json/invalid_schema "
        "và công bố lý do từ chối từng finding trên giao diện.",
    )
    _add_bullet(
        doc,
        "Kế toán ngân sách bền vững (Durable Accounting): ",
        "SharedBudgetTracker đặt cọc bảo thủ theo max_completion_tokens thực tế cho cả Cấu hình B, C và D. "
        "Các callback on_reserve, on_reconcile và on_unknown ghi bền vững xuống SQLite ngay trước và sau mỗi chunk "
        "(chống mất chi phí chunk đã xong hoặc đặt cọc treo khi gián đoạn). Khôi phục ngân sách theo hướng fail-closed "
        "(BudgetRestorationError trả HTTP 409/503, không gửi yêu cầu LLM mới nếu metadata chi phí lỗi).",
    )
    _add_bullet(
        doc,
        "Phân tách lỗi công cụ phân tích tĩnh: ",
        "StaticAnalysisEngine xuất last_run_report (ok, skipped, unavailable, timeout, invalid_output, failed) "
        "giúp ConfigurationDispatcher trả về PARTIAL/FAILED thay vì âm thầm báo 0 finding khi công cụ SAST gặp sự cố.",
    )

    _add_heading(doc, "3. Ổn định hóa vòng đời thực thi và khôi phục sau gián đoạn", level=2)
    _add_bullet(
        doc,
        "Heartbeat & an toàn chỉ đọc: ",
        "Các luồng worker batch tự gia hạn heartbeat bằng DB session riêng và dừng an toàn trong finally. "
        "GET /api/v1/batches/{id} là thuần chỉ đọc (không làm fail nhầm job đang chạy). "
        "Loại bỏ hoàn toàn các khối except TypeError gây rủi ro chạy lặp bằng kiểm tra chữ ký inspect.signature.",
    )
    _add_bullet(
        doc,
        "Đối soát khi khởi động (Startup Reconciliation): ",
        "reconcile_unfinished_batches() xử lý các batch pending/running/paused mà không tự động gọi lại LLM trả phí: "
        "bảo toàn job đã hoàn thành và job có lease còn hiệu lực, chuyển job hết hạn (kể cả trong batch đã paused) sang failed "
        "và chuyển đổi đặt cọc treo thành unknown_cost_usd đúng một lần.",
    )

    _add_heading(doc, "4. Nâng cấp giao diện Web Reviewer Dashboard (6 màn hình)", level=2)
    _add_para(
        doc,
        "Giao diện React + TypeScript được tách thành 6 màn hình chuyên biệt lấy 100% dữ liệu thực từ API: "
        "Overview (KPI, phân bố mức độ nghiêm trọng, thống kê phản hồi con người, chi phí LLM), "
        "Pull Requests (lấy PR thủ công, tìm kiếm, chọn nhiều, xem trước ước lượng), "
        "Batch Reviews (tiến trình, tách bạch Estimated/Reserved/Actual/Unknown/Remaining, Retry từng PR, Resume Pending), "
        "Audit History (phân trang, lọc repo/config/status, sắp xếp, auto-refresh 3s), "
        "Audit Details (chi tiết finding, guardrails, phản hồi kiểm duyệt, duyệt đăng bình luận GitHub) và Settings.",
    )

    _add_heading(doc, "5. Tổng hợp kết quả xác minh Tuần 13-14", level=2)
    _add_table(
        doc,
        ["Hạng mục kiểm thử", "Kết quả", "Ghi chú"],
        [
            ["Full backend pytest (mốc stabilization)", "414 passed, 0 failed", "10 cảnh báo deprecation cũ của Starlette/FastAPI"],
            ["Targeted recovery & bulk PR tests (sau sửa multi-chunk)", "22 passed, 0 failed", "Bao gồm P0-01/02, P1-01/02/03, Finding 01/02 & multi-chunk crash"],
            ["Ruff lint (src, tests)", "All checks passed", "0 lỗi định dạng/lint"],
            ["Frontend TypeScript & Vite build", "Passed", "tsc && vite build sạch (~382ms)"],
            ["Alembic migration (SQLite cô lập)", "Passed", "upgrade head -> downgrade -1 -> upgrade head"],
            ["Docker Compose config validation", "Passed", "docker compose config --quiet (exit 0)"],
            ["Browser QA (1366x768, 1920x1080, 390x844)", "0 console errors", "Kiểm tra đủ 6 màn hình với dữ liệu giả lập cô lập"],
        ],
    )

    _add_heading(doc, "6. Kết quả chạy lại đối chứng benchmark 100 ca (eval-run-e49ed31f)", level=2)
    _add_para(
        doc,
        "Ngày 25/12/2026, hệ thống đã được chạy lại đầy đủ 100 ca (50 ca lỗi + 50 clean control) trên cả 4 cấu hình "
        "A/B/C/D bằng mô hình cx/gpt-6-luna qua gateway cục bộ http://localhost:20128/v1 và lưu cô lập tại "
        "data/results/full_benchmark_100_live_enhanced_20261225/ (không ghi đè bất kỳ kết quả hay sổ chi phí lịch sử nào). "
        "Đợt chạy hoàn tất 100/100 ca với 0 lỗi HTTP, 0 truncation trên tổng cộng 312 request (929.997 prompt token + "
        "124.941 completion token = 1.054.938 token; pricing: unknown/unpriced).",
    )
    _add_table(
        doc,
        ["Cấu hình", "Lần chạy", "TP", "FN", "Clean Flagged", "Recall", "Naive F1*", "Prompt tok", "Completion tok"],
        [
            ["Config A", "Baseline 01/12", "14", "41", "5/50 (10.00%)", "25.45%", "13.59%", "0", "0"],
            ["Config A", "Enhanced 25/12", "14", "41", "5/50 (10.00%)", "25.45%", "13.59%", "0", "0"],
            ["Config B", "Baseline 01/12", "31", "24", "9/50 (18.00%)", "56.36%", "50.00%", "277,689", "18,776"],
            ["Config B", "Enhanced 25/12", "36", "19", "19/50 (38.00%)", "65.45%", "48.00%", "277,689", "42,118"],
            ["Config C", "Baseline 01/12", "35", "20", "10/50 (20.00%)", "63.64%", "29.17%", "301,689", "28,625"],
            ["Config C", "Enhanced 25/12", "34", "21", "19/50 (38.00%)", "61.82%", "26.25%", "301,714", "47,047"],
            ["Config D", "Baseline 01/12", "34", "21", "10/50 (20.00%)", "61.82%", "58.62%", "350,594", "16,684"],
            ["Config D", "Enhanced 25/12", "33", "22", "15/50 (30.00%)", "60.00%", "47.14%", "350,594", "35,776"],
        ],
    )
    _add_para(
        doc,
        "Config A và prompt token đầu vào trùng khớp tuyệt đối với baseline (B=277.689, D=350.594, C=+25 token); "
        "tỷ lệ bác bỏ FP tĩnh ở Config C giữ nguyên 127/131. Tuy nhiên, completion token tăng gần gấp đôi (+95%: "
        "64.085 → 124.941), kéo theo Recall Config B tăng (+5 TP, 0 mất) nhưng tỷ lệ cảnh báo trên clean control tăng ở cả B/C/D. "
        "Điều này khẳng định các chỉ số lịch sử không thể mặc định xem là tương đương khi mô hình nền có thể thay đổi độ dài/ngưỡng phát hiện theo thời gian. "
        "Ngoài ra, EvaluationRunner gọi trực tiếp engine benchmark (không đi qua wrapper lọc diff/redaction của DispatcherAuditProcessor); "
        "lớp guardrail sản xuất được xác minh riêng qua bộ 22 test hồi quy và tích hợp.",
        bold_prefix="Nhận xét khoa học (*Naive F1 là chỉ số proxy do ground truth pilot chỉ gắn nhãn cục bộ): ",
        italic=True,
    )

    doc.add_paragraph()
    _add_para(
        doc,
        "Khóa đồng bộ batch (_batch_locks) và trạng thái _active_batch_ids mang phạm vi cục bộ trong một tiến trình "
        "(phù hợp triển khai đồ án đơn tiến trình); đối soát tự động khi khởi động chạy khi AUDITOR_DISABLE_WORKER không bật "
        "(nếu tắt worker thì gọi POST /api/v1/batches/reconcile thủ công). Đợt kiểm thử tự động API/batch dùng mock; đợt chạy lại "
        "benchmark 100 ca (eval-run-e49ed31f) gọi gateway cục bộ http://localhost:20128/v1 và không đăng bất kỳ bình luận GitHub thật nào.",
        bold_prefix="Giới hạn vận hành: ",
    )

    doc.save(str(DST_DOCX))
    print(f"Created {DST_DOCX}")


if __name__ == "__main__":
    build_v2_docx()

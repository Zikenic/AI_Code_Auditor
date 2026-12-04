"""Update BaoCao_DoAn1_Bui_Van_Khai_Fixed.docx in-place with current architecture, features, and metrics.

Preserves all 9 portrait/landscape sections, embedded figures, headers, footers,
margins, and academic formatting while aligning structure with DA1_EXAMPLE.env.pdf
and syncing codebase paths, UI/Docker/CI additions, multi-PR verification, test
counts (395/395), Wilson 95% CIs, and repeat benchmark eval-run-7601cbae.
"""

from __future__ import annotations

from copy import deepcopy
from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Cm, Pt, RGBColor

REPO_ROOT = Path(__file__).resolve().parent.parent
DOCX_PATH = REPO_ROOT / "Project Documents" / "DA1_Final_Report" / "BaoCao_DoAn1_Bui_Van_Khai_Fixed.docx"


def _find_paragraph(doc: Document, needle: str):
    """Find first paragraph containing `needle`."""
    for p in doc.paragraphs:
        if needle in p.text:
            return p
    raise RuntimeError(f"Could not find anchor paragraph containing: {needle!r}")


def _find_table(doc: Document, header_needle: str):
    """Find first table whose first row contains `header_needle`."""
    for t in doc.tables:
        if t.rows and any(header_needle in c.text for c in t.rows[0].cells):
            return t
    raise RuntimeError(f"Could not find table with header containing: {header_needle!r}")


def _replace_paragraph_text(p, new_text: str, *, bold_prefix: str | None = None) -> None:
    """Replace runs of a paragraph while preserving paragraph formatting and default run font."""
    sample_font = None
    for r in p.runs:
        if r.text.strip():
            sample_font = r.font
            break

    font_name = (sample_font.name if sample_font and sample_font.name else "Times New Roman")
    font_size = (sample_font.size if sample_font and sample_font.size else Pt(13))
    font_color = (
        sample_font.color.rgb
        if sample_font and sample_font.color and sample_font.color.rgb
        else None
    )

    p.clear()
    if bold_prefix:
        r_pre = p.add_run(bold_prefix)
        r_pre.font.name = font_name
        r_pre.font.size = font_size
        r_pre.font.bold = True
        if font_color:
            r_pre.font.color.rgb = font_color

    r_body = p.add_run(new_text)
    r_body.font.name = font_name
    r_body.font.size = font_size
    r_body.font.bold = False
    if font_color:
        r_body.font.color.rgb = font_color


def _replace_in_paragraph_text(p, replacements: list[tuple[str, str]]) -> bool:
    """Apply literal string replacements in a paragraph preserving bold prefix if present."""
    orig = p.text
    updated = orig
    for old, new in replacements:
        updated = updated.replace(old, new)
    if updated == orig:
        return False

    if ":" in updated and p.style.name == "List Bullet" and len(p.runs) >= 2 and p.runs[0].bold:
        idx = updated.find(":")
        prefix = updated[: idx + 1]
        rest = updated[idx + 1 :]
        _replace_paragraph_text(p, rest, bold_prefix=prefix)
    else:
        _replace_paragraph_text(p, updated)
    return True


def _insert_heading_before(anchor_p, text: str, level: int = 2, *, page_break_before: bool = False):
    """Insert a styled heading paragraph immediately before `anchor_p`."""
    p = anchor_p.insert_paragraph_before()
    if page_break_before:
        p.paragraph_format.page_break_before = True
    p.paragraph_format.keep_with_next = True
    p.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.LEFT
    if level == 1:
        p.paragraph_format.space_before = Pt(20)
        p.paragraph_format.space_after = Pt(12)
        size, color = Pt(16), RGBColor(0x0F, 0x17, 0x2A)
    elif level == 2:
        p.paragraph_format.space_before = Pt(14)
        p.paragraph_format.space_after = Pt(6)
        size, color = Pt(14), RGBColor(0x1E, 0x29, 0x3B)
    else:
        p.paragraph_format.space_before = Pt(10)
        p.paragraph_format.space_after = Pt(4)
        size, color = Pt(13), RGBColor(0x33, 0x41, 0x55)
    run = p.add_run(text)
    run.font.name = "Times New Roman"
    run.font.size = size
    run.font.bold = True
    run.font.color.rgb = color
    return p


def _insert_paragraph_before(
    anchor_p,
    text: str,
    *,
    space_after: float = 6,
    bold: bool = False,
    italic: bool = False,
    align=WD_ALIGN_PARAGRAPH.JUSTIFY,
    font_size: float = 13,
):
    """Insert a styled body paragraph immediately before `anchor_p`."""
    p = anchor_p.insert_paragraph_before()
    p.paragraph_format.space_after = Pt(space_after)
    p.paragraph_format.line_spacing = 1.3
    p.paragraph_format.alignment = align
    run = p.add_run(text)
    run.font.name = "Times New Roman"
    run.font.size = Pt(font_size)
    run.font.bold = bold
    run.font.italic = italic
    return p


def _insert_bullet_before(anchor_p, bold_prefix: str, text: str):
    """Insert a styled List Bullet paragraph immediately before `anchor_p`."""
    p = anchor_p.insert_paragraph_before(style="List Bullet")
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.line_spacing = 1.25
    p.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    if bold_prefix:
        r_pre = p.add_run(bold_prefix)
        r_pre.font.name = "Times New Roman"
        r_pre.font.size = Pt(13)
        r_pre.font.bold = True
    r_txt = p.add_run(text)
    r_txt.font.name = "Times New Roman"
    r_txt.font.size = Pt(13)
    return p


def _insert_caption_before(anchor_p, text: str):
    """Insert a centered table caption immediately before `anchor_p`."""
    p = anchor_p.insert_paragraph_before()
    p.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(8)
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.keep_with_next = True
    run = p.add_run(text)
    run.font.name = "Times New Roman"
    run.font.size = Pt(11)
    run.font.bold = True
    run.font.italic = True
    run.font.color.rgb = RGBColor(0x37, 0x41, 0x51)
    return p


def _style_table_cell(cell, text: str, *, bold: bool = False, align=WD_ALIGN_PARAGRAPH.LEFT, bg: str | None = None, font_size: float = 9.5):
    """Style a single table cell matching existing thesis tables."""
    tcPr = cell._tc.get_or_add_tcPr()
    for tag in ("w:shd", "w:tcMar", "w:vAlign"):
        for existing in tcPr.findall(qn(tag)):
            tcPr.remove(existing)
    if bg:
        tcPr.append(parse_xml(f'<w:shd {nsdecls("w")} w:val="clear" w:color="auto" w:fill="{bg}"/>'))
    tcPr.append(
        parse_xml(
            f'<w:tcMar {nsdecls("w")}><w:top w:w="55" w:type="dxa"/><w:left w:w="65" w:type="dxa"/>'
            f'<w:bottom w:w="55" w:type="dxa"/><w:right w:w="65" w:type="dxa"/></w:tcMar>'
        )
    )
    tcPr.append(parse_xml(f'<w:vAlign {nsdecls("w")} w:val="center"/>'))

    p = cell.paragraphs[0]
    p.clear()
    p.paragraph_format.alignment = align
    p.paragraph_format.space_before = Pt(1)
    p.paragraph_format.space_after = Pt(1)
    p.paragraph_format.line_spacing = 1.15
    run = p.add_run(text)
    run.font.name = "Times New Roman"
    run.font.size = Pt(font_size)
    run.font.bold = bold


def _insert_table_before(
    doc: Document,
    anchor_p,
    headers: list[str],
    rows: list[list[str]],
    col_widths_cm: list[float],
    *,
    font_size: float = 9.5,
    center_cols: set[int] | None = None,
):
    """Create a styled table and move it immediately before `anchor_p`."""
    center_cols = center_cols or set()
    table = doc.add_table(rows=1 + len(rows), cols=len(headers))
    table.alignment = WD_TABLE_ALIGNMENT.CENTER

    tblPr = table._tbl.tblPr
    for existing in tblPr.findall(qn("w:tblBorders")):
        tblPr.remove(existing)
    tblPr.append(
        parse_xml(
            f'<w:tblBorders {nsdecls("w")}>'
            f'<w:top w:val="single" w:sz="4" w:space="0" w:color="CCCCCC"/>'
            f'<w:bottom w:val="single" w:sz="4" w:space="0" w:color="CCCCCC"/>'
            f'<w:insideH w:val="single" w:sz="4" w:space="0" w:color="CCCCCC"/>'
            f'<w:insideV w:val="none"/><w:left w:val="none"/><w:right w:val="none"/>'
            f'</w:tblBorders>'
        )
    )

    for c_idx, h_text in enumerate(headers):
        cell = table.rows[0].cells[c_idx]
        cell.width = Cm(col_widths_cm[c_idx])
        _style_table_cell(
            cell,
            h_text,
            bold=True,
            align=WD_ALIGN_PARAGRAPH.CENTER if c_idx in center_cols else WD_ALIGN_PARAGRAPH.LEFT,
            bg="F1F5F9",
            font_size=font_size,
        )

    for r_idx, row_vals in enumerate(rows):
        row_obj = table.rows[r_idx + 1]
        for c_idx, val in enumerate(row_vals):
            cell = row_obj.cells[c_idx]
            cell.width = Cm(col_widths_cm[c_idx])
            _style_table_cell(
                cell,
                val,
                bold=(c_idx == 0),
                align=WD_ALIGN_PARAGRAPH.CENTER if c_idx in center_cols else WD_ALIGN_PARAGRAPH.LEFT,
                bg="FAFBFC" if r_idx % 2 == 1 else None,
                font_size=font_size,
            )

    anchor_p._p.addprevious(table._tbl)
    return table


def _insert_toc_row_after(toc_table, target_prefix: str, label: str, page_str: str = "—", *, indent: bool = True):
    """Clone row XML from TOC table and insert a clean entry after row starting with `target_prefix`."""
    rows = toc_table.rows
    target_tr = None
    template_tr = None
    for row in rows:
        txt = row.cells[0].text.strip()
        if txt.startswith("1.1.") or txt.startswith("2.1."):
            template_tr = row._tr
        if txt.startswith(target_prefix):
            target_tr = row._tr
    if target_tr is None or template_tr is None:
        return

    new_tr = deepcopy(template_tr)
    tcs = new_tr.findall(qn("w:tc"))
    for idx, tc in enumerate(tcs[:2]):
        p = tc.find(qn("w:p"))
        if p is None:
            continue
        # Remove existing children after pPr
        pPr = p.find(qn("w:pPr"))
        for child in list(p):
            if child is not pPr:
                p.remove(child)
        r = OxmlElement("w:r")
        rPr = OxmlElement("w:rPr")
        rFonts = OxmlElement("w:rFonts")
        rFonts.set(qn("w:ascii"), "Times New Roman")
        rFonts.set(qn("w:hAnsi"), "Times New Roman")
        rPr.append(rFonts)
        sz = OxmlElement("w:sz")
        sz.set(qn("w:val"), "20")
        rPr.append(sz)
        if not indent and idx == 0:
            rPr.append(OxmlElement("w:b"))
        r.append(rPr)
        t = OxmlElement("w:t")
        t.set(qn("xml:space"), "preserve")
        t.text = (("    " if indent and idx == 0 else "") + (label if idx == 0 else page_str))
        r.append(t)
        p.append(r)

    target_tr.addnext(new_tr)


def _insert_version_history_and_front_matter(doc: Document) -> None:
    p_thanks = _find_paragraph(doc, "LỜI CẢM ƠN")
    _insert_heading_before(p_thanks, "PHIÊN BẢN BÁO CÁO", level=1, page_break_before=True)
    _insert_paragraph_before(
        p_thanks,
        "Bảng dưới đây ghi nhận lịch sử hoàn thiện và cập nhật của báo cáo Đồ án 1 theo từng mốc kỹ thuật cốt lõi của toàn hệ thống:",
        font_size=12,
    )
    _insert_table_before(
        doc,
        p_thanks,
        headers=["Phiên bản", "Nội dung cập nhật chính", "Ngày hoàn thành"],
        rows=[
            [
                "0.1",
                "Khởi tạo đề tài, đặc tả yêu cầu FR/NFR, xây dựng StaticEngine AST và bộ khung đối chuẩn 4 cấu hình (A, B, C, D).",
                "05/10/2026",
            ],
            [
                "0.5",
                "Hoàn thiện hàng đợi bền vững SQLite WAL, Budget Guard, 400 ca đánh giá chính thức (eval-run-d0372ce4) và toàn văn 55 trang.",
                "16/11/2026",
            ],
            [
                "1.0",
                "Bổ sung REST API MVP, React/TypeScript Reviewer Dashboard, Nginx X-API-Key proxy, Docker Compose, GitHub Actions CI, kiểm chứng đa PR, 395/395 tests, Wilson 95% CI và đợt lặp lại eval-run-7601cbae.",
                "04/12/2026",
            ],
        ],
        col_widths_cm=[2.6, 10.2, 3.2],
        font_size=10.0,
        center_cols={0, 2},
    )
    _insert_paragraph_before(p_thanks, "", space_after=4, font_size=12)

    p_tomtat_2 = _find_paragraph(doc, "Đồ án 'AI Code Auditor' nghiên cứu và hiện thực hóa một hệ thống rà soát an toàn")
    _replace_paragraph_text(
        p_tomtat_2,
        "Đồ án 'AI Code Auditor' nghiên cứu và hiện thực hóa một hệ thống rà soát an toàn mã nguồn tích hợp trên nền tảng GitHub Pull Request và GitHub Actions CI, kết hợp phân tích tĩnh hình thức (Ruff / Bandit AST) với suy luận ngữ cảnh sâu của mô hình ngôn ngữ lớn thông qua bộ điều phối đa cấu hình (build_production_dispatcher) và truy xuất ngữ cảnh AST (AstWorkspaceContextRetriever). Hệ thống được thiết kế theo kiến trúc hướng sự kiện bất đồng bộ, bảo vệ bằng chữ ký HMAC-SHA256, kiểm soát trùng lặp phân phối (delivery idempotency), lưu kết quả cache theo commit SHA và tự động supersede các tác vụ PR lỗi thời trên hàng đợi bền vững SQLite chế độ Write-Ahead Logging (WAL) với cơ chế Worker Lease, Heartbeat và Claim-Token Fencing. Bên cạnh đó, hệ thống cung cấp bộ REST API MVP (repositories, audits, findings), giao diện Web Reviewer Dashboard xây dựng bằng React 18 + TypeScript + Vite và được đóng gói qua Docker Compose với Nginx tiêm khóa X-API-Key phía máy chủ.",
    )

    p_tomtat_3 = _find_paragraph(doc, "Để đánh giá hiệu năng một cách khoa học, nghiên cứu xây dựng bộ dữ liệu đối chuẩn Benchmark gồm 100 ca")
    _replace_paragraph_text(
        p_tomtat_3,
        "Để đánh giá hiệu năng một cách khoa học, nghiên cứu xây dựng bộ dữ liệu đối chuẩn Benchmark gồm 100 ca thử nghiệm nghiêm ngặt (50 ca chứa lỗi bảo mật với 55 ground-truth defects và 50 ca mã nguồn sạch đối chứng CTRL-0001 đến CTRL-0050) và tiến hành so sánh đối đầu giữa 4 cấu hình: Cấu hình A (Static Baseline), Cấu hình B (Direct LLM), Cấu hình C (Static + LLM Triage) và Cấu hình D (Contextual Hybrid). Trong đợt chạy chính thức (eval-run-d0372ce4, 400 lượt đánh giá, tổng chi phí $3.78 USD), Cấu hình C đạt Recall cao nhất (63.64%), trong khi Cấu hình D đạt cân bằng tối ưu với Naive Precision 52.31% (Adjusted 75.56%), Naive F1 56.67% (Adjusted 68.00%) và 31 FP. Đợt chạy lặp lại trên cổng cục bộ ngày 02/12/2026 (eval-run-7601cbae, 313 HTTP 200, 995,810 tokens, 0 lỗi/cắt cụt) cùng phân tích khoảng tin cậy 95% Wilson Score tái khẳng định tính ổn định khi Cấu hình D đạt Naive F1 58.62%, Precision 55.74%, Recall 61.82% và 27 FP. Toàn bộ hệ thống vượt qua 395/395 bài kiểm thử pytest, 0 lỗi Ruff và được kiểm chứng End-to-End trên nhiều Pull Request GitHub thực tế.",
    )

    p_abs_2 = _find_paragraph(doc, "This project, entitled 'AI Code Auditor', designs and implements an enterprise-grade")
    _replace_paragraph_text(
        p_abs_2,
        "This project, entitled 'AI Code Auditor', designs and implements an automated security code auditing pipeline integrated with GitHub Pull Requests and GitHub Actions CI, synthesizing formal AST static analysis (Ruff/Bandit) with LLM semantic reasoning via a multi-configuration production dispatcher (build_production_dispatcher) and AST context retrieval (AstWorkspaceContextRetriever). Its asynchronous event-driven backend is secured via HMAC-SHA256 verification, delivery idempotency, commit-SHA result caching, PR superseding, and a SQLite Write-Ahead Logging (WAL) durable queue using atomic worker leases, heartbeats, and claim-token fencing. The platform also exposes MVP REST APIs (repositories, audits, findings), a React 18 + TypeScript + Vite Reviewer Dashboard, and a containerized Docker Compose stack fronted by an Nginx reverse proxy that injects X-API-Key server-side.",
    )

    p_abs_3 = _find_paragraph(doc, "To empirically validate system performance, a canonical 100-case benchmark manifest was constructed")
    _replace_paragraph_text(
        p_abs_3,
        "To empirically validate system performance, a canonical 100-case benchmark manifest was constructed—comprising 50 defective cases annotated with 55 ground-truth vulnerabilities and 50 clean control pull requests (CTRL-0001 to CTRL-0050)—and benchmarked across Configurations A (Static Baseline), B (Direct LLM), C (Static + Triage), and D (Contextual Hybrid). In the official 400-evaluation run (eval-run-d0372ce4, total inference cost $3.78 USD), Configuration C attains peak Recall (63.64%) while Configuration D delivers the strongest trade-off at 52.31% Naive Precision (75.56% Adjusted), 56.67% Naive F1 (68.00% Adjusted), and 31 false positives. A repeat 100-case live evaluation on the local gateway on December 2, 2026 (eval-run-7601cbae; 313 HTTP 200 calls, 995,810 total tokens, zero errors/truncations) paired with 95% Wilson score confidence intervals confirms reproducibility, with Configuration D achieving 58.62% Naive F1, 55.74% Precision, 61.82% Recall, and 27 false positives. The codebase passes 395/395 automated pytest checks with zero Ruff lint errors and has been validated end-to-end across multiple live GitHub Pull Requests.",
    )

    toc_table = _find_table(doc, "LỜI CẢM ƠN")
    _insert_toc_row_after(toc_table, "2.7.", "2.8. Công nghệ Giao diện Web, Nginx Proxy và Docker Compose", "—", indent=True)
    _insert_toc_row_after(toc_table, "3.6.", "3.7. Thiết kế Giao diện Người dùng và Proxy Bảo mật", "—", indent=True)
    _insert_toc_row_after(toc_table, "4.7.", "4.8. Tổ chức thư mục, React Dashboard và Triển khai Docker / CI-CD", "—", indent=True)
    _insert_toc_row_after(toc_table, "4.8.", "4.9. Kiểm thử tự động hệ thống (395/395 Test Cases)", "—", indent=True)
    _insert_toc_row_after(toc_table, "5.5.", "5.5.3. Phân tích Thống kê Mở rộng và Đợt chạy Lặp lại (eval-run-7601cbae)", "—", indent=True)


def _update_chapter_1_and_2(doc: Document) -> None:
    p_test_method = _find_paragraph(doc, "Phương pháp kiểm thử và xác thực hệ thống kỹ thuật phần mềm:")
    _replace_in_paragraph_text(p_test_method, [("367", "395")])

    p_contrib_5 = _find_paragraph(doc, "5. Sản phẩm phần mềm hoàn chỉnh sẵn sàng tích hợp sản xuất:")
    _replace_paragraph_text(
        p_contrib_5,
        " Hệ thống phần mềm mã nguồn mở hoàn chỉnh với backend FastAPI và REST API MVP, hàng đợi SQLite WAL chịu lỗi cao, giao diện Web Reviewer Dashboard (React 18 + TypeScript) qua Nginx X-API-Key proxy, đóng gói Docker Compose, tích hợp GitHub Actions CI (`tools/run_ci_audit.py`) và xuất bản nhận xét trực tiếp trên GitHub Pull Request.",
        bold_prefix="5. Sản phẩm phần mềm hoàn chỉnh sẵn sàng tích hợp sản xuất:",
    )

    p_ch3 = _find_paragraph(doc, "CHƯƠNG 3. PHÂN TÍCH VÀ THIẾT KẾ HỆ THỐNG")
    _insert_heading_before(
        p_ch3,
        "2.8. Công nghệ Giao diện Web (React, TypeScript, Vite), Nginx Proxy và Đóng gói Container (Docker Compose)",
        level=2,
    )
    _insert_paragraph_before(
        p_ch3,
        "Để biến lõi kiểm toán thành một ứng dụng hoàn chỉnh cho kỹ sư phát triển và người quản trị dự án, hệ thống tích hợp thêm tầng giao diện Web hiện đại cùng hạ tầng đóng gói container đồng nhất:",
    )
    _insert_bullet_before(
        p_ch3,
        "Giao diện Single Page Application (React 18, TypeScript, Vite): ",
        "React 18 cho phép quản lý trạng thái bất đồng bộ và phân luồng cập nhật danh sách tác vụ mượt mà, kết hợp hệ thống kiểu tĩnh TypeScript giúp kiểm soát chặt chẽ hợp đồng dữ liệu JSON giữa giao diện (`frontend/src/api.ts`) và backend FastAPI schemas. Vite cung cấp quy trình đóng gói tài nguyên tĩnh gọn nhẹ trong quá trình multi-stage Docker build.",
    )
    _insert_bullet_before(
        p_ch3,
        "Cơ chế Proxy ngược bảo mật với Nginx (`nginx.conf.template`): ",
        "Thay vì nhúng trực tiếp khóa xác thực `AUDITOR_API_TOKEN` vào mã JavaScript phía trình duyệt (vốn dễ bị trích xuất qua DevTools), Nginx đóng vai trò reverse proxy lắng nghe tại cổng 80 trong container `frontend`, phục vụ tài nguyên tĩnh ở đường dẫn `/` và chuyển tiếp mọi yêu cầu `/api/` sang `http://backend:8000/api/` kèm header `X-API-Key` được nội suy ở phía máy chủ khi khởi động container.",
    )
    _insert_bullet_before(
        p_ch3,
        "Đóng gói đa dịch vụ với Docker & Docker Compose: ",
        "Tệp `docker-compose.yml` điều phối đồng thời dịch vụ `backend` (API FastAPI + Worker nền + SQLite WAL volume `auditor_data`) và dịch vụ `frontend` (Nginx SPA + API Proxy) với cấu hình kiểm tra sức khỏe (`healthcheck`), ánh xạ `host.docker.internal:host-gateway` để kết nối cổng suy luận LLM cục bộ và đóng gói sẵn thư mục `Project Documents/prompts/` bên trong image.",
    )


def _update_chapter_3(doc: Document) -> None:
    p_nfr = _find_paragraph(doc, "3.1.3. Yêu cầu phi chức năng")
    _insert_bullet_before(
        p_nfr,
        "FR-08 (Quản trị chính sách kho nguồn, Phản hồi kiểm toán và Giao diện Web): ",
        "Hệ thống cung cấp các điểm cuối REST API bảo vệ bằng `X-API-Key` cho phép truy vấn lịch sử audit, gửi phản hồi xác minh cho từng phát hiện (`verification_status`, `feedback_note`), cấu hình chính sách rà soát theo từng kho (`default_configuration` A/B/C/D, `minimum_severity`, `max_api_cost_usd`, `include_globs`, `exclude_globs`), tự động tận dụng cache kết quả theo `head_commit` và supersede các tác vụ PR cũ.",
    )

    p_3_3 = _find_paragraph(doc, "3.3. Thiết kế kiến trúc hệ thống")
    _insert_bullet_before(
        p_3_3,
        "UC-07 (Quản trị chính sách & Xác minh phát hiện trên Reviewer Dashboard): ",
        "Kích hoạt bởi Quản trị viên hoặc Reviewer thông qua giao diện Web React. Cho phép theo dõi danh sách lượt audit theo repository/trạng thái, xem chi tiết các lỗ hổng kèm gợi ý sửa lỗi, đánh dấu trạng thái xác minh và cập nhật chính sách kiểm toán cho từng repository.",
    )

    p_ch4 = _find_paragraph(doc, "CHƯƠNG 4. TRIỂN KHAI HỆ THỐNG")
    _insert_heading_before(
        p_ch4,
        "3.7. Thiết kế Giao diện Người dùng (Reviewer Dashboard UI) và Cơ chế Proxy Bảo mật",
        level=2,
    )
    _insert_paragraph_before(
        p_ch4,
        "Giao diện Reviewer Dashboard (`frontend/src/App.tsx`) được thiết kế theo cấu trúc ba phân hệ chức năng rõ ràng nhằm phục vụ đồng thời cả nhu cầu kiểm soát chất lượng lẫn cấu hình vận hành:",
    )
    _insert_bullet_before(
        p_ch4,
        "Phân hệ Lịch sử Kiểm toán (`history` tab): ",
        "Hiển thị bảng danh sách các lượt rà soát gần nhất với bộ lọc theo tên kho (`repository` có debounce 300ms) và trạng thái vòng đời (`pending`, `running`, `completed`, `failed`, `superseded`), đồng thời làm rõ dấu hiệu `cache_hit_from_audit_id` khi kết quả được tái sử dụng từ commit trước.",
    )
    _insert_bullet_before(
        p_ch4,
        "Phân hệ Chi tiết Phát hiện & Xác minh (`detail` tab): ",
        "Trình bày thông tin siêu dữ liệu của lượt chạy kèm từng phát hiện (mã CWE, tệp, khoảng dòng `start_line–end_line`, mức độ nghiêm trọng, mô tả và gợi ý khắc phục), tích hợp biểu mẫu cập nhật trạng thái xác minh và ghi chú phản hồi của chuyên gia qua `PATCH /api/v1/findings/{finding_id}/feedback`.",
    )
    _insert_bullet_before(
        p_ch4,
        "Phân hệ Cấu hình Kho lưu trữ (`settings` tab): ",
        "Cho phép khai báo kho mới hoặc điều chỉnh chính sách riêng cho từng repository: chọn cấu hình mặc định (`A`, `B`, `C`, `D`), ngưỡng `minimum_severity`, trần chi phí `max_api_cost_usd`, và bộ lọc đường dẫn `include_globs` / `exclude_globs`. Khi nhấn lưu, giao diện gọi `PUT /api/v1/repositories/{owner}/{repo}/config` và hiển thị thông báo xác nhận màu xanh `'Config saved'` trong 1 giây.",
    )
    _insert_bullet_before(
        p_ch4,
        "Kiến trúc Proxy Không Lộ Khóa (Zero-Client-Secret Proxy): ",
        "Trình duyệt chỉ giao tiếp tới cùng nguồn gốc HTTP trên cổng 3000 (`frontend/nginx.conf.template`), hoàn toàn không lưu hoặc gửi `X-API-Key` từ mã nguồn JavaScript; Nginx tự động chèn header `X-API-Key` trước khi chuyển tiếp yêu cầu tới dịch vụ FastAPI nội bộ.",
    )


def _update_chapter_4(doc: Document) -> None:
    path_replacements = [
        ("src/ai_code_auditor/static_engine.py", "src/auditor/static_analysis/engine.py"),
        ("src/ai_code_auditor/budget.py", "src/auditor/evaluation/budget_guard.py"),
        ("src/ai_code_auditor/app.py", "src/auditor/api/app.py (và src/auditor/api/webhooks.py)"),
        ("src/ai_code_auditor/worker.py", "src/auditor/api/worker.py (và src/auditor/api/processor.py)"),
        ("src/ai_code_auditor/workspace.py", "src/auditor/orchestration/git_provider.py"),
        ("src/ai_code_auditor/reporter.py", "src/auditor/feedback/reporter.py"),
    ]
    for p in doc.paragraphs:
        _replace_in_paragraph_text(p, path_replacements)

    p_4_6 = _find_paragraph(doc, "4.6. Bộ điều phối không gian làm việc Git")
    _insert_heading_before(
        p_4_6,
        "4.5.1. Đấu nối động cơ sản xuất đa cấu hình (A–D), API MVP và Chuẩn hóa tọa độ Unified Diff",
        level=3,
    )
    _insert_paragraph_before(
        p_4_6,
        "Ở tầng ứng dụng sản xuất, mô đun `src/auditor/api/processor.py` cung cấp hàm `build_production_dispatcher()` đấu nối trực tiếp 4 cấu hình A, B, C, D thông qua các adapter trong `src/auditor/llm/adapter.py` và lớp truy xuất ngữ cảnh `AstWorkspaceContextRetriever` (phân tích cây cú pháp AST trên toàn workspace tạm thời để trích xuất biểu tượng liên kết giữa các tệp cho Cấu hình D). Đồng thời, `src/auditor/llm/credentials.py` hỗ trợ nạp biến môi trường trực tiếp cho môi trường container khi không gắn tệp `.env` trên đĩa.",
    )
    _insert_paragraph_before(
        p_4_6,
        "Một cải tiến kỹ thuật quan trọng khi đưa mô hình từ chế độ quét toàn tệp (benchmark) sang chế độ quét diff trên PR thực tế là chuẩn hóa tọa độ dòng mã: các hàm `resolve_diff_line_bounds()` và `annotate_unified_diff_with_line_numbers()` trong `src/auditor/llm/adapter.py` kết hợp với các tham số tùy chọn `add_line_numbers`, `file_line_bounds` và `total_file_lines_override` (tại `chunker.py`, `engine.py`, `parser.py`, `prompt_builder.py`, `dispatcher.py`) gán nhãn chính xác số dòng tệp gốc lên từng dòng thay đổi trong unified diff. Cơ chế này ngăn chặn lỗi bộ phân tích cú pháp đầu ra từ chối các phát hiện hợp lệ ở vị trí dòng cao (chẳng hạn dòng 432 khi kích thước đoạn diff chỉ dài 12 dòng), đồng thời vẫn giữ nguyên toàn vẹn đường ống benchmark thực nghiệm. Song song đó, migration `2b3c4d5e6f7a_add_week10_mvp_fields.py` cùng các router `repositories.py`, `audits.py`, `findings.py` bổ sung cơ chế cache theo commit SHA và tự động chuyển trạng thái `superseded` cho các tác vụ PR cũ hơn.",
    )

    p_ch5 = _find_paragraph(doc, "CHƯƠNG 5. THỰC NGHIỆM VÀ ĐÁNH GIÁ KẾT QUẢ")
    _insert_heading_before(
        p_ch5,
        "4.8. Tổ chức thư mục dự án, Giao diện React Dashboard và Triển khai Docker / CI-CD",
        level=2,
    )
    _insert_paragraph_before(
        p_ch5,
        "Mã nguồn toàn dự án được tổ chức phân tầng rõ ràng theo chức năng nghiệp vụ, tách biệt hoàn toàn giữa lõi phân tích, tầng API/Database, giao diện Web, bộ kiểm chuẩn và hạ tầng container/CI:",
    )
    _insert_table_before(
        doc,
        p_ch5,
        headers=["Đường dẫn thư mục / tệp", "Thành phần chính", "Vai trò kỹ thuật trong hệ thống"],
        rows=[
            [
                "src/auditor/api/",
                "app.py, webhooks.py, worker.py, processor.py, audits.py, repositories.py, findings.py, security.py, schemas.py",
                "Điểm tiếp nhận Webhook, REST API MVP, xác thực X-API-Key, worker nền và đấu nối Cấu hình A–D (build_production_dispatcher).",
            ],
            [
                "src/auditor/db/",
                "models.py, repository.py, session.py, migrations/versions/",
                "ORM SQLAlchemy trên SQLite WAL, 3 bản migration Alembic (lược đồ gốc, durable queue và MVP fields).",
            ],
            [
                "src/auditor/llm/ & static_analysis/",
                "adapter.py, chunker.py, engine.py, hybrid_engine.py, parser.py, prompt_builder.py, static_analysis/engine.py",
                "Động cơ SAST (Ruff/Bandit AST), định tuyến LLM, truy xuất ngữ cảnh AST và chuẩn hóa tọa độ diff.",
            ],
            [
                "src/auditor/evaluation/ & matcher/",
                "runner.py, budget_guard.py, unit_store.py, metrics.py, bipartite.py",
                "Khung chạy benchmark 100 ca, sổ cái ngân sách append-only và thuật toán so khớp đồ thị hai phía cực đại.",
            ],
            [
                "frontend/",
                "src/App.tsx, src/api.ts, src/styles.css, nginx.conf.template, Dockerfile",
                "Ứng dụng Reviewer Dashboard (React 18 + TypeScript + Vite) và Nginx reverse proxy tiêm X-API-Key.",
            ],
            [
                "Docker & CI/CD",
                "Dockerfile, docker-compose.yml, .dockerignore, tools/run_ci_audit.py, .github/workflows/ai-code-auditor.yml",
                "Đóng gói image kèm Project Documents/prompts/, điều phối stack cục bộ và công cụ kiểm toán CI Cấu hình D.",
            ],
        ],
        col_widths_cm=[3.8, 5.4, 6.8],
        font_size=9.0,
    )
    _insert_caption_before(p_ch5, "Bảng 4.3: Tổ chức cấu trúc thư mục và thành phần triển khai của dự án")

    _insert_heading_before(
        p_ch5,
        "4.9. Kiểm thử tự động hệ thống (395/395 Test Cases)",
        level=2,
    )
    _insert_paragraph_before(
        p_ch5,
        "Hệ thống duy trì bộ kiểm thử tự động toàn diện bằng `pytest` với lớp bảo vệ cô lập chi tiêu mặc định (`tests/conftest.py` và `tests/test_spend_safety.py`), đảm bảo không một bài test nào gửi yêu cầu LLM tốn phí thật ra ngoài khi chưa được cho phép tường minh. Tính đến phiên bản 1.0, toàn bộ 395/395 bài kiểm thử tự động đều đạt trạng thái Passed (100%) và công cụ kiểm tra tĩnh `ruff check src tests tools` đạt 0 lỗi:",
    )
    _insert_bullet_before(
        p_ch5,
        "Kiểm thử hàng đợi bền vững & khôi phục sự cố (`tests/test_durable_queue.py`): ",
        "Xác minh atomic claiming (`BEGIN IMMEDIATE`), lease timeout, claim-token fencing và tự động thu hồi tác vụ khi worker ngừng đột ngột.",
    )
    _insert_bullet_before(
        p_ch5,
        "Kiểm thử API MVP, Commit Caching & PR Superseding (`tests/test_week10_mvp_features.py`): ",
        "Xác thực phân quyền `X-API-Key`, kiểm tra đường dẫn workspace hợp lệ, cấu hình globs/severity theo kho, cơ chế hit cache và supersede PR cũ.",
    )
    _insert_bullet_before(
        p_ch5,
        "Kiểm thử đấu nối sản xuất & hiệu chuẩn tọa độ diff (`tests/test_processor_production_wiring.py`): ",
        "Kiểm chứng end-to-end với HTTP giả lập cho cả 4 cấu hình A, B, C, D, truy xuất `AstWorkspaceContextRetriever` và ánh xạ chính xác số dòng hunk trên unified diff.",
    )
    _insert_bullet_before(
        p_ch5,
        "Kiểm thử an toàn ngân sách & sổ cái (`tests/test_benchmark_budget_guard.py`, `tests/test_ambiguous_inference_recovery.py`, `tests/test_config_c_truncation.py`): ",
        "Bảo chứng cơ chế khóa tệp sổ cái, khôi phục unit mồ côi và phát hiện cắt cụt JSON có cấu trúc.",
    )


def _update_chapter_5(doc: Document) -> None:
    p_manifest = _find_paragraph(doc, "Canonical 100-Case Benchmark Manifest")
    _replace_in_paragraph_text(p_manifest, [("benchmark/manifest.json", "data/benchmark_manifest.json")])

    p_clean = _find_paragraph(doc, "CAND-0051 đến CAND-0100")
    _replace_in_paragraph_text(p_clean, [("CAND-0051 đến CAND-0100", "CTRL-0001 đến CTRL-0050")])

    p_5_6 = _find_paragraph(doc, "5.6. Phân tích chi phí tài chính và thời gian thực thi")
    _insert_heading_before(
        p_5_6,
        "5.5.3. Phân tích Thống kê Mở rộng (Wilson 95% CI, Real Upstream vs. Synthetic) và Đợt chạy Lặp lại (eval-run-7601cbae)",
        level=3,
    )
    _insert_paragraph_before(
        p_5_6,
        "Để đánh giá tính ổn định tái lập và độ bất định thống kê trên cỡ mẫu hữu hạn, mô đun `tools/generate_week11_12_metrics.py` tính toán khoảng tin cậy 95% theo phương pháp Wilson Score cho toàn bộ 100 ca của đợt chạy chính thức (`eval-run-d0372ce4`), đồng thời đối chiếu với đợt chạy lặp lại đầy đủ 100 ca trên cổng suy luận cục bộ (`eval-run-7601cbae`, ngày 02/12/2026, sử dụng cùng mô hình `cx/gpt-6-luna` qua gateway `localhost:20128`). Trong đợt lặp lại này, hệ thống thực hiện 313 lượt gọi `/v1/messages` đạt 100% HTTP 200 (0 lỗi, 0 cắt cụt, 0 fallback), tiêu thụ 931,509 input tokens và 64,301 output tokens (tổng 995,810 tokens).",
    )
    _insert_table_before(
        doc,
        p_5_6,
        headers=[
            "Cấu hình",
            "Đợt chạy",
            "TP / FP / FN",
            "Recall (95% Wilson CI)",
            "Naive Precision (95% Wilson CI)",
            "Naive F1",
            "Clean FPR",
        ],
        rows=[
            [
                "Cấu hình A",
                "Chính thức / Lặp lại",
                "14 / 137 / 41",
                "25.45% [15.81%, 38.30%]",
                "9.27% [5.60%, 14.96%]",
                "13.59%",
                "10.00%",
            ],
            [
                "Cấu hình B",
                "Chính thức (d0372ce4)",
                "33 / 33 / 22",
                "60.00% [46.81%, 71.88%]",
                "50.00% [38.27%, 61.73%]",
                "54.55%",
                "18.00%",
            ],
            [
                "Cấu hình B",
                "Lặp lại (7601cbae)",
                "31 / 38 / 24",
                "56.36% [43.27%, 68.63%]",
                "44.93% [33.77%, 56.62%]",
                "50.00%",
                "18.00%",
            ],
            [
                "Cấu hình C",
                "Chính thức (d0372ce4)",
                "35 / 150 / 20",
                "63.64% [50.42%, 75.07%]",
                "18.92% [13.93%, 25.17%]",
                "29.17%",
                "18.00%",
            ],
            [
                "Cấu hình C",
                "Lặp lại (7601cbae)",
                "35 / 150 / 20",
                "63.64% [50.42%, 75.07%]",
                "18.92% [13.93%, 25.17%]",
                "29.17%",
                "20.00%",
            ],
            [
                "Cấu hình D",
                "Chính thức (d0372ce4)",
                "34 / 31 / 21",
                "61.82% [48.61%, 73.48%]",
                "52.31% [40.38%, 63.98%]",
                "56.67%",
                "20.00%",
            ],
            [
                "Cấu hình D",
                "Lặp lại (7601cbae)",
                "34 / 27 / 21",
                "61.82% [48.61%, 73.48%]",
                "55.74% [43.30%, 67.49%]",
                "58.62%",
                "20.00%",
            ],
        ],
        col_widths_cm=[2.2, 2.8, 2.0, 2.9, 3.1, 1.5, 1.5],
        font_size=8.5,
        center_cols={2, 5, 6},
    )
    _insert_caption_before(
        p_5_6,
        "Bảng 5.2b: Đối chiếu đợt chính thức (eval-run-d0372ce4) và đợt lặp lại (eval-run-7601cbae) kèm khoảng tin cậy 95% Wilson",
    )
    _insert_paragraph_before(
        p_5_6,
        "Phân tách sâu hơn theo nguồn gốc ca thử nghiệm (`extended_metrics_report.md`) cho thấy: (1) Độ đồng thuận từng ca giữa hai đợt chạy đạt 100/100 (Cấu hình A), 72/100 (Cấu hình B), 80/100 (Cấu hình C) và 72/100 (Cấu hình D), chứng minh hành vi tổng thể ổn định trong biên độ dao động tự nhiên của LLM ở nhiệt độ 0.2; (2) Hầu hết lợi thế của các cấu hình LLM tập trung trên 64 ca mẫu tổng hợp có kiểm soát (Synthetic Fixtures, Cấu hình D đạt Naive F1 88.57% ở đợt chính thức và 88.89% ở đợt lặp lại), trong khi trên 36 ca thực tế từ kho nguồn mở (Real Upstream + unpaired controls, từng xuất hiện trong pilot) các cấu hình LLM không tạo khoảng cách tách biệt ngoài khoảng tin cậy 95% Wilson so với Cấu hình A; và (3) Vì khoảng tin cậy 95% Wilson giữa Cấu hình B và Cấu hình D có vùng giao thoa ở cả hai đợt chạy, ưu thế của Cấu hình D được diễn giải một cách trung thực là ổn định vượt trội về Precision và giữ được đồng nhất giữa hai đợt (F1 56.67% → 58.62%, giảm 31 → 27 FP) hơn là sự áp đảo tuyệt đối về mặt ý nghĩa thống kê trên mọi tập con.",
    )

    p_5_8 = _find_paragraph(doc, "5.8. Hạn chế và Nguy cơ ảnh hưởng tính hợp lệ")
    _insert_paragraph_before(
        p_5_8,
        "Bên cạnh ca kiểm chứng nền tảng trên PR #1, hệ thống đã được vận hành trực tiếp qua kiến trúc Docker Compose kết hợp Ngrok webhook tunnel trên kho thử nghiệm độc lập `Zikenic/bidaflow-review-cases` với nhiều Pull Request đa dạng về loại lỗ hổng và cấu hình sau khi hoàn thiện bộ chuẩn hóa tọa độ unified diff (`resolve_diff_line_bounds`, `annotate_unified_diff_with_line_numbers`):",
    )
    _insert_table_before(
        doc,
        p_5_8,
        headers=["Pull Request", "Loại điểm yếu mục tiêu", "Vị trí xác thực", "Kết quả phản hồi thực tế của hệ thống"],
        rows=[
            [
                "PR #31",
                "SQL Injection (CWE-89)",
                "Dòng 432",
                "Phát hiện chính xác lỗ hổng SQLi tại đúng dòng 432 sau khi bật hiệu chuẩn tọa độ diff hunk.",
            ],
            [
                "PR #9",
                "Missing Authorization (CWE-862)",
                "Dòng 514",
                "Xác định chính xác điểm yếu thiếu kiểm tra phân quyền tại dòng 514 và đăng bình luận Markdown lên PR.",
            ],
            [
                "PR #12",
                "Use of Insufficiently Random Values (CWE-330)",
                "Trong phạm vi PR diff",
                "Phát hiện chính xác lỗi sinh giá trị ngẫu nhiên không an toàn (CWE-330) và đề xuất sử dụng module secrets.",
            ],
            [
                "PR #10",
                "Server-Side Request Forgery (CWE-918)",
                "Dòng 57–63",
                "Khoanh vùng đúng khoảng dòng 57–63 có nguy cơ SSRF và xuất bản khuyến nghị xác thực URL.",
            ],
            [
                "PR #28",
                "Clean Control PR (Không có lỗi)",
                "Toàn bộ PR",
                "Xác nhận sạch sẽ, phát sinh 0 cảnh báo giả (0 FP).",
            ],
        ],
        col_widths_cm=[2.1, 4.1, 2.8, 7.0],
        font_size=9.0,
        center_cols={0, 2},
    )
    _insert_caption_before(
        p_5_8,
        "Bảng 5.5: Tổng hợp kết quả kiểm chứng trực tiếp đa Pull Request trên kho Zikenic/bidaflow-review-cases",
    )


def _update_chapter_6_and_appendices(doc: Document) -> None:
    p_goal_1 = _find_paragraph(doc, "Hoàn thành Mục tiêu 1:")
    _replace_in_paragraph_text(p_goal_1, [("367", "395")])

    p_6_2 = _find_paragraph(doc, "6.2. Ưu điểm và Hạn chế của hệ thống")
    _insert_bullet_before(
        p_6_2,
        "Hoàn thành Mục tiêu 7 (Sản phẩm hóa Giao diện Web, Đóng gói Docker, CI & Tái lập thống kê): ",
        "Đã xây dựng hoàn chỉnh bộ REST API MVP, React/TypeScript Reviewer Dashboard qua Nginx X-API-Key proxy, stack Docker Compose, GitHub Actions CI runner (`tools/run_ci_audit.py`), vượt qua 395/395 tests, tái kiểm chứng thành công đợt lặp lại 100 ca `eval-run-7601cbae` kèm khoảng tin cậy 95% Wilson và kiểm chứng sống trên 5 Pull Request đa dạng tại `Zikenic/bidaflow-review-cases`.",
    )

    p_ux = _find_paragraph(doc, "Trải nghiệm nhà phát triển xuất sắc:")
    _replace_paragraph_text(
        p_ux,
        " Báo cáo Markdown trực quan theo mức độ nghiêm trọng ngay trên GitHub PR kết hợp giao diện React Reviewer Dashboard (quản lý lịch sử audit, phản hồi xác minh và tùy chỉnh chính sách từng repo kèm toast xác nhận), hỗ trợ triển khai trọn gói qua Docker Compose hoặc GitHub Actions CI.",
        bold_prefix="Trải nghiệm nhà phát triển và vận hành toàn diện:",
    )

    t20 = _find_table(doc, "Thông số kiểm toán")
    for row in t20.rows:
        param = row.cells[0].text.strip()
        if "pytest" in param:
            _style_table_cell(row.cells[1], "395 passed, 0 failed", bold=False, font_size=9.5)
            _style_table_cell(
                row.cells[2],
                "Bao gồm unit, tích hợp, an toàn ngân sách, REST API MVP và đấu nối sản xuất A–D",
                bold=False,
                font_size=9.5,
            )

    new_row = t20.add_row()
    _style_table_cell(new_row.cells[0], "Đợt đánh giá lặp lại trên cổng cục bộ (Repeat Benchmark)", bold=True, font_size=9.5)
    _style_table_cell(
        new_row.cells[1],
        "eval-run-7601cbae: 400/400 ca, 313 HTTP 200, 995,810 tokens, 0 lỗi/cắt cụt",
        bold=False,
        font_size=9.5,
    )
    _style_table_cell(
        new_row.cells[2],
        "Cấu hình D đạt Naive F1 58.62%, Precision 55.74%, Recall 61.82%, 27 FP (02/12/2026)",
        bold=False,
        font_size=9.5,
    )


def update_report() -> None:
    doc = Document(str(DOCX_PATH))
    _insert_version_history_and_front_matter(doc)
    _update_chapter_1_and_2(doc)
    _update_chapter_3(doc)
    _update_chapter_4(doc)
    _update_chapter_5(doc)
    _update_chapter_6_and_appendices(doc)
    doc.save(str(DOCX_PATH))
    print(f"Updated {DOCX_PATH} in-place successfully.")


if __name__ == "__main__":
    update_report()

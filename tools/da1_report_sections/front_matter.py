"""Front matter of the Đồ án 1 Report: Cover, Acknowledgements, Abstracts, Listings."""

from __future__ import annotations

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Cm, Pt, RGBColor

from tools.da1_report_sections.common import (
    add_heading_1,
    add_paragraph_styled,
    set_cell_background,
    set_cell_margins,
    set_table_borders,
)


def build_front_matter(doc: Document):
    # =========================================================================
    # 1. TRANG BÌA CHÍNH (MAIN COVER PAGE)
    # =========================================================================
    p_inst = doc.add_paragraph()
    p_inst.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_inst.paragraph_format.space_before = Pt(0)
    p_inst.paragraph_format.space_after = Pt(2)
    p_inst.paragraph_format.line_spacing = 1.15
    r = p_inst.add_run("ĐẠI HỌC QUỐC GIA THÀNH PHỐ HỒ CHÍ MINH\n")
    r.font.name = "Times New Roman"
    r.font.size = Pt(13)
    r.font.bold = True
    r = p_inst.add_run("TRƯỜNG ĐẠI HỌC CÔNG NGHỆ THÔNG TIN\n")
    r.font.name = "Times New Roman"
    r.font.size = Pt(14)
    r.font.bold = True
    r = p_inst.add_run("KHOA CÔNG NGHỆ PHẦN MỀM\n")
    r.font.name = "Times New Roman"
    r.font.size = Pt(13)
    r.font.bold = True

    # Decorative line
    p_line = doc.add_paragraph()
    p_line.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_line.paragraph_format.space_before = Pt(2)
    p_line.paragraph_format.space_after = Pt(40)
    r = p_line.add_run("-------------------***-------------------")
    r.font.name = "Times New Roman"
    r.font.size = Pt(11)
    r.font.color.rgb = RGBColor(0x88, 0x88, 0x88)

    # Document Type
    p_type = doc.add_paragraph()
    p_type.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_type.paragraph_format.space_before = Pt(30)
    p_type.paragraph_format.space_after = Pt(15)
    r = p_type.add_run("BÁO CÁO ĐỒ ÁN 1")
    r.font.name = "Times New Roman"
    r.font.size = Pt(20)
    r.font.bold = True
    r.font.color.rgb = RGBColor(0x0F, 0x17, 0x2A)

    # Project Title
    p_title = doc.add_paragraph()
    p_title.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_title.paragraph_format.space_before = Pt(15)
    p_title.paragraph_format.space_after = Pt(30)
    p_title.paragraph_format.line_spacing = 1.3
    r = p_title.add_run("AI CODE AUDITOR\n")
    r.font.name = "Times New Roman"
    r.font.size = Pt(18)
    r.font.bold = True
    r.font.color.rgb = RGBColor(0x1D, 0x4E, 0xD8)

    r2 = p_title.add_run("HỆ THỐNG HỖ TRỢ KIỂM TRA VÀ PHÁT HIỆN LỖ HỔNG BẢO MẬT TRONG MÃ NGUỒN THÔNG QUA PHÂN TÍCH TĨNH VÀ MÔ HÌNH NGÔN NGỮ LỚN")
    r2.font.name = "Times New Roman"
    r2.font.size = Pt(15)
    r2.font.bold = True
    r2.font.color.rgb = RGBColor(0x11, 0x18, 0x27)

    # Subtitle note
    p_sub = doc.add_paragraph()
    p_sub.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_sub.paragraph_format.space_before = Pt(10)
    p_sub.paragraph_format.space_after = Pt(70)
    r = p_sub.add_run("Chuyên ngành: Kỹ nghệ Phần mềm\n(Báo cáo nghiên cứu và thực nghiệm hệ thống)")
    r.font.name = "Times New Roman"
    r.font.size = Pt(12)
    r.font.italic = True
    r.font.color.rgb = RGBColor(0x4B, 0x55, 0x63)

    # Student & Supervisor Info Box
    tbl_info = doc.add_table(rows=2, cols=2)
    tbl_info.alignment = WD_TABLE_ALIGNMENT.CENTER

    # Left: GVHD
    cell_gv = tbl_info.cell(0, 0)
    p = cell_gv.paragraphs[0]
    p.paragraph_format.line_spacing = 1.2
    r = p.add_run("GIẢNG VIÊN HƯỚNG DẪN:\n")
    r.font.name = "Times New Roman"
    r.font.size = Pt(12)
    r.font.bold = True
    r = p.add_run("ThS. Trần Thị Hồng Yến")
    r.font.name = "Times New Roman"
    r.font.size = Pt(13)
    r.font.bold = True

    # Right: SVTH
    cell_sv = tbl_info.cell(0, 1)
    p = cell_sv.paragraphs[0]
    p.paragraph_format.line_spacing = 1.2
    r = p.add_run("SINH VIÊN THỰC HIỆN:\n")
    r.font.name = "Times New Roman"
    r.font.size = Pt(12)
    r.font.bold = True
    r = p.add_run("Bùi Vạn Khải\n")
    r.font.name = "Times New Roman"
    r.font.size = Pt(13)
    r.font.bold = True
    r = p.add_run("MSSV: 24520719")
    r.font.name = "Times New Roman"
    r.font.size = Pt(12)

    # Footer Date
    p_loc = doc.add_paragraph()
    p_loc.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_loc.paragraph_format.space_before = Pt(90)
    p_loc.paragraph_format.space_after = Pt(0)
    r = p_loc.add_run("TP. HỒ CHÍ MINH — NĂM 2026")
    r.font.name = "Times New Roman"
    r.font.size = Pt(12)
    r.font.bold = True

    doc.add_page_break()

    # =========================================================================
    # 2. LỜI CẢM ƠN (ACKNOWLEDGEMENTS)
    # =========================================================================
    add_heading_1(doc, "LỜI CẢM ƠN")

    add_paragraph_styled(
        doc,
        "Lời đầu tiên, em xin được bày tỏ lòng biết ơn sâu sắc và chân thành nhất đến cô Trần Thị Hồng Yến, "
        "giảng viên hướng dẫn đã tận tình chỉ bảo, định hướng khoa học và dành nhiều thời gian quý báu để dẫn dắt, "
        "động viên em trong suốt quá trình nghiên cứu, xây dựng kiến trúc hệ thống và hoàn thành Đồ án 1 này. "
        "Những nhận xét sắc bén, sự định hướng chuẩn mực về phương pháp luận nghiên cứu và tính nghiêm ngặt trong đánh giá đối chuẩn "
        "của cô là kim chỉ nam giúp đề tài đi đúng hướng, đạt được giá trị khoa học thực chất và đảm bảo tính khả thi kỹ thuật cao."
    )
    add_paragraph_styled(
        doc,
        "Em cũng xin trân trọng gửi lời cảm ơn chân thành đến các Thầy, Cô thuộc Khoa Công nghệ Phần mềm — "
        "Trường Đại học Công nghệ Thông tin, Đại học Quốc gia Thành phố Hồ Chí Minh, những người đã truyền đạt cho em "
        "nền tảng kiến thức vững chắc về nguyên lý kỹ nghệ phần mềm, kiến trúc hệ thống phân tán, an toàn thông tin "
        "và tư duy phản biện khoa học trong suốt quá trình học tập tại trường."
    )
    add_paragraph_styled(
        doc,
        "Đề tài 'AI Code Auditor' được xây dựng xuất phát từ niềm đam mê ứng dụng các công nghệ trí tuệ nhân tạo hiện đại "
        "vào quy trình bảo mật mã nguồn DevSecOps thực tế. Quá trình triển khai và đối chuẩn 400 ca thử nghiệm benchmark "
        "với hệ thống hàng đợi bền vững SQLite WAL và tích hợp GitHub Pull Request đã mang lại cho em những trải nghiệm học thuật "
        "vô cùng quý báu về sự kết hợp giữa phân tích tĩnh hình thức và suy luận ngữ cảnh của mô hình ngôn ngữ lớn."
    )
    add_paragraph_styled(
        doc,
        "Dù đã dành trọn tâm huyết, sự cẩn trọng và nỗ lực tối đa để thiết kế, triển khai và kiểm chuẩn hệ thống một cách khoa học nhất, "
        "đồ án chắc chắn khó tránh khỏi những hạn chế nhất định. Em rất mong nhận được những ý kiến đóng góp, phê bình quý báu "
        "từ quý Thầy, Cô trong Hội đồng phản biện để đề tài có thể tiếp tục hoàn thiện, mở rộng và phát triển vững chắc hơn trong Đồ án tốt nghiệp sắp tới."
    )
    add_paragraph_styled(doc, "Em xin chân thành cảm ơn!", italic=True)

    p_sig = doc.add_paragraph()
    p_sig.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    p_sig.paragraph_format.space_before = Pt(20)
    p_sig.paragraph_format.space_after = Pt(0)
    r = p_sig.add_run("Sinh viên thực hiện\n\n\nBùi Vạn Khải")
    r.font.name = "Times New Roman"
    r.font.size = Pt(13)
    r.font.bold = True

    doc.add_page_break()

    # =========================================================================
    # 3. TÓM TẮT ĐỀ TÀI (ABSTRACT - TIẾNG VIỆT)
    # =========================================================================
    add_heading_1(doc, "TÓM TẮT ĐỀ TÀI")

    add_paragraph_styled(
        doc,
        "Trong các quy trình phát triển phần mềm hiện đại (DevSecOps), việc rà soát bảo mật mã nguồn tại bước Pull Request (PR) "
        "đóng vai trò quyết định nhằm ngăn chặn lỗ hổng thâm nhập vào môi trường sản xuất. Tuy nhiên, các công cụ phân tích an toàn tĩnh (SAST) "
        "dựa trên luật hình thức và cây cú pháp trừu tượng (AST) truyền thống thường tạo ra tỷ lệ báo động giả (False Positive Rate) rất cao, "
        "gây ra hội chứng 'mệt mỏi cảnh báo' (alert fatigue) cho đội ngũ phát triển. Ngược lại, việc ứng dụng trực tiếp Mô hình Ngôn ngữ Lớn (LLM) "
        "đơn độc lại đối mặt với chi phí suy luận lớn, tính thiếu tất định (non-deterministic) và nguy cơ ảo giác (hallucination)."
    )
    add_paragraph_styled(
        doc,
        "Đồ án 'AI Code Auditor' nghiên cứu và hiện thực hóa một hệ thống rà soát an toàn mã nguồn tích hợp trên nền tảng GitHub Pull Request, "
        "kết hợp hài hòa giữa phân tích tĩnh hình thức (Ruff / Bandit AST) và suy luận ngữ cảnh sâu của mô hình ngôn ngữ lớn. "
        "Hệ thống được thiết kế theo kiến trúc hướng sự kiện bất đồng bộ, sử dụng cơ chế bảo mật chữ ký HMAC-SHA256, kiểm soát trùng lặp phân phối (delivery idempotency), "
        "và hàng đợi bền vững trên nền tảng SQLite chế độ Write-Ahead Logging (WAL) với cơ chế Worker Lease, Heartbeat và Claim-Token Fencing "
        "nhằm chống tranh chấp tài nguyên và đảm bảo khả năng phục hồi sau sự cố (crash-safe recovery)."
    )
    add_paragraph_styled(
        doc,
        "Để đánh giá hiệu năng một cách khoa học, nghiên cứu xây dựng bộ dữ liệu đối chuẩn Benchmark gồm 100 ca thử nghiệm nghiêm ngặt "
        "(50 ca chứa lỗi bảo mật với 55 ground-truth defects và 50 ca mã nguồn sạch đối chứng) và tiến hành so sánh đối đầu giữa 4 cấu hình: "
        "Cấu hình A (Phân tích tĩnh hình thức), Cấu hình B (LLM suy luận trực tiếp), Cấu hình C (Phân tích tĩnh kết hợp LLM sàng lọc/triage), "
        "và Cấu hình D (Kiến trúc Hybrid đa ngữ cảnh kèm context kho mã nguồn). Kết quả thực nghiệm chính thức trên 400 lượt đánh giá (Run ID: eval-run-d0372ce4) "
        "chứng minh rằng: Cấu hình C đạt độ bao phủ lỗi cao nhất (Recall 63.64%), trong khi Cấu hình D đạt sự cân bằng tối ưu vượt trội "
        "với độ chính xác cơ học Naive Precision đạt 52.31% (Adjusted Precision 75.56%), điểm F1 đạt 56.67% (Adjusted F1 68.00%), "
        "và cắt giảm số lượng báo động giả xuống chỉ còn 31 cảnh báo (so với 150 của Cấu hình C và 137 của Cấu hình A). "
        "Toàn bộ quy trình rà soát được kiểm chứng End-to-End thành công trên Pull Request thực tế của GitHub với tổng chi phí suy luận "
        "cho 100 ca chỉ hết 3.78 USD, khẳng định tính khả thi và tiềm năng ứng dụng thực tiễn cao trong các đường ống CI/CD doanh nghiệp."
    )

    p_kw = doc.add_paragraph()
    p_kw.paragraph_format.space_before = Pt(10)
    r = p_kw.add_run("Từ khóa: ")
    r.font.name = "Times New Roman"
    r.font.size = Pt(12)
    r.font.bold = True
    r2 = p_kw.add_run("Phát hiện lỗ hổng bảo mật, Phân tích tĩnh (SAST), Mô hình Ngôn ngữ Lớn (LLM), Kiến trúc Hybrid, GitHub Webhook, Hàng đợi bền vững (Durable Queue), SQLite WAL, Benchmark đối chuẩn.")
    r2.font.name = "Times New Roman"
    r2.font.size = Pt(12)
    r2.font.italic = True

    doc.add_page_break()

    # =========================================================================
    # 4. ABSTRACT (ENGLISH)
    # =========================================================================
    add_heading_1(doc, "ABSTRACT")

    add_paragraph_styled(
        doc,
        "In modern DevSecOps lifecycles, automated security code review at the Pull Request (PR) stage is pivotal "
        "to prevent software vulnerabilities from reaching production environments. However, traditional Static Application Security Testing (SAST) "
        "tools relying on Abstract Syntax Tree (AST) pattern matching frequently suffer from prohibitive False Positive Rates, "
        "inducing developer alert fatigue and workflow friction. Conversely, naive adoption of standalone Large Language Models (LLMs) "
        "faces substantial inference costs, non-deterministic outputs, and hallucination vulnerabilities."
    )
    add_paragraph_styled(
        doc,
        "This project, entitled 'AI Code Auditor', designs and implements an enterprise-grade automated code security auditing pipeline "
        "integrated with GitHub Pull Requests that synthesizes formal AST static analysis (Ruff/Bandit) with the deep semantic reasoning of LLMs. "
        "The architecture features an asynchronous event-driven core secured via HMAC-SHA256 constant-time verification, delivery idempotency, "
        "and a durable job queue backed by SQLite in Write-Ahead Logging (WAL) mode. The queue guarantees fault tolerance and data integrity "
        "using atomic worker leases, periodic heartbeats, and claim-token fencing to eliminate race conditions and enable crash-safe recovery."
    )
    add_paragraph_styled(
        doc,
        "To empirically validate system performance, a canonical 100-case benchmark manifest was constructed—comprising 50 defective cases "
        "annotated with 55 ground-truth vulnerabilities and 50 clean control pull requests. Four distinct evaluation configurations were benchmarked across 400 evaluations: "
        "Configuration A (Deterministic Static Baseline), Configuration B (Direct LLM Code Review), Configuration C (Static Findings with LLM Triage), "
        "and Configuration D (Contextual Hybrid Review with Cross-File Repository Excerpts). Official experimental findings (Run ID: eval-run-d0372ce4) "
        "demonstrate that Configuration C attains peak Recall (63.64%), while Configuration D delivers the superior production trade-off—achieving "
        "52.31% Naive Precision (75.56% Adjusted Precision), 56.67% Naive F1-score (68.00% Adjusted F1), and drastically minimizing false positive alerts "
        "to 31 findings (compared to 150 in Configuration C and 137 in Configuration A). The entire pipeline was validated end-to-end against live GitHub Pull Requests, "
        "incurring a modest inference expenditure of $3.78 USD for the full benchmark, establishing its scientific rigor and industrial applicability."
    )

    p_kw_en = doc.add_paragraph()
    p_kw_en.paragraph_format.space_before = Pt(10)
    r = p_kw_en.add_run("Keywords: ")
    r.font.name = "Times New Roman"
    r.font.size = Pt(12)
    r.font.bold = True
    r2 = p_kw_en.add_run("Vulnerability Detection, Static Application Security Testing (SAST), Large Language Models (LLM), Hybrid Architecture, GitHub Webhook, Durable Queue, SQLite WAL, Empirical Benchmark.")
    r2.font.name = "Times New Roman"
    r2.font.size = Pt(12)
    r2.font.italic = True

    doc.add_page_break()

    # =========================================================================
    # 5. MỤC LỤC TỔNG QUAN (TABLE OF CONTENTS)
    # =========================================================================
    add_heading_1(doc, "MỤC LỤC")

    toc_items = [
        ("LỜI CẢM ƠN", "ii"),
        ("TÓM TẮT ĐỀ TÀI", "iii"),
        ("ABSTRACT", "iv"),
        ("DANH MỤC TỪ VIẾT TẮT VÀ THUẬT NGỮ", "vii"),
        ("DANH MỤC BẢNG BIỂU", "viii"),
        ("DANH MỤC HÌNH ẢNH", "ix"),
        ("Chương 1. TỔNG QUAN ĐỀ TÀI", "1"),
        ("  1.1. Động lực nghiên cứu và Lý do chọn đề tài", "1"),
        ("  1.2. Khảo sát hiện trạng và Các công trình liên quan", "3"),
        ("  1.3. Đối tượng và Phạm vi nghiên cứu", "5"),
        ("  1.4. Mục tiêu đề tài", "6"),
        ("  1.5. Phương pháp nghiên cứu và phát triển", "8"),
        ("  1.6. Bố cục báo cáo", "9"),
        ("Chương 2. CƠ SỞ LÝ THUYẾT", "11"),
        ("  2.1. Phân tích an toàn ứng dụng tĩnh (SAST & AST)", "11"),
        ("  2.2. Hệ thống phân loại lỗ hổng bảo mật chuẩn hóa (CWE / OWASP)", "14"),
        ("  2.3. Mô hình Ngôn ngữ Lớn (LLMs) trong Phân tích An toàn Mã nguồn", "17"),
        ("  2.4. Phân tích mã nguồn dựa trên Pull Request và Git Diff", "22"),
        ("  2.5. Bảo mật Webhook và Hàng đợi xử lý bền vững (Durable Queue)", "24"),
        ("  2.6. Phương pháp luận đo lường và đánh giá chuẩn (Evaluation Metrics)", "28"),
        ("Chương 3. PHÂN TÍCH YÊU CẦU VÀ THIẾT KẾ HỆ THỐNG", "33"),
        ("  3.1. Phân tích yêu cầu hệ thống", "33"),
        ("  3.2. Mô hình hóa ca sử dụng (Use Case Modeling)", "36"),
        ("  3.3. Thiết kế kiến trúc hệ thống (System Architecture)", "42"),
        ("  3.4. Thiết kế các luồng xử lý và tuần tự (Sequence Diagrams)", "47"),
        ("  3.5. Thiết kế máy trạng thái và cơ chế chống xung đột (Statechart & Fencing)", "51"),
        ("  3.6. Thiết kế Cơ sở dữ liệu (Database Schema)", "55"),
        ("Chương 4. TRIỂN KHAI HỆ THỐNG", "60"),
        ("  4.1. Kiến trúc phân tách 4 cấu hình thực nghiệm (A, B, C, D)", "60"),
        ("  4.2. Triển khai đường ống phân tích tĩnh và tiền xử lý mã nguồn", "63"),
        ("  4.3. Tích hợp cổng LLM và Kiểm soát ngân sách (Budget Guard & Unit Store)", "66"),
        ("  4.4. Xây dựng dịch vụ Backend FastAPI và Webhook Intake", "71"),
        ("  4.5. Triển khai Hàng đợi bền vững và Worker phân tán", "75"),
        ("  4.6. Bộ điều phối không gian làm việc Git (GitWorkspaceProvider)", "79"),
        ("  4.7. Hệ thống xuất bản phản hồi GitHub PR (Feedback Reporter)", "83"),
        ("Chương 5. THỰC NGHIỆM VÀ ĐÁNH GIÁ KẾT QUẢ", "87"),
        ("  5.1. Xây dựng bộ dữ liệu chuẩn (Benchmark Manifest)", "87"),
        ("  5.2. Phương pháp luận đối sánh và quy tắc chấm điểm", "91"),
        ("  5.3. Quy trình thực nghiệm 400 ca đánh giá", "94"),
        ("  5.4. Kết quả thực nghiệm chi tiết và Phân tích đối sánh 4 cấu hình", "97"),
        ("  5.5. Phân tích sâu về các chỉ số và hiện tượng kỹ thuật", "102"),
        ("  5.6. Phân tích chi phí tài chính và thời gian thực thi", "107"),
        ("  5.7. Thực nghiệm kiểm chứng End-to-End trên GitHub Pull Request thực tế", "111"),
        ("  5.8. Hạn chế và Nguy cơ ảnh hưởng tính hợp lệ (Threats to Validity)", "116"),
        ("Chương 6. KẾT LUẬN VÀ HƯỚNG PHÁT TRIỂN", "119"),
        ("  6.1. Đánh giá kết quả đạt được so với mục tiêu đề ra", "119"),
        ("  6.2. Ưu điểm và Hạn chế của hệ thống", "121"),
        ("  6.3. Hướng phát triển trong tương lai", "123"),
        ("TÀI LIỆU THAM KHẢO", "126"),
        ("PHỤ LỤC", "130"),
    ]

    tbl_toc = doc.add_table(rows=len(toc_items), cols=2)
    tbl_toc.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_borders(tbl_toc, color="FFFFFF") # Borderless look

    for idx, (title, page_str) in enumerate(toc_items):
        cell_l = tbl_toc.cell(idx, 0)
        cell_r = tbl_toc.cell(idx, 1)
        cell_l.width = Cm(14.0)
        cell_r.width = Cm(2.0)
        set_cell_margins(cell_l, top=40, bottom=40, left=50, right=50)
        set_cell_margins(cell_r, top=40, bottom=40, left=50, right=50)

        p_l = cell_l.paragraphs[0]
        p_l.paragraph_format.line_spacing = 1.15
        p_l.paragraph_format.space_after = Pt(2)
        r = p_l.add_run(title)
        r.font.name = "Times New Roman"
        r.font.size = Pt(11)
        if title.startswith("Chương") or title in ("LỜI CẢM ƠN", "TÓM TẮT ĐỀ TÀI", "ABSTRACT", "TÀI LIỆU THAM KHẢO", "PHỤ LỤC"):
            r.font.bold = True

        p_r = cell_r.paragraphs[0]
        p_r.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        p_r.paragraph_format.space_after = Pt(2)
        r_p = p_r.add_run(page_str)
        r_p.font.name = "Times New Roman"
        r_p.font.size = Pt(11)
        if title.startswith("Chương"):
            r_p.font.bold = True

    doc.add_page_break()

    # =========================================================================
    # 6. DANH MỤC TỪ VIẾT TẮT VÀ THUẬT NGỮ
    # =========================================================================
    add_heading_1(doc, "DANH MỤC TỪ VIẾT TẮT VÀ THUẬT NGỮ")

    abbreviations = [
        ("API", "Application Programming Interface", "Giao diện lập trình ứng dụng"),
        ("AST", "Abstract Syntax Tree", "Cây cú pháp trừu tượng"),
        ("BPE", "Byte-Pair Encoding", "Thuật toán mã hóa phân tách token theo cặp byte"),
        ("CI/CD", "Continuous Integration / Continuous Deployment", "Tích hợp liên tục / Triển khai liên tục"),
        ("CWE", "Common Weakness Enumeration", "Hệ thống phân loại định danh lỗi bảo mật chuẩn hóa"),
        ("DevSecOps", "Development - Security - Operations", "Quy trình phát triển tích hợp an ninh và vận hành"),
        ("ERD", "Entity-Relationship Diagram", "Sơ đồ thực thể liên kết cơ sở dữ liệu"),
        ("FN", "False Negative", "Báo động sót (Lỗ hổng có thực nhưng không được phát hiện)"),
        ("FP", "False Positive", "Báo động giả (Cảnh báo an toàn sai trên dòng mã vô hại)"),
        ("FPR", "False Positive Rate", "Tỷ lệ cảnh báo giả (Đặc biệt trên nhóm đối chứng sạch)"),
        ("GT", "Ground Truth", "Tập dữ liệu chân lý chuẩn đã được kiểm chứng và gán nhãn"),
        ("HMAC", "Hash-based Message Authentication Code", "Mã xác thực thông điệp dựa trên hàm băm mật mã"),
        ("JSON", "JavaScript Object Notation", "Định dạng trao đổi dữ liệu có cấu trúc dạng văn bản"),
        ("LLM", "Large Language Model", "Mô hình ngôn ngữ lớn (trí tuệ nhân tạo tạo sinh)"),
        ("NFR", "Non-Functional Requirement", "Yêu cầu phi chức năng"),
        ("OWASP", "Open Worldwide Application Security Project", "Dự án an ninh ứng dụng web mở toàn cầu"),
        ("PR", "Pull Request", "Yêu cầu tích hợp nhánh mã nguồn trong hệ thống Git"),
        ("REST", "Representational State Transfer", "Kiểu kiến trúc thiết kế dịch vụ web hướng tài nguyên"),
        ("SAST", "Static Application Security Testing", "Kiểm thử an ninh ứng dụng theo phương pháp tĩnh"),
        ("SHA-256", "Secure Hash Algorithm 256-bit", "Thuật toán băm mật mã an toàn độ dài 256 bit"),
        ("TP", "True Positive", "Báo động đúng (Lỗ hổng có thực và được phát hiện chính xác)"),
        ("WAL", "Write-Ahead Logging", "Cơ chế ghi nhật ký trước khi ghi dữ liệu của hệ quản trị CSDL"),
    ]

    tbl_abbr = doc.add_table(rows=len(abbreviations) + 1, cols=3)
    tbl_abbr.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_borders(tbl_abbr)

    headers = ["Ký hiệu viết tắt", "Thuật ngữ tiếng Anh (Đầy đủ)", "Ý nghĩa tiếng Việt"]
    for i, h in enumerate(headers):
        cell = tbl_abbr.cell(0, i)
        set_cell_background(cell, "F1F5F9")
        set_cell_margins(cell, top=100, bottom=100, left=120, right=120)
        p = cell.paragraphs[0]
        p.paragraph_format.space_after = Pt(2)
        r = p.add_run(h)
        r.font.name = "Times New Roman"
        r.font.size = Pt(11)
        r.font.bold = True

    for row_idx, (abbr, en, vi) in enumerate(abbreviations, start=1):
        c0 = tbl_abbr.cell(row_idx, 0)
        c1 = tbl_abbr.cell(row_idx, 1)
        c2 = tbl_abbr.cell(row_idx, 2)
        c0.width = Cm(2.5)
        c1.width = Cm(6.5)
        c2.width = Cm(7.0)
        set_cell_margins(c0, top=60, bottom=60, left=100, right=100)
        set_cell_margins(c1, top=60, bottom=60, left=100, right=100)
        set_cell_margins(c2, top=60, bottom=60, left=100, right=100)

        p = c0.paragraphs[0]
        p.paragraph_format.space_after = Pt(2)
        r = p.add_run(abbr)
        r.font.name = "Times New Roman"
        r.font.size = Pt(10.5)
        r.font.bold = True

        p = c1.paragraphs[0]
        p.paragraph_format.space_after = Pt(2)
        r = p.add_run(en)
        r.font.name = "Times New Roman"
        r.font.size = Pt(10.5)

        p = c2.paragraphs[0]
        p.paragraph_format.space_after = Pt(2)
        r = p.add_run(vi)
        r.font.name = "Times New Roman"
        r.font.size = Pt(10.5)

    doc.add_page_break()

    # =========================================================================
    # 7. DANH MỤC HÌNH ẢNH VÀ BẢNG BIỂU
    # =========================================================================
    add_heading_1(doc, "DANH MỤC HÌNH ẢNH")

    figures_list = [
        ("Hình 3.1", "Kiến trúc tổng thể hệ thống AI Code Auditor", "43"),
        ("Hình 3.2", "Kiến trúc bộ đánh giá đối chuẩn Benchmark đa cấu hình (A, B, C, D)", "45"),
        ("Hình 3.3", "Sơ đồ tuần tự tiếp nhận Webhook, xử lý bất đồng bộ và phản hồi PR", "48"),
        ("Hình 3.4", "Sơ đồ máy trạng thái vòng đời tác vụ kiểm toán (Durable Queue State Machine)", "52"),
        ("Hình 3.5", "Quy trình thực nghiệm và kiểm chuẩn Benchmark 100 ca", "95"),
        ("Hình 3.6", "Sơ đồ triển khai và kiến trúc thành phần hệ thống AI Code Auditor", "58"),
        ("Hình 5.1", "So sánh Precision, Recall và F1-Score cơ học giữa 4 cấu hình", "98"),
        ("Hình 5.2", "Phân rã phát hiện: True Positives, Confirmed FP và Unadjudicated Predictions", "100"),
        ("Hình 5.3", "Tỷ lệ báo động giả trên nhóm đối chứng sạch (Clean Control FPR - 50 ca)", "101"),
        ("Hình 5.4", "So sánh chi phí suy luận và tổng thời gian rà soát trên 100 ca", "108"),
        ("Hình 5.5", "Không gian đánh đổi giữa Recall và Naive Precision (Bubble Chart)", "105"),
        ("Hình 5.6", "Minh chứng nhận xét tự động được xuất bản trên GitHub Pull Request #1", "113"),
    ]

    for fig_id, fig_title, fig_page in figures_list:
        p = doc.add_paragraph()
        p.paragraph_format.line_spacing = 1.2
        p.paragraph_format.space_after = Pt(4)
        r_id = p.add_run(f"{fig_id}: ")
        r_id.font.name = "Times New Roman"
        r_id.font.size = Pt(11)
        r_id.font.bold = True
        r_title = p.add_run(fig_title)
        r_title.font.name = "Times New Roman"
        r_title.font.size = Pt(11)

        # Leader dots
        r_dots = p.add_run(f" {' .' * 35} {fig_page}")
        r_dots.font.name = "Times New Roman"
        r_dots.font.size = Pt(10)
        r_dots.font.color.rgb = RGBColor(0x88, 0x88, 0x88)

    doc.add_paragraph().paragraph_format.space_after = Pt(15)
    add_heading_1(doc, "DANH MỤC BẢNG BIỂU")

    tables_list = [
        ("Bảng 2.1", "Các phân loại lỗ hổng bảo mật CWE phổ biến được khảo sát trong nghiên cứu", "15"),
        ("Bảng 3.1", "Bảng quy ước phân loại Severity và Confidence theo chuẩn SARIF", "35"),
        ("Bảng 3.2", "Cấu trúc dữ liệu lược đồ bảng audits trong SQLite WAL", "56"),
        ("Bảng 3.3", "Cấu trúc dữ liệu lược đồ bảng findings trong SQLite WAL", "57"),
        ("Bảng 4.1", "Bảng tham số kỹ thuật đóng băng của 4 Cấu hình A, B, C, D", "62"),
        ("Bảng 4.2", "Đặc tả các trạng thái trong Sổ cái Ngân sách Budget Ledger", "69"),
        ("Bảng 5.1", "Bảng tổng hợp kết quả đối chuẩn thực nghiệm 4 cấu hình trên 100 ca", "97"),
        ("Bảng 5.2", "So sánh giữa chỉ số cơ học Naive và chỉ số hiệu chỉnh Adjusted", "103"),
        ("Bảng 5.3", "Bảng phân tích chi phí suy luận và đối soát sổ cái ngân sách", "107"),
        ("Bảng 5.4", "Minh chứng kiểm chứng End-to-End các giai đoạn trên GitHub Pull Request #1", "112"),
    ]

    for tbl_id, tbl_title, tbl_page in tables_list:
        p = doc.add_paragraph()
        p.paragraph_format.line_spacing = 1.2
        p.paragraph_format.space_after = Pt(4)
        r_id = p.add_run(f"{tbl_id}: ")
        r_id.font.name = "Times New Roman"
        r_id.font.size = Pt(11)
        r_id.font.bold = True
        r_title = p.add_run(tbl_title)
        r_title.font.name = "Times New Roman"
        r_title.font.size = Pt(11)

        r_dots = p.add_run(f" {' .' * 35} {tbl_page}")
        r_dots.font.name = "Times New Roman"
        r_dots.font.size = Pt(10)
        r_dots.font.color.rgb = RGBColor(0x88, 0x88, 0x88)

    doc.add_page_break()
    print("Front matter generated successfully.")

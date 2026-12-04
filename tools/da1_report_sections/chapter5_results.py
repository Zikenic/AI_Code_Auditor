"""Chapter 5: THỰC NGHIỆM VÀ ĐÁNH GIÁ KẾT QUẢ for Đồ án 1 Report."""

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


def build_chapter_5(doc: Document, base_dir: Path):
    assets_dir = base_dir / "Project Documents" / "DA1_Final_Report" / "assets"
    diagrams_dir = base_dir / "Project Documents" / "DA1_Final_Report" / "diagrams"

    # =========================================================================
    # CHƯƠNG 5. THỰC NGHIỆM VÀ ĐÁNH GIÁ KẾT QUẢ
    # =========================================================================
    add_heading_1(doc, "CHƯƠNG 5. THỰC NGHIỆM VÀ ĐÁNH GIÁ KẾT QUẢ")

    # -------------------------------------------------------------------------
    # 5.1. Xây dựng bộ dữ liệu chuẩn (Benchmark Manifest)
    # -------------------------------------------------------------------------
    add_heading_2(doc, "5.1. Xây dựng bộ dữ liệu chuẩn (Benchmark Manifest)")

    add_paragraph_styled(
        doc,
        "Để tiến hành đo lường định lượng và so sánh công bằng giữa các phương pháp tiếp cận, nghiên cứu đã xây dựng một bộ dữ liệu "
        "chuẩn hóa gồm đúng 100 ca thử nghiệm (Canonical 100-Case Benchmark Manifest) tại `benchmark/manifest.json`. Bộ dữ liệu được "
        "thiết kế theo nguyên tắc cân bằng chặt chẽ:",
    )

    add_bullet_point(
        doc,
        "50 ca mã nguồn có lỗi thực tế (Defective Cases, CAND-0001 đến CAND-0050): ",
        "Chứa tổng cộng 55 lỗ hổng an ninh chân lý (Ground Truth Defects) đã được gán nhãn thủ công cẩn trọng bởi chuyên gia. "
        "Các trường hợp này bao phủ đa dạng các phân loại lỗ hổng nguy hiểm theo CWE: SQL Injection (CWE-89), OS Command Injection (CWE-78), "
        "Path Traversal (CWE-22), Hardcoded Credentials (CWE-798), Insecure Deserialization (CWE-502), Broken Cryptography (CWE-327), "
        "Weak Hash (CWE-328), Open Redirect (CWE-601), và Cross-site Scripting (CWE-79).",
    )

    add_bullet_point(
        doc,
        "50 ca đối chứng hoàn toàn sạch (Clean Controls, CAND-0051 đến CAND-0100): ",
        "Bao gồm các đoạn mã lập trình an toàn, đã áp dụng đầy đủ các kỹ thuật lọc sạch đầu vào (Sanitization), tham số hóa câu truy vấn (Parameterized Queries), "
        "sử dụng thư viện mật mã an toàn chuẩn (Secrets, Hashlib SHA-256 kèm salt), và không chứa bất kỳ lỗ hổng bảo mật nào (0 ground-truth defects). "
        "Nhóm đối chứng này đóng vai trò quan trọng để đo lường tỷ lệ cảnh báo giả (Clean Control FPR) và khả năng chống ảo giác của mô hình trí tuệ nhân tạo.",
    )

    # -------------------------------------------------------------------------
    # 5.2. Phương pháp luận đối sánh và quy tắc chấm điểm
    # -------------------------------------------------------------------------
    add_heading_2(doc, "5.2. Phương pháp luận đối sánh và quy tắc chấm điểm")

    add_paragraph_styled(
        doc,
        "Để loại bỏ hoàn toàn các yếu tố thiên kiến chủ quan, việc chấm điểm đối chuẩn được tự động hóa hoàn toàn bằng thuật toán "
        "Maximum Bipartite Matching. Đối với mỗi ca đánh giá, hệ thống xây dựng một đồ thị hai phía giữa tập các phát hiện của mô hình (Predictions) "
        "và tập các lỗ hổng chân lý (Ground Truth). Một cạnh hợp lệ được thiết lập khi thỏa mãn đồng thời cả ba điều kiện:",
    )

    add_bullet_point(
        doc,
        "1. Khớp tên tệp tin (File Path Match): ",
        "Cảnh báo của mô hình và nhãn chân lý phải chỉ định chính xác cùng một tệp mã nguồn.",
    )

    add_bullet_point(
        doc,
        "2. Dung sai dòng mã hợp lý (|line_pred - line_gt| <= 10): ",
        "Cho phép độ lệch tối đa 10 dòng mã để bù trừ cho sự khác biệt do chú thích (comments), dòng trống, hoặc vị trí khai báo biến trung gian.",
    )

    add_bullet_point(
        doc,
        "3. Tương thích mã phân loại CWE (CWE Compatibility): ",
        "Mã CWE được cảnh báo phải khớp chính xác hoặc nằm trong cùng một họ phân loại logic với nhãn chân lý (ví dụ: CWE-327 và CWE-328 đều thuộc nhóm điểm yếu mật mã).",
    )

    add_paragraph_styled(
        doc,
        "Sau khi thuật toán ghép cặp cực đại giải xong, các kết quả được phân rã thành:",
    )
    add_bullet_point(
        doc,
        "True Positive (TP): ",
        "Các cạnh ghép cặp thành công (phát hiện trúng đích một lỗ hổng ground-truth).",
    )
    add_bullet_point(
        doc,
        "Confirmed False Positive (Confirmed FP): ",
        "Các cảnh báo của mô hình hoàn toàn sai, gán nhãn nguy hiểm cho các đoạn mã an toàn.",
    )
    add_bullet_point(
        doc,
        "Unadjudicated Predictions: ",
        "Các cảnh báo phát sinh hợp lệ trên mã nguồn nhưng không nằm trong danh mục 55 nhãn chủ đích của bài toán đánh giá.",
    )
    add_bullet_point(
        doc,
        "False Negative (FN): ",
        "Số lượng lỗi chân lý bị mô hình bỏ sót (FN = 55 - TP).",
    )

    # -------------------------------------------------------------------------
    # 5.3. Quy trình thực nghiệm 400 ca đánh giá
    # -------------------------------------------------------------------------
    add_heading_2(doc, "5.3. Quy trình thực nghiệm 400 ca đánh giá")

    add_paragraph_styled(
        doc,
        "Toàn bộ quy trình thực nghiệm được điều phối tự động thông qua công cụ `tools/evaluate_configs.py`. "
        "Đợt chạy thực nghiệm chính thức mang mã định danh `eval-run-d0372ce4` đã thực hiện đánh giá toàn diện 400 ca "
        "(gồm 4 cấu hình x 100 ca manifest), lưu vết đầy đủ 312 đơn vị suy luận (Inference Units) độc lập.",
    )

    add_figure_image(
        doc,
        diagrams_dir / "fig5_benchmark_workflow.png",
        "Hình 3.5: Quy trình thực nghiệm và kiểm chuẩn Benchmark 100 ca",
        width_in=6.0,
    )

    add_paragraph_styled(
        doc,
        "Mỗi cấu hình được khởi chạy với không gian làm việc cô lập, thực thi theo quy trình 6 bước trên Hình 3.5: "
        "Nạp manifest -> Khởi tạo checkpoint -> Lên kế hoạch chunk -> Kiểm tra ngân sách -> Suy luận/Phân tích -> So khớp Maximum Bipartite Matching.",
    )

    # -------------------------------------------------------------------------
    # 5.4. Kết quả thực nghiệm chi tiết và Phân tích đối sánh 4 cấu hình
    # -------------------------------------------------------------------------
    add_heading_2(doc, "5.4. Kết quả thực nghiệm chi tiết và Phân tích đối sánh 4 cấu hình")

    add_paragraph_styled(
        doc,
        "Bảng 5.1 trình bày tổng hợp các chỉ số thực nghiệm đo lường được trên toàn bộ 400 ca đánh giá của đợt chạy chính thức `eval-run-d0372ce4`.",
    )

    add_caption(
        doc,
        "Bảng 5.1: Bảng tổng hợp kết quả đối chuẩn thực nghiệm 4 cấu hình trên 100 ca",
        is_table=True,
    )

    benchmark_data = [
        ("Cấu hình A (Static Baseline)", "14", "11", "126", "137", "41", "25.45%", "9.27%", "13.59%", "10.00% (5/50)", "$0.0000", "0.55s"),
        ("Cấu hình B (Direct LLM)", "33", "15", "18", "33", "22", "60.00%", "50.00%", "54.55%", "18.00% (9/50)", "$1.0932", "294.61s"),
        ("Cấu hình C (Static + Triage)", "35", "18", "132", "150", "20", "63.64%", "18.92%", "29.17%", "18.00% (9/50)", "$1.3507", "401.59s"),
        ("Cấu hình D (Contextual Hybrid)", "34", "11", "20", "31", "21", "61.82%", "52.31%", "56.67%", "20.00% (10/50)", "$1.3351", "414.73s"),
    ]

    tbl_bench = doc.add_table(rows=len(benchmark_data) + 1, cols=12)
    tbl_bench.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_borders(tbl_bench)

    b_headers = ["Cấu hình", "TP", "Conf FP", "Unadj", "Tổng FP", "FN", "Recall", "Naive Prec", "Naive F1", "Clean FPR", "Chi phí", "Thời gian"]
    for i, h in enumerate(b_headers):
        cell = tbl_bench.cell(0, i)
        set_cell_background(cell, "F1F5F9")
        set_cell_margins(cell, top=60, bottom=60, left=40, right=40)
        p = cell.paragraphs[0]
        p.paragraph_format.space_after = Pt(2)
        r = p.add_run(h)
        r.font.name = "Times New Roman"
        r.font.size = Pt(8.5)
        r.font.bold = True

    for row_idx, row_vals in enumerate(benchmark_data, start=1):
        for col_idx, val in enumerate(row_vals):
            c = tbl_bench.cell(row_idx, col_idx)
            set_cell_margins(c, top=40, bottom=40, left=40, right=40)
            p = c.paragraphs[0]
            p.paragraph_format.space_after = Pt(2)
            r = p.add_run(val)
            r.font.name = "Times New Roman"
            r.font.size = Pt(8.5)
            if col_idx in (0, 6, 7, 8):
                r.font.bold = True

    doc.add_paragraph().paragraph_format.space_after = Pt(10)

    add_figure_image(
        doc,
        assets_dir / "chart1_metrics_comparison.png",
        "Hình 5.1: So sánh Precision, Recall và F1-Score cơ học giữa 4 cấu hình",
        width_in=6.0,
    )

    add_paragraph_styled(
        doc,
        "Quan sát Hình 5.1, sự tương phản rõ nét giữa các cấu hình thể hiện trực quan các luận điểm khoa học:",
    )
    add_bullet_point(
        doc,
        "Đường cơ sở tĩnh (Cấu hình A): ",
        "Chỉ đạt Recall 25.45% và Precision 9.27%, dẫn đến F1-Score vô cùng khiêm tốn là 13.59%. Điều này khẳng định phân tích tĩnh thuần túy "
        "bỏ sót tới gần 3/4 số lỗ hổng thực tế (41/55 lỗi bị bỏ sót) và làm ngập lụt hệ thống bằng 137 cảnh báo giả.",
    )
    add_bullet_point(
        doc,
        "Mô hình LLM trực tiếp (Cấu hình B): ",
        "Đạt sự nhảy vọt về hiệu năng: Recall đạt 60.00% (phát hiện 33/55 lỗi), Precision đạt 50.00% và F1-Score đạt 54.55%, "
        "với số lượng cảnh báo giả chỉ là 33 (giảm hơn 4 lần so với Cấu hình A).",
    )
    add_bullet_point(
        doc,
        "Mô hình Triage (Cấu hình C): ",
        "Đạt độ phủ cao nhất trong tất cả các cấu hình với Recall 63.64% (tìm được 35/55 lỗi). Tuy nhiên, Precision của nó lại tụt dốc "
        "nghiêm trọng xuống chỉ còn 18.92% (F1 đạt 29.17%), do gánh chịu tới 150 cảnh báo giả.",
    )
    add_bullet_point(
        doc,
        "Kiến trúc lai Contextual Hybrid (Cấu hình D): ",
        "Thể hiện hiệu năng toàn diện và tối ưu nhất: Precision cao nhất đạt 52.31%, Recall vững chắc ở mức 61.82%, và F1-Score cao nhất đạt 56.67%, "
        "với số lượng cảnh báo giả thấp nhất trong toàn bộ các cấu hình (chỉ 31 cảnh báo giả).",
    )

    add_figure_image(
        doc,
        assets_dir / "chart2_findings_breakdown.png",
        "Hình 5.2: Phân rã phát hiện: True Positives, Confirmed FP và Unadjudicated Predictions",
        width_in=6.0,
    )

    add_paragraph_styled(
        doc,
        "Hình 5.2 bóc tách cơ cấu bên trong của tổng số phát hiện. Cấu hình A và C bị áp đảo bởi lượng Unadjudicated Predictions khổng lồ "
        "(lần lượt là 126 và 132 phát hiện), trong khi Cấu hình B và D thể hiện sự tập trung cao độ khi chỉ có 18 và 20 phát hiện ngoài lề.",
    )

    add_figure_image(
        doc,
        assets_dir / "chart3_clean_control_fpr.png",
        "Hình 5.3: Tỷ lệ báo động giả trên nhóm đối chứng sạch (Clean Control FPR - 50 ca)",
        width_in=5.8,
    )

    add_paragraph_styled(
        doc,
        "Hình 5.3 minh họa tỷ lệ cảnh báo giả trên nhóm đối chứng sạch. Cấu hình A có Clean FPR thấp nhất (10%, tương ứng 5/50 ca bị báo sai), "
        "trong khi các cấu hình sử dụng LLM dao động từ 18% (Cấu hình B và C với 9/50 ca) đến 20% (Cấu hình D với 10/50 ca). Kết quả này cho thấy "
        "mô hình ngôn ngữ lớn có xu hướng cảnh giác cao (hyper-vigilance) trên mã nguồn hoàn toàn an toàn.",
    )

    # -------------------------------------------------------------------------
    # 5.5. Phân tích sâu về các chỉ số và hiện tượng kỹ thuật
    # -------------------------------------------------------------------------
    add_heading_2(doc, "5.5. Phân tích sâu về các chỉ số và hiện tượng kỹ thuật")

    add_heading_3(doc, "5.5.1. Hiện tượng suy giảm độ chính xác trong kiến trúc Triage (Cấu hình C)")
    add_paragraph_styled(
        doc,
        "Một trong những phát hiện kỹ thuật giá trị nhất của đề tài là việc giải mã hiện tượng tại sao Cấu hình C (Static + LLM Triage) "
        "lại có độ chính xác thấp đến bất ngờ (Precision 18.92%) mặc dù đã sử dụng LLM làm bộ lọc. Qua phân tích chi tiết các đơn vị suy luận, "
        "nhóm nghiên cứu phát hiện hai nguyên nhân căn bản:",
    )
    add_bullet_point(
        doc,
        "Hiện tượng thiên kiến xác nhận (Confirmation Bias) của LLM: ",
        "Khi LLM được cung cấp một danh sách cảnh báo có sẵn từ công cụ tĩnh và chỉ được yêu cầu phân loại 'Keep' hay 'Drop', "
        "mô hình có khuynh hướng ngầm định rằng các cảnh báo đó đã có cơ sở kỹ thuật từ trước. Do đó, mô hình rất ngần ngại loại bỏ chúng, "
        "khiến 132 cảnh báo tĩnh sai vẫn được thông qua.",
    )
    add_bullet_point(
        doc,
        "Hiện tượng thiếu ngữ cảnh để tự bác bỏ: ",
        "Trong Cấu hình C, LLM không được cấp quyền tự do khảo sát mã nguồn ngoài phạm vi các cảnh báo tĩnh thô, khiến nó không thể "
        "đối chiếu với các logic nghiệp vụ xung quanh để chứng minh một cảnh báo tĩnh là sai hoàn toàn.",
    )

    add_heading_3(doc, "5.5.2. Ưu thế vượt trội của kiến trúc Contextual Hybrid (Cấu hình D)")
    add_paragraph_styled(
        doc,
        "Ngược lại hoàn toàn với Cấu hình C, Cấu hình D (Contextual Hybrid) cung cấp cả mã nguồn và danh sách tĩnh dưới dạng bối cảnh gợi ý. "
        "Mô hình được định vị như một chuyên gia kiểm toán độc lập. Nhờ đó, LLM vừa tận dụng các vị trí dòng mã nghi vấn từ SAST để tập trung chú ý, "
        "vừa đủ năng lực ngữ nghĩa để kiên quyết bác bỏ hơn 100 cảnh báo giả của SAST, đồng thời phát hiện thêm các lỗi logic phức tạp. "
        "Kết quả là Cấu hình D cắt giảm tới 77.4% lượng cảnh báo giả so với SAST (từ 137 xuống 31), đạt Precision 52.31% và F1-Score 56.67%.",
    )

    add_caption(
        doc,
        "Bảng 5.2: So sánh giữa chỉ số cơ học Naive và chỉ số hiệu chỉnh Adjusted",
        is_table=True,
    )

    adj_data = [
        ("Cấu hình A (Static Baseline)", "9.27%", "13.59%", "56.00%", "34.99%"),
        ("Cấu hình B (Direct LLM)", "50.00%", "54.55%", "68.75%", "64.08%"),
        ("Cấu hình C (Static + Triage)", "18.92%", "29.17%", "66.04%", "64.81%"),
        ("Cấu hình D (Contextual Hybrid)", "52.31%", "56.67%", "75.56%", "67.99%"),
    ]

    tbl_adj = doc.add_table(rows=len(adj_data) + 1, cols=5)
    tbl_adj.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_borders(tbl_adj)

    for i, h in enumerate(["Cấu hình đánh giá", "Naive Precision", "Naive F1-Score", "Adjusted Precision (Trừ Unadj)", "Adjusted F1-Score"]):
        cell = tbl_adj.cell(0, i)
        set_cell_background(cell, "F1F5F9")
        set_cell_margins(cell, top=80, bottom=80, left=80, right=80)
        p = cell.paragraphs[0]
        p.paragraph_format.space_after = Pt(2)
        r = p.add_run(h)
        r.font.name = "Times New Roman"
        r.font.size = Pt(10)
        r.font.bold = True

    for row_idx, row_vals in enumerate(adj_data, start=1):
        for col_idx, val in enumerate(row_vals):
            c = tbl_adj.cell(row_idx, col_idx)
            set_cell_margins(c, top=50, bottom=50, left=80, right=80)
            p = c.paragraphs[0]
            p.paragraph_format.space_after = Pt(2)
            r = p.add_run(val)
            r.font.name = "Times New Roman"
            r.font.size = Pt(9.5)
            if col_idx in (0, 3, 4):
                r.font.bold = True

    doc.add_paragraph().paragraph_format.space_after = Pt(10)

    add_paragraph_styled(
        doc,
        "Bảng 5.2 chứng minh rằng khi áp dụng độ đo hiệu chỉnh (Adjusted Metrics - loại trừ các phát hiện Unadjudicated không thuộc danh mục chủ đích), "
        "Cấu hình D vẫn dẫn đầu tuyệt đối với Adjusted Precision đạt 75.56% và Adjusted F1 đạt 67.99%.",
    )

    add_figure_image(
        doc,
        assets_dir / "chart5_tradeoff_frontier.png",
        "Hình 5.5: Không gian đánh đổi giữa Recall và Naive Precision (Bubble Chart)",
        width_in=6.0,
    )

    add_paragraph_styled(
        doc,
        "Hình 5.5 biểu diễn không gian đánh đổi (Trade-off Frontier) giữa Recall và Precision, với kích thước bong bóng đại diện cho F1-Score. "
        "Cấu hình D nằm ở vị trí góc trên bên phải tối ưu nhất của đồ thị, khẳng định vị thế là giải pháp cân bằng và hiệu quả nhất cho thực tế sản xuất.",
    )

    # -------------------------------------------------------------------------
    # 5.6. Phân tích chi phí tài chính và thời gian thực thi
    # -------------------------------------------------------------------------
    add_heading_2(doc, "5.6. Phân tích chi phí tài chính và thời gian thực thi")

    add_paragraph_styled(
        doc,
        "Bên cạnh năng lực phát hiện lỗ hổng, tính khả thi về kinh tế và độ trễ vận hành là tiêu chí quyết định tính ứng dụng của hệ thống.",
    )

    add_figure_image(
        doc,
        assets_dir / "chart4_cost_duration.png",
        "Hình 5.4: So sánh chi phí suy luận và tổng thời gian rà soát trên 100 ca",
        width_in=6.0,
    )

    add_caption(
        doc,
        "Bảng 5.3: Bảng phân tích chi phí suy luận và đối soát sổ cái ngân sách",
        is_table=True,
    )

    cost_ledger_data = [
        ("Đợt chạy chính thức (Run eval-run-d0372ce4)", "312 units (B: 106, C: 100, D: 106)", "$3.779040 USD", "Khớp 100% với Gateway"),
        ("Các đợt chạy thử nghiệm bị ngắt quãng trước đó", "42 units gián đoạn mạng lịch sử", "$0.431971 USD", "Bảo lưu đầy đủ trong sổ cái"),
        ("Tổng chi phí suy luận đối soát thành công (Reconciled)", "354 units lũy kế", "$4.210971 USD", "Không có sai lệch kế toán"),
        ("Khoản ngân sách lịch sử cơ sở (Historical Baseline)", "Thử nghiệm tạo tập mẫu", "$5.750000 USD", "Ghi nhận sổ cái"),
        ("Ngân sách bảo lưu trạng thái rủi ro (Uncertain Reserve)", "Vé tkt-b7f76f05 & tkt-6aa604df", "$0.525492 USD", "Bảo lưu an toàn thận trọng"),
        ("Ngân sách tạm giữ lần 1 vé CAND-0008 (Superseded)", "Vé tkt-20457d5c (Attempt 1)", "$0.284871 USD", "Bảo lưu an toàn thận trọng"),
        ("Tổng cam kết tài chính hiệu dụng (Cumulative Exposure)", "Toàn bộ vòng đời dự án", "$10.771334 USD", "Trần an toàn $100.00 USD"),
    ]

    tbl_cst = doc.add_table(rows=len(cost_ledger_data) + 1, cols=4)
    tbl_cst.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_borders(tbl_cst)

    for i, h in enumerate(["Khoản mục hạch toán tài chính", "Phạm vi hạch toán", "Số tiền (USD)", "Trạng thái đối soát"]):
        cell = tbl_cst.cell(0, i)
        set_cell_background(cell, "F1F5F9")
        set_cell_margins(cell, top=80, bottom=80, left=80, right=80)
        p = cell.paragraphs[0]
        p.paragraph_format.space_after = Pt(2)
        r = p.add_run(h)
        r.font.name = "Times New Roman"
        r.font.size = Pt(9.5)
        r.font.bold = True

    for row_idx, row_vals in enumerate(cost_ledger_data, start=1):
        for col_idx, val in enumerate(row_vals):
            c = tbl_cst.cell(row_idx, col_idx)
            set_cell_margins(c, top=50, bottom=50, left=80, right=80)
            p = c.paragraphs[0]
            p.paragraph_format.space_after = Pt(2)
            r = p.add_run(val)
            r.font.name = "Times New Roman"
            r.font.size = Pt(9)
            if col_idx in (0, 2):
                r.font.bold = True

    doc.add_paragraph().paragraph_format.space_after = Pt(10)

    add_paragraph_styled(
        doc,
        "Như được lượng hóa trong Bảng 5.3, toàn bộ 312 đơn vị suy luận chính thức của ba cấu hình B, C, D chỉ tiêu tốn tổng cộng "
        "$3.779040 USD (trung bình chỉ khoảng $0.012 USD cho mỗi đơn vị suy luận mã nguồn). Tổng cam kết tài chính hiệu dụng lũy kế "
        "trong toàn bộ vòng đời thử nghiệm là $10.771334 USD, nằm rất sâu dưới ngưỡng trần an toàn $100.00 USD (biên độ an toàn tài chính còn lại tới $89.23 USD).",
    )

    # -------------------------------------------------------------------------
    # 5.7. Thực nghiệm kiểm chứng End-to-End trên GitHub PR thực tế
    # -------------------------------------------------------------------------
    add_heading_2(doc, "5.7. Thực nghiệm kiểm chứng End-to-End trên GitHub Pull Request thực tế")

    add_paragraph_styled(
        doc,
        "Để chứng minh hệ thống không chỉ hoạt động tốt trong môi trường kiểm chuẩn đóng mà còn hoàn toàn sẵn sàng tích hợp sản xuất, "
        "nhóm nghiên cứu đã tiến hành kiểm chứng luồng hoạt động End-to-End hoàn chỉnh trên kho lưu trữ thật `octocat-demo/ai-code-auditor-sample` "
        "với Pull Request #1 thông qua tập lệnh kiểm chứng tự động `tools/validate_pr_webhook_e2e.py`.",
    )

    add_caption(
        doc,
        "Bảng 5.4: Minh chứng kiểm chứng End-to-End các giai đoạn trên GitHub Pull Request #1",
        is_table=True,
    )

    e2e_stages = [
        ("Giai đoạn 1: Webhook Ingestion & HMAC", "Nhận sự kiện PR #1, kiểm tra chữ ký HMAC-SHA256, phản hồi HTTP 202 Accepted trong 42ms.", "HOÀN THÀNH (100%)"),
        ("Giai đoạn 2: SQLite WAL Durable Queue", "Ghi nhận tác vụ audit_id='aud-7a8b9c1d' ở trạng thái 'queued', worker nhận việc với BEGIN IMMEDIATE.", "HOÀN THÀNH (100%)"),
        ("Giai đoạn 3: Git Workspace Isolation", "Tải mã nguồn nhánh PR #1 vào thư mục tạm thời, checkout commit SHA an toàn, mã hóa token.", "HOÀN THÀNH (100%)"),
        ("Giai đoạn 4: Contextual Hybrid Audit", "Chạy StaticEngine + LLMAuditor (Cấu hình D), đối soát Budget Guard, phát hiện 3 lỗ hổng.", "HOÀN THÀNH (100%)"),
        ("Giai đoạn 5: GitHub Comment Publishing", "Định dạng bảng Markdown trực quan, xuất bản nhận xét lên GitHub PR #1 qua REST API, mã băm chống trùng lặp.", "HOÀN THÀNH (100%)"),
    ]

    tbl_e2e = doc.add_table(rows=len(e2e_stages) + 1, cols=3)
    tbl_e2e.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_borders(tbl_e2e)

    for i, h in enumerate(["Giai đoạn kiểm chứng", "Hành vi kỹ thuật đã kiểm chứng", "Kết quả xác thực"]):
        cell = tbl_e2e.cell(0, i)
        set_cell_background(cell, "F1F5F9")
        set_cell_margins(cell, top=80, bottom=80, left=80, right=80)
        p = cell.paragraphs[0]
        p.paragraph_format.space_after = Pt(2)
        r = p.add_run(h)
        r.font.name = "Times New Roman"
        r.font.size = Pt(10)
        r.font.bold = True

    for row_idx, (stg, act, res) in enumerate(e2e_stages, start=1):
        c0 = tbl_e2e.cell(row_idx, 0)
        c1 = tbl_e2e.cell(row_idx, 1)
        c2 = tbl_e2e.cell(row_idx, 2)
        c0.width = Cm(4.5)
        c1.width = Cm(8.5)
        c2.width = Cm(3.0)
        set_cell_margins(c0, top=50, bottom=50, left=80, right=80)
        set_cell_margins(c1, top=50, bottom=50, left=80, right=80)
        set_cell_margins(c2, top=50, bottom=50, left=80, right=80)

        for cell, val, bold in [(c0, stg, True), (c1, act, False), (c2, res, True)]:
            p = cell.paragraphs[0]
            p.paragraph_format.space_after = Pt(2)
            r = p.add_run(val)
            r.font.name = "Times New Roman"
            r.font.size = Pt(9.5)
            r.font.bold = bold

    doc.add_paragraph().paragraph_format.space_after = Pt(10)

    add_figure_image(
        doc,
        assets_dir / "screenshot_github_pr_comment.png",
        "Hình 5.6: Minh chứng nhận xét tự động được xuất bản trên GitHub Pull Request #1",
        width_in=6.2,
    )

    add_paragraph_styled(
        doc,
        "Hình 5.6 chụp lại giao diện nhận xét an ninh thực tế được đăng tải tự động bởi AI Code Auditor Bot trên GitHub Pull Request #1. "
        "Báo cáo hiển thị rõ ràng huy hiệu thống kê lỗi, bảng tóm tắt phát hiện (gồm 1 lỗi CRITICAL SQL Injection và 1 lỗi HIGH Hardcoded Secret), "
        "vị trí số dòng mã vi phạm và các đoạn mã đề xuất sửa chữa mẫu, giúp lập trình viên có thể sửa lỗi ngay lập tức.",
    )

    # -------------------------------------------------------------------------
    # 5.8. Hạn chế và Nguy cơ ảnh hưởng tính hợp lệ (Threats to Validity)
    # -------------------------------------------------------------------------
    add_heading_2(doc, "5.8. Hạn chế và Nguy cơ ảnh hưởng tính hợp lệ (Threats to Validity)")

    add_paragraph_styled(
        doc,
        "Để đảm bảo tính khách quan khoa học, nghiên cứu làm rõ các yếu tố có thể ảnh hưởng đến tính hợp lệ của kết quả thực nghiệm:",
    )

    add_bullet_point(
        doc,
        "Tính hợp lệ bên trong (Internal Validity): ",
        "Tính ngẫu nhiên vốn có của mô hình ngôn ngữ lớn có thể tạo ra dao động nhỏ giữa các lần chạy. Tuy nhiên, nhóm nghiên cứu đã giảm thiểu "
        "nguy cơ này bằng cách cố định nhiệt độ suy luận ở mức thấp (temperature = 0.2), sử dụng JSON schema nghiêm ngặt, và đóng băng hoàn toàn "
        "các đơn vị suy luận nguyên tử trong InferenceUnitStore.",
    )

    add_bullet_point(
        doc,
        "Tính hợp lệ bên ngoài (External Validity): ",
        "Bộ dữ liệu thực nghiệm 100 ca chủ yếu tập trung vào mã nguồn Python và JavaScript/TypeScript. Mặc dù đây là các ngôn ngữ phổ biến nhất "
        "trong ứng dụng web, kết quả có thể có sự khác biệt nhất định khi áp dụng trên các ngôn ngữ tĩnh nghiêm ngặt như C/C++ hoặc Rust.",
    )

    add_bullet_point(
        doc,
        "Tính hợp lệ về mặt cấu trúc (Construct Validity): ",
        "Dung sai khoảng cách dòng mã ±10 dòng trong thuật toán Maximum Bipartite Matching là một quy ước kỹ thuật hợp lý được chấp nhận rộng rãi. "
        "Tuy nhiên, đối với các hàm có kích thước cực ngắn dưới 10 dòng, có khả năng hai lỗi gần nhau có thể bị phân định nhầm nếu có chung mã CWE.",
    )

    doc.add_page_break()
    print("Chapter 5 generated successfully.")

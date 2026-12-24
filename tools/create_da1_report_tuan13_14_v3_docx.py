"""Create v3 copy of the DA1 final report DOCX for Week 13-14.

Leaves both BaoCao_DoAn1_Bui_Van_Khai_Fixed.docx and
BaoCao_DoAn1_Bui_Van_Khai_Fixed_v2_Tuan13-14.docx untouched and writes:
  Project Documents/DA1_Final_Report/BaoCao_DoAn1_Bui_Van_Khai_Fixed_v3_Tuan13-14.docx

Updates applied vs. v2:
1. Appends version 1.1 (25/12/2026) row to the "PHIÊN BẢN BÁO CÁO" table (cloning row 3 XML formatting).
2. Inserts a cross-reference note in Chapter 5 right after the 4 configuration bullets pointing to
   Week 13-14 Appendix Section 6 (eval-run-e49ed31f) and explaining upstream model verbosity variance.
3. Expands the Appendix Section 6 comparison table to include Official 2026-11-14 alongside
   Luna Baseline 2026-12-01 and Enhanced 2026-12-25.
"""

from __future__ import annotations

import copy
import shutil
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.shared import Pt
from docx.text.paragraph import Paragraph

REPO_ROOT = Path(__file__).resolve().parent.parent
SRC_DOCX = REPO_ROOT / "Project Documents" / "DA1_Final_Report" / "BaoCao_DoAn1_Bui_Van_Khai_Fixed_v2_Tuan13-14.docx"
DST_DOCX = REPO_ROOT / "Project Documents" / "DA1_Final_Report" / "BaoCao_DoAn1_Bui_Van_Khai_Fixed_v3_Tuan13-14.docx"

NEW_VERSION_ROW = (
    "1.1",
    (
        "Cập nhật Tuần 13-14: bổ sung review hàng loạt PR không phụ thuộc Webhook, "
        "tầng AI Guardrails (input/output/lọc diff Unicode & kế toán ngân sách bền vững), "
        "cơ chế heartbeat và đối soát khôi phục batch gián đoạn, giao diện Reviewer Dashboard 6 màn hình, "
        "kiểm thử hồi quy/tích hợp, Browser QA và đợt chạy lại đối chứng 100 ca eval-run-e49ed31f "
        "(cx/gpt-6-luna, 100/100 thành công, 0 lỗi)."
    ),
    "25/12/2026",
)

COMPARISON_ROWS_ALL_3 = [
    ["Config A", "Official 14/11", "14", "41", "5/50 (10.00%)", "25.45%", "13.59%", "0", "0"],
    ["Config A", "Baseline 01/12", "14", "41", "5/50 (10.00%)", "25.45%", "13.59%", "0", "0"],
    ["Config A", "Enhanced 25/12", "14", "41", "5/50 (10.00%)", "25.45%", "13.59%", "0", "0"],
    ["Config B", "Official 14/11", "33", "22", "9/50 (18.00%)", "60.00%", "54.55%", "277,689", "17,343"],
    ["Config B", "Baseline 01/12", "31", "24", "9/50 (18.00%)", "56.36%", "50.00%", "277,689", "18,776"],
    ["Config B", "Enhanced 25/12", "36", "19", "19/50 (38.00%)", "65.45%", "48.00%", "277,689", "42,118"],
    ["Config C", "Official 14/11", "35", "20", "9/50 (18.00%)", "63.64%", "29.17%", "301,707", "29,705"],
    ["Config C", "Baseline 01/12", "35", "20", "10/50 (20.00%)", "63.64%", "29.17%", "301,689", "28,625"],
    ["Config C", "Enhanced 25/12", "34", "21", "19/50 (38.00%)", "61.82%", "26.25%", "301,714", "47,047"],
    ["Config D", "Official 14/11", "34", "21", "10/50 (20.00%)", "61.82%", "56.67%", "350,594", "18,890"],
    ["Config D", "Baseline 01/12", "34", "21", "10/50 (20.00%)", "61.82%", "58.62%", "350,594", "16,684"],
    ["Config D", "Enhanced 25/12", "33", "22", "15/50 (30.00%)", "60.00%", "47.14%", "350,594", "35,776"],
]


def _set_cell_text_styled(cell, text: str, *, bold: bool = False, align=WD_ALIGN_PARAGRAPH.LEFT, size_pt: float = 10.0):
    p = cell.paragraphs[0]
    for r in list(p.runs):
        p._p.remove(r._r)
    p.alignment = align
    p.paragraph_format.space_after = Pt(1)
    r = p.add_run(text)
    r.font.name = "Times New Roman"
    r.font.size = Pt(size_pt)
    r.font.bold = bold


def _append_version_row(doc: Document) -> None:
    target_table = None
    for t in doc.tables:
        hdr = " ".join(c.text.strip() for c in t.rows[0].cells)
        if "Phiên bản" in hdr and "Nội dung cập nhật chính" in hdr:
            target_table = t
            break
    if target_table is None:
        raise RuntimeError("Could not locate 'PHIÊN BẢN BÁO CÁO' table.")

    # Avoid duplicate append if re-run against a doc that already has 1.1
    if any(r.cells[0].text.strip() == NEW_VERSION_ROW[0] for r in target_table.rows[1:]):
        raise RuntimeError(f"Version {NEW_VERSION_ROW[0]} already exists in version table.")

    template_tr = target_table.rows[-1]._tr
    new_tr = copy.deepcopy(template_tr)
    target_table._tbl.append(new_tr)
    new_row = target_table.rows[-1]

    _set_cell_text_styled(new_row.cells[0], NEW_VERSION_ROW[0], bold=True, align=WD_ALIGN_PARAGRAPH.CENTER)
    _set_cell_text_styled(new_row.cells[1], NEW_VERSION_ROW[1], bold=False, align=WD_ALIGN_PARAGRAPH.LEFT)
    _set_cell_text_styled(new_row.cells[2], NEW_VERSION_ROW[2], bold=False, align=WD_ALIGN_PARAGRAPH.CENTER)


def _insert_chapter5_cross_ref(doc: Document) -> None:
    anchor = None
    for p in doc.paragraphs:
        if "Kiến trúc lai Contextual Hybrid (Cấu hình D):" in p.text and "56.67%" in p.text:
            anchor = p
            break
    if anchor is None:
        raise RuntimeError("Could not locate Chapter 5 Config D bullet anchor.")

    new_p_el = OxmlElement("w:p")
    anchor._p.addnext(new_p_el)
    new_p = Paragraph(new_p_el, anchor._parent)
    new_p.paragraph_format.space_before = Pt(4)
    new_p.paragraph_format.space_after = Pt(6)
    new_p.paragraph_format.line_spacing = 1.25
    new_p.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY

    r0 = new_p.add_run("Lưu ý đối chứng Tuần 13-14 (eval-run-e49ed31f): ")
    r0.font.name = "Times New Roman"
    r0.font.size = Pt(12)
    r0.font.bold = True
    r0.font.italic = True

    r1 = new_p.add_run(
        "Các số liệu trình bày trong Chương 5 phản ánh đợt chạy chính thức (Experimental Baseline, ngày 14/11/2026). "
        "Kết quả chạy lại đối chứng có kiểm soát trên phiên bản mở rộng Enhanced Implementation (ngày 25/12/2026, "
        "100/100 ca, cùng mô hình cx/gpt-6-luna và bộ manifest) được trình bày đầy đủ tại Phụ lục cập nhật Tuần 13-14 — Mục 6. "
        "Trong đợt lặp lại này, Cấu hình A và lượng prompt token đầu vào giữ nguyên tuyệt đối, trong khi completion token của B/C/D "
        "tăng gần gấp đôi (+95%) kéo theo Recall B tăng lên 65.45% và tỷ lệ cảnh báo trên clean control tăng lên 30%–38%."
    )
    r1.font.name = "Times New Roman"
    r1.font.size = Pt(12)
    r1.font.italic = True


def _expand_appendix_comparison_table(doc: Document) -> None:
    target_table = None
    for t in doc.tables:
        hdr = [c.text.strip() for c in t.rows[0].cells]
        if hdr[:3] == ["Cấu hình", "Lần chạy", "TP"] and "Completion tok" in hdr:
            target_table = t
            break
    if target_table is None:
        raise RuntimeError("Could not locate Appendix Section 6 comparison table.")

    # Remove existing data rows while preserving header row styling
    while len(target_table.rows) > 1:
        tr = target_table.rows[-1]._tr
        target_table._tbl.remove(tr)

    for row_vals in COMPARISON_ROWS_ALL_3:
        row = target_table.add_row()
        for j, val in enumerate(row_vals):
            align = WD_ALIGN_PARAGRAPH.LEFT if j in (0, 1) else WD_ALIGN_PARAGRAPH.CENTER
            _set_cell_text_styled(
                row.cells[j],
                val,
                bold=("Enhanced 25/12" in row_vals[1] and j in (1, 2, 5, 6)),
                align=align,
                size_pt=9.5,
            )


def build_v3_docx() -> None:
    if not SRC_DOCX.exists():
        raise FileNotFoundError(f"Source DOCX not found: {SRC_DOCX}")
    shutil.copy2(SRC_DOCX, DST_DOCX)
    doc = Document(str(DST_DOCX))

    _append_version_row(doc)
    _insert_chapter5_cross_ref(doc)
    _expand_appendix_comparison_table(doc)

    doc.save(str(DST_DOCX))
    print(f"Created {DST_DOCX}")


if __name__ == "__main__":
    build_v3_docx()

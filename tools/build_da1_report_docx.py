"""Master script to build the complete, academically presentable Vietnamese Đồ án 1 Report in Word (.docx) format."""

from __future__ import annotations

import sys
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Cm, Pt, RGBColor

# Add repo root to sys.path
repo_root = Path(__file__).resolve().parent.parent
if str(repo_root) not in sys.path:
    sys.path.insert(0, str(repo_root))

from tools.da1_report_sections.back_matter import build_back_matter  # noqa: E402
from tools.da1_report_sections.chapter1_intro import build_chapter_1  # noqa: E402
from tools.da1_report_sections.chapter2_theory import build_chapter_2  # noqa: E402
from tools.da1_report_sections.chapter3_design import build_chapter_3  # noqa: E402
from tools.da1_report_sections.chapter4_implementation import build_chapter_4  # noqa: E402
from tools.da1_report_sections.chapter5_results import build_chapter_5  # noqa: E402
from tools.da1_report_sections.chapter6_conclusion import build_chapter_6  # noqa: E402
from tools.da1_report_sections.front_matter import build_front_matter  # noqa: E402


def main():
    print(f"Building complete Đồ án 1 Report for repository at: {repo_root}")

    doc = Document()

    # Set page margins to standard UIT thesis margins:
    # Left: 3.0cm, Right: 2.0cm, Top: 2.5cm, Bottom: 2.5cm
    section = doc.sections[0]
    section.page_width = Cm(21.0)
    section.page_height = Cm(29.7)
    section.left_margin = Cm(3.0)
    section.right_margin = Cm(2.0)
    section.top_margin = Cm(2.5)
    section.bottom_margin = Cm(2.5)

    # Configure default style
    style_normal = doc.styles["Normal"]
    font = style_normal.font
    font.name = "Times New Roman"
    font.size = Pt(13)
    font.color.rgb = RGBColor(0x22, 0x22, 0x22)
    style_normal.paragraph_format.line_spacing = 1.3
    style_normal.paragraph_format.space_after = Pt(6)
    style_normal.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY

    # Configure Header & Footer
    header = section.header
    p_head = header.paragraphs[0]
    p_head.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    p_head.paragraph_format.space_after = Pt(4)
    r_head = p_head.add_run("Báo cáo Đồ án 1 — Trường ĐH Công nghệ Thông tin (ĐHQG-HCM)")
    r_head.font.name = "Times New Roman"
    r_head.font.size = Pt(9)
    r_head.font.italic = True
    r_head.font.color.rgb = RGBColor(0x88, 0x88, 0x88)

    footer = section.footer
    p_foot = footer.paragraphs[0]
    p_foot.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    r_foot = p_foot.add_run("Sinh viên: Bùi Vạn Khải — MSSV: 24520719")
    r_foot.font.name = "Times New Roman"
    r_foot.font.size = Pt(9)
    r_foot.font.italic = True
    r_foot.font.color.rgb = RGBColor(0x88, 0x88, 0x88)

    print("Generating Front Matter...")
    build_front_matter(doc)

    print("Generating Chapter 1: Mở đầu...")
    build_chapter_1(doc)

    print("Generating Chapter 2: Cơ sở lý thuyết...")
    build_chapter_2(doc)

    print("Generating Chapter 3: Thiết kế hệ thống...")
    build_chapter_3(doc, repo_root)

    print("Generating Chapter 4: Triển khai hệ thống...")
    build_chapter_4(doc, repo_root)

    print("Generating Chapter 5: Thực nghiệm và Đánh giá...")
    build_chapter_5(doc, repo_root)

    print("Generating Chapter 6: Kết luận và Hướng phát triển...")
    build_chapter_6(doc)

    print("Generating Back Matter (References & Appendices)...")
    build_back_matter(doc, repo_root)

    # Save document
    output_dir = repo_root / "Project Documents" / "DA1_Final_Report"
    output_dir.mkdir(parents=True, exist_ok=True)
    output_path = output_dir / "BaoCao_DoAn1_Bui_Van_Khai.docx"
    doc.save(str(output_path))

    file_size_mb = output_path.stat().st_size / (1024 * 1024)
    print("\n==================================================================")
    print(f"SUCCESS: Report saved to: {output_path}")
    print(f"File size: {file_size_mb:.2f} MB")
    print("==================================================================")


if __name__ == "__main__":
    main()

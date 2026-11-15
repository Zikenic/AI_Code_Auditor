"""Update figures and image layout in BaoCao_DoAn1_Bui_Van_Khai_Fixed.docx."""

from __future__ import annotations

import io
from pathlib import Path

import docx
from docx.enum.text import WD_ALIGN_PARAGRAPH
from PIL import Image

base_dir = Path("Project Documents/DA1_Final_Report")
docx_path = base_dir / "BaoCao_DoAn1_Bui_Van_Khai_Fixed.docx"
backup_path = base_dir / "BaoCao_DoAn1_Bui_Van_Khai_Fixed.orig.docx"

if not backup_path.exists():
    import shutil
    shutil.copy2(docx_path, backup_path)
    print(f"Created backup at {backup_path}")

doc = docx.Document(str(docx_path))

# Mapping of caption identifiers to new image files and target widths in cm
# Usable width:
#   Portrait: 21.0 - 3.0 - 2.0 = 16.0 cm
#   Landscape: 29.7 - 2.0 - 2.0 = 25.7 cm (usable height: 21.0 - 2.0 - 2.0 = 17.0 cm)
image_targets = {
    "Hình 3.1": {
        "file": base_dir / "diagrams" / "fig1_system_architecture.png",
        "target_width_cm": 23.0,
        "max_height_cm": 14.0,
    },
    "Hình 3.2": {
        "file": base_dir / "diagrams" / "fig2_benchmark_architecture.png",
        "target_width_cm": 23.5,
        "max_height_cm": 14.0,
    },
    "Hình 3.3": {
        "file": base_dir / "diagrams" / "fig3_webhook_sequence.png",
        "target_width_cm": 24.0,
        "max_height_cm": 14.5,
    },
    "Hình 3.4": {
        "file": base_dir / "diagrams" / "fig4_queue_state_machine.png",
        "target_width_cm": 12.0,
        "max_height_cm": 14.0,
    },
    "Hình 3.6": {
        "file": base_dir / "diagrams" / "fig6_component_deployment.png",
        "target_width_cm": 22.0,
        "max_height_cm": 14.0,
    },
    "Hình 3.5": {
        "file": base_dir / "diagrams" / "fig5_benchmark_workflow.png",
        "target_width_cm": 8.8,
        "max_height_cm": 16.0,
    },
    "Hình 5.1": {
        "file": base_dir / "assets" / "chart1_metrics_comparison.png",
        "target_width_cm": 15.0,
        "max_height_cm": 11.0,
    },
    "Hình 5.2": {
        "file": base_dir / "assets" / "chart2_findings_breakdown.png",
        "target_width_cm": 15.0,
        "max_height_cm": 11.0,
    },
    "Hình 5.3": {
        "file": base_dir / "assets" / "chart3_clean_control_fpr.png",
        "target_width_cm": 14.0,
        "max_height_cm": 10.0,
    },
    "Hình 5.5": {
        "file": base_dir / "assets" / "chart5_tradeoff_frontier.png",
        "target_width_cm": 15.5,
        "max_height_cm": 12.0,
    },
    "Hình 5.4": {
        "file": base_dir / "assets" / "chart4_cost_duration.png",
        "target_width_cm": 15.0,
        "max_height_cm": 11.0,
    },
    "Hình 5.6": {
        "file": base_dir / "assets" / "screenshot_github_pr_comment.png",
        "target_width_cm": 15.5,
        "max_height_cm": 10.0,
    },
}

updated_count = 0

for p_idx, p in enumerate(doc.paragraphs):
    blips = p._element.xpath(".//a:blip")
    if not blips:
        continue

    # Look for caption in next 2 paragraphs
    cap_text = ""
    cap_p = None
    for delta in (1, 2):
        if p_idx + delta < len(doc.paragraphs):
            cand_p = doc.paragraphs[p_idx + delta]
            if any(k in cand_p.text for k in image_targets):
                cap_text = cand_p.text
                cap_p = cand_p
                break

    matched_key = None
    for k in image_targets:
        if k in cap_text:
            matched_key = k
            break

    if not matched_key:
        print(f"Warning: No matching caption for image at P{p_idx}: {cap_text}")
        continue

    cfg = image_targets[matched_key]
    new_img_path = cfg["file"]
    if not new_img_path.exists():
        print(f"Error: Target image file not found: {new_img_path}")
        continue

    # Load new image and get dimensions
    with open(new_img_path, "rb") as f:
        new_bytes = f.read()
    im = Image.open(io.BytesIO(new_bytes))
    orig_w, orig_h = im.size
    aspect_ratio = orig_w / orig_h

    # Calculate target dimensions preserving exact aspect ratio
    target_w_cm = cfg["target_width_cm"]
    target_h_cm = target_w_cm / aspect_ratio
    if target_h_cm > cfg["max_height_cm"]:
        target_h_cm = cfg["max_height_cm"]
        target_w_cm = target_h_cm * aspect_ratio

    cx_emu = int(target_w_cm / 2.54 * 914400)
    cy_emu = int(target_h_cm / 2.54 * 914400)

    # 1. Update image blob in docx part
    b = blips[0]
    embed_id = b.attrib["{http://schemas.openxmlformats.org/officeDocument/2006/relationships}embed"]
    part = doc.part.related_parts[embed_id]
    part._blob = new_bytes
    part._image = None

    # 2. Update cx, cy in XML (wp:extent and a:ext)
    for el in p._element.xpath(".//*[@cx]"):
        el.attrib["cx"] = str(cx_emu)
        el.attrib["cy"] = str(cy_emu)

    # 3. Format image paragraph: keep_with_next, center
    p.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.keep_with_next = True
    p.paragraph_format.space_before = docx.shared.Pt(6)
    p.paragraph_format.space_after = docx.shared.Pt(2)

    # 4. Format caption paragraph: center
    if cap_p:
        cap_p.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
        cap_p.paragraph_format.space_before = docx.shared.Pt(2)
        cap_p.paragraph_format.space_after = docx.shared.Pt(8)

    updated_count += 1
    print(f"[{matched_key}] Updated successfully:")
    print(f"   Source file: {new_img_path.name} ({orig_w}x{orig_h} px, aspect: {aspect_ratio:.2f})")
    print(f"   Docx dimensions: {target_w_cm:.2f} cm x {target_h_cm:.2f} cm ({cx_emu} x {cy_emu} EMUs)")
    print(f"   Caption: {cap_text}")

doc.save(str(docx_path))
print("\n=======================================================")
print(f"SUCCESS: Updated {updated_count} figures in {docx_path}")
print(f"File size: {docx_path.stat().st_size / (1024*1024):.2f} MB")
print("=======================================================")

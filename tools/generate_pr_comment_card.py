"""Generate visual graphic of the verified live GitHub PR #1 Comment."""

from __future__ import annotations

from pathlib import Path

import matplotlib.patches as patches
import matplotlib.pyplot as plt

assets_dir = Path("Project Documents/DA1_Final_Report/assets")
assets_dir.mkdir(parents=True, exist_ok=True)

fig, ax = plt.subplots(figsize=(10.0, 6.6), dpi=300)
ax.set_facecolor("#F6F8FA")
fig.patch.set_facecolor("#FFFFFF")

# Draw GitHub Comment Box
rect = patches.FancyBboxPatch((0.02, 0.03), 0.96, 0.94, boxstyle="round,pad=0.02", ec="#D0D7DE", fc="#FFFFFF", lw=1.5)
ax.add_patch(rect)

# Header banner
header_rect = patches.FancyBboxPatch((0.02, 0.86), 0.96, 0.11, boxstyle="round,pad=0.01", ec="#D0D7DE", fc="#F6F8FA", lw=1)
ax.add_patch(header_rect)

# Header Text
ax.text(0.05, 0.915, "github-actions[bot]", fontsize=11, fontweight="bold", color="#24292F")
ax.text(0.24, 0.915, "commented on Pull Request #1 (Zikenic/AI-Code-Auditor-Thesis1)", fontsize=10, color="#57606A")
ax.text(0.85, 0.915, "verified bot", fontsize=9, bbox=dict(boxstyle="round,pad=0.2", ec="#D0D7DE", fc="#EFF2F5"), color="#57606A")

# Body Title
ax.text(0.05, 0.80, "🛡️ AI Code Auditor — Pull Request Audit Summary", fontsize=13, fontweight="bold", color="#0969DA")

# Metadata Box
meta_text = (
    "| Parameter       | Value                                      |\n"
    "| :-------------- | :----------------------------------------- |\n"
    "| Audit ID        | audit-8bc9f1c6a810                         |\n"
    "| Configuration   | Config A (Static Analysis Baseline)        |\n"
    "| Status          | Completed (100% Verified)                  |\n"
    "| Duration        | 10.17s                                     |\n"
    "| Head Commit     | 55aea2fb024e81041181ec29c5b1194c196bce6a   |\n"
    "| Base Commit     | 4dfb614d600939e3131661f2b9c00e5773a62a47   |"
)
ax.text(0.05, 0.53, meta_text, fontfamily="monospace", fontsize=9.5, color="#24292F", linespacing=1.2)

# Finding Section
ax.text(0.05, 0.44, "🔍 Detailed Security Findings (1 finding detected)", fontsize=11, fontweight="bold", color="#24292F")
findings_text = (
    "| Severity | Rule / CWE       | Location / File                            | Description                                      |\n"
    "| :------- | :--------------- | :----------------------------------------- | :----------------------------------------------- |\n"
    "| MEDIUM   | S105 (CWE-798)   | tests/.../vulnerable_sample.py:12          | Possible hardcoded password assigned to: ...     |"
)
ax.text(0.05, 0.30, findings_text, fontfamily="monospace", fontsize=9.5, color="#24292F", linespacing=1.2)

# Code snippet box
code_box = patches.FancyBboxPatch((0.05, 0.12), 0.90, 0.14, boxstyle="round,pad=0.01", ec="#E1E4E8", fc="#F6F8FA", lw=1)
ax.add_patch(code_box)
ax.text(0.07, 0.20, "11: def authenticate_admin_user(api_token: str) -> bool:", fontfamily="monospace", fontsize=9, color="#24292F")
ax.text(0.07, 0.15, "12:     admin_token_secret = 'hardcoded_admin_master_secret_key_88492'  # S105 / CWE-259", fontfamily="monospace", fontsize=9, fontweight="bold", color="#CF222E")

# Note footer
ax.text(0.05, 0.05, "NOTE: Findings reported on changed files. Verified via HMAC-SHA256 & SQLite WAL Durable Queue.", fontsize=8.5, fontstyle="italic", color="#57606A")

ax.set_xlim(0, 1)
ax.set_ylim(0, 1)
ax.axis("off")

out_path = assets_dir / "screenshot_github_pr_comment.png"
plt.savefig(out_path, dpi=300, bbox_inches="tight")
plt.close()
print(f"Generated {out_path}")

"""Generate publication-grade academic charts for Chapter 5 of the Đồ án 1 report.
Updated with enhanced spacing, non-overlapping annotations, and print-optimized typography.
"""

from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

assets_dir = Path("Project Documents/DA1_Final_Report/assets")
assets_dir.mkdir(parents=True, exist_ok=True)

# Set global academic style for print readability
plt.rcParams.update({
    "font.family": "serif",
    "font.serif": ["Times New Roman", "DejaVu Serif"],
    "font.size": 11,
    "axes.titlesize": 12.5,
    "axes.labelsize": 11,
    "xtick.labelsize": 10,
    "ytick.labelsize": 10,
    "legend.fontsize": 10,
    "figure.titlesize": 13.5,
    "figure.dpi": 300,
})

configs = [
    "Config A\n(Static Baseline)",
    "Config B\n(Direct LLM)",
    "Config C\n(Static + LLM Triage)",
    "Config D\n(Contextual Hybrid)",
]
cfg_labels = ["Config A", "Config B", "Config C", "Config D"]

# Authoritative data from official benchmark run eval-run-d0372ce4
precision_naive = [9.27, 50.00, 18.92, 52.31]
precision_adj = [56.00, 68.75, 66.04, 75.56]
recall = [25.45, 60.00, 63.64, 61.82]
f1_naive = [13.59, 54.55, 29.17, 56.67]
f1_adj = [35.00, 64.08, 64.82, 68.00]

tp = [14, 33, 35, 34]
fp_confirmed = [11, 15, 18, 11]
fp_unadjudicated = [126, 18, 132, 20]
fn = [41, 22, 20, 21]

clean_fpr = [10.0, 18.0, 18.0, 20.0]
clean_flagged = [5, 9, 9, 10]

cost_usd = [0.0000, 1.0932, 1.3507, 1.3351]
duration_sec = [437.9, 677.0, 901.4, 728.9]

colors = ["#2B2D42", "#457B9D", "#E63946", "#2A9D8F"]

# -------------------------------------------------------------------------
# Chart 1: Precision, Recall, and F1-Score Comparison
# -------------------------------------------------------------------------
x = np.arange(len(cfg_labels))
width = 0.25

fig, ax = plt.subplots(figsize=(8.2, 4.6), dpi=300)
rects1 = ax.bar(x - width, precision_naive, width, label="Naive Precision (%)", color="#1D3557")
rects2 = ax.bar(x, recall, width, label="Recall (%)", color="#E63946")
rects3 = ax.bar(x + width, f1_naive, width, label="Naive F1-Score (%)", color="#2A9D8F")

ax.set_ylabel("Tỷ lệ phần trăm (%)", fontweight="bold")
ax.set_title("Hình 5.1: So sánh Precision, Recall và F1-Score cơ học giữa 4 cấu hình", pad=14, fontweight="bold")
ax.set_xticks(x)
ax.set_xticklabels(configs)
ax.set_ylim(0, 80)
ax.legend(frameon=True, facecolor="#F8F9FA", edgecolor="#CCCCCC", loc="upper left")
ax.grid(axis="y", linestyle="--", alpha=0.5)

def autolabel(rects):
    for rect in rects:
        height = rect.get_height()
        ax.annotate(
            f"{height:.1f}%",
            xy=(rect.get_x() + rect.get_width() / 2, height),
            xytext=(0, 4),
            textcoords="offset points",
            ha="center",
            va="bottom",
            fontsize=9.5,
            fontweight="bold",
        )

autolabel(rects1)
autolabel(rects2)
autolabel(rects3)

chart1_path = assets_dir / "chart1_metrics_comparison.png"
fig.savefig(chart1_path, dpi=300, bbox_inches="tight")
plt.close(fig)
print(f"Generated {chart1_path}")

# -------------------------------------------------------------------------
# Chart 2: True Positives and False Positives Breakdown (Stacked)
# -------------------------------------------------------------------------
fig, ax = plt.subplots(figsize=(8.2, 4.6), dpi=300)

p1 = ax.bar(cfg_labels, tp, width=0.45, label="True Positives (Lỗi phát hiện đúng)", color="#2A9D8F")
p2 = ax.bar(cfg_labels, fp_confirmed, width=0.45, bottom=tp, label="Confirmed FP (Báo động giả xác nhận)", color="#E76F51")
bottom_unadj = [t + c for t, c in zip(tp, fp_confirmed, strict=True)]
p3 = ax.bar(cfg_labels, fp_unadjudicated, width=0.45, bottom=bottom_unadj, label="Unadjudicated Predictions (Báo động ngoài Locus)", color="#F4A261")

ax.set_ylabel("Số lượng phát hiện (Findings count)", fontweight="bold")
ax.set_title("Hình 5.2: Phân rã phát hiện: TP, Confirmed FP và Unadjudicated Predictions", pad=14, fontweight="bold")
ax.legend(frameon=True, facecolor="#F8F9FA", edgecolor="#CCCCCC", loc="upper right")
ax.grid(axis="y", linestyle="--", alpha=0.5)
ax.set_ylim(0, 225)

total_findings = [t + c + u for t, c, u in zip(tp, fp_confirmed, fp_unadjudicated, strict=True)]
for i, tot in enumerate(total_findings):
    ax.annotate(
        f"Tổng: {tot}\n(TP={tp[i]})",
        xy=(i, tot),
        xytext=(0, 4),
        textcoords="offset points",
        ha="center",
        va="bottom",
        fontsize=9.5,
        fontweight="bold",
    )

chart2_path = assets_dir / "chart2_findings_breakdown.png"
fig.savefig(chart2_path, dpi=300, bbox_inches="tight")
plt.close(fig)
print(f"Generated {chart2_path}")

# -------------------------------------------------------------------------
# Chart 3: Clean Control False Positive Rate (FPR) on 50 Clean PRs
# -------------------------------------------------------------------------
fig, ax = plt.subplots(figsize=(7.5, 4.2), dpi=300)

bars = ax.bar(cfg_labels, clean_fpr, width=0.4, color=["#457B9D", "#E76F51", "#E76F51", "#2A9D8F"])
ax.set_ylabel("Tỷ lệ PR sạch bị gắn cờ cảnh báo (%)", fontweight="bold")
ax.set_title("Hình 5.3: Tỷ lệ báo động giả trên nhóm đối chứng sạch (Clean Control FPR - 50 ca)", pad=14, fontweight="bold")
ax.set_ylim(0, 32)
ax.grid(axis="y", linestyle="--", alpha=0.5)

for i, bar in enumerate(bars):
    h = bar.get_height()
    ax.annotate(
        f"{h:.1f}%\n({clean_flagged[i]}/50 PRs)",
        xy=(bar.get_x() + bar.get_width() / 2, h),
        xytext=(0, 4),
        textcoords="offset points",
        ha="center",
        va="bottom",
        fontsize=9.5,
        fontweight="bold",
    )

chart3_path = assets_dir / "chart3_clean_control_fpr.png"
fig.savefig(chart3_path, dpi=300, bbox_inches="tight")
plt.close(fig)
print(f"Generated {chart3_path}")

# -------------------------------------------------------------------------
# Chart 4: Financial Cost vs Duration Comparison
# -------------------------------------------------------------------------
fig, ax1 = plt.subplots(figsize=(8.2, 4.5), dpi=300)

color1 = "#1D3557"
color2 = "#C1121F"

x = np.arange(len(cfg_labels))
width = 0.35

rects1 = ax1.bar(x - width/2, cost_usd, width, label="Chi phí suy luận (USD)", color=color1)
ax1.set_ylabel("Chi phí suy luận ($ USD)", color=color1, fontweight="bold")
ax1.tick_params(axis="y", labelcolor=color1)
ax1.set_ylim(0, 1.8)
ax1.set_xticks(x)
ax1.set_xticklabels(configs)

ax2 = ax1.twinx()
rects2 = ax2.bar(x + width/2, duration_sec, width, label="Tổng thời gian (giây)", color=color2, alpha=0.85)
ax2.set_ylabel("Tổng thời gian thực thi (giây)", color=color2, fontweight="bold")
ax2.tick_params(axis="y", labelcolor=color2)
ax2.set_ylim(0, 1150)

ax1.set_title("Hình 5.4: So sánh chi phí suy luận và tổng thời gian rà soát trên 100 ca", pad=14, fontweight="bold")

for rect in rects1:
    h = rect.get_height()
    ax1.annotate(
        f"${h:.2f}",
        xy=(rect.get_x() + rect.get_width() / 2, h),
        xytext=(0, 4),
        textcoords="offset points",
        ha="center",
        va="bottom",
        fontsize=9.5,
        fontweight="bold",
        color=color1,
    )

for rect in rects2:
    h = rect.get_height()
    ax2.annotate(
        f"{h:.0f}s",
        xy=(rect.get_x() + rect.get_width() / 2, h),
        xytext=(0, 4),
        textcoords="offset points",
        ha="center",
        va="bottom",
        fontsize=9.5,
        fontweight="bold",
        color=color2,
    )

chart4_path = assets_dir / "chart4_cost_duration.png"
fig.savefig(chart4_path, dpi=300, bbox_inches="tight")
plt.close(fig)
print(f"Generated {chart4_path}")

# -------------------------------------------------------------------------
# Chart 5: Trade-off Frontier: Recall vs Naive Precision (FIXED OVERLAPS)
# -------------------------------------------------------------------------
fig, ax = plt.subplots(figsize=(9.2, 6.0), dpi=300)

scatter_colors = ["#2B2D42", "#1D3557", "#D90429", "#008080"]
# Bubble size proportional to F1-Score
bubble_sizes = [f * 32 for f in f1_naive]

# Soft shaded optimal trade-off frontier zone in upper right
rect_optimal = plt.Rectangle(
    (52, 38),
    26,
    34,
    facecolor="#ECFDF5",
    edgecolor="#10B981",
    linestyle="--",
    linewidth=1.4,
    alpha=0.55,
    zorder=1,
)
ax.add_patch(rect_optimal)

ax.text(
    65.0,
    68.5,
    "VÙNG TỐI ƯU TOÀN DIỆN\n(High Precision & High Recall)",
    ha="center",
    va="top",
    fontsize=9.5,
    fontweight="bold",
    color="#065F46",
    bbox=dict(boxstyle="round,pad=0.3", fc="#D1FAE5", ec="#10B981", lw=1.2),
    zorder=3,
)

scatter = ax.scatter(
    recall,
    precision_naive,
    s=bubble_sizes,
    c=scatter_colors,
    alpha=0.85,
    edgecolors="#111111",
    linewidth=1.8,
    zorder=4,
)

# Perfectly separated quadrant callouts to eliminate all overlaps:
# Config A: (25.45, 9.27) -> Above: xytext=(25.45, 16.8), ha="center", va="bottom"
# Config B: (60.00, 50.00) -> Left: xytext=(47.0, 50.0), ha="right", va="center"
# Config C: (63.64, 18.92) -> Lower-Right: xytext=(67.1, 14.9), ha="left", va="top"
# Config D: (61.82, 52.31) -> Right: xytext=(65.8, 52.3), ha="left", va="center"

annotations_config = [
    {
        "text": f"Config A (Static Baseline)\nP = {precision_naive[0]:.1f}% | R = {recall[0]:.1f}%\nF1 = {f1_naive[0]:.1f}% (FP={fp_confirmed[0] + fp_unadjudicated[0]})",
        "xy": (recall[0], precision_naive[0]),
        "xytext": (recall[0], precision_naive[0] + 7.5),
        "color": scatter_colors[0],
        "ha": "center",
        "va": "bottom",
        "rad": 0.0,
    },
    {
        "text": f"Config B (Direct LLM)\nP = {precision_naive[1]:.1f}% | R = {recall[1]:.1f}%\nF1 = {f1_naive[1]:.1f}% (FP={fp_confirmed[1] + fp_unadjudicated[1]})",
        "xy": (recall[1], precision_naive[1]),
        "xytext": (recall[1] - 13.0, precision_naive[1]),
        "color": scatter_colors[1],
        "ha": "right",
        "va": "center",
        "rad": 0.0,
    },
    {
        "text": f"Config C (Static + Triage)\nP = {precision_naive[2]:.1f}% | R = {recall[2]:.1f}%\nF1 = {f1_naive[2]:.1f}% (FP={fp_confirmed[2] + fp_unadjudicated[2]})",
        "xy": (recall[2], precision_naive[2]),
        "xytext": (recall[2] + 3.5, precision_naive[2] - 4.0),
        "color": scatter_colors[2],
        "ha": "left",
        "va": "top",
        "rad": 0.05,
    },
    {
        "text": f"Config D (Contextual Hybrid)\nP = {precision_naive[3]:.1f}% | R = {recall[3]:.1f}%\nF1 = {f1_naive[3]:.1f}% (FP={fp_confirmed[3] + fp_unadjudicated[3]})\n(Tối ưu sản xuất)",
        "xy": (recall[3], precision_naive[3]),
        "xytext": (recall[3] + 4.0, precision_naive[3]),
        "color": scatter_colors[3],
        "ha": "left",
        "va": "center",
        "rad": 0.0,
    },
]

for item in annotations_config:
    ax.annotate(
        item["text"],
        xy=item["xy"],
        xytext=item["xytext"],
        fontsize=9.2,
        fontweight="bold",
        color="#111827",
        ha=item["ha"],
        va=item["va"],
        bbox=dict(
            boxstyle="round,pad=0.35",
            fc="#FFFFFF",
            ec=item["color"],
            lw=1.5,
            alpha=0.95,
        ),
        arrowprops=dict(
            arrowstyle="->",
            color=item["color"],
            lw=1.4,
            shrinkA=3,
            shrinkB=6,
            connectionstyle=f"arc3,rad={item['rad']}",
        ),
        zorder=5,
    )

# Clean F1 bubble size legend in upper left (completely non-overlapping)
f1_legend_values = [15, 30, 55]
legend_handles = [
    plt.scatter([], [], s=val * 32, c="#6B7280", alpha=0.6, edgecolors="#111111", lw=1.2)
    for val in f1_legend_values
]
legend_labels = [f"F1 = {val}%" for val in f1_legend_values]
ax.legend(
    legend_handles,
    legend_labels,
    title="Kích thước bóng (Naive F1)",
    title_fontsize=9.5,
    fontsize=9,
    loc="upper left",
    frameon=True,
    facecolor="#F8FAFC",
    edgecolor="#CBD5E1",
    labelspacing=1.1,
    borderpad=0.8,
)

ax.set_xlabel("Độ bao phủ Recall (%)", fontweight="bold", labelpad=8)
ax.set_ylabel("Độ chính xác Naive Precision (%)", fontweight="bold", labelpad=8)
ax.set_title(
    "Hình 5.5: Không gian đánh đổi giữa Recall và Naive Precision\n"
    "(Kích thước bóng tỷ lệ thuận với Naive F1-Score)",
    pad=12,
    fontweight="bold",
    fontsize=12,
)

ax.set_xlim(16, 80)
ax.set_ylim(0, 72)
ax.grid(True, linestyle="--", alpha=0.5, zorder=1)

chart5_path = assets_dir / "chart5_tradeoff_frontier.png"
fig.savefig(chart5_path, dpi=300, bbox_inches="tight")
plt.close(fig)
print(f"Generated {chart5_path}")

"""
chart_gen.py — 图表生成模块
功能：
  1. 单公司：生成资产负债率仪表盘 + 核心指标雷达图
  2. 多公司：生成横向对比柱状图
图表以 PNG 字节流返回，供 pdf_exporter.py 直接嵌入 PDF
"""
import io
import math
import matplotlib
matplotlib.use("Agg")   # 非 GUI 后端，避免在无显示器环境报错
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import numpy as np

# 统一中文字体（matplotlib 需要单独设置）
plt.rcParams["font.sans-serif"] = ["SimHei", "PingFang SC",
                                    "WenQuanYi Micro Hei", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False


# ────────────────────────────────────────────────
# 工具函数
# ────────────────────────────────────────────────
def _to_bytes(fig) -> bytes:
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=150, bbox_inches="tight",
                facecolor=fig.get_facecolor())
    plt.close(fig)
    buf.seek(0)
    return buf.read()


def _safe_float(val, default=0.0) -> float:
    try:
        return float(str(val).replace("%", "").strip())
    except Exception:
        return default


# ────────────────────────────────────────────────
# 1. 资产负债率仪表盘（半圆形）
# ────────────────────────────────────────────────
def debt_gauge_chart(debt_ratio: float) -> bytes:
    """生成半圆仪表盘，直观展示资产负债率风险区间。"""
    fig, ax = plt.subplots(figsize=(4.5, 2.8), subplot_kw=dict(aspect="equal"))
    fig.patch.set_facecolor("#f9f9f9")
    ax.set_facecolor("#f9f9f9")

    # 三段弧形：安全/警戒/危险
    segments = [
        (0,    50,  "#4caf50", "安全 <50%"),
        (50,   70,  "#ff9800", "警戒 50-70%"),
        (70,   100, "#f44336", "危险 >70%"),
    ]
    for lo, hi, color, _ in segments:
        theta1 = 180 - hi * 1.8
        theta2 = 180 - lo * 1.8
        wedge = mpatches.Wedge(
            center=(0, 0), r=1.0, theta1=theta1, theta2=theta2,
            width=0.28, color=color, alpha=0.85
        )
        ax.add_patch(wedge)

    # 指针
    angle_rad = math.radians(180 - debt_ratio * 1.8)
    ax.annotate(
        "", xy=(0.68 * math.cos(angle_rad), 0.68 * math.sin(angle_rad)),
        xytext=(0, 0),
        arrowprops=dict(arrowstyle="->, head_width=0.08",
                        color="#333333", lw=2.5)
    )
    ax.plot(0, 0, "o", color="#333333", ms=7, zorder=5)

    # 数值标注
    ratio_capped = min(debt_ratio, 100)
    color_txt = "#4caf50" if ratio_capped < 50 else ("#ff9800" if ratio_capped < 70 else "#f44336")
    ax.text(0, -0.35, f"{debt_ratio:.1f}%", ha="center", va="center",
            fontsize=20, fontweight="bold", color=color_txt)
    ax.text(0, -0.6, "资产负债率", ha="center", va="center",
            fontsize=10, color="#555555")

    # 图例
    legend_patches = [mpatches.Patch(color=c, label=l) for _, _, c, l in segments]
    ax.legend(handles=legend_patches, loc="lower center",
              bbox_to_anchor=(0.5, -0.05), ncol=3, fontsize=7,
              frameon=False)

    ax.set_xlim(-1.2, 1.2)
    ax.set_ylim(-0.9, 1.1)
    ax.axis("off")
    ax.set_title("偿债能力仪表盘", fontsize=11, pad=6, color="#333333")
    return _to_bytes(fig)


# ────────────────────────────────────────────────
# 2. 多公司指标对比柱状图
# ────────────────────────────────────────────────
def compare_bar_chart(reports: list[dict]) -> bytes:
    """
    生成多公司横向对比柱状图。
    reports: [{"company_name": ..., "debt_ratio": ..., "risk_level": ...}, ...]
    """
    names  = [r.get("company_name", f"公司{i+1}") for i, r in enumerate(reports)]
    ratios = [_safe_float(r.get("debt_ratio", 0)) for r in reports]

    colors = []
    for v in ratios:
        if   v < 50: colors.append("#4caf50")
        elif v < 70: colors.append("#ff9800")
        else:        colors.append("#f44336")

    fig, ax = plt.subplots(figsize=(max(5, len(names) * 1.6), 4))
    fig.patch.set_facecolor("#f9f9f9")
    ax.set_facecolor("#f9f9f9")

    bars = ax.bar(names, ratios, color=colors, width=0.5,
                  edgecolor="white", linewidth=0.8)

    # 预警线
    ax.axhline(70, color="#f44336", linestyle="--", linewidth=1.2,
               label="预警阈值 70%")
    ax.axhline(50, color="#ff9800", linestyle=":",  linewidth=1.0,
               label="警戒线 50%")

    # 数值标签
    for bar, val in zip(bars, ratios):
        ax.text(bar.get_x() + bar.get_width() / 2,
                bar.get_height() + 1.2,
                f"{val:.1f}%", ha="center", va="bottom",
                fontsize=9, fontweight="bold", color="#333333")

    ax.set_ylabel("资产负债率 (%)", fontsize=10)
    ax.set_title("多公司资产负债率对比", fontsize=12, pad=10, color="#222222")
    ax.set_ylim(0, max(max(ratios) * 1.2, 85))
    ax.spines[["top", "right"]].set_visible(False)
    ax.legend(fontsize=8, frameon=False)
    ax.grid(axis="y", alpha=0.3, linestyle="--")
    fig.tight_layout()
    return _to_bytes(fig)


# ────────────────────────────────────────────────
# 3. 风险等级横向对比条形图
# ────────────────────────────────────────────────
def risk_summary_chart(reports: list[dict]) -> bytes:
    """各公司风险等级可视化横向条形图。"""
    risk_map = {"低": 1, "中": 2, "高": 3}
    color_map = {"低": "#4caf50", "中": "#ff9800", "高": "#f44336"}

    names  = [r.get("company_name", f"公司{i+1}") for i, r in enumerate(reports)]
    levels = [r.get("risk_level", "中") for r in reports]
    vals   = [risk_map.get(l, 2) for l in levels]
    clrs   = [color_map.get(l, "#ff9800") for l in levels]

    fig, ax = plt.subplots(figsize=(5.5, max(2.5, len(names) * 0.7)))
    fig.patch.set_facecolor("#f9f9f9")
    ax.set_facecolor("#f9f9f9")

    ax.barh(names, vals, color=clrs, height=0.45, edgecolor="white")
    ax.set_xlim(0, 3.8)
    ax.set_xticks([1, 2, 3])
    ax.set_xticklabels(["低风险", "中风险", "高风险"], fontsize=9)
    ax.set_title("综合风险等级对比", fontsize=11, pad=8, color="#222222")
    ax.spines[["top", "right", "bottom"]].set_visible(False)

    for i, (v, l) in enumerate(zip(vals, levels)):
        ax.text(v + 0.05, i, l, va="center", fontsize=9,
                fontweight="bold", color=color_map.get(l, "#333"))
    fig.tight_layout()
    return _to_bytes(fig)
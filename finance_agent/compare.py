"""
compare.py — 多公司横向对比模块
功能：
  1. 并发搜索多家公司财务数据（带缓存）
  2. 调用大模型逐一分析，汇总为对比表
  3. 生成含图表的多公司对比 PDF 报告
"""
import os
import time
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from io import BytesIO

import cache as cache_mod
from tools import web_search_real
from agent_logic import get_financial_analysis
from chart_gen import compare_bar_chart, risk_summary_chart

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import (SimpleDocTemplate, Table, TableStyle,
                                 Paragraph, Spacer, Image)
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont


# ────────────────────────────────────────────────
# 字体查找（复用 pdf_exporter 的逻辑）
# ────────────────────────────────────────────────
def _find_font():
    candidates = [
        os.path.join(os.getcwd(), "SimHei.ttf"),
        r"C:\Windows\Fonts\simhei.ttf",
        "/System/Library/Fonts/PingFang.ttc",
        "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc",
    ]
    for p in candidates:
        if os.path.exists(p):
            return p
    return None


# ────────────────────────────────────────────────
# 核心：获取单家公司数据（带缓存）
# ────────────────────────────────────────────────
def _fetch_one(company: str) -> dict | None:
    """搜索 + 分析单家公司，返回 report_json 或 None（失败时）。"""
    # 先查缓存
    cached = cache_mod.get(company)
    if cached:
        raw = cached
    else:
        raw = web_search_real(company)
        if not raw or any(kw in raw for kw in ["失败", "未找到", "错误", "超时"]):
            print(f"  ✗ [{company}] 数据获取失败：{raw[:80]}")
            return None
        cache_mod.set(company, raw)

    try:
        report = get_financial_analysis(raw)
        report["company_name"] = report.get("company_name") or company
        print(f"  ✓ [{company}] 分析完成，风险等级：{report.get('risk_level')}")
        return report
    except Exception as e:
        print(f"  ✗ [{company}] 大模型分析失败：{e}")
        return None


# ────────────────────────────────────────────────
# 并发批量获取
# ────────────────────────────────────────────────
def fetch_all(companies: list[str], max_workers: int = 3) -> list[dict]:
    """
    并发搜索多家公司，返回成功的 report 列表（保持输入顺序）。
    """
    results = [None] * len(companies)
    print(f"\n [对比] 开始并发搜索 {len(companies)} 家公司...\n")

    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        future_map = {executor.submit(_fetch_one, c): i
                      for i, c in enumerate(companies)}
        for future in as_completed(future_map):
            idx = future_map[future]
            results[idx] = future.result()

    valid = [r for r in results if r is not None]
    print(f"\n [对比] 成功获取 {len(valid)}/{len(companies)} 家公司数据。")
    return valid


# ────────────────────────────────────────────────
# 生成对比 PDF
# ────────────────────────────────────────────────
def generate_compare_pdf(reports: list[dict], output_path: str = None):
    """
    生成横向对比 PDF，包含：
    - 核心指标对比表
    - 资产负债率柱状图
    - 风险等级对比图
    - 各公司警告摘要
    """
    if not reports:
        print("[错误] 无有效数据，无法生成对比报告。")
        return

    if output_path is None:
        ts = time.strftime("%Y%m%d_%H%M%S")
        names_str = "_".join(r.get("company_name", "?") for r in reports[:3])
        output_path = f"Compare_Report_{names_str}_{ts}.pdf"

    # 字体
    font_path = _find_font()
    if font_path:
        pdfmetrics.registerFont(TTFont("CF", font_path))
        fn = "CF"
    else:
        fn = "Helvetica"

    doc = SimpleDocTemplate(output_path, pagesize=landscape(A4),
                            topMargin=30, bottomMargin=30,
                            leftMargin=40, rightMargin=40)
    elements = []

    title_s   = ParagraphStyle("T",  fontName=fn, fontSize=16, alignment=1, spaceAfter=16)
    section_s = ParagraphStyle("S",  fontName=fn, fontSize=11, spaceBefore=14, spaceAfter=6,
                                textColor=colors.HexColor("#1a1a2e"))
    normal_s  = ParagraphStyle("N",  fontName=fn, fontSize=9,  leading=13)
    warn_s    = ParagraphStyle("W",  fontName=fn, fontSize=9,  textColor=colors.HexColor("#c0392b"))

    # ── 标题 ──
    company_list = "、".join(r.get("company_name", "?") for r in reports)
    elements.append(Paragraph("企业财务横向对比分析报告", title_s))
    elements.append(Paragraph(f"对比范围：{company_list}", normal_s))
    elements.append(Spacer(1, 12))

    # ── 核心指标对比表 ──
    elements.append(Paragraph("【核心财务指标对比】", section_s))

    risk_color_map = {"高": colors.HexColor("#f44336"),
                      "中": colors.HexColor("#ff9800"),
                      "低": colors.HexColor("#4caf50")}

    header = ["公司名称", "营业收入", "净利润", "资产负债率", "风险等级"]
    table_data = [header]
    for r in reports:
        debt = r.get("debt_ratio", 0)
        table_data.append([
            r.get("company_name", "N/A"),
            r.get("revenue",      "N/A"),
            r.get("net_profit",   "N/A"),
            f"{debt}%",
            r.get("risk_level",   "N/A"),
        ])

    col_w = [110, 160, 130, 90, 70]
    tbl = Table(table_data, colWidths=col_w)
    style = [
        ("BACKGROUND",    (0, 0), (-1,  0), colors.HexColor("#2c3e50")),
        ("TEXTCOLOR",     (0, 0), (-1,  0), colors.white),
        ("FONTNAME",      (0, 0), (-1, -1), fn),
        ("FONTSIZE",      (0, 0), (-1, -1), 9),
        ("ALIGN",         (0, 0), (-1, -1), "CENTER"),
        ("VALIGN",        (0, 0), (-1, -1), "MIDDLE"),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
        ("TOPPADDING",    (0, 0), (-1, -1), 8),
        ("GRID",          (0, 0), (-1, -1), 0.5, colors.HexColor("#bdc3c7")),
    ]
    for row_i, r in enumerate(reports, start=1):
        risk = r.get("risk_level", "中")
        rc   = risk_color_map.get(risk, colors.black)
        style.append(("TEXTCOLOR", (4, row_i), (4, row_i), rc))
        debt = float(r.get("debt_ratio", 0) or 0)
        if debt >= 70:
            style.append(("TEXTCOLOR", (3, row_i), (3, row_i), colors.HexColor("#f44336")))
        if row_i % 2 == 0:
            style.append(("BACKGROUND", (0, row_i), (-1, row_i), colors.HexColor("#ecf0f1")))

    tbl.setStyle(TableStyle(style))
    elements.append(tbl)
    elements.append(Spacer(1, 16))

    # ── 图表 ──
    elements.append(Paragraph("【可视化分析】", section_s))

    def _img(png_bytes, w=280, h=170):
        buf = BytesIO(png_bytes)
        return Image(buf, width=w, height=h)

    bar_png  = compare_bar_chart(reports)
    risk_png = risk_summary_chart(reports)

    chart_row = [[_img(bar_png, 310, 185), _img(risk_png, 260, 185)]]
    chart_tbl = Table(chart_row, colWidths=[320, 280])
    chart_tbl.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "MIDDLE")]))
    elements.append(chart_tbl)
    elements.append(Spacer(1, 16))

    # ── 各公司风险提示汇总 ──
    elements.append(Paragraph("【各公司主要风险摘要】", section_s))
    for r in reports:
        elements.append(Paragraph(
            f"▶ {r.get('company_name')}：{r.get('summary', '暂无摘要')}",
            normal_s
        ))
        for w in r.get("warnings", []):
            elements.append(Paragraph(f"    ⚠ {w}", warn_s))
        elements.append(Spacer(1, 6))

    doc.build(elements)
    print(f"\n[成功] 对比报告已生成：{output_path}")
    return output_path
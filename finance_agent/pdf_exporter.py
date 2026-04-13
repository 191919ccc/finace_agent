import os
from io import BytesIO
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import (SimpleDocTemplate, Table, TableStyle,
                                 Paragraph, Spacer, Image)
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont


def _find_chinese_font():
    candidates = [
        os.path.join(os.getcwd(), "SimHei.ttf"),
        os.path.join(os.getcwd(), "simhei.ttf"),
        r"C:\Windows\Fonts\simhei.ttf",
        "/System/Library/Fonts/PingFang.ttc",
        "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc",
    ]
    for path in candidates:
        if os.path.exists(path):
            return path
    return None


def generate_report_pdf(data, output_path="Finance_Report.pdf"):
    """生成带仪表盘图表的专业财务体检报告"""

    font_path = _find_chinese_font()
    if font_path:
        try:
            pdfmetrics.registerFont(TTFont('CF', font_path))
            fn = 'CF'
            print(f"  [字体] 已加载: {font_path}")
        except Exception as e:
            print(f"  [警告] 字体加载失败({e})")
            fn = 'Helvetica'
    else:
        print("  [警告] 未找到中文字体，建议将 SimHei.ttf 放入项目根目录。")
        fn = 'Helvetica'

    doc = SimpleDocTemplate(output_path, pagesize=A4,
                            topMargin=40, bottomMargin=40,
                            leftMargin=50, rightMargin=50)
    elements = []

    title_s   = ParagraphStyle("T",   fontName=fn, fontSize=18, alignment=1, spaceAfter=6, leading=26)
    sub_s     = ParagraphStyle("Sub", fontName=fn, fontSize=11, alignment=1, spaceAfter=20,
                                textColor=colors.HexColor("#555555"))
    section_s = ParagraphStyle("S",   fontName=fn, fontSize=12, spaceBefore=16, spaceAfter=6,
                                textColor=colors.HexColor("#1a1a2e"))
    normal_s  = ParagraphStyle("N",   fontName=fn, fontSize=10, leading=16, spaceBefore=4)
    warn_s    = ParagraphStyle("W",   fontName=fn, fontSize=10,
                                textColor=colors.HexColor("#c0392b"), leading=16)

    company    = data.get('company_name', '未知企业')
    debt_ratio = float(data.get('debt_ratio', 0) or 0)
    risk_color = (colors.HexColor('#f44336') if debt_ratio >= 70
                  else colors.HexColor('#ff9800') if debt_ratio >= 50
                  else colors.HexColor('#4caf50'))

    elements.append(Paragraph("企业财务体检分析报告", title_s))
    elements.append(Paragraph(f"—— {company}", sub_s))

    # 核心指标表
    elements.append(Paragraph("【核心财务指标】", section_s))
    table_data = [
        ['指标名称', '数值 / 评价'],
        ['营业收入', data.get('revenue', 'N/A')],
        ['净利润',   data.get('net_profit', 'N/A')],
        ['资产负债率', f"{debt_ratio}%"],
        ['综合风险等级', data.get('risk_level', 'N/A')],
    ]
    tbl = Table(table_data, colWidths=[150, 320])
    tbl.setStyle(TableStyle([
        ('BACKGROUND',    (0,0),(-1, 0), colors.HexColor('#2c3e50')),
        ('TEXTCOLOR',     (0,0),(-1, 0), colors.white),
        ('BACKGROUND',    (0,1),(-1, 1), colors.HexColor('#ecf0f1')),
        ('BACKGROUND',    (0,2),(-1, 2), colors.white),
        ('BACKGROUND',    (0,3),(-1, 3), colors.HexColor('#ecf0f1')),
        ('BACKGROUND',    (0,4),(-1, 4), colors.white),
        ('TEXTCOLOR',     (1,3),(1,  3), risk_color),
        ('FONTNAME',      (0,0),(-1,-1), fn),
        ('FONTSIZE',      (0,0),(-1,-1), 10),
        ('ALIGN',         (0,0),(-1,-1), 'CENTER'),
        ('VALIGN',        (0,0),(-1,-1), 'MIDDLE'),
        ('BOTTOMPADDING', (0,0),(-1,-1), 10),
        ('TOPPADDING',    (0,0),(-1,-1), 10),
        ('GRID',          (0,0),(-1,-1), 0.5, colors.HexColor('#bdc3c7')),
    ]))
    elements.append(tbl)
    elements.append(Spacer(1, 16))

    # 嵌入仪表盘图
    try:
        from chart_gen import debt_gauge_chart
        gauge_png = debt_gauge_chart(debt_ratio)
        elements.append(Paragraph("【偿债能力可视化】", section_s))
        elements.append(Image(BytesIO(gauge_png), width=210, height=135))
        elements.append(Spacer(1, 12))
    except ImportError:
        pass  # matplotlib 未安装时跳过，不影响其余内容

    # 预警
    # 评分卡（如果 report_json 里有 health_score 则插入）
    if "health_score" in data:
        _add_score_card(elements, data["health_score"], fn, section_s, normal_s)

    elements.append(Paragraph("【系统预警与风险提示】", section_s))
    warnings = data.get('warnings', [])
    if warnings:
        for warn in warnings:
            elements.append(Paragraph(f"⚠ {warn}", warn_s))
    else:
        elements.append(Paragraph("暂未触发预警阈值。", normal_s))

    from finance_agent.config import DEBT_RATIO_THRESHOLD
    if debt_ratio >= DEBT_RATIO_THRESHOLD:
        elements.append(Paragraph(
            f"⚠ 资产负债率 {debt_ratio}% 超过预警阈值 {DEBT_RATIO_THRESHOLD}%，"
            f"偿债风险较高，请重点关注现金流与短期债务结构。", warn_s))

    elements.append(Spacer(1, 12))
    elements.append(Paragraph("【财务状况深度总结】", section_s))
    elements.append(Paragraph(data.get('summary', '暂无总结信息'), normal_s))

    doc.build(elements)
    print(f"  [PDF] 报告已导出至: {output_path}")


def _add_score_card(elements, score_result: dict, fn: str,
                    section_s, normal_s):
    """在 PDF 中插入财务健康评分卡"""
    from reportlab.lib import colors
    from reportlab.platypus import Table, TableStyle, Paragraph, Spacer
    from reportlab.lib.styles import ParagraphStyle

    total = score_result.get("total", 0)
    grade = score_result.get("grade", "C")
    label = score_result.get("label", "")

    grade_color_map = {
        "A": "#27ae60", "B": "#2ecc71",
        "C": "#f39c12", "D": "#e67e22", "E": "#e74c3c"
    }
    grade_color = colors.HexColor(grade_color_map.get(grade, "#888888"))

    score_style = ParagraphStyle("SC", fontName=fn, fontSize=22,
                                  textColor=grade_color,
                                  alignment=1, spaceAfter=4)
    label_style = ParagraphStyle("SL", fontName=fn, fontSize=10,
                                  textColor=colors.HexColor("#555555"),
                                  alignment=1)

    elements.append(Paragraph("【财务健康评分】", section_s))
    elements.append(Paragraph(f"{total}/100  {grade}级  {label}", score_style))
    elements.append(Spacer(1, 8))

    # 分项得分表
    detail_data = [["维度", "得分", "满分", "评价"]]
    for d in score_result.get("details", []):
        detail_data.append([
            d["dimension"],
            str(d["score"]),
            str(d["max"]),
            d["comment"]
        ])

    dtbl = Table(detail_data, colWidths=[80, 45, 45, 300])
    dtbl.setStyle(TableStyle([
        ("BACKGROUND",    (0,0),(-1, 0), colors.HexColor("#2c3e50")),
        ("TEXTCOLOR",     (0,0),(-1, 0), colors.white),
        ("FONTNAME",      (0,0),(-1,-1), fn),
        ("FONTSIZE",      (0,0),(-1,-1), 9),
        ("ALIGN",         (0,0),( 2,-1), "CENTER"),
        ("ALIGN",         (3,1),( 3,-1), "LEFT"),
        ("VALIGN",        (0,0),(-1,-1), "MIDDLE"),
        ("BOTTOMPADDING", (0,0),(-1,-1), 7),
        ("TOPPADDING",    (0,0),(-1,-1), 7),
        ("ROWBACKGROUNDS",(0,1),(-1,-1),
         [colors.HexColor("#f9f9f9"), colors.white]),
        ("GRID",          (0,0),(-1,-1), 0.4, colors.HexColor("#cccccc")),
    ]))
    elements.append(dtbl)
    elements.append(Spacer(1, 14))
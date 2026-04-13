"""
scorer.py — 财务健康评分系统
基于分析报告的各项指标，计算 0-100 的综合评分及分项得分
"""


# ── 各维度评分规则 ────────────────────────────────────────────

def _score_debt_ratio(debt_ratio: float) -> tuple[int, str]:
    """资产负债率评分（满分30分）"""
    if debt_ratio <= 30:
        return 30, "资产结构非常健康，偿债压力极低"
    elif debt_ratio <= 50:
        score = int(30 - (debt_ratio - 30) * 0.5)
        return score, "资产结构良好，偿债能力充足"
    elif debt_ratio <= 70:
        score = int(20 - (debt_ratio - 50) * 0.7)
        return max(score, 6), "资产负债率偏高，需关注偿债风险"
    else:
        score = max(0, int(6 - (debt_ratio - 70) * 0.2))
        return score, "资产负债率过高，偿债风险较大"


def _score_risk_level(risk_level: str) -> tuple[int, str]:
    """综合风险等级评分（满分25分）"""
    mapping = {
        "低": (25, "综合风险可控，经营相对稳健"),
        "中": (15, "存在一定风险，建议持续关注"),
        "高": (5,  "风险较高，需谨慎评估"),
    }
    return mapping.get(risk_level, (10, "风险等级未知"))


def _score_profit(net_profit: str) -> tuple[int, str]:
    """盈利能力评分（满分25分）——基于文本关键词判断"""
    text = str(net_profit).lower()
    if any(kw in text for kw in ["亏损", "负", "-", "下滑", "减少"]):
        return 5, "净利润为负或下滑，盈利能力弱"
    elif any(kw in text for kw in ["增长", "提升", "增加", "上涨"]):
        return 22, "净利润保持增长，盈利能力强"
    elif any(kw in text for kw in ["持平", "稳定", "略"]):
        return 16, "净利润基本稳定"
    else:
        return 13, "盈利情况一般"


def _score_warnings(warnings: list) -> tuple[int, str]:
    """风险提示评分（满分20分）"""
    count = len(warnings)
    if count == 0:
        return 20, "无明显风险提示"
    elif count == 1:
        return 15, "存在1项风险提示"
    elif count == 2:
        return 10, "存在2项风险提示，需关注"
    elif count <= 4:
        return 5, f"存在{count}项风险提示，需重点关注"
    else:
        return 0, f"存在{count}项风险提示，风险集中"


# ── 综合评分 ──────────────────────────────────────────────────

def calculate_score(report: dict) -> dict:
    """
    输入 report_json，返回评分结果字典：
    {
        "total": 78,
        "grade": "B",
        "label": "财务状况良好",
        "details": [
            {"dimension": "偿债能力", "score": 18, "max": 30, "comment": "..."},
            ...
        ]
    }
    """
    debt_ratio  = float(report.get("debt_ratio", 50) or 50)
    risk_level  = report.get("risk_level", "中")
    net_profit  = report.get("net_profit", "")
    warnings    = report.get("warnings", [])

    s1, c1 = _score_debt_ratio(debt_ratio)
    s2, c2 = _score_risk_level(risk_level)
    s3, c3 = _score_profit(net_profit)
    s4, c4 = _score_warnings(warnings)

    total = s1 + s2 + s3 + s4

    if total >= 85:
        grade, label = "A", "财务状况优秀"
    elif total >= 70:
        grade, label = "B", "财务状况良好"
    elif total >= 55:
        grade, label = "C", "财务状况一般"
    elif total >= 40:
        grade, label = "D", "财务状况较差"
    else:
        grade, label = "E", "财务状况堪忧"

    return {
        "total": total,
        "grade": grade,
        "label": label,
        "details": [
            {"dimension": "偿债能力", "score": s1, "max": 30, "comment": c1},
            {"dimension": "风险控制", "score": s2, "max": 25, "comment": c2},
            {"dimension": "盈利能力", "score": s3, "max": 25, "comment": c3},
            {"dimension": "风险集中", "score": s4, "max": 20, "comment": c4},
        ]
    }


def print_score(score_result: dict):
    """在控制台打印评分卡"""
    total = score_result["total"]
    grade = score_result["grade"]
    label = score_result["label"]

    bar_filled = int(total / 100 * 30)
    bar = "█" * bar_filled + "░" * (30 - bar_filled)

    grade_color = {"A": "🟢", "B": "🟢", "C": "🟡", "D": "🔴", "E": "🔴"}
    icon = grade_color.get(grade, "⚪")

    print(f"\n  {'─'*20} 财务健康评分 {'─'*20}")
    print(f"  综合评分：{total}/100  {icon} {grade}级  {label}")
    print(f"  [{bar}]")
    print(f"\n  {'维度':<10} {'得分':>6} {'满分':>6}  {'评价'}")
    print(f"  {'─'*50}")
    for d in score_result["details"]:
        bar2 = "■" * int(d["score"] / d["max"] * 10) + "□" * (10 - int(d["score"] / d["max"] * 10))
        print(f"  {d['dimension']:<10} {d['score']:>4}/{d['max']:<4}  {d['comment']}")
    print(f"  {'─'*50}\n")
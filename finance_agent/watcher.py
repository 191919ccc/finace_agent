"""
watcher.py — 异常波动预警模块
功能：对比同一公司两次查询结果，检测关键指标变化并高亮预警
"""
import history as history_mod


# 触发预警的变化阈值
DEBT_CHANGE_THRESHOLD    = 5.0   # 资产负债率变化超过5个百分点
RISK_ESCALATION_MAP = {
    ("低", "中"): "⚠️  风险等级由【低】升至【中】",
    ("低", "高"): "🚨 风险等级由【低】急升至【高】",
    ("中", "高"): "🚨 风险等级由【中】升至【高】",
}


def _extract_debt(record: dict) -> float:
    try:
        return float(str(record.get("debt_ratio", 0)).replace("%", ""))
    except Exception:
        return 0.0


def check_anomaly(company_name: str):
    """
    在历史记录中找到该公司最近两条记录，对比关键指标变化。
    若有异常波动则打印预警，否则提示无变化。
    """
    history = history_mod._load()
    # 过滤出该公司的记录（模糊匹配）
    records = [e for e in history if company_name in e.get("company_name", "")]

    if len(records) < 2:
        print(f"\n  [波动检测] {company_name} 历史记录不足2条，无法对比。")
        print(f"  提示：查询同一公司两次后，再来查看波动情况。\n")
        return

    older = records[-2]
    newer = records[-1]

    print(f"\n  {'─'*20} 波动预警分析 {'─'*20}")
    print(f"  公司：{company_name}")
    print(f"  对比：{older['time']}  →  {newer['time']}")
    print(f"  {'─'*50}")

    alerts = []
    normals = []

    # ── 资产负债率变化 ──
    d_old = _extract_debt(older)
    d_new = _extract_debt(newer)
    d_change = d_new - d_old
    if abs(d_change) >= DEBT_CHANGE_THRESHOLD:
        direction = "↑上升" if d_change > 0 else "↓下降"
        severity  = "🚨" if abs(d_change) >= 10 else "⚠️ "
        alerts.append(
            f"{severity} 资产负债率 {d_old}% → {d_new}%  "
            f"({direction} {abs(d_change):.1f}个百分点)"
        )
    else:
        normals.append(f"  ✓ 资产负债率基本稳定（{d_old}% → {d_new}%）")

    # ── 风险等级变化 ──
    r_old = older.get("risk_level", "")
    r_new = newer.get("risk_level", "")
    if r_old != r_new:
        msg = RISK_ESCALATION_MAP.get((r_old, r_new))
        if msg:
            alerts.append(msg)
        else:
            normals.append(f"  ✓ 风险等级变化：{r_old} → {r_new}（有所改善）")
    else:
        normals.append(f"  ✓ 风险等级未变（{r_new}）")

    # ── 输出 ──
    if alerts:
        print(f"\n  【发现 {len(alerts)} 项异常波动】")
        for a in alerts:
            print(f"    {a}")
    else:
        print(f"\n  ✅ 未发现明显异常波动")

    if normals:
        print(f"\n  【指标稳定项】")
        for n in normals:
            print(n)

    print(f"\n  最新摘要：{newer.get('summary','无')[:80]}...")
    print(f"  {'─'*50}\n")


def watch_menu():
    """波动检测入口：让用户输入公司名后执行对比"""
    print("\n  【异常波动检测】")
    print("  输入公司名，系统将对比该公司最近两次查询结果")
    company = input("  请输入公司名称: ").strip()
    if company:
        check_anomaly(company)
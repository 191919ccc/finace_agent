"""
history.py — 历史查询记录模块
功能：将每次分析结果持久化到 query_history.json，支持列表查看和详情回溯
"""
import json
import os
import time

HISTORY_FILE = "query_history.json"


def _load() -> list:
    if not os.path.exists(HISTORY_FILE):
        return []
    try:
        with open(HISTORY_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return []


def _save(data: list):
    with open(HISTORY_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def add(report: dict, pdf_path: str = ""):
    """将一次分析结果追加到历史记录"""
    history = _load()
    entry = {
        "id":           len(history) + 1,
        "time":         time.strftime("%Y-%m-%d %H:%M:%S"),
        "company_name": report.get("company_name", "未知"),
        "debt_ratio":   report.get("debt_ratio", 0),
        "risk_level":   report.get("risk_level", "N/A"),
        "revenue":      report.get("revenue", "N/A"),
        "net_profit":   report.get("net_profit", "N/A"),
        "summary":      report.get("summary", ""),
        "warnings":     report.get("warnings", []),
        "pdf_path":     pdf_path,
    }
    history.append(entry)
    _save(history)


def list_all():
    """打印历史记录列表"""
    history = _load()
    if not history:
        print("  [历史] 暂无查询记录。")
        return

    risk_icon = {"高": "🔴", "中": "🟡", "低": "🟢"}
    print(f"\n  {'#':<4} {'时间':<20} {'公司名称':<14} {'资产负债率':>10} {'风险'}")
    print("  " + "─" * 56)
    for e in reversed(history[-20:]):   # 最近20条，倒序显示
        icon = risk_icon.get(e.get("risk_level", ""), "⚪")
        print(f"  {e['id']:<4} {e['time']:<20} {e['company_name']:<14} "
              f"{str(e.get('debt_ratio','?'))+'%':>10}  {icon} {e.get('risk_level','')}")
    print()


def get_detail(record_id: int):
    """打印某条历史记录的详情"""
    history = _load()
    for e in history:
        if e["id"] == record_id:
            print(f"\n{'─'*48}")
            print(f"  #{e['id']}  {e['company_name']}  [{e['time']}]")
            print(f"{'─'*48}")
            print(f"  营业收入：{e.get('revenue')}")
            print(f"  净利润：  {e.get('net_profit')}")
            print(f"  资产负债率：{e.get('debt_ratio')}%")
            print(f"  风险等级：{e.get('risk_level')}")
            print(f"  摘要：{e.get('summary','无')}")
            if e.get("warnings"):
                print("  风险提示：")
                for w in e["warnings"]:
                    print(f"    ⚠ {w}")
            if e.get("pdf_path") and os.path.exists(e["pdf_path"]):
                print(f"  PDF报告：{e['pdf_path']}")
            else:
                print("  PDF报告：（文件已移动或删除）")
            print()
            return
    print(f"  [历史] 未找到编号 #{record_id} 的记录。")


def clear():
    _save([])
    print("  [历史] 已清空所有历史记录。")
"""
peer_compare.py — 同行业自动对标模块
功能：查完一家公司后，自动用大模型找出同行业3家竞争对手，
      并发搜索分析后生成对比报告
"""
import os
import json
from openai import OpenAI

from finance_agent.config import ARK_API_KEY, BASE_URL, MODEL


def find_peers(company_name: str) -> list[str]:
    """
    调用大模型，自动查找该公司同行业的主要竞争对手（3家）
    返回公司名列表
    """
    os.environ.pop('http_proxy', None)
    os.environ.pop('https_proxy', None)

    client = OpenAI(api_key=ARK_API_KEY, base_url=BASE_URL, timeout=20.0)

    prompt = f"""请列出【{company_name}】在A股或港股市场上，同行业中最具代表性的3家竞争对手公司名称。

要求：
1. 仅返回 JSON 数组，不要有任何其他文字
2. 使用股票市场通用的中文公司名称
3. 按市值/知名度排序，最具代表性的排第一
4. 不要包含 {company_name} 自身

格式示例：["公司A", "公司B", "公司C"]
"""

    try:
        response = client.chat.completions.create(
            model=MODEL,
            messages=[{"role": "user", "content": prompt}],
            max_tokens=80,
        )
        content = response.choices[0].message.content.strip()
        if "```" in content:
            content = content.split("```")[1].replace("json","").strip()

        peers = json.loads(content)
        if isinstance(peers, list):
            return [p for p in peers if isinstance(p, str)][:3]
        return []

    except Exception as e:
        print(f"  [同行业查找] 自动识别失败：{e}")
        return []


def auto_peer_compare(company_name: str, main_report: dict):
    """
    自动对标完整流程：
    1. 找出3家同行业公司
    2. 并发搜索分析
    3. 将主公司 + 竞品合并生成对比报告
    """
    from compare import fetch_all, generate_compare_pdf
    import time

    print(f"\n  [同行业对标] 正在查找 {company_name} 的同行业竞争对手...")
    peers = find_peers(company_name)

    if not peers:
        print("  [同行业对标] 未能自动识别竞争对手，请使用模式3手动输入。")
        return

    print(f"  ✓ 自动识别竞争对手：{' | '.join(peers)}")
    confirm = input("  确认对标这些公司？(Enter确认 / 输入修正): ").strip()
    if confirm:
        peers = [p.strip() for p in confirm.replace("，",",").split(",") if p.strip()]

    # 并发获取竞品数据
    peer_reports = fetch_all(peers)

    if not peer_reports:
        print("  [同行业对标] 竞品数据获取失败。")
        return

    # 合并主公司 + 竞品
    all_reports = [main_report] + peer_reports

    ts  = time.strftime("%Y%m%d_%H%M%S")
    out = f"./pdf/Peer_Compare_{company_name}_{'_'.join(peers[:2])}_{ts}.pdf"

    print(f"\n  [同行业对标] 正在生成对标报告...")
    generate_compare_pdf(all_reports, output_path=out)

    # 控制台排名
    from scorer import calculate_score
    scored = []
    for r in all_reports:
        s = calculate_score(r)
        scored.append((r.get("company_name","?"), s["total"], s["grade"], s["label"]))

    scored.sort(key=lambda x: x[1], reverse=True)

    print(f"\n  {'─'*20} 同行业排名 {'─'*20}")
    print(f"  {'排名':<4} {'公司':<14} {'评分':>6}  {'等级'}  {'评价'}")
    print(f"  {'─'*52}")
    grade_icon = {"A":"🟢","B":"🟢","C":"🟡","D":"🔴","E":"🔴"}
    for i, (name, score, grade, label) in enumerate(scored, 1):
        crown = "👑 " if i == 1 else f"  {i}. "
        icon  = grade_icon.get(grade, "⚪")
        print(f"  {crown}{name:<12} {score:>5}分  {icon} {grade}  {label}")
    print(f"\n  对标报告已保存：{out}\n")
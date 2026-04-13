"""
main.py — 财务分析智能体系统（v3.0 完整版）
新增：
  - 自然语言输入理解（NLP解析公司名）
  - 财务健康评分（0-100分 + 分项得分）
  - 同行业自动对标
  - 异常波动检测
"""
import os, re, time

for _v in ['http_proxy','https_proxy','HTTP_PROXY','HTTPS_PROXY','all_proxy','ALL_PROXY']:
    os.environ.pop(_v, None)

import cache as cache_mod
import history as history_mod
from progress import Spinner, ProgressBar
from scorer import calculate_score, print_score
from watcher import watch_menu
from nlp_input import smart_input
from tools import web_search_real, extract_pdf_text
from agent_logic import get_financial_analysis
from pdf_exporter import generate_report_pdf
from compare import fetch_all, generate_compare_pdf
from qa import start_qa_session


def _print_banner():
    print("\n" + "═" * 50)
    print("       财务分析智能体系统  ")
    print("═" * 50)
    print("  1. 智能搜索分析（支持自然语言输入）")
    print("  2. 上传本地 PDF 年报")
    print("  3. 多公司横向对比分析")
    print("  4. 同行业自动对标          ")
    print("  5. 异常波动检测            ")
    print("  6. 历史查询记录")
    print("  7. 缓存管理")
    print("  0. 退出")
    print("─" * 50)


def _analyze_and_export(raw_data: str, trigger_peer=False):
    """核心分析流程：模型分析 → 评分 → PDF → 历史 → 追问/对标"""
    pb = ProgressBar(["数据准备", "模型分析", "健康评分", "生成报告"])
    pb.next()

    try:
        # step2 模型分析
        sp = Spinner("大模型财务分析中")
        sp.start()
        report_json = get_financial_analysis(raw_data)
        sp.stop("分析完成")
        pb.next()

        # step3 健康评分
        score_result = calculate_score(report_json)
        report_json["health_score"] = score_result
        pb.next()

        # 控制台摘要 + 评分
        risk_icon = {"高":"🔴","中":"🟡","低":"🟢"}.get(report_json.get('risk_level',''),"⚪")
        print(f"\n  {'─'*22} 财务摘要 {'─'*22}")
        print(f"  公司名称：{report_json.get('company_name')}")
        print(f"  营业收入：{report_json.get('revenue')}")
        print(f"  净利润：  {report_json.get('net_profit')}")
        print(f"  资产负债率：{report_json.get('debt_ratio')}%")
        print(f"  风险等级：{risk_icon} {report_json.get('risk_level')}")

        print_score(score_result)

        # step4 生成 PDF
        sp2 = Spinner("生成 PDF 报告")
        sp2.start()
        ts  = time.strftime("%Y%m%d_%H%M%S")
        out = f"./pdf/Finance_Report_{report_json.get('company_name','Unknown')}_{ts}.pdf"
        generate_report_pdf(report_json, output_path=out)
        sp2.stop(f"报告已保存：{out}")
        pb.done()

        history_mod.add(report_json, pdf_path=out)

        # 后续操作菜单
        print("  后续操作：")
        print("  a. 追问分析")
        if trigger_peer:
            print("  b. 同行业自动对标")
        print("  Enter 返回主菜单")

        follow = input("  请选择: ").strip().lower()
        if follow == 'a':
            start_qa_session(report_json)
        elif follow == 'b' and trigger_peer:
            from peer_compare import auto_peer_compare
            auto_peer_compare(report_json.get("company_name",""), report_json)

    except Exception as e:
        import traceback
        print(f"\n  [崩溃] 运行出错: {e}")
        traceback.print_exc()


def mode_smart_search():
    """模式1：自然语言输入 → 自动解析 → 单查或对比"""
    result = smart_input()
    companies = result.get("companies", [])
    mode      = result.get("mode", "unknown")

    if not companies or mode == "unknown":
        print("  [提示] 未能识别公司名称，请重试。")
        return

    if mode == "compare" and len(companies) > 1:
        # 直接触发多公司对比
        print(f"\n  识别为对比模式，将对比：{' vs '.join(companies)}")
        _run_compare(companies)
        return

    # 单公司模式
    company = companies[0]
    raw = cache_mod.get(company)
    if not raw:
        sp = Spinner(f"联网搜索 {company}")
        sp.start()
        raw = web_search_real(company)
        if not raw or any(k in raw for k in ["失败","未找到","错误","超时"]):
            sp.stop()
            print(f"\n  [错误] 数据获取失败：{raw}")
            return
        cache_mod.set(company, raw)
        sp.stop(f"{company} 数据获取成功")

    _analyze_and_export(raw, trigger_peer=True)


def mode_pdf():
    path = input("\n  请拖入或输入 PDF 文件路径: ").strip().replace('"','')
    sp = Spinner(f"解析 {os.path.basename(path)}")
    sp.start()
    raw = extract_pdf_text(path)
    if not raw or any(k in raw for k in ["失败","错误"]):
        sp.stop()
        print(f"\n  [错误] PDF 解析失败：{raw}")
        return
    sp.stop("PDF 解析完成")
    _analyze_and_export(raw)


def _run_compare(companies: list):
    print(f"\n  将对比 {len(companies)} 家公司：{' | '.join(companies)}")
    reports = fetch_all(companies)
    if not reports:
        print("  [错误] 所有公司数据获取失败。"); return

    sp = Spinner("生成横向对比报告")
    sp.start()
    ts  = time.strftime("%Y%m%d_%H%M%S")
    out = f"Compare_Report_{'_'.join(r.get('company_name','?') for r in reports[:3])}_{ts}.pdf"
    generate_compare_pdf(reports, output_path=out)
    sp.stop(f"对比报告已保存：{out}")

    for r in reports:
        history_mod.add(r, pdf_path=out)

    # 带评分的排名
    from scorer import calculate_score
    risk_icon = {"高":"🔴","中":"🟡","低":"🟢"}
    print(f"\n  {'─'*22} 对比排名（按评分） {'─'*22}")
    print(f"  {'公司':<14} {'评分':>6}  {'资产负债率':>10}  {'风险'}")
    print("  " + "─" * 48)
    scored = sorted(reports,
                    key=lambda r: calculate_score(r)["total"],
                    reverse=True)
    for i, r in enumerate(scored, 1):
        s    = calculate_score(r)
        icon = risk_icon.get(r.get('risk_level',''),'⚪')
        crown = "👑" if i == 1 else f" {i}."
        print(f"  {crown} {r.get('company_name','?'):<12} "
              f"{s['total']:>5}分  "
              f"{str(r.get('debt_ratio','N/A'))+'%':>10}  "
              f"{icon} {r.get('risk_level','?')}")
    print()

    ans = input("  是否对某家公司进行深度追问？输入公司名或回车跳过: ").strip()
    if ans:
        matched = next((r for r in reports if ans in r.get("company_name","")), None)
        if matched:
            start_qa_session(matched)


def mode_compare():
    print("\n  请输入要对比的公司名称，用逗号/空格分隔")
    print("  也可以用自然语言：腾讯和阿里谁更稳健")
    raw_in = input("  > ").strip()

    # 尝试自然语言解析
    from nlp_input import parse_input
    parsed = parse_input(raw_in)
    companies = parsed.get("companies", [])

    if not companies:
        companies = [c.strip() for c in re.split(r"[,，、\s]+", raw_in) if c.strip()]

    if len(companies) < 2:
        print("  [提示] 至少需要2家公司。"); return

    _run_compare(companies)


def mode_peer():
    """模式4：同行业自动对标"""
    result = smart_input("  请输入要分析的公司: ")
    companies = result.get("companies", [])
    if not companies:
        return

    company = companies[0]
    raw = cache_mod.get(company)
    if not raw:
        sp = Spinner(f"联网搜索 {company}")
        sp.start()
        raw = web_search_real(company)
        if not raw or any(k in raw for k in ["失败","未找到","错误","超时"]):
            sp.stop()
            print(f"\n  [错误] 数据获取失败：{raw}")
            return
        cache_mod.set(company, raw)
        sp.stop(f"{company} 数据获取成功")

    sp = Spinner("大模型财务分析中")
    sp.start()
    report_json = get_financial_analysis(raw)
    sp.stop("分析完成")

    history_mod.add(report_json)

    from peer_compare import auto_peer_compare
    auto_peer_compare(company, report_json)


def mode_history():
    history_mod.list_all()
    detail_id = input("  输入编号查看详情（直接回车返回）: ").strip()
    if detail_id.isdigit():
        history_mod.get_detail(int(detail_id))


def mode_cache():
    print("\n  a. 查看所有缓存  b. 清空所有缓存  c. 返回")
    sub = input("  请选择: ").strip().lower()
    if sub == 'a':
        cache_mod.list_all()
    elif sub == 'b':
        if input("  确认清空？(y/N): ").strip().lower() == 'y':
            cache_mod.clear()


def main():
    print("\n  欢迎使用财务分析智能体")
    while True:
        _print_banner()
        choice = input("  请输入选项: ").strip()

        if   choice == '1': mode_smart_search()
        elif choice == '2': mode_pdf()
        elif choice == '3': mode_compare()
        elif choice == '4': mode_peer()
        elif choice == '5': watch_menu()
        elif choice == '6': mode_history()
        elif choice == '7': mode_cache()
        elif choice == '0':
            print("\n  感谢使用，再见！\n"); break
        else:
            print("  [提示] 无效选项。")

        input("\n  按 Enter 返回主菜单...")


if __name__ == "__main__":
    main()
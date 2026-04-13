"""
qa.py — 报告后追问对话模块
功能：分析完成后进入对话模式，用户可针对报告内容追问
      （如"这个负债率在行业里高吗？""有什么改善建议？"）
"""
import os
from openai import OpenAI
from finance_agent.config import ARK_API_KEY, BASE_URL, MODEL


def build_system_prompt(report: dict) -> str:
    """根据分析报告构建系统提示词，让模型扮演专属财务顾问"""
    warnings_text = "\n".join(f"- {w}" for w in report.get("warnings", []))
    return f"""你是一位专业的企业财务分析顾问，你刚刚完成了对【{report.get('company_name', '该公司')}】的财务体检分析。

以下是本次分析的报告摘要，请基于此回答用户的追问：

━━━━━━ 财务报告摘要 ━━━━━━
公司名称：{report.get('company_name', 'N/A')}
营业收入：{report.get('revenue', 'N/A')}
净利润：  {report.get('net_profit', 'N/A')}
资产负债率：{report.get('debt_ratio', 'N/A')}%
综合风险等级：{report.get('risk_level', 'N/A')}

财务总结：
{report.get('summary', '暂无')}

主要风险提示：
{warnings_text or '无'}
━━━━━━━━━━━━━━━━━━━━

回答要求：
1. 基于上述数据进行专业、客观的分析，不要虚构数据
2. 如涉及行业对比，请说明参考依据
3. 语言简洁易懂，避免过度堆砌专业术语
4. 若用户问到报告中没有的数据，诚实说明"当前报告暂无该数据"
"""


def start_qa_session(report: dict):
    """
    启动针对指定报告的追问对话，输入 'q' 或 '退出' 结束会话
    """
    os.environ.pop('http_proxy',  None)
    os.environ.pop('https_proxy', None)

    client = OpenAI(api_key=ARK_API_KEY, base_url=BASE_URL, timeout=60.0)

    system_prompt = build_system_prompt(report)
    messages = [{"role": "system", "content": system_prompt}]

    company = report.get('company_name', '该公司')
    print(f"\n{'─'*50}")
    print(f"  📊 已进入【{company}】财务报告追问模式")
    print(f"  输入问题直接提问，输入 q 退出对话")
    print(f"{'─'*50}")
    print("  示例问题：")
    print("    • 这个资产负债率在同行业里算高吗？")
    print("    • 有什么具体的改善建议？")
    print("    • 这家公司值得投资吗？")
    print(f"{'─'*50}\n")

    while True:
        try:
            user_input = input("  你：").strip()
        except (EOFError, KeyboardInterrupt):
            print("\n  [已退出追问模式]")
            break

        if not user_input:
            continue
        if user_input.lower() in ('q', 'quit', '退出', 'exit'):
            print("  [已退出追问模式]")
            break

        messages.append({"role": "user", "content": user_input})

        print("  顾问：", end="", flush=True)
        try:
            # 使用流式输出，逐字打印更流畅
            stream = client.chat.completions.create(
                model=MODEL,
                messages=messages,
                stream=True,
            )
            full_reply = ""
            for chunk in stream:
                delta = chunk.choices[0].delta
                if delta.content:
                    print(delta.content, end="", flush=True)
                    full_reply += delta.content
            print("\n")

            # 将回答加入上下文，支持多轮追问
            messages.append({"role": "assistant", "content": full_reply})

        except Exception as e:
            print(f"\n  [错误] 追问失败：{e}\n")
            messages.pop()   # 移除刚才加入的用户消息，避免上下文污染
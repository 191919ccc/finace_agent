import os
import json
from openai import OpenAI
from finance_agent.config import ARK_API_KEY, BASE_URL, MODEL


def get_financial_analysis(search_results):
    """
    将搜索/解析到的非结构化文本交给大模型进行财务指标提取，
    使用 OpenAI 兼容 SDK 调用火山引擎 chat/completions 端点。
    """
    # 禁用系统代理，防止连接火山服务器超时
    os.environ['http_proxy'] = ''
    os.environ['https_proxy'] = ''

    client = OpenAI(
        api_key=ARK_API_KEY,
        base_url=BASE_URL,   # 火山引擎 OpenAI 兼容地址
        timeout=60.0
    )

    system_prompt = """
你是一个财务数据提取专家。我会给你一段关于某公司财务状况的文本（可能来自联网搜索或年报PDF）。
请从中提取出该公司的财务指标，并严格按以下 JSON 格式返回，不要添加任何 Markdown 或额外说明：
{
  "company_name": "公司全称",
  "revenue": "营收数据（含年份，如：2023年营业收入1234亿元）",
  "net_profit": "净利润数据（含年份）",
  "debt_ratio": 72.5,
  "risk_level": "高/中/低",
  "summary": "不超过200字的财务状况总结",
  "warnings": ["风险点1", "风险点2"]
}
特别注意：
- debt_ratio（资产负债率）必须是纯数字，例如 72.5，不含百分号
- 搜不到具体数字时根据上下文合理推断，或填 0
- risk_level 只能填 高、中、低 之一
"""

    response = client.chat.completions.create(
        model=MODEL,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user",   "content": f"以下是财务数据原文：\n\n{search_results}"}
        ]
    )

    content = response.choices[0].message.content

    # 去除模型可能返回的 Markdown 代码块标签
    if "```json" in content:
        content = content.split("```json")[1].split("```")[0].strip()
    elif "```" in content:
        content = content.split("```")[1].split("```")[0].strip()

    return json.loads(content)
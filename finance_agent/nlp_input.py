"""
nlp_input.py — 自然语言输入理解模块
功能：用户可以用口语化表达输入查询意图，模型自动提取公司名称
示例：
  "帮我查一下茅台最近怎么样"     → 贵州茅台
  "A股白酒龙头"                  → 贵州茅台
  "腾讯和阿里谁更好"             → ["腾讯", "阿里巴巴"]（触发对比模式）
  "分析一下比亚迪的财务情况"      → 比亚迪
"""
import json
import os
from openai import OpenAI
from finance_agent.config import ARK_API_KEY, BASE_URL, MODEL


SYSTEM_PROMPT = """你是一个企业财务查询意图识别助手。
用户会用自然语言描述他想查询的公司，你需要从中提取出规范的中文公司名称。

规则：
1. 返回格式严格为 JSON，不要有任何其他文字
2. 如果识别到1家公司：{"mode": "single", "companies": ["贵州茅台"]}
3. 如果识别到多家公司（用于对比）：{"mode": "compare", "companies": ["腾讯", "阿里巴巴"]}
4. 使用股票市场通用的完整公司名（如"贵州茅台"而非"茅台"，"比亚迪股份"可简化为"比亚迪"）
5. 如果实在无法识别出公司名，返回：{"mode": "unknown", "companies": []}

常见映射参考：
- 茅台 / 飞天茅台 → 贵州茅台
- 腾讯 / TX → 腾讯控股
- 阿里 / 淘宝母公司 → 阿里巴巴
- 白酒龙头 → 贵州茅台
- 新能源汽车龙头 → 比亚迪
- 宁德 → 宁德时代
"""


def parse_input(user_text: str) -> dict:
    """
    解析自然语言输入，返回：
    {"mode": "single"/"compare"/"unknown", "companies": [...]}
    """
    # 先做简单规则匹配，避免不必要的 API 调用
    user_text = user_text.strip()

    # 如果输入本身就是简单公司名（无空格、无动词），直接返回
    simple_keywords = ["查", "帮", "分析", "看看", "怎么样", "如何", "对比",
                       "比较", "和", "与", "VS", "vs", "PK", "pk"]
    is_natural = any(kw in user_text for kw in simple_keywords)

    if not is_natural and len(user_text) <= 10:
        # 直接当作公司名处理
        return {"mode": "single", "companies": [user_text], "raw": user_text}

    # 调用模型解析
    os.environ.pop('http_proxy', None)
    os.environ.pop('https_proxy', None)

    try:
        client = OpenAI(api_key=ARK_API_KEY, base_url=BASE_URL, timeout=20.0)
        response = client.chat.completions.create(
            model=MODEL,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user",   "content": user_text}
            ],
            max_tokens=100,
        )
        content = response.choices[0].message.content.strip()
        # 去掉可能的 markdown 标签
        if "```" in content:
            content = content.split("```")[1].replace("json", "").strip()

        result = json.loads(content)
        result["raw"] = user_text
        return result

    except Exception as e:
        # 解析失败时回退：直接把输入当公司名
        return {"mode": "single", "companies": [user_text],
                "raw": user_text, "fallback": True}


def smart_input(prompt: str = "  请输入公司名称或自然语言描述: ") -> dict:
    """
    统一入口：打印提示、读取输入、解析并返回结果
    同时在控制台回显解析结果，让用户确认
    """
    print("\n  💡 支持自然语言，例如：")
    print("     • 帮我查一下茅台最近怎么样")
    print("     • 腾讯和阿里谁更稳健")
    print("     • A股新能源龙头")
    print("     • 比亚迪（直接输入公司名也可以）\n")

    user_text = input(prompt).strip()
    if not user_text:
        return {"mode": "unknown", "companies": [], "raw": ""}

    result = parse_input(user_text)

    if result.get("fallback"):
        return result

    companies = result.get("companies", [])
    mode      = result.get("mode", "unknown")

    if mode == "unknown" or not companies:
        print("  [提示] 未能识别出公司名称，请直接输入公司名。")
        return result

    if mode == "compare":
        print(f"  ✓ 识别为【对比模式】：{' vs '.join(companies)}")
    else:
        print(f"  ✓ 识别公司：{companies[0]}")

    confirm = input("  确认？(Enter确认 / 输入修正后的名称): ").strip()
    if confirm:
        result["companies"] = [c.strip() for c in confirm.replace("，",",").split(",")]
        result["mode"] = "compare" if len(result["companies"]) > 1 else "single"

    return result
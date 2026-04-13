import os
import requests
import urllib3
from requests.adapters import HTTPAdapter
from PyPDF2 import PdfReader

# 屏蔽 SSL 警告（仅实验环境使用）
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)


def _make_session():
    """
    创建禁用 SSL 验证、带重试机制的 Session。
    解决国内网络环境下 SSLEOFError 的问题。
    """
    session = requests.Session()
    adapter = HTTPAdapter(max_retries=urllib3.Retry(
        total=3, backoff_factor=1,
        status_forcelist=[500, 502, 503, 504]
    ))
    session.mount("https://", adapter)
    session.mount("http://",  adapter)
    return session


def web_search_real(company_name):
    """
    【实验任务】Web Search 工具集成
    功能：通过火山引擎内置 web_search 工具获取实时互联网财务信息
    注意：必须使用 /api/v3/responses 端点，而非 chat/completions
    """
    from finance_agent.config import ARK_API_KEY, SEARCH_URL, MODEL

    # 完全移除代理环境变量（赋空字符串无效，必须 pop）
    for var in ['http_proxy', 'https_proxy', 'HTTP_PROXY', 'HTTPS_PROXY',
                'all_proxy', 'ALL_PROXY']:
        os.environ.pop(var, None)

    headers = {
        "Authorization": f"Bearer {ARK_API_KEY}",
        "Content-Type":  "application/json",
    }

    # 构造财务分析专用搜索提示词
    query = (
        f"请搜索并生成一份【{company_name}】的财务体检摘要，"
        f"重点包含以下指标（注明数据来源年份）：\n"
        f"- 营业收入（近两年）\n"
        f"- 净利润（近两年）\n"
        f"- 资产负债率\n"
        f"- 毛利率、净利率\n"
        f"- 主要风险点\n"
        f"无法查到的数据请标注'无公开数据'，不要虚构数字。"
    )

    # 按实验文档要求构造请求体
    # 关键点：使用 tools + input 格式，而非 messages 格式
    data = {
        "model": MODEL,
        "tools": [
            {"type": "web_search"}   # 声明启用内置联网搜索工具
        ],
        "input": [
            {
                "role": "user",
                "content": [
                    {
                        "type": "input_text",
                        "text": query
                    }
                ]
            }
        ],
        "thinking": {
            "type": "enabled"        # 启用深度思考
        }
    }

    try:
        print(f"  [联网] 正在调用火山引擎 Web Search 检索：{company_name}...")
        session = _make_session()
        response = session.post(
            SEARCH_URL, headers=headers, json=data,
            timeout=90,
            verify=False   # ← 关闭 SSL 证书校验，解决国内 SSLEOFError
        )
        response.raise_for_status()
        result = response.json()

        # 从 responses API 的 output 字段中提取文本内容
        output_text = ""
        for item in result.get("output", []):
            if item.get("type") == "message":
                for block in item.get("content", []):
                    if block.get("type") == "output_text":
                        output_text += block.get("text", "")

        if not output_text.strip():
            return f"未能从联网搜索中获取 {company_name} 的有效财务数据。"

        return output_text

    except requests.exceptions.SSLError as e:
        return f"SSL连接仍然失败（请关闭杀毒软件的HTTPS扫描功能后重试）: {e}"
    except requests.exceptions.Timeout:
        return "联网搜索超时，请检查网络连接后重试。"
    except requests.exceptions.HTTPError as e:
        return f"API 请求失败 (HTTP {e.response.status_code})：{e.response.text[:200]}"
    except Exception as e:
        return f"联网搜索执行失败: {str(e)}"


def extract_pdf_text(file_path):
    """
    【实验任务】PDF上传模式的自动解析功能
    功能：从指定的PDF文件（如企业年报）中提取文本内容
    """
    if not os.path.exists(file_path):
        return "错误：找不到指定的PDF文件路径。"

    try:
        reader = PdfReader(file_path)
        content = ""
        # 遍历前10页提取关键财务信息，避免文本过长超出模型 Token 限制
        for i, page in enumerate(reader.pages[:10]):
            text = page.extract_text()
            if text:
                content += f"\n--- 第 {i+1} 页 ---\n{text}"

        if not content.strip():
            return "错误：未能从PDF中提取到有效文本内容（可能是扫描件，请上传可复制文字的PDF）。"

        return content

    except Exception as e:
        return f"PDF解析异常: {str(e)}"
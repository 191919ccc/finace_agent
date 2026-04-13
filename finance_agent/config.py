import os

# API 密钥读取+校验
ARK_API_KEY = os.getenv('ARK_API_KEY')
if not ARK_API_KEY:
    raise ValueError("请先设置环境变量ARK_API_KEY，Windows用set ARK_API_KEY=你的密钥，Mac/Linux用export ARK_API_KEY=你的密钥")

# 模型 ID
MODEL = "doubao-seed-2-0-pro-260215"  # 搜索、分析复用同一个模型即可，有需求再拆分

# API 地址
SEARCH_URL = "https://ark.cn-beijing.volces.com/api/v3/responses"        # 联网搜索专用
FORMAT_URL = "https://ark.cn-beijing.volces.com/api/v3/chat/completions"  # 普通对话/格式化专用
BASE_URL   = "https://ark.cn-beijing.volces.com/api/v3"                   # OpenAI SDK 初始化用

# 请求头
HEADERS = {
    "Authorization": f"Bearer {ARK_API_KEY}",
    "Content-Type":  "application/json",
}

# 财务预警阈值
DEBT_RATIO_THRESHOLD = 70.0   # 资产负债率超过 70% 触发预警
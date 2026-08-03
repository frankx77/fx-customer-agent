# -*- coding: utf-8 -*-
"""全局可配置参数。所有记忆系统的阈值集中在这里，方便调参。"""
import json
import os

# ===== 最近窗口 Memory（功能1）=====
# recent 中最多保留多少「轮」对话。一轮 = 一条 user + 一条 assistant。
RECENT_WINDOW = 10

# ===== Token 控制（功能3）=====
# DeepSeek-Chat 最大上下文约 64K，预留 4K 给模型回复。
MAX_TOKENS = 60000
# 当 system + summary + profile + recent + 当前问题的 token 达到此阈值，
# 触发 LLM 摘要压缩，作为安全阀（一般设为 MAX_TOKENS 的 ~83%）。
SUMMARY_TRIGGER_TOKENS = 50000
# 压缩时，recent 中保留最近多少轮不进 summary（其余更早的进 summary）。
SUMMARY_KEEP_RECENT = 6

# ===== tiktoken =====
# DeepSeek 实际用自有 tokenizer，这里用 cl100k_base 近似估算，业界通用做法。
TIKTOKEN_ENCODING = "cl100k_base"

# ===== LLM 模型配置 =====
# 主对话模型
CHAT_MODEL = "deepseek-chat"
CHAT_TEMPERATURE = 1.0

# 摘要 / 画像抽取用的模型（可换更便宜的，这里复用主模型）
SUMMARY_MODEL = "deepseek-chat"
SUMMARY_TEMPERATURE = 0.3

PROFILE_MODEL = "deepseek-chat"
PROFILE_TEMPERATURE = 0.2

# ===== Redis =====
# 支持环境变量覆盖（Docker 部署时 REDIS_HOST=redis）
REDIS_HOST = os.getenv("REDIS_HOST", "localhost")
REDIS_PORT = int(os.getenv("REDIS_PORT", "6379"))

# ===== RAG =====
# embedding 模型（本地加载）
EMBEDDING_MODEL = "BAAI/bge-small-zh-v1.5"
# Chroma 向量库持久化目录
CHROMA_DIR = os.path.join(os.path.dirname(__file__), "vector_store")
# Chroma collection 名称
CHROMA_COLLECTION = "knowledge"
# 检索返回的 chunk 数量（最终给 LLM 看的条数）
RAG_TOP_K = 3
# 轻量重排序：初始召回数（粗排），会再精排到 RAG_TOP_K
RAG_RECALL_K = 8
# 检索相似度阈值（0-1），融合分低于此值判定为"没查到相关内容"
RAG_SIMILARITY_THRESHOLD = 0.4
# 工具循环 token 预警线（达到则强制收尾）
TOOL_LOOP_TOKEN_LIMIT = 55000

# ===== 意图路由（何时调用 RAG/工具）=====
# 向量兜底仅做保守采纳：bge 短句相似度分布偏高（0.5-0.6 是灰色地带），
# 阈值设高避免误判；同时要求最高分与次高分拉开差距，防两可。
ROUTER_INTENT_THRESHOLD = 0.6
# 最高分 - 次高分 必须 ≥ 此值，否则视为意图模糊 → unknown
ROUTER_INTENT_MARGIN = 0.05
# 追问改写触发条件：本轮 query 长度小于此值且有多轮上下文 → 拼上上一问再检索
ROUTER_REWRITE_MIN_LEN = 12

# 订单类关键词（优先级最高：命中即 order，混合问题走工具循环由 LLM 补调知识库）
ROUTER_ORDER_KEYWORDS = [
    "订单", "查单", "申请退款", "订单退款", "取消订单",
    "物流到哪", "到哪了", "签收", "发货了吗",
]

# 知识/政策类关键词（知识库四文档覆盖：物流/支付/退货/会员）
# 注意：不放大白话疑问词（吗/怎么/多少），它们交给向量兜底，避免误伤闲聊
ROUTER_KNOWLEDGE_KEYWORDS = [
    "包邮", "运费", "快递费", "配送", "时效", "发货时间", "多久发货",
    "支付", "付款", "花呗", "白条", "发票", "优惠券", "满减",
    "退货", "退换", "退货运费", "到账", "赠品", "保修", "质保",
    "会员", "积分", "等级", "权益", "升级", "生日",
    "政策", "规则", "条件", "流程",
]

# 闲聊类关键词（命中且句子很短【纯寒暄】才判 chat，长句带业务词会落到下面规则）
ROUTER_CHAT_KEYWORDS = [
    "你好", "您好", "早上好", "下午好", "晚上好", "嗨",
    "谢谢", "感谢", "辛苦", "再见", "拜拜", "在吗",
    "天气", "哈哈",
]

# 向量路由意图示例句（源自 knowledge/ 实际问题和 e2e 用例）
ROUTER_INTENT_EXAMPLES = {
    "chat": [
        "你好呀，今天天气不错",
        "谢谢你帮我",
        "随便聊聊",
    ],
    "order": [
        "帮我查一下订单10001的状态",
        "我的快递到哪了",
        "申请订单10002退款",
    ],
    "knowledge": [
        "我在江浙沪地区，快递满足包邮条件吗",
        "金卡会员有什么权益",
        "退款多久到账",
        "支持哪些支付方式",
    ],
}

# ===== MCP Servers =====
# 各领域 MCP Server 的地址（Streamable HTTP 传输）。集中管理，新增 Server 只改这里。
# 可用环境变量 MCP_SERVERS_JSON 整体覆盖（Docker/跨机部署时容器间用服务名互访）。
MCP_SERVERS = {
    "knowledge-server": "http://127.0.0.1:8766/mcp",
    "order-server": "http://127.0.0.1:8767/mcp",
    "customer-server": "http://127.0.0.1:8768/mcp",
}
_env_servers = os.getenv("MCP_SERVERS_JSON")
if _env_servers:
    MCP_SERVERS = json.loads(_env_servers)
# 各 Server 端口（run_all.py 一键启动用）
MCP_SERVER_PORTS = {
    "knowledge-server": 8766,
    "order-server": 8767,
    "customer-server": 8768,
}
# 各 Server 的 uvicorn 挂载模块（连接失败时的启动提示用）
MCP_SERVER_MODULES = {
    "knowledge-server": "mcp_servers.knowledge_server.server:http_app",
    "order-server": "mcp_servers.order_server.server:http_app",
    "customer-server": "mcp_servers.customer_server.server:http_app",
}

# ===== System Prompt =====
SYSTEM_PROMPT = (
    "你是智能客服Agent。你可以使用以下工具：\n"
    "- query_order：查询某个订单的状态（需要订单号）\n"
    "- refund_order：为某个订单申请退款（需要订单号）\n"
    "- retrieve_knowledge：查询客服知识库（FAQ），获取售后政策、物流配送、"
    "支付规则、会员权益等【规则类】信息\n\n"
    "判断原则：\n"
    "1. 用户问具体订单的状态/退款 → 用 query_order / refund_order\n"
    "2. 用户问公司政策、规则、流程、条件（如退货条件、包邮门槛、会员权益等）"
    "→ 用 retrieve_knowledge 查知识库\n"
    "3. 普通闲聊或问候 → 直接回答，不要调用任何工具\n\n"
    "回答时请结合已知用户画像提供个性化服务。基于知识库回答时，只引用资料中的内容，"
    "资料没有的不要编造。"
)

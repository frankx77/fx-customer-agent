# -*- coding: utf-8 -*-
"""knowledge MCP Server：把知识检索能力（RAG）暴露为标准 MCP 工具。

启动（Streamable HTTP，端口见 config.MCP_SERVER_PORT）：
    uvicorn mcp_servers.knowledge_server.server:http_app --port 8766
或直接运行：
    python -m mcp_servers.knowledge_server.server

对外工具：
    retrieve_knowledge(query: str) → JSON 字符串
        命中   {"success": true, "documents": [{"title","score","content"}], "context": "..."}
        未命中 {"success": false, "message": "知识库中未找到相关内容。"}

设计原则：RAG 算法（两阶段检索/阈值门控/追问改写）复用项目根 rag.py，
此处只做协议包装，不重写算法。
"""
import logging

from mcp.server.fastmcp import FastMCP
from mcp.server.transport_security import TransportSecuritySettings

import config

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

mcp = FastMCP(
    "knowledge-server",
    transport_security=TransportSecuritySettings(
        enable_dns_rebinding_protection=False,  # 容器内以服务名互访（knowledge-server:8766），默认 localhost 白名单会拒绝
    ),
)

# 注册工具（tools/retrieve.py 中定义，避免 server.py 膨胀）
from .tools import register_tools  # noqa: E402

register_tools(mcp)

# ASGI 挂载点：uvicorn mcp_servers.knowledge_server.server:http_app --port 8766
http_app = mcp.streamable_http_app()


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(http_app, host="127.0.0.1", port=config.MCP_SERVER_PORT)

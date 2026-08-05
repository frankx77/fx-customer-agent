# -*- coding: utf-8 -*-
"""customer MCP Server：把用户画像能力暴露为标准 MCP 工具。

启动（Streamable HTTP，端口见 config.MCP_SERVER_PORTS["customer-server"]）：
    uvicorn mcp_servers.customer_server.server:http_app --port 8768

对外工具：
    get_customer_profile(user_id) → {"success": true, "profile": {...}} / {"success": false, ...}

画像数据直连 Redis 读取（key: chat:{user_id}:profile），只读不写。
"""
import logging

from mcp.server.fastmcp import FastMCP
from mcp.server.transport_security import TransportSecuritySettings

import config

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

mcp = FastMCP("customer-server", transport_security=TransportSecuritySettings(
        enable_dns_rebinding_protection=False,  # 容器内以服务名互访（knowledge-server:8766），默认 localhost 白名单会拒绝
    ))

# 注册工具（tools/customer_tools.py 中定义，避免 server.py 膨胀）
from .tools import register_tools  # noqa: E402

register_tools(mcp)

# ASGI 挂载点：uvicorn mcp_servers.customer_server.server:http_app --port 8768
http_app = mcp.streamable_http_app()


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(http_app, host="127.0.0.1", port=config.MCP_SERVER_PORTS["customer-server"])

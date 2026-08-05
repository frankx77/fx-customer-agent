# -*- coding: utf-8 -*-
"""order MCP Server：把订单能力（查询/退款）暴露为标准 MCP 工具。

启动（Streamable HTTP，端口见 config.MCP_SERVER_PORTS["order-server"]）：
    uvicorn mcp_servers.order_server.server:http_app --port 8767

对外工具：
    get_order_status(order_id) → {"success": true, "order": {...}} / {"success": false, "error": "..."}
    refund_order(order_id)     → {"success": true, "message": "..."} / {"success": false, "error": "..."}

业务实现复用 tools.order.service（当前为内存模拟数据，后续可换真实 ERP/数据库）。
"""
import logging

from mcp.server.fastmcp import FastMCP
from mcp.server.transport_security import TransportSecuritySettings

import config

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

mcp = FastMCP("order-server", transport_security=TransportSecuritySettings(
        enable_dns_rebinding_protection=False,  # 容器内以服务名互访（knowledge-server:8766），默认 localhost 白名单会拒绝
    ))

# 注册工具（tools/order_tools.py 中定义，避免 server.py 膨胀）
from .tools import register_tools  # noqa: E402

register_tools(mcp)

# ASGI 挂载点：uvicorn mcp_servers.order_server.server:http_app --port 8767
http_app = mcp.streamable_http_app()


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(http_app, host="127.0.0.1", port=config.MCP_SERVER_PORTS["order-server"])

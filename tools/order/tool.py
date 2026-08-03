# -*- coding: utf-8 -*-
"""order 域的工具定义（协议无关，供 registry 注册）。

source="mcp:order-server"：由 order MCP Server 提供，agent 经 MCP Client 调用。
handler 保留本地实现作兜底（数据源切换只需改 service，不动工具定义）。
"""
from ..registry import ToolSpec
from .service import query_order, refund_order

ORDER_TOOLS = [
    ToolSpec(
        name="get_order_status",
        description="查询订单状态（物流/状态/是否可退款）。用户提供订单号时调用。",
        input_schema={
            "type": "object",
            "properties": {
                "order_id": {
                    "type": "string",
                    "description": "订单编号",
                }
            },
            "required": ["order_id"],
        },
        handler=query_order,
        source="mcp:order-server",
    ),
    ToolSpec(
        name="refund_order",
        description="为订单申请退款。用户明确要求退款且已确认订单号时调用。",
        input_schema={
            "type": "object",
            "properties": {
                "order_id": {
                    "type": "string",
                    "description": "订单编号",
                }
            },
            "required": ["order_id"],
        },
        handler=refund_order,
        source="mcp:order-server",
    ),
]

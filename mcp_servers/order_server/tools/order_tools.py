# -*- coding: utf-8 -*-
"""order MCP Server 的工具注册。"""
from mcp.server.fastmcp import FastMCP

# 注意：service 函数起别名，避免与 @mcp.tool() 函数同名导致自递归
from tools.order.service import query_order as order_query, refund_order as order_refund
from tools.schema import to_json_text


def register_tools(mcp: FastMCP):
    """把 order 域的能力注册为 MCP 工具。"""

    @mcp.tool()
    def get_order_status(order_id: str) -> str:
        """查询订单状态（物流/状态/是否可退款）。

        用户提供订单号询问订单情况时调用，例如"我的订单到哪了""查一下订单10001"。

        Args:
            order_id: 订单编号
        """
        return to_json_text(order_query(order_id))

    @mcp.tool()
    def refund_order(order_id: str) -> str:
        """为订单申请退款。

        用户明确要求退款且已确认订单号时调用。

        Args:
            order_id: 订单编号
        """
        return to_json_text(order_refund(order_id))

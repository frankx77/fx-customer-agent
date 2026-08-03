# -*- coding: utf-8 -*-
"""knowledge MCP Server 的工具注册。"""
from mcp.server.fastmcp import FastMCP

from tools.knowledge.service import search_knowledge
from tools.schema import to_json_text


def register_tools(mcp: FastMCP):
    """把 knowledge 域的能力注册为 MCP 工具。"""

    @mcp.tool()
    def retrieve_knowledge(query: str) -> str:
        """查询客服知识库（FAQ），获取售后政策、物流配送、支付规则、会员权益等规则类信息。

        当用户询问公司政策、规则、流程、条件（如：退货条件、包邮门槛、会员权益、
        支付方式、发票等）时调用。不要用于查订单状态、退款操作、或闲聊。

        Args:
            query: 要查询的知识库问题，用自然语言描述
        """
        result = search_knowledge(query)
        return to_json_text(result)

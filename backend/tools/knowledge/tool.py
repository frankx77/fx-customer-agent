# -*- coding: utf-8 -*-
"""knowledge 域的工具定义（协议无关，供 registry 注册 / MCP server 引用）。

source="mcp:knowledge-server"：由 knowledge MCP Server 提供（阶段 2），
agent 经 MCP Client 调用，不直接执行本地 handler。
"""
from ..registry import ToolSpec
from .service import search_knowledge

KNOWLEDGE_TOOLS = [
    ToolSpec(
        name="retrieve_knowledge",
        description=(
            "查询客服知识库（FAQ），获取售后政策、物流配送、支付规则、会员权益等"
            "规则类信息。当用户询问公司政策、规则、流程、条件（如：退货条件、"
            "包邮门槛、会员权益、支付方式、发票等）时调用。"
            "不要用于查订单状态、退款操作、或闲聊。"
        ),
        input_schema={
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "要查询的知识库问题，用自然语言描述",
                }
            },
            "required": ["query"],
        },
        handler=search_knowledge,
        source="mcp:knowledge-server",
    ),
]

# -*- coding: utf-8 -*-
"""标准化工具集：输出规范 + 注册表 + 领域服务（knowledge / order / customer）。

Agent 的工具循环使用 ALL_TOOLS（本地注册，source 标注执行层）+
MCP 动态发现工具（三个 Server 的全部工具）。
"""
from .registry import ToolSpec, to_openai_schema
from .knowledge.tool import KNOWLEDGE_TOOLS
from .order.tool import ORDER_TOOLS
from .customer.tool import CUSTOMER_TOOLS

# 全量本地注册工具（source 标注执行层）
ALL_TOOLS = {t.name: t for t in (*KNOWLEDGE_TOOLS, *ORDER_TOOLS, *CUSTOMER_TOOLS)}

__all__ = [
    "ToolSpec",
    "to_openai_schema",
    "ALL_TOOLS",
    "KNOWLEDGE_TOOLS",
    "ORDER_TOOLS",
    "CUSTOMER_TOOLS",
]

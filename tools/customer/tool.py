# -*- coding: utf-8 -*-
"""customer 域的工具定义（协议无关，供 registry 注册）。

source="mcp:customer-server"：由 customer MCP Server 提供，agent 经 MCP Client 调用。
"""
from ..registry import ToolSpec
from .service import get_customer_profile

CUSTOMER_TOOLS = [
    ToolSpec(
        name="get_customer_profile",
        description=(
            "查询用户的长期画像信息（姓名、联系方式、地址、偏好、备注等）。"
            "当用户询问'你还记得我吗/知道我的信息吗'，或需要个性化服务时调用。"
            "参数 user_id 为用户的唯一标识。"
        ),
        input_schema={
            "type": "object",
            "properties": {
                "user_id": {
                    "type": "string",
                    "description": "用户唯一标识",
                }
            },
            "required": ["user_id"],
        },
        handler=get_customer_profile,
        source="mcp:customer-server",
    ),
]

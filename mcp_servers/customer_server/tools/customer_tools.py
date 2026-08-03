# -*- coding: utf-8 -*-
"""customer MCP Server 的工具注册。"""
from mcp.server.fastmcp import FastMCP

# 注意：service 函数起别名，避免与 @mcp.tool() 函数同名导致自递归
from tools.customer.service import get_customer_profile as customer_profile
from tools.schema import to_json_text


def register_tools(mcp: FastMCP):
    """把 customer 域的能力注册为 MCP 工具。"""

    @mcp.tool()
    def get_customer_profile(user_id: str) -> str:
        """查询用户的长期画像信息（姓名、联系方式、地址、偏好、备注等）。

        当用户询问"你还记得我吗/知道我的信息吗"，或需要个性化服务时调用。

        Args:
            user_id: 用户唯一标识
        """
        return to_json_text(customer_profile(user_id))

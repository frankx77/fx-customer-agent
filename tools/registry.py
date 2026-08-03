# -*- coding: utf-8 -*-
"""工具注册表：所有工具的统一定义（名称/描述/输入schema/执行函数/来源）。

source 表示工具的执行层：
    "local"           由本地 handler 直接执行
    "mcp:<server>"    由 MCP Server 提供，agent 经 MCP Client 调用

agent 的工具循环 = MCP 发现工具 + 本地注册工具 合并，按 source 分发执行。
"""
from dataclasses import dataclass
from typing import Callable, Optional


@dataclass(frozen=True)
class ToolSpec:
    name: str
    description: str
    input_schema: dict          # JSON Schema
    handler: Optional[Callable] = None  # 本地执行函数（source="local" 时必填）
    source: str = "local"       # "local" 或 "mcp:<server>"


def to_openai_schema(spec: ToolSpec) -> dict:
    """把 ToolSpec 转成 OpenAI function calling 格式（供 DeepSeek 使用）。"""
    return {
        "type": "function",
        "function": {
            "name": spec.name,
            "description": spec.description,
            "parameters": spec.input_schema,
        },
    }

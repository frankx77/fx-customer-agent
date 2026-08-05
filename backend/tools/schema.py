# -*- coding: utf-8 -*-
"""工具输出规范：所有工具统一返回结构 {"success": bool, ...}。

约定：
    成功    {"success": true, ...业务字段...}
    业务失败 {"success": false, "error": "..."}      （未找到订单、退款被拒等）
    无结果   {"success": false, "message": "..."}    （检索无相关内容等）
    系统异常 工具内 try/except 兜底 → {"success": false, "error": "..."}

LLM 直接读取该结构作答，"success/error/message" 语义直观。
"""
import json


def ok(**fields):
    """构造成功响应。"""
    return {"success": True, **fields}


def fail(error=None, message=None):
    """构造失败响应：error 为业务失败原因，message 为无结果说明。"""
    resp = {"success": False}
    if error is not None:
        resp["error"] = error
    if message is not None:
        resp["message"] = message
    return resp


def to_json_text(result: dict) -> str:
    """把工具返回结构转成 JSON 字符串（MCP/OpenAI 工具结果均为文本传输）。"""
    return json.dumps(result, ensure_ascii=False)

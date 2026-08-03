# -*- coding: utf-8 -*-
"""MCP Client 封装：连接多个 MCP Server、动态发现工具、调用工具（按名路由）。

职责：
    connect_all()            连接全部 MCP Server（进程内单例，幂等；任一失败抛
                             MCPConnectionError，提示对应启动命令）
    list_openai_tools()      聚合所有 Server 的工具 → OpenAI function calling schema，
                             并记录 tool_name → server_name 映射（动态发现）
    call_tool(name, args)    按映射路由到对应 Server 执行；失败自动重连重试一次
    close()                  关闭全部会话

同步封装：FastAPI /chat 为 async def 直接 await；测试脚本用 asyncio.run()。
"""
import asyncio
import json
import logging
import time

from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

import config

logger = logging.getLogger(__name__)

_sessions = {}      # {server_name: ClientSession}
_conns = {}         # {server_name: streamablehttp_client 上下文}
_tool_servers = {}  # {tool_name: server_name}（list_openai_tools 时填充）


class MCPConnectionError(RuntimeError):
    """连接 MCP Server 失败。"""


def _startup_hint(server):
    """连接失败时的启动提示。"""
    module = config.MCP_SERVER_MODULES.get(server, "?")
    port = config.MCP_SERVER_PORTS.get(server, "?")
    return f"uvicorn {module} --port {port}"


async def _connect_one(server, url):
    """连接单个 MCP Server，返回 (conn, session)；失败抛 MCPConnectionError。"""
    try:
        conn = streamablehttp_client(url)
        # 产出 (read, write, get_session_id)；session_id 由 transport 内部管理，忽略第三项
        read, write, _ = await conn.__aenter__()
        session = ClientSession(read, write)
        await session.__aenter__()
        await session.initialize()
    except (Exception, asyncio.CancelledError) as e:
        # 连接失败时 SDK 内部可能抛 CancelledError（cancel scope 取消），
        # 同样视为连接失败，转成业务异常并附带启动提示
        raise MCPConnectionError(
            f"无法连接 MCP Server {server}（{url}）。请先启动：{_startup_hint(server)}"
        ) from e
    return conn, session


async def connect_all(urls=None):
    """连接全部 MCP Server（幂等：已连接的跳过）。

    Raises:
        MCPConnectionError: 任一 Server 连接失败（含启动提示）。
    """
    urls = urls or config.MCP_SERVERS
    pending = {name: url for name, url in urls.items() if name not in _sessions}
    for name, url in pending.items():
        conn, session = await _connect_one(name, url)
        _conns[name], _sessions[name] = conn, session
        logger.info("[mcp] 已连接 %s: %s", name, url)
    return _sessions


async def close():
    """关闭全部 MCP 会话（进程退出时调用）。"""
    for session in _sessions.values():
        try:
            await session.__aexit__(None, None, None)
        except Exception:
            pass
    for conn in _conns.values():
        try:
            await conn.__aexit__(None, None, None)
        except (Exception, asyncio.CancelledError):
            # SDK 退出时会 cancel 内部任务组并传播 CancelledError，清理路径吞掉即可
            pass
    _sessions.clear()
    _conns.clear()
    _tool_servers.clear()


async def list_tools():
    """动态发现所有 MCP Server 的工具（协议层面，返回 mcp types 列表）。"""
    await connect_all()
    tools = []
    for name, session in _sessions.items():
        result = await session.list_tools()
        for t in result.tools:
            _tool_servers[t.name] = name
            tools.append(t)
    return tools


async def list_openai_tools():
    """发现所有 Server 的工具并转成 OpenAI function calling 格式（供 DeepSeek 使用）。"""
    tools = await list_tools()
    openai_tools = []
    for t in tools:
        openai_tools.append({
            "type": "function",
            "function": {
                "name": t.name,
                "description": t.description,
                "parameters": t.inputSchema or {"type": "object", "properties": {}},
            },
        })
    logger.info(
        "[mcp] 动态发现 %d 个工具: %s",
        len(openai_tools),
        [f"{t['function']['name']}@{_tool_servers.get(t['function']['name'])}" for t in openai_tools],
    )
    return openai_tools


async def _call_tool_on(server, name, arguments):
    """在指定 Server 上执行工具，解析 JSON 文本返回 dict。"""
    start = time.perf_counter()
    result = await _sessions[server].call_tool(name, arguments)
    latency_ms = (time.perf_counter() - start) * 1000
    for content in result.content:
        text = getattr(content, "text", None)
        if text:
            try:
                data = json.loads(text)
                logger.info(
                    "mcp_call server=%s tool=%s latency=%.0fms success=%s",
                    server, name, latency_ms, data.get("success", False),
                )
                return data
            except json.JSONDecodeError:
                return {"success": False, "error": f"工具 {name} 返回非 JSON 内容"}
    return {"success": False, "error": f"工具 {name} 无文本返回"}


async def _reconnect(server):
    """重连单个 Server（调用失败时兜底）。"""
    for key, store in (("session", _sessions), ("conn", _conns)):
        item = store.pop(server, None)
        if item is not None:
            try:
                await item.__aexit__(None, None, None)
            except Exception:
                pass
    conn, session = await _connect_one(server, config.MCP_SERVERS[server])
    _conns[server], _sessions[server] = conn, session
    logger.info("[mcp] 已重连 %s", server)


async def call_tool(name, arguments):
    """调用 MCP 工具：按工具名路由到对应 Server，失败自动重连重试一次。

    Raises:
        MCPConnectionError: 工具不在任何 Server 的发现列表。
    """
    server = _tool_servers.get(name)
    if server is None:
        raise MCPConnectionError(
            f"未知工具 {name}，未在 MCP 动态发现列表。已发现: {list(_tool_servers)}"
        )
    try:
        return await _call_tool_on(server, name, arguments)
    except Exception as e:
        logger.warning("[mcp] 调用 %s.%s 失败，重连重试: %s", server, name, e)
        await _reconnect(server)
        return await _call_tool_on(server, name, arguments)


def status():
    """各 Server 连接状态与工具分布（供 /health 健康检查使用）。"""
    return {
        "servers": {
            name: {"url": url, "connected": name in _sessions}
            for name, url in config.MCP_SERVERS.items()
        },
        "tool_servers": dict(_tool_servers),
    }

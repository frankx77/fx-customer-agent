# -*- coding: utf-8 -*-
"""knowledge MCP Server 协议层测试：动态发现 + 工具调用 + 错误路径。

前提：三个 MCP server 均在运行（另开终端或 python run_all.py --agent-only）：
    uvicorn mcp_servers.knowledge_server.server:http_app --port 8766
    uvicorn mcp_servers.order_server.server:http_app --port 8767
    uvicorn mcp_servers.customer_server.server:http_app --port 8768
需要本地 embedding 模型 + 已建库 Chroma（离线可用）。

运行：.venv/Scripts/python.exe test_mcp_knowledge.py
"""
import asyncio

from mcp_client import connect_all, close, list_tools, call_tool


async def test_discover_tools():
    tools = await list_tools()
    names = [t.name for t in tools]
    assert "retrieve_knowledge" in names, names
    t = next(t for t in tools if t.name == "retrieve_knowledge")
    assert t.description and "客服知识库" in t.description, t.description
    # JSON Schema 参数声明
    schema = t.inputSchema or {}
    assert schema.get("type") == "object", schema
    assert "query" in schema.get("properties", {}), schema
    assert schema.get("required") == ["query"], schema


async def test_call_hit():
    r = await call_tool("retrieve_knowledge", {"query": "江浙沪包邮吗"})
    assert r["success"] is True, r
    assert r["documents"] and r["context"], r
    doc = r["documents"][0]
    assert {"title", "score", "content"} <= set(doc.keys()), doc


async def test_call_miss():
    r = await call_tool("retrieve_knowledge", {"query": "今天天气怎么样"})
    assert r["success"] is False, r
    assert "message" in r, r


async def test_call_unknown_tool():
    try:
        await call_tool("no_such_tool", {})
        assert False, "应抛异常"
    except Exception:
        pass


async def test_call_missing_argument():
    # MCP 层参数校验：缺 query 应报错（不静默执行）
    try:
        await call_tool("retrieve_knowledge", {})
        assert False, "应抛异常"
    except Exception:
        pass


async def main_async():
    await connect_all()
    tests = [
        ("发现工具-列表", test_discover_tools),
        ("调用-检索命中", test_call_hit),
        ("调用-检索未命中", test_call_miss),
        ("调用-未知工具报错", test_call_unknown_tool),
        ("调用-缺参数报错", test_call_missing_argument),
    ]
    passed = 0
    for name, fn in tests:
        try:
            await fn()
            passed += 1
            print(f"[OK]   {name}")
        except Exception as e:
            print(f"[FAIL] {name}: {e}")
    await close()
    print(f"\n{passed}/{len(tests)} 通过")
    assert passed == len(tests), "存在失败用例"


def main():
    asyncio.run(main_async())


if __name__ == "__main__":
    main()

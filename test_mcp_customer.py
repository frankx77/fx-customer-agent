# -*- coding: utf-8 -*-
"""customer MCP Server 协议层测试：动态发现 + 画像查询（有/无数据）。

前提：三个 MCP server 均在运行（另开终端或 python run_all.py --agent-only）；
     本地 Redis 已启动（画像数据存 Redis）。
运行：.venv/Scripts/python.exe test_mcp_customer.py
"""
import asyncio
import json

import redis as redis_lib

import config
from mcp_client import connect_all, close, list_tools, call_tool

TEST_UID = "test_mcp_customer_user"


def _seed_profile():
    """写入测试画像，测完清理。"""
    client = redis_lib.Redis(host=config.REDIS_HOST, port=config.REDIS_PORT, decode_responses=True)
    client.set(f"chat:{TEST_UID}:profile", json.dumps(
        {"name": "协议测试用户", "preferences": ["数码", "图书"]}, ensure_ascii=False
    ))
    return client


async def test_discover_customer_tool():
    tools = await list_tools()
    names = [t.name for t in tools]
    assert "get_customer_profile" in names, names
    t = next(t for t in tools if t.name == "get_customer_profile")
    schema = t.inputSchema or {}
    assert schema.get("required") == ["user_id"], schema


async def test_profile_with_data():
    r = await call_tool("get_customer_profile", {"user_id": TEST_UID})
    assert r["success"] is True, r
    assert r["profile"]["name"] == "协议测试用户"
    assert "数码" in r["profile"]["preferences"], r


async def test_profile_no_data():
    r = await call_tool("get_customer_profile", {"user_id": "no_such_user_xyz"})
    assert r["success"] is False, r
    assert "message" in r, r


async def test_missing_argument():
    try:
        await call_tool("get_customer_profile", {})
        assert False, "应抛异常"
    except Exception:
        pass


async def main_async():
    client = _seed_profile()
    try:
        await connect_all()
        tests = [
            ("发现-画像工具", test_discover_customer_tool),
            ("调用-有画像", test_profile_with_data),
            ("调用-无画像", test_profile_no_data),
            ("调用-缺参数报错", test_missing_argument),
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
    finally:
        client.delete(f"chat:{TEST_UID}:profile")


def main():
    asyncio.run(main_async())


if __name__ == "__main__":
    main()

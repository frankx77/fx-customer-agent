# -*- coding: utf-8 -*-
"""order MCP Server 协议层测试：动态发现 + 订单工具调用 + 错误路径。

前提：三个 MCP server 均在运行（另开终端或 python run_all.py --agent-only）。
运行：.venv/Scripts/python.exe test_mcp_order.py
"""
import asyncio

from mcp_client import connect_all, close, list_tools, call_tool


async def test_discover_order_tools():
    tools = await list_tools()
    names = [t.name for t in tools]
    assert "get_order_status" in names, names
    assert "refund_order" in names, names
    # 订单工具不再暴露旧名
    assert "query_order" not in names, names


async def test_get_order_status_hit():
    r = await call_tool("get_order_status", {"order_id": "10001"})
    assert r["success"] is True, r
    assert r["order"]["status"] == "已发货"
    assert r["order"]["product"] == "MacBook Pro"


async def test_get_order_status_not_found():
    r = await call_tool("get_order_status", {"order_id": "99999"})
    assert r["success"] is False, r
    assert "error" in r, r


async def test_refund_order_success():
    r = await call_tool("refund_order", {"order_id": "10001"})
    assert r["success"] is True, r
    assert "退款成功" in r["message"], r


async def test_refund_order_rejected():
    r = await call_tool("refund_order", {"order_id": "10002"})
    assert r["success"] is False, r
    assert "error" in r, r


async def test_missing_argument():
    try:
        await call_tool("get_order_status", {})
        assert False, "应抛异常"
    except Exception:
        pass


async def main_async():
    await connect_all()
    tests = [
        ("发现-订单工具", test_discover_order_tools),
        ("调用-查询命中", test_get_order_status_hit),
        ("调用-订单不存在", test_get_order_status_not_found),
        ("调用-退款成功", test_refund_order_success),
        ("调用-退款被拒", test_refund_order_rejected),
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


def main():
    asyncio.run(main_async())


if __name__ == "__main__":
    main()

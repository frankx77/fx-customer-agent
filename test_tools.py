# -*- coding: utf-8 -*-
"""工具标准化测试：注册表完整性、schema 合法性、service 返回结构。

订单部分（纯逻辑）无需 Redis / 网络 / 模型；
知识部分需要本地 embedding 模型 + 已建库 Chroma（离线可用）；
画像部分需要本地 Redis。

运行：.venv/Scripts/python.exe test_tools.py
"""
from tools import ALL_TOOLS, to_openai_schema
from tools.order.service import query_order, refund_order
from tools.knowledge.service import search_knowledge
from tools.customer.service import get_customer_profile


# ---------------------------------------------------------------------------
# 注册表：工具定义完整性
# ---------------------------------------------------------------------------
def test_registry_has_four_tools():
    assert set(ALL_TOOLS.keys()) == {
        "get_order_status", "refund_order", "retrieve_knowledge", "get_customer_profile",
    }, ALL_TOOLS.keys()


def test_registry_spec_fields():
    for spec in ALL_TOOLS.values():
        assert spec.name and spec.description, spec
        assert spec.input_schema["type"] == "object", spec
        assert spec.input_schema.get("required"), spec  # 参数必须声明必填


def test_registry_required_params():
    assert ALL_TOOLS["get_order_status"].input_schema["required"] == ["order_id"]
    assert ALL_TOOLS["refund_order"].input_schema["required"] == ["order_id"]
    assert ALL_TOOLS["retrieve_knowledge"].input_schema["required"] == ["query"]
    assert ALL_TOOLS["get_customer_profile"].input_schema["required"] == ["user_id"]


def test_registry_sources():
    # 三个工具均已 MCP 化（阶段4完成），本地 handler 仅作兜底
    assert ALL_TOOLS["retrieve_knowledge"].source == "mcp:knowledge-server"
    assert ALL_TOOLS["get_order_status"].source == "mcp:order-server"
    assert ALL_TOOLS["refund_order"].source == "mcp:order-server"
    assert ALL_TOOLS["get_customer_profile"].source == "mcp:customer-server"


def test_to_openai_schema():
    spec = ALL_TOOLS["get_order_status"]
    schema = to_openai_schema(spec)
    assert schema["type"] == "function"
    assert schema["function"]["name"] == "get_order_status"
    assert schema["function"]["parameters"] == spec.input_schema


# ---------------------------------------------------------------------------
# 订单 service：返回结构标准化（纯逻辑，免外部依赖）
# ---------------------------------------------------------------------------
def test_query_order_success():
    r = query_order("10001")
    assert r["success"] is True
    assert r["order"]["status"] == "已发货"


def test_query_order_not_found():
    r = query_order("99999")
    assert r["success"] is False
    assert "error" in r


def test_refund_order_success():
    r = refund_order("10001")
    assert r["success"] is True
    assert "退款成功" in r["message"]


def test_refund_order_rejected():
    r = refund_order("10002")  # 运输中，不可退款
    assert r["success"] is False
    assert "error" in r


def test_refund_order_not_found():
    r = refund_order("99999")
    assert r["success"] is False


# ---------------------------------------------------------------------------
# 知识 service：返回结构标准化（需本地模型 + Chroma）
# ---------------------------------------------------------------------------
def test_search_knowledge_hit():
    r = search_knowledge("江浙沪包邮吗")
    assert r["success"] is True, r
    assert r["documents"], "应命中知识库"
    doc = r["documents"][0]
    assert {"title", "score", "content"} <= set(doc.keys()), doc
    assert r["context"], "应返回拼好的参考资料文本"


def test_search_knowledge_miss():
    r = search_knowledge("今天天气怎么样")
    assert r["success"] is False
    assert "message" in r


# ---------------------------------------------------------------------------
# 画像 service（需本地 Redis；测试用独立 user_id，不污染真实数据）
# ---------------------------------------------------------------------------
def test_get_customer_profile_no_data():
    r = get_customer_profile("test_tools_no_profile_user")
    assert r["success"] is False
    assert "message" in r


def test_get_customer_profile_with_data():
    import json
    import redis as redis_lib
    import config
    uid = "test_tools_profile_user"
    client = redis_lib.Redis(host=config.REDIS_HOST, port=config.REDIS_PORT, decode_responses=True)
    client.set(f"chat:{uid}:profile", json.dumps({"name": "测试用户", "preferences": ["数码"]}, ensure_ascii=False))
    try:
        r = get_customer_profile(uid)
        assert r["success"] is True, r
        assert r["profile"]["name"] == "测试用户"
    finally:
        client.delete(f"chat:{uid}:profile")


def main():
    tests = [
        ("注册表-四个工具", test_registry_has_four_tools),
        ("注册表-字段完整", test_registry_spec_fields),
        ("注册表-必填参数", test_registry_required_params),
        ("注册表-source标注", test_registry_sources),
        ("注册表-OpenAI schema转换", test_to_openai_schema),
        ("订单-查询成功", test_query_order_success),
        ("订单-查询未找到", test_query_order_not_found),
        ("订单-退款成功", test_refund_order_success),
        ("订单-退款被拒", test_refund_order_rejected),
        ("订单-退款未找到", test_refund_order_not_found),
        ("知识-检索命中", test_search_knowledge_hit),
        ("知识-检索未命中", test_search_knowledge_miss),
        ("画像-无数据", test_get_customer_profile_no_data),
        ("画像-有数据", test_get_customer_profile_with_data),
    ]
    passed = 0
    for name, fn in tests:
        try:
            fn()
            passed += 1
            print(f"[OK]   {name}")
        except Exception as e:
            print(f"[FAIL] {name}: {e}")
    print(f"\n{passed}/{len(tests)} 通过")
    assert passed == len(tests), "存在失败用例"


if __name__ == "__main__":
    main()

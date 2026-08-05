# -*- coding: utf-8 -*-
"""Step4 端到端测试：验证 意图路由 + MCP多Server工具执行 + RAG注入 + 工具 + 记忆 协同工作。

前提（全部服务都要起，可一键启动）：
    python run_all.py     # 3 个 MCP server（8766/8767/8768）+ agent（8765）
    Chroma 已建库，Redis 已启动
运行：.venv/Scripts/python.exe e2e_rag_test.py
"""
import json
import time

import httpx

BASE = "http://127.0.0.1:8765"
UID = "step3_test_user"


def post(msg):
    r = httpx.post(f"{BASE}/chat", json={"user_id": UID, "message": msg}, timeout=90)
    r.raise_for_status()
    return r.json()


def clear():
    httpx.delete(f"{BASE}/memory/{UID}", timeout=10)


def run_case(title, user_msg, expect_tool=None, expect_intent=None):
    """跑一个用例，打印结果。expect_tool 校验工具、expect_intent 校验路由意图。"""
    print(f"\n{'='*60}\n【{title}】\n  用户: {user_msg}")
    resp = post(user_msg)
    answer = resp.get("answer", "")
    tools = resp.get("tools_used", [])
    intent = resp.get("intent", "?")
    print(f"  路由意图: {intent}")
    print(f"  调用工具: {[t['tool'] for t in tools] or '无'}")
    print(f"  客服: {answer[:250]}{'...' if len(answer)>250 else ''}")

    if expect_tool:
        used = {t["tool"] for t in tools}
        ok = expect_tool in used
        mark = "✅" if ok else "❌"
        print(f"  {mark} 期望触发 {expect_tool}: {'是' if ok else '否'}")
    if expect_intent:
        ok = intent == expect_intent
        mark = "✅" if ok else "❌"
        print(f"  {mark} 期望意图 {expect_intent}: {'是' if ok else '否'}")
    return resp


def main():
    print("="*60)
    print("Step4 端到端测试: 意图路由 + MCP工具执行 + RAG注入 + 工具 + 记忆")
    print("="*60)
    clear()

    # 用例1：政策类 → 路由判 knowledge，强制检索注入（不再调 retrieve_knowledge 工具）
    run_case(
        "RAG知识库-退货政策",
        "我在江浙沪地区，快递满足包邮条件吗",
        expect_intent="knowledge",
    )

    # 用例2：退货条件（knowledge 规则词"退货"）
    run_case(
        "RAG知识库-退货条件",
        "什么情况可以退货",
        expect_intent="knowledge",
    )

    # 用例3：多轮追问改写（承接用例2的短问"那生鲜呢" → 改写后命中"退货"）
    run_case(
        "追问改写-生鲜",
        "那生鲜呢",
        expect_intent="knowledge",
    )

    # 用例4：会员权益（同上，注入式）
    run_case(
        "RAG知识库-会员权益",
        "金卡会员有什么权益",
        expect_intent="knowledge",
    )

    # 用例5：订单工具（路由判 order → 工具循环触发 get_order_status（MCP order-server））
    run_case(
        "工具调用-查订单",
        "帮我查一下订单10001的状态",
        expect_tool="get_order_status",
        expect_intent="order",
    )

    # 用例6：闲聊（路由判 chat → 不检索、不进工具循环；上一轮是订单句，
    # 验证短句新话题不被追问改写带偏）
    run_case(
        "闲聊-不触发工具",
        "你好呀，今天天气不错",
        expect_intent="chat",
    )

    # 用例7：订单混合问题（订单号优先 → order，工具循环内 LLM 可补调知识库）
    run_case(
        "订单混合-退款",
        "订单10002能退款吗",
        expect_intent="order",
    )

    # 用例8：记忆验证（前面聊过的内容）
    run_case(
        "记忆验证",
        "你还记得我叫什么吗",
    )

    print("\n" + "="*60)
    print("测试完成。查看 /memory 接口可看完整三层记忆")
    print("="*60)
    # 不清理，保留以便观察
    # clear()


if __name__ == "__main__":
    main()

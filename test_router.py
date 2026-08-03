# -*- coding: utf-8 -*-
"""Step3 意图路由测试：验证「何时调用 RAG」的决策正确性。

两部分用例：
    规则用例：纯关键词逻辑，无需 Redis / 网络 / 模型（顶层不 import rag/llm）
    向量用例：需要本地 embedding 模型（离线 HF 缓存，首次 test_embedding.py 已下载）

运行：.venv/Scripts/python.exe test_router.py
"""
from router import classify, rewrite_query


# ---------------------------------------------------------------------------
# 规则用例（免 Redis / 网络 / 模型）
# ---------------------------------------------------------------------------
def test_order_keyword():
    r = classify("帮我查一下订单10001的状态")
    assert r["intent"] == "order", r
    assert "规则" in r["reason"], r


def test_order_short():
    assert classify("查单")["intent"] == "order"


def test_order_refund_action():
    # "申请退款"是订单动作（知识库只有"退款多久到账"这类政策词，归 knowledge）
    assert classify("我要申请退款")["intent"] == "order"


def test_chat_greeting():
    r = classify("你好")
    assert r["intent"] == "chat", r
    assert "规则" in r["reason"], r


def test_chat_goodbye():
    assert classify("再见")["intent"] == "chat"


def test_knowledge_shipping():
    r = classify("江浙沪包邮吗")
    assert r["intent"] == "knowledge", r
    assert "规则" in r["reason"], r


def test_knowledge_vip():
    assert classify("金卡会员有什么权益")["intent"] == "knowledge"


def test_knowledge_refund_policy():
    # "退款"动作词不带时（"到账"是政策词）→ 知识类，不能误判成订单
    assert classify("退款多久到账")["intent"] == "knowledge"


def test_knowledge_payment():
    assert classify("你们支持花呗吗")["intent"] == "knowledge"


def test_order_beats_chat():
    # 混合句：问候 + 查单 → order 优先（且长度 > 6，chat 规则本就不命中）
    r = classify("你好，帮我查下订单10001")
    assert r["intent"] == "order", r


def test_order_beats_knowledge():
    # 混合句：查单 + 政策词 → order 优先（工具循环里 LLM 可补调知识库）
    r = classify("订单10001能退货吗")
    assert r["intent"] == "order", r


def test_empty_query():
    # 空串：规则与向量都命中不了 → unknown（app 层兜底）
    assert classify("")["intent"] == "unknown"


# ---------------------------------------------------------------------------
# 追问改写用例（纯逻辑）
# ---------------------------------------------------------------------------
def test_rewrite_short_followup():
    # "那生鲜呢"：极短 + 指代词 → 拼上上一问
    assert rewrite_query("那生鲜呢", "什么情况可以退货") == "什么情况可以退货 那生鲜呢"


def test_rewrite_no_prev():
    assert rewrite_query("那生鲜呢") == "那生鲜呢"


def test_rewrite_short_no_referent():
    # "有什么优惠吗"：短但非极短（>4字）且无指代词 → 不触发改写，避免误拼
    assert rewrite_query("有什么优惠吗", "什么情况可以退货") == "有什么优惠吗"


def test_rewrite_very_short_no_referent():
    # "能退款吗"：极短（≤4字）即使无指代也触发——极短本身就是承接特征，
    # 改写后命中"退货" → knowledge，语义正确
    assert rewrite_query("能退款吗", "什么情况可以退货") == "什么情况可以退货 能退款吗"


def test_rewrite_greeting_untouched():
    # 新话题短句（无指代词）：即使 < ROUTER_REWRITE_MIN_LEN 也不改写
    q = "你好呀，今天天气不错"
    assert rewrite_query(q, "帮我查一下订单10001的状态") == q


def test_rewrite_long_query_untouched():
    long_q = "请问退货的运费具体由谁来承担"
    assert rewrite_query(long_q, "什么情况可以退货") == long_q


def test_rewrite_same_as_prev():
    assert rewrite_query("在吗", "在吗") == "在吗"


def test_classify_followup_with_context():
    # 追问"那生鲜呢"单独判是 unknown，带上上文改写后命中"退货" → knowledge
    r = classify("那生鲜呢", prev_user_msg="什么情况可以退货")
    assert r["intent"] == "knowledge", r
    assert r["query"] == "什么情况可以退货 那生鲜呢", r


def test_classify_greeting_not_rewritten():
    # 回归：短句新话题（闲聊）不能被上一轮订单句带偏成 order
    r = classify("你好呀，今天天气不错", prev_user_msg="帮我查一下订单10001的状态")
    assert r["intent"] == "chat", r


def test_classify_followup_unknown_fallback():
    # 追问但改写后仍无明确规则词（如承接的是闲聊）→ 保持 unknown，走工具循环兜底
    r = classify("那生鲜呢", prev_user_msg="你好呀，今天天气不错")
    assert r["intent"] == "unknown", r


# ---------------------------------------------------------------------------
# 向量用例（需要本地 embedding 模型，离线可用；均为非词表措辞，验证兜底能力）
# ---------------------------------------------------------------------------
def test_vector_chat():
    # 长句寒暄变体：规则不命中（"你好"变体"哈喽"不在词表），向量兜底判 chat
    r = classify("哈喽，今天阳光真好呀")
    assert r["intent"] == "chat", r
    assert "向量" in r["reason"], r


def test_vector_order():
    # 订单措辞变体："快递/状态"都不在词表，靠向量兜底判 order
    r = classify("我的快递现在什么状态")
    assert r["intent"] == "order", r


def test_vector_safe_fallback():
    # 词表外的知识类措辞：向量分不够 → 安全降级 unknown（app 层走工具循环，
    # LLM 仍可调 retrieve_knowledge，功能不丢、绝不误判）
    r = classify("商品质量有问题怎么办")
    assert r["intent"] == "unknown", r


def test_vector_rule_covered():
    # e2e 原文：措辞虽不在词表，但含"包邮"规则词 → 规则层直接命中（不依赖向量）
    r = classify("我在江浙沪地区，快递满足包邮条件吗")
    assert r["intent"] == "knowledge", r


def test_vector_low_confidence():
    # 与任何意图示例都不像 → unknown（不进工具、不检索，交给 LLM 兜底）
    r = classify("今天股票涨了吗")
    assert r["intent"] == "unknown", r


def main():
    tests = [
        # 规则用例
        ("订单关键词", test_order_keyword),
        ("订单短词", test_order_short),
        ("订单退款动作", test_order_refund_action),
        ("闲聊-你好", test_chat_greeting),
        ("闲聊-再见", test_chat_goodbye),
        ("知识-包邮", test_knowledge_shipping),
        ("知识-会员", test_knowledge_vip),
        ("知识-退款政策", test_knowledge_refund_policy),
        ("知识-支付", test_knowledge_payment),
        ("混合-订单优先于闲聊", test_order_beats_chat),
        ("混合-订单优先于知识", test_order_beats_knowledge),
        ("空串", test_empty_query),
        # 改写用例
        ("追问改写-拼接", test_rewrite_short_followup),
        ("追问改写-无上文", test_rewrite_no_prev),
        ("追问改写-短句无指代不动", test_rewrite_short_no_referent),
        ("追问改写-极短承接触发", test_rewrite_very_short_no_referent),
        ("追问改写-新话题不动", test_rewrite_greeting_untouched),
        ("追问改写-长句不动", test_rewrite_long_query_untouched),
        ("追问改写-与上文相同", test_rewrite_same_as_prev),
        ("追问改写-带动分类", test_classify_followup_with_context),
        ("追问改写-闲聊不被带偏", test_classify_greeting_not_rewritten),
        ("追问改写-承接闲聊保持unknown", test_classify_followup_unknown_fallback),
        # 向量用例
        ("向量-闲聊", test_vector_chat),
        ("向量-订单", test_vector_order),
        ("向量-低分安全降级", test_vector_safe_fallback),
        ("向量-规则覆盖e2e原文", test_vector_rule_covered),
        ("向量-低置信unknown", test_vector_low_confidence),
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

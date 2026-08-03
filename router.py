# -*- coding: utf-8 -*-
"""意图路由：决定「何时调用 RAG / 工具 / 直接聊天」。

三层决策（全部确定性、可单测）：
    1. 规则优先：关键词表 → order / chat / knowledge
    2. 向量兜底：本地 bge 与意图示例句比对相似度 → 超过阈值才采纳
    3. 都未命中 → unknown（交给 LLM 工具循环自主判断，retrieve_knowledge 兜底）

纯函数设计：顶层不 import memory/rag/llm，向量编码才惰性 import
rag._get_encoder（复用全局单例）。规则部分可免 Redis/网络/模型运行。

用法：
    result = classify("江浙沪包邮吗")          # → {"intent": "knowledge", ...}
    result = classify("那生鲜呢", prev="什么情况可以退货")  # 追问自动改写
"""
import config


# ---------------------------------------------------------------------------
# 规则层：关键词表命中即定意图（order > 短寒暄chat > knowledge）
# ---------------------------------------------------------------------------
def _rule_classify(query):
    """关键词规则判定，返回 (intent, reason)；未命中返回 (None, None)。

    优先级：order 最高（订单动作词含"退款"等，混合问题走工具循环由 LLM 补调知识库）；
    其次短寒暄 chat（句子很短才认，长句带业务词继续往下走）；
    最后 knowledge 政策词。
    """
    # 1. 订单类：命中即 order
    if any(kw in query for kw in config.ROUTER_ORDER_KEYWORDS):
        return "order", "规则：订单关键词命中"

    # 2. 闲聊类：命中且句子很短（纯寒暄，如"你好""在吗""谢谢"）
    if len(query) <= 6 and any(kw in query for kw in config.ROUTER_CHAT_KEYWORDS):
        return "chat", "规则：短寒暄命中"

    # 3. 知识/政策类
    if any(kw in query for kw in config.ROUTER_KNOWLEDGE_KEYWORDS):
        return "knowledge", "规则：政策关键词命中"

    return None, None


# ---------------------------------------------------------------------------
# 向量层：query 与各意图示例句比相似度，最高分超过阈值才采纳
# ---------------------------------------------------------------------------
_example_vectors = None


def _get_example_vectors():
    """把 config.ROUTER_INTENT_EXAMPLES 编码为向量（进程内缓存，只算一次）。"""
    global _example_vectors
    if _example_vectors is None:
        from rag import _get_encoder  # 惰性 import：规则路径不需要加载模型
        encoder = _get_encoder()
        _example_vectors = {
            intent: encoder.encode(examples)
            for intent, examples in config.ROUTER_INTENT_EXAMPLES.items()
        }
    return _example_vectors


def _vector_classify(query):
    """向量兜底判定，返回 (intent, best_score)。

    采纳条件（双保险，防误判）：
        1. 最高分 ≥ ROUTER_INTENT_THRESHOLD（bge 相似度普遍偏高，阈值要设高）
        2. 最高分 - 次高分 ≥ ROUTER_INTENT_MARGIN（两可意图不硬判）
    不满足返回 (None, best_score)。
    """
    from rag import _get_encoder, _cosine_sim  # 惰性 import，复用 rag 的单例与余弦实现
    encoder = _get_encoder()
    q_vec = encoder.encode([query])[0]
    best_intent, best_score, second = None, 0.0, 0.0
    for intent, ex_vecs in _get_example_vectors().items():
        for ex_vec in ex_vecs:
            score = _cosine_sim(q_vec, ex_vec)
            if score > best_score:
                second = best_score
                best_intent, best_score = intent, score
            elif score > second:
                second = score
    if (
        best_score >= config.ROUTER_INTENT_THRESHOLD
        and (best_score - second) >= config.ROUTER_INTENT_MARGIN
    ):
        return best_intent, best_score
    return None, best_score


# ---------------------------------------------------------------------------
# 追问改写：本轮太短且带承接特征（指代词/极短句）→ 拼上上一问再检索
# ---------------------------------------------------------------------------
# 指代词：出现说明是承接上文话题的追问（"那生鲜呢"），而非新话题
_REFERENT_WORDS = ("这", "那", "它", "这个", "那个", "这样", "那样", "上面", "刚才")


def rewrite_query(query, prev_user_msg=None):
    """多轮追问改写。纯字符串拼接，不引入额外 LLM 调用（LLM 改写留作后续升级）。

    触发条件（防误伤新话题短句，如"你好呀，今天天气不错"）：
        1. 有上一问且与本次不同
        2. 本轮很短（< ROUTER_REWRITE_MIN_LEN）
        3. 含指代词（"那/这/它"等）或 极短（≤4字，如"生鲜呢"）
    """
    if (
        prev_user_msg
        and query != prev_user_msg
        and len(query) < config.ROUTER_REWRITE_MIN_LEN
        and (len(query) <= 4 or any(w in query for w in _REFERENT_WORDS))
    ):
        return f"{prev_user_msg} {query}"
    return query


# ---------------------------------------------------------------------------
# 对外入口
# ---------------------------------------------------------------------------
def _judge(query):
    """对一条 query 做完整判定（规则 → 向量兜底），返回 (intent, reason)。"""
    intent, reason = _rule_classify(query)
    if intent is None:
        # 规则未命中 → 向量兜底（模型加载失败/未命中则 unknown）
        try:
            intent, score = _vector_classify(query)
            reason = f"向量：最高相似度 {score:.2f}"
        except Exception:
            intent, reason = None, "向量判定失败（模型不可用）"
    return intent or "unknown", reason


def classify(query, prev_user_msg=None):
    """判定一条用户消息的意图。

    Args:
        query: 本轮用户消息
        prev_user_msg: 上一轮用户消息（用于追问改写，可为 None）
    Returns:
        dict: {
            "intent": "chat" | "order" | "knowledge" | "unknown",
            "reason": str,          # 判定依据（调试/测试断言用）
            "query": str,           # 改写后的 query（knowledge 分支应用它检索）
        }
    """
    # 空消息/纯空白：不检索也不进工具循环（防御，前端一般不会发）
    if not query.strip():
        return {"intent": "unknown", "reason": "空消息", "query": query}

    rewritten = rewrite_query(query, prev_user_msg)

    # 1. 原句判定优先：新话题短句（"你好呀，今天天气不错"）不会被上一问带偏
    intent, reason = _judge(query)

    # 2. 原句意图不明（unknown）且改写后有明确规则意图 → 采纳（多轮追问场景，
    #    如"那生鲜呢"承接"什么情况可以退货"→ 改写句含"退货"→ knowledge）。
    #    注意只补判规则，不用向量判改写句——改写句混着上一问原文，向量会失真。
    if intent == "unknown" and rewritten != query:
        r_intent, r_reason = _rule_classify(rewritten)
        if r_intent is not None:
            intent, reason = r_intent, f"追问改写：{r_reason}"

    return {"intent": intent, "reason": reason, "query": rewritten}


if __name__ == "__main__":
    # 自测：打几条典型消息看判定结果
    cases = [
        "你好呀，今天天气不错",
        "帮我查一下订单10001的状态",
        "江浙沪包邮吗",
        "金卡会员有什么权益",
        "那生鲜呢",
    ]
    prev = "什么情况可以退货"
    for c in cases:
        r = classify(c, prev if c == "那生鲜呢" else None)
        print(f"  {c!r:<24} → {r['intent']:<9} ({r['reason']})")

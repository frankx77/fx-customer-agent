# -*- coding: utf-8 -*-
"""完整 RAG pipeline 验证：建库 → 检索 → 拼prompt → DeepSeek 生成。

运行：.venv/Scripts/python.exe test_rag.py
"""
import json
import logging
import os

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"

from rag import build_index, retrieve, build_rag_messages
from llm import chat_with_deepseek

UID = "test_rag_user"


def test_build_index():
    """建库：33个chunk → embedding → Chroma"""
    print("=" * 60)
    print("[1/3] 建库：知识库 → chunk → embedding → Chroma")
    print("=" * 60)
    count = build_index()
    print(f"  ✅ 建库完成，写入 {count} 个 chunk\n")


def test_retrieve():
    """检索：验证相似度排序正确"""
    print("=" * 60)
    print("[2/3] 检索：用户问题 → 相似 chunk")
    print("=" * 60)
    queries = [
        "退货流程是什么",
        "金卡会员有什么权益",
        "包邮条件",
        "今天天气真好",  # 闲聊，应该无相关结果
    ]
    for q in queries:
        hits = retrieve(q, top_k=2)
        print(f"  查询: '{q}'")
        if hits:
            for h in hits:
                print(f"    [{h['score']:.3f}] [{h['doc']}/{h['category']}] {h['text'][:60]}...")
        else:
            print(f"    无相关结果（将走兜底回复）")
        print()
    print("  ✅ 检索完成\n")


def test_generate():
    """端到端：检索 + 拼prompt + DeepSeek 生成回答"""
    print("=" * 60)
    print("[3/3] 生成：检索结果 + prompt → DeepSeek 回答")
    print("=" * 60)
    questions = [
        "买了生鲜能不能退货",
        "怎么升级到金卡会员",
    ]
    for q in questions:
        print(f"\n  用户: {q}")
        messages, retrieved = build_rag_messages(q)
        if retrieved:
            print(f"  检索到 {len(retrieved)} 条相关资料 (最高相似度 {retrieved[0]['score']:.3f})")
        else:
            print(f"  未检索到相关资料（走兜底回复）")

        response = chat_with_deepseek(messages)
        answer = response.choices[0].message.content
        print(f"  客服: {answer[:200]}{'...' if len(answer) > 200 else ''}")
        print()


if __name__ == "__main__":
    test_build_index()
    test_retrieve()
    test_generate()
    print("=" * 60)
    print("RAG pipeline 验证全部完成 ✅")
    print("=" * 60)

# -*- coding: utf-8 -*-
"""知识检索业务层：包装现有 RAG pipeline（rag.py 原样复用，协议化不重写算法）。

输出标准化：
    命中   {"success": true, "documents": [{"title", "score", "content"}], "context": "..."}
    未命中 {"success": false, "message": "知识库中未找到相关内容。"}
"""
from rag import build_rag_context
from ..schema import ok, fail


def search_knowledge(query: str) -> dict:
    """检索知识库并返回标准化结果。

    documents: 命中的 chunk 列表（title=文档/分类，score=融合相似度，content=chunk 文本）
    context:   已拼接好的参考资料文本（可直接注入 RAG 系统提示词）
    """
    context, hits = build_rag_context(query)
    if not hits:
        return fail(message="知识库中未找到相关内容。")

    documents = [
        {
            "title": f"{h['doc']}/{h['category']}",
            "score": round(h["score"], 3),
            "content": h["text"],
        }
        for h in hits
    ]
    return ok(documents=documents, context=context)

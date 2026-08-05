# -*- coding: utf-8 -*-
"""知识检索业务层：包装现有 RAG pipeline（rag.py 原样复用，协议化不重写算法）。

输出标准化：
    命中   {"success": true, "documents": [{"title", "score", "content"}], "context": "..."}
    未命中 {"success": false, "message": "知识库中未找到相关内容。"}
"""
import logging
import threading

import chromadb

import config
from rag import build_index, build_rag_context
from ..schema import ok, fail

logger = logging.getLogger(__name__)

_index_lock = threading.Lock()
_index_checked = False


def _ensure_index():
    """首次检索前确保向量库已构建（Docker 部署的新卷是空库，否则检索全部落空）。

    惰性执行：服务启动快；首次知识问答时若库为空则自动构建
    （含首次 bge 模型下载，走 HF_ENDPOINT 国内镜像）。进程内只检查一次。
    """
    global _index_checked
    if _index_checked:
        return
    with _index_lock:
        if _index_checked:
            return
        try:
            client = chromadb.PersistentClient(path=config.CHROMA_DIR)
            cols = client.list_collections()
            needs_build = len(cols) == 0 or cols[0].count() == 0  # 无库或空库都需构建
            if needs_build:
                logger.info("[knowledge] 向量库为空，自动构建知识库索引…")
                count = build_index()
                logger.info("[knowledge] 向量库构建完成: %d chunks", count)
            else:
                logger.info("[knowledge] 向量库已存在，跳过构建")
        except Exception as e:
            logger.warning("[knowledge] 向量库初始化失败（本次检索将落空）: %s", e)
        finally:
            _index_checked = True


def search_knowledge(query: str) -> dict:
    """检索知识库并返回标准化结果。

    documents: 命中的 chunk 列表（title=文档/分类，score=融合相似度，content=chunk 文本）
    context:   已拼接好的参考资料文本（可直接注入 RAG 系统提示词）
    """
    _ensure_index()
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

import os
import logging

# ===== 强制离线模式：只用本地缓存的模型权重，不联网 =====
# 模型在 ~/.cache/huggingface/hub/ 下（首次 test_embedding.py 已下载）
os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["TRANSFORMERS_OFFLINE"] = "1"

import numpy as np
import chromadb
from sentence_transformers import SentenceTransformer

import config

logger = logging.getLogger(__name__)

# ===== embedding 模型单例（进程启动时加载一次，不要每次检索都加载）=====
_encoder = None


def _get_encoder():
    """懒加载 embedding 模型，全局只加载一次。"""
    global _encoder
    if _encoder is None:
        _encoder = SentenceTransformer(config.EMBEDDING_MODEL)
    return _encoder


def load_knowledge():
    """读取 knowledge/ 下所有 md 文件，返回 [{'filename', 'content'}, ...]。"""

    knowledge_dir = os.path.join(
        os.path.dirname(__file__),
        "knowledge"
    )

    documents = []

    # 遍历knowledge目录下所有文件
    for filename in os.listdir(knowledge_dir):

        # 只读取md文件
        if filename.endswith(".md"):

            file_path = os.path.join(
                knowledge_dir,
                filename
            )

            with open(
                file_path,
                "r",
                encoding="utf-8"
            ) as f:

                content = f.read()

            documents.append({
                "filename": filename,
                "content": content
            })

    return documents


# ---------------------------------------------------------------------------
# 切分：按 Q&A 单元切块（领域定制，非通用按字数切）
# ---------------------------------------------------------------------------
def _parse_doc_title(content):
    """提取一级标题 # xxx 作为文档标题，去掉 markdown 的 # 前缀。"""
    for line in content.splitlines():
        if line.startswith("# ") and not line.startswith("## "):
            return line.lstrip("# ").strip()
    return "未命名文档"


def chunk_by_qa(content, doc_title):
    """按 Q&A 单元切分一个文档。

    你的 FAQ 格式规整：
        # 文档标题
        ## 分类标题
        **Q：问题？**
        - 答案行...
        - 答案行...

    每个 chunk = 一个完整的 Q&A，并带上它所属的「分类标题」作为上下文。
    遇到 **Q： 即开始一个新 chunk，之前的答案归到上一个 Q。

    Returns:
        list[dict]: 每个 dict 形如
            {
              "doc": "退货退款 FAQ",      # 来自一级标题
              "category": "退货条件",      # 来自二级标题
              "q": "**Q：什么情况...？**",
              "a": "- 质量问题...",        # 该问题的答案（多行）
            }
    """
    current_category = ""
    current_q = None
    answer_lines = []
    chunks = []

    def flush():
        """把当前累积的 Q + 答案存为一个 chunk。"""
        if current_q is not None and answer_lines:
            answer = "\n".join(answer_lines).strip()
            chunks.append({
                "doc": doc_title,
                "category": current_category,
                "q": current_q.strip(),
                "a": answer,
            })

    for line in content.splitlines():
        # 二级标题：更新当前分类（不切 chunk，只记录归属）
        if line.startswith("## "):
            flush()  # 切分类时，把上一个 Q 收尾
            current_category = line.lstrip("# ").strip()
            current_q = None
            answer_lines = []
            continue

        # 新问题：开始一个新 chunk
        if line.startswith("**Q："):
            flush()  # 把上一个 Q 存掉
            current_q = line
            answer_lines = []
        elif current_q is not None:
            # 属于当前问题的答案行（跳过答案前的空行，但保留答案内部的空行）
            answer_lines.append(line)

    # 文件末尾：收尾最后一个 Q
    flush()
    return chunks


def chunk_documents(documents):
    """对多个文档批量切分，返回扁平的 chunk 列表。

    Args:
        documents: load_knowledge() 的返回值
    Returns:
        list[dict]: 每个 chunk 带上 doc / category / q / a / source（来源文件名）
    """
    all_chunks = []
    for doc in documents:
        doc_title = _parse_doc_title(doc["content"])
        qa_list = chunk_by_qa(doc["content"], doc_title)
        for qa in qa_list:
            qa["source"] = doc["filename"]  # 挂上来源文件，方便溯源
            all_chunks.append(qa)
    return all_chunks


def chunk_to_text(chunk):
    """把一个 chunk 拼成「带三级上下文的可读文本」，用于 embedding 和拼 prompt。

    拼接格式（三级上下文）：
        [文档] 退货退款 FAQ
        [分类] 退货条件
        Q：什么情况可以退货？
        - 质量问题、发错货 → 必须退，运费我出。
        ...
    """
    return (
        f"[文档] {chunk['doc']}\n"
        f"[分类] {chunk['category']}\n"
        f"{chunk['q']}\n"
        f"{chunk['a']}"
    )


# ---------------------------------------------------------------------------
# 建库：chunk → embedding → 存入 Chroma（持久化到磁盘）
# ---------------------------------------------------------------------------
def build_index():
    """读知识库 → 切分 → 向量化 → 存入 Chroma。

    独立脚本调用（建一次即可），不是每次启动服务都跑。
    返回 chunk 数量。
    """
    # 1. 读取 + 切分
    docs = load_knowledge()
    chunks = chunk_documents(docs)
    logger.info("[rag] 读取 %d 个文档，切出 %d 个 chunk", len(docs), len(chunks))

    # 2. 准备 Chroma（持久化到 vector_store/）
    client = chromadb.PersistentClient(path=config.CHROMA_DIR)
    collection = client.get_or_create_collection(
        name=config.CHROMA_COLLECTION,
        metadata={"hnsw:space": "cosine"},  # 用余弦相似度
    )

    # 3. 准备数据
    ids = []
    texts = []
    metadatas = []
    for i, chunk in enumerate(chunks):
        ids.append(f"{chunk['source']}#{i}")  # 稳定 id，同 id 为 upsert
        texts.append(chunk_to_text(chunk))
        metadatas.append({
            "doc": chunk["doc"],
            "category": chunk["category"],
            "source": chunk["source"],
        })

    # 4. 批量 embedding + 写入
    encoder = _get_encoder()
    embeddings = encoder.encode(texts).tolist()
    collection.upsert(
        ids=ids,
        documents=texts,
        embeddings=embeddings,
        metadatas=metadatas,
    )
    logger.info("[rag] 建库完成: %d 个 chunk 写入 Chroma (%s)", len(chunks), config.CHROMA_DIR)
    return len(chunks)


# ---------------------------------------------------------------------------
# 检索：用户问题 → 从 Chroma 里找最相似的 chunk（带轻量重排序）
# ---------------------------------------------------------------------------
def _extract_question(chunk_text):
    """从 chunk 文本里提取 **Q：...** 那一行，用于精排。

    chunk 格式：
        [文档] xxx
        [分类] xxx
        **Q：问题？**
        - 答案...
    提取出 **Q：...？** 那行，没有就返回 None。
    """
    for line in chunk_text.splitlines():
        stripped = line.strip()
        if stripped.startswith("**Q：") or stripped.startswith("**Q:"):
            # 去掉 ** 包裹，拿到问题正文
            return stripped.strip("*").replace("Q：", "").replace("Q:", "").strip()
    return None


def _cosine_sim(a, b):
    """numpy 向量余弦相似度。"""
    return float(
        np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b) + 1e-8)
    )


def retrieve_safe(query, top_k=None):
    """retrieve() 的容错版：任何异常（未建库/模型不可用等）一律返回 []，不炸流程。

    供路由注入层（app.py knowledge 分支）和 tools.py 兜底调用。
    """
    try:
        return retrieve(query, top_k=top_k)
    except Exception as e:
        logger.warning("[rag] retrieve_safe 检索失败，降级为空结果: %s", e)
        return []


def retrieve(query, top_k=None):
    """从知识库检索与 query 最相关的 chunk（轻量重排序版）。

    流程（两阶段检索）：
        1. 粗排：Chroma 向量检索召回 RAG_RECALL_K 条（按整段文本的相似度）
        2. 精排：对每个候选，用「用户问题 vs chunk 的问题句」单独算一次相似度，
           与粗排分加权融合（各 0.5），按融合分重排
        3. 过滤：融合分低于阈值的丢弃
        4. 截断：取 top_k 条返回

    为什么精排有用：chunk 的「问题句」是结构化的，用户问"能退生鲜吗"和
    知识库"什么情况可以退货？"在问题句层面匹配更准，而整段文本相似度会被
    答案里的无关词稀释。

    Returns:
        list[dict]: 每个 dict 含 text / score / doc / category / source
        若无高相关结果，返回空列表。
    """
    top_k = top_k or config.RAG_TOP_K
    client = chromadb.PersistentClient(path=config.CHROMA_DIR)
    collection = client.get_collection(name=config.CHROMA_COLLECTION)

    # ---------- 1. 粗排：扩大召回 ----------
    encoder = _get_encoder()
    query_embedding = encoder.encode([query]).tolist()
    results = collection.query(
        query_embeddings=query_embedding,
        n_results=config.RAG_RECALL_K,  # 召回比 top_k 多
    )

    if not (results and results["documents"] and results["documents"][0]):
        return []

    # ---------- 2. 精排：对粗排候选做二次精细打分 ----------
    candidates = []
    for i, doc in enumerate(results["documents"][0]):
        distance = results["distances"][0][i]
        coarse_score = 1 - distance  # 粗排分（整段文本相似度）

        # 提取 chunk 的问题句，单独算相似度
        question = _extract_question(doc)
        if question:
            q_embedding = encoder.encode([question])[0]
            fine_score = _cosine_sim(encoder.encode([query])[0], q_embedding)
        else:
            fine_score = coarse_score  # 没有问题句，退回用粗排分

        # 融合分：粗排 + 精排 各占一半
        final_score = 0.5 * coarse_score + 0.5 * fine_score
        meta = results["metadatas"][0][i]
        candidates.append({
            "text": doc,
            "score": final_score,
            "coarse": coarse_score,
            "fine": fine_score,
            "doc": meta.get("doc", ""),
            "category": meta.get("category", ""),
            "source": meta.get("source", ""),
        })

    # ---------- 3. 过滤 + 4. 截断 ----------
    candidates.sort(key=lambda x: x["score"], reverse=True)
    hits = [c for c in candidates if c["score"] >= config.RAG_SIMILARITY_THRESHOLD][:top_k]
    return hits


# ---------------------------------------------------------------------------
# 生成：检索结果 + 用户问题 → 拼入 prompt → DeepSeek 回答
# ---------------------------------------------------------------------------
RAG_SYSTEM_TEMPLATE = """你是智能客服Agent。请【只】基于以下参考资料回答用户问题。
参考资料中没有的内容，就说"抱歉，这个问题我暂时无法确认，建议联系人工客服"。
不要编造信息。

【参考资料】
{context}

如果用户的问题和以上资料无关（比如闲聊、问候），请用正常语气直接回复，不需要引用资料。"""


def build_rag_context(user_query):
    """检索知识库，把命中的 chunk 拼成参考资料文本。

    供路由注入层（app.py knowledge 分支）使用：
        命中 → 返回 (context_str, hits)，context_str 可直接填进 RAG_SYSTEM_TEMPLATE
        未命中 → 返回 (None, [])，调用方改用普通 system + 拒答约束

    Returns:
        (context_str, hits): context_str 为 None 表示没查到相关内容。
    """
    retrieved = retrieve_safe(user_query)

    if not retrieved:
        return None, []

    context_parts = []
    for hit in retrieved:
        context_parts.append(
            f"[来源: {hit['doc']}/{hit['category']} (相似度: {hit['score']:.2f})]\n"
            f"{hit['text']}"
        )
    context = "\n\n---\n\n".join(context_parts)
    return context, retrieved


def build_rag_messages(user_query):
    """检索知识库 + 拼装成可用的 messages。

    Returns:
        (messages, retrieved): messages 供 LLM 用，retrieved 是检索结果（用于调试）
    """
    context, retrieved = build_rag_context(user_query)

    if context:
        system_content = RAG_SYSTEM_TEMPLATE.format(context=context)
    else:
        # 没查到相关内容，用普通 system prompt
        system_content = config.SYSTEM_PROMPT

    messages = [
        {"role": "system", "content": system_content},
        {"role": "user", "content": user_query},
    ]
    return messages, retrieved


if __name__ == "__main__":
    # 自测：切分所有知识库并打印统计
    docs = load_knowledge()
    chunks = chunk_documents(docs)
    print(f"加载 {len(docs)} 个文档，切出 {len(chunks)} 个 chunk\n")
    for i, c in enumerate(chunks):
        print(f"[{i+1}] [{c['doc']} / {c['category']}] {c['q']}")
        print(f"    答案: {c['a'][:50]}{'...' if len(c['a']) > 50 else ''}")
        print()
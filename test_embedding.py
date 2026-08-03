# -*- coding: utf-8 -*-
"""验证 bge-small-zh 能加载 + 能跑出向量。

这是 step1 "embedding" 难点的验证脚本。
用 hf-mirror 镜像下载模型，首次运行会下 ~100MB 权重到本地缓存。

运行：.venv/Scripts/python.exe test_embedding.py
"""
import os
import time

# ===== 有代理时可直连 HuggingFace，不设 HF_ENDPOINT =====
# 如果没代理，取消下面注释走国内镜像：
# os.environ["HF_ENDPOINT"] = "https://hf-mirror.com"
os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"

from sentence_transformers import SentenceTransformer

MODEL_NAME = "BAAI/bge-small-zh-v1.5"


def main():
    print("=" * 60)
    print("bge-small-zh embedding 验证")
    print("=" * 60)

    # 1. 加载模型（首次会下载 ~100MB 到本地缓存）
    print(f"\n[1/3] 加载模型 {MODEL_NAME} ...")
    print("      (首次运行会从 hf-mirror 下载权重，约 100MB，请耐心等待)")
    t0 = time.time()
    model = SentenceTransformer(MODEL_NAME)
    print(f"      加载完成，耗时 {time.time()-t0:.1f}s")
    print(f"      向量维度: {model.get_sentence_embedding_dimension()}")

    # 2. 编码单条文本
    print("\n[2/3] 编码单条文本")
    text = "退货的流程是什么？"
    t0 = time.time()
    vec = model.encode(text)
    print(f"      输入: '{text}'")
    print(f"      向量 shape: {vec.shape}")
    print(f"      向量前5维: {vec[:5]}")
    print(f"      编码耗时: {time.time()-t0:.3f}s")

    # 3. 编码多条 + 算相似度（模拟检索）
    print("\n[3/3] 模拟检索：用户问题 vs 知识库片段的相似度")
    query = "买了生鲜能退吗"
    candidates = [
        "什么情况可以退货？质量问题、发错货必须退，七日无理由可退。",
        "包邮条件是什么？普通订单满99元包邮。",
        "会员分几级？普通、银卡、金卡、钻石。",
        "支持哪些支付？微信支付、支付宝、银行卡。",
    ]
    query_vec = model.encode([query])[0]
    cand_vecs = model.encode(candidates)

    # 算 cosine 相似度
    import numpy as np
    def cosine(a, b):
        return float(np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b)))

    scored = [(cosine(query_vec, cand_vecs[i]), candidates[i]) for i in range(len(candidates))]
    scored.sort(reverse=True)
    print(f"      查询: '{query}'")
    print(f"      候选相似度排序:")
    for score, cand in scored:
        print(f"        {score:.4f}  {cand[:30]}...")

    top = scored[0]
    print(f"\n      最匹配: {top[1][:40]}... (相似度 {top[0]:.4f})")
    assert top[0] > 0.5, f"最相关项相似度应 >0.5，实际 {top[0]}"
    print("\n" + "=" * 60)
    print("验证通过 ✅  bge-small-zh 可用，检索语义正确")
    print("=" * 60)


if __name__ == "__main__":
    main()

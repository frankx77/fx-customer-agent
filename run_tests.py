# -*- coding: utf-8 -*-
"""一键运行全部测试：自动探测前置依赖，缺什么提示什么。

分组与前置：
    G1 无依赖     test_router.py                意图路由（纯逻辑）
    G2 需 Redis   test_memory.py / test_tools.py 记忆与工具标准化
    G3 模型+Chroma test_rag.py                   建库/检索/生成（需 DeepSeek 网络）
    G4 需 MCP     test_mcp_knowledge/order/customer.py  协议层（3 个 MCP Server 运行中）
    G5 需全部     e2e_rag_test.py                端到端（全部服务运行中）

用法：
    python run_tests.py            # 按组跑，缺前置自动跳过并提示
    python run_tests.py --group 4  # 只跑指定组
    python run_tests.py --strict   # 缺前置视为失败（不跳过）
"""
import argparse
import socket
import subprocess
import sys

PYTHON = sys.executable

GROUPS = [
    {
        "name": "G1 意图路由（纯逻辑）",
        "requires": [],
        "tests": ["test_router.py"],
    },
    {
        "name": "G2 记忆/工具标准化",
        "requires": ["redis"],
        "tests": ["test_memory.py", "test_tools.py"],
    },
    {
        "name": "G3 RAG pipeline",
        "requires": ["redis", "chroma"],
        "tests": ["test_rag.py"],
    },
    {
        "name": "G4 MCP 协议层",
        "requires": ["mcp_servers"],
        "tests": ["test_mcp_knowledge.py", "test_mcp_order.py", "test_mcp_customer.py"],
    },
    {
        "name": "G5 端到端",
        "requires": ["redis", "mcp_servers"],
        "tests": ["e2e_rag_test.py"],
    },
]

MCP_PORTS = [8766, 8767, 8768]


def check_redis():
    try:
        import redis as redis_lib
        import config
        return redis_lib.Redis(
            host=config.REDIS_HOST, port=config.REDIS_PORT, socket_connect_timeout=2
        ).ping()
    except Exception:
        return False


def check_chroma():
    import os
    return os.path.isdir(os.path.join(os.path.dirname(__file__), "vector_store"))


def check_mcp_servers():
    for port in MCP_PORTS:
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=1):
                pass
        except OSError:
            return False
    return True


def check(requirement):
    return {
        "redis": check_redis,
        "chroma": check_chroma,
        "mcp_servers": check_mcp_servers,
    }[requirement]()


def hint(requirement):
    return {
        "redis": "Redis 未运行（localhost:6379）",
        "chroma": "向量库缺失，先运行: python test_rag.py 建库",
        "mcp_servers": "MCP Server 未运行，先启动: python run_all.py",
    }[requirement]


def main():
    parser = argparse.ArgumentParser(description="一键运行全部测试（缺前置自动跳过）")
    parser.add_argument("--group", type=int, choices=range(1, len(GROUPS) + 1), help="只跑指定组")
    parser.add_argument("--strict", action="store_true", help="缺前置视为失败（不跳过）")
    args = parser.parse_args()

    groups = [GROUPS[args.group - 1]] if args.group else GROUPS
    total = passed = skipped = failed = 0

    for group in groups:
        print(f"\n{'='*60}\n【{group['name']}】\n{'='*60}")
        missing = [r for r in group["requires"] if not check(r)]
        if missing:
            for r in missing:
                print(f"  ⚠️ 跳过：{hint(r)}")
            if args.strict:
                failed += len(group["tests"])
            else:
                skipped += len(group["tests"])
            continue

        for test in group["tests"]:
            total += 1
            print(f"  运行 {test} ...")
            proc = subprocess.run([PYTHON, test])
            if proc.returncode == 0:
                passed += 1
                print(f"  ✅ {test} 通过")
            else:
                failed += 1
                print(f"  ❌ {test} 失败（退出码 {proc.returncode}）")

    print(f"\n{'='*60}\n结果: {passed} 通过 / {failed} 失败 / {skipped} 跳过（共 {total + skipped} 项）")
    if skipped:
        print("提示: 被跳过的组缺少前置依赖，见上方说明")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())

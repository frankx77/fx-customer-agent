# -*- coding: utf-8 -*-
"""四层记忆系统验证脚本。

不依赖外部 LLM / 网络：用 monkeypatch 把 llm.summarize / extract_profile 替换成本地桩，
纯逻辑验证窗口截断、摘要累积、token 压缩、画像更新、重启后读取。

需要本地 Redis（默认 localhost:6379）。运行：
    .venv/Scripts/python.exe test_memory.py
"""
import json

import config
import memory
import memory as mem_mod


# 用一个带前缀的测试 user_id，避免污染真实数据
TEST_UID = "test_user_zcode"


def reset():
    """清空测试用户的全部记忆。"""
    from memory import redis_client, _recent_key, _summary_key, _profile_key
    redis_client.delete(_recent_key(TEST_UID), _summary_key(TEST_UID), _profile_key(TEST_UID))


def setup_local_stubs():
    """用本地桩替换 LLM 调用，让测试不依赖网络且结果可控。"""

    # summarize 桩：把旧对话的关键词拼进摘要，便于断言摘要是否累积
    def fake_summarize(old_messages, existing_summary=""):
        facts = []
        for m in old_messages:
            facts.append(f"{m['role']}:{m['content']}")
        chunk = "; ".join(facts)
        return (existing_summary + " | " + chunk).strip(" |")

    # extract_profile 桩：简单地把用户消息塞进 notes
    def fake_extract_profile(user_message, ai_message, existing_profile):
        merged = dict(existing_profile)
        notes = merged.get("notes", "")
        merged["notes"] = (notes + " | " + user_message).strip(" |")
        merged["name"] = "测试用户"
        return merged

    memory.summarize = fake_summarize
    memory.extract_profile = fake_extract_profile
    # llm 模块里的真实函数名也被 memory 引用，需同时替换 memory 命名空间内的引用
    mem_mod.summarize = fake_summarize


# ---------------------------------------------------------------------------
def test_token_count():
    """tiktoken 计数单测。"""
    n1 = memory.count_tokens("你好，世界")
    n2 = memory.count_tokens("")
    assert n1 > 0, "非空文本 token 数应 > 0"
    assert n2 == 0, "空文本 token 数应为 0"
    msgs = [{"role": "user", "content": "查询订单 10001"}]
    assert memory.count_messages_tokens(msgs) > 0
    print(f"  [OK] token计数: '你好，世界'={n1} tokens, 空串={n2}")


def test_recent_window():
    """功能1：写超过 RECENT_WINDOW 轮后，recent 始终 ≤ 窗口。"""
    reset()
    # 写 2 * (RECENT_WINDOW + 3) 条消息 = RECENT_WINDOW+3 轮
    rounds = config.RECENT_WINDOW + 3
    for i in range(rounds):
        memory.add_message(TEST_UID, "user", f"用户第{i}句")
        memory.add_message(TEST_UID, "assistant", f"客服第{i}句")

    recent = memory._get_recent(TEST_UID)
    max_msgs = config.RECENT_WINDOW * 2
    assert len(recent) <= max_msgs, (
        f"recent 应 ≤ {max_msgs} 条({config.RECENT_WINDOW}轮)，实际 {len(recent)}"
    )
    summary = memory._get_summary(TEST_UID)
    assert summary, "超出窗口后应已生成摘要"
    print(f"  [OK] 窗口截断: 写了{rounds}轮, recent剩{len(recent)}条"
          f"({len(recent)//2}轮), summary非空")


def test_summary_accumulates():
    """功能2：溢出的旧消息应进入 summary。"""
    reset()
    memory.add_message(TEST_UID, "user", "我的订单号是10001")
    memory.add_message(TEST_UID, "assistant", "好的，已记录")
    # 再多写几轮触发窗口压缩
    for i in range(config.RECENT_WINDOW + 1):
        memory.add_message(TEST_UID, "user", f"闲聊{i}")
        memory.add_message(TEST_UID, "assistant", f"回复{i}")

    summary = memory._get_summary(TEST_UID)
    assert "10001" in summary, "旧消息的关键信息(10001)应进入 summary"
    print(f"  [OK] 摘要累积: summary 包含旧消息信息(10001)")


def test_token_safety_valve():
    """功能3：token 超阈值时进一步压缩 recent。"""
    reset()
    # 临时把阈值调到很低，强制触发 token 安全阀
    orig_trigger = config.SUMMARY_TRIGGER_TOKENS
    orig_keep = config.SUMMARY_KEEP_RECENT
    config.SUMMARY_TRIGGER_TOKENS = 200  # 极低阈值
    config.SUMMARY_KEEP_RECENT = 2
    try:
        # 写一大段长文本消息
        long_text = "这是一段很长的测试文本，" * 50
        for i in range(config.RECENT_WINDOW):
            memory.add_message(TEST_UID, "user", long_text)
            memory.add_message(TEST_UID, "assistant", long_text)

        recent = memory._get_recent(TEST_UID)
        summary = memory._get_summary(TEST_UID)
        msgs = memory.get_memory(TEST_UID)
        total = memory.count_messages_tokens(msgs)
        # 压缩后应大幅下降（虽不一定到阈值，因为 recent 有最小保留轮）
        assert summary, "token 安全阀应已触发摘要"
        assert len(recent) <= config.SUMMARY_KEEP_RECENT * 2 + 2, (
            f"recent 应被压到接近最小保留轮，实际 {len(recent)}"
        )
        print(f"  [OK] token安全阀: 触发后 recent={len(recent)}条, "
              f"当前总token≈{total}, summary非空")
    finally:
        config.SUMMARY_TRIGGER_TOKENS = orig_trigger
        config.SUMMARY_KEEP_RECENT = orig_keep


def test_profile_update():
    """功能4：画像应被抽取并存储。"""
    reset()
    # 直接测试 update_profile / get_profile 路径
    memory.update_profile(TEST_UID, {"name": "张三", "preferences": ["电子产品"]})
    profile = memory.get_profile(TEST_UID)
    assert profile.get("name") == "张三"
    assert "电子产品" in profile.get("preferences", [])
    print(f"  [OK] 画像存储: {profile}")


def test_get_memory_assembly():
    """get_memory 应拼出 system[+profile] + summary + recent。"""
    reset()
    memory.update_profile(TEST_UID, {"name": "李四"})
    memory.add_message(TEST_UID, "user", "你好")
    memory.add_message(TEST_UID, "assistant", "您好")

    msgs = memory.get_memory(TEST_UID)
    # 第一条是 system
    assert msgs[0]["role"] == "system"
    assert "李四" in msgs[0]["content"], "profile 应注入 system"
    print(f"  [OK] 消息拼装: 第一条system含profile, 共{len(msgs)}条")


def test_persistence():
    """重启模拟：重新 import 后数据仍在（同一 Redis）。"""
    reset()
    memory.add_message(TEST_UID, "user", "持久化测试")
    # 模拟“重启”：重新读一次
    recent = memory._get_recent(TEST_UID)
    assert any("持久化测试" in m["content"] for m in recent), "重启后应能读到历史"
    print(f"  [OK] 持久化: 重新读取 recent 含历史消息")


def main():
    setup_local_stubs()
    print("=" * 60)
    print("四层记忆系统验证 (user=%s)" % TEST_UID)
    print("=" * 60)
    tests = [
        ("Token计数", test_token_count),
        ("功能1-窗口Memory", test_recent_window),
        ("功能2-Summary累积", test_summary_accumulates),
        ("功能3-Token安全阀", test_token_safety_valve),
        ("功能4-Profile存储", test_profile_update),
        ("消息拼装", test_get_memory_assembly),
        ("持久化", test_persistence),
    ]
    passed = 0
    for name, fn in tests:
        print(f"\n[{name}]")
        try:
            fn()
            passed += 1
        except AssertionError as e:
            print(f"  [FAIL] {e}")
        except Exception as e:
            print(f"  [ERROR] {type(e).__name__}: {e}")
    reset()  # 清理测试数据
    print("\n" + "=" * 60)
    print(f"结果: {passed}/{len(tests)} 通过")
    print("=" * 60)


if __name__ == "__main__":
    main()

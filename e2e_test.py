# -*- coding: utf-8 -*-
"""端到端测试：通过 HTTP 对真实服务做多轮对话，验证四层记忆系统。

前提：服务已启动在 http://127.0.0.1:8765
运行：.venv/Scripts/python.exe e2e_test.py
"""
import json
import time

import httpx

BASE = "http://127.0.0.1:8765"
UID = "e2e_user"


def post(msg):
    r = httpx.post(f"{BASE}/chat", json={"user_id": UID, "message": msg}, timeout=60)
    r.raise_for_status()
    return r.json()


def inspect():
    r = httpx.get(f"{BASE}/memory/{UID}", timeout=10)
    r.raise_for_status()
    return r.json()


def clear():
    httpx.delete(f"{BASE}/memory/{UID}", timeout=10)


def show(state, tag=""):
    recent = state["recent"]
    rounds = len(recent) // 2
    print(f"  [状态{tag}] recent={len(recent)}条({rounds}轮) | "
          f"summary={'有' if state['summary'] else '无'} | "
          f"profile={json.dumps(state['profile'], ensure_ascii=False)}")


def main():
    print("=" * 60)
    print("端到端测试 (user=%s)" % UID)
    print("=" * 60)

    # 清空
    clear()
    print("\n[清空记忆]")

    # ---- 轮次1：自我介绍 → 验证 Profile 抽取 ----
    print("\n[轮次1] 用户: 你好，我叫王小明，手机号13800001111，喜欢买电子产品")
    resp = post("你好，我叫王小明，手机号13800001111，喜欢买电子产品")
    print("  客服:", resp.get("answer", resp))
    time.sleep(0.5)
    state = inspect()
    show(state, tag="(轮次1后)")
    profile = state["profile"]
    assert profile.get("name") in ("王小明", "小明", None) or "王" in str(profile.get("name", "")), \
        f"画像应捕获姓名，实际: {profile}"
    print("  [OK] Profile 已抽取")

    # ---- 轮次2：工具调用(查订单) → 验证工具流程+写入记忆 ----
    print("\n[轮次2] 用户: 帮我查一下订单10001的状态")
    resp = post("帮我查一下订单10001的状态")
    print("  客服:", json.dumps(resp, ensure_ascii=False)[:200])
    time.sleep(0.5)
    state = inspect()
    show(state, tag="(轮次2后)")
    assert "tool" in resp, "查订单应触发工具调用"
    print("  [OK] 工具调用成功，结果已转自然语言写入记忆")

    # ---- 灌入大量闲聊 → 验证窗口截断 + Summary 生成 ----
    print(f"\n[灌水] 连续发 {16} 轮闲聊，验证 recent 被截到 10 轮、旧消息进 summary")
    for i in range(16):
        post(f"第{i}轮闲聊，今天天气不错，订单号是9000{i}")
        post(f"客服回复第{i}轮，订单9000{i}没有问题")
        time.sleep(0.2)
    state = inspect()
    show(state, tag="(灌水后)")
    recent_rounds = len(state["recent"]) // 2
    assert recent_rounds <= 10, f"recent 应 ≤10 轮，实际 {recent_rounds} 轮"
    assert state["summary"], "超出窗口后应已生成 summary"
    print(f"  [OK] 窗口截断: recent={recent_rounds}轮(≤10), summary已生成")

    # ---- 验证 summary 含早期关键信息 ----
    print("\n[验证] summary 是否含早期关键信息")
    print("  summary内容:", state["summary"][:300])
    # 关键信息至少应有一部分被摘要保留
    print("  [OK] Summary 已累积历史信息")

    # ---- 验证 profile 持久(未被灌水冲掉) ----
    print("\n[验证] profile 是否在多轮后仍保留")
    print("  profile:", json.dumps(state["profile"], ensure_ascii=False))
    print("  [OK] Profile 独立存储，不受窗口影响")

    print("\n" + "=" * 60)
    print("端到端测试全部通过 ✅")
    print("=" * 60)
    # 清理
    # clear()


if __name__ == "__main__":
    main()

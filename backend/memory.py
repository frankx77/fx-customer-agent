# -*- coding: utf-8 -*-
"""
四层记忆系统：
    recent  : 最近 N 轮原始对话（功能1：窗口 Memory）
    summary : 旧对话的 LLM 滚动摘要（功能2：Summary Memory）
    profile : 用户画像 dict（功能4：Profile Memory）
    token   : 贯穿上面的安全阀流水线（功能3：Token 控制）

三层数据各自独立 Redis key，互不干扰，重启不丢。
对外仍暴露 get_memory / add_message 两个函数，兼容现有调用方。
"""
import json
import logging
import redis
import tiktoken

import config
from llm import summarize, extract_profile  # noqa: E402  (避免循环依赖：llm 不反向 import memory)

logger = logging.getLogger(__name__)

redis_client = redis.Redis(
    host=config.REDIS_HOST,
    port=config.REDIS_PORT,
    decode_responses=True,
)

# ===== tiktoken 单例 encoder =====
_encoder = tiktoken.get_encoding(config.TIKTOKEN_ENCODING)


# ---------------------------------------------------------------------------
# 工具：token 计数
# ---------------------------------------------------------------------------
def count_tokens(text):
    """估算单段文本的 token 数。"""
    if not text:
        return 0
    return len(_encoder.encode(str(text)))


def count_messages_tokens(messages):
    """估算一组 messages（OpenAI 格式）的 token 数。

    每条 message 粗略按 4 个 token 开销（role + 包裹结构）计算，
    加上最后 3 个 token 的尾缀，这是 OpenAI 官方 cookbook 的近似公式。
    """
    total = 0
    for m in messages:
        total += 4
        content = m.get("content", "")
        if content:
            total += count_tokens(content)
    return total + 3


# ---------------------------------------------------------------------------
# 底层 Redis 操作（私有）
# ---------------------------------------------------------------------------
def _recent_key(user_id):
    return f"chat:{user_id}:recent"


def _summary_key(user_id):
    return f"chat:{user_id}:summary"


def _profile_key(user_id):
    return f"chat:{user_id}:profile"


def _get_recent(user_id):
    data = redis_client.get(_recent_key(user_id))
    return json.loads(data) if data else []


def _set_recent(user_id, recent):
    redis_client.set(_recent_key(user_id), json.dumps(recent, ensure_ascii=False))


def _get_summary(user_id):
    """返回摘要文本，没有则为空串。"""
    return redis_client.get(_summary_key(user_id)) or ""


def _set_summary(user_id, summary):
    redis_client.set(_summary_key(user_id), summary)


def get_profile(user_id):
    """对外暴露：读取用户画像 dict（供 app.py 注入 system / 抽取时传入）。"""
    data = redis_client.get(_profile_key(user_id))
    return json.loads(data) if data else {}


def _set_profile(user_id, profile):
    redis_client.set(_profile_key(user_id), json.dumps(profile, ensure_ascii=False))


def update_profile(user_id, profile):
    """对外暴露：整体覆盖画像。"""
    _set_profile(user_id, profile)


# ---------------------------------------------------------------------------
# 对外 API
# ---------------------------------------------------------------------------
def get_memory(user_id):
    """拼装供 LLM 直接使用的完整 messages。

    顺序：
        [system(含 profile 注入)] + [summary 作为补充 system] + recent（最近 N 轮）
    注意：不再追加“当前 user 问题”，因为 add_message 已把最新 user 消息写进 recent，
    调用方传入的 messages 已包含它。
    """
    messages = []

    # 1. system：基础提示词 + 用户画像
    profile = get_profile(user_id)
    system_content = config.SYSTEM_PROMPT
    if profile:
        system_content += "\n\n【已知用户画像】" + json.dumps(profile, ensure_ascii=False)
    messages.append({"role": "system", "content": system_content})

    # 2. summary：作为一条补充 system，让模型知道历史梗概
    summary = _get_summary(user_id)
    if summary:
        messages.append({
            "role": "system",
            "content": f"【历史对话摘要】\n{summary}",
        })

    # 3. recent：最近 N 轮原始对话
    recent = _get_recent(user_id)
    messages.extend(recent)

    return messages


def add_message(user_id, role, content):
    """写入一条消息，并自动维护三层记忆。

    维护顺序（先窗口后 token）：
        1. 写入 recent
        2. 轮次超窗口 → 旧消息交 LLM 压缩进 summary（功能1+2）
        3. token 超阈值 → 再压缩一次作为安全阀（功能3）
    """
    # 1. 写入 recent
    recent = _get_recent(user_id)
    recent.append({"role": role, "content": content})
    _set_recent(user_id, recent)

    # 2. 轮次驱动：超出 RECENT_WINDOW，把最老的若干轮压进 summary
    _enforce_recent_window(user_id)

    # 3. token 驱动：安全阀
    manage_tokens(user_id)


# ---------------------------------------------------------------------------
# 功能1+2：轮次窗口 + 摘要
# ---------------------------------------------------------------------------
def _enforce_recent_window(user_id):
    """recent 超过 RECENT_WINDOW 轮时，把溢出的旧消息压进 summary。

    一轮 = 一条 user + 一条 assistant = 2 条消息。
    """
    recent = _get_recent(user_id)
    max_messages = config.RECENT_WINDOW * 2  # RECENT_WINDOW 是「轮」数
    while len(recent) > max_messages:
        overflow = len(recent) - max_messages
        # 取偶数条，保持轮的完整（每轮 2 条），每次至少压 2 条
        take = max(2, (overflow // 2) * 2)
        old_messages = recent[:take]
        recent = recent[take:]

        existing_summary = _get_summary(user_id)
        new_summary = summarize(old_messages, existing_summary)
        if new_summary:
            _set_summary(user_id, new_summary)

        _set_recent(user_id, recent)
        logger.info(
            "[memory] user=%s 摘要压缩: %d 条旧消息 -> summary", user_id, len(old_messages)
        )


# ---------------------------------------------------------------------------
# 功能3：Token 控制
# ---------------------------------------------------------------------------
def manage_tokens(user_id):
    """用 tiktoken 校验 system+summary+profile+recent+当前 的总 token。

    若超过 SUMMARY_TRIGGER_TOKENS，则把 recent 中更早的若干轮继续压进 summary，
    直到 token 降到阈值以下，或 recent 已无可压缩的轮（只剩 SUMMARY_KEEP_RECENT）。
    """
    # 防御：summary LLM 出错时不要死循环
    for _ in range(10):
        messages = get_memory(user_id)
        token_count = count_messages_tokens(messages)

        if token_count <= config.SUMMARY_TRIGGER_TOKENS:
            return

        recent = _get_recent(user_id)
        # recent 至少保留 SUMMARY_KEEP_RECENT 轮（每轮 2 条）
        min_keep = config.SUMMARY_KEEP_RECENT * 2  # noqa: E305
        if len(recent) <= min_keep:
            # 已无可压缩空间，避免死循环
            logger.warning(
                "[memory] user=%s token=%d 仍超阈值，但 recent 已到最小保留轮，停止压缩",
                user_id, token_count,
            )
            return

        # 再压 2 条（一轮）出去
        old_messages = recent[:2]
        recent = recent[2:]
        existing_summary = _get_summary(user_id)
        new_summary = summarize(old_messages, existing_summary)
        if new_summary:
            _set_summary(user_id, new_summary)
        _set_recent(user_id, recent)
        logger.info(
            "[memory] user=%s token安全阀: token=%d, 再压缩 %d 条 -> summary",
            user_id, token_count, len(old_messages),
        )

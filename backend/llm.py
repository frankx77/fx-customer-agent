# -*- coding: utf-8 -*-
"""LLM 封装。

三个对外函数：
    chat_with_deepseek(messages, tools=None)   主对话（工具列表由调用方传入，
                                               来自 tools.registry / MCP 动态发现）
    summarize(old_messages, prev)       把旧对话并入已有摘要，返回新摘要文本（功能2）
    extract_profile(user_msg, ai_msg, prev)  从最新一轮抽取/更新用户画像 dict（功能4）
"""
import json
import logging
import os
from pathlib import Path

from dotenv import load_dotenv
from openai import AsyncOpenAI, OpenAI

import config

# .env 统一放 monorepo 根目录（docker-compose 也从根 .env 读取变量）：
# backend/llm.py → 父目录 backend → 再上一级 = 项目根
load_dotenv(Path(__file__).resolve().parent.parent / ".env")
logger = logging.getLogger(__name__)

# 同步 client：摘要 / 画像抽取等内部调用（非流式）
client = OpenAI(
    api_key=os.getenv("DEEPSEEK_API_KEY"),
    base_url="https://api.deepseek.com",
)
# 异步 client：v2.0 chat app 流式对话。
# 必须用异步：同步 client 的流式调用会阻塞事件循环，导致其他请求全部排队。
aclient = AsyncOpenAI(
    api_key=os.getenv("DEEPSEEK_API_KEY"),
    base_url="https://api.deepseek.com",
)


# ---------------------------------------------------------------------------
# 主对话
# ---------------------------------------------------------------------------
def chat_with_deepseek(messages, tools=None):
    """主对话。messages 由调用方拼好（system + summary + recent）。

    Args:
        tools: OpenAI function calling 格式的工具列表，由调用方从
               tools.registry 或 MCP 动态发现生成；None 表示不带工具
               （供 summarize / extract_profile 等内部调用，避免误触发工具）。
    返回 OpenAI ChatCompletion 对象，调用方自行判断 tool_calls / content。
    """
    response = client.chat.completions.create(
        model=config.CHAT_MODEL,
        messages=messages,
        tools=tools,
        tool_choice="auto" if tools else None,
        temperature=config.CHAT_TEMPERATURE,
    )
    return response


async def stream_chat(messages, tools=None):
    """流式主对话（v2.0 chat app）。异步生成器，逐段产出事件 dict：

        {"type": "delta", "content": str}        流式 token 片段（可多次）
        {"type": "message", "role": "assistant", 模型要求调用工具时，一次性给出
         "content": ..., "tool_calls": [...]}    完整 assistant 消息（已含 id/type）

    与 chat_with_deepseek 同协议：调用方收到 message 事件后，把该消息原样回传，
    再追加 tool 结果。返回流内容时不会再有 message 事件。
    """
    response = await aclient.chat.completions.create(
        model=config.CHAT_MODEL,
        messages=messages,
        tools=tools,
        tool_choice="auto" if tools else None,
        temperature=config.CHAT_TEMPERATURE,
        stream=True,
    )
    content_parts = []
    tool_calls = {}  # index -> {"id": str, "function": {"name": str, "arguments": str}}
    async for chunk in response:
        if not chunk.choices:
            continue
        delta = chunk.choices[0].delta
        if delta.content:
            content_parts.append(delta.content)
            yield {"type": "delta", "content": delta.content}
        if delta.tool_calls:
            # OpenAI 流式协议：tool_calls 按 index 分片到达，需跨 chunk 累积拼接
            for tc in delta.tool_calls:
                entry = tool_calls.setdefault(
                    tc.index, {"id": "", "function": {"name": "", "arguments": ""}}
                )
                if tc.id:
                    entry["id"] = tc.id
                if tc.function:
                    if tc.function.name:
                        entry["function"]["name"] += tc.function.name
                    if tc.function.arguments:
                        entry["function"]["arguments"] += tc.function.arguments
    if tool_calls:
        yield {
            "type": "message",
            "role": "assistant",
            "content": "".join(content_parts) or None,
            "tool_calls": [
                {"id": entry["id"], "type": "function", "function": entry["function"]}
                for _, entry in sorted(tool_calls.items())
            ],
        }


# ---------------------------------------------------------------------------
# 功能2：摘要
# ---------------------------------------------------------------------------
def summarize(old_messages, existing_summary=""):
    """把一批旧对话并入已有摘要，返回滚动更新后的摘要文本。

    Args:
        old_messages: list[dict]，被挤出窗口的旧消息（OpenAI 格式）
        existing_summary: str，已有的摘要文本（可能为空）
    Returns:
        str: 新摘要。失败时回退返回 existing_summary，保证不丢历史。
    """
    dialogue = _messages_to_text(old_messages)

    prompt = existing_summary.strip()
    if prompt:
        task = (
            "下面是已有的历史对话摘要，以及一段新的旧对话。请把新对话信息"
            "整合进已有摘要，输出一份更新后的摘要。要求：用第三人称、中文、"
            "保留关键事实（订单号、商品、诉求、已处理结果、用户偏好等）、"
            "去除冗余、控制在 300 字以内。\n\n"
            f"【已有摘要】\n{existing_summary}\n\n"
            f"【新并入的旧对话】\n{dialogue}\n\n"
            "请直接输出更新后的摘要正文，不要解释。"
        )
    else:
        task = (
            "请把下面这段客服对话总结成一份历史摘要。要求：用第三人称、中文、"
            "保留关键事实（订单号、商品、诉求、已处理结果、用户偏好等）、"
            "去除冗余、控制在 300 字以内。\n\n"
            f"【对话】\n{dialogue}\n\n"
            "请直接输出摘要正文，不要解释。"
        )

    try:
        resp = client.chat.completions.create(
            model=config.SUMMARY_MODEL,
            messages=[{"role": "user", "content": task}],
            temperature=config.SUMMARY_TEMPERATURE,
        )
        result = resp.choices[0].message.content.strip()
        return result or existing_summary
    except Exception as e:
        logger.warning("[llm.summarize] 失败，回退用旧摘要: %s", e)
        return existing_summary


# ---------------------------------------------------------------------------
# 功能4：用户画像抽取
# ---------------------------------------------------------------------------
_PROFILE_KEYS = ["name", "user_id", "phone", "address", "preferences", "notes"]


def extract_profile(user_message, ai_message, existing_profile):
    """从最新一轮对话抽取/更新用户画像。

    策略：独立 LLM 调用，要求模型输出 JSON，再与已有画像合并。
    Args:
        user_message: str，本轮用户发言
        ai_message: str，本轮助手回复
        existing_profile: dict，已有画像
    Returns:
        dict: 更新后的画像。失败时返回 existing_profile。
    """
    prev_json = json.dumps(existing_profile, ensure_ascii=False)
    task = (
        "你是用户画像抽取器。根据下面这一轮客服对话，抽取值得长期记住的用户信息"
        "（如姓名、联系方式、地址、偏好、常买商品、备注等）。"
        "只抽取“明确提到”的事实，不要臆测。\n\n"
        f"【已有用户画像】\n{prev_json}\n\n"
        f"【本轮用户发言】\n{user_message}\n\n"
        f"【本轮助手回复】\n{ai_message}\n\n"
        "请输出一个 JSON 对象，字段从下列选取（没有就用 null/空串，不要凭空捏造）：\n"
        "name, user_id, phone, address, preferences, notes\n"
        "其中 preferences 是数组（用户偏好），notes 是字符串（其他需记住的点）。\n"
        "只输出 JSON，不要解释，不要用 markdown 代码块。"
    )

    try:
        resp = client.chat.completions.create(
            model=config.PROFILE_MODEL,
            messages=[{"role": "user", "content": task}],
            temperature=config.PROFILE_TEMPERATURE,
        )
        raw = resp.choices[0].message.content.strip()
        data = _parse_json_loose(raw)
        if not isinstance(data, dict):
            return existing_profile

        # 合并：以本轮抽取结果覆盖已有画像；空值不覆盖。
        merged = dict(existing_profile)
        for k, v in data.items():
            if v in (None, "", [], {}):
                continue
            merged[k] = v
        return merged
    except Exception as e:
        logger.warning("[llm.extract_profile] 失败，保留旧画像: %s", e)
        return existing_profile


# ---------------------------------------------------------------------------
# 辅助
# ---------------------------------------------------------------------------
def _messages_to_text(messages):
    """把 OpenAI messages 列表转成可读文本，供摘要 prompt 用。"""
    role_map = {"user": "用户", "assistant": "客服", "system": "系统", "tool": "工具结果"}
    lines = []
    for m in messages:
        role = role_map.get(m.get("role", ""), m.get("role", ""))
        lines.append(f"{role}: {m.get('content', '')}")
    return "\n".join(lines)


def _parse_json_loose(raw):
    """鲁棒解析 LLM 输出的 JSON（容忍代码块包裹、多余文本）。"""
    if not raw:
        return None
    # 去掉 markdown 代码块
    if raw.startswith("```"):
        raw = raw.strip("`")
        # 去掉开头的 json 标识
        if raw.lower().startswith("json"):
            raw = raw[4:]
    raw = raw.strip()

    try:
        return json.loads(raw)
    except Exception:
        # 尝试截取第一个 { ... } 片段
        start = raw.find("{")
        end = raw.rfind("}")
        if start != -1 and end != -1 and end > start:
            try:
                return json.loads(raw[start:end + 1])
            except Exception:
                return None
    return None

# -*- coding: utf-8 -*-
"""用户画像业务层：查询画像。

画像由 Agent 侧 extract_profile 写入 Redis（key: chat:{user_id}:profile，JSON dict）。
此处只读不写，直连 Redis，不 import memory（避免连带加载 LLM 客户端）。
"""
import json

import redis

import config
from ..schema import ok, fail

_redis_client = redis.Redis(
    host=config.REDIS_HOST,
    port=config.REDIS_PORT,
    decode_responses=True,
)


def get_customer_profile(user_id: str) -> dict:
    """查询用户画像，返回标准化结构 {"success": true, "profile": {...}}。"""
    try:
        data = _redis_client.get(f"chat:{user_id}:profile")
    except Exception as e:
        return fail(error=f"画像服务不可用: {e}")
    if not data:
        return fail(message="该用户暂无画像信息。")
    try:
        profile = json.loads(data)
    except json.JSONDecodeError:
        return fail(error="画像数据损坏，无法解析。")
    return ok(profile=profile)

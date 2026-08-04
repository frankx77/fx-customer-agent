# -*- coding: utf-8 -*-
"""会话与消息历史（v2.0 chat app）。

Redis 结构（与 memory.py 的 agent 记忆相互独立，互不干扰）：
    user:{user_id}                  → hash   {username, created_at}
    user_sessions:{user_id}         → zset   会话列表（score = 最近活跃时间，倒序取列表）
    session:{session_id}            → hash   {user_id, title, created_at, updated_at}
    session_msgs:{session_id}       → list   消息 [{role, content, ts}]

职责：
    login_user       展示型登录（无认证）：昵称 → 固定 user_id（同昵称再登录回到同一用户）
    create/list/get/delete_session   会话 CRUD
    add_message/list_messages        会话内消息读写（自动更新标题/活跃时间）
"""
import hashlib
import json
import logging
import time
import uuid

from memory import redis_client

logger = logging.getLogger(__name__)

# 单会话最多保留的消息条数（防 Redis 无限膨胀）
MAX_MESSAGES = 500
# 新建会话的默认标题；收到第一条用户消息后自动替换为消息内容前 20 字
DEFAULT_TITLE = "新对话"
TITLE_LEN = 20


# ---------------------------------------------------------------------------
# 登录（展示型，无认证）
# ---------------------------------------------------------------------------
def login_user(username):
    """昵称 → user_id（md5 派生，同昵称永远同一用户）。无密码、无校验。

    Returns:
        dict: {"user_id": str, "username": str, "created": bool}
    """
    username = (username or "").strip() or "游客"
    user_id = "u_" + hashlib.md5(username.encode("utf-8")).hexdigest()[:10]
    key = f"user:{user_id}"
    created = redis_client.hsetnx(key, "username", username)
    if created:
        redis_client.hset(key, "created_at", int(time.time()))
        logger.info("[history] 新用户注册 user=%s username=%s", user_id, username)
    return {"user_id": user_id, "username": username, "created": bool(created)}


# ---------------------------------------------------------------------------
# 会话 CRUD
# ---------------------------------------------------------------------------
def _session_key(session_id):
    return f"session:{session_id}"


def _msgs_key(session_id):
    return f"session_msgs:{session_id}"


def _user_index_key(user_id):
    return f"user_sessions:{user_id}"


def create_session(user_id, title=None):
    """新建会话。返回会话 dict。"""
    session_id = "s_" + uuid.uuid4().hex[:14]
    now = int(time.time())
    title = (title or DEFAULT_TITLE).strip() or DEFAULT_TITLE
    redis_client.hset(_session_key(session_id), mapping={
        "user_id": user_id,
        "title": title,
        "created_at": now,
        "updated_at": now,
    })
    redis_client.zadd(_user_index_key(user_id), {session_id: now})
    logger.info("[history] 新建会话 session=%s user=%s", session_id, user_id)
    return get_session(session_id)


def get_session(session_id):
    """读取会话 dict；不存在返回 None。"""
    data = redis_client.hgetall(_session_key(session_id))
    if not data:
        return None
    return {
        "session_id": session_id,
        "user_id": data["user_id"],
        "title": data["title"],
        "created_at": int(data["created_at"]),
        "updated_at": int(data["updated_at"]),
        "message_count": redis_client.llen(_msgs_key(session_id)),
    }


def list_sessions(user_id):
    """按最近活跃倒序返回该用户的全部会话。"""
    ids = redis_client.zrevrange(_user_index_key(user_id), 0, -1)
    sessions = []
    for sid in ids:
        s = get_session(sid)
        if s:  # 防御：索引与实体不一致时跳过
            sessions.append(s)
    return sessions


def delete_session(session_id):
    """删除会话（实体 + 消息 + 用户索引）。返回是否删除成功。"""
    data = redis_client.hgetall(_session_key(session_id))
    if not data:
        return False
    redis_client.delete(_session_key(session_id), _msgs_key(session_id))
    redis_client.zrem(_user_index_key(data["user_id"]), session_id)
    logger.info("[history] 删除会话 session=%s", session_id)
    return True


# ---------------------------------------------------------------------------
# 会话内消息
# ---------------------------------------------------------------------------
def add_message(session_id, role, content, intent=None):
    """写入一条消息到会话。自动更新会话活跃时间；首条用户消息自动作为标题。"""
    msg = {"role": role, "content": content, "ts": int(time.time())}
    if intent:
        msg["intent"] = intent
    redis_client.rpush(_msgs_key(session_id), json.dumps(msg, ensure_ascii=False))
    # 防膨胀：只保留最近 MAX_MESSAGES 条
    if redis_client.llen(_msgs_key(session_id)) > MAX_MESSAGES:
        redis_client.ltrim(_msgs_key(session_id), -MAX_MESSAGES, -1)

    now = int(time.time())
    redis_client.hset(_session_key(session_id), "updated_at", now)
    redis_client.zadd(_user_index_key(redis_client.hget(_session_key(session_id), "user_id")),
                      {session_id: now})

    # 首条用户消息 → 自动改标题（"新对话" 才有资格被替换）
    if role == "user" and redis_client.hget(_session_key(session_id), "title") == DEFAULT_TITLE:
        new_title = content.replace("\n", " ")[:TITLE_LEN]
        if new_title:
            redis_client.hset(_session_key(session_id), "title", new_title)
    return msg


def list_messages(session_id):
    """返回会话全部消息（从旧到新）。"""
    raw_list = redis_client.lrange(_msgs_key(session_id), 0, -1)
    messages = []
    for raw in raw_list:
        try:
            messages.append(json.loads(raw))
        except json.JSONDecodeError:
            continue
    return messages

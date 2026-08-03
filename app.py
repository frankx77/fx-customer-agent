# -*- coding: utf-8 -*-
"""客服 Agent 主入口（Step4：Agent 接入 MCP Client）。

/chat 流程（确定性路由 + ReAct 工具循环 + MCP 工具执行）：
    1. add_message(user)         写入记忆（内部自动窗口+token管理）
    2. get_memory(user)          拼 system[+profile]+summary+recent
    3. router.classify(message)  意图路由，决定「何时调用 RAG/工具」：
         chat      闲聊 → 不检索、不进工具循环，直接回答（最省）
         knowledge 政策 → 经 MCP 调用 retrieve_knowledge，阈值门控注入 RAG 上下文
         order     订单 → 工具循环（本地工具，阶段4迁移到 order MCP Server）
         unknown   兜底 → 工具循环，LLM 自主判断
    4. add_message(assistant)    写回回复
    5. extract_profile           抽取/更新用户画像

工具执行层：启动时经 MCP Client 动态发现 knowledge MCP Server 的工具，
与本地注册工具（tools.registry）合并后供 LLM 使用；调用时按 source 分发
（MCP 工具走 MCP Client，本地工具走 handler）。MCP Server 未启动 → 启动报错。
"""
import json
import logging
import time
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI
from pydantic import BaseModel

from llm import chat_with_deepseek, extract_profile
from memory import get_memory, add_message, get_profile, update_profile, count_messages_tokens
from router import classify
from rag import RAG_SYSTEM_TEMPLATE
from tools import ALL_TOOLS, to_openai_schema
import mcp_client
import config

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger(__name__)

# 工具循环最大轮数，防止死循环
MAX_TOOL_ROUNDS = 5

# 工具列表（lifespan 启动时构建）：MCP 发现 + 本地注册 合并后的 OpenAI schema
_openai_tools = []


@asynccontextmanager
async def lifespan(app: FastAPI):
    """启动时连接 MCP Server 并发现工具；连不上直接报错退出。"""
    global _openai_tools
    try:
        mcp_tools = await mcp_client.list_openai_tools()
    except mcp_client.MCPConnectionError as e:
        logger.error("[启动失败] %s", e)
        raise SystemExit(1) from e

    # 本地注册工具：排除已由 MCP 提供的，避免重复
    mcp_names = {t["function"]["name"] for t in mcp_tools}
    local_tools = [
        to_openai_schema(spec)
        for spec in ALL_TOOLS.values()
        if spec.name not in mcp_names
    ]
    _openai_tools = mcp_tools + local_tools
    logger.info(
        "[启动] 工具就绪: MCP %d 个 %s + 本地 %d 个 %s",
        len(mcp_tools), [t["function"]["name"] for t in mcp_tools],
        len(local_tools), [t["function"]["name"] for t in local_tools],
    )
    yield
    await mcp_client.close()


app = FastAPI(lifespan=lifespan)


class ChatRequest(BaseModel):
    user_id: str
    message: str


@app.get("/")
def hello():
    return {"message": "Hello FastAPI!"}


@app.get("/health")
def health():
    """健康检查：各 MCP Server 连接状态 + 工具分布 + Redis 状态。"""
    mcp_status = mcp_client.status()

    redis_ok = False
    try:
        import redis as redis_lib
        redis_ok = redis_lib.Redis(
            host=config.REDIS_HOST, port=config.REDIS_PORT, socket_connect_timeout=2
        ).ping()
    except Exception:
        pass

    return {
        "mcp_servers": {
            name: {
                "url": info["url"],
                "connected": info["connected"],
                "tools": [t for t, s in mcp_status["tool_servers"].items() if s == name],
            }
            for name, info in mcp_status["servers"].items()
        },
        "redis": "ok" if redis_ok else "unavailable",
        "tools_total": len(mcp_status["tool_servers"]),
    }


async def _execute_tool(name, arguments, request_id=""):
    """按工具来源分发执行：MCP 工具经 MCP Client，本地工具走 handler。

    统一返回标准化结构 {"success": bool, ...}（tools/schema 约定）。
    输出结构化调用日志（Tool Trace）：tool/latency/success。
    """
    spec = ALL_TOOLS.get(name)
    if spec is None:
        return {"success": False, "error": f"未知工具: {name}"}
    start = time.perf_counter()
    try:
        if spec.source != "local":
            # MCP Server 提供的工具（如 retrieve_knowledge → knowledge MCP Server）
            result = await mcp_client.call_tool(name, arguments)
        else:
            # 本地工具（订单等，阶段4迁移后改注册源即可）
            result = spec.handler(**arguments)
    except KeyError as e:
        result = {"success": False, "error": f"工具 {name} 缺少参数: {e}"}
    except Exception as e:
        logger.exception("[tool] 工具 %s 执行异常", name)
        result = {"success": False, "error": f"工具执行失败: {e}"}
    latency_ms = (time.perf_counter() - start) * 1000
    logger.info(
        "tool_call name=%s latency=%.0fms success=%s req=%s",
        name, latency_ms, result.get("success", False), request_id,
    )
    return result


@app.post("/chat")
async def chat(request: ChatRequest):
    user_id = request.user_id
    message = request.message
    request_id = uuid.uuid4().hex[:8]  # 贯穿本次请求的所有日志（Tool Trace）

    # 1. 写入用户消息（内部自动维护窗口 + token）
    add_message(user_id, "user", message)

    # 2. 取拼装好的完整 messages（system[+profile] + summary + recent）
    messages = get_memory(user_id)

    # 3. 意图路由：决定「何时调用 RAG / 工具」
    route = classify(message, _prev_user_message(messages, message))
    intent = route["intent"]
    logger.info("[chat] req=%s 路由判定 intent=%s (%s)", request_id, intent, route["reason"])

    # ----- 分支1：闲聊 —— 不检索、不进工具循环，直接回答 -----
    if intent == "chat":
        response = chat_with_deepseek(messages, tools=None)
        answer = response.choices[0].message.content or ""
        return _finish(user_id, message, answer, intent=intent, reason=route["reason"])

    # ----- 分支2：政策类 —— 经 MCP 调用 retrieve_knowledge + 阈值门控注入 -----
    if intent == "knowledge":
        result = await mcp_client.call_tool("retrieve_knowledge", {"query": route["query"]})
        if result.get("success"):
            system_content = RAG_SYSTEM_TEMPLATE.format(context=result.get("context", ""))
            retrieved_count = len(result.get("documents", []))
            logger.info("[chat] req=%s knowledge: 检索命中 %d 条（经 MCP），注入 RAG 上下文",
                        request_id, retrieved_count)
        else:
            # 检索未命中：普通 system + 显式拒答约束，防止编造
            system_content = config.SYSTEM_PROMPT + (
                "\n\n注意：用户询问的是规则/政策类问题。若你无法从可靠资料确认，"
                "请明确回答「抱歉，这个问题我暂时无法确认，建议联系人工客服」，不要编造。"
            )
            retrieved_count = 0
            logger.info("[chat] req=%s knowledge: 检索未命中（经 MCP），降级为普通回答 + 拒答约束",
                        request_id)
        _replace_system(messages, system_content)
        response = chat_with_deepseek(messages, tools=None)
        answer = response.choices[0].message.content or ""
        return _finish(
            user_id, message, answer,
            intent=intent, reason=route["reason"], retrieved=retrieved_count,
        )

    # ----- 分支3：order / unknown —— ReAct 工具循环（MCP + 本地工具合并）-----
    tool_log = []  # 记录本轮调用了哪些工具，用于响应
    for round_idx in range(MAX_TOOL_ROUNDS):
        # ===== 进阶②：token 预算监控 =====
        # 每轮 LLM 调用前，检查上下文是否接近上限
        current_tokens = count_messages_tokens(messages)
        logger.info("[chat] req=%s round=%d 上下文 token≈%d", request_id, round_idx, current_tokens)
        if current_tokens >= config.TOOL_LOOP_TOKEN_LIMIT:
            logger.warning(
                "[chat] req=%s round=%d token=%d 超过预警线 %d，强制收尾（不带工具）",
                request_id, round_idx, current_tokens, config.TOOL_LOOP_TOKEN_LIMIT,
            )
            response = chat_with_deepseek(messages, tools=None)
            answer = response.choices[0].message.content or "抱歉，上下文过长，请开启新对话。"
            return _finish(
                user_id, message, answer, tool_log=tool_log,
                intent=intent, reason=route["reason"], token_truncated=True,
            )

        response = chat_with_deepseek(messages, tools=_openai_tools)
        ai_message = response.choices[0].message

        # 没有工具调用 → 拿到最终自然语言回复，退出循环
        if not ai_message.tool_calls:
            answer = ai_message.content or ""
            return _finish(
                user_id, message, answer,
                tool_log=tool_log, intent=intent, reason=route["reason"],
            )

        # 有工具调用 → 逐个执行，把结果追加回 messages 供下一轮 LLM 使用
        # 先把 assistant 的 tool_calls 消息存入上下文
        messages.append(_serialize_assistant_tool_call(ai_message))

        for tool_call in ai_message.tool_calls:
            fn_name = tool_call.function.name
            try:
                arguments = json.loads(tool_call.function.arguments)
            except json.JSONDecodeError:
                arguments = {}
            logger.info("[chat] req=%s round=%d 调用工具 %s(%s)",
                        request_id, round_idx, fn_name, arguments)
            result = await _execute_tool(fn_name, arguments, request_id)
            tool_log.append({"tool": fn_name, "args": arguments, "result_preview": str(result)[:120]})

            # 把工具结果作为 tool 角色消息回传
            messages.append({
                "role": "tool",
                "tool_call_id": tool_call.id,
                "name": fn_name,
                "content": json.dumps(result, ensure_ascii=False),
            })

    # 超过最大轮数仍有工具调用，强制让模型给出最终回答
    logger.warning("[chat] req=%s 达到最大工具轮数 %d，强制收尾", request_id, MAX_TOOL_ROUNDS)
    response = chat_with_deepseek(messages, tools=None)
    answer = response.choices[0].message.content or "抱歉，处理超时，请稍后重试。"
    return _finish(
        user_id, message, answer,
        tool_log=tool_log, intent=intent, reason=route["reason"],
    )


def _finish(user_id, user_message, answer, tool_log=None, **extra):
    """统一收尾：写回回复 + 更新画像 + 组装响应。所有分支共用。"""
    add_message(user_id, "assistant", answer)
    _update_profile(user_id, user_message, answer)
    resp = {
        "answer": answer,
        "tools_used": tool_log or [],
    }
    resp.update(extra)
    return resp


def _prev_user_message(messages, current):
    """从拼好的 messages 里找上一轮 user 消息（最近一条 ≠ current 的），用于追问改写。"""
    found_current = False
    for m in reversed(messages):
        if m["role"] == "user":
            if not found_current:
                found_current = True  # 跳过本轮刚写入的消息
                continue
            return m["content"]
    return None


def _replace_system(messages, new_system):
    """替换 messages 的第一条 system，保留其尾部的「已知用户画像」注入部分。"""
    marker = "【已知用户画像】"
    old = messages[0]["content"]
    if marker in old:
        profile_part = old.split(marker, 1)[1]
        new_system = f"{new_system}\n\n{marker}{profile_part}"
    messages[0] = {"role": "system", "content": new_system}


def _serialize_assistant_tool_call(ai_message):
    """把带 tool_calls 的 assistant 消息序列化成可回传给 LLM 的 dict。

    DeepSeek/OpenAI 要求：assistant 发起 tool_calls 后，必须把这条 assistant
    消息原样回传，再跟 tool 结果。content 字段可为 None。
    """
    return {
        "role": "assistant",
        "content": ai_message.content,
        "tool_calls": [
            {
                "id": tc.id,
                "type": "function",
                "function": {
                    "name": tc.function.name,
                    "arguments": tc.function.arguments,
                },
            }
            for tc in ai_message.tool_calls
        ],
    }


def _update_profile(user_id, user_message, ai_message_text):
    """用独立 LLM 调用抽取/更新用户画像。失败不影响主流程。"""
    try:
        existing = get_profile(user_id)
        updated = extract_profile(user_message, ai_message_text, existing)
        update_profile(user_id, updated)
    except Exception as e:
        logger.warning("[chat] 更新画像失败，忽略: %s", e)


@app.get("/memory/{user_id}")
def inspect_memory(user_id: str):
    """调试用：查看该用户的三层记忆状态。"""
    from memory import _get_recent, _get_summary  # noqa: WPS433
    return {
        "recent": _get_recent(user_id),
        "summary": _get_summary(user_id),
        "profile": get_profile(user_id),
        "recent_count": len(_get_recent(user_id)),
    }


@app.delete("/memory/{user_id}")
def clear_memory(user_id: str):
    """调试用：清空该用户全部记忆。"""
    from memory import _get_recent, _get_summary, get_profile  # noqa: WPS433
    from memory import redis_client, _recent_key, _summary_key, _profile_key  # noqa: WPS433
    deleted = redis_client.delete(
        _recent_key(user_id), _summary_key(user_id), _profile_key(user_id)
    )
    return {"deleted_keys": deleted}

# API 文档

Base URL：`http://127.0.0.1:8765`（端口可通过 `run_all.py --agent-port` 调整）

## POST /chat

发送一条对话消息。Agent 内部完成：记忆写入 → 意图路由 → 检索/工具调用 → 生成回答。

**Request**

```json
{
  "user_id": "user_001",
  "message": "我的订单在哪里"
}
```

**Response**

```json
{
  "answer": "您的订单 **10001**（MacBook Pro）目前状态为 **已发货**，当前**支持退款**。",
  "tools_used": [
    {
      "tool": "get_order_status",
      "args": {"order_id": "10001"},
      "result_preview": "{'success': True, 'order': {'status': '已发货', ...}}"
    }
  ],
  "intent": "order",
  "reason": "规则：订单关键词命中"
}
```

| 字段 | 说明 |
|---|---|
| `answer` | 最终自然语言回答 |
| `tools_used` | 本轮调用的工具记录（工具循环时） |
| `intent` | 路由意图：chat / knowledge / order / unknown |
| `reason` | 路由判定依据（调试用） |
| `retrieved` | knowledge 分支检索命中的 chunk 数（仅该分支返回） |
| `token_truncated` | 是否因 token 超限强制收尾（仅该场景返回） |

**多轮对话**：同一 `user_id` 连续调用即可，记忆自动累积（最近窗口 + 滚动摘要 + 画像）。

**示例（知识问答）**

```json
// 请求
{"user_id": "user_001", "message": "江浙沪包邮吗"}

// 响应
{
  "answer": "江浙沪皖满49元包邮。",
  "tools_used": [],
  "intent": "knowledge",
  "reason": "规则：政策关键词命中",
  "retrieved": 3
}
```

## GET /health

健康检查：各 MCP Server 连接状态、工具分布、Redis 状态。

**Response**

```json
{
  "mcp_servers": {
    "knowledge-server": {
      "url": "http://127.0.0.1:8766/mcp",
      "connected": true,
      "tools": ["retrieve_knowledge"]
    },
    "order-server": {
      "url": "http://127.0.0.1:8767/mcp",
      "connected": true,
      "tools": ["get_order_status", "refund_order"]
    },
    "customer-server": {
      "url": "http://127.0.0.1:8768/mcp",
      "connected": true,
      "tools": ["get_customer_profile"]
    }
  },
  "redis": "ok",
  "tools_total": 4
}
```

## GET /memory/{user_id}

调试用：查看指定用户的三层记忆状态。

**Response**

```json
{
  "recent": [
    {"role": "user", "content": "江浙沪包邮吗"},
    {"role": "assistant", "content": "江浙沪皖满49元包邮。"}
  ],
  "summary": "用户位于江浙沪地区，曾咨询包邮政策。",
  "profile": {"preferences": []},
  "recent_count": 2
}
```

## DELETE /memory/{user_id}

调试用：清空指定用户的全部记忆（recent / summary / profile）。

**Response**

```json
{"deleted_keys": 3}
```

## 工具返回结构规范

所有 MCP 工具统一返回（见 `tools/schema.py`）：

| 形态 | 结构 | 场景 |
|---|---|---|
| 成功 | `{"success": true, ...业务字段}` | 正常结果 |
| 业务失败 | `{"success": false, "error": "..."}` | 未找到订单、退款被拒等 |
| 无结果 | `{"success": false, "message": "..."}` | 知识库未命中、画像不存在 |

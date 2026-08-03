# MCP 设计

## 为什么引入 MCP

Agent 的工具能力（知识检索、订单、画像）最初是硬编码在代码里的 Python 函数 + OpenAI function calling schema。问题：

1. **工具与代码耦合**：新增/调整工具要改 Agent 代码并重启
2. **不可复用**：其他客户端（Claude Desktop、Cursor 等）无法使用这些能力
3. **无标准**：参数 schema、返回结构、错误处理各写各的

MCP（Model Context Protocol）把工具变成**标准协议化的独立服务**：工具定义（name/description/inputSchema）、执行逻辑、协议包装分离；Agent 启动时经协议**动态发现**工具，调用时按名**路由**到对应 Server。

## Server 明细

| Server | 端口 | 工具 | 参数 | 数据源 | 返回结构 |
|---|---|---|---|---|---|
| knowledge-server | 8766 | `retrieve_knowledge` | query | RAG pipeline（bge + Chroma） | `{"success": true, "documents": [...], "context": "..."}` / `{"success": false, "message": "..."}` |
| order-server | 8767 | `get_order_status` | order_id | 内存模拟订单 | `{"success": true, "order": {...}}` / `{"success": false, "error": "..."}` |
| order-server | 8767 | `refund_order` | order_id | 同上（含资格校验） | `{"success": true, "message": "..."}` / `{"success": false, "error": "..."}` |
| customer-server | 8768 | `get_customer_profile` | user_id | Redis `chat:{user_id}:profile`（只读） | `{"success": true, "profile": {...}}` / `{"success": false, "message": "..."}` |

统一返回规范见 `tools/schema.py`：成功 `{"success": true, ...业务字段}`；业务失败 `{"success": false, "error": "..."}`；无结果 `{"success": false, "message": "..."}`。

## 工具标准化（tools/ 包）

```
tools/
├── schema.py      # 输出规范：ok()/fail()/to_json_text()
├── registry.py    # ToolSpec(name/description/input_schema/handler/source) + to_openai_schema()
├── knowledge/     # service.py（业务）+ tool.py（ToolSpec 定义）
├── order/
└── customer/
```

每个领域三件套：**service（业务逻辑）+ tool（工具定义）+ schema（协议约定）**。`source` 字段标注执行层（`mcp:<server>` 或 `local`），切换执行层只改这一处。

## MCP Client 机制（mcp_client/client.py）

```
connect_all()          连接全部 Server（幂等），任一失败抛 MCPConnectionError（附启动提示）
list_openai_tools()    聚合所有 Server 工具 → OpenAI function calling schema，
                       记录 tool_name → server_name 映射（动态发现）
call_tool(name, args)  按映射路由到对应 Server；失败自动重连重试一次
status()               各 Server 连接状态 + 工具分布（/health 用）
close()                进程退出时释放全部会话
```

设计要点：

- **动态发现**：Agent 启动时通过 `tools/list` 拉取工具，列表不写死；新增 Server 后 Agent 无需改代码
- **按名路由**：`{tool_name: server_name}` 映射，`call_tool("retrieve_knowledge")` 自动找到 knowledge-server
- **重连重试**：调用失败时重连该 Server 再试一次，容忍 Server 短暂重启
- **强制连接**：启动时任一 Server 不可达即报错退出（配置化提示启动命令），避免运行期意外

## 如何扩展一个新 Server（以 create_ticket 为例）

1. **config.py**：`MCP_SERVERS` 注册地址、`MCP_SERVER_PORTS` 端口、`MCP_SERVER_MODULES` 模块路径
2. **mcp_servers/ticket_server/**：`server.py`（FastMCP("ticket-server") + http_app）+ `tools/ticket_tools.py`（@mcp.tool 包装 service，注意与 service 函数避免同名）
3. **tools/ticket/**：`service.py`（业务）+ `tool.py`（ToolSpec，source="mcp:ticket-server"），并在 `tools/__init__.py` 的 ALL_TOOLS 注册
4. **run_all.py**：自动从 config 拉起，无需改动

## 对外可复用性

三个 Server 都是标准 MCP 协议（Streamable HTTP），任何 MCP 客户端可直接连接：

```
http://127.0.0.1:8766/mcp   # retrieve_knowledge
http://127.0.0.1:8767/mcp   # get_order_status / refund_order
http://127.0.0.1:8768/mcp   # get_customer_profile
```

例如 Claude Desktop / Cursor 配置 MCP server 指向上述地址即可复用本项目的领域能力。

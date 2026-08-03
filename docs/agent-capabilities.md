# Agent 能力地图

客服 Agent 的全部能力清单，标注当前实现形式与 MCP 化目标，作为分阶段迁移的对照清单。

## 能力地图

| 能力 | 现在形式 | 目标 MCP Tool | 归属 Server | 状态 |
|---|---|---|---|---|
| 知识检索 | `tools/knowledge/service.py`（包装 rag.py） | `retrieve_knowledge` | knowledge-server | ✅ 阶段2 已完成（MCP 化） |
| 订单查询 | `tools/order/service.py`（本地执行） | `get_order_status` | order-server | ⏳ 阶段4 |
| 订单退款 | `tools/order/service.py`（本地执行） | `refund_order` | order-server | ⏳ 阶段4 |
| 用户画像 | memory 内部函数（`extract_profile`） | `get_customer_profile` | customer-server | 后续 |
| 工单创建 | 无 | `create_ticket` | 未来 | 未来 |

## 当前工具注册表（tools/registry.py）

| 工具 | source | 执行层 | 说明 |
|---|---|---|---|
| `retrieve_knowledge` | `mcp:knowledge-server` | MCP Client → 8766 端口 | 知识检索，RAG pipeline 在服务端 |
| `query_order` | `local` | 本地 handler | 订单查询（内存模拟数据） |
| `refund_order` | `local` | 本地 handler | 订单退款 |

## 迁移原则

1. **工具定义与执行分离**：`tools/<domain>/tool.py` 定义 ToolSpec（name/description/input_schema/source），`service.py` 承载业务。
2. **MCP 化只需改 source**：阶段4 把 `query_order`/`refund_order` 的 source 从 `local` 改为 `mcp:order-server`，并在 order MCP Server 注册同名工具，app.py 工具循环逻辑无需改动。
3. **输出结构统一**：所有工具返回 `{"success": bool, ...}`（见 `tools/schema.py`），协议无关。

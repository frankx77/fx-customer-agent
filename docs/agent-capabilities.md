# Agent 能力地图

客服 Agent 的全部能力清单，标注当前实现形式与 MCP 化目标，作为分阶段迁移的对照清单。

## 能力地图

| 能力 | 现在形式 | MCP Tool | 归属 Server | 状态 |
|---|---|---|---|---|
| 知识检索 | `tools/knowledge/service.py`（包装 rag.py） | `retrieve_knowledge` | knowledge-server (8766) | ✅ 已 MCP 化 |
| 订单查询 | `tools/order/service.py` | `get_order_status` | order-server (8767) | ✅ 已 MCP 化 |
| 订单退款 | `tools/order/service.py` | `refund_order` | order-server (8767) | ✅ 已 MCP 化 |
| 用户画像 | `tools/customer/service.py`（读 Redis） | `get_customer_profile` | customer-server (8768) | ✅ 已 MCP 化 |
| 工单创建 | 无 | `create_ticket` | 未来 | 未实现（规划外） |

## 当前工具注册表（tools/registry.py）

| 工具 | source | 执行层 | 说明 |
|---|---|---|---|
| `retrieve_knowledge` | `mcp:knowledge-server` | MCP Client → 8766 | 知识检索，RAG pipeline 在服务端 |
| `get_order_status` | `mcp:order-server` | MCP Client → 8767 | 订单查询（内存模拟数据） |
| `refund_order` | `mcp:order-server` | MCP Client → 8767 | 订单退款 |
| `get_customer_profile` | `mcp:customer-server` | MCP Client → 8768 | 用户画像查询（直连 Redis 只读） |

## 迁移原则

1. **工具定义与执行分离**：`tools/<domain>/tool.py` 定义 ToolSpec（name/description/input_schema/source），`service.py` 承载业务。
2. **MCP 化已完成**：全部 4 个工具均经 MCP Server 执行（source=`mcp:*`）；本地 handler 保留作兜底与测试。
3. **输出结构统一**：所有工具返回 `{"success": bool, ...}`（见 `tools/schema.py`），协议无关。
4. **新增 Server 流程**：config.MCP_SERVERS 注册地址 → mcp_servers/<domain>_server 实现 → tools/<domain>/tool.py 注册 ToolSpec → run_all.py 自动拉起。

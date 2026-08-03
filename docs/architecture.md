# 架构设计

## 分层架构

系统由 4 个独立进程组成：1 个 Agent 主进程 + 3 个 MCP Server 进程，通过 Streamable HTTP（MCP 协议）通信，共享 Redis 与 Chroma。

```mermaid
graph TB
    subgraph 决策层
        API[FastAPI /chat]
        RT[Agent Runtime]
        Router[意图路由 router.py]
        Mem[记忆层 memory.py<br/>窗口/摘要/画像/token]
    end
    subgraph 执行层
        Client[MCP Client<br/>connect_all / 动态发现 / 路由 / 重连]
    end
    subgraph 服务层
        KS[knowledge-server :8766]
        OS[order-server :8767]
        CS[customer-server :8768]
    end
    subgraph 数据层
        Redis[(Redis)]
        Chroma[(Chroma 向量库)]
        KB[FAQ 知识库 md]
    end
    User[用户] --> API
    API --> RT --> Mem
    RT --> Router
    Router --> Client
    Client --> KS & OS & CS
    KS --> Chroma & KB
    CS --> Redis
    Mem --> Redis
    RT --> LLM[DeepSeek]
```

## 分层职责

| 层 | 组件 | 职责 |
|---|---|---|
| 决策层 | app.py / router.py / memory.py | 记忆拼装、意图判定、分支调度、LLM 生成 |
| 执行层 | mcp_client/ | 连接全部 Server、发现工具、按名路由、失败重连 |
| 服务层 | mcp_servers/* | 各领域能力（检索/订单/画像）的协议化暴露 |
| 数据层 | Redis / Chroma / knowledge/ | 记忆与画像、向量索引、知识源 |

## 一次知识问答的时序

```mermaid
sequenceDiagram
    participant U as User
    participant A as FastAPI /chat
    participant R as Router
    participant C as MCP Client
    participant K as knowledge-server
    participant RAG as RAG Pipeline
    participant L as DeepSeek LLM
    U->>A: 消息（如"江浙沪包邮吗"）
    A->>A: add_message 写入记忆
    A->>R: classify(message, 上一问)
    R-->>A: intent=knowledge
    A->>C: call_tool("retrieve_knowledge", {query})
    C->>K: MCP 协议调用
    K->>RAG: 检索（改写→embedding→粗排→精排→阈值→top3）
    RAG-->>K: documents + context
    K-->>C: {"success": true, "documents": [...], "context": "..."}
    C-->>A: 解析后的 dict
    A->>A: 命中 → 注入 RAG 系统提示词
    A->>L: messages（RAG 上下文 + 记忆）
    L-->>A: 依据资料的回答
    A-->>U: answer
```

## 一次订单查询的时序

```mermaid
sequenceDiagram
    participant U as User
    participant A as FastAPI /chat
    participant R as Router
    participant L as DeepSeek LLM
    participant C as MCP Client
    participant O as order-server
    U->>A: 消息（如"查一下订单10001"）
    A->>R: classify(message)
    R-->>A: intent=order
    A->>L: messages + 工具列表（MCP 动态发现）
    L-->>A: tool_calls=[get_order_status(10001)]
    A->>C: call_tool("get_order_status", {order_id})
    C->>O: MCP 协议调用
    O-->>C: {"success": true, "order": {...}}
    C-->>A: 结果回传（tool 消息）
    A->>L: 工具结果
    L-->>A: 最终回答
    A-->>U: answer
```

## 关键设计决策

1. **决策确定性**：是否检索由规则+阈值决定（而非 LLM 自觉），可调参、可单测、可解释
2. **协议与业务分离**：RAG 算法、订单逻辑不因 MCP 化重写；`ToolSpec.source` 标注执行层
3. **动态发现**：工具列表来自协议握手而非写死，新增 Server 零改动接入
4. **连不上即失败**：Agent 启动时任一 MCP Server 不可达即报错退出，避免运行期才暴露
5. **统一输出规范**：所有工具返回 `{"success": bool, ...}`，LLM 与调试层语义一致

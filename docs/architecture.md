# 架构设计（v2.0 · monorepo 全栈）

> v1：客服 Agent 后端（FastAPI + MCP + RAG + 记忆）
> v2：升级为完整全栈应用 —— Mobile App（Expo）→ HTTP/SSE → FastAPI → Agent Backend

## 0. 系统总览

```mermaid
graph TB
    subgraph 客户端
        App[React Native + Expo<br/>login / 会话列表 / chat]
    end
    subgraph 决策层 backend/
        API[FastAPI :8765<br/>/login /sessions /chat /chat/stream]
        RT[Agent Runtime<br/>_chat_events 事件管线]
        Router[意图路由 router.py]
        Mem[记忆层 memory.py<br/>窗口/摘要/画像/token]
        Hist[会话历史 history.py]
    end
    subgraph 执行层
        Client[MCP Client<br/>动态发现 / 按名路由 / 重连]
        LLM[DeepSeek<br/>异步流式 / 摘要 / 画像]
    end
    subgraph 服务层 mcp_servers/
        KS[knowledge-server :8766]
        OS[order-server :8767]
        CS[customer-server :8768]
    end
    subgraph 数据层
        Redis[(Redis)]
        Chroma[(Chroma 向量库)]
        KB[FAQ 知识库 md]
    end
    App -->|HTTP/JSON + SSE| API
    API --> RT --> Mem & Hist & Router
    RT --> LLM
    Router --> Client
    Client --> KS & OS & CS
    KS --> Chroma & KB
    CS --> Redis
    Mem --> Redis
    Hist --> Redis
```

## 1. 进程拓扑

| 进程 | 端口 | 职责 |
|---|---|---|
| agent（app:app） | 8765 | 全部 HTTP/SSE 接口 + 决策层 |
| knowledge-server | 8766 | RAG 检索 `retrieve_knowledge` |
| order-server | 8767 | `get_order_status` / `refund_order` |
| customer-server | 8768 | `get_customer_profile` |

共享 Redis；Chroma 归 knowledge-server。Agent 启动时 MCP 握手动态发现工具，
任一 Server 不可达即启动失败（快速暴露问题）。

## 2. Agent 统一对话管线（v2.0 核心）

`/chat` 与 `/chat/stream` 共用事件生成器 `_chat_events`，非流式 = 收集全部事件：

```mermaid
sequenceDiagram
    participant U as Mobile App
    participant A as FastAPI /chat/stream
    participant R as Router
    participant L as DeepSeek LLM
    participant C as MCP Client
    participant K as knowledge-server
    U->>A: {user_id, session_id, message}
    A->>A: history 落库 + memory 写入（session 隔离）
    A->>R: classify(message, 上一问)
    R-->>A: intent（chat/knowledge/order/unknown）
    A-->>U: data: {"type":"meta","intent":...}
    alt chat 闲聊
        A->>L: 直接流式
        L-->>A: delta×N
        A-->>U: data: {"type":"delta",...}
    else knowledge 政策
        A->>C: call_tool("retrieve_knowledge", {query})
        C->>K: MCP 调用 → RAG 检索
        K-->>C: documents + context
        A->>L: 注入 RAG 上下文的 system
        L-->>A: delta×N
        A-->>U: data: {"type":"delta",...}
    else order / unknown 工具循环
        loop 最多 5 轮
            A->>L: messages + 工具列表
            L-->>A: tool_calls（流式累积）
            A-->>U: data: {"type":"tool","tool":"get_order_status",...}
            A->>C: 执行工具
            C-->>A: 结果回传
        end
        A->>L: 最终轮流式
        A-->>U: data: {"type":"delta",...}
    end
    A-->>U: data: {"type":"done","answer":...,"tools_used":[...]}
```

**SSE 事件协议**：`meta → (tool×N) → delta×N → done | error`
- 工具循环中间轮 delta 不透传（模型"自言自语"不进 UI），前端累积 == 最终答案
- 异步 LLM client（AsyncOpenAI），单个慢请求不阻塞事件循环

## 3. 前端架构（mobile/）

```mermaid
graph LR
    subgraph 页面 expo-router
        L[login] --> I[index 会话列表] --> C[chat/[id]]
    end
    subgraph 数据流
        CI[ChatInput] --> H[useChatStream]
        H --> S[streamChat SSE]
        S --> H
        H --> F[FlatList 自上而下<br/>自动滚动跟随]
        B[MessageBubble<br/>Markdown / 工具提示]
        F --> B
    end
    subgraph 基础设施
        API[src/api<br/>http/auth/sessions/chat]
        AUTH[AuthContext<br/>AsyncStorage]
        T[theme 设计系统]
    end
```

- **SSE 客户端**：react-native-sse（POST），`pollingInterval=0` + done 后主动 close（杜绝自动重连导致服务端重复跑 LLM）
- **并发安全**：流式事件按「消息 id」定位更新，多条流式响应不串台
- **Base URL 解析**：`EXPO_PUBLIC_API_URL` > Expo dev server 局域网 IP + :8765 > 127.0.0.1
- **UI 基调**：极简高级感（暖白 #FAFAF8 + 墨黑强调 + hairline 分割线，无阴影）

## 4. 数据模型（Redis）

| Key | 类型 | 内容 |
|---|---|---|
| `chat:{scope}:recent` | string(JSON) | 最近 N 轮对话（scope = session_id，无 session 回退 user_id） |
| `chat:{scope}:summary` | string | LLM 滚动摘要 |
| `chat:{user_id}:profile` | string(JSON) | 用户画像（跨会话） |
| `user:{user_id}` | hash | 昵称 / 创建时间 |
| `user_sessions:{user_id}` | zset | 会话索引（score = 活跃时间） |
| `session:{session_id}` | hash | 标题 / 归属 / 时间 |
| `session_msgs:{session_id}` | list | 消息序列（封顶 500 条） |

## 5. 部署架构

| 场景 | 拓扑 |
|---|---|
| 本地开发 | Redis + `backend/run_all.py`（4 进程）+ `mobile/expo start`（Expo Go / Web） |
| 生产演示 | docker compose（build context `./backend`）→ Caddy HTTPS 反代（SSE 透传）→ 手机 Expo Go |

详见 [`deploy.md`](deploy.md)。

## 6. 关键设计决策

1. **决策确定性**：是否检索/调用工具由规则 + 阈值决定，可单测、可解释（v1）
2. **协议与业务分离**：MCP 化不改写领域逻辑，`ToolSpec.source` 标注执行层（v1）
3. **动态工具发现**：启动握手而非写死，新增 Server 零改动接入（v1）
4. **统一输出规范**：所有工具返回 `{"success": bool, ...}`（v1）
5. **前后端共用管线**：/chat 与 /chat/stream 同一事件生成器（v2）
6. **事件循环非阻塞**：LLM 异步化，慢请求不冻结其他连接（v2）
7. **流式一致性**：工具循环中间轮 delta 不透传，前端累积 == 最终答案（v2）
8. **并发安全**：前端按消息 id 定位更新；SSE 禁自动重连（v2）
9. **会话隔离 + 画像共享**：对话上下文按会话、用户画像跨会话（v2）

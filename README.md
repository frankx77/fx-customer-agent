# 客服 Agent（Customer Service Agent）

**Built a modular customer-service AI agent featuring RAG retrieval, MCP-based tool orchestration, dynamic tool discovery, multi-turn memory, and service-oriented architecture.**

基于 **DeepSeek + RAG + 多轮记忆 + MCP 工具化** 的客服智能体，完整展示 LLM 应用到多服务工具系统的工程化路径：记忆分层 → RAG 检索增强 → 确定性意图路由 → MCP 协议工具化。

## 整体架构

```mermaid
graph TB
    User[用户] --> API[FastAPI :8765<br/>/chat /health /memory]
    API --> Agent[Agent Runtime<br/>记忆拼装 + 意图路由 + 分支调度]
    Agent --> LLM[DeepSeek LLM]
    Agent --> Client[MCP Client<br/>动态发现 + 按名路由 + 失败重连]
    Client --> KS[knowledge-server :8766<br/>RAG 检索]
    Client --> OS[order-server :8767<br/>订单查询/退款]
    Client --> CS[customer-server :8768<br/>用户画像]
    KS --> RAG[RAG Pipeline<br/>bge 向量化 + Chroma 两阶段检索]
    CS --> Redis[(Redis<br/>记忆/画像/数据)]
    Agent --> Redis
```

## 核心能力

- **多轮对话记忆**：四层记忆（最近窗口 / LLM 滚动摘要 / 用户画像 / token 安全阀），Redis 持久化，重启不丢
- **RAG 知识问答**：本地 bge-small-zh 向量化 + Chroma 两阶段检索（粗排召回 → 问题句精排 → 阈值门控），资料缺失明确拒答、不编造
- **确定性意图路由**：规则关键词 + 向量兜底，四分支调度（闲聊直答 / 政策注入 / 订单工具 / 未知兜底），支持多轮追问改写
- **MCP 工具化**：3 个独立 MCP Server，Streamable HTTP 协议，启动时动态发现工具，统一 `{"success": bool}` 输出规范
- **工程化**：健康检查 / 一键启动 / 结构化日志（request_id + tool latency）/ 8 个测试文件 79 个用例

## 技术栈

| 层 | 技术 |
|---|---|
| 服务 | FastAPI + Uvicorn（4 个独立进程） |
| LLM | DeepSeek（OpenAI 兼容 API） |
| 检索 | bge-small-zh-v1.5（本地离线）+ Chroma（cosine 向量库） |
| 工具协议 | MCP SDK 1.29（Streamable HTTP） |
| 存储 | Redis 7 |
| 语言 | Python 3.13 |

## 目录结构

```
customer-agent/
├── app.py                  # Agent 主入口（/chat、/health、/memory 调试）
├── router.py               # 意图路由（何时调用 RAG）
├── rag.py                  # RAG pipeline（切分/向量化/两阶段检索）
├── memory.py               # 四层记忆（Redis）
├── llm.py                  # DeepSeek 封装（主对话/摘要/画像抽取）
├── config.py               # 全部配置与阈值集中管理（支持环境变量覆盖）
├── tools/                  # 工具标准化
│   ├── schema.py           #   统一输出规范 {"success": bool}
│   ├── registry.py         #   工具注册表（ToolSpec + OpenAI schema 转换）
│   ├── knowledge/          #   知识检索（service + tool）
│   ├── order/              #   订单（service + tool）
│   └── customer/           #   用户画像（service + tool）
├── mcp_servers/            # 3 个 MCP Server
│   ├── knowledge_server/   #   :8766 retrieve_knowledge
│   ├── order_server/       #   :8767 get_order_status / refund_order
│   └── customer_server/    #   :8768 get_customer_profile
├── mcp_client/             # MCP Client（多 Server 注册表）
├── knowledge/              # FAQ 知识库（markdown）
├── docs/                   # 架构/MCP/RAG/API 文档
├── run_all.py              # 一键启动全部服务
├── run_tests.py            # 一键运行全部测试（自动探测前置）
└── test_*.py / e2e_rag_test.py   # 测试脚本
```

## 快速开始

前置依赖：Python 3.13+、Redis（localhost:6379）

```bash
# 1. 安装依赖
pip install -r requirements.txt

# 2. 配置密钥（复制模板并填入 DEEPSEEK_API_KEY）
cp .env.example .env

# 3. 构建向量库（首次）
python test_rag.py

# 4. 一键启动全部服务（3 个 MCP Server + Agent）
python run_all.py --agent-port 8001 --reload

# 5. 网页调试
# http://127.0.0.1:8001/docs
```

## 运行示例

```
Q: 江浙沪包邮吗
  intent=knowledge  tools=[]
  A: 江浙沪皖满49元包邮。

Q: 那生鲜可以退吗          ← 多轮追问自动承接上下文
  intent=knowledge  tools=[]
  A: 定制、生鲜、内衣、数字商品不支持退货。

Q: 帮我查一下订单10001的状态
  intent=order  tools=['get_order_status']
  A: 订单状态：已发货，可以申请退款。

Q: 你好呀，今天天气不错
  intent=chat  tools=[]
  A: 你好呀！天气好的时候心情也会跟着好起来呢～
```

健康检查：

```json
GET /health
{
  "mcp_servers": {
    "knowledge-server": {"connected": true, "tools": ["retrieve_knowledge"]},
    "order-server": {"connected": true, "tools": ["get_order_status", "refund_order"]},
    "customer-server": {"connected": true, "tools": ["get_customer_profile"]}
  },
  "redis": "ok",
  "tools_total": 4
}
```

结构化日志（Tool Trace）：

```
tool_call name=get_order_status latency=8ms success=True req=48d5955f
mcp_call server=knowledge-server tool=retrieve_knowledge latency=308ms success=True
```

## 测试

```bash
python run_tests.py            # 一键跑全部（自动探测 Redis/MCP Server/向量库，缺前置自动跳过）
python run_tests.py --group 4  # 只跑指定组（G1 路由 / G2 记忆工具 / G3 RAG / G4 MCP / G5 e2e）
```

或按需单独运行：

```bash
python test_router.py       # 意图路由 27 用例（纯逻辑）
python test_memory.py       # 记忆系统 7 用例（需 Redis）
python test_tools.py        # 工具标准化 14 用例（需 Redis/模型）
python test_rag.py          # RAG pipeline（建库/检索/生成）
python test_mcp_knowledge.py / test_mcp_order.py / test_mcp_customer.py  # 协议层（需 MCP Server）
python e2e_rag_test.py      # 端到端 8 用例（需全部服务）
```

## Docker 部署

```bash
cp .env.example .env   # 填入 DEEPSEEK_API_KEY
docker compose up --build
# Agent: http://localhost:8765/docs
```

> 说明：Docker 配置已提供但未完整实测（首次 build 需下载 torch 等大依赖）；
> 首次启动 knowledge-server 会从 HuggingFace 下载 bge 模型（约 100MB，已挂载缓存卷）。

## 配置说明

| 配置 | 位置 | 说明 |
|---|---|---|
| `DEEPSEEK_API_KEY` | `.env` | DeepSeek API 密钥（已被 .gitignore 忽略，勿上传） |
| `REDIS_HOST` / `REDIS_PORT` | `.env` 可选 | 默认 localhost:6379，Docker 部署填 redis |
| `MCP_SERVERS_JSON` | `.env` 可选 | 覆盖 MCP Server 地址（容器间用服务名互访） |
| 模型/阈值/端口 | `config.py` | 记忆窗口、token 阈值、RAG 参数、Server 端口全部集中管理 |

## 文档

- [架构设计](docs/architecture.md)（分层架构 + 时序图）
- [MCP 设计](docs/mcp.md)（为什么 MCP / Server 明细 / Client 机制）
- [RAG 构建思路](docs/rag.md)（三步演进：pipeline → 接入 → 何时调用）
- [API 文档](docs/api.md)（接口定义与示例）

## 未来规划

- 订单接真实数据源（当前内存模拟）
- LLM 版追问改写（当前字符串拼接）
- 检索结果相关性验证层
- `create_ticket` 工单 MCP Server
- 生产化：鉴权 / trace_id / 指标采集

## License

[MIT](LICENSE)

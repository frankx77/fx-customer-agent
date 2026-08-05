# 客服 Agent（Customer Service Agent）

**Built a modular customer-service AI agent featuring RAG retrieval, MCP-based tool orchestration, dynamic tool discovery, multi-turn memory, and service-oriented architecture.**

基于 **DeepSeek + RAG + 多轮记忆 + MCP 工具化** 的客服智能体，完整展示 LLM 应用到多服务工具系统的工程化路径：记忆分层 → RAG 检索增强 → 确定性意图路由 → MCP 协议工具化。配套 **AI Chat App**（React Native + Expo）全栈应用。

## 快速开始（Docker 一键，约 3 分钟）

> 只需 3 步，浏览器即可使用（无需安装 Python / Node / Redis）。

```bash
# 1. 克隆仓库
git clone <仓库地址> && cd customer-agent

# 2. 配置密钥（唯一必填项）
cp .env.example .env        # 编辑 .env，填入 DEEPSEEK_API_KEY

# 3. 一键启动（6 个容器：Web + Agent + 3 MCP Server + Redis）
docker compose up -d --build

# 打开浏览器
# http://localhost:8080
```

- 首次启动会自动下载 bge 向量模型（约 100MB，已持久化，仅一次）
- 端口：Web `8080`（可用 `WEB_PORT` 覆盖）、API `8765`
- 服务器部署：`EXPO_PUBLIC_API_URL` 改为公网地址后 `docker compose up -d --build web`，详见 [`docs/deploy.md`](docs/deploy.md)
- 停止：`docker compose down`（数据保留在卷中）；彻底清理：`docker compose down -v`

> **关于手机 App**：仓库内 `mobile/` 为 App 完整源码（React Native + Expo），供自行部署（EAS Build 出安装包）。
> 本项目**不提供公共托管的 App** —— 请勿将你的 API 密钥/服务暴露为公共 App 供他人刷量。

## 界面预览

| 登录 | 会话列表 | 流式对话 | 工具调用 |
|---|---|---|---|
| ![登录](docs/screenshots/01-login.png) | ![会话列表](docs/screenshots/02-sessions.png) | ![流式对话](docs/screenshots/03-chat-streaming.png) | ![工具调用](docs/screenshots/04-chat-tool.png) |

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

## 目录结构（monorepo：完整全栈应用）

```
customer-agent/
├── backend/                 # 客服 Agent（FastAPI + MCP + RAG + 记忆）
│   ├── app.py               #   Agent 主入口（/chat、/chat/stream、/login、/sessions）
│   ├── history.py           #   会话 + 消息历史（v2.0，Redis）
│   ├── router.py            #   意图路由（何时调用 RAG）
│   ├── rag.py               #   RAG pipeline（切分/向量化/两阶段检索）
│   ├── memory.py            #   四层记忆（Redis）
│   ├── llm.py               #   DeepSeek 封装（异步流式 / 摘要 / 画像抽取）
│   ├── config.py            #   全部配置与阈值集中管理（支持环境变量覆盖）
│   ├── tools/               #   工具标准化（schema / registry / 三领域 service+tool）
│   ├── mcp_servers/         #   3 个 MCP Server（knowledge :8766 / order :8767 / customer :8768）
│   ├── mcp_client/          #   MCP Client（多 Server 注册表）
│   ├── knowledge/           #   FAQ 知识库（markdown）
│   ├── run_all.py           #   一键启动全部服务
│   ├── run_tests.py         #   一键运行全部测试
│   ├── Dockerfile           #   Agent 镜像（单镜像多命令）
│   └── test_*.py / e2e_*.py #   测试脚本（8 个文件）
├── mobile/                  # AI Chat App（React Native + Expo）
│   ├── app/                 #   expo-router 页面（login / 会话列表 / chat/[id]）
│   └── src/                 #   api（含 SSE client）/ components / hooks / context
├── docs/                    # 架构 / MCP / RAG / API / 部署文档
├── docker-compose.yml       # 一键容器化部署（Agent + 3 MCP + Redis）
├── .env                     # 环境变量（根目录，gitignore 忽略）
└── README.md
```

## v2.0：AI Chat App（Mobile）

在 v1 后端基础上构建移动端聊天应用：**Mobile App → HTTP/SSE → FastAPI → Agent Backend**。

```mermaid
graph LR
    App[React Native + Expo] -->|HTTP/SSE| API[FastAPI :8765]
    API -->|/chat/stream SSE| Agent[Agent 核心<br/>记忆/路由/工具]
    API -->|/sessions /login| Redis[(Redis)]
    Agent --> LLM[DeepSeek]
```

- **流式输出**：`POST /chat/stream`（SSE：`meta → tool → delta → done`），事件循环非阻塞（异步 LLM client）
- **历史记录**：`/sessions` CRUD + 消息历史（Redis），会话标题自动取首条消息，记忆按会话隔离、画像跨会话保留
- **登录**：展示型无认证（昵称 → 固定 user_id）
- **UI**：极简高级感（暖白底 + 墨黑强调 + 细分割线），Markdown 渲染，工具调用实时提示

```bash
# 后端已跑时，启动前端（Node 20+）
cd mobile && npm install && npx expo start   # Expo Go 扫码 / 按 w 开 Web
```

部署（手机 → 公网 API → 服务器）见 [`docs/deploy.md`](docs/deploy.md)，新接口文档见 [`docs/api.md`](docs/api.md)。

## 开发者模式（非 Docker，本地改代码调试）

前置依赖：Python 3.13+、Redis（localhost:6379）、Node 20+（仅前端）

```bash
# 1. 进入后端目录，安装依赖
cd backend
pip install -r requirements.txt

# 2. 配置密钥（复制根目录模板，.env 放仓库根）
cp ../.env.example ../.env   # 填入 DEEPSEEK_API_KEY

# 3. 构建向量库（首次）
python test_rag.py

# 4. 一键启动全部服务（3 个 MCP Server + Agent）
python run_all.py --agent-port 8001 --reload

# 5. 前端（另开终端）
cd ../mobile && npm install && npx expo start   # Expo Go 扫码 / 按 w 开 Web

# 6. 网页调试
# http://127.0.0.1:8001/docs（后端）/ http://localhost:8081（前端）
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
